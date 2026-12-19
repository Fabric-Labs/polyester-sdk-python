"""The margin order codes 347 to 350 are final refusals, never retried.

Margin trading is not available yet: an order that sets ``allow_borrow`` is
refused with ``ERROR_CODE_ROLE_MARGIN_TRADE_DENY`` (347),
``ERROR_CODE_API_KEY_MARGIN_TRADE_DENY`` (348) or
``ERROR_CODE_POLICY_MARGIN_TRADE_DENY`` (349), answered permission denied
(REST 403), or ``ERROR_CODE_BORROW_NOT_AVAILABLE`` (350), answered failed
precondition (REST 400). Each read by its name over ConnectRPC and REST, as a
refusal that changed nothing and is not retried: sending the same order again
fails the same way.
"""

from __future__ import annotations

import pytest
from connectrpc.code import Code
from connectrpc.errors import ConnectError

from polyester._wire import map_connect_error
from polyester.errors import (
    PolyesterApiError,
    PolyesterAuthError,
    PolyesterServerError,
    is_retryable_error,
    mutation_outcome_unknown,
)
from polyester.gen.orders.v1 import orders_pb2
from tests.unit.test_typed_codes_are_definite import _answer

# number, name, Connect code, REST status
MARGIN_CODES = [
    (347, "ERROR_CODE_ROLE_MARGIN_TRADE_DENY", Code.PERMISSION_DENIED, 403),
    (348, "ERROR_CODE_API_KEY_MARGIN_TRADE_DENY", Code.PERMISSION_DENIED, 403),
    (349, "ERROR_CODE_POLICY_MARGIN_TRADE_DENY", Code.PERMISSION_DENIED, 403),
    (350, "ERROR_CODE_BORROW_NOT_AVAILABLE", Code.FAILED_PRECONDITION, 400),
]


def _assert_final(mapped: BaseException, name: str) -> None:
    # The permission codes read as PolyesterAuthError, as the other order
    # permission codes do, and 350 as PolyesterApiError.
    expected = PolyesterApiError if name.endswith("BORROW_NOT_AVAILABLE") else PolyesterAuthError
    assert isinstance(mapped, expected), mapped
    assert not isinstance(mapped, PolyesterServerError), mapped
    assert mapped.code == name
    assert not is_retryable_error(mapped)
    assert not mutation_outcome_unknown(mapped)


@pytest.mark.parametrize(("number", "name", "code", "status"), MARGIN_CODES)
def test_a_margin_code_over_connect_is_a_final_refusal(
    number: int, name: str, code: Code, status: int
) -> None:
    assert orders_pb2.ErrorCode.Name(number) == name
    detail = orders_pb2.ErrorDetail(code=number)  # type: ignore[arg-type]
    _assert_final(map_connect_error(ConnectError(code, "refused", details=[detail])), name)


@pytest.mark.parametrize(("number", "name", "code", "status"), MARGIN_CODES)
async def test_a_margin_code_over_rest_is_a_final_refusal(
    httpserver, number: int, name: str, code: Code, status: int
) -> None:
    rest_code = name.removeprefix("ERROR_CODE_")
    mapped = await _answer(
        httpserver,
        "orders.v1.OrdersService/CreateOrder",
        status,
        {"code": rest_code, "status": status, "detail": "margin trading is not available yet"},
        content_type="application/problem+json",
    )
    _assert_final(mapped, name)
