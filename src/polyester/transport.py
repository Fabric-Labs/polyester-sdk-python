from __future__ import annotations

import asyncio
import re
from base64 import b64decode
from collections.abc import AsyncIterator, Awaitable, Callable, Iterator
from contextlib import asynccontextmanager, contextmanager, suppress
from contextvars import ContextVar
from dataclasses import dataclass
from functools import partial
from http import HTTPStatus
from typing import Any, Literal, NoReturn, TypeVar
from urllib.parse import urlsplit

import pyqwest
from connectrpc.code import Code
from connectrpc.codec import Codec, proto_binary_codec
from connectrpc.errors import ConnectError
from connectrpc.interceptor import UnaryInterceptor
from connectrpc.request import RequestContext
from google.protobuf.any_pb2 import Any as AnyMessage
from google.protobuf.json_format import MessageToJson, Parse
from google.protobuf.message import Message

from polyester._answer import retry_after_from_headers
from polyester._contract_codes import (
    attempt_refused_code,
    carries_contract_code,
    decode_coded_detail,
    final_order_code,
    future_code_label,
    has_future_code,
    is_placeholder_code,
    is_recognised_rest_code,
    outcome_unknown_code,
)
from polyester._problem import decode_http_problem, loads_bounded
from polyester._redact import (
    redact_exception_chain,
    register,
    register_endpoint,
    url_for_error,
    url_secrets,
    url_without_userinfo,
)
from polyester._redirects import carries_api_key, redirect_refusal
from polyester._tls import tls_transport_settings
from polyester._update_warning import note_response
from polyester.auth import ApiKeyCredentials, validate_recv_window_ms
from polyester.auth_interceptor import ApiKeyAuthUnaryInterceptor, UserAgentUnaryInterceptor
from polyester.errors import (
    PolyesterAuthError,
    PolyesterError,
    PolyesterRedirectError,
    PolyesterTransportError,
)

WireFormat = Literal["binary", "json"]
MAX_CONNECT_RESPONSE_BYTES = 4 * 1024 * 1024

# connectrpc's UnaryInterceptor is generic in its request and response.
REQ = TypeVar("REQ")
RES = TypeVar("RES")


class _ProtoJSONCodec:
    """Protobuf JSON codec that ignores fields and enum names this SDK does not
    know yet (the server adds them ahead of SDK releases); unknown enum names
    read as the unspecified value, unknown enum numbers stay numbers."""

    def name(self) -> str:
        return "json"

    def encode(self, message: Message) -> bytes:
        return MessageToJson(message).encode()

    def decode(self, data: bytes | bytearray, message: Message) -> Message:
        Parse(bytes(data), message, ignore_unknown_fields=True)
        return message


_PROTO_JSON_CODEC = _ProtoJSONCodec()


class GatewayProblemError(ConnectError):
    """A gateway answer that is not a Connect error, as a ``ConnectError``.

    ``message`` is the problem ``code`` (``TIMESTAMP_SKEW``), as before.
    ``problem_code``, ``detail``, ``http_status``, ``violations`` and
    ``rate_limit`` keep the rest of the problem body for the error mapping.
    """

    def __init__(
        self,
        code: Code,
        problem_code: str,
        *,
        http_status: int,
        detail: str = "",
        violations: list[dict[str, object]] | None = None,
        problem=None,
        retry_after: float | None = None,
        rate_limit: object | None = None,
        cause_code: str = "",
        level_index: int | None = None,
        timestamp_window: object | None = None,
        deadline_horizon: object | None = None,
        history_available_from: object | None = None,
        claim_id: str = "",
        outcome_code: str = "",
        answer_message: str = "",
        answer_details: list[AnyMessage] | None = None,
        names_code: bool = True,
        connect_body: bool = True,
    ) -> None:
        super().__init__(code, problem_code)
        # The typed details the answer carried, and whether it names a code
        # beside them: only a 504 may not, and they name its code then.
        self.answer_details = list(answer_details or [])
        self.names_code = names_code
        # Whether a ConnectRPC client would decode the body: a 504 of another
        # content type takes no refusal's code from its details.
        self.connect_body = connect_body
        # At a 504, the outcome-unknown code the answer names (its code, its
        # message or a typed detail) and the ConnectRPC message it sent.
        self.outcome_code = outcome_code
        self.answer_message = answer_message
        # A CLAIM_OUTCOME_UNKNOWN problem's ``claim_id``, when sent.
        self.claim_id = claim_id
        # A STATEMENT_HISTORY_UNAVAILABLE problem's ``historyAvailableFrom``,
        # as sent.
        self.history_available_from = history_available_from
        # A TIMESTAMP_SKEW problem's ``timestampWindow`` object, as sent.
        self.timestamp_window = timestamp_window
        # A REQUEST_TIMESTAMP_AHEAD problem's ``deadlineHorizon`` object, as sent.
        self.deadline_horizon = deadline_horizon
        # A refused ladder's ``causeCode`` and ``levelIndex``, when sent.
        self.cause_code = cause_code
        self.level_index = level_index
        self.problem = problem
        self.retry_after = retry_after
        # The problem's ``rate_limit`` object, as sent.
        self.rate_limit = rate_limit
        self.problem_code = problem_code
        self.http_status = http_status
        self.detail = detail
        self.violations = list(violations or [])


class _AnswerError(ConnectError):
    """A ConnectRPC error this SDK decoded from an answer itself, so the
    answer's metadata rides along: the upstream ``ConnectError`` carries no
    response status or headers. ``_raise_for_gateway_rejection`` records them."""

    http_status: int | None = None
    retry_after: float | None = None


def _retry_after_header(response: pyqwest.FullResponse) -> float | None:
    """The delay in seconds an answer asks for: ``Retry-After``, then
    ``Retry-After-Ms``, then ``Grpc-Retry-Pushback-Ms``; ``None`` without one."""
    return retry_after_from_headers(response.headers)


_CONNECT_CODES = frozenset(code.value for code in Code)
# HTTP status -> Connect code for a REST problem whose code the contract defines.
_HTTP_STATUS_TO_CODE = {
    # A REST problem body at 400 is a refused request (VALIDATION_ERROR,
    # QTY_STEP_SIZE, ...), not a server failure.
    400: Code.INVALID_ARGUMENT,
    401: Code.UNAUTHENTICATED,
    403: Code.PERMISSION_DENIED,
    404: Code.UNIMPLEMENTED,
    409: Code.ABORTED,
    # REST answers a precondition refusal (for example
    # AUTH_SUBACCOUNT_OWNER_ROLE_LOCKED) with 412, Connect with failed_precondition.
    412: Code.FAILED_PRECONDITION,
    413: Code.INVALID_ARGUMENT,
    429: Code.UNAVAILABLE,
    501: Code.UNIMPLEMENTED,
    502: Code.UNAVAILABLE,
    503: Code.UNAVAILABLE,
    504: Code.UNAVAILABLE,
}


# HTTP status -> Connect code for an answer with no recognised code. Only a 401
# or 403 is a refusal on its status alone. The rest prove nothing about a
# mutation, so they stay ambiguous; these unavailable statuses also let reads
# retry. Every other status is Code.INTERNAL.
_NO_RECOGNISED_CODE_STATUS_TO_CODE = {
    401: Code.UNAUTHENTICATED,
    403: Code.PERMISSION_DENIED,
    429: Code.UNAVAILABLE,
    502: Code.UNAVAILABLE,
    503: Code.UNAVAILABLE,
    504: Code.UNAVAILABLE,
}

# The only content types a ConnectRPC error is read from, matched exactly as
# sent, case included, as connect-go and the Go and Rust SDKs read it: any
# other JSON body, an application/problem+json one included, is no ConnectRPC
# error.
_CONNECT_ERROR_CONTENT_TYPES = frozenset({"application/json", "application/json; charset=utf-8"})
# The content types, in any case, whose error body is read at all.
_JSON_CONTENT_TYPE_PREFIXES = ("application/json", "application/problem+json")

# Statuses that refuse a request whatever their code says.
_REFUSAL_STATUSES = frozenset({401, 403})
# A REST problem code in the contract's form. A new one at any 4xx is a
# refusal this SDK version can't name yet, a definite answer; anything else
# there isn't a code at all.
_REST_CODE_FORM = re.compile(r"[A-Z][A-Z0-9_]*")
_TYPE_URL_PREFIX = "type.googleapis.com/"

# Connect codes the contract never uses. None of them says a request was refused.
AMBIGUOUS_CONNECT_CODES = frozenset({"unknown", "data_loss", "canceled"})

# What the HTTP client raises for a request that got no complete answer, a
# timeout apart: a connection refused or reset, or a body cut short or broken.
# connectrpc wraps it in a ConnectError it raises from it.
NO_ANSWER_ERRORS = (OSError, pyqwest.ReadError, pyqwest.WriteError, pyqwest.RemoteProtocolError)

# A router's own answer for a path it doesn't know.
ROUTE_NOT_FOUND_MESSAGES = frozenset({"not found", "404 page not found", "404 not found"})


def _connect_error_details(value: object) -> list[AnyMessage] | None:
    """Decode a Connect error's ``details``; ``None`` when they are malformed.

    A detail with no type or value is skipped, as the Connect client skips it.
    """
    if value is None:
        return []
    if not isinstance(value, list):
        return None
    details = []
    for item in value:
        if not isinstance(item, dict):
            return None
        type_name = item.get("type")
        data = item.get("value")
        if type_name is None or data is None:
            continue
        if not isinstance(type_name, str) or not isinstance(data, str):
            return None
        try:
            raw = b64decode(data + "===")
        except ValueError:
            return None
        details.append(AnyMessage(type_url=_TYPE_URL_PREFIX + type_name, value=raw))
    return details


def _status_line(status: int) -> str:
    try:
        phrase = HTTPStatus(status).phrase
    except ValueError:
        phrase = ""
    return f"{status} {phrase}".strip()


def _unreadable_connect_error(status: int) -> ConnectError:
    """Report a Connect body that can't be read by its HTTP status alone."""
    return ConnectError(
        _NO_RECOGNISED_CODE_STATUS_TO_CODE.get(status, Code.INTERNAL), _status_line(status)
    )


def _body_text(body: object, status: int) -> str:
    """The body's own words for an error, or its status line."""
    if isinstance(body, dict):
        for key in ("message", "detail", "title"):
            value = body.get(key)
            if isinstance(value, str) and value:
                return value
    return _status_line(status)


def _is_bare_404(response: pyqwest.FullResponse, body: object, is_json: bool) -> bool:
    """A 404 no service wrote: not JSON, empty, or a router's own message."""
    if not is_json or not response.content:
        return True
    message = body.get("message") if isinstance(body, dict) else None
    return isinstance(message, str) and message.strip().lower() in ROUTE_NOT_FOUND_MESSAGES


def _no_recognised_code_error(
    response: pyqwest.FullResponse, body: object, *, code: str = ""
) -> ConnectError:
    """Report an answer with no recognised code by its HTTP status.

    A gateway or an edge can send any of these, so none of them proves that a
    mutation was refused. ``code`` is kept for diagnosis only.
    """
    status = response.status
    known = _NO_RECOGNISED_CODE_STATUS_TO_CODE.get(status)
    message = _body_text(body, status)
    retry_after = _retry_after_header(response)
    if known is None or (code and status != 429):
        return GatewayProblemError(
            known or Code.INTERNAL,
            code,
            http_status=status,
            detail=message,
            problem=decode_http_problem(body, status),
            retry_after=retry_after,
        )
    return _AnswerError(known, message)


def _connect_code_for_status(status: int) -> Code:
    """The code Connect reads an answer with no readable code as, by status."""
    return {
        400: Code.INTERNAL,
        401: Code.UNAUTHENTICATED,
        403: Code.PERMISSION_DENIED,
        404: Code.UNIMPLEMENTED,
        429: Code.UNAVAILABLE,
        502: Code.UNAVAILABLE,
        503: Code.UNAVAILABLE,
        504: Code.UNAVAILABLE,
    }.get(status, Code.UNKNOWN)


def _read_by_status(status: int) -> _AnswerError:
    """An answer that is no ConnectRPC error, read as connect-go reads a body
    it cannot decode: by its HTTP status alone, with nothing of its body."""
    return _AnswerError(_connect_code_for_status(status), _status_line(status), [])


def _redirect_not_followed(response: pyqwest.FullResponse) -> GatewayProblemError:
    """A redirect this client does not follow: the request was not processed
    where it was sent, so it proves nothing about it, a server error whose
    outcome is unknown, as the Rust SDK reads it. Nothing in its body is read,
    and its ``Location`` is not repeated, since it may name anything."""
    status = response.status
    return GatewayProblemError(
        Code.INTERNAL,
        "",
        http_status=status,
        detail=f"HTTP {status}: redirect not followed",
        retry_after=_retry_after_header(response),
    )


def _raise_for_gateway_rejection(
    response: pyqwest.FullResponse, procedure: str = ""
) -> pyqwest.FullResponse:
    """Classify a failed answer; whatever error it raises carries the answer's
    metadata, its HTTP status and the delay it asked for, captured here once,
    and the request's path as ``procedure``, which names the service whose
    contract a REST problem's code belongs to."""
    try:
        return _classify_failed_answer(response)
    except ConnectError as exc:
        if procedure and getattr(exc, "procedure", None) is None:
            exc.procedure = procedure  # type: ignore[attr-defined]
        if getattr(exc, "http_status", None) is None:
            exc.http_status = response.status  # type: ignore[attr-defined]
        if getattr(exc, "retry_after", None) is None:
            exc.retry_after = _retry_after_header(response)  # type: ignore[attr-defined]
        raise


def _classify_failed_answer(response: pyqwest.FullResponse) -> pyqwest.FullResponse:
    """Map an API-gateway rejection that is not a Connect error.

    The gateway answers API-key failures with a JSON body such as
    ``{"code": "TIMESTAMP_SKEW"}`` (``application/json`` or
    ``application/problem+json``). connectrpc would read that ``code`` as an
    unknown Connect code and report an ambiguous ``unavailable`` server error.
    Map it by HTTP status instead, keeping the gateway code as the message, so
    ``TIMESTAMP_SKEW`` and ``SIGNATURE_INVALID`` reach the error mapping.
    """
    if response.status == 200:
        return response
    if 300 <= response.status < 400:
        raise _redirect_not_followed(response)
    content_type = response.headers.get("content-type", "")
    # A JSON or problem body, as the Go and Rust SDKs read one: any other
    # content type reads by its status alone.
    is_json = content_type.lower().startswith(_JSON_CONTENT_TYPE_PREFIXES)
    # Whether the body is read as a ConnectRPC error, as connect-go reads one.
    connect_json = content_type in _CONNECT_ERROR_CONTENT_TYPES
    body = None
    # A 504's body is read whatever its content type: it may name the outcome
    # it leaves unknown.
    if is_json or response.status == 504:
        with suppress(Exception):
            body = response.json()
        if body is None:
            # A body the default parser refuses, such as one with an integer
            # too long to convert, may still name its code.
            with suppress(Exception):
                body = loads_bounded(bytes(response.content))
    code = body.get("code") if isinstance(body, dict) else None
    retry_after = _retry_after_header(response)
    status = response.status
    has_connect_code = isinstance(code, str) and code in _CONNECT_CODES
    has_no_code = not isinstance(code, str) or not code or is_placeholder_code(code)
    details: list[AnyMessage] = []
    if isinstance(body, dict) and (has_connect_code or has_no_code) and connect_json:
        # The Connect client decodes both of these bodies, and neither its
        # decoder nor the error mapping tolerates a malformed one.
        decoded = _connect_error_details(body.get("details"))
        message = body.get("message")
        if decoded is None or not isinstance(message, str | None):
            unreadable = _unreadable_connect_error(status)
            raw_details = body.get("details")
            if isinstance(raw_details, list) and any(item is None for item in raw_details):
                # A null detail: a malformed answer, whose outcome is unknown at
                # any status.
                unreadable.malformed = True  # type: ignore[attr-defined]
            raise unreadable
        details = decoded
    elif isinstance(body, dict) and (has_connect_code or has_no_code or status == 504):
        # A 504 problem's typed details are read for an outcome-unknown code,
        # which comes before any code the problem names. Another body that is
        # no ConnectRPC error is read by its status where its ConnectRPC error
        # would decide: its details only choose that step.
        details = _connect_error_details(body.get("details")) or []
    elif isinstance(body, dict):
        # A REST problem's typed details, whatever its JSON content type: they
        # are read together with its code.
        details = _connect_error_details(body.get("details")) or []
    if status == 504:
        # The HTTP status decides outcome certainty first. A 504 never proves
        # a refusal: the API answers it only where a write's outcome is
        # unknown, and an edge answers it for a request that may have reached
        # the API. So before any code, message or typed detail is read for a
        # refusal, it is an unknown outcome that safe reads retry: the
        # outcome-unknown code the answer names, else a server error. No
        # body, a ConnectRPC code, a retryable rate-limit, admission or
        # authentication code, or a typed detail included, changes that.
        rest_code = code if isinstance(code, str) and code not in _CONNECT_CODES else ""
        names_problem_code = not has_connect_code and not has_no_code
        own_outcome = _outcome_unknown_name(code, body, [])
        outcome = own_outcome or _outcome_unknown_name(code, body, details)
        # ConnectRPC answers its own deadline_exceeded with 504: the request's
        # deadline passed, read as the deadline it is, whatever its message
        # or detail says. Still an unknown outcome that reads retry.
        deadline = not outcome and code == "deadline_exceeded"
        if not outcome and connect_json and not names_problem_code and _service_refusal(details):
            # The exceptions: a ConnectRPC error whose typed orders detail
            # names one of the five final order codes, or whose withdraw or
            # internal transfer detail says that this attempt was not
            # committed in time. It goes to the ConnectRPC mapping, which reads
            # every detail: another that is unknown, or another service's,
            # leaves the outcome unknown. A REST problem's code would be lost
            # there: it is read together with its details below.
            raise _AnswerError(
                Code(code) if has_connect_code else Code.UNAVAILABLE,
                str((body.get("message") if isinstance(body, dict) else None) or ""),
                details,
            )
        _raise_problem(
            response,
            body,
            outcome or rest_code or _future_code(details),
            Code.DEADLINE_EXCEEDED if deadline else Code.UNAVAILABLE,
            retry_after,
            claim_id=_typed_claim_id(details),
            outcome_code=outcome,
            answer_message=str((body.get("message") if isinstance(body, dict) else None) or ""),
            answer_details=details,
            connect_body=connect_json,
            # An unknown outcome its details name outweighs the problem's code.
            names_code=bool(own_outcome) or (names_problem_code and not outcome),
        )
    if has_connect_code:
        # These say nothing a 401 or 403 doesn't already say better.
        if (
            code in AMBIGUOUS_CONNECT_CODES
            and status in _REFUSAL_STATUSES
            and not _has_service_detail(details)
        ):
            raise _no_recognised_code_error(response, body)
        if not connect_json:
            raise _read_by_status(status)
        # Decoded here, as Connect would, so the answer's metadata rides along.
        raise _AnswerError(
            Code(code),
            str((body.get("message") if isinstance(body, dict) else None) or ""),
            details,
        )
    if has_no_code:
        return _answer_without_a_code(response, body, is_json, connect_json, code, details)
    assert isinstance(code, str)
    if is_recognised_rest_code(code) or (
        400 <= status < 500 and status not in _REFUSAL_STATUSES and _REST_CODE_FORM.fullmatch(code)
    ):
        fallback = Code.INTERNAL if status >= 500 else Code.FAILED_PRECONDITION
        _raise_problem(
            response,
            body,
            code,
            _HTTP_STATUS_TO_CODE.get(status, fallback),
            retry_after,
            answer_details=details,
        )
    if status in _REFUSAL_STATUSES:
        _raise_problem(
            response,
            body,
            code,
            _NO_RECOGNISED_CODE_STATUS_TO_CODE[status],
            retry_after,
            answer_details=details,
        )
    raise _no_recognised_code_error(response, body, code=code)


def _outcome_unknown_name(code: object, body: object, details: list[AnyMessage]) -> str:
    """The outcome-unknown code an answer names, or ``""``: a REST problem's
    code, a ConnectRPC error's code-only message, or an order detail's code."""
    if isinstance(code, str) and code.endswith("_OUTCOME_UNKNOWN"):
        return code
    message = body.get("message") if isinstance(body, dict) else None
    if isinstance(message, str) and message.strip().endswith("_OUTCOME_UNKNOWN"):
        return message.strip()
    for d in details:
        name = outcome_unknown_code(d.type_url.removeprefix(_TYPE_URL_PREFIX), d.value)
        if name:
            return name
    return ""


def _typed_claim_id(details: list[AnyMessage]) -> str:
    """The claim a typed ``claims.v1.ErrorDetail`` names, or ``""``."""
    for item in details:
        detail = decode_coded_detail(item.type_url.removeprefix(_TYPE_URL_PREFIX), item.value)
        if detail is not None and detail.DESCRIPTOR.full_name == "claims.v1.ErrorDetail":
            claim_id = getattr(detail, "claim_id", "")
            if claim_id:
                return str(claim_id)
    return ""


def _has_service_detail(details: list[AnyMessage]) -> bool:
    return any(
        carries_contract_code(d.type_url.removeprefix(_TYPE_URL_PREFIX), d.value) for d in details
    )


def _answer_without_a_code(
    response: pyqwest.FullResponse,
    body: object,
    is_json: bool,
    connect_json: bool,
    code: object,
    details: list[AnyMessage],
) -> pyqwest.FullResponse:
    """Report an answer with no code by its status, as Connect reads it."""
    status = response.status
    if status < 400:
        return response
    message = body.get("message") if isinstance(body, dict) else None
    message = message if isinstance(message, str) else ""
    if _has_service_detail(details) or (
        status in _NO_RECOGNISED_CODE_STATUS_TO_CODE and code in (None, "")
    ):
        # What Connect reads by status, decoded here so the answer's metadata
        # rides along. A body that is no ConnectRPC error (not JSON, JSON
        # that does not parse, or another content type) reads by its status
        # alone, its typed details included.
        if not connect_json:
            raise _read_by_status(status)
        raise _AnswerError(
            _connect_code_for_status(status), message or _status_line(status), details
        )
    # Connect reads this as unimplemented, which the error mapping names a
    # missing route.
    if status == 404 and _is_bare_404(response, body, is_json):
        raise _AnswerError(Code.UNIMPLEMENTED, "not found", [])
    raise _no_recognised_code_error(response, body, code=_future_code(details))


def _service_refusal(details: list[AnyMessage]) -> str:
    """The orders final limit, or the refusal of this attempt alone, a typed
    detail names, or ``""``."""
    for item in details:
        detail_type = item.type_url.removeprefix(_TYPE_URL_PREFIX)
        name = final_order_code(detail_type, item.value) or attempt_refused_code(
            detail_type, item.value
        )
        if name:
            return name
    return ""


def _future_code(details: list[AnyMessage]) -> str:
    """The label of a typed code this SDK can't name, kept for diagnosis only."""
    for item in details:
        detail = decode_coded_detail(item.type_url.removeprefix(_TYPE_URL_PREFIX), item.value)
        if detail is not None and has_future_code(detail):
            return future_code_label(detail)
    return ""


def _raise_problem(
    response: pyqwest.FullResponse,
    body: object,
    code: str,
    connect_code: Code,
    retry_after: float | None,
    *,
    claim_id: str = "",
    outcome_code: str = "",
    answer_message: str = "",
    answer_details: list[AnyMessage] | None = None,
    names_code: bool = True,
    connect_body: bool = True,
) -> NoReturn:
    if not isinstance(body, dict):
        body = {}
    detail = body.get("detail")
    violations = body.get("violations")
    cause_code = body.get("causeCode")
    level_index = body.get("levelIndex")
    # A REST problem's claim_id, else the one a typed claims detail names.
    rest_claim_id = body.get("claim_id")
    if isinstance(rest_claim_id, str) and rest_claim_id:
        claim_id = rest_claim_id
    raise GatewayProblemError(
        connect_code,
        code,
        http_status=response.status,
        problem=decode_http_problem(body, response.status),
        retry_after=retry_after,
        rate_limit=body.get("rateLimit"),
        timestamp_window=body.get("timestampWindow"),
        deadline_horizon=body.get("deadlineHorizon"),
        history_available_from=body.get("historyAvailableFrom"),
        cause_code=cause_code if isinstance(cause_code, str) else "",
        level_index=(
            level_index
            if isinstance(level_index, int)
            and not isinstance(level_index, bool)
            and 0 <= level_index < 2**32
            else None
        ),
        detail=detail if isinstance(detail, str) else "",
        claim_id=claim_id,
        outcome_code=outcome_code,
        answer_message=answer_message,
        answer_details=answer_details,
        names_code=names_code,
        connect_body=connect_body,
        violations=(
            [item for item in violations if isinstance(item, dict)]
            if isinstance(violations, list)
            else None
        ),
    )


class SignedRedirectRefused(ConnectError):
    """A redirect answering a signed request, as a ``ConnectError``.

    connectrpc passes a ``ConnectError`` from the HTTP client through, so the
    error mapping turns ``refusal`` into the :class:`PolyesterRedirectError`.
    """

    http_status: int | None = None
    retry_after: float | None = None

    def __init__(self, refusal: PolyesterRedirectError) -> None:
        super().__init__(Code.FAILED_PRECONDITION, str(refusal))
        self.refusal = refusal


# The process-wide transports, one per redirect policy and SSL_CERT_FILE
# bundle, as pyqwest's default transport is one per process.
_shared_transports: dict[tuple[bool, bytes | None], pyqwest.HTTPTransport] = {}


def _new_http_transport(*, follow_redirects: bool = True) -> pyqwest.HTTPTransport:
    """A transport with pyqwest's default settings and a connection pool of its
    own, trusting the system's certificates, or SSL_CERT_FILE's in their
    place."""
    return pyqwest.HTTPTransport(
        **tls_transport_settings(),
        connect_timeout=30.0,
        pool_idle_timeout=90.0,
        tcp_keepalive_interval=30.0,
        follow_redirects=follow_redirects,
    )


def _shared_transport(*, follow_redirects: bool) -> pyqwest.HTTPTransport:
    """The process-wide transport for ``follow_redirects`` and the current
    SSL_CERT_FILE bundle, built on first use. SSL_CERT_FILE is read each
    time, so a file that can no longer be read is refused."""
    settings = tls_transport_settings()
    key = (follow_redirects, settings.get("tls_ca_cert"))
    if key not in _shared_transports:
        _shared_transports[key] = pyqwest.HTTPTransport(
            **settings,
            connect_timeout=30.0,
            pool_idle_timeout=90.0,
            tcp_keepalive_interval=30.0,
            follow_redirects=follow_redirects,
        )
    return _shared_transports[key]


def _signed_transport() -> pyqwest.HTTPTransport:
    """pyqwest's default transport settings, but never following a redirect.

    One per process, as pyqwest's default transport is.
    """
    return _shared_transport(follow_redirects=False)


# Response headers that name a response at the edge, most specific first.
_RESPONSE_REF_HEADERS = ("cf-ray", "x-request-id")
_response_refs: ContextVar[list[str] | None] = ContextVar("polyester_response_refs", default=None)


@contextmanager
def capture_response_refs() -> Iterator[list[str]]:
    """Collect the edge reference of every response the calls made inside receive."""
    refs: list[str] = []
    token = _response_refs.set(refs)
    try:
        yield refs
    finally:
        _response_refs.reset(token)


def _record_response_ref(response: pyqwest.FullResponse | pyqwest.Response) -> None:
    refs = _response_refs.get()
    if refs is None:
        return
    for header in _RESPONSE_REF_HEADERS:
        value = response.headers.get(header)
        if value:
            refs.append(value.strip())
            return


class _ConnectHTTPClient:
    """pyqwest client for generated Connect clients; see ``_raise_for_gateway_rejection``.

    It drops URL userinfo before sending. pyqwest never sends it, and its
    connection errors would quote it, password included.

    A request carrying API-key headers goes through ``signed``, a client that
    never follows a redirect, and a redirect answering it raises
    :class:`SignedRedirectRefused`. Unsigned requests go through ``inner``,
    pyqwest's default client, which follows redirects as before.

    An answer's metadata, its status and the delay it asked for, is read when
    its headers arrive, before its body and before any redirect is refused, so
    every error made from that answer carries it: one whose body is cut short,
    is too large to inspect or does not arrive before the deadline included.
    """

    def __init__(
        self,
        inner: pyqwest.Client | None = None,
        *,
        signed: pyqwest.Client | None = None,
        update_warning: bool = True,
    ) -> None:
        # Not pyqwest's default client, whose transport ignores SSL_CERT_FILE on
        # macOS.
        self._inner = inner or pyqwest.Client(_shared_transport(follow_redirects=True))
        self._signed = signed or pyqwest.Client(_signed_transport())
        self._update_warning = update_warning

    async def post(self, url: str, headers=None, content=None, **kwargs) -> pyqwest.FullResponse:
        return await self._send("POST", url, headers, content, **kwargs)

    async def get(self, url: str, headers=None, **kwargs) -> pyqwest.FullResponse:
        return await self._send("GET", url, headers, None, **kwargs)

    async def _send(
        self, method: str, url: str, headers: Any, content: Any, **kwargs: Any
    ) -> pyqwest.FullResponse:
        target = url_without_userinfo(url)
        signed = carries_api_key(headers)
        client = self._signed if signed else self._inner
        async with client.stream(method, target, headers, content, **kwargs) as response:
            # Any answer, a refusal included, may say a newer SDK is out.
            note_response(response.headers, enabled=self._update_warning)
            return await _full_answer(response, target, signed=signed)


# The most of a failed answer's body read to classify it. A longer one is read
# by its status alone, as one that cannot be read is.
MAX_FAILED_ANSWER_BYTES = 64 * 1024
# The attribute that hands a failed answer whose body the deadline cut off to
# the error mapping, on the cancellation the deadline raised.
UNREAD_ANSWER_ATTR = "_polyester_unread_answer"


async def _full_answer(
    response: pyqwest.Response, target: str, *, signed: bool
) -> pyqwest.FullResponse:
    """Read ``response`` whole, or raise the error its answer maps to.

    The answer's metadata is taken from its headers before anything else is
    read or decided.
    """
    status = response.status
    headers = response.headers
    _record_response_ref(response)
    if signed:
        _refuse_redirect(status, headers, target)
    if status == 200:
        content = b"".join([bytes(chunk) async for chunk in response.content])
        return pyqwest.FullResponse(status, headers, content, response.trailers)
    try:
        failed_body = await _failed_answer_body(response)
    except asyncio.CancelledError as exc:
        # The deadline (or the caller) ended the call while the body was
        # read: the answer still decides the error, should the deadline be
        # why (see map_connect_error).
        setattr(exc, UNREAD_ANSWER_ATTR, unread_answer_error(status, headers))
        raise
    if failed_body is None:
        raise unread_answer_error(status, headers)
    return _raise_for_gateway_rejection(
        pyqwest.FullResponse(status, headers, failed_body, response.trailers),
        _route(urlsplit(target).path),
    )


def _route(path: str) -> str:
    """The SDK's own route at the end of a request's path: a Connect procedure
    (``/package.Service/Method``) or a REST route (``/v1/...``), without the
    path of the API URL before it, which can carry a credential."""
    parts = path.rstrip("/").split("/")
    if len(parts) >= 3 and "." in parts[-2]:
        return "/" + "/".join(parts[-2:])
    rest = path.rfind("/v1/spot/")
    return path[rest:] if rest != -1 else ""


async def _failed_answer_body(response: pyqwest.Response) -> bytes | None:
    """A failed answer's body, or ``None`` when it cannot be read whole: cut
    short, broken, or longer than ``MAX_FAILED_ANSWER_BYTES``."""
    with suppress(ValueError, TypeError):
        if int(response.headers.get("content-length", "")) > MAX_FAILED_ANSWER_BYTES:
            return None
    chunks: list[bytes] = []
    total = 0
    try:
        async for chunk in response.content:
            total += len(chunk)
            if total > MAX_FAILED_ANSWER_BYTES:
                return None
            chunks.append(bytes(chunk))
    except Exception:
        return None
    return b"".join(chunks)


def unread_answer_error(status: int, headers: pyqwest.Headers) -> ConnectError:
    """The error of a failed answer whose body cannot be read: read by its
    status alone, with the answer's metadata."""
    try:
        _raise_for_gateway_rejection(pyqwest.FullResponse(status, headers, b"", pyqwest.Headers()))
    except ConnectError as exc:
        return exc
    # An answer below 300: Connect reads it by status.
    error = _AnswerError(_connect_code_for_status(status), _status_line(status))
    error.http_status = status
    error.retry_after = retry_after_from_headers(headers)
    return error


def _refuse_redirect(status: int, headers: pyqwest.Headers, url: str) -> None:
    # No client follows a 300, whatever its Location says: as in the Go SDK,
    # it is a redirect not followed (see _redirect_not_followed), and its
    # Location is never read.
    if status == 300:
        return
    refusal = redirect_refusal(status, headers.get("location"), url)
    if refusal is not None:
        refusal.retry_after = retry_after_from_headers(headers)
        error = SignedRedirectRefused(refusal)
        error.http_status = status
        error.retry_after = refusal.retry_after
        raise error


class _CancellationUnaryInterceptor(UnaryInterceptor):
    """End a call the caller cancelled with ``CancelledError``, never an SDK error.

    connectrpc reports a call cancelled in flight as ``ConnectError`` with code
    ``canceled``, raised from the ``CancelledError``. On Python 3.11 its
    ``asyncio.wait_for`` can also drop a cancellation that lands as the answer
    arrives. Either way the task's ``cancelling()`` count shows the request, so
    the call ends cancelled: ``asyncio.timeout`` then raises ``TimeoutError``
    and a cancelled task stops. A ``canceled`` answer from the server, with no
    cancellation of the caller, stays an error.
    """

    async def intercept_unary(
        self,
        call_next: Callable[[REQ, RequestContext], Awaitable[RES]],
        request: REQ,
        ctx: RequestContext,
    ) -> RES:
        task = asyncio.current_task()
        cancelling = task.cancelling() if task is not None else 0
        try:
            response = await call_next(request, ctx)
        except ConnectError as exc:
            cancelled = exc.__cause__
            if exc.code is Code.CANCELED and isinstance(cancelled, asyncio.CancelledError):
                raise cancelled from None
            if task is not None and task.cancelling() > cancelling:
                raise asyncio.CancelledError() from exc
            raise
        if task is not None and task.cancelling() > cancelling:
            raise asyncio.CancelledError()
        return response


class _ClosedClientGuard:
    """Refuse every call once the transport is closed, before it is signed or sent.

    A connectrpc metadata interceptor, so it runs for every kind of RPC, ahead
    of every other interceptor, on clients made before the close too.
    """

    def __init__(self, factory: TransportFactory) -> None:
        self._factory = factory

    async def on_start(self, ctx: RequestContext) -> None:
        if self._factory.closed:
            raise PolyesterError("the client is closed")

    async def on_end(self, token: None, ctx: RequestContext, error: Exception | None) -> None:
        return None


def codec_for_config(config: TransportConfig):
    if config.wire_format == "json":
        return _PROTO_JSON_CODEC
    return proto_binary_codec()


def is_dry_run(request: object) -> bool:
    """Whether ``request`` is a message with a ``dry_run`` field that is true,
    whichever message it is."""
    return getattr(request, "dry_run", False) is True


def codec_for_request(codec: Codec, request: object) -> Codec:
    """The codec ``request`` is sent with: JSON for a dry run, else ``codec``.

    A server that does not know a request's ``dry_run`` drops it from a binary
    body, as protobuf drops every unknown field, and applies the request for
    real. It refuses the same field in a JSON body.
    """
    return _PROTO_JSON_CODEC if is_dry_run(request) else codec


def _names_an_unknown_field(exc: ConnectError) -> bool:
    """Whether an answer refuses a field its server does not know, in the JSON
    decoder's words: ``unknown field "`` and the field's name. The quote tells
    it from a service's own refusal that mentions an unknown field. Read for
    the error's words only, never for what the refusal means."""
    return exc.code is Code.INVALID_ARGUMENT and 'unknown field "' in (exc.message or "")


@dataclass(frozen=True, slots=True)
class TransportConfig:
    api_url: str
    timeout: float = 10.0
    # The body of every request but a dry run, which is always sent as JSON
    # (see codec_for_request).
    wire_format: WireFormat = "binary"
    # Receive window of every signed ConnectRPC request, in milliseconds (1 to
    # 60000), sent as the signed X-API-RECV-WINDOW header. None sends none, and
    # the server applies 5000.
    recv_window_ms: int | None = None
    # Whether an answer naming a newer SDK (Polyester-SDK-Latest) may issue the
    # process's one PolyesterOutdatedSDKWarning.
    update_warning: bool = True

    def __post_init__(self) -> None:
        validate_recv_window_ms(self.recv_window_ms)

    def __repr__(self) -> str:
        return (
            f"TransportConfig(api_url={url_for_error(self.api_url)!r}, "
            f"timeout={self.timeout!r}, "
            f"wire_format={self.wire_format!r}, recv_window_ms={self.recv_window_ms!r})"
        )


class TransportFactory:
    """Owns SDK HTTP clients and generated Connect-client construction."""

    def __init__(
        self,
        config: TransportConfig,
        *,
        credentials: ApiKeyCredentials | None = None,
    ) -> None:
        self.config = config
        self.credentials = credentials
        self.closed = False
        # Client-held secrets never reach an error's text (see _redact), until
        # aclose forgets them.
        secrets = url_secrets(config.api_url)
        if credentials is not None:
            secrets += [credentials.private_key.hex(), credentials.private_key[:32].hex()]
        self._release_secrets = register(*secrets)
        # Any URL under the API URL a transport error quotes prints with its
        # scheme, host and port only, until aclose.
        self._release_endpoint = register_endpoint(config.api_url)
        self._codec = codec_for_config(config)
        self._connect_http = _ConnectHTTPClient(update_warning=config.update_warning)
        # Builds the transport of a fresh connection; see fresh_public_client.
        self._new_http_transport: Callable[[], pyqwest.HTTPTransport] = _new_http_transport
        # The closed guard first, so a call on a closed client is neither signed
        # nor sent; then the cancellation interceptor, so no other interceptor
        # sees a cancellation as an error.
        self._public_interceptors: list[Any] = [
            _ClosedClientGuard(self),
            _CancellationUnaryInterceptor(),
            UserAgentUnaryInterceptor(),
        ]
        self._auth_interceptors: list[Any] = list(self._public_interceptors)
        if credentials is not None:
            self._auth_interceptors.append(
                ApiKeyAuthUnaryInterceptor(
                    credentials,
                    base_url=config.api_url,
                    codec_for=partial(codec_for_request, self._codec),
                    recv_window_ms=config.recv_window_ms,
                )
            )

    def __repr__(self) -> str:
        creds = "[REDACTED]" if self.credentials is not None else None
        return f"TransportFactory(config={self.config!r}, credentials={creds})"

    def _client_kwargs(self) -> dict:
        return {
            "timeout_ms": int(self.config.timeout * 1000),
            "read_max_bytes": MAX_CONNECT_RESPONSE_BYTES,
            # Signing hashes the protobuf/JSON body; gzip would break API-key auth.
            "send_compression": None,
            "http_client": self._connect_http,
        }

    def _new_client(self, client_cls: type, interceptors: list[Any], **overrides: Any) -> Any:
        """A generated client whose dry runs are sent as JSON, whatever the
        configured wire format (see ``codec_for_request``)."""

        def build(codec: Codec) -> Any:
            return client_cls(
                self.config.api_url,
                interceptors=interceptors,
                **{**self._client_kwargs(), **overrides, "codec": codec},
            )

        client = build(self._codec)
        execute = client.execute_unary

        async def execute_unary(*, request: Any, **kwargs: Any) -> Any:
            if not is_dry_run(request):
                return await execute(request=request, **kwargs)
            # A client's codec sets its content type, its body and how it reads
            # the answer, so a dry run goes through a client of its own.
            json_client = build(codec_for_request(self._codec, request))
            try:
                return await json_client.execute_unary(request=request, **kwargs)
            except ConnectError as exc:
                if _names_an_unknown_field(exc):
                    exc.dry_run_not_accepted = True  # type: ignore[attr-defined]
                raise

        client.execute_unary = execute_unary
        return client

    def create_public_client(self, client_cls: type):
        return self._new_client(client_cls, self._public_interceptors)

    @asynccontextmanager
    async def fresh_public_client(self, client_cls: type) -> AsyncIterator[Any]:
        """A public client on a connection pool of its own, closed on exit.

        Requests through it open a new connection, so a read retried through
        it can't queue behind a connection that dropped or stalled: an HTTP/2
        connection carries every request to the host, a stalled one included.
        """
        transport = self._new_http_transport()
        try:
            http = pyqwest.Client(transport)
            yield self._new_client(
                client_cls,
                self._public_interceptors,
                http_client=_ConnectHTTPClient(
                    http, signed=http, update_warning=self.config.update_warning
                ),
            )
        finally:
            await transport.aclose()

    def create_auth_client(self, client_cls: type):
        if self.credentials is None:
            raise PolyesterAuthError("This endpoint requires Polyester API-key credentials")
        return self._new_client(client_cls, self._auth_interceptors)

    def refuse_calls(self) -> None:
        """Refuse every call from now on with :class:`PolyesterError`; see ``aclose``."""
        self.closed = True

    async def aclose(self) -> None:
        """Close the transport. Every later call, on any client it made, raises
        :class:`PolyesterError` before it is signed or sent. Idempotent."""
        self.refuse_calls()
        self._release_secrets()
        self._release_endpoint()


def map_transport_error(exc: Exception) -> PolyesterTransportError:
    redact_exception_chain(exc)
    return PolyesterTransportError(str(exc))
