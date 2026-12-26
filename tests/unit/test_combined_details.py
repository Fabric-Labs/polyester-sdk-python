"""An answer that carries several typed details is read over all of them: an
unknown outcome when any detail is another service's or reads unknown, a refusal
when any refuses and none is unknown, and a retry only when every one says so.
Their order, the HTTP status and the message never change that."""

from __future__ import annotations

import asyncio
import json
from collections.abc import Callable
from itertools import permutations, product
from typing import Any

import pytest
from connectrpc.code import Code
from connectrpc.errors import ConnectError
from google.protobuf.any_pb2 import Any as AnyMessage
from google.protobuf.message import Message

import polyester.gen.lending.v1.lending_service_connect  # noqa: F401  (registers the service)
from polyester import AsyncPolyester, Polyester
from polyester._wire import map_connect_error
from polyester.errors import (
    PolyesterAuthError,
    PolyesterError,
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
from polyester.models import OrderId
from tests.hardening_support import make_test_credentials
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
    # The code says why, as it does beside the typed final code.
    assert error.code == "RATE_LIMIT_AUTHORITY_UNAVAILABLE"  # type: ignore[attr-defined]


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
        item = AnyMessage()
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


# --- the same through both clients, under both JSON content types --------------------------------

JSON = "application/json"
PROBLEM = "application/problem+json"
ORDER_ID = OrderId("ord_2nsoduvuPJr")
LEG = {"asset_id": 1, "quantity": "1", "destination_account_id": 2}
CANCEL_SWAP = "swap.v1.SwapService/CancelSwap"

SPOT_CONFIG = {
    "pairs": [
        {
            "symbol": "BTC-USDT",
            "symbol_id": 1,
            "base_quantity_scale": 8,
            "quote_quantity_scale": 6,
        }
    ]
}
NEW_ORDER: dict[str, Any] = {
    "symbol": "BTC-USDT",
    "side": "buy",
    "order_type": "limit",
    "qty": "1",
    "price": "100",
}

PUBLIC_CALLS: dict[str, tuple[str, Callable[[Any], Any]]] = {
    "create": (CREATE, lambda c: c.orders.create(**NEW_ORDER)),
    "modify": (
        MODIFY,
        lambda c: c.orders.modify(key=ORDER_ID, symbol="BTC-USDT", new_price="101"),
    ),
    "trigger": (
        TRIGGER,
        lambda c: c.triggers.create(
            symbol="BTC-USDT",
            trigger_type="stop_loss",
            side="sell",
            order_type="market",
            qty="1",
            trigger_price="90",
        ),
    ),
    "withdraw": (
        WITHDRAW,
        lambda c: c.withdraw.create_api_key_to_funding(
            asset_id=1, quantity="1", idempotency_key="k", destination_address="0x" + "2" * 40
        ),
    ),
    "transfer": (
        TRANSFER,
        lambda c: c.internal_transfers.create(
            asset_id=1, quantity="1", idempotency_key="k", destination_subaccount_id=2
        ),
    ),
    "batch create": (
        BATCH,
        lambda c: c.orders.batch_create(items=[NEW_ORDER], request_id="batch-1"),
    ),
    "cancel": (CANCEL, lambda c: c.orders.cancel(key=ORDER_ID)),
    "batch cancel": (
        "orders.v1.OrdersService/BatchCancelOrders",
        lambda c: c.orders.batch_cancel(items=[{"key": ORDER_ID}], request_id="batch-1"),
    ),
    "abandon": (
        "transfer.v1.InternalTransferService/AbandonInternalTransferBatch",
        lambda c: c.internal_transfers.abandon_batch(idempotency_key="k"),
    ),
    "batch transfer": (
        "transfer.v1.InternalTransferService/BatchCreateInternalTransfers",
        lambda c: c.internal_transfers.batch_create(legs=[LEG], idempotency_key="k"),
    ),
}


async def _both_clients(
    httpserver, call: str, status: int, body: dict, content_type: str = JSON
) -> list[PolyesterError]:
    """The error each client raises for one answer."""
    procedure, send = PUBLIC_CALLS[call]
    httpserver.clear()
    httpserver.expect_request("/" + procedure, method="POST").respond_with_data(
        json.dumps(body), status=status, content_type=content_type
    )
    creds = make_test_credentials()
    config: dict[str, Any] = {
        "api_url": httpserver.url_for("").rstrip("/"),
        "api_key_id": creds.key_id,
        "api_private_key": creds.private_key,
        "hydrate_catalogs": False,
    }

    def sync() -> PolyesterError:
        with Polyester(**config) as client:
            client.catalogs.hydrate_spot_config(SPOT_CONFIG)
            with pytest.raises(PolyesterError) as caught:
                send(client)
        return caught.value

    async with AsyncPolyester(**config) as client:
        client.catalogs.hydrate_spot_config(SPOT_CONFIG)
        with pytest.raises(PolyesterError) as caught:
            await send(client)
    return [caught.value, await asyncio.to_thread(sync)]


def _typed(detail: Message, connect_code: str, message: str = "refused") -> dict:
    return {**_connect_body(detail, connect_code), "message": message}


def _problem(code: str, status: int, *details: Message) -> dict:
    sent = [_connect_body(detail, "unavailable")["details"][0] for detail in details]
    return {"code": code, "status": status, "detail": "d", **({"details": sent} if sent else {})}


@pytest.mark.parametrize("content_type", [JSON, PROBLEM])
@pytest.mark.parametrize(
    "code,status,detail",
    [
        ("ORDER_SEQUENCE_EXHAUSTED", 504, UNDECIDED),
        ("ORDER_SEQUENCE_EXHAUSTED", 429, UNDECIDED),
        ("RATE_LIMIT_EXCEEDED", 429, LEDGER_DOWN),
        ("INSUFFICIENT_FUNDS", 400, LEDGER_DOWN),
        ("PAIR_BACKLOGGED", 503, LATE_SWAP),
        ("API_KEY_NOT_ACCEPTED", 401, LEDGER_DOWN),
        ("RATE_LIMIT_EXCEEDED", 429, ledger.ErrorDetail()),
    ],
)
async def test_a_problems_code_is_read_together_with_its_details(
    httpserver, content_type, code, status, detail
) -> None:
    for error in await _both_clients(
        httpserver, "cancel", status, _problem(code, status), content_type
    ):
        assert mutation_outcome_unknown(error) is False, repr(error)
    for error in await _both_clients(
        httpserver, "cancel", status, _problem(code, status, detail), content_type
    ):
        _assert_unknown(error)


@pytest.mark.parametrize("content_type", [JSON, PROBLEM])
async def test_two_unknown_order_codes_read_one_code_in_any_order(httpserver, content_type) -> None:
    created = orders.ErrorDetail(code=orders.ERROR_CODE_ORDER_CREATE_OUTCOME_UNKNOWN)
    canceled = orders.ErrorDetail(code=orders.ERROR_CODE_ORDER_CANCEL_OUTCOME_UNKNOWN)
    lowest = _code(min(created, canceled, key=lambda detail: detail.code))
    for sent in permutations((created, canceled)):
        body = _problem("deadline_exceeded", 504, *sent)
        for error in await _both_clients(httpserver, "cancel", 504, body, content_type):
            _assert_unknown(error)
            assert error.code == lowest, repr(error)  # type: ignore[attr-defined]


@pytest.mark.parametrize("content_type", [JSON, PROBLEM])
@pytest.mark.parametrize("code", ["ORDER_SEQUENCE_EXHAUSTED", "BAD_PRICE", "UNAVAILABLE"])
async def test_a_504_problems_unknown_details_read_one_code_in_any_order(
    httpserver, content_type, code
) -> None:
    created = orders.ErrorDetail(code=orders.ERROR_CODE_ORDER_CREATE_OUTCOME_UNKNOWN)
    canceled = orders.ErrorDetail(code=orders.ERROR_CODE_ORDER_CANCEL_OUTCOME_UNKNOWN)
    claimed = claims.ErrorDetail(code=claims.ERROR_CODE_CLAIM_OUTCOME_UNKNOWN)
    lowest = _code(min(created, canceled, key=lambda detail: detail.code))
    for group, want in (
        ((created, canceled), lowest),
        # The called service's before another's, however low.
        ((canceled, claimed), _code(canceled)),
    ):
        for sent in permutations(group):
            body = _problem(code, 504, *sent)
            for error in await _both_clients(httpserver, "cancel", 504, body, content_type):
                _assert_unknown(error)
                assert error.code == want, repr(error)  # type: ignore[attr-defined]


async def _assert_a_504_problem_is_unknown(httpserver, procedure, code, detail) -> None:
    """Under both content types alike, and with the problem's own code."""
    reads = set()
    for content_type in (JSON, PROBLEM):
        httpserver.clear()
        error = await _answer(
            httpserver, procedure, 504, _problem(code, 504, detail), content_type=content_type
        )
        _assert_unknown(error)
        reads.add((type(error), getattr(error, "code", None)))
    assert len(reads) == 1, reads
    assert reads.pop()[1] == code


@pytest.mark.parametrize(
    "procedure,code,detail",
    [
        (WITHDRAW, "WITHDRAWAL_UNRESOLVED", LATE_WITHDRAWAL),
        (WITHDRAW, "CONFLICT", LATE_WITHDRAWAL),
        (TRANSFER, "FUNDS_LOCK_CONFLICT", LATE_TRANSFER),
        *(
            (call, code, FINAL)
            for call in ORDER_WRITES
            for code in ("INTERNAL_ERROR", "UNAVAILABLE")
        ),
        *(
            (call, code, FINAL)
            for call in (BATCH, "orders.v1.OrdersService/BatchCancelOrders")
            for code in ("PAIR_BACKLOGGED", "CELL_BACKLOGGED", "SHARD_BACKLOGGED")
        ),
    ],
)
async def test_a_504_problems_code_is_not_lost_beside_a_typed_refusal(
    httpserver, procedure, code, detail
) -> None:
    await _assert_a_504_problem_is_unknown(httpserver, procedure, code, detail)


@pytest.mark.parametrize("content_type", [JSON, PROBLEM])
@pytest.mark.parametrize(
    "call,code,detail",
    [
        ("create", "INTERNAL_ERROR", FINAL),
        ("create", "UNAVAILABLE", FINAL),
        ("cancel", "INTERNAL_ERROR", FINAL),
        ("cancel", "UNAVAILABLE", FINAL),
        ("modify", "INTERNAL_ERROR", FINAL),
        ("modify", "UNAVAILABLE", FINAL),
        ("trigger", "INTERNAL_ERROR", FINAL),
        ("trigger", "UNAVAILABLE", FINAL),
        ("transfer", "FUNDS_LOCK_CONFLICT", LATE_TRANSFER),
        ("withdraw", "WITHDRAWAL_UNRESOLVED", LATE_WITHDRAWAL),
        ("withdraw", "CONFLICT", LATE_WITHDRAWAL),
        ("batch create", "PAIR_BACKLOGGED", FINAL),
        ("batch create", "CELL_BACKLOGGED", FINAL),
        ("batch create", "SHARD_BACKLOGGED", FINAL),
        ("batch cancel", "PAIR_BACKLOGGED", FINAL),
        ("batch cancel", "CELL_BACKLOGGED", FINAL),
        ("batch cancel", "SHARD_BACKLOGGED", FINAL),
    ],
)
async def test_both_clients_keep_a_504_problems_code(
    httpserver, content_type, call, code, detail
) -> None:
    body = _problem(code, 504, detail)
    for error in await _both_clients(httpserver, call, 504, body, content_type):
        _assert_unknown(error)
        assert error.code == code, repr(error)  # type: ignore[attr-defined]


BLANK_FOREIGN = [
    ledger.ErrorDetail(),
    lending.ErrorDetail(),
    integrators.IntegratorErrorDetail(),
    marketdata.ErrorDetail(),
    withdraw.ErrorDetail(),
    swap.ErrorDetail(),
]


@pytest.mark.parametrize("procedure", [*ORDER_WRITES, TRANSFER])
@pytest.mark.parametrize("answer", [REFUSED, UNAVAILABLE, LATE, ("unavailable", 504)])
@pytest.mark.parametrize("message", ["refused", "PAIR_BACKLOGGED", "TIMESTAMP_SKEW"])
@pytest.mark.parametrize("blank", BLANK_FOREIGN, ids=lambda d: d.DESCRIPTOR.full_name)
async def test_another_services_blank_detail_is_unknown(
    httpserver, procedure, answer, message, blank
) -> None:
    async for error in _each_order(httpserver, procedure, answer, (blank,), message):
        _assert_unknown(error)
    async for error in _each_order(httpserver, procedure, answer, (blank, LIMIT), message):
        _assert_unknown(error)


@pytest.mark.parametrize("message", ["PAIR_BACKLOGGED", "TIMESTAMP_SKEW"])
async def test_both_clients_read_another_services_blank_detail_as_unknown(
    httpserver, message
) -> None:
    body = _typed(ledger.ErrorDetail(), "unavailable", message)
    for error in await _both_clients(httpserver, "cancel", 503, body):
        _assert_unknown(error)


async def test_the_called_services_blank_detail_says_nothing(httpserver) -> None:
    async for error in _each_order(httpserver, CREATE, REFUSED, (orders.ErrorDetail(),)):
        assert not mutation_outcome_unknown(error) and not is_retryable_error(error)


@pytest.mark.parametrize("content_type", [JSON, PROBLEM])
@pytest.mark.parametrize(
    "status,code",
    [
        (501, "IDEMPOTENCY_KEY_ABANDONED"),
        (503, "REQUEST_DEADLINE_EXCEEDED"),
        (504, "REQUEST_DEADLINE_EXCEEDED"),
    ],
)
async def test_a_batch_transfers_unknown_outcome_names_no_refusal(
    httpserver, content_type, status, code
) -> None:
    for error in await _both_clients(
        httpserver, "batch transfer", status, _problem(code, status), content_type
    ):
        _assert_unknown(error)


@pytest.mark.parametrize(
    "answer,detail", [(LATE, LATE_TRANSFER), (("unimplemented", 501), ABANDONED)]
)
async def test_a_batch_transfers_typed_unknown_outcome_names_no_refusal(
    httpserver, answer, detail
) -> None:
    connect_code, status = answer
    for error in await _both_clients(
        httpserver, "batch transfer", status, _typed(detail, connect_code)
    ):
        _assert_unknown(error)
    # A 4xx keeps its own meaning, so the key is known to be finished.
    for error in await _both_clients(
        httpserver, "batch transfer", 400, _typed(ABANDONED, "failed_precondition")
    ):
        assert is_idempotency_key_abandoned(error)


BACKLOGS = ["PAIR_BACKLOGGED", "CELL_BACKLOGGED", "SHARD_BACKLOGGED"]


@pytest.mark.parametrize("code", BACKLOGS)
@pytest.mark.parametrize("status", [400, 401, 403, 404, 409, 429, 500, 501, 502, 503, 504])
async def test_a_backlogged_batch_is_unknown_at_every_status(httpserver, code, status) -> None:
    detail = orders.ErrorDetail(code=orders.ErrorCode.Value(f"ERROR_CODE_{code}"))
    connect_code = next((c for c, s in ANY_STATUS if s == status), "unavailable")
    for body, content_type in (
        (_problem(code, status), JSON),
        (_problem(code, status), PROBLEM),
        (_typed(detail, connect_code), JSON),
    ):
        for error in await _both_clients(httpserver, "batch cancel", status, body, content_type):
            _assert_unknown(error)
            assert str(error.code).endswith(code), repr(error)  # type: ignore[attr-defined]


@pytest.mark.parametrize("code", BACKLOGS)
@pytest.mark.parametrize("procedure", [BATCH, "orders.v1.OrdersService/BatchCancelOrders"])
@pytest.mark.parametrize("beside", ["POLICY_UNAVAILABLE", "ORDER_SEQUENCE_EXHAUSTED"])
@pytest.mark.parametrize("answer", [UNAVAILABLE, ("resource_exhausted", 429)])
async def test_a_batch_backlog_outweighs_what_comes_beside_it(
    httpserver, code, procedure, beside, answer
) -> None:
    backlog = orders.ErrorDetail(code=orders.ErrorCode.Value(f"ERROR_CODE_{code}"))
    other = orders.ErrorDetail(code=orders.ErrorCode.Value(f"ERROR_CODE_{beside}"))
    assert await _codes(httpserver, procedure, answer, (backlog, other)) == {f"ERROR_CODE_{code}"}


@pytest.mark.parametrize("answer", ANY_STATUS)
@pytest.mark.parametrize("procedure", [SWAP, CANCEL_SWAP])
async def test_a_late_swap_request_is_unknown_at_every_status(
    httpserver, procedure, answer
) -> None:
    assert await _codes(httpserver, procedure, answer, (LATE_SWAP,)) == {
        "REQUEST_DEADLINE_EXCEEDED"
    }
    for content_type in (JSON, PROBLEM):
        httpserver.clear()
        error = await _answer(
            httpserver,
            procedure,
            answer[1],
            _problem("REQUEST_DEADLINE_EXCEEDED", answer[1]),
            content_type=content_type,
        )
        _assert_unknown(error)


@pytest.mark.parametrize("answer", ANY_STATUS)
async def test_lendings_unknown_outcome_keeps_its_code_at_every_status(httpserver, answer) -> None:
    assert await _codes(httpserver, SUPPLY, answer, (LENT_UNKNOWN,)) == {"OUTCOME_UNKNOWN"}
