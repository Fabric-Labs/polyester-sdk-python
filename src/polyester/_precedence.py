"""What an error answer says about a call: an unknown outcome, a refusal, or
a refusal the same request may get past later.

Every typed detail of a ConnectRPC answer is read alone, by the steps below, and
then all of them together (:func:`read_connect_answer`): unknown when any is,
a refusal when any is and none is unknown, a retry only when every one is.

Every Polyester SDK reads one code or detail in the same fixed order, and the
first step that applies decides. Steps 1 to 4 are read from the whole answer before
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
from dataclasses import dataclass
from typing import cast

from google.protobuf.message import Message

from polyester._contract_codes import (
    RETRY,
    RETRY_SHORTLY_ORDER_CODES,
    RETRYABLE_ADMISSION_CODES,
    SERVICE_READING,
    SPECIFIC_ADMISSION_REFUSALS,
    STATUS_ECHO_CODES,
    UNAVAILABLE_STATUS_CODES,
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
    is_service_detail,
    is_single_read_code,
    market_read_answers,
    procedure_package,
    service_answers,
    typed_code_name,
)
from polyester.gen.orders.v1 import orders_pb2
from polyester.gen.polyester.api.v1 import request_error_pb2
from polyester.gen.polyester.ratelimit.v1 import types_pb2 as ratelimit_pb2

# A refusal: the server decided, and the same request is refused again.
DEFINITE = "definite"

_SERVER_FAILURES = frozenset(
    {"internal", "unknown", "data_loss", "canceled", "unavailable", "deadline_exceeded"}
)
_RETRYABLE_AUTH_CODES = frozenset(
    {"AUTH_TIMESTAMP_SKEW", "AUTH_REPLAY_CAPACITY_EXHAUSTED", "AUTH_TEMPORARILY_UNAVAILABLE"}
)
# Ranks a detail with no code, such as a rate-limit one, after every code.
_NO_CODE = 2**32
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


def is_rate_limit_authority_failure(detail: Message) -> bool:
    """Whether a ``RateLimitDetail`` says the rate limiter could not decide, as
    REST's ``RATE_LIMIT_AUTHORITY_UNAVAILABLE`` (HTTP 503) does. The contract:
    "not proof the mutation failed or succeeded"."""
    return cast(ratelimit_pb2.RateLimitDetail, detail).reason == ratelimit_pb2.AUTHORITY_UNAVAILABLE


@dataclass(frozen=True)
class DetailReading:
    """What one typed detail of an answer says of the call, read alone."""

    detail: Message | None
    # UNKNOWN, DEFINITE or RETRY; None for a detail that says nothing: no code,
    # a type of the called service this SDK doesn't know, or an authentication or
    # request detail whose bytes it can't decode.
    verdict: str | None
    # Another service's detail, which proves nothing of the call.
    foreign: bool = False


@dataclass(frozen=True)
class ConnectReading:
    """How a ConnectRPC error answer reads: its verdict, and the detail that
    decided it, ``None`` when no detail did."""

    verdict: str
    deciding: DetailReading | None = None


def _is_foreign(detail_type: str, detail: Message | None, procedure: str) -> bool:
    """Whether a typed detail is another service's than the one ``procedure``
    calls. The type name alone says so, whether or not this SDK decodes the
    detail; a market data code only one read answers is foreign to any other
    call too. False when the call is not known."""
    if not procedure or not is_service_detail(detail_type):
        return False
    package = detail_type.rpartition(".")[0]
    service = procedure.rstrip("/").split("/")[-2:-1]
    called = service[0].rpartition(".")[0] if service else ""
    if package not in (called, procedure_package(procedure)):
        return True
    return (
        detail is not None
        and package == "marketdata.v1"
        and is_single_read_code(typed_code_name(detail))
        and not market_read_answers(procedure, package, typed_code_name(detail))
    )


def _readings(
    status: str,
    message: str,
    details: Sequence[Message | None],
    procedure: str,
    types: Sequence[str],
) -> list[DetailReading]:
    """Every typed detail of an answer, each read as if it came alone."""
    readings = []
    names = types or ["" if d is None else d.DESCRIPTOR.full_name for d in details]
    for detail, name in zip(details, names, strict=True):
        if not (is_known_detail(name) or is_service_detail(name)):
            # Field violations and the like say nothing of the outcome.
            continue
        if detail is None or not is_known_detail(name):
            # The type alone says whose refusal it is. The bytes of a service
            # detail this SDK knows, but can't decode, could name an unknown
            # outcome. An authentication or rate-limit one's can't.
            foreign = _is_foreign(name, None, procedure)
            unknown = foreign or (is_known_detail(name) and is_service_detail(name))
            readings.append(DetailReading(detail, UNKNOWN if unknown else None, foreign))
        elif _is_foreign(name, detail, procedure):
            # A blank one too: whatever it left out was not this call's.
            readings.append(DetailReading(detail, UNKNOWN, foreign=True))
        elif is_placeholder_detail(detail):
            readings.append(DetailReading(detail, None))
        elif status in _SERVER_FAILURES and has_future_code(detail):
            # It could be a future refusal or a future unknown outcome.
            readings.append(DetailReading(detail, UNKNOWN))
        else:
            readings.append(DetailReading(detail, _own_verdict(status, message, detail, procedure)))
    return readings


def _rank(reading: DetailReading) -> tuple[bool, bool, bool, int, str, bytes]:
    """Which of the details that read alike names the error, whatever order
    they came in: one that names a code, the called service's before another's
    (an explicit unknown outcome first), then the lowest code, then by type and
    content."""
    detail = reading.detail
    if detail is None or is_placeholder_detail(detail):
        return True, reading.foreign, True, 0, "", b""
    code = typed_code_name(detail)
    return (
        False,
        reading.foreign,
        reading.foreign or not code.endswith("_OUTCOME_UNKNOWN"),
        detail_code(detail) if code else _NO_CODE,
        detail.DESCRIPTOR.full_name,
        detail.SerializeToString(deterministic=True),
    )


def read_connect_answer(
    status: str,
    message: str,
    details: Sequence[Message | None],
    procedure: str = "",
    types: Sequence[str] = (),
) -> ConnectReading:
    """How a ConnectRPC error answer reads. ``details`` are its decoded
    details, ``None`` for one this SDK can't decode, ``types`` their type names
    (needed only for those), and ``procedure`` the called one, ``""`` when not
    known.

    Every typed detail is read alone, then all of them together, so their order
    never matters:

    - ``UNKNOWN`` when any reads so. Another service's detail always does: a
      typed service detail speaks for its own service alone (the triggers
      service answers with the orders codes). So does a rate limiter that could
      not decide.
    - ``DEFINITE`` when any reads so and none ``UNKNOWN``.
    - ``RETRY`` only when every one reads so. Beside one that says nothing, the
      outcome is ``UNKNOWN``.

    The message and the status are read only when no detail says anything.
    Authentication, rate-limit and request details are answered for every
    service, and a call that is not known reads by any detail."""
    readings = _readings(status, message, details, procedure, types)
    said = {reading.verdict for reading in readings}

    def decided_by(verdict: str) -> DetailReading:
        return min((r for r in readings if r.verdict == verdict), key=_rank)

    if UNKNOWN in said:
        deciding = decided_by(UNKNOWN)
        if deciding.detail is None or is_placeholder_detail(deciding.detail):
            # It names no code: another detail of the answer may.
            deciding = min(readings, key=_rank)
        return ConnectReading(UNKNOWN, deciding)
    if message.strip().endswith("_OUTCOME_UNKNOWN"):
        return ConnectReading(UNKNOWN)
    if DEFINITE in said:
        return ConnectReading(DEFINITE, decided_by(DEFINITE))
    if RETRY in said:
        return ConnectReading(UNKNOWN if None in said else RETRY, decided_by(RETRY))
    if message == "TIMESTAMP_SKEW":
        return ConnectReading(RETRY)
    return ConnectReading(_status_verdict(status, message, procedure))


def read_problem_answer(
    verdict: str,
    status: str,
    details: Sequence[Message | None],
    procedure: str,
    types: Sequence[str],
) -> ConnectReading:
    """How a REST problem whose code reads ``verdict`` (:func:`rest_verdict`)
    reads with the typed details its body also carries: the code is one more
    detail of the called service, and all are read together as
    :func:`read_connect_answer` reads them."""
    readings = _readings(status, "", details, procedure, types)
    if not readings:
        return ConnectReading(verdict)
    read = read_connect_answer(status, "", details, procedure, types)
    said = {verdict, *(reading.verdict for reading in readings)}
    if UNKNOWN in said or (DEFINITE not in said and None in said):
        return ConnectReading(UNKNOWN, read.deciding)
    return ConnectReading(DEFINITE if DEFINITE in said else RETRY, read.deciding)


def connect_verdict(
    status: str,
    message: str,
    details: Sequence[Message | None],
    procedure: str = "",
    types: Sequence[str] = (),
) -> str:
    """The verdict of :func:`read_connect_answer`: ``UNKNOWN``, ``DEFINITE`` or
    ``RETRY``."""
    return read_connect_answer(status, message, details, procedure, types).verdict


def _own_verdict(status: str, message: str, detail: Message, procedure: str) -> str | None:
    """How a typed detail that speaks for the call reads alone; ``None`` for a
    request detail whose code this SDK doesn't know."""
    name = detail.DESCRIPTOR.full_name
    if name == "polyester.api.v1.RequestErrorDetail":
        request_error = cast(request_error_pb2.RequestErrorDetail, detail)
        if request_error.code == 1:  # REQUEST_TOO_LARGE
            return DEFINITE if request_error.limit_bytes else UNKNOWN
        # Any other code this SDK names, such as SDK_VERSION_UNSUPPORTED:
        # a refusal, nothing done.
        return None if has_future_code(detail) else DEFINITE
    if name == "polyester.ratelimit.v1.RateLimitDetail":
        return UNKNOWN if is_rate_limit_authority_failure(detail) else RETRY
    package, code = _code_of(detail)
    if name == "auth.v1.AuthErrorDetail":
        return RETRY if code in _RETRYABLE_AUTH_CODES else DEFINITE
    # An explicit unknown outcome, then the generic set, under every status.
    if package in ("orders.v1", "claims.v1") and code.endswith("_OUTCOME_UNKNOWN"):
        return UNKNOWN
    if is_generic_outcome_unknown(package, code):
        return UNKNOWN
    if name == "orders.v1.ErrorDetail":
        if is_final_order_code(package, code):
            return DEFINITE
        if is_batch_backlogged(procedure, code):
            return UNKNOWN
        order_detail = cast(orders_pb2.ErrorDetail, detail)
        if order_detail.HasField("rate_limit") and order_detail.rate_limit.ByteSize() > 0:
            return RETRY
        if bare_code(code) in RETRYABLE_ADMISSION_CODES:
            return RETRY
        if _unavailable_refusal(package, code, status):
            return RETRY
        if status == "unavailable" and code != "ERROR_CODE_ACCOUNT_ROUTING_INVALID":
            return UNKNOWN
        if len(order_detail.violations) == 0 and _auth_like(code, status):
            return DEFINITE
        return _retry_or_definite(package, code, status)
    if name in ("chain.withdraw.v1.ErrorDetail", "transfer.v1.ErrorDetail"):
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
        if _unavailable_refusal(package, code, status) or code == "PRICE_UNAVAILABLE":
            return RETRY
        return DEFINITE
    if name == "ledger.read.v1.ErrorDetail":
        if _unavailable_refusal(package, code, status):
            return RETRY
        return UNKNOWN if status == "unavailable" else DEFINITE
    if name == "claims.v1.ErrorDetail":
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
    if name == "swap.v1.ErrorDetail" and code == "INTERNAL_ERROR":
        # It changed nothing, as its contract says: no Swap was created,
        # reserved or canceled.
        return DEFINITE
    if package in ("marketdata.v1", "orderbook.v1") and bare_code(code) in UNAVAILABLE_STATUS_CODES:
        if _unavailable_refusal(package, code, status) and market_read_answers(
            procedure, package, code
        ):
            return RETRY
        if procedure and status in ("unauthenticated", "permission_denied"):
            # A code that says to read again is no refusal of the credentials.
            return UNKNOWN
    # Any other published service's detail reads by the status.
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
    """How a REST problem's code reads: ``UNKNOWN``, ``DEFINITE`` or ``RETRY``.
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
    if service_code and is_batch_backlogged(procedure, code):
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
    "read_connect_answer",
    "read_problem_answer",
    "rest_verdict",
]
