"""What an error answer says about a call: an unknown outcome, a refusal, or
a refusal the same request may get past later.

Every Polyester SDK reads an answer in the same fixed order, and the first
step that applies decides. Steps 1 to 4 are read from the whole answer before
anything else, so nothing later (a backoff hint, ``Retry-After``, field
violations, another detail, the status, a 401, 403 or 501) can turn an
unknown outcome into a refusal or a retry.

1. A malformed answer: an unknown outcome.
2. An explicit unknown outcome: a code ending in ``_OUTCOME_UNKNOWN``.
3. The generic set, from the answering service only (see
   :data:`~polyester._contract_codes.GENERIC_OUTCOME_UNKNOWN_CODES`).
4. The five final order codes, from the orders or triggers service: a
   refusal under every status.
5. HTTP 504: an unknown outcome, but for a ConnectRPC error whose withdraw or
   internal transfer detail refuses this attempt alone (step 8).
6. A code the answering service does not define, behind a server failure.
7. Rate refusals; a rate limiter that could not decide is an unknown outcome.
8. Codes whose reading the contract fixes.
9. A code answered with its own unavailable status.
10. Authentication answers.
11. Field violations.
12. ``aborted`` or HTTP 409.
13. A recognised code at 501.
14. Any other code: a refusal.
15. No code: by the status.

The mappings decide the exception class; these functions decide how
:func:`~polyester.errors.mutation_outcome_unknown` and
:func:`~polyester.errors.is_retryable_error` read it.
"""

from __future__ import annotations

import re
from collections.abc import Sequence
from typing import cast

from google.protobuf.message import Message

from polyester._contract_codes import (
    RETRY,
    RETRY_SHORTLY_ORDER_CODES,
    RETRYABLE_ADMISSION_CODES,
    SERVICE_READING,
    SPECIFIC_ADMISSION_REFUSALS,
    STATUS_ECHO_CODES,
    UNKNOWN,
    another_service_names,
    answer_code,
    bare_code,
    classify_code,
    code_enum,
    detail_code,
    future_code_label,
    has_future_code,
    is_auth_code,
    is_contract_rest_code,
    is_final_order_code,
    is_generic_outcome_unknown,
    is_known_detail,
    is_placeholder_code,
    is_placeholder_detail,
    is_price_band_refusal,
    market_read_answers,
    procedure_package,
    service_answers,
)
from polyester.gen.auth.v1 import auth_pb2
from polyester.gen.orders.v1 import orders_pb2
from polyester.gen.polyester.api.v1 import request_error_pb2
from polyester.gen.polyester.ratelimit.v1 import types_pb2 as ratelimit_pb2

# A refusal: the server decided, and the same request is refused again.
DEFINITE = "definite"

_SERVER_FAILURES = frozenset(
    {"internal", "unknown", "data_loss", "canceled", "unavailable", "deadline_exceeded"}
)
_REST_CODE_FORM = re.compile(r"[A-Z][A-Z0-9_]*")
_ROUTE_NOT_FOUND = frozenset({"not found", "404 page not found", "404 not found"})
_API_KEY_REFUSALS = frozenset(
    {
        "AUTH_SIGNATURE_INVALID",
        "AUTH_MISSING_HEADERS",
        "AUTH_KEY_EXPIRED",
        "AUTH_KEY_DISABLED",
        "AUTH_IP_NOT_ALLOWED",
        "AUTH_API_KEY_NOT_ACCEPTED",
        "AUTH_RECV_WINDOW_INVALID",
        "AUTH_REPLAY_DETECTED",
    }
)
_ORDER_CODES = frozenset(
    __import__(
        "polyester.gen.orders.v1.orders_pb2", fromlist=["ErrorCode"]
    ).ErrorCode.DESCRIPTOR.values_by_name
)


def _code_of(detail: Message) -> tuple[str, str]:
    """A decoded service or auth detail's proto package and code name."""
    value = code_enum(detail).values_by_number.get(detail_code(detail))
    name = value.name if value is not None else future_code_label(detail)
    return detail.DESCRIPTOR.file.package, name


def _auth_like(code: str, status: str) -> bool:
    """Whether a service code refuses the caller's credentials or scope."""
    if any(part in code for part in ("UNAUTHENTICATED", "PERMISSION", "API_KEY", "WALLET_BINDING")):
        return True
    return "POLICY" in code and status in ("permission_denied", "unauthenticated")


def _retry_or_definite(package: str, code: str, status: str | None) -> str:
    return RETRY if classify_code(package, code, status) == RETRY else DEFINITE


def _unavailable_refusal(package: str, code: str, status: str) -> bool:
    return status == "unavailable" and classify_code(package, code, status) == RETRY


# The whole-request busy refusals that prove nothing for a batch create or
# batch cancel: other items of the request may already be in effect.
_BATCH_BACKLOGGED_CODES = frozenset({"PAIR_BACKLOGGED", "CELL_BACKLOGGED", "SHARD_BACKLOGGED"})
_BATCH_BACKLOGGED_PROCEDURES = frozenset(
    {
        "/orders.v1.OrdersService/BatchCreateOrders",
        "/orders.v1.OrdersService/BatchCancelOrders",
    }
)


def is_batch_backlogged(procedure: str, code: str | None) -> bool:
    """Whether ``procedure`` is a batch create or batch cancel answered with a
    ``code`` that leaves its outcome unknown, where the same code refuses a
    single order."""
    return (
        procedure in _BATCH_BACKLOGGED_PROCEDURES
        and bare_code(code or "") in _BATCH_BACKLOGGED_CODES
    )


def is_rate_limit_authority_failure(status: str, detail: Message) -> bool:
    """Whether a ``RateLimitDetail`` answered ``status`` says the rate limiter
    could not decide, as REST's ``RATE_LIMIT_AUTHORITY_UNAVAILABLE`` (HTTP 503)
    does. The contract: "not proof the mutation failed or succeeded"."""
    return (
        status == "unavailable"
        and cast(ratelimit_pb2.RateLimitDetail, detail).reason
        == ratelimit_pb2.AUTHORITY_UNAVAILABLE
    )


def _is_foreign(detail_type: str, procedure: str) -> bool:
    """Whether ``detail_type`` is the ``ErrorDetail`` of another service than the
    one ``procedure`` calls. The type name alone says so, whether or not this
    SDK decodes the detail. False when the call is not known."""
    package, _, name = detail_type.rpartition(".")
    if not procedure or name not in ("ErrorDetail", "ProfileErrorDetail"):
        return False
    service = procedure.rstrip("/").split("/")[-2:-1]
    called = service[0].rpartition(".")[0] if service else ""
    return package not in (called, procedure_package(procedure))


def _speaks_for_any_call(detail: Message) -> bool:
    """Whether a decoded detail that is not another service's decides an answer:
    the called service's own code, an authentication or rate-limit detail, or a
    request refusal this SDK names."""
    name = detail.DESCRIPTOR.full_name
    if name == "polyester.api.v1.RequestErrorDetail":
        code = cast(request_error_pb2.RequestErrorDetail, detail).code
        return bool(code) and code in (
            request_error_pb2.RequestErrorCode.DESCRIPTOR.values_by_number
        )
    return name.endswith(("ErrorDetail", ".RateLimitDetail"))


def connect_verdict(
    status: str,
    message: str,
    details: list[Message | None],
    procedure: str = "",
    types: Sequence[str] = (),
) -> str:
    """How a ConnectRPC error answer reads: ``UNKNOWN``, ``DEFINITE`` or
    ``RETRY``. ``details`` are its decoded details, ``None`` for one this SDK
    can't decode, ``types`` their type names (needed only for those), and
    ``procedure`` the called one, ``""`` when not known.

    A typed service detail speaks for its own service alone (the triggers
    service answers with the orders codes). In the answer to any other call, a
    write above all, it is never read, whatever it says: when no detail that
    speaks for the called service decided the answer, the outcome is unknown.
    Authentication, rate-limit and request-size details are answered for every
    service, and a call that is not known reads by any detail."""
    names = types or ["" if d is None else d.DESCRIPTOR.full_name for d in details]
    own: list[Message | None] = []
    foreign = decided = False
    for detail, name in zip(details, names, strict=True):
        if detail is None:
            # Undecodable bytes of a detail this SDK knows say nothing. A type
            # it does not know still says whose refusal it is.
            foreign = foreign or (not is_known_detail(name) and _is_foreign(name, procedure))
        elif is_placeholder_detail(detail) or (
            status in _SERVER_FAILURES and has_future_code(detail)
        ):
            own.append(detail)
        elif not _is_foreign(name, procedure):
            own.append(detail)
            decided = decided or _speaks_for_any_call(detail)
        elif _names_unknown_outcome(detail):
            # An unknown outcome stays one, whichever service names it.
            return UNKNOWN
        else:
            foreign = True
    verdict = _details_verdict(status, message, own, procedure)
    if foreign and not decided and message != "TIMESTAMP_SKEW":
        return UNKNOWN
    return verdict


def _names_unknown_outcome(detail: Message) -> bool:
    """Whether a service detail's code leaves the outcome unknown by itself."""
    if "code" not in detail.DESCRIPTOR.fields_by_name:
        return False
    package, code = _code_of(detail)
    if package in ("orders.v1", "claims.v1") and code.endswith("_OUTCOME_UNKNOWN"):
        return True
    return package != "auth.v1" and is_generic_outcome_unknown(package, code)


def _details_verdict(
    status: str, message: str, details: list[Message | None], procedure: str
) -> str:
    """:func:`connect_verdict` of an answer that carries no other service's
    details."""
    text = message.strip()
    typed = [d for d in details if d is not None and "code" in d.DESCRIPTOR.fields_by_name]
    # Steps 2 and 3, over every detail.
    for detail in typed:
        package, code = _code_of(detail)
        if package in ("orders.v1", "claims.v1") and code.endswith("_OUTCOME_UNKNOWN"):
            return UNKNOWN
    if text.endswith("_OUTCOME_UNKNOWN"):
        return UNKNOWN
    for detail in typed:
        package, code = _code_of(detail)
        if package != "auth.v1" and is_generic_outcome_unknown(package, code):
            return UNKNOWN
    if message == "TIMESTAMP_SKEW":
        return RETRY
    # Step 5 of the ConnectRPC order: a final order code in an orders detail.
    for detail in typed:
        package, code = _code_of(detail)
        if is_final_order_code(package, code):
            return DEFINITE
    # The details, in the order sent.
    for sent in details:
        if sent is None or is_placeholder_detail(sent):
            continue
        detail = sent
        name = detail.DESCRIPTOR.full_name
        if status in _SERVER_FAILURES and has_future_code(detail):
            continue
        if name == "polyester.api.v1.RequestErrorDetail":
            request_error = cast(request_error_pb2.RequestErrorDetail, detail)
            if request_error.code == 1:  # REQUEST_TOO_LARGE
                return DEFINITE if request_error.limit_bytes else UNKNOWN
            # Any other code this SDK names, such as SDK_VERSION_UNSUPPORTED:
            # a refusal, nothing done.
            if (
                request_error.code
                and request_error.code
                in request_error_pb2.RequestErrorCode.DESCRIPTOR.values_by_number
            ):
                return DEFINITE
            continue
        if name == "auth.v1.AuthErrorDetail":
            auth_code = cast(auth_pb2.AuthErrorDetail, detail).code
            code = (
                auth_pb2.AuthErrorCode.Name(auth_code)
                if auth_code in (auth_pb2.AuthErrorCode.DESCRIPTOR.values_by_number)
                else future_code_label(detail)
            )
            if code in ("AUTH_TIMESTAMP_SKEW", "AUTH_REPLAY_CAPACITY_EXHAUSTED"):
                return RETRY
            if code == "AUTH_TEMPORARILY_UNAVAILABLE":
                return RETRY
            return DEFINITE
        if name == "polyester.ratelimit.v1.RateLimitDetail":
            return UNKNOWN if is_rate_limit_authority_failure(status, detail) else RETRY
        if name == "orders.v1.ErrorDetail":
            _, code = _code_of(detail)
            order_detail = cast(orders_pb2.ErrorDetail, detail)
            if order_detail.HasField("rate_limit") and order_detail.rate_limit.ByteSize() > 0:
                return RETRY
            if bare_code(code) in RETRYABLE_ADMISSION_CODES:
                return RETRY
            if _unavailable_refusal("orders.v1", code, status):
                return RETRY
            if status == "unavailable" and code != "ERROR_CODE_ACCOUNT_ROUTING_INVALID":
                return UNKNOWN
            if len(order_detail.violations) > 0:
                return _retry_or_definite("orders.v1", code, status)
            if _auth_like(code, status):
                return DEFINITE
            return _retry_or_definite("orders.v1", code, status)
        if name in ("chain.withdraw.v1.ErrorDetail", "transfer.v1.ErrorDetail"):
            package, code = _code_of(detail)
            if code == "ERROR_CODE_RATE_LIMIT_EXCEEDED":
                return RETRY
            if _unavailable_refusal(package, code, status):
                return RETRY
            if status == "unavailable":
                return UNKNOWN
            if _auth_like(code, status):
                return DEFINITE
            return _retry_or_definite(package, code, status)
        if name == "alerts.v1.ErrorDetail":
            package, code = _code_of(detail)
            if _unavailable_refusal(package, code, status):
                return RETRY
            if code == "PRICE_UNAVAILABLE":
                return RETRY
            if code == "SERVICE_UNAVAILABLE":
                return UNKNOWN
            return DEFINITE
        if name == "ledger.read.v1.ErrorDetail":
            package, code = _code_of(detail)
            if _unavailable_refusal(package, code, status):
                return RETRY
            if status == "unavailable":
                return UNKNOWN
            return DEFINITE
        if name == "claims.v1.ErrorDetail":
            package, code = _code_of(detail)
            if code == "ERROR_CODE_RATE_LIMIT_EXCEEDED":
                return RETRY
            if code in (
                "ERROR_CODE_CLAIM_TEMPORARILY_UNAVAILABLE",
                "ERROR_CODE_CLAIM_PAYOUT_UNAVAILABLE",
            ):
                return _retry_or_definite(package, code, status)
            if status == "unavailable":
                return UNKNOWN
            if _auth_like(code, status):
                return DEFINITE
            return _retry_or_definite(package, code, status)
        if name == "swap.v1.ErrorDetail":
            _, code = _code_of(detail)
            # INTERNAL_ERROR changed nothing, as its contract says: no Swap
            # was created, reserved or canceled.
            if code == "INTERNAL_ERROR":
                return DEFINITE
        if name in ("marketdata.v1.ErrorDetail", "orderbook.v1.ErrorDetail"):
            package, code = _code_of(detail)
            if _unavailable_refusal(package, code, status) and market_read_answers(
                procedure, package, code
            ):
                return RETRY
        # Any other published service's detail reads by the status below.
    return _status_verdict(status, message, procedure)


def _status_verdict(status: str, message: str, procedure: str) -> str:
    """How a ConnectRPC error no typed detail decided reads: by its message
    and its code."""
    from polyester.user_agent import is_cloudflare_browser_ban

    if is_cloudflare_browser_ban(message or "request failed without server error details"):
        return UNKNOWN
    text = message.strip()
    if is_placeholder_code(text):
        text = ""
    named = text if text.startswith("ERROR_CODE_") else f"ERROR_CODE_{text}" if text else ""
    if named not in _ORDER_CODES:
        named = text
    if status == "unavailable" and bare_code(named) == "ACCOUNT_ROUTING_INVALID" and named:
        return DEFINITE
    if status == "unavailable" and named and bare_code(named) in SPECIFIC_ADMISSION_REFUSALS:
        return RETRY
    if is_price_band_refusal(procedure, status, message):
        return RETRY
    if status == "resource_exhausted":
        if named and bare_code(named) in RETRYABLE_ADMISSION_CODES:
            return RETRY
        known = named in _ORDER_CODES
        if known or (_REST_CODE_FORM.fullmatch(text) and text != "REQUEST_TOO_LARGE"):
            # A message names no service: an orders "retry shortly" code that
            # another service names too may be that service's, read by its own
            # contract, so it is not retried here.
            shared = bare_code(named) in RETRY_SHORTLY_ORDER_CODES and another_service_names(named)
            retry = known and not shared and classify_code("orders.v1", named, status) == RETRY
            return RETRY if retry else DEFINITE
    if status in ("unauthenticated", "permission_denied"):
        return DEFINITE
    if status in (
        "unavailable",
        "internal",
        "unknown",
        "data_loss",
        "canceled",
        "deadline_exceeded",
    ):
        return UNKNOWN
    if status == "resource_exhausted":
        return RETRY
    if status == "unimplemented":
        return UNKNOWN if text.lower() in _ROUTE_NOT_FOUND else DEFINITE
    return DEFINITE


def rest_verdict(
    status: int,
    code: str,
    procedure: str,
    *,
    message: str = "",
    violations: bool = False,
    outcome_code: str = "",
) -> str:
    """How a REST problem answer reads: ``UNKNOWN``, ``DEFINITE`` or ``RETRY``.
    ``outcome_code`` is the ``_OUTCOME_UNKNOWN`` code a 504 answer names
    elsewhere (a typed detail), and ``message`` its ConnectRPC message: both
    are read only at 504."""
    if is_placeholder_code(code):
        code = ""
    package = procedure_package(procedure)
    service_code = service_answers(procedure, code)
    final = service_code and is_final_order_code(package, code)
    if status == 504:
        if (
            outcome_code
            or code.endswith("_OUTCOME_UNKNOWN")
            or message.strip().endswith("_OUTCOME_UNKNOWN")
        ):
            return UNKNOWN
        return DEFINITE if final else UNKNOWN
    recognised = is_contract_rest_code(code)
    form = bool(code) and _REST_CODE_FORM.fullmatch(code) is not None
    bare = bare_code(code)
    if code.endswith("_OUTCOME_UNKNOWN"):
        return UNKNOWN
    if service_code and is_generic_outcome_unknown(package, code):
        return UNKNOWN
    if status >= 500 and form and not service_code and not is_auth_code(code):
        return UNKNOWN
    if bare in RETRYABLE_ADMISSION_CODES:
        return RETRY
    if code in ("REPLAY_CAPACITY_EXHAUSTED", "AUTH_REPLAY_CAPACITY_EXHAUSTED"):
        return RETRY
    if final or code in ("ORDER_SEQUENCE_EXHAUSTED", "ERROR_CODE_ORDER_SEQUENCE_EXHAUSTED"):
        return DEFINITE
    if status == 503 and bare == "ACCOUNT_ROUTING_INVALID":
        return DEFINITE
    if status == 503 and code == "AUTH_TEMPORARILY_UNAVAILABLE":
        return RETRY
    if bare in ("CLAIM_TEMPORARILY_UNAVAILABLE", "CLAIM_PAYOUT_UNAVAILABLE"):
        return _rest_retry(service_code, package, code, answer_code(status))
    if status == 503 and form:
        if service_code and classify_code(package, code, "unavailable") == RETRY:
            return RETRY
        return UNKNOWN
    if status in (502, 503) and code and code == code.upper():
        return UNKNOWN
    if code in ("TIMESTAMP_SKEW", "AUTH_TIMESTAMP_SKEW"):
        return RETRY
    if code in ("AUTH_SUBACCOUNT_OWNER_ROLE_LOCKED", "AUTH_SESSION_KIND_NOT_ALLOWED"):
        return DEFINITE
    if status in (401, 403) and (recognised or code == "PERMISSION_DENIED" or is_auth_code(code)):
        return DEFINITE
    if violations and recognised:
        if _rest_auth_temporarily_unavailable(code):
            return RETRY
        return _rest_retry(service_code, package, code, answer_code(status))
    if recognised and status == 501:
        return DEFINITE
    if recognised and status >= 500:
        return UNKNOWN
    if (
        (recognised and status not in (401, 403))
        or (status == 429 and form)
        or (
            400 <= status < 500
            and status not in (401, 403)
            and form
            and code not in STATUS_ECHO_CODES
        )
    ):
        if _rest_auth_temporarily_unavailable(code):
            return RETRY
        return _rest_retry(service_code, package, code, answer_code(status))
    # Read by its status alone: a 401 or 403 refuses the credentials; any
    # other status proves nothing.
    if status in (401, 403):
        return DEFINITE
    return UNKNOWN


def _rest_retry(service_code: bool, package: str, code: str, status: str | None) -> str:
    if service_code and classify_code(package, code, status) == RETRY:
        return RETRY
    return DEFINITE


def _rest_auth_temporarily_unavailable(code: str) -> bool:
    return code == "AUTH_TEMPORARILY_UNAVAILABLE"


__all__ = [
    "DEFINITE",
    "RETRY",
    "SERVICE_READING",
    "UNKNOWN",
    "connect_verdict",
    "is_batch_backlogged",
    "is_rate_limit_authority_failure",
    "rest_verdict",
]
