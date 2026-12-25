"""A typed error detail is its own service's refusal. As the answer to a call
of that service a retryable code may be retried. As the answer to any other
call, a write above all, it proves nothing: the outcome is unknown and the error
is not retryable, with the code kept."""

from __future__ import annotations

import pytest
from google.protobuf.message import Message

from polyester.errors import is_retryable_error, mutation_outcome_unknown
from polyester.gen.alerts.v1 import price_alerts_pb2 as alerts
from polyester.gen.auth.v1 import auth_pb2 as auth
from polyester.gen.auth.v1 import profile_pb2 as profile
from polyester.gen.chain.withdraw.v1 import withdraw_pb2 as withdraw
from polyester.gen.claims.v1 import claims_pb2 as claims
from polyester.gen.ledger.read.v1 import ledger_read_pb2 as ledger
from polyester.gen.marketdata.v1 import marketdata_pb2 as marketdata
from polyester.gen.orderbook.v1 import orderbook_pb2 as orderbook
from polyester.gen.orders.v1 import orders_pb2 as orders
from polyester.gen.polyester.ratelimit.v1 import types_pb2 as ratelimit
from polyester.gen.swap.v1 import swap_pb2 as swap
from polyester.gen.transfer.v1 import internal_transfer_pb2 as transfer
from tests.unit.test_typed_codes_are_definite import _answer, _connect_body

ORDER = "orders.v1.OrdersService/CreateOrder"
TRIGGER = "triggers.v1.TriggersService/CreateTrigger"
WITHDRAW = "chain.withdraw.v1.WithdrawService/CreateTradingWithdraw"
TRANSFER = "transfer.v1.InternalTransferService/CreateInternalTransfer"
DUST = "transfer.v1.DustConversionService/CreateDustConversion"
CLAIM = "claims.v1.ClaimsService/ClaimDailyReward"
ALERT = "alerts.v1.PriceAlertService/CreateAlert"
LEDGER = "ledger.read.v1.LedgerReadService/GetBalances"
CALLS = [
    ORDER,
    "orders.v1.OrdersService/CancelOrder",
    "orders.v1.OrdersService/BatchCreateOrders",
    TRIGGER,
    WITHDRAW,
    TRANSFER,
    DUST,
    CLAIM,
    ALERT,
    "strategies.v1.StrategiesService/ReturnBotFunds",
    "fees.v1.FeeService/GetSpotFeeRates",
]
UNAVAILABLE = ("unavailable", 503)
EXHAUSTED = ("resource_exhausted", 429)
LATE = ("deadline_exceeded", 504)

# (the detail, the ConnectRPC code and HTTP status it answers, calls of its own service)
RETRYABLE: dict[str, tuple[Message, tuple[str, int], list[str]]] = {
    "ledger UPSTREAM_ERROR": (
        ledger.ErrorDetail(code=ledger.ERROR_CODE_UPSTREAM_ERROR),
        UNAVAILABLE,
        [LEDGER],
    ),
    "orders PAIR_BACKLOGGED": (
        orders.ErrorDetail(code=orders.ERROR_CODE_PAIR_BACKLOGGED),
        UNAVAILABLE,
        [ORDER, TRIGGER],
    ),
    "orders ACCOUNT_REPAIRING": (
        orders.ErrorDetail(code=orders.ERROR_CODE_ACCOUNT_REPAIRING),
        ("failed_precondition", 400),
        [ORDER, TRIGGER],
    ),
    "orders PRICE_LEVELS_EXHAUSTED": (
        orders.ErrorDetail(code=orders.ERROR_CODE_PRICE_LEVELS_EXHAUSTED),
        EXHAUSTED,
        [ORDER, TRIGGER],
    ),
    "orders rate-limit hint": (
        orders.ErrorDetail(
            code=orders.ERROR_CODE_RATE_LIMIT_EXCEEDED,
            rate_limit=ratelimit.RateLimitDetail(retry_after_ms=1500),
        ),
        EXHAUSTED,
        [ORDER, TRIGGER],
    ),
    "withdraw RATE_LIMIT_EXCEEDED": (
        withdraw.ErrorDetail(code=withdraw.ERROR_CODE_RATE_LIMIT_EXCEEDED),
        EXHAUSTED,
        [WITHDRAW],
    ),
    "withdraw REQUEST_DEADLINE_EXCEEDED": (
        withdraw.ErrorDetail(code=withdraw.ERROR_CODE_REQUEST_DEADLINE_EXCEEDED),
        LATE,
        [WITHDRAW],
    ),
    "transfer REQUEST_DEADLINE_EXCEEDED": (
        transfer.ErrorDetail(code=transfer.ERROR_CODE_REQUEST_DEADLINE_EXCEEDED),
        LATE,
        [TRANSFER, DUST],
    ),
    "transfer DUST_BUSY": (
        transfer.ErrorDetail(code=transfer.ERROR_CODE_DUST_BUSY),
        EXHAUSTED,
        [TRANSFER, DUST],
    ),
    "transfer BATCH_OUTCOME_UNAVAILABLE": (
        transfer.ErrorDetail(code=transfer.ERROR_CODE_BATCH_OUTCOME_UNAVAILABLE),
        UNAVAILABLE,
        [TRANSFER],
    ),
    "claims CONFLICT": (
        claims.ErrorDetail(code=claims.ERROR_CODE_CONFLICT),
        ("aborted", 409),
        [CLAIM],
    ),
    "claims CLAIM_TEMPORARILY_UNAVAILABLE": (
        claims.ErrorDetail(code=claims.ERROR_CODE_CLAIM_TEMPORARILY_UNAVAILABLE),
        UNAVAILABLE,
        [CLAIM],
    ),
    "alerts PRICE_UNAVAILABLE": (
        alerts.ErrorDetail(code=alerts.PRICE_UNAVAILABLE),
        UNAVAILABLE,
        [ALERT],
    ),
    "market data UNAVAILABLE": (
        marketdata.ErrorDetail(code=marketdata.UNAVAILABLE),
        UNAVAILABLE,
        ["marketdata.v1.MarketDataService/GetTrades"],
    ),
    "order book UNAVAILABLE": (
        orderbook.ErrorDetail(code=orderbook.UNAVAILABLE),
        UNAVAILABLE,
        ["orderbook.v1.OrderbookService/GetOrderBook"],
    ),
}


def _service(procedure: str) -> str:
    """The proto package whose codes a call answers with."""
    package = procedure.split("/")[0].rsplit(".", 1)[0]
    return "orders.v1" if package == "triggers.v1" else package


@pytest.mark.parametrize(
    "name,procedure", [(name, own) for name, case in RETRYABLE.items() for own in case[2]]
)
async def test_a_retryable_detail_of_the_called_service_is_retryable(httpserver, name, procedure):
    detail, (connect_code, status), _ = RETRYABLE[name]
    error = await _answer(httpserver, procedure, status, _connect_body(detail, connect_code))
    assert is_retryable_error(error), repr(error)
    assert not mutation_outcome_unknown(error), repr(error)


@pytest.mark.parametrize(
    "name,procedure",
    [
        (name, call)
        for name, case in RETRYABLE.items()
        for call in CALLS
        if _service(call) != _service(case[2][0])
    ],
)
async def test_a_retryable_detail_of_another_service_proves_nothing(httpserver, name, procedure):
    detail, (connect_code, status), _ = RETRYABLE[name]
    error = await _answer(httpserver, procedure, status, _connect_body(detail, connect_code))
    assert mutation_outcome_unknown(error), repr(error)
    assert not is_retryable_error(error), repr(error)
    field = detail.DESCRIPTOR.fields_by_name["code"]
    assert getattr(error, "code", None) == field.enum_type.values_by_number[detail.code].name  # type: ignore[attr-defined]


# Refusals that are not retryable: (the detail, a call of its own service).
FINAL: dict[str, tuple[Message, str]] = {
    "ledger NOT_FOUND": (ledger.ErrorDetail(code=ledger.ERROR_CODE_NOT_FOUND), LEDGER),
    "orders INSUFFICIENT_FUNDS": (
        orders.ErrorDetail(code=orders.ERROR_CODE_INSUFFICIENT_FUNDS),
        ORDER,
    ),
    "orders final code": (
        orders.ErrorDetail(code=orders.ERROR_CODE_ORDER_SEQUENCE_EXHAUSTED),
        ORDER,
    ),
    "withdraw WITHDRAWAL_NOT_ACCEPTED": (
        withdraw.ErrorDetail(code=withdraw.ERROR_CODE_WITHDRAWAL_NOT_ACCEPTED),
        WITHDRAW,
    ),
    "transfer INSUFFICIENT_FUNDS": (
        transfer.ErrorDetail(code=transfer.ERROR_CODE_INSUFFICIENT_FUNDS),
        TRANSFER,
    ),
    "claims CLAIM_UNAVAILABLE": (
        claims.ErrorDetail(code=claims.ERROR_CODE_CLAIM_UNAVAILABLE),
        CLAIM,
    ),
    "alerts ALERT_NOT_FOUND": (alerts.ErrorDetail(code=alerts.ALERT_NOT_FOUND), ALERT),
    "market data UNKNOWN_SYMBOL": (
        marketdata.ErrorDetail(code=marketdata.UNKNOWN_SYMBOL),
        "marketdata.v1.MarketDataService/GetTrades",
    ),
    "swap INTERNAL_ERROR": (
        swap.ErrorDetail(code=swap.INTERNAL_ERROR),
        "swap.v1.SwapService/CreateSwap",
    ),
    "profile PROFILE_URL_INVALID": (
        profile.ProfileErrorDetail(code=profile.PROFILE_URL_INVALID),
        "auth.v1.ProfileService/UpdateProfile",
    ),
}
ANSWERS = [
    ("not_found", 404),
    ("failed_precondition", 400),
    ("invalid_argument", 400),
    ("aborted", 409),
    ("already_exists", 409),
    ("permission_denied", 403),
    ("unauthenticated", 401),
    EXHAUSTED,
    ("unimplemented", 501),
    ("internal", 500),
]


@pytest.mark.parametrize("connect_code,status", ANSWERS)
@pytest.mark.parametrize("name", FINAL)
async def test_a_refusal_of_another_service_is_never_final(httpserver, name, connect_code, status):
    """ "Nothing happened, use a new key" from another service would place a
    write twice: whatever its detail says, the outcome is unknown."""
    detail, own = FINAL[name]
    body = _connect_body(detail, connect_code)
    if status not in (429, 500):
        error = await _answer(httpserver, own, status, body)
        assert not mutation_outcome_unknown(error), repr(error)
        assert not is_retryable_error(error), repr(error)
    for procedure in CALLS:
        if _service(procedure) == _service(own):
            continue
        error = await _answer(httpserver, procedure, status, body)
        assert mutation_outcome_unknown(error), f"{procedure}: {error!r}"
        assert not is_retryable_error(error), f"{procedure}: {error!r}"


@pytest.mark.parametrize(
    "detail,connect_code,status,unknown,retryable",
    [
        pytest.param(FINAL["orders INSUFFICIENT_FUNDS"][0], *ANSWERS[1], False, False, id="own"),
        pytest.param(FINAL["orders final code"][0], *EXHAUSTED, False, False, id="own final"),
        pytest.param(
            RETRYABLE["orders PAIR_BACKLOGGED"][0], *UNAVAILABLE, False, True, id="own retryable"
        ),
        pytest.param(
            orders.ErrorDetail(code=orders.ERROR_CODE_ORDER_CREATE_OUTCOME_UNKNOWN),
            *ANSWERS[1],
            True,
            False,
            id="own unknown",
        ),
        pytest.param(
            auth.AuthErrorDetail(code=auth.AUTH_API_KEY_NOT_ACCEPTED),
            *ANSWERS[5],
            False,
            False,
            id="authentication",
        ),
        pytest.param(
            ratelimit.RateLimitDetail(retry_after_ms=1500), *EXHAUSTED, False, True, id="rate limit"
        ),
    ],
)
async def test_a_detail_that_speaks_for_the_call_decides(
    httpserver, detail, connect_code, status, unknown, retryable
):
    """Beside it another service's detail is passed over, in either order."""
    own = _connect_body(detail, connect_code)
    foreign = _connect_body(FINAL["ledger NOT_FOUND"][0])["details"]
    for details in (own["details"], own["details"] + foreign, foreign + own["details"]):
        error = await _answer(httpserver, ORDER, status, {**own, "details": details})
        assert mutation_outcome_unknown(error) is unknown, repr(error)
        assert is_retryable_error(error) is retryable, repr(error)


async def test_a_detail_of_a_service_this_sdk_does_not_know_proves_nothing(httpserver):
    body = {
        "code": "not_found",
        "message": "no such row",
        "details": [{"type": "newer.v1.ErrorDetail", "value": "CAU"}],
    }
    error = await _answer(httpserver, ORDER, 404, body)
    assert mutation_outcome_unknown(error), repr(error)
    assert not is_retryable_error(error), repr(error)
