"""A reply that carries one of the contract's typed error codes is a definite
server decision, whatever its Connect or HTTP status.

Only these leave a mutation's outcome unknown: a ``*_OUTCOME_UNKNOWN`` code,
and the generic codes a service can still answer after it forwarded a write
(orders ``UNAVAILABLE`` and ``UPSTREAM_ERROR``; withdraw, internal transfer,
swap, assistant, strategies and price alert ``SERVICE_UNAVAILABLE``). A typed code answered
unavailable (HTTP 503) is retryable, unless its contract says retrying cannot
help. Every case goes through a local server on its service's own procedure,
over a REST problem body and over a ConnectRPC error detail.
"""

from __future__ import annotations

import base64
import json
from pathlib import Path

import pytest
from connectrpc.code import Code
from connectrpc.errors import ConnectError
from connectrpc.method import IdempotencyLevel, MethodInfo
from google.protobuf import descriptor_pool, message_factory
from google.protobuf.any_pb2 import Any
from google.protobuf.message import Message

import polyester.gen.ai.v1.assistant_connect  # noqa: F401  (registers the service)
import polyester.gen.alerts.v1.price_alerts_connect  # noqa: F401
import polyester.gen.chain.withdraw.v1.withdraw_connect  # noqa: F401
import polyester.gen.claims.v1.claims_connect  # noqa: F401
import polyester.gen.ledger.read.v1.ledger_read_connect  # noqa: F401
import polyester.gen.marketdata.v1.marketdata_connect  # noqa: F401
import polyester.gen.marketoverview.v1.marketoverview_connect  # noqa: F401
import polyester.gen.notifications.v1.notifications_connect  # noqa: F401
import polyester.gen.orderbook.v1.orderbook_connect  # noqa: F401
import polyester.gen.orders.v1.orders_read_connect  # noqa: F401
import polyester.gen.strategies.v1.strategies_connect  # noqa: F401
import polyester.gen.swap.quickswap.v1.quickswap_connect  # noqa: F401
import polyester.gen.swap.v1.swap_connect  # noqa: F401
import polyester.gen.transfer.v1.internal_transfer_connect  # noqa: F401
import polyester.gen.triggers.v1.triggers_connect  # noqa: F401
from polyester._contract_codes import UNAVAILABLE_STATUS_CODES
from polyester._wire import map_connect_error
from polyester.errors import (
    PolyesterApiError,
    PolyesterServerError,
    auth_error_code,
    is_retryable_error,
    mutation_outcome_unknown,
)
from polyester.gen.ai.v1 import assistant_pb2
from polyester.gen.alerts.v1 import price_alerts_pb2
from polyester.gen.auth.v1 import auth_pb2, profile_pb2
from polyester.gen.chain.withdraw.v1 import withdraw_pb2
from polyester.gen.claims.v1 import claims_pb2
from polyester.gen.ledger.read.v1 import ledger_read_pb2
from polyester.gen.marketdata.v1 import marketdata_pb2
from polyester.gen.marketoverview.v1 import marketoverview_pb2
from polyester.gen.notifications.v1 import notifications_pb2
from polyester.gen.orderbook.v1 import orderbook_pb2
from polyester.gen.orders.v1 import orders_pb2
from polyester.gen.polyester.ratelimit.v1 import types_pb2 as ratelimit_pb2
from polyester.gen.strategies.v1 import strategies_pb2
from polyester.gen.swap.quickswap.v1 import quickswap_pb2
from polyester.gen.swap.v1 import swap_pb2
from polyester.gen.transfer.v1 import internal_transfer_pb2 as transfer_pb2
from polyester.transport import TransportConfig, TransportFactory

# One write and one read procedure of each service, where it has both.
PROCEDURES = {
    "orders": (
        "orders.v1.OrdersService/CreateOrder",
        "orders.v1.OrdersReadService/GetOrder",
    ),
    "triggers": (
        "triggers.v1.TriggersService/CreateTrigger",
        "triggers.v1.TriggersService/GetTrigger",
    ),
    "withdraw": (
        "chain.withdraw.v1.WithdrawService/CreateTradingWithdraw",
        "chain.withdraw.v1.WithdrawService/GetWalletBalances",
    ),
    "transfer": (
        "transfer.v1.InternalTransferService/CreateInternalTransfer",
        "transfer.v1.InternalTransferService/GetInternalTransferBatch",
    ),
    "swap": ("swap.v1.SwapService/CancelSwap", "swap.v1.SwapService/GetSwap"),
    "ai": ("ai.v1.AssistantService/DeleteMemory", "ai.v1.AssistantService/ListMemories"),
    "strategies": (
        "strategies.v1.StrategiesService/ReturnBotFunds",
        "strategies.v1.StrategiesService/GetBot",
    ),
    "ledger": (None, "ledger.read.v1.LedgerReadService/GetBalances"),
    "claims": (
        "claims.v1.ClaimsService/ClaimDailyReward",
        "claims.v1.ClaimsService/GetDailyClaimStatus",
    ),
    "alerts": (
        "alerts.v1.PriceAlertService/CreateAlert",
        "alerts.v1.PriceAlertService/ListAlerts",
    ),
    "notifications": (
        "notifications.v1.NotificationService/MarkNotificationsRead",
        "notifications.v1.NotificationService/ListNotifications",
    ),
    "marketoverview": (None, "marketoverview.v1.MarketOverviewService/ListMarketOverview"),
    "marketdata": (None, "marketdata.v1.MarketDataService/GetPriceBand"),
    "orderbook": (None, "orderbook.v1.OrderbookService/GetOrderBook"),
    "quickswap": (
        "swap.quickswap.v1.QuickSwapService/CreateQuickSwap",
        "swap.quickswap.v1.QuickSwapService/GetQuickSwap",
    ),
    "system": (None, "system.v1.SystemService/GetTime"),
}

# The error detail and enum of each service that has one.
DETAILS: dict[str, type[Message]] = {
    "orders": orders_pb2.ErrorDetail,
    "triggers": orders_pb2.ErrorDetail,
    "withdraw": withdraw_pb2.ErrorDetail,
    "transfer": transfer_pb2.ErrorDetail,
    "swap": swap_pb2.ErrorDetail,
    "ai": assistant_pb2.ErrorDetail,
    "strategies": strategies_pb2.ErrorDetail,
    "ledger": ledger_read_pb2.ErrorDetail,
    "claims": claims_pb2.ErrorDetail,
    "alerts": price_alerts_pb2.ErrorDetail,
    "notifications": notifications_pb2.ErrorDetail,
    "marketoverview": marketoverview_pb2.ErrorDetail,
    "marketdata": marketdata_pb2.ErrorDetail,
    "orderbook": orderbook_pb2.ErrorDetail,
    "quickswap": quickswap_pb2.ErrorDetail,
}

# The generic codes a service can still answer after it forwarded a write:
# outcome unknown, never retryable, on any call.
GENERIC_OUTCOME_UNKNOWN = [
    ("orders", "UNAVAILABLE"),
    ("orders", "UPSTREAM_ERROR"),
    ("triggers", "UNAVAILABLE"),
    ("triggers", "UPSTREAM_ERROR"),
    ("withdraw", "SERVICE_UNAVAILABLE"),
    ("withdraw", "CONFLICT"),
    ("withdraw", "FUNDS_LOCK_CONFLICT"),
    ("withdraw", "WITHDRAWAL_UNRESOLVED"),
    ("withdraw", "ACCOUNT_SHARD_UNAVAILABLE"),
    ("withdraw", "CAPITAL_VIEW_UNAVAILABLE"),
    ("withdraw", "DESTINATION_VALIDATION_UNAVAILABLE"),
    ("withdraw", "FEE_UNAVAILABLE"),
    ("withdraw", "STEP_UP_UNAVAILABLE"),
    ("withdraw", "SUPPLY_UNAVAILABLE"),
    ("transfer", "SERVICE_UNAVAILABLE"),
    ("transfer", "FUNDS_LOCK_CONFLICT"),
    ("transfer", "ACCOUNT_SHARD_UNAVAILABLE"),
    ("transfer", "CAPITAL_VIEW_UNAVAILABLE"),
    ("transfer", "STEP_UP_UNAVAILABLE"),
    ("swap", "SERVICE_UNAVAILABLE"),
    ("swap", "REQUEST_DEADLINE_EXCEEDED"),
    ("ai", "SERVICE_UNAVAILABLE"),
    ("strategies", "SERVICE_UNAVAILABLE"),
    ("alerts", "SERVICE_UNAVAILABLE"),
]

# Typed codes answered unavailable (HTTP 503): definite, and retryable.
DEFINITE_RETRYABLE_UNAVAILABLE = [
    ("transfer", "BATCH_OUTCOME_UNAVAILABLE"),
    ("ledger", "UPSTREAM_ERROR"),
    ("orders", "QUICKSWAP_BROKER_ACCOUNT_UNAVAILABLE"),
    ("orders", "QUICKSWAP_BROKER_FEE_TERMS_UNAVAILABLE"),
    ("orders", "FEE_SCHEDULE_UNAVAILABLE"),
    ("claims", "CLAIM_TEMPORARILY_UNAVAILABLE"),
    ("marketdata", "UNAVAILABLE"),
    ("marketdata", "PRICE_BAND_STALE"),
    ("marketdata", "PRICE_BAND_UNKNOWN"),
    ("orderbook", "UNAVAILABLE"),
]

# The same kind of codes from a service whose codes the contract's code table
# gives no status: answered unavailable, they prove no refusal.
UNKNOWN_UNAVAILABLE_ELSEWHERE = [
    ("marketoverview", "UNAVAILABLE"),
    ("marketoverview", "UPSTREAM_ERROR"),
    ("swap", "QUOTE_UNAVAILABLE"),
    ("quickswap", "QUOTE_UNAVAILABLE"),
    ("quickswap", "ADDRESS_UNAVAILABLE"),
]

# Typed codes answered unavailable whose contract says retrying cannot help:
# definite, and not retryable.
DEFINITE_FINAL_UNAVAILABLE = [
    ("orders", "ACCOUNT_ROUTING_INVALID"),
    ("claims", "CLAIM_PAYOUT_UNAVAILABLE"),
]

# A contract-form code no service of this SDK defines.
UNRECOGNISED_NAME = "UNDEFINED_EXAMPLE_CODE"


def _enum_name(service: str, name: str) -> str:
    """The name a code has in its service's enum, as ``error.code`` reports it."""
    names = DETAILS[service].DESCRIPTOR.fields_by_name["code"].enum_type.values_by_name
    return f"ERROR_CODE_{name}" if f"ERROR_CODE_{name}" in names else name


def _code_name(error: BaseException, shape: str) -> str:
    """``error.code``; for a REST problem without the ``ERROR_CODE_`` prefix,
    which it reads with wherever any service's enum has it."""
    code = getattr(error, "code", None)
    assert isinstance(code, str), repr(error)
    return code if shape == "connect" else code.removeprefix("ERROR_CODE_")


def _detail(service: str, code: int | str) -> Message:
    detail_type = DETAILS[service]
    enum = detail_type.DESCRIPTOR.fields_by_name["code"].enum_type
    number = (
        code if isinstance(code, int) else enum.values_by_name[_enum_name(service, code)].number
    )
    return detail_type(code=number)


def _connect_error(service: str, name: str, connect_code: Code) -> BaseException:
    """``map_connect_error`` of a ConnectRPC error carrying ``service``'s
    typed detail with code ``name``."""
    packed = Any()
    packed.Pack(_detail(service, name))
    return map_connect_error(ConnectError(connect_code, "m", details=[packed]))


def _unknown_number(service: str) -> int:
    enum = DETAILS[service].DESCRIPTOR.fields_by_name["code"].enum_type
    return max(enum.values_by_number) + 1000


def _connect_body(detail: Message, connect_code: str = "unavailable") -> dict:
    return {
        "code": connect_code,
        "message": "m",
        "details": [
            {
                "type": detail.DESCRIPTOR.full_name,
                "value": base64.b64encode(detail.SerializeToString()).decode(),
            }
        ],
    }


async def _answer(
    httpserver,
    procedure: str,
    status: int,
    body: dict,
    *,
    content_type: str = "application/json",
    headers: dict[str, str] | None = None,
) -> BaseException:
    """Call ``procedure`` once, answered with ``body`` at ``status``, and return its error."""
    service_name, method_name = procedure.split("/")
    # A procedure no service names is sent as GetTime is.
    known = descriptor_pool.Default().FindServiceByName(
        service_name if service_name != "nope.v1.Nothing" else "system.v1.SystemService"
    )
    method = known.methods_by_name.get(method_name) or known.methods_by_name["GetTime"]
    request = message_factory.GetMessageClass(method.input_type)()
    httpserver.expect_request("/" + procedure, method="POST").respond_with_data(
        json.dumps(body), status=status, content_type=content_type, headers=headers
    )
    transport = TransportFactory(TransportConfig(api_url=httpserver.url_for("").rstrip("/")))
    try:
        client = transport.create_public_client(
            polyester.gen.orders.v1.orders_read_connect.OrdersReadServiceClient
        )
        with pytest.raises(ConnectError) as caught:
            await client.execute_unary(
                request=request,
                method=MethodInfo(
                    name=method_name,
                    service_name=service_name,
                    input=type(request),
                    output=message_factory.GetMessageClass(method.output_type),
                    idempotency_level=IdempotencyLevel.UNKNOWN,
                ),
            )
    finally:
        await transport.aclose()
    return map_connect_error(caught.value)


def _paths(service: str) -> list[str]:
    return [path for path in PROCEDURES[service] if path is not None]


def _cases(table: list[tuple[str, str]]) -> list:
    return [
        pytest.param(service, name, path, id=f"{service}/{name}/{path.split('/')[1]}")
        for service, name in table
        for path in _paths(service)
    ]


def _assert_definite(error: BaseException, *, retryable: bool) -> None:
    assert not mutation_outcome_unknown(error), repr(error)
    assert is_retryable_error(error) is retryable, repr(error)


# 1. A contract-form code at a 4xx (other than 401 and 403) is a definite refusal.


@pytest.mark.parametrize("status", [400, 404, 405, 409, 410, 412, 413, 418, 422])
@pytest.mark.parametrize(
    "service,name",
    [
        ("triggers", UNRECOGNISED_NAME),
        ("strategies", UNRECOGNISED_NAME),
        ("quickswap", "ADDRESS_CONFLICT"),
        ("orders", "NOPE_NOT_A_CODE"),
    ],
)
async def test_unrecognised_rest_code_at_4xx_is_a_definite_api_error(
    httpserver, status, service, name
):
    for path in _paths(service):
        error = await _answer(
            httpserver,
            path,
            status,
            {"code": name, "status": status, "detail": "refused"},
            content_type="application/problem+json",
        )
        assert isinstance(error, PolyesterApiError), repr(error)
        assert not isinstance(error, PolyesterServerError)
        assert error.code == name
        assert error.status_code == status
        _assert_definite(error, retryable=False)
        httpserver.clear()


@pytest.mark.parametrize("service", ["triggers", "strategies"])
@pytest.mark.parametrize("connect_code", ["aborted", "failed_precondition"])
async def test_unknown_code_number_outside_unavailable_is_definite(
    httpserver, service, connect_code
):
    # A code number this SDK's enum does not name.
    number = _unknown_number(service)
    for path in _paths(service):
        error = await _answer(
            httpserver, path, 409, _connect_body(_detail(service, number), connect_code)
        )
        assert isinstance(error, PolyesterApiError), repr(error)
        assert error.code == f"UNKNOWN_ERROR_CODE({number})"
        _assert_definite(error, retryable=False)
        httpserver.clear()


@pytest.mark.parametrize(
    "service", ["orders", "triggers", "withdraw", "transfer", "strategies", "quickswap"]
)
@pytest.mark.parametrize(
    "status,connect_code", [(503, "unavailable"), (500, "internal"), (502, "unavailable")]
)
async def test_unknown_code_number_under_a_server_failure_stays_outcome_unknown(
    httpserver, service, status, connect_code
):
    # Its meaning can't be known: it may leave the outcome unknown, so it is
    # never taken for a refusal.
    number = _unknown_number(service)
    for path in _paths(service):
        error = await _answer(
            httpserver, path, status, _connect_body(_detail(service, number), connect_code)
        )
        assert isinstance(error, PolyesterServerError), repr(error)
        assert error.code == f"UNKNOWN_ERROR_CODE({number})"
        assert mutation_outcome_unknown(error)
        assert not is_retryable_error(error)
        httpserver.clear()


@pytest.mark.parametrize("status", [500, 502, 503, 520])
async def test_unrecognised_rest_code_at_a_5xx_stays_outcome_unknown(httpserver, status):
    name = UNRECOGNISED_NAME
    for service in ("triggers", "withdraw", "transfer", "strategies"):
        for path in _paths(service):
            error = await _answer(
                httpserver,
                path,
                status,
                {"code": name, "status": status, "detail": "d"},
                content_type="application/problem+json",
            )
            assert isinstance(error, PolyesterServerError), repr(error)
            assert error.code == name
            assert mutation_outcome_unknown(error)
            assert not is_retryable_error(error)
            httpserver.clear()


# 2. Typed codes answered unavailable.


@pytest.mark.parametrize("service,name,path", _cases(GENERIC_OUTCOME_UNKNOWN))
@pytest.mark.parametrize("shape", ["rest", "connect"])
async def test_generic_codes_after_a_forwarded_write_stay_outcome_unknown(
    httpserver, service, name, path, shape
):
    body = (
        {"code": name, "status": 503, "detail": "d"}
        if shape == "rest"
        else _connect_body(_detail(service, name))
    )
    error = await _answer(httpserver, path, 503, body)
    assert mutation_outcome_unknown(error), repr(error)
    assert not is_retryable_error(error), repr(error)
    assert _code_name(error, shape) == (_enum_name(service, name) if shape == "connect" else name)


@pytest.mark.parametrize("service,name,path", _cases(DEFINITE_RETRYABLE_UNAVAILABLE))
@pytest.mark.parametrize("shape", ["rest", "connect"])
async def test_typed_unavailable_codes_are_definite_and_retryable(
    httpserver, service, name, path, shape
):
    body = (
        {"code": name, "status": 503, "detail": "d"}
        if shape == "rest"
        else _connect_body(_detail(service, name))
    )
    error = await _answer(httpserver, path, 503, body)
    assert _code_name(error, shape) == (_enum_name(service, name) if shape == "connect" else name)
    assert error.status_code == 503
    _assert_definite(error, retryable=True)


MARKET_DATA = "marketdata.v1.MarketDataService"


@pytest.mark.parametrize("name", ["AUCTION_STALE", "AUCTION_UNKNOWN"])
@pytest.mark.parametrize("shape", ["rest", "connect"])
async def test_the_auction_codes_are_a_refusal_to_retry_the_auction_read(httpserver, name, shape):
    body = (
        {"code": name, "status": 503, "detail": "d"}
        if shape == "rest"
        else _connect_body(_detail("marketdata", name))
    )
    error = await _answer(httpserver, f"{MARKET_DATA}/GetAuction", 503, body)
    assert error.code == name
    _assert_definite(error, retryable=True)


@pytest.mark.parametrize(
    "service,name,path",
    [
        *(
            (service, name, path)
            for service, name in [
                ("marketdata", "UNAVAILABLE"),
                ("orderbook", "UNAVAILABLE"),
                ("marketdata", "PRICE_BAND_STALE"),
                ("marketdata", "PRICE_BAND_UNKNOWN"),
                ("marketdata", "AUCTION_STALE"),
                ("marketdata", "AUCTION_UNKNOWN"),
            ]
            for path in (
                "orders.v1.OrdersService/CreateOrder",
                "orders.v1.OrdersService/CancelOrder",
                "orders.v1.OrdersService/BatchCreateOrders",
                "triggers.v1.TriggersService/CancelTrigger",
                "chain.withdraw.v1.WithdrawService/CreateTradingWithdraw",
                "transfer.v1.InternalTransferService/CreateInternalTransfer",
            )
        ),
        *(
            ("marketdata", name, f"{MARKET_DATA}/{read}")
            for name, reads in {
                "PRICE_BAND_STALE": ("GetTrades", "GetAuction"),
                "PRICE_BAND_UNKNOWN": ("GetTrades", "GetAuction"),
                "AUCTION_STALE": ("GetTrades", "GetPriceBand"),
                "AUCTION_UNKNOWN": ("GetTrades", "GetPriceBand"),
            }.items()
            for read in reads
        ),
    ],
)
@pytest.mark.parametrize("shape", ["rest", "connect"])
async def test_a_market_data_code_proves_nothing_of_another_call(
    httpserver, service, name, path, shape
):
    # Not even in a typed detail: a write keeps an unknown outcome.
    body = (
        {"code": name, "status": 503, "detail": "d"}
        if shape == "rest"
        else _connect_body(_detail(service, name))
    )
    error = await _answer(httpserver, path, 503, body)
    assert mutation_outcome_unknown(error), repr(error)
    assert not is_retryable_error(error), repr(error)


@pytest.mark.parametrize("service,name,path", _cases(DEFINITE_FINAL_UNAVAILABLE))
@pytest.mark.parametrize("shape", ["rest", "connect"])
async def test_typed_unavailable_codes_that_retrying_cannot_help_are_final(
    httpserver, service, name, path, shape
):
    body = (
        {"code": name, "status": 503, "detail": "d"}
        if shape == "rest"
        else _connect_body(_detail(service, name))
    )
    error = await _answer(httpserver, path, 503, body)
    assert _code_name(error, shape) == (_enum_name(service, name) if shape == "connect" else name)
    _assert_definite(error, retryable=False)


@pytest.mark.parametrize(
    "service,name",
    [("marketdata", "PRICE_BAND_STALE"), ("marketdata", "PRICE_BAND_UNKNOWN")],
)
async def test_the_price_band_codes_at_503_are_a_refusal_to_retry(httpserver, service, name):
    # Market data names these only in REST problems, with the contract status
    # 503 ("Retry after a second."): a refusal that changed nothing.
    error = await _answer(
        httpserver, _paths(service)[0], 503, {"code": name, "status": 503, "detail": "d"}
    )
    assert error.code == name
    assert not mutation_outcome_unknown(error)
    assert is_retryable_error(error)


@pytest.mark.parametrize("service,name,path", _cases(UNKNOWN_UNAVAILABLE_ELSEWHERE))
@pytest.mark.parametrize("shape", ["rest", "connect"])
async def test_a_code_answered_unavailable_by_a_service_without_its_status_is_unknown(
    httpserver, service, name, path, shape
):
    body = (
        {"code": name, "status": 503, "detail": "d"}
        if shape == "rest"
        else _connect_body(_detail(service, name))
    )
    error = await _answer(httpserver, path, 503, body)
    assert mutation_outcome_unknown(error), repr(error)
    assert not is_retryable_error(error)


async def test_rest_unavailable_of_the_market_overview_is_outcome_unknown(httpserver):
    error = await _answer(
        httpserver,
        _paths("marketoverview")[0],
        503,
        {"code": "UNAVAILABLE", "status": 503, "detail": "d"},
    )
    assert mutation_outcome_unknown(error)
    assert not is_retryable_error(error)


@pytest.mark.parametrize("service", ["withdraw", "claims", "alerts", "system"])
async def test_generic_rest_unavailable_echo_stays_outcome_unknown(httpserver, service):
    # A service with no UNAVAILABLE code of its own: the shared catalog's
    # status echo, which any layer can send.
    for path in _paths(service):
        error = await _answer(
            httpserver, path, 503, {"code": "UNAVAILABLE", "status": 503, "detail": "d"}
        )
        assert mutation_outcome_unknown(error), repr(error)
        assert not is_retryable_error(error)
        httpserver.clear()


@pytest.mark.parametrize(
    "service", ["alerts", "ai", "swap", "strategies", "claims", "notifications"]
)
async def test_same_named_service_unavailable_does_not_collide_over_rest(httpserver, service):
    # SERVICE_UNAVAILABLE names a different code in each service: the request
    # path, not the name, says whose it is. The generic ones of price alerts,
    # the assistant, Swap and Strategies are outcome unknown, and the claims
    # and notifications ones, with no status of their own, read as a server
    # failure does: outcome unknown too.
    for path in _paths(service):
        error = await _answer(
            httpserver, path, 503, {"code": "SERVICE_UNAVAILABLE", "status": 503, "detail": "d"}
        )
        assert error.code.removeprefix("ERROR_CODE_") == "SERVICE_UNAVAILABLE"
        assert mutation_outcome_unknown(error), repr(error)
        assert not is_retryable_error(error), repr(error)
        httpserver.clear()


async def test_ledger_upstream_error_over_rest_is_not_the_orders_code(httpserver):
    error = await _answer(
        httpserver,
        _paths("ledger")[0],
        503,
        {"code": "UPSTREAM_ERROR", "status": 503, "detail": "d"},
    )
    _assert_definite(error, retryable=True)


@pytest.mark.parametrize("status", [502, 504])
async def test_a_typed_code_at_502_or_504_still_proves_nothing(httpserver, status):
    # The gateway's own failures: the status decides before any code.
    error = await _answer(
        httpserver,
        _paths("withdraw")[0],
        status,
        {"code": "ACCOUNT_SHARD_UNAVAILABLE", "status": status, "detail": "d"},
    )
    assert mutation_outcome_unknown(error)
    assert not is_retryable_error(error)


@pytest.mark.parametrize(
    "name",
    ["AUTH_STEP_UP_PROOF_UNAVAILABLE", "AUTH_INTERNAL_ERROR", "AUTH_TEMPORARILY_UNAVAILABLE"],
)
def test_auth_code_under_unavailable_keeps_its_classification(name):
    # Authentication codes keep their own error and classification: only
    # AUTH_TEMPORARILY_UNAVAILABLE is retryable.
    detail = auth_pb2.AuthErrorDetail(code=auth_pb2.AuthErrorCode.Value(name))
    packed = Any()
    packed.Pack(detail)
    error = map_connect_error(ConnectError(Code.UNAVAILABLE, "m", details=[packed]))
    assert type(error) is PolyesterApiError
    assert auth_error_code(error) == name
    _assert_definite(error, retryable=name == "AUTH_TEMPORARILY_UNAVAILABLE")


@pytest.mark.parametrize("name", ["STEP_UP_PROOF_UNAVAILABLE", "AUTH_STEP_UP_PROOF_UNAVAILABLE"])
async def test_auth_code_in_a_503_problem_keeps_its_classification(httpserver, name):
    error = await _answer(
        httpserver,
        "system.v1.SystemService/GetTime",
        503,
        {"code": name, "status": 503, "detail": "d"},
        content_type="application/problem+json",
    )
    assert type(error) is PolyesterServerError
    assert mutation_outcome_unknown(error)
    assert not is_retryable_error(error)


# 3. Every published service's error detail surfaces its code.


@pytest.mark.parametrize("service", sorted(set(DETAILS) - {"triggers"}))
def test_every_service_error_detail_surfaces_its_code(service):
    enum = DETAILS[service].DESCRIPTOR.fields_by_name["code"].enum_type
    # A code whose contract neither asks for a retry nor leaves the outcome open.
    number = next(
        v.number
        for v in enum.values
        if v.number != 0
        and not v.name.endswith(("_OUTCOME_UNKNOWN", "TEMPORARILY_UNAVAILABLE", "_CONFLICT"))
    )
    packed = Any()
    packed.Pack(DETAILS[service](code=number))
    error = map_connect_error(ConnectError(Code.FAILED_PRECONDITION, "m", details=[packed]))
    assert getattr(error, "code", None) == enum.values_by_number[number].name
    _assert_definite(error, retryable=False)


def test_profile_error_detail_surfaces_its_code():
    packed = Any()
    packed.Pack(profile_pb2.ProfileErrorDetail(code=profile_pb2.PROFILE_URL_INVALID))
    error = map_connect_error(ConnectError(Code.INVALID_ARGUMENT, "m", details=[packed]))
    assert isinstance(error, PolyesterApiError)
    assert error.code == "PROFILE_URL_INVALID"
    _assert_definite(error, retryable=False)


# 4. Claims CONFLICT: "Retry the request."


@pytest.mark.parametrize("shape", ["rest", "connect"])
async def test_claims_conflict_is_definite_and_retryable(httpserver, shape):
    for path in _paths("claims"):
        body = (
            {"code": "CONFLICT", "status": 409, "detail": "d"}
            if shape == "rest"
            else _connect_body(_detail("claims", "CONFLICT"), "aborted")
        )
        error = await _answer(httpserver, path, 409, body)
        assert isinstance(error, PolyesterApiError)
        assert error.code == "ERROR_CODE_CONFLICT"
        _assert_definite(error, retryable=True)
        httpserver.clear()


async def test_a_transfer_conflict_stays_a_final_refusal(httpserver):
    for path in _paths("transfer"):
        error = await _answer(
            httpserver, path, 409, {"code": "CONFLICT", "status": 409, "detail": "d"}
        )
        assert error.code == "ERROR_CODE_CONFLICT"
        _assert_definite(error, retryable=False)
        httpserver.clear()


# 5. A REST code reads as the requested service's only. A service that does
# not define it, a service with no typed codes, or a procedure no service
# names leaves it unrecognised: outcome unknown at a 5xx, a refusal at a 4xx.

MONEY_WRITES = {
    "orders": "orders.v1.OrdersService/CreateOrder",
    "triggers": "triggers.v1.TriggersService/CreateTrigger",
    "withdraw": "chain.withdraw.v1.WithdrawService/CreateTradingWithdraw",
    "transfer": "transfer.v1.InternalTransferService/CreateInternalTransfer",
}


@pytest.mark.parametrize(
    "service,name",
    [
        ("orders", "CONFLICT"),
        ("triggers", "CONFLICT"),
        ("orders", "ACCOUNT_SHARD_UNAVAILABLE"),
        ("triggers", "QUOTE_UNAVAILABLE"),
        ("withdraw", "QUOTE_UNAVAILABLE"),
        ("withdraw", "ADDRESS_UNAVAILABLE"),
        ("transfer", "QUOTE_UNAVAILABLE"),
        ("transfer", "ADDRESS_UNAVAILABLE"),
        ("withdraw", "FEE_SCHEDULE_UNAVAILABLE"),
        ("transfer", "ACCOUNT_ROUTING_INVALID"),
        ("withdraw", "CLAIM_PAYOUT_UNAVAILABLE"),
        ("orders", "BATCH_OUTCOME_UNAVAILABLE"),
        ("transfer", "PRICE_BAND_STALE"),
    ],
)
@pytest.mark.parametrize("status", [500, 503])
async def test_another_services_code_on_a_money_write_at_a_5xx_is_outcome_unknown(
    httpserver, service, name, status
):
    error = await _answer(
        httpserver,
        MONEY_WRITES[service],
        status,
        {"code": name, "status": status, "detail": "d"},
        content_type="application/problem+json",
    )
    assert mutation_outcome_unknown(error), repr(error)
    assert not is_retryable_error(error), repr(error)
    assert error.code.removeprefix("ERROR_CODE_") == name


@pytest.mark.parametrize("path", ["system.v1.SystemService/GetTime", "nope.v1.Nothing/Call"])
@pytest.mark.parametrize("name", ["ACCOUNT_SHARD_UNAVAILABLE", "FEE_SCHEDULE_UNAVAILABLE"])
async def test_a_service_without_typed_codes_leaves_a_5xx_code_unrecognised(httpserver, path, name):
    error = await _answer(
        httpserver,
        path,
        503,
        {"code": name, "status": 503, "detail": "d"},
        content_type="application/problem+json",
    )
    assert mutation_outcome_unknown(error), repr(error)
    assert not is_retryable_error(error)


@pytest.mark.parametrize(
    "service,name", [("withdraw", "QUOTE_UNAVAILABLE"), ("orders", "ACCOUNT_SHARD_UNAVAILABLE")]
)
@pytest.mark.parametrize("status", [400, 409, 422])
async def test_another_services_code_at_a_4xx_is_a_refusal(httpserver, service, name, status):
    error = await _answer(
        httpserver,
        MONEY_WRITES[service],
        status,
        {"code": name, "status": status, "detail": "d"},
        content_type="application/problem+json",
    )
    assert isinstance(error, PolyesterApiError), repr(error)
    _assert_definite(error, retryable=False)


# 6. Only a code whose own contract status is unavailable reads as a retryable
# refusal when answered unavailable. Any other code keeps its earlier reading.


@pytest.mark.parametrize(
    "service,name",
    [
        ("orders", "NOT_FOUND"),
        ("orders", "BAD_PRICE"),
        ("withdraw", "CONFLICT"),
        ("withdraw", "SUBACCOUNT_NOT_FOUND"),
        ("transfer", "IDEMPOTENCY_CONFLICT"),
        ("transfer", "INSUFFICIENT_FUNDS"),
        ("claims", "CLAIM_UNAVAILABLE"),
        ("strategies", "BOT_NOT_FOUND"),
        ("quickswap", "IDEMPOTENCY_CONFLICT"),
    ],
)
@pytest.mark.parametrize("shape", ["rest", "connect"])
async def test_a_code_answered_unavailable_off_its_own_status_stays_outcome_unknown(
    httpserver, service, name, shape
):
    body = (
        {"code": name, "status": 503, "detail": "d"}
        if shape == "rest"
        else _connect_body(_detail(service, name))
    )
    for path in _paths(service):
        error = await _answer(httpserver, path, 503, body)
        assert mutation_outcome_unknown(error), repr(error)
        assert not is_retryable_error(error), repr(error)
        httpserver.clear()


@pytest.mark.parametrize("name", ["ALERT_NOT_FOUND", "REVISION_CONFLICT", "ALERT_LIMIT_REACHED"])
def test_an_alert_refusal_answered_unavailable_stays_a_final_refusal(name):
    error = _connect_error("alerts", name, Code.UNAVAILABLE)
    assert type(error) is PolyesterApiError
    _assert_definite(error, retryable=False)


# Answered aborted it is a final refusal, as any code is (section 13).
@pytest.mark.parametrize("connect_code", [Code.FAILED_PRECONDITION, Code.INTERNAL])
def test_an_alert_price_unavailable_stays_retryable_at_any_status(connect_code):
    error = _connect_error("alerts", "PRICE_UNAVAILABLE", connect_code)
    _assert_definite(error, retryable=True)


@pytest.mark.parametrize("connect_code", [Code.FAILED_PRECONDITION, Code.INTERNAL])
def test_an_alert_service_unavailable_off_unavailable_keeps_its_reading(connect_code):
    error = _connect_error("alerts", "SERVICE_UNAVAILABLE", connect_code)
    assert mutation_outcome_unknown(error)
    assert not is_retryable_error(error)


@pytest.mark.parametrize(
    "service,name",
    [
        ("withdraw", "ACCOUNT_SHARD_UNAVAILABLE"),
        ("ledger", "UPSTREAM_ERROR"),
        ("notifications", "SERVICE_UNAVAILABLE"),
        ("orders", "FEE_SCHEDULE_UNAVAILABLE"),
    ],
)
@pytest.mark.parametrize("connect_code", [Code.INTERNAL, Code.UNKNOWN])
def test_an_unavailable_code_behind_a_server_failure_keeps_its_reading(service, name, connect_code):
    error = _connect_error(service, name, connect_code)
    main = {  # as each reads for a status other than its own
        "withdraw": True,
        "ledger": False,
        "orders": False,
        "notifications": True,
    }[service]
    assert mutation_outcome_unknown(error) is main, repr(error)
    assert not is_retryable_error(error)


@pytest.mark.parametrize("name", ["ACCOUNT_SHARD_UNAVAILABLE", "FEE_UNAVAILABLE"])
async def test_a_recognised_code_at_rest_500_stays_outcome_unknown(httpserver, name):
    error = await _answer(
        httpserver,
        MONEY_WRITES["withdraw"],
        500,
        {"code": name, "status": 500, "detail": "d"},
        content_type="application/problem+json",
    )
    assert mutation_outcome_unknown(error)
    assert not is_retryable_error(error)


# 7. INTERNAL_ERROR: "the request failed because of an unexpected server
# error". The server can't say whether a write applied, at any status.


@pytest.mark.parametrize("service", ["orders", "triggers", "withdraw", "transfer", "claims"])
@pytest.mark.parametrize(
    "connect_code", [Code.INTERNAL, Code.FAILED_PRECONDITION, Code.UNAVAILABLE, Code.ABORTED]
)
def test_internal_error_is_outcome_unknown_at_any_status(service, connect_code):
    error = _connect_error(service, "INTERNAL_ERROR", connect_code)
    assert error.code == "ERROR_CODE_INTERNAL_ERROR"
    assert mutation_outcome_unknown(error), repr(error)
    assert not is_retryable_error(error)


@pytest.mark.parametrize("service", ["orders", "triggers", "withdraw", "transfer", "claims"])
@pytest.mark.parametrize("status", [400, 409, 500, 503])
async def test_internal_error_problem_is_outcome_unknown_at_any_status(httpserver, service, status):
    for path in _paths(service):
        error = await _answer(
            httpserver,
            path,
            status,
            {"code": "INTERNAL_ERROR", "status": status, "detail": "d"},
            content_type="application/problem+json",
        )
        assert mutation_outcome_unknown(error), repr(error)
        assert not is_retryable_error(error)
        httpserver.clear()


def test_auth_internal_error_keeps_its_reading():
    detail = auth_pb2.AuthErrorDetail(code=auth_pb2.AUTH_INTERNAL_ERROR)
    packed = Any()
    packed.Pack(detail)
    error = map_connect_error(ConnectError(Code.INTERNAL, "m", details=[packed]))
    assert type(error) is PolyesterApiError
    _assert_definite(error, retryable=False)


# 8. The orders codes the SDK already reads as final limits stay final,
# answered unavailable too: the contract marks each not retryable.


@pytest.mark.parametrize(
    "name",
    [
        "ORDER_SEQUENCE_EXHAUSTED",
        "TRIGGER_FIRE_LIMIT_REACHED",
        "ACCOUNT_RESERVATION_LIMIT_REACHED",
        "TRIGGER_LIMIT_EXCEEDED",
        "QUICKSWAP_CAPACITY_REACHED",
    ],
)
@pytest.mark.parametrize("connect_code", [Code.RESOURCE_EXHAUSTED, Code.UNAVAILABLE])
def test_final_order_limits_stay_final(name, connect_code):
    error = _connect_error("orders", name, connect_code)
    assert type(error) is PolyesterApiError
    _assert_definite(error, retryable=False)


def test_final_order_limits_are_not_retryable_in_the_contract():
    catalog = json.loads(
        (Path(__file__).parents[1] / "fixtures" / "retry_contract.json").read_text()
    )
    final = {c["code"]: c["retryable"] for c in catalog["resources"]}
    for name in (
        "ORDER_SEQUENCE_EXHAUSTED",
        "TRIGGER_FIRE_LIMIT_REACHED",
        "ACCOUNT_RESERVATION_LIMIT_REACHED",
        "TRIGGER_LIMIT_EXCEEDED",
        "QUICKSWAP_CAPACITY_REACHED",
    ):
        assert final[name] is False


def test_unavailable_status_table_matches_the_contract_code_table():
    # Every code the contract answers unavailable is one of a service's own
    # unavailable codes, and each of those the code table lists it answers
    # unavailable.
    rows = json.loads(
        (Path(__file__).parents[1] / "fixtures" / "rest_error_codes.json").read_text()
    )["codes"]
    contract = {r["code"] for r in rows if r["connect"] == "unavailable"}
    listed = {r["code"] for r in rows}
    assert contract <= UNAVAILABLE_STATUS_CODES
    assert {name for name in UNAVAILABLE_STATUS_CODES if name in listed} <= contract | {
        "SERVICE_UNAVAILABLE"
    }


@pytest.mark.parametrize("service", ["claims", "notifications"])
@pytest.mark.parametrize("shape", ["rest", "connect"])
async def test_service_unavailable_without_a_status_of_its_own_stays_outcome_unknown(
    httpserver, service, shape
):
    body = (
        {"code": "SERVICE_UNAVAILABLE", "status": 503, "detail": "d"}
        if shape == "rest"
        else _connect_body(_detail(service, "SERVICE_UNAVAILABLE"))
    )
    for path in _paths(service):
        error = await _answer(httpserver, path, 503, body)
        assert isinstance(error, PolyesterServerError), repr(error)
        assert mutation_outcome_unknown(error)
        assert not is_retryable_error(error)
        httpserver.clear()


# 9. A code read as retryable by its name alone counts only where the
# answering service defines it. Anywhere else it is unrecognised: a refusal
# that is not retryable at a 4xx, an unknown outcome at a 5xx.

NAME_RETRYABLE = [
    # (code, the status it is answered with, a money write whose service
    # does not define it)
    ("ACCOUNT_REPAIRING", 400, "withdraw"),
    ("ACCOUNT_REPAIRING", 400, "transfer"),
    ("DUST_BUSY", 429, "orders"),
    ("DUST_BUSY", 429, "triggers"),
    ("DUST_BUSY", 429, "withdraw"),
]


@pytest.mark.parametrize("name,status,service", NAME_RETRYABLE)
@pytest.mark.parametrize("shape", ["rest", "message"])
async def test_a_retryable_name_another_service_defines_is_a_final_refusal_at_a_4xx(
    httpserver, name, status, service, shape
):
    if shape == "rest":
        body = {"code": name, "status": status, "detail": "d"}
    else:
        connect = "resource_exhausted" if status == 429 else "failed_precondition"
        body = {"code": connect, "message": name}
    error = await _answer(httpserver, MONEY_WRITES[service], status, body)
    _assert_definite(error, retryable=False)


@pytest.mark.parametrize("name,status,service", NAME_RETRYABLE)
@pytest.mark.parametrize("shape", ["rest", "message"])
async def test_a_retryable_name_another_service_defines_at_a_5xx_is_outcome_unknown(
    httpserver, name, status, service, shape
):
    if shape == "rest":
        body = {"code": name, "status": 503, "detail": "d"}
    else:
        body = {"code": "unavailable", "message": name}
    error = await _answer(httpserver, MONEY_WRITES[service], 503, body)
    assert mutation_outcome_unknown(error), repr(error)
    assert not is_retryable_error(error)


@pytest.mark.parametrize(
    "name,status,service,shape",
    [
        ("ACCOUNT_REPAIRING", 400, "orders", "rest"),
        ("REQUEST_DEADLINE_EXCEEDED", 400, "triggers", "rest"),
        ("DUST_BUSY", 429, "transfer", "rest"),
        ("TWAP_CAPACITY_REACHED", 429, "orders", "rest"),
        # A ConnectRPC message names a code only under resource_exhausted,
        # and names no service: only the rate and capacity codes retry there.
        ("TWAP_CAPACITY_REACHED", 429, "orders", "message"),
    ],
)
async def test_a_retryable_name_of_the_answering_service_stays_retryable(
    httpserver, name, status, service, shape
):
    if shape == "rest":
        body = {"code": name, "status": status, "detail": "d"}
    else:
        body = {"code": "resource_exhausted", "message": name}
    error = await _answer(httpserver, MONEY_WRITES[service], status, body)
    _assert_definite(error, retryable=True)


@pytest.mark.parametrize("service", ["withdraw", "transfer", "orders"])
@pytest.mark.parametrize("name", ["TWAP_CAPACITY_REACHED", "SYSTEM_RATE_LIMITED", "OVERLOADED"])
@pytest.mark.parametrize("shape", ["rest", "message"])
async def test_a_rate_or_capacity_code_is_retryable_from_any_service_at_429(
    httpserver, service, name, shape
):
    body = (
        {"code": name, "status": 429, "detail": "d"}
        if shape == "rest"
        else {"code": "resource_exhausted", "message": name}
    )
    error = await _answer(httpserver, MONEY_WRITES[service], 429, body)
    _assert_definite(error, retryable=True)


@pytest.mark.parametrize("service", ["withdraw", "orders"])
@pytest.mark.parametrize("name,status", [("AUTH_TEMPORARILY_UNAVAILABLE", 503)])
async def test_auth_temporarily_unavailable_stays_retryable_on_any_service(
    httpserver, service, name, status
):
    error = await _answer(
        httpserver,
        MONEY_WRITES[service],
        status,
        {"code": name, "status": status, "detail": "d"},
        content_type="application/problem+json",
    )
    _assert_definite(error, retryable=True)


@pytest.mark.parametrize("service", ["withdraw", "orders"])
@pytest.mark.parametrize("status", [400, 500, 503])
async def test_auth_internal_error_problem_keeps_its_reading(httpserver, service, status):
    # AUTH_INTERNAL_ERROR is an authentication code: whatever reading it had,
    # it keeps (a server failure at a 5xx, a refusal at a 4xx).
    error = await _answer(
        httpserver,
        MONEY_WRITES[service],
        status,
        {"code": "AUTH_INTERNAL_ERROR", "status": status, "detail": "d"},
        content_type="application/problem+json",
    )
    assert mutation_outcome_unknown(error) is (status >= 500), repr(error)
    assert not is_retryable_error(error)


@pytest.mark.parametrize("status", [400, 409, 500, 503])
async def test_internal_error_from_the_auth_service_keeps_its_reading(httpserver, status):
    # REST names AUTH_INTERNAL_ERROR without its prefix. Answered by the auth
    # service, it is an auth code: a refusal at a 4xx, a server failure at a
    # 5xx.
    error = await _answer(
        httpserver,
        "auth.v1.AuthService/AcceptTerms",
        status,
        {"code": "INTERNAL_ERROR", "status": status, "detail": "d"},
        content_type="application/problem+json",
    )
    assert mutation_outcome_unknown(error) is (status >= 500), repr(error)
    assert not is_retryable_error(error)


# 10. A generic code leaves the outcome unknown before anything else is read:
# a backoff hint, field violations, an authentication or permission status,
# or a not-implemented status don't turn it into a refusal.

GENERIC_FIRST_CONNECT = [
    # (service, code, ConnectRPC code, with a backoff hint, with violations)
    ("orders", "UNAVAILABLE", Code.UNAVAILABLE, True, False),
    ("orders", "UNAVAILABLE", Code.RESOURCE_EXHAUSTED, True, False),
    ("orders", "UPSTREAM_ERROR", Code.RESOURCE_EXHAUSTED, True, False),
    ("orders", "INTERNAL_ERROR", Code.UNAVAILABLE, True, False),
    ("orders", "INTERNAL_ERROR", Code.INTERNAL, False, True),
    ("orders", "INTERNAL_ERROR", Code.INVALID_ARGUMENT, False, True),
    ("orders", "UNAVAILABLE", Code.PERMISSION_DENIED, False, False),
    ("orders", "UPSTREAM_ERROR", Code.UNAUTHENTICATED, False, False),
    ("orders", "UNAVAILABLE", Code.UNIMPLEMENTED, False, False),
    ("withdraw", "SERVICE_UNAVAILABLE", Code.PERMISSION_DENIED, False, False),
    ("transfer", "INTERNAL_ERROR", Code.UNAUTHENTICATED, False, False),
    ("withdraw", "INTERNAL_ERROR", Code.RESOURCE_EXHAUSTED, False, False),
    ("strategies", "SERVICE_UNAVAILABLE", Code.RESOURCE_EXHAUSTED, False, False),
    ("swap", "SERVICE_UNAVAILABLE", Code.PERMISSION_DENIED, False, False),
]


@pytest.mark.parametrize("service,name,connect_code,hint,violations", GENERIC_FIRST_CONNECT)
def test_a_generic_code_is_outcome_unknown_before_any_shortcut_over_connect(
    service, name, connect_code, hint, violations
):
    detail = _detail(service, name)
    if hint:
        detail.rate_limit.retry_after_ms = 1250
    if violations:
        detail.violations.add(field_path="order.price_ticks", rule_id="r", message="m")
    packed = Any()
    packed.Pack(detail)
    error = map_connect_error(ConnectError(connect_code, "m", details=[packed]))
    assert mutation_outcome_unknown(error), repr(error)
    assert not is_retryable_error(error), repr(error)


GENERIC_FIRST_REST = [
    # (service, code, HTTP status, extra problem fields)
    ("orders", "INTERNAL_ERROR", 500, {"violations": [{"fieldPath": "order.price"}]}),
    ("orders", "INTERNAL_ERROR", 400, {"violations": [{"fieldPath": "order.price"}]}),
    ("orders", "UNAVAILABLE", 503, {"rateLimit": {"retryAfterMs": 1250}}),
    ("orders", "UNAVAILABLE", 429, {"rateLimit": {"retryAfterMs": 1250}}),
    ("triggers", "UPSTREAM_ERROR", 401, {}),
    ("orders", "UNAVAILABLE", 403, {}),
    ("orders", "UPSTREAM_ERROR", 501, {}),
    ("withdraw", "SERVICE_UNAVAILABLE", 403, {}),
    ("transfer", "SERVICE_UNAVAILABLE", 401, {}),
    ("withdraw", "INTERNAL_ERROR", 429, {}),
]


@pytest.mark.parametrize("service,name,status,extra", GENERIC_FIRST_REST)
async def test_a_generic_code_is_outcome_unknown_before_any_shortcut_over_rest(
    httpserver, service, name, status, extra
):
    error = await _answer(
        httpserver,
        MONEY_WRITES[service],
        status,
        {"code": name, "status": status, "detail": "d", **extra},
        content_type="application/problem+json",
    )
    assert mutation_outcome_unknown(error), repr(error)
    assert not is_retryable_error(error), repr(error)


# 11. Claims CONFLICT is retryable at its own status only: aborted, HTTP 409.


@pytest.mark.parametrize(
    "connect_code,retryable",
    [
        (Code.ABORTED, True),
        (Code.FAILED_PRECONDITION, False),
        (Code.INVALID_ARGUMENT, False),
        (Code.ALREADY_EXISTS, False),
    ],
)
def test_claims_conflict_is_retryable_only_when_aborted(connect_code, retryable):
    error = _connect_error("claims", "CONFLICT", connect_code)
    assert error.code == "ERROR_CODE_CONFLICT"
    _assert_definite(error, retryable=retryable)


@pytest.mark.parametrize("status,retryable", [(409, True), (400, False), (412, False)])
async def test_claims_conflict_problem_is_retryable_only_at_409(httpserver, status, retryable):
    for path in _paths("claims"):
        error = await _answer(
            httpserver,
            path,
            status,
            {"code": "CONFLICT", "status": status, "detail": "d"},
            content_type="application/problem+json",
        )
        _assert_definite(error, retryable=retryable)
        httpserver.clear()


# 12. The orders final limits: answered by the orders or triggers service, a
# known refusal that is not retryable at any status, over both transports.
# The contract marks each one not retryable. From another service they are
# unrecognised, as any other service's code.

FINAL_ORDER_CODES = [
    "ORDER_SEQUENCE_EXHAUSTED",
    "TRIGGER_FIRE_LIMIT_REACHED",
    "QUICKSWAP_CAPACITY_REACHED",
    "ACCOUNT_RESERVATION_LIMIT_REACHED",
    "TRIGGER_LIMIT_EXCEEDED",
]
ALL_REST_STATUSES = [400, 401, 403, 404, 409, 412, 413, 422, 429, 500, 501, 502, 503, 504]


@pytest.mark.parametrize("name", FINAL_ORDER_CODES)
@pytest.mark.parametrize("status", ALL_REST_STATUSES)
@pytest.mark.parametrize("service", ["orders", "triggers"])
async def test_a_final_order_limit_problem_is_a_final_refusal_at_any_status(
    httpserver, name, status, service
):
    error = await _answer(
        httpserver,
        MONEY_WRITES[service],
        status,
        {"code": name, "status": status, "detail": "d"},
        content_type="application/problem+json",
    )
    _assert_definite(error, retryable=False)
    assert error.code.removeprefix("ERROR_CODE_") == name


@pytest.mark.parametrize("name", FINAL_ORDER_CODES)
@pytest.mark.parametrize("connect_code", list(Code))
def test_a_final_order_limit_detail_is_a_final_refusal_under_any_connect_code(name, connect_code):
    error = _connect_error("orders", name, connect_code)
    _assert_definite(error, retryable=False)


@pytest.mark.parametrize("name", FINAL_ORDER_CODES)
@pytest.mark.parametrize(
    "status,connect_code",
    [
        (429, "resource_exhausted"),
        (500, "internal"),
        (502, "unavailable"),
        (503, "unavailable"),
        (504, "unavailable"),
        (504, "deadline_exceeded"),
    ],
)
@pytest.mark.parametrize("service", ["orders", "triggers"])
async def test_a_final_order_limit_connect_answer_is_a_final_refusal_at_any_http_status(
    httpserver, name, status, connect_code, service
):
    error = await _answer(
        httpserver,
        MONEY_WRITES[service],
        status,
        _connect_body(_detail("orders", name), connect_code),
    )
    _assert_definite(error, retryable=False)
    # At 504 too the ConnectRPC error is read by the ConnectRPC mapping.
    assert isinstance(error, PolyesterApiError), repr(error)
    assert error.code == "ERROR_CODE_" + name


@pytest.mark.parametrize("name", FINAL_ORDER_CODES)
@pytest.mark.parametrize("status", ALL_REST_STATUSES)
@pytest.mark.parametrize("service", ["withdraw", "transfer"])
async def test_a_final_order_limit_from_another_service_is_unrecognised(
    httpserver, name, status, service
):
    error = await _answer(
        httpserver,
        MONEY_WRITES[service],
        status,
        {"code": name, "status": status, "detail": "d"},
        content_type="application/problem+json",
    )
    assert mutation_outcome_unknown(error) is (status >= 500), repr(error)
    assert not is_retryable_error(error)


# 13. A recognised code answered aborted (ConnectRPC ``aborted``, HTTP 409) is
# a known refusal that is not retryable, unless its contract asks for a retry
# at that status (claims CONFLICT). A backoff hint or a name that reads as
# retryable elsewhere doesn't change that. The generic codes and the
# outcome-unknown ones still leave the outcome unknown.

GENERIC_NAMES = {
    ("orders", "UNAVAILABLE"),
    ("orders", "UPSTREAM_ERROR"),
    ("orders", "INTERNAL_ERROR"),
    ("withdraw", "SERVICE_UNAVAILABLE"),
    ("withdraw", "INTERNAL_ERROR"),
    ("withdraw", "CONFLICT"),
    ("withdraw", "FUNDS_LOCK_CONFLICT"),
    ("withdraw", "WITHDRAWAL_UNRESOLVED"),
    ("withdraw", "ACCOUNT_SHARD_UNAVAILABLE"),
    ("withdraw", "CAPITAL_VIEW_UNAVAILABLE"),
    ("withdraw", "DESTINATION_VALIDATION_UNAVAILABLE"),
    ("withdraw", "FEE_UNAVAILABLE"),
    ("withdraw", "STEP_UP_UNAVAILABLE"),
    ("withdraw", "SUPPLY_UNAVAILABLE"),
    ("transfer", "SERVICE_UNAVAILABLE"),
    ("transfer", "INTERNAL_ERROR"),
    ("transfer", "FUNDS_LOCK_CONFLICT"),
    ("transfer", "ACCOUNT_SHARD_UNAVAILABLE"),
    ("transfer", "CAPITAL_VIEW_UNAVAILABLE"),
    ("transfer", "STEP_UP_UNAVAILABLE"),
    ("claims", "INTERNAL_ERROR"),
    ("swap", "SERVICE_UNAVAILABLE"),
    ("swap", "REQUEST_DEADLINE_EXCEEDED"),
    ("ai", "SERVICE_UNAVAILABLE"),
    ("strategies", "SERVICE_UNAVAILABLE"),
}


def _aborted_cases() -> list:
    cases = []
    for service in sorted(set(DETAILS) - {"triggers"}):
        enum = DETAILS[service].DESCRIPTOR.fields_by_name["code"].enum_type
        for value in enum.values:
            if value.number:
                cases.append(pytest.param(service, value.name, id=f"{service}/{value.name}"))
    cases.append(pytest.param("profile", "PROFILE_URL_INVALID", id="profile/PROFILE_URL_INVALID"))
    return cases


# Rate and capacity refusals: retryable.
RATE_CODES = {
    "OVERLOADED",
    "SYSTEM_RATE_LIMITED",
    "RATE_LIMIT_EXCEEDED",
    "PRICE_LEVELS_EXHAUSTED",
    "CLIENT_ORDER_IDS_EXHAUSTED",
    "CLIENT_ORDER_ID_CAPACITY_REACHED",
    "MARKET_LADDER_LIMIT_EXCEEDED",
    "MARKET_TRIGGER_LIMIT_EXCEEDED",
    "MARKET_TWAP_LIMIT_EXCEEDED",
    "NEW_ACCOUNT_CAPACITY_REACHED",
    "REQUEST_RECEIPTS_EXHAUSTED",
    "RESERVATION_CAPACITY_REACHED",
    "TRIGGER_CAPACITY_REACHED",
    "TRIGGER_CONTROL_SHARE_EXHAUSTED",
    "TWAP_CAPACITY_REACHED",
}
# Retryable only from the service that defines them.
OWN_SERVICE_RETRYABLE = {
    ("orders", "ACCOUNT_REPAIRING"),
    ("orders", "BORROW_CAPACITY_UNAVAILABLE"),
    ("orders", "CAPITAL_VIEW_UNAVAILABLE"),
    ("orders", "INDEX_PRICE_STALE"),
    ("orders", "LENDING_POOL_UNAVAILABLE"),
    ("orders", "REQUEST_DEADLINE_EXCEEDED"),
    ("orders", "REQUEST_TIMESTAMP_AHEAD"),
    # "Send the request again, with the same idempotency key."
    ("withdraw", "REQUEST_DEADLINE_EXCEEDED"),
    ("transfer", "REQUEST_DEADLINE_EXCEEDED"),
    ("transfer", "DUST_BUSY"),
    ("claims", "CONFLICT"),
    ("claims", "CLAIM_TEMPORARILY_UNAVAILABLE"),
}


def _aborted_expectation(
    service: str, name: str, *, hint: bool = False, rest: bool = False
) -> tuple[bool, bool]:
    """(outcome unknown, retryable) of ``name`` answered aborted, or at 409."""
    bare = name.removeprefix("ERROR_CODE_")
    if (service, bare) in GENERIC_NAMES or bare.endswith("_OUTCOME_UNKNOWN"):
        return True, False
    if service == "orders" and bare in FINAL_ORDER_CODES:
        return False, False
    if hint:
        return False, True
    if bare in RATE_CODES and (rest or service == "orders" or bare == "RATE_LIMIT_EXCEEDED"):
        return False, True
    if (service, bare) in OWN_SERVICE_RETRYABLE:
        return False, True
    if (service, bare) == ("alerts", "PRICE_UNAVAILABLE"):
        return False, True
    if (service, bare) == ("alerts", "SERVICE_UNAVAILABLE"):
        return True, False
    return False, False


@pytest.mark.parametrize("service,name", _aborted_cases())
@pytest.mark.parametrize("hint", [False, True])
def test_a_recognised_code_answered_aborted_is_a_final_refusal(service, name, hint):
    if service == "profile":
        detail = profile_pb2.ProfileErrorDetail(code=profile_pb2.ProfileErrorCode.Value(name))
    else:
        enum = DETAILS[service].DESCRIPTOR.fields_by_name["code"].enum_type
        detail = DETAILS[service](code=enum.values_by_name[name].number)
    if hint and service == "orders":
        detail.rate_limit.retry_after_ms = 1250
    packed = Any()
    packed.Pack(detail)
    error = map_connect_error(ConnectError(Code.ABORTED, "m", details=[packed]))
    unknown, retryable = _aborted_expectation(service, name, hint=hint and service == "orders")
    assert mutation_outcome_unknown(error) is unknown, repr(error)
    assert is_retryable_error(error) is retryable, repr(error)


ABORTED_REST_PATHS = {
    "orders": MONEY_WRITES["orders"],
    "triggers": MONEY_WRITES["triggers"],
    "withdraw": MONEY_WRITES["withdraw"],
    "transfer": MONEY_WRITES["transfer"],
    "claims": "claims.v1.ClaimsService/ClaimDailyReward",
    "strategies": "strategies.v1.StrategiesService/ReturnBotFunds",
}


def _aborted_rest_cases() -> list:
    cases = []
    for service in ABORTED_REST_PATHS:
        detail_service = "orders" if service == "triggers" else service
        enum = DETAILS[detail_service].DESCRIPTOR.fields_by_name["code"].enum_type
        for value in enum.values:
            if value.number:
                cases.append(pytest.param(service, value.name, id=f"{service}/{value.name}"))
    return cases


@pytest.mark.parametrize("service,name", _aborted_rest_cases())
async def test_a_recognised_code_answered_409_is_a_final_refusal(httpserver, service, name):
    bare = name.removeprefix("ERROR_CODE_")
    error = await _answer(
        httpserver,
        ABORTED_REST_PATHS[service],
        409,
        {"code": bare, "status": 409, "detail": "d", "rateLimit": {"retryAfterMs": 1250}},
        content_type="application/problem+json",
    )
    unknown, retryable = _aborted_expectation(
        "orders" if service == "triggers" else service, name, rest=True
    )
    assert mutation_outcome_unknown(error) is unknown, repr(error)
    assert is_retryable_error(error) is retryable, repr(error)


@pytest.mark.parametrize("hint", [False, True])
def test_an_unnamed_strategies_code_number_answered_aborted_is_a_final_refusal(hint):
    # A code number the Strategies enum of this SDK does not name.
    detail = _detail("strategies", _unknown_number("strategies"))
    if hint:
        detail.retry_after.seconds = 1
    packed = Any()
    packed.Pack(detail)
    error = map_connect_error(ConnectError(Code.ABORTED, "m", details=[packed]))
    _assert_definite(error, retryable=False)


@pytest.mark.parametrize("connect_code", [Code.UNAVAILABLE, Code.FAILED_PRECONDITION, Code.ABORTED])
def test_an_alert_price_unavailable_detail_is_retryable_at_any_status(connect_code):
    # No current price to record: nothing was created or changed.
    error = _connect_error("alerts", "PRICE_UNAVAILABLE", connect_code)
    _assert_definite(error, retryable=True)


async def test_an_alert_price_unavailable_problem_at_503_proves_no_refusal(httpserver):
    # Over REST its status names no code table entry: as before, a server
    # failure that proves nothing.
    for path in _paths("alerts"):
        error = await _answer(
            httpserver,
            path,
            503,
            {"code": "PRICE_UNAVAILABLE", "status": 503, "detail": "d"},
            content_type="application/problem+json",
        )
        assert mutation_outcome_unknown(error)
        assert not is_retryable_error(error)
        httpserver.clear()


# 14. The read order, table by table, over both transports: every generic
# code and every final order code under every ConnectRPC code and REST
# status, with a backoff hint, field violations, a rate-limit detail before or
# after, an authentication detail first, or a rate-limit member or header.

VARIANT_STATUSES = [400, 401, 403, 404, 409, 422, 429, 500, 501, 502, 503, 504]
CONNECT_VARIANTS = [
    "plain",
    "hint",
    "violations",
    "rate_limit_first",
    "rate_limit_last",
    "auth_first",
]
REST_VARIANTS = ["plain", "violations", "rate_limit", "retry_after"]
GENERIC_CODES = [
    ("orders", "UPSTREAM_ERROR"),
    ("orders", "UNAVAILABLE"),
    ("orders", "INTERNAL_ERROR"),
    ("withdraw", "SERVICE_UNAVAILABLE"),
    ("withdraw", "INTERNAL_ERROR"),
    ("withdraw", "CONFLICT"),
    ("withdraw", "FUNDS_LOCK_CONFLICT"),
    ("withdraw", "WITHDRAWAL_UNRESOLVED"),
    ("withdraw", "ACCOUNT_SHARD_UNAVAILABLE"),
    ("withdraw", "CAPITAL_VIEW_UNAVAILABLE"),
    ("withdraw", "DESTINATION_VALIDATION_UNAVAILABLE"),
    ("withdraw", "FEE_UNAVAILABLE"),
    ("withdraw", "STEP_UP_UNAVAILABLE"),
    ("withdraw", "SUPPLY_UNAVAILABLE"),
    ("transfer", "SERVICE_UNAVAILABLE"),
    ("transfer", "INTERNAL_ERROR"),
    ("transfer", "FUNDS_LOCK_CONFLICT"),
    ("transfer", "ACCOUNT_SHARD_UNAVAILABLE"),
    ("transfer", "CAPITAL_VIEW_UNAVAILABLE"),
    ("transfer", "STEP_UP_UNAVAILABLE"),
    ("claims", "INTERNAL_ERROR"),
    ("swap", "SERVICE_UNAVAILABLE"),
    ("swap", "REQUEST_DEADLINE_EXCEEDED"),
    ("ai", "SERVICE_UNAVAILABLE"),
    ("strategies", "SERVICE_UNAVAILABLE"),
]


def _variant_error(service: str, name: str, connect_code: Code, variant: str) -> BaseException:
    detail = _detail(service, name)
    if variant == "hint":
        detail.rate_limit.retry_after_ms = 1250
    if variant == "violations":
        detail.violations.add(field_path="price", rule_id="required", message="m")
    rate_limit = ratelimit_pb2.RateLimitDetail(retry_after_ms=1250)
    messages: list[Message] = [detail]
    if variant == "rate_limit_first":
        messages = [rate_limit, detail]
    if variant == "rate_limit_last":
        messages = [detail, rate_limit]
    if variant == "auth_first":
        auth = auth_pb2.AuthErrorDetail(code=auth_pb2.AUTH_TEMPORARILY_UNAVAILABLE)
        messages = [auth, detail]
    packed = []
    for message in messages:
        item = Any()
        item.Pack(message)
        packed.append(item)
    return map_connect_error(ConnectError(connect_code, "m", details=packed))


def _connect_variant_cases(codes: list[tuple[str, str]]) -> list:
    return [
        pytest.param(service, name, code, variant, id=f"{service}/{name}/{code.value}/{variant}")
        for service, name in codes
        for code in Code
        for variant in CONNECT_VARIANTS
        if service == "orders" or variant not in ("hint", "violations")
    ]


def _rest_problem(name: str, status: int, variant: str) -> tuple[dict, dict]:
    body: dict = {"code": name, "status": status, "detail": "d"}
    headers: dict = {}
    if variant == "violations":
        body["violations"] = [{"fieldPath": "price", "ruleId": "required", "message": "m"}]
    if variant == "rate_limit":
        body["rateLimit"] = {
            "reason": "ip",
            "retryAfterMs": "1500",
            "scope": "ACCOUNT",
        }
    if variant == "retry_after":
        headers["Retry-After"] = "1"
    return body, headers


@pytest.mark.parametrize("service,name,connect_code,variant", _connect_variant_cases(GENERIC_CODES))
def test_a_generic_code_is_outcome_unknown_whatever_else_the_connect_answer_carries(
    service, name, connect_code, variant
):
    error = _variant_error(service, name, connect_code, variant)
    assert mutation_outcome_unknown(error), repr(error)
    assert not is_retryable_error(error)


@pytest.mark.parametrize("service,name", GENERIC_CODES)
@pytest.mark.parametrize("variant", REST_VARIANTS)
async def test_a_generic_code_is_outcome_unknown_whatever_else_the_problem_carries(
    httpserver, service, name, variant
):
    for path in _paths(service):
        for status in VARIANT_STATUSES:
            body, headers = _rest_problem(name, status, variant)
            error = await _answer(
                httpserver,
                path,
                status,
                body,
                content_type="application/problem+json",
                headers=headers,
            )
            assert mutation_outcome_unknown(error), (status, repr(error))
            assert not is_retryable_error(error)
            httpserver.clear()


@pytest.mark.parametrize(
    "service,name,connect_code,variant",
    _connect_variant_cases([("orders", name) for name in FINAL_ORDER_CODES]),
)
def test_a_final_order_code_is_a_final_refusal_whatever_else_the_connect_answer_carries(
    service, name, connect_code, variant
):
    _assert_definite(_variant_error(service, name, connect_code, variant), retryable=False)


@pytest.mark.parametrize("name", FINAL_ORDER_CODES)
@pytest.mark.parametrize("variant", REST_VARIANTS)
@pytest.mark.parametrize("service", ["orders", "triggers", "withdraw", "transfer"])
async def test_a_final_order_code_problem_reads_by_its_service_whatever_else_it_carries(
    httpserver, name, variant, service
):
    for status in VARIANT_STATUSES:
        body, headers = _rest_problem(name, status, variant)
        error = await _answer(
            httpserver,
            MONEY_WRITES[service],
            status,
            body,
            content_type="application/problem+json",
            headers=headers,
        )
        # From another service the code is unrecognised: an unknown outcome
        # at a 5xx.
        unknown = service in ("withdraw", "transfer") and status >= 500
        assert mutation_outcome_unknown(error) is unknown, (status, repr(error))
        assert not is_retryable_error(error)
        httpserver.clear()


@pytest.mark.parametrize("connect_code", list(Code))
def test_claims_conflict_under_every_connect_code(connect_code):
    error = _connect_error("claims", "CONFLICT", connect_code)
    unknown = connect_code is Code.UNAVAILABLE
    assert mutation_outcome_unknown(error) is unknown, repr(error)
    assert is_retryable_error(error) is (connect_code is Code.ABORTED)


@pytest.mark.parametrize("status", VARIANT_STATUSES)
async def test_claims_conflict_problem_at_every_status(httpserver, status):
    for path in _paths("claims"):
        error = await _answer(
            httpserver,
            path,
            status,
            {"code": "CONFLICT", "status": status, "detail": "d"},
            content_type="application/problem+json",
        )
        unknown = status in (500, 502, 503, 504)
        assert mutation_outcome_unknown(error) is unknown, repr(error)
        assert is_retryable_error(error) is (status == 409)
        httpserver.clear()


@pytest.mark.parametrize("status", [400, 401, 403, 409, 503])
async def test_a_null_detail_is_a_malformed_answer_with_an_unknown_outcome(httpserver, status):
    error = await _answer(
        httpserver,
        MONEY_WRITES["orders"],
        status,
        {"code": "unauthenticated", "message": "m", "details": [None]},
    )
    assert mutation_outcome_unknown(error), repr(error)
    assert not is_retryable_error(error)


# A REST problem with field violations.

VIOLATIONS = [{"fieldPath": "order.price", "ruleId": "required", "message": "m"}]
ANY_PATHS = [
    MONEY_WRITES["orders"],
    MONEY_WRITES["withdraw"],
    "auth.v1.AuthService/AcceptTerms",
    "marketdata.v1.MarketDataService/GetCandles",
]


@pytest.mark.parametrize("path", ANY_PATHS)
@pytest.mark.parametrize("violations", [False, True])
@pytest.mark.parametrize("status", [400, 404, 409, 422, 429])
async def test_auth_temporarily_unavailable_problem_at_a_4xx_is_retryable(
    httpserver, path, violations, status
):
    body: dict = {"code": "AUTH_TEMPORARILY_UNAVAILABLE", "status": status, "detail": "d"}
    if violations:
        body["violations"] = VIOLATIONS
    error = await _answer(httpserver, path, status, body, content_type="application/problem+json")
    _assert_definite(error, retryable=True)


@pytest.mark.parametrize("path", ANY_PATHS)
@pytest.mark.parametrize("status", [500, 501])
async def test_auth_temporarily_unavailable_problem_with_violations_at_500_or_501_is_retryable(
    httpserver, path, status
):
    body = {
        "code": "AUTH_TEMPORARILY_UNAVAILABLE",
        "status": status,
        "detail": "d",
        "violations": VIOLATIONS,
    }
    error = await _answer(httpserver, path, status, body, content_type="application/problem+json")
    _assert_definite(error, retryable=True)


@pytest.mark.parametrize(
    "service,name,retryable",
    [
        ("orders", "BAD_PRICE", False),
        ("orders", "MIN_QTY", False),
        ("withdraw", "INSUFFICIENT_FUNDS", False),
        ("orders", "ACCOUNT_REPAIRING", True),
        ("triggers", "ACCOUNT_REPAIRING", True),
    ],
)
async def test_a_recognised_code_with_violations_at_500_is_a_refusal(
    httpserver, service, name, retryable
):
    error = await _answer(
        httpserver,
        MONEY_WRITES[service],
        500,
        {"code": name, "status": 500, "detail": "d", "violations": VIOLATIONS},
        content_type="application/problem+json",
    )
    _assert_definite(error, retryable=retryable)


@pytest.mark.parametrize(
    "service,name",
    [
        ("orders", "BAD_PRICE"),
        ("orders", "ACCOUNT_REPAIRING"),
        ("withdraw", "INSUFFICIENT_FUNDS"),
    ],
)
async def test_an_own_code_with_violations_at_502_is_outcome_unknown(httpserver, service, name):
    error = await _answer(
        httpserver,
        MONEY_WRITES[service],
        502,
        {"code": name, "status": 502, "detail": "d", "violations": VIOLATIONS},
        content_type="application/problem+json",
    )
    assert mutation_outcome_unknown(error), repr(error)
    assert not is_retryable_error(error)


# A REST 504: an outcome-unknown code the answer names anywhere comes before a
# final order code.

FINAL_NAMES = [
    "ORDER_SEQUENCE_EXHAUSTED",
    "TRIGGER_FIRE_LIMIT_REACHED",
    "ACCOUNT_RESERVATION_LIMIT_REACHED",
    "TRIGGER_LIMIT_EXCEEDED",
    "QUICKSWAP_CAPACITY_REACHED",
]
OUTCOME_DETAILS = [
    ("orders", "ORDER_CREATE_OUTCOME_UNKNOWN"),
    ("orders", "TRIGGER_CREATE_OUTCOME_UNKNOWN"),
    ("claims", "CLAIM_OUTCOME_UNKNOWN"),
]


@pytest.mark.parametrize("service", ["orders", "triggers"])
@pytest.mark.parametrize("final", FINAL_NAMES)
@pytest.mark.parametrize("detail_service,outcome", OUTCOME_DETAILS)
async def test_a_final_code_problem_at_504_with_an_outcome_unknown_detail_is_outcome_unknown(
    httpserver, service, final, detail_service, outcome
):
    detail = _detail(detail_service, outcome)
    if detail_service == "claims":
        detail.claim_id = "claim-1"
    body = {
        "code": final,
        "status": 504,
        "detail": "d",
        "details": _connect_body(detail)["details"],
    }
    error = await _answer(
        httpserver, MONEY_WRITES[service], 504, body, content_type="application/problem+json"
    )
    assert mutation_outcome_unknown(error), repr(error)
    assert not is_retryable_error(error)
    assert getattr(error, "code", None) == f"ERROR_CODE_{outcome}", repr(error)
    if detail_service == "claims":
        assert getattr(error, "claim_id", None) == "claim-1"


@pytest.mark.parametrize("service", ["orders", "triggers"])
@pytest.mark.parametrize("final", FINAL_NAMES)
async def test_a_final_code_problem_at_504_with_an_outcome_unknown_message_is_outcome_unknown(
    httpserver, service, final
):
    body = {
        "code": final,
        "status": 504,
        "detail": "d",
        "message": "ERROR_CODE_ORDER_CREATE_OUTCOME_UNKNOWN",
    }
    error = await _answer(
        httpserver, MONEY_WRITES[service], 504, body, content_type="application/problem+json"
    )
    assert mutation_outcome_unknown(error), repr(error)
    assert not is_retryable_error(error)


@pytest.mark.parametrize("service", ["orders", "triggers"])
@pytest.mark.parametrize("final", FINAL_NAMES)
async def test_a_final_code_problem_at_504_alone_is_a_final_refusal(httpserver, service, final):
    error = await _answer(
        httpserver,
        MONEY_WRITES[service],
        504,
        {"code": final, "status": 504, "detail": "d"},
        content_type="application/problem+json",
    )
    _assert_definite(error, retryable=False)


@pytest.mark.parametrize("status", [400, 409, 429, 500, 503])
async def test_an_outcome_unknown_message_is_read_only_at_504(httpserver, status):
    # Away from a 504 a problem's code decides, not its message.
    body = {
        "code": "ORDER_SEQUENCE_EXHAUSTED",
        "status": status,
        "detail": "d",
        "message": "ERROR_CODE_ORDER_CREATE_OUTCOME_UNKNOWN",
    }
    error = await _answer(
        httpserver, MONEY_WRITES["orders"], status, body, content_type="application/problem+json"
    )
    _assert_definite(error, retryable=False)


@pytest.mark.parametrize(
    "procedure,field,rule",
    [
        ("orders.v1.OrdersService/CreateOrder", "order", "required"),
        ("orders.v1.OrdersService/BatchCreateOrders", "items", "min_items"),
    ],
)
async def test_rest_create_without_an_order_or_items_is_a_validation_error(
    httpserver, procedure, field, rule
):
    # A REST create without an order, and a REST batch create without items,
    # answer 400 VALIDATION_ERROR naming the field and rule: they read as the
    # ConnectRPC answer, and as the SDK's own refusal of an empty batch.
    error = await _answer(
        httpserver,
        procedure,
        400,
        {
            "code": "VALIDATION_ERROR",
            "status": 400,
            "detail": "d",
            "violations": [{"fieldPath": field, "ruleId": rule, "message": "m"}],
        },
        content_type="application/problem+json",
    )
    assert error.code == "ERROR_CODE_VALIDATION_ERROR"
    assert [(v.field_path, v.rule_id) for v in error.violations] == [(field, rule)]
    assert not is_retryable_error(error)
    assert not mutation_outcome_unknown(error)


@pytest.mark.parametrize("code", ["PRICE_BAND_STALE", "PRICE_BAND_UNKNOWN"])
async def test_the_price_band_rest_route_at_503_is_a_refusal_to_retry(httpserver, code):
    # The price band read's REST route, GET /v1/spot/markets/{symbol}/price-band,
    # through the SDK's HTTP transport: its 503 reads as its ConnectRPC
    # procedure's does, a refusal that changed nothing, to retry.
    path = "/v1/spot/markets/BTC-USDT/price-band"
    httpserver.expect_request(path, method="GET").respond_with_data(
        json.dumps({"code": code, "status": 503, "detail": "retry after a second"}),
        status=503,
        content_type="application/problem+json",
    )
    transport = TransportFactory(TransportConfig(api_url=httpserver.url_for("").rstrip("/")))
    try:
        with pytest.raises(ConnectError) as caught:
            await transport._connect_http.get(httpserver.url_for(path))
    finally:
        await transport.aclose()
    error = map_connect_error(caught.value)
    assert is_retryable_error(error)
    assert not mutation_outcome_unknown(error)


@pytest.mark.parametrize("packed", [False, True])
def test_swap_internal_error_is_a_definite_failure(packed):
    # Swap INTERNAL_ERROR (20, ConnectRPC internal) changed nothing, as its
    # contract says: no Swap was created, reserved or canceled.
    detail = swap_pb2.ErrorDetail(code=swap_pb2.INTERNAL_ERROR)
    wire = detail
    if packed:
        wire = Any()
        wire.Pack(detail)
    error = map_connect_error(ConnectError(Code.INTERNAL, "unexpected", details=[wire]))
    assert isinstance(error, PolyesterServerError), repr(error)
    assert error.code == "INTERNAL_ERROR"
    assert not mutation_outcome_unknown(error)
    assert not is_retryable_error(error)
