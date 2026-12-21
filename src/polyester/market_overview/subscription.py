from __future__ import annotations

import asyncio
import contextlib
from collections.abc import AsyncIterator

from polyester._closing import Closing
from polyester.models.market import MarketOverviewEntry
from polyester.realtime.client import next_update


class MarketOverviewSubscription:
    """Merged market-overview stream: REST snapshot then realtime row updates."""

    def __init__(
        self,
        *,
        queue: asyncio.Queue[list[MarketOverviewEntry] | None],
        close: asyncio.Event,
        stream,
        start_task: asyncio.Task[None] | None = None,
    ) -> None:
        self._queue = queue
        self._close = close
        self._stream = stream
        self._start_task = start_task
        # Whether the iterator has been read: until then, with on_event set,
        # its queue keeps the newest views instead of failing when full.
        self._read = False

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
        closing = Closing()
        await closing.step(self._stream.aclose())
        if self._start_task is not None:
            await closing.settle((self._start_task,), timeout=2.0)
        with contextlib.suppress(asyncio.QueueFull):
            self._queue.put_nowait(None)
        closing.finish()

    async def __aenter__(self) -> MarketOverviewSubscription:
        return self

    async def __aexit__(self, *exc_info: object) -> None:
        await self.aclose()

    def unsubscribe(self) -> None:
        asyncio.get_running_loop().create_task(self.aclose())

    def __aiter__(self) -> AsyncIterator[list[MarketOverviewEntry]]:
        return self

    async def __anext__(self) -> list[MarketOverviewEntry]:
        self._read = True
        # Every reader ends once the subscription closes; see next_update.
        item: list[MarketOverviewEntry] = await next_update(self._queue, self._close)
        return item
