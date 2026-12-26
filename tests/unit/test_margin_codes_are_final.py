"""The margin and liquidation order codes 347 to 361 change nothing, and only
those the contract says may pass later are retried.

Margin trading is not available yet. An order that sets ``allow_borrow`` is
refused by role, API key or sub-account policy (347 to 349, permission denied,
REST 403), or because the asset cannot be borrowed (350
``ASSET_NOT_BORROWABLE``), margin is not enabled (352) or the debt limit is
reached (353), each failed precondition (REST 400) and the same answer until
something else changes. An order that adds risk to a borrowing account is
refused for insufficient margin (355). An account being liquidated takes no
order or change (359) until the liquidation has ended. An order that would
borrow at an estimated APR above the highest the account accepts is refused
too (361). None of those is retried.

No borrow capacity right now (351, failed precondition, REST 400) may pass a
later retry, as may a margin check that cannot be made right now: a stale
index price (356), a lending pool that cannot be read (357) or a balance that
cannot be confirmed (360), each unavailable (REST 503). Each is read by its
name over ConnectRPC and REST, as a refusal that changed nothing.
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

# number, name, Connect code, REST status, retryable
MARGIN_CODES = [
    (347, "ERROR_CODE_ROLE_MARGIN_TRADE_DENY", Code.PERMISSION_DENIED, 403, False),
    (348, "ERROR_CODE_API_KEY_MARGIN_TRADE_DENY", Code.PERMISSION_DENIED, 403, False),
    (349, "ERROR_CODE_POLICY_MARGIN_TRADE_DENY", Code.PERMISSION_DENIED, 403, False),
    (350, "ERROR_CODE_ASSET_NOT_BORROWABLE", Code.FAILED_PRECONDITION, 400, False),
    (351, "ERROR_CODE_BORROW_CAPACITY_UNAVAILABLE", Code.FAILED_PRECONDITION, 400, True),
    (352, "ERROR_CODE_ACCOUNT_MARGIN_NOT_ENABLED", Code.FAILED_PRECONDITION, 400, False),
    (353, "ERROR_CODE_ACCOUNT_DEBT_LIMIT_REACHED", Code.FAILED_PRECONDITION, 400, False),
    (355, "ERROR_CODE_INSUFFICIENT_MARGIN", Code.FAILED_PRECONDITION, 400, False),
    (356, "ERROR_CODE_INDEX_PRICE_STALE", Code.UNAVAILABLE, 503, True),
    (357, "ERROR_CODE_LENDING_POOL_UNAVAILABLE", Code.UNAVAILABLE, 503, True),
    (359, "ERROR_CODE_ACCOUNT_LIQUIDATING", Code.FAILED_PRECONDITION, 400, False),
    (360, "ERROR_CODE_CAPITAL_VIEW_UNAVAILABLE", Code.UNAVAILABLE, 503, True),
    (361, "ERROR_CODE_BORROW_APR_ABOVE_LIMIT", Code.FAILED_PRECONDITION, 400, False),
]
WRITES = ["orders.v1.OrdersService/CreateOrder", "triggers.v1.TriggersService/CreateTrigger"]


def _assert_refusal(mapped: BaseException, name: str, status: int, retryable: bool) -> None:
    # The permission codes read as PolyesterAuthError, as the other order
    # permission codes do; an unavailable one as PolyesterServerError; the
    # rest as PolyesterApiError.
    if status == 403:
        assert isinstance(mapped, PolyesterAuthError), mapped
    elif status == 503:
        assert isinstance(mapped, PolyesterServerError), mapped
    else:
        assert isinstance(mapped, PolyesterApiError), mapped
        assert not isinstance(mapped, PolyesterServerError), mapped
    assert mapped.code == name
    assert is_retryable_error(mapped) is retryable, mapped
    assert not mutation_outcome_unknown(mapped), mapped


@pytest.mark.parametrize(("number", "name", "code", "status", "retryable"), MARGIN_CODES)
def test_a_margin_code_over_connect_is_a_refusal(
    number: int, name: str, code: Code, status: int, retryable: bool
) -> None:
    assert orders_pb2.ErrorCode.Name(number) == name
    detail = orders_pb2.ErrorDetail(code=number)  # type: ignore[arg-type]
    mapped = map_connect_error(ConnectError(code, "refused", details=[detail]))
    _assert_refusal(mapped, name, status, retryable)


@pytest.mark.parametrize("procedure", WRITES)
@pytest.mark.parametrize(("number", "name", "code", "status", "retryable"), MARGIN_CODES)
async def test_a_margin_code_over_rest_is_a_refusal(
    httpserver, procedure: str, number: int, name: str, code: Code, status: int, retryable: bool
) -> None:
    rest_code = name.removeprefix("ERROR_CODE_")
    mapped = await _answer(
        httpserver,
        procedure,
        status,
        {"code": rest_code, "status": status, "detail": "refused"},
        content_type="application/problem+json",
    )
    _assert_refusal(mapped, name, status, retryable)


# "Retry shortly" names no status: a margin check that cannot be made right
# now is retryable answered failed precondition as well as unavailable, as
# 351 is at its own failed precondition.
RETRY_SHORTLY = [
    (356, "ERROR_CODE_INDEX_PRICE_STALE"),
    (357, "ERROR_CODE_LENDING_POOL_UNAVAILABLE"),
    (360, "ERROR_CODE_CAPITAL_VIEW_UNAVAILABLE"),
]


@pytest.mark.parametrize("code", [Code.FAILED_PRECONDITION, Code.UNAVAILABLE])
@pytest.mark.parametrize(("number", "name"), RETRY_SHORTLY)
def test_a_retry_shortly_code_over_connect_is_retryable_at_any_status(
    number: int, name: str, code: Code
) -> None:
    detail = orders_pb2.ErrorDetail(code=number)  # type: ignore[arg-type]
    mapped = map_connect_error(ConnectError(code, "refused", details=[detail]))
    assert mapped.code == name
    assert is_retryable_error(mapped), mapped
    assert not mutation_outcome_unknown(mapped), mapped


@pytest.mark.parametrize("procedure", WRITES)
@pytest.mark.parametrize("status", [400, 503])
@pytest.mark.parametrize(("number", "name"), RETRY_SHORTLY)
async def test_a_retry_shortly_code_over_rest_is_retryable_at_any_status(
    httpserver, procedure: str, status: int, number: int, name: str
) -> None:
    mapped = await _answer(
        httpserver,
        procedure,
        status,
        {"code": name.removeprefix("ERROR_CODE_"), "status": status, "detail": "retry shortly"},
        content_type="application/problem+json",
    )
    assert mapped.code == name
    assert is_retryable_error(mapped), mapped
    assert not mutation_outcome_unknown(mapped), mapped
