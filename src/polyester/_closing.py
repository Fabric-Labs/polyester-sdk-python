"""Closing that a cancelled caller does not cut short.

A close waits for the tasks it cancelled, then closes what is left. When its
caller is cancelled meanwhile, the close still runs to its end, and only then
raises the caller's ``CancelledError``: the caller is cancelled, as by any
await, and everything is closed all the same. The same error is raised, so
``asyncio.timeout`` and ``asyncio.wait_for`` still turn it into
``TimeoutError``.
"""

from __future__ import annotations

import asyncio
from collections.abc import Awaitable, Iterable
from typing import Any


class Closing:
    """Keep the caller's cancellation across a close's steps; ``finish`` raises it."""

    def __init__(self) -> None:
        self._cancelled: asyncio.CancelledError | None = None

    def keep(self, cancelled: asyncio.CancelledError) -> None:
        if self._cancelled is None:
            self._cancelled = cancelled

    async def step(self, awaitable: Awaitable[Any]) -> None:
        """Await one close step; the caller's cancellation is kept, not raised."""
        try:
            await awaitable
        except asyncio.CancelledError as exc:
            self.keep(exc)

    async def settle(self, tasks: Iterable[asyncio.Task[Any]], timeout: float) -> None:
        """Wait up to ``timeout`` seconds for cancelled ``tasks`` to end.

        Their own outcomes, a cancellation or a failure, are never raised: each
        is retrieved when its task ends. A task still running at the deadline
        is cancelled once more and left to end. A cancellation of the caller
        does not cut the wait short; it is kept for ``finish``.
        """
        pending = {task for task in tasks if task is not asyncio.current_task()}
        for task in pending:
            task.add_done_callback(_retrieve_outcome)
        loop = asyncio.get_running_loop()
        deadline = loop.time() + timeout
        while pending:
            remaining = deadline - loop.time()
            if remaining <= 0:
                break
            try:
                # Unlike awaiting a task, asyncio.wait raises nothing of the
                # tasks': a CancelledError here is the caller's.
                _done, pending = await asyncio.wait(pending, timeout=remaining)
            except asyncio.CancelledError as exc:
                self.keep(exc)
                pending = {task for task in pending if not task.done()}
        for task in pending:
            task.cancel()

    def finish(self) -> None:
        """Raise the caller's cancellation, if a step kept one."""
        cancelled, self._cancelled = self._cancelled, None
        if cancelled is not None:
            raise cancelled


def _retrieve_outcome(task: asyncio.Task[Any]) -> None:
    if not task.cancelled():
        task.exception()
