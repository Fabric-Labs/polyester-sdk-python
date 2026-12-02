from __future__ import annotations

import asyncio
import contextlib
import threading
from collections.abc import Awaitable, Callable, Coroutine, Iterator
from concurrent.futures import Future
from typing import Any, TypeVar

from polyester._sync_bridge import on_client_loop, run_on_loop
from polyester.errors import PolyesterRealtimeError
from polyester.orderbook.local_book import parse_bucket_ticks
from polyester.realtime.client import AsyncSubscription

T = TypeVar("T")


class SyncSubscription:
    """Thread-safe handle for a sync client realtime subscription.

    ``close()`` (or ``unsubscribe()``) works from any thread and from a client
    callback, the subscription's own ``on_event`` included. Delivery stops at
    once either way: no ``on_event`` starts after ``close()`` returns.

    When ``on_event`` raises, or the stream fails or ends, the SDK closes the
    subscription itself, as a ``close()`` from a callback would, and releases
    the stream's connection and buffered updates. A failure not given to
    ``on_error`` is raised by the next ``close()``, as ``close()`` describes.
    """

    def __init__(
        self,
        loop: asyncio.AbstractEventLoop,
        *,
        close_coro: Callable[[], Coroutine[Any, Any, None]],
        holder: dict[str, object | None] | None = None,
        on_closed: Callable[[SyncSubscription], object] | None = None,
    ) -> None:
        self._loop = loop
        self._close_coro = close_coro
        self._holder = holder
        self._on_closed = on_closed
        # Set once the client may let go of this handle; read by
        # SyncSubscriptions.add, so a close that finished first is not added.
        self._released = False
        self._lock = threading.Lock()
        self._closing: Future[None] | None = None
        # Set once an off-loop caller has seen the close finish (and so its
        # failure, if any, reported); until then every off-loop caller waits.
        self._finished = False

    def set_bucket(self, bucket: str | None) -> None:
        """Forward bucket changes to orderbook subscriptions (no-op otherwise).

        An invalid bucket raises :class:`PolyesterValidationError` here, in the caller,
        and keeps the current bucket.
        """
        holder = self._holder
        if holder is None:
            return
        if not holder.get("buckets") and not hasattr(holder.get("sub"), "set_bucket"):
            return
        parse_bucket_ticks(bucket)
        # Applied on the client loop: before the stream is set up, the latest
        # bucket asked for is applied once it is. Once the client has closed
        # there is no stream left to change.
        with contextlib.suppress(RuntimeError):
            self._loop.call_soon_threadsafe(_apply_bucket, holder, bucket)

    def since_last_publication(self) -> float | None:
        """An order book's ``since_last_publication``; ``None`` for other streams."""
        sub = None if self._holder is None else self._holder.get("sub")
        age = getattr(sub, "since_last_publication", None)
        return age() if callable(age) else None

    @property
    def resubscribed(self) -> int:
        """Successful reconnects after the first connect, as the async
        subscription's ``resubscribed`` counts them; 0 before it is set up.
        A non-zero or increasing value means publications may have been
        missed while disconnected."""
        if self._holder is None:
            return 0
        sub = self._holder.get("sub")
        # A closed stream is released; its count stays readable.
        count = self._holder.get("resubscribed", 0) if sub is None else sub.resubscribed  # type: ignore[attr-defined]
        return count if isinstance(count, int) else 0

    def take_resubscribed(self) -> bool:
        """True if a reconnect happened since the previous take, as the async
        subscription's ``take_resubscribed()`` reports it: the next take after
        a reconnect returns True, then False until another reconnect, so
        several reconnects between two takes give one True, while
        ``resubscribed`` counts each. False before the
        subscription is set up and for a stream with no such signal. Callable
        from any thread, a client callback included. ``on_event`` is not
        called for a reconnect, so check this on a timer of its own: an idle
        stream may deliver nothing after the reconnect."""
        if self._holder is None:
            return False
        # Under the lock the close hands the stream's reconnect over with: a
        # take sees it on the stream or on the handle, never in between.
        with self._lock:
            sub = self._holder.get("sub")
            if sub is None:
                # A closed stream is released; a reconnect it had not
                # reported yet is kept for one take.
                return bool(self._holder.pop("resubscribe_pending", False))
            take = getattr(sub, "take_resubscribed", None)
            return bool(take()) if callable(take) else False

    def unsubscribe(self) -> None:
        self.close()

    def close(self) -> None:
        """Stop delivery and close the subscription.

        From another thread, this waits up to 10 s for the close to finish and
        raises a failure of the subscription or of its close. Every caller
        that waits while the close is in flight waits for it, the client's
        own close included, and gets its failure. From a client callback,
        which runs on the client loop, it schedules the close on the loop and
        returns at once; the close finishes after the callback returns, and
        the next ``close()`` from another thread, or :meth:`Polyester.close`,
        waits for it and raises its failure. Once a caller has seen the close
        finish, further calls do nothing.
        """
        with self._lock:
            closing = self._closing
            if closing is None:
                if self._holder is not None:
                    # Read by the delivery loop on the client loop before each event.
                    self._holder["closed"] = True
                if self._loop.is_closed():
                    # The client closed, and its loop with it: nothing is left to stop.
                    self._finished = True
                    return
                closing = self._closing = asyncio.run_coroutine_threadsafe(
                    self._close_coro(), self._loop
                )
                closing.add_done_callback(self._close_done)
            if on_client_loop(self._loop) or self._finished:
                return
        try:
            closing.result(timeout=10)
        finally:
            if closing.done():
                with self._lock:
                    self._finished = True
                self._release()

    def _close_done(self, closing: Future[None]) -> None:
        # A failed close is released once a caller has seen its failure, so
        # Polyester.close() still reports one that nobody waited for.
        if not closing.cancelled() and closing.exception() is None:
            self._release()

    def _release(self) -> None:
        self._released = True
        if self._on_closed is not None:
            self._on_closed(self)


class SyncSubscriptions:
    """A sync client's subscriptions that are open or still closing, for its
    own close to shut down. Each leaves once its close has finished, so a
    long-lived client keeps no closed subscription."""

    def __init__(self) -> None:
        self._lock = threading.Lock()
        self._held: dict[SyncSubscription, None] = {}

    def add(self, handle: SyncSubscription) -> None:
        """Hold ``handle``, unless its close has already finished."""
        with self._lock:
            if not handle._released:
                self._held[handle] = None

    def discard(self, handle: SyncSubscription) -> None:
        with self._lock:
            self._held.pop(handle, None)

    def clear(self) -> None:
        with self._lock:
            self._held.clear()

    def __iter__(self) -> Iterator[SyncSubscription]:
        """The held subscriptions, in the order they were opened, as of now."""
        with self._lock:
            return iter(list(self._held))

    def __len__(self) -> int:
        return len(self._held)


def _apply_bucket(holder: dict[str, object | None], bucket: str | None) -> None:
    """On the client loop: change the stream's bucket, or keep it for the
    stream until it is set up."""
    sub = holder.get("sub")
    if sub is None:
        holder["bucket"] = bucket
        holder["bucket_pending"] = True
    else:
        sub.set_bucket(bucket)  # type: ignore[attr-defined]


def _bind(holder: dict[str, object | None], sub: object) -> None:
    """Make ``sub`` the handle's stream, with the bucket asked for before."""
    holder["sub"] = sub
    if holder.pop("bucket_pending", False):
        sub.set_bucket(holder.pop("bucket", None))  # type: ignore[attr-defined]


def _keep_signals(holder: dict[str, object | None], sub: object) -> None:
    """Copy a closing stream's reconnect signals onto its handle's holder."""
    holder["resubscribed"] = getattr(sub, "resubscribed", 0)
    take = getattr(sub, "take_resubscribed", None)
    if callable(take) and take():
        holder["resubscribe_pending"] = True


def subscribe_sync(
    loop: asyncio.AbstractEventLoop,
    subscribe: Callable[[], Awaitable[AsyncSubscription[T]]],
    *,
    on_event: Callable[[T], object],
    on_error: Callable[[Exception], object] | None = None,
    on_closed: Callable[[SyncSubscription], object] | None = None,
    buckets: bool = False,
) -> SyncSubscription:
    if on_client_loop(loop):
        # Waiting on the client loop from the client loop can never finish.
        raise PolyesterRealtimeError("subscribe_sync cannot be called from a client callback")

    holder: dict[str, object | None] = {
        "sub": None,
        "task": None,
        "closed": False,
        "buckets": buckets,
    }

    async def _consume(sub: AsyncSubscription[T] | None = None) -> None:
        event: T | None = None
        try:
            if sub is None:
                sub = await subscribe()
            _bind(holder, sub)
            async for event in sub:
                # A close from a callback returns before the stream stops, and
                # events can be ready without a suspension point: stop here.
                if holder["closed"]:
                    break
                on_event(event)
        except asyncio.CancelledError:
            sub = event = None
            if not holder["closed"]:
                # Not this subscription's close (on_event raised it, say):
                # delivery is over all the same, so close the stream.
                handle.close()
            raise
        except Exception as exc:
            # Delivery is over: close the stream at once, as close() would. A
            # failure kept for the next close() must not keep the stream alive
            # through this frame.
            sub = event = None
            handle.close()
            if on_error is not None:
                on_error(exc)
            else:
                raise
        else:
            # A managed stream ends, without raising, on a failure it keeps:
            # report it as one, unless this handle's close stopped delivery.
            failure = None if holder["closed"] else getattr(sub, "_terminal_error", None)
            sub = event = None
            # The stream ended, or a close stopped delivery: nothing to stream.
            handle.close()
            if failure is not None:
                if on_error is not None:
                    on_error(failure)
                else:
                    raise failure

    async def _close() -> None:
        try:
            task = holder.get("task")
            if isinstance(task, asyncio.Task):
                task.cancel()
                with contextlib.suppress(asyncio.CancelledError):
                    await task
        finally:
            # An iteration failure raised above must not leave the stream open.
            # Once it is closed, the handle lets go of it, keeping only its
            # reconnect count and a reconnect not yet taken, even when the
            # handle is kept to report a failure.
            holder["task"] = None
            sub = holder.get("sub")
            if sub is not None:
                aclose = getattr(sub, "aclose", None)
                try:
                    if callable(aclose):
                        await aclose()
                finally:
                    with handle._lock:
                        _keep_signals(holder, sub)
                        holder["sub"] = None
                    release = getattr(sub, "_release", None)
                    if callable(release):
                        release()
                    sub = aclose = release = None

    async def _start() -> None:
        sub = None
        if on_error is None:
            # With no callback to report to, a setup failure must reach the caller.
            sub = await subscribe()
            _bind(holder, sub)
        holder["task"] = asyncio.create_task(_consume(sub))

    # Built first: the consumer closes it when delivery ends, possibly before
    # this returns.
    handle = SyncSubscription(loop, close_coro=_close, holder=holder, on_closed=on_closed)

    # Setup is bounded by its own transport timeouts, not a fixed deadline that
    # would fail slow but valid setups. It starts on the loop, so a setup the
    # closing loop never reaches leaves nothing behind, and the wait ends early,
    # with the setup stopped, when the client closes or the caller is interrupted.
    run_on_loop(
        loop,
        _start,
        what="subscribe_sync",
        closed_error=PolyesterRealtimeError,
        closed_during="client closed during subscription setup",
    )
    return handle
