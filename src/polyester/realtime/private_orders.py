"""Account order streams over the private WebSocket (``GET /v1/ws/private``).

One connection carries every account subscription. Each account has one
server subscription shared by all of its consumers. A subscription resumes
from its last applied cursor after a sequence gap, an expired token or a
reconnect; a snapshot is staged and installed only at ``snapshotEnd``.

Reconnects back off from 0.5 s, doubling to 10 s, jittered. A server at
capacity asks for more: the ``Retry-After`` of a refused upgrade or connect
token sets the least the next reconnect waits (at most 24 hours), and a
connection it closes with 1013 (try again later) reconnects no sooner than
one second. The pacing belongs to the stream, not to its consumers: when every
consumer has left and another subscribes, the next connect still waits out
what is left of the delay, and the backoff goes on from where it was.
"""

from __future__ import annotations

import asyncio
import contextlib
import secrets
import time
from collections.abc import Awaitable, Callable, Coroutine
from dataclasses import dataclass
from typing import Any, Literal
from urllib.parse import urlsplit, urlunsplit

from websockets.asyncio.client import ClientConnection
from websockets.exceptions import ConnectionClosed
from websockets.typing import Subprotocol

from polyester._answer import refused_upgrade
from polyester._wire import RETRY_AFTER_MAX_DELAY as RETRY_AFTER_MAX_DELAY
from polyester._wire import reconnect_delay
from polyester.codecs.decode.orders import OrderScales, PairSymbols
from polyester.codecs.decode.private_orders import (
    private_orders_from_proto,
    private_orders_unit_from_proto,
    stale_order_ids_from_proto,
)
from polyester.codecs.scalars import parse_account_id, rest_account_id
from polyester.errors import (
    PolyesterAuthError,
    PolyesterRealtimeError,
    PolyesterRealtimeOverflowError,
    PolyesterRedirectError,
    PolyesterResponseContractError,
    PolyesterValidationError,
)
from polyester.gen.orders.v1.orders_read_pb2 import Order as OrderPb
from polyester.gen.privatews.v1 import private_ws_pb2 as pb
from polyester.models.private_orders import (
    PrivateOrdersConnected,
    PrivateOrdersDisconnected,
    PrivateOrdersError,
    PrivateOrdersEvent,
    PrivateOrdersReady,
    PrivateOrdersSnapshot,
    PrivateOrdersStale,
)
from polyester.realtime._ws_log import WS_CLIENT_LOGGER
from polyester.realtime._ws_uri import checked_ws_uri, connect_without_redirects
from polyester.realtime.client import WS_MAX_MESSAGE_BYTES, AsyncSubscription

PRIVATE_WS_PATH = "/v1/ws/private"
PRIVATE_WS_SUBPROTOCOL = Subprotocol("polyester.v1.proto")
# The server sends a heartbeat every second; a connection silent this long is stale.
HEARTBEAT_TIMEOUT = 3.0
RECONNECT_BASE_DELAY = 0.5
RECONNECT_MAX_DELAY = 10.0
# A connection that stayed up this long resets the reconnect backoff.
STABLE_CONNECTION = 10.0
OPEN_TIMEOUT = 10.0
# How long the server may take to confirm a subscribe. Heartbeats keep the connection
# alive without answering it, so the heartbeat timeout cannot bound this.
SUBSCRIBE_ACK_TIMEOUT = 30.0
# A malformed frame (4400) and a rejected connect token (4403) recur on every reconnect.
TERMINAL_CLOSE_CODES = frozenset({4400, 4403})
HEARTBEAT_TIMEOUT_CLOSE_CODE = 4000
# Closes a connection whose own handling failed.
INTERNAL_ERROR_CLOSE_CODE = 1011
# The server sheds a connection with 1013 (try again later) at capacity; the
# reconnect after it waits at least TRY_AGAIN_LATER_DELAY seconds.
TRY_AGAIN_LATER_CLOSE_CODE = 1013
TRY_AGAIN_LATER_DELAY = 1.0
# Unexpected failures of the stream's own handling that recovery may retry: per
# account until its cursor moves, and per connection until every account it hit
# has moved its cursor. The last one ends the account (or the stream).
MAX_INTERNAL_FAILURES = 3
# What decoding a malformed frame raises; anything else is an internal failure.
DECODE_ERRORS = (PolyesterValidationError, PolyesterResponseContractError)

# Indirection so tests can record the reconnect delays.
_sleep = asyncio.sleep
# The clock reconnect deadlines are kept on; indirection so tests can control it.
_monotonic = time.monotonic


def _call_later(delay: float, callback: Callable[[], None]) -> asyncio.TimerHandle:
    """Run ``callback`` after ``delay`` seconds; indirection so tests can
    record the resubscribe delays."""
    return asyncio.get_running_loop().call_later(delay, callback)


def private_ws_url(api_url: str) -> str:
    """The private WebSocket URL on the API host (``wss://`` for ``https://``)."""
    parts = urlsplit(api_url.rstrip("/"))
    scheme = {"https": "wss", "http": "ws"}.get(parts.scheme, parts.scheme)
    return urlunsplit((scheme, parts.netloc, parts.path + PRIVATE_WS_PATH, "", ""))


def private_orders_channel(account_id: str | int) -> str:
    """The channel a subscribe token is minted for: its base form, naming the
    account by its REST ID (``acc_`` and base58). The subscribe frame itself
    still carries the account as a fixed64."""
    return f"private:spot:orders:{rest_account_id(account_id)}"


def _backoff_delay(attempt: int) -> float:
    """0.5 s doubling to 10 s, jittered over the upper half of each step."""
    ceiling = min(RECONNECT_MAX_DELAY, RECONNECT_BASE_DELAY * 2 ** (min(attempt, 16) + 1))
    return ceiling / 2 + (secrets.randbelow(1_000_001) / 1_000_000) * (ceiling / 2)


def _refused_delay(error: BaseException | None, attempt: int) -> float:
    """The reconnect delay after ``error``: the backoff, or the ``Retry-After``
    the refusal asked for when longer, up to 24 hours (``reconnect_delay``)."""
    return reconnect_delay(error, _backoff_delay(attempt))


def _is_terminal_token_error(exc: BaseException) -> bool:
    """A refused token stays refused, and so does a redirect of its request;
    other failures (timeouts, 5xx) are retried."""
    return isinstance(exc, (PolyesterAuthError, PolyesterRedirectError, PolyesterValidationError))


def _internal_error(exc: Exception) -> PolyesterRealtimeError:
    """An unexpected failure of the stream's own handling; ``exc`` is its cause."""
    error = PolyesterRealtimeError(f"private order stream failed: {type(exc).__name__}: {exc}")
    error.__cause__ = exc
    return error


class _SubscriptionFailure(Exception):
    """Applying a frame or running a task for one subscription failed unexpectedly."""

    def __init__(self, subscription: _Subscription, error: Exception) -> None:
        super().__init__(str(error))
        self.subscription = subscription
        self.error = error


def _cache_key(order_id: object) -> str:
    """An order ID as a key of the cached view.

    Only an exact ``str``: setting and popping such keys runs no code that can
    fail, so committing a staged change cannot stop part way.
    """
    if type(order_id) is not str:
        raise TypeError(f"order ID is a {type(order_id).__name__}, not a str")
    return order_id


def _request_error_code(code: int) -> str:
    try:
        return pb.RequestError.Code.Name(code)
    except ValueError:
        return str(code)


@dataclass(eq=False)
class _Consumer:
    queue: asyncio.Queue[PrivateOrdersEvent | None]
    subscription: AsyncSubscription[PrivateOrdersEvent]
    ready: asyncio.Future[None]
    # Joined a running subscription: the cached view follows its Connected.
    catch_up: bool = False
    # Got its Connected (and any replay): only then is it told anything else.
    joined: bool = False


@dataclass(eq=False)
class _Subscription:
    channel: str
    account: int
    consumers: list[_Consumer]
    # Server subscription ID; empty until Subscribed.
    sub: str = ""
    seq: int = 0
    # Last applied resume position, kept across resubscribes and reconnects.
    cursor: str = ""
    staged: list[OrderPb] | None = None
    # The live view as last applied, for consumers that join later. Kept as
    # received and decoded on replay, so a consumer gets it at the scales the
    # catalogs know when it joins, not when the orders arrived.
    orders: dict[str, OrderPb] | None = None
    # The last connection state consumers were told about.
    state: Literal["pending", "connected", "disconnected"] = "pending"
    stale: bool = False
    # The orders the last stale report named; empty when it covered the whole view.
    stale_order_ids: tuple[str, ...] = ()
    # The current server subscription reported Ready; reset on every new server subscription.
    ready: bool = False
    # The current server subscription sent Unavailable; reset on every new server subscription.
    unavailable_seen: bool = False
    # Subscribe attempts since the subscription last delivered data; drives retry backoff.
    retries: int = 0
    retry_handle: asyncio.TimerHandle | None = None
    # The server confirmed this subscription at least once.
    confirmed: bool = False
    # Unexpected failures attributed to it since its cursor last moved.
    failures: int = 0
    # A failure of the whole connection hit it and its cursor has not moved since.
    unrecovered: bool = False


@dataclass(frozen=True)
class _PendingRequest:
    kind: Literal["subscribe", "refresh"]
    subscription: _Subscription


@dataclass
class _Closed:
    code: int
    reason: str = ""


class PrivateOrderStream:
    """Account order streams over the private WebSocket."""

    def __init__(
        self,
        *,
        url: str,
        fetch_connect_token: Callable[[], Awaitable[str]],
        fetch_subscribe_token: Callable[[str], Awaitable[str]],
        max_queue_size: int = 1000,
        order_scales: OrderScales | None = None,
        order_symbols: PairSymbols | None = None,
    ) -> None:
        # A pair's (base, quote) quantity scales by symbol_id, to decode with.
        self.order_scales = order_scales
        # A pair's name by symbol_id, which quantities and prices are bound to.
        self.order_symbols = order_symbols
        self._url = url
        self._fetch_connect_token = fetch_connect_token
        self._fetch_subscribe_token = fetch_subscribe_token
        self._max_queue_size = max_queue_size
        self._subs: dict[str, _Subscription] = {}
        self._pending: dict[str, _PendingRequest] = {}
        self._by_sub: dict[str, _Subscription] = {}
        # IDs of Unsubscribe requests awaiting their answer.
        self._unsubscribing: set[str] = set()
        self._ws: ClientConnection | None = None
        self._authenticated = False
        self._outbox: asyncio.Queue[bytes] | None = None
        self._run_task: asyncio.Task[None] | None = None
        self._tasks: set[asyncio.Task[Any]] = set()
        # Work for this connection failed, for one subscription or the whole
        # connection; that connection's _run recovers from it.
        self._failure: tuple[ClientConnection, _Subscription | None, Exception] | None = None
        # Unexpected failures not attributed to one subscription, until every
        # subscription they hit has moved its cursor.
        self._failures = 0
        # The reconnect pacing, kept across a shutdown when every consumer
        # leaves: the backoff attempt, and the earliest time (on _monotonic)
        # the next connect may start.
        self._attempt = 0
        self._reconnect_at = 0.0
        # When the connection being served came up; None between connections.
        self._served_at: float | None = None
        self._request_seq = 0
        self._closed = False

    @property
    def active_accounts(self) -> int:
        """Accounts with at least one consumer."""
        return len(self._subs)

    async def subscribe(self, account_id: str | int) -> AsyncSubscription[PrivateOrdersEvent]:
        """Stream one account's orders.

        Returns once the server confirmed the subscription; the first event is
        ``PrivateOrdersConnected``. A failure before that raises. Later
        failures the stream recovers from arrive as ``PrivateOrdersError``
        events; one that ends the stream is raised from iteration.

        It never waits out a reconnect delay, which can be as long as a
        server's ``Retry-After``: joining an account the server already
        confirmed, or subscribing while the stream waits to reconnect, returns
        at once. The first event is still ``PrivateOrdersConnected`` (and the
        account's view, for a consumer that joins), when the stream resumes;
        a failure that ends the subscription before that is raised from
        iteration.
        """
        if self._closed:
            raise PolyesterRealtimeError("private order stream is closed")
        account = parse_account_id(account_id, "account_id")
        channel = private_orders_channel(account)
        consumer = self._new_consumer()
        s = self._subs.get(channel)
        if s is not None:
            s.consumers.append(consumer)
            try:
                self._catch_up(s, consumer)
            except Exception as exc:
                # Only this consumer's replay failed: it ends; the others keep going.
                s.consumers.remove(consumer)
                self._end_consumer(consumer, _internal_error(exc))
        else:
            s = _Subscription(channel=channel, account=account, consumers=[consumer])
            self._subs[channel] = s
            if self._ws is not None and self._authenticated:
                self._spawn(self._subscribe(self._ws, s), self._ws, s)
            elif self._run_task is None:
                self._run_task = asyncio.create_task(self._run())
                self._tasks.add(self._run_task)
                self._run_task.add_done_callback(self._tasks.discard)
        sub = s
        consumer.subscription._on_closed = lambda _closed: self._remove(sub, consumer)
        if not consumer.ready.done() and (s.confirmed or self._waiting_to_reconnect()):
            # Joins now; its Connected (and the view) follow on the resume.
            consumer.ready.set_result(None)
        try:
            await consumer.ready
        except BaseException:
            self._remove(sub, consumer)
            raise
        return consumer.subscription

    async def aclose(self) -> None:
        """Close the connection and end every consumer's iteration."""
        self._closed = True
        for s in list(self._subs.values()):
            self._clear_retry(s)
            for consumer in list(s.consumers):
                self._end_consumer(consumer, None)
            s.consumers.clear()
        self._subs.clear()
        self._shutdown()
        for task in [task for task in self._tasks if task is not asyncio.current_task()]:
            with contextlib.suppress(asyncio.CancelledError, Exception):
                await asyncio.wait_for(task, timeout=2.0)

    # --- consumers ------------------------------------------------------

    def _new_consumer(self) -> _Consumer:
        queue: asyncio.Queue[PrivateOrdersEvent | None] = asyncio.Queue(
            maxsize=self._max_queue_size
        )
        subscription = AsyncSubscription[PrivateOrdersEvent](queue=queue, close=asyncio.Event())
        ready: asyncio.Future[None] = asyncio.get_running_loop().create_future()
        return _Consumer(queue=queue, subscription=subscription, ready=ready)

    def _catch_up(self, s: _Subscription, consumer: _Consumer) -> None:
        """Give a consumer that joined a running subscription what the others know.

        ``Connected`` comes first, then the cached view. A consumer joining
        while the subscription is not connected gets both once it reconnects.
        """
        consumer.catch_up = True
        if s.state == "connected":
            self._deliver_to(s, consumer, PrivateOrdersConnected())

    def _cached_events(self, s: _Subscription) -> list[PrivateOrdersEvent]:
        """What a joining consumer is owed after its ``Connected``."""
        events: list[PrivateOrdersEvent] = []
        if s.orders is not None:
            # Each order decoded when it arrived, so this decode cannot fail.
            orders = private_orders_from_proto(
                s.orders.values(), scales=self.order_scales, symbols=self.order_symbols
            )
            events.append(PrivateOrdersSnapshot(orders=orders))
        if s.ready:
            events.append(PrivateOrdersReady())
        if s.stale:
            events.append(PrivateOrdersStale(stale=True, order_ids=list(s.stale_order_ids)))
        return events

    def _deliver(self, s: _Subscription, event: PrivateOrdersEvent) -> None:
        for consumer in list(s.consumers):
            self._deliver_to(s, consumer, event)

    def _deliver_to(self, s: _Subscription, consumer: _Consumer, event: PrivateOrdersEvent) -> None:
        if consumer not in s.consumers:
            return
        connected = isinstance(event, PrivateOrdersConnected)
        if not connected and not consumer.joined:
            # Its first event is Connected: until then it is told nothing; a
            # join that fails raises from subscribe().
            return
        # A joining consumer's replay is prepared before anything reaches it: if
        # that fails, the join stays pending and still owed its replay.
        events = [event, *self._cached_events(s)] if connected and consumer.catch_up else [event]
        for item in events:
            try:
                consumer.queue.put_nowait(item)
            except asyncio.QueueFull:
                # Never drop an update silently: fail this consumer only.
                s.consumers.remove(consumer)
                self._end_consumer(
                    consumer,
                    PolyesterRealtimeOverflowError(
                        "private order stream queue full; consumer too slow"
                    ),
                )
                if not s.consumers:
                    self._teardown(s)
                return
        if connected:
            consumer.catch_up = False
            consumer.joined = True
            if not consumer.ready.done():
                consumer.ready.set_result(None)

    def _end_consumer(self, consumer: _Consumer, error: BaseException | None) -> None:
        subscription = consumer.subscription
        if error is not None:
            subscription._set_error(error)
            if not consumer.ready.done():
                consumer.ready.set_exception(error)
        elif not consumer.ready.done():
            consumer.ready.set_exception(PolyesterRealtimeError("private order stream closed"))
        subscription._close.set()
        with contextlib.suppress(asyncio.QueueFull):
            consumer.queue.put_nowait(None)

    def _remove(self, s: _Subscription, consumer: _Consumer) -> None:
        if consumer not in s.consumers:
            return
        s.consumers.remove(consumer)
        self._end_consumer(consumer, None)
        if not s.consumers:
            self._teardown(s)

    def _report(self, s: _Subscription, kind: str, error: Exception) -> None:
        self._deliver(s, PrivateOrdersError(kind=kind, error=error))
        for consumer in list(s.consumers):
            if consumer.joined:
                consumer.subscription._notify_error(error)

    def _report_all(self, kind: str, error: Exception) -> None:
        for s in list(self._subs.values()):
            self._report(s, kind, error)

    def _fails_fast(self, s: _Subscription) -> bool:
        """Whether a failure ends ``s`` at once: the server never confirmed it
        and a consumer still waits in ``subscribe``, which then raises, as
        every SDK subscribe does. One whose consumers already joined (during
        a reconnect wait) stays, and is subscribed again on the reconnect."""
        return not s.confirmed and any(not consumer.ready.done() for consumer in s.consumers)

    def _fail(self, s: _Subscription, kind: str, error: Exception, *, terminal: bool) -> None:
        if terminal or self._fails_fast(s):
            self._terminate(s, error)
        else:
            self._report(s, kind, error)

    def _fail_all(self, kind: str, error: Exception, *, terminal: bool) -> None:
        for s in list(self._subs.values()):
            self._fail(s, kind, error, terminal=terminal)

    def _terminate(self, s: _Subscription, error: BaseException) -> None:
        if self._subs.get(s.channel) is not s:
            return
        consumers = list(s.consumers)
        told_disconnected = s.state != "connected"
        s.state = "disconnected"
        s.consumers.clear()
        self._teardown(s)
        for consumer in consumers:
            if not told_disconnected and consumer.joined:
                with contextlib.suppress(asyncio.QueueFull):
                    consumer.queue.put_nowait(PrivateOrdersDisconnected())
            self._end_consumer(consumer, error)

    def _terminate_all(self, error: BaseException) -> None:
        for s in list(self._subs.values()):
            self._terminate(s, error)

    # --- connection -----------------------------------------------------

    def _owns_connection(self) -> bool:
        """Whether the calling connection loop is still the stream's current one."""
        return bool(self._subs) and self._run_task is asyncio.current_task()

    async def _run(self) -> None:
        self._failures = 0
        try:
            # What is left of the last delay: every consumer may have left
            # during it, and another subscribed since.
            wait = self._reconnect_at - _monotonic()
            if wait > 0:
                await _sleep(wait)
            while self._owns_connection():
                try:
                    token = await self._fetch_connect_token()
                except asyncio.CancelledError:
                    raise
                except Exception as exc:
                    self._fail_all("connection_token", exc, terminal=_is_terminal_token_error(exc))
                    if not self._owns_connection():
                        return
                    # Never sooner than the Retry-After the token answer asked for.
                    await self._pace(_refused_delay(exc, self._attempt))
                    continue
                if not self._owns_connection():
                    return
                try:
                    ws = await connect_without_redirects(
                        checked_ws_uri(self._url),
                        subprotocols=[PRIVATE_WS_SUBPROTOCOL],
                        open_timeout=OPEN_TIMEOUT,
                        max_size=WS_MAX_MESSAGE_BYTES,
                        ping_interval=None,
                        close_timeout=1,
                        logger=WS_CLIENT_LOGGER,
                    )
                except asyncio.CancelledError:
                    raise
                except PolyesterRedirectError as exc:
                    # Following it would send the token to the redirect target.
                    self._fail_all("connection", exc, terminal=True)
                    return
                except Exception as exc:
                    message = f"private WebSocket connection failed: {exc}"
                    # A refused upgrade is an answer: its status and delay ride along.
                    error = refused_upgrade(exc, message) or PolyesterRealtimeError(message)
                    self._fail_all("connection", error, terminal=False)
                    if not self._owns_connection():
                        return
                    # Never sooner than the Retry-After the refusal asked for.
                    await self._pace(_refused_delay(error, self._attempt))
                    continue
                served_at = self._served_at = _monotonic()
                # Nothing of a frame that failed was applied: recovery resumes it
                # from the last applied cursor.
                try:
                    closed = await self._serve(ws, token)
                    failed = self._take_failure(ws)
                except asyncio.CancelledError:
                    raise
                except _SubscriptionFailure as exc:
                    closed = _Closed(INTERNAL_ERROR_CLOSE_CODE)
                    failed = (exc.subscription, exc.error)
                    self._take_failure(ws)
                except Exception as exc:
                    closed = _Closed(INTERNAL_ERROR_CLOSE_CODE)
                    failed = (None, exc)
                    self._take_failure(ws)
                self._served_at = None
                if _monotonic() - served_at >= STABLE_CONNECTION:
                    self._attempt = 0
                if not self._owns_connection():
                    return
                failure: PolyesterRealtimeError | None = None
                if failed is not None:
                    failure = _internal_error(failed[1])
                    self._charge(failed[0], failure)
                    if not self._owns_connection():
                        return
                elif closed.code in TERMINAL_CLOSE_CODES:
                    self._terminate_all(
                        PolyesterRealtimeError(
                            closed.reason or f"private WebSocket closed with code {closed.code}",
                            close_code=closed.code,
                        )
                    )
                    return
                # A close that reconnects is not an error; a failure of this
                # stream's own handling is, though it reconnects too.
                for s in list(self._subs.values()):
                    if self._fails_fast(s):
                        self._terminate(
                            s,
                            failure
                            or PolyesterRealtimeError(
                                f"private WebSocket closed with code {closed.code} "
                                "before the subscription was confirmed",
                                close_code=closed.code,
                            ),
                        )
                    elif s.state == "connected":
                        s.state = "disconnected"
                        self._deliver(s, PrivateOrdersDisconnected())
                if failure is not None:
                    self._report_all("internal", failure)
                if not self._owns_connection():
                    return
                delay = _backoff_delay(self._attempt)
                if closed.code == TRY_AGAIN_LATER_CLOSE_CODE:
                    delay = max(delay, TRY_AGAIN_LATER_DELAY)
                await self._pace(delay)
        except Exception as exc:
            # A failure outside a connection's handling leaves nothing to recover with.
            if self._owns_connection():
                self._terminate_all(_internal_error(exc))
        finally:
            if self._run_task is asyncio.current_task():
                self._run_task = None

    async def _pace(self, delay: float) -> None:
        """Wait ``delay`` seconds before the next connect, and step the backoff.
        The deadline is the stream's: a loop that starts after this one was
        stopped (every consumer left) waits out what is left of it."""
        self._reconnect_at = _monotonic() + delay
        self._attempt += 1
        await _sleep(delay)

    def _waiting_to_reconnect(self) -> bool:
        """Whether no connection is up and the next one waits out a delay."""
        return self._ws is None and self._reconnect_at > _monotonic()

    def _charge(self, s: _Subscription | None, error: PolyesterRealtimeError) -> None:
        """Count an unexpected failure; past the limit, end what keeps failing."""
        if s is not None and self._is_current(s):
            s.failures += 1
            if s.failures >= MAX_INTERNAL_FAILURES:
                self._terminate(s, error)
            return
        self._failures += 1
        for hit in self._subs.values():
            hit.unrecovered = True
        if self._failures >= MAX_INTERNAL_FAILURES:
            self._terminate_all(error)

    def _progressed(self, s: _Subscription, cursor: str) -> None:
        """``s`` applied data and moved from ``cursor``; only a move proves that
        what failed before is behind it. A failure of the whole connection is
        behind it only once every subscription it hit has moved: another
        account's progress says nothing about the one that keeps failing."""
        s.retries = 0
        if s.cursor == cursor:
            return
        s.failures = 0
        s.unrecovered = False
        if self._failures and not any(hit.unrecovered for hit in self._subs.values()):
            self._failures = 0

    def _take_failure(self, ws: ClientConnection) -> tuple[_Subscription | None, Exception] | None:
        """The failure work for ``ws`` recorded, if any; it is cleared."""
        failure = self._failure
        if failure is None or failure[0] is not ws:
            return None
        self._failure = None
        return failure[1], failure[2]

    async def _serve(self, ws: ClientConnection, token: str) -> _Closed:
        """Authenticate, subscribe every account, and read until the socket closes."""
        outbox: asyncio.Queue[bytes] = asyncio.Queue()
        self._ws = ws
        self._outbox = outbox
        # Outside _tasks, so a shutdown lets it flush the last unsubscribe; the
        # finally below ends it.
        writer = asyncio.create_task(self._write(ws, outbox))
        self._supervise(writer, ws)
        closed = _Closed(code=1000)
        try:
            self._send(ws, pb.ClientMessage(auth=pb.Auth(token=token)))
            self._authenticated = True
            for s in list(self._subs.values()):
                self._spawn(self._subscribe(ws, s), ws, s)
            while self._ws is ws:
                try:
                    raw = await asyncio.wait_for(ws.recv(), timeout=HEARTBEAT_TIMEOUT)
                except TimeoutError:
                    closed = _Closed(HEARTBEAT_TIMEOUT_CLOSE_CODE, "heartbeat timeout")
                    break
                except ConnectionClosed as exc:
                    frame = exc.rcvd
                    closed = _Closed(frame.code, frame.reason) if frame else _Closed(1006)
                    break
                self._on_frame(ws, raw)
        except Exception:
            closed = _Closed(INTERNAL_ERROR_CLOSE_CODE, "internal error")
            raise
        finally:
            writer.cancel()
            if self._ws is ws:
                self._detach()
            if closed.code in (HEARTBEAT_TIMEOUT_CLOSE_CODE, INTERNAL_ERROR_CLOSE_CODE):
                self._close_soon(ws, closed.code, closed.reason)
            else:
                self._close_soon(ws)
        return closed

    async def _write(self, ws: ClientConnection, outbox: asyncio.Queue[bytes]) -> None:
        with contextlib.suppress(ConnectionClosed):
            while True:
                await ws.send(await outbox.get())

    def _send(self, ws: ClientConnection, message: pb.ClientMessage) -> None:
        if self._ws is ws and self._outbox is not None:
            self._outbox.put_nowait(message.SerializeToString())

    def _detach(self) -> None:
        self._ws = None
        self._outbox = None
        self._authenticated = False
        self._pending.clear()
        self._by_sub.clear()
        self._unsubscribing.clear()
        for s in self._subs.values():
            self._clear_retry(s)
            s.sub = ""
            s.seq = 0
            s.staged = None
            s.ready = False

    def _shutdown(self) -> None:
        ws = self._ws
        # A connection that stayed up long enough resets the backoff, as when
        # it closes; a shorter one leaves it where it was.
        if self._served_at is not None and _monotonic() - self._served_at >= STABLE_CONNECTION:
            self._attempt = 0
        self._served_at = None
        self._detach()
        # A failure no loop will recover from now belongs to no later connection.
        self._failure = None
        current = asyncio.current_task()
        # A loop that is not cancelled here (it called this) sees it no longer owns the stream.
        self._run_task = None
        for task in list(self._tasks):
            if task is not current:
                task.cancel()
        if ws is not None:
            self._close_soon(ws)

    def _spawn(
        self,
        coro: Coroutine[Any, Any, Any],
        ws: ClientConnection,
        s: _Subscription | None = None,
    ) -> asyncio.Task[Any]:
        """Run work for connection ``ws`` (and subscription ``s``), supervised."""
        task = asyncio.create_task(coro)
        self._tasks.add(task)
        task.add_done_callback(self._tasks.discard)
        self._supervise(task, ws, s)
        return task

    def _supervise(
        self, task: asyncio.Task[Any], ws: ClientConnection, s: _Subscription | None = None
    ) -> None:
        """Make an unexpected failure of ``task`` a failure of its connection."""

        def done(task: asyncio.Task[Any]) -> None:
            if task.cancelled():
                return
            error = task.exception()
            if isinstance(error, Exception):
                self._fail_connection(ws, s, error)

        task.add_done_callback(done)

    def _fail_connection(
        self, ws: ClientConnection, s: _Subscription | None, error: Exception
    ) -> None:
        """Work for connection ``ws`` failed: drop it, and ``_run`` reports the
        failure and recovers as when a frame's handling fails."""
        if self._closed or not self._subs:
            return
        if self._ws is not ws:
            # Its connection is gone: it neither drops nor charges a later one.
            self._report_all("internal", _internal_error(error))
            return
        if self._failure is None or self._failure[0] is not ws:
            self._failure = (ws, s, error)
        self._close_soon(ws, INTERNAL_ERROR_CLOSE_CODE, "internal error")

    def _close_soon(self, ws: ClientConnection, code: int = 1000, reason: str = "") -> None:
        """Close a socket in the background; it no longer carries the stream."""
        task = asyncio.create_task(ws.close(code, reason))
        self._tasks.add(task)
        task.add_done_callback(self._tasks.discard)

    def _next_request_id(self) -> str:
        self._request_seq += 1
        return str(self._request_seq)

    # --- subscriptions --------------------------------------------------

    def _is_current(self, s: _Subscription) -> bool:
        return self._subs.get(s.channel) is s

    async def _subscribe(self, ws: ClientConnection, s: _Subscription) -> None:
        if not self._is_current(s):
            return
        request_id = self._next_request_id()
        request = _PendingRequest("subscribe", s)
        self._pending[request_id] = request
        try:
            token = await self._fetch_subscribe_token(s.channel)
        except asyncio.CancelledError:
            raise
        except Exception as exc:
            if self._pending.get(request_id) is not request:
                return
            del self._pending[request_id]
            self._fail(s, "subscription_token", exc, terminal=_is_terminal_token_error(exc))
            if self._is_current(s):
                # Never sooner than the Retry-After the token answer asked for.
                self._retry_subscribe(ws, s, exc)
            return
        if self._ws is not ws or self._pending.get(request_id) is not request:
            return
        self._send(
            ws,
            pb.ClientMessage(
                subscribe=pb.Subscribe(
                    id=request_id,
                    channel=pb.ORDERS,
                    account=s.account,
                    token=token,
                    cursor=s.cursor,
                )
            ),
        )
        asyncio.get_running_loop().call_later(
            SUBSCRIBE_ACK_TIMEOUT, self._expire_subscribe, ws, s, request_id, request
        )

    def _expire_subscribe(
        self,
        ws: ClientConnection,
        s: _Subscription,
        request_id: str,
        request: _PendingRequest,
    ) -> None:
        """Handle a subscribe the server never answered; a late answer is unsubscribed.

        A new subscription ends. A confirmed one reports it and subscribes again.
        """
        if self._pending.get(request_id) is not request:
            return
        error = PolyesterRealtimeError(
            "private order stream subscribe timed out: subscription not confirmed"
        )
        if not s.confirmed:
            self._terminate(s, error)
            return
        del self._pending[request_id]
        self._report(s, "subscribe", error)
        if self._ws is ws and self._is_current(s) and not s.sub:
            self._retry_subscribe(ws, s)

    def _retry_subscribe(
        self, ws: ClientConnection, s: _Subscription, error: BaseException | None = None
    ) -> None:
        """Subscribe again after a backoff that grows until the subscription
        delivers data, or the longer delay ``error``'s answer asked for."""
        self._clear_retry(s)

        def retry() -> None:
            s.retry_handle = None
            if self._ws is ws and self._is_current(s) and not s.sub:
                self._spawn(self._subscribe(ws, s), ws, s)

        s.retry_handle = _call_later(_refused_delay(error, s.retries), retry)
        s.retries += 1

    def _clear_retry(self, s: _Subscription) -> None:
        if s.retry_handle is not None:
            s.retry_handle.cancel()
        s.retry_handle = None

    async def _refresh(self, ws: ClientConnection, s: _Subscription) -> None:
        sub = s.sub
        try:
            token = await self._fetch_subscribe_token(s.channel)
        except asyncio.CancelledError:
            raise
        except Exception as exc:
            # An unrefreshed subscription ends with TOKEN_EXPIRED and resubscribes.
            if self._ws is ws and s.sub == sub:
                self._report(s, "subscription_token", exc)
            return
        if self._ws is not ws or s.sub != sub:
            return
        request_id = self._next_request_id()
        self._pending[request_id] = _PendingRequest("refresh", s)
        self._send(
            ws,
            pb.ClientMessage(
                subscribe_refresh=pb.SubscribeRefresh(id=request_id, sub=sub, token=token)
            ),
        )

    async def _reauthenticate(self, ws: ClientConnection) -> None:
        try:
            token = await self._fetch_connect_token()
        except asyncio.CancelledError:
            raise
        except Exception as exc:
            if self._ws is not ws:
                return
            if _is_terminal_token_error(exc):
                self._terminate_all(exc)
            else:
                self._report_all("connection_token", exc)
            return
        self._send(ws, pb.ClientMessage(auth=pb.Auth(token=token)))

    def _resubscribe(self, ws: ClientConnection, s: _Subscription) -> None:
        """Drop the server subscription and subscribe again from the last applied cursor:
        at once the first time, then with backoff until the subscription delivers data."""
        if s.sub:
            self._by_sub.pop(s.sub, None)
            self._unsubscribe(ws, s.sub)
        s.sub = ""
        s.seq = 0
        s.staged = None
        s.ready = False
        if s.retries > 0:
            self._retry_subscribe(ws, s)
        else:
            s.retries = 1
            self._spawn(self._subscribe(ws, s), ws, s)
        # Consumers see the gap as a disconnect and the replacement's Subscribed as a reconnect.
        if s.state == "connected":
            s.state = "disconnected"
            self._deliver(s, PrivateOrdersDisconnected())

    def _unsubscribe(self, ws: ClientConnection, sub: str) -> None:
        request_id = self._next_request_id()
        self._unsubscribing.add(request_id)
        self._send(ws, pb.ClientMessage(unsubscribe=pb.Unsubscribe(id=request_id, sub=sub)))

    def _teardown(self, s: _Subscription) -> None:
        if not self._is_current(s):
            return
        del self._subs[s.channel]
        self._clear_retry(s)
        ws = self._ws
        if ws is not None and s.sub:
            self._by_sub.pop(s.sub, None)
            self._unsubscribe(ws, s.sub)
        s.sub = ""
        for request_id, request in list(self._pending.items()):
            if request.subscription is s:
                del self._pending[request_id]
        if not self._subs:
            self._shutdown()

    # --- frames ---------------------------------------------------------

    def _on_frame(self, ws: ClientConnection, raw: str | bytes) -> None:
        if not isinstance(raw, bytes):
            self._report_all(
                "decode", PolyesterRealtimeError("expected a binary private WebSocket frame")
            )
            return
        msg = pb.ServerMessage()
        try:
            msg.ParseFromString(raw)
        except Exception as exc:
            # Its seq is lost too, so the next frame resubscribes on the gap.
            self._report_all(
                "decode", PolyesterRealtimeError(f"invalid private WebSocket frame: {exc}")
            )
            return
        kind = msg.WhichOneof("frame")

        if kind == "subscribed":
            self._on_subscribed(ws, msg)
            return
        if kind == "subscribe_refreshed":
            self._pending.pop(msg.subscribe_refreshed.id, None)
            return
        if kind == "unsubscribed" and msg.unsubscribed.id in self._unsubscribing:
            self._unsubscribing.discard(msg.unsubscribed.id)
            return
        if kind == "error":
            self._on_request_error(ws, msg.sub, msg.error)
            return
        if kind == "token_expiring":
            self._spawn(self._reauthenticate(ws), ws)
            return

        s = self._by_sub.get(msg.sub)
        if s is None:
            return
        try:
            self._on_subscription_frame(ws, s, msg, kind)
        except Exception as exc:
            raise _SubscriptionFailure(s, exc) from exc

    def _on_subscription_frame(
        self, ws: ClientConnection, s: _Subscription, msg: pb.ServerMessage, kind: str | None
    ) -> None:
        if msg.seq > 0:
            if msg.seq != s.seq + 1:
                self._resubscribe(ws, s)
                return
            s.seq = msg.seq

        if kind == "snapshot_begin":
            s.staged = []
        elif kind == "snapshot_page":
            if s.staged is not None:
                s.staged.extend(msg.snapshot_page.orders)
        elif kind == "snapshot_end":
            self._on_snapshot_end(ws, s, msg.snapshot_end)
        elif kind == "unit":
            self._on_unit(ws, s, msg.unit)
        elif kind == "covered":
            cursor = s.cursor
            s.cursor = msg.covered.cursor
            self._progressed(s, cursor)
        elif kind == "ready":
            # A resumed subscription on a quiet account delivers no data, only this.
            # It does not show that anything that failed has applied since.
            s.retries = 0
            if not s.ready:
                s.ready = True
                self._deliver(s, PrivateOrdersReady())
                # The server sends a still-current Unavailable before Ready: with
                # none on this subscription, the stale state kept across a resume
                # is over.
                if not s.unavailable_seen:
                    self._set_stale(s, False, ())
        elif kind == "unavailable":
            # Each report names everything still behind: it replaces the last one.
            s.unavailable_seen = True
            self._set_stale(s, True, tuple(stale_order_ids_from_proto(msg.unavailable)))
        elif kind == "available":
            self._set_stale(s, False, ())
        elif kind == "subscribe_expiring":
            self._spawn(self._refresh(ws, s), ws, s)
        elif kind == "unsubscribed":
            # The server ended it: its token expired, or for a reason this client does not know.
            self._by_sub.pop(s.sub, None)
            s.sub = ""
            self._resubscribe(ws, s)
        # resync_required: the next snapshot replaces the state. A frame kind this
        # SDK does not know is skipped; its seq was counted above.

    def _on_subscribed(self, ws: ClientConnection, msg: pb.ServerMessage) -> None:
        request = self._pending.get(msg.subscribed.id)
        if request is None or request.kind != "subscribe":
            # Its consumers left before the server confirmed it.
            if msg.sub:
                self._unsubscribe(ws, msg.sub)
            return
        del self._pending[msg.subscribed.id]
        s = request.subscription
        try:
            self._confirm(s, msg.sub)
        except Exception as exc:
            raise _SubscriptionFailure(s, exc) from exc

    def _confirm(self, s: _Subscription, sub: str) -> None:
        s.sub = sub
        s.seq = 0
        s.ready = False
        s.unavailable_seen = False
        s.confirmed = True
        self._by_sub[sub] = s
        if s.state != "connected":
            s.state = "connected"
            self._deliver(s, PrivateOrdersConnected())
        # The cached rows are as stale as before: the new subscription's
        # Unavailable, Available or Ready says what changed.

    def _set_stale(self, s: _Subscription, stale: bool, order_ids: tuple[str, ...]) -> None:
        """Record the stale state and tell consumers, once per change."""
        if (stale, order_ids) == (s.stale, s.stale_order_ids):
            return
        s.stale = stale
        s.stale_order_ids = order_ids
        self._deliver(s, PrivateOrdersStale(stale=stale, order_ids=list(order_ids)))

    def _on_snapshot_end(self, ws: ClientConnection, s: _Subscription, end: pb.SnapshotEnd) -> None:
        staged = s.staged
        s.staged = None
        if staged is None or len(staged) != end.count:
            s.cursor = ""
            self._resubscribe(ws, s)
            return
        try:
            orders = private_orders_from_proto(
                staged, scales=self.order_scales, symbols=self.order_symbols
            )
        except DECODE_ERRORS as exc:
            # A malformed snapshot: take a fresh one. Any other failure is the
            # stream's own and keeps the last applied cursor.
            self._report(s, "decode", exc)
            s.cursor = ""
            self._resubscribe(ws, s)
            return
        # Build the whole next state first: a failure leaves the last applied
        # view and cursor in place.
        view = {_cache_key(order.order_id): raw for order, raw in zip(orders, staged, strict=True)}
        event = PrivateOrdersSnapshot(orders=orders)
        cursor = s.cursor
        s.cursor = end.cursor
        s.orders = view
        self._progressed(s, cursor)
        self._deliver(s, event)

    def _on_unit(self, ws: ClientConnection, s: _Subscription, unit: pb.Unit) -> None:
        try:
            event = private_orders_unit_from_proto(
                unit, scales=self.order_scales, symbols=self.order_symbols
            )
        except DECODE_ERRORS as exc:
            # A malformed unit is not applied: resume from the cursor before it.
            self._report(s, "decode", exc)
            self._resubscribe(ws, s)
            return
        # Stage the whole change, upserts and removals, first: a failure applies
        # none of the unit, so the cursor before it still resumes it. The commit
        # below sets and pops exact str keys only, which cannot fail.
        upserts = {
            _cache_key(order.order_id): raw
            for order, raw in zip(event.orders, unit.orders, strict=True)
        }
        removals = [_cache_key(order_id) for order_id in event.removed_order_ids]
        cursor = s.cursor
        s.cursor = unit.next_cursor
        if s.orders is not None:
            s.orders.update(upserts)
            for order_id in removals:
                s.orders.pop(order_id, None)
        self._progressed(s, cursor)
        self._deliver(s, event)

    def _on_request_error(self, ws: ClientConnection, sub: str, error: pb.RequestError) -> None:
        if error.id and error.id in self._unsubscribing:
            self._unsubscribing.discard(error.id)
            return
        request = self._pending.get(error.id) if error.id else None
        # The answer to a request already answered, or whose subscription has since gone.
        if error.id and request is None:
            return
        if request is not None:
            del self._pending[error.id]
        s = request.subscription if request is not None else self._by_sub.get(sub)
        code = _request_error_code(error.code)
        realtime_error = PolyesterRealtimeError(
            error.message or f"private order stream request failed: {code}",
            code=code,
        )
        if s is None:
            self._report_all("request", realtime_error)
            return
        if request is not None and request.kind == "subscribe":
            if error.code == pb.RequestError.CURSOR_INVALID:
                s.cursor = ""
                self._spawn(self._subscribe(ws, s), ws, s)
                return
            self._terminate(s, realtime_error)
            return
        if error.code == pb.RequestError.SUBSCRIPTION_UNKNOWN and s.sub == sub:
            self._by_sub.pop(s.sub, None)
            s.sub = ""
            self._resubscribe(ws, s)
            return
        self._report(s, request.kind if request is not None else "request", realtime_error)
