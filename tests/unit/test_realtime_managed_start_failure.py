"""A managed stream that fails closed while its first snapshot fetch is in
flight: ``start()`` raises that failure at once, and the fetch is cancelled
rather than awaited. An error the stream recovers from is no such failure."""

from __future__ import annotations

import asyncio

import pytest

from polyester.errors import PolyesterRealtimeError, PolyesterRealtimeOverflowError
from polyester.realtime.client import AsyncRealtimeClient
from polyester.realtime.snapshot_then_stream import AsyncSnapshotThenStreamSubscription
from tests.unit.test_realtime_stream_recovery import HistoryServer

CHANNEL = "public:spot:trades:1:proto"


async def test_overflow_during_the_first_fetch_fails_start_at_once() -> None:
    fetching = asyncio.Event()
    fetch_cancelled = asyncio.Event()
    never = asyncio.Event()

    async def fetch() -> str:
        fetching.set()
        try:
            await never.wait()
        except asyncio.CancelledError:
            fetch_cancelled.set()
            raise
        return "snapshot"

    async with HistoryServer() as server:
        server.keep_history(CHANNEL, "e1")
        rt = AsyncRealtimeClient(server.url)
        log: list[str] = []
        stream = AsyncSnapshotThenStreamSubscription[str, bytes, bytes](
            realtime=rt,
            channel=CHANNEL,
            decode=lambda data: data,
            fetch_snapshot=fetch,
            read_publication=lambda p: [p],
            apply_snapshot=lambda _snapshot, _pending: None,
            apply_live_publications=lambda _items: None,
            max_buffered_publications=2,
            on_open=lambda: log.append("open"),
            on_close=lambda: log.append("close"),
            on_terminal=lambda: log.append("terminal"),
        )
        starting = asyncio.create_task(stream.start())
        try:
            await server.wait_subscribed(CHANNEL)
            async with asyncio.timeout(10):
                await fetching.wait()

            for payload in (b"1", b"2", b"3"):
                await server.publish(CHANNEL, payload)

            async with asyncio.timeout(10):
                with pytest.raises(PolyesterRealtimeOverflowError) as raised:
                    await starting
            assert fetch_cancelled.is_set()
            assert stream.terminal_error is raised.value
            assert stream.err() is raised.value
            assert stream.is_disposed()
            assert log == ["open", "close", "terminal"]
        finally:
            starting.cancel()
            never.set()
            await rt.aclose()


async def test_overflow_during_the_first_fetch_fails_a_start_in_a_cancelled_tasks_cleanup() -> None:
    # The task was cancelled before its cleanup called start(): that is not a
    # cancellation of start(), which raises its own failure.
    fetching = asyncio.Event()
    raised: list[BaseException] = []

    async def fetch() -> str:
        fetching.set()
        await asyncio.Event().wait()
        return "snapshot"

    async with HistoryServer() as server:
        server.keep_history(CHANNEL, "e1")
        rt = AsyncRealtimeClient(server.url)
        errors: list[Exception] = []
        stream = AsyncSnapshotThenStreamSubscription[str, bytes, bytes](
            realtime=rt,
            channel=CHANNEL,
            decode=lambda data: data,
            fetch_snapshot=fetch,
            read_publication=lambda p: [p],
            apply_snapshot=lambda _snapshot, _pending: None,
            apply_live_publications=lambda _items: None,
            max_buffered_publications=2,
            on_error=errors.append,
        )
        started = asyncio.Event()

        async def work() -> None:
            try:
                started.set()
                await asyncio.Event().wait()
            finally:
                try:
                    await stream.start()
                except BaseException as exc:
                    raised.append(exc)

        task = asyncio.create_task(work())
        try:
            await started.wait()
            task.cancel()
            await server.wait_subscribed(CHANNEL)
            async with asyncio.timeout(10):
                await fetching.wait()
            for payload in (b"1", b"2", b"3"):
                await server.publish(CHANNEL, payload)
            async with asyncio.timeout(10):
                with pytest.raises(asyncio.CancelledError):
                    await task
            assert [type(exc) for exc in raised] == [PolyesterRealtimeOverflowError]
            assert errors == raised
        finally:
            task.cancel()
            await rt.aclose()


async def test_close_after_a_dropped_connection_during_the_first_fetch_is_no_failure() -> None:
    # A lost connection is recorded while the stream reconnects; it is not
    # why a close during the first fetch stopped the stream.
    fetching = asyncio.Event()
    never = asyncio.Event()

    async def fetch() -> str:
        fetching.set()
        await never.wait()
        return "snapshot"

    async with HistoryServer() as server:
        server.keep_history(CHANNEL, "e1")
        rt = AsyncRealtimeClient(server.url)
        stream = AsyncSnapshotThenStreamSubscription[str, bytes, bytes](
            realtime=rt,
            channel=CHANNEL,
            decode=lambda data: data,
            fetch_snapshot=fetch,
            read_publication=lambda p: [p],
            apply_snapshot=lambda _snapshot, _pending: None,
            apply_live_publications=lambda _items: None,
        )
        starting = asyncio.create_task(stream.start())
        try:
            await server.wait_subscribed(CHANNEL)
            async with asyncio.timeout(10):
                await fetching.wait()
            server.silent = True
            await server.drop(CHANNEL)
            async with asyncio.timeout(10):
                while stream.err() is None:
                    await asyncio.sleep(0.005)
            dropped = stream.err()

            await stream.aclose()

            async with asyncio.timeout(10):
                with pytest.raises(PolyesterRealtimeError) as raised:
                    await starting
            assert raised.value is not dropped
            assert str(raised.value) == "realtime subscription closed during setup"
            assert stream.terminal_error is None
        finally:
            starting.cancel()
            never.set()
            await rt.aclose()


@pytest.mark.parametrize("swallowed", ["returns", "raises"])
async def test_close_during_a_first_fetch_that_ignores_the_cancel_is_no_failure(
    swallowed: str,
) -> None:
    # A fetch may catch its cancellation and return, or fail otherwise; the
    # close still ends start() as a close, not with the drop it recorded.
    fetching = asyncio.Event()
    never = asyncio.Event()

    async def fetch() -> str:
        fetching.set()
        try:
            await never.wait()
        except asyncio.CancelledError:
            if swallowed == "raises":
                raise ValueError("fetch failed after its cancel") from None
        return "snapshot"

    async with HistoryServer() as server:
        server.keep_history(CHANNEL, "e1")
        rt = AsyncRealtimeClient(server.url)
        stream = AsyncSnapshotThenStreamSubscription[str, bytes, bytes](
            realtime=rt,
            channel=CHANNEL,
            decode=lambda data: data,
            fetch_snapshot=fetch,
            read_publication=lambda p: [p],
            apply_snapshot=lambda _snapshot, _pending: None,
            apply_live_publications=lambda _items: None,
        )
        starting = asyncio.create_task(stream.start())
        try:
            await server.wait_subscribed(CHANNEL)
            async with asyncio.timeout(10):
                await fetching.wait()
            server.silent = True
            await server.drop(CHANNEL)
            async with asyncio.timeout(10):
                while stream.err() is None:
                    await asyncio.sleep(0.005)
            dropped = stream.err()

            await stream.aclose()

            async with asyncio.timeout(10):
                with pytest.raises(PolyesterRealtimeError) as raised:
                    await starting
            assert raised.value is not dropped
            assert str(raised.value) == "realtime subscription closed during setup"
            assert stream.terminal_error is None
        finally:
            starting.cancel()
            never.set()
            await rt.aclose()
