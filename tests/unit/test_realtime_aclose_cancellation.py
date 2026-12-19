"""A close cancelled while it closes a live subscription raises in its caller.

``CancelledError`` for ``task.cancel()``, ``TimeoutError`` under
``asyncio.timeout``. Either way the close runs to its end first: every
subscription, its WebSocket and the token HTTP client are closed, those after
the one the cancel hit included.
"""

from __future__ import annotations

import asyncio
from typing import Any

import pytest
from websockets.asyncio.client import ClientConnection
from websockets.protocol import State

from polyester import AsyncPolyester
from polyester.errors import PolyesterError
from polyester.market_overview.subscription import MarketOverviewSubscription
from polyester.orderbook.subscription import OrderbookSubscription
from polyester.realtime.client import AsyncRealtimeClient, AsyncSubscription
from polyester.realtime.private_orders import PrivateOrderStream
from polyester.realtime.snapshot_then_stream import AsyncSnapshotThenStreamSubscription
from tests.unit.test_server_unsubscribe import CentrifugoServer

CHANNELS = ("public:spot:trades:1:proto", "public:spot:trades:2:proto")
SLOW_CLOSE = 0.4


class _Transport:
    def __init__(self) -> None:
        self.closed = False

    async def aclose(self) -> None:
        self.closed = True


@pytest.fixture
def slow_ws_close(monkeypatch) -> list[ClientConnection]:
    """Every WebSocket takes ``SLOW_CLOSE`` seconds to close; each one closed is listed."""
    closing: list[ClientConnection] = []
    close = ClientConnection.close

    async def slow_close(self: ClientConnection, *args: Any, **kwargs: Any) -> None:
        closing.append(self)
        await asyncio.sleep(SLOW_CLOSE)
        await close(self, *args, **kwargs)

    monkeypatch.setattr(ClientConnection, "close", slow_close)
    return closing


async def _live(
    realtime: AsyncRealtimeClient, server: CentrifugoServer
) -> list[tuple[AsyncSubscription[Any], asyncio.Task[None]]]:
    subs = []
    for channel in CHANNELS:
        sub = await realtime.subscribe_proto(channel, decode=lambda data: data)
        await server.wait_subscribed(channel)
        assert sub._task is not None
        subs.append((sub, sub._task))
    return subs


def _assert_closed(
    subs: list[tuple[AsyncSubscription[Any], asyncio.Task[None]]],
    closing: list[ClientConnection],
    transport: _Transport,
) -> None:
    for sub, worker in subs:
        assert not sub.is_alive
        assert worker.done()
    assert len(closing) == len(subs)
    assert all(ws.state is State.CLOSED for ws in closing)
    assert transport.closed


async def test_a_close_under_a_timeout_raises_timeout_error_once_all_is_closed(
    slow_ws_close,
) -> None:
    async with CentrifugoServer() as server:
        realtime = AsyncRealtimeClient(server.url)
        transport = realtime._http_transport = _Transport()  # type: ignore[assignment]
        subs = await _live(realtime, server)

        with pytest.raises(TimeoutError):
            async with asyncio.timeout(0.05):
                await realtime.aclose()

        assert asyncio.current_task().cancelling() == 0  # type: ignore[union-attr]
        _assert_closed(subs, slow_ws_close, transport)


async def test_a_cancelled_close_raises_cancelled_error_once_all_is_closed(slow_ws_close) -> None:
    async with CentrifugoServer() as server:
        realtime = AsyncRealtimeClient(server.url)
        transport = realtime._http_transport = _Transport()  # type: ignore[assignment]
        subs = await _live(realtime, server)

        closing = asyncio.create_task(realtime.aclose())
        await asyncio.sleep(0.05)
        assert slow_ws_close, "the cancel lands while the first WebSocket closes"
        closing.cancel()
        with pytest.raises(asyncio.CancelledError):
            await closing
        assert closing.cancelled()

        _assert_closed(subs, slow_ws_close, transport)


async def test_a_close_not_cancelled_returns(slow_ws_close) -> None:
    async with CentrifugoServer() as server:
        realtime = AsyncRealtimeClient(server.url)
        transport = realtime._http_transport = _Transport()  # type: ignore[assignment]
        subs = await _live(realtime, server)

        assert await realtime.aclose() is None

        _assert_closed(subs, slow_ws_close, transport)


async def test_leaving_the_client_under_a_timeout_raises_timeout_error_and_closes(
    slow_ws_close,
) -> None:
    async with CentrifugoServer() as server:
        client = AsyncPolyester(hydrate_catalogs=False, ws_url=server.url)
        transport = client.realtime._http_transport = _Transport()  # type: ignore[assignment]
        subs = await _live(client.realtime, server)

        with pytest.raises(TimeoutError):
            async with asyncio.timeout(0.05), client:
                pass

        _assert_closed(subs, slow_ws_close, transport)
        assert client._transport.closed
        with pytest.raises(PolyesterError, match="client is closed"):
            await client.market_data.get_spot_config()


async def test_a_close_cancelled_in_a_managed_stream_still_closes_the_rest(
    slow_ws_close,
) -> None:
    class SlowManaged:
        closed = False

        async def _close_for_client(self) -> None:
            await asyncio.sleep(SLOW_CLOSE)
            self.closed = True

    async with CentrifugoServer() as server:
        realtime = AsyncRealtimeClient(server.url)
        transport = realtime._http_transport = _Transport()  # type: ignore[assignment]
        subs = await _live(realtime, server)
        managed = SlowManaged()
        realtime._managed.add(managed)

        closing = asyncio.create_task(realtime.aclose())
        await asyncio.sleep(0.05)
        assert not slow_ws_close, "the cancel lands while the managed stream closes"
        closing.cancel()
        with pytest.raises(asyncio.CancelledError):
            await closing

        # The managed stream's own close was cut short by the cancel; every
        # subscription after it was closed all the same.
        assert not managed.closed
        _assert_closed(subs, slow_ws_close, transport)


async def test_a_cancelled_private_order_stream_close_waits_for_its_tasks() -> None:
    async def token(*_args: object) -> str:
        return "token"

    stream = PrivateOrderStream(
        url="ws://127.0.0.1:9", fetch_connect_token=token, fetch_subscribe_token=token
    )

    async def slow_to_stop() -> None:
        try:
            await asyncio.sleep(30)
        except asyncio.CancelledError:
            await asyncio.sleep(SLOW_CLOSE)
            raise

    worker = asyncio.create_task(slow_to_stop())
    stream._tasks.add(worker)
    await asyncio.sleep(0)

    with pytest.raises(TimeoutError):
        async with asyncio.timeout(0.05):
            await stream.aclose()
    assert worker.done()


async def _managed(
    realtime: AsyncRealtimeClient, server: CentrifugoServer
) -> AsyncSnapshotThenStreamSubscription[Any, Any, Any]:
    """A started snapshot-then-stream subscription on a live channel."""

    async def fetch_snapshot() -> dict[str, Any]:
        return {}

    stream: AsyncSnapshotThenStreamSubscription[Any, Any, Any] = (
        AsyncSnapshotThenStreamSubscription(
            realtime=realtime,
            channel=CHANNELS[0],
            decode=lambda data: data,
            fetch_snapshot=fetch_snapshot,
            read_publication=lambda data: [data],
            apply_snapshot=lambda _snapshot, _pending: None,
            apply_live_publications=lambda _publications: None,
        )
    )
    await stream.start()
    await server.wait_subscribed(CHANNELS[0])
    assert stream._ws_sub is not None
    return stream


def _assert_stream_closed(
    stream: AsyncSnapshotThenStreamSubscription[Any, Any, Any],
    realtime: AsyncRealtimeClient,
    sub: AsyncSubscription[Any],
    closing: list[ClientConnection],
) -> None:
    assert stream._runner_task is not None and stream._runner_task.done()
    assert stream._ws_sub is None
    assert not sub.is_alive
    assert stream not in realtime._managed
    assert len(closing) == 1 and closing[0].state is State.CLOSED


@pytest.mark.parametrize("how", ["timeout", "cancel"])
async def test_a_cancelled_snapshot_then_stream_close_raises_once_closed(
    slow_ws_close, how: str
) -> None:
    async with CentrifugoServer() as server:
        realtime = AsyncRealtimeClient(server.url)
        stream = await _managed(realtime, server)
        sub = stream._ws_sub
        assert sub is not None

        if how == "timeout":
            with pytest.raises(TimeoutError):
                async with asyncio.timeout(0.05):
                    await stream.aclose()
        else:
            closing = asyncio.create_task(stream.aclose())
            await asyncio.sleep(0.05)
            closing.cancel()
            with pytest.raises(asyncio.CancelledError):
                await closing
            assert closing.cancelled()

        _assert_stream_closed(stream, realtime, sub, slow_ws_close)
        await realtime.aclose()


def _orderbook(stream: Any) -> OrderbookSubscription:
    return OrderbookSubscription(
        queue=asyncio.Queue(), close=asyncio.Event(), stream=stream, set_bucket=lambda _b: None
    )


def _market_overview(stream: Any) -> MarketOverviewSubscription:
    return MarketOverviewSubscription(queue=asyncio.Queue(), close=asyncio.Event(), stream=stream)


@pytest.mark.parametrize("wrap", [_orderbook, _market_overview], ids=["orderbook", "overview"])
@pytest.mark.parametrize("how", ["timeout", "cancel"])
async def test_a_cancelled_managed_subscription_close_raises_once_closed(
    slow_ws_close, how: str, wrap: Any
) -> None:
    async with CentrifugoServer() as server:
        realtime = AsyncRealtimeClient(server.url)
        stream = await _managed(realtime, server)
        sub = stream._ws_sub
        assert sub is not None
        subscription = wrap(stream)

        if how == "timeout":
            with pytest.raises(TimeoutError):
                async with asyncio.timeout(0.05):
                    await subscription.aclose()
        else:
            closing = asyncio.create_task(subscription.aclose())
            await asyncio.sleep(0.05)
            closing.cancel()
            with pytest.raises(asyncio.CancelledError):
                await closing
            assert closing.cancelled()

        _assert_stream_closed(stream, realtime, sub, slow_ws_close)
        # Every reader ends: the end marker was queued after the cancel.
        async with asyncio.timeout(1):
            assert [item async for item in subscription] == []
        await realtime.aclose()


@pytest.mark.parametrize("wrap", [_orderbook, _market_overview], ids=["orderbook", "overview"])
async def test_a_managed_subscription_close_not_cancelled_returns(slow_ws_close, wrap: Any) -> None:
    async with CentrifugoServer() as server:
        realtime = AsyncRealtimeClient(server.url)
        stream = await _managed(realtime, server)
        sub = stream._ws_sub
        assert sub is not None

        assert await wrap(stream).aclose() is None

        _assert_stream_closed(stream, realtime, sub, slow_ws_close)
        await realtime.aclose()


@pytest.mark.parametrize("subscription_type", [OrderbookSubscription, MarketOverviewSubscription])
async def test_a_close_cancelled_while_its_start_task_ends_raises_once_it_ended(
    subscription_type: Any,
) -> None:
    class Stream:
        closed = False

        async def aclose(self) -> None:
            self.closed = True

    async def starting() -> None:
        await asyncio.sleep(SLOW_CLOSE)

    stream = Stream()
    start_task = asyncio.create_task(starting())
    kwargs: dict[str, Any] = {"set_bucket": lambda _b: None}
    if subscription_type is MarketOverviewSubscription:
        kwargs = {}
    subscription = subscription_type(
        queue=asyncio.Queue(), close=asyncio.Event(), stream=stream, start_task=start_task, **kwargs
    )

    with pytest.raises(TimeoutError):
        async with asyncio.timeout(0.05):
            await subscription.aclose()

    assert stream.closed and start_task.done() and not start_task.cancelled()
    async with asyncio.timeout(1):
        assert [item async for item in subscription] == []
