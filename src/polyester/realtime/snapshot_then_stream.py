from __future__ import annotations

import asyncio
import contextlib
import threading
from collections.abc import Awaitable, Callable
from typing import Any, Generic, TypeVar

from polyester._closing import Closing
from polyester._wire import reconnect_delay, retry_delay
from polyester.errors import (
    PolyesterAuthError,
    PolyesterRealtimeError,
    PolyesterRealtimeOverflowError,
    PolyesterRedirectError,
    PolyesterSubscriptionEndedError,
)
from polyester.realtime.client import (
    AsyncRealtimeClient,
    AsyncSubscription,
    _ReconnectBackoff,
    _TerminalRealtimeError,
)
from polyester.realtime.events import Disconnected, Publication, Resumed, SubscriptionEvent

TSnapshot = TypeVar("TSnapshot")
TDecoded = TypeVar("TDecoded")
TPublication = TypeVar("TPublication")

# Indirection so tests can record the reconnect and snapshot retry delays.
_sleep = asyncio.sleep

_RECONNECT_SNAPSHOT_RETRIES = 1
_TERMINAL_STREAM_ERRORS = (
    _TerminalRealtimeError,
    PolyesterRealtimeOverflowError,
    PolyesterSubscriptionEndedError,
)
# What ends a subscription after its first subscribe and the stream with it:
# a token the API refused or redirected too.
_STREAM_ENDING_ERRORS = (*_TERMINAL_STREAM_ERRORS, PolyesterAuthError, PolyesterRedirectError)
_REQUEST_REFRESH_MAX_ATTEMPTS = 4


def _discard(task: asyncio.Future[Any] | None) -> None:
    """Cancel ``task`` if it still runs, and retrieve how it ends, so an
    exception it ends with is never reported as unretrieved."""
    if task is None:
        return
    if not task.done():
        task.cancel()
    task.add_done_callback(_retrieve)


def _retrieve(task: asyncio.Future[Any]) -> None:
    if not task.cancelled():
        task.exception()


_REQUEST_REFRESH_INITIAL_BACKOFF = 0.05
_REQUEST_REFRESH_MAX_BACKOFF = 0.4
_RECONNECT_SNAPSHOT_BACKOFF = 0.05
# The longest a refused snapshot read's ``Retry-After`` holds the next read
# back. A server that asks for longer closes the stream at once with its
# refusal, which carries the delay: the view would stay unready that long.
_SNAPSHOT_RETRY_AFTER_MAX_DELAY = 30.0
# What a callback's failure is caught as. The callbacks are plain calls, and
# asyncio cancels a task only where it awaits, so a CancelledError one raises
# is its own, for example from ``result()`` of a cancelled future: a failure
# like any other, never a cancellation of the stream.
_CALLBACK_ERRORS = (Exception, asyncio.CancelledError)


def _callback_failure(name: str, error: BaseException) -> PolyesterRealtimeError:
    # A CancelledError usually has no text: name it.
    return PolyesterRealtimeError(f"{name} callback failed: {str(error) or type(error).__name__}")


class AsyncSnapshotThenStreamSubscription(Generic[TSnapshot, TDecoded, TPublication]):
    """Fetch a snapshot, buffer publications until ready, and refresh after a
    gap.

    The channel subscription reconnects by itself and recovers the
    publications it missed: a recovered resume keeps the snapshot, and a gap
    loads a fresh one. ``on_close`` runs when the connection drops,
    ``on_open`` and ``on_reconnect`` each time it resumes."""

    def __init__(
        self,
        *,
        realtime: AsyncRealtimeClient,
        channel: str,
        decode: Callable[[bytes], TDecoded],
        fetch_snapshot: Callable[[], Awaitable[TSnapshot]],
        read_publication: Callable[[TDecoded], list[TPublication]],
        apply_snapshot: Callable[[TSnapshot, list[TPublication]], None],
        apply_live_publications: Callable[[list[TPublication]], None],
        apply_drained_publications: Callable[[list[TPublication]], None] | None = None,
        max_buffered_publications: int = 200,
        on_open: Callable[[], None] | None = None,
        on_close: Callable[[], None] | None = None,
        on_error: Callable[[Exception], None] | None = None,
        on_reconnect: Callable[[], None] | None = None,
        on_snapshot_refresh: Callable[[], None] | None = None,
        on_terminal: Callable[[], None] | None = None,
    ) -> None:
        self._realtime = realtime
        self._channel = channel
        self._decode = decode
        self._fetch_snapshot = fetch_snapshot
        self._read_publication = read_publication
        self._apply_snapshot = apply_snapshot
        self._apply_live_publications = apply_live_publications
        # Publications that arrive while apply_snapshot runs are drained before
        # the stream is marked ready, as part of that snapshot's merge, and may
        # predate it as the buffered ones may. Which path a publication takes
        # is decided under the state lock, so one passed to
        # apply_live_publications was dispatched live. None sends drained
        # publications to apply_live_publications.
        self._apply_drained_publications = (
            apply_live_publications
            if apply_drained_publications is None
            else apply_drained_publications
        )
        self._max_buffered_publications = max_buffered_publications
        self._on_open = on_open
        self._on_close = on_close
        # Whether on_open was the last of on_open and on_close to run: a
        # connection closes once, however many resubscribes then fail.
        self._open = False
        self._on_error = on_error
        self._on_reconnect = on_reconnect
        self._on_snapshot_refresh = on_snapshot_refresh
        self._on_terminal = on_terminal

        self._ready = False
        self._disposed = False
        self._generation = 0
        self._pending: list[TPublication] = []
        self._lock = asyncio.Lock()
        self._state_lock = threading.Lock()
        self._ws_sub: AsyncSubscription[SubscriptionEvent[TDecoded]] | None = None
        self._runner_task: asyncio.Task[None] | None = None
        self._request_refresh_task: asyncio.Task[None] | None = None
        self._refresh_requested = False
        self._last_error: BaseException | None = None
        # The failure that closed the subscription, if one did.
        self._failure: BaseException | None = None
        self._initial_handshake: asyncio.Future[None] | None = None
        # The first snapshot's fetch while start() waits for it; a close or a
        # failure cancels it, so start() ends.
        self._setup_refresh: asyncio.Future[bool | None] | None = None
        # A gap's snapshot refresh while the subscription keeps being read; a
        # close or a failure cancels it.
        self._gap_refresh: asyncio.Future[None] | None = None
        # The failed snapshot read a refresh waits to retry, while it waits: a
        # recovery buffer that overflows meanwhile names it as the cause.
        self._retry_failure: BaseException | None = None

    @property
    def last_error(self) -> BaseException | None:
        """Terminal or latest snapshot/stream error; cleared only after a successful refresh."""
        return self._last_error

    def err(self) -> BaseException | None:
        return self._last_error

    @property
    def terminal_error(self) -> BaseException | None:
        """The failure that closed the subscription; ``None`` while it runs and
        after a close."""
        return self._failure

    async def start(self) -> None:
        if self._runner_task is not None:
            return
        # Closed with the client: a closed client starts none.
        self._realtime._track_managed(self)
        self._initial_handshake = asyncio.get_running_loop().create_future()
        self._runner_task = asyncio.create_task(self._run_ws_loop())
        # However the runner ends, cancelled by a close before or during its
        # handshake included, start() stops waiting for that handshake.
        self._runner_task.add_done_callback(self._settle_handshake)
        try:
            await self._initial_handshake
            refreshed = await self._initial_refresh()
            if not refreshed:
                if self._disposed:
                    # Stopped while the fetch ran, and the fetch returned
                    # anyway: what stopped it, not an error the stream was
                    # recovering from.
                    raise self._failure if self._failure is not None else self._setup_ended()
                error = self._last_error or PolyesterRealtimeError("initial snapshot failed")
                raise error
        except BaseException as exc:
            # The client's own close is not a failure of the subscription.
            if (
                isinstance(exc, Exception)
                and self._last_error is not exc
                and not self._realtime._closed
            ):
                self._last_error = exc
                self._report_snapshot_error(exc)
            await self.aclose()
            raise

    async def _initial_refresh(self) -> bool:
        """The first snapshot: start()'s own refresh, or, when a newer one
        superseded it, such as a gap's, the outcome of the refresh in flight.
        A close or a failure ends it."""
        task = asyncio.current_task()
        # A caller cancelled before this call, such as one in its cleanup, is
        # not cancelled again by a fetch that a failure cancels.
        cancelling = task.cancelling() if task is not None else 0
        while True:
            self._setup_refresh = asyncio.ensure_future(self._refresh())
            try:
                outcome = await self._setup_refresh
            except asyncio.CancelledError:
                if self._disposed and task is not None and task.cancelling() <= cancelling:
                    # The fetch was cancelled by a close or a failure, not
                    # this caller.
                    if self._failure is not None:
                        raise self._failure from None
                    raise self._setup_ended() from None
                raise
            finally:
                self._setup_refresh = None
            if outcome is None:
                outcome = await self._await_newer_snapshot()
            if outcome is not None:
                return outcome

    async def _await_newer_snapshot(self) -> bool | None:
        """After a refresh a newer one superseded, such as a gap's: wait for
        the refreshes in flight. True once the stream is ready with a newer
        snapshot, False when it stopped, None to refresh again."""
        while not self._ready and not self._disposed:
            pending = next(
                (
                    refresh
                    for refresh in (self._gap_refresh, self._request_refresh_task)
                    if refresh is not None and not refresh.done()
                ),
                None,
            )
            if pending is None:
                break
            await asyncio.wait({pending})
        if self._ready:
            return True
        if self._disposed:
            return False
        return None

    def _setup_ended(self) -> PolyesterRealtimeError:
        if self._realtime._closed:
            return PolyesterRealtimeError("realtime client closed during subscription setup")
        return PolyesterRealtimeError("realtime subscription closed during setup")

    def _settle_handshake(self, _task: asyncio.Task[None]) -> None:
        handshake = self._initial_handshake
        if handshake is not None and not handshake.done():
            handshake.set_exception(self._setup_ended())

    def is_ready(self) -> bool:
        return self._ready

    def is_disposed(self) -> bool:
        return self._disposed

    async def refresh_snapshot(self) -> bool:
        """Fetch snapshot and merge buffered publications.

        Returns True on success. On failure, stores ``last_error``, keeps ready=False,
        and returns False (does not raise — callers decide retry/fail-closed policy).

        A gap the stream reports meanwhile discards this refresh's snapshot,
        which predates it: it then waits for the gap's refresh and returns
        True once the stream is ready with that newer snapshot. A
        ``request_refresh()`` supersedes it the same way, and it then waits
        for the requested refresh. It returns False when the stream stops.

        The wait has no bound: gaps that keep coming keep it waiting, so wrap
        the call in ``asyncio.timeout`` to bound it. Cancelled while it waits,
        it raises ``CancelledError`` and the refresh it waited for goes on.
        Cancelled during its own fetch, while that refresh is still the
        current one, not yet superseded by a gap or ``request_refresh()``, it
        requests another refresh, so the stream does not stay unready with no
        refresh in flight.
        """
        while True:
            outcome = await self._refresh(request_if_cancelled=True)
            if outcome is None:
                outcome = await self._await_newer_snapshot()
            if outcome is not None:
                return outcome

    async def _refresh(self, *, request_if_cancelled: bool = False) -> bool | None:
        """``refresh_snapshot``, telling a refresh a newer one superseded
        (``None``), such as a gap's, from one that failed or stopped
        (``False``). With ``request_if_cancelled``, a refresh cancelled during
        its own fetch, while still the current one, requests another."""
        async with self._lock:
            # A refresh called, or queued behind one in flight, after aclose()
            # fetches nothing; one in flight at the close is checked below.
            if self._disposed:
                return False
            generation = self._generation + 1
            self._generation = generation
            with self._state_lock:
                self._ready = False
            # Publications buffered during a failed refresh must survive for
            # the next successful retry and be merged exactly once.
            try:
                snapshot = await self._fetch_snapshot()
            except asyncio.CancelledError:
                if request_if_cancelled and not self._disposed and generation == self._generation:
                    # Nothing else would refresh the stream it left unready.
                    self.request_refresh()
                raise
            except Exception as exc:
                if not self._disposed:
                    self._last_error = exc
                    self._report_snapshot_error(exc)
                return False
            if self._disposed or generation != self._generation:
                return False if self._disposed else None
            buffered = self._take_pending()
            try:
                self._apply_snapshot(snapshot, buffered)
            except _CALLBACK_ERRORS as exc:
                self._fail_closed(_callback_failure("apply_snapshot", exc))
                return False
            while True:
                next_buffered = self._take_pending_or_mark_ready(generation)
                if next_buffered is None:
                    return False if self._disposed else None
                if not next_buffered:
                    break
                try:
                    self._apply_drained_publications(next_buffered)
                except _CALLBACK_ERRORS as exc:
                    self._fail_closed(_callback_failure("apply_live_publications", exc))
                    return False
            self._last_error = None
            self._notify(self._on_snapshot_refresh)
            return True

    async def aclose(self) -> None:
        # A stream closed while open closes its connection once.
        self._notify_close()
        self._disposed = True
        self._generation += 1
        with self._state_lock:
            self._ready = False
            self._pending.clear()
        if self._request_refresh_task is not None and not self._request_refresh_task.done():
            self._request_refresh_task.cancel()
        if self._setup_refresh is not None and not self._setup_refresh.done():
            self._setup_refresh.cancel()
        if self._gap_refresh is not None and not self._gap_refresh.done():
            self._gap_refresh.cancel()
        closing = Closing()
        if self._runner_task is not None and not self._runner_task.done():
            self._runner_task.cancel()
            await closing.settle((self._runner_task,), timeout=2.0)
        if self._ws_sub is not None:
            await closing.step(self._ws_sub.aclose())
        self._realtime._untrack_managed(self)
        closing.finish()

    async def _close_for_client(self) -> None:
        """Close as the client closes: end the readers and stop, reporting
        nothing."""
        self._stop_quietly()
        await self.aclose()

    def _stop_quietly(self) -> None:
        if self._disposed:
            return
        self._disposed = True
        self._generation += 1
        with self._state_lock:
            self._ready = False
            self._pending.clear()
        self._notify_close()
        self._notify(self._on_terminal)
        self._realtime._untrack_managed(self)

    def _take_pending(self) -> list[TPublication]:
        with self._state_lock:
            buffered = self._pending
            self._pending = []
            return buffered

    def _take_pending_or_mark_ready(self, generation: int) -> list[TPublication] | None:
        with self._state_lock:
            if self._disposed or generation != self._generation:
                return None
            if self._pending:
                buffered = self._pending
                self._pending = []
                return buffered
            self._ready = True
            return []

    def _handle_publication(self, message: TDecoded) -> None:
        try:
            publications = self._read_publication(message)
        except Exception as exc:
            self._fail_closed(PolyesterRealtimeError(f"read_publication callback failed: {exc}"))
            return
        if not publications:
            return
        overflow: PolyesterRealtimeOverflowError | None = None
        buffered = False
        with self._state_lock:
            if not self._ready:
                buffered = True
                self._pending.extend(publications)
                if len(self._pending) > self._max_buffered_publications:
                    self._pending.clear()
                    overflow = PolyesterRealtimeOverflowError(
                        "snapshot recovery buffer full; recreate the subscription"
                    )
                    # A refresh waits to retry a refused read: keep the
                    # refusal, and the delay it asked for.
                    overflow.__cause__ = self._retry_failure
        if overflow is not None:
            self._fail_closed(overflow)
            return
        if buffered:
            return
        try:
            self._apply_live_publications(publications)
        except _CALLBACK_ERRORS as exc:
            self._fail_closed(_callback_failure("apply_live_publications", exc))

    def request_refresh(self) -> None:
        """Coalesce refresh requests into one bounded fail-closed worker."""
        if self._disposed:
            return
        self._refresh_requested = True
        self._generation += 1
        with self._state_lock:
            self._ready = False
        if self._request_refresh_task is None or self._request_refresh_task.done():
            self._request_refresh_task = asyncio.get_running_loop().create_task(
                self._run_requested_refreshes()
            )

    async def _run_requested_refreshes(self) -> None:
        attempts = 0
        try:
            while not self._disposed:
                self._refresh_requested = False
                attempts += 1
                # Superseded by a newer refresh, such as a gap's, which
                # brings the snapshot asked for: not a failed attempt.
                succeeded = await self._refresh() is not False
                follow_up = self._refresh_requested
                if succeeded and not follow_up:
                    return
                if attempts >= _REQUEST_REFRESH_MAX_ATTEMPTS:
                    if succeeded:
                        self._fail_closed(
                            PolyesterRealtimeError(
                                "snapshot refresh did not converge after repeated publication gaps"
                            )
                        )
                    else:
                        error = self._last_error
                        if not isinstance(error, Exception):
                            error = PolyesterRealtimeError(
                                "snapshot refresh failed after bounded retries"
                            )
                        self._fail_closed(error)
                    return
                backoff = min(
                    _REQUEST_REFRESH_INITIAL_BACKOFF * (2 ** (attempts - 1)),
                    _REQUEST_REFRESH_MAX_BACKOFF,
                )
                if succeeded:
                    await _sleep(backoff)
                    continue
                # A refused read waits what it asked for, when longer.
                delay = self._snapshot_retry_delay(backoff)
                if delay is None:
                    return
                await self._wait_to_retry(delay)
        except asyncio.CancelledError:
            return

    async def _refresh_after_reconnect(self) -> None:
        """One bounded retry on reconnect, then fail-closed."""
        for attempt in range(_RECONNECT_SNAPSHOT_RETRIES + 1):
            if self._disposed:
                return
            if await self._refresh() is not False:
                # Applied, or superseded by a newer refresh, which brings
                # the snapshot.
                return
            task = asyncio.current_task()
            if task is not None and task.cancelling():
                # Cancelled, by a stop or a further gap, though its fetch
                # finished regardless: nothing to retry.
                return
            if attempt < _RECONNECT_SNAPSHOT_RETRIES:
                delay = self._snapshot_retry_delay(_RECONNECT_SNAPSHOT_BACKOFF)
                if delay is None:
                    return
                await self._wait_to_retry(delay)
        # Fail closed: stop the stream with the stored snapshot error.
        if self._last_error is None:
            self._last_error = PolyesterRealtimeError(
                "snapshot refresh failed after reconnect; subscription closed"
            )
        error = self._last_error
        self._fail_closed(error if isinstance(error, Exception) else Exception(str(error)))

    def _snapshot_retry_delay(self, backoff: float) -> float | None:
        """The wait before reading the snapshot again after the read that just
        failed: ``backoff``, or the ``Retry-After`` its refusal asked for when
        longer. A refusal that asks for more than
        ``_SNAPSHOT_RETRY_AFTER_MAX_DELAY`` closes the stream with it instead,
        and ``None`` is returned, as it is for a stream already stopped.

        Called right after the failed ``_refresh`` returns, before anything
        awaits: no other refresh runs between that failure and this close."""
        if self._disposed:
            return None
        error = self._last_error
        if error is None:
            return backoff
        delay = retry_delay(error, backoff)
        if delay <= _SNAPSHOT_RETRY_AFTER_MAX_DELAY:
            return delay
        self._fail_closed(error if isinstance(error, Exception) else Exception(str(error)))
        return None

    async def _wait_to_retry(self, delay: float) -> None:
        """Wait ``delay`` before reading the snapshot again after the read
        that just failed. While it waits, that failure is held: a recovery
        buffer that overflows meanwhile names it as the overflow's cause. The
        hold ends with the wait, however the wait ends."""
        failure = self._last_error
        self._retry_failure = failure
        try:
            await _sleep(delay)
        finally:
            if self._retry_failure is failure:
                self._retry_failure = None

    async def _run_ws_loop(self) -> None:
        first = True
        backoff = _ReconnectBackoff()
        while not self._disposed:
            sub: AsyncSubscription[SubscriptionEvent[TDecoded]] | None = None
            # The failure this subscription ended with, whose answer paces
            # the next subscribe.
            refused: BaseException | None = None
            try:
                sub = await self._realtime.subscribe_proto(self._channel, decode=self._decode)
                if self._disposed:
                    await sub.aclose()
                    break
                self._ws_sub = sub
                backoff.reset()
                if (
                    first
                    and self._initial_handshake is not None
                    and not self._initial_handshake.done()
                ):
                    self._initial_handshake.set_result(None)
                self._notify_open()
                ended = False
                if not first:
                    # A new subscription after one that ended starts with a gap.
                    self._notify(self._on_reconnect)
                    ended = await self._refresh_while_draining(sub)
                    if self._disposed:
                        await sub.aclose()
                        break
                first = False
                if not ended:
                    async for event in sub:
                        if self._disposed:
                            break
                        if await self._handle_event(event, sub):
                            break
                        if self._disposed:
                            break
                if self._realtime._closed:
                    # The client closed: nothing will reconnect.
                    self._stop_quietly()
                    break
                if isinstance(sub.error, _TERMINAL_STREAM_ERRORS):
                    self._fail_closed(sub.error)
                elif sub.error is not None:
                    refused = sub.error
                    self._last_error = sub.error
                    self._report_snapshot_error(
                        sub.error if isinstance(sub.error, Exception) else Exception(str(sub.error))
                    )
            except asyncio.CancelledError:
                break
            except _TERMINAL_STREAM_ERRORS as exc:
                self._fail_closed(exc)
            except Exception as exc:
                if self._realtime._closed and not self._disposed:
                    # "Realtime client is closed" ends the loop: no retry.
                    handshake = self._initial_handshake
                    if handshake is not None and not handshake.done():
                        handshake.set_exception(exc)
                    self._stop_quietly()
                    break
                if isinstance(exc, (PolyesterAuthError, PolyesterRedirectError)):
                    # A token the API refused or redirected, on the first
                    # subscribe or a later one, like a channel Centrifugo
                    # refused, does not change by retrying: it ends the stream.
                    self._fail_closed(exc)
                if not self._disposed:
                    refused = exc
                    self._last_error = exc
                    if (
                        first
                        and self._initial_handshake is not None
                        and not self._initial_handshake.done()
                    ):
                        self._report_snapshot_error(exc)
                        self._initial_handshake.set_exception(exc)
                        return
                    self._report_snapshot_error(exc)
            finally:
                if sub is not None:
                    await sub.aclose()
                self._ws_sub = None
            if self._disposed:
                break
            self._notify_close()
            # Never sooner than the Retry-After the refusal asked for.
            await _sleep(reconnect_delay(refused, backoff.next_delay()))

    async def _handle_event(
        self,
        event: SubscriptionEvent[TDecoded],
        sub: AsyncSubscription[SubscriptionEvent[TDecoded]],
    ) -> bool:
        """Apply one event of the reconnecting subscription: a resume that
        recovered every missed publication continues as is, and only a gap
        refreshes the snapshot, while ``sub`` keeps being read. True when
        ``sub`` ended meanwhile."""
        if isinstance(event, Resumed) and not event.recovered:
            self._apply_event(event)
            return await self._refresh_while_draining(sub)
        self._apply_event(event)
        return False

    def _apply_event(self, event: SubscriptionEvent[TDecoded]) -> None:
        if isinstance(event, Publication):
            self._handle_publication(event.value)
        elif isinstance(event, Disconnected):
            error = event.error
            if error is not None:
                self._last_error = error
                self._report_snapshot_error(
                    error if isinstance(error, Exception) else Exception(str(error))
                )
            self._notify_close()
        elif isinstance(event, Resumed):
            self._notify_open()
            self._notify(self._on_reconnect)
            if event.recovered and self._ready:
                self._last_error = None

    async def _refresh_while_draining(
        self, sub: AsyncSubscription[SubscriptionEvent[TDecoded]]
    ) -> bool:
        """Refresh the snapshot after a gap while ``sub`` keeps being read:
        publications that arrive meanwhile are buffered and merged into it, a
        drop is noted, and a further gap discards the snapshot in flight,
        which predates it, and refreshes again. When ``sub`` ends meanwhile,
        an end that ends the stream fails it at once, which cancels the fetch
        in flight rather than waiting for it; the end is raised, or True
        returned for a clean one, once the refresh is done. Nothing of the
        stream runs once it stopped."""
        read: asyncio.Future[SubscriptionEvent[TDecoded]] | None = None
        refresh: asyncio.Future[None] | None = None
        ended = False
        failure: BaseException | None = None
        try:
            while True:
                if refresh is None:
                    # Every refresh in flight predates the gap: its snapshot
                    # is discarded, whoever began it. Publications read from
                    # here on are buffered for this refresh.
                    self._generation += 1
                    with self._state_lock:
                        self._ready = False
                    refresh = asyncio.ensure_future(self._refresh_after_reconnect())
                    self._gap_refresh = refresh
                if refresh.done() or ended or self._disposed:
                    break
                if read is None:
                    read = asyncio.ensure_future(sub.__anext__())
                racing: set[asyncio.Future[Any]] = {refresh, read}
                await asyncio.wait(racing, return_when=asyncio.FIRST_COMPLETED)
                if not read.done():
                    continue
                done, read = read, None
                try:
                    event = done.result()
                except StopAsyncIteration:
                    ended = True
                    continue
                except Exception as exc:
                    ended = True
                    failure = exc
                    if isinstance(exc, _STREAM_ENDING_ERRORS):
                        self._fail_closed(exc)
                    continue
                if self._disposed:
                    break
                self._apply_event(event)
                if isinstance(event, Resumed) and not event.recovered:
                    # A further gap: the snapshot in flight predates it.
                    # Discard it and refresh again.
                    _discard(refresh)
                    refresh = None
            if not self._disposed and not refresh.done():
                await asyncio.wait({refresh})
        finally:
            # A reader cancelled while it waits loses no update.
            _discard(read)
            _discard(refresh)
            self._gap_refresh = None
        if failure is not None:
            raise failure
        return ended

    def _notify_open(self) -> None:
        self._open = True
        self._notify(self._on_open)

    def _notify_close(self) -> None:
        """Run on_close once per open connection: not again for each failed
        attempt to resubscribe after it, and once when the stream ends while
        open, so on_open and on_close always pair."""
        if self._open:
            self._open = False
            self._notify(self._on_close)

    def _report_snapshot_error(self, error: Exception) -> None:
        if self._on_error is not None:
            with contextlib.suppress(BaseException):
                self._on_error(error)

    @staticmethod
    def _notify(callback: Callable[[], None] | None) -> None:
        if callback is not None:
            with contextlib.suppress(BaseException):
                callback()

    def _fail_closed(self, error: Exception) -> None:
        if self._disposed:
            return
        self._last_error = error
        self._failure = error
        self._disposed = True
        self._realtime._untrack_managed(self)
        handshake = self._initial_handshake
        if handshake is not None and not handshake.done():
            handshake.set_exception(error)
        self._generation += 1
        with self._state_lock:
            self._ready = False
            self._pending.clear()
        self._notify_close()
        self._notify(self._on_terminal)
        current = asyncio.current_task()
        # Every fetch in flight ends with the stream: the first snapshot's,
        # a gap's and a requested refresh's.
        for refresh in (self._setup_refresh, self._gap_refresh, self._request_refresh_task):
            if refresh is not None and refresh is not current and not refresh.done():
                refresh.cancel()
        runner = self._runner_task
        if runner is not None and runner is not current and not runner.done():
            runner.cancel()
        self._report_snapshot_error(error)
