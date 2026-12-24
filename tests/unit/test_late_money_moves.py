"""A withdrawal or an internal transfer whose time limit passed before it was
committed moved no funds in this attempt: a refusal to send again with the same
request and idempotency key, over ConnectRPC (``deadline_exceeded``, HTTP 504)
and REST (HTTP 503) alike. Any other HTTP 504 stays an unknown outcome."""

from __future__ import annotations

import base64

import pytest

from polyester.errors import (
    REQUEST_DEADLINE_EXCEEDED,
    PolyesterApiError,
    is_request_deadline_exceeded,
    is_retryable_error,
    mutation_outcome_unknown,
)
from polyester.gen.chain.withdraw.v1 import withdraw_pb2
from polyester.gen.transfer.v1 import internal_transfer_pb2 as transfer_pb2
from tests.unit.test_typed_codes_are_definite import _answer

WITHDRAW = "chain.withdraw.v1.WithdrawService/CreateTradingWithdraw"
MESSAGE = "request time limit passed; send the request again"
LATE = [
    (WITHDRAW, withdraw_pb2),
    ("chain.withdraw.v1.AutoWithdrawService/SetAutoWithdrawRule", withdraw_pb2),
    ("transfer.v1.InternalTransferService/CreateInternalTransfer", transfer_pb2),
    ("transfer.v1.DustConversionService/CreateDustConversion", transfer_pb2),
]


def _body(detail, message: str = MESSAGE) -> dict:
    return {
        "code": "deadline_exceeded",
        "message": message,
        "details": [
            {
                "type": detail.DESCRIPTOR.full_name,
                "value": base64.b64encode(detail.SerializeToString()).decode(),
            }
        ],
    }


@pytest.mark.parametrize("procedure,module", LATE)
@pytest.mark.parametrize("shape", ["rest", "connect"])
async def test_a_late_money_move_is_sent_again_with_the_same_request(
    httpserver, procedure, module, shape
) -> None:
    if shape == "rest":
        status = 503
        body = {"code": "REQUEST_DEADLINE_EXCEEDED", "status": 503, "detail": MESSAGE}
    else:
        status = 504
        code = module.ErrorCode.Value(REQUEST_DEADLINE_EXCEEDED)
        body = _body(module.ErrorDetail(code=code))
    error = await _answer(httpserver, procedure, status, body)
    assert isinstance(error, PolyesterApiError), repr(error)
    assert (error.code, str(error), error.status_code) == (
        REQUEST_DEADLINE_EXCEEDED,
        MESSAGE,
        status,
    )
    assert is_request_deadline_exceeded(error)
    assert is_retryable_error(error)
    assert not mutation_outcome_unknown(error)


@pytest.mark.parametrize(
    "body",
    [
        {"code": "deadline_exceeded", "message": "REQUEST_DEADLINE_EXCEEDED"},
        {"code": "REQUEST_DEADLINE_EXCEEDED", "status": 504, "detail": "d"},
        _body(withdraw_pb2.ErrorDetail(code=withdraw_pb2.ERROR_CODE_INSUFFICIENT_FUNDS)),
        _body(withdraw_pb2.ErrorDetail(code=9999)),  # type: ignore[arg-type]
        _body(
            withdraw_pb2.ErrorDetail(code=withdraw_pb2.ERROR_CODE_REQUEST_DEADLINE_EXCEEDED),
            "ORDER_CREATE_OUTCOME_UNKNOWN",
        ),
    ],
    ids=["no detail", "problem", "another code", "a newer code", "an unknown outcome"],
)
async def test_any_other_504_stays_an_unknown_outcome(httpserver, body) -> None:
    error = await _answer(httpserver, WITHDRAW, 504, body)
    assert mutation_outcome_unknown(error), repr(error)
    assert not is_retryable_error(error)
