"""A redirect the SDK does not follow is a server error, whatever its body says.

A 3xx answer was not processed where the request was sent, so it proves
nothing about the request: it is a ``PolyesterServerError`` whose outcome is
unknown (``HTTP 302: redirect not followed``), as the Rust SDK reads it.
Nothing in its body is read: no ConnectRPC error, no REST problem code and no
typed detail. A redirect with a ``Location`` that answers a signed request is
still refused with ``PolyesterRedirectError``, except a 300, which no client
follows.
"""

from __future__ import annotations

import base64
import json

import pytest

from polyester.errors import (
    PolyesterRedirectError,
    PolyesterServerError,
    is_retryable_error,
    mutation_outcome_unknown,
)
from polyester.gen.orders.v1 import orders_pb2
from tests.unit.test_readable_error_bodies import _call

# Whether a read retries is checked here, not the runner's speed (see retry_clock).
pytestmark = pytest.mark.usefixtures("retry_clock")

_DETAIL = base64.b64encode(
    orders_pb2.ErrorDetail(code=orders_pb2.ERROR_CODE_BAD_PRICE).SerializeToString()
).decode()

# Bodies that would name a refusal, a code or an unknown outcome at any other
# status.
BODIES = {
    "rest-code": ("application/problem+json", json.dumps({"code": "BAD_PRICE", "detail": "d"})),
    "rest-code-json": ("application/json", json.dumps({"code": "BAD_PRICE", "detail": "d"})),
    "outcome-unknown": (
        "application/problem+json",
        json.dumps({"code": "ORDER_CREATE_OUTCOME_UNKNOWN", "detail": "d"}),
    ),
    "connect-code": ("application/json", json.dumps({"code": "invalid_argument", "message": "m"})),
    "typed-detail": (
        "application/json",
        json.dumps(
            {"message": "m", "details": [{"type": "orders.v1.ErrorDetail", "value": _DETAIL}]}
        ),
    ),
    "rate-limit": (
        "application/problem+json",
        json.dumps({"code": "RATE_LIMIT_EXCEEDED", "detail": "slow down"}),
    ),
    "text": ("text/plain", "moved"),
    "empty": ("application/json", ""),
}
REDIRECT_STATUSES = [300, 301, 302, 303, 305, 307, 308, 399]


@pytest.mark.parametrize("op", ["read", "write"])
@pytest.mark.parametrize("status", REDIRECT_STATUSES)
@pytest.mark.parametrize("shape", list(BODIES))
async def test_an_unfollowed_redirect_is_a_server_error_whatever_its_body(
    op: str, status: int, shape: str
) -> None:
    content_type, body = BODIES[shape]
    error, calls = await _call(op, status, content_type, body)
    assert type(error) is PolyesterServerError, repr(error)
    assert str(error) == f"HTTP {status}: redirect not followed"
    assert error.code is None
    assert error.status_code == status
    assert error.problem is None
    assert not is_retryable_error(error)
    assert mutation_outcome_unknown(error)
    assert calls == 1


@pytest.mark.parametrize("status", [301, 302, 303, 307, 308])
async def test_a_signed_redirect_with_a_location_is_still_refused_control(status: int) -> None:
    content_type, body = BODIES["rest-code"]
    error, calls = await _call(
        "write", status, content_type, body, headers={"Location": "https://example.com/x"}
    )
    assert type(error) is PolyesterRedirectError, repr(error)
    assert error.status_code == status
    assert calls == 1


# No client follows a 300, so a signed call's 300 names nothing to follow even
# with a Location: as in the Go SDK, it is a redirect not followed, not a
# refused redirect, and its Location is never read.
@pytest.mark.parametrize("op", ["read", "write"])
async def test_a_300_with_a_location_is_a_redirect_not_followed(op: str) -> None:
    content_type, body = BODIES["rest-code"]
    error, calls = await _call(
        op,
        300,
        content_type,
        body,
        headers={"Location": "https://elsewhere.example.com/x", "Retry-After": "5"},
    )
    assert type(error) is PolyesterServerError, repr(error)
    assert str(error) == "HTTP 300: redirect not followed"
    assert "elsewhere" not in repr(error)
    assert error.status_code == 300
    assert error.retry_after == 5
    assert error.problem is None
    assert not is_retryable_error(error)
    assert mutation_outcome_unknown(error)
    assert calls == 1
