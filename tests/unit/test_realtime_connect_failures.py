"""A connection that fails before setup raises its own error.

The worker's cleanup must not replace it: a refused port, a refused upgrade,
a server that does not speak the subprotocol and a reconnect to a server
that went away each surface as themselves, on the async and sync clients.
"""

from __future__ import annotations

import asyncio
import socket
from typing import Any

import pytest
from websockets.asyncio.server import serve

from polyester import Polyester
from polyester.auth import API_KEY_ID_ENV, API_PRIVATE_KEY_ENV
from polyester.errors import PolyesterRealtimeError
from polyester.realtime.client import AsyncRealtimeClient
from tests.unit.test_server_unsubscribe import CentrifugoServer

CHANNEL = "public:spot:trades:1:proto"


def _closed_port() -> int:
    with socket.socket() as sock:
        sock.bind(("127.0.0.1", 0))
        return int(sock.getsockname()[1])


async def test_a_refused_port_raises_connection_refused() -> None:
    realtime = AsyncRealtimeClient(f"ws://127.0.0.1:{_closed_port()}")
    try:
        with pytest.raises(ConnectionRefusedError):
            await asyncio.wait_for(realtime.subscribe_proto(CHANNEL, decode=lambda data: data), 5)
    finally:
        await realtime.aclose()


async def test_a_refused_upgrade_raises_its_answer() -> None:
    def refuse(connection: Any, _request: Any) -> Any:
        return connection.respond(429, "slow down\n")

    async with serve(lambda _ws: None, "127.0.0.1", 0, process_request=refuse) as server:
        port = server.sockets[0].getsockname()[1]
        realtime = AsyncRealtimeClient(f"ws://127.0.0.1:{port}")
        try:
            with pytest.raises(PolyesterRealtimeError, match="HTTP 429") as raised:
                await asyncio.wait_for(
                    realtime.subscribe_proto(CHANNEL, decode=lambda data: data), 5
                )
            assert raised.value.status_code == 429
        finally:
            await realtime.aclose()


async def test_a_server_without_the_subprotocol_raises_that() -> None:
    async def handler(ws: Any) -> None:
        await asyncio.sleep(1)

    async with serve(handler, "127.0.0.1", 0) as server:
        port = server.sockets[0].getsockname()[1]
        realtime = AsyncRealtimeClient(f"ws://127.0.0.1:{port}")
        try:
            with pytest.raises(PolyesterRealtimeError, match="subprotocol"):
                await asyncio.wait_for(
                    realtime.subscribe_proto(CHANNEL, decode=lambda data: data), 5
                )
        finally:
            await realtime.aclose()


async def test_a_reconnect_to_a_server_that_went_away_reports_the_connection_error() -> None:
    reported: list[BaseException] = []
    server = CentrifugoServer()
    await server.__aenter__()
    realtime = AsyncRealtimeClient(server.url)
    try:
        sub = await realtime.subscribe_proto(CHANNEL, decode=lambda data: data)
        sub.set_on_error(reported.append)
        await server.wait_subscribed(CHANNEL)
        # The server goes away: the subscription's reconnects are refused.
        await server.__aexit__(None, None, None)
        # The drop is reported first; the refused reconnect after it.
        for _ in range(400):
            if len(reported) >= 2:
                break
            await asyncio.sleep(0.025)
        assert len(reported) >= 2, f"no reconnect failure was reported: {reported}"
        assert not any(isinstance(error, UnboundLocalError) for error in reported), reported
        assert all(isinstance(error, OSError | PolyesterRealtimeError) for error in reported), (
            reported
        )
    finally:
        await realtime.aclose()


def test_a_sync_subscribe_to_a_refused_port_raises_connection_refused(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.delenv(API_KEY_ID_ENV, raising=False)
    monkeypatch.delenv(API_PRIVATE_KEY_ENV, raising=False)
    client = Polyester(
        api_url="http://127.0.0.1:9",
        ws_url=f"ws://127.0.0.1:{_closed_port()}",
        hydrate_catalogs=False,
    )
    client.catalogs.hydrate_spot_config(
        {"pairs": [{"symbol": "DOGE-USDT", "symbol_id": 1, "base_quantity_scale": 8}]}
    )
    try:
        with pytest.raises(ConnectionRefusedError):
            client.market_data.subscribe_trades_sync(on_event=lambda _: None, symbol="DOGE-USDT")
        assert list(client._active_sync_subscriptions) == []
    finally:
        client.close()
