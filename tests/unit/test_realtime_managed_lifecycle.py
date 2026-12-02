"""Managed (snapshot-then-stream) subscriptions through their whole lifecycle.

- A sync order book ``set_bucket()`` made before the subscription is set up
  is applied once it is, with or without ``on_error``.
- A managed subscription that fails, such as on a queue overflow, is reported
  once by the sync handle: to ``on_error``, or raised by the next ``close()``.
- Closing the client closes its managed subscriptions: their readers end and
  they stop, with no reconnect and no ``on_error`` after the close, and the
  client holds none that has closed.
"""

from __future__ import annotations

import asyncio
import gc
import threading
import time
import weakref
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from typing import Any

import pytest

from polyester import AsyncPolyester, Polyester
from polyester.errors import PolyesterRealtimeOverflowError
from polyester.gen.marketoverview.v1 import marketoverview_pb2
from polyester.gen.orderbook.v1 import orderbook_pb2
from polyester.gen.polyester.type.v1 import depth_tier_pb2
from polyester.models.common import OrderbookData
from tests.hardening_support import (
    HttpScript,
    MockHttpServer,
    ParsedRequest,
    connect_proto_response,
)
from tests.unit.test_server_unsubscribe import CentrifugoServer

BID = 71_600_000
# The bid read raw and by the "0.01" bucket.
RAW, CENT = BID, 70_000_000


def _bid(view: OrderbookData) -> int:
    return view.bids[0].price.ticks


class Snapshots:
    """Answers order book and market overview snapshots, once ``released``."""

    def __init__(self) -> None:
        self.released = asyncio.Event()
        self.released.set()
        self.requests = 0

    async def handle(self, request: ParsedRequest) -> HttpScript:
        self.requests += 1
        await self.released.wait()
        if "MarketOverview" in request.path:
            return connect_proto_response(
                marketoverview_pb2.ListMarketOverviewResponse().SerializeToString()
            )
        response = orderbook_pb2.GetOrderBookResponse(
            symbol_id=1, book_seq=1, available=True, depth=depth_tier_pb2.DEPTH_20
        )
        response.bids.add(price_ticks=BID, qty_scaled=1)
        response.asks.add(price_ticks=71_700_000, qty_scaled=4)
        return connect_proto_response(response.SerializeToString())


@asynccontextmanager
async def _servers() -> AsyncIterator[tuple[Snapshots, str, CentrifugoServer]]:
    snapshots = Snapshots()
    async with CentrifugoServer() as ws:
        http = await MockHttpServer.spawn(snapshots.handle)
        try:
            yield snapshots, http.base_url, ws
        finally:
            await http.aclose()


def _catalog(client: AsyncPolyester | Polyester) -> None:
    client.catalogs.hydrate_spot_config(
        {"pairs": [{"symbol": "DOGE-USDT", "symbol_id": 1, "base_quantity_scale": 8}]}
    )


def _wait_until(condition: Any, timeout: float = 5) -> bool:
    deadline = time.monotonic() + timeout
    while time.monotonic() < deadline:
        if condition():
            return True
        time.sleep(0.005)
    return condition()


# ---------------------------------------------------------------------------
# 1. A bucket requested before setup completes
# ---------------------------------------------------------------------------


@pytest.mark.parametrize("with_on_error", [True, False], ids=["on_error", "no_on_error"])
async def test_a_sync_set_bucket_before_setup_is_applied(with_on_error: bool) -> None:
    async with _servers() as (snapshots, api_url, ws):
        # The snapshot is held until the bucket was requested: with on_error,
        # subscribe_sync returns before setup, so the request comes first.
        if with_on_error:
            snapshots.released.clear()
        client = Polyester(api_url=api_url, ws_url=ws.url, hydrate_catalogs=False)
        _catalog(client)
        seen: list[int] = []
        errors: list[Exception] = []
        try:
            handle = await asyncio.to_thread(
                client.orderbook.subscribe_sync,
                symbol="DOGE-USDT",
                depth=20,
                on_event=lambda view: seen.append(_bid(view)),
                on_error=errors.append if with_on_error else None,
            )
            await asyncio.to_thread(handle.set_bucket, "0.01")
            snapshots.released.set()
            assert await asyncio.to_thread(_wait_until, lambda: CENT in seen), (
                f"the bucket requested before setup was dropped: {seen}"
            )
            assert seen[-1] == CENT
            assert errors == []
            await asyncio.to_thread(handle.close)
        finally:
            await asyncio.to_thread(client.close)


# ---------------------------------------------------------------------------
# 2. A managed subscription that fails is reported once
# ---------------------------------------------------------------------------


@pytest.mark.parametrize("with_on_error", [True, False], ids=["on_error", "no_on_error"])
async def test_a_sync_orderbook_overflow_is_reported_once(with_on_error: bool) -> None:
    async with _servers() as (_snapshots, api_url, ws):
        client = Polyester(api_url=api_url, ws_url=ws.url, hydrate_catalogs=False)
        _catalog(client)
        errors: list[Exception] = []
        holder: dict[str, Any] = {}
        flooded = threading.Event()

        def on_event(_view: OrderbookData) -> None:
            handle = holder.get("handle")
            if handle is None or flooded.is_set():
                return
            flooded.set()
            # Each change queues a view before the reader runs again: more
            # than the subscription's queue holds.
            for n in range(250):
                handle.set_bucket("0.01" if n % 2 == 0 else None)

        try:
            ready = threading.Event()

            def subscribe() -> Any:
                handle = client.orderbook.subscribe_sync(
                    symbol="DOGE-USDT",
                    depth=20,
                    on_event=on_event,
                    on_error=errors.append if with_on_error else None,
                )
                holder["handle"] = handle
                ready.set()
                # Trigger the flood once the handle is known.
                handle.set_bucket(None)
                return handle

            handle = await asyncio.to_thread(subscribe)
            assert await asyncio.to_thread(flooded.wait, 5)
            assert await asyncio.to_thread(
                _wait_until, lambda: handle._closing is not None and handle._closing.done()
            ), "the overflowed subscription was not closed"
            if with_on_error:
                assert await asyncio.to_thread(_wait_until, lambda: errors != [])
                await asyncio.sleep(0.1)
                assert len(errors) == 1, errors
                assert isinstance(errors[0], PolyesterRealtimeOverflowError)
                await asyncio.to_thread(handle.close)
                assert list(client._active_sync_subscriptions) == []
            else:
                assert list(client._active_sync_subscriptions) == [handle]
                with pytest.raises(PolyesterRealtimeOverflowError):
                    await asyncio.to_thread(handle.close)
                assert list(client._active_sync_subscriptions) == []
                await asyncio.to_thread(handle.close)
        finally:
            await asyncio.to_thread(client.close)


# ---------------------------------------------------------------------------
# 3. Closing the client closes its managed subscriptions
# ---------------------------------------------------------------------------


async def _orderbook(client: AsyncPolyester, errors: list[Exception]) -> Any:
    return await client.orderbook.create_subscription(
        symbol="DOGE-USDT", depth=20, on_error=errors.append
    )


async def _overview(client: AsyncPolyester, errors: list[Exception]) -> Any:
    return await client.market_overview.create_subscription(on_error=errors.append)


MANAGED = {"orderbook": _orderbook, "market_overview": _overview}


@pytest.mark.parametrize("kind", list(MANAGED))
async def test_client_aclose_stops_its_managed_subscriptions(kind: str) -> None:
    async with _servers() as (_snapshots, api_url, ws):
        client = AsyncPolyester(api_url=api_url, ws_url=ws.url, hydrate_catalogs=False)
        _catalog(client)
        errors: list[Exception] = []
        sub = await MANAGED[kind](client, errors)
        await anext(sub)
        reader = asyncio.create_task(anext(sub))
        await asyncio.sleep(0)
        await client.aclose()
        # The reader ends and the subscription has stopped: nothing is left
        # to reconnect or report.
        with pytest.raises(StopAsyncIteration):
            await asyncio.wait_for(reader, 5)
        assert sub._stream._runner_task.done(), "the subscription is still running"
        assert sub._stream.is_disposed()
        assert errors == []
        await sub.aclose()
        assert errors == []
        assert sub.last_error is None


async def test_sync_close_leaves_no_managed_subscription_retrying() -> None:
    async with _servers() as (_snapshots, api_url, ws):
        client = Polyester(api_url=api_url, ws_url=ws.url, hydrate_catalogs=False)
        _catalog(client)
        errors: list[Exception] = []
        views = threading.Event()
        handle = await asyncio.to_thread(
            client.orderbook.subscribe_sync,
            symbol="DOGE-USDT",
            depth=20,
            on_event=lambda _view: views.set(),
            on_error=errors.append,
        )
        assert await asyncio.to_thread(views.wait, 5)
        await asyncio.to_thread(client.close)
        assert errors == []
        await asyncio.to_thread(handle.close)


@pytest.mark.parametrize("kind", list(MANAGED))
async def test_closed_managed_subscriptions_are_not_kept_by_the_client(kind: str) -> None:
    async with _servers() as (_snapshots, api_url, ws):
        client = AsyncPolyester(api_url=api_url, ws_url=ws.url, hydrate_catalogs=False)
        _catalog(client)
        errors: list[Exception] = []
        try:
            refs = []
            for _ in range(3):
                sub = await MANAGED[kind](client, errors)
                refs.append(weakref.ref(sub._stream))
                await sub.aclose()
                del sub
            for _ in range(50):
                gc.collect()
                if all(ref() is None for ref in refs):
                    break
                await asyncio.sleep(0.02)
            assert all(ref() is None for ref in refs), "a closed subscription is still held"
            assert not client.realtime._managed
            assert errors == []
        finally:
            await client.aclose()
