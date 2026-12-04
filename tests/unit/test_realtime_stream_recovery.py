"""Centrifugo stream recovery across reconnects, through the public realtime
client against a real local Centrifugo-shaped socket that keeps history.

The stream reports a lost connection in band, right after the last publication
before it, and the resume after it: recovered, with the missed publications
first, or a gap.
"""

from __future__ import annotations

import asyncio
import contextlib
from collections.abc import Callable
from dataclasses import dataclass, field

import httpx
import pytest
import websockets
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey

from polyester.auth import ApiKeyCredentials
from polyester.errors import PolyesterAuthError, PolyesterRealtimeError, PolyesterRedirectError
from polyester.realtime import Disconnected, Publication, Resumed
from polyester.realtime.client import AsyncRealtimeClient
from polyester.realtime.snapshot_then_stream import AsyncSnapshotThenStreamSubscription
from tests.unit.test_server_unsubscribe import unsubscribe

CHANNEL = "public:spot:trades:1:proto"
DISCONNECTED = "disconnected"
RECOVERED = "recovered"
GAP = "gap"


def _varint(value: int) -> bytes:
    out = bytearray()
    while True:
        byte = value & 0x7F
        value >>= 7
        out.append(byte | (0x80 if value else 0))
        if not value:
            return bytes(out)


def _field(number: int, payload: bytes) -> bytes:
    return _varint((number << 3) | 2) + _varint(len(payload)) + payload


def _uint(number: int, value: int) -> bytes:
    return _varint(number << 3) + _varint(value)


def _frame(reply: bytes) -> bytes:
    return _varint(len(reply)) + reply


def _publication(data: bytes, offset: int) -> bytes:
    """Publication { data = 4, offset = 6 }."""
    return _field(4, data) + (_uint(6, offset) if offset else b"")


def _push(data: bytes, offset: int) -> bytes:
    return _frame(_field(4, _field(4, _publication(data, offset))))


def _read_varint(data: bytes, at: int) -> tuple[int, int]:
    value = shift = 0
    while True:
        byte = data[at]
        at += 1
        value |= (byte & 0x7F) << shift
        if not byte & 0x80:
            return value, at
        shift += 7


def _fields(data: bytes) -> list[tuple[int, int | bytes]]:
    out: list[tuple[int, int | bytes]] = []
    at = 0
    while at < len(data):
        key, at = _read_varint(data, at)
        if key & 7 == 0:
            value, at = _read_varint(data, at)
            out.append((key >> 3, value))
        else:
            length, at = _read_varint(data, at)
            out.append((key >> 3, data[at : at + length]))
            at += length
    return out


@dataclass(frozen=True)
class SubscribeRequest:
    channel: str
    recover: bool = False
    epoch: str = ""
    offset: int = 0


def _subscribe_request(frame: bytes) -> SubscribeRequest:
    length, at = _read_varint(frame, 0)
    for number, body in _fields(frame[at : at + length]):
        if number != 5 or not isinstance(body, bytes):
            continue
        values = dict(_fields(body))
        channel = values.get(1, b"")
        epoch = values.get(6, b"")
        return SubscribeRequest(
            channel=channel.decode() if isinstance(channel, bytes) else "",
            recover=bool(values.get(3, 0)),
            epoch=epoch.decode() if isinstance(epoch, bytes) else "",
            offset=values.get(7, 0) if isinstance(values.get(7, 0), int) else 0,  # type: ignore[arg-type]
        )
    raise AssertionError("no subscribe command")


@dataclass
class Recovery:
    """How a channel with history answers a subscribe that asks to recover.
    The default answers as Centrifugo does."""

    expired: bool = False
    overlap: int = 0
    filtered: int = 0
    ignore_epoch: bool = False
    expired_with_publications: bool = False


@dataclass
class Stream:
    epoch: str
    recovery: Recovery
    top: int = 0
    history: list[tuple[int, bytes]] = field(default_factory=list)


class HistoryServer:
    """Real socket answering connect and subscribe; a channel keeps a history
    with a stream position and recovers like Centrifugo."""

    def __init__(self) -> None:
        self.streams: dict[str, Stream] = {}
        self.conns: dict[str, websockets.ServerConnection] = {}
        self.requests: list[SubscribeRequest] = []
        self.subscribed: asyncio.Queue[str] = asyncio.Queue()
        self.refuse: Callable[[str], int | None] | None = None
        # Whether a refusal is a temporary Centrifugo error.
        self.refuse_temporary = False
        self.silent = False
        self.connects = 0
        self.url = ""
        self._server: websockets.Server | None = None

    async def __aenter__(self) -> HistoryServer:
        self._server = await websockets.serve(
            self._handle, "127.0.0.1", 0, subprotocols=["centrifuge-protobuf"]
        )
        self.url = f"ws://127.0.0.1:{self._server.sockets[0].getsockname()[1]}"
        return self

    async def __aexit__(self, *exc_info: object) -> None:
        assert self._server is not None
        self._server.close()
        with contextlib.suppress(Exception):
            await asyncio.wait_for(self._server.wait_closed(), timeout=2)

    async def _handle(self, ws: websockets.ServerConnection) -> None:
        self.connects += 1
        if self.silent:
            await ws.wait_closed()
            return
        await ws.recv()
        await ws.send(_frame(_uint(1, 1)))
        command = await ws.recv()
        assert isinstance(command, bytes)
        request = _subscribe_request(command)
        self.requests.append(request)
        code = self.refuse(request.channel) if self.refuse is not None else None
        if code is not None:
            error = _uint(1, code) + _field(2, b"refused")
            if self.refuse_temporary:
                error += _uint(3, 1)
            await ws.send(_frame(_uint(1, 2) + _field(2, error)))
            await ws.wait_closed()
            return
        stream = self.streams.get(request.channel)
        reply = _frame(_uint(1, 2))
        if stream is not None:
            reply = _frame(_uint(1, 2) + _field(6, self._result(stream, request)))
        # Answered from the history and live in one step: a publication is
        # either in the answer or pushed after it.
        self.conns[request.channel] = ws
        await ws.send(reply)
        self.subscribed.put_nowait(request.channel)
        await ws.wait_closed()

    @staticmethod
    def _result(stream: Stream, request: SubscribeRequest) -> bytes:
        """SubscribeResult { recoverable = 3, epoch = 6, publications = 7,
        recovered = 8, offset = 9, positioned = 10, was_recovering = 12 }."""
        result = _uint(3, 1) + _field(6, stream.epoch.encode())
        if request.recover:
            recovery = stream.recovery
            start = max(request.offset - recovery.overlap, 0)
            missed = [(o, d) for o, d in stream.history if o > start]
            complete = len(missed) + start == stream.top
            same_epoch = request.epoch == stream.epoch or recovery.ignore_epoch
            recovered = (
                not recovery.expired
                and not recovery.expired_with_publications
                and same_epoch
                and complete
            )
            returned = missed[: len(missed) - recovery.filtered]
            if recovered or recovery.expired_with_publications:
                for offset, data in returned:
                    result += _field(7, _publication(data, offset))
            if recovered:
                result += _uint(8, 1)
        result += _uint(9, stream.top) + _uint(10, 1)
        if request.recover:
            result += _uint(12, 1)
        return result

    def keep_history(self, channel: str, epoch: str, recovery: Recovery | None = None) -> None:
        self.streams[channel] = Stream(epoch, recovery or Recovery())

    def restart_stream(self, channel: str, epoch: str) -> None:
        stream = self.streams[channel]
        stream.epoch, stream.top, stream.history = epoch, 0, []

    async def publish(self, channel: str, data: bytes) -> int:
        stream = self.streams[channel]
        stream.top += 1
        stream.history.append((stream.top, data))
        conn = self.conns.get(channel)
        if conn is not None:
            with contextlib.suppress(websockets.ConnectionClosed):
                await conn.send(_push(data, stream.top))
        return stream.top

    async def republish(self, channel: str, offset: int) -> None:
        data = dict(self.streams[channel].history)[offset]
        await self.conns[channel].send(_push(data, offset))

    async def drop(self, channel: str) -> None:
        conn = self.conns.pop(channel)
        await conn.close()

    async def wait_subscribed(self, channel: str, timeout: float = 10) -> None:
        async with asyncio.timeout(timeout):
            while await self.subscribed.get() != channel:
                pass


def _describe(event: object) -> object:
    match event:
        case Publication(value):
            return value.decode() if isinstance(value, bytes) else value
        case Disconnected():
            return DISCONNECTED
        case Resumed(recovered=True):
            return RECOVERED
        case Resumed(recovered=False):
            return GAP
    raise AssertionError(f"unexpected {event!r}")


async def _events(sub, count: int) -> list[object]:
    """The next ``count`` events, then nothing more for a moment."""
    got: list[object] = []
    async with asyncio.timeout(10):
        while len(got) < count:
            got.append(_describe(await anext(sub)))
    with contextlib.suppress(TimeoutError):
        async with asyncio.timeout(0.2):
            extra = await anext(sub)
            raise AssertionError(f"after {got}, unexpected {extra!r}")
    return got


async def _ended(sub) -> BaseException | None:
    """Reads until the subscription ends; its terminal error, if any."""
    async with asyncio.timeout(10):
        try:
            async for event in sub:
                raise AssertionError(f"unexpected {event!r} before the end")
        except PolyesterRealtimeError as exc:
            return exc
    return None


async def _subscribe(server: HistoryServer, decode=lambda data: data):
    rt = AsyncRealtimeClient(server.url)
    sub = await rt.subscribe_proto(CHANNEL, decode=decode)
    await server.wait_subscribed(CHANNEL)
    return rt, sub


def _recover_from(epoch: str, offset: int) -> SubscribeRequest:
    return SubscribeRequest(CHANNEL, recover=True, epoch=epoch, offset=offset)


async def test_recovered_resume_delivers_missed_publications_before_the_marker() -> None:
    async with HistoryServer() as server:
        server.keep_history(CHANNEL, "e1")
        rt, sub = await _subscribe(server)
        await server.publish(CHANNEL, b"p1")
        await server.publish(CHANNEL, b"p2")
        await server.drop(CHANNEL)
        await server.publish(CHANNEL, b"p3")
        await server.publish(CHANNEL, b"p4")
        assert await _events(sub, 6) == ["p1", "p2", DISCONNECTED, "p3", "p4", RECOVERED]
        assert await server.publish(CHANNEL, b"p5") == 5
        assert await _events(sub, 1) == ["p5"]
        assert server.requests == [SubscribeRequest(CHANNEL), _recover_from("e1", 2)]

        # A second drop recovers from the position the first resume reached.
        await server.drop(CHANNEL)
        await server.publish(CHANNEL, b"p6")
        assert await _events(sub, 3) == [DISCONNECTED, "p6", RECOVERED]
        assert server.requests[2] == _recover_from("e1", 5)
        assert sub.error is None
        await rt.aclose()


async def test_unrecovered_resume_raises_the_gap() -> None:
    async with HistoryServer() as server:
        server.keep_history(CHANNEL, "e1", Recovery(expired=True))
        rt, sub = await _subscribe(server)
        await server.publish(CHANNEL, b"p1")
        await server.drop(CHANNEL)
        await server.publish(CHANNEL, b"p2")
        assert await _events(sub, 3) == ["p1", DISCONNECTED, GAP]
        assert server.requests[1] == _recover_from("e1", 1)
        await server.publish(CHANNEL, b"p3")
        assert await _events(sub, 1) == ["p3"]
        await rt.aclose()


async def test_changed_epoch_raises_the_gap_and_restarts_the_offsets() -> None:
    async with HistoryServer() as server:
        server.keep_history(CHANNEL, "e1")
        rt, sub = await _subscribe(server)
        for payload in (b"p1", b"p2", b"p3"):
            await server.publish(CHANNEL, payload)
        await server.drop(CHANNEL)
        server.restart_stream(CHANNEL, "e2")
        await server.publish(CHANNEL, b"q1")
        assert await _events(sub, 5) == ["p1", "p2", "p3", DISCONNECTED, GAP]
        assert server.requests[1] == _recover_from("e1", 3)
        assert await server.publish(CHANNEL, b"q2") == 2
        assert await _events(sub, 1) == ["q2"]

        await server.drop(CHANNEL)
        await server.publish(CHANNEL, b"q3")
        assert await _events(sub, 3) == [DISCONNECTED, "q3", RECOVERED]
        assert server.requests[2] == _recover_from("e2", 2)
        await rt.aclose()


async def test_duplicates_are_delivered_once() -> None:
    async with HistoryServer() as server:
        server.keep_history(CHANNEL, "e1", Recovery(overlap=2))
        rt, sub = await _subscribe(server)
        await server.publish(CHANNEL, b"p1")
        await server.publish(CHANNEL, b"p2")
        await server.drop(CHANNEL)
        await server.publish(CHANNEL, b"p3")
        await server.publish(CHANNEL, b"p4")
        assert await _events(sub, 6) == ["p1", "p2", DISCONNECTED, "p3", "p4", RECOVERED]
        await server.republish(CHANNEL, 4)
        await server.republish(CHANNEL, 1)
        await server.publish(CHANNEL, b"p5")
        assert await _events(sub, 1) == ["p5"]
        await rt.aclose()


async def test_recovered_set_with_an_undecodable_publication_is_a_gap() -> None:
    def decode(data: bytes) -> bytes:
        if data == b"bad":
            raise ValueError("undecodable")
        return data

    async with HistoryServer() as server:
        server.keep_history(CHANNEL, "e1")
        rt, sub = await _subscribe(server, decode)
        reported: list[BaseException] = []
        sub.set_on_error(reported.append)
        await server.publish(CHANNEL, b"p1")
        await server.drop(CHANNEL)
        for payload in (b"p2", b"bad", b"p4"):
            await server.publish(CHANNEL, payload)
        assert await _events(sub, 3) == ["p1", DISCONNECTED, GAP]
        assert any("undecodable" in str(error) for error in reported), reported
        await server.publish(CHANNEL, b"p5")
        assert await _events(sub, 1) == ["p5"]
        assert len(server.requests) == 2, "no further reconnect"
        await rt.aclose()


async def test_recovered_answer_from_another_epoch_is_a_gap() -> None:
    async with HistoryServer() as server:
        server.keep_history(CHANNEL, "e1", Recovery(ignore_epoch=True))
        rt, sub = await _subscribe(server)
        await server.publish(CHANNEL, b"p1")
        await server.drop(CHANNEL)
        server.restart_stream(CHANNEL, "e2")
        await server.publish(CHANNEL, b"q1")
        await server.publish(CHANNEL, b"q2")
        assert await _events(sub, 3) == ["p1", DISCONNECTED, GAP]
        assert server.requests[1] == _recover_from("e1", 1)
        await server.publish(CHANNEL, b"q3")
        assert await _events(sub, 1) == ["q3"]
        await rt.aclose()


async def test_publications_returned_without_recovery_are_not_delivered() -> None:
    async with HistoryServer() as server:
        server.keep_history(CHANNEL, "e1", Recovery(expired_with_publications=True))
        rt, sub = await _subscribe(server)
        await server.publish(CHANNEL, b"p1")
        await server.drop(CHANNEL)
        await server.publish(CHANNEL, b"p2")
        assert await _events(sub, 3) == ["p1", DISCONNECTED, GAP]
        await rt.aclose()


async def test_recovered_resume_continues_from_the_servers_position() -> None:
    async with HistoryServer() as server:
        server.keep_history(CHANNEL, "e1", Recovery(filtered=1))
        rt, sub = await _subscribe(server)
        await server.publish(CHANNEL, b"p1")
        await server.drop(CHANNEL)
        await server.publish(CHANNEL, b"p2")
        await server.publish(CHANNEL, b"p3")
        assert await _events(sub, 4) == ["p1", DISCONNECTED, "p2", RECOVERED]
        await server.republish(CHANNEL, 3)
        await server.publish(CHANNEL, b"p4")
        assert await _events(sub, 1) == ["p4"]
        await rt.aclose()


async def test_refused_channel_on_reconnect_ends_the_subscription() -> None:
    async with HistoryServer() as server:
        server.keep_history(CHANNEL, "e1")
        rt, sub = await _subscribe(server)
        await server.publish(CHANNEL, b"p1")
        server.refuse = lambda _channel: 103
        await server.drop(CHANNEL)
        assert await _events(sub, 2) == ["p1", DISCONNECTED]
        error = await _ended(sub)
        assert error is not None and "centrifugo error 103" in str(error), error
        assert not sub.is_alive
        await rt.aclose()


async def test_expired_token_reply_on_reconnect_is_retried() -> None:
    async with HistoryServer() as server:
        server.keep_history(CHANNEL, "e1")
        rt, sub = await _subscribe(server)
        await server.publish(CHANNEL, b"p1")
        replies = iter([109])
        server.refuse = lambda _channel: next(replies, None)
        await server.drop(CHANNEL)
        assert await _events(sub, 3) == ["p1", DISCONNECTED, RECOVERED]
        assert sub.error is None
        await rt.aclose()


async def test_refused_token_on_reconnect_ends_the_subscription() -> None:
    channel = "private:ledger:transfers:2305843009213693953:proto"
    refusing = False

    def respond(request: httpx.Request) -> httpx.Response:
        if request.url.path == "/v1/rt/subscribe" and refusing:
            return httpx.Response(403, json={"code": "permission_denied", "message": "no"})
        return httpx.Response(200, json={"token": "t"})

    credentials = ApiKeyCredentials(
        key_id="ak_test", private_key=Ed25519PrivateKey.generate().private_bytes_raw()
    )
    async with (
        HistoryServer() as server,
        httpx.AsyncClient(transport=httpx.MockTransport(respond)) as http,
    ):
        rt = AsyncRealtimeClient(
            server.url, api_url="https://api.test", credentials=credentials, http=http
        )
        sub = await rt.subscribe_proto(channel, decode=lambda data: data)
        await server.wait_subscribed(channel)
        refusing = True
        await server.drop(channel)
        assert await _events(sub, 1) == [DISCONNECTED]
        with pytest.raises(PolyesterAuthError):
            async with asyncio.timeout(10):
                async for event in sub:
                    raise AssertionError(f"unexpected {event!r}")
        assert not sub.is_alive
        await rt.aclose()


async def test_close_while_reconnecting_ends_cleanly() -> None:
    async with HistoryServer() as server:
        rt, sub = await _subscribe(server)
        connects = server.connects
        server.silent = True
        await server.drop(CHANNEL)
        assert await _events(sub, 1) == [DISCONNECTED]
        # Close while the reconnect's socket waits for the connect reply,
        # past the backoff.
        async with asyncio.timeout(10):
            while server.connects == connects:
                await asyncio.sleep(0.005)
        await sub.aclose()
        assert await _ended(sub) is None
        assert sub.error is None
        await rt.aclose()


async def test_temporary_subscribe_errors_on_reconnect_are_retried() -> None:
    async with HistoryServer() as server:
        server.keep_history(CHANNEL, "e1")
        rt, sub = await _subscribe(server)
        await server.publish(CHANNEL, b"p1")
        replies = iter([103, 103, 103])
        server.refuse = lambda _channel: next(replies, None)
        server.refuse_temporary = True
        await server.drop(CHANNEL)
        await server.publish(CHANNEL, b"p2")
        assert await _events(sub, 4) == ["p1", DISCONNECTED, "p2", RECOVERED]
        assert len(server.requests) == 5, "three refused, one answered"
        assert sub.error is None
        await rt.aclose()


class Managed:
    """A snapshot-then-stream consumer: what it applied, and how often it
    loaded its snapshot and saw a reconnect."""

    def __init__(self, server: HistoryServer, block_second: asyncio.Event | None = None) -> None:
        self.applied: list[str] = []
        self.fetches = 0
        self.reconnects = 0
        self.rt = AsyncRealtimeClient(server.url)

        async def fetch() -> str:
            self.fetches += 1
            n = self.fetches
            if n == 2 and block_second is not None:
                await block_second.wait()
            return f"snapshot {n}"

        def apply_snapshot(snapshot: str, pending: list[bytes]) -> None:
            self.applied.append(snapshot)
            self.applied.extend(p.decode() for p in pending)

        def apply(items: list[bytes]) -> None:
            self.applied.extend(p.decode() for p in items)

        def reconnected() -> None:
            self.reconnects += 1

        self.stream = AsyncSnapshotThenStreamSubscription[str, bytes](
            realtime=self.rt,
            channel=CHANNEL,
            decode=lambda data: data,
            fetch_snapshot=fetch,
            read_publication=lambda p: [p],
            apply_snapshot=apply_snapshot,
            apply_live_publications=apply,
            on_reconnect=reconnected,
            max_buffered_publications=8,
        )

    async def applied_to(self, want: list[str]) -> None:
        try:
            async with asyncio.timeout(10):
                while self.applied != want:
                    await asyncio.sleep(0.005)
        except TimeoutError:
            raise AssertionError(f"applied {self.applied}, want {want}") from None


async def test_managed_stream_does_not_reload_after_a_recovered_resume() -> None:
    async with HistoryServer() as server:
        server.keep_history(CHANNEL, "e1")
        managed = Managed(server)
        await managed.stream.start()
        await server.wait_subscribed(CHANNEL)
        await server.publish(CHANNEL, b"a")
        await managed.applied_to(["snapshot 1", "a"])
        await server.drop(CHANNEL)
        await server.publish(CHANNEL, b"b")
        await managed.applied_to(["snapshot 1", "a", "b"])
        await server.wait_subscribed(CHANNEL)
        await server.publish(CHANNEL, b"c")
        await managed.applied_to(["snapshot 1", "a", "b", "c"])
        assert managed.reconnects == 1
        assert managed.fetches == 1, "no reload"
        await managed.rt.aclose()


async def test_managed_stream_reloads_after_a_gap() -> None:
    async with HistoryServer() as server:
        server.keep_history(CHANNEL, "e1", Recovery(expired=True))
        managed = Managed(server)
        await managed.stream.start()
        await server.wait_subscribed(CHANNEL)
        await server.publish(CHANNEL, b"a")
        await managed.applied_to(["snapshot 1", "a"])
        await server.drop(CHANNEL)
        await server.publish(CHANNEL, b"lost")
        await managed.applied_to(["snapshot 1", "a", "snapshot 2"])
        await server.publish(CHANNEL, b"c")
        await managed.applied_to(["snapshot 1", "a", "snapshot 2", "c"])
        assert managed.reconnects == 1
        assert managed.fetches == 2, "one reload"
        await managed.rt.aclose()


async def _subscribe_batched(server: HistoryServer, max_queue_size: int):
    rt = AsyncRealtimeClient(server.url, max_queue_size=max_queue_size)
    sub = await rt.subscribe_proto_batch(CHANNEL, decode_batch=lambda data: [data, data, data])
    await server.wait_subscribed(CHANNEL)
    return rt, sub


async def _resume_measured(sub) -> None:
    """Waits, reading nothing, until the subscription queued an item after the
    drop marker. It measures its free space after a resubscribe before it
    queues anything, so that measurement saw just the marker."""
    async with asyncio.timeout(10):
        while sub._queue.qsize() < 2:
            await asyncio.sleep(0.005)


async def test_recovered_set_larger_than_the_queue_is_a_gap() -> None:
    async with HistoryServer() as server:
        server.keep_history(CHANNEL, "e1")
        rt, sub = await _subscribe_batched(server, 7)
        await server.publish(CHANNEL, b"p1")
        assert await _events(sub, 3) == ["p1", "p1", "p1"]
        await server.drop(CHANNEL)
        await server.publish(CHANNEL, b"p2")
        await server.publish(CHANNEL, b"p3")
        await _resume_measured(sub)
        # The unread drop marker leaves six slots: six recovered items and the
        # resume marker do not fit.
        assert await _events(sub, 2) == [DISCONNECTED, GAP]
        await server.publish(CHANNEL, b"p4")
        assert await _events(sub, 3) == ["p4", "p4", "p4"]
        assert sub.error is None
        await rt.aclose()


async def test_recovered_set_that_exactly_fits_the_queue_is_delivered() -> None:
    async with HistoryServer() as server:
        server.keep_history(CHANNEL, "e1")
        rt, sub = await _subscribe_batched(server, 8)
        await server.publish(CHANNEL, b"p1")
        assert await _events(sub, 3) == ["p1", "p1", "p1"]
        await server.drop(CHANNEL)
        await server.publish(CHANNEL, b"p2")
        await server.publish(CHANNEL, b"p3")
        await _resume_measured(sub)
        # Seven slots: six recovered items and the resume marker fill them.
        assert await _events(sub, 8) == [DISCONNECTED] + ["p2"] * 3 + ["p3"] * 3 + [RECOVERED]
        await rt.aclose()


async def test_undecodable_live_publication_is_a_gap() -> None:
    def decode(data: bytes) -> bytes:
        if data == b"bad":
            raise ValueError("undecodable")
        return data

    async with HistoryServer() as server:
        server.keep_history(CHANNEL, "e1")
        rt, sub = await _subscribe(server, decode)
        await server.publish(CHANNEL, b"p1")
        await server.publish(CHANNEL, b"bad")
        assert await _events(sub, 3) == ["p1", DISCONNECTED, GAP]
        assert server.requests[1] == SubscribeRequest(CHANNEL), "no recovery past it"
        await server.publish(CHANNEL, b"p3")
        assert await _events(sub, 1) == ["p3"]
        await rt.aclose()


async def test_managed_stream_refreshes_again_for_a_gap_during_a_refresh() -> None:
    async with HistoryServer() as server:
        server.keep_history(CHANNEL, "e1", Recovery(expired=True))
        release = asyncio.Event()
        managed = Managed(server, release)
        await managed.stream.start()
        await server.wait_subscribed(CHANNEL)
        await server.publish(CHANNEL, b"a")
        await managed.applied_to(["snapshot 1", "a"])
        await server.drop(CHANNEL)
        await server.wait_subscribed(CHANNEL)
        async with asyncio.timeout(10):
            while managed.fetches < 2:
                await asyncio.sleep(0.005)
        # A second gap while the first one's refresh waits on its fetch.
        await server.drop(CHANNEL)
        await server.wait_subscribed(CHANNEL)
        await server.publish(CHANNEL, b"b")
        release.set()
        async with asyncio.timeout(10):
            while managed.fetches < 3 or "b" not in managed.applied:
                await asyncio.sleep(0.005)
        await asyncio.sleep(0.2)
        assert managed.fetches == 3
        assert managed.reconnects == 2
        await managed.rt.aclose()


async def test_managed_stream_reports_a_drop_closed_once() -> None:
    # A drop, then a resubscribe the token API refuses, which ends the
    # stream: its connection closed once, so on_close runs once.
    channel = "private:ledger:transfers:2305843009213693953:proto"
    refusing = False
    refused = 0

    def respond(request: httpx.Request) -> httpx.Response:
        nonlocal refused
        if request.url.path == "/v1/rt/subscribe" and refusing:
            refused += 1
            return httpx.Response(403, json={"code": "permission_denied", "message": "no"})
        return httpx.Response(200, json={"token": "t"})

    credentials = ApiKeyCredentials(
        key_id="ak_test", private_key=Ed25519PrivateKey.generate().private_bytes_raw()
    )
    opened = closed = 0

    def on_open() -> None:
        nonlocal opened
        opened += 1

    def on_close() -> None:
        nonlocal closed
        closed += 1

    async with (
        HistoryServer() as server,
        httpx.AsyncClient(transport=httpx.MockTransport(respond)) as http,
    ):
        server.keep_history(channel, "e1")
        rt = AsyncRealtimeClient(
            server.url, api_url="https://api.test", credentials=credentials, http=http
        )

        async def fetch() -> str:
            return "snapshot"

        stream = AsyncSnapshotThenStreamSubscription[str, bytes](
            realtime=rt,
            channel=channel,
            decode=lambda data: data,
            fetch_snapshot=fetch,
            read_publication=lambda p: [p],
            apply_snapshot=lambda _snapshot, _pending: None,
            apply_live_publications=lambda _items: None,
            on_open=on_open,
            on_close=on_close,
        )
        await stream.start()
        await server.wait_subscribed(channel)
        refusing = True
        await server.drop(channel)
        async with asyncio.timeout(10):
            while not stream.is_disposed():
                await asyncio.sleep(0.01)
        assert refused == 1
        assert (opened, closed) == (1, 1)
        await rt.aclose()
        assert (opened, closed) == (1, 1)


class LoggedStream:
    """A managed stream that logs its open, close, reconnect and terminal
    callbacks in order. Its second snapshot fetch waits for ``block_second``
    when given."""

    def __init__(
        self,
        rt: AsyncRealtimeClient,
        channel: str,
        *,
        max_buffered: int = 8,
        block_second: asyncio.Event | None = None,
    ) -> None:
        self.log: list[str] = []
        self.fetches = 0

        async def fetch() -> str:
            self.fetches += 1
            if self.fetches == 2 and block_second is not None:
                await block_second.wait()
            return "snapshot"

        self.stream = AsyncSnapshotThenStreamSubscription[str, bytes](
            realtime=rt,
            channel=channel,
            decode=lambda data: data,
            fetch_snapshot=fetch,
            read_publication=lambda p: [p],
            apply_snapshot=lambda _snapshot, _pending: None,
            apply_live_publications=lambda _items: None,
            max_buffered_publications=max_buffered,
            on_open=lambda: self.log.append("open"),
            on_close=lambda: self.log.append("close"),
            on_reconnect=lambda: self.log.append("reconnect"),
            on_terminal=lambda: self.log.append("terminal"),
        )

    async def logged(self, want: list[str]) -> None:
        try:
            async with asyncio.timeout(10):
                while self.log != want:
                    await asyncio.sleep(0.005)
        except TimeoutError:
            raise AssertionError(f"log {self.log}, want {want}") from None


async def test_managed_stream_closes_again_after_a_recovered_resume() -> None:
    # After a recovered resume the stream is open again, so the next drop
    # closes it, also when the resubscribe after it is refused, which ends
    # the stream.
    channel = "private:ledger:transfers:2305843009213693953:proto"
    refusing = False
    refused = 0

    def respond(request: httpx.Request) -> httpx.Response:
        nonlocal refused
        if request.url.path == "/v1/rt/subscribe" and refusing:
            refused += 1
            return httpx.Response(403, json={"code": "permission_denied", "message": "no"})
        return httpx.Response(200, json={"token": "t"})

    credentials = ApiKeyCredentials(
        key_id="ak_test", private_key=Ed25519PrivateKey.generate().private_bytes_raw()
    )
    async with (
        HistoryServer() as server,
        httpx.AsyncClient(transport=httpx.MockTransport(respond)) as http,
    ):
        server.keep_history(channel, "e1")
        rt = AsyncRealtimeClient(
            server.url, api_url="https://api.test", credentials=credentials, http=http
        )
        logged = LoggedStream(rt, channel)
        await logged.stream.start()
        await server.wait_subscribed(channel)
        await server.drop(channel)
        await logged.logged(["open", "close", "open", "reconnect"])
        refusing = True
        await server.drop(channel)
        await logged.logged(["open", "close", "open", "reconnect", "close", "terminal"])
        assert refused == 1
        assert isinstance(logged.stream.terminal_error, PolyesterAuthError)
        await rt.aclose()


async def test_managed_stream_whose_channel_is_refused_on_reconnect_ends() -> None:
    async with HistoryServer() as server:
        server.keep_history(CHANNEL, "e1")
        rt = AsyncRealtimeClient(server.url)
        logged = LoggedStream(rt, CHANNEL)
        await logged.stream.start()
        await server.wait_subscribed(CHANNEL)
        server.refuse = lambda _channel: 103
        await server.drop(CHANNEL)
        await logged.logged(["open", "close", "terminal"])
        assert isinstance(logged.stream.terminal_error, PolyesterRealtimeError)
        assert "103" in str(logged.stream.terminal_error)
        await rt.aclose()


async def test_managed_stream_closed_while_open_runs_on_close() -> None:
    async with HistoryServer() as server:
        rt = AsyncRealtimeClient(server.url)
        logged = LoggedStream(rt, CHANNEL)
        await logged.stream.start()
        await server.wait_subscribed(CHANNEL)
        await logged.stream.aclose()
        assert logged.log == ["open", "close"]
        await rt.aclose()
        assert logged.log == ["open", "close"]


async def test_managed_stream_ended_by_its_client_runs_on_close_before_on_terminal() -> None:
    async with HistoryServer() as server:
        rt = AsyncRealtimeClient(server.url)
        logged = LoggedStream(rt, CHANNEL)
        await logged.stream.start()
        await server.wait_subscribed(CHANNEL)
        await rt.aclose()
        assert logged.log == ["open", "close", "terminal"]


async def test_managed_stream_the_server_ends_runs_on_close_before_on_terminal() -> None:
    async with HistoryServer() as server:
        rt = AsyncRealtimeClient(server.url)
        logged = LoggedStream(rt, CHANNEL)
        await logged.stream.start()
        await server.wait_subscribed(CHANNEL)
        await server.conns[CHANNEL].send(unsubscribe(CHANNEL))
        await logged.logged(["open", "close", "terminal"])
        await rt.aclose()


async def test_managed_stream_that_overflows_runs_on_close_before_on_terminal() -> None:
    async with HistoryServer() as server:
        server.keep_history(CHANNEL, "e1")
        rt = AsyncRealtimeClient(server.url)
        release = asyncio.Event()
        logged = LoggedStream(rt, CHANNEL, max_buffered=2, block_second=release)
        await logged.stream.start()
        await server.wait_subscribed(CHANNEL)
        # A requested refresh buffers what arrives meanwhile, past the limit.
        logged.stream.request_refresh()
        async with asyncio.timeout(10):
            while logged.fetches < 2:
                await asyncio.sleep(0.005)
        for n in range(4):
            await server.publish(CHANNEL, b"p%d" % n)
        await logged.logged(["open", "close", "terminal"])
        release.set()
        await rt.aclose()


async def test_managed_stream_whose_token_is_redirected_on_reconnect_ends() -> None:
    # The SDK never follows a redirect of a signed token request, and asking
    # again gets the same redirect: it ends the stream at once.
    channel = "private:ledger:transfers:2305843009213693953:proto"
    redirecting = False
    redirected = 0

    def respond(request: httpx.Request) -> httpx.Response:
        nonlocal redirected
        if request.url.path == "/v1/rt/subscribe" and redirecting:
            redirected += 1
            return httpx.Response(
                307, headers={"Location": "https://elsewhere.invalid/v1/rt/subscribe"}
            )
        return httpx.Response(200, json={"token": "t"})

    credentials = ApiKeyCredentials(
        key_id="ak_test", private_key=Ed25519PrivateKey.generate().private_bytes_raw()
    )
    async with (
        HistoryServer() as server,
        httpx.AsyncClient(transport=httpx.MockTransport(respond)) as http,
    ):
        server.keep_history(channel, "e1")
        rt = AsyncRealtimeClient(
            server.url, api_url="https://api.test", credentials=credentials, http=http
        )
        logged = LoggedStream(rt, channel)
        await logged.stream.start()
        await server.wait_subscribed(channel)
        redirecting = True
        await server.drop(channel)
        await logged.logged(["open", "close", "terminal"])
        assert isinstance(logged.stream.terminal_error, PolyesterRedirectError)
        assert redirected == 1
        await rt.aclose()


async def test_managed_stream_whose_token_is_refused_during_its_first_fetch_fails_start() -> None:
    channel = "private:ledger:transfers:2305843009213693953:proto"
    refusing = False

    def respond(request: httpx.Request) -> httpx.Response:
        if request.url.path == "/v1/rt/subscribe" and refusing:
            return httpx.Response(403, json={"code": "permission_denied", "message": "no"})
        return httpx.Response(200, json={"token": "t"})

    credentials = ApiKeyCredentials(
        key_id="ak_test", private_key=Ed25519PrivateKey.generate().private_bytes_raw()
    )
    fetching = asyncio.Event()
    never = asyncio.Event()

    async def fetch() -> str:
        fetching.set()
        await never.wait()
        return "snapshot"

    async with (
        HistoryServer() as server,
        httpx.AsyncClient(transport=httpx.MockTransport(respond)) as http,
    ):
        server.keep_history(channel, "e1")
        rt = AsyncRealtimeClient(
            server.url, api_url="https://api.test", credentials=credentials, http=http
        )
        stream = AsyncSnapshotThenStreamSubscription[str, bytes](
            realtime=rt,
            channel=channel,
            decode=lambda data: data,
            fetch_snapshot=fetch,
            read_publication=lambda p: [p],
            apply_snapshot=lambda _snapshot, _pending: None,
            apply_live_publications=lambda _items: None,
        )
        starting = asyncio.create_task(stream.start())
        try:
            await server.wait_subscribed(channel)
            async with asyncio.timeout(10):
                await fetching.wait()
            refusing = True
            await server.drop(channel)
            async with asyncio.timeout(10):
                with pytest.raises(PolyesterAuthError) as raised:
                    await starting
            assert stream.terminal_error is raised.value
        finally:
            starting.cancel()
            never.set()
            await rt.aclose()


class HangingFetches:
    """A snapshot fetch that answers the first call and hangs on every later
    one until cancelled, noting each cancellation."""

    def __init__(self) -> None:
        self.calls = 0
        self.cancelled = 0
        self._never = asyncio.Event()

    async def __call__(self) -> str:
        self.calls += 1
        if self.calls == 1:
            return "snapshot"
        try:
            await self._never.wait()
        except asyncio.CancelledError:
            self.cancelled += 1
            raise
        return "snapshot"

    async def called(self, times: int) -> None:
        async with asyncio.timeout(10):
            while self.calls < times:
                await asyncio.sleep(0.005)


def _token_api(state: dict[str, int]) -> httpx.MockTransport:
    """A token API whose subscription token answer is ``state["status"]``:
    200 with a token, 403 refused or 307 redirected."""

    def respond(request: httpx.Request) -> httpx.Response:
        if request.url.path == "/v1/rt/subscribe":
            if state["status"] == 403:
                return httpx.Response(403, json={"code": "permission_denied", "message": "no"})
            if state["status"] == 307:
                return httpx.Response(
                    307, headers={"Location": "https://elsewhere.invalid/v1/rt/subscribe"}
                )
        return httpx.Response(200, json={"token": "t"})

    return httpx.MockTransport(respond)


PRIVATE_CHANNEL = "private:ledger:transfers:2305843009213693953:proto"


def _private_client(server: HistoryServer, http: httpx.AsyncClient) -> AsyncRealtimeClient:
    credentials = ApiKeyCredentials(
        key_id="ak_test", private_key=Ed25519PrivateKey.generate().private_bytes_raw()
    )
    return AsyncRealtimeClient(
        server.url, api_url="https://api.test", credentials=credentials, http=http
    )


async def test_managed_stream_whose_token_is_redirected_during_its_first_fetch_fails_start() -> (
    None
):
    state = {"status": 200}
    async with (
        HistoryServer() as server,
        httpx.AsyncClient(transport=_token_api(state)) as http,
    ):
        server.keep_history(PRIVATE_CHANNEL, "e1")
        rt = _private_client(server, http)
        fetching = asyncio.Event()
        never = asyncio.Event()

        async def fetch() -> str:
            fetching.set()
            await never.wait()
            return "snapshot"

        stream = AsyncSnapshotThenStreamSubscription[str, bytes](
            realtime=rt,
            channel=PRIVATE_CHANNEL,
            decode=lambda data: data,
            fetch_snapshot=fetch,
            read_publication=lambda p: [p],
            apply_snapshot=lambda _snapshot, _pending: None,
            apply_live_publications=lambda _items: None,
        )
        starting = asyncio.create_task(stream.start())
        try:
            await server.wait_subscribed(PRIVATE_CHANNEL)
            async with asyncio.timeout(10):
                await fetching.wait()
            state["status"] = 307
            await server.drop(PRIVATE_CHANNEL)
            async with asyncio.timeout(10):
                with pytest.raises(PolyesterRedirectError) as raised:
                    await starting
            assert stream.terminal_error is raised.value
        finally:
            starting.cancel()
            never.set()
            await rt.aclose()


async def test_managed_stream_refused_during_a_gap_refresh_ends() -> None:
    # The gap's refresh fetch never returns: the refusal ends the stream
    # without waiting for it, and nothing is applied after it.
    async with HistoryServer() as server:
        server.keep_history(CHANNEL, "e1", Recovery(expired=True))
        rt = AsyncRealtimeClient(server.url)
        fetch = HangingFetches()
        log: list[str] = []
        stream = AsyncSnapshotThenStreamSubscription[str, bytes](
            realtime=rt,
            channel=CHANNEL,
            decode=lambda data: data,
            fetch_snapshot=fetch,
            read_publication=lambda p: [p],
            apply_snapshot=lambda _snapshot, _pending: None,
            apply_live_publications=lambda _items: None,
            on_snapshot_refresh=lambda: log.append("refresh"),
            on_terminal=lambda: log.append("terminal"),
        )
        await stream.start()
        await server.wait_subscribed(CHANNEL)
        await server.drop(CHANNEL)
        await fetch.called(2)

        server.refuse = lambda _channel: 103
        await server.drop(CHANNEL)

        async with asyncio.timeout(10):
            while not stream.is_disposed():
                await asyncio.sleep(0.005)
        assert "103" in str(stream.terminal_error)
        # The fetch sees its cancel on its task's next step.
        async with asyncio.timeout(10):
            while fetch.cancelled == 0:
                await asyncio.sleep(0.005)
        assert fetch.cancelled == 1
        assert log == ["refresh", "terminal"]
        await rt.aclose()


@pytest.mark.parametrize("status", [403, 307])
async def test_managed_stream_whose_first_subscribe_token_is_refused_ends_as_terminal(
    status: int,
) -> None:
    # As a channel Centrifugo refuses on the first subscribe does.
    state = {"status": status}
    async with (
        HistoryServer() as server,
        httpx.AsyncClient(transport=_token_api(state)) as http,
    ):
        rt = _private_client(server, http)
        logged = LoggedStream(rt, PRIVATE_CHANNEL)
        with pytest.raises((PolyesterAuthError, PolyesterRedirectError)) as raised:
            await logged.stream.start()
        assert logged.log == ["terminal"]
        assert logged.stream.terminal_error is raised.value
        await rt.aclose()


async def test_managed_stream_that_fails_cancels_a_requested_refresh_fetch() -> None:
    async with HistoryServer() as server:
        server.keep_history(CHANNEL, "e1")
        rt = AsyncRealtimeClient(server.url)
        fetch = HangingFetches()
        stream = AsyncSnapshotThenStreamSubscription[str, bytes](
            realtime=rt,
            channel=CHANNEL,
            decode=lambda data: data,
            fetch_snapshot=fetch,
            read_publication=lambda p: [p],
            apply_snapshot=lambda _snapshot, _pending: None,
            apply_live_publications=lambda _items: None,
        )
        await stream.start()
        await server.wait_subscribed(CHANNEL)
        stream.request_refresh()
        await fetch.called(2)

        # The server ends the channel, which fails the stream closed.
        await server.conns[CHANNEL].send(unsubscribe(CHANNEL))

        async with asyncio.timeout(10):
            while fetch.cancelled == 0:
                await asyncio.sleep(0.005)
        assert stream.is_disposed()
        await rt.aclose()
