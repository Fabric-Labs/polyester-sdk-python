"""How long the realtime streams wait before they reconnect or resubscribe
after a refusal.

A server at capacity refuses the WebSocket upgrade, or a token request, with
``Retry-After``. Every realtime reconnect and resubscribe then waits the
longer of its backoff and the delay asked for, up to 24 hours; a failure that
asked for none waits the backoff. The jitter is pinned or the backoff fixed,
and each wait is recorded instead of waited, so every delay is exact and none
is slept.
"""

from __future__ import annotations

import asyncio
from collections.abc import Callable
from types import SimpleNamespace
from typing import Any

import pytest
from websockets.datastructures import Headers
from websockets.exceptions import InvalidStatus
from websockets.http11 import Response

from polyester._answer import attach_answer, refused_upgrade
from polyester.errors import PolyesterRealtimeError
from polyester.gen.privatews.v1 import private_ws_pb2 as pb
from polyester.models import PrivateOrdersSnapshot
from polyester.realtime import client as realtime_client
from polyester.realtime import private_orders, resubscribe, snapshot_then_stream
from polyester.realtime.client import AsyncRealtimeClient, _ReconnectBackoff
from polyester.realtime.events import Disconnected, Resumed
from polyester.realtime.private_orders import PrivateOrderStream, private_ws_url
from polyester.realtime.resubscribe import (
    ResubscribeAttempt,
    ResubscribeTiming,
    ServerUnsubscribedError,
    SubaccountAccess,
)
from polyester.realtime.snapshot_then_stream import AsyncSnapshotThenStreamSubscription
from tests.unit.test_private_orders_stream import (
    FakePrivateWsServer,
    Tokens,
    next_event,
    open_stream,
    order,
)
from tests.unit.test_realtime_client import ACK_CONNECT, ACK_SUBSCRIBE

DAY = 24 * 60 * 60.0
BACKOFF = 0.5

_real_sleep = asyncio.sleep

# (Retry-After header, the wait it sets); None sends no Retry-After.
CASES = [("30", 30.0), ("172800", DAY), (None, BACKOFF)]


def refused_upgrade_error(retry_after: str | None) -> InvalidStatus:
    headers = Headers({"Retry-After": retry_after} if retry_after is not None else {})
    return InvalidStatus(Response(503, "Service Unavailable", headers, b""))


def refused_answer(retry_after: str | None) -> PolyesterRealtimeError:
    """A refusal that came from an HTTP answer, such as a token request's."""
    headers = Headers({"Retry-After": retry_after} if retry_after is not None else {})
    error = PolyesterRealtimeError("refused")
    attach_answer(error, 503, headers)
    return error


def recorder(monkeypatch: pytest.MonkeyPatch, module: Any) -> list[float]:
    """Record every wait of ``module``'s ``_sleep`` instead of waiting it."""
    recorded: list[float] = []

    async def record(delay: float) -> None:
        recorded.append(delay)
        await _real_sleep(0)

    monkeypatch.setattr(module, "_sleep", record)
    return recorded


def test_reconnect_delay_is_the_longer_of_backoff_and_retry_after_up_to_a_day() -> None:
    from polyester._wire import RETRY_AFTER_MAX_DELAY, reconnect_delay

    assert RETRY_AFTER_MAX_DELAY == DAY
    assert reconnect_delay(refused_answer("30"), BACKOFF) == 30.0
    assert reconnect_delay(refused_answer("172800"), BACKOFF) == DAY
    assert reconnect_delay(refused_answer("1e300"), BACKOFF) == DAY
    assert reconnect_delay(refused_answer("0.1"), BACKOFF) == BACKOFF
    assert reconnect_delay(refused_answer(None), BACKOFF) == BACKOFF
    assert reconnect_delay(RuntimeError("connection reset"), BACKOFF) == BACKOFF
    assert reconnect_delay(None, BACKOFF) == BACKOFF


class _CentrifugoWS:
    """A connection that acknowledges the connect and the subscribe, then
    drops (``drop``) or stays open."""

    subprotocol = "centrifuge-protobuf"

    def __init__(self, *, drop: bool) -> None:
        self.messages = [ACK_CONNECT, ACK_SUBSCRIBE]
        self.drop = drop

    async def __aenter__(self) -> _CentrifugoWS:
        return self

    async def __aexit__(self, *args: Any) -> None:
        return None

    async def send(self, payload: bytes) -> None:
        return None

    async def recv(self) -> bytes:
        if self.messages:
            return self.messages.pop(0)
        if self.drop:
            raise RuntimeError("connection closed")
        await asyncio.Event().wait()
        raise AssertionError("unreachable")


@pytest.mark.asyncio
@pytest.mark.parametrize(("retry_after", "want"), CASES)
async def test_subscription_reconnect_waits_a_refused_upgrades_retry_after(
    monkeypatch: pytest.MonkeyPatch, retry_after: str | None, want: float
) -> None:
    # The connection drops; the reconnect is refused; the next one is up.
    delays = recorder(monkeypatch, realtime_client)
    monkeypatch.setattr(_ReconnectBackoff, "next_delay", lambda _self: BACKOFF)
    connects = iter(
        [
            lambda: _CentrifugoWS(drop=True),
            lambda: (_ for _ in ()).throw(refused_upgrade_error(retry_after)),
            lambda: _CentrifugoWS(drop=False),
        ]
    )
    monkeypatch.setattr(
        realtime_client.websockets, "connect", lambda *_args, **_kwargs: next(connects)()
    )
    client = AsyncRealtimeClient("wss://api.devnet.polyester.com")
    subscription = await client.subscribe_proto(
        "public:spot:market:trades:1:proto", decode=lambda payload: payload
    )
    async with asyncio.timeout(5):
        assert isinstance(await anext(subscription), Disconnected)
        assert isinstance(await anext(subscription), Resumed)
    await subscription.aclose()
    await client.aclose()
    # After the drop, the backoff; after the refusal, what it asked for.
    assert delays == [BACKOFF, want]


@pytest.mark.asyncio
@pytest.mark.parametrize(("retry_after", "want"), CASES)
async def test_resume_after_a_server_unsubscribe_waits_a_refusals_retry_after(
    monkeypatch: pytest.MonkeyPatch, retry_after: str | None, want: float
) -> None:
    # The subscription the server ended is resumed after a list read: the
    # first resume attempt was refused (its error on the attempt), then a
    # read of the sub-accounts is refused, then one succeeds.
    delays = recorder(monkeypatch, resubscribe)
    monkeypatch.setattr(resubscribe, "secrets", SimpleNamespace(randbelow=lambda _n: 0))
    account = 7
    client = SimpleNamespace(_credentials=object(), _api_url="https://api.test", _closed=False)
    access = SubaccountAccess(
        client,  # type: ignore[arg-type]
        ResubscribeTiming(max_attempts=6, initial_backoff=2 * BACKOFF, read_interval=0),
    )
    reads: list[Callable[[], set[int]]] = [
        lambda: (_ for _ in ()).throw(refused_answer(retry_after)),
        lambda: {account},
    ]

    async def fetch_listed() -> set[int]:
        return reads.pop(0)()

    monkeypatch.setattr(access, "_fetch_listed", fetch_listed)
    monkeypatch.setattr(resubscribe, "subaccount_channel_id", lambda _channel: account)
    attempt = ResubscribeAttempt(
        unsubscribed=ServerUnsubscribedError(3500, "access changed"), backoff_cap=2 * BACKOFF
    )
    attempt.last_error = refused_answer(retry_after)
    async with asyncio.timeout(5):
        await access.await_resume("private:ledger:balances:acc_x:proto", attempt)
    # Each wait follows a refusal: the failed attempt's, then the read's. The
    # backoff doubles from 0.5 s; a Retry-After longer than it wins.
    assert delays == [max(BACKOFF, want), max(2 * BACKOFF, want)]


@pytest.mark.asyncio
async def test_resume_after_a_resubscribe_that_came_up_waits_the_backoff(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    # A refused attempt's Retry-After paces only the wait after it: once the
    # resumed subscription is up (note_ready), the server ending it again
    # waits the backoff, not that earlier delay.
    delays = recorder(monkeypatch, resubscribe)
    monkeypatch.setattr(resubscribe, "secrets", SimpleNamespace(randbelow=lambda _n: 0))
    account = 7
    client = SimpleNamespace(_credentials=object(), _api_url="https://api.test", _closed=False)
    access = SubaccountAccess(
        client,  # type: ignore[arg-type]
        ResubscribeTiming(max_attempts=6, initial_backoff=2 * BACKOFF, read_interval=0),
    )

    async def fetch_listed() -> set[int]:
        return {account}

    monkeypatch.setattr(access, "_fetch_listed", fetch_listed)
    monkeypatch.setattr(resubscribe, "subaccount_channel_id", lambda _channel: account)
    attempt = ResubscribeAttempt(
        unsubscribed=ServerUnsubscribedError(3500, "access changed"), backoff_cap=2 * BACKOFF
    )
    attempt.last_error = refused_answer("172800")
    attempt.note_ready()
    assert attempt.last_error is None
    async with asyncio.timeout(5):
        await access.await_resume("private:ledger:balances:acc_x:proto", attempt)
    assert delays == [BACKOFF]


class _FakeRealtime:
    """Subscriptions whose outcomes are queued: a subscription that ends at
    once, or an exception its subscribe raises."""

    _closed = False

    def __init__(self, outcomes: list[BaseException | None]) -> None:
        self.outcomes = outcomes

    def _track_managed(self, _stream: Any) -> None:
        return None

    def _untrack_managed(self, _stream: Any) -> None:
        return None

    async def subscribe_proto(self, channel: str, *, decode: Any) -> Any:
        outcome = self.outcomes.pop(0) if self.outcomes else asyncio.CancelledError()
        if outcome is not None:
            raise outcome
        return _EndedSubscription()


class _EndedSubscription:
    error: BaseException | None = None

    def __aiter__(self) -> _EndedSubscription:
        return self

    async def __anext__(self) -> Any:
        raise StopAsyncIteration

    async def aclose(self) -> None:
        return None


@pytest.mark.asyncio
async def test_managed_stream_resubscribe_waits_a_refusals_retry_after(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    # An order book or market overview stream subscribes again after its
    # subscription ended: a refused subscribe waits what it asked for.
    delays = recorder(monkeypatch, snapshot_then_stream)
    monkeypatch.setattr(_ReconnectBackoff, "next_delay", lambda _self: BACKOFF)

    # What a refused subscribe raises: the upgrade's refusal, with its answer.
    def refused(retry_after: str | None) -> BaseException:
        error = refused_upgrade(refused_upgrade_error(retry_after), "refused")
        assert error is not None
        return error

    realtime = _FakeRealtime(
        [
            None,  # the first subscription, which ends
            refused("30"),
            refused("172800"),
            refused(None),
        ]
    )

    async def snapshot() -> str:
        return "snapshot"

    stream: AsyncSnapshotThenStreamSubscription[str, bytes, bytes] = (
        AsyncSnapshotThenStreamSubscription(
            realtime=realtime,  # type: ignore[arg-type]
            channel="public:spot:market:depth:1:proto",
            decode=lambda data: data,
            fetch_snapshot=snapshot,
            read_publication=lambda item: [item],
            apply_snapshot=lambda _snapshot, _buffered: None,
            apply_live_publications=lambda _items: None,
        )
    )
    await stream.start()
    async with asyncio.timeout(5):
        while len(delays) < 4:
            await _real_sleep(0)
    await stream.aclose()
    # After the ended subscription, the backoff; then each refusal's delay,
    # up to a day; a refusal that asked for none, the backoff.
    assert delays[:4] == [BACKOFF, 30.0, DAY, BACKOFF]


@pytest.mark.asyncio
@pytest.mark.parametrize(("retry_after", "want"), CASES)
async def test_private_resubscribe_waits_a_refused_subscription_tokens_retry_after(
    monkeypatch: pytest.MonkeyPatch, retry_after: str | None, want: float
) -> None:
    # A confirmed private order subscription subscribes again on its
    # connection after a sequence gap; that subscription token request is
    # refused, and the next try waits.
    monkeypatch.setattr(private_orders, "RECONNECT_BASE_DELAY", BACKOFF / 2)
    monkeypatch.setattr(private_orders, "RECONNECT_MAX_DELAY", 10.0)
    monkeypatch.setattr(private_orders, "secrets", SimpleNamespace(randbelow=lambda _n: 0))
    delays: list[float] = []

    def call_later(delay: float, callback: Callable[[], None]) -> asyncio.TimerHandle:
        delays.append(delay)
        return asyncio.get_running_loop().call_later(0, callback)

    monkeypatch.setattr(private_orders, "_call_later", call_later)

    class RefusingTokens(Tokens):
        refuse_next = False

        async def subscribe(self, channel: str) -> str:
            if self.refuse_next:
                self.refuse_next = False
                raise refused_answer(retry_after)
            return await super().subscribe(channel)

    server = FakePrivateWsServer()
    await server.start()
    tokens = RefusingTokens()
    stream = PrivateOrderStream(
        url=private_ws_url(server.api_url),
        fetch_connect_token=tokens.connect,
        fetch_subscribe_token=tokens.subscribe,
    )
    try:
        sub, conn = await open_stream(server, stream)
        await conn.snapshot("s1", "c1", [order(1)])
        assert isinstance(await next_event(sub), PrivateOrdersSnapshot)
        tokens.refuse_next = True
        await conn.send("s1", 5, unit=pb.Unit(prev_cursor="c1", next_cursor="c9"))
        # The retry, once its wait is recorded, subscribes from the cursor.
        assert (await conn.expect("subscribe")).cursor == "c1"
        await sub.aclose()
    finally:
        await stream.aclose()
        await server.aclose()
    # The first retry's backoff is 0.5 s (its jitter pinned low).
    assert delays == [want]
