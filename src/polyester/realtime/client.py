from __future__ import annotations

import asyncio
import contextlib
import secrets
import time
from collections import deque
from collections.abc import AsyncIterator, Callable, Sequence
from typing import TYPE_CHECKING, Any, Generic, TypeVar

import pyqwest
import websockets
from websockets.asyncio.client import ClientConnection
from websockets.typing import Subprotocol

from polyester._answer import refused_upgrade
from polyester._closing import Closing
from polyester._update_warning import note_response
from polyester._wire import reconnect_delay
from polyester.auth import ApiKeyCredentials
from polyester.errors import (
    PolyesterAuthError,
    PolyesterRealtimeError,
    PolyesterRealtimeOverflowError,
    PolyesterRedirectError,
    PolyesterSubscriptionEndedError,
)
from polyester.realtime._ws_log import WS_CLIENT_LOGGER
from polyester.realtime._ws_uri import checked_ws_uri, connect_without_redirects
from polyester.realtime.auth import (
    TokenHTTP,
    fetch_connection_token,
    fetch_subscription_token,
    token_timeout,
)
from polyester.realtime.events import Disconnected, Resumed, SubscriptionEvent
from polyester.realtime.events import Publication as StreamPublication
from polyester.realtime.protocol import (
    Ping,
    Publication,
    Reply,
    StreamPosition,
    Subscribed,
    Unsubscribe,
    connect_command,
    decode_replies,
    pong_command,
    subscribe_command,
)
from polyester.realtime.renewal import RenewalKind, TokenRenewer
from polyester.realtime.resubscribe import (
    SUBACCOUNTS_CHANNEL_PREFIX,
    ResubscribeAttempt,
    ServerUnsubscribedError,
    SubaccountAccess,
)
from polyester.transport import _new_http_transport
from polyester.user_agent import SDK_HEADER, SDK_HEADER_VALUE

if TYPE_CHECKING:
    from polyester.codecs.decode.orders import OrderScales, PairSymbols
    from polyester.models.private_orders import PrivateOrdersEvent
    from polyester.realtime.private_orders import PrivateOrderStream

T = TypeVar("T")

# Match Go: long read deadline so Centrifugo ping/pong completes without reconnect churn.
CENTRIFUGO_READ_TIMEOUT = 30.0
# Pings keep a connection alive without answering, so each handshake reply has a deadline.
CENTRIFUGO_REPLY_DEADLINE = 30.0
CENTRIFUGO_RECONNECT_INITIAL_CAP = 0.5
CENTRIFUGO_RECONNECT_MAX_CAP = 30.0
CENTRIFUGO_PROTOBUF_SUBPROTOCOL = Subprotocol("centrifuge-protobuf")
# Bound inbound websocket frames (DoS / memory); Centrifugo pubs stay well below this.
WS_MAX_MESSAGE_BYTES = 4 * 1024 * 1024


class _TerminalRealtimeError(PolyesterRealtimeError):
    """Protocol/data failure that reconnecting cannot repair."""


class _RefusedRealtimeError(_TerminalRealtimeError):
    """A connect or subscribe the server refused for good, as Centrifugo's
    clients treat one: an error neither temporary nor an expired token."""


# Centrifugo error 109: the token expired. A client fetches a new one and
# subscribes again.
_CENTRIFUGO_TOKEN_EXPIRED = 109


class _StreamState:
    """A Centrifugo subscription's stream across its connections."""

    def __init__(self) -> None:
        # The stream position of the last publication delivered; None when
        # the channel keeps none. A resubscribe recovers from it.
        self.position: StreamPosition | None = None
        # Set once the first subscribe succeeded.
        self.started = False
        # Whether the consumer was last told the subscription is up: by its
        # first subscribe or a Resumed.
        self.up = False


def _fresh(
    position: StreamPosition | None, publication: Publication
) -> tuple[bool, StreamPosition | None]:
    """Whether the stream has not delivered ``publication`` yet, and the
    position past it."""
    if position is None or publication.offset == 0:
        return True, position
    if publication.offset <= position.offset:
        return False, position
    return True, StreamPosition(position.epoch, publication.offset)


# Indirection so tests can record the reconnect delays.
_sleep = asyncio.sleep


class _ReconnectBackoff:
    """Exponential reconnect backoff with full-width cryptographic jitter."""

    def __init__(self) -> None:
        self._cap = CENTRIFUGO_RECONNECT_INITIAL_CAP

    def reset(self) -> None:
        self._cap = CENTRIFUGO_RECONNECT_INITIAL_CAP

    def next_delay(self) -> float:
        half = self._cap / 2
        delay = half + (secrets.randbelow(1_000_001) / 1_000_000) * half
        self._cap = min(self._cap * 2, CENTRIFUGO_RECONNECT_MAX_CAP)
        return delay


def _is_oversized_websocket_error(exc: BaseException) -> bool:
    message = str(exc).lower()
    return "1009" in message or "message too big" in message or "exceeds limit" in message


def normalize_ws_url(ws_url: str) -> str:
    url = ws_url.rstrip("/")
    if url.endswith("/connection/websocket"):
        return url
    return f"{url}/connection/websocket"


def is_private_channel(channel: str) -> bool:
    return channel.startswith("private:")


def enqueue_or_overflow(
    queue: asyncio.Queue[Any],
    item: Any,
    *,
    close: asyncio.Event,
    message: str = "realtime subscription queue full; consumer too slow",
    record: Callable[[BaseException], None] | None = None,
) -> None:
    """Put an item or fail the subscription on overflow (never silent drop).

    ``record`` takes the overflow error as it is detected, before the queue
    closes and before any cleanup can yield: a close during that cleanup
    cannot lose it."""
    try:
        queue.put_nowait(item)
        return
    except asyncio.QueueFull:
        pass
    # Raised outside the handler: the error carries no QueueFull, whose
    # traceback would keep the full queue and its updates alive.
    error = PolyesterRealtimeOverflowError(message)
    if record is not None:
        record(error)
    close.set()
    with contextlib.suppress(asyncio.QueueFull):
        queue.put_nowait(None)
    # This frame stays in the error's traceback: it keeps neither the update
    # nor the queue.
    item = queue = None  # type: ignore[assignment]
    raise error


def enqueue_newest(queue: asyncio.Queue[Any], item: Any) -> None:
    """Put an item, dropping the oldest one when the queue is full.

    For the iterator of a subscription that delivers every item to its
    callback and that nobody has read: the iterator, read later, starts at
    the newest items it holds."""
    if queue.full():
        queue.get_nowait()
    queue.put_nowait(item)


async def next_update(queue: asyncio.Queue[Any], close: asyncio.Event) -> Any:
    """The next update of a subscription, for any number of concurrent readers.

    Readers share the updates: each one goes to one reader, which takes it from
    the queue itself, so a reader cancelled while it waits loses none. Every
    ending (a close, a failure, an overflow, the stream stopping) sets
    ``close`` first and then queues the end marker ``None`` behind the updates
    already queued, if it fits. The reader that takes the marker queues it
    again for the next reader; a reader that takes the last update of a closed
    queue queues it in place of one that did not fit. So every waiting reader,
    and every later one, raises ``StopAsyncIteration`` in turn.
    """
    item = await queue.get()
    if item is None:
        close.set()
        _post_end_marker(queue)
        raise StopAsyncIteration
    if close.is_set() and queue.empty():
        _post_end_marker(queue)
    return item


def _post_end_marker(queue: asyncio.Queue[Any]) -> None:
    # Called right after a take, so the queue has room for it.
    with contextlib.suppress(asyncio.QueueFull):
        queue.put_nowait(None)


class AsyncSubscription(Generic[T]):
    def __init__(
        self,
        *,
        queue: asyncio.Queue[T | None],
        close: asyncio.Event,
        task: asyncio.Task[None] | None = None,
    ) -> None:
        self._queue = queue
        self._close = close
        self._task = task
        self._error: BaseException | None = None
        self._on_error: Callable[[BaseException], None] | None = None
        self._on_closed: Callable[[AsyncSubscription[Any]], None] | None = None
        # Whether the terminal error has been passed to the on_error callback.
        self._error_reported = False

    @property
    def error(self) -> BaseException | None:
        """Terminal subscription error, if the stream failed."""
        return self._error

    @property
    def is_alive(self) -> bool:
        """True while the subscription task is still running and not closed."""
        if self._close.is_set():
            return False
        if self._task is None:
            return True
        return not self._task.done()

    def _record_error(self, exc: BaseException) -> None:
        """Record the terminal error as it is detected; it is reported, to
        the on_error callback, once the worker has caught it or finished."""
        if self._error is None:
            self._error = exc

    def _set_error(self, exc: BaseException) -> None:
        if self._error is None:
            self._error = exc
        if exc is not self._error:
            self._notify_error(exc)
            return
        if not self._error_reported:
            self._error_reported = True
            self._notify_error(exc)

    def _worker_done(self, _task: asyncio.Task[None]) -> None:
        # An error the worker recorded but did not get to catch, its cleanup
        # cancelled by a close, is reported here.
        error = self._error
        if error is None:
            return
        if not self._error_reported:
            self._error_reported = True
            self._notify_error(error)

    def _release(self) -> None:
        """Let go of what a closed subscription holds: its buffered updates, its
        worker and its callbacks. A traceback that keeps the subscription keeps
        only this closed shell; a later reader ends at once, or raises its
        terminal error."""
        with contextlib.suppress(asyncio.QueueEmpty):
            while True:
                self._queue.get_nowait()
        self._queue = asyncio.Queue()
        self._queue.put_nowait(None)
        self._close.set()
        self._task = None
        self._on_error = None
        self._on_closed = None

    def _notify_error(self, exc: BaseException) -> None:
        if self._on_error is not None:
            with contextlib.suppress(BaseException):
                self._on_error(exc)

    def set_on_error(self, callback: Callable[[BaseException], None] | None) -> None:
        """Set a callback for background transport and terminal stream errors.

        Callback exceptions are isolated from the subscription worker. If a
        terminal error already occurred, the callback is invoked immediately.
        """
        self._on_error = callback
        if callback is not None and self._error is not None:
            self._error_reported = True
            with contextlib.suppress(BaseException):
                callback(self._error)

    def __aiter__(self) -> AsyncIterator[T]:
        return self

    async def __anext__(self) -> T:
        if self._error is not None and self._queue.empty():
            await self._worker_finished()
            raise self._error
        try:
            item: T = await next_update(self._queue, self._close)
        except StopAsyncIteration:
            await self._worker_finished()
            if self._error is None:
                raise
        else:
            return item
        # Raised outside the handler, so the error keeps its own cause.
        raise self._error

    async def _worker_finished(self) -> None:
        # The queue can close before the worker has recorded why, and an error
        # recorded early is still propagating through the worker: wait for it,
        # so a reader that drained the queue raises the failure rather than
        # ending as if the stream had, and never raises it mid-propagation.
        # A cancelled reader stops waiting; the worker is not cancelled.
        task = self._task
        if task is not None and not task.done() and task is not asyncio.current_task():
            await asyncio.wait({task})

    async def aclose(self) -> None:
        """Stop the subscription. Updates already queued before it are still
        yielded, then iteration ends. Stop iterating (``break``) if you do
        not want them.

        Cancelling it raises :class:`asyncio.CancelledError` in its caller
        (``TimeoutError`` under ``asyncio.timeout``) once the subscription is
        closed: its worker is still given up to a second to stop."""
        self._close.set()
        closing = Closing()
        if self._task is not None and not self._task.done():
            self._task.cancel()
            # Cancel must unwind promptly (in-flight token HTTP + WS).
            await closing.settle((self._task,), timeout=1.0)
        with contextlib.suppress(asyncio.QueueFull):
            self._queue.put_nowait(None)
        if self._on_closed is not None:
            with contextlib.suppress(Exception):
                self._on_closed(self)
        closing.finish()

    async def __aenter__(self) -> AsyncSubscription[T]:
        return self

    async def __aexit__(self, *exc_info: object) -> None:
        await self.aclose()


class AsyncRealtimeClient:
    """Realtime client: Centrifugo protobuf channels and the private order WebSocket.

    ``timeout`` bounds each signed token request a private channel sends, in
    seconds: signing, the answer and its body (10 by default). Those requests
    go through an HTTP client of the realtime client's own, which never
    follows a redirect, and which :meth:`aclose` closes.
    """

    def __init__(
        self,
        ws_url: str,
        *,
        api_url: str | None = None,
        credentials: ApiKeyCredentials | None = None,
        timeout: float | None = None,
        max_queue_size: int = 1000,
        update_warning: bool = True,
    ) -> None:
        self._ws_url = normalize_ws_url(ws_url)
        # Whether an answer naming a newer SDK may issue the process's one
        # PolyesterOutdatedSDKWarning.
        self._update_warning = update_warning
        self._api_url = api_url
        self._credentials = credentials
        self._timeout = token_timeout(timeout)
        # Built on first use (_require_http).
        self._http: TokenHTTP | None = None
        self._http_transport: pyqwest.HTTPTransport | None = None
        # Decides whether a subscription the server ended may resume.
        self._access = SubaccountAccess(self)
        self._max_queue_size = max_queue_size
        self._active_subs: set[AsyncSubscription[Any]] = set()
        # Snapshot-then-stream subscriptions not yet closed; each leaves as it
        # closes or fails.
        self._managed: set[Any] = set()
        self._private_orders: PrivateOrderStream | None = None
        self._closed = False
        # Seconds per Centrifugo token TTL unit; tests shorten it.
        self._renewal_unit = 1.0

    def _track_managed(self, stream: Any) -> None:
        if self._closed:
            raise PolyesterRealtimeError("realtime client is closed")
        self._managed.add(stream)

    def _untrack_managed(self, stream: Any) -> None:
        self._managed.discard(stream)

    async def aclose(self) -> None:
        """Cancel all active subscriptions and await their tasks.

        Cancelling it raises :class:`asyncio.CancelledError` in its caller
        (``TimeoutError`` under ``asyncio.timeout``) once every subscription,
        the private order stream and the token HTTP client are closed."""
        self._access.close()
        self._closed = True
        closing = Closing()
        # Managed subscriptions first: each ends its readers and stops its
        # resubscribe loop, with no reconnect and nothing reported.
        managed = list(self._managed)
        self._managed.clear()
        for stream in managed:
            with contextlib.suppress(Exception):
                await closing.step(stream._close_for_client())
        subs = list(self._active_subs)
        self._active_subs.clear()
        for sub in subs:
            await closing.step(sub.aclose())
        if self._private_orders is not None:
            await closing.step(self._private_orders.aclose())
            self._private_orders = None
        transport, self._http_transport = self._http_transport, None
        if transport is not None:
            await closing.step(transport.aclose())
        closing.finish()

    async def subscribe_private_orders(
        self,
        account_id: str | int,
        *,
        order_scales: OrderScales | None = None,
        order_symbols: PairSymbols | None = None,
    ) -> AsyncSubscription[PrivateOrdersEvent]:
        """Stream an account's orders over the private WebSocket (``/v1/ws/private``).

        Every subscription shares one connection, and each account one server
        subscription. Returns once the server confirmed the subscription, or at
        once when joining an account it already confirmed or while the stream
        waits to reconnect: ``PrivateOrdersConnected`` then follows when the
        stream resumes, and a failure that ends the subscription is raised
        from iteration.
        ``order_scales`` maps a pair's ``symbol_id`` to its ``(base, quote)``
        quantity scales, which the stream's orders and fills are decoded with
        (``orders.subscribe`` passes the catalogs'). ``order_symbols`` maps a
        ``symbol_id`` to its pair's name, which their quantities and prices
        are bound to. The stream keeps the latest of each given.

        Live events are shared: every subscription of the same account
        receives the same event objects, their lists and the mutable
        ``Order`` models in them, nested ``lineage`` and risk models
        included. Treat events as read-only, and copy what you change,
        nested objects included (``copy.deepcopy(event)``):
        ``list(event.orders)`` alone still shares the orders. The catch-up a
        later subscription starts from is decoded afresh for it.
        """
        from polyester.realtime.private_orders import (
            PrivateOrderStream,
            private_orders_channel,
            private_ws_url,
        )

        if self._closed:
            raise PolyesterRealtimeError("realtime client is closed")
        self._require_private_auth(private_orders_channel(account_id))
        if self._private_orders is None:
            http = self._require_http()
            credentials = self._require_credentials()
            api_url = self._require_api_url()

            async def fetch_connect_token() -> str:
                return await fetch_connection_token(http, credentials, api_url=api_url)

            async def fetch_subscribe_token(channel: str) -> str:
                return await fetch_subscription_token(
                    http, credentials, api_url=api_url, channel=channel
                )

            self._private_orders = PrivateOrderStream(
                url=private_ws_url(api_url),
                fetch_connect_token=fetch_connect_token,
                fetch_subscribe_token=fetch_subscribe_token,
                max_queue_size=self._max_queue_size,
            )
        if order_scales is not None:
            self._private_orders.order_scales = order_scales
        if order_symbols is not None:
            self._private_orders.order_symbols = order_symbols
        return await self._private_orders.subscribe(account_id)

    def _track_sub(self, sub: AsyncSubscription[Any]) -> None:
        self._active_subs.add(sub)

        def _untrack(closed: AsyncSubscription[Any]) -> None:
            self._active_subs.discard(closed)

        sub._on_closed = _untrack

    async def subscribe_market_trades(
        self, symbol_id: int, *, quantity_scale: int, symbol: str | None = None
    ) -> AsyncSubscription[SubscriptionEvent[Any]]:
        """Stream public trades; each batched publication is emitted trade by
        trade. Their prices and quantities are bound to ``symbol``, the pair's
        name, when given."""
        from polyester.codecs.realtime_decode import decode_market_trade_batch_bytes

        channel = f"public:spot:market:trades:{symbol_id}:proto"
        return await self.subscribe_proto_batch(
            channel,
            decode_batch=lambda payload: decode_market_trade_batch_bytes(
                payload, quantity_scale=quantity_scale, symbol=symbol
            ),
        )

    async def subscribe_proto(
        self,
        channel: str,
        *,
        decode: Callable[[bytes], T],
        auto_reconnect: bool = True,
    ) -> AsyncSubscription[SubscriptionEvent[T]]:
        """Subscribe to a Centrifugo protobuf channel.

        The subscription yields :mod:`polyester.realtime.events`: a
        ``Publication`` per publication, and its connection's ``Disconnected``
        and ``Resumed`` in the same order. Waits for the connect/subscribe
        handshake (including private token fetch) to succeed before returning.
        Initial auth/handshake failures raise and do not reconnect in the
        background. ``auto_reconnect=False`` ends the subscription at its first
        lost connection, with that error.
        """
        return await self._subscribe(
            channel,
            decode_batch=lambda payload: [decode(payload)],
            auto_reconnect=auto_reconnect,
        )

    async def subscribe_proto_batch(
        self,
        channel: str,
        *,
        decode_batch: Callable[[bytes], Sequence[T | BaseException]],
        auto_reconnect: bool = True,
    ) -> AsyncSubscription[SubscriptionEvent[T]]:
        """Subscribe to a channel whose publications batch several events.

        ``decode_batch`` returns the events of one publication in order; each is
        yielded on its own. A member returned as an exception is reported through
        the subscription's ``set_on_error`` callback without dropping the rest of
        its batch. Handshake semantics match :meth:`subscribe_proto`.
        """
        return await self._subscribe(
            channel, decode_batch=decode_batch, auto_reconnect=auto_reconnect
        )

    async def _subscribe(
        self,
        channel: str,
        *,
        decode_batch: Callable[[bytes], Sequence[T | BaseException]],
        auto_reconnect: bool,
    ) -> AsyncSubscription[SubscriptionEvent[T]]:
        if self._closed:
            raise PolyesterRealtimeError("realtime client is closed")
        if is_private_channel(channel):
            self._require_private_auth(channel)
        queue: asyncio.Queue[Any] = asyncio.Queue(maxsize=self._max_queue_size)
        close = asyncio.Event()

        sub = AsyncSubscription[SubscriptionEvent[T]](queue=queue, close=close, task=None)
        ready: asyncio.Future[None] = asyncio.get_running_loop().create_future()
        backoff = _ReconnectBackoff()
        resume: ResubscribeAttempt | None = None
        stream = _StreamState()

        def signal_ready(exc: BaseException | None = None) -> None:
            if ready.done():
                return
            if exc is None:
                ready.set_result(None)
            else:
                ready.set_exception(exc)

        def on_ready() -> None:
            backoff.reset()
            if resume is not None:
                resume.note_ready()
            signal_ready(None)

        def disconnected(error: BaseException) -> bool:
            """Tell the consumer the connection dropped, once per time it was
            told the subscription is up. False when the subscription ended
            instead, its queue full."""
            if not stream.up:
                return True
            stream.up = False
            try:
                enqueue_or_overflow(
                    sub._queue, Disconnected(error), close=close, record=sub._record_error
                )
            except PolyesterRealtimeOverflowError as exc:
                sub._set_error(exc)
                return False
            return True

        async def runner() -> None:
            # The queue is read through sub, not closed over: a traceback that
            # keeps this function keeps no queue once the subscription let go
            # of it.
            nonlocal resume
            try:
                while not close.is_set():
                    # The failure this connection ended with, whose answer
                    # paces the reconnect; None for one that asked nothing.
                    refused: BaseException | None = None
                    try:
                        await self._run_subscription_once(
                            channel=channel,
                            decode_batch=decode_batch,
                            queue=sub._queue,
                            close=close,
                            stream=stream,
                            on_ready=on_ready,
                            on_member_error=sub._notify_error,
                            on_renewal_error=sub._notify_error,
                            on_overflow=sub._record_error,
                        )
                    except asyncio.CancelledError:
                        if not ready.done():
                            signal_ready(
                                PolyesterRealtimeError(
                                    "realtime subscription cancelled before handshake"
                                )
                            )
                        break
                    except PolyesterRealtimeOverflowError as exc:
                        sub._set_error(exc)
                        signal_ready(exc)
                        break
                    except _RefusedRealtimeError as exc:
                        # A refused connect or subscribe does not change by
                        # retrying: it ends the stream.
                        if resume is not None and not resume.ready:
                            sub._set_error(
                                resume.unsubscribed.ended(channel, "not_resubscribable", exc)
                            )
                        else:
                            sub._set_error(exc)
                        signal_ready(exc)
                        break
                    except _TerminalRealtimeError as exc:
                        sub._set_error(exc)
                        signal_ready(exc)
                        break
                    except ServerUnsubscribedError as exc:
                        if close.is_set():
                            break
                        if exc.temporary:
                            # The server asks for a new subscribe: an ordinary reconnect.
                            if not auto_reconnect:
                                sub._set_error(exc)
                                break
                            sub._notify_error(exc)
                            if not disconnected(exc):
                                break
                        elif not auto_reconnect:
                            sub._set_error(exc.ended(channel, "not_resubscribable"))
                            break
                        else:
                            # The consumer hears of the drop now, not after the
                            # access check that decides whether it resumes.
                            if self._access.resumable(channel) is not None and not disconnected(
                                exc
                            ):
                                break
                            resume = self._access.attempt_after(resume, exc)
                            try:
                                await self._access.await_resume(channel, resume)
                            except PolyesterSubscriptionEndedError as ended:
                                sub._set_error(ended)
                                break
                            continue
                    except (PolyesterAuthError, PolyesterRedirectError) as exc:
                        # Auth failures, and a redirect of a signed token
                        # request, must be observable; never hide behind reconnect.
                        if resume is not None and not resume.ready:
                            sub._set_error(resume.unsubscribed.ended(channel, "token_refused", exc))
                        else:
                            sub._set_error(exc)
                        signal_ready(exc)
                        break
                    except Exception as raw:
                        # A refused WebSocket upgrade is an answer: its error
                        # carries the answer's status and delay.
                        failure = (
                            refused_upgrade(raw, f"realtime WebSocket connection failed: {raw}")
                            or raw
                        )
                        refused = failure
                        if close.is_set():
                            break
                        if not ready.done():
                            # Match Rust/Go: first handshake failure is terminal.
                            signal_ready(failure)
                            break
                        if resume is not None and not resume.ready:
                            # An attempt to resume failed: retry within its limit.
                            resume.last_error = failure
                            sub._notify_error(failure)
                            try:
                                await self._access.await_resume(channel, resume)
                            except PolyesterSubscriptionEndedError as ended:
                                sub._set_error(ended)
                                break
                            continue
                        # Transient transport failures reconnect after a successful handshake.
                        if not auto_reconnect:
                            sub._set_error(failure)
                            break
                        sub._notify_error(failure)
                        if not disconnected(failure):
                            break
                    else:
                        if close.is_set():
                            break
                        if not auto_reconnect:
                            break
                    if close.is_set():
                        break
                    if not auto_reconnect:
                        break
                    # Never sooner than the Retry-After the refusal asked for.
                    await _sleep(reconnect_delay(refused, backoff.next_delay()))
            finally:
                if not ready.done():
                    signal_ready(
                        PolyesterRealtimeError("realtime subscription ended before handshake")
                    )
                # Closed first: the end marker may not fit a full queue.
                close.set()
                with contextlib.suppress(Exception):
                    sub._queue.put_nowait(None)

        task = asyncio.create_task(runner())
        sub._task = task
        task.add_done_callback(sub._worker_done)

        def settle_ready(_task: asyncio.Task[None]) -> None:
            # A worker cancelled before its first step, by a close racing this
            # subscribe, never reaches its own handling: end the wait here.
            if not ready.done():
                ready.set_exception(
                    PolyesterRealtimeError(
                        "realtime client closed during subscription setup"
                        if self._closed
                        else "realtime subscription ended before handshake"
                    )
                )

        task.add_done_callback(settle_ready)
        self._track_sub(sub)
        try:
            await ready
        except asyncio.CancelledError:
            # Cancellation is sticky: shield teardown so in-flight token HTTP / WS
            # peers are aborted promptly (E6 cancel-during-token-stall).
            close.set()
            if not task.done():
                task.cancel()
            with contextlib.suppress(asyncio.CancelledError, Exception):
                await asyncio.shield(asyncio.wait_for(task, timeout=1.0))
            self._active_subs.discard(sub)
            raise
        except BaseException:
            await sub.aclose()
            raise
        return sub

    async def _run_subscription_once(
        self,
        *,
        channel: str,
        decode_batch: Callable[[bytes], Sequence[T | BaseException]],
        queue: asyncio.Queue[Any],
        close: asyncio.Event,
        stream: _StreamState,
        on_ready: Callable[[], None] | None = None,
        on_member_error: Callable[[BaseException], None] | None = None,
        on_renewal_error: Callable[[BaseException], None] | None = None,
        on_overflow: Callable[[BaseException], None] | None = None,
    ) -> None:
        # Made before anything can fail, so the cleanup below always has it.
        pending: deque[Ping | Publication | Reply | Unsubscribe] = deque()
        # A resubscribe asks to recover from the last delivered position.
        recover = stream.position
        try:
            # A private channel sends its tokens once the handshake succeeds: never
            # follow a handshake redirect for one.
            connector = (
                connect_without_redirects if is_private_channel(channel) else websockets.connect
            )
            async with connector(
                checked_ws_uri(self._ws_url),
                open_timeout=10,
                max_size=WS_MAX_MESSAGE_BYTES,
                subprotocols=[CENTRIFUGO_PROTOBUF_SUBPROTOCOL],
                additional_headers={SDK_HEADER: SDK_HEADER_VALUE},
                logger=WS_CLIENT_LOGGER,
            ) as ws:
                # The handshake answer may say a newer SDK is out.
                handshake = getattr(ws, "response", None)
                if handshake is not None:
                    note_response(handshake.headers, enabled=self._update_warning)
                if ws.subprotocol != CENTRIFUGO_PROTOBUF_SUBPROTOCOL:
                    raise PolyesterRealtimeError(
                        "server did not negotiate centrifuge-protobuf websocket subprotocol"
                    )
                renewer: TokenRenewer | None = None
                if is_private_channel(channel):
                    http = self._require_http()
                    credentials = self._require_credentials()
                    api_url = self._require_api_url()
                    connection_token = await fetch_connection_token(
                        http,
                        credentials,
                        api_url=api_url,
                    )
                    connected = await self._centrifugo_connect(
                        ws, token=connection_token, pending=pending
                    )
                    # The connection token's TTL runs from here, through the rest of setup.
                    connected_at = time.monotonic()
                    subscription_token = await fetch_subscription_token(
                        http,
                        credentials,
                        api_url=api_url,
                        channel=channel,
                    )
                    subscribed = await self._centrifugo_subscribe(
                        ws,
                        channel,
                        token=subscription_token,
                        recover=recover,
                        pending=pending,
                    )
                    subscribed_at = time.monotonic()

                    async def fetch_renewal_token(kind: RenewalKind) -> str:
                        if kind == "connection":
                            return await fetch_connection_token(http, credentials, api_url=api_url)
                        return await fetch_subscription_token(
                            http, credentials, api_url=api_url, channel=channel
                        )

                    renewer = TokenRenewer(
                        ws,
                        channel,
                        unit=self._renewal_unit,
                        first_id=3,
                        fetch=fetch_renewal_token,
                        report=on_renewal_error or (lambda _exc: None),
                    )
                    renewer.schedule("connection", connected_at, connected.expires, connected.ttl)
                    renewer.schedule(
                        "subscription", subscribed_at, subscribed.expires, subscribed.ttl
                    )
                else:
                    await self._centrifugo_connect(ws, pending=pending)
                    subscribed = await self._centrifugo_subscribe(
                        ws, channel, recover=recover, pending=pending
                    )
                try:
                    await self._read_subscription(
                        ws,
                        channel=channel,
                        decode_batch=decode_batch,
                        queue=queue,
                        close=close,
                        stream=stream,
                        recover=recover,
                        subscribed=subscribed.subscribed or Subscribed(),
                        pending=pending,
                        renewer=renewer,
                        on_ready=on_ready,
                        on_member_error=on_member_error,
                        on_overflow=on_overflow,
                    )
                finally:
                    if renewer is not None:
                        await renewer.stop()
        finally:
            # A traceback that keeps this frame keeps none of the stream: its
            # connection, queue, buffered messages and token renewer. The
            # messages setup held back are dropped wherever the deque is kept.
            if pending is not None:
                pending.clear()
            ws = queue = pending = renewer = None  # type: ignore[assignment]

    async def _read_subscription(
        self,
        ws: ClientConnection,
        *,
        channel: str,
        decode_batch: Callable[[bytes], Sequence[T | BaseException]],
        queue: asyncio.Queue[Any],
        close: asyncio.Event,
        stream: _StreamState,
        recover: StreamPosition | None,
        subscribed: Subscribed,
        pending: deque[Ping | Publication | Reply | Unsubscribe],
        renewer: TokenRenewer | None,
        on_ready: Callable[[], None] | None,
        on_member_error: Callable[[BaseException], None] | None,
        on_overflow: Callable[[BaseException], None] | None = None,
    ) -> None:
        def enqueue(members: Sequence[T | BaseException]) -> None:
            try:
                for member in members:
                    if isinstance(member, BaseException):
                        # One bad member must not drop the rest of its batch.
                        if on_member_error is not None:
                            on_member_error(member)
                        continue
                    enqueue_or_overflow(
                        queue, StreamPublication(member), close=close, record=on_overflow
                    )
            finally:
                # A traceback that keeps this frame keeps none of the updates.
                members = member = None  # type: ignore[assignment]

        try:
            if on_ready is not None:
                on_ready()
            subaccounts_channel = channel.startswith(SUBACCOUNTS_CHANNEL_PREFIX)
            if not stream.started:
                stream.started = True
                stream.position = subscribed.position
                stream.up = True
            else:
                # Recovered only when the server returned every publication
                # since the position asked for, in the same epoch, and all of
                # them decode: a recovered set is delivered whole or not at all.
                position = subscribed.position
                recovered = (
                    subscribed.recovered
                    and recover is not None
                    and position is not None
                    and position.epoch == recover.epoch
                )
                prepared: list[tuple[bytes, Sequence[T | BaseException]]] = []
                if recovered:
                    next_position = recover
                    for publication in subscribed.publications:
                        new, next_position = _fresh(next_position, publication)
                        if not new:
                            continue
                        try:
                            prepared.append((publication.data, decode_batch(publication.data)))
                        except Exception as exc:
                            if on_member_error is not None:
                                on_member_error(exc)
                            recovered = False
                            break
                if recovered and queue.maxsize > 0:
                    # The set and the resume marker must fit in the queue's
                    # free space: a set that cannot is a gap, not an
                    # overflow that ends the stream.
                    items = 1 + sum(
                        1
                        for _data, members in prepared
                        for member in members
                        if not isinstance(member, BaseException)
                    )
                    recovered = items <= queue.maxsize - queue.qsize()
                if recovered and next_position is not None and position is not None:
                    # The server's position covers what it filtered out.
                    stream.position = StreamPosition(
                        next_position.epoch, max(next_position.offset, position.offset)
                    )
                    for data, members in prepared:
                        if subaccounts_channel:
                            self._access.note_update(data)
                        enqueue(members)
                else:
                    # A gap: continue from the server's position, if any.
                    stream.position = position
                prepared.clear()
                enqueue_or_overflow(
                    queue, Resumed(recovered=bool(recovered)), close=close, record=on_overflow
                )
                stream.up = True
            send = renewer.send if renewer is not None else ws.send
            while not close.is_set():
                if pending:
                    incoming_messages = list(pending)
                    pending.clear()
                else:
                    incoming_messages = await self._read_live_frame(ws)
                for incoming in incoming_messages:
                    if isinstance(incoming, Ping):
                        await send(pong_command())
                    elif isinstance(incoming, Publication):
                        new, position = _fresh(stream.position, incoming)
                        if not new:
                            continue
                        stream.position = position
                        if subaccounts_channel:
                            self._access.note_update(incoming.data)
                        try:
                            members = decode_batch(incoming.data)
                        except Exception:
                            # Not delivered: the next subscribe must not recover
                            # past it, so it reports the gap instead.
                            stream.position = None
                            raise
                        if close.is_set():
                            return
                        enqueue(members)
                    elif isinstance(incoming, Unsubscribe):
                        if incoming.channel in ("", channel):
                            raise ServerUnsubscribedError(incoming.code, incoming.reason)
                    elif isinstance(incoming, Reply):
                        if renewer is not None and renewer.handle_reply(incoming):
                            continue
                        if incoming.error is not None:
                            raise self._protocol_error(incoming)
        finally:
            # A traceback that keeps this frame keeps none of the stream: its
            # connection, queue, buffered and decoded messages.
            ws = queue = pending = renewer = send = None  # type: ignore[assignment]
            incoming_messages = incoming = members = prepared = None  # type: ignore[assignment]

    async def _read_live_frame(
        self, ws: ClientConnection
    ) -> list[Ping | Publication | Reply | Unsubscribe]:
        try:
            timed_out = False
            try:
                raw = await asyncio.wait_for(ws.recv(), timeout=CENTRIFUGO_READ_TIMEOUT)
            except TimeoutError:
                timed_out = True
            except asyncio.CancelledError:
                raise
            except Exception as exc:
                if _is_oversized_websocket_error(exc):
                    raise _TerminalRealtimeError(
                        f"realtime message exceeds {WS_MAX_MESSAGE_BYTES} bytes"
                    ) from exc
                raise PolyesterRealtimeError(str(exc)) from exc
            if timed_out:
                # Raised outside the handler: the error chains no cancelled
                # receive, whose frames would keep the connection, and a
                # message it had partly received, alive.
                raise PolyesterRealtimeError("realtime read timeout")
            if not isinstance(raw, bytes):
                raise _TerminalRealtimeError("received JSON text frame on protobuf websocket")
            try:
                return decode_replies(raw)
            except Exception as exc:
                raise _TerminalRealtimeError(f"invalid realtime protobuf frame: {exc}") from exc
        finally:
            # A traceback that keeps this frame keeps neither the connection
            # nor the frame read.
            ws = raw = None  # type: ignore[assignment]

    def _require_private_auth(self, channel: str) -> None:
        if self._credentials is None:
            raise PolyesterAuthError(
                f'Cannot subscribe to private channel "{channel}" without API-key credentials'
            )
        if not self._api_url:
            raise PolyesterRealtimeError("Realtime private channels require api_url")

    def _require_credentials(self) -> ApiKeyCredentials:
        if self._credentials is None:
            raise PolyesterAuthError("Realtime private channels require API-key credentials")
        return self._credentials

    def _require_api_url(self) -> str:
        if not self._api_url:
            raise PolyesterRealtimeError("Realtime private channels require api_url")
        return self._api_url

    def _require_http(self) -> TokenHTTP:
        """The client signed token requests go through, built on first use."""
        if self._http is None:
            self._http_transport = _new_http_transport(follow_redirects=False)
            self._http = TokenHTTP(
                pyqwest.Client(self._http_transport),
                self._timeout,
                update_warning=self._update_warning,
            )
        return self._http

    async def _centrifugo_connect(
        self,
        ws: ClientConnection,
        *,
        token: str | None = None,
        pending: deque[Ping | Publication | Reply | Unsubscribe] | None = None,
    ) -> Reply:
        try:
            await ws.send(connect_command(1, token))
            return await self._read_centrifugo_reply(ws, expected_id=1, pending=pending)
        finally:
            # A traceback that keeps this frame keeps neither the connection
            # nor what setup held back.
            ws = pending = None  # type: ignore[assignment]

    async def _centrifugo_subscribe(
        self,
        ws: ClientConnection,
        channel: str,
        *,
        token: str | None = None,
        recover: StreamPosition | None = None,
        pending: deque[Ping | Publication | Reply | Unsubscribe] | None = None,
    ) -> Reply:
        try:
            await ws.send(subscribe_command(2, channel, token, recover))
            return await self._read_centrifugo_reply(ws, expected_id=2, pending=pending)
        finally:
            # A traceback that keeps this frame keeps neither the connection
            # nor what setup held back.
            ws = pending = None  # type: ignore[assignment]

    async def _read_centrifugo_reply(
        self,
        ws: ClientConnection,
        *,
        expected_id: int,
        pending: deque[Ping | Publication | Reply | Unsubscribe] | None = None,
    ) -> Reply:
        """Return the reply to ``expected_id``, holding back anything that arrives first."""
        try:
            deadline = time.monotonic() + CENTRIFUGO_REPLY_DEADLINE
            while True:
                remaining = deadline - time.monotonic()
                timed_out = False
                try:
                    raw = await asyncio.wait_for(ws.recv(), timeout=min(10, remaining))
                except TimeoutError:
                    timed_out = True
                if timed_out:
                    # Raised outside the handler: the error chains no cancelled
                    # receive, whose frames would keep the connection alive.
                    raise TimeoutError("realtime setup reply timed out")
                if not isinstance(raw, bytes):
                    raise PolyesterRealtimeError("received JSON text reply on protobuf websocket")
                matched: Reply | None = None
                for incoming in decode_replies(raw):
                    if isinstance(incoming, Ping):
                        await ws.send(pong_command())
                    elif isinstance(incoming, Reply) and incoming.id == expected_id:
                        if incoming.error is not None:
                            raise self._reply_error(incoming)
                        matched = incoming
                    elif pending is not None:
                        if len(pending) >= 200:
                            raise PolyesterRealtimeOverflowError("realtime setup buffer full")
                        pending.append(incoming)
                if matched is not None:
                    return matched
        finally:
            # A traceback that keeps this frame keeps neither the connection
            # nor the frame read and what setup held back.
            ws = pending = raw = incoming = matched = None  # type: ignore[assignment]

    @classmethod
    def _reply_error(cls, reply: Reply) -> PolyesterRealtimeError:
        """The error of a connect or subscribe error reply: a refusal when
        retrying cannot change it."""
        error = cls._protocol_error(reply)
        assert reply.error is not None
        if not reply.error.temporary and reply.error.code != _CENTRIFUGO_TOKEN_EXPIRED:
            return _RefusedRealtimeError(str(error))
        return error

    @staticmethod
    def _protocol_error(reply: Reply) -> PolyesterRealtimeError:
        assert reply.error is not None
        temporary = " (temporary)" if reply.error.temporary else ""
        return PolyesterRealtimeError(
            f"centrifugo error {reply.error.code}: {reply.error.message}{temporary}"
        )
