"""How long a managed stream waits before it reads its snapshot again after a
refused read.

A server at capacity refuses the snapshot read with ``Retry-After``. The next
attempt waits the longer of its backoff and the delay asked for, up to 30
seconds; a server that asks for longer closes the stream at once with its
refusal. A refusal that asks for no delay waits the backoff. A recovery
buffer that overflows during the wait closes the stream with the overflow,
caused by the refusal it waited on. Each wait is recorded instead of waited,
so every delay is exact and none is slept.
"""

from __future__ import annotations

import asyncio
from collections.abc import Callable

import pytest
from connectrpc.code import Code
from connectrpc.errors import ConnectError
from websockets.datastructures import Headers

from polyester._answer import attach_answer
from polyester._wire import map_connect_error
from polyester.errors import (
    PolyesterRealtimeError,
    PolyesterRealtimeOverflowError,
    is_retryable_error,
    mutation_outcome_unknown,
)
from polyester.realtime import snapshot_then_stream
from polyester.realtime.client import AsyncRealtimeClient
from polyester.realtime.snapshot_then_stream import AsyncSnapshotThenStreamSubscription

_real_sleep = asyncio.sleep

# The requested refresh's first backoff, then its second.
FIRST_BACKOFF = 0.05
SECOND_BACKOFF = 0.1
# The backoff of the one retry after a reconnect that could not recover.
RECONNECT_BACKOFF = 0.05


def refused(retry_after: str | None, status: int = 503) -> PolyesterRealtimeError:
    """A snapshot read refused by an HTTP answer of ``status``, with
    ``retry_after`` as its ``Retry-After`` header (none for ``None``)."""
    headers = Headers({"Retry-After": retry_after} if retry_after is not None else {})
    error = PolyesterRealtimeError("snapshot read refused")
    attach_answer(error, status, headers)
    return error


def recorder(monkeypatch: pytest.MonkeyPatch) -> list[float]:
    """Record every wait of the stream's ``_sleep`` instead of waiting it."""
    recorded: list[float] = []

    async def record(delay: float) -> None:
        recorded.append(delay)
        await _real_sleep(0)

    monkeypatch.setattr(snapshot_then_stream, "_sleep", record)
    return recorded


class Reads:
    """Snapshot reads that answer, in order, each queued outcome: an error to
    raise, a snapshot to return, or an event to wait for before returning
    one."""

    def __init__(self, *outcomes: BaseException | str | asyncio.Event) -> None:
        self.outcomes = list(outcomes)
        self.count = 0

    async def __call__(self) -> str:
        self.count += 1
        outcome = self.outcomes.pop(0)
        if isinstance(outcome, BaseException):
            raise outcome
        if isinstance(outcome, asyncio.Event):
            await outcome.wait()
            return "snapshot"
        return outcome


# The recovery buffer of the streams below: one more publication overflows it.
MAX_BUFFERED = 2


def managed_stream(
    reads: Reads, on_error: Callable[[Exception], None] | None = None
) -> AsyncSnapshotThenStreamSubscription[str, str, str]:
    return AsyncSnapshotThenStreamSubscription(
        realtime=AsyncRealtimeClient("wss://example.invalid"),
        channel="public:test",
        decode=lambda value: value,
        fetch_snapshot=reads,
        read_publication=lambda value: [value],
        apply_snapshot=lambda _snapshot, _pending: None,
        apply_live_publications=lambda _pending: None,
        max_buffered_publications=MAX_BUFFERED,
        on_error=on_error,
    )


def overflow(stream: AsyncSnapshotThenStreamSubscription[str, str, str]) -> None:
    """Publish one more publication than the stream's recovery buffer holds."""
    for _ in range(MAX_BUFFERED + 1):
        stream._handle_publication("publication")


async def requested_refresh(stream: AsyncSnapshotThenStreamSubscription[str, str, str]) -> None:
    stream.request_refresh()
    task = stream._request_refresh_task
    assert task is not None
    async with asyncio.timeout(5):
        await task


@pytest.mark.asyncio
async def test_a_requested_refresh_waits_a_refused_reads_retry_after(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    delays = recorder(monkeypatch)
    reads = Reads(refused("2"), refused(None), "snapshot")
    stream = managed_stream(reads)
    await requested_refresh(stream)
    # The first refusal asked for 2 s; the second for nothing: its backoff.
    assert delays == [2.0, SECOND_BACKOFF]
    assert reads.count == 3
    assert stream.is_ready()
    assert stream.terminal_error is None


@pytest.mark.asyncio
@pytest.mark.parametrize(("retry_after", "want"), [("30", 30.0), ("0.01", FIRST_BACKOFF)])
async def test_a_requested_refresh_waits_at_most_30_seconds_then_reads_again(
    monkeypatch: pytest.MonkeyPatch, retry_after: str, want: float
) -> None:
    delays = recorder(monkeypatch)
    reads = Reads(refused(retry_after), "snapshot")
    stream = managed_stream(reads)
    await requested_refresh(stream)
    assert delays == [want]
    assert reads.count == 2
    assert stream.is_ready()


@pytest.mark.asyncio
@pytest.mark.parametrize("retry_after", ["31", "3600"])
async def test_a_requested_refresh_asked_to_wait_longer_than_30_seconds_closes_with_the_refusal(
    monkeypatch: pytest.MonkeyPatch, retry_after: str
) -> None:
    delays = recorder(monkeypatch)
    refusal = refused(retry_after)
    reads = Reads(refusal, "snapshot")
    stream = managed_stream(reads)
    await requested_refresh(stream)
    # No wait and no second read: the stream closed with the refusal, whose
    # delay the caller can still read.
    assert delays == []
    assert reads.count == 1
    assert stream.is_disposed()
    assert not stream.is_ready()
    assert stream.terminal_error is refusal
    assert refusal.retry_after == float(retry_after)


@pytest.mark.asyncio
async def test_a_requested_refresh_closes_with_the_last_refusal_once_its_attempts_run_out(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    delays = recorder(monkeypatch)
    last = refused("1")
    reads = Reads(refused("1"), refused("1"), refused("1"), last)
    stream = managed_stream(reads)
    await requested_refresh(stream)
    # The attempts are as many as before; each wait after a refusal is the
    # 1 s it asked for, longer than every backoff.
    assert delays == [1.0, 1.0, 1.0]
    assert reads.count == 4
    assert stream.terminal_error is last


@pytest.mark.asyncio
async def test_a_stream_closed_while_a_requested_refresh_waits_reads_no_more(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    waiting = asyncio.Event()

    async def wait_forever(_delay: float) -> None:
        waiting.set()
        await asyncio.Event().wait()

    monkeypatch.setattr(snapshot_then_stream, "_sleep", wait_forever)
    reads = Reads(refused("30"), "snapshot")
    errors: list[Exception] = []
    stream = managed_stream(reads, on_error=errors.append)
    stream.request_refresh()
    task = stream._request_refresh_task
    assert task is not None
    async with asyncio.timeout(5):
        await waiting.wait()
        await stream.aclose()
        await asyncio.wait({task})
    assert reads.count == 1
    assert stream.terminal_error is None
    # Only the refused read itself was reported; the close added nothing.
    assert len(errors) == 1


@pytest.mark.asyncio
@pytest.mark.parametrize(
    ("retry_after", "want"), [("5", 5.0), ("30", 30.0), (None, RECONNECT_BACKOFF)]
)
async def test_a_refresh_after_a_reconnect_waits_a_refused_reads_retry_after(
    monkeypatch: pytest.MonkeyPatch, retry_after: str | None, want: float
) -> None:
    delays = recorder(monkeypatch)
    reads = Reads(refused(retry_after), "snapshot")
    stream = managed_stream(reads)
    async with asyncio.timeout(5):
        await stream._refresh_after_reconnect()
    assert delays == [want]
    assert reads.count == 2
    assert stream.is_ready()


@pytest.mark.asyncio
async def test_a_refresh_after_a_reconnect_asked_for_over_30_seconds_closes_with_the_refusal(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    delays = recorder(monkeypatch)
    refusal = refused("31")
    reads = Reads(refusal, "snapshot")
    stream = managed_stream(reads)
    async with asyncio.timeout(5):
        await stream._refresh_after_reconnect()
    assert delays == []
    assert reads.count == 1
    assert stream.is_disposed()
    assert stream.terminal_error is refusal


@pytest.mark.asyncio
@pytest.mark.parametrize("path", ["requested", "reconnect"])
@pytest.mark.parametrize(("status", "retry_after"), [(429, "20"), (503, "5")])
async def test_an_overflow_while_a_retry_waits_is_caused_by_the_refusal(
    monkeypatch: pytest.MonkeyPatch, path: str, status: int, retry_after: str
) -> None:
    refusal = refused(retry_after, status)
    reads = Reads(refusal, "snapshot")
    stream = managed_stream(reads)
    waits: list[float] = []

    async def overflow_while_waiting(delay: float) -> None:
        # Publications keep coming while the retry waits, more than the
        # recovery buffer holds.
        waits.append(delay)
        overflow(stream)
        await _real_sleep(0)

    monkeypatch.setattr(snapshot_then_stream, "_sleep", overflow_while_waiting)
    if path == "requested":
        await requested_refresh(stream)
    else:
        async with asyncio.timeout(5):
            await stream._refresh_after_reconnect()
    assert waits == [float(retry_after)]
    # The stream closed with the overflow, and never read again; the
    # refusal it waited on, and the delay that refusal asked for, are its
    # cause.
    assert reads.count == 1
    error = stream.terminal_error
    assert isinstance(error, PolyesterRealtimeOverflowError)
    assert error.__cause__ is refusal
    assert refusal.status_code == status
    assert refusal.retry_after == float(retry_after)


@pytest.mark.asyncio
async def test_an_overflow_after_a_retry_succeeded_has_no_cause(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    recorder(monkeypatch)
    fetching = asyncio.Event()
    reads = Reads(refused("2"), "snapshot", fetching)
    stream = managed_stream(reads)
    await requested_refresh(stream)
    assert stream.is_ready()
    # A later refresh holds publications back while it reads, with no
    # refusal waited on: an overflow then has no cause.
    stream.request_refresh()
    task = stream._request_refresh_task
    assert task is not None
    async with asyncio.timeout(5):
        while reads.count < 3:
            await _real_sleep(0)
    overflow(stream)
    fetching.set()
    async with asyncio.timeout(5):
        await asyncio.wait({task})
    error = stream.terminal_error
    assert isinstance(error, PolyesterRealtimeOverflowError)
    assert error.__cause__ is None


@pytest.mark.asyncio
async def test_an_overflow_caused_by_a_retryable_refusal_is_itself_never_retryable(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    # The snapshot read is rate limited, as the SDK maps a 429 with
    # Retry-After: a refusal worth retrying.
    answer = ConnectError(Code.RESOURCE_EXHAUSTED, "rate limited")
    answer.http_status = 429  # type: ignore[attr-defined]
    answer.retry_after = 20.0  # type: ignore[attr-defined]
    refusal = map_connect_error(answer)
    assert is_retryable_error(refusal)
    reads = Reads(refusal, "snapshot")
    stream = managed_stream(reads)

    async def overflow_while_waiting(_delay: float) -> None:
        overflow(stream)
        await _real_sleep(0)

    monkeypatch.setattr(snapshot_then_stream, "_sleep", overflow_while_waiting)
    await requested_refresh(stream)
    error = stream.terminal_error
    assert isinstance(error, PolyesterRealtimeOverflowError)
    # The stream is closed and must be created again: the overflow is never
    # retryable, nor an unknown outcome, whatever its cause.
    assert not is_retryable_error(error)
    assert not mutation_outcome_unknown(error)
    assert error.retry_after is None
    assert error.status_code is None
    # The refusal's answer stays readable through the cause.
    assert error.__cause__ is refusal
    assert refusal.status_code == 429
    assert refusal.retry_after == 20.0
