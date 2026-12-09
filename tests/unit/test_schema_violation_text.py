"""A local refusal of a mistake a request's schema names carries the
violation the server answers for it, text included.

Each row is a refusal made before sending: the SDK's own sentence, which the
exception keeps, and the violation the server's request validation answers.
That violation is the field's path, the rule ID and the rule's message:
protovalidate's for a standard rule (``must be at most 36 characters``,
``must be greater than 0``, ``exactly one field is required in oneof``), or
a custom rule's own ``message`` from the contract. So a local refusal and the
server's answer to the same request carry equal violations.
"""

from __future__ import annotations

from collections.abc import Callable
from typing import Any

import pytest

from polyester.codecs.oco import create_oco_to_proto
from polyester.codecs.orders import (
    batch_cancel_item_to_proto,
    batch_cancel_orders_to_proto,
    batch_replace_orders_to_proto,
    cancel_all_after_to_proto,
    cancel_all_orders_to_proto,
    modify_order_to_proto,
)
from polyester.codecs.triggers import (
    batch_cancel_triggers_to_proto,
    cancel_all_triggers_to_proto,
    create_trigger_to_proto,
    modify_trigger_to_proto,
)
from polyester.errors import PolyesterValidationError
from polyester.models import ClientOrderId
from polyester.pure import polyester as pure

GT0 = "must be greater than 0"
AT_LEAST_1 = "must be at least 1 characters"
AT_MOST_36 = "must be at most 36 characters"
AT_MOST_64 = "must be at most 64 characters"
PATTERN = "does not match regex pattern `^[A-Za-z0-9._:/-]+$`"
# A batch cancel item's client order ID may be empty: its pattern says so.
ITEM_PATTERN = "does not match regex pattern `^[A-Za-z0-9._:/-]*$`"
ONEOF = "exactly one field is required in oneof"
MODIFY_PATCH = "at least one of new_price_ticks, new_qty_scaled, or new_attached_risk must be set"
ITEM_PATCH = "at least one patch field must be set"
ONE_KEY = "exactly one of order_id or client_order_id must be set"
UNIQUE_TARGETS = "each item target must be unique within a batch"
OCO_SHAPE = "oco requires take_profit and exactly one stop leg (stop_loss or trailing_stop)"
TIMEOUT_RANGE = "timeout_sec must be 0 or between 10 and 120"

RID_LENGTH = "request_id must be 1 to 64 characters"
RID_CHARS = "request_id contains invalid characters; allowed: A-Z a-z 0-9 . _ : / -"
CID_LENGTH = "client_order_id must be 1 to 36 characters"
CID_CHARS = "client_order_id contains invalid characters; allowed: A-Z a-z 0-9 . _ : / -"
NEW_CID_CHARS = "new_client_order_id contains invalid characters; allowed: A-Z a-z 0-9 . _ : / -"
KEYLESS = "requires an OrderKey (OrderId or ClientOrderId)"
TP = {"trigger_price": "110"}
SL = {"trigger_price": "90"}
OK_ITEM = {"key": ClientOrderId("c0"), "new_price": "1"}
TYPES = ["stop_loss", "take_profit", "trailing_stop", "twap", "ladder", "pov"]
MARKET = pure.market({"symbol": "BTC-USDT", "symbolId": 1, "baseQuantityScale": 8})


def _modify(**changes: Any) -> Callable[[], Any]:
    kwargs: dict[str, Any] = {
        "symbol": "BTC-USDT",
        "symbol_id": 1,
        "key": ClientOrderId("cid-1"),
        "new_price": "1",
        "quantity_scale": 8,
    }
    kwargs.update(changes)
    return lambda: modify_order_to_proto(**kwargs)


def _replace(items: list[Any], **changes: Any) -> Callable[[], Any]:
    kwargs: dict[str, Any] = {
        "items": items,
        "symbol_id": 1,
        "symbol": "BTC-USDT",
        "quantity_scale": 8,
    }
    kwargs.update(changes)
    return lambda: batch_replace_orders_to_proto(**kwargs)


# name: (call, the SDK's sentence, the server's violation)
ROWS: dict[str, tuple[Callable[[], Any], str, tuple[str, str, str]]] = {
    "modify request_id empty": (
        _modify(request_id=""),
        RID_LENGTH,
        ("request_id", "string.min_len", AT_LEAST_1),
    ),
    "modify request_id too long": (
        _modify(request_id="a" * 65),
        RID_LENGTH,
        ("request_id", "string.max_len", AT_MOST_64),
    ),
    "modify request_id characters": (
        _modify(request_id="a b"),
        RID_CHARS,
        ("request_id", "string.pattern", PATTERN),
    ),
    "modify key too long": (
        _modify(key=ClientOrderId("a" * 37)),
        CID_LENGTH,
        ("client_order_id", "string.max_len", AT_MOST_36),
    ),
    "modify key characters": (
        _modify(key=ClientOrderId("a b")),
        CID_CHARS,
        ("client_order_id", "string.pattern", PATTERN),
    ),
    "modify key blank": (
        _modify(key=ClientOrderId(" ")),
        "modify requires a non-empty ClientOrderId",
        ("client_order_id", "string.min_len", AT_LEAST_1),
    ),
    "modify without a key": (
        _modify(key=None),
        f"modify {KEYLESS}",
        ("key", "required", ONEOF),
    ),
    "modify without a patch": (
        _modify(new_price=None),
        "modify requires new_price, new_qty, new_attached_risk, and/or clear_attached_risk",
        ("", "modify_order.patch_required", MODIFY_PATCH),
    ),
    "modify new_price 0": (
        _modify(new_price="0"),
        "new_price must be positive; leave it None to keep the order's price",
        ("new_price_ticks", "int64.gt", GT0),
    ),
    "modify new_qty 0": (
        _modify(new_price=None, new_qty="0"),
        "new_qty must be positive; leave it None to keep the order's quantity",
        ("new_qty_scaled", "int64.gt", GT0),
    ),
    "modify new_client_order_id characters": (
        _modify(new_client_order_id="a b"),
        NEW_CID_CHARS,
        ("new_client_order_id", "string.pattern", PATTERN),
    ),
    "modify new_client_order_id too long": (
        _modify(new_client_order_id="a" * 37),
        "new_client_order_id must be 1 to 36 characters",
        ("new_client_order_id", "string.max_len", AT_MOST_36),
    ),
    "modify symbol_id 0": (
        _modify(symbol_id=0),
        "modify requires a resolved symbol_id",
        ("symbol_id", "uint32.gt", GT0),
    ),
    "modify oco without a stop leg": (
        _modify(new_price=None, new_attached_risk={"oco": True, "take_profit": TP}),
        OCO_SHAPE,
        ("new_attached_risk", "risk_policy.oco_requires_tp_and_one_stop", OCO_SHAPE),
    ),
    "modify trailing maximum below 0": (
        _modify(
            new_price=None,
            new_attached_risk={
                "trailing_stop": {"trailing_distance_ticks": 5, "limit_price": "-1"}
            },
        ),
        "attached_risk.trailing_stop.limit_price must be positive",
        ("new_attached_risk.trailing_stop.limit_price_ticks", "int64.gt", GT0),
    ),
    "batch_cancel without items": (
        lambda: batch_cancel_orders_to_proto(items=[]),
        "batch_cancel requires at least one item",
        ("items", "repeated.min_items", "must contain at least 1 item(s)"),
    ),
    "batch_cancel item without a key": (
        lambda: batch_cancel_orders_to_proto(items=[{}]),
        f"each batch cancel item {KEYLESS}",
        ("items[0]", "batch_cancel_item.key_required", ONE_KEY),
    ),
    "batch_cancel item key characters": (
        lambda: batch_cancel_orders_to_proto(items=[{"key": ClientOrderId("a b")}]),
        CID_CHARS,
        ("items[0].client_order_id", "string.pattern", ITEM_PATTERN),
    ),
    "batch_cancel item key too long": (
        lambda: batch_cancel_orders_to_proto(items=[{"key": ClientOrderId("a" * 37)}]),
        CID_LENGTH,
        ("items[0].client_order_id", "string.max_len", AT_MOST_36),
    ),
    # One batch cancel item encoded alone names its own fields, by its own
    # rules: its client order ID's pattern lets an empty one through.
    "batch_cancel_item key characters": (
        lambda: batch_cancel_item_to_proto({"key": ClientOrderId("a b")}),
        CID_CHARS,
        ("client_order_id", "string.pattern", ITEM_PATTERN),
    ),
    "batch_cancel_item key too long": (
        lambda: batch_cancel_item_to_proto({"key": ClientOrderId("a" * 37)}),
        CID_LENGTH,
        ("client_order_id", "string.max_len", AT_MOST_36),
    ),
    "batch_cancel_item without a key": (
        lambda: batch_cancel_item_to_proto({}),
        f"each batch cancel item {KEYLESS}",
        ("", "batch_cancel_item.key_required", ONE_KEY),
    ),
    "batch_cancel request_id characters": (
        lambda: batch_cancel_orders_to_proto(items=[{"key": ClientOrderId("c")}], request_id="a b"),
        RID_CHARS,
        ("request_id", "string.pattern", PATTERN),
    ),
    "batch_replace repeated target": (
        _replace([OK_ITEM, OK_ITEM]),
        "items[1] repeats the order key of items[0]; batch_replace targets must be distinct",
        ("", "batch_replace_orders.unique_targets", UNIQUE_TARGETS),
    ),
    "batch_replace without items": (
        _replace([]),
        "batch_replace requires at least one item",
        ("items", "repeated.min_items", "must contain at least 1 item(s)"),
    ),
    "batch_replace item without a patch": (
        _replace([{"key": ClientOrderId("c0")}]),
        "each batch item requires new_price, new_qty, new_attached_risk, "
        "and/or clear_attached_risk",
        ("items[0]", "batch_replace_item.patch_required", ITEM_PATCH),
    ),
    "batch_replace item without a key": (
        _replace([{"new_price": "1"}]),
        f"each batch replace item {KEYLESS}",
        ("items[0].key", "required", ONEOF),
    ),
    "batch_replace item key characters": (
        _replace([{"key": ClientOrderId("a b"), "new_price": "1"}]),
        CID_CHARS,
        ("items[0].client_order_id", "string.pattern", PATTERN),
    ),
    "batch_replace item new_price 0": (
        _replace([{"key": ClientOrderId("c0"), "new_price": "0"}]),
        "new_price must be positive; leave it None to keep the order's price",
        ("items[0].new_price_ticks", "int64.gt", GT0),
    ),
    "batch_replace item new_client_order_id characters": (
        _replace([{"key": ClientOrderId("c0"), "new_price": "1", "new_client_order_id": "a b"}]),
        NEW_CID_CHARS,
        ("items[0].new_client_order_id", "string.pattern", PATTERN),
    ),
    "batch_replace item new_client_order_id too long": (
        _replace([{"key": ClientOrderId("c0"), "new_price": "1", "new_client_order_id": "a" * 37}]),
        "new_client_order_id must be 1 to 36 characters",
        ("items[0].new_client_order_id", "string.max_len", AT_MOST_36),
    ),
    "batch_replace symbol_id 0": (
        _replace([OK_ITEM], symbol_id=0),
        "batch_replace requires a resolved symbol_id",
        ("symbol_id", "uint32.gt", GT0),
    ),
    "cancel_all pair ID 0": (
        lambda: cancel_all_orders_to_proto(symbol_ids=[1, 0]),
        "cancel_all symbol_ids must be positive",
        ("symbol_ids[1]", "uint32.gt", GT0),
    ),
    "cancel_all 101 pair IDs": (
        lambda: cancel_all_orders_to_proto(symbol_ids=list(range(1, 102))),
        "cancel_all accepts at most 100 symbol_ids",
        ("symbol_ids", "repeated.max_items", "must contain no more than 100 item(s)"),
    ),
    "cancel_all request_id empty": (
        lambda: cancel_all_orders_to_proto(request_id=""),
        RID_LENGTH,
        ("request_id", "string.min_len", AT_LEAST_1),
    ),
    "cancel_all_after timeout": (
        lambda: cancel_all_after_to_proto(timeout_sec=5),
        "cancel_all_after timeout_sec must be 0 or between 10 and 120; received 5",
        ("timeout_sec", "cancel_all_after.timeout_range", TIMEOUT_RANGE),
    ),
    "triggers batch_cancel without IDs": (
        lambda: batch_cancel_triggers_to_proto(trigger_ids=[]),
        "batch_cancel requires at least one trigger ID",
        ("trigger_ids", "repeated.min_items", "must contain at least 1 item(s)"),
    ),
    "triggers batch_cancel repeated ID": (
        lambda: batch_cancel_triggers_to_proto(trigger_ids=[5, 5]),
        "trigger_ids[1] repeats trigger ID 5; trigger IDs must be distinct",
        ("trigger_ids", "repeated.unique", "repeated value must contain unique items"),
    ),
    "triggers batch_cancel ID 0": (
        lambda: batch_cancel_triggers_to_proto(trigger_ids=[5, 0]),
        "trigger_ids[1] must be a non-zero ID, not 0",
        ("trigger_ids[1]", "fixed64.gt", GT0),
    ),
    "triggers cancel_all pair ID 0": (
        lambda: cancel_all_triggers_to_proto(symbol_ids=[0]),
        "triggers.cancel_all symbol_ids must be positive",
        ("symbol_ids[0]", "uint32.gt", GT0),
    ),
    "triggers cancel_all six types": (
        lambda: cancel_all_triggers_to_proto(trigger_types=TYPES),
        "trigger_types takes at most 5 distinct types",
        ("trigger_types", "repeated.max_items", "must contain no more than 5 item(s)"),
    ),
    "triggers cancel_all request_id characters": (
        lambda: cancel_all_triggers_to_proto(request_id="a b"),
        RID_CHARS,
        ("request_id", "string.pattern", PATTERN),
    ),
    "triggers modify trigger_id 0": (
        lambda: modify_trigger_to_proto(trigger_id=0, trigger_price="1"),
        "trigger_id must be a non-zero ID, not 0",
        ("trigger_id", "fixed64.gt", GT0),
    ),
    "triggers create symbol_id 0": (
        lambda: create_trigger_to_proto(
            symbol="BTC-USDT",
            symbol_id=0,
            trigger_type="stop_loss",
            side="sell",
            qty="0.01",
            trigger_price="90",
            quantity_scale=8,
        ),
        "create trigger requires a resolved symbol_id",
        ("trigger.symbol_id", "uint32.gt", GT0),
    ),
    "triggers create_oco symbol_id 0": (
        lambda: create_oco_to_proto(
            symbol="BTC-USDT",
            symbol_id=0,
            side="sell",
            qty="0.01",
            take_profit=TP,
            stop_loss=SL,
            quantity_scale=8,
        ),
        "create OCO requires a resolved symbol_id",
        ("oco.symbol_id", "uint32.gt", GT0),
    ),
}


@pytest.mark.parametrize("name", list(ROWS))
def test_a_local_refusal_carries_the_servers_violation(name: str) -> None:
    call, sdk_message, violation = ROWS[name]
    with pytest.raises(PolyesterValidationError) as caught:
        call()
    # The exception keeps the SDK's own sentence...
    assert str(caught.value) == sdk_message
    # ...and the violation is the server's, text included.
    assert [(v.field_path, v.rule_id, v.message) for v in caught.value.violations] == [violation]


# polyester.pure's builders: the same violation on the ValueError.
PURE_ROWS: dict[str, tuple[Callable[[], Any], str, tuple[str, str, str]]] = {
    "modify without a patch": (
        lambda: pure.orders.modify(MARKET, key=pure.ClientOrderId("c")),
        "modify requires new_price, new_qty, new_attached_risk, and/or clear_attached_risk",
        ("", "modify_order.patch_required", MODIFY_PATCH),
    ),
    "modify without a key": (
        lambda: pure.orders.modify(MARKET, key=None, new_price="1"),
        f"modify {KEYLESS}",
        ("key", "required", ONEOF),
    ),
    "modify key too long": (
        lambda: pure.orders.modify(MARKET, key=pure.ClientOrderId("a" * 37), new_price="1"),
        CID_LENGTH,
        ("client_order_id", "string.max_len", AT_MOST_36),
    ),
    "modify key characters": (
        lambda: pure.orders.modify(MARKET, key=pure.ClientOrderId("a b"), new_price="1"),
        CID_CHARS,
        ("client_order_id", "string.pattern", PATTERN),
    ),
    "modify key blank": (
        lambda: pure.orders.modify(MARKET, key=pure.ClientOrderId(" "), new_price="1"),
        "modify requires a non-empty ClientOrderId",
        ("client_order_id", "string.min_len", AT_LEAST_1),
    ),
    "modify new_qty 0": (
        lambda: pure.orders.modify(MARKET, key=pure.ClientOrderId("c"), new_qty="0"),
        "new_qty must be positive; leave it None to keep the order's quantity",
        ("new_qty_scaled", "int64.gt", GT0),
    ),
    "modify new_price 0": (
        lambda: pure.orders.modify(MARKET, key=pure.ClientOrderId("c"), new_price="0"),
        "new_price must be positive; leave it None to keep the order's price",
        ("new_price_ticks", "int64.gt", GT0),
    ),
    "cancel without a key": (
        lambda: pure.orders.cancel(MARKET, key=None),
        f"cancel {KEYLESS}",
        ("", "cancel_order.key_required", ONE_KEY),
    ),
    "cancel key blank": (
        lambda: pure.orders.cancel(MARKET, key=pure.ClientOrderId(" ")),
        "cancel requires a non-empty ClientOrderId",
        ("", "cancel_order.key_required", ONE_KEY),
    ),
    "triggers cancel trigger_id 0": (
        lambda: pure.triggers.cancel(trigger_id=0),
        "trigger_id must be a non-zero ID, not 0",
        ("trigger_id", "fixed64.gt", GT0),
    ),
    "triggers modify trigger_id 0": (
        lambda: pure.triggers.modify(trigger_id=0, trigger_price="5"),
        "trigger_id must be a non-zero ID, not 0",
        ("trigger_id", "fixed64.gt", GT0),
    ),
}


@pytest.mark.parametrize("name", list(PURE_ROWS))
def test_the_single_file_builders_carry_the_servers_violation(name: str) -> None:
    call, sdk_message, violation = PURE_ROWS[name]
    with pytest.raises(ValueError) as caught:
        call()
    assert str(caught.value) == sdk_message
    found = caught.value.violations  # type: ignore[attr-defined]
    assert [(v["field_path"], v["rule_id"], v["message"]) for v in found] == [violation]
