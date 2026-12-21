from __future__ import annotations

import asyncio
import contextlib
import time
from collections.abc import AsyncIterator, Callable

from polyester._closing import Closing
from polyester.models import OrderbookData
from polyester.realtime.client import next_update


class OrderbookSubscription:
    """Stateful order book stream with snapshot prefetch and sequence-checked deltas."""

    def __init__(
        self,
        *,
        queue: asyncio.Queue[OrderbookData | None],
        close: asyncio.Event,
        stream,
        set_bucket: Callable[[str | None], None],
        start_task: asyncio.Task[None] | None = None,
        on_aclose: Callable[[], None] | None = None,
        publication_age: Callable[[], float] | None = None,
    ) -> None:
        self._queue = queue
        self._close = close
        self._stream = stream
        self._set_bucket = set_bucket
        self._start_task = start_task
        self._on_aclose = on_aclose
        # Whether the iterator has been read: until then, with on_event set,
        # its queue keeps the newest views instead of failing when full.
        self._read = False
        started = time.monotonic()
        self._publication_age = publication_age or (lambda: time.monotonic() - started)

    def set_bucket(self, bucket: str | None) -> None:
        """Change the price bucket: ``None`` or ``""`` turns bucketing off.

        An invalid bucket raises :class:`PolyesterValidationError` and keeps the current
        bucket; see ``parse_bucket_ticks``.

        It takes effect at once on a ready subscription, and from ``on_event``
        while a view is being delivered, a refreshed snapshot's included: the
        grouped view comes right after that one. Called while a snapshot is
        loading, the loaded snapshot's view is grouped by it.
        """
        self._set_bucket(bucket)

    def since_last_publication(self) -> float:
        """Seconds since the stream last delivered a publication, or since the start.

        Views from a snapshot or a bucket change don't count. It tells a stalled
        publisher from a quiet market: the server republishes each book's whole view,
        as a reset, about every 30 s even when nothing changed (seen on every market and
        depth of devnet and testnet, though the public contract does not promise a
        cadence). A quiet market stays well under that, and an age far above it, such
        as 90 s, means the publisher or the path to it stalled while the socket stayed
        open. The SDK sets no threshold and takes no action: poll it, and on a stall
        call ``refresh_snapshot``, or close and subscribe again.
        """
        return self._publication_age()

    @property
    def _terminal_error(self) -> BaseException | None:
        """The failure that closed the subscription, for the sync client to
        report; ``None`` while it runs and after a close."""
        return getattr(self._stream, "terminal_error", None)

    @property
    def last_error(self) -> BaseException | None:
        stream = self._stream
        return getattr(stream, "last_error", None)

    async def refresh_snapshot(self) -> bool:
        """Fetch a new snapshot and merge the publications held back meanwhile.

        Returns ``True`` once the refresh completed and live delivery has
        resumed; ``last_error`` is then cleared. Returns ``False`` when the
        refresh did not complete and resume delivery: the snapshot fetch
        failed (``last_error`` holds the error, and ``on_error``, if given,
        received it), or the subscription is closed or closed during the
        refresh. A failed fetch is returned as ``False``, not raised, and the
        SDK does not retry it; cancelling the awaiting task still raises
        ``asyncio.CancelledError``.

        Until a refresh succeeds, live publications are held back, not
        delivered. They are merged once after a later successful refresh only
        while the subscription stays open and its bounded recovery buffer
        holds them: when the buffer overflows, the subscription closes with a
        ``PolyesterRealtimeOverflowError`` in ``last_error`` (also passed to
        ``on_error``) and the held publications are dropped. To retry, call
        ``refresh_snapshot()`` again; once the subscription is closed,
        subscribe again.

        A gap the stream reports meanwhile discards the fetched snapshot,
        which predates it: this then waits for the gap's refresh and returns
        True once the subscription is ready with that newer snapshot. The
        wait has no bound while gaps keep coming: wrap the call in
        ``asyncio.timeout`` to bound it. Cancelled during its own fetch,
        while that refresh is still the current one, it requests another
        refresh, so the subscription does not stay unready.
        """
        return await self._stream.refresh_snapshot()

    async def aclose(self) -> None:
        """Close the subscription and end every reader.

        Cancelling it raises :class:`asyncio.CancelledError` in its caller
        (``TimeoutError`` under ``asyncio.timeout``) once the subscription is
        closed."""
        self._close.set()
        if self._on_aclose is not None:
            self._on_aclose()
        closing = Closing()
        await closing.step(self._stream.aclose())
        if self._start_task is not None:
            await closing.settle((self._start_task,), timeout=2.0)
        with contextlib.suppress(asyncio.QueueFull):
            self._queue.put_nowait(None)
        closing.finish()

    async def __aenter__(self) -> OrderbookSubscription:
        return self

    async def __aexit__(self, *exc_info: object) -> None:
        await self.aclose()

    def unsubscribe(self) -> None:
        """Fire-and-forget close for TS-style ergonomics in running loops."""
        asyncio.get_running_loop().create_task(self.aclose())

    def __aiter__(self) -> AsyncIterator[OrderbookData]:
        return self

    async def __anext__(self) -> OrderbookData:
        self._read = True
        # Every reader ends once the subscription closes; see next_update.
        item: OrderbookData = await next_update(self._queue, self._close)
        return item
