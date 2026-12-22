"""An ``on_event`` that raises ``asyncio.CancelledError`` fails its Market
Overview or order book subscription as any other exception does.

The callback is a plain call, so the error is its own, such as ``result()`` of
a cancelled future, never a cancellation of the subscription: it is reported
to ``on_error`` and ``last_error``, ``on_close`` runs and readers end.
"""

from __future__ import annotations

import asyncio
from collections.abc import AsyncIterator, Awaitable, Callable
from contextlib import asynccontextmanager
from typing import Any

import pytest

from polyester import AsyncPolyester
from polyester.errors import PolyesterRealtimeError
from polyester.gen.marketoverview.v1 import marketoverview_pb2
from polyester.gen.orderbook.v1 import orderbook_pb2
from polyester.gen.polyester.type.v1 import depth_tier_pb2
from tests.hardening_support import (
    HttpScript,
    MockHttpServer,
    ParsedRequest,
    connect_proto_response,
)
from tests.unit.test_realtime_stream_recovery import HistoryServer

PRICE = 71_600_000


def _overview_live() -> bytes:
    row = marketoverview_pb2.MarketOverview(symbol_id=1, last_price_ticks=PRICE, version=2)
    return marketoverview_pb2.MarketOverviewBatch(markets=[row]).SerializeToString()


def _overview_snapshot() -> bytes:
    row = marketoverview_pb2.MarketOverview(symbol_id=1, last_price_ticks=PRICE, version=1)
    return marketoverview_pb2.ListMarketOverviewResponse(markets=[row]).SerializeToString()


def _book_snapshot() -> bytes:
    response = orderbook_pb2.GetOrderBookResponse(
        symbol_id=1, book_seq=1, available=True, depth=depth_tier_pb2.DEPTH_20
    )
    response.bids.add(price_ticks=PRICE, qty_scaled=1)
    return response.SerializeToString()


async def _answer(request: ParsedRequest) -> HttpScript:
    overview = "ListMarketOverview" in request.path
    return connect_proto_response(_overview_snapshot() if overview else _book_snapshot())


Subscribe = Callable[..., Awaitable[Any]]


@asynccontextmanager
async def _client() -> AsyncIterator[tuple[AsyncPolyester, HistoryServer]]:
    async with HistoryServer() as ws:
        http = await MockHttpServer.spawn(_answer)
        client = AsyncPolyester(api_url=http.base_url, ws_url=ws.url, hydrate_catalogs=False)
        client.catalogs.hydrate_spot_config(
            {"pairs": [{"symbol": "DOGE-USDT", "symbol_id": 1, "base_quantity_scale": 8}]}
        )
        try:
            yield client, ws
        finally:
            await client.aclose()
            await http.aclose()


def _cancelled_result() -> None:
    future: asyncio.Future[None] = asyncio.get_running_loop().create_future()
    future.cancel()
    future.result()


def _runtime_error() -> None:
    raise RuntimeError("callback")


@pytest.mark.parametrize(
    ("fail", "text"),
    [(_cancelled_result, "CancelledError"), (_runtime_error, "callback")],
    ids=["cancelled_error", "runtime_error"],
)
async def test_a_live_update_whose_callback_fails_is_reported_and_closes(
    fail: Callable[[], None], text: str
) -> None:
    views: list[Any] = []
    errors: list[Exception] = []
    log: list[str] = []

    def on_event(view: Any) -> None:
        views.append(view)
        if len(views) == 2:
            fail()

    channel = "public:spot:market_overview:updates:proto"
    async with _client() as (client, ws):
        ws.keep_history(channel, "e1")
        sub = await client.market_overview.create_subscription(
            on_event=on_event,
            on_error=errors.append,
            on_open=lambda: log.append("open"),
            on_close=lambda: log.append("close"),
        )
        assert len(views) == 1 and errors == []
        await ws.publish(channel, _overview_live())
        async with asyncio.timeout(5):
            while not errors:
                await asyncio.sleep(0.005)
            # The iterator yields the view queued before the failure, then ends.
            assert len([view async for view in sub]) == 1

        assert [str(error) for error in errors] == [
            f"apply_live_publications callback failed: {text}"
        ]
        assert isinstance(errors[0], PolyesterRealtimeError)
        assert sub.last_error is errors[0]
        assert log == ["open", "close"]
        # A failed subscription does not claim to be live again.
        assert await sub.refresh_snapshot() is False
        assert len(views) == 2
        await sub.aclose()


@pytest.mark.parametrize("stream", ["market_overview", "orderbook"])
async def test_a_first_view_whose_callback_raises_cancelled_error_fails_the_subscribe(
    stream: str,
) -> None:
    errors: list[Exception] = []
    async with _client() as (client, _ws):
        subscribe: Subscribe = (
            client.market_overview.create_subscription
            if stream == "market_overview"
            else lambda **hooks: client.orderbook.create_subscription(
                symbol="DOGE-USDT", depth=20, **hooks
            )
        )
        async with asyncio.timeout(5):
            with pytest.raises(PolyesterRealtimeError) as raised:
                await subscribe(on_event=lambda _view: _cancelled_result(), on_error=errors.append)
        assert str(raised.value) == "apply_snapshot callback failed: CancelledError"
        assert errors == [raised.value]
        task = asyncio.current_task()
        assert task is not None and task.cancelling() == 0
