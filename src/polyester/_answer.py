"""An HTTP answer's metadata on the errors made from it.

Every error that comes from an HTTP answer carries the answer's own status and
the delay it asked for (``status_code``, ``retry_after``); an error with no
answer behind it carries neither.
"""

from __future__ import annotations

import time
from datetime import UTC
from email.utils import parsedate_to_datetime
from math import isfinite
from typing import Any

from polyester._problem import HTTPProblem, decode_http_problem, loads_bounded
from polyester.errors import PolyesterError, PolyesterRealtimeError

# Indirection so tests can drive the wall clock a ``Retry-After`` date is read
# against.
_now = time.time


def retry_after_from_headers(headers: Any) -> float | None:
    """The delay in seconds an answer's headers ask for: a numeric
    ``Retry-After``, then ``Retry-After-Ms``, then ``Grpc-Retry-Pushback-Ms``,
    then a ``Retry-After`` HTTP-date; ``None`` without one.

    ``Retry-After`` is delta-seconds or an HTTP-date (RFC 9110 section 10.2.3).
    A date asks for the time from when the SDK reads the answer until that
    date, and ``0`` once it has passed. It comes last because it depends on
    this machine's clock agreeing with the server's; the other headers do not.
    A header that is none of these is ignored, as if absent.
    """
    for header, divisor in (
        ("retry-after", 1),
        ("retry-after-ms", 1000),
        ("grpc-retry-pushback-ms", 1000),
    ):
        try:
            value = float(headers.get(header)) / divisor
        except (ValueError, TypeError):
            continue
        if isfinite(value) and value >= 0:
            return value
    return _delay_until_http_date(headers.get("retry-after"))


def _delay_until_http_date(value: Any) -> float | None:
    """Seconds from now until the HTTP-date ``value``, ``0`` for a date now or
    past; ``None`` when ``value`` is no date (or absent)."""
    if value is None:
        return None
    try:
        when = parsedate_to_datetime(value)
    except (ValueError, TypeError, IndexError):
        return None
    # An HTTP-date is always GMT; a date without a zone means the same.
    seconds = when.timestamp() if when.tzinfo else when.replace(tzinfo=UTC).timestamp()
    return max(0.0, seconds - _now())


def attach_answer(error: BaseException, status: int, headers: Any) -> BaseException:
    """``error`` carrying the answer it came from: the answer's own status, and
    its delay unless the error already holds one."""
    if isinstance(error, PolyesterError):
        error.status_code = status
        if error.retry_after is None:
            error.retry_after = retry_after_from_headers(headers)
    return error


def refused_upgrade(exc: BaseException, message: str) -> PolyesterRealtimeError | None:
    """A refused WebSocket upgrade as a realtime error carrying its answer, or
    ``None`` when ``exc`` is no refused upgrade (no answer at all, say)."""
    from websockets.exceptions import InvalidStatus

    if not isinstance(exc, InvalidStatus):
        return None
    response = exc.response
    # The API answers a refused upgrade with a problem body naming its code
    # (``TOO_MANY_SESSIONS_API_KEY``, ``METHOD_NOT_ALLOWED``, ...), as for a
    # REST refusal; an answer without one keeps only its status.
    problem = _problem_of(response.body, response.status_code)
    error = PolyesterRealtimeError(message, code=problem.code if problem else None)
    error.problem = problem
    error.__cause__ = exc
    attach_answer(error, response.status_code, response.headers)
    return error


def _problem_of(body: object, status: int) -> HTTPProblem | None:
    if not isinstance(body, bytes | bytearray) or not body:
        return None
    try:
        # Bounded, so an integer too long to convert costs the body nothing.
        payload = loads_bounded(bytes(body))
    except ValueError:
        return None
    return decode_http_problem(payload, status)
