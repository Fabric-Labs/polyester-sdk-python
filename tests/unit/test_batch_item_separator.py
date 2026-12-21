"""A batch item's refusal names the item with the Go SDK's separator.

A refusal of item ``i`` that names no field (no violation) reads
``items[i]: <message>``, as the Go SDK's does. One that names a field keeps
its message as a single request words it; its violations' ``field_path``
names the field under the item (``items[i].base_qty_scaled``), a price or
quantity finer than its tick or step included, as the API names it. No
message is spared because it already starts with ``items[i].``, and no SDK
message writes the item into its own text, so no refusal names the item
twice. A batch create's repeated ``client_order_id`` names its second item.
The error's class and code are the item's own refusal's. A single create,
modify or cancel names no item.
"""

from __future__ import annotations

from typing import Any
from unittest.mock import MagicMock, patch

import pytest

from polyester import Polyester, Price
from polyester.catalogs import CatalogManager
from polyester.codecs.orders import (
    batch_cancel_orders_to_proto,
    batch_create_orders_to_proto,
    batch_item_refusals,
    batch_replace_orders_to_proto,
    modify_order_to_proto,
)
from polyester.errors import PolyesterValidationError
from polyester.models import ClientOrderId, OrderId
from polyester.services.orders import AsyncOrdersService
from tests.unit.support import CaptureUnary, batch_create_answer

CREATE: dict[str, Any] = {
    "symbol": "BTC-USDT",
    "symbol_id": 1,
    "side": "buy",
    "order_type": "limit",
    "qty": "0.01",
    "price": "100",
}
REPLACE: dict[str, Any] = {"key": ClientOrderId("r-0"), "new_price": "101"}
TARGET: dict[str, Any] = {"key": ClientOrderId("target")}
CANCEL: dict[str, Any] = {"key": ClientOrderId("c-0")}
TP: dict[str, Any] = {"trigger_price": "2"}
FINE_TP: dict[str, Any] = {"trigger_price": "2.0000000001"}
CID = "contains invalid characters; allowed: A-Z a-z 0-9 . _ : / -"
UNKNOWN = "call get_spot_config first or pass symbol_id"
SPOT = {
    "pairs": [
        {"symbol": "BTC-USDT", "symbol_id": 1, "base_quantity_scale": 8, "quote_quantity_scale": 6}
    ]
}

Paths = list[tuple[str, str]]


def _catalogs() -> CatalogManager:
    catalogs = CatalogManager()
    catalogs.hydrate_spot_config(SPOT)
    return catalogs


def _refusal(encode: Any) -> PolyesterValidationError:
    with pytest.raises(PolyesterValidationError) as caught:
        encode()
    return caught.value


def _seen(refusal: PolyesterValidationError) -> tuple[str, str | None, Paths]:
    return str(refusal), refusal.code, [(v.field_path, v.rule_id) for v in refusal.violations]


def _create(bad: dict[str, Any], index: int = 1) -> Any:
    items = [CREATE] * index + [bad]
    return lambda: batch_create_orders_to_proto(items=items, quantity_scale=8)


def _replace(bad: dict[str, Any], index: int = 1) -> Any:
    items = [{**REPLACE, "key": ClientOrderId(f"r-{i}")} for i in range(index)] + [bad]
    return lambda: batch_replace_orders_to_proto(
        items=items, symbol="BTC-USDT", symbol_id=1, quantity_scale=8
    )


def _cancel(bad: object, index: int = 1) -> Any:
    items = [CANCEL] * index + [bad]
    return lambda: batch_cancel_orders_to_proto(items=items)


# (encode, message, code, violations): a refusal that names no field.
NO_FIELD: dict[str, tuple[Any, str, str | None]] = {
    "create item scope": (
        _create({**CREATE, "sub_account_id": "2"}),
        "items[1]: batch_create item scope is unsupported; use the batch-level sub_account_id",
        None,
    ),
    "create order_type label": (
        _create({**CREATE, "order_type": "x"}),
        "items[1]: order_type must be 'limit' or 'market'",
        "ERROR_CODE_INVALID_ORDER_TYPE",
    ),
    "create unknown argument echoing the item": (
        _create({**CREATE, "items[1].x": 1}),
        "items[1]: unsupported create order argument(s): items[1].x",
        None,
    ),
    "create post_only on a market order": (
        _create({**CREATE, "order_type": "market", "price": None, "post_only": True}),
        "items[1]: post_only is only valid for limit GTC or GTD orders",
        "ERROR_CODE_POST_ONLY_LIMIT_ONLY",
    ),
    "replace new_client_order_id of another type": (
        _replace({**TARGET, "new_price": "1", "new_client_order_id": 5}),
        "items[1]: new_client_order_id must be a string",
        None,
    ),
    "replace price of another pair": (
        _replace({**TARGET, "new_price": Price(ticks=10**9, symbol="ETH-USDT")}),
        "items[1]: price symbol mismatch: value is for ETH-USDT, destination is BTC-USDT",
        None,
    ),
    "replace new risk and clear": (
        _replace(
            {
                **TARGET,
                "new_attached_risk": {"take_profit": {"trigger_price": "2"}},
                "clear_attached_risk": True,
            }
        ),
        "items[1]: pass new_attached_risk or clear_attached_risk=True, not both",
        None,
    ),
    "replace empty new risk": (
        _replace({**TARGET, "new_attached_risk": {}}),
        "items[1]: new_attached_risk requires take_profit and/or a stop leg; "
        "to remove the order's attached risk, pass clear_attached_risk=True",
        None,
    ),
    "replace unsupported field": (
        _replace({**TARGET, "new_price": "1", "x": 1}),
        "items[1]: batch_replace item has unsupported fields: x",
        None,
    ),
    "replace clear of another type": (
        _replace({**TARGET, "clear_attached_risk": 1}),
        "items[1]: clear_attached_risk must be a bool",
        None,
    ),
    "cancel order ID 0": (
        _cancel({"key": OrderId(0)}),
        "items[1]: order_id must be a non-zero ID, not 0",
        "ERROR_CODE_INVALID_ORDER_ID",
    ),
    "cancel unsupported field": (
        _cancel({**CANCEL, "x": 1}),
        "items[1]: batch_cancel item has unsupported fields: x",
        None,
    ),
    "cancel item that is not an item": (
        _cancel(5),
        "items[1]: each batch cancel item must be a dict, not int",
        None,
    ),
}


@pytest.mark.parametrize(("encode", "message", "code"), NO_FIELD.values(), ids=NO_FIELD.keys())
def test_a_refusal_that_names_no_field_reads_items_i_colon(
    encode: Any, message: str, code: str | None
) -> None:
    assert _seen(_refusal(encode)) == (message, code, [])


# A refusal that names a field: its message as a single request words it.
WITH_FIELD: dict[str, tuple[Any, str, str | None, Paths]] = {
    "replace new risk leg without trigger price": (
        _replace({**TARGET, "new_attached_risk": {"take_profit": {}}}),
        "take_profit requires trigger_price",
        "ERROR_CODE_TRIGGER_PRICE_INVALID",
        [("items[1].new_attached_risk.take_profit.trigger_price_ticks", "int64.gt")],
    ),
    "create side label": (
        _create({**CREATE, "side": "x"}),
        "side must be 'buy' or 'sell'",
        "ERROR_CODE_INVALID_SIDE",
        [("items[1].side", "defined")],
    ),
    "create qty past the scale": (
        _create({**CREATE, "qty": "0.000000001"}),
        "qty supports at most 8 decimal places: 0.000000001",
        "ERROR_CODE_QTY_STEP_SIZE",
        [("items[1].base_qty_scaled", "step_size")],
    ),
    "create price past the tick": (
        _create({**CREATE, "price": "100.0000000001"}),
        "price supports at most 9 decimal places: 100.0000000001",
        "ERROR_CODE_PRICE_TICK_SIZE",
        [("items[1].limit_gtc.price_ticks", "tick_size")],
    ),
    "replace new_price of zero": (
        _replace({**TARGET, "new_price": "0"}),
        "new_price must be positive; leave it None to keep the order's price",
        "ERROR_CODE_VALIDATION_ERROR",
        [("items[1].new_price_ticks", "int64.gt")],
    ),
    "replace new_qty of zero": (
        _replace({**TARGET, "new_qty": "0"}),
        "new_qty must be positive; leave it None to keep the order's quantity",
        "ERROR_CODE_VALIDATION_ERROR",
        [("items[1].new_qty_scaled", "int64.gt")],
    ),
    "replace new_price past the tick": (
        _replace({**TARGET, "new_price": "1.0000000001"}),
        "new_price supports at most 9 decimal places: 1.0000000001",
        "ERROR_CODE_PRICE_TICK_SIZE",
        [("items[1].new_price_ticks", "tick_size")],
    ),
    "replace new_qty past the scale": (
        _replace({**TARGET, "new_qty": "0.000000001"}),
        "new_qty supports at most 8 decimal places: 0.000000001",
        "ERROR_CODE_QTY_STEP_SIZE",
        [("items[1].new_qty_scaled", "step_size")],
    ),
    "replace new_client_order_id": (
        _replace({**TARGET, "new_price": "1", "new_client_order_id": "a b"}),
        f"new_client_order_id {CID}",
        "ERROR_CODE_INVALID_CLIENT_ORDER_ID",
        [("items[1].new_client_order_id", "string.pattern")],
    ),
    "replace new risk oco shape": (
        _replace({**TARGET, "new_attached_risk": {"take_profit": TP, "oco": True}}),
        "oco requires take_profit and exactly one stop leg (stop_loss or trailing_stop)",
        "ERROR_CODE_VALIDATION_ERROR",
        [("items[1].new_attached_risk", "risk_policy.oco_requires_tp_and_one_stop")],
    ),
    "replace new risk leg past the tick": (
        _replace({**TARGET, "new_attached_risk": {"take_profit": FINE_TP}}),
        "take_profit.trigger_price supports at most 9 decimal places: 2.0000000001",
        "ERROR_CODE_PRICE_TICK_SIZE",
        [("items[1].new_attached_risk.take_profit.trigger_price_ticks", "tick_size")],
    ),
    "replace key left out": (
        _replace({"new_price": "1"}),
        "each batch replace item requires an OrderKey (OrderId or ClientOrderId)",
        "ERROR_CODE_VALIDATION_ERROR",
        [("items[1].key", "required")],
    ),
    "cancel client order ID": (
        _cancel({"key": ClientOrderId("a b")}),
        f"client_order_id {CID}",
        "ERROR_CODE_INVALID_CLIENT_ORDER_ID",
        [("items[1].client_order_id", "string.pattern")],
    ),
}


@pytest.mark.parametrize(
    ("encode", "message", "code", "paths"), WITH_FIELD.values(), ids=WITH_FIELD.keys()
)
def test_a_refusal_that_names_a_field_keeps_its_message(
    encode: Any, message: str, code: str | None, paths: Paths
) -> None:
    assert _seen(_refusal(encode)) == (message, code, paths)


@pytest.mark.parametrize("index", [0, 1, 10])
def test_the_item_is_named_at_its_own_index(index: int) -> None:
    assert str(_refusal(_create({**CREATE, "order_type": "x"}, index))) == (
        f"items[{index}]: order_type must be 'limit' or 'market'"
    )
    assert str(_refusal(_replace({**TARGET, "new_price": "1", "x": 1}, index))) == (
        f"items[{index}]: batch_replace item has unsupported fields: x"
    )
    assert str(_refusal(_cancel({"key": OrderId(0)}, index))) == (
        f"items[{index}]: order_id must be a non-zero ID, not 0"
    )
    refused = _refusal(_create({**CREATE, "price": "100.0000000001"}, index))
    assert _seen(refused) == (
        "price supports at most 9 decimal places: 100.0000000001",
        "ERROR_CODE_PRICE_TICK_SIZE",
        [(f"items[{index}].limit_gtc.price_ticks", "tick_size")],
    )


@pytest.mark.parametrize(
    "message",
    ["qty must be positive", "items[1].qty must be positive", "items[10].qty must be positive"],
)
def test_a_message_that_already_starts_with_the_item_is_named_too(message: str) -> None:
    with pytest.raises(PolyesterValidationError) as caught, batch_item_refusals(1, "order."):
        raise PolyesterValidationError(message, code="ERROR_CODE_BAD_QTY")
    assert (str(caught.value), caught.value.code) == (f"items[1]: {message}", "ERROR_CODE_BAD_QTY")
    assert str(caught.value.__cause__) == message


def test_the_class_and_the_cause_are_the_item_s_own() -> None:
    refused = _refusal(_create({**CREATE, "side": "x"}))
    assert type(refused) is PolyesterValidationError
    assert str(refused.__cause__) == "side must be 'buy' or 'sell'"
    assert refused.__cause__ is not None and refused.__cause__.__class__ is PolyesterValidationError


SINGLE: dict[str, tuple[Any, str, Paths]] = {
    "modify new_price of zero": (
        lambda: modify_order_to_proto(
            symbol="BTC-USDT", symbol_id=1, key=ClientOrderId("a"), new_price="0", quantity_scale=8
        ),
        "new_price must be positive; leave it None to keep the order's price",
        [("new_price_ticks", "int64.gt")],
    ),
    "modify new risk and clear": (
        lambda: modify_order_to_proto(
            symbol="BTC-USDT",
            symbol_id=1,
            key=ClientOrderId("a"),
            new_attached_risk={"take_profit": {"trigger_price": "2"}},
            clear_attached_risk=True,
            quantity_scale=8,
        ),
        "pass new_attached_risk or clear_attached_risk=True, not both",
        [],
    ),
    "modify empty new risk": (
        lambda: modify_order_to_proto(
            symbol="BTC-USDT",
            symbol_id=1,
            key=ClientOrderId("a"),
            new_attached_risk={},
            quantity_scale=8,
        ),
        "attached_risk requires take_profit and/or a stop leg; "
        "to remove the order's attached risk, pass clear_attached_risk=True",
        [],
    ),
}


@pytest.mark.parametrize(("encode", "message", "paths"), SINGLE.values(), ids=SINGLE.keys())
def test_a_single_request_names_no_item(encode: Any, message: str, paths: Paths) -> None:
    refused = _refusal(encode)
    assert (str(refused), [(v.field_path, v.rule_id) for v in refused.violations]) == (
        message,
        paths,
    )


async def _service_refusal(call: str, **kwargs: Any) -> PolyesterValidationError:
    capture = CaptureUnary(None)
    service = AsyncOrdersService(MagicMock(), _catalogs(), None)
    with (
        patch("polyester.services.orders.unary_auth_decoded", capture),
        pytest.raises(PolyesterValidationError) as refused,
    ):
        await getattr(service, call)(**kwargs)
    assert capture.calls == 0
    return refused.value


@pytest.mark.asyncio
async def test_the_async_client_names_the_item_and_sends_nothing() -> None:
    unknown = {**CREATE, "symbol": "NOPE-X"}
    del unknown["symbol_id"]
    refused = await _service_refusal("batch_create", items=[CREATE, unknown])
    assert _seen(refused) == (
        f"items[1]: Unknown symbol 'NOPE-X'; {UNKNOWN}",
        "ERROR_CODE_UNKNOWN_SYMBOL",
        [],
    )
    past = {**CREATE, "price": "100.0000000001"}
    refused = await _service_refusal("batch_create", items=[CREATE, past])
    assert _seen(refused) == (
        "price supports at most 9 decimal places: 100.0000000001",
        "ERROR_CODE_PRICE_TICK_SIZE",
        [("items[1].limit_gtc.price_ticks", "tick_size")],
    )
    refused = await _service_refusal(
        "batch_replace", items=[REPLACE, {**TARGET, "new_price": "0"}], symbol="BTC-USDT"
    )
    assert _seen(refused) == (
        "new_price must be positive; leave it None to keep the order's price",
        "ERROR_CODE_VALIDATION_ERROR",
        [("items[1].new_price_ticks", "int64.gt")],
    )
    refused = await _service_refusal(
        "batch_replace",
        items=[REPLACE, {**TARGET, "new_attached_risk": {"take_profit": {}}}],
        symbol="BTC-USDT",
    )
    assert _seen(refused) == (
        "take_profit requires trigger_price",
        "ERROR_CODE_TRIGGER_PRICE_INVALID",
        [("items[1].new_attached_risk.take_profit.trigger_price_ticks", "int64.gt")],
    )
    refused = await _service_refusal("batch_cancel", items=[CANCEL, {"key": OrderId(0)}])
    assert _seen(refused) == (
        "items[1]: order_id must be a non-zero ID, not 0",
        "ERROR_CODE_INVALID_ORDER_ID",
        [],
    )


def test_the_sync_client_names_the_item_and_sends_nothing() -> None:
    capture = CaptureUnary(None)
    with (
        patch("polyester.services.orders.unary_auth_decoded", capture),
        Polyester(api_url="http://127.0.0.1:9", hydrate_catalogs=False) as client,
    ):
        client.catalogs.hydrate_spot_config(SPOT)
        refused = _refusal(
            lambda: client.orders.batch_create(items=[{**CREATE, "side": "x"}, CREATE])
        )
        assert _seen(refused) == (
            "side must be 'buy' or 'sell'",
            "ERROR_CODE_INVALID_SIDE",
            [("items[0].side", "defined")],
        )
        refused = _refusal(
            lambda: client.orders.batch_create(items=[CREATE, {**CREATE, "qty": "0.000000001"}])
        )
        assert _seen(refused) == (
            "qty supports at most 8 decimal places: 0.000000001",
            "ERROR_CODE_QTY_STEP_SIZE",
            [("items[1].base_qty_scaled", "step_size")],
        )
        refused = _refusal(
            lambda: client.orders.batch_replace(
                items=[REPLACE, {**TARGET, "new_attached_risk": {}}], symbol="BTC-USDT"
            )
        )
        assert str(refused).startswith("items[1]: new_attached_risk requires take_profit")
        refused = _refusal(
            lambda: client.orders.batch_replace(
                items=[REPLACE, {**TARGET, "new_qty": "0.000000001"}], symbol="BTC-USDT"
            )
        )
        assert _seen(refused) == (
            "new_qty supports at most 8 decimal places: 0.000000001",
            "ERROR_CODE_QTY_STEP_SIZE",
            [("items[1].new_qty_scaled", "step_size")],
        )
        refused = _refusal(lambda: client.orders.batch_cancel(items=[CANCEL, {**CANCEL, "x": 1}]))
        assert _seen(refused) == (
            "items[1]: batch_cancel item has unsupported fields: x",
            None,
            [],
        )
    assert capture.calls == 0


def _with_id(client_order_id: str) -> dict[str, Any]:
    return {**CREATE, "client_order_id": client_order_id}


class _Sent:
    """Answers each batch with one accepted result per item."""

    def __init__(self) -> None:
        self.requests: list[Any] = []

    async def __call__(self, _t: Any, _c: Any, _call: Any, request: Any, decoder: Any) -> Any:
        self.requests.append(request)
        return decoder(batch_create_answer(request))


# A repeated client_order_id is sent: the API rejects the later item alone,
# with CONFLICT_DUPLICATE_CLIENT_ORDER_ID, and places the others.
@pytest.mark.parametrize("ids", [["c1", "c1"], ["c1", "c2", "c1"], ["c0", "c1", "c2", "c1"]])
def test_a_repeated_client_order_id_is_sent(ids: list[str]) -> None:
    proto = batch_create_orders_to_proto(items=[_with_id(i) for i in ids], quantity_scale=8)
    assert [item.client_order_id for item in proto.items] == ids


@pytest.mark.asyncio
async def test_the_async_client_sends_a_repeated_client_order_id() -> None:
    sent = _Sent()
    service = AsyncOrdersService(MagicMock(), _catalogs(), None)
    with patch("polyester.services.orders.unary_auth_decoded", sent):
        await service.batch_create(items=[_with_id("c1"), _with_id("c2"), _with_id("c1")])
    [request] = sent.requests
    assert [item.client_order_id for item in request.items] == ["c1", "c2", "c1"]


def test_the_sync_client_sends_a_repeated_client_order_id() -> None:
    sent = _Sent()
    with (
        patch("polyester.services.orders.unary_auth_decoded", sent),
        Polyester(api_url="http://127.0.0.1:9", hydrate_catalogs=False) as client,
    ):
        client.catalogs.hydrate_spot_config(SPOT)
        client.orders.batch_create(items=[_with_id("c1"), _with_id("c1")])
    [request] = sent.requests
    assert [item.client_order_id for item in request.items] == ["c1", "c1"]
