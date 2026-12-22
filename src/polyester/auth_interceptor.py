from __future__ import annotations

from collections.abc import Awaitable, Callable
from functools import partial
from typing import TypeVar

from connectrpc.code import Code
from connectrpc.codec import Codec
from connectrpc.errors import ConnectError
from connectrpc.interceptor import UnaryInterceptor
from connectrpc.request import RequestContext

from polyester._session_only import refuse_session_only
from polyester.auth import ApiKeyCredentials, _sign_request_async
from polyester.errors import PolyesterValidationError
from polyester.user_agent import SDK_HEADER, SDK_HEADER_VALUE, USER_AGENT, USER_AGENT_HEADER

# The request deadline the Connect protocol sends the server, in milliseconds.
_CONNECT_TIMEOUT_HEADER = "connect-timeout-ms"

# connectrpc's UnaryInterceptor is generic in its request and response.
REQ = TypeVar("REQ")
RES = TypeVar("RES")


def _seconds_left(ctx: RequestContext) -> float:
    """The seconds left before the request's deadline, by its own clock."""
    remaining_ms = ctx.timeout_ms()
    return 0.0 if remaining_ms is None else remaining_ms / 1000


def _deadline_exceeded() -> ConnectError:
    """The error connectrpc raises when a request's deadline passes in flight."""
    return ConnectError(Code.DEADLINE_EXCEEDED, "Request timed out")


class UserAgentUnaryInterceptor(UnaryInterceptor):
    """Attach the Polyester SDK User-Agent and ``Polyester-SDK`` on every
    Connect unary call."""

    async def intercept_unary(
        self,
        call_next: Callable[[REQ, RequestContext], Awaitable[RES]],
        request: REQ,
        ctx: RequestContext,
    ) -> RES:
        headers = ctx.request_headers()
        headers[USER_AGENT_HEADER] = USER_AGENT
        headers[SDK_HEADER] = SDK_HEADER_VALUE
        return await call_next(request, ctx)


SIGNED_GET_MESSAGE = "signed calls are sent as POST: remove use_get=True from authenticated calls"


class ApiKeyAuthUnaryInterceptor(UnaryInterceptor):
    """Attach Polyester API-key headers to generated Connect unary calls.

    A session-only method (``polyester._session_only``) raises
    ``PolyesterSessionRequiredError`` before anything is signed or sent: the
    API refuses an API key on each.

    A call is signed as the POST the SDK sends. A generated client's
    ``use_get=True`` on an authenticated client raises
    ``PolyesterValidationError`` with ``ERROR_CODE_INVALID_REQUEST`` before
    anything is signed or sent: a GET carries the message in its query, which
    the signature does not cover.

    ``codec_for`` names the codec a request is sent with, so the signature
    covers the body sent: a dry run's is JSON whatever the wire format is.

    The request's deadline starts before signing, so a wait for signing
    capacity (see ``_SigningTimestampAllocator``) spends its time: the wait
    ends at the deadline as the transport's own timeout does, before anything
    is sent, and the server is given only the time that is left.
    """

    def __init__(
        self,
        credentials: ApiKeyCredentials,
        *,
        base_url: str,
        codec_for: Callable[[object], Codec],
        recv_window_ms: int | None = None,
    ) -> None:
        self._credentials = credentials
        self._base_url = base_url.rstrip("/")
        self._codec_for = codec_for
        self._recv_window_ms = recv_window_ms

    async def intercept_unary(
        self,
        call_next: Callable[[REQ, RequestContext], Awaitable[RES]],
        request: REQ,
        ctx: RequestContext,
    ) -> RES:
        info = ctx.method()
        # A session-only method can't be sent with an API key: the API
        # refuses every one. Refused before signing or sending.
        refuse_session_only(f"/{info.service_name}/{info.name}")
        if ctx.http_method() == "GET":
            # Signed as POST, over the procedure URL and the message body: a
            # GET carries the message in its query and no body, which that
            # signature can't verify. Refused before signing or sending.
            raise PolyesterValidationError(SIGNED_GET_MESSAGE, code="ERROR_CODE_INVALID_REQUEST")
        url = f"{self._base_url}/{info.service_name}/{info.name}"
        body = self._codec_for(request).encode(request)
        try:
            headers = await _sign_request_async(
                self._credentials,
                method=ctx.http_method(),
                url=url,
                body=body,
                recv_window_ms=self._recv_window_ms,
                time_left=None if ctx.timeout_ms() is None else partial(_seconds_left, ctx),
            )
        except TimeoutError as exc:
            raise _deadline_exceeded() from exc
        request_headers = ctx.request_headers()
        request_headers.update(headers)
        remaining_ms = ctx.timeout_ms()
        if remaining_ms is not None:
            if remaining_ms <= 0:
                raise _deadline_exceeded()
            if _CONNECT_TIMEOUT_HEADER in request_headers:
                request_headers[_CONNECT_TIMEOUT_HEADER] = str(max(1, int(remaining_ms)))
        return await call_next(request, ctx)
