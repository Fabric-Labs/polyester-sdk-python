"""A batch item's refusal names the item when its message starts with it.

A refusal raised for item ``i`` is named ``items[i].`` before its message and
its violations' ``field_path``, unless the message or path already starts
with ``items[i].``. A value the caller gave can echo ``items[i].`` anywhere
in a message (a symbol, a field name): that does not name the item, and the
refusal is still named. The SDK's own message that names the item's field
inside its text (``pass items[i].new_attached_risk or ...``) is not named
twice. A batch-level ``symbol`` is the items' market on a batch create, so its
refusal names the item it resolves; on a batch replace it is the request's
own field and names no item.
"""

from __future__ import annotations

from typing import Any
from unittest.mock import MagicMock, patch

import pytest

from polyester import Price
from polyester.catalogs import CatalogManager
from polyester.codecs.orders import batch_item_refusals, batch_replace_orders_to_proto
from polyester.errors import PolyesterValidationError
from polyester.models import BatchReplaceItem, ClientOrderId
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
        ("Unknown symbol 'items[1].X'", "items[1].Unknown symbol 'items[1].X'"),
        ("unsupported fields: items[1].x", "items[1].unsupported fields: items[1].x"),
        ("qty must be positive", "items[1].qty must be positive"),
        ("items[1].qty must be positive", "items[1].qty must be positive"),
        # Another item's index is not this item's.
        ("items[10].qty must be positive", "items[1].items[10].qty must be positive"),
    ],
)
def test_a_message_is_named_unless_it_starts_with_the_item(message: str, named: str) -> None:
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
    assert str(refused) == f"items[1].Unknown symbol 'items[1].X'; {UNKNOWN}"
    assert refused.code == "ERROR_CODE_UNKNOWN_SYMBOL"


@pytest.mark.asyncio
async def test_a_batch_create_item_field_name_echoing_its_item_is_named() -> None:
    refused = await _batch_create_refusal([{**GOOD, "items[0].x": 1}])
    assert str(refused) == "items[0].unsupported create order argument(s): items[0].x"


@pytest.mark.asyncio
@pytest.mark.parametrize("index", [0, 1])
async def test_a_batch_create_level_symbol_names_the_item_it_resolves(index: int) -> None:
    unpriced = {key: value for key, value in GOOD.items() if key != "symbol"}
    items = [GOOD] * index + [unpriced]
    refused = await _batch_create_refusal(items, symbol="NOPE-USDT")
    assert str(refused) == f"items[{index}].Unknown symbol 'NOPE-USDT'; {UNKNOWN}"
    assert refused.code == "ERROR_CODE_UNKNOWN_SYMBOL"


def _batch_replace(items: list[Any]) -> PolyesterValidationError:
    with pytest.raises(PolyesterValidationError) as caught:
        batch_replace_orders_to_proto(items=items, symbol_id=1, symbol="BTC-USDT", quantity_scale=8)
    return caught.value


def test_a_batch_replace_item_field_name_echoing_its_item_is_named() -> None:
    first = {"key": ClientOrderId("cid-0"), "new_price": "1"}
    second = {"key": ClientOrderId("cid-1"), "new_price": "1", "items[1].x": 1}
    refused = _batch_replace([first, second])
    assert str(refused) == "items[1].batch_replace item has unsupported fields: items[1].x"


def test_the_sdks_own_item_field_in_a_message_is_not_named_twice() -> None:
    first = BatchReplaceItem(key=ClientOrderId("cid-0"), new_price=Price.from_ticks(100))
    second = BatchReplaceItem(
        key=ClientOrderId("cid-1"),
        new_attached_risk={"take_profit": {"trigger_price": "110"}},
        clear_attached_risk=True,
    )
    refused = _batch_replace([first, second])
    assert str(refused) == "pass items[1].new_attached_risk or clear_attached_risk=True, not both"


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
