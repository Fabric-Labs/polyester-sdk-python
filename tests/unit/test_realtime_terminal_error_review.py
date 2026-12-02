"""A realtime subscription's terminal error, however its worker winds down.

- An overflow is recorded when it is detected, before the worker's cleanup
  awaits anything, so a close during that cleanup cannot lose it: a reader
  that drained the queue raises it.
- The locals of the application's own frames in the error's traceback, such
  as a decoder's, are kept; only the SDK's frames let go of theirs.
"""

from __future__ import annotations

import asyncio
import contextlib
from typing import Any

import pytest
from websockets.asyncio.client import ClientConnection

from polyester.errors import PolyesterRealtimeOverflowError
from polyester.realtime.client import AsyncRealtimeClient
from tests.unit.test_server_unsubscribe import CentrifugoServer, publication

CHANNEL = "public:spot:trades:1:proto"


async def test_a_close_during_the_workers_unwind_keeps_the_overflow(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    unwinding = asyncio.Event()
    release = asyncio.Event()
    leave = ClientConnection.__aexit__

    async def held_exit(self: Any, *exc_info: Any) -> Any:
        # The connection's teardown, held while the overflow unwinds.
        if exc_info[0] is PolyesterRealtimeOverflowError:
            unwinding.set()
            await release.wait()
        return await leave(self, *exc_info)

    monkeypatch.setattr(ClientConnection, "__aexit__", held_exit)
    async with CentrifugoServer() as server:
        realtime = AsyncRealtimeClient(server.url, max_queue_size=3)
        sub = await realtime.subscribe_proto(CHANNEL, decode=lambda data: data)
        try:
            await server.wait_subscribed(CHANNEL)
            await server.push(CHANNEL, b"".join(publication(b"p%d" % n) for n in range(5)))
            await asyncio.wait_for(unwinding.wait(), 5)

            async def read_all() -> list[bytes]:
                return [item async for item in sub]

            reader = asyncio.create_task(read_all())
            # The reader drains the queue, then waits on the worker.
            for _ in range(20):
                await asyncio.sleep(0)
            assert not reader.done()
            # The close cancels the worker in its cleanup, before it caught
            # the overflow.
            await sub.aclose()
            with pytest.raises(PolyesterRealtimeOverflowError):
                await asyncio.wait_for(reader, 5)
            assert isinstance(sub.error, PolyesterRealtimeOverflowError)
        finally:
            release.set()
            await realtime.aclose()


async def test_a_terminal_error_keeps_the_application_decoders_locals() -> None:
    class Marker:
        pass

    def decode_batch(payload: bytes) -> list[bytes]:
        kept = Marker()  # noqa: F841 - must survive in the traceback
        if payload == b"boom":
            raise ValueError("decoder-proof")
        return [payload]

    async with CentrifugoServer() as server:
        realtime = AsyncRealtimeClient(server.url)
        sub = await realtime.subscribe_proto_batch(
            CHANNEL, decode_batch=decode_batch, auto_reconnect=False
        )
        try:
            await server.wait_subscribed(CHANNEL)
            await server.push(CHANNEL, publication(b"boom"))
            with pytest.raises(ValueError, match="decoder-proof"):
                async with asyncio.timeout(5):
                    async for _ in sub:
                        pass
            # The worker has finished: whatever it clears is cleared by now.
            assert sub._task is None or sub._task.done()
            await asyncio.sleep(0)
            frames = {}
            tb = sub.error.__traceback__
            while tb is not None:
                frames[tb.tb_frame.f_code.co_name] = tb.tb_frame.f_locals
                tb = tb.tb_next
            assert "decode_batch" in frames, list(frames)
            assert isinstance(frames["decode_batch"].get("kept"), Marker), (
                "the application's decoder lost its locals"
            )
            assert frames["decode_batch"].get("payload") == b"boom"
            # The SDK's own frames let go of the connection and queue.
            assert frames.get("_read_subscription", {}) == {}
        finally:
            with contextlib.suppress(Exception):
                await sub.aclose()
            await realtime.aclose()
