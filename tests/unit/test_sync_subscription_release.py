"""The sync client lets go of a subscription once its close has finished.

``Polyester`` keeps each open subscription, and each one still closing, so
that its own close can shut them down. Once a subscription's close finishes,
the client holds no reference to it: a long-lived client that opens and closes
streams does not keep every closed handle, its stream and any updates left in
it until the client closes. A close that failed is kept until a caller has
seen its failure, so ``Polyester.close()`` still reports one nobody waited for.
"""

from __future__ import annotations

import asyncio
import gc
import inspect
import threading
import time
import weakref
from typing import Any

import pytest

from polyester import Polyester
from polyester.auth import API_KEY_ID_ENV, API_PRIVATE_KEY_ENV
from polyester.services.orders import AsyncOrdersService
from tests.unit.test_server_unsubscribe import CentrifugoServer
from tests.unit.test_sync_client_surface import _subscribe_methods


@pytest.fixture(autouse=True)
def _no_credentials(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.delenv(API_KEY_ID_ENV, raising=False)
    monkeypatch.delenv(API_PRIVATE_KEY_ENV, raising=False)


def _held(client: Polyester) -> list[Any]:
    return list(client._active_sync_subscriptions)


def _collected(*refs: weakref.ref[Any], timeout: float = 5) -> bool:
    # The realtime client may still be finishing a stream's unsubscribe on its
    # loop: collect until the references are gone, within the timeout.
    deadline = time.monotonic() + timeout
    while True:
        gc.collect()
        if all(ref() is None for ref in refs):
            return True
        if time.monotonic() > deadline:
            return False
        time.sleep(0.01)


class Stream:
    """An open stream with nothing to deliver."""

    def __init__(self, *, close_gate: threading.Event | None = None) -> None:
        self.close_gate = close_gate
        self.closed = threading.Event()

    def __aiter__(self) -> Stream:
        return self

    async def __anext__(self) -> Any:
        await asyncio.Event().wait()

    async def aclose(self) -> None:
        if self.close_gate is not None:
            while not self.close_gate.is_set():
                await asyncio.sleep(0.005)
        self.closed.set()


@pytest.mark.parametrize("kind", ["trades", "candles"])
async def test_market_streams_closed_one_after_another_are_not_kept(kind: str) -> None:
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
        subscribe = getattr(client.market_data, f"subscribe_{kind}_sync")
        try:
            refs: list[weakref.ref[Any]] = []
            for _ in range(3):
                handle = await asyncio.to_thread(
                    subscribe, on_event=lambda _: None, symbol="DOGE-USDT"
                )
                assert _held(client) == [handle]
                refs.append(weakref.ref(handle))
                refs.append(weakref.ref(handle._holder["sub"]))
                await asyncio.to_thread(handle.close)
                del handle
                assert _held(client) == []
            assert await asyncio.to_thread(_collected, *refs), "a closed stream is still held"
        finally:
            await asyncio.to_thread(client.close)


def _required(method: Any) -> dict[str, Any]:
    params = inspect.signature(method).parameters.values()
    empty = inspect.Parameter.empty
    return {p.name: "1" for p in params if p.default is empty and p.name != "self"}


def test_every_sync_subscription_kind_is_let_go_after_its_close(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    client = Polyester(api_url="http://127.0.0.1:9", hydrate_catalogs=False)
    try:
        methods = list(_subscribe_methods(client))
        assert len(methods) == 21
        for label, view, method_name, method in methods:
            stream = Stream()

            async def subscribe(*_args: Any, _stream: Stream = stream, **_kwargs: Any) -> Stream:
                return _stream

            monkeypatch.setattr(view._service, method.__sync_subscribes__, subscribe)
            kwargs = _required(method)
            kwargs.pop("on_event")
            handle = getattr(view, method_name)(on_event=lambda _: None, **kwargs)
            assert _held(client) == [handle], label
            ref = weakref.ref(handle)
            handle.close()
            assert stream.closed.is_set(), label
            assert _held(client) == [], label
            del handle
            assert _collected(ref), f"{label}: the closed handle is still held"
    finally:
        client.close()


def _serve(monkeypatch: pytest.MonkeyPatch, *streams: Stream) -> None:
    pending = iter(streams)

    async def subscribe(self: Any, **kwargs: Any) -> Stream:
        return next(pending)

    monkeypatch.setattr(AsyncOrdersService, "subscribe", subscribe)


def _wait_until(condition: Any, timeout: float = 5) -> bool:
    deadline = time.monotonic() + timeout
    while time.monotonic() < deadline:
        if condition():
            return True
        time.sleep(0.005)
    return condition()


def test_a_close_from_a_callback_is_let_go_once_it_finishes(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    gate = threading.Event()
    ready = threading.Event()

    class OneEvent(Stream):
        sent = False

        async def __anext__(self) -> Any:
            # One event, once the test holds the handle the callback closes.
            while not ready.is_set():
                await asyncio.sleep(0.005)
            if not self.sent:
                self.sent = True
                return "first"
            await asyncio.Event().wait()

    stream = OneEvent(close_gate=gate)
    _serve(monkeypatch, stream)
    returned = threading.Event()
    holder: dict[str, Any] = {}

    def on_event(_: Any) -> None:
        holder["sub"].close()
        returned.set()

    client = Polyester(hydrate_catalogs=False)
    try:
        holder["sub"] = client.orders.subscribe_sync(on_event=on_event)
        ref = weakref.ref(holder["sub"])
        ready.set()
        assert returned.wait(5), "the callback's close did not return"
        # Still closing: the client keeps it for its own close.
        assert _held(client) == [holder["sub"]]
        del holder["sub"]
        gate.set()
        assert stream.closed.wait(5)
        assert _wait_until(lambda: _held(client) == []), "the finished close is still held"
        assert _collected(ref), "the closed handle is still held"
    finally:
        client.close()


def test_a_close_in_flight_from_another_thread_is_kept_until_it_finishes(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    gate = threading.Event()
    stream = Stream(close_gate=gate)
    _serve(monkeypatch, stream)
    client = Polyester(hydrate_catalogs=False)
    try:
        handle = client.orders.subscribe_sync(on_event=lambda _: None)
        closer = threading.Thread(target=handle.close, daemon=True)
        closer.start()
        time.sleep(0.1)
        assert closer.is_alive()
        assert _held(client) == [handle]
        gate.set()
        closer.join(5)
        assert not closer.is_alive()
        assert _held(client) == []
    finally:
        client.close()


def test_a_failed_close_is_let_go_once_a_caller_has_seen_its_failure(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    failure = RuntimeError("aclose-proof")

    class Failing(Stream):
        async def aclose(self) -> None:
            self.closed.set()
            raise failure

    stream = Failing()
    _serve(monkeypatch, stream)
    client = Polyester(hydrate_catalogs=False)
    try:
        handle = client.orders.subscribe_sync(on_event=lambda _: None)
        with pytest.raises(RuntimeError, match="aclose-proof"):
            handle.close()
        assert _held(client) == []
        handle.close()
    finally:
        client.close()
