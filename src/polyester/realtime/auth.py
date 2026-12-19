from __future__ import annotations

import asyncio
import json
from dataclasses import dataclass, field
from urllib.parse import quote

import pyqwest

from polyester._answer import attach_answer
from polyester._problem import decode_http_problem, loads_bounded
from polyester._redact import (
    redact_exception_chain,
    url_for_error,
    url_without_userinfo,
    userinfo_authorization,
)
from polyester._redirects import redirect_refusal
from polyester._update_warning import note_response
from polyester.auth import ApiKeyCredentials, _sign_request_async
from polyester.codecs.timestamp_window import timestamp_window_from_json
from polyester.errors import (
    TIMESTAMP_SKEW,
    PolyesterAuthError,
    PolyesterError,
    PolyesterRealtimeError,
    PolyesterRedirectError,
    PolyesterTimestampSkewError,
    PolyesterTransportError,
)
from polyester.user_agent import (
    SDK_REQUEST_HEADERS,
    cloudflare_1010_message,
    is_cloudflare_browser_ban,
)

MAX_TOKEN_RESPONSE_BYTES = 64 * 1024
_MAX_ERROR_BODY_CHARS = 512
DEFAULT_TIMEOUT_SECONDS = 10.0
# What pyqwest raises for a request that got no full answer, a timeout apart:
# a connection refused or reset, or a body or Location cut short or broken.
_TRANSPORT_ERRORS = (
    ConnectionError,
    pyqwest.ReadError,
    pyqwest.WriteError,
    pyqwest.RemoteProtocolError,
)


@dataclass(frozen=True, slots=True)
class TokenHTTP:
    """The client a signed realtime GET goes through, and the seconds it may take.

    The client's transport must never follow a redirect: it would carry the
    signed headers to the redirect target.
    """

    client: pyqwest.Client
    timeout: float
    # Whether an answer naming a newer SDK may issue the process's one
    # PolyesterOutdatedSDKWarning.
    update_warning: bool = field(default=True, kw_only=True)


def token_timeout(timeout: float | None) -> float:
    """``timeout`` as a signed realtime GET's budget in seconds:
    :data:`DEFAULT_TIMEOUT_SECONDS` for ``None``."""
    return DEFAULT_TIMEOUT_SECONDS if timeout is None else float(timeout)


def connection_token_url(api_url: str) -> str:
    return f"{api_url.rstrip('/')}/v1/rt/token"


def subscription_token_url(api_url: str, channel: str) -> str:
    base = f"{api_url.rstrip('/')}/v1/rt/subscribe"
    return f"{base}?channel={quote(channel, safe='')}"


def _content_length_exceeds_limit(
    response: pyqwest.Response | pyqwest.FullResponse, max_bytes: int
) -> bool:
    raw = response.headers.get("content-length")
    if raw is None:
        return False
    try:
        return int(raw) > max_bytes
    except ValueError:
        return False


def _truncate_body(raw: bytes) -> str:
    text = raw.decode("utf-8", errors="replace").strip()
    if len(text) > _MAX_ERROR_BODY_CHARS:
        return text[:_MAX_ERROR_BODY_CHARS] + "…"
    return text


async def _read_limited(response: pyqwest.Response, max_bytes: int, *, label: str) -> bytes:
    if _content_length_exceeds_limit(response, max_bytes):
        raise PolyesterRealtimeError(f"{label}: response exceeds {max_bytes} bytes")
    chunks: list[bytes] = []
    total = 0
    async for chunk in response.content:
        total += len(chunk)
        if total > max_bytes:
            raise PolyesterRealtimeError(f"{label}: response exceeds {max_bytes} bytes")
        chunks.append(bytes(chunk))
    return b"".join(chunks)


def _auth_http_error(
    *,
    status_code: int,
    label: str,
    endpoint: str,
    body: bytes,
) -> PolyesterAuthError | PolyesterTimestampSkewError:
    truncated = _truncate_body(body)
    code: str | None = None
    server_message: str | None = None
    problem = None
    payload: object = None
    try:
        payload = loads_bounded(body)
        problem = decode_http_problem(payload, status_code)
        if isinstance(payload, dict):
            raw_code = payload.get("code")
            raw_message = payload.get("message")
            if isinstance(raw_code, str) and raw_code.strip():
                code = raw_code.strip()
            if isinstance(raw_message, str) and raw_message.strip():
                server_message = raw_message.strip()
    except ValueError:
        # Not JSON, not UTF-8 or unreadable: the refusal reads by its status.
        pass
    if code == TIMESTAMP_SKEW:
        skew_error = PolyesterTimestampSkewError(
            f"{label}: {TIMESTAMP_SKEW}",
            status_code=status_code,
            timestamp_window=timestamp_window_from_json(
                payload.get("timestampWindow") if isinstance(payload, dict) else None
            ),
        )
        skew_error.problem = problem
        return skew_error
    code = code or ("permission_denied" if status_code == 403 else "unauthenticated")
    kind = "permission denied" if status_code == 403 else "authentication failed"
    detail = problem.detail if problem is not None else server_message or truncated
    message = f"{label}: {kind} (HTTP {status_code}, code {code})"
    if detail:
        message = f"{message}: {detail}"
    message = f"{message} [{endpoint}]"
    error = PolyesterAuthError(
        message,
        status_code=status_code,
        label=label,
        body=truncated or None,
        code=code,
        context=label,
        endpoint=endpoint,
    )
    error.problem = problem
    return error


async def signed_get(
    http: TokenHTTP,
    credentials: ApiKeyCredentials,
    *,
    url: str,
    label: str,
    max_bytes: int,
) -> bytes:
    """One API-key-signed GET; 401 and 403 raise ``PolyesterAuthError``."""
    # Drop userinfo before anything can quote the URL: signing refuses a
    # malformed URL by naming it, and pyqwest names the URL it requests in
    # its errors. Only the path and query are signed, so the signature is the
    # same.
    target = url_without_userinfo(url)
    # One absolute wall-clock deadline covers the wait for a signing timestamp,
    # request headers and the bounded body. It starts before signing: the
    # API key's timestamps are shared, and a burst can make signing wait for
    # the clock. Per-phase timeouts alone are insufficient: slow-drip chunks
    # can each arrive within a read timeout while the total exceeds the SDK
    # budget.
    loop = asyncio.get_running_loop()
    deadline = loop.time() + http.timeout

    def time_left() -> float:
        return deadline - loop.time()

    try:
        # The allocator waits at most the time left, in this task, and checks
        # it under its lock before taking a timestamp: a request out of time,
        # or cancelled, takes none and leaves the allocator as it was.
        signed = await _sign_request_async(
            credentials, method="GET", url=target, body=b"", time_left=time_left
        )
    except TimeoutError as exc:
        raise PolyesterRealtimeError(f"{label}: timed out") from exc
    if time_left() <= 0:
        # Out of time once signed: never sent.
        raise PolyesterRealtimeError(f"{label}: timed out")
    headers = {**SDK_REQUEST_HEADERS, **signed}
    authorization = userinfo_authorization(url) if target != url else None
    if authorization is not None:
        headers["Authorization"] = authorization
    # The answer, once its headers arrive: whatever then cuts its body off,
    # the deadline included, the error made from a failed answer carries its
    # status and delay.
    answer: pyqwest.Response | None = None
    try:
        async with asyncio.timeout_at(deadline):
            # The client's transport never follows a redirect (TokenHTTP): it
            # would carry the signed headers to the redirect target.
            async with http.client.stream("GET", target, headers=headers) as response:
                answer = response
                note_response(response.headers, enabled=http.update_warning)
                try:
                    return await _read_signed_answer(
                        response, url=url, target=target, label=label, max_bytes=max_bytes
                    )
                except PolyesterError as error:
                    # Every error from a failed answer carries its status and delay.
                    if response.status >= 300:
                        attach_answer(error, response.status, response.headers)
                    raise
    except TimeoutError as exc:
        failed = _failed_answer(answer)
        if failed is not None:
            raise _unread_answer_error(failed, url=url, target=target, label=label) from exc
        redact_exception_chain(exc, (url,))
        raise PolyesterRealtimeError(f"{label}: timed out") from exc
    except _TRANSPORT_ERRORS as exc:
        # The body was cut short or broken: a failed answer reads by its
        # status alone. pyqwest names the URL in its errors, which print as
        # every SDK error's URL does.
        redact_exception_chain(exc, (url,))
        failed = _failed_answer(answer)
        if failed is not None:
            raise _unread_answer_error(failed, url=url, target=target, label=label) from exc
        raise


def _failed_answer(answer: pyqwest.Response | None) -> pyqwest.Response | None:
    """The failed answer the signed GET received, if it received one."""
    if answer is not None and answer.status >= 300:
        return answer
    return None


def _unread_answer_error(
    response: pyqwest.Response, *, url: str, target: str, label: str
) -> PolyesterError:
    """The error of a failed answer whose body could not be read: a refused
    redirect, or else its status alone, carrying the answer's metadata."""
    status = response.status
    error: PolyesterError | None = _signed_redirect_refusal(response, target)
    if error is None:
        error = _answer_error(status, b"", url=url, label=label)
    attach_answer(error, status, response.headers)
    return error


def _signed_redirect_refusal(
    response: pyqwest.Response, target: str
) -> PolyesterRedirectError | None:
    """The refusal of a redirect answering a signed GET to ``target``; ``None``
    when the answer is no redirect.

    A signed request never follows a redirect. One with a ``Location`` to
    follow names its origin. Any other 3xx, one with no ``Location`` or a 300,
    304 or 305, names none: its ``Location`` is never read. No HTTP client
    follows a 300 (Go's net/http never does), so the Go SDK names no origin
    for it either. Asking again gets the same redirect either way.
    """
    status = response.status
    if not 300 <= status < 400:
        return None
    location = None if status in _UNFOLLOWED_REDIRECT_STATUSES else response.headers.get("location")
    return redirect_refusal(status, location, target) or (
        PolyesterRedirectError(status_code=status, origin="", same_origin=False)
    )


# Redirect statuses no client follows, whatever their Location says: a signed
# GET answered with one names no origin.
_UNFOLLOWED_REDIRECT_STATUSES = frozenset({300, 304, 305})


async def _read_signed_answer(
    response: pyqwest.Response, *, url: str, target: str, label: str, max_bytes: int
) -> bytes:
    """A signed GET's answer: its body when it succeeded, else the error it maps to."""
    refusal = _signed_redirect_refusal(response, target)
    if refusal is not None:
        # Before the body is read: nothing in a redirect's body counts.
        raise refusal
    try:
        raw = await _read_limited(response, max_bytes, label=label)
    except asyncio.CancelledError:
        # Ensure the streamed peer is aborted promptly on cancel (E6).
        await response.aclose()
        raise
    if response.status >= 300:
        raise _answer_error(response.status, raw, url=url, label=label)
    return raw


def _answer_error(status: int, raw: bytes, *, url: str, label: str) -> PolyesterError:
    """The error a failed answer with this body maps to."""
    if status == 403 and is_cloudflare_browser_ban(raw.decode("utf-8", errors="replace")):
        return PolyesterTransportError(cloudflare_1010_message())
    if status in (401, 403):
        return _auth_http_error(
            status_code=status,
            label=label,
            endpoint=url_for_error(url),
            body=raw,
        )
    truncated = _truncate_body(raw)
    detail = f": {truncated}" if truncated else ""
    return PolyesterRealtimeError(f"{label}: HTTP {status}{detail}")


async def fetch_rt_token(
    http: TokenHTTP,
    credentials: ApiKeyCredentials,
    *,
    url: str,
    label: str,
) -> str:
    raw = await signed_get(
        http, credentials, url=url, label=label, max_bytes=MAX_TOKEN_RESPONSE_BYTES
    )
    try:
        payload = json.loads(raw)
    except ValueError as exc:
        # Not JSON, not UTF-8, or an integer too long to convert.
        raise PolyesterRealtimeError(f"{label}: response is not valid JSON") from exc
    token = payload.get("token") if isinstance(payload, dict) else None
    if not token:
        raise PolyesterRealtimeError(f"{label}: response missing token")
    return str(token)


async def fetch_connection_token(
    http: TokenHTTP,
    credentials: ApiKeyCredentials,
    *,
    api_url: str,
) -> str:
    return await fetch_rt_token(
        http,
        credentials,
        url=connection_token_url(api_url),
        label="realtime connection token",
    )


async def fetch_subscription_token(
    http: TokenHTTP,
    credentials: ApiKeyCredentials,
    *,
    api_url: str,
    channel: str,
) -> str:
    return await fetch_rt_token(
        http,
        credentials,
        url=subscription_token_url(api_url, channel),
        label=f"realtime subscription token for {channel}",
    )
