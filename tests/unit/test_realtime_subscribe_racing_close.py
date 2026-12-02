"""A subscribe that races the client's close ends: it never hangs.

The close can run after ``subscribe_*`` passed its closed check and started
the subscription's worker, but before the worker took its first step. The
subscribe then raises ``PolyesterRealtimeError`` at once, and leaves no task
running. A subscribe on a client already closed raises at once too.
"""

from __future__ import annotations

import asyncio

import pytest

from polyester.errors import PolyesterRealtimeError
from polyester.realtime.client import AsyncRealtimeClient
from tests.unit.test_server_unsubscribe import CentrifugoServer

CHANNEL = "public:spot:trades:1:proto"


def _workers() -> list[asyncio.Task[object]]:
    return [
        task
        for task in asyncio.all_tasks()
        if not task.done() and "runner" in task.get_coro().__qualname__
    ]


async def test_a_close_before_the_worker_starts_ends_the_subscribe() -> None:
    async with CentrifugoServer() as server:
        realtime = AsyncRealtimeClient(server.url)
        go = asyncio.Event()

        async def subscribe() -> object:
            await go.wait()
            return await realtime.subscribe_proto(CHANNEL, decode=lambda data: data)

        async def close() -> None:
            await go.wait()
            await realtime.aclose()

        # Both wait on one event: set() wakes the subscribe first, which starts
        # its worker without yielding, and then the close, which cancels that
        # worker before its first step.
        subscribing = asyncio.create_task(subscribe())
        await asyncio.sleep(0)
        closing = asyncio.create_task(close())
        await asyncio.sleep(0)
        go.set()
        try:
            with pytest.raises(PolyesterRealtimeError, match="closed"):
                await asyncio.wait_for(subscribing, 2)
        finally:
            await closing
        assert _workers() == [], "a subscription worker is still running"


async def test_a_subscribe_on_a_closed_client_raises_at_once() -> None:
    async with CentrifugoServer() as server:
        realtime = AsyncRealtimeClient(server.url)
        await realtime.aclose()
        with pytest.raises(PolyesterRealtimeError, match="closed"):
            await asyncio.wait_for(realtime.subscribe_proto(CHANNEL, decode=lambda data: data), 0.5)
        with pytest.raises(PolyesterRealtimeError, match="closed"):
            await asyncio.wait_for(realtime.subscribe_private_orders("1"), 0.5)
