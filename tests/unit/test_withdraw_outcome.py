"""A withdrawal or internal transfer answered with a code whose contract says to send the same
request again with the same idempotency key may have been accepted by an
earlier attempt: an unknown outcome over ConnectRPC and REST, never a refusal
and never a plain retry. The codes that settle a key stay final refusals."""

from __future__ import annotations

import pytest

from polyester.errors import (
    is_idempotency_key_abandoned,
    is_retryable_error,
    mutation_outcome_unknown,
)
from polyester.gen.chain.withdraw.v1 import withdraw_pb2
from polyester.gen.transfer.v1 import internal_transfer_pb2 as transfer_pb2
from tests.unit.test_typed_codes_are_definite import _answer, _connect_body

SERVICE = "chain.withdraw.v1.WithdrawService"
CREATES = [
    f"{SERVICE}/CreateTradingWithdraw",
    f"{SERVICE}/CreateWalletTradingWithdraw",
    f"{SERVICE}/CreateWalletTradingToFundingBatch",
]
TRANSFER = "transfer.v1.InternalTransferService/CreateInternalTransfer"
UNKNOWN = [
    ("CONFLICT", "aborted", 409),
    ("FUNDS_LOCK_CONFLICT", "aborted", 409),
    ("WITHDRAWAL_UNRESOLVED", "failed_precondition", 400),
    ("ACCOUNT_SHARD_UNAVAILABLE", "unavailable", 503),
    ("CAPITAL_VIEW_UNAVAILABLE", "unavailable", 503),
    ("FEE_UNAVAILABLE", "unavailable", 503),
    ("SUPPLY_UNAVAILABLE", "unavailable", 503),
    ("STEP_UP_UNAVAILABLE", "unavailable", 503),
    ("DESTINATION_VALIDATION_UNAVAILABLE", "unavailable", 503),
    ("SERVICE_UNAVAILABLE", "unavailable", 503),
]
FINAL = [
    ("WITHDRAWAL_NOT_ACCEPTED", "failed_precondition", 400),
    ("WITHDRAWAL_CAPACITY_EXCEEDED", "failed_precondition", 400),
    ("IDEMPOTENCY_CONFLICT", "already_exists", 409),
    ("AMOUNT_EXCEEDS_SUPPLY", "failed_precondition", 400),
]


def _body(module, shape: str, name: str, connect_code: str, status: int) -> dict:
    if shape == "rest":
        return {"code": name, "status": status, "detail": "d"}
    return _connect_body(
        module.ErrorDetail(code=module.ErrorCode.Value(f"ERROR_CODE_{name}")), connect_code
    )


@pytest.mark.parametrize("shape", ["rest", "connect"])
@pytest.mark.parametrize("procedure", CREATES)
@pytest.mark.parametrize("name,connect_code,status", UNKNOWN)
async def test_a_withdrawal_an_earlier_attempt_may_have_made_is_unknown(
    httpserver, name, connect_code, status, procedure, shape
) -> None:
    body = _body(withdraw_pb2, shape, name, connect_code, status)
    error = await _answer(httpserver, procedure, status, body)
    assert mutation_outcome_unknown(error), repr(error)
    assert not is_retryable_error(error), repr(error)
    assert str(getattr(error, "code", "")).removeprefix("ERROR_CODE_") == name


@pytest.mark.parametrize("shape", ["rest", "connect"])
@pytest.mark.parametrize("name,connect_code,status", FINAL)
async def test_a_withdrawal_refused_for_its_key_is_final(
    httpserver, name, connect_code, status, shape
) -> None:
    body = _body(withdraw_pb2, shape, name, connect_code, status)
    error = await _answer(httpserver, CREATES[0], status, body)
    assert not mutation_outcome_unknown(error), repr(error)
    assert not is_retryable_error(error), repr(error)
    assert str(getattr(error, "code", "")).removeprefix("ERROR_CODE_") == name


@pytest.mark.parametrize("shape", ["rest", "connect"])
@pytest.mark.parametrize(
    "name",
    [
        "SERVICE_UNAVAILABLE",
        "ACCOUNT_SHARD_UNAVAILABLE",
        "CAPITAL_VIEW_UNAVAILABLE",
        "STEP_UP_UNAVAILABLE",
    ],
)
async def test_a_transfer_an_earlier_attempt_may_have_made_is_unknown(
    httpserver, name, shape
) -> None:
    error = await _answer(
        httpserver, TRANSFER, 503, _body(transfer_pb2, shape, name, "unavailable", 503)
    )
    assert mutation_outcome_unknown(error), repr(error)
    assert not is_retryable_error(error), repr(error)
    assert str(getattr(error, "code", "")).removeprefix("ERROR_CODE_") == name


@pytest.mark.parametrize("shape", ["rest", "connect"])
@pytest.mark.parametrize(
    "connect_code,status",
    [("aborted", 409), ("failed_precondition", 400), ("unavailable", 503), ("internal", 500)],
)
@pytest.mark.parametrize(
    "procedure",
    [
        TRANSFER,
        "transfer.v1.InternalTransferService/BatchCreateInternalTransfers",
        "transfer.v1.DustConversionService/CreateDustConversion",
    ],
)
async def test_a_transfer_funds_lock_conflict_is_unknown(
    httpserver, procedure, connect_code, status, shape
) -> None:
    # The conflicting reservation may be the earlier attempt's own.
    body = _body(transfer_pb2, shape, "FUNDS_LOCK_CONFLICT", connect_code, status)
    error = await _answer(httpserver, procedure, status, body)
    assert mutation_outcome_unknown(error), repr(error)
    assert not is_retryable_error(error), repr(error)
    assert str(getattr(error, "code", "")).removeprefix("ERROR_CODE_") == "FUNDS_LOCK_CONFLICT"


@pytest.mark.parametrize("shape", ["rest", "connect"])
async def test_a_transfer_under_an_abandoned_key_is_final(httpserver, shape) -> None:
    body = _body(transfer_pb2, shape, "IDEMPOTENCY_KEY_ABANDONED", "failed_precondition", 400)
    error = await _answer(httpserver, TRANSFER, 400, body)
    assert is_idempotency_key_abandoned(error), repr(error)
    assert not mutation_outcome_unknown(error), repr(error)
    assert not is_retryable_error(error), repr(error)
