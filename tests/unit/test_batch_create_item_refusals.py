"""A batch create item refused before sending is named under its index.

The contract's ``FieldViolation.field_path`` names a ``BatchCreateOrdersRequest``
item's field as ``items[i].<field>``: the item is the ``OrderIntent`` itself,
where a single order's is ``order.``. The SDK's refusal of an item reads the
same way, as ``orders.batch_replace`` and the Go SDK name an item: one that
names a field keeps its message and has ``items[i].`` in place of ``order.``
in each violation's ``field_path``; one that names no field reads
``items[i]: <message>``. The item's own class and code are kept. A refusal of
the whole request names no item.
"""

from __future__ import annotations

from typing import Any
from unittest.mock import MagicMock, patch

import pytest

from polyester.catalogs import CatalogManager
from polyester.codecs.orders import batch_create_orders_to_proto
from polyester.errors import PolyesterValidationError
from polyester.services.orders import AsyncOrdersService
from tests.unit.support import CaptureUnary, batch_create_answer

GOOD: dict[str, Any] = {
    "symbol": "BTC-USDT",
    "side": "buy",
    "order_type": "limit",
    "qty": "0.01",
    "price": "100",
}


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


class _Answer:
    """A capture that answers each batch with one accepted result per item."""

    def __init__(self) -> None:
        self.calls = 0

    async def __call__(self, _t: Any, _c: Any, _call: Any, request: Any, decoder: Any) -> Any:
        self.calls += 1
        return decoder(batch_create_answer(request))


async def _refused(items: list[Any], **kwargs: Any) -> PolyesterValidationError:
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
@pytest.mark.parametrize(
    ("bad", "message", "code", "paths"),
    [
        (
            {"qty": "0.000000001"},
            "qty supports at most 8 decimal places: 0.000000001",
            "ERROR_CODE_QTY_STEP_SIZE",
            ["items[1].base_qty_scaled"],
        ),
        (
            {"price": "100.0000000001"},
            "price supports at most 9 decimal places: 100.0000000001",
            "ERROR_CODE_PRICE_TICK_SIZE",
            ["items[1].limit_gtc.price_ticks"],
        ),
        (
            {"tif": "ioc", "price": "100.0000000001"},
            "price supports at most 9 decimal places: 100.0000000001",
            "ERROR_CODE_PRICE_TICK_SIZE",
            ["items[1].limit_ioc.price_ticks"],
        ),
        (
            {"attached_risk": {"take_profit": {"trigger_price": "120.0000000001"}}},
            "take_profit.trigger_price supports at most 9 decimal places: 120.0000000001",
            "ERROR_CODE_PRICE_TICK_SIZE",
            ["items[1].attached_risk.take_profit.trigger_price_ticks"],
        ),
        (
            {"price": "0"},
            "price must be positive",
            "ERROR_CODE_BAD_PRICE",
            ["items[1].limit_gtc.price_ticks"],
        ),
        (
            {"order_type": "market", "price": None, "market_client_ref_price": "-1"},
            "items[1]: market_client_ref_price must be positive",
            "ERROR_CODE_BAD_PRICE",
            [],
        ),
        (
            {"order_type": "market", "price": None, "market_client_ref_price": "0"},
            "items[1]: market_client_ref_price must be positive",
            "ERROR_CODE_BAD_PRICE",
            [],
        ),
        (
            {"side": "sideways"},
            "items[1]: side must be 'buy' or 'sell'",
            "ERROR_CODE_INVALID_SIDE",
            [],
        ),
        ({"symbol": "ETH-USDT"}, None, "ERROR_CODE_UNKNOWN_SYMBOL", []),
    ],
)
async def test_an_item_refusal_names_the_item(
    bad: dict[str, Any], message: str | None, code: str | None, paths: list[str]
) -> None:
    refused = await _refused([GOOD, {**GOOD, **bad}, GOOD])
    if message is None:
        assert str(refused).startswith("items[1]: ")
    else:
        assert str(refused) == message
    assert refused.code == code
    assert [v.field_path for v in refused.violations] == paths
    # The item's own refusal is the cause, with the single order's path.
    cause = refused.__cause__
    assert isinstance(cause, PolyesterValidationError)
    # A refusal that names a field keeps its message; one that names none
    # names the item before it.
    assert str(refused) == (str(cause) if paths else "items[1]: " + str(cause))
    assert [v.field_path for v in cause.violations] == [
        path.replace("items[1].", "order.", 1) for path in paths
    ]


class _Refusal(PolyesterValidationError):
    """A refusal subclass, to show the item's own class is kept."""


@pytest.mark.asyncio
async def test_the_item_refusal_keeps_its_class_and_code() -> None:
    own = _Refusal("qty is refused", code="ERROR_CODE_BAD_QTY")
    with patch("polyester.services.orders.normalize_create_order_request", side_effect=own):
        refused = await _refused([{**GOOD}])
    assert type(refused) is _Refusal
    assert (str(refused), refused.code, refused.__cause__) == (
        "items[0]: qty is refused",
        "ERROR_CODE_BAD_QTY",
        own,
    )
    refused = await _refused([{**GOOD, "qty": "0.000000001"}])
    [violation] = refused.violations
    assert (violation.field_path, violation.rule_id) == ("items[0].base_qty_scaled", "step_size")


@pytest.mark.asyncio
async def test_an_item_with_its_own_scope_is_named() -> None:
    item = {**GOOD, "symbol_id": 1}
    refused = batch_create_refusal(items=[item, {**item, "sub_account_id": 5}])
    assert str(refused) == (
        "items[1]: batch_create item scope is unsupported; use the batch-level sub_account_id"
    )


def batch_create_refusal(**kwargs: Any) -> PolyesterValidationError:
    with pytest.raises(PolyesterValidationError) as refused:
        batch_create_orders_to_proto(quantity_scale=8, **kwargs)
    return refused.value


@pytest.mark.asyncio
@pytest.mark.parametrize(
    ("items", "kwargs", "message"),
    [
        ([], {}, "batch_create requires at least one item"),
        (
            [{**GOOD, "client_order_id": "a"}, {**GOOD, "client_order_id": "a"}],
            {},
            "batch_create has duplicate client_order_id 'a'",
        ),
        ([GOOD], {"request_id": " padded "}, None),
    ],
)
async def test_a_refusal_of_the_whole_request_names_no_item(
    items: list[Any], kwargs: dict[str, Any], message: str | None
) -> None:
    refused = await _refused(items, **kwargs)
    assert "items[" not in str(refused)
    if message is not None:
        assert str(refused) == message


@pytest.mark.asyncio
async def test_valid_items_are_sent_as_before() -> None:
    capture = _Answer()
    service = AsyncOrdersService(MagicMock(), _catalogs(), None)
    with patch("polyester.services.orders.unary_auth_decoded", capture):
        result = await service.batch_create(items=[GOOD, {**GOOD, "side": "sell"}])
    assert capture.calls == 1
    assert [item.status for item in result.results] == ["accepted", "accepted"]
