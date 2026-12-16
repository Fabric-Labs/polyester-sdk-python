"""A managed stream's snapshot refresh after a gap, while it keeps reading its
subscription: the order of what it applies, its buffer limit, a further gap,
and a stop or a failure during the refresh.
"""

from __future__ import annotations

import asyncio
import contextlib
import gc
from typing import Any

import pytest

from polyester.errors import PolyesterRealtimeOverflowError
from polyester.realtime.client import AsyncRealtimeClient
from polyester.realtime.snapshot_then_stream import AsyncSnapshotThenStreamSubscription
from tests.unit.test_realtime_stream_recovery import CHANNEL, HistoryServer, Recovery


class Fetches:
    """Snapshot fetches the test answers: call ``n`` returns ``snapshot n`` at
    once, unless ``n`` is in ``hang``. A hanging call waits until released;
    cancelled, it raises (``on_cancel="raise"``), keeps waiting
    (``"ignore"``) or returns its snapshot at once (``"return"``). From call
    ``fail_from`` on, every call raises instead, once released."""

    def __init__(
        self,
        hang: set[int] | None = None,
        on_cancel: str = "raise",
        fail_from: int | None = None,
    ) -> None:
        self.calls = 0
        self.cancelled = 0
        self._hang = hang or set()
        self._on_cancel = on_cancel
        self._fail_from = fail_from
        self._released: dict[int, asyncio.Event] = {}

    def _event(self, n: int) -> asyncio.Event:
        return self._released.setdefault(n, asyncio.Event())

    def release(self, n: int) -> None:
        self._event(n).set()

    def release_all(self) -> None:
        for n in range(1, self.calls + 1):
            self.release(n)

    async def __call__(self) -> str:
        self.calls += 1
        n = self.calls
        if n not in self._hang:
            return self._answer(n)
        while True:
            try:
                await self._event(n).wait()
                return self._answer(n)
            except asyncio.CancelledError:
                self.cancelled += 1
                if self._on_cancel == "raise":
                    raise
                if self._on_cancel == "return":
                    return f"snapshot {n}"

    def _answer(self, n: int) -> str:
        if self._fail_from is not None and n >= self._fail_from:
            raise RuntimeError("snapshot unavailable")
        return f"snapshot {n}"

    async def called(self, times: int) -> None:
        async with asyncio.timeout(10):
            while self.calls < times:
                await asyncio.sleep(0.005)


class Recorded:
    """A managed stream that logs, in one ordered list, its callbacks and
    what it applies: each snapshot, then each publication."""

    def __init__(self, rt: AsyncRealtimeClient, fetch: Fetches, max_buffered: int = 8) -> None:
        self.log: list[str] = []

        def apply_snapshot(snapshot: str, pending: list[bytes]) -> None:
            self.log.append(snapshot)
            self.log.extend(p.decode() for p in pending)

        def apply(items: list[bytes]) -> None:
            self.log.extend(p.decode() for p in items)

        self.stream = AsyncSnapshotThenStreamSubscription[str, bytes, bytes](
            realtime=rt,
            channel=CHANNEL,
            decode=lambda data: data,
            fetch_snapshot=fetch,
            read_publication=lambda p: [p],
            apply_snapshot=apply_snapshot,
            apply_live_publications=apply,
            max_buffered_publications=max_buffered,
            on_open=lambda: self.log.append("open"),
            on_close=lambda: self.log.append("close"),
            on_reconnect=lambda: self.log.append("reconnect"),
            on_terminal=lambda: self.log.append("terminal"),
        )

    def applied(self) -> list[str]:
        callbacks = {"open", "close", "reconnect", "terminal"}
        return [entry for entry in self.log if entry not in callbacks]

    async def applied_to(self, want: list[str]) -> None:
        try:
            async with asyncio.timeout(10):
                while self.applied() != want:
                    await asyncio.sleep(0.005)
        except TimeoutError:
            raise AssertionError(f"applied {self.applied()}, want {want}") from None

    async def buffered(self, count: int) -> None:
        async with asyncio.timeout(10):
            while len(self.stream._pending) < count:
                await asyncio.sleep(0.005)


async def _gap(server: HistoryServer, fetch: Fetches, calls: int) -> None:
    """Drop the connection of a channel whose history expired, so the resume
    is a gap, and wait for its refresh to fetch."""
    await server.drop(CHANNEL)
    await server.wait_subscribed(CHANNEL)
    await fetch.called(calls)


@pytest.mark.parametrize("stop", ["stream", "client", "refresh fails"])
async def test_a_stop_during_a_gap_refresh_leaves_no_task_or_unretrieved_exception(
    stop: str,
) -> None:
    loop = asyncio.get_running_loop()
    reported: list[dict[str, Any]] = []
    previous = loop.get_exception_handler()
    loop.set_exception_handler(lambda _loop, context: reported.append(context))
    try:
        async with HistoryServer() as server:
            server.keep_history(CHANNEL, "e1", Recovery(expired=True))
            rt = AsyncRealtimeClient(server.url)
            fails = stop == "refresh fails"
            fetch = Fetches(hang=set() if fails else {2}, fail_from=2 if fails else None)
            recorded = Recorded(rt, fetch)
            await recorded.stream.start()
            await server.wait_subscribed(CHANNEL)
            await server.drop(CHANNEL)
            await server.wait_subscribed(CHANNEL)
            await fetch.called(2)

            if stop == "stream":
                await recorded.stream.aclose()
            elif stop == "client":
                await rt.aclose()
            else:
                async with asyncio.timeout(10):
                    while not recorded.stream.is_disposed():
                        await asyncio.sleep(0.005)
            await rt.aclose()
            fetch.release_all()
            for _ in range(5):
                await asyncio.sleep(0.01)
                gc.collect()

            left = [
                task
                for task in asyncio.all_tasks()
                if not task.done()
                and any(
                    name in task.get_coro().__qualname__  # type: ignore[union-attr]
                    for name in ("__anext__", "_refresh_after_reconnect", "refresh_snapshot")
                )
            ]
            assert left == []
            assert [context.get("message") for context in reported] == []
    finally:
        loop.set_exception_handler(previous)


async def test_no_callback_runs_after_the_stream_fails_during_a_gap_refresh() -> None:
    # An overflow fails the stream while its refresh's fetch ignores the
    # cancel: nothing of the stream runs after on_terminal, a drop and a
    # resume included.
    async with HistoryServer() as server:
        server.keep_history(CHANNEL, "e1", Recovery(expired=True))
        rt = AsyncRealtimeClient(server.url)
        fetch = Fetches(hang={2}, on_cancel="ignore")
        recorded = Recorded(rt, fetch, max_buffered=2)
        try:
            await recorded.stream.start()
            await server.wait_subscribed(CHANNEL)
            await _gap(server, fetch, 2)
            for n in range(3):
                await server.publish(CHANNEL, b"p%d" % n)
            async with asyncio.timeout(10):
                while "terminal" not in recorded.log:
                    await asyncio.sleep(0.005)

            with contextlib.suppress(Exception):
                await server.drop(CHANNEL)
            await asyncio.sleep(1.5)
            assert recorded.log == [
                "open",
                "snapshot 1",
                "close",
                "open",
                "reconnect",
                "close",
                "terminal",
            ]
            assert isinstance(recorded.stream.terminal_error, PolyesterRealtimeOverflowError)
        finally:
            fetch.release_all()
            await rt.aclose()


@pytest.mark.parametrize("published", [3, 4])
async def test_a_gap_refresh_buffers_up_to_max_buffered_publications(published: int) -> None:
    async with HistoryServer() as server:
        server.keep_history(CHANNEL, "e1", Recovery(expired=True))
        rt = AsyncRealtimeClient(server.url)
        fetch = Fetches(hang={2})
        recorded = Recorded(rt, fetch, max_buffered=3)
        await recorded.stream.start()
        await server.wait_subscribed(CHANNEL)
        await _gap(server, fetch, 2)
        for n in range(published):
            await server.publish(CHANNEL, b"p%d" % n)

        if published == 3:
            await recorded.buffered(3)
            fetch.release(2)
            await recorded.applied_to(["snapshot 1", "snapshot 2", "p0", "p1", "p2"])
            assert not recorded.stream.is_disposed()
        else:
            async with asyncio.timeout(10):
                while not recorded.stream.is_disposed():
                    await asyncio.sleep(0.005)
            assert isinstance(recorded.stream.terminal_error, PolyesterRealtimeOverflowError)
            # The fetch sees its cancel on its task's next step.
            async with asyncio.timeout(10):
                while fetch.cancelled == 0:
                    await asyncio.sleep(0.005)
            assert fetch.cancelled == 1
            assert recorded.applied() == ["snapshot 1"]
        await rt.aclose()


async def test_publications_during_a_gap_refresh_follow_its_snapshot_in_order() -> None:
    async with HistoryServer() as server:
        server.keep_history(CHANNEL, "e1", Recovery(expired=True))
        rt = AsyncRealtimeClient(server.url)
        fetch = Fetches(hang={2})
        recorded = Recorded(rt, fetch)
        await recorded.stream.start()
        await server.wait_subscribed(CHANNEL)
        await server.publish(CHANNEL, b"a")
        await recorded.applied_to(["snapshot 1", "a"])
        await _gap(server, fetch, 2)

        for payload in (b"b", b"c", b"d"):
            await server.publish(CHANNEL, payload)
        await recorded.buffered(3)
        fetch.release(2)
        await recorded.applied_to(["snapshot 1", "a", "snapshot 2", "b", "c", "d"])
        await server.publish(CHANNEL, b"e")
        await recorded.applied_to(["snapshot 1", "a", "snapshot 2", "b", "c", "d", "e"])
        await rt.aclose()


async def test_a_second_gap_during_a_refresh_discards_its_older_snapshot() -> None:
    # The first refresh's fetch predates the second gap: even when it
    # returns its snapshot regardless of being cancelled, that snapshot is
    # never applied. The second gap's refresh takes the publications after it.
    async with HistoryServer() as server:
        server.keep_history(CHANNEL, "e1", Recovery(expired=True))
        rt = AsyncRealtimeClient(server.url)
        fetch = Fetches(hang={2}, on_cancel="return")
        recorded = Recorded(rt, fetch)
        await recorded.stream.start()
        await server.wait_subscribed(CHANNEL)
        await _gap(server, fetch, 2)

        await _gap(server, fetch, 3)
        await server.publish(CHANNEL, b"x")
        await recorded.applied_to(["snapshot 1", "snapshot 3", "x"])
        await asyncio.sleep(0.2)
        assert recorded.applied() == ["snapshot 1", "snapshot 3", "x"]
        assert recorded.log.count("reconnect") == 2
        await rt.aclose()


async def test_a_gap_discards_a_requested_refresh_in_flight() -> None:
    # request_refresh() fetched before the gap: its snapshot predates the
    # publications after the gap, which go into the gap's refresh instead.
    async with HistoryServer() as server:
        server.keep_history(CHANNEL, "e1", Recovery(expired=True))
        rt = AsyncRealtimeClient(server.url)
        fetch = Fetches(hang={2})
        recorded = Recorded(rt, fetch)
        await recorded.stream.start()
        await server.wait_subscribed(CHANNEL)
        recorded.stream.request_refresh()
        await fetch.called(2)

        await server.drop(CHANNEL)
        await server.wait_subscribed(CHANNEL)
        async with asyncio.timeout(10):
            while "reconnect" not in recorded.log:
                await asyncio.sleep(0.005)
        await server.publish(CHANNEL, b"x")
        await recorded.buffered(1)
        fetch.release(2)

        await recorded.applied_to(["snapshot 1", "snapshot 3", "x"])
        # The gap's refresh brought the snapshot the request asked for: the
        # superseded request does not fetch again.
        await asyncio.sleep(0.3)
        assert recorded.applied() == ["snapshot 1", "snapshot 3", "x"]
        assert fetch.calls == 3
        await rt.aclose()


async def test_a_gap_during_the_first_fetch_discards_it_and_start_takes_the_gaps_snapshot() -> None:
    async with HistoryServer() as server:
        server.keep_history(CHANNEL, "e1", Recovery(expired=True))
        rt = AsyncRealtimeClient(server.url)
        fetch = Fetches(hang={1})
        recorded = Recorded(rt, fetch)
        starting = asyncio.create_task(recorded.stream.start())
        try:
            await server.wait_subscribed(CHANNEL)
            await fetch.called(1)
            await server.drop(CHANNEL)
            await server.wait_subscribed(CHANNEL)
            async with asyncio.timeout(10):
                while "reconnect" not in recorded.log:
                    await asyncio.sleep(0.005)
            await server.publish(CHANNEL, b"x")
            await recorded.buffered(1)
            fetch.release(1)

            async with asyncio.timeout(10):
                await starting
            assert recorded.stream.is_ready()
            assert recorded.applied() == ["snapshot 2", "x"]
        finally:
            starting.cancel()
            fetch.release_all()
            await rt.aclose()


async def test_a_refresh_snapshot_a_gap_superseded_returns_true_with_the_newer_snapshot() -> None:
    # refresh_snapshot() fetched before the gap: its snapshot is discarded,
    # and it returns True only once the gap's newer snapshot is applied.
    async with HistoryServer() as server:
        server.keep_history(CHANNEL, "e1", Recovery(expired=True))
        rt = AsyncRealtimeClient(server.url)
        fetch = Fetches(hang={2, 3})
        recorded = Recorded(rt, fetch)
        await recorded.stream.start()
        await server.wait_subscribed(CHANNEL)
        refreshing = asyncio.create_task(recorded.stream.refresh_snapshot())
        try:
            await fetch.called(2)
            await server.drop(CHANNEL)
            await server.wait_subscribed(CHANNEL)
            async with asyncio.timeout(10):
                while "reconnect" not in recorded.log:
                    await asyncio.sleep(0.005)
            await server.publish(CHANNEL, b"x")
            await recorded.buffered(1)
            fetch.release(2)
            # Its snapshot is discarded: it waits for the gap's.
            await fetch.called(3)
            await asyncio.sleep(0.2)
            assert not refreshing.done(), "refresh_snapshot returned before the gap's snapshot"
            fetch.release(3)

            async with asyncio.timeout(10):
                assert await refreshing is True
            assert recorded.stream.is_ready()
            assert recorded.stream.err() is None
            assert recorded.applied()[:3] == ["snapshot 1", "snapshot 3", "x"]
        finally:
            refreshing.cancel()
            fetch.release_all()
            await rt.aclose()


async def test_a_refresh_snapshot_waiting_returns_false_when_the_gaps_refresh_fails() -> None:
    # Its snapshot is discarded; the gap's refresh it waits for fails, which
    # stops the stream: it returns False, not True.
    async with HistoryServer() as server:
        server.keep_history(CHANNEL, "e1", Recovery(expired=True))
        rt = AsyncRealtimeClient(server.url)
        fetch = Fetches(hang={2}, fail_from=3)
        recorded = Recorded(rt, fetch)
        await recorded.stream.start()
        await server.wait_subscribed(CHANNEL)
        refreshing = asyncio.create_task(recorded.stream.refresh_snapshot())
        try:
            await fetch.called(2)
            await server.drop(CHANNEL)
            await server.wait_subscribed(CHANNEL)
            async with asyncio.timeout(10):
                while "reconnect" not in recorded.log:
                    await asyncio.sleep(0.005)
            fetch.release(2)

            async with asyncio.timeout(10):
                assert await refreshing is False
            assert recorded.stream.is_disposed()
            assert not recorded.stream.is_ready()
        finally:
            refreshing.cancel()
            fetch.release_all()
            await rt.aclose()


async def test_start_waiting_raises_when_the_gaps_refresh_fails() -> None:
    async with HistoryServer() as server:
        server.keep_history(CHANNEL, "e1", Recovery(expired=True))
        rt = AsyncRealtimeClient(server.url)
        fetch = Fetches(hang={1}, fail_from=2)
        recorded = Recorded(rt, fetch)
        starting = asyncio.create_task(recorded.stream.start())
        try:
            await server.wait_subscribed(CHANNEL)
            await fetch.called(1)
            await server.drop(CHANNEL)
            await server.wait_subscribed(CHANNEL)
            async with asyncio.timeout(10):
                while "reconnect" not in recorded.log:
                    await asyncio.sleep(0.005)
            fetch.release(1)

            async with asyncio.timeout(10):
                with pytest.raises(RuntimeError, match="snapshot unavailable"):
                    await starting
            assert recorded.stream.is_disposed()
        finally:
            starting.cancel()
            fetch.release_all()
            await rt.aclose()


async def test_a_refresh_snapshot_cancelled_mid_fetch_requests_another() -> None:
    # Cancelled during its own fetch, it would leave the stream unready with
    # no refresh in flight: it requests another.
    async with HistoryServer() as server:
        server.keep_history(CHANNEL, "e1")
        rt = AsyncRealtimeClient(server.url)
        fetch = Fetches(hang={2})
        recorded = Recorded(rt, fetch)
        await recorded.stream.start()
        await server.wait_subscribed(CHANNEL)
        refreshing = asyncio.create_task(recorded.stream.refresh_snapshot())
        try:
            await fetch.called(2)
            refreshing.cancel()
            with contextlib.suppress(asyncio.CancelledError):
                await refreshing

            await recorded.applied_to(["snapshot 1", "snapshot 3"])
            assert recorded.stream.is_ready()
        finally:
            fetch.release_all()
            await rt.aclose()


@pytest.mark.parametrize("stop", ["aclose", "overflow", "refusal"])
async def test_a_refresh_snapshot_waiting_returns_false_when_the_stream_stops(stop: str) -> None:
    # It waits for the gap's refresh, whose fetch is held, when the stream
    # stops: it returns False, never True.
    async with HistoryServer() as server:
        server.keep_history(CHANNEL, "e1", Recovery(expired=True))
        rt = AsyncRealtimeClient(server.url)
        fetch = Fetches(hang={2, 3})
        recorded = Recorded(rt, fetch)
        await recorded.stream.start()
        await server.wait_subscribed(CHANNEL)
        refreshing = asyncio.create_task(recorded.stream.refresh_snapshot())
        try:
            await fetch.called(2)
            await server.drop(CHANNEL)
            await server.wait_subscribed(CHANNEL)
            async with asyncio.timeout(10):
                while "reconnect" not in recorded.log:
                    await asyncio.sleep(0.005)
            fetch.release(2)
            await fetch.called(3)

            if stop == "aclose":
                await recorded.stream.aclose()
            elif stop == "overflow":
                # More publications than max_buffered_publications (8).
                for n in range(9):
                    await server.publish(CHANNEL, b"p%d" % n)
            else:
                server.refuse = lambda _channel: 103
                await server.drop(CHANNEL)

            async with asyncio.timeout(10):
                assert await refreshing is False
            assert recorded.stream.is_disposed()
            assert not recorded.stream.is_ready()
        finally:
            refreshing.cancel()
            fetch.release_all()
            await rt.aclose()


async def test_a_refresh_snapshot_cancelled_while_it_waits_leaves_the_gaps_refresh_running() -> (
    None
):
    async with HistoryServer() as server:
        server.keep_history(CHANNEL, "e1", Recovery(expired=True))
        rt = AsyncRealtimeClient(server.url)
        fetch = Fetches(hang={2, 3})
        recorded = Recorded(rt, fetch)
        await recorded.stream.start()
        await server.wait_subscribed(CHANNEL)
        refreshing = asyncio.create_task(recorded.stream.refresh_snapshot())
        try:
            await fetch.called(2)
            await server.drop(CHANNEL)
            await server.wait_subscribed(CHANNEL)
            async with asyncio.timeout(10):
                while "reconnect" not in recorded.log:
                    await asyncio.sleep(0.005)
            fetch.release(2)
            await fetch.called(3)

            refreshing.cancel()
            with pytest.raises(asyncio.CancelledError):
                await refreshing
            gap = recorded.stream._gap_refresh
            assert gap is not None and not gap.done(), "the gap's refresh stopped"
            assert not recorded.stream.is_disposed()

            fetch.release(3)
            await recorded.applied_to(["snapshot 1", "snapshot 3"])
            assert recorded.stream.is_ready()
            async with asyncio.timeout(10):
                assert await recorded.stream.refresh_snapshot() is True
            assert recorded.applied() == ["snapshot 1", "snapshot 3", "snapshot 4"]
            assert fetch.calls == 4
        finally:
            fetch.release_all()
            await rt.aclose()


async def test_a_refresh_snapshot_timeout_loop_keeps_the_stream_running() -> None:
    # Each call times out during its slow fetch and requests another refresh:
    # those are not publication gaps, so they never fail the stream for not
    # converging, and a call given the time ends with a fresh snapshot.
    async with HistoryServer() as server:
        server.keep_history(CHANNEL, "e1")
        rt = AsyncRealtimeClient(server.url)
        calls = 0

        async def slow_fetch() -> str:
            nonlocal calls
            calls += 1
            n = calls
            if n > 1:
                await asyncio.sleep(0.3)
            return f"snapshot {n}"

        recorded = Recorded(rt, Fetches())
        recorded.stream._fetch_snapshot = slow_fetch
        try:
            await recorded.stream.start()
            await server.wait_subscribed(CHANNEL)
            for _ in range(12):
                with contextlib.suppress(TimeoutError):
                    async with asyncio.timeout(0.1):
                        await recorded.stream.refresh_snapshot()
                assert not recorded.stream.is_disposed(), recorded.stream.terminal_error

            async with asyncio.timeout(10):
                assert await recorded.stream.refresh_snapshot() is True
            assert recorded.stream.is_ready()
            assert not recorded.stream.is_disposed()
        finally:
            await rt.aclose()


@pytest.mark.parametrize("superseded_by", ["gap", "request_refresh"])
async def test_a_refresh_snapshot_cancelled_after_being_superseded_requests_none(
    superseded_by: str,
) -> None:
    # A gap or request_refresh() superseded it: the newer refresh brings the
    # snapshot, so its cancel during its own fetch requests no other.
    async with HistoryServer() as server:
        server.keep_history(CHANNEL, "e1", Recovery(expired=True))
        rt = AsyncRealtimeClient(server.url)
        fetch = Fetches(hang={2})
        recorded = Recorded(rt, fetch)
        await recorded.stream.start()
        await server.wait_subscribed(CHANNEL)
        refreshing = asyncio.create_task(recorded.stream.refresh_snapshot())
        try:
            await fetch.called(2)
            if superseded_by == "gap":
                await server.drop(CHANNEL)
                await server.wait_subscribed(CHANNEL)
                async with asyncio.timeout(10):
                    while "reconnect" not in recorded.log:
                        await asyncio.sleep(0.005)
            else:
                recorded.stream.request_refresh()

            refreshing.cancel()
            with contextlib.suppress(asyncio.CancelledError):
                await refreshing

            await recorded.applied_to(["snapshot 1", "snapshot 3"])
            await asyncio.sleep(0.3)
            assert fetch.calls == 3, "start, the cancelled refresh, the newer one"
            assert recorded.applied() == ["snapshot 1", "snapshot 3"]
            assert recorded.stream.is_ready()
        finally:
            fetch.release_all()
            await rt.aclose()
