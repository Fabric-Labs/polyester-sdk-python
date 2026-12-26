from __future__ import annotations

import json
import re
from datetime import UTC
from typing import Any, cast

from connectrpc.errors import ConnectError
from google.protobuf.any_pb2 import Any as AnyMessage
from google.protobuf.json_format import MessageToDict
from google.protobuf.message import DecodeError, Message

from polyester._contract_codes import (
    SERVICE_ERROR_DETAILS,
    code_enum,
    detail_code,
    future_code_label,
    has_future_code,
    is_attempt_refused_code,
    is_placeholder_code,
    is_placeholder_detail,
    is_price_band_refusal,
    procedure_package,
    typed_code_name,
)
from polyester._precedence import (
    DEFINITE,
    RETRY,
    UNKNOWN,
    ConnectReading,
    DetailReading,
    is_batch_backlogged,
    is_rate_limit_authority_failure,
    read_connect_answer,
    read_problem_answer,
    rest_verdict,
)
from polyester._redact import redact_exception_chain
from polyester.codecs.decode.ratelimit import (
    rate_limit_detail_from_json,
    rate_limit_detail_from_proto,
    retry_after_seconds_from_detail,
)
from polyester.codecs.proto_helpers import (
    error_code_name,
    optional_timestamp_ceil,
    order_error_code,
    rfc3339_ceil,
    u128_to_str,
)
from polyester.codecs.public_id import id_text, render_public_ids
from polyester.codecs.timestamp_window import (
    deadline_horizon_from_json,
    deadline_horizon_from_proto,
    timestamp_window_from_json,
    timestamp_window_from_proto,
)
from polyester.errors import (
    AUTH_REPLAY_CAPACITY_EXHAUSTED,
    AUTH_SESSION_KIND_NOT_ALLOWED,
    AUTH_SUBACCOUNT_OWNER_ROLE_LOCKED,
    AUTH_TEMPORARILY_UNAVAILABLE,
    AUTH_TIMESTAMP_SKEW,
    CREDENTIAL_AUTH_ERROR_CODES,
    ORDER_PERMISSION_REFUSAL_CODES,
    RATE_LIMIT_AUTHORITY_UNAVAILABLE,
    REQUEST_TOO_LARGE,
    STATEMENT_HISTORY_UNAVAILABLE,
    TIMESTAMP_SKEW,
    PolyesterApiError,
    PolyesterAuthError,
    PolyesterError,
    PolyesterNotImplementedError,
    PolyesterRateLimitError,
    PolyesterResponseContractError,
    PolyesterRouteNotFoundError,
    PolyesterServerError,
    PolyesterSessionRequiredError,
    PolyesterStatementHistoryUnavailableError,
    PolyesterSubaccountOwnerRoleLockedError,
    PolyesterTimeoutError,
    PolyesterTimestampSkewError,
    PolyesterTransportError,
    PolyesterWithdrawError,
    _is_known_admission_refusal,
    auth_error_code_from_rest,
)
from polyester.gen.alerts.v1 import price_alerts_pb2 as alerts_pb2
from polyester.gen.auth.v1 import auth_pb2
from polyester.gen.buf.validate import validate_pb2
from polyester.gen.chain.withdraw.v1 import withdraw_pb2
from polyester.gen.claims.v1 import claims_pb2
from polyester.gen.ledger.read.v1 import ledger_read_pb2
from polyester.gen.marketdata.v1 import marketdata_pb2
from polyester.gen.orders.v1 import orders_pb2
from polyester.gen.polyester.api.v1 import request_error_pb2
from polyester.gen.polyester.ratelimit.v1 import types_pb2 as ratelimit_pb2
from polyester.gen.transfer.v1 import dust_conversion_pb2 as dust_pb2
from polyester.gen.transfer.v1 import internal_transfer_pb2 as transfer_pb2
from polyester.models.trading import OrderFieldViolation
from polyester.transport import (
    AMBIGUOUS_CONNECT_CODES,
    NO_ANSWER_ERRORS,
    ROUTE_NOT_FOUND_MESSAGES,
    UNREAD_ANSWER_ATTR,
    GatewayProblemError,
    SignedRedirectRefused,
)
from polyester.user_agent import cloudflare_1010_message, is_cloudflare_browser_ban

_EMPTY_ERROR_MESSAGE = "request failed without server error details"
# Said before the server's own words when it refuses a dry run for a field it
# does not know (see transport.codec_for_request).
_DRY_RUN_NOT_ACCEPTED = (
    "the server did not accept the dry run and nothing was applied: "
    "it does not know a field of this request"
)
_SERVER_FAILURE_CODES = AMBIGUOUS_CONNECT_CODES | {"internal", "unavailable", "deadline_exceeded"}
# Every published service's error detail -> its error enum.
_SERVICE_ERROR_ENUMS = {
    detail.DESCRIPTOR.full_name: code_enum(detail) for detail in SERVICE_ERROR_DETAILS
}


def _service_code_name(detail: Message) -> str:
    """A service detail's code as its enum names it, or ``UNKNOWN_ERROR_CODE(n)``
    for a number this SDK's enum does not define yet."""
    enum = _SERVICE_ERROR_ENUMS[detail.DESCRIPTOR.full_name]
    value = enum.values_by_number.get(detail_code(detail))
    return value.name if value is not None else future_code_label(detail)


def protobuf_to_public_dict(message: Message) -> dict[str, Any]:
    """``message`` as protobuf JSON (camelCase keys), every field the contract
    marks as a public ID written as its public ID (``ord_`` and base58),
    where protobuf JSON writes a ``fixed64`` as its decimal; "" when unset."""
    rendered = MessageToDict(
        message,
        preserving_proto_field_name=False,
        always_print_fields_with_no_presence=True,
    )
    render_public_ids(message, rendered)
    return rendered


_DETAIL_MESSAGES: tuple[type[Message], ...] = (
    auth_pb2.AuthErrorDetail,
    *SERVICE_ERROR_DETAILS,
    ratelimit_pb2.RateLimitDetail,
    request_error_pb2.RequestErrorDetail,
)

# claims.v1 codes answered unavailable whose outcome the contract states:
# nothing is paid now. "The claim reward is temporarily unavailable. Please
# try again later." and "Reward payouts for this campaign are paused. Today's
# claim is kept and paid automatically once payouts resume." Refusals with a
# known outcome, never server errors.
_CLAIM_PAYOUT_DELAY_CODES = frozenset(
    {"ERROR_CODE_CLAIM_TEMPORARILY_UNAVAILABLE", "ERROR_CODE_CLAIM_PAYOUT_UNAVAILABLE"}
)

# alerts.v1 codes whose own status is unavailable, raised as server errors.
_UNAVAILABLE_ALERT_CODES = frozenset({"PRICE_UNAVAILABLE", "SERVICE_UNAVAILABLE"})


def _unpack_error_detail(detail: Message) -> Message | None:
    if isinstance(detail, AnyMessage) or detail.DESCRIPTOR.full_name == "google.protobuf.Any":
        # An Any, by its class or its name.
        packed = cast(AnyMessage, detail)
        for message_type in _DETAIL_MESSAGES:
            # The stub types a message's DESCRIPTOR as either runtime's
            # descriptor, Any.Is as the pure-Python one; Is reads only its
            # full_name, which both have.
            if packed.Is(message_type.DESCRIPTOR):  # type: ignore[arg-type]
                unpacked = message_type()
                try:
                    packed.Unpack(unpacked)
                except DecodeError:
                    # Undecodable bytes prove nothing; the Connect code still stands.
                    return None
                return unpacked
        return None
    return detail


def _detail_type(detail: Message) -> str:
    """The type name of an error detail, raw or packed in an ``Any``."""
    if isinstance(detail, AnyMessage) or detail.DESCRIPTOR.full_name == "google.protobuf.Any":
        return cast(AnyMessage, detail).type_url.rsplit("/", 1)[-1]
    return detail.DESCRIPTOR.full_name


def _market_data_reason(exc: ConnectError) -> str | None:
    """The ``reason`` of the ``marketdata.v1.ErrorDetail`` ``exc`` carries,
    raw or packed in an ``Any``; ``None`` without one, or with an empty one."""
    for detail in exc.details:
        if isinstance(detail, AnyMessage) or detail.DESCRIPTOR.full_name == "google.protobuf.Any":
            packed = cast(AnyMessage, detail)
            if not packed.Is(marketdata_pb2.ErrorDetail.DESCRIPTOR):  # type: ignore[arg-type]
                continue
            unpacked = marketdata_pb2.ErrorDetail()
            try:
                packed.Unpack(unpacked)
            except DecodeError:
                continue
            return unpacked.reason or None
        if detail.DESCRIPTOR.full_name == "marketdata.v1.ErrorDetail":
            return cast(marketdata_pb2.ErrorDetail, detail).reason or None
    return None


def _dust_not_eligible(exc: ConnectError) -> dust_pb2.DustNotEligibleDetail | None:
    """The ``transfer.v1.DustNotEligibleDetail`` ``exc`` carries, raw or
    packed in an ``Any``; ``None`` without one."""
    for detail in exc.details:
        if isinstance(detail, AnyMessage) or detail.DESCRIPTOR.full_name == "google.protobuf.Any":
            packed = cast(AnyMessage, detail)
            if not packed.Is(dust_pb2.DustNotEligibleDetail.DESCRIPTOR):  # type: ignore[arg-type]
                continue
            unpacked = dust_pb2.DustNotEligibleDetail()
            try:
                packed.Unpack(unpacked)
            except DecodeError:
                continue
            return unpacked
        if detail.DESCRIPTOR.full_name == "transfer.v1.DustNotEligibleDetail":
            return cast(dust_pb2.DustNotEligibleDetail, detail)
    return None


def _field_path(path: validate_pb2.FieldPath) -> str:
    """A protovalidate field path as the server names it: field names joined
    by ``.``, each with its subscript (``legs[0]``, ``labels["key"]``)."""
    parts = []
    for element in path.elements:
        subscript = element.WhichOneof("subscript")
        if subscript is None:
            parts.append(element.field_name)
        elif subscript == "string_key":
            parts.append(f"{element.field_name}[{json.dumps(element.string_key)}]")
        elif subscript == "bool_key":
            parts.append(f"{element.field_name}[{str(element.bool_key).lower()}]")
        else:
            parts.append(f"{element.field_name}[{getattr(element, subscript)}]")
    return ".".join(parts)


def _request_violations(details) -> list[OrderFieldViolation]:
    """The field violations of the answer's request validation detail
    (``buf.validate.Violations``), empty when it has none."""
    for detail in details:
        if isinstance(detail, validate_pb2.Violations):
            violations = detail
        # Any.Is takes either runtime's descriptor (see _unpack_error_detail).
        elif isinstance(detail, AnyMessage) and detail.Is(
            validate_pb2.Violations.DESCRIPTOR  # type: ignore[arg-type]
        ):
            violations = validate_pb2.Violations()
            try:
                detail.Unpack(violations)
            except DecodeError:
                continue
        else:
            continue
        if violations.violations:
            return [
                OrderFieldViolation(
                    field_path=_field_path(item.field),
                    rule_id=item.rule_id,
                    message=item.message,
                )
                for item in violations.violations
            ]
    return []


_FINAL_RESOURCE_CODES = frozenset(
    [
        "ERROR_CODE_ORDER_SEQUENCE_EXHAUSTED",
        "ERROR_CODE_TRIGGER_FIRE_LIMIT_REACHED",
        "ERROR_CODE_QUICKSWAP_CAPACITY_REACHED",
        "ERROR_CODE_ACCOUNT_RESERVATION_LIMIT_REACHED",
        "ERROR_CODE_TRIGGER_LIMIT_EXCEEDED",
    ]
)


_RETRYABLE_RESOURCE_CODES = frozenset(
    [
        "ERROR_CODE_OVERLOADED",
        "ERROR_CODE_SYSTEM_RATE_LIMITED",
        "ERROR_CODE_RATE_LIMIT_EXCEEDED",
        "ERROR_CODE_PRICE_LEVELS_EXHAUSTED",
        "ERROR_CODE_CLIENT_ORDER_IDS_EXHAUSTED",
        "ERROR_CODE_CLIENT_ORDER_ID_CAPACITY_REACHED",
        "ERROR_CODE_MARKET_LADDER_LIMIT_EXCEEDED",
        "ERROR_CODE_MARKET_TRIGGER_LIMIT_EXCEEDED",
        "ERROR_CODE_MARKET_TWAP_LIMIT_EXCEEDED",
        "ERROR_CODE_NEW_ACCOUNT_CAPACITY_REACHED",
        "ERROR_CODE_REQUEST_RECEIPTS_EXHAUSTED",
        "ERROR_CODE_RESERVATION_CAPACITY_REACHED",
        "ERROR_CODE_TRIGGER_CAPACITY_REACHED",
        "ERROR_CODE_TRIGGER_CONTROL_SHARE_EXHAUSTED",
        "ERROR_CODE_TWAP_CAPACITY_REACHED",
        # transfer.v1: too many dust conversions in progress; retry shortly.
        # DUST_WINDOW_ACTIVE and DUST_DAILY_LIMIT, also resource_exhausted,
        # last hours and stay final refusals.
        "ERROR_CODE_DUST_BUSY",
    ]
)


def _rate_limit_error(
    message: str, *, proto_detail=None, code: str | None = None, order_detail=None
) -> PolyesterRateLimitError:
    detail = rate_limit_detail_from_proto(proto_detail)
    cause_code, level_index = _ladder_cause(order_detail)
    return PolyesterRateLimitError(
        message,
        retry_after=retry_after_seconds_from_detail(detail),
        detail=detail,
        code=code,
        cause_code=cause_code,
        level_index=level_index,
    )


def _ladder_cause(detail) -> tuple[str | None, int | None]:
    """An ``orders.v1.ErrorDetail``'s ``cause_code`` and ``level_index``, or
    ``None`` for each one it leaves unset (any other detail sets neither)."""
    if detail is None or detail.DESCRIPTOR.full_name != "orders.v1.ErrorDetail":
        return None, None
    cause = order_error_code(detail.cause_code) if detail.cause_code else None
    level = int(detail.level_index) if detail.HasField("level_index") else None
    return cause, level


_ORDER_ERROR_CODE_NAMES = frozenset(orders_pb2.ErrorCode.DESCRIPTOR.values_by_name)
_SERVICE_ERROR_CODE_NAMES = frozenset(
    name
    for descriptor in (
        withdraw_pb2.ErrorCode.DESCRIPTOR,
        transfer_pb2.ErrorCode.DESCRIPTOR,
        ledger_read_pb2.ErrorCode.DESCRIPTOR,
        claims_pb2.ErrorCode.DESCRIPTOR,
    )
    for name in descriptor.values_by_name
    # Every service's size refusal reads as REQUEST_TOO_LARGE.
    if name != "ERROR_CODE_REQUEST_TOO_LARGE"
)
_AUTH_ERROR_CODE_NAMES = frozenset(auth_pb2.AuthErrorCode.DESCRIPTOR.values_by_name)


def _error_code_from_rest(code: str) -> str:
    """``SAME_SOURCE_DESTINATION`` -> ``ERROR_CODE_SAME_SOURCE_DESTINATION``.

    A code of any service's ``ErrorCode`` reads as its typed ConnectRPC detail
    does. A non-order code the auth service also names, such as
    ``INVALID_REQUEST``, can't be told apart over REST and stays as sent, so
    :func:`~polyester.errors.auth_error_code` still reads it. Unknown codes
    stay as sent.
    """
    prefixed = code if code.startswith("ERROR_CODE_") else f"ERROR_CODE_{code}"
    if prefixed in _ORDER_ERROR_CODE_NAMES:
        return prefixed
    if prefixed in _SERVICE_ERROR_CODE_NAMES and f"AUTH_{code}" not in _AUTH_ERROR_CODE_NAMES:
        return prefixed
    return code


def _rest_violations(items: list[dict[str, object]]) -> list[OrderFieldViolation]:
    return [
        OrderFieldViolation(
            field_path=str(item.get("fieldPath") or item.get("field_path") or ""),
            rule_id=str(item.get("ruleId") or item.get("rule_id") or ""),
            message=str(item.get("message") or ""),
        )
        for item in items
    ]


def _map_gateway_problem(exc: GatewayProblemError):
    """Map a REST problem body the gateway answered instead of a Connect error."""
    return _map_rest_problem(exc)


def _map_rest_problem(exc: GatewayProblemError):
    code = exc.code.value
    message = exc.detail or exc.problem_code
    if exc.problem_code.endswith("_OUTCOME_UNKNOWN"):
        # The business outcome takes precedence over the HTTP failure code.
        unknown = PolyesterApiError(
            message,
            code=_error_code_from_rest(exc.problem_code),
            violations=_rest_violations(exc.violations),
        )
        unknown.claim_id = exc.claim_id or None
        return unknown
    if exc.http_status == 504 and exc.code.value == "deadline_exceeded":
        # A ConnectRPC deadline_exceeded at 504: the request's deadline.
        return PolyesterTimeoutError(message or "deadline exceeded")
    if exc.http_status == 504:
        # Whatever code its body names, a 504 is an unknown outcome (see the
        # transport): never a retryable refusal.
        return PolyesterServerError(
            message or "Gateway Timeout",
            code=exc.problem_code or None,
            status_code=504,
            retry_after=exc.retry_after,
        )
    order_code = _error_code_from_rest(exc.problem_code)
    if order_code in _RETRYABLE_RESOURCE_CODES:
        # A rate-limit problem's ``rate_limit`` object, whichever side refused;
        # its retry_after_ms comes before the response headers.
        detail = rate_limit_detail_from_json(exc.rate_limit)
        retry_after = retry_after_seconds_from_detail(detail)
        return PolyesterRateLimitError(
            message,
            retry_after=exc.retry_after if retry_after is None else retry_after,
            detail=detail,
            code=order_code,
        )
    if exc.problem_code in ("REPLAY_CAPACITY_EXHAUSTED", AUTH_REPLAY_CAPACITY_EXHAUSTED):
        # Valid credentials, not processed: a retryable rate refusal that
        # takes Retry-After only when the response names one.
        return PolyesterRateLimitError(
            message, retry_after=exc.retry_after, code=AUTH_REPLAY_CAPACITY_EXHAUSTED
        )
    if exc.http_status == 429:
        return PolyesterApiError(message, code=order_code)
    if code == "unimplemented" and exc.http_status == 501:
        return PolyesterNotImplementedError(message, code=order_code)
    if exc.problem_code == AUTH_SESSION_KIND_NOT_ALLOWED:
        return PolyesterSessionRequiredError(
            exc.detail or "interactive session required", status_code=exc.http_status
        )
    if code in ("unauthenticated", "permission_denied") or (
        order_code in ORDER_PERMISSION_REFUSAL_CODES
    ):
        # The detail names what to fix, for example the API-key policy
        # action to grant ("api key policy does not allow READ_AUTO_WITHDRAW").
        # A service code reads as its typed ConnectRPC detail does
        # (POLICY_MARKET_DENY is ERROR_CODE_POLICY_MARKET_DENY), whichever
        # transport answered.
        return PolyesterAuthError(
            message,
            status_code=exc.http_status,
            code=auth_error_code_from_rest(exc.problem_code) or order_code or code,
        )
    if exc.http_status == 503 and order_code == "ERROR_CODE_ACCOUNT_ROUTING_INVALID":
        return PolyesterApiError(message, code=order_code)
    if is_attempt_refused_code(
        procedure_package(getattr(exc, "procedure", "") or ""), exc.problem_code
    ):
        # As its ConnectRPC detail reads: this attempt was not committed.
        return PolyesterApiError(message, code=order_code)
    if order_code in _CLAIM_PAYOUT_DELAY_CODES:
        # As its ConnectRPC detail reads: nothing is paid now.
        return PolyesterApiError(message, code=order_code)
    if exc.problem_code == AUTH_TEMPORARILY_UNAVAILABLE:
        # Authentication could not run, so nothing was processed: the same
        # retryable refusal as the ConnectRPC AuthErrorDetail, never an
        # unknown outcome.
        return PolyesterApiError(message, code=AUTH_TEMPORARILY_UNAVAILABLE)
    if code in ("unavailable", "internal"):
        return PolyesterServerError(
            message,
            code=order_code or None,
            status_code=exc.http_status,
            retry_after=exc.retry_after,
        )
    if code in ("resource_exhausted", "unknown"):
        return None
    if order_code == STATEMENT_HISTORY_UNAVAILABLE:
        # The problem names where the account history starts, as the
        # ConnectRPC detail's history_available_from does.
        return PolyesterStatementHistoryUnavailableError(
            message,
            raw=exc.problem,
            history_available_from=rfc3339_ceil(exc.history_available_from),
        )
    error = PolyesterApiError(
        message,
        code=order_code,
        violations=_rest_violations(exc.violations),
        cause_code=_error_code_from_rest(exc.cause_code) if exc.cause_code else None,
        level_index=exc.level_index,
    )
    error.deadline_horizon = deadline_horizon_from_json(getattr(exc, "deadline_horizon", None))
    return error


# The longest a refusal's ``Retry-After`` holds a reconnect back: a longer one,
# or a far-future HTTP-date read on a skewed clock, waits this long instead.
RETRY_AFTER_MAX_DELAY = 24 * 60 * 60.0


def reconnect_delay(error: BaseException | None, backoff: float) -> float:
    """How long a stream waits before it reconnects or subscribes again after
    ``error``: its ``backoff``, or the ``Retry-After`` the refusal asked for
    when that is longer, up to ``RETRY_AFTER_MAX_DELAY``. ``None``, or an
    error that asked for no delay, waits the backoff."""
    if error is None:
        return backoff
    return max(backoff, min(retry_delay(error, backoff), RETRY_AFTER_MAX_DELAY))


def retry_delay(error: BaseException, fallback: float) -> float:
    """How long a retry of a safe read waits after ``error``: ``fallback``, or
    the delay the answer asked for (``retry_after``) when that is longer.

    Every SDK retry loop reads the delay here, from the one place the SDK
    keeps it.
    """
    mapped = map_connect_error(error) if isinstance(error, ConnectError) else error
    asked = getattr(mapped, "retry_after", None)
    if isinstance(asked, int | float) and not isinstance(asked, bool) and asked > fallback:
        return float(asked)
    return fallback


def map_connect_error(exc: ConnectError):
    # Every SDK error raised for a call is mapped here: redact the Connect
    # error and its causes once, so nothing in the chain prints a credential.
    redact_exception_chain(exc)
    unread = _unread_answer(exc)
    if unread is not None:
        # The deadline passed while a failed answer's body was read: that
        # answer, read by its status alone, is the error.
        unread.__cause__ = exc
        exc = unread
    reading = _read_answer(exc)
    mapped = _map_connect_error(exc, reading)
    deciding = reading.deciding if reading is not None else None
    if reading is not None and deciding is not None and isinstance(mapped, PolyesterError):
        mapped = _with_deciding_detail(exc, mapped, deciding)
    if (
        reading is not None
        and reading.verdict == UNKNOWN
        and isinstance(mapped, PolyesterAuthError)
    ):
        # An unknown outcome is no refusal of the credentials.
        mapped = _as_server_error(mapped)
    # The answer's delay, captured once by the transport, rides on whatever
    # error it maps to.
    if isinstance(mapped, PolyesterError):
        if mapped.retry_after is None:
            mapped.retry_after = getattr(exc, "retry_after", None)
        # The status reported is the answer's own, which the transport
        # captured for every answer: it wins over one the mapping read a
        # Connect code as. Classification keeps the mapping's.
        http_status = getattr(exc, "http_status", None)
        if http_status is not None:
            mapped._admission_status = mapped.status_code
            mapped.status_code = http_status
        # How the answer reads, in the order every SDK reads it: the mapping
        # above only chose the exception class.
        mapped._verdict = reading.verdict if reading is not None else None
        if mapped._verdict == RETRY and is_batch_backlogged(
            getattr(exc, "procedure", "") or "", getattr(mapped, "code", None)
        ):
            mapped._verdict = UNKNOWN
    if isinstance(mapped, PolyesterApiError):
        mapped.reason = _market_data_reason(exc)
        dust_detail = _dust_not_eligible(exc)
        if dust_detail is not None and not mapped._foreign_code:
            # Imported here: polyester.codecs.decode imports this module.
            from polyester.codecs.decode.dust import dust_not_eligible_from_proto

            mapped.dust_not_eligible = dust_not_eligible_from_proto(dust_detail)
            mapped.dust_payout_rounds_to_zero = dust_detail.payout_rounds_to_zero
    if isinstance(exc, GatewayProblemError):
        mapped.problem = exc.problem
    # The mapped error holds what it decoded from the answer too, such as a
    # rate-limit detail from a binary detail.
    redact_exception_chain(mapped)
    return mapped


def _unread_answer(exc: ConnectError) -> ConnectError | None:
    """The failed answer a deadline cut off while its body was read, if any."""
    if exc.code.value != "deadline_exceeded":
        return None
    seen: set[int] = set()
    link: BaseException | None = exc
    while link is not None and id(link) not in seen:
        seen.add(id(link))
        unread = getattr(link, UNREAD_ANSWER_ATTR, None)
        if isinstance(unread, ConnectError):
            return unread
        link = link.__cause__ or link.__context__
    return None


def _auth_status(exc: ConnectError) -> int | None:
    return {"unauthenticated": 401, "permission_denied": 403}.get(exc.code.value)


def _is_policy_permission_refusal(code_name: str, exc: ConnectError) -> bool:
    """A sub-account policy code refuses the caller's credentials or scope only
    when its status does (``permission_denied`` or ``unauthenticated``, such as
    ``POLICY_SPOT_TRADE_DENY``). Decided by status, never by the name alone."""
    return "POLICY" in code_name and exc.code.value in ("permission_denied", "unauthenticated")


def _is_no_answer(exc: ConnectError) -> bool:
    """Whether the call failed before a complete HTTP answer: no answer's
    status was recorded, and the HTTP client's own failure is the cause. A
    deadline stays a timeout."""
    return (
        getattr(exc, "http_status", None) is None
        and exc.code.value in _SERVER_FAILURE_CODES - {"deadline_exceeded"}
        and isinstance(exc.__cause__, NO_ANSWER_ERRORS)
    )


def _as_server_error(refusal: PolyesterAuthError) -> PolyesterServerError:
    error = PolyesterServerError(str(refusal), code=refusal.code, status_code=refusal.status_code)
    error.retry_after = refusal.retry_after
    error._foreign_code = refusal._foreign_code
    return error


def _with_deciding_detail(
    exc: ConnectError, mapped: PolyesterError, deciding: DetailReading
) -> PolyesterError:
    """``mapped`` with what the detail that decided the answer says: another
    service's code at every status, and a rate limit's delay."""
    detail = deciding.detail
    code = typed_code_name(detail) if detail is not None else ""
    if isinstance(detail, ratelimit_pb2.RateLimitDetail) and is_rate_limit_authority_failure(
        detail
    ):
        code = RATE_LIMIT_AUTHORITY_UNAVAILABLE
    named = getattr(mapped, "code", None)
    if isinstance(exc, GatewayProblemError) or named == exc.code.value:
        # No code of a detail: a problem's, which this one outweighs, or the
        # status's own name.
        named = None
    if code and (not named or deciding.foreign):
        mapped.code = code  # type: ignore[attr-defined]
        mapped._foreign_code = deciding.foreign
    if mapped.retry_after is None:
        delays = [
            retry_after_seconds_from_detail(rate_limit_detail_from_proto(detail))
            for detail in map(_unpack_error_detail, exc.details)
            if isinstance(detail, ratelimit_pb2.RateLimitDetail)
        ]
        mapped.retry_after = max((d for d in delays if d is not None), default=None)
    return mapped


def _map_connect_error(exc: ConnectError, reading: ConnectReading | None):
    if isinstance(exc, SignedRedirectRefused):
        return exc.refusal
    if _is_no_answer(exc):
        # No answer, so no server error: the request may or may not have
        # reached the server.
        return PolyesterTransportError(exc.message or _EMPTY_ERROR_MESSAGE)
    if isinstance(exc, GatewayProblemError) and exc.http_status == 504:
        # Before any code-named refusal below: a 504 is an unknown outcome
        # whatever its body names (see _map_gateway_problem).
        mapped = _map_gateway_problem(exc)
        if mapped is not None:
            return mapped
    deciding = reading.deciding if reading is not None else None
    # A message is read only when no typed detail decided the answer.
    if deciding is None and (exc.message or "").strip() == TIMESTAMP_SKEW:
        return PolyesterTimestampSkewError(
            status_code=401 if exc.code.value == "unauthenticated" else None,
            timestamp_window=timestamp_window_from_json(getattr(exc, "timestamp_window", None)),
        )
    if deciding is None and (exc.message or "").strip() == AUTH_SUBACCOUNT_OWNER_ROLE_LOCKED:
        # A REST problem body (HTTP 412) the gateway answered instead of a
        # Connect error; see transport._raise_for_gateway_rejection.
        return PolyesterSubaccountOwnerRoleLockedError(
            status_code=412 if exc.code.value == "failed_precondition" else None
        )
    if isinstance(exc, GatewayProblemError):
        mapped = _map_gateway_problem(exc)
        if mapped is not None:
            return mapped
    error_message = exc.message or _EMPTY_ERROR_MESSAGE
    if getattr(exc, "dry_run_not_accepted", False):
        error_message = f"{_DRY_RUN_NOT_ACCEPTED}: {error_message}"
    # A detail with no code says nothing about the outcome, but its field
    # violations still name what to fix on a recognised Connect code.
    placeholder_violations: list[OrderFieldViolation] = []
    future_code: str | None = None
    if exc.details:
        decoded_details = [
            d for detail in exc.details if (d := _unpack_error_detail(detail)) is not None
        ]
        # A code this SDK can't name stands only behind a recognised refusal.
        # Behind a server failure, unavailable included, it could be a code
        # that leaves a mutation's outcome unknown: a server error names it.
        server_failure = exc.code.value in _SERVER_FAILURE_CODES
        if server_failure:
            future_code = min(
                (future_code_label(d) for d in decoded_details if has_future_code(d)), default=None
            )
        placeholder_violations = [
            OrderFieldViolation(
                field_path=item.field_path, rule_id=item.rule_id, message=item.message
            )
            for d in decoded_details
            if is_placeholder_detail(d) and d.DESCRIPTOR.full_name == "orders.v1.ErrorDetail"
            for item in cast(orders_pb2.ErrorDetail, d).violations
        ]
        unpacked = deciding.detail if deciding is not None else None
        if error_message.strip().endswith("_OUTCOME_UNKNOWN") and not (
            deciding is not None
            and (
                deciding.foreign
                or (unpacked is not None and typed_code_name(unpacked).endswith("_OUTCOME_UNKNOWN"))
            )
        ):
            return PolyesterApiError(
                error_message, code=_error_code_from_rest(error_message.strip())
            )
        request_violations = _request_violations(exc.details)
        if (
            unpacked is not None
            and not is_placeholder_detail(unpacked)
            and not (server_failure and has_future_code(unpacked))
        ):
            mapped = _map_error_detail(exc, unpacked, error_message, reading)
            if mapped is not None:
                return _with_request_violations(exc, mapped, request_violations)
        if (
            request_violations
            and exc.code.value == "invalid_argument"
            and not placeholder_violations
        ):
            # A request validation refusal names the fields to fix even
            # without a service code. An orders detail's own violations, code
            # 0 or not, stand first, and another Connect code keeps none.
            placeholder_violations = request_violations
    code = exc.code.value
    message_code = (exc.message or "").strip()
    if is_placeholder_code(message_code):
        message_code = ""
    if message_code.endswith("_OUTCOME_UNKNOWN"):
        return PolyesterApiError(error_message, code=_error_code_from_rest(message_code))
    order_code = _error_code_from_rest(message_code)
    if code == "unavailable" and order_code == "ERROR_CODE_ACCOUNT_ROUTING_INVALID":
        return PolyesterApiError(error_message, code=order_code)
    if code == "unavailable" and _is_known_admission_refusal(order_code):
        return PolyesterServerError(error_message, code=order_code, status_code=503)
    if is_price_band_refusal(getattr(exc, "procedure", "") or "", code, message_code):
        return PolyesterServerError(error_message, code=message_code, status_code=503)
    if code == "resource_exhausted":
        if order_code in _RETRYABLE_RESOURCE_CODES:
            return PolyesterRateLimitError(
                error_message, code=order_code, retry_after=getattr(exc, "retry_after", None)
            )
        # Only a typed RequestErrorDetail (or a REST problem) marks a request
        # too large: a message naming it stays a rate limit.
        if order_code != REQUEST_TOO_LARGE and (
            order_code in orders_pb2.ErrorCode.DESCRIPTOR.values_by_name
            or re.fullmatch(r"[A-Z][A-Z0-9_]*", message_code)
        ):
            return PolyesterApiError(error_message, code=order_code)
    if is_cloudflare_browser_ban(error_message):
        return PolyesterTransportError(cloudflare_1010_message())
    if code in ("unauthenticated", "permission_denied"):
        return PolyesterAuthError(
            error_message,
            code=auth_error_code_from_rest((exc.message or "").strip()) or code,
            status_code=_auth_status(exc),
        )
    if code in ("unavailable", "internal"):
        return PolyesterServerError(error_message, code=future_code)
    if code == "resource_exhausted":
        # A structured detail supplies the delay first; response headers
        # provide its fallback in map_connect_error.
        order_code = _error_code_from_rest(message_code)
        service_code = (
            order_code if order_code in orders_pb2.ErrorCode.DESCRIPTOR.values_by_name else None
        )
        return PolyesterRateLimitError(error_message, code=service_code)
    if code == "deadline_exceeded":
        return PolyesterTimeoutError(error_message)
    message = (exc.message or "").strip().lower()
    if code == "unimplemented" and message in ROUTE_NOT_FOUND_MESSAGES:
        return PolyesterRouteNotFoundError()
    if code == "unimplemented":
        return PolyesterNotImplementedError(error_message)
    if code in AMBIGUOUS_CONNECT_CODES:
        return PolyesterServerError(error_message, code=future_code)
    return PolyesterApiError(error_message, code=code, violations=placeholder_violations)


def _with_request_violations(
    exc: ConnectError, mapped: Any, violations: list[OrderFieldViolation]
) -> Any:
    """``mapped``, a request validation refusal the service's detail coded,
    with request validation's field violations when that detail named none:
    the service's code with the fields to fix. A refusal not answered
    ``invalid_argument``, an unknown outcome and a final code are left as
    they are."""
    if (
        violations
        and exc.code.value == "invalid_argument"
        and type(mapped) in (PolyesterApiError, PolyesterWithdrawError)
        and not mapped.violations
        and not (mapped.code or "").endswith("_OUTCOME_UNKNOWN")
        and mapped.code not in _FINAL_RESOURCE_CODES
    ):
        mapped.violations = list(violations)
    return mapped


# The request error codes this SDK names, by number.
_REQUEST_ERROR_CODES = request_error_pb2.RequestErrorCode.DESCRIPTOR.values_by_number


def _map_error_detail(
    exc: ConnectError, unpacked: Message, error_message: str, reading: ConnectReading | None
):
    """The error one decoded detail maps ``exc`` to, or ``None`` when the
    detail decides nothing."""
    full_name = unpacked.DESCRIPTOR.full_name
    if full_name == "polyester.api.v1.RequestErrorDetail":
        # Each branch casts the detail to the type its full name names.
        request_error = cast(request_error_pb2.RequestErrorDetail, unpacked)
        # The typed answer to a request over the size limit: never a
        # rate limit, and the same request is refused again. Any other
        # code this SDK names, such as SDK_VERSION_UNSUPPORTED, is the
        # refusal's code, as REST's problem code is. A code this SDK does
        # not know leaves the error as it reads without the detail.
        if request_error.code == request_error_pb2.REQUEST_TOO_LARGE:
            if not request_error.limit_bytes:
                # The contract sets the limit for this code.
                return PolyesterResponseContractError(
                    "RequestErrorDetail", "REQUEST_TOO_LARGE without limit_bytes"
                )
            too_large = PolyesterApiError(error_message, code=REQUEST_TOO_LARGE)
            too_large.limit_bytes = int(request_error.limit_bytes)
            return too_large
        if request_error.code and request_error.code in _REQUEST_ERROR_CODES:
            return PolyesterApiError(
                error_message, code=request_error_pb2.RequestErrorCode.Name(request_error.code)
            )
        return None
    if full_name == "alerts.v1.ErrorDetail":
        alert_detail = cast(alerts_pb2.ErrorDetail, unpacked)
        code_name = error_code_name(alerts_pb2.ErrorCode, alert_detail.code)
        if code_name == "SUBACCOUNT_KEY_REFUSED":
            return PolyesterAuthError(error_message, code=code_name, status_code=403)
        if code_name in _UNAVAILABLE_ALERT_CODES:
            return PolyesterServerError(
                error_message, code=code_name, status_code=503, raw=alert_detail
            )
        return PolyesterApiError(error_message, code=code_name, raw=alert_detail)
    if full_name in _SERVICE_ERROR_ENUMS:
        code_name = _service_code_name(unpacked)
        orders_detail = (
            cast(orders_pb2.ErrorDetail, unpacked) if full_name == "orders.v1.ErrorDetail" else None
        )
        rate_limit = (
            orders_detail.rate_limit
            if orders_detail is not None and orders_detail.HasField("rate_limit")
            else None
        )
        # Preserve backoff hints and unknown mutation outcomes before
        # applying the transport's temporary-failure classification.
        if (
            not code_name.endswith("_OUTCOME_UNKNOWN")
            and code_name not in _FINAL_RESOURCE_CODES
            and (rate_limit is not None or code_name in _RETRYABLE_RESOURCE_CODES)
        ):
            return _rate_limit_error(
                error_message,
                proto_detail=rate_limit,
                code=code_name,
                order_detail=unpacked,
            )
        if (
            exc.code.value == "unavailable"
            and not code_name.endswith("_OUTCOME_UNKNOWN")
            and code_name != "ERROR_CODE_ACCOUNT_ROUTING_INVALID"
            and code_name not in _FINAL_RESOURCE_CODES
            and code_name not in _CLAIM_PAYOUT_DELAY_CODES
            # This attempt was not committed: a refusal at every status, as its
            # REST problem reads.
            and not is_attempt_refused_code(unpacked.DESCRIPTOR.file.package, code_name)
        ):
            return PolyesterServerError(
                error_message, code=code_name, status_code=503, raw=unpacked
            )
    if full_name == "claims.v1.ErrorDetail":
        claim_detail = cast(claims_pb2.ErrorDetail, unpacked)
        code_name = error_code_name(claims_pb2.ErrorCode, claim_detail.code)
        if code_name in ("ERROR_CODE_UNAUTHENTICATED", "ERROR_CODE_PERMISSION_DENIED"):
            return PolyesterAuthError(error_message, code=code_name, status_code=_auth_status(exc))
        if code_name == "ERROR_CODE_REQUEST_TOO_LARGE":
            return PolyesterApiError(error_message, code=REQUEST_TOO_LARGE, raw=claim_detail)
        claim_error = PolyesterApiError(error_message, code=code_name, raw=claim_detail)
        # Set only with ERROR_CODE_CLAIM_OUTCOME_UNKNOWN.
        claim_error.claim_id = claim_detail.claim_id or None
        return claim_error
    if full_name == "auth.v1.AuthErrorDetail":
        auth_detail = cast(auth_pb2.AuthErrorDetail, unpacked)
        code_name = error_code_name(auth_pb2.AuthErrorCode, auth_detail.code)
        message = auth_detail.message or error_message
        if code_name == AUTH_SUBACCOUNT_OWNER_ROLE_LOCKED:
            return PolyesterSubaccountOwnerRoleLockedError(
                message,
                status_code=412 if exc.code.value == "failed_precondition" else None,
                raw=auth_detail,
            )
        if code_name == AUTH_TIMESTAMP_SKEW:
            # Same error as the gateway's TIMESTAMP_SKEW: re-sign and retry.
            return PolyesterTimestampSkewError(
                message,
                status_code=401 if exc.code.value == "unauthenticated" else None,
                timestamp_window=(
                    timestamp_window_from_proto(auth_detail.timestamp_window)
                    if auth_detail.HasField("timestamp_window")
                    else None
                ),
            )
        if code_name == AUTH_REPLAY_CAPACITY_EXHAUSTED:
            # Valid credentials, not processed: a retryable rate refusal.
            return PolyesterRateLimitError(message, code=code_name)
        if code_name == AUTH_SESSION_KIND_NOT_ALLOWED:
            return PolyesterSessionRequiredError(
                message,
                status_code=403 if exc.code.value == "permission_denied" else None,
                raw=auth_detail,
            )
        if code_name in CREDENTIAL_AUTH_ERROR_CODES:
            return PolyesterAuthError(
                message,
                status_code=_auth_status(exc),
                code=code_name,
            )
        return PolyesterApiError(
            message,
            code=code_name,
            raw=auth_detail,
            retry_at=(
                auth_detail.retry_after.ToDatetime(tzinfo=UTC)
                if auth_detail.HasField("retry_after")
                else None
            ),
        )
    if full_name == "polyester.ratelimit.v1.RateLimitDetail":
        if is_rate_limit_authority_failure(unpacked):
            # Not a rate limit: the same error as the REST problem.
            return PolyesterServerError(
                error_message,
                code=RATE_LIMIT_AUTHORITY_UNAVAILABLE,
                status_code=503,
                raw=unpacked,
            )
        return _rate_limit_error(error_message, proto_detail=unpacked)
    if full_name == "orders.v1.ErrorDetail":
        order_detail = cast(orders_pb2.ErrorDetail, unpacked)
        code_name = order_error_code(order_detail.code)
        # A permission refusal raises the same error as its REST
        # problem (HTTP 403), code included. A sub-account policy
        # code is one only when its status says so: a policy cap
        # (POLICY_MAX_NOTIONAL, POLICY_MAX_OPEN_ORDERS) is
        # invalid_argument, an order refusal like any other.
        if (
            _is_policy_permission_refusal(code_name, exc)
            or "UNAUTHENTICATED" in code_name
            or "PERMISSION" in code_name
            or code_name in ORDER_PERMISSION_REFUSAL_CODES
            or exc.code.value == "permission_denied"
        ):
            return PolyesterAuthError(
                error_message,
                code=code_name,
                status_code=403
                if exc.code.value == "permission_denied"
                else (401 if exc.code.value == "unauthenticated" else None),
            )
        violations = [
            OrderFieldViolation(
                field_path=item.field_path,
                rule_id=item.rule_id,
                message=item.message,
            )
            for item in order_detail.violations
        ]
        if (
            exc.code.value == "unimplemented"
            and code_name not in _FINAL_RESOURCE_CODES
            and reading is not None
            and reading.verdict == DEFINITE
        ):
            # The same error as the REST problem at HTTP 501
            # (ERROR_CODE_ATTACHED_RISK_NOT_SUPPORTED).
            return PolyesterNotImplementedError(
                error_message, code=code_name, raw=order_detail, violations=violations
            )
        error = PolyesterApiError(
            error_message,
            code=code_name,
            raw=order_detail,
            existing_order_id=(
                id_text(order_detail, "existing_order_id")
                if order_detail.existing_order_id
                else None
            ),
            violations=violations,
            cause_code=_ladder_cause(order_detail)[0],
            level_index=_ladder_cause(order_detail)[1],
        )
        if order_detail.HasField("deadline_horizon"):
            error.deadline_horizon = deadline_horizon_from_proto(order_detail.deadline_horizon)
        return error
    if full_name == "chain.withdraw.v1.ErrorDetail":
        withdraw_detail = cast(withdraw_pb2.ErrorDetail, unpacked)
        code_name = error_code_name(withdraw_pb2.ErrorCode, withdraw_detail.code)
        if (
            "UNAUTHENTICATED" in code_name
            or "PERMISSION" in code_name
            or "API_KEY" in code_name
            or "WALLET_BINDING" in code_name
        ):
            return PolyesterAuthError(error_message, code=code_name, status_code=_auth_status(exc))
        return PolyesterWithdrawError(
            error_message,
            code=code_name,
            raw=withdraw_detail,
            field_path=withdraw_detail.field_path or None,
            min_floor_e18=(
                u128_to_str(withdraw_detail.min_floor_e18.hi, withdraw_detail.min_floor_e18.lo)
                if withdraw_detail.HasField("min_floor_e18")
                else None
            ),
            payable_from=(
                withdraw_detail.payable_from.ToDatetime(tzinfo=UTC)
                if withdraw_detail.HasField("payable_from")
                else None
            ),
        )
    if full_name == "transfer.v1.ErrorDetail":
        transfer_detail = cast(transfer_pb2.ErrorDetail, unpacked)
        code_name = error_code_name(transfer_pb2.ErrorCode, transfer_detail.code)
        if (
            "UNAUTHENTICATED" in code_name
            or "PERMISSION" in code_name
            or _is_policy_permission_refusal(code_name, exc)
        ):
            return PolyesterAuthError(error_message, code=code_name, status_code=_auth_status(exc))
        return PolyesterApiError(error_message, code=code_name)
    if full_name == "ledger.read.v1.ErrorDetail":
        ledger_detail = cast(ledger_read_pb2.ErrorDetail, unpacked)
        code_name = error_code_name(ledger_read_pb2.ErrorCode, ledger_detail.code)
        if "UNAUTHENTICATED" in code_name or "PERMISSION" in code_name:
            return PolyesterAuthError(error_message, code=code_name, status_code=_auth_status(exc))
        if code_name == STATEMENT_HISTORY_UNAVAILABLE:
            return PolyesterStatementHistoryUnavailableError(
                error_message,
                raw=ledger_detail,
                history_available_from=optional_timestamp_ceil(
                    ledger_detail, "history_available_from"
                ),
            )
        return PolyesterApiError(error_message, code=code_name)
    if full_name in _SERVICE_ERROR_ENUMS:
        # Every other published service: the error its Connect code reads as,
        # now with the service's code.
        code_name = _service_code_name(unpacked)
        connect_code = exc.code.value
        if connect_code in ("unauthenticated", "permission_denied"):
            return PolyesterAuthError(error_message, code=code_name, status_code=_auth_status(exc))
        if connect_code == "resource_exhausted":
            return PolyesterRateLimitError(error_message, code=code_name)
        if connect_code in ("internal", "unavailable") or connect_code in AMBIGUOUS_CONNECT_CODES:
            return PolyesterServerError(error_message, code=code_name, raw=unpacked)
        if connect_code in ("deadline_exceeded", "unimplemented"):
            return None
        return PolyesterApiError(error_message, code=code_name, raw=unpacked)
    return None


def _read_answer(exc: ConnectError) -> ConnectReading | None:
    """How the answer behind ``exc`` reads (see :mod:`polyester._precedence`),
    or ``None`` for an error no answer decided."""
    if isinstance(exc, SignedRedirectRefused):
        return None
    if getattr(exc, "malformed", False):
        return ConnectReading(UNKNOWN)
    procedure = getattr(exc, "procedure", "") or ""
    if isinstance(exc, GatewayProblemError):
        verdict = rest_verdict(
            exc.http_status,
            exc.problem_code,
            procedure,
            message=exc.answer_message,
            violations=bool(exc.violations),
            outcome_code=exc.outcome_code,
        )
        read = read_problem_answer(
            verdict,
            exc.code.value,
            [_unpack_error_detail(detail) for detail in exc.answer_details],
            procedure,
            [_detail_type(detail) for detail in exc.answer_details],
        )
        if exc.names_code:
            # The problem's own code stands unless a detail made it unknown.
            takes = verdict != UNKNOWN and read.verdict == UNKNOWN
        else:
            takes = exc.connect_body or (
                read.deciding is not None and read.deciding.verdict == UNKNOWN
            )
        return read if takes else ConnectReading(read.verdict)
    return read_connect_answer(
        exc.code.value,
        exc.message or "",
        [_unpack_error_detail(detail) for detail in exc.details],
        procedure,
        [_detail_type(detail) for detail in exc.details],
    )
