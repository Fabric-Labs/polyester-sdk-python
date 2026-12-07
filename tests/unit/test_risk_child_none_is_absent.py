"""A key set to ``None`` counts as absent in attached-risk and OCO leg dicts.

``risk_policy_from_dict`` and ``create_oco_to_proto`` share the leg encoder, so
each case runs through both, and through ``orders.preview`` and
``triggers.create_oco`` on the wire.
"""

from __future__ import annotations

from contextlib import asynccontextmanager
from typing import Any

import pytest

from polyester import AsyncPolyester
from polyester.codecs.oco import create_oco_to_proto
from polyester.codecs.orders import risk_policy_from_dict
from polyester.errors import PolyesterValidationError
from polyester.gen.orders.v1 import orders_pb2
from polyester.gen.triggers.v1 import triggers_pb2
from polyester.pure import polyester as pure
from tests.hardening_support import (
    MockHttpServer,
    ParsedRequest,
    connect_proto_response,
    make_test_credentials,
)
from tests.unit.pure_equivalence import MARKET

LIMIT = {"price": "40000"}

# (child with an unused branch set to None, the same child without it)
NONE_BRANCH = [
    ({"limit_gtc": LIMIT, "market_ioc": None}, {"limit_gtc": LIMIT}),
    ({"market_ioc": {}, "limit_gtc": None}, {"market_ioc": {}}),
    ({"limitGtc": LIMIT, "marketIoc": None}, {"limitGtc": LIMIT}),
    ({"marketIoc": {}, "limitGtc": None}, {"marketIoc": {}}),
    ({"limit_gtc": LIMIT, "marketIoc": None}, {"limit_gtc": LIMIT}),
    ({"market_ioc": {}, "limitGtc": None}, {"market_ioc": {}}),
]

# Children that set neither branch.
NEITHER = [
    {"limit_gtc": None},
    {"limitGtc": None},
    {"market_ioc": None},
    {"marketIoc": None},
    {"market_ioc": None, "limit_gtc": None},
    {},
]

# Children that set both branches.
BOTH = [
    {"market_ioc": {}, "limit_gtc": LIMIT},
    {"marketIoc": {}, "limitGtc": LIMIT},
    {"market_ioc": {}, "limitGtc": LIMIT},
]

EXACTLY_ONE = "child must set exactly one of market_ioc or limit_gtc"


def _leg(child: dict[str, Any], trigger: str = "45000") -> dict[str, Any]:
    return {"trigger_price": trigger, "child": child}


def _risk(child: dict[str, Any]) -> orders_pb2.RiskPolicy | None:
    return risk_policy_from_dict({"take_profit": _leg(child)})


def _oco(child: dict[str, Any]) -> triggers_pb2.CreateOcoRequest:
    return create_oco_to_proto(
        symbol="BTC-USDT",
        symbol_id=1,
        side="sell",
        qty="0.5",
        take_profit=_leg(child, "45000"),
        stop_loss=_leg(child, "35000"),
        quantity_scale=8,
        client_list_id="oco-1",
    )


ENCODERS = [
    pytest.param(_risk, id="risk_policy_from_dict"),
    pytest.param(_oco, id="create_oco_to_proto"),
]


@pytest.mark.parametrize("encode", ENCODERS)
@pytest.mark.parametrize(("child", "without_none"), NONE_BRANCH)
def test_an_unused_branch_set_to_none_encodes_as_left_out(encode, child, without_none) -> None:
    assert encode(child) == encode(without_none)


@pytest.mark.parametrize("encode", ENCODERS)
@pytest.mark.parametrize("child", NEITHER)
def test_a_child_with_no_branch_set_is_refused(encode, child) -> None:
    with pytest.raises(PolyesterValidationError, match=EXACTLY_ONE):
        encode(child)


@pytest.mark.parametrize("encode", ENCODERS)
@pytest.mark.parametrize("child", BOTH)
def test_a_child_with_both_branches_set_is_refused(encode, child) -> None:
    with pytest.raises(PolyesterValidationError, match=EXACTLY_ONE):
        encode(child)


# A market_ioc branch that is set but is not an empty object.
MARKET_NOT_EMPTY = [
    ({"market_ioc": {"x": 1}}, "child.market_ioc does not accept extra fields"),
    ({"marketIoc": {"x": 1}}, "child.market_ioc does not accept extra fields"),
    ({"market_ioc": 5}, "child.market_ioc must be an object"),
    ({"market_ioc": False}, "child.market_ioc must be an object"),
    ({"marketIoc": False}, "child.market_ioc must be an object"),
]


@pytest.mark.parametrize("encode", ENCODERS)
@pytest.mark.parametrize(("child", "message"), MARKET_NOT_EMPTY)
def test_a_market_child_that_is_not_an_empty_object_is_refused(encode, child, message) -> None:
    with pytest.raises(PolyesterValidationError, match=message):
        encode(child)


@pytest.mark.parametrize(("child", "message"), MARKET_NOT_EMPTY)
def test_pure_py_refuses_a_market_child_that_is_not_an_empty_object(child, message) -> None:
    """pure.py builds the SDK's attached risk: a bot that uses the file
    refuses the same child."""
    with pytest.raises(ValueError, match=message):
        pure.orders.create(
            MARKET,
            side="buy",
            order_type="limit",
            qty="0.01",
            price="39000",
            attached_risk={"take_profit": _leg(child)},
        )


@pytest.mark.parametrize("key", ["order_type", "orderType"])
def test_a_trailing_stop_order_type_set_to_none_is_left_out(key) -> None:
    stop = {"trailing_distance_ticks": 5, "limit_price": "41000"}
    assert risk_policy_from_dict({"trailing_stop": {**stop, key: None}}) == risk_policy_from_dict(
        {"trailing_stop": stop}
    )


def test_a_trailing_stop_order_type_is_still_refused() -> None:
    with pytest.raises(PolyesterValidationError, match="takes no order_type"):
        risk_policy_from_dict(
            {"trailing_stop": {"trailing_distance_ticks": 5, "order_type": "market"}}
        )


def test_oco_set_to_none_is_left_out() -> None:
    legs = {"take_profit": _leg({"market_ioc": {}}), "stop_loss": _leg({"market_ioc": {}}, "35000")}
    assert risk_policy_from_dict({**legs, "oco": None}) == risk_policy_from_dict(legs)


def test_oco_set_to_a_non_boolean_is_still_refused() -> None:
    legs = {"take_profit": _leg({"market_ioc": {}}), "stop_loss": _leg({"market_ioc": {}}, "35000")}
    with pytest.raises(PolyesterValidationError, match="oco must be a boolean"):
        risk_policy_from_dict({**legs, "oco": 0})


@asynccontextmanager
async def _client():
    seen: list[Any] = []

    async def handler(req: ParsedRequest):
        rpc = req.path.rsplit("/", 1)[-1]
        if rpc == "PreviewOrder":
            seen.append(orders_pb2.PreviewOrderRequest.FromString(req.body))
            response: Any = orders_pb2.PreviewOrderResponse(evaluated_at={"seconds": 1})
        elif rpc == "CreateOco":
            request = triggers_pb2.CreateOcoRequest.FromString(req.body)
            seen.append(request)
            response = triggers_pb2.CreateOcoResponse(
                order_list_id=5,
                client_list_id=request.oco.client_list_id,
                take_profit_trigger_id=6,
                stop_loss_trigger_id=7,
                accepted_at_ts_ns=1,
            )
        else:
            raise AssertionError(f"unexpected request: {req.path}")
        return connect_proto_response(response.SerializeToString())

    http = await MockHttpServer.spawn(handler)
    creds = make_test_credentials()
    client = AsyncPolyester(
        api_url=http.base_url,
        api_key_id=creds.key_id,
        api_private_key=creds.private_key,
        hydrate_catalogs=False,
    )
    client.catalogs.hydrate_spot_config(
        {
            "pairs": [
                {
                    "symbol": "BTC-USDT",
                    "symbol_id": 1,
                    "base_quantity_scale": 8,
                    "quote_quantity_scale": 6,
                    "tick_size": "0.01",
                }
            ]
        }
    )
    try:
        yield client, seen
    finally:
        await client.aclose()
        await http.aclose()


@pytest.mark.asyncio
@pytest.mark.parametrize(("child", "without_none"), NONE_BRANCH[:4])
async def test_preview_sends_the_attached_risk_without_the_none_branch(child, without_none) -> None:
    async with _client() as (client, seen):
        for leg_child in (child, without_none):
            await client.orders.preview(
                symbol="BTC-USDT",
                side="buy",
                order_type="limit",
                price="39000",
                qty="0.01",
                attached_risk={"take_profit": _leg(leg_child)},
            )
    assert len(seen) == 2
    assert seen[0].order.attached_risk.take_profit.HasField("child")
    assert seen[0] == seen[1]


@pytest.mark.asyncio
@pytest.mark.parametrize(("child", "without_none"), NONE_BRANCH[:4])
async def test_create_oco_sends_the_legs_without_the_none_branch(child, without_none) -> None:
    async with _client() as (client, seen):
        for leg_child in (child, without_none):
            await client.triggers.create_oco(
                symbol="BTC-USDT",
                side="sell",
                qty="0.5",
                take_profit=_leg(leg_child, "45000"),
                stop_loss=_leg(leg_child, "35000"),
                client_list_id="oco-1",
            )
    assert len(seen) == 2
    assert seen[0].oco.take_profit.HasField("child")
    assert seen[0] == seen[1]


@pytest.mark.asyncio
async def test_preview_and_create_oco_refuse_both_branches_before_sending() -> None:
    async with _client() as (client, seen):
        with pytest.raises(PolyesterValidationError, match=EXACTLY_ONE):
            await client.orders.preview(
                symbol="BTC-USDT",
                side="buy",
                order_type="limit",
                price="39000",
                qty="0.01",
                attached_risk={"take_profit": _leg(BOTH[0])},
            )
        with pytest.raises(PolyesterValidationError, match=EXACTLY_ONE):
            await client.triggers.create_oco(
                symbol="BTC-USDT",
                side="sell",
                qty="0.5",
                take_profit=_leg(BOTH[0], "45000"),
                stop_loss=_leg(BOTH[0], "35000"),
                client_list_id="oco-1",
            )
    assert seen == []


@pytest.mark.asyncio
@pytest.mark.parametrize("child", NEITHER)
async def test_create_preview_and_create_oco_refuse_no_branch_before_sending(child) -> None:
    order = dict(symbol="BTC-USDT", side="buy", order_type="limit", price="39000", qty="0.01")
    async with _client() as (client, seen):
        with pytest.raises(PolyesterValidationError, match=EXACTLY_ONE):
            await client.orders.create(**order, attached_risk={"take_profit": _leg(child)})
        with pytest.raises(PolyesterValidationError, match=EXACTLY_ONE):
            await client.orders.preview(**order, attached_risk={"take_profit": _leg(child)})
        with pytest.raises(PolyesterValidationError, match=EXACTLY_ONE):
            await client.triggers.create_oco(
                symbol="BTC-USDT",
                side="sell",
                qty="0.5",
                take_profit=_leg(child, "45000"),
                stop_loss=_leg(child, "35000"),
                client_list_id="oco-1",
            )
    assert seen == []
