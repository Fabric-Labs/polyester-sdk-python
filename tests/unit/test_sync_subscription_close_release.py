"""A closed sync subscription lets go of its stream's heavy state.

- A stream that fails while iterating, here on a queue overflow, is closed and
  releases its queue, buffered updates and connection, with or without
  ``on_error``, although the error's traceback, kept for the caller, may keep
  the closed subscription object itself.
- A reconnect the stream had not reported when it closed is still reported
  once by ``take_resubscribed()``.
- An ``on_event`` that raises ``asyncio.CancelledError`` ends delivery, and the
  stream is closed as for any other exception.
"""

from __future__ import annotations

import asyncio
import gc
import threading
import time
import weakref
from typing import Any

import pytest
from websockets.asyncio.client import ClientConnection

from polyester import Polyester
from polyester.auth import API_KEY_ID_ENV, API_PRIVATE_KEY_ENV
from polyester.errors import PolyesterRealtimeOverflowError
from polyester.gen.marketdata.v1 import marketdata_pb2
from polyester.models import Candle
from polyester.realtime.client import AsyncSubscription
from polyester.services.orders import AsyncOrdersService
from tests.unit.test_server_unsubscribe import CentrifugoServer, publication

CHANNEL = "public:spot:market:candles:1m:1:proto"
BURST_FROM = 1_000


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
    return publication(point.SerializeToString())


def _burst_payloads_alive() -> int:
    """Decoded candles of the burst that anything still references."""
    alive = 0
    for holder in gc.get_objects():
        for item in gc.get_referents(holder):
            if isinstance(item, Candle) and item.ts_sec >= BURST_FROM:
                alive += 1
    return alive


def _connections() -> list[weakref.ref[ClientConnection]]:
    return [weakref.ref(o) for o in gc.get_objects() if issubclass(type(o), ClientConnection)]


def _released(*refs: weakref.ref[Any]) -> bool:
    for _ in range(20):
        gc.collect()
        if all(ref() is None for ref in refs) and _burst_payloads_alive() == 0:
            return True
        time.sleep(0.02)
    return False


@pytest.mark.parametrize("with_on_error", [True, False], ids=["on_error", "no_on_error"])
async def test_a_stream_failing_while_iterating_releases_its_queue_and_connection(
    with_on_error: bool,
) -> None:
    errors: list[Exception] = []
    delivered = [0]

    def on_event(_candle: Any) -> None:
        delivered[0] += 1

    async with CentrifugoServer() as server:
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
                on_event=on_event,
                on_error=errors.append if with_on_error else None,
                symbol="DOGE-USDT",
            )
            await server.wait_subscribed(CHANNEL)
            assert await asyncio.to_thread(_wait_until, lambda: handle._holder["sub"] is not None)
            queue_ref = weakref.ref(handle._holder["sub"]._queue)
            connections = _connections()
            assert connections, "no realtime connection to watch"
            # More than the stream's queue holds, in one message: it fails
            # with an overflow while the consumer is still iterating.
            await server.push(CHANNEL, b"".join(_candle(BURST_FROM + n) for n in range(1_100)))
            assert await asyncio.to_thread(
                _wait_until, lambda: handle._closing is not None and handle._closing.done()
            ), "the failed stream was not closed"
            assert delivered[0] == 1_000
            if with_on_error:
                assert len(errors) == 1
                assert isinstance(errors[0], PolyesterRealtimeOverflowError)
                # Kept, with its traceback, as the caller may keep it.
                assert errors[0].__traceback__ is not None
            assert await asyncio.to_thread(_released, queue_ref, *connections), (
                "the closed stream's queue, updates or connection are still held"
            )
            if with_on_error:
                await asyncio.to_thread(handle.close)
            else:
                with pytest.raises(PolyesterRealtimeOverflowError) as raised:
                    await asyncio.to_thread(handle.close)
                assert raised.value.__traceback__ is not None
                await asyncio.to_thread(handle.close)
        finally:
            await asyncio.to_thread(client.close)


def _serve(monkeypatch: pytest.MonkeyPatch, make: Any) -> None:
    async def subscribe(self: Any, **kwargs: Any) -> Any:
        return make()

    monkeypatch.setattr(AsyncOrdersService, "subscribe", subscribe)


def test_a_reconnect_not_taken_before_close_is_taken_once_after(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    made: list[weakref.ref[AsyncSubscription[Any]]] = []

    def make() -> AsyncSubscription[Any]:
        sub: AsyncSubscription[Any] = AsyncSubscription(
            queue=asyncio.Queue(), close=asyncio.Event()
        )
        sub._mark_resubscribed()
        made.append(weakref.ref(sub))
        return sub

    _serve(monkeypatch, make)
    client = Polyester(hydrate_catalogs=False)
    try:
        handle = client.orders.subscribe_sync(on_event=lambda _: None)
        assert handle.resubscribed == 1
        handle.close()
        assert handle.take_resubscribed() is True
        assert handle.take_resubscribed() is False
        assert handle.resubscribed == 1
        gc.collect()
        assert made[0]() is None, "the closed stream is still held"
    finally:
        client.close()


def test_a_reconnect_taken_before_close_is_not_taken_again(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    def make() -> AsyncSubscription[Any]:
        sub: AsyncSubscription[Any] = AsyncSubscription(
            queue=asyncio.Queue(), close=asyncio.Event()
        )
        sub._mark_resubscribed()
        return sub

    _serve(monkeypatch, make)
    client = Polyester(hydrate_catalogs=False)
    try:
        handle = client.orders.subscribe_sync(on_event=lambda _: None)
        assert handle.take_resubscribed() is True
        handle.close()
        assert handle.take_resubscribed() is False
    finally:
        client.close()


class Stream:
    """One event ready, then open; records its close."""

    def __init__(self) -> None:
        self.sent = False
        self.closed = threading.Event()

    def __aiter__(self) -> Stream:
        return self

    async def __anext__(self) -> Any:
        if not self.sent:
            self.sent = True
            return "first"
        await asyncio.Event().wait()

    async def aclose(self) -> None:
        self.closed.set()


@pytest.mark.parametrize("with_on_error", [True, False], ids=["on_error", "no_on_error"])
def test_an_on_event_raising_cancelled_error_closes_the_stream(
    monkeypatch: pytest.MonkeyPatch, with_on_error: bool
) -> None:
    box = [Stream()]
    closed = box[0].closed
    stream_ref = weakref.ref(box[0])
    _serve(monkeypatch, box.pop)
    errors: list[Exception] = []

    def on_event(_: Any) -> None:
        raise asyncio.CancelledError

    client = Polyester(hydrate_catalogs=False)
    try:
        handle = client.orders.subscribe_sync(
            on_event=on_event, on_error=errors.append if with_on_error else None
        )
        assert closed.wait(5), "the stream stayed open after on_event was cancelled"
        assert _wait_until(lambda: list(client._active_sync_subscriptions) == [])
        gc.collect()
        assert stream_ref() is None, "the closed stream is still held"
        # Cancellation is not a subscription failure: nothing to report.
        handle.close()
        assert errors == []
    finally:
        client.close()


def test_a_reconnect_taken_while_the_close_hands_it_over_is_not_lost(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    in_handover = threading.Event()
    took = threading.Event()

    class Stream:
        resubscribed = 1

        def __init__(self) -> None:
            self.pending = True

        def __aiter__(self) -> Stream:
            return self

        async def __anext__(self) -> Any:
            await asyncio.Event().wait()

        async def aclose(self) -> None:
            pass

        def take_resubscribed(self) -> bool:
            if not self.pending:
                return False
            self.pending = False
            # The close is taking the reconnect from the stream: hold it here
            # while another thread asks for it.
            in_handover.set()
            took.wait(2)
            return True

    _serve(monkeypatch, Stream)
    client = Polyester(hydrate_catalogs=False)
    try:
        handle = client.orders.subscribe_sync(on_event=lambda _: None)
        closer = threading.Thread(target=handle.close, daemon=True)
        closer.start()
        assert in_handover.wait(5)
        result: list[bool] = []
        taker = threading.Thread(target=lambda: result.append(handle.take_resubscribed()))
        taker.start()
        taker.join(0.3)
        took.set()
        taker.join(5)
        closer.join(5)
        assert result == [True], "a reconnect taken during the close was lost"
        assert handle.take_resubscribed() is False
    finally:
        client.close()
