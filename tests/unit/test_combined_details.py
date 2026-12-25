"""An answer that carries several typed details is read over all of them: an
unknown outcome when any detail is another service's or reads unknown, a refusal
when any refuses and none is unknown, and a retry only when every one says so.
Their order, the HTTP status and the message never change that."""

from __future__ import annotations

from itertools import permutations, product

import pytest
from connectrpc.code import Code
from connectrpc.errors import ConnectError
from google.protobuf.any_pb2 import Any
from google.protobuf.message import Message

import polyester.gen.lending.v1.lending_service_connect  # noqa: F401  (registers the service)
from polyester._wire import map_connect_error
from polyester.errors import (
    PolyesterAuthError,
    auth_error_code,
    is_batch_request_hash_mismatch,
    is_destination_swap_deposit_address,
    is_idempotency_key_abandoned,
    is_not_found,
    is_order_already_terminal,
    is_request_deadline_exceeded,
    is_request_timestamp_ahead,
    is_request_too_large,
    is_retryable_error,
    is_route_suspended,
    is_session_required,
    is_trigger_already_ended,
    mutation_outcome_unknown,
)
from polyester.gen.auth.v1 import auth_pb2 as auth
from polyester.gen.chain.lifecycle.v1 import lifecycle_read_pb2 as lifecycle
from polyester.gen.chain.withdraw.v1 import withdraw_pb2 as withdraw
from polyester.gen.claims.v1 import claims_pb2 as claims
from polyester.gen.integrators.v1 import integrators_pb2 as integrators
from polyester.gen.ledger.read.v1 import ledger_read_pb2 as ledger
from polyester.gen.lending.v1 import lending_pb2 as lending
from polyester.gen.marketdata.v1 import marketdata_pb2 as marketdata
from polyester.gen.orders.v1 import orders_pb2 as orders
from polyester.gen.polyester.ratelimit.v1 import types_pb2 as ratelimit
from polyester.gen.swap.v1 import swap_pb2 as swap
from polyester.gen.transfer.v1 import internal_transfer_pb2 as transfer
from tests.unit.test_typed_codes_are_definite import _answer, _connect_body

CREATE = "orders.v1.OrdersService/CreateOrder"
CANCEL = "orders.v1.OrdersService/CancelOrder"
MODIFY = "orders.v1.OrdersService/ModifyOrder"
TRIGGER = "triggers.v1.TriggersService/CreateTrigger"
WITHDRAW = "chain.withdraw.v1.WithdrawService/CreateTradingWithdraw"
TRANSFER = "transfer.v1.InternalTransferService/CreateInternalTransfer"
SUPPLY = "lending.v1.LendingService/Supply"
SWAP = "swap.v1.SwapService/CreateSwap"
ORDER_WRITES = [CREATE, CANCEL, MODIFY, TRIGGER]
BATCH = "orders.v1.OrdersService/BatchCreateOrders"

LIMIT = ratelimit.RateLimitDetail(retry_after_ms=1500)
UNDECIDED = ratelimit.RateLimitDetail(reason=ratelimit.AUTHORITY_UNAVAILABLE)
LATE_TRANSFER = transfer.ErrorDetail(code=transfer.ERROR_CODE_REQUEST_DEADLINE_EXCEEDED)
LATE_WITHDRAWAL = withdraw.ErrorDetail(code=withdraw.ERROR_CODE_REQUEST_DEADLINE_EXCEEDED)
LATE_SWAP = swap.ErrorDetail(code=swap.REQUEST_DEADLINE_EXCEEDED)
ABANDONED = transfer.ErrorDetail(code=transfer.ERROR_CODE_IDEMPOTENCY_KEY_ABANDONED)
UNRESOLVED = withdraw.ErrorDetail(code=withdraw.ERROR_CODE_WITHDRAWAL_UNRESOLVED)
BACKLOGGED = orders.ErrorDetail(code=orders.ERROR_CODE_PAIR_BACKLOGGED)
NO_FUNDS = orders.ErrorDetail(code=orders.ERROR_CODE_INSUFFICIENT_FUNDS)
FINAL = orders.ErrorDetail(code=orders.ERROR_CODE_ORDER_SEQUENCE_EXHAUSTED)
LEDGER_DOWN = ledger.ErrorDetail(code=ledger.ERROR_CODE_UPSTREAM_ERROR)
LENT_UNKNOWN = lending.ErrorDetail(code=lending.OUTCOME_UNKNOWN)
BAND_STALE = marketdata.ErrorDetail(code=marketdata.PRICE_BAND_STALE)
AUCTION_STALE = marketdata.ErrorDetail(code=marketdata.AUCTION_STALE)
INTEGRATOR = integrators.IntegratorErrorDetail(code=integrators.INTEGRATOR_NOT_ACTIVE)
UNAVAILABLE = ("unavailable", 503)
REFUSED = ("failed_precondition", 400)
LATE = ("deadline_exceeded", 504)

HELPERS = [
    is_batch_request_hash_mismatch,
    is_destination_swap_deposit_address,
    is_idempotency_key_abandoned,
    is_not_found,
    is_order_already_terminal,
    is_request_deadline_exceeded,
    is_request_timestamp_ahead,
    is_request_too_large,
    is_route_suspended,
    is_session_required,
    is_trigger_already_ended,
]


def _code(detail: Message) -> str:
    field = detail.DESCRIPTOR.fields_by_name["code"]
    return str(field.enum_type.values_by_number[detail.code].name)  # type: ignore[attr-defined,union-attr]


def _assert_unknown(error: BaseException) -> None:
    assert mutation_outcome_unknown(error), repr(error)
    assert not is_retryable_error(error), repr(error)
    assert not isinstance(error, PolyesterAuthError), repr(error)
    assert [helper.__name__ for helper in HELPERS if helper(error)] == []
    assert auth_error_code(error) is None


async def _each_order(httpserver, procedure, answer, details, message="refused"):
    connect_code, status = answer
    for sent in permutations(details):
        body = {
            "code": connect_code,
            "message": message,
            "details": [_connect_body(detail, connect_code)["details"][0] for detail in sent],
        }
        yield await _answer(httpserver, procedure, status, body)
        httpserver.clear()


UNKNOWN_CASES = [
    # An HTTP 504 whose details another service answered.
    *(
        (call, LATE, (LIMIT, late), "refused")
        for call in ORDER_WRITES
        for late in (LATE_TRANSFER, LATE_WITHDRAWAL)
    ),
    (WITHDRAW, LATE, (LATE_WITHDRAWAL, LATE_SWAP), "refused"),
    (TRANSFER, LATE, (LATE_TRANSFER, LATE_SWAP), "refused"),
    (CREATE, UNAVAILABLE, (BACKLOGGED, LATE_SWAP), "refused"),
    (TRANSFER, REFUSED, (ABANDONED, UNRESOLVED), "refused"),
    # A message never overrides another service's detail.
    *(
        (call, UNAVAILABLE, (LEDGER_DOWN,), "TIMESTAMP_SKEW")
        for call in [*ORDER_WRITES, WITHDRAW, TRANSFER]
    ),
    (CREATE, UNAVAILABLE, (LEDGER_DOWN,), "PAIR_BACKLOGGED"),
    # A rate limiter that could not decide, whatever refuses beside it.
    (CREATE, UNAVAILABLE, (BACKLOGGED, UNDECIDED), "refused"),
    (CREATE, REFUSED, (NO_FUNDS, UNDECIDED), "refused"),
    (CREATE, ("resource_exhausted", 429), (FINAL, UNDECIDED), "refused"),
    (CREATE, ("resource_exhausted", 429), (LIMIT, UNDECIDED), "refused"),
    # Lending's own unknown outcome, on its call and on another.
    (CREATE, UNAVAILABLE, (BACKLOGGED, LENT_UNKNOWN), "refused"),
    (CREATE, REFUSED, (NO_FUNDS, LENT_UNKNOWN), "refused"),
    (SUPPLY, ("resource_exhausted", 429), (LIMIT, LENT_UNKNOWN), "refused"),
    (
        SUPPLY,
        REFUSED,
        (lending.ErrorDetail(code=lending.INSUFFICIENT_FUNDS), LENT_UNKNOWN),
        "refused",
    ),
    # Orders answer an integrator refusal with an orders code: the integrator
    # services' own detail is another service's.
    *((call, REFUSED, (INTEGRATOR,), "refused") for call in [CREATE, MODIFY, BATCH, TRIGGER]),
    (CREATE, REFUSED, (NO_FUNDS, INTEGRATOR), "refused"),
    # A market data code that says to read again refuses no credentials.
    *(
        (call, answer, (stale,), "refused")
        for call in [CREATE, "marketdata.v1.MarketDataService/GetTrades"]
        for answer in [("unauthenticated", 401), ("permission_denied", 403)]
        for stale in (BAND_STALE, AUCTION_STALE)
    ),
    ("marketdata.v1.MarketDataService/GetPriceBand", ("permission_denied", 403), (BAND_STALE,), ""),
    # An authentication refusal beside another service's detail.
    (
        CREATE,
        ("unauthenticated", 401),
        (auth.AuthErrorDetail(code=auth.AUTH_SESSION_KIND_NOT_ALLOWED), LEDGER_DOWN),
        "refused",
    ),
]


@pytest.mark.parametrize("procedure,answer,details,message", UNKNOWN_CASES)
async def test_a_detail_that_is_unknown_or_foreign_decides(
    httpserver, procedure, answer, details, message
) -> None:
    codes = set()
    async for error in _each_order(httpserver, procedure, answer, details, message):
        _assert_unknown(error)
        codes.add((type(error), getattr(error, "code", None)))
    # The same error, in any order.
    assert len(codes) == 1


@pytest.mark.parametrize("procedure", [CREATE, TRIGGER, WITHDRAW, TRANSFER])
@pytest.mark.parametrize(
    "answer", [("unimplemented", 501), LATE, ("unavailable", 504), REFUSED, UNAVAILABLE]
)
@pytest.mark.parametrize("detail", [BAND_STALE, LEDGER_DOWN, LATE_SWAP, INTEGRATOR, LENT_UNKNOWN])
async def test_another_services_detail_keeps_its_code_at_every_status(
    httpserver, procedure, answer, detail
) -> None:
    async for error in _each_order(httpserver, procedure, answer, (detail,)):
        _assert_unknown(error)
        assert error.code == _code(detail), repr(error)  # type: ignore[attr-defined]


async def test_every_detail_that_says_retry_is_a_retry(httpserver) -> None:
    for procedure, answer, details in (
        (CREATE, UNAVAILABLE, (BACKLOGGED, LIMIT)),
        (WITHDRAW, LATE, (LATE_WITHDRAWAL, LIMIT)),
        (TRANSFER, LATE, (LATE_TRANSFER, LIMIT)),
    ):
        async for error in _each_order(httpserver, procedure, answer, details):
            assert is_retryable_error(error), repr(error)
            assert not mutation_outcome_unknown(error), repr(error)
            assert error.retry_after == 1.5  # type: ignore[attr-defined]


async def test_a_refusal_stands_beside_a_retry(httpserver) -> None:
    for answer in (REFUSED, ("resource_exhausted", 429)):
        async for error in _each_order(httpserver, CREATE, answer, (NO_FUNDS, LIMIT)):
            assert not is_retryable_error(error), repr(error)
            assert not mutation_outcome_unknown(error), repr(error)
            assert error.code == "ERROR_CODE_INSUFFICIENT_FUNDS"  # type: ignore[attr-defined]


async def test_a_retry_beside_a_detail_that_says_nothing_is_not_one(httpserver) -> None:
    silent = orders.ErrorDetail()
    async for error in _each_order(httpserver, CREATE, UNAVAILABLE, (LIMIT, silent)):
        assert not is_retryable_error(error), repr(error)
        assert mutation_outcome_unknown(error), repr(error)


ANY_STATUS = [
    ("invalid_argument", 400),
    REFUSED,
    ("unauthenticated", 401),
    ("permission_denied", 403),
    ("not_found", 404),
    ("aborted", 409),
    ("resource_exhausted", 429),
    ("internal", 500),
    ("unimplemented", 501),
    UNAVAILABLE,
    LATE,
    ("unavailable", 504),
]


@pytest.mark.parametrize("answer", ANY_STATUS)
@pytest.mark.parametrize(
    "procedure,detail", [(WITHDRAW, LATE_WITHDRAWAL), (TRANSFER, LATE_TRANSFER)]
)
async def test_a_late_withdrawal_or_transfer_is_retryable_at_every_status(
    httpserver, procedure, detail, answer
) -> None:
    """This attempt moved nothing, whatever status says so: send the same
    request again with the same key."""
    async for error in _each_order(httpserver, procedure, answer, (detail,)):
        assert is_retryable_error(error), repr(error)
        assert not mutation_outcome_unknown(error), repr(error)
        assert is_request_deadline_exceeded(error), repr(error)


@pytest.mark.parametrize("procedure", [*ORDER_WRITES, WITHDRAW, TRANSFER])
async def test_a_used_up_quota_beside_another_services_detail_is_unknown(
    httpserver, procedure
) -> None:
    """The answer contradicts itself: a quota refusal alone is retryable, but
    another service's detail says the answer may not be this call's. Unknown is
    the safe reading."""
    quota = ratelimit.RateLimitDetail(reason=ratelimit.QUOTA_EXCEEDED, retry_after_ms=1500)
    answer = ("resource_exhausted", 429)
    async for error in _each_order(httpserver, procedure, answer, (quota,)):
        assert is_retryable_error(error), repr(error)
    async for error in _each_order(httpserver, procedure, answer, (quota, LEDGER_DOWN)):
        _assert_unknown(error)


@pytest.mark.parametrize(
    "procedure,answer,detail,helper",
    [
        (WITHDRAW, LATE, LATE_WITHDRAWAL, is_request_deadline_exceeded),
        (TRANSFER, LATE, LATE_TRANSFER, is_request_deadline_exceeded),
        (TRANSFER, REFUSED, ABANDONED, is_idempotency_key_abandoned),
    ],
)
async def test_a_recovery_helper_reads_the_called_service_alone(
    httpserver, procedure, answer, detail, helper
) -> None:
    async for error in _each_order(httpserver, procedure, answer, (detail,)):
        assert helper(error), repr(error)
    async for error in _each_order(httpserver, CREATE, answer, (detail,)):
        assert not helper(error), repr(error)


async def test_a_lifecycle_page_token_refusal_keeps_its_code(httpserver) -> None:
    detail = lifecycle.ErrorDetail(code=lifecycle.ERROR_CODE_PAGE_TOKEN_INVALID)
    procedure = "chain.lifecycle.v1.LifecycleReadService/ListAccountFlows"
    async for error in _each_order(httpserver, procedure, ("invalid_argument", 400), (detail,)):
        assert error.code == "ERROR_CODE_PAGE_TOKEN_INVALID"  # type: ignore[attr-defined]
        assert not mutation_outcome_unknown(error) and not is_retryable_error(error)


@pytest.mark.parametrize(
    "answer,detail",
    [
        (UNAVAILABLE, BACKLOGGED),
        (("resource_exhausted", 429), LIMIT),
        (REFUSED, NO_FUNDS),
        (("resource_exhausted", 429), FINAL),
    ],
)
@pytest.mark.parametrize("cut", ["ledger.read.v1.ErrorDetail", "orders.v1.ErrorDetail"])
async def test_a_detail_whose_bytes_cannot_be_read_is_unknown(
    httpserver, answer, detail, cut
) -> None:
    connect_code, status = answer
    own = _connect_body(detail, connect_code)
    broken = {"type": cut, "value": "CA"}  # 0x08: a field with no value
    for details in ([own["details"][0], broken], [broken, own["details"][0]]):
        error = await _answer(httpserver, CREATE, status, {**own, "details": details})
        _assert_unknown(error)
        httpserver.clear()


async def _codes(httpserver, procedure, answer, details) -> set[str | None]:
    codes = set()
    async for error in _each_order(httpserver, procedure, answer, details):
        _assert_unknown(error)
        codes.add(getattr(error, "code", None))
    return codes


@pytest.mark.parametrize("answer", [REFUSED, UNAVAILABLE, LATE, ("unavailable", 504)])
async def test_the_code_of_several_unknown_outcomes_does_not_depend_on_their_order(
    httpserver, answer
) -> None:
    created = orders.ErrorDetail(code=orders.ERROR_CODE_ORDER_CREATE_OUTCOME_UNKNOWN)
    claimed = claims.ErrorDetail(code=claims.ERROR_CODE_CLAIM_OUTCOME_UNKNOWN)
    # The called service's.
    assert await _codes(httpserver, CREATE, answer, (UNRESOLVED, created, LENT_UNKNOWN)) == {
        "ERROR_CODE_ORDER_CREATE_OUTCOME_UNKNOWN"
    }
    assert await _codes(httpserver, CREATE, answer, (created, claimed)) == {
        "ERROR_CODE_ORDER_CREATE_OUTCOME_UNKNOWN"
    }
    assert await _codes(httpserver, WITHDRAW, answer, (created, UNRESOLVED)) == {
        "ERROR_CODE_WITHDRAWAL_UNRESOLVED"
    }
    # Else the lowest: 25 before 92.
    assert await _codes(httpserver, CREATE, answer, (UNRESOLVED, LENT_UNKNOWN)) == {
        "OUTCOME_UNKNOWN"
    }


@pytest.mark.parametrize("connect_code", ["deadline_exceeded", "unavailable", "resource_exhausted"])
async def test_a_504_reads_its_details_as_any_answer(httpserver, connect_code) -> None:
    answer = (connect_code, 504)
    authority = {"RATE_LIMIT_AUTHORITY_UNAVAILABLE"}
    assert await _codes(httpserver, CREATE, answer, (UNDECIDED,)) == authority
    assert await _codes(httpserver, CREATE, answer, (FINAL, UNDECIDED)) == authority
    assert await _codes(httpserver, WITHDRAW, answer, (LATE_WITHDRAWAL, UNDECIDED)) == authority


async def test_a_final_problem_code_at_504_does_not_outweigh_an_unknown_detail(httpserver) -> None:
    body = {"code": "ORDER_SEQUENCE_EXHAUSTED", "status": 504, "detail": "d"}
    error = await _answer(httpserver, CREATE, 504, body)
    assert not mutation_outcome_unknown(error), repr(error)
    httpserver.clear()
    details = _connect_body(UNDECIDED, "unavailable")["details"]
    error = await _answer(httpserver, CREATE, 504, {**body, "details": details})
    _assert_unknown(error)
    assert error.code == "ORDER_SEQUENCE_EXHAUSTED"  # type: ignore[attr-defined]


DETAILS: dict[str, Message] = {
    "limit": LIMIT,
    "undecided limit": UNDECIDED,
    "late transfer": LATE_TRANSFER,
    "late withdrawal": LATE_WITHDRAWAL,
    "late swap": LATE_SWAP,
    "abandoned": ABANDONED,
    "unresolved": UNRESOLVED,
    "backlogged": BACKLOGGED,
    "no funds": NO_FUNDS,
    "final": FINAL,
    "order unknown": orders.ErrorDetail(code=orders.ERROR_CODE_ORDER_CREATE_OUTCOME_UNKNOWN),
    "ledger down": LEDGER_DOWN,
    "lent unknown": LENT_UNKNOWN,
    "band stale": BAND_STALE,
    "integrator": INTEGRATOR,
    "session": auth.AuthErrorDetail(code=auth.AUTH_SESSION_KIND_NOT_ALLOWED),
    "auth down": auth.AuthErrorDetail(code=auth.AUTH_TEMPORARILY_UNAVAILABLE),
}


def _read(procedure: str, code: Code, names: tuple[str, ...]) -> tuple[str, str, str | None]:
    packed = []
    for name in names:
        item = Any()
        item.Pack(DETAILS[name])
        packed.append(item)
    error = ConnectError(code, "refused", details=packed)
    error.procedure = "/" + procedure  # type: ignore[attr-defined]
    mapped = map_connect_error(error)
    verdict = (
        "unknown"
        if mutation_outcome_unknown(mapped)
        else "retry"
        if is_retryable_error(mapped)
        else "definite"
    )
    return verdict, type(mapped).__name__, getattr(mapped, "code", None)


@pytest.mark.parametrize("procedure", [CREATE, BATCH, TRIGGER, WITHDRAW, TRANSFER, SUPPLY, SWAP])
@pytest.mark.parametrize("code", list(Code))
def test_details_combine_as_each_reads_alone(procedure: str, code: Code) -> None:
    """The rule itself, over every pair and some triples: the most cautious of
    what each detail says alone, and the same error in every order."""
    alone = {name: _read(procedure, code, (name,))[0] for name in DETAILS}
    groups = [
        *((a, b) for a, b in product(DETAILS, repeat=2) if a < b),
        ("abandoned", "limit", "late transfer"),
        ("backlogged", "limit", "late swap"),
        ("auth down", "backlogged", "limit"),
    ]
    for group in groups:
        said = {alone[name] for name in group}
        want = next(verdict for verdict in ("unknown", "definite", "retry") if verdict in said)
        reads = {_read(procedure, code, order) for order in permutations(group)}
        assert len(reads) == 1, f"{group} reads {reads}"
        assert reads.pop()[0] == want, f"{group} alone {said}"
