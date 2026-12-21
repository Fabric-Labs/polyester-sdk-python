"""Market overview and order book subscriptions: their market selection,
callback-only delivery, range filters and a bucket change during a refresh.

- A market overview subscription keeps the ``symbols`` it was created with: a
  later change to the caller's list changes neither its refresh request nor
  its filter.
- With ``on_event`` set and the iterator never read, the subscription keeps
  delivering to the callback: its iterator queue keeps the newest views
  instead of failing. Once the iterator is read, a consumer that falls behind
  fails the subscription, as without a callback.
- ``market_overview.list`` sends the API's range filters.
- A ``set_bucket()`` from ``on_event`` while a refreshed snapshot's view is
  delivered shows its grouped view right after it.
"""

from __future__ import annotations

import asyncio
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from typing import Any
from unittest.mock import AsyncMock, MagicMock

import pytest

from polyester import AsyncPolyester
from polyester.catalogs import CatalogManager
from polyester.errors import PolyesterRealtimeOverflowError, PolyesterValidationError
from polyester.gen.marketoverview.v1 import marketoverview_pb2
from polyester.models.common import OrderbookData
from polyester.models.market import MarketOverviewEntry, MarketOverviewList
from polyester.services.market_overview import AsyncMarketOverviewService
from polyester.types.money import Price
from tests.unit.test_orderbook_nested_set_bucket import CENT, RAW, _bid, _catalog, _servers

PAIRS = {
    "pairs": [
        {"symbol": "BTC-USDT", "symbol_id": 1, "base_quantity_scale": 8},
        {"symbol": "ETH-USDT", "symbol_id": 2, "base_quantity_scale": 8},
    ]
}


def _row(symbol_id: int, version: int) -> MarketOverviewEntry:
    return MarketOverviewEntry(
        symbol_id=symbol_id, last_price=Price.from_ticks(version), version=version
    )


class _Stream:
    """The snapshot engine, reduced to the hooks the service gives it."""

    def __init__(self, **hooks: Any) -> None:
        self.hooks = hooks
        self.failure: BaseException | None = None

    def is_ready(self) -> bool:
        return True

    def _fail_closed(self, exc: BaseException) -> None:
        self.failure = exc

    async def start(self) -> None:
        snapshot = await self.hooks["fetch_snapshot"]()
        self.hooks["apply_snapshot"](snapshot, [])

    async def aclose(self) -> None:
        return None


async def _overview(
    monkeypatch: pytest.MonkeyPatch, **options: Any
) -> tuple[Any, _Stream, AsyncMock]:
    streams: list[_Stream] = []

    def stream(**hooks: Any) -> _Stream:
        streams.append(_Stream(**hooks))
        return streams[-1]

    monkeypatch.setattr(
        "polyester.services.market_overview.AsyncSnapshotThenStreamSubscription", stream
    )
    catalogs = CatalogManager()
    catalogs.hydrate_spot_config(PAIRS)
    service = AsyncMarketOverviewService(MagicMock(), catalogs=catalogs, realtime=MagicMock())
    listed = AsyncMock(return_value=MarketOverviewList(markets=[_row(1, 1)]))
    service.list = listed  # type: ignore[method-assign]
    sub = await service.create_subscription(**options)
    return sub, streams[0], listed


async def test_a_change_to_the_callers_symbols_changes_neither_the_refresh_nor_the_filter(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    symbols = ["BTC-USDT"]
    views: list[list[int]] = []
    sub, stream, listed = await _overview(
        monkeypatch,
        symbols=symbols,
        on_event=lambda rows: views.append([r.symbol_id for r in rows]),
    )
    symbols[0] = "ETH-USDT"
    symbols.append("ETH-USDT")
    await stream.hooks["fetch_snapshot"]()
    assert [call.kwargs["symbols"] for call in listed.await_args_list] == [["BTC-USDT"]] * 2
    # The filter is the subscription's too: ETH-USDT stays out.
    stream.hooks["apply_live_publications"]([_row(2, 5), _row(1, 6)])
    assert views[-1] == [1]
    await sub.aclose()


async def test_a_callback_only_subscription_keeps_delivering(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    views: list[int] = []
    sub, stream, _ = await _overview(
        monkeypatch, on_event=lambda rows: views.append(rows[0].version)
    )
    for version in range(2, 201):
        stream.hooks["apply_live_publications"]([_row(1, version)])
    assert stream.failure is None and sub.last_error is None
    assert views == list(range(1, 201))
    # The iterator, read late, starts at the oldest of the newest 50 views.
    assert (await anext(sub))[0].version == 151
    await sub.aclose()


async def test_once_read_a_consumer_that_falls_behind_fails_the_subscription(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    sub, stream, _ = await _overview(monkeypatch, on_event=lambda rows: None)
    assert (await anext(sub))[0].version == 1
    for version in range(2, 53):
        stream.hooks["apply_live_publications"]([_row(1, version)])
    assert isinstance(stream.failure, PolyesterRealtimeOverflowError)
    await sub.aclose()


async def test_without_a_callback_an_unread_queue_still_fails_the_subscription(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    sub, stream, _ = await _overview(monkeypatch)
    for version in range(2, 52):
        stream.hooks["apply_live_publications"]([_row(1, version)])
    assert isinstance(stream.failure, PolyesterRealtimeOverflowError)
    await sub.aclose()


# --- market_overview.list range filters -----------------------------------------


async def _sent(**filters: Any) -> marketoverview_pb2.ListMarketOverviewRequest:
    sent: list[Any] = []

    async def capture(_transport, _client, _call, request, _decode):
        sent.append(request)
        return MarketOverviewList(markets=[])

    service = AsyncMarketOverviewService(MagicMock(), catalogs=CatalogManager())
    with pytest.MonkeyPatch.context() as patch:
        patch.setattr("polyester.services.market_overview.unary_public_decoded", capture)
        await service.list(**filters)
    (request,) = sent
    return request


async def test_list_sends_the_range_filters() -> None:
    request = await _sent(
        last_price={"min_ticks": 1_000_000_000, "max_ticks": 2_000_000_000},
        change_24h={"min_bps": -500},
        volume_24h={"max_usd_scaled": 1_000_000},
    )
    assert request.HasField("last_price") and request.HasField("change_24h")
    assert (request.last_price.min_ticks, request.last_price.max_ticks) == (
        1_000_000_000,
        2_000_000_000,
    )
    assert request.change_24h.HasField("min_bps") and request.change_24h.min_bps == -500
    assert not request.change_24h.HasField("max_bps")
    assert request.volume_24h.max_usd_scaled == 1_000_000
    assert not request.volume_24h.HasField("min_usd_scaled")


async def test_list_without_range_filters_sends_none() -> None:
    request = await _sent()
    for field in ("last_price", "change_24h", "volume_24h"):
        assert not request.HasField(field)


@pytest.mark.parametrize(
    ("filters", "named"),
    [
        ({"last_price": {"min": 1}}, "last_price"),
        ({"last_price": {"min_ticks": "1"}}, "last_price.min_ticks"),
        ({"change_24h": {"max_bps": True}}, "change_24h.max_bps"),
        ({"change_24h": {"min_bps": 2**31}}, "change_24h.min_bps"),
        ({"volume_24h": {"min_usd_scaled": 2**63}}, "volume_24h.min_usd_scaled"),
        ({"volume_24h": [1, 2]}, "volume_24h"),
    ],
)
async def test_list_refuses_a_range_it_cannot_send(filters: dict[str, Any], named: str) -> None:
    with pytest.raises(PolyesterValidationError, match=named.replace(".", r"\.")):
        await _sent(**filters)


# --- managed order book ----------------------------------------------------------


@asynccontextmanager
async def _orderbook(on_event: Any) -> AsyncIterator[Any]:
    async with _servers() as (api_url, ws_url):
        client = AsyncPolyester(api_url=api_url, ws_url=ws_url, hydrate_catalogs=False)
        _catalog(client)
        try:
            sub = await client.orderbook.create_subscription(
                symbol="DOGE-USDT", depth=20, on_event=on_event
            )
            try:
                yield sub
            finally:
                await sub.aclose()
        finally:
            await client.aclose()


async def test_a_callback_only_order_book_keeps_delivering() -> None:
    seen: list[int] = []
    async with _orderbook(lambda view: seen.append(_bid(view))) as sub:
        for i in range(250):
            sub.set_bucket("0.01" if i % 2 == 0 else None)
        assert sub.last_error is None
        assert len(seen) == 251


async def test_a_set_bucket_from_on_event_during_a_refresh_shows_right_after_its_view() -> None:
    seen: list[int] = []
    holder: dict[str, Any] = {"refreshing": False}

    def on_event(view: OrderbookData) -> None:
        seen.append(_bid(view))
        if holder["refreshing"] and _bid(view) == RAW:
            holder["refreshing"] = False
            holder["sub"].set_bucket("0.01")

    async with _orderbook(on_event) as sub:
        holder["sub"] = sub
        holder["refreshing"] = True
        async with asyncio.timeout(5):
            assert await sub.refresh_snapshot()
        assert seen == [RAW, RAW, CENT]
