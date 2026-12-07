"""Which REST error codes the published contract defines."""

from __future__ import annotations

from google.protobuf.descriptor import EnumDescriptor
from google.protobuf.message import DecodeError, Message

from polyester.gen.ai.v1 import assistant_pb2
from polyester.gen.alerts.v1 import price_alerts_pb2 as alerts_pb2
from polyester.gen.auth.v1 import auth_pb2, profile_pb2
from polyester.gen.chain.withdraw.v1 import withdraw_pb2
from polyester.gen.claims.v1 import claims_pb2
from polyester.gen.ledger.read.v1 import ledger_read_pb2
from polyester.gen.marketoverview.v1 import marketoverview_pb2
from polyester.gen.notifications.v1 import notifications_pb2
from polyester.gen.orders.v1 import orders_pb2
from polyester.gen.polyester.api.v1 import request_error_pb2
from polyester.gen.polyester.ratelimit.v1 import types_pb2 as ratelimit_pb2
from polyester.gen.strategies.v1 import strategies_pb2
from polyester.gen.swap.quickswap.v1 import quickswap_pb2
from polyester.gen.swap.v1 import swap_pb2
from polyester.gen.transfer.v1 import internal_transfer_pb2 as transfer_pb2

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
    notifications_pb2.ErrorDetail,
    strategies_pb2.ErrorDetail,
    swap_pb2.ErrorDetail,
    quickswap_pb2.ErrorDetail,
    profile_pb2.ProfileErrorDetail,
)

_ENUM_CODES = frozenset(
    name
    for enum in (
        auth_pb2.AuthErrorCode.DESCRIPTOR,
        *(d.DESCRIPTOR.fields_by_name["code"].enum_type for d in SERVICE_ERROR_DETAILS),
    )
    for name in enum.values_by_name
)

# A service's package -> its error enum, which says whether a REST problem's
# code is that service's. The triggers service answers with the orders detail.
_SERVICE_ERROR_ENUMS: dict[str, EnumDescriptor] = {
    d.DESCRIPTOR.file.package: d.DESCRIPTOR.fields_by_name["code"].enum_type
    for d in SERVICE_ERROR_DETAILS
    if d is not profile_pb2.ProfileErrorDetail
}
_SERVICE_ALIASES = {"triggers.v1": "orders.v1"}

# REST codes a service with no error enum answers unavailable, by its
# package: market data and the order book name theirs only in their REST
# catalogs.
_REST_ONLY_SERVICE_CODES: dict[str, frozenset[str]] = {
    "marketdata.v1": frozenset(
        {"UNAVAILABLE", "UPSTREAM_ERROR", "PRICE_BAND_STALE", "PRICE_BAND_UNKNOWN"}
    ),
    "orderbook.v1": frozenset({"UNAVAILABLE"}),
}

# Contract REST codes that no generated error enum names.
_REST_ONLY_CODES = frozenset(
    {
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
        "PAGE_TOKEN_INVALID",
        "PRICE_BAND_STALE",
        "PRICE_BAND_UNKNOWN",
        "REQUEST_TOO_LARGE",
        "ROLE_SPOT_TRADE_DENY",
        "SERVER_ERROR",
        "TRAILING_STOP_ORDER_TYPE_UNSUPPORTED",
        "TRIGGER_ID_REQUIRED",
    }
)


# An enum's zero value: "no code was provided", never a code of its own.
_PLACEHOLDER_CODES = frozenset({"UNSPECIFIED", "ERROR_CODE_UNSPECIFIED", "AUTH_UNSPECIFIED"})

_CODED_DETAIL_TYPES: tuple[type[Message], ...] = (
    auth_pb2.AuthErrorDetail,
    *SERVICE_ERROR_DETAILS,
    ratelimit_pb2.RateLimitDetail,
    request_error_pb2.RequestErrorDetail,
)
_CODED_DETAILS: dict[str, type[Message]] = {
    detail.DESCRIPTOR.full_name: detail for detail in _CODED_DETAIL_TYPES
}


def service_of_procedure(procedure: str) -> str | None:
    """The package of the service whose contract answers ``procedure``
    (``/orders.v1.OrdersService/CreateOrder`` -> ``orders.v1``), or ``None``."""
    parts = procedure.rstrip("/").split("/")
    if len(parts) < 2 or "." not in parts[-2]:
        return None
    package = parts[-2].rsplit(".", 1)[0]
    return _SERVICE_ALIASES.get(package, package)


def _service_enum_names(service: str | None, code: str) -> bool:
    """Whether ``service``'s error enum names the REST ``code``, with or
    without the ``ERROR_CODE_`` prefix."""
    enum = _SERVICE_ERROR_ENUMS.get(service or "")
    if enum is None or not code:
        return False
    for name in (code, f"ERROR_CODE_{code}"):
        value = enum.values_by_name.get(name)
        if value is not None and value.number != 0:
            return True
    return False


# Every service's codes but the auth service's own profile codes.
_SERVICE_ENUM_CODES = frozenset(
    name
    for d in SERVICE_ERROR_DETAILS
    if d is not profile_pb2.ProfileErrorDetail
    for name in d.DESCRIPTOR.fields_by_name["code"].enum_type.values_by_name
)


def is_auth_only_code(code: str) -> bool:
    """Whether a REST ``code`` names only an authentication code
    (``AUTH_SIGNATURE_INVALID`` or ``SIGNATURE_INVALID``), no service's."""
    if code in _REST_ONLY_CODES or code in _SERVICE_ENUM_CODES:
        return False
    if f"ERROR_CODE_{code}" in _SERVICE_ENUM_CODES:
        return False
    return code in _ENUM_CODES or f"AUTH_{code}" in _ENUM_CODES


def service_names_code(service: str | None, code: str) -> bool:
    """Whether ``service``'s own contract defines the REST problem ``code``."""
    return _service_enum_names(service, code) or code in (
        _REST_ONLY_SERVICE_CODES.get(service or "", frozenset())
    )


def is_status_echo(code: str, service: str | None) -> bool:
    """Whether a REST ``code`` only echoes the unavailable status: the shared
    catalog's ``UNAVAILABLE``, from a service with no such code of its own,
    which any layer can send. It names no decision."""
    return code == "UNAVAILABLE" and not service_names_code(service, code)


def is_placeholder_code(code: object) -> bool:
    """Whether a code is an enum's zero value, which names nothing."""
    return isinstance(code, str) and code in _PLACEHOLDER_CODES


def is_placeholder_detail(detail: Message) -> bool:
    """Whether a decoded service detail says nothing: no code and no backoff."""
    name = detail.DESCRIPTOR.full_name
    if name not in _CODED_DETAILS:
        return False
    if name == "polyester.ratelimit.v1.RateLimitDetail":
        return detail.ByteSize() == 0
    if name == "orders.v1.ErrorDetail" and detail.rate_limit.ByteSize() > 0:
        return False
    return detail.code == 0


def has_future_code(detail: Message) -> bool:
    """Whether a decoded service detail has a code this SDK's enum can't name.

    Its type shows that a service sent it, not what the code means: it could be
    a future refusal or a future unknown outcome.
    """
    field = detail.DESCRIPTOR.fields_by_name.get("code")
    if detail.DESCRIPTOR.full_name not in _CODED_DETAILS or field is None:
        return False
    return detail.code != 0 and detail.code not in field.enum_type.values_by_number


def future_code_label(detail: Message) -> str:
    """The label a code from :func:`has_future_code` is reported under."""
    return f"UNKNOWN_ERROR_CODE({detail.code})"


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
    names = detail.DESCRIPTOR.fields_by_name["code"].enum_type.values_by_number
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
