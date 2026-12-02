"""A managed subscribe that races the client's close ends.

An order book or Market Overview subscription being set up when
``AsyncPolyester.aclose()`` runs raises ``PolyesterRealtimeError`` at once,
wherever its setup is: before its first step, waiting for the connect or
subscribe reply, or fetching its first snapshot. Nothing is reported to
``on_error`` for the client's own close, and no worker is left running.
"""

from __future__ import annotations

import asyncio
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from typing import Any

import pytest
from websockets.asyncio.server import serve

from polyester import AsyncPolyester
from polyester.errors import PolyesterRealtimeError
from polyester.gen.marketoverview.v1 import marketoverview_pb2
from polyester.gen.orderbook.v1 import orderbook_pb2
from polyester.gen.polyester.type.v1 import depth_tier_pb2
from polyester.realtime.client import CENTRIFUGO_PROTOBUF_SUBPROTOCOL
from tests.hardening_support import (
    HttpScript,
    MockHttpServer,
    ParsedRequest,
    connect_proto_response,
)
from tests.unit.test_server_unsubscribe import ACK_CONNECT, ACK_SUBSCRIBE


class Fixture:
    """A Centrifugo server and a snapshot API, each able to stall one step."""

    def __init__(self, stall: str | None) -> None:
        self.stall = stall
        self.reached = asyncio.Event()
        self.release = asyncio.Event()

    async def _hold(self, step: str) -> None:
        if self.stall == step:
            self.reached.set()
            await self.release.wait()

    async def ws(self, conn: Any) -> None:
        try:
            await conn.recv()
            await self._hold("connect")
            await conn.send(ACK_CONNECT)
            await conn.recv()
            await self._hold("subscribe")
            await conn.send(ACK_SUBSCRIBE)
            await conn.wait_closed()
        except Exception:
            return

    async def http(self, request: ParsedRequest) -> HttpScript:
        await self._hold("snapshot")
        if "MarketOverview" in request.path:
            return connect_proto_response(
                marketoverview_pb2.ListMarketOverviewResponse().SerializeToString()
            )
        response = orderbook_pb2.GetOrderBookResponse(
            symbol_id=1, book_seq=1, available=True, depth=depth_tier_pb2.DEPTH_20
        )
        response.bids.add(price_ticks=71_600_000, qty_scaled=1)
        return connect_proto_response(response.SerializeToString())


@asynccontextmanager
async def _client(stall: str | None) -> AsyncIterator[tuple[Fixture, AsyncPolyester]]:
    fixture = Fixture(stall)
    async with serve(
        fixture.ws, "127.0.0.1", 0, subprotocols=[CENTRIFUGO_PROTOBUF_SUBPROTOCOL]
    ) as ws_server:
        http = await MockHttpServer.spawn(fixture.http)
        port = ws_server.sockets[0].getsockname()[1]
        client = AsyncPolyester(
            api_url=http.base_url, ws_url=f"ws://127.0.0.1:{port}", hydrate_catalogs=False
        )
        client.catalogs.hydrate_spot_config(
            {"pairs": [{"symbol": "DOGE-USDT", "symbol_id": 1, "base_quantity_scale": 8}]}
        )
        try:
            yield fixture, client
        finally:
            fixture.release.set()
            await client.aclose()
            await http.aclose()


def _subscribe(client: AsyncPolyester, kind: str, errors: list[Exception]) -> Any:
    if kind == "orderbook":
        return client.orderbook.create_subscription(
            symbol="DOGE-USDT", depth=20, on_error=errors.append
        )
    return client.market_overview.create_subscription(on_error=errors.append)


def _workers() -> list[asyncio.Task[Any]]:
    return [
        task
        for task in asyncio.all_tasks()
        if not task.done() and "_run_ws_loop" in task.get_coro().__qualname__
    ]


@pytest.mark.parametrize("stall", [None, "connect", "subscribe", "snapshot"])
@pytest.mark.parametrize("kind", ["orderbook", "market_overview"])
async def test_a_managed_subscribe_racing_the_close_raises(kind: str, stall: str | None) -> None:
    async with _client(stall) as (fixture, client):
        errors: list[Exception] = []
        subscribing = asyncio.create_task(_subscribe(client, kind, errors))
        if stall is None:
            # One step in, then the close.
            await asyncio.sleep(0)
        else:
            await asyncio.wait_for(fixture.reached.wait(), 5)
        await client.aclose()
        with pytest.raises(PolyesterRealtimeError, match="closed"):
            await asyncio.wait_for(subscribing, 5)
        await asyncio.sleep(0)
        assert _workers() == [], "a managed subscription's worker is still running"
        assert errors == [], "the client's own close was reported"
