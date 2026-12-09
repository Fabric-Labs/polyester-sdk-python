"""A ConnectRPC error is read only from its own content type.

An error body is read as a ConnectRPC error only when its content type is
``application/json``, alone or with ``charset=utf-8``, exactly as written, as
connect-go and the Go and Rust SDKs read it. Any other JSON body, an
``application/problem+json`` one or ``application/json; charset=UTF-8``
included, is no ConnectRPC error, so a typed detail or a lowercase ConnectRPC
code in it proves nothing. Wherever the ConnectRPC error would decide, such an
answer is read by its HTTP status alone, as connect-go reads a body it cannot
decode: ``ERROR_CODE_BAD_PRICE`` in it is no refusal, an
``ORDER_CREATE_OUTCOME_UNKNOWN`` at 401 is a refused credential, and at 504 a
final order code leaves the outcome unknown like any 504.
"""

from __future__ import annotations

import base64
import json

import pytest

from polyester.errors import PolyesterApiError, is_retryable_error, mutation_outcome_unknown
from polyester.gen.orders.v1 import orders_pb2
from tests.unit.test_readable_error_bodies import _call

# Whether a read retries is checked here, not the runner's speed (see retry_clock).
pytestmark = pytest.mark.usefixtures("retry_clock")

CONNECT_CONTENT_TYPES = ["application/json", "application/json; charset=utf-8"]
OTHER_JSON_CONTENT_TYPES = [
    "application/problem+json",
    "application/json; charset=UTF-8",
    "Application/JSON",
    "application/json;charset=utf-8",
    "application/json; charset=utf-8; x=y",
    "text/json",
]
TYPED_CODES = ["BAD_PRICE", "ORDER_SEQUENCE_EXHAUSTED", "ORDER_CREATE_OUTCOME_UNKNOWN"]
STATUSES = [400, 401, 403, 404, 409, 429, 500, 501, 502, 503]


def _body(code: str, connect_code: str | None = None) -> str:
    detail = orders_pb2.ErrorDetail(code=orders_pb2.ErrorCode.Value(f"ERROR_CODE_{code}"))
    body: dict[str, object] = {
        "message": "m",
        "details": [
            {
                "type": "orders.v1.ErrorDetail",
                "value": base64.b64encode(detail.SerializeToString()).decode(),
            }
        ],
    }
    if connect_code is not None:
        body["code"] = connect_code
    return json.dumps(body)


def _reading(error: BaseException | None) -> tuple[object, ...]:
    return (
        type(error),
        getattr(error, "code", None),
        getattr(error, "status_code", None),
        is_retryable_error(error),
        mutation_outcome_unknown(error),
    )


@pytest.mark.parametrize("content_type", OTHER_JSON_CONTENT_TYPES)
@pytest.mark.parametrize("status", STATUSES)
@pytest.mark.parametrize("code", TYPED_CODES)
@pytest.mark.parametrize("connect_code", [None, "failed_precondition"])
async def test_a_typed_detail_outside_a_connect_error_reads_by_status_alone(
    content_type: str, status: int, code: str, connect_code: str | None
) -> None:
    error, calls = await _call("write", status, content_type, _body(code, connect_code))
    # Exactly as a body that is no ConnectRPC error reads.
    by_status, _ = await _call("write", status, "text/plain", "not a ConnectRPC error")
    assert _reading(error) == _reading(by_status), repr(error)
    assert f"ERROR_CODE_{code}" not in str(getattr(error, "code", None))
    assert calls == 1


@pytest.mark.parametrize("content_type", OTHER_JSON_CONTENT_TYPES)
async def test_a_final_order_code_outside_a_connect_error_leaves_a_504_unknown(
    content_type: str,
) -> None:
    error, calls = await _call("write", 504, content_type, _body("ORDER_SEQUENCE_EXHAUSTED"))
    by_status, _ = await _call("write", 504, "text/plain", "not a ConnectRPC error")
    assert _reading(error) == _reading(by_status), repr(error)
    assert mutation_outcome_unknown(error)
    assert calls == 1


@pytest.mark.parametrize("content_type", CONNECT_CONTENT_TYPES)
@pytest.mark.parametrize("status", [400, 409, 500])
@pytest.mark.parametrize("connect_code", [None, "failed_precondition"])
async def test_a_connect_error_still_reads_its_typed_code_control(
    content_type: str, status: int, connect_code: str | None
) -> None:
    error, calls = await _call("write", status, content_type, _body("BAD_PRICE", connect_code))
    assert type(error) is PolyesterApiError, repr(error)
    assert error.code == "ERROR_CODE_BAD_PRICE"
    assert not mutation_outcome_unknown(error)
    assert calls == 1


@pytest.mark.parametrize("content_type", CONNECT_CONTENT_TYPES)
async def test_a_connect_error_at_504_still_reads_a_final_order_code_control(
    content_type: str,
) -> None:
    error, calls = await _call("write", 504, content_type, _body("ORDER_SEQUENCE_EXHAUSTED"))
    assert getattr(error, "code", None) == "ERROR_CODE_ORDER_SEQUENCE_EXHAUSTED", repr(error)
    assert not mutation_outcome_unknown(error)
    assert calls == 1
