"""Side, status and market filters on open orders, order history and fills.

Each read sends the filters it is given, on its first page and on the page
its ``next_page_token`` continues, and refuses a bad side, status or market
before sending.
"""

from __future__ import annotations

import itertools
from collections.abc import Awaitable, Callable
from typing import Any
from unittest.mock import MagicMock, patch

import pytest

from polyester.catalogs import CatalogManager
from polyester.codecs.refusal_codes import INVALID_SIDE
from polyester.errors import PolyesterCatalogHydrationError, PolyesterValidationError
from polyester.gen.orders.v1 import orders_pb2, orders_read_pb2
from polyester.services.orders import AsyncOrdersService
from polyester.services.trades import AsyncTradesService
from tests.unit.support import CaptureUnary

Read = tuple[CaptureUnary, Callable[..., Awaitable[Any]], str]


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


def _open() -> Read:
    capture = CaptureUnary(orders_read_pb2.GetOpenOrdersResponse(next_page_token="page-2"))
    service = AsyncOrdersService(MagicMock(), _catalogs(), None)
    return capture, service.list_open, "polyester.services.orders"


def _history() -> Read:
    capture = CaptureUnary(orders_read_pb2.GetOrderHistoryResponse(next_page_token="page-2"))
    service = AsyncOrdersService(MagicMock(), _catalogs(), None)
    return capture, service.list_history, "polyester.services.orders"


def _trades() -> Read:
    capture = CaptureUnary(orders_read_pb2.GetUserTradesResponse(next_page_token="page-2"))
    service = AsyncTradesService(MagicMock(), _catalogs(), None)
    return capture, service.list, "polyester.services.trades"


SENT = [
    pytest.param(
        _open,
        {"side": "sell", "symbol_ids": [1, 7]},
        {"side": orders_pb2.SELL, "symbol_id": [1, 7]},
        id="open-ids",
    ),
    pytest.param(
        _open,
        {"symbols": ["BTC-USDT"]},
        {"side": orders_pb2.SIDE_UNSPECIFIED, "symbol_id": [1]},
        id="open-names",
    ),
    pytest.param(
        _history,
        {"side": "BUY", "status": "FILLED", "symbol_ids": [7, 1, 7]},
        {"side": orders_pb2.BUY, "status": orders_read_pb2.FILLED, "symbol_id": [7, 1]},
        id="history-ids",
    ),
    pytest.param(
        _history,
        {"status": "canceled", "symbols": ["BTC-USDT"]},
        {"status": orders_read_pb2.CANCELED, "symbol_id": [1]},
        id="history-names",
    ),
    pytest.param(
        _history,
        {"symbol": "BTC-USDT"},
        {"status": orders_read_pb2.ORDER_STATUS_UNSPECIFIED, "symbol_id": [1]},
        id="history-one-market",
    ),
    pytest.param(_trades, {"side": "sell"}, {"side": orders_pb2.SELL}, id="trades"),
]


@pytest.mark.asyncio
@pytest.mark.parametrize(("read", "filters", "want"), SENT)
async def test_filters_are_sent_on_every_page(read, filters: dict, want: dict) -> None:
    capture, call, module = read()
    with patch(f"{module}.unary_auth_decoded", capture):
        page = await call(**filters)
        first = capture.request
        # The next page: the same filters with the token the first returned.
        await call(**filters, page_token=page.next_page_token)
    assert capture.calls == 2
    assert not first.page_token
    assert capture.request.page_token == "page-2"
    for request in (first, capture.request):
        for field, value in want.items():
            got = getattr(request, field)
            assert (list(got) if field == "symbol_id" else got) == value, field


REFUSED = [
    pytest.param(_open, {"side": "long"}, INVALID_SIDE, id="open-side"),
    pytest.param(_history, {"side": "long"}, INVALID_SIDE, id="history-side"),
    pytest.param(_trades, {"side": "long"}, INVALID_SIDE, id="trades-side"),
    pytest.param(_trades, {"side": ""}, INVALID_SIDE, id="trades-blank-side"),
    pytest.param(_history, {"status": "working"}, None, id="history-status"),
    pytest.param(_open, {"symbol_ids": [1, 0]}, None, id="zero-market"),
    pytest.param(_history, {"symbol_ids": list(range(1, 102))}, None, id="too-many-markets"),
    pytest.param(_open, {"symbols": "BTC-USDT"}, None, id="names-as-a-string"),
    pytest.param(_open, {"symbols": ["BTC-USDT"], "symbol_ids": [1]}, None, id="names-and-ids"),
    pytest.param(
        _history, {"symbol": "BTC-USDT", "symbol_ids": [1]}, None, id="one-market-and-a-list"
    ),
]


@pytest.mark.asyncio
@pytest.mark.parametrize(("read", "filters", "code"), REFUSED)
async def test_bad_filters_are_refused_before_sending(
    read, filters: dict, code: str | None
) -> None:
    capture, call, module = read()
    with (
        patch(f"{module}.unary_auth_decoded", capture),
        pytest.raises(PolyesterValidationError) as error,
    ):
        await call(**filters)
    assert capture.calls == 0
    if code is not None:
        assert error.value.code == code


@pytest.mark.asyncio
async def test_markets_are_read_once_and_stop_at_the_101st_distinct() -> None:
    read = 0

    def endless():
        nonlocal read
        for market in itertools.count(1):
            read += 1
            # Each market twice: repeats are dropped, not counted.
            yield market
            yield market

    capture, call, module = _history()
    with (
        patch(f"{module}.unary_auth_decoded", capture),
        pytest.raises(PolyesterValidationError) as error,
    ):
        await call(symbol_ids=endless())
    assert "at most 100 markets" in str(error.value)
    assert read == 101
    assert capture.calls == 0


class _NoBool:
    """An iterable without a plain truth value, as a numpy array has."""

    def __init__(self, *items: object) -> None:
        self._items = items

    def __iter__(self):
        return iter(self._items)

    def __bool__(self) -> bool:
        raise ValueError("the truth value of an array is ambiguous")


@pytest.mark.asyncio
@pytest.mark.parametrize("read", [_open, _history])
async def test_a_market_list_is_read_by_iteration_never_by_truth_value(read) -> None:
    capture, call, module = read()
    with patch(f"{module}.unary_auth_decoded", capture):
        await call(symbol_ids=_NoBool(1, 7))
        assert list(capture.request.symbol_id) == [1, 7]
        await call(symbols=_NoBool("BTC-USDT"))
        assert list(capture.request.symbol_id) == [1]
        with pytest.raises(PolyesterValidationError):
            await call(symbol_ids=_NoBool(0))
    assert capture.calls == 2


@pytest.mark.asyncio
async def test_an_empty_name_list_sends_no_filter_without_waiting_for_the_catalogs() -> None:
    async def failed_load() -> None:
        raise PolyesterCatalogHydrationError("spot config unavailable")

    capture = CaptureUnary(orders_read_pb2.GetOpenOrdersResponse())
    service = AsyncOrdersService(MagicMock(), _catalogs(), None, wait_for_catalogs=failed_load)
    with patch("polyester.services.orders.unary_auth_decoded", capture):
        await service.list_open(symbols=[])
        assert capture.calls == 1
        assert list(capture.request.symbol_id) == []
        # A name still needs the catalogs.
        with pytest.raises(PolyesterCatalogHydrationError):
            await service.list_open(symbols=["BTC-USDT"])
    assert capture.calls == 1
