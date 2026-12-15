"""A batch item's refusal names the item, whatever its message says.

A refusal raised for item ``i`` that names no field reads
``items[i]: <message>``, as the Go SDK names it. A value the caller gave can
echo ``items[i].`` anywhere in a message (a symbol, a field name), and even a
message that starts with ``items[i].`` is named: no message is spared. One
that names a field keeps its message, and its violations' ``field_path``
names the field under the item, unless it already does. A batch-level
``symbol`` is the items' market on a batch create, so its refusal names the
item it resolves; on a batch replace it is the request's own field and names
no item.

A batch cancel item's refusal that names no field (an order ID that is 0 or
no public ID, an unsupported field, the item's own scope or market) is named
``items[i]: `` the same way. One that names a field keeps its message: its
violation's ``field_path`` (``items[i]``, ``items[i].client_order_id``) names
the item. A single cancel, and an item encoded alone, name no item.
"""

from __future__ import annotations

from typing import Any
from unittest.mock import MagicMock, patch

import pytest

from polyester import Price
from polyester.catalogs import CatalogManager
from polyester.codecs.orders import (
    batch_cancel_item_to_proto,
    batch_cancel_orders_to_proto,
    batch_item_refusals,
    batch_replace_orders_to_proto,
)
from polyester.errors import PolyesterValidationError
from polyester.models import BatchReplaceItem, ClientOrderId, OrderId
from polyester.models.trading import OrderFieldViolation
from polyester.services.orders import AsyncOrdersService
from tests.unit.support import CaptureUnary

GOOD: dict[str, Any] = {
    "symbol": "BTC-USDT",
    "side": "buy",
    "order_type": "limit",
    "qty": "0.01",
    "price": "100",
}
UNKNOWN = "call get_spot_config first or pass symbol_id"


def _catalogs() -> CatalogManager:
    catalogs = CatalogManager()
    catalogs.hydrate_spot_config(
        {
            "pairs": [
                {
                    "symbol": "BTC-USDT",
                    "symbol_id": 1,
                    "base_quantity_scale": 8,
                    "quote_quantity_scale": 6,
                }
            ]
        }
    )
    return catalogs


def _named(index: int, refusal: PolyesterValidationError) -> PolyesterValidationError:
    with pytest.raises(PolyesterValidationError) as caught, batch_item_refusals(index, "order."):
        raise refusal
    return caught.value


@pytest.mark.parametrize(
    ("message", "named"),
    [
        ("Unknown symbol 'items[1].X'", "items[1]: Unknown symbol 'items[1].X'"),
        ("unsupported fields: items[1].x", "items[1]: unsupported fields: items[1].x"),
        ("qty must be positive", "items[1]: qty must be positive"),
        ("items[1].qty must be positive", "items[1]: items[1].qty must be positive"),
        ("items[10].qty must be positive", "items[1]: items[10].qty must be positive"),
    ],
)
def test_a_message_naming_no_field_is_named(message: str, named: str) -> None:
    refused = _named(1, PolyesterValidationError(message))
    assert str(refused) == named


@pytest.mark.parametrize(
    ("path", "named"),
    [
        ("order.base_qty_scaled", "items[1].base_qty_scaled"),
        ("items[1].base_qty_scaled", "items[1].base_qty_scaled"),
        ("items[1]", "items[1]"),
        ("note.items[1].x", "items[1].note.items[1].x"),
        ("items[10].x", "items[1].items[10].x"),
    ],
)
def test_a_violation_path_is_named_unless_it_starts_with_the_item(path: str, named: str) -> None:
    violation = OrderFieldViolation(field_path=path, rule_id="rule", message="m")
    refused = _named(1, PolyesterValidationError("m", violations=[violation]))
    assert [v.field_path for v in refused.violations] == [named]


async def _batch_create_refusal(items: list[Any], **kwargs: Any) -> PolyesterValidationError:
    capture = CaptureUnary(None)
    service = AsyncOrdersService(MagicMock(), _catalogs(), None)
    with (
        patch("polyester.services.orders.unary_auth_decoded", capture),
        pytest.raises(PolyesterValidationError) as refused,
    ):
        await service.batch_create(items=items, **kwargs)
    assert capture.calls == 0
    return refused.value


@pytest.mark.asyncio
async def test_a_batch_create_item_symbol_echoing_an_item_is_named() -> None:
    refused = await _batch_create_refusal([GOOD, {**GOOD, "symbol": "items[1].X"}])
    assert str(refused) == f"items[1]: Unknown symbol 'items[1].X'; {UNKNOWN}"
    assert refused.code == "ERROR_CODE_UNKNOWN_SYMBOL"


@pytest.mark.asyncio
async def test_a_batch_create_item_field_name_echoing_its_item_is_named() -> None:
    refused = await _batch_create_refusal([{**GOOD, "items[0].x": 1}])
    assert str(refused) == "items[0]: unsupported create order argument(s): items[0].x"


@pytest.mark.asyncio
@pytest.mark.parametrize("index", [0, 1])
async def test_a_batch_create_level_symbol_names_the_item_it_resolves(index: int) -> None:
    unpriced = {key: value for key, value in GOOD.items() if key != "symbol"}
    items = [GOOD] * index + [unpriced]
    refused = await _batch_create_refusal(items, symbol="NOPE-USDT")
    assert str(refused) == f"items[{index}]: Unknown symbol 'NOPE-USDT'; {UNKNOWN}"
    assert refused.code == "ERROR_CODE_UNKNOWN_SYMBOL"


def _batch_replace(items: list[Any]) -> PolyesterValidationError:
    with pytest.raises(PolyesterValidationError) as caught:
        batch_replace_orders_to_proto(items=items, symbol_id=1, symbol="BTC-USDT", quantity_scale=8)
    return caught.value


def test_a_batch_replace_item_field_name_echoing_its_item_is_named() -> None:
    first = {"key": ClientOrderId("cid-0"), "new_price": "1"}
    second = {"key": ClientOrderId("cid-1"), "new_price": "1", "items[1].x": 1}
    refused = _batch_replace([first, second])
    assert str(refused) == "items[1]: batch_replace item has unsupported fields: items[1].x"


def test_the_sdks_own_message_names_the_field_alone_and_the_item_once() -> None:
    first = BatchReplaceItem(key=ClientOrderId("cid-0"), new_price=Price.from_ticks(100))
    second = BatchReplaceItem(
        key=ClientOrderId("cid-1"),
        new_attached_risk={"take_profit": {"trigger_price": "110"}},
        clear_attached_risk=True,
    )
    refused = _batch_replace([first, second])
    assert str(refused) == "items[1]: pass new_attached_risk or clear_attached_risk=True, not both"


@pytest.mark.asyncio
async def test_a_batch_replace_level_symbol_names_no_item() -> None:
    capture = CaptureUnary(None)
    service = AsyncOrdersService(MagicMock(), _catalogs(), None)
    with (
        patch("polyester.services.orders.unary_auth_decoded", capture),
        pytest.raises(PolyesterValidationError) as refused,
    ):
        await service.batch_replace(
            symbol="NOPE-USDT", items=[{"key": ClientOrderId("cid-0"), "new_price": "1"}]
        )
    assert capture.calls == 0
    assert str(refused.value) == f"Unknown symbol 'NOPE-USDT'; {UNKNOWN}"
    assert refused.value.code == "ERROR_CODE_UNKNOWN_SYMBOL"


_CANCEL_OK = {"key": ClientOrderId("cid-0")}
_ZERO_ID = "order_id must be a non-zero ID, not 0"

# An item refusal that names no field, its code, and its message alone.
_CANCEL_UNNAMED = {
    "order ID 0": ({"key": OrderId(0)}, "ERROR_CODE_INVALID_ORDER_ID", _ZERO_ID),
    "order ID decoding to 0": (
        {"key": OrderId("ord_1")},
        "ERROR_CODE_INVALID_ORDER_ID",
        f"{_ZERO_ID} (ord_1)",
    ),
    "order ID not base58": (
        {"key": OrderId("ord_0OIl")},
        "ERROR_CODE_INVALID_ORDER_ID",
        "order_id must be a public ID, ord_ and base58: '0' is not base58",
    ),
    "order ID without its prefix": (
        {"key": OrderId("2")},
        "ERROR_CODE_INVALID_ORDER_ID",
        "order_id must be a public ID, ord_ and base58, not '2'",
    ),
    "order ID of another kind": (
        {"key": OrderId("trg_2")},
        "ERROR_CODE_INVALID_ORDER_ID",
        "order_id must be a public ID, ord_ and base58, not 'trg_2'",
    ),
    "order ID empty": (
        {"key": OrderId("")},
        "ERROR_CODE_INVALID_ORDER_ID",
        "each batch cancel item requires a non-empty OrderId",
    ),
    "order ID of another type": (
        {"key": OrderId(True)},
        None,
        "order_id must be a public ID, ord_ and base58, or an int",
    ),
    "unsupported field": (
        {"key": ClientOrderId("cid-1"), "bogus": 1},
        None,
        "batch_cancel item has unsupported fields: bogus",
    ),
    "item scope": (
        {"key": ClientOrderId("cid-1"), "sub_account_id": 5},
        None,
        "batch_cancel item scope is unsupported; use the batch-level sub_account_id",
    ),
    "item market out of range": (
        {"key": ClientOrderId("cid-1"), "symbol_id": -1},
        None,
        "each batch cancel item symbol_id -1 is outside 0..4294967295",
    ),
    "key not an OrderKey": (
        {"key": 5},
        None,
        "each batch cancel item requires an OrderKey (OrderId or ClientOrderId)",
    ),
}


def _batch_cancel(items: list[Any]) -> PolyesterValidationError:
    with pytest.raises(PolyesterValidationError) as caught:
        batch_cancel_orders_to_proto(items=items)
    return caught.value


@pytest.mark.parametrize("index", [0, 1])
@pytest.mark.parametrize("case", list(_CANCEL_UNNAMED))
def test_a_batch_cancel_item_refusal_naming_no_field_is_named(case: str, index: int) -> None:
    item, code, message = _CANCEL_UNNAMED[case]
    refused = _batch_cancel([_CANCEL_OK] * index + [item])
    assert type(refused) is PolyesterValidationError
    assert (str(refused), refused.code, refused.violations) == (
        f"items[{index}]: {message}",
        code,
        [],
    )
    # The item's own refusal is the cause.
    assert isinstance(refused.__cause__, PolyesterValidationError)
    assert str(refused.__cause__) == message


# An item refusal that names a field keeps its message; its path names the item.
_CANCEL_FIELD = {
    "no key": (
        {},
        "ERROR_CODE_VALIDATION_ERROR",
        "each batch cancel item requires an OrderKey (OrderId or ClientOrderId)",
        [("items[1]", "batch_cancel_item.key_required")],
    ),
    "blank client order ID": (
        {"key": ClientOrderId("  ")},
        "ERROR_CODE_INVALID_CLIENT_ORDER_ID",
        "each batch cancel item requires a non-empty ClientOrderId",
        [("items[1]", "batch_cancel_item.key_required")],
    ),
    "client order ID characters": (
        {"key": ClientOrderId("a b")},
        "ERROR_CODE_INVALID_CLIENT_ORDER_ID",
        "client_order_id contains invalid characters; allowed: A-Z a-z 0-9 . _ : / -",
        [("items[1].client_order_id", "string.pattern")],
    ),
    "client order ID too long": (
        {"key": ClientOrderId("a" * 40)},
        "ERROR_CODE_INVALID_CLIENT_ORDER_ID",
        "client_order_id must be 1 to 36 characters",
        [("items[1].client_order_id", "string.max_len")],
    ),
}


@pytest.mark.parametrize("case", list(_CANCEL_FIELD))
def test_a_batch_cancel_item_refusal_naming_a_field_keeps_its_message(case: str) -> None:
    item, code, message, violations = _CANCEL_FIELD[case]
    refused = _batch_cancel([_CANCEL_OK, item])
    assert (str(refused), refused.code) == (message, code)
    assert [(v.field_path, v.rule_id) for v in refused.violations] == violations


def test_a_batch_cancel_item_encoded_alone_names_no_item() -> None:
    with pytest.raises(PolyesterValidationError) as caught:
        batch_cancel_item_to_proto({"key": OrderId(0)})
    assert (str(caught.value), caught.value.code) == (_ZERO_ID, "ERROR_CODE_INVALID_ORDER_ID")


@pytest.mark.asyncio
async def test_the_client_names_a_batch_cancel_item_and_sends_nothing() -> None:
    capture = CaptureUnary(None)
    service = AsyncOrdersService(MagicMock(), _catalogs(), None)
    with (
        patch("polyester.services.orders.unary_auth_decoded", capture),
        pytest.raises(PolyesterValidationError) as refused,
    ):
        await service.batch_cancel(items=[_CANCEL_OK, {"key": OrderId(0)}])
    assert capture.calls == 0
    assert (str(refused.value), refused.value.code) == (
        f"items[1]: {_ZERO_ID}",
        "ERROR_CODE_INVALID_ORDER_ID",
    )


@pytest.mark.asyncio
async def test_a_single_cancel_names_no_item() -> None:
    capture = CaptureUnary(None)
    service = AsyncOrdersService(MagicMock(), _catalogs(), None)
    with (
        patch("polyester.services.orders.unary_auth_decoded", capture),
        pytest.raises(PolyesterValidationError) as refused,
    ):
        await service.cancel(key=OrderId(0), symbol="BTC-USDT")
    assert capture.calls == 0
    assert (str(refused.value), refused.value.code) == (_ZERO_ID, "ERROR_CODE_INVALID_ORDER_ID")
