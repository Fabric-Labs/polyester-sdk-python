"""The private order stream while it waits to reconnect.

A consumer that joins an account whose subscription the server already
confirmed joins at once, even while the stream waits out a reconnect delay (a
``Retry-After`` of up to a day): ``subscribe`` returns without waiting for the
reconnect, and the consumer receives ``Connected`` and the account's view
when the stream resumes. The reconnect pacing outlives the consumers: once
every consumer has left, a new subscribe still waits out what is left of the
delay, and keeps the backoff where it was.

The stream's clock is a controlled one: its sleeps wait for the test to
advance the clock, and nothing here depends on how much real time passes.
"""

from __future__ import annotations

import asyncio
from collections.abc import AsyncIterator
from types import SimpleNamespace
from typing import Any

import pytest
import pytest_asyncio

from polyester import PolyesterAuthError, format_public_id
from polyester.models import (
    PrivateOrdersConnected,
    PrivateOrdersDisconnected,
    PrivateOrdersError,
    PrivateOrdersSnapshot,
)
from polyester.realtime import private_orders
from polyester.realtime.client import AsyncSubscription
from polyester.realtime.private_orders import PrivateOrderStream, private_ws_url
from tests.unit.test_private_orders_reconnect_pacing import RefusingServer
from tests.unit.test_private_orders_stream import (
    ACCOUNT_B,
    ACCOUNT_B58,
    EVENT_TIMEOUT,
    FakeConnection,
    Tokens,
    next_event,
    order,
)

HOUR = 60 * 60.0
# The jittered backoff at its lowest: the first reconnect waits 0.5 s.
MIN_JITTER_FIRST = 0.5
# Loop turns that let in-process work run; no I/O is awaited in between.
TURNS = 50


class FakeClock:
    """A monotonic clock that moves only when the test advances it. A sleep
    waits until the clock reaches its deadline."""

    def __init__(self) -> None:
        self.now = 1_000.0
        self.slept: list[float] = []
        self._waiters: list[tuple[float, asyncio.Future[None]]] = []
        # Set whenever a sleep starts; a test awaits it instead of counting turns.
        self.started: asyncio.Event | None = None

    def monotonic(self) -> float:
        return self.now

    async def sleep(self, delay: float) -> None:
        self.slept.append(delay)
        if delay <= 0:
            await asyncio.sleep(0)
            return
        future: asyncio.Future[None] = asyncio.get_running_loop().create_future()
        self._waiters.append((self.now + delay, future))
        if self.started is not None:
            self.started.set()
        await future

    def waiting(self) -> list[float]:
        """What each pending sleep has left to wait, soonest first."""
        return sorted(at - self.now for at, future in self._waiters if not future.done())

    def advance(self, seconds: float) -> None:
        self.now += seconds
        for at, future in self._waiters:
            if at <= self.now and not future.done():
                future.set_result(None)
        self._waiters = [(at, f) for at, f in self._waiters if not f.done()]


async def turns(n: int = TURNS) -> None:
    for _ in range(n):
        await asyncio.sleep(0)


async def until_waiting(clock: FakeClock) -> None:
    """Wait until the stream sleeps on ``clock``: for its next sleep to start,
    whatever I/O comes first (a refused upgrade is a real loopback request).
    The timeout only guards against a hang, as ``next_event``'s does."""
    while not clock.waiting():
        clock.started = asyncio.Event()
        await asyncio.wait_for(clock.started.wait(), EVENT_TIMEOUT)


@pytest.fixture
def clock(monkeypatch: pytest.MonkeyPatch) -> FakeClock:
    fake = FakeClock()
    monkeypatch.setattr(private_orders, "RECONNECT_BASE_DELAY", 0.5)
    monkeypatch.setattr(private_orders, "RECONNECT_MAX_DELAY", 10.0)
    monkeypatch.setattr(private_orders, "secrets", SimpleNamespace(randbelow=lambda _n: 0))
    monkeypatch.setattr(private_orders, "_sleep", fake.sleep)
    monkeypatch.setattr(private_orders, "_monotonic", fake.monotonic, raising=False)
    return fake


@pytest_asyncio.fixture(loop_scope="function")
async def server() -> AsyncIterator[RefusingServer]:
    fake = RefusingServer()
    await fake.start()
    yield fake
    await fake.aclose()


@pytest.fixture
def tokens() -> Tokens:
    return Tokens()


@pytest_asyncio.fixture(loop_scope="function")
async def stream(server: RefusingServer, tokens: Tokens) -> AsyncIterator[PrivateOrderStream]:
    s = PrivateOrderStream(
        url=private_ws_url(server.api_url),
        fetch_connect_token=tokens.connect,
        fetch_subscribe_token=tokens.subscribe,
    )
    yield s
    await s.aclose()


async def connected(
    server: RefusingServer, stream: PrivateOrderStream
) -> tuple[AsyncSubscription[Any], FakeConnection]:
    """A confirmed subscription with a one-order view (cursor ``c1``)."""
    task = asyncio.create_task(stream.subscribe(ACCOUNT_B58))
    conn = await server.next_connection()
    await conn.expect("auth")
    await conn.confirm("s1")
    sub = await task
    assert isinstance(await next_event(sub), PrivateOrdersConnected)
    await conn.snapshot("s1", "c1", [order(1)])
    assert isinstance(await next_event(sub), PrivateOrdersSnapshot)
    return sub, conn


async def refused_for_an_hour(
    server: RefusingServer, clock: FakeClock, sub: AsyncSubscription[Any], conn: FakeConnection
) -> None:
    """Drop the connection and refuse the reconnect with ``Retry-After`` of an
    hour; the stream then waits out that hour."""
    server.refuse(503, {"Retry-After": str(int(HOUR))})
    await conn.close(1001)
    assert isinstance(await next_event(sub), PrivateOrdersDisconnected)
    # The reconnect after the backoff is the one refused.
    await until_waiting(clock)
    assert clock.waiting() == [MIN_JITTER_FIRST]
    clock.advance(MIN_JITTER_FIRST)
    assert isinstance(await next_event(sub), PrivateOrdersError)
    await until_waiting(clock)
    assert clock.waiting() == [HOUR]


async def resumed(server: RefusingServer, clock: FakeClock, sub: str = "s2") -> FakeConnection:
    """Advance the clock past the wait; the stream reconnects and resumes."""
    clock.advance(HOUR)
    conn = await server.next_connection()
    await conn.expect("auth")
    assert (await conn.confirm(sub)).cursor == "c1"
    return conn


async def test_a_consumer_joining_during_a_retry_after_wait_joins_at_once(
    server: RefusingServer, stream: PrivateOrderStream, clock: FakeClock
) -> None:
    first, conn = await connected(server, stream)
    await refused_for_an_hour(server, clock, first, conn)

    join = asyncio.create_task(stream.subscribe(ACCOUNT_B58))
    await turns()
    # Joined without the clock moving: the hour is still ahead.
    assert join.done()
    assert clock.waiting() == [HOUR]
    joined = join.result()
    assert joined.is_alive

    await resumed(server, clock)
    # Both hear the resume; the joiner gets the account's view after it.
    assert isinstance(await next_event(first), PrivateOrdersConnected)
    assert isinstance(await next_event(joined), PrivateOrdersConnected)
    view = await next_event(joined)
    assert isinstance(view, PrivateOrdersSnapshot)
    assert [o.order_id for o in view.orders] == [first_order_id()]


async def test_a_consumer_joining_during_a_backoff_wait_joins_at_once(
    server: RefusingServer, stream: PrivateOrderStream, clock: FakeClock
) -> None:
    first, conn = await connected(server, stream)
    await conn.close(1001)
    assert isinstance(await next_event(first), PrivateOrdersDisconnected)
    await until_waiting(clock)
    assert clock.waiting() == [MIN_JITTER_FIRST]

    join = asyncio.create_task(stream.subscribe(ACCOUNT_B58))
    await turns()
    assert join.done()
    joined = join.result()

    clock.advance(MIN_JITTER_FIRST)
    second = await server.next_connection()
    await second.expect("auth")
    assert (await second.confirm("s2")).cursor == "c1"
    assert isinstance(await next_event(joined), PrivateOrdersConnected)
    assert isinstance(await next_event(joined), PrivateOrdersSnapshot)


async def test_a_consumer_that_joined_during_the_wait_hears_a_terminal_failure_from_iteration(
    server: RefusingServer, stream: PrivateOrderStream, clock: FakeClock, tokens: Tokens
) -> None:
    first, conn = await connected(server, stream)
    await refused_for_an_hour(server, clock, first, conn)
    join = asyncio.create_task(stream.subscribe(ACCOUNT_B58))
    await turns()
    joined = join.result()

    # The reconnect's connect token is refused for good: the stream ends.
    tokens.connect_error = PolyesterAuthError("forbidden", status_code=403)
    clock.advance(HOUR)
    with pytest.raises(PolyesterAuthError):
        await next_event(joined)
    assert not joined.is_alive


async def test_a_subscribe_after_every_consumer_left_waits_out_the_retry_after(
    server: RefusingServer, stream: PrivateOrderStream, clock: FakeClock, tokens: Tokens
) -> None:
    first, conn = await connected(server, stream)
    await refused_for_an_hour(server, clock, first, conn)
    fetched = tokens.connect_calls

    # Every consumer leaves during the wait, and another subscribes later.
    await first.aclose()
    clock.advance(HOUR / 4)
    again = asyncio.create_task(stream.subscribe(ACCOUNT_B58))
    await turns()
    # It waits what is left of the hour: no connect token is fetched before.
    assert clock.waiting() == [HOUR * 3 / 4]
    assert tokens.connect_calls == fetched
    # The subscriber joins at once, as during any wait.
    assert again.done()
    sub = again.result()

    clock.advance(HOUR * 3 / 4)
    conn = await server.next_connection()
    await conn.expect("auth")
    await conn.confirm("s2")
    assert isinstance(await next_event(sub), PrivateOrdersConnected)


async def test_a_subscribe_after_every_consumer_left_keeps_the_backoff(
    server: RefusingServer, stream: PrivateOrderStream, clock: FakeClock
) -> None:
    first, conn = await connected(server, stream)
    # Two reconnects refused without Retry-After: the backoff steps 0.5 s, 1 s, 2 s.
    server.refuse(503, {})
    server.refuse(503, {})
    await conn.close(1001)
    assert isinstance(await next_event(first), PrivateOrdersDisconnected)
    await until_waiting(clock)
    assert clock.waiting() == [MIN_JITTER_FIRST]
    clock.advance(MIN_JITTER_FIRST)
    assert isinstance(await next_event(first), PrivateOrdersError)
    await until_waiting(clock)
    assert clock.waiting() == [1.0]

    # Every consumer leaves; a new subscribe still owes the 1 s step.
    await first.aclose()
    again = asyncio.create_task(stream.subscribe(ACCOUNT_B58))
    await turns()
    assert clock.waiting() == [1.0]
    sub = again.result()

    # That reconnect is refused too, and backs off 2 s, as without the gap.
    # The new consumer has not joined yet, so no event reports the refusal:
    # the next sleep starting is what shows the refused upgrade was handled.
    clock.advance(1.0)
    await until_waiting(clock)
    assert clock.waiting() == [2.0]
    assert len(server.ws_paths) == 3

    clock.advance(2.0)
    conn = await server.next_connection()
    await conn.expect("auth")
    await conn.confirm("s2")
    assert isinstance(await next_event(sub), PrivateOrdersConnected)


async def test_a_new_account_subscribed_during_the_wait_returns_at_once_and_outlasts_a_refusal(
    server: RefusingServer, stream: PrivateOrderStream, clock: FakeClock
) -> None:
    first, conn = await connected(server, stream)
    await refused_for_an_hour(server, clock, first, conn)

    other = asyncio.create_task(stream.subscribe(format_public_id("account", ACCOUNT_B)))
    await turns()
    assert other.done()
    joined = other.result()

    # The reconnect is refused again: the new account's subscription stays,
    # since nothing waits on it in subscribe, and is subscribed on the reconnect.
    server.refuse(503, {"Retry-After": str(int(HOUR))})
    clock.advance(HOUR)
    assert isinstance(await next_event(first), PrivateOrdersError)
    await until_waiting(clock)
    assert clock.waiting() == [HOUR]
    assert joined.is_alive

    clock.advance(HOUR)
    conn = await server.next_connection()
    await conn.expect("auth")
    assert (await conn.confirm("s2")).cursor == "c1"
    await conn.confirm("s3")
    assert isinstance(await next_event(first), PrivateOrdersConnected)
    assert isinstance(await next_event(joined), PrivateOrdersConnected)


def first_order_id() -> str:
    """The order ID the one-order view carries."""
    return format_public_id("order", 1)


@pytest.mark.parametrize(("up_for", "next_step"), [(10.0, MIN_JITTER_FIRST), (1.0, 1.0)])
async def test_a_connection_every_consumer_leaves_resets_the_backoff_only_once_stable(
    server: RefusingServer,
    stream: PrivateOrderStream,
    clock: FakeClock,
    up_for: float,
    next_step: float,
) -> None:
    first, conn = await connected(server, stream)
    # A reconnect after the first backoff step: the next step would be 1 s.
    await conn.close(1001)
    assert isinstance(await next_event(first), PrivateOrdersDisconnected)
    await until_waiting(clock)
    clock.advance(MIN_JITTER_FIRST)
    second = await server.next_connection()
    await second.expect("auth")
    await second.confirm("s2")
    assert isinstance(await next_event(first), PrivateOrdersConnected)

    # Every consumer leaves while it is up; another subscribes, and its
    # connection is dropped.
    clock.advance(up_for)
    await first.aclose()
    again = asyncio.create_task(stream.subscribe(ACCOUNT_B58))
    third = await server.next_connection()
    await third.expect("auth")
    await third.confirm("s3")
    sub = await again
    assert isinstance(await next_event(sub), PrivateOrdersConnected)
    await third.close(1001)
    assert isinstance(await next_event(sub), PrivateOrdersDisconnected)
    await until_waiting(clock)
    # Ten seconds up reset the backoff, as a close would have; one did not.
    assert clock.waiting() == [next_step]
