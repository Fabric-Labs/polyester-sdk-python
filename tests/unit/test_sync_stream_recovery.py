"""A sync subscription passes a Centrifugo stream's recovery to ``on_event``,
and a close while it reconnects ends it with no error.

``on_event`` receives the same events as the async subscription: each
``Publication``, ``Disconnected`` right after the last publication before a
drop, and ``Resumed`` once it is back, after the publications it recovered.
"""

from __future__ import annotations

import asyncio
import time
from typing import Any

import pytest

from polyester import Polyester
from polyester.auth import API_KEY_ID_ENV, API_PRIVATE_KEY_ENV
from polyester.gen.marketdata.v1 import marketdata_pb2
from polyester.realtime import Disconnected, Publication, Resumed
from tests.unit.test_realtime_stream_recovery import HistoryServer

CHANNEL = "public:spot:market:candles:1m:1:proto"


@pytest.fixture(autouse=True)
def _no_credentials(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.delenv(API_KEY_ID_ENV, raising=False)
    monkeypatch.delenv(API_PRIVATE_KEY_ENV, raising=False)


def _wait_until(condition: Any, timeout: float = 10) -> bool:
    deadline = time.monotonic() + timeout
    while time.monotonic() < deadline:
        if condition():
            return True
        time.sleep(0.005)
    return condition()


def _candle(ts_sec: int) -> bytes:
    point = marketdata_pb2.CandlePoint(ts_sec=ts_sec, open=2, high=2, low=2, close=2, volume=1)
    return point.SerializeToString()


def _describe(event: object) -> object:
    match event:
        case Publication(candle):
            return candle.ts_sec
        case Disconnected():
            return "disconnected"
        case Resumed(recovered=True):
            return "recovered"
        case Resumed(recovered=False):
            return "gap"
    raise AssertionError(f"unexpected {event!r}")


@pytest.mark.parametrize("closer", ["handle", "client"])
async def test_sync_subscription_reports_recovery_and_closes_cleanly_while_reconnecting(
    closer: str,
) -> None:
    events: list[object] = []
    errors: list[Exception] = []
    async with HistoryServer() as server:
        server.keep_history(CHANNEL, "e1")
        client = Polyester(api_url="http://127.0.0.1:9", ws_url=server.url, hydrate_catalogs=False)
        client.catalogs.hydrate_spot_config(
            {
                "pairs": [
                    {
                        "symbol": "DOGE-USDT",
                        "symbol_id": 1,
                        "base_asset": "DOGE",
                        "base_quantity_scale": 8,
                    }
                ],
                "assets": [{"asset": "DOGE", "market_data_volume_scale": 8}],
            }
        )
        try:
            handle = await asyncio.to_thread(
                client.market_data.subscribe_candles_sync,
                on_event=events.append,
                on_error=errors.append,
                symbol="DOGE-USDT",
            )
            await server.wait_subscribed(CHANNEL)
            await server.publish(CHANNEL, _candle(60))
            assert await asyncio.to_thread(_wait_until, lambda: len(events) == 1)

            # A drop the server recovers: the missed candle, then the marker.
            await server.drop(CHANNEL)
            await server.publish(CHANNEL, _candle(120))
            assert await asyncio.to_thread(_wait_until, lambda: len(events) == 4)

            # A drop whose reconnect is never confirmed: close while it waits
            # for the connect reply.
            connects = server.connects
            server.silent = True
            await server.drop(CHANNEL)
            assert await asyncio.to_thread(
                _wait_until, lambda: len(events) == 5 and server.connects > connects
            )
            if closer == "handle":
                await asyncio.to_thread(handle.close)
            else:
                await asyncio.to_thread(client.close)

            assert [_describe(event) for event in events] == [
                60,
                "disconnected",
                120,
                "recovered",
                "disconnected",
            ]
            assert errors == []
        finally:
            await asyncio.to_thread(client.close)
