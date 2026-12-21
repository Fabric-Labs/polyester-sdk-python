"""``ERROR_CODE_CANCEL_ALL_AFTER_KEY_LIMIT_REACHED`` (342) is never retried.

Eight other API keys already arm the account's cancel-all-after timers, so
this key's timer was not armed. The answer is HTTP 429 (ConnectRPC
``resource_exhausted``), but backoff makes no room: only another key's disarm
or fire does. Sending the arm again returns the same answer until then.
"""

from __future__ import annotations

from connectrpc.code import Code
from connectrpc.errors import ConnectError

from polyester._wire import map_connect_error
from polyester.errors import PolyesterError, is_retryable_error, mutation_outcome_unknown
from polyester.gen.orders.v1 import orders_pb2
from tests.unit.test_typed_codes_are_definite import _answer

NAME = "ERROR_CODE_CANCEL_ALL_AFTER_KEY_LIMIT_REACHED"


def _assert_final(error: BaseException) -> None:
    assert isinstance(error, PolyesterError), error
    assert error.code == NAME
    assert not is_retryable_error(error), error
    assert not mutation_outcome_unknown(error), error


def test_the_key_limit_over_connect_is_not_retried() -> None:
    assert orders_pb2.ErrorCode.Value(NAME) == 342
    detail = orders_pb2.ErrorDetail(code=342)  # type: ignore[arg-type]
    _assert_final(map_connect_error(ConnectError(Code.RESOURCE_EXHAUSTED, "m", details=[detail])))


async def test_the_key_limit_over_rest_is_not_retried(httpserver) -> None:
    error = await _answer(
        httpserver,
        "orders.v1.OrdersService/CancelAllAfter",
        429,
        {"code": NAME.removeprefix("ERROR_CODE_"), "status": 429, "detail": "eight keys armed"},
        content_type="application/problem+json",
    )
    _assert_final(error)
