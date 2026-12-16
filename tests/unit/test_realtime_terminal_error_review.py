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
import gc
from typing import Any

import pytest
from websockets.asyncio.client import ClientConnection
from websockets.asyncio.server import serve

from polyester.errors import PolyesterRealtimeError, PolyesterRealtimeOverflowError
from polyester.realtime.client import CENTRIFUGO_PROTOBUF_SUBPROTOCOL, AsyncRealtimeClient
from polyester.realtime.protocol import Publication
from tests.unit.test_realtime_batch_publications import publication_frame
from tests.unit.test_server_unsubscribe import (
    ACK_CONNECT,
    ACK_SUBSCRIBE,
    CentrifugoServer,
    publication,
)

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
            # The SDK's own frames keep their locals too, but those no longer
            # refer to the connection or the queue: the worker let go of them.
            read = frames["_read_subscription"]
            assert read.get("ws") is None and read.get("queue") is None, sorted(read)
        finally:
            with contextlib.suppress(Exception):
                await sub.aclose()
            await realtime.aclose()


@pytest.mark.parametrize("reraise", [False, True], ids=["raise_from", "reraise"])
async def test_a_failed_worker_leaves_other_coroutines_frames(
    monkeypatch: pytest.MonkeyPatch, reraise: bool
) -> None:
    import inspect

    from polyester.realtime.client import AsyncSubscription
    from polyester.realtime.snapshot_then_stream import AsyncSnapshotThenStreamSubscription

    reported: list[Exception] = []
    gate = asyncio.Event()
    holding = asyncio.Event()
    held: dict[str, Any] = {}
    close = AsyncSubscription.aclose

    async def held_aclose(self: Any) -> None:
        # The coordinator closes its failed raw stream: hold it there, its
        # loop suspended with its frame in the error it reported.
        if self is held.get("raw") and not gate.is_set():
            holding.set()
            await gate.wait()
        await close(self)

    monkeypatch.setattr(AsyncSubscription, "aclose", held_aclose)
    first, second = "public:first:proto", "public:second:proto"
    async with CentrifugoServer() as server:
        realtime = AsyncRealtimeClient(server.url)

        async def snapshot() -> str:
            return "snapshot"

        coordinator: AsyncSnapshotThenStreamSubscription[str, bytes, bytes] = (
            AsyncSnapshotThenStreamSubscription(
                realtime=realtime,
                channel=first,
                decode=lambda data: data,
                fetch_snapshot=snapshot,
                read_publication=lambda item: [item],
                apply_snapshot=lambda _snapshot, _buffered: None,
                apply_live_publications=lambda _items: None,
                on_error=reported.append,
            )
        )
        try:
            await coordinator.start()
            held["raw"] = coordinator._ws_sub
            await server.wait_subscribed(first)
            # The raw stream fails for good (a text frame on the protobuf
            # socket): the coordinator reports it, then closes the raw
            # stream, and is held there. A lost connection would only resume.
            await server.conns[first][-1].send("not protobuf")
            await asyncio.wait_for(holding.wait(), 5)
            assert reported, "the coordinator reported nothing"
            runner = coordinator._runner_task.get_coro()
            assert inspect.getcoroutinestate(runner) == inspect.CORO_SUSPENDED

            def decode_batch(payload: bytes) -> list[bytes]:
                # Re-raised, the reported error's own traceback, with the
                # coordinator's frame in it, becomes the second worker's.
                if reraise:
                    raise reported[0]
                raise ValueError("second-proof") from reported[0]

            sub = await realtime.subscribe_proto_batch(
                second, decode_batch=decode_batch, auto_reconnect=False
            )
            await server.wait_subscribed(second)
            await server.push(second, publication(b"boom"))
            with pytest.raises(Exception) as raised:
                async with asyncio.timeout(5):
                    async for _ in sub:
                        pass
            if reraise:
                assert raised.value is reported[0]
            else:
                assert "second-proof" in str(raised.value)
            await asyncio.sleep(0)
            # The second worker has finished; the coordinator's loop is still
            # the suspended coroutine it was.
            assert inspect.getcoroutinestate(runner) == inspect.CORO_SUSPENDED, (
                "the second worker's teardown closed the coordinator's loop"
            )
            gate.set()
            await asyncio.sleep(0.05)
            assert inspect.getcoroutinestate(runner) != inspect.CORO_CLOSED or (
                coordinator._runner_task.done()
                and not coordinator._runner_task.cancelled()
                and coordinator._runner_task.exception() is None
            )
        finally:
            gate.set()
            await coordinator.aclose()
            await realtime.aclose()


def _client_connections_alive() -> int:
    return sum(1 for o in gc.get_objects() if issubclass(type(o), ClientConnection))


def _marked_alive(marker: bytes) -> int:
    """Objects anything still references that carry ``marker``: publications,
    frames and buffers holding it."""
    alive = 0
    for holder in gc.get_objects():
        for item in gc.get_referents(holder):
            data = item.data if isinstance(item, Publication) else item
            if not isinstance(data, bytes | bytearray | memoryview):
                continue
            # The marker itself is the test's own constant; a payload is longer.
            raw = bytes(data)
            if marker in raw and raw != marker:
                alive += 1
    return alive


async def test_a_read_timeout_keeps_no_partial_message(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    from polyester.realtime import client as realtime_client

    monkeypatch.setattr(realtime_client, "CENTRIFUGO_READ_TIMEOUT", 0.3)
    marker = b"PARTIAL-MESSAGE-MARKER"
    stalled = asyncio.Event()
    finish = asyncio.Event()

    async def handler(ws: Any) -> None:
        for ack in (ACK_CONNECT, ACK_SUBSCRIBE):
            await ws.recv()
            await ws.send(ack)

        async def fragments() -> Any:
            # The first fragment of a message whose rest never comes.
            yield marker * 512
            stalled.set()
            await finish.wait()

        with contextlib.suppress(Exception):
            await ws.send(fragments())

    async with serve(
        handler, "127.0.0.1", 0, subprotocols=[CENTRIFUGO_PROTOBUF_SUBPROTOCOL]
    ) as srv:
        port = srv.sockets[0].getsockname()[1]
        realtime = AsyncRealtimeClient(f"ws://127.0.0.1:{port}")
        sub = await realtime.subscribe_proto(
            CHANNEL, decode=lambda data: data, auto_reconnect=False
        )
        await asyncio.wait_for(stalled.wait(), 5)
        with pytest.raises(PolyesterRealtimeError, match="read timeout"):
            async with asyncio.timeout(5):
                async for _ in sub:
                    pass
        kept = sub.error
        await realtime.aclose()
        del sub
        # Let the server's handler end, so the server can close.
        finish.set()
    # The caller keeps the error; nothing of the stream is left behind it.
    assert kept is not None and kept.__traceback__ is not None
    for _ in range(20):
        gc.collect()
        if _client_connections_alive() == 0 and _marked_alive(marker) == 0:
            break
        await asyncio.sleep(0.02)
    assert _client_connections_alive() == 0, "the timed-out connection is still held"
    assert _marked_alive(marker) == 0, "the partial message is still held"


async def test_an_overflow_during_setup_keeps_no_held_back_publication() -> None:
    marker = b"SETUP-PUBLICATION-MARKER"

    async def handler(ws: Any) -> None:
        await ws.recv()
        await ws.send(ACK_CONNECT)
        await ws.recv()
        # Publications before the subscribe reply are held back during setup:
        # more than setup holds.
        await ws.send(b"".join(publication_frame(marker + b"%d" % n) for n in range(210)))
        with contextlib.suppress(Exception):
            await ws.wait_closed()

    async with serve(
        handler, "127.0.0.1", 0, subprotocols=[CENTRIFUGO_PROTOBUF_SUBPROTOCOL]
    ) as srv:
        port = srv.sockets[0].getsockname()[1]
        realtime = AsyncRealtimeClient(f"ws://127.0.0.1:{port}")
        with pytest.raises(PolyesterRealtimeOverflowError, match="setup buffer full") as raised:
            await asyncio.wait_for(realtime.subscribe_proto(CHANNEL, decode=lambda data: data), 5)
        kept = raised.value
        await realtime.aclose()
    assert kept.__traceback__ is not None
    for _ in range(20):
        gc.collect()
        if _client_connections_alive() == 0 and _marked_alive(marker) == 0:
            break
        await asyncio.sleep(0.02)
    assert _marked_alive(marker) == 0, "the held-back publications are still held"
    assert _client_connections_alive() == 0, "the connection is still held"
