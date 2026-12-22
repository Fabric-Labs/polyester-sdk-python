"""A sync subscription whose ``on_event`` raises is closed by the SDK.

Delivery stops with the callback, so the SDK closes the stream at once, as
``close()`` would: it stops buffering publications, and the stream and its
queue are released before any ``close()``. With ``on_error`` the exception is
delivered to it once, the client lets go of the subscription, and a later
``close()`` does nothing. Without ``on_error`` the exception is the
subscription's failure: the next ``close()`` or ``Polyester.close()`` raises it
once, and until then the client keeps only the handle that reports it.
"""

from __future__ import annotations

import asyncio
import contextlib
import gc
import inspect
import threading
import time
import weakref
from typing import Any

import pytest

from polyester import Polyester
from polyester.auth import API_KEY_ID_ENV, API_PRIVATE_KEY_ENV
from polyester.gen.marketdata.v1 import marketdata_pb2
from tests.unit.test_realtime_batch_publications import publication_frame
from tests.unit.test_server_unsubscribe import CentrifugoServer
from tests.unit.test_sync_client_surface import _subscribe_methods


@pytest.fixture(autouse=True)
def _no_credentials(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.delenv(API_KEY_ID_ENV, raising=False)
    monkeypatch.delenv(API_PRIVATE_KEY_ENV, raising=False)


def _held(client: Polyester) -> list[Any]:
    return list(client._active_sync_subscriptions)


def _collected(*refs: weakref.ref[Any], timeout: float = 5) -> bool:
    deadline = time.monotonic() + timeout
    while True:
        gc.collect()
        if all(ref() is None for ref in refs):
            return True
        if time.monotonic() > deadline:
            return False
        time.sleep(0.01)


def _wait_until(condition: Any, timeout: float = 5) -> bool:
    deadline = time.monotonic() + timeout
    while time.monotonic() < deadline:
        if condition():
            return True
        time.sleep(0.005)
    return condition()


def _publications(sub: Any) -> int:
    """Publications buffered in ``sub``, not counting its end markers."""
    return sum(item is not None for item in list(sub._queue._queue))


def _candle(ts_sec: int) -> bytes:
    return marketdata_pb2.CandlePoint(
        ts_sec=ts_sec,
        open=2_000_000_000,
        high=2_000_000_000,
        low=2_000_000_000,
        close=2_000_000_000,
        volume=10_000_000,
    ).SerializeToString()


def _trade(match_id: int) -> bytes:
    return marketdata_pb2.MarketTradeBatch(
        events=[
            marketdata_pb2.MarketTrade(
                symbol_id=1,
                first_trade_id=match_id,
                last_trade_id=match_id,
                aggressor_side=marketdata_pb2.MarketTrade.BUY,
                price_ticks=2_000_000_000,
                qty_scaled=100_000_000,
            )
        ]
    ).SerializeToString()


KINDS = {
    "candles": ("subscribe_candles_sync", "public:spot:market:candles:1m:1:proto", _candle),
    "trades": ("subscribe_trades_sync", "public:spot:market:trades:1:proto", _trade),
}


@pytest.mark.parametrize("with_on_error", [True, False], ids=["on_error", "no_on_error"])
@pytest.mark.parametrize("kind", list(KINDS))
async def test_a_failing_callback_closes_the_market_stream(kind: str, with_on_error: bool) -> None:
    method, channel, payload = KINDS[kind]
    failure = RuntimeError("on_event-proof")
    delivered: list[Any] = []
    errors: list[Exception] = []

    def on_event(event: Any) -> None:
        delivered.append(event)
        raise failure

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
                getattr(client.market_data, method),
                on_event=on_event,
                on_error=errors.append if with_on_error else None,
                symbol="DOGE-USDT",
            )
            await server.wait_subscribed(channel)
            # With on_error, setup finishes on the client loop after the call.
            assert await asyncio.to_thread(_wait_until, lambda: handle._holder["sub"] is not None)
            sub = handle._holder["sub"]
            refs = (weakref.ref(sub), weakref.ref(sub._queue))
            # The first publication fails the callback; the rest would be buffered.
            await server.push(channel, b"".join(publication_frame(payload(n)) for n in range(1, 6)))
            # The SDK's own close, started by the failed callback, has finished.
            assert await asyncio.to_thread(
                _wait_until, lambda: handle._closing is not None and handle._closing.done()
            ), "the stream was not closed after its callback failed"
            assert not sub.is_alive
            queued = _publications(sub)
            for n in range(6, 16):
                with contextlib.suppress(Exception):
                    await server.push(channel, publication_frame(payload(n)))
            await asyncio.sleep(0.2)
            assert _publications(sub) == queued, "the closed stream kept buffering"
            del sub
            # Released at once: before any close(), the stream and its queue
            # with the publications in it are gone.
            assert await asyncio.to_thread(_collected, *refs), "the stream or its queue is held"
            assert len(delivered) == 1
            if with_on_error:
                assert errors == [failure]
                assert _held(client) == []
                await asyncio.to_thread(handle.close)
            else:
                # Kept only to report the failure, once.
                assert _held(client) == [handle]
                with pytest.raises(RuntimeError, match="on_event-proof"):
                    await asyncio.to_thread(handle.close)
                assert _held(client) == []
                await asyncio.to_thread(handle.close)
            assert len(delivered) == 1
        finally:
            await asyncio.to_thread(client.close)


class Stream:
    """``events`` ready at once, then open; records its close."""

    def __init__(self, events: list[Any]) -> None:
        self.events = list(events)
        self.closed = threading.Event()

    def __aiter__(self) -> Stream:
        return self

    async def __anext__(self) -> Any:
        if self.events:
            return self.events.pop(0)
        await asyncio.Event().wait()

    async def aclose(self) -> None:
        self.closed.set()


def _required(method: Any) -> dict[str, Any]:
    params = inspect.signature(method).parameters.values()
    empty = inspect.Parameter.empty
    return {p.name: "1" for p in params if p.default is empty and p.name != "self"}


@pytest.mark.parametrize("with_on_error", [True, False], ids=["on_error", "no_on_error"])
def test_every_sync_subscription_kind_closes_when_its_callback_fails(
    monkeypatch: pytest.MonkeyPatch, with_on_error: bool
) -> None:
    client = Polyester(api_url="http://127.0.0.1:9", hydrate_catalogs=False)
    try:
        methods = list(_subscribe_methods(client))
        assert len(methods) == 22
        for label, view, method_name, method in methods:
            failure = RuntimeError(f"{label}-proof")
            stream = Stream(["first", "second", "third"])
            stream_ref = weakref.ref(stream)
            delivered: list[Any] = []
            errors: list[Exception] = []

            # Handed over, not kept: the stub must not hold the stream.
            box = [stream]

            async def subscribe(*_args: Any, _box: list[Stream] = box, **_kwargs: Any) -> Stream:
                return _box.pop()

            def on_event(
                event: Any, _delivered: list[Any] = delivered, _failure: Exception = failure
            ) -> None:
                _delivered.append(event)
                raise _failure

            monkeypatch.setattr(view._service, method.__sync_subscribes__, subscribe)
            kwargs = _required(method)
            kwargs.pop("on_event")
            handle = getattr(view, method_name)(
                on_event=on_event, on_error=errors.append if with_on_error else None, **kwargs
            )
            # The callback may fail before the call returns: a handle closed
            # before the client holds it is still let go.
            closed = stream.closed
            del stream
            assert closed.wait(5), f"{label}: the stream stayed open after its callback failed"
            assert _collected(stream_ref), f"{label}: the closed stream is still held"
            assert delivered == ["first"], label
            if with_on_error:
                assert errors == [failure], label
                assert _wait_until(lambda: _held(client) == []), label
                handle.close()
            else:
                assert _held(client) == [handle], label
                with pytest.raises(RuntimeError, match="-proof"):
                    handle.close()
                assert _held(client) == [], label
                handle.close()
    finally:
        client.close()


def test_client_close_reports_a_failed_callback_once(monkeypatch: pytest.MonkeyPatch) -> None:
    from polyester.services.orders import AsyncOrdersService

    failure = RuntimeError("on_event-proof")
    stream = Stream(["first"])

    async def subscribe(self: Any, **kwargs: Any) -> Stream:
        return stream

    def on_event(_: Any) -> None:
        raise failure

    monkeypatch.setattr(AsyncOrdersService, "subscribe", subscribe)
    client = Polyester(hydrate_catalogs=False)
    handle = client.orders.subscribe_sync(on_event=on_event)
    assert stream.closed.wait(5), "the stream stayed open after its callback failed"
    with pytest.raises(RuntimeError, match="on_event-proof"):
        client.close()
    assert not client._loop_thread.is_alive()
    handle.close()
