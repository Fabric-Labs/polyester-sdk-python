from __future__ import annotations

from datetime import datetime
from decimal import Decimal
from typing import TYPE_CHECKING

from polyester._problem import HTTPProblem

if TYPE_CHECKING:
    from polyester.models.system import ServerTime
    from polyester.models.trading import OrderFieldViolation, StopAllTradingResult

# Stable auth.v1.AuthErrorDetail codes used for MFA control flow.
# Prefer these over ConnectError message text.
AUTH_MFA_NOT_ENROLLED = "AUTH_MFA_NOT_ENROLLED"
AUTH_STEP_UP_REQUIRED = "AUTH_STEP_UP_REQUIRED"
AUTH_MFA_ELEVATION_REQUIRED = "AUTH_MFA_ELEVATION_REQUIRED"
AUTH_MFA_LAST_FACTOR_REQUIRED = "AUTH_MFA_LAST_FACTOR_REQUIRED"
AUTH_INTERNAL_ERROR = "AUTH_INTERNAL_ERROR"
# The account request changed nothing; retry the same request.
AUTH_TEMPORARILY_UNAVAILABLE = "AUTH_TEMPORARILY_UNAVAILABLE"
# A member call targeted the sub-account's owner: the owner cannot be invited,
# re-roled or removed. The request changed nothing.
AUTH_SUBACCOUNT_OWNER_ROLE_LOCKED = "AUTH_SUBACCOUNT_OWNER_ROLE_LOCKED"
# An API key scoped to a sub-account a trading bot held, after the bot's
# access ended (while the bot holds it the refusal is AUTH_STRATEGY_BOT_MANAGED).
# Connect ``failed_precondition``, HTTP 412. Final, not retryable: act with a
# key of the main account instead.
AUTH_STRATEGY_BOT_SUBACCOUNT_KEY_REFUSED = "AUTH_STRATEGY_BOT_SUBACCOUNT_KEY_REFUSED"

# A session-only method refused an account API key (or a session token that
# carries one): call it with an interactive session token.
AUTH_SESSION_KIND_NOT_ALLOWED = "AUTH_SESSION_KIND_NOT_ALLOWED"
# No credentials, or a missing, malformed or expired session token. REST
# names it ``UNAUTHENTICATED``.
AUTH_AUTHENTICATION_REQUIRED = "AUTH_AUTHENTICATION_REQUIRED"
# Why an API key's credentials were refused. ConnectRPC carries them in
# ``auth.v1.AuthErrorDetail``; REST names them without the ``AUTH_`` prefix.
AUTH_SIGNATURE_INVALID = "AUTH_SIGNATURE_INVALID"
AUTH_TIMESTAMP_SKEW = "AUTH_TIMESTAMP_SKEW"
AUTH_MISSING_HEADERS = "AUTH_MISSING_HEADERS"
AUTH_KEY_EXPIRED = "AUTH_KEY_EXPIRED"
AUTH_KEY_DISABLED = "AUTH_KEY_DISABLED"
AUTH_IP_NOT_ALLOWED = "AUTH_IP_NOT_ALLOWED"
AUTH_API_KEY_NOT_ACCEPTED = "AUTH_API_KEY_NOT_ACCEPTED"
# The ``X-API-RECV-WINDOW`` header is not one whole number of milliseconds from
# 1 to 60000, is empty, or is repeated (REST ``RECV_WINDOW_INVALID``, HTTP 401;
# ConnectRPC ``unauthenticated``). The request was not processed, and the same
# header is refused again: fix ``recv_window_ms``.
AUTH_RECV_WINDOW_INVALID = "AUTH_RECV_WINDOW_INVALID"
# The server already saw this exact signed request (REST ``REPLAY_DETECTED``,
# HTTP 401). The first copy may have been applied, so it is final: read back
# before sending the operation again, which signs it with a fresh timestamp.
AUTH_REPLAY_DETECTED = "AUTH_REPLAY_DETECTED"
API_KEY_AUTH_ERROR_CODES = frozenset(
    {
        AUTH_SIGNATURE_INVALID,
        AUTH_TIMESTAMP_SKEW,
        AUTH_MISSING_HEADERS,
        AUTH_KEY_EXPIRED,
        AUTH_KEY_DISABLED,
        AUTH_IP_NOT_ALLOWED,
        AUTH_API_KEY_NOT_ACCEPTED,
        AUTH_RECV_WINDOW_INVALID,
        AUTH_REPLAY_DETECTED,
    }
)

# A signed API-key request was refused because the key, or its account, holds
# its full share of the record that keeps signed requests from being replayed
# until their receive windows end (REST ``REPLAY_CAPACITY_EXHAUSTED``, HTTP 429;
# ConnectRPC ``resource_exhausted`` with ``AuthErrorDetail``). It raises
# :class:`PolyesterRateLimitError` with this ``code``, not an authentication
# error: the credentials are valid, the request was not processed, and the
# share frees as earlier windows end. It is retryable. It carries no
# ``Retry-After``, so ``retry_after`` is ``None`` unless the response named
# one: back off briefly and send again, which signs again with a fresh
# timestamp. A shorter ``recv_window_ms`` makes room sooner.
AUTH_REPLAY_CAPACITY_EXHAUSTED = "AUTH_REPLAY_CAPACITY_EXHAUSTED"

# orders.v1.ErrorCode of an order or trigger write whose receive window ended
# before it was sent on for admission (308; REST 400 ``REQUEST_DEADLINE_EXCEEDED``,
# ConnectRPC ``failed_precondition``). It passed authentication, but nothing
# changed and it is never an unknown outcome: it is retryable, and sending it
# again signs it with a fresh timestamp.
REQUEST_DEADLINE_EXCEEDED = "ERROR_CODE_REQUEST_DEADLINE_EXCEEDED"

# A valid signed wallet login named an account address no account uses, and
# the signing wallet is already linked to another account (ConnectRPC
# ``already_exists``, REST 409). Wallets are not moved between accounts and
# nothing changed. Terminal: the same request is refused again. Log in with
# the account address the wallet already uses.
AUTH_WALLET_ALREADY_LINKED = "AUTH_WALLET_ALREADY_LINKED"

# Code of a PolyesterApiError for a request body over the endpoint's size
# limit (REST problem ``REQUEST_TOO_LARGE``, HTTP 413). The API refuses it
# before reading or authenticating the request, so nothing changed, and the
# same body is refused again: reduce it to fit the limit.
REQUEST_TOO_LARGE = "REQUEST_TOO_LARGE"

# Gateway code for an API-key request whose signed timestamp is outside the
# allowed skew window.
TIMESTAMP_SKEW = "TIMESTAMP_SKEW"

# orders.v1.ErrorCode of a cancel (or modify) of an order that has already
# ended: filled, expired, canceled, or canceled by an earlier cancel.
ORDER_ALREADY_TERMINAL = "ERROR_CODE_ORDER_ALREADY_TERMINAL"

# orders.v1.ErrorCode of a cancel, pause, resume or modify of a trigger that
# has already ended (completed, canceled or failed), for at least 60 s after
# it ended; later the server may answer ERROR_CODE_TRIGGER_NOT_FOUND instead.
TRIGGER_STATUS_INVALID = "ERROR_CODE_TRIGGER_STATUS_INVALID"

# orders.v1.ErrorCode of a trigger modify that sets a new or different nonzero
# activation price after the trailing stop started tracking (315; REST 400
# ``TRIGGER_ACTIVATION_PRICE_NOT_MODIFIABLE``, ConnectRPC ``failed_precondition``),
# paused or not. The whole modify is refused and the trigger is unchanged; the
# same edit is refused again. Clearing the activation price with zero and
# repeating the current one stay accepted. To wait for a new activation price,
# cancel the trigger and create a new one.
TRIGGER_ACTIVATION_PRICE_NOT_MODIFIABLE = "ERROR_CODE_TRIGGER_ACTIVATION_PRICE_NOT_MODIFIABLE"

# orders.v1.ErrorCode values of an order refused for the account's or the API
# key's permissions. Each raises PolyesterAuthError with this code (HTTP 403)
# over ConnectRPC and REST alike; none is retryable. POLICY_SPOT_TRADE_DENY is
# the sub-account's policy lacking spot trading, API_KEY_SPOT_TRADE_DENY the
# API key's policy; API_KEY_POLICY_REQUIRED is a key with no policy; a
# main-account key whose market list excludes the pair is API_KEY_MARKET_DENY,
# a sub-account policy that does is POLICY_MARKET_DENY.
ORDER_PERMISSION_REFUSAL_CODES = frozenset(
    {
        "ERROR_CODE_POLICY_MARKET_DENY",
        "ERROR_CODE_POLICY_SPOT_TRADE_DENY",
        "ERROR_CODE_API_KEY_POLICY_REQUIRED",
        "ERROR_CODE_API_KEY_MARKET_DENY",
        "ERROR_CODE_API_KEY_SPOT_TRADE_DENY",
    }
)

# chain.withdraw.v1.ErrorCode of a new withdrawal to an external network whose
# withdrawals of the asset are temporarily suspended (50; REST 400
# ``ROUTE_SUSPENDED``, ConnectRPC ``failed_precondition``). Nothing was
# reserved for the refused request, so a fresh request is safe: submit a new
# one once the route's ``withdrawal_status`` in the deposit and withdraw config
# is ``"normal"`` again. Final, not retryable as is. Repeating an accepted
# request with the same idempotency key still returns the accepted withdrawal.
ROUTE_SUSPENDED = "ERROR_CODE_ROUTE_SUSPENDED"

# ledger.read.v1.ErrorCode of a balances statement export whose period starts
# before the earliest instant whose balances the account history holds (19;
# REST 409 ``STATEMENT_HISTORY_UNAVAILABLE``, ConnectRPC
# ``failed_precondition``). Nothing was created; raised as
# :class:`PolyesterStatementHistoryUnavailableError`, whose
# ``history_available_from`` is that instant. Not retryable as is.
STATEMENT_HISTORY_UNAVAILABLE = "ERROR_CODE_STATEMENT_HISTORY_UNAVAILABLE"

# transfer.v1.ErrorCode of an internal transfer batch whose idempotency key was
# abandoned with ``internal_transfers.abandon_batch`` before any batch was
# submitted under it (38; REST 400 ``IDEMPOTENCY_KEY_ABANDONED``, ConnectRPC
# ``failed_precondition``). Nothing moved under the key and nothing ever will.
# Final for that key, not retryable: submit the batch under a new idempotency
# key.
IDEMPOTENCY_KEY_ABANDONED = "ERROR_CODE_IDEMPOTENCY_KEY_ABANDONED"

# transfer.v1.ErrorCode of ``internal_transfers.abandon_batch_matching`` when
# the batch stored under the idempotency key came from another create request
# than the legs given (39; ConnectRPC ``failed_precondition``). The key and the
# funds are unchanged. Final for that request, not retryable: check which legs
# the key was created with.
BATCH_REQUEST_HASH_MISMATCH = "ERROR_CODE_BATCH_REQUEST_HASH_MISMATCH"

# chain.withdraw.v1.ErrorCode of a withdrawal, or an auto-withdraw destination,
# whose destination address is a deposit address issued for a Quick Swap (51;
# REST ``DESTINATION_SWAP_DEPOSIT_ADDRESS``). Such an address is never a
# withdrawal destination: a withdrawal could reach it after its swap stopped
# accepting deposits, and could then be neither swapped nor returned. A
# Polyester account's own deposit address is not affected. Nothing was
# reserved. Final, not retryable: choose another destination. Over ConnectRPC
# it is a PolyesterWithdrawError whose ``field_path`` names an auto-withdraw
# destination when the server names one; over REST it is a PolyesterApiError
# with the same code. is_destination_swap_deposit_address recognises both.
DESTINATION_SWAP_DEPOSIT_ADDRESS = "ERROR_CODE_DESTINATION_SWAP_DEPOSIT_ADDRESS"

# auth.v1.AuthErrorCode values of a refused X/Twitter or Discord link change
# (HTTP 412). ``PolyesterApiError.retry_at`` says when the same request may
# succeed. AUTH_SOCIAL_ACCOUNT_COOLDOWN: the provider account was unlinked from
# another Polyester account less than 30 days ago. AUTH_SOCIAL_CHANGE_LIMIT_REACHED:
# the account changed or unlinked that provider's account less than 30 days ago.
AUTH_SOCIAL_ACCOUNT_COOLDOWN = "AUTH_SOCIAL_ACCOUNT_COOLDOWN"
AUTH_SOCIAL_CHANGE_LIMIT_REACHED = "AUTH_SOCIAL_CHANGE_LIMIT_REACHED"

# Suffix of orders.v1.ErrorDetail codes for a mutation that was sent but not
# confirmed in time (e.g. ERROR_CODE_ORDER_CREATE_OUTCOME_UNKNOWN). The server
# may still have applied it: read back before retrying. Matching the suffix
# covers codes added to the enum later.
_OUTCOME_UNKNOWN_SUFFIX = "_OUTCOME_UNKNOWN"

# Generic codes a service can answer after it already forwarded a write, so
# they leave a mutation's outcome unknown, at any status and on any call. Keyed
# by the protobuf package of the service that answered, by code name without
# ``ERROR_CODE_``. Send such a write again only with the same request or
# idempotency key. Another service's code of the same name keeps its own
# reading. INTERNAL_ERROR: "the request failed because of an unexpected server
# error", so the server can't say whether a write applied.
_GENERIC_OUTCOME_UNKNOWN_CODES: dict[str, frozenset[str]] = {
    "orders.v1": frozenset({"UNAVAILABLE", "UPSTREAM_ERROR", "INTERNAL_ERROR"}),
    "chain.withdraw.v1": frozenset({"SERVICE_UNAVAILABLE", "INTERNAL_ERROR"}),
    "transfer.v1": frozenset({"SERVICE_UNAVAILABLE", "INTERNAL_ERROR"}),
    "claims.v1": frozenset({"INTERNAL_ERROR"}),
    "swap.v1": frozenset({"SERVICE_UNAVAILABLE"}),
    "ai.v1": frozenset({"SERVICE_UNAVAILABLE"}),
    "strategies.v1": frozenset({"SERVICE_UNAVAILABLE"}),
}

# Codes whose own status is unavailable, answered unavailable, that a retry
# can't help: definite, and not retryable. ACCOUNT_ROUTING_INVALID needs
# support; a paused claim payout keeps the claim; a QuickSwap without a
# deposit address is kept, and gets one on its own.
_FINAL_UNAVAILABLE_CODES: dict[str, frozenset[str]] = {
    "orders.v1": frozenset({"ACCOUNT_ROUTING_INVALID"}),
    "claims.v1": frozenset({"CLAIM_PAYOUT_UNAVAILABLE"}),
    "swap.quickswap.v1": frozenset({"ADDRESS_UNAVAILABLE"}),
}


class PolyesterError(Exception):
    """Base class for all SDK-raised errors.

    Every error that comes from an HTTP answer carries that answer's
    metadata: ``status_code``, its HTTP status, and ``retry_after``, the delay
    in seconds it asked for with ``Retry-After`` (or ``Retry-After-Ms``, or a
    rate-limit detail's ``retry_after_ms``), ``None`` when it named none.
    ``Retry-After`` may be delta-seconds or an HTTP-date: a date asks for the
    time from when the SDK reads the answer until that date, and ``0`` (retry
    now) once it has passed. A date is read after every other header, since it
    depends on this machine's clock agreeing with the server's. That
    includes a server deadline, an authentication or permission refusal and an
    answer whose body cannot be read. The SDK captures it once, where the
    transport reads the answer; an error with no answer behind it, such as a
    refused connection or a check made before sending, carries neither. The
    SDK's own retries of safe reads wait at least ``retry_after``.
    """

    problem: HTTPProblem | None = None
    retry_after: float | None = None
    status_code: int | None = None
    # Set where a call decides the outcome itself: False for a failure whose
    # outcome is unknown whatever it maps to (a batch transfer's server
    # failure), None to apply the general rules.
    _outcome_known: bool | None = None

    # The status the error mapping read a code as, kept for classification
    # only; ``status_code`` reports the answer's own.
    _admission_status: int | None = None

    # The protobuf package of the service whose contract code the error
    # carries: its typed detail's, or for a REST problem the requested
    # service's when that service's contract defines the code.
    _service: str | None = None

    # A code whose own contract status is unavailable, answered unavailable
    # (HTTP 503): a typed detail, or a REST problem code the requested
    # service defines. A definite answer that a retry may change, unless the
    # code itself says otherwise.
    _typed_unavailable: bool = False

    # A code read as retryable by its name alone, answered by a service that
    # does not define it: unrecognised there, so a refusal that is not
    # retryable.
    _unrecognised_code: bool = False

    # An orders final limit answered by the orders or triggers service: a
    # refusal that is not retryable, whatever the status.
    _final_refusal: bool = False

    # A code answered aborted (ConnectRPC ``aborted``, HTTP 409): a refusal
    # that is not retryable, unless its contract asks for a retry there.
    _aborted_refusal: bool = False

    # A code whose contract asks for a retry, answered with its own status
    # (claims ERROR_CODE_CONFLICT, ConnectRPC aborted or HTTP 409).
    _retryable_at_own_status: bool = False


class PolyesterAuthError(PolyesterError):
    """Raised when credentials are missing or rejected."""

    def __init__(
        self,
        message: str,
        *,
        status_code: int | None = None,
        label: str | None = None,
        body: str | None = None,
        code: str | None = None,
        context: str | None = None,
        endpoint: str | None = None,
    ) -> None:
        super().__init__(message)
        self.status_code = status_code
        self.label = label
        self.body = body
        self.code = code
        self.context = context or label
        self.endpoint = endpoint


class PolyesterValidationError(PolyesterError):
    """Raised when public SDK input cannot be converted to wire input.

    For a check the server makes too, ``code`` is the orders error code the
    server answers (for example ``ERROR_CODE_BAD_PRICE``) and ``violations``
    the field violations it returns, so client-side and server-side refusals
    read the same. Both are empty for SDK-only checks.
    """

    def __init__(
        self,
        message: str = "",
        *,
        code: str | None = None,
        violations: list[OrderFieldViolation] | None = None,
    ) -> None:
        super().__init__(message)
        self.code = code
        self.violations = list(violations or [])


class PolyesterTransportError(PolyesterError):
    """Raised for network, timeout, or transport/runtime failures."""


class PolyesterRedirectError(PolyesterError):
    """Raised when a request signed with an API key is answered with an HTTP redirect.

    The SDK never follows such a redirect: the signature, key ID and timestamp
    would reach the redirect target, which could replay the request within its
    receive window, and the signature covers the path, so even a same-origin
    redirect to another path could not verify.

    ``status_code`` is the redirect status, such as 307 or 308. ``origin`` is
    the scheme, host and port the redirect named, without its path, query or
    userinfo; ``same_origin`` says whether it is the origin the request was
    sent to.

    Nothing was sent to the redirect target. A redirect does not prove that
    the configured ``api_url`` did not apply the request before answering with
    it, so :func:`mutation_outcome_unknown` is true: read a mutation back
    before sending it again. Sending it again gets the same redirect, so
    :func:`is_retryable_error` is false. Set ``api_url`` to the API's own
    origin.

    ``malformed`` is true when the redirect's ``Location`` does not parse as a
    URL; ``origin`` is then empty. Such a redirect cannot be followed, and the
    error never repeats the ``Location``, which may carry credentials in its
    userinfo or query.
    """

    def __init__(
        self, *, status_code: int, origin: str, same_origin: bool, malformed: bool = False
    ) -> None:
        self.status_code = status_code
        self.origin = origin
        self.same_origin = same_origin
        self.malformed = malformed
        if malformed:
            super().__init__(
                f"signed request was redirected (HTTP {status_code}) to a malformed Location; "
                "the SDK does not follow redirects of signed requests: "
                "set api_url to the API's origin"
            )
            return
        where = "within its origin" if same_origin else "to another origin"
        super().__init__(
            f"signed request was redirected (HTTP {status_code}) {where}, {origin}; "
            "the SDK does not follow redirects of signed requests: "
            "set api_url to the API's origin"
        )


class PolyesterCatalogHydrationError(PolyesterError):
    """Raised when a catalog the client loads at startup could not be loaded.

    The client loads two catalogs when it is created: the spot config, which
    every call that names a market by symbol or needs a pair's scales waits
    for, and the funding (deposit/withdraw) config, which only
    ``zipper.subscribe_zipped_asset_supply`` waits for. When a load failed,
    those calls raise this error instead of refusing the symbol, as do
    :meth:`AsyncPolyester.wait_for_catalogs` (spot config) and
    :meth:`AsyncPolyester.wait_for_funding_catalog` (funding config).
    Create a new client to load the catalogs again.

    ``catalog`` is ``"spot"`` or ``"funding"``; ``operation`` the Connect
    procedure that failed, such as
    ``chain.zipper.v1.ZipperService/GetDepositWithdrawConfig``; ``failure``
    one of ``"timeout"``, ``"connection_closed"``, ``"connect_failed"``,
    ``"unavailable"``, ``"invalid"`` (the response did not validate) or
    ``"error"``; ``attempts`` how many times it was read; and
    ``response_ref`` the edge's reference of the last failed response (the
    ``cf-ray`` header), when one arrived. ``__cause__`` is the last failure,
    the one ``catalogs_last_error`` holds for the spot config. The message
    carries no credentials and no proxy URL. Each attribute is ``None`` when
    the error does not come from a catalog load.
    """

    def __init__(
        self,
        message: str = "",
        *,
        catalog: str | None = None,
        operation: str | None = None,
        failure: str | None = None,
        attempts: int | None = None,
        response_ref: str | None = None,
    ) -> None:
        super().__init__(message)
        self.catalog = catalog
        self.operation = operation
        self.failure = failure
        self.attempts = attempts
        self.response_ref = response_ref


class PolyesterResponseContractError(PolyesterError):
    """Raised when a successful mutation response violates its wire contract."""

    def __init__(self, context: str, message: str) -> None:
        super().__init__(f"{context}: {message}")
        self.context = context


class PolyesterRateLimitError(PolyesterTransportError):
    """Raised when the API returns a rate-limit response.

    ``code`` retains a service error name, or is ``None`` when none was supplied.
    Known order codes use their ``ERROR_CODE_`` enum names. An attached orders
    detail with no code uses ``ERROR_CODE_UNSPECIFIED``; a standalone rate-limit
    detail has no service code.

    ``detail`` is the structured ``polyester.ratelimit.v1.RateLimitDetail``
    payload when the server attached it: ConnectRPC details, an in-band order
    rejection, or the ``rateLimit`` object of a REST ``RATE_LIMIT_EXCEEDED``
    problem, whose fields are all optional. The gateway's own refusal names
    only ``reason`` and ``scope`` (``CLIENT_IP``, no ``operation_id``); a
    service's also names the operation, the policy class and the remaining
    quota. ``retry_after`` prefers ``detail.retry_after_ms``, then a numeric
    ``Retry-After``, ``Retry-After-Ms``, ``Grpc-Retry-Pushback-Ms`` and last a
    ``Retry-After`` HTTP-date; it is ``None`` when the server gave no hint, as
    for a refusal of too many concurrent requests, so back off on your own
    schedule then.
    """

    def __init__(
        self,
        message: str,
        *,
        retry_after: float | None = None,
        detail: object | None = None,
        code: str | None = None,
        cause_code: str | None = None,
        level_index: int | None = None,
    ) -> None:
        super().__init__(message)
        self.retry_after = retry_after
        self.detail = detail
        self.code = code
        # A ladder refused because one of its orders ran out of request quota
        # (ERROR_CODE_LADDER_LEVEL_REJECTED with cause ERROR_CODE_RATE_LIMIT_EXCEEDED,
        # ConnectRPC only), as on PolyesterApiError; None otherwise.
        self.cause_code = cause_code
        self.level_index = level_index


class PolyesterServerError(PolyesterTransportError):
    """Raised for server-side failures and any HTTP error that can't prove a refusal.

    That is a 5xx, or a 4xx other than 401 and 403 with no code in the
    contract's form: a gateway or an edge can send those too. A code whose
    own contract status is unavailable, answered unavailable, is raised as
    this error too, as the service's decision: :func:`mutation_outcome_unknown`
    is false for it, unless its code is one a service can answer after it
    forwarded a write.
    ``code`` keeps the answer's code (a 503 problem's ``UPSTREAM_ERROR``, or
    an unrecognised code kept for diagnosis), and ``status_code`` the HTTP
    status. ``retry_after``
    is the delay in seconds a temporary failure's ``Retry-After`` or
    ``Retry-After-Ms`` asked for (a ``Retry-After`` HTTP-date only when no
    clock-independent header names one), on an HTTP 503, 502 or 504 answer or
    a ConnectRPC ``unavailable`` one; ``None`` when it named none. The SDK's
    own retries of safe reads wait at least that long.
    """

    def __init__(
        self,
        message: str,
        *,
        code: str | None = None,
        status_code: int | None = None,
        raw: object | None = None,
        retry_after: float | None = None,
    ) -> None:
        super().__init__(message)
        self.code = code
        self.status_code = status_code
        self.raw = raw
        self.retry_after = retry_after


class PolyesterTimeoutError(PolyesterTransportError):
    """Raised when a request deadline expires before a response arrives.

    Non-retryable with outcome unknown: a mutation may still have been
    applied, so reconcile before retrying it (see :func:`mutation_outcome_unknown`).
    """


class PolyesterBatchReplaceTimeoutError(PolyesterTimeoutError):
    """Raised when a batch replace has no status, or still has admitted items,
    at the end of its status window or of the caller's timeout.

    The server keeps a batch's status for 60 seconds from acceptance. A
    ``not_found`` status read does not mean an item was refused, so reconcile
    the orders themselves with order reads.
    ``last_status`` is the last status read, or ``None`` when none succeeded.
    """

    def __init__(self, message: str, *, batch_request_id: str, last_status: object | None) -> None:
        super().__init__(message)
        self.batch_request_id = batch_request_id
        self.last_status = last_status


class PolyesterTimestampSkewError(PolyesterTransportError):
    """Raised when the API-key request timestamp is outside the allowed skew window.

    Retryable: the gateway rejected the request before any service saw it,
    and a retry signs it again with a fresh timestamp. If it persists, the
    local clock is wrong: ``timestamp_window`` (a
    :class:`~polyester.models.ServerTime`) is the server time of the refusal
    and the window it applied, ``None`` when the answer names none; measure
    the offset of this host's clock from ``timestamp_window.server_time_ms``
    or from ``client.get_time()``. For large bursts, bound concurrency so
    requests do not wait locally past the skew window.
    """

    code = TIMESTAMP_SKEW

    def __init__(
        self,
        message: str = "API key timestamp is outside the allowed skew window.",
        *,
        status_code: int | None = None,
        timestamp_window: ServerTime | None = None,
    ) -> None:
        super().__init__(message)
        self.status_code = status_code
        self.timestamp_window = timestamp_window


class PolyesterApiError(PolyesterError):
    """Raised for structured Connect/API errors.

    ``cause_code`` and ``level_index`` explain a trigger create refused with
    ``ERROR_CODE_LADDER_LEVEL_REJECTED``: ``cause_code`` is the code the
    ladder's refused order would return as a single order (for example
    ``ERROR_CODE_MAX_OPEN_ORDERS_PER_PAIR``), and ``level_index`` is that
    order's zero-based index among the ladder's orders, so ``0`` is the first
    order. Both are ``None`` for every other error. Over REST they come from
    the problem's ``causeCode`` and ``levelIndex``.

    ``retry_at`` is when the same request may succeed, an aware UTC datetime,
    on ``AUTH_SOCIAL_ACCOUNT_COOLDOWN`` and ``AUTH_SOCIAL_CHANGE_LIMIT_REACHED``
    (``auth.v1.AuthErrorDetail.retry_after``); ``None`` otherwise.

    ``existing_order_id`` is set on an ``ERROR_CODE_CONFLICT_DUPLICATE_CLIENT_ORDER_ID``
    order rejection: the public ID of the order that already holds the client
    order ID, when the server knows it.

    ``violations`` names the request fields to fix: the field violations of an
    ``orders.v1.ErrorDetail``, or the ``violations`` of a REST problem body.
    ConnectRPC names request fields by their proto names
    (``order.base_qty_scaled``), REST by the REST request fields
    (``order.baseQty``). Branch on ``code``, then on each ``rule_id``.
    """

    # The size limit in bytes a ConnectRPC request refused with
    # ``REQUEST_TOO_LARGE`` was over, from its ``RequestErrorDetail``; ``None``
    # for every other error and for a REST refusal, which names no limit.
    limit_bytes: int | None = None
    # With ``ERROR_CODE_CLAIM_OUTCOME_UNKNOWN``: the daily reward claim that
    # was recorded and whose payout was submitted but not confirmed, from its
    # ``claims.v1.ErrorDetail`` (or the REST problem's ``claim_id``), whatever
    # transport or HTTP status carried it. Not a refusal: the claim exists and
    # is never paid twice. ``None`` for every other error.
    claim_id: str | None = None

    def __init__(
        self,
        message: str,
        *,
        code: str | None = None,
        metadata: dict[str, str] | None = None,
        raw: object | None = None,
        existing_order_id: str | None = None,
        violations: list[OrderFieldViolation] | None = None,
        cause_code: str | None = None,
        level_index: int | None = None,
        retry_at: datetime | None = None,
    ) -> None:
        super().__init__(message)
        self.code = code
        self.metadata = metadata or {}
        self.raw = raw
        self.existing_order_id = existing_order_id
        self.violations = list(violations or [])
        self.cause_code = cause_code
        self.level_index = level_index
        self.retry_at = retry_at


class PolyesterWithdrawError(PolyesterApiError):
    """A withdrawal or auto-withdraw refusal that carries a
    ``chain.withdraw.v1.ErrorDetail``.

    ``code`` is the ``chain.withdraw.v1.ErrorCode`` name, such as
    ``ERROR_CODE_DESTINATION_INVALID``. ``field_path`` names the request field
    to fix, such as ``destinations[0].min_amount_e18``, when the server names
    one. ``min_floor_e18`` (exact, scaled by 1e18) and ``min_floor`` (whole
    units) are set on ``ERROR_CODE_MIN_AMOUNT_BELOW_FLOOR``: the least amount a
    payout to that destination can pay now.

    ``ERROR_CODE_EXTERNAL_DESTINATION_COOLING_DOWN`` refuses a broker vault's
    payout to a destination added to its whitelist less than 24 hours ago. The
    destination is listed, so this is not a whitelist error, and nothing was
    reserved: send it again at ``payable_from``, which is ``None`` when that
    time is not known yet. :func:`is_retryable_error` reports ``False``, since
    an immediate retry is refused the same way.

    ``ERROR_CODE_ROUTE_SUSPENDED`` (:data:`ROUTE_SUSPENDED`) refuses a new
    withdrawal to an external network whose withdrawals of the asset are
    temporarily suspended. Nothing was reserved for the refused request, so a
    fresh request is safe: submit a new one once the route's
    ``withdrawal_status`` in ``zipper.get_deposit_withdraw_config()`` is
    ``"normal"`` again. :func:`is_retryable_error` reports ``False``.

    ``ERROR_CODE_DESTINATION_SWAP_DEPOSIT_ADDRESS``
    (:data:`DESTINATION_SWAP_DEPOSIT_ADDRESS`) refuses a destination that is a
    deposit address issued for a Quick Swap, which is never a withdrawal
    destination. Nothing was reserved; on an auto-withdraw destination
    ``field_path`` names it when the server names one. Over REST the same
    refusal is a :class:`PolyesterApiError` with the same ``code``.
    :func:`is_retryable_error` reports ``False``: choose another destination.
    """

    def __init__(
        self,
        message: str,
        *,
        code: str | None = None,
        raw: object | None = None,
        field_path: str | None = None,
        min_floor_e18: str | None = None,
        payable_from: datetime | None = None,
    ) -> None:
        super().__init__(message, code=code, raw=raw)
        self.field_path = field_path
        self.min_floor_e18 = min_floor_e18
        self.payable_from = payable_from

    @property
    def min_floor(self) -> Decimal | None:
        """``min_floor_e18`` in whole units, exact whatever the decimal context."""
        if self.min_floor_e18 is None:
            return None
        # Imported here: polyester.codecs.scalars imports this module.
        from polyester.codecs.scalars import format_scaled

        return Decimal(format_scaled(int(self.min_floor_e18), 18))


class PolyesterStatementHistoryUnavailableError(PolyesterApiError):
    """Raised when a balances statement export starts before the account
    history (:data:`STATEMENT_HISTORY_UNAVAILABLE`, ConnectRPC
    ``failed_precondition``).

    ``history_available_from`` is the earliest acceptable ``start_time``: the
    earliest instant whose balances the account history holds, read from the
    ConnectRPC detail or the REST problem's ``historyAvailableFrom``, as an
    aware UTC datetime. A ``datetime`` holds microseconds, so an instant with
    sub-microsecond digits is rounded up to the next microsecond, never down,
    and passing it back as ``start_time`` is accepted. ``None`` when the
    server did not name it, or named an instant no ``datetime`` represents
    once rounded up (past the year 9999). Nothing was created: create the export again
    with a ``start_time`` at or after it. :func:`is_retryable_error` reports
    ``False``, since the same request is refused the same way.
    """

    def __init__(
        self,
        message: str,
        *,
        raw: object | None = None,
        history_available_from: datetime | None = None,
    ) -> None:
        super().__init__(message, code=STATEMENT_HISTORY_UNAVAILABLE, raw=raw)
        self.history_available_from = history_available_from


class PolyesterSubaccountOwnerRoleLockedError(PolyesterApiError):
    """Raised when a sub-account member call targets the sub-account's owner.

    Inviting the owner, accepting an invite whose grantee is the owner,
    changing the owner's role and removing the owner are refused with
    ``AUTH_SUBACCOUNT_OWNER_ROLE_LOCKED`` (Connect ``failed_precondition``,
    REST HTTP 412). The request changed nothing; it is not retryable. Show
    "The owner's role can't be changed", and don't offer these actions for
    the member whose role is ``OWNER``.
    """

    def __init__(
        self,
        message: str = "The sub-account owner's role can't be changed.",
        *,
        status_code: int | None = None,
        raw: object | None = None,
    ) -> None:
        super().__init__(message, code=AUTH_SUBACCOUNT_OWNER_ROLE_LOCKED, raw=raw)
        self.status_code = status_code


class PolyesterSessionRequiredError(PolyesterAuthError, PolyesterApiError):
    """Raised when a session-only method is called with an account API key.

    Every method that accepts only a session token answers an API key (or a
    session token that carries one) with ``AUTH_SESSION_KIND_NOT_ALLOWED``:
    Connect ``permission_denied`` with an ``auth.v1.AuthErrorDetail``, REST
    HTTP 403 with that problem ``code``. Withdrawals, auto-withdraw rules and
    portfolio equity reads included. Call the method with an interactive
    session token instead; not retryable.

    It is both a :class:`PolyesterAuthError` and a :class:`PolyesterApiError`,
    the two errors these refusals raised before, so existing handlers keep
    catching it.
    """

    def __init__(
        self,
        message: str = "interactive session required",
        *,
        status_code: int | None = None,
        raw: object | None = None,
    ) -> None:
        super().__init__(message, status_code=status_code, code=AUTH_SESSION_KIND_NOT_ALLOWED)
        self.raw = raw


# REST problem codes that differ from their AuthErrorCode by more than the
# ``AUTH_`` prefix.
_REST_AUTH_CODE_ALIASES = {"UNAUTHENTICATED": AUTH_AUTHENTICATION_REQUIRED}


def auth_error_code_from_rest(code: str | None) -> str | None:
    """Map a REST problem ``code`` to its ``auth.v1.AuthErrorCode`` name.

    ``SIGNATURE_INVALID`` becomes ``AUTH_SIGNATURE_INVALID`` and
    ``UNAUTHENTICATED`` becomes ``AUTH_AUTHENTICATION_REQUIRED``; an
    ``AUTH_``-prefixed code stays as is. ``None`` for a code that is not an
    auth error code this SDK knows.
    """
    if not code:
        return None
    if code in _REST_AUTH_CODE_ALIASES:
        return _REST_AUTH_CODE_ALIASES[code]
    from polyester.gen.auth.v1 import auth_pb2

    name = code if code.startswith("AUTH_") else f"AUTH_{code}"
    if name == "AUTH_UNSPECIFIED" or name not in auth_pb2.AuthErrorCode.DESCRIPTOR.values_by_name:
        return None
    return name


def auth_error_code(err: BaseException) -> str | None:
    """Return the ``auth.v1.AuthErrorCode`` name of an error, or ``None``.

    Reads the ``AuthErrorDetail`` of a ConnectRPC error and the ``code`` of a
    REST problem body the same way, so one check covers both transports:
    ``AUTH_SIGNATURE_INVALID``, ``AUTH_TIMESTAMP_SKEW``, ``AUTH_IP_NOT_ALLOWED``,
    ``AUTH_SESSION_KIND_NOT_ALLOWED`` and so on. A REST ``UNAUTHENTICATED``
    reads ``AUTH_AUTHENTICATION_REQUIRED``. ``None`` for an error that carries
    no auth code, such as an orders error.
    """
    if isinstance(err, PolyesterTimestampSkewError):
        return AUTH_TIMESTAMP_SKEW
    if isinstance(err, (PolyesterApiError, PolyesterAuthError)) and err.code:
        return auth_error_code_from_rest(err.code)
    if isinstance(err, PolyesterRateLimitError) and (err.code or "").startswith("AUTH_"):
        return err.code
    return None


def is_session_required(err: BaseException) -> bool:
    """True when a session-only method refused an API key
    (``AUTH_SESSION_KIND_NOT_ALLOWED``); see :class:`PolyesterSessionRequiredError`."""
    return auth_error_code(err) == AUTH_SESSION_KIND_NOT_ALLOWED


def is_wallet_already_linked(err: BaseException) -> bool:
    """True when a wallet login was refused because the wallet is already
    linked to another account (``AUTH_WALLET_ALREADY_LINKED``). It is terminal:
    log in with the account address the wallet already uses."""
    return auth_error_code(err) == AUTH_WALLET_ALREADY_LINKED


def is_recv_window_invalid(err: BaseException) -> bool:
    """True when the request's ``X-API-RECV-WINDOW`` header was refused
    (``AUTH_RECV_WINDOW_INVALID``). Not retryable without fixing the window."""
    return auth_error_code(err) == AUTH_RECV_WINDOW_INVALID


def is_replay_capacity_exhausted(err: BaseException) -> bool:
    """True when the API key's or account's share of the replay record is full
    (``AUTH_REPLAY_CAPACITY_EXHAUSTED``). Retryable after a short backoff."""
    return auth_error_code(err) == AUTH_REPLAY_CAPACITY_EXHAUSTED


def is_request_deadline_exceeded(err: BaseException) -> bool:
    """True when a write's receive window ended before admission
    (``ERROR_CODE_REQUEST_DEADLINE_EXCEEDED``). Nothing changed; retryable."""
    return isinstance(err, PolyesterApiError) and err.code == REQUEST_DEADLINE_EXCEEDED


def is_route_suspended(err: BaseException) -> bool:
    """Whether ``err`` refuses a withdrawal because its route's withdrawals are
    temporarily suspended (:data:`ROUTE_SUSPENDED`). Nothing was reserved:
    submit a new request once the route's ``withdrawal_status`` is
    ``"normal"`` again."""
    return isinstance(err, PolyesterApiError) and err.code == ROUTE_SUSPENDED


def is_idempotency_key_abandoned(err: BaseException) -> bool:
    """Whether ``err`` refuses an internal transfer batch because its
    idempotency key was abandoned (:data:`IDEMPOTENCY_KEY_ABANDONED`). Nothing
    moved under the key; final: submit the batch under a new key."""
    return isinstance(err, PolyesterApiError) and err.code == IDEMPOTENCY_KEY_ABANDONED


def is_batch_request_hash_mismatch(err: BaseException) -> bool:
    """Whether ``err`` refuses ``internal_transfers.abandon_batch_matching``
    because the batch stored under the key came from another request
    (:data:`BATCH_REQUEST_HASH_MISMATCH`). The key and the funds are
    unchanged; final, not retryable."""
    return isinstance(err, PolyesterApiError) and err.code == BATCH_REQUEST_HASH_MISMATCH


def is_destination_swap_deposit_address(err: BaseException) -> bool:
    """Whether ``err`` refuses a withdrawal, or an auto-withdraw destination,
    because its destination is a deposit address issued for a Quick Swap
    (:data:`DESTINATION_SWAP_DEPOSIT_ADDRESS`), over ConnectRPC or REST.
    Nothing was reserved; final: choose another destination."""
    return isinstance(err, PolyesterApiError) and err.code == DESTINATION_SWAP_DEPOSIT_ADDRESS


def is_request_too_large(err: BaseException) -> bool:
    """True when a request over the endpoint's size limit was refused
    (``REQUEST_TOO_LARGE``: REST HTTP 413, or a ConnectRPC
    ``resource_exhausted`` carrying a ``RequestErrorDetail``, whose limit is
    ``err.limit_bytes``). Nothing changed and it is never retried: reduce the
    request."""
    return isinstance(err, PolyesterApiError) and err.code == REQUEST_TOO_LARGE


def is_order_already_terminal(err: BaseException) -> bool:
    """True when a cancel (or modify) named an order that has already ended.

    A cancel is refused ``ERROR_CODE_ORDER_ALREADY_TERMINAL`` once its order
    has ended, by this cancel or otherwise (filled, expired, canceled),
    including a repeat of the cancel that ended it. Treat it as "already
    done" and read the order for how it ended.

    It matches that code only. Once the exchange can no longer confirm an
    ended order (by client order ID after at least a minute; by order ID
    after some exchange maintenance), a cancel or modify of it raises
    ``ERROR_CODE_ORDER_UNKNOWN`` instead, as for an ID never placed: for an
    order the caller placed, read it and treat it as done if it ended.
    """
    return isinstance(err, PolyesterApiError) and err.code == ORDER_ALREADY_TERMINAL


def is_trigger_already_ended(err: BaseException) -> bool:
    """True when a trigger cancel, pause, resume or modify named a trigger that
    has already ended (``ERROR_CODE_TRIGGER_STATUS_INVALID``, HTTP 400).

    The server answers it for at least 60 seconds after the trigger ends,
    including a repeat of a cancel that succeeded. Treat it as "already done"
    and read the trigger for how it ended. Later the server may answer
    ``ERROR_CODE_TRIGGER_NOT_FOUND`` instead; this helper is false for that
    code, which also names an ID that is none of the account's triggers, so
    treat it as ended only for a trigger you know you created.
    """
    return isinstance(err, PolyesterApiError) and err.code == TRIGGER_STATUS_INVALID


def is_mfa_enrollment_required(err: BaseException) -> bool:
    """True when the caller must enroll an MFA factor before continuing."""
    return auth_error_code(err) == AUTH_MFA_NOT_ENROLLED


def is_step_up_required(err: BaseException) -> bool:
    """True when the caller must retry with a fresh X-Auth-Step-Up proof."""
    return auth_error_code(err) == AUTH_STEP_UP_REQUIRED


def is_mfa_elevation_required(err: BaseException) -> bool:
    """True when the caller needs a recent MFA-elevated interactive session."""
    return auth_error_code(err) == AUTH_MFA_ELEVATION_REQUIRED


def is_mfa_last_factor_required(err: BaseException) -> bool:
    """True when the final active MFA factor cannot be removed."""
    return auth_error_code(err) == AUTH_MFA_LAST_FACTOR_REQUIRED


class PolyesterNotImplementedError(PolyesterApiError):
    """Raised for Connect ``unimplemented`` or a contract code at HTTP 501: the
    server does not offer this RPC or feature. Not retryable."""

    def __init__(self, message: str, *, code: str | None = "unimplemented") -> None:
        super().__init__(message, code=code)


class PolyesterRouteNotFoundError(PolyesterNotImplementedError):
    """Raised when the gateway has no route for a Connect RPC (plain HTTP 404).

    Outcome unknown: whatever answered isn't the service, so it can't prove that
    a mutation wasn't applied. Not retryable.
    """

    def __init__(self, procedure: str | None = None) -> None:
        hint = (
            f"RPC not exposed on this API host{f': {procedure}' if procedure else ''}. "
            "The procedure may be unimplemented on devnet or disabled in this environment."
        )
        super().__init__(hint, code="route_not_found")
        self.procedure = procedure


def is_not_found(err: BaseException) -> bool:
    """Return whether an API error means the requested resource is absent.

    Gateway route 404s are intentionally excluded: an unavailable RPC is not a
    successful idempotent delete/cancel.
    """
    if not isinstance(err, PolyesterApiError) or isinstance(err, PolyesterRouteNotFoundError):
        return False
    code = str(err.code or "").strip().lower().replace("-", "_")
    return code == "not_found" or code.endswith("_not_found")


class PolyesterRealtimeError(PolyesterError):
    """Raised for realtime connection, subscription, or decode failures.

    ``code`` is the private WebSocket request error code (for example
    ``FORBIDDEN``), or for a refused WebSocket upgrade the ``code`` of the
    problem body the server answered (for example
    ``TOO_MANY_SESSIONS_API_KEY``), with the whole body in ``problem``;
    ``close_code`` is the WebSocket close code that ended the stream (for
    example ``4403``). Both are ``None`` when not applicable.
    """

    def __init__(
        self,
        message: str = "",
        *,
        code: str | None = None,
        close_code: int | None = None,
    ) -> None:
        super().__init__(message)
        self.code = code
        self.close_code = close_code


class PolyesterRealtimeOverflowError(PolyesterRealtimeError):
    """Raised when a realtime subscription queue is full.

    Subscriptions fail instead of silently dropping updates so callers can
    recover (reconnect, resubscribe, or slow their consumer).
    """


class PolyesterSubscriptionEndedError(PolyesterRealtimeError):
    """The server ended a realtime subscription and the SDK stopped.

    ``channel`` names it; ``unsubscribe_code`` and ``server_reason`` are the
    server's code and text. ``reason`` says why it did not resume:

    - ``not_resubscribable``: no sub-account's access governs the channel, or
      automatic reconnection is off. Subscribe again if it should still be live.
    - ``access_removed``: a sub-account update on this client said removed true.
    - ``not_listed``: ``ListSubaccounts`` no longer lists it with a role.
    - ``list_refused``: ``ListSubaccounts`` refused this key; ``__cause__`` holds it.
    - ``token_refused``: a fresh subscribe token was refused; ``__cause__`` holds it.
    - ``retries_exhausted``: bounded attempts did not hold; ``__cause__`` holds
      the last failure, if any.
    """

    def __init__(
        self,
        *,
        channel: str,
        unsubscribe_code: int,
        server_reason: str,
        reason: str,
        cause: BaseException | None = None,
    ) -> None:
        message = (
            f"server ended realtime subscription to {channel!r} "
            f"(code {unsubscribe_code}: {server_reason}): {reason}"
        )
        if cause is not None:
            message = f"{message}: {cause}"
        super().__init__(message)
        self.channel = channel
        self.unsubscribe_code = unsubscribe_code
        self.server_reason = server_reason
        self.reason = reason
        self.__cause__ = cause


class PolyesterStopAllTradingIncompleteError(PolyesterError):
    """Raised by ``orders.stop_all_trading`` when the server accepted its
    cancel-all but it did not cancel every matched order.

    ``failed_cancels`` matched orders could not be submitted for cancellation
    and may still be open, or the answer's ``status`` was not ``"submitted"``
    (a ``"dry_run"`` canceled nothing). ``result`` is the stop's result. The
    outcome is known, so :func:`mutation_outcome_unknown` reports ``False``.
    Call ``stop_all_trading`` again: each call cancels fresh, so a second call
    covers the orders this one left.
    """

    _outcome_known = True

    def __init__(self, result: StopAllTradingResult) -> None:
        cancel_all = result.cancel_all
        self.result = result
        self.status = cancel_all.status if cancel_all is not None else None
        self.failed_cancels = cancel_all.failed_cancels if cancel_all is not None else 0
        if self.status != "submitted":
            message = (
                f"stop all trading was answered {self.status}, not submitted, and canceled "
                "nothing; call it again"
            )
        else:
            message = (
                f"stop all trading could not submit {self.failed_cancels} matched orders for "
                "cancellation, which may still be open; call it again"
            )
        super().__init__(message)


def _is_outcome_unknown_api_error(err: BaseException) -> bool:
    return (
        isinstance(err, PolyesterApiError)
        and err.code is not None
        and err.code.endswith(_OUTCOME_UNKNOWN_SUFFIX)
    )


def _code_in(
    err: BaseException, table: dict[str, frozenset[str]], *, any_service: bool = False
) -> bool:
    """Whether the contract code ``err`` carries is in ``table`` for its
    service. An error that names no service matches any service's codes when
    ``any_service`` is set, so the cautious reading wins."""
    code = getattr(err, "code", None)
    # Any error an answer maps to: a rate limit, an authentication or
    # permission refusal and a not-implemented answer included.
    if not isinstance(
        err, (PolyesterApiError, PolyesterTransportError, PolyesterAuthError)
    ) or not isinstance(code, str):
        return False
    name = code.removeprefix("ERROR_CODE_")
    service = err._service
    if service is None:
        return any_service and any(name in codes for codes in table.values())
    return name in table.get(service, frozenset())


def _is_generic_outcome_unknown(err: BaseException) -> bool:
    """Whether ``err`` carries a code of ``_GENERIC_OUTCOME_UNKNOWN_CODES``."""
    return _code_in(err, _GENERIC_OUTCOME_UNKNOWN_CODES, any_service=True)


def is_retryable_error(err: BaseException) -> bool:
    """True only when the request changed nothing and the same request may
    succeed later.

    True for a code whose own contract status is unavailable, answered
    unavailable (ConnectRPC ``unavailable`` with the service's typed detail,
    or a REST 503 problem whose code the requested service defines), such as
    ``ERROR_CODE_FEE_SCHEDULE_UNAVAILABLE``,
    ``ERROR_CODE_ACCOUNT_SHARD_UNAVAILABLE`` or ledger
    ``ERROR_CODE_UPSTREAM_ERROR``. Not retryable among those, since a retry
    can't help: ``ERROR_CODE_ACCOUNT_ROUTING_INVALID``, claims
    ``ERROR_CODE_CLAIM_PAYOUT_UNAVAILABLE``, Quick Swap ``ADDRESS_UNAVAILABLE``,
    and the generic codes for which :func:`mutation_outcome_unknown` is true.
    Also true for claims ``ERROR_CODE_CONFLICT`` answered with its own status
    (ConnectRPC ``aborted``, HTTP 409); any other code answered aborted is a
    refusal that is not retryable, a backoff hint or a retryable name
    included. Except answered aborted, true at any status for
    ``AUTH_TEMPORARILY_UNAVAILABLE``, ``ERROR_CODE_ACCOUNT_REPAIRING`` and
    ``ERROR_CODE_REQUEST_DEADLINE_EXCEEDED``, and for rate limits and a
    timestamp skew. A code that is retryable by its name, such as
    ``ERROR_CODE_ACCOUNT_REPAIRING`` or ``ERROR_CODE_DUST_BUSY``, is retryable
    only from a service that defines it; from another it is unrecognised,
    and not retryable. ``ERROR_CODE_RATE_LIMIT_EXCEEDED`` is retryable from
    any service, since the gateway answers it on any procedure.

    Never true when :func:`mutation_outcome_unknown` is: read back before
    sending a mutation again. Safe reads may retry explicitly from read
    context. A client order ID enables reconciliation, not exact replay of a
    single create.
    """
    if (
        mutation_outcome_unknown(err)
        or getattr(err, "_unrecognised_code", False)
        or getattr(err, "_final_refusal", False)
    ):
        return False
    if getattr(err, "_retryable_at_own_status", False):
        return True
    if getattr(err, "_aborted_refusal", False):
        return False
    if getattr(err, "_typed_unavailable", False):
        return not _code_in(err, _FINAL_UNAVAILABLE_CODES, any_service=True)
    if isinstance(err, PolyesterApiError) and err.code in (
        AUTH_TEMPORARILY_UNAVAILABLE,
        "ERROR_CODE_ACCOUNT_REPAIRING",
        REQUEST_DEADLINE_EXCEEDED,
    ):
        return True
    return isinstance(
        err,
        (PolyesterTransportError, PolyesterRateLimitError, PolyesterServerError),
    )


def mutation_outcome_unknown(err: BaseException) -> bool:
    """Return whether the server may have applied a failed mutation.

    Authentication codes keep their own reading throughout. A code answered
    aborted (ConnectRPC ``aborted``, HTTP 409) is the service's refusal. A
    code whose own contract status is unavailable, answered unavailable, is
    the service's decision, so the outcome is known; so is a code in the
    contract's form at a 4xx other than 401 and 403, recognised or not. Two
    kinds of code leave the outcome unknown. ``*_OUTCOME_UNKNOWN``: the mutation
    was sent but not confirmed in time. And the generic codes a service can
    answer after it forwarded a write, at any status: orders
    ``ERROR_CODE_UNAVAILABLE``, ``ERROR_CODE_UPSTREAM_ERROR`` and
    ``ERROR_CODE_INTERNAL_ERROR`` (on trigger calls too); withdrawal and
    internal transfer ``ERROR_CODE_SERVICE_UNAVAILABLE`` and
    ``ERROR_CODE_INTERNAL_ERROR``; claims ``ERROR_CODE_INTERNAL_ERROR``; and
    Swap, assistant and Strategies ``SERVICE_UNAVAILABLE``. Send such a write
    again only with the same request or idempotency key. On a read nothing
    was written, so retrying the read is safe.

    Over REST the requested service decides whose code a name is (the
    triggers service answers with the orders codes). A code it defines,
    answered with a status other than its own, is an unknown outcome at a
    5xx and a refusal at a 4xx. A code it does not define, or any code from
    a procedure no service with typed codes answers, is unrecognised: an
    unknown outcome at a 5xx and a refusal at a 4xx. Authentication codes
    keep their own reading on any procedure.

    Over ConnectRPC, a typed detail answered with a status other than its
    code's own is, under ``unavailable``, an unknown outcome (a rate limit, a
    price alert's refusal and an orders final limit, such as
    ``ERROR_CODE_TRIGGER_LIMIT_EXCEEDED``, stay refusals); under ``internal``,
    ``deadline_exceeded`` or another server failure, the refusal of an
    orders, withdrawal, internal transfer, ledger, claims or price alert
    detail and an unknown outcome for any other service's; and under any
    other status a refusal. A code number this SDK can't name is an unknown
    outcome behind a server failure and a refusal otherwise.

    Also true for a transport failure, a client timeout or deadline, an
    answer with no code at a status other than 401 or 403, a REST 502 or 504
    whatever code its body names (but an orders final limit from the orders
    or triggers service, a refusal at any status), a bare 404, a malformed success response,
    and a refused redirect (:class:`PolyesterRedirectError`: the origin that
    answered with it may have applied the request). Rate limits and a
    timestamp skew are known refusals. Read the order or trigger back before
    retrying.
    """
    known = getattr(err, "_outcome_known", None)
    if known is not None:
        return not known
    if isinstance(
        err, (PolyesterResponseContractError, PolyesterRouteNotFoundError, PolyesterRedirectError)
    ):
        return True
    if _is_outcome_unknown_api_error(err) or _is_generic_outcome_unknown(err):
        return True
    if (
        getattr(err, "_typed_unavailable", False)
        or getattr(err, "_final_refusal", False)
        or getattr(err, "_aborted_refusal", False)
    ):
        return False
    return (
        isinstance(err, (PolyesterTransportError, PolyesterServerError))
        and not isinstance(err, (PolyesterRateLimitError, PolyesterTimestampSkewError))
        and not (
            isinstance(err, PolyesterServerError)
            and (err._admission_status if err._admission_status is not None else err.status_code)
            == 503
            and _is_known_admission_refusal(err.code)
        )
    )


# Explicit orders.v1 admission refusals, not arbitrary 5xx responses.
def _is_known_admission_refusal(code: str | None) -> bool:
    return bool(code) and str(code).removeprefix("ERROR_CODE_") in {
        "FEE_SCHEDULE_UNAVAILABLE",
        "POLICY_UNAVAILABLE",
        "RATE_LIMIT_POLICY_UNAVAILABLE",
        "PAIR_BACKLOGGED",
        "SETTLEMENT_BACKLOGGED",
        "ORDER_MODIFY_IN_PROGRESS",
        "ORDER_PLACEMENT_PENDING",
        "TRIGGER_CONTROLS_BUSY",
        "TRIGGER_CONTROL_IN_PROGRESS",
        "QUICKSWAP_ACCOUNT_OWNER_UNKNOWN",
        "QUICKSWAP_BROKER_ACCOUNT_UNAVAILABLE",
        "QUICKSWAP_BROKER_FEE_TERMS_UNAVAILABLE",
    }
