"""A managed stream that fails closed while its first snapshot fetch is in
flight: ``start()`` raises that failure at once, and the fetch is cancelled
rather than awaited."""

from __future__ import annotations

import asyncio

import pytest

from polyester.errors import PolyesterRealtimeOverflowError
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
        stream = AsyncSnapshotThenStreamSubscription[str, bytes](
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
