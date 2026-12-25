"""``allow_borrow`` on ``orders.create``, ``orders.preview`` and
``orders.batch_create`` items: sent only where it is set, and refused with
attached risk as the API refuses it. Each call goes to a local server; nothing
is live."""

from __future__ import annotations

import asyncio
from collections.abc import Callable
from typing import Any

import pytest

from polyester import AsyncPolyester, Polyester
from polyester.codecs.orders import normalize_create_order_request, order_intent_from_request
from polyester.errors import PolyesterValidationError
from polyester.gen.orders.v1 import orders_pb2
from polyester.models import CreateOrderRequest
from polyester.pure import polyester as pure
from tests.hardening_support import (
    HttpScript,
    MockHttpServer,
    ParsedRequest,
    connect_proto_response,
    make_test_credentials,
)
from tests.unit.pure_equivalence import MARKET

ORDER: dict[str, Any] = {
    "symbol": "BTC-USDT",
    "side": "buy",
    "order_type": "limit",
    "qty": "0.01",
    "price": "100",
}
BORROW = {**ORDER, "allow_borrow": True}
STOP_LOSS = {"stop_loss": {"trigger_price": "90"}}
SPOT_CONFIG = {
    "pairs": [
        {
            "symbol": "BTC-USDT",
            "symbol_id": 1,
            "base_quantity_scale": 8,
            "quote_quantity_scale": 6,
        }
    ]
}
MESSAGE = "an order that may borrow cannot carry attached risk"


async def _sent(calls: Callable[[Any], list[Callable[[], Any]]], *, sync: bool) -> list[Any]:
    """The order requests ``calls`` sends, decoded, in order."""
    requests: list[Any] = []

    async def serve(request: ParsedRequest) -> HttpScript:
        method = request.path.rsplit("/", 1)[-1]
        if method == "CreateOrder":
            requests.append(orders_pb2.CreateOrderRequest.FromString(request.body))
            reply: Any = orders_pb2.CreateOrderResponse(order_id=42)
        elif method == "PreviewOrder":
            requests.append(orders_pb2.PreviewOrderRequest.FromString(request.body))
            reply = orders_pb2.PreviewOrderResponse(admissible=True)
            reply.evaluated_at.seconds = 1
        else:
            batch = orders_pb2.BatchCreateOrdersRequest.FromString(request.body)
            requests.append(batch)
            reply = orders_pb2.BatchCreateOrdersResponse(
                results=[
                    orders_pb2.BatchCreateResultItem(
                        accepted=orders_pb2.BatchCreateAccepted(order_id=42 + index)
                    )
                    for index in range(len(batch.items))
                ],
                accepted_count=len(batch.items),
            )
        return connect_proto_response(reply.SerializeToString())

    http = await MockHttpServer.spawn(serve)
    creds = make_test_credentials()
    client = (Polyester if sync else AsyncPolyester)(
        api_url=http.base_url,
        api_key_id=creds.key_id,
        api_private_key=creds.private_key,
        hydrate_catalogs=False,
    )
    client.catalogs.hydrate_spot_config(SPOT_CONFIG)
    try:
        for call in calls(client):
            if sync:
                await asyncio.to_thread(call)
            else:
                await call()
    finally:
        if isinstance(client, Polyester):
            await asyncio.to_thread(client.close)
        else:
            await client.aclose()
        await http.aclose()
    return requests


@pytest.mark.parametrize("sync", [False, True], ids=["async", "sync"])
async def test_allow_borrow_is_sent_only_where_it_is_set(sync: bool) -> None:
    sent = await _sent(
        lambda client: [
            lambda: client.orders.create(**ORDER),
            lambda: client.orders.create(**BORROW),
            lambda: client.orders.create(CreateOrderRequest(**BORROW)),
            lambda: client.orders.preview(**ORDER),
            lambda: client.orders.preview(**BORROW),
            lambda: client.orders.batch_create(items=[BORROW, ORDER], request_id="b-1"),
        ],
        sync=sync,
    )
    assert [request.order.allow_borrow for request in sent[:5]] == [False, True, True, False, True]
    assert [item.allow_borrow for item in sent[5].items] == [True, False]


@pytest.mark.parametrize("method", ["create", "preview"])
async def test_allow_borrow_with_attached_risk_is_refused_before_sending(method: str) -> None:
    refusals: list[PolyesterValidationError] = []

    async def refused(client: AsyncPolyester) -> None:
        with pytest.raises(PolyesterValidationError) as caught:
            await getattr(client.orders, method)(**BORROW, attached_risk=STOP_LOSS)
        refusals.append(caught.value)

    assert await _sent(lambda client: [lambda: refused(client)], sync=False) == []
    (error,) = refusals
    assert error.code == "ERROR_CODE_VALIDATION_ERROR"
    assert str(error) == MESSAGE
    assert [(v.field_path, v.rule_id) for v in error.violations] == [
        ("order.allow_borrow", "no_attached_risk")
    ]


async def test_a_batch_item_with_both_is_sent_for_the_api_to_refuse_alone() -> None:
    items = [{**BORROW, "attached_risk": STOP_LOSS}, ORDER]
    (batch,) = await _sent(
        lambda client: [lambda: client.orders.batch_create(items=items, request_id="b-1")],
        sync=False,
    )
    assert batch.items[0].allow_borrow
    assert batch.items[0].attached_risk.HasField("stop_loss")
    assert not batch.items[1].allow_borrow


@pytest.mark.parametrize(
    ("changes", "code", "path"),
    [
        # The API only falls back to no_attached_risk: a precise code answers.
        (
            {"attached_risk": {"stop_loss": {"trigger_price": "0"}}},
            "ERROR_CODE_TRIGGER_PRICE_INVALID",
            "order.attached_risk.stop_loss.trigger_price_ticks",
        ),
        ({"price": "0"}, "ERROR_CODE_BAD_PRICE", "order.limit_gtc.price_ticks"),
        ({"peg": {"reference": "best_bid"}}, "ERROR_CODE_INVALID_PEG", "order.peg"),
        # Of two mistakes without a code of their own, the first the API checks.
        (
            {"display_qty": "-1"},
            "ERROR_CODE_VALIDATION_ERROR",
            "order.limit_gtc.display_qty_scaled",
        ),
        (
            {"qty": None, "max_quote_debit": "5"},
            "ERROR_CODE_VALIDATION_ERROR",
            "order.max_quote_debit_scaled",
        ),
        (
            {"attached_risk": {"take_profit": {"trigger_price": "110"}, "oco": True}},
            "ERROR_CODE_VALIDATION_ERROR",
            "order.allow_borrow",
        ),
        (
            {"side": "sell", "order_type": "market", "price": None, "qty": None}
            | {"quote_proceeds": "5"},
            "ERROR_CODE_VALIDATION_ERROR",
            "order.quote_proceeds_scaled",
        ),
    ],
    ids=[
        "leg_price",
        "limit_price",
        "peg",
        "display_before",
        "ioc_only_before",
        "oco_legs_after",
        "quote_proceeds_before",
    ],
)
def test_allow_borrow_with_attached_risk_in_the_servers_order(
    changes: dict[str, Any], code: str, path: str
) -> None:
    order = {**BORROW, "symbol_id": 1, "attached_risk": STOP_LOSS, **changes}
    with pytest.raises(PolyesterValidationError) as caught:
        order_intent_from_request(
            normalize_create_order_request({k: v for k, v in order.items() if v is not None}),
            quantity_scale=8,
            quote_quantity_scale=6,
        )
    assert caught.value.code == code
    assert [v.field_path for v in caught.value.violations] == [path]


@pytest.mark.parametrize("typed", [True, False], ids=["typed", "dict"])
@pytest.mark.parametrize("method", ["create", "preview"])
@pytest.mark.parametrize("value", ["false", "true", 1, 0, None], ids=repr)
async def test_allow_borrow_must_be_a_bool(value: Any, method: str, typed: bool) -> None:
    order = {**ORDER, "allow_borrow": value}
    refusals: list[PolyesterValidationError] = []

    async def refused(client: AsyncPolyester) -> None:
        with pytest.raises(PolyesterValidationError) as caught:
            if typed:
                await getattr(client.orders, method)(CreateOrderRequest(**order))
            else:
                await getattr(client.orders, method)(**order)
        refusals.append(caught.value)

    assert await _sent(lambda client: [lambda: refused(client)], sync=False) == []
    (error,) = refusals
    assert str(error) == "allow_borrow must be a bool"
    assert [v.field_path for v in error.violations] == ["order.allow_borrow"]


@pytest.mark.parametrize("value", ["false", 1, None], ids=repr)
def test_polyester_pure_refuses_an_allow_borrow_that_is_no_bool(value: Any) -> None:
    order = {k: v for k, v in ORDER.items() if k != "symbol"}
    with pytest.raises(ValueError, match="^allow_borrow must be a bool$") as caught:
        pure.orders.create(MARKET, **order, allow_borrow=value)
    assert caught.value.violations[0]["field_path"] == "order.allow_borrow"  # type: ignore[attr-defined]


def test_polyester_pure_sends_and_refuses_allow_borrow() -> None:
    order = {k: v for k, v in BORROW.items() if k != "symbol"}
    assert pure.orders.create(MARKET, **order)
    with pytest.raises(ValueError, match=MESSAGE):
        pure.orders.create(MARKET, **order, attached_risk=STOP_LOSS)


def test_a_modify_takes_no_allow_borrow() -> None:
    client = AsyncPolyester(hydrate_catalogs=False)
    with pytest.raises(TypeError, match="allow_borrow"):
        client.orders.modify(allow_borrow=True)  # type: ignore[call-arg]
