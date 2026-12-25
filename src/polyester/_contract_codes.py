"""Which REST error codes the published contract defines."""

from __future__ import annotations

from typing import TYPE_CHECKING, Protocol, cast

from google.protobuf.message import DecodeError, Message

from polyester.gen.ai.v1 import assistant_pb2
from polyester.gen.alerts.v1 import price_alerts_pb2 as alerts_pb2
from polyester.gen.auth.v1 import auth_pb2, profile_pb2
from polyester.gen.chain.lifecycle.v1 import lifecycle_read_pb2
from polyester.gen.chain.withdraw.v1 import withdraw_pb2
from polyester.gen.claims.v1 import claims_pb2
from polyester.gen.integrators.v1 import integrators_pb2
from polyester.gen.ledger.read.v1 import ledger_read_pb2
from polyester.gen.lending.v1 import lending_pb2
from polyester.gen.marketdata.v1 import marketdata_pb2
from polyester.gen.marketoverview.v1 import marketoverview_pb2
from polyester.gen.notifications.v1 import notifications_pb2
from polyester.gen.orderbook.v1 import orderbook_pb2
from polyester.gen.orders.v1 import orders_pb2
from polyester.gen.polyester.api.v1 import request_error_pb2
from polyester.gen.polyester.ratelimit.v1 import types_pb2 as ratelimit_pb2
from polyester.gen.strategies.v1 import strategies_pb2
from polyester.gen.swap.quickswap.v1 import quickswap_pb2
from polyester.gen.swap.v1 import swap_pb2
from polyester.gen.transfer.v1 import internal_transfer_pb2 as transfer_pb2

if TYPE_CHECKING:
    from google._upb._message import EnumDescriptor as _UpbEnumDescriptor
    from google.protobuf.descriptor import EnumDescriptor

    # A generated enum's descriptor, from the pure-Python or the upb runtime.
    CodeEnum = EnumDescriptor | _UpbEnumDescriptor


class _CodedDetail(Protocol):
    @property
    def code(self) -> int: ...


def code_enum(detail: Message | type[Message]) -> CodeEnum:
    """The enum of a service or auth detail's ``code`` field, which every
    coded detail has."""
    enum = detail.DESCRIPTOR.fields_by_name["code"].enum_type
    if enum is None:
        raise TypeError(f"{detail.DESCRIPTOR.full_name}.code is not an enum")
    return enum


def detail_code(detail: Message) -> int:
    """The ``code`` number of a service or auth detail, a field every coded
    detail has."""
    return cast(_CodedDetail, detail).code


# Each published service's error detail, whose ``code`` is its service's
# error enum.
SERVICE_ERROR_DETAILS: tuple[type[Message], ...] = (
    orders_pb2.ErrorDetail,
    withdraw_pb2.ErrorDetail,
    transfer_pb2.ErrorDetail,
    ledger_read_pb2.ErrorDetail,
    claims_pb2.ErrorDetail,
    alerts_pb2.ErrorDetail,
    assistant_pb2.ErrorDetail,
    marketoverview_pb2.ErrorDetail,
    marketdata_pb2.ErrorDetail,
    orderbook_pb2.ErrorDetail,
    notifications_pb2.ErrorDetail,
    strategies_pb2.ErrorDetail,
    swap_pb2.ErrorDetail,
    quickswap_pb2.ErrorDetail,
    profile_pb2.ProfileErrorDetail,
    lifecycle_read_pb2.ErrorDetail,
    lending_pb2.ErrorDetail,
    integrators_pb2.IntegratorErrorDetail,
)

_ENUM_CODES = frozenset(
    name
    for enum in (
        auth_pb2.AuthErrorCode.DESCRIPTOR,
        *(code_enum(d) for d in SERVICE_ERROR_DETAILS),
    )
    for name in enum.values_by_name
)

# Contract REST codes that no generated error enum names.
_REST_ONLY_CODES = frozenset(
    {
        "API_KEY_POLICY_NOT_FOUND",
        "INVALID_BEFORE_TS_NS",
        "INVALID_END_TIME",
        "INVALID_LIMIT",
        "INVALID_OFFSET",
        "INVALID_ORDER_STATUS",
        "INVALID_PAGE_TOKEN",
        "INVALID_START_TIME",
        "INVALID_SYMBOL",
        "INVALID_TRIGGER_ID",
        "INVALID_TRIGGER_STATUS",
        "ORDER_ID_REQUIRED",
        "REQUEST_TOO_LARGE",
        "ROLE_SPOT_TRADE_DENY",
        # Any service, before anything else: this SDK version is older than
        # the environment accepts. The message says which to install.
        "SDK_VERSION_UNSUPPORTED",
        "SERVER_ERROR",
        "TRAILING_STOP_ORDER_TYPE_UNSUPPORTED",
        "TRIGGER_ID_REQUIRED",
    }
)

# An enum's zero value: "no code was provided", never a code of its own.
_PLACEHOLDER_CODES = frozenset(
    {"UNSPECIFIED", "ERROR_UNSPECIFIED", "ERROR_CODE_UNSPECIFIED", "AUTH_UNSPECIFIED"}
)

_CODED_DETAIL_TYPES: tuple[type[Message], ...] = (
    auth_pb2.AuthErrorDetail,
    *SERVICE_ERROR_DETAILS,
    ratelimit_pb2.RateLimitDetail,
    request_error_pb2.RequestErrorDetail,
)
_CODED_DETAILS: dict[str, type[Message]] = {
    detail.DESCRIPTOR.full_name: detail for detail in _CODED_DETAIL_TYPES
}


# The orders final limits, without ``ERROR_CODE_``: answered by the orders
# service (or the triggers service, which answers with its codes), a refusal
# that is not retryable at any status. The contract marks each not retryable.
FINAL_ORDER_CODES = frozenset(
    {
        "ORDER_SEQUENCE_EXHAUSTED",
        "TRIGGER_FIRE_LIMIT_REACHED",
        "QUICKSWAP_CAPACITY_REACHED",
        "ACCOUNT_RESERVATION_LIMIT_REACHED",
        "TRIGGER_LIMIT_EXCEEDED",
    }
)


def final_order_code(detail_type: str, value: bytes) -> str:
    """The name of an orders final limit an encoded orders detail carries
    (``ERROR_CODE_ORDER_SEQUENCE_EXHAUSTED``), or ``""``."""
    detail = decode_coded_detail(detail_type, value)
    if not isinstance(detail, orders_pb2.ErrorDetail):
        return ""
    value_desc = orders_pb2.ErrorCode.DESCRIPTOR.values_by_number.get(detail.code)
    if value_desc is None or value_desc.name.removeprefix("ERROR_CODE_") not in FINAL_ORDER_CODES:
        return ""
    return str(value_desc.name)


# How a reply's typed error code is read. Every table below is the same in
# each Polyester SDK: the generic set, the five final order codes, the codes
# whose own contract status is unavailable, and the services that answer them.

# Proto packages whose error enums name a service's codes. The triggers
# service answers with the orders codes.
_ORDERS = "orders.v1"
_CLAIMS = "claims.v1"
# What the price band read answers unavailable when no band is current: read
# again after a second.
PRICE_BAND_REFUSALS = frozenset({"PRICE_BAND_STALE", "PRICE_BAND_UNKNOWN"})
_PRICE_BAND_PROCEDURE = "/marketdata.v1.MarketDataService/GetPriceBand"
# What the auction read answers unavailable when no auction state is current.
_AUCTION_REFUSALS = frozenset({"AUCTION_STALE", "AUCTION_UNKNOWN"})
_AUCTION_PROCEDURE = "/marketdata.v1.MarketDataService/GetAuction"
_PACKAGE_CODES: dict[str, frozenset[str]] = {
    **{
        d.DESCRIPTOR.file.package: frozenset(code_enum(d).values_by_name)
        for d in SERVICE_ERROR_DETAILS
        if d is not profile_pb2.ProfileErrorDetail
    },
    "auth.v1": frozenset(
        {
            *auth_pb2.AuthErrorCode.DESCRIPTOR.values_by_name,
            *profile_pb2.ProfileErrorCode.DESCRIPTOR.values_by_name,
        }
    ),
    # Market data's codes come from its ErrorDetail above. The price band ones
    # are the price band read's alone, in a REST problem (service_answers) and
    # as a ConnectRPC message with no detail (is_price_band_refusal).
}

# The generic set: generic codes with which a service can answer a write it
# may already have applied. From its own service such a code leaves the
# outcome unknown under every status. Without ``ERROR_CODE_``.
GENERIC_OUTCOME_UNKNOWN_CODES: dict[str, frozenset[str]] = {
    _ORDERS: frozenset({"UPSTREAM_ERROR", "UNAVAILABLE", "INTERNAL_ERROR"}),
    # The withdraw contract says to send the same withdrawal again with the
    # same idempotency key on each of these: an earlier attempt may have moved
    # the funds.
    "chain.withdraw.v1": frozenset(
        {
            "SERVICE_UNAVAILABLE",
            "INTERNAL_ERROR",
            "CONFLICT",
            "FUNDS_LOCK_CONFLICT",
            "WITHDRAWAL_UNRESOLVED",
            "ACCOUNT_SHARD_UNAVAILABLE",
            "CAPITAL_VIEW_UNAVAILABLE",
            "DESTINATION_VALIDATION_UNAVAILABLE",
            "FEE_UNAVAILABLE",
            "STEP_UP_UNAVAILABLE",
            "SUPPLY_UNAVAILABLE",
        }
    ),
    # So does the internal transfer contract on these.
    "transfer.v1": frozenset(
        {
            "SERVICE_UNAVAILABLE",
            "INTERNAL_ERROR",
            "FUNDS_LOCK_CONFLICT",
            "ACCOUNT_SHARD_UNAVAILABLE",
            "CAPITAL_VIEW_UNAVAILABLE",
            "STEP_UP_UNAVAILABLE",
        }
    ),
    _CLAIMS: frozenset({"INTERNAL_ERROR"}),
    # An earlier attempt with the same idempotency key may have created the
    # Swap, or a cancel ended it: send the same request again.
    "swap.v1": frozenset({"SERVICE_UNAVAILABLE", "REQUEST_DEADLINE_EXCEEDED"}),
    "ai.v1": frozenset({"SERVICE_UNAVAILABLE"}),
    "strategies.v1": frozenset({"SERVICE_UNAVAILABLE"}),
    # The price alert service can answer it after its write committed.
    "alerts.v1": frozenset({"SERVICE_UNAVAILABLE"}),
    # Lending's own outcome-unknown code: the request may have been taken.
    "lending.v1": frozenset({"OUTCOME_UNKNOWN"}),
}

# The codes whose own contract status is unavailable (HTTP 503), without
# ``ERROR_CODE_``.
UNAVAILABLE_STATUS_CODES = frozenset(
    {
        "ACCOUNT_ROUTING_INVALID",
        "ACCOUNT_SHARD_UNAVAILABLE",
        "AUCTION_STALE",
        "AUCTION_UNKNOWN",
        "BATCH_OUTCOME_UNAVAILABLE",
        "CAPITAL_VIEW_UNAVAILABLE",
        "CELL_BACKLOGGED",
        "CELL_BOOK_FULL",
        "DESTINATION_VALIDATION_UNAVAILABLE",
        "FEE_SCHEDULE_UNAVAILABLE",
        "FEE_UNAVAILABLE",
        "INDEX_PRICE_STALE",
        "LENDING_POOL_UNAVAILABLE",
        "ORDER_MODIFY_IN_PROGRESS",
        "ORDER_PLACEMENT_PENDING",
        "PAIR_BACKLOGGED",
        "POLICY_UNAVAILABLE",
        "PRICE_BAND_STALE",
        "PRICE_BAND_UNKNOWN",
        "QUICKSWAP_ACCOUNT_OWNER_UNKNOWN",
        "QUICKSWAP_BROKER_ACCOUNT_UNAVAILABLE",
        "QUICKSWAP_BROKER_FEE_TERMS_UNAVAILABLE",
        "RATE_LIMIT_POLICY_UNAVAILABLE",
        "SERVICE_UNAVAILABLE",
        "SETTLEMENT_BACKLOGGED",
        "SHARD_BACKLOGGED",
        "STEP_UP_UNAVAILABLE",
        "SUPPLY_UNAVAILABLE",
        "TRIGGER_CONTROLS_BUSY",
        "TRIGGER_CONTROL_IN_PROGRESS",
        "UNAVAILABLE",
        "UPSTREAM_ERROR",
    }
)

# The services whose code, answered with its own unavailable status, is a
# refusal that changed nothing: those whose codes the contract's code table
# gives a status (orders and triggers, withdraw, internal transfers,
# ledger, and the market data and order book reads).
UNAVAILABLE_REFUSAL_SERVICES = frozenset(
    {
        _ORDERS,
        "chain.withdraw.v1",
        "transfer.v1",
        "ledger.read.v1",
        "marketdata.v1",
        "orderbook.v1",
    }
)

# Refusals that changed nothing and may be retried, read so only from the
# service that defines them.
RETRYABLE_REFUSAL_CODES: dict[str, frozenset[str]] = {
    _ORDERS: frozenset(
        {
            "ACCOUNT_REPAIRING",
            # No borrow capacity right now: lenders supply and borrowers repay.
            "BORROW_CAPACITY_UNAVAILABLE",
            # A margin check that cannot be made right now: "retry shortly",
            # whatever status answers it (each is in the unavailable set too).
            "CAPITAL_VIEW_UNAVAILABLE",
            "INDEX_PRICE_STALE",
            "LENDING_POOL_UNAVAILABLE",
            "REQUEST_DEADLINE_EXCEEDED",
            "REQUEST_TIMESTAMP_AHEAD",
        }
    ),
    "transfer.v1": frozenset({"DUST_BUSY"}),
}

# Refusals of one attempt alone, under any status: a request whose time limit
# passed before it was committed. This attempt moved no funds and changed
# nothing, but an earlier one with the same idempotency key may have moved
# them, so the same request is sent again with the same key, never a new one.
# ConnectRPC answers them deadline_exceeded and REST HTTP 503. The orders code
# of the same name is in RETRYABLE_REFUSAL_CODES.
ATTEMPT_REFUSED_CODES: dict[str, frozenset[str]] = {
    "chain.withdraw.v1": frozenset({"REQUEST_DEADLINE_EXCEEDED"}),
    "transfer.v1": frozenset({"REQUEST_DEADLINE_EXCEEDED"}),
}

# Retryable rate and capacity refusals: retryable from any service.
RETRYABLE_ADMISSION_CODES = frozenset(
    {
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
)

# Orders admission refusals a ConnectRPC unavailable answer can name in its
# message alone.
SPECIFIC_ADMISSION_REFUSALS = frozenset(
    {
        "FEE_SCHEDULE_UNAVAILABLE",
        "POLICY_UNAVAILABLE",
        "RATE_LIMIT_POLICY_UNAVAILABLE",
        "PAIR_BACKLOGGED",
        "CELL_BACKLOGGED",
        "SHARD_BACKLOGGED",
        "CELL_BOOK_FULL",
        "SETTLEMENT_BACKLOGGED",
        "ORDER_MODIFY_IN_PROGRESS",
        "ORDER_PLACEMENT_PENDING",
        "TRIGGER_CONTROLS_BUSY",
        "TRIGGER_CONTROL_IN_PROGRESS",
        "QUICKSWAP_ACCOUNT_OWNER_UNKNOWN",
    }
)

# Status names a REST problem can carry as its code without naming any
# service's code: the echo of its status.
STATUS_ECHO_CODES = frozenset(
    {"UNAVAILABLE", "DEADLINE_EXCEEDED", "ABORTED", "INTERNAL", "UNKNOWN", "DATA_LOSS"}
)

# REST problem codes that no generated error enum names, as every SDK reads
# them when it decides what a problem says.
_CONTRACT_REST_ONLY_CODES = frozenset(
    {
        "API_KEY_ACTION_DENY",
        "API_KEY_POLICY_NOT_FOUND",
        "INVALID_BEFORE_TS_NS",
        "INVALID_DEPTH",
        "INVALID_END_TIME",
        "INVALID_LIMIT",
        "INVALID_OFFSET",
        "INVALID_ORDER_STATUS",
        "INVALID_PAGE_TOKEN",
        "INVALID_START_TIME",
        "INVALID_SYMBOL",
        "INVALID_TRIGGER_ID",
        "INVALID_TRIGGER_STATUS",
        "ORDER_ID_REQUIRED",
        "REQUEST_TOO_LARGE",
        "ROLE_ACTION_DENY",
        "ROLE_SPOT_TRADE_DENY",
        # Any service, before anything else: this SDK version is older than
        # the environment accepts. The message says which to install.
        "SDK_VERSION_UNSUPPORTED",
        "SERVER_ERROR",
        "SUBACCOUNT_POLICY_DENY",
        "TRAILING_STOP_ORDER_TYPE_UNSUPPORTED",
        "TRIGGER_ID_REQUIRED",
    }
)
_CONTRACT_REST_ENUMS = (
    orders_pb2.ErrorCode.DESCRIPTOR,
    withdraw_pb2.ErrorCode.DESCRIPTOR,
    transfer_pb2.ErrorCode.DESCRIPTOR,
    ledger_read_pb2.ErrorCode.DESCRIPTOR,
)

RETRY = "retry"
UNKNOWN = "unknown"
SERVICE_READING = "service"


def bare_code(code: str) -> str:
    """``code`` without its ``ERROR_CODE_`` prefix."""
    return code.removeprefix("ERROR_CODE_")


def is_generic_outcome_unknown(package: str, code: str) -> bool:
    """Whether ``code`` is in the generic set of the service whose details
    are in proto ``package``."""
    return bare_code(code) in GENERIC_OUTCOME_UNKNOWN_CODES.get(package, frozenset())


def is_final_order_code(package: str, code: str) -> bool:
    """Whether ``code``, answered by the orders or triggers service, is one of
    the five final order codes."""
    return package == _ORDERS and bare_code(code) in FINAL_ORDER_CODES


def is_attempt_refused_code(package: str, code: str) -> bool:
    """Whether ``code``, answered by the service whose details are in proto
    ``package``, refuses one attempt alone (:data:`ATTEMPT_REFUSED_CODES`)."""
    return bare_code(code) in ATTEMPT_REFUSED_CODES.get(package, frozenset())


def attempt_refused_code(detail_type: str, value: bytes) -> str:
    """The name of a code that refuses one attempt alone
    (:func:`is_attempt_refused_code`) an encoded detail carries, or ``""``."""
    detail = decode_coded_detail(detail_type, value)
    if not isinstance(detail, (withdraw_pb2.ErrorDetail, transfer_pb2.ErrorDetail)):
        return ""
    known = code_enum(detail).values_by_number.get(detail_code(detail))
    if known is None or not is_attempt_refused_code(detail.DESCRIPTOR.file.package, known.name):
        return ""
    return str(known.name)


def classify_code(package: str, code: str, status: str | None) -> str:
    """What a reply carrying ``code``, a code of the service whose details are
    in proto ``package``, says where the code alone decides: ``UNKNOWN``,
    ``RETRY``, or ``SERVICE_READING`` (its service's mapping decides).
    ``status`` is the reply's ConnectRPC code (for REST, as
    :func:`answer_code` names the HTTP status)."""
    name = bare_code(code)
    if name.endswith("_OUTCOME_UNKNOWN") or is_generic_outcome_unknown(package, name):
        return UNKNOWN
    if is_attempt_refused_code(package, name):
        return RETRY
    if (
        status == "unavailable"
        and package in UNAVAILABLE_REFUSAL_SERVICES
        and name in UNAVAILABLE_STATUS_CODES
        and name != "ACCOUNT_ROUTING_INVALID"
    ):
        return RETRY
    if package == _CLAIMS and (
        name == "CLAIM_TEMPORARILY_UNAVAILABLE" or (name == "CONFLICT" and status == "aborted")
    ):
        return RETRY
    if status != "unavailable" and name in RETRYABLE_REFUSAL_CODES.get(package, frozenset()):
        return RETRY
    return SERVICE_READING


def answer_code(status: int) -> str | None:
    """The ConnectRPC code :func:`classify_code` reads for an HTTP status."""
    if status == 503:
        return "unavailable"
    if status == 409:
        return "aborted"
    if status >= 500:
        return "internal"
    return None


def is_price_band_refusal(procedure: str, status: str, message: str) -> bool:
    """Whether a ConnectRPC answer to ``procedure`` says that no price band is
    current. The message names no service, so only the price band read's own
    answer reads so: named by the answer to any other call, a write above all,
    the code proves nothing."""
    return (
        procedure == _PRICE_BAND_PROCEDURE
        and status == "unavailable"
        and message.strip() in PRICE_BAND_REFUSALS
    )


def _is_price_band_route(path: str) -> bool:
    """Whether ``path`` is the price band read's REST route."""
    parts = path.rstrip("/").split("/")
    return (
        len(parts) >= 5
        and parts[-5:-2] == ["v1", "spot", "markets"]
        and parts[-2] != ""
        and parts[-1] == "price-band"
    )


def service_answers(procedure: str, code: str) -> bool:
    """Whether the service of ``procedure`` defines the REST problem ``code``.
    The price band and auction codes are their own read's alone: no other
    market data call's (:func:`market_read_answers`)."""
    package = procedure_package(procedure)
    if bare_code(code) in PRICE_BAND_REFUSALS | _AUCTION_REFUSALS and not market_read_answers(
        procedure, package, code
    ):
        return False
    return bool(package) and names_code(package, code)


def is_single_read_code(code: str) -> bool:
    """Whether ``code`` is a price band or auction code, which one market data
    read alone answers (:func:`market_read_answers`)."""
    return bare_code(code) in PRICE_BAND_REFUSALS | _AUCTION_REFUSALS


def market_read_answers(procedure: str, package: str, code: str) -> bool:
    """Whether ``procedure`` is a read that answers ``code``, a code of the
    market data or order book service ``package``: the price band read for its
    codes, over its procedure or its REST route, the auction read for its own,
    and any read of that service for another. Named by the answer to any other
    call, or to one not known, a write above all, the code proves nothing, even
    in a typed detail."""
    name, called = bare_code(code), procedure.rstrip("/")
    if name in PRICE_BAND_REFUSALS:
        return called.endswith(_PRICE_BAND_PROCEDURE) or _is_price_band_route(procedure)
    if name in _AUCTION_REFUSALS:
        return called.endswith(_AUCTION_PROCEDURE)
    return procedure_package(procedure) == package


def procedure_package(procedure: str) -> str:
    """The proto package whose error details the service of ``procedure``
    (a path ending ``/package.Service/Method``) answers with, or ``""`` for a
    service with no typed error code. The triggers service answers with the
    orders codes. The price band read's REST route,
    ``/v1/spot/markets/{symbol}/price-band``, answers market data's codes."""
    if _is_price_band_route(procedure):
        return "marketdata.v1"
    parts = procedure.rstrip("/").split("/")
    if len(parts) < 2 or "." not in parts[-2]:
        return ""
    package = parts[-2].rsplit(".", 1)[0]
    if package == "triggers.v1":
        return _ORDERS
    return package if package in _PACKAGE_CODES else ""


def names_code(package: str, code: str) -> bool:
    """Whether one of ``package``'s error enums names ``code``, with or without
    its ``ERROR_CODE_`` or ``AUTH_`` prefix."""
    name = bare_code(code)
    names = _PACKAGE_CODES.get(package, frozenset())
    return any(c in names for c in (name, "ERROR_CODE_" + name, "AUTH_" + name))


# The orders codes retried at any status: "retry shortly", with no status.
RETRY_SHORTLY_ORDER_CODES = frozenset(
    {
        "BORROW_CAPACITY_UNAVAILABLE",
        "INDEX_PRICE_STALE",
        "LENDING_POOL_UNAVAILABLE",
        "CAPITAL_VIEW_UNAVAILABLE",
    }
)


def another_service_names(code: str) -> bool:
    """Whether a service other than orders and triggers names ``code``, as the
    withdraw and internal transfer services name their own
    ``CAPITAL_VIEW_UNAVAILABLE``."""
    return any(names_code(package, code) for package in _PACKAGE_CODES if package != _ORDERS)


def is_auth_code(code: str) -> bool:
    """Whether ``code``, with or without ``AUTH_``, is an auth.v1 code: an
    authentication answer any service can give."""
    return "AUTH_" + code.removeprefix("AUTH_") in auth_pb2.AuthErrorCode.DESCRIPTOR.values_by_name


def is_contract_rest_code(code: str) -> bool:
    """Whether the contract defines this REST problem ``code``, as every SDK
    reads it when it decides what a problem says."""
    if not code or code in _PLACEHOLDER_CODES:
        return False
    if code in _CONTRACT_REST_ONLY_CODES or code.endswith("_OUTCOME_UNKNOWN"):
        return True
    for name in (code, "ERROR_CODE_" + code):
        if any(name in enum.values_by_name for enum in _CONTRACT_REST_ENUMS):
            return True
    return any(
        name in auth_pb2.AuthErrorCode.DESCRIPTOR.values_by_name for name in (code, "AUTH_" + code)
    )


def is_placeholder_code(code: object) -> bool:
    """Whether a code is an enum's zero value, which names nothing."""
    return isinstance(code, str) and code in _PLACEHOLDER_CODES


def is_known_detail(detail_type: str) -> bool:
    """Whether this SDK decodes service details of type name ``detail_type``."""
    return detail_type in _CODED_DETAILS


def is_placeholder_detail(detail: Message) -> bool:
    """Whether a decoded service detail says nothing: no code and no backoff."""
    name = detail.DESCRIPTOR.full_name
    if name not in _CODED_DETAILS:
        return False
    if name == "polyester.ratelimit.v1.RateLimitDetail":
        return detail.ByteSize() == 0
    if (
        name == "orders.v1.ErrorDetail"
        and cast(orders_pb2.ErrorDetail, detail).rate_limit.ByteSize() > 0
    ):
        return False
    return detail_code(detail) == 0


def is_service_detail(detail_type: str) -> bool:
    """Whether ``detail_type`` names one service's typed error detail, which
    speaks for that service alone, whether or not this SDK decodes it.
    Authentication and request details are answered for every service."""
    package, _, name = detail_type.rpartition(".")
    return (
        name.endswith("ErrorDetail")
        and detail_type != "auth.v1.AuthErrorDetail"
        and not package.startswith("polyester.")
    )


def typed_code_name(detail: Message) -> str:
    """The code a service or auth detail names, or ``""`` for another detail
    or an unset code."""
    coded = detail.DESCRIPTOR.full_name in _CODED_DETAILS
    if not coded or "code" not in detail.DESCRIPTOR.fields_by_name or not detail_code(detail):
        return ""
    value = code_enum(detail).values_by_number.get(detail_code(detail))
    return str(value.name) if value is not None else future_code_label(detail)


def has_future_code(detail: Message) -> bool:
    """Whether a decoded service detail has a code this SDK's enum can't name.

    Its type shows that a service sent it, not what the code means: it could be
    a future refusal or a future unknown outcome.
    """
    field = detail.DESCRIPTOR.fields_by_name.get("code")
    if detail.DESCRIPTOR.full_name not in _CODED_DETAILS or field is None:
        return False
    code = detail_code(detail)
    return code != 0 and code not in code_enum(detail).values_by_number


def future_code_label(detail: Message) -> str:
    """The label a code from :func:`has_future_code` is reported under."""
    return f"UNKNOWN_ERROR_CODE({detail_code(detail)})"


def decode_coded_detail(detail_type: str, value: bytes) -> Message | None:
    """An encoded service detail, or ``None`` for another type or bad bytes."""
    message_type = _CODED_DETAILS.get(detail_type)
    if message_type is None:
        return None
    detail = message_type()
    try:
        detail.ParseFromString(value)
    except DecodeError:
        return None
    return detail


def outcome_unknown_code(detail_type: str, value: bytes) -> str:
    """The code of an encoded order or claim detail whose code ends in
    ``_OUTCOME_UNKNOWN``, or ``""``."""
    detail = decode_coded_detail(detail_type, value)
    if not isinstance(detail, (orders_pb2.ErrorDetail, claims_pb2.ErrorDetail)):
        return ""
    names = code_enum(detail).values_by_number
    if detail.code not in names:
        return ""
    name: str = names[detail.code].name
    return name if name.endswith("_OUTCOME_UNKNOWN") else ""


def carries_contract_code(detail_type: str, value: bytes) -> bool:
    """Whether an encoded detail is a service detail with a code this SDK can name."""
    detail = decode_coded_detail(detail_type, value)
    if detail is None:
        return False
    return not is_placeholder_detail(detail) and not has_future_code(detail)


def is_recognised_rest_code(code: str) -> bool:
    """Whether the contract defines this REST problem ``code``.

    A mutation's unknown outcome is recognised by its suffix, including one
    added to the contract after this SDK was generated.
    """
    if code in _PLACEHOLDER_CODES:
        return False
    return (
        code in _REST_ONLY_CODES
        or code in _ENUM_CODES
        or f"ERROR_CODE_{code}" in _ENUM_CODES
        or f"AUTH_{code}" in _ENUM_CODES
        or code.endswith("_OUTCOME_UNKNOWN")
    )
