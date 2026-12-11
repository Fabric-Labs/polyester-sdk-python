"""Which error bodies are read, by their content type.

An error body is read only when its content type, in any case, starts with
``application/json`` or ``application/problem+json``, as the Go and Rust SDKs
read it. Any other one, ``text/json`` or ``application/vnd.x+json`` included,
is read by its HTTP status alone, as a plain-text body is, so a REST problem
code in it is no refusal. A 504's body is read whatever its content type: an
outcome-unknown code in it, a REST problem's or a typed detail's, still names
the outcome the 504 leaves unknown.
"""

from __future__ import annotations

import base64
import json

import pytest

from polyester.errors import (
    PolyesterApiError,
    PolyesterServerError,
    is_retryable_error,
    mutation_outcome_unknown,
)
from polyester.gen.orders.v1 import orders_pb2
from tests.unit.test_readable_error_bodies import _call

# Whether a read retries is checked here, not the runner's speed (see retry_clock).
pytestmark = pytest.mark.usefixtures("retry_clock")

REST_CODE = json.dumps({"code": "BAD_PRICE", "detail": "d"})
READ_CONTENT_TYPES = [
    "application/json",
    "Application/JSON; charset=UTF-8",
    "application/problem+json",
    "APPLICATION/PROBLEM+JSON",
]
UNREAD_CONTENT_TYPES = [
    "text/json",
    "application/vnd.x+json",
    "text/plain; profile=json",
    "application/x-json",
]
OUTCOME_UNKNOWN = "ORDER_CREATE_OUTCOME_UNKNOWN"
OTHER_CONTENT_TYPES = ["text/plain", "text/html", "application/octet-stream", "text/json"]


def _reading(error: BaseException | None) -> tuple[object, ...]:
    return (
        type(error),
        getattr(error, "code", None),
        getattr(error, "status_code", None),
        is_retryable_error(error),
        mutation_outcome_unknown(error),
    )


def _typed_outcome_body() -> str:
    detail = orders_pb2.ErrorDetail(
        code=orders_pb2.ErrorCode.Value(f"ERROR_CODE_{OUTCOME_UNKNOWN}")
    )
    value = base64.b64encode(detail.SerializeToString()).decode()
    return json.dumps(
        {
            "code": "unavailable",
            "message": "m",
            "details": [{"type": "orders.v1.ErrorDetail", "value": value}],
        }
    )


@pytest.mark.parametrize("content_type", UNREAD_CONTENT_TYPES)
@pytest.mark.parametrize("status", [400, 409, 422])
async def test_a_rest_code_outside_a_json_content_type_reads_by_status(
    content_type: str, status: int
) -> None:
    error, calls = await _call("write", status, content_type, REST_CODE)
    by_status, _ = await _call("write", status, "text/plain", "not JSON")
    assert _reading(error) == _reading(by_status), repr(error)
    assert calls == 1


@pytest.mark.parametrize("content_type", READ_CONTENT_TYPES)
@pytest.mark.parametrize("status", [400, 409, 422])
async def test_a_rest_code_in_a_json_content_type_is_read_control(
    content_type: str, status: int
) -> None:
    error, calls = await _call("write", status, content_type, REST_CODE)
    assert type(error) is PolyesterApiError, repr(error)
    assert error.code == "ERROR_CODE_BAD_PRICE"
    assert calls == 1


@pytest.mark.parametrize("content_type", [*OTHER_CONTENT_TYPES, None])
@pytest.mark.parametrize(
    "body",
    [json.dumps({"code": OUTCOME_UNKNOWN, "detail": "d"}), _typed_outcome_body()],
    ids=["rest-code", "typed-detail"],
)
async def test_a_504_body_is_read_whatever_its_content_type(
    content_type: str | None, body: str
) -> None:
    error, calls = await _call("write", 504, content_type or "", body)
    # Exactly as the same body reads as a problem.
    as_problem, _ = await _call("write", 504, "application/problem+json", body)
    assert _reading(error) == _reading(as_problem), repr(error)
    assert getattr(error, "code", None) == f"ERROR_CODE_{OUTCOME_UNKNOWN}"
    assert mutation_outcome_unknown(error)
    assert calls == 1


@pytest.mark.parametrize("content_type", OTHER_CONTENT_TYPES)
@pytest.mark.parametrize(
    ("code", "unknown"),
    [("ORDER_SEQUENCE_EXHAUSTED", False), ("BAD_PRICE", True)],
    ids=["final-order-code", "other-rest-code"],
)
async def test_any_code_in_a_504_body_reads_whatever_its_content_type(
    content_type: str, code: str, unknown: bool
) -> None:
    # Read exactly as an application/problem+json 504: a final order code is
    # the refusal it is, its outcome known; another code is kept, with the
    # body's message, and the outcome stays unknown.
    body = json.dumps({"code": code, "detail": "d"})
    error, calls = await _call("write", 504, content_type, body)
    as_problem, _ = await _call("write", 504, "application/problem+json", body)
    assert _reading(error) == _reading(as_problem), repr(error)
    assert (type(error), getattr(error, "code", None), str(error)) == (
        PolyesterServerError,
        code,
        "d",
    )
    assert mutation_outcome_unknown(error) is unknown
    assert not is_retryable_error(error)
    assert calls == 1


@pytest.mark.parametrize("content_type", OTHER_CONTENT_TYPES)
async def test_a_504_body_that_is_not_json_stays_a_plain_504_control(content_type: str) -> None:
    error, calls = await _call("write", 504, content_type, "Gateway Timeout")
    assert getattr(error, "code", None) is None, repr(error)
    assert mutation_outcome_unknown(error)
    assert calls == 1
