"""An order's settlement legs, read across execution pages, are kept once by
their full leg key ``(tx_id, account_code, is_debit)``.

A match whose fills span pages repeats its legs on each page; the repeat is
the same leg and is kept once. Two legs that share a ``tx_id`` but differ in
``is_debit`` or ``account_code`` are different legs and are both kept.
"""

from __future__ import annotations

from typing import Any
from unittest.mock import AsyncMock

import pytest

from polyester.models import OrderId
from polyester.models.trading import GetOrderResult, Order, OrderTransfer, UserTrade
from polyester.services.orders import wait_for_order_trades_complete
from polyester.types.money import Quantity

TRADING = 1
FUNDING = 2


def _leg(tx_id: str, account_code: int, is_debit: bool, amount: str = "1") -> OrderTransfer:
    return OrderTransfer(
        match_id="5",
        symbol_id=1,
        asset_id=2,
        amount_e18=amount,
        is_debit=is_debit,
        account_code=account_code,
        tx_id=tx_id,
    )


def _key(leg: OrderTransfer) -> tuple[str, int, bool]:
    return leg.tx_id, leg.account_code, leg.is_debit


async def _walk(pages: dict[str | None, GetOrderResult]) -> GetOrderResult:
    async def fake_get(**kwargs: Any) -> GetOrderResult:
        return pages[kwargs.get("page_token")]

    orders = AsyncMock()
    orders.get = AsyncMock(side_effect=fake_get)
    return await wait_for_order_trades_complete(
        orders, key=OrderId(11), timeout=2.0, poll_interval=0.01
    )


def _order() -> Order:
    return Order(
        order_id="11", symbol_id=1, status="filled", cum_qty=Quantity.from_scaled(2, scale=6)
    )


@pytest.mark.asyncio
async def test_legs_sharing_a_tx_id_are_kept_when_their_leg_keys_differ() -> None:
    first = _leg("7", TRADING, True)
    pages = {
        None: GetOrderResult(
            order=_order(),
            trades=[UserTrade(symbol_id=1, qty=Quantity.from_scaled(1, scale=6))],
            transfers=[first],
            next_page_token="page-2",
        ),
        "page-2": GetOrderResult(
            order=_order(),
            trades=[UserTrade(symbol_id=1, qty=Quantity.from_scaled(1, scale=6))],
            transfers=[
                # The same leg repeated by the next page: kept once.
                _leg("7", TRADING, True),
                # Same tx_id, the other side: a different leg.
                _leg("7", TRADING, False),
                # Same tx_id and side, another account bucket: a different leg.
                _leg("7", FUNDING, True),
                # No tx_id: never merged.
                _leg("", TRADING, True),
            ],
        ),
    }
    result = await _walk(pages)
    assert [_key(leg) for leg in result.transfers] == [
        ("7", TRADING, True),
        ("7", TRADING, False),
        ("7", FUNDING, True),
        ("", TRADING, True),
    ]
    assert result.transfers[0] is first


@pytest.mark.asyncio
async def test_legs_within_one_page_are_all_kept() -> None:
    legs = [_leg("7", TRADING, True), _leg("7", TRADING, True)]
    pages = {
        None: GetOrderResult(
            order=_order(),
            trades=[UserTrade(symbol_id=1, qty=Quantity.from_scaled(2, scale=6))],
            transfers=legs,
        )
    }
    result = await _walk(pages)
    assert result.transfers == legs
