"""The orders codes that say "retry shortly" are retried only as the orders
service's own answer.

``BORROW_CAPACITY_UNAVAILABLE`` (351), ``INDEX_PRICE_STALE`` (356),
``LENDING_POOL_UNAVAILABLE`` (357) and ``CAPITAL_VIEW_UNAVAILABLE`` (360) are
retryable refusals of the orders and triggers services at any status. The
withdraw and internal transfer services define their own
``CAPITAL_VIEW_UNAVAILABLE``, retryable only at its own unavailable status, and
none of the others: the same name from them is read by their own contract. A
ConnectRPC answer with no typed detail names no service: its message naming
``CAPITAL_VIEW_UNAVAILABLE`` may be theirs, so it is not retried, while the
other three, which only the orders service names, and the generic shared codes
keep their reading.
"""

from __future__ import annotations

import pytest
from connectrpc.code import Code
from connectrpc.errors import ConnectError

from polyester._wire import map_connect_error
from polyester.errors import is_retryable_error, mutation_outcome_unknown
from tests.unit.test_typed_codes_are_definite import (
    MONEY_WRITES,
    _answer,
    _connect_error,
)

RETRY_SHORTLY = [
    "BORROW_CAPACITY_UNAVAILABLE",
    "INDEX_PRICE_STALE",
    "LENDING_POOL_UNAVAILABLE",
    "CAPITAL_VIEW_UNAVAILABLE",
]
OTHER_SERVICES = ["withdraw", "transfer"]


def _message_only(message: str, connect_code: Code = Code.RESOURCE_EXHAUSTED) -> BaseException:
    return map_connect_error(ConnectError(connect_code, message))


@pytest.mark.parametrize(
    "message", ["CAPITAL_VIEW_UNAVAILABLE", "ERROR_CODE_CAPITAL_VIEW_UNAVAILABLE"]
)
def test_a_message_only_code_another_service_names_is_not_retried(message: str) -> None:
    # Withdraw and transfer name their own CAPITAL_VIEW_UNAVAILABLE: a message
    # alone does not say it is the orders code.
    error = _message_only(message)
    assert not is_retryable_error(error), error
    assert not mutation_outcome_unknown(error), error


# (message, retried): readings a message-only answer keeps. The orders
# "retry shortly" codes no other service names, and the generic shared codes.
UNCHANGED = [
    ("BORROW_CAPACITY_UNAVAILABLE", True),
    ("INDEX_PRICE_STALE", True),
    ("LENDING_POOL_UNAVAILABLE", True),
    ("ACCOUNT_REPAIRING", True),
    ("RATE_LIMIT_EXCEEDED", True),
    ("SYSTEM_RATE_LIMITED", True),
    ("RATE_LIMITED", False),
    ("ERROR_CODE_RATE_LIMITED", False),
]


@pytest.mark.parametrize(("message", "retried"), UNCHANGED)
def test_other_message_only_codes_keep_their_reading(message: str, retried: bool) -> None:
    error = _message_only(message)
    assert is_retryable_error(error) is retried, error
    assert not mutation_outcome_unknown(error), error


@pytest.mark.parametrize("connect_code", [Code.ABORTED, Code.FAILED_PRECONDITION])
@pytest.mark.parametrize("service", OTHER_SERVICES)
def test_another_services_capital_view_code_is_read_by_its_own_contract(
    service: str, connect_code: Code
) -> None:
    error = _connect_error(service, "CAPITAL_VIEW_UNAVAILABLE", connect_code)
    assert not is_retryable_error(error), error
    # A withdrawal answered so may have been accepted by an earlier attempt.
    assert mutation_outcome_unknown(error) is (service == "withdraw"), error


@pytest.mark.parametrize("status", [400, 409, 429])
@pytest.mark.parametrize("name", RETRY_SHORTLY)
@pytest.mark.parametrize("service", OTHER_SERVICES)
async def test_another_services_rest_answer_is_not_read_as_an_orders_code(
    httpserver, service: str, name: str, status: int
) -> None:
    error = await _answer(
        httpserver,
        MONEY_WRITES[service],
        status,
        {"code": name, "status": status, "detail": "d"},
        content_type="application/problem+json",
    )
    assert not is_retryable_error(error), error


@pytest.mark.parametrize("service", ["orders", "triggers"])
@pytest.mark.parametrize("name", RETRY_SHORTLY)
def test_the_orders_and_triggers_services_still_retry_them(service: str, name: str) -> None:
    error = _connect_error(service, name, Code.FAILED_PRECONDITION)
    assert is_retryable_error(error), error
    assert not mutation_outcome_unknown(error), error
