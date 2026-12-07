"""How long the private order stream waits before it reconnects.

A server at capacity refuses the upgrade with HTTP 503 and ``Retry-After``, or
sheds an established connection with close code 1013 (try again later). The
next reconnect waits at least what it asked for: the ``Retry-After`` delay, or
one second after a 1013. Every other reconnect keeps the jittered backoff
(0.5 s doubling to 10 s). The jitter source is pinned and the reconnect sleep
recorded, so each delay is exact.
"""

from __future__ import annotations

import asyncio
import email.utils
from collections.abc import AsyncIterator
from types import SimpleNamespace

import pytest
import pytest_asyncio
from websockets.asyncio.server import ServerConnection
from websockets.http11 import Request, Response

from polyester import PolyesterRealtimeError, _answer
from polyester.models import (
    PrivateOrdersConnected,
    PrivateOrdersDisconnected,
    PrivateOrdersError,
    PrivateOrdersSnapshot,
)
from polyester.realtime import private_orders
from polyester.realtime.private_orders import PrivateOrderStream, private_ws_url
from tests.unit.test_private_orders_stream import (
    FakePrivateWsServer,
    Tokens,
    next_event,
    open_stream,
    order,
)

_real_sleep = asyncio.sleep
# The wall clock a ``Retry-After`` HTTP-date is read against.
NOW = 1_796_000_000.0
# The jittered backoff at its lowest: the first reconnect waits 0.5 s, the
# second 1 s.
MIN_JITTER_FIRST = 0.5
MIN_JITTER_SECOND = 1.0


class RefusingServer(FakePrivateWsServer):
    """Refuses the next upgrades queued with ``refuse``, with a status and headers."""

    def __init__(self) -> None:
        super().__init__()
        self.refusals: list[tuple[int, dict[str, str]]] = []

    def refuse(self, status: int, headers: dict[str, str]) -> None:
        self.refusals.append((status, headers))

    def _process_request(self, connection: ServerConnection, request: Request) -> Response | None:
        if not request.path.startswith("/v1/rt/") and self.refusals:
            self.ws_paths.append(request.path)
            status, headers = self.refusals.pop(0)
            response = connection.respond(status, "at capacity\n")
            for name, value in headers.items():
                response.headers[name] = value
            return response
        return super()._process_request(connection, request)


@pytest.fixture
def delays(monkeypatch: pytest.MonkeyPatch) -> list[float]:
    """Every reconnect delay, in order; the wait itself is skipped. The jitter
    is pinned to its lowest and the backoff is the real one (0.5 s doubling to
    10 s), so a delay under one second is possible."""
    monkeypatch.setattr(private_orders, "RECONNECT_BASE_DELAY", 0.5)
    monkeypatch.setattr(private_orders, "RECONNECT_MAX_DELAY", 10.0)
    monkeypatch.setattr(private_orders, "secrets", SimpleNamespace(randbelow=lambda _n: 0))
    recorded: list[float] = []

    async def record(delay: float) -> None:
        recorded.append(delay)
        await _real_sleep(0)

    monkeypatch.setattr(private_orders, "_sleep", record)
    return recorded


@pytest_asyncio.fixture(loop_scope="function")
async def server() -> AsyncIterator[RefusingServer]:
    fake = RefusingServer()
    await fake.start()
    yield fake
    await fake.aclose()


@pytest_asyncio.fixture(loop_scope="function")
async def stream(server: RefusingServer) -> AsyncIterator[PrivateOrderStream]:
    tokens = Tokens()
    s = PrivateOrderStream(
        url=private_ws_url(server.api_url),
        fetch_connect_token=tokens.connect,
        fetch_subscribe_token=tokens.subscribe,
    )
    yield s
    await s.aclose()


async def refused_then_resumed(
    server: RefusingServer, stream: PrivateOrderStream, headers: dict[str, str]
) -> PrivateOrdersError:
    """Drop an established connection, refuse the first reconnect with 503 and
    ``headers``, accept the next; the stream resumes from its cursor. The
    refusal's error event is returned."""
    sub, first = await open_stream(server, stream)
    await first.snapshot("s1", "c1", [order(1)])
    assert isinstance(await next_event(sub), PrivateOrdersSnapshot)
    server.refuse(503, headers)
    await first.close(1001)
    assert isinstance(await next_event(sub), PrivateOrdersDisconnected)
    refused = await next_event(sub)
    assert isinstance(refused, PrivateOrdersError)
    assert refused.kind == "connection"

    second = await server.next_connection()
    await second.expect("auth")
    assert (await second.confirm("s2")).cursor == "c1"
    assert isinstance(await next_event(sub), PrivateOrdersConnected)
    assert len(server.ws_paths) == 3
    return refused


async def test_a_refused_upgrade_waits_for_its_retry_after(
    server: RefusingServer, stream: PrivateOrderStream, delays: list[float]
) -> None:
    refused = await refused_then_resumed(server, stream, {"Retry-After": "2"})
    assert isinstance(refused.error, PolyesterRealtimeError)
    assert refused.error.status_code == 503
    assert refused.error.retry_after == 2.0
    # The backoff alone would have retried after 1 s.
    assert delays == [MIN_JITTER_FIRST, 2.0]


async def test_a_refused_upgrade_waits_for_its_retry_after_http_date(
    server: RefusingServer,
    stream: PrivateOrderStream,
    delays: list[float],
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr(_answer, "_now", lambda: NOW)
    date = email.utils.formatdate(NOW + 5, usegmt=True)
    refused = await refused_then_resumed(server, stream, {"Retry-After": date})
    assert refused.error.retry_after == 5.0  # type: ignore[attr-defined]
    assert delays == [MIN_JITTER_FIRST, 5.0]


@pytest.mark.parametrize("headers", [{"Retry-After": "0"}, {}])
async def test_a_refused_upgrade_asking_less_than_the_backoff_keeps_the_backoff(
    server: RefusingServer,
    stream: PrivateOrderStream,
    delays: list[float],
    headers: dict[str, str],
) -> None:
    await refused_then_resumed(server, stream, headers)
    assert delays == [MIN_JITTER_FIRST, MIN_JITTER_SECOND]


async def test_a_try_again_later_close_waits_at_least_one_second(
    server: RefusingServer, stream: PrivateOrderStream, delays: list[float]
) -> None:
    sub, first = await open_stream(server, stream)
    await first.snapshot("s1", "c1", [order(1)])
    assert isinstance(await next_event(sub), PrivateOrdersSnapshot)
    await first.close(1013, "try again later")
    assert isinstance(await next_event(sub), PrivateOrdersDisconnected)

    second = await server.next_connection()
    await second.expect("auth")
    assert (await second.confirm("s2")).cursor == "c1"
    assert isinstance(await next_event(sub), PrivateOrdersConnected)
    # The backoff at its lowest jitter is 0.5 s; a 1013 asks for at least 1 s.
    assert delays == [1.0]


@pytest.mark.parametrize("code", [1000, 1001, 1011, 1012])
async def test_other_closes_keep_the_backoff(
    server: RefusingServer, stream: PrivateOrderStream, delays: list[float], code: int
) -> None:
    sub, first = await open_stream(server, stream)
    await first.close(code)
    assert isinstance(await next_event(sub), PrivateOrdersDisconnected)

    second = await server.next_connection()
    await second.expect("auth")
    await second.confirm("s2")
    assert isinstance(await next_event(sub), PrivateOrdersConnected)
    assert delays == [MIN_JITTER_FIRST]
