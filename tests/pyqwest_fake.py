"""A pyqwest transport that answers each request with a test's handler.

``fake_client(handler)`` returns a ``pyqwest.Client`` whose requests never
leave the process: each one is passed to ``handler`` as a :class:`FakeRequest`,
and the ``pyqwest.Response`` it returns (or awaits) is the answer. A handler
may raise a pyqwest error (``ConnectionError``, ``TimeoutError``,
``pyqwest.ReadError``) for a request that gets no answer, and may answer with
an async iterator of chunks to stream a body slowly or cut it short.
"""

from __future__ import annotations

import inspect
import json as jsonlib
from collections.abc import AsyncIterator, Awaitable, Callable, Iterable, Mapping
from dataclasses import dataclass, field
from typing import Any
from urllib.parse import parse_qsl, urlsplit

import pyqwest

from polyester.realtime import AsyncRealtimeClient
from polyester.realtime.auth import TokenHTTP
from polyester.transport import _new_http_transport

# The seconds a fake signed GET may take: httpx's default timeout, which the
# realtime tests were written against.
DEFAULT_TIMEOUT = 5.0


@dataclass(frozen=True)
class FakeRequest:
    """A request a :class:`FakeTransport` received."""

    method: str
    url: str
    headers: pyqwest.Headers
    content: bytes

    @property
    def host(self) -> str:
        return urlsplit(self.url).hostname or ""

    @property
    def path(self) -> str:
        return urlsplit(self.url).path

    @property
    def params(self) -> dict[str, str]:
        """The query's parameters, decoded."""
        return dict(parse_qsl(urlsplit(self.url).query))

    @property
    def target(self) -> str:
        """The path and query, as the request line carries them."""
        parts = urlsplit(self.url)
        return parts.path + (f"?{parts.query}" if parts.query else "")


Handler = Callable[[FakeRequest], "pyqwest.Response | Awaitable[pyqwest.Response]"]


def response(
    status: int,
    *,
    json: Any = None,
    content: bytes | AsyncIterator[bytes] = b"",
    headers: Mapping[str, str] | Iterable[tuple[str, str]] | None = None,
) -> pyqwest.Response:
    """An answer: ``json`` as a JSON body, else ``content``. A body given in
    full carries its Content-Length, as a server's would."""
    answer_headers = pyqwest.Headers(headers or {})
    if json is not None:
        content = jsonlib.dumps(json).encode()
        if "content-type" not in answer_headers:
            answer_headers["content-type"] = "application/json"
    if isinstance(content, bytes) and "content-length" not in answer_headers:
        answer_headers["content-length"] = str(len(content))
    return pyqwest.Response(status=status, headers=answer_headers, content=content)


@dataclass
class FakeTransport:
    """A ``pyqwest.Transport`` that answers with ``handler`` and keeps every request."""

    handler: Handler
    requests: list[FakeRequest] = field(default_factory=list)

    async def execute(self, request: pyqwest.Request) -> pyqwest.Response:
        body = request.content
        if body is None:
            content = b""
        elif isinstance(body, bytes):
            content = body
        else:
            content = b"".join([bytes(chunk) async for chunk in body])
        seen = FakeRequest(
            method=request.method,
            url=request.url,
            headers=pyqwest.Headers(request.headers.items()),
            content=content,
        )
        self.requests.append(seen)
        answer = self.handler(seen)
        if inspect.isawaitable(answer):
            answer = await answer
        return answer


def fake_client(handler: Handler) -> pyqwest.Client:
    """A ``pyqwest.Client`` whose every request ``handler`` answers."""
    return pyqwest.Client(FakeTransport(handler))


@dataclass(frozen=True, slots=True)
class FakeHTTP(TokenHTTP):
    """A :class:`TokenHTTP` over a fake transport; ``async with`` gives it back."""

    async def __aenter__(self) -> FakeHTTP:
        return self

    async def __aexit__(self, *exc_info: object) -> None:
        return None


def fake_http(answer: Handler | FakeTransport, *, timeout: float = DEFAULT_TIMEOUT) -> FakeHTTP:
    """The client of signed realtime GETs that ``answer`` (a handler, or a
    :class:`FakeTransport`) answers, each within ``timeout`` seconds."""
    transport = answer if isinstance(answer, FakeTransport) else FakeTransport(answer)
    return FakeHTTP(pyqwest.Client(transport), timeout)


def realtime_client(ws_url: str, *, http: TokenHTTP, **kwargs: Any) -> AsyncRealtimeClient:
    """An ``AsyncRealtimeClient`` whose signed token requests go through ``http``."""
    client = AsyncRealtimeClient(ws_url, timeout=http.timeout, **kwargs)
    client._http = http
    return client


@dataclass(frozen=True, slots=True)
class OwnTokenHTTP(TokenHTTP):
    """The SDK's own client of signed realtime GETs, over the network; it
    closes its transport on :meth:`aclose`, or leaving ``async with``."""

    transport: pyqwest.HTTPTransport

    async def aclose(self) -> None:
        await self.transport.aclose()

    async def __aenter__(self) -> OwnTokenHTTP:
        return self

    async def __aexit__(self, *exc_info: object) -> None:
        await self.aclose()


def sdk_token_http(timeout: float) -> OwnTokenHTTP:
    """The client an ``AsyncRealtimeClient`` builds for its signed token
    requests (it never follows a redirect), each within ``timeout`` seconds."""
    transport = _new_http_transport(follow_redirects=False)
    return OwnTokenHTTP(pyqwest.Client(transport), timeout, transport)
