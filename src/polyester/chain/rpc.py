"""Minimal JSON-RPC helpers for chain RPC / bundler / paymaster."""

from __future__ import annotations

import asyncio
import itertools
import json
import time
from typing import Any

import pyqwest

from polyester._answer import retry_after_from_headers
from polyester._redact import (
    redact_exception_chain,
    url_for_error,
    url_without_userinfo,
    userinfo_authorization,
)
from polyester._tls import tls_transport_settings
from polyester.user_agent import SDK_REQUEST_HEADERS

# Reject oversized JSON-RPC bodies before decode (DoS / memory).
MAX_JSONRPC_RESPONSE_BYTES = 1 * 1024 * 1024
_HTTP_HEADERS = {**SDK_REQUEST_HEADERS, "Content-Type": "application/json"}
# What pyqwest raises for a request that got no full answer, a timeout apart:
# a connection refused or reset, or a body cut short or broken.
_TRANSPORT_ERRORS = (
    ConnectionError,
    pyqwest.ReadError,
    pyqwest.WriteError,
    pyqwest.RemoteProtocolError,
)


class JsonRpcError(RuntimeError):
    def __init__(self, message: str, *, code: int | None = None, data: Any = None) -> None:
        super().__init__(message)
        self.code = code
        self.data = data


class JsonRpcHttpError(JsonRpcError):
    """A JSON-RPC endpoint's failed HTTP answer, a redirect included (none is
    followed). It keeps the answer's ``status_code`` and the delay it asked
    for with ``Retry-After`` (``retry_after``, seconds, ``None`` without one).
    Its body is not read."""

    def __init__(self, status_code: int, headers: pyqwest.Headers, url: str) -> None:
        super().__init__(f"json-rpc answered HTTP {status_code} ({url_for_error(url)})")
        self.status_code = status_code
        self.retry_after = retry_after_from_headers(headers)


def _check_status(response: pyqwest.Response | pyqwest.SyncResponse, url: str) -> None:
    """Raise :class:`JsonRpcHttpError` for an answer that is no success.

    It is read when the answer's headers arrive, before its body, so a body
    cut short cannot hide the answer.
    """
    if not 200 <= response.status < 300:
        raise JsonRpcHttpError(response.status, response.headers, url)


def _request(url: str, payload: dict[str, Any]) -> tuple[str, dict[str, str], bytes]:
    """The URL a JSON-RPC call is sent to, its headers and its body.

    The URL goes without its userinfo, which pyqwest would print in its
    errors; the userinfo is sent as Basic auth instead.
    """
    headers = dict(_HTTP_HEADERS)
    authorization = userinfo_authorization(url)
    if authorization is not None:
        headers["Authorization"] = authorization
    body = json.dumps(payload, ensure_ascii=False, separators=(",", ":"), allow_nan=False)
    return url_without_userinfo(url), headers, body.encode("utf-8")


# The settings of a JSON-RPC call's transport, beside the TLS settings
# tls_transport_settings reads for each call. A redirect is never followed.
_TRANSPORT_SETTINGS: dict[str, Any] = {
    "connect_timeout": 30.0,
    "pool_idle_timeout": 90.0,
    "tcp_keepalive_interval": 30.0,
    "follow_redirects": False,
}


def _transport_settings() -> dict[str, Any]:
    return {**tls_transport_settings(), **_TRANSPORT_SETTINGS}


class JsonRpcClient:
    def __init__(self, url: str, *, timeout: float = 60.0) -> None:
        # A file named by SSL_CERT_FILE that can't serve is refused now; each
        # call reads it again, so a bundle replaced at that path takes effect.
        tls_transport_settings()
        self._url = url
        self._timeout = timeout
        # itertools.count next() is atomic under the CPython GIL (thread-safe enough
        # for concurrent request()/arequest() callers sharing one client).
        self._ids = itertools.count(1)

    def request(
        self, method: str, params: list[Any] | None = None, *, timeout: float | None = None
    ) -> Any:
        """Call ``method`` and return its result.

        The call ends within the client's timeout, or within ``timeout``
        seconds when that is shorter; past it, it raises ``JsonRpcError``.
        """
        req_id = next(self._ids)
        payload = {
            "jsonrpc": "2.0",
            "id": req_id,
            "method": method,
            "params": params or [],
        }
        budget = self._timeout if timeout is None else min(timeout, self._timeout)
        deadline = time.monotonic() + budget
        if budget <= 0:
            raise JsonRpcError("json-rpc timed out")
        url, headers, body = _request(self._url, payload)
        # pyqwest's per-request timeout is one deadline from the start of the
        # request to the end of the answer's body: it ends a stall in any
        # phase, connecting through a proxy and TLS included, and slow-drip
        # chunks between checks below.
        # A transport of the call's own, as each call had its own client: it
        # reads the proxy and certificate settings the environment has now.
        try:
            with (
                pyqwest.SyncHTTPTransport(**_transport_settings()) as transport,
                pyqwest.SyncClient(transport).stream(
                    "POST", url, headers=headers, content=body, timeout=budget
                ) as response,
            ):
                _check_status(response, url)
                raw = _read_limited_sync(response, MAX_JSONRPC_RESPONSE_BYTES, deadline=deadline)
        except TimeoutError as exc:
            redact_exception_chain(exc, (self._url,))
            raise JsonRpcError("json-rpc timed out") from exc
        except (*_TRANSPORT_ERRORS, ValueError) as exc:
            # pyqwest names the URL in its errors, which print as every SDK
            # error's URL does.
            redact_exception_chain(exc, (self._url,))
            if time.monotonic() >= deadline:
                raise JsonRpcError("json-rpc timed out") from exc
            raise
        return _decode_jsonrpc_envelope(raw, expected_id=req_id)

    async def arequest(self, method: str, params: list[Any] | None = None) -> Any:
        req_id = next(self._ids)
        payload = {
            "jsonrpc": "2.0",
            "id": req_id,
            "method": method,
            "params": params or [],
        }
        url, headers, body = _request(self._url, payload)
        try:
            async with (
                asyncio.timeout(self._timeout),
                pyqwest.HTTPTransport(**_transport_settings()) as transport,
                pyqwest.Client(transport).stream(
                    "POST", url, headers=headers, content=body
                ) as response,
            ):
                _check_status(response, url)
                raw = await _read_limited(response, MAX_JSONRPC_RESPONSE_BYTES)
        except TimeoutError as exc:
            redact_exception_chain(exc, (self._url,))
            raise JsonRpcError("json-rpc timed out") from exc
        except (*_TRANSPORT_ERRORS, ValueError) as exc:
            redact_exception_chain(exc, (self._url,))
            raise
        return _decode_jsonrpc_envelope(raw, expected_id=req_id)


def _content_length_exceeds(
    response: pyqwest.Response | pyqwest.SyncResponse, max_bytes: int
) -> bool:
    raw = response.headers.get("content-length")
    if raw is None:
        return False
    try:
        return int(raw) > max_bytes
    except ValueError:
        return False


def _read_limited_sync(
    response: pyqwest.SyncResponse,
    max_bytes: int,
    *,
    deadline: float,
) -> bytes:
    if _content_length_exceeds(response, max_bytes):
        raise JsonRpcError(f"json-rpc response exceeds {max_bytes} bytes")
    chunks: list[bytes] = []
    total = 0
    for chunk in response.content:
        if time.monotonic() >= deadline:
            response.close()
            raise JsonRpcError("json-rpc timed out")
        total += len(chunk)
        if total > max_bytes:
            raise JsonRpcError(f"json-rpc response exceeds {max_bytes} bytes")
        chunks.append(bytes(chunk))
    if time.monotonic() >= deadline:
        raise JsonRpcError("json-rpc timed out")
    return b"".join(chunks)


async def _read_limited(response: pyqwest.Response, max_bytes: int) -> bytes:
    if _content_length_exceeds(response, max_bytes):
        raise JsonRpcError(f"json-rpc response exceeds {max_bytes} bytes")
    chunks: list[bytes] = []
    total = 0
    async for chunk in response.content:
        total += len(chunk)
        if total > max_bytes:
            raise JsonRpcError(f"json-rpc response exceeds {max_bytes} bytes")
        chunks.append(bytes(chunk))
    return b"".join(chunks)


def _decode_jsonrpc_envelope(raw: bytes, *, expected_id: int) -> Any:
    try:
        body = json.loads(raw)
    except ValueError as exc:
        # Not JSON, not UTF-8, or an integer too long to convert.
        raise JsonRpcError("json-rpc response is not valid JSON") from exc
    if not isinstance(body, dict):
        raise JsonRpcError("json-rpc response must be a JSON object")
    if body.get("jsonrpc") != "2.0":
        raise JsonRpcError('json-rpc response must have jsonrpc="2.0"')
    if "id" not in body or body["id"] != expected_id:
        raise JsonRpcError(
            f"json-rpc response id mismatch: expected {expected_id}, got {body.get('id')!r}"
        )
    has_result = "result" in body
    has_error = "error" in body and body["error"] is not None
    if has_result == has_error:
        raise JsonRpcError("json-rpc response must contain exactly one of result|error")
    if has_error:
        err = body["error"]
        if not isinstance(err, dict):
            raise JsonRpcError("json-rpc error must be an object")
        message = err.get("message")
        code = err.get("code")
        if not isinstance(message, str) or type(code) is not int:
            # Not a JSON-RPC error object: its code, if any, proves nothing.
            raise JsonRpcError(
                "json-rpc malformed error object: want an integer code and a string message",
                data=err.get("data"),
            )
        raise JsonRpcError(message, code=code, data=err.get("data"))
    # ``result: null`` is a valid JSON-RPC success (has_result True).
    return body["result"]
