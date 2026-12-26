from __future__ import annotations

from datetime import datetime
from decimal import Decimal
from typing import TYPE_CHECKING

from polyester._problem import HTTPProblem

if TYPE_CHECKING:
    from polyester.models.dust import DustIneligibleSource
    from polyester.models.system import DeadlineHorizon, ServerTime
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
# A policy or key change only the account owner may make: copying a policy's
# actions to another policy or key when the caller is not the owner, or the
# target key is not a standard key (``TRADE_MARGIN`` is for standard keys only).
# Connect ``permission_denied``, HTTP 403. Final, not retryable: the same
# caller is refused the same way; the owner makes the change.
AUTH_OWNER_GRANT_REQUIRED = "AUTH_OWNER_GRANT_REQUIRED"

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
# The interactive session has ended: it was signed out or ended from another
# session (REST ``AUTH_SESSION_ENDED``, HTTP 401). Terminal: sign in again.
AUTH_SESSION_ENDED = "AUTH_SESSION_ENDED"
# The codes that refuse the request's credentials, an API key's or a
# session's, which REST answers HTTP 401 or 403 with: they raise
# :class:`PolyesterAuthError` over ConnectRPC too.
CREDENTIAL_AUTH_ERROR_CODES = API_KEY_AUTH_ERROR_CODES | {
    AUTH_AUTHENTICATION_REQUIRED,
    AUTH_SESSION_ENDED,
}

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
# again signs it with a fresh timestamp, which makes it a new request. If an
# earlier attempt of the same write has an unknown outcome, reconcile that
# attempt (read the order back by its client order ID) instead of sending it
# again: a create without a client order ID sent again can place a second order.
#
# A withdrawal, an auto-withdraw rule change, an internal transfer and a dust
# conversion answer the same code (ConnectRPC ``deadline_exceeded``, REST 503)
# when their time limit passed before they were committed. It is retryable too,
# but it speaks of this attempt alone: this attempt moved no funds, and an
# earlier one with the same idempotency key may have. Send the same request
# again with the same key, which returns the earlier one if it was accepted;
# never use a new key.
REQUEST_DEADLINE_EXCEEDED = "ERROR_CODE_REQUEST_DEADLINE_EXCEEDED"

# orders.v1.ErrorCode of an order or trigger write whose deadline (its
# timestamp plus its receive window plus 1 ms) lay more than 61001 ms ahead of
# the exchange clock when the exchange came to record it (330; REST 400
# ``REQUEST_TIMESTAMP_AHEAD``, ConnectRPC ``failed_precondition``). Like
# REQUEST_DEADLINE_EXCEEDED it refuses only this attempt, which executed
# nothing, and is never an unknown outcome. The SDK never sends the write
# again on its own; :attr:`PolyesterApiError.deadline_horizon` names what
# decided. It says nothing of an earlier attempt: if one has an unknown
# outcome, reconcile it (read the order back by its client order ID) instead
# of sending the write again, which signs a fresh timestamp.
REQUEST_TIMESTAMP_AHEAD = "ERROR_CODE_REQUEST_TIMESTAMP_AHEAD"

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

# The code of a :class:`PolyesterServerError` for a rate limiter that could not
# decide: REST problem ``RATE_LIMIT_AUTHORITY_UNAVAILABLE`` (HTTP 503), or a
# ConnectRPC ``RateLimitDetail`` whose reason is ``AUTHORITY_UNAVAILABLE``. It
# proves neither that a write failed nor that it succeeded: keep the idempotency
# key, wait ``retry_after`` and reconcile before sending a new request.
RATE_LIMIT_AUTHORITY_UNAVAILABLE = "RATE_LIMIT_AUTHORITY_UNAVAILABLE"

# Gateway code for an API-key request whose signed timestamp is outside the
# allowed skew window.
TIMESTAMP_SKEW = "TIMESTAMP_SKEW"

# orders.v1.ErrorCode of a cancel (or modify) of an order that has already
# ended: filled, expired, canceled, or canceled by an earlier cancel.
ORDER_ALREADY_TERMINAL = "ERROR_CODE_ORDER_ALREADY_TERMINAL"

# orders.v1.ErrorCode of a cancel, pause, resume or modify of a trigger that
# has already ended (completed, canceled or failed), for at least 90 s after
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

# transfer.v1.ErrorCode of an internal transfer or batch whose idempotency key
# is finished (38; REST 400 ``IDEMPOTENCY_KEY_ABANDONED``, ConnectRPC
# ``failed_precondition``): a batch's key abandoned with
# ``internal_transfers.abandon_batch`` before any batch was submitted under it,
# or a single transfer's whose funds could not be reserved and whose retry
# another check then refused. Nothing moved under the key and nothing ever will.
# Final for that key, not retryable: submit the transfer or batch under a new
# idempotency key.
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


class PolyesterOutdatedSDKWarning(UserWarning):
    """This SDK is older than the latest release the environment offers.

    Issued once per process, through :mod:`warnings`, on the first answer whose
    ``Polyester-SDK-Latest`` header names a newer version. Filter it like any
    warning (``warnings.filterwarnings("ignore",
    category=PolyesterOutdatedSDKWarning)``), or turn it off with
    ``update_warning=False`` on the client or the environment variable
    ``POLYESTER_SDK_NO_UPDATE_WARNING=1``.
    """


class PolyesterError(Exception):
    """Base class for all SDK-raised errors.

    Every error that comes from an HTTP answer carries that answer's
    metadata: ``status_code``, its HTTP status, and ``retry_after``, the delay
    in seconds it asked for, ``None`` when it named none. That includes a
    server deadline, an authentication or permission refusal and an answer
    whose body cannot be read. The delay is the first of these the answer
    names, in this order: a rate-limit detail's ``retry_after_ms``, a numeric
    ``Retry-After`` (delta-seconds), ``Retry-After-Ms``,
    ``Grpc-Retry-Pushback-Ms``, then a ``Retry-After`` HTTP-date. A date asks
    for the time from when the SDK reads the answer until that date, and ``0``
    (retry now) once it has passed; it comes last since it depends on this
    machine's clock agreeing with the server's. The SDK captures it once,
    where the transport reads the answer; an error with no answer behind it,
    such as a refused connection or a check made before sending, carries
    neither. The SDK's own retries of safe reads wait at least
    ``retry_after``.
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

    # How the answer behind the error reads, in the order every SDK reads an
    # answer: "unknown", "definite" or "retry" (see polyester._precedence);
    # None for an error no answer decided.
    _verdict: str | None = None

    # Whether ``code`` is another service's than the called one's: it is kept
    # for diagnosis and proves nothing of the call.
    _foreign_code: bool = False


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

    For a mistake the contract gives an error code for, ``code`` is the code
    the call's service answers (an ``orders.v1.ErrorCode`` such as
    ``ERROR_CODE_BAD_PRICE``, or a withdraw or internal transfer
    ``ErrorCode`` such as ``ERROR_CODE_INVALID_AMOUNT``), and ``violations``
    names the refused field when the refusal names one. For a service whose
    contract has no error codes, such as the guard signer's, ``code`` is the
    ConnectRPC code its request validation answers, ``invalid_argument``, as
    the decoded answer reads, with its violations. Both are empty for a value
    of the wrong type and for a check the contract gives no code for.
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


class LadderLevelRefusal(PolyesterValidationError):
    """A ladder create refused before sending: split in whole lots as the
    contract states, one of its levels misses the market's minimum size or
    notional. ``code`` is ``ERROR_CODE_LADDER_LEVEL_REJECTED``, as the server
    answers, ``cause_code`` the level's own code (``ERROR_CODE_MIN_QTY`` or
    ``ERROR_CODE_MIN_NOTIONAL``) and ``level_index`` the zero-based level in
    ascending price order.
    """

    def __init__(self, message: str, *, cause_code: str, level_index: int) -> None:
        super().__init__(message, code="ERROR_CODE_LADDER_LEVEL_REJECTED")
        self.cause_code = cause_code
        self.level_index = level_index


def _mark_handler_check(refusal: PolyesterValidationError) -> PolyesterValidationError:
    """Mark ``refusal`` as one the server's handler makes, after its request
    validation and its authorisation of the sub-account; see
    :func:`_is_handler_check`. Returns ``refusal``."""
    refusal._handler_check = True  # type: ignore[attr-defined]
    return refusal


def _is_handler_check(refusal: BaseException) -> bool:
    """Whether ``refusal``, made before sending, is one the server's handler
    makes after request validation and the sub-account (a trailing stop's side
    rules, a cap of exactly 10000, a sell trigger's base fee, an OCO's
    ``decrement`` or a ``mark`` leg, an empty trigger patch), so a refusal of
    the sub-account comes first."""
    return bool(getattr(refusal, "_handler_check", False))


def _mark_not_positive(refusal: PolyesterValidationError) -> PolyesterValidationError:
    """Mark ``refusal`` as the refusal of an amount of 0 or less, which a
    service answers with its own code; see :func:`_is_not_positive`. Returns
    ``refusal``."""
    refusal._not_positive = True  # type: ignore[attr-defined]
    return refusal


def _is_not_positive(refusal: BaseException) -> bool:
    """Whether ``refusal`` refuses an amount for being 0 or less, rather than
    for its form or its scale."""
    return bool(getattr(refusal, "_not_positive", False))


class PolyesterTransportError(PolyesterError):
    """Raised for network, timeout, or transport/runtime failures. ``code`` is
    the code a typed detail of the answer named, if any."""

    code: str | None = None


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

    ``origin`` is also empty for a realtime token request, or the sub-account
    list a resubscribe reads, answered with a redirect that names nothing to
    follow: no ``Location``, or a 300, 304 or 305, whose ``Location`` is
    never read.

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
        if not origin:
            super().__init__(
                f"signed request was answered with a redirect (HTTP {status_code}) "
                "the SDK does not follow: set api_url to the API's origin"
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
    contract's form: a gateway or an edge can send those too. It is also
    raised for a code answered unavailable; whether that is the service's
    retryable refusal or an unknown outcome is what
    :func:`mutation_outcome_unknown` and :func:`is_retryable_error` say.
    ``code`` keeps the answer's code (a 503 problem's ``UPSTREAM_ERROR``, or
    an unrecognised code kept for diagnosis), and ``status_code`` the HTTP
    status. ``retry_after``
    is the delay in seconds a temporary failure's ``Retry-After``,
    ``Retry-After-Ms`` or ``Grpc-Retry-Pushback-Ms`` asked for, read in that
    order (a ``Retry-After`` HTTP-date only when no clock-independent header
    names one), on an HTTP 503, 502 or 504 answer or a ConnectRPC
    ``unavailable`` one; ``None`` when it named none. The SDK's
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

    The server keeps a batch's status for 90 seconds from acceptance. A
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
    :class:`~polyester.models.ServerTime`) is the server clock reading the
    timestamp was checked against and the window it applied around it,
    ``None`` when the answer names none; measure the offset of this host's
    clock from ``timestamp_window.server_time_ms`` of a REST or ConnectRPC
    refusal, or from ``client.get_time()``. Never from a realtime
    connection's login refusal: its reading can come from another server
    clock. For large bursts, bound concurrency so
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
    # Why a market data request the caller can correct was refused (a bad
    # page token, an unknown symbol, a timeframe a series lacks), from its
    # ``marketdata.v1.ErrorDetail``: for display, never to branch on, since
    # its wording can change. Branch on the message, the stable code (for
    # example ``PAGE_TOKEN_INVALID``). ``None`` for every other error, and for
    # a REST refusal, whose problem ``detail`` carries the same text.
    reason: str | None = None
    # With ``ERROR_CODE_REQUEST_TIMESTAMP_AHEAD``: the exchange clock reading
    # that decided, the write's deadline and the limit it broke, from the
    # ``orders.v1.ErrorDetail.deadline_horizon`` (REST ``deadlineHorizon``).
    # ``None`` for every other error, and when the answer names none.
    deadline_horizon: DeadlineHorizon | None = None
    # With ``ERROR_CODE_DUST_NOT_ELIGIBLE``: each refused balance and why it
    # does not convert (``DustIneligibleSource``: ``asset_id`` and its
    # ``eligibility`` label, as ``DustBalance.eligibility`` reads), from the
    # ``transfer.v1.DustNotEligibleDetail`` of a ConnectRPC refusal, in
    # ascending asset ID order. ``[]`` when the detail names no balance:
    # ``dust_payout_rounds_to_zero`` is then true. ``None`` for every other
    # error, and for a REST refusal, which carries no such detail: its
    # message names the refused asset IDs.
    dust_not_eligible: list[DustIneligibleSource] | None = None
    # With ``ERROR_CODE_DUST_NOT_ELIGIBLE``, from the same detail: ``True``
    # when every quoted balance still converts but their payout, less the
    # fee, rounds down to zero in the target asset, ``False`` when the
    # refusal names refused balances instead. Never true for a quote.
    # ``None`` whenever ``dust_not_eligible`` is.
    dust_payout_rounds_to_zero: bool | None = None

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


def _refused_with(err: BaseException, code: str) -> bool:
    """Whether the called service refused the call with ``code``: never when
    the answer leaves the outcome unknown, as another service's code does."""
    return (
        isinstance(err, PolyesterApiError)
        and err.code == code
        and not mutation_outcome_unknown(err)
    )


def _refused_with_auth_code(err: BaseException, code: str) -> bool:
    """:func:`_refused_with`, of an authentication code."""
    return auth_error_code(err) == code and not mutation_outcome_unknown(err)


def auth_error_code(err: BaseException) -> str | None:
    """Return the ``auth.v1.AuthErrorCode`` name of an error, or ``None``.

    Reads the ``AuthErrorDetail`` of a ConnectRPC error and the ``code`` of a
    REST problem body the same way, so one check covers both transports:
    ``AUTH_SIGNATURE_INVALID``, ``AUTH_TIMESTAMP_SKEW``, ``AUTH_IP_NOT_ALLOWED``,
    ``AUTH_SESSION_KIND_NOT_ALLOWED`` and so on. A REST ``UNAUTHENTICATED``
    reads ``AUTH_AUTHENTICATION_REQUIRED``. ``None`` for an error that carries
    no auth code, such as an orders error.
    """
    if getattr(err, "_foreign_code", False):
        return None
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
    return _refused_with_auth_code(err, AUTH_SESSION_KIND_NOT_ALLOWED)


def is_wallet_already_linked(err: BaseException) -> bool:
    """True when a wallet login was refused because the wallet is already
    linked to another account (``AUTH_WALLET_ALREADY_LINKED``). It is terminal:
    log in with the account address the wallet already uses."""
    return _refused_with_auth_code(err, AUTH_WALLET_ALREADY_LINKED)


def is_recv_window_invalid(err: BaseException) -> bool:
    """True when the request's ``X-API-RECV-WINDOW`` header was refused
    (``AUTH_RECV_WINDOW_INVALID``). Not retryable without fixing the window."""
    return _refused_with_auth_code(err, AUTH_RECV_WINDOW_INVALID)


def is_replay_capacity_exhausted(err: BaseException) -> bool:
    """True when the API key's or account's share of the replay record is full
    (``AUTH_REPLAY_CAPACITY_EXHAUSTED``). Retryable after a short backoff."""
    return _refused_with_auth_code(err, AUTH_REPLAY_CAPACITY_EXHAUSTED)


def is_request_deadline_exceeded(err: BaseException) -> bool:
    """True when a write's time limit passed before it was admitted or
    committed (``ERROR_CODE_REQUEST_DEADLINE_EXCEEDED``). This attempt changed
    nothing; retryable. If an earlier attempt of an order or trigger write has
    an unknown outcome, reconcile it instead of sending the write again. Send a
    withdrawal or an internal transfer again with the same idempotency key,
    never a new one."""
    return _refused_with(err, REQUEST_DEADLINE_EXCEEDED)


def is_request_timestamp_ahead(err: BaseException) -> bool:
    """True when a write's deadline lay too far ahead of the exchange clock
    (``ERROR_CODE_REQUEST_TIMESTAMP_AHEAD``). This attempt executed nothing;
    ``err.deadline_horizon`` names what decided. If an earlier attempt has an
    unknown outcome, reconcile it instead of sending the write again."""
    return _refused_with(err, REQUEST_TIMESTAMP_AHEAD)


def is_route_suspended(err: BaseException) -> bool:
    """Whether ``err`` refuses a withdrawal because its route's withdrawals are
    temporarily suspended (:data:`ROUTE_SUSPENDED`). Nothing was reserved:
    submit a new request once the route's ``withdrawal_status`` is
    ``"normal"`` again."""
    return _refused_with(err, ROUTE_SUSPENDED)


def is_idempotency_key_abandoned(err: BaseException) -> bool:
    """Whether ``err`` refuses an internal transfer or batch because its
    idempotency key is finished (:data:`IDEMPOTENCY_KEY_ABANDONED`). Nothing
    moved under the key and nothing ever will; final: submit the transfer or
    batch under a new key."""
    return _refused_with(err, IDEMPOTENCY_KEY_ABANDONED)


def is_batch_request_hash_mismatch(err: BaseException) -> bool:
    """Whether ``err`` refuses ``internal_transfers.abandon_batch_matching``
    because the batch stored under the key came from another request
    (:data:`BATCH_REQUEST_HASH_MISMATCH`). The key and the funds are
    unchanged; final, not retryable."""
    return _refused_with(err, BATCH_REQUEST_HASH_MISMATCH)


def is_destination_swap_deposit_address(err: BaseException) -> bool:
    """Whether ``err`` refuses a withdrawal, or an auto-withdraw destination,
    because its destination is a deposit address issued for a Quick Swap
    (:data:`DESTINATION_SWAP_DEPOSIT_ADDRESS`), over ConnectRPC or REST.
    Nothing was reserved; final: choose another destination."""
    return _refused_with(err, DESTINATION_SWAP_DEPOSIT_ADDRESS)


def is_request_too_large(err: BaseException) -> bool:
    """True when a request over the endpoint's size limit was refused
    (``REQUEST_TOO_LARGE``: REST HTTP 413, or a ConnectRPC
    ``resource_exhausted`` carrying a ``RequestErrorDetail``, whose limit is
    ``err.limit_bytes``). Nothing changed and it is never retried: reduce the
    request."""
    return _refused_with(err, REQUEST_TOO_LARGE)


def is_order_already_terminal(err: BaseException) -> bool:
    """True when a cancel (or modify) named an order that has already ended.

    A cancel is refused ``ERROR_CODE_ORDER_ALREADY_TERMINAL`` once its order
    has ended, by this cancel or otherwise (filled, expired, canceled),
    including a repeat of the cancel that ended it. Treat it as "already
    done" and read the order for how it ended.

    It matches that code only. Once the exchange can no longer confirm an
    ended order (by client order ID after at least 90 seconds; by order ID
    after some exchange maintenance), a cancel or modify of it raises
    ``ERROR_CODE_ORDER_UNKNOWN`` instead, as for an ID never placed: for an
    order the caller placed, read it and treat it as done if it ended.
    """
    return _refused_with(err, ORDER_ALREADY_TERMINAL)


def is_trigger_already_ended(err: BaseException) -> bool:
    """True when a trigger cancel, pause, resume or modify named a trigger that
    has already ended (``ERROR_CODE_TRIGGER_STATUS_INVALID``, HTTP 400).

    The server answers it for at least 90 seconds after the trigger ends,
    including a repeat of a cancel that succeeded. Treat it as "already done"
    and read the trigger for how it ended. Later the server may answer
    ``ERROR_CODE_TRIGGER_NOT_FOUND`` instead; this helper is false for that
    code, which also names an ID that is none of the account's triggers, so
    treat it as ended only for a trigger you know you created.
    """
    return _refused_with(err, TRIGGER_STATUS_INVALID)


def is_mfa_enrollment_required(err: BaseException) -> bool:
    """True when the caller must enroll an MFA factor before continuing."""
    return _refused_with_auth_code(err, AUTH_MFA_NOT_ENROLLED)


def is_step_up_required(err: BaseException) -> bool:
    """True when the caller must retry with a fresh X-Auth-Step-Up proof."""
    return _refused_with_auth_code(err, AUTH_STEP_UP_REQUIRED)


def is_mfa_elevation_required(err: BaseException) -> bool:
    """True when the caller needs a recent MFA-elevated interactive session."""
    return _refused_with_auth_code(err, AUTH_MFA_ELEVATION_REQUIRED)


def is_mfa_last_factor_required(err: BaseException) -> bool:
    """True when the final active MFA factor cannot be removed."""
    return _refused_with_auth_code(err, AUTH_MFA_LAST_FACTOR_REQUIRED)


class PolyesterNotImplementedError(PolyesterApiError):
    """Raised for Connect ``unimplemented`` or a contract code at HTTP 501: the
    server does not offer this RPC or feature. Not retryable. ``code`` keeps a
    service's code, such as ``ERROR_CODE_ATTACHED_RISK_NOT_SUPPORTED``."""

    def __init__(
        self,
        message: str,
        *,
        code: str | None = "unimplemented",
        raw: object | None = None,
        violations: list[OrderFieldViolation] | None = None,
    ) -> None:
        super().__init__(message, code=code, raw=raw, violations=violations)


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
    if mutation_outcome_unknown(err):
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

    A managed order book's or market overview's recovery buffer that fills
    while the stream waits to read its snapshot again after a refused read
    has that refusal as its ``__cause__``, whose ``status_code`` and
    ``retry_after`` stay readable there. The overflow itself is never
    retryable (:func:`is_retryable_error` is false for it, whatever its
    cause): the subscription is closed, so create it again.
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


def is_retryable_error(err: BaseException) -> bool:
    """True only when the server refused the request, changed nothing, and
    the same request may succeed later. Never true when
    :func:`mutation_outcome_unknown` is: read back before sending a mutation
    again.

    An answer is read in one fixed order, the same in every Polyester SDK
    (see :mod:`polyester._precedence`). Retryable are:

    - a rate or capacity refusal: a rate-limit detail or hint (but not a rate
      limiter that could not decide, ``RATE_LIMIT_AUTHORITY_UNAVAILABLE``),
      ``ERROR_CODE_RATE_LIMIT_EXCEEDED`` and the orders capacity codes such as
      ``ERROR_CODE_TWAP_CAPACITY_REACHED`` from any service, and replay
      capacity;
    - a code whose own contract status is unavailable, answered ConnectRPC
      ``unavailable`` or HTTP 503 by the orders, triggers, withdraw, internal
      transfer, ledger, market data, heatmap or order book service, such as
      ``ERROR_CODE_FEE_SCHEDULE_UNAVAILABLE`` or ledger
      ``ERROR_CODE_UPSTREAM_ERROR``, but not
      ``ERROR_CODE_ACCOUNT_ROUTING_INVALID``, nor a withdraw or internal
      transfer code that leaves the outcome unknown
      (:func:`mutation_outcome_unknown`);
    - ``PRICE_BAND_STALE`` and ``PRICE_BAND_UNKNOWN``, answered so by the price
      band read;
    - claims ``ERROR_CODE_CONFLICT`` answered ConnectRPC ``aborted`` or HTTP
      409, and claims ``ERROR_CODE_CLAIM_TEMPORARILY_UNAVAILABLE``;
    - ``ERROR_CODE_ACCOUNT_REPAIRING``, ``ERROR_CODE_REQUEST_DEADLINE_EXCEEDED``
      and ``ERROR_CODE_REQUEST_TIMESTAMP_AHEAD`` from the orders or triggers
      service and ``ERROR_CODE_DUST_BUSY`` from the
      internal transfer service, under any ConnectRPC code but ``unavailable``
      and at a REST 4xx other than 401 and 403 (or, with field violations, at
      a REST 500);
    - ``ERROR_CODE_REQUEST_DEADLINE_EXCEEDED`` from the withdraw or internal
      transfer service, to send again with the same idempotency key;
    - ``AUTH_TEMPORARILY_UNAVAILABLE``, a timestamp skew, and a price alert's
      ``PRICE_UNAVAILABLE`` detail.

    Safe reads may retry explicitly from read context. A client order ID
    enables reconciliation, not exact replay of a single create.
    """
    if mutation_outcome_unknown(err):
        return False
    verdict = getattr(err, "_verdict", None)
    if verdict is not None:
        return bool(verdict == "retry")
    return _legacy_retryable(err)


def mutation_outcome_unknown(err: BaseException) -> bool:
    """Return whether the server may have applied a failed mutation. It is
    a property of the error alone: on a read, nothing was written.

    True for:

    - a code ending in ``_OUTCOME_UNKNOWN``, wherever it sits in the answer;
    - a generic code with which a service can answer a write it may already
      have applied, from that service, under every ConnectRPC code and HTTP
      status: orders ``ERROR_CODE_UPSTREAM_ERROR`` and ``ERROR_CODE_UNAVAILABLE``
      (on trigger calls too); ``ERROR_CODE_INTERNAL_ERROR`` from orders,
      triggers, withdraw, internal transfers and claims; ``SERVICE_UNAVAILABLE``
      from withdraw, internal transfers, Swap, the assistant, Strategies and
      price alerts; Swap ``REQUEST_DEADLINE_EXCEEDED``; lending
      ``OUTCOME_UNKNOWN``; and the withdraw codes ``ERROR_CODE_CONFLICT``,
      ``ERROR_CODE_FUNDS_LOCK_CONFLICT``, ``ERROR_CODE_WITHDRAWAL_UNRESOLVED``,
      ``ERROR_CODE_ACCOUNT_SHARD_UNAVAILABLE``,
      ``ERROR_CODE_CAPITAL_VIEW_UNAVAILABLE``, ``ERROR_CODE_FEE_UNAVAILABLE``,
      ``ERROR_CODE_SUPPLY_UNAVAILABLE``, ``ERROR_CODE_STEP_UP_UNAVAILABLE`` and
      ``ERROR_CODE_DESTINATION_VALIDATION_UNAVAILABLE``, and the internal
      transfer codes ``ERROR_CODE_FUNDS_LOCK_CONFLICT``,
      ``ERROR_CODE_ACCOUNT_SHARD_UNAVAILABLE``,
      ``ERROR_CODE_CAPITAL_VIEW_UNAVAILABLE`` and
      ``ERROR_CODE_STEP_UP_UNAVAILABLE``: an earlier attempt with the same
      idempotency key may have moved the funds.
      It is read before anything else the answer carries, so a rate-limit
      hint, field violations or an HTTP 401, 403 or 501 does not change it.
      Send the same request or idempotency key again, or read the mutation
      back;
    - a code the answering service does not define (a code number this SDK
      can't name, a REST code the requested service does not define, or any
      code of a procedure no service with typed codes answers), behind a
      server failure: ConnectRPC ``unavailable``, ``internal``, ``unknown``,
      ``data_loss``, ``canceled`` or ``deadline_exceeded``, or an HTTP 5xx;
    - a code of any service but alerts and authentication answered ConnectRPC
      ``unavailable`` or HTTP 503, other than those :func:`is_retryable_error`
      names, ``ERROR_CODE_ACCOUNT_ROUTING_INVALID``, claims
      ``ERROR_CODE_CLAIM_PAYOUT_UNAVAILABLE`` and the final order codes; over
      REST, a code at 502 other than those, and a recognised code at 500 or a
      later 5xx but 501 without field violations;
    - a rate limiter that could not decide: REST
      ``RATE_LIMIT_AUTHORITY_UNAVAILABLE`` (HTTP 503), or a ConnectRPC
      rate-limit detail whose reason is ``AUTHORITY_UNAVAILABLE``;
    - a typed ConnectRPC detail of another service than the called one, at any
      status and whatever other details the answer carries;
    - ``ERROR_CODE_PAIR_BACKLOGGED``, ``ERROR_CODE_CELL_BACKLOGGED`` or
      ``ERROR_CODE_SHARD_BACKLOGGED`` answering a whole ``orders.batch_create``
      or ``orders.batch_cancel``: other items may be in effect. To any other
      call they are a retryable refusal;
    - an HTTP 504, but a final order code from the orders or triggers service
      and a withdraw or internal transfer detail's
      ``ERROR_CODE_REQUEST_DEADLINE_EXCEEDED``;
    - an answer with no code at a status other than 401 or 403, a transport
      failure, a client timeout or deadline, a bare 404, a malformed answer (a
      ConnectRPC error with a null detail, or a success response that breaks
      the contract), and a refused redirect (:class:`PolyesterRedirectError`:
      the origin that answered with it may have applied the request).

    False for the five final order codes (``ERROR_CODE_ORDER_SEQUENCE_EXHAUSTED``,
    ``ERROR_CODE_TRIGGER_FIRE_LIMIT_REACHED``,
    ``ERROR_CODE_QUICKSWAP_CAPACITY_REACHED``,
    ``ERROR_CODE_ACCOUNT_RESERVATION_LIMIT_REACHED`` and
    ``ERROR_CODE_TRIGGER_LIMIT_EXCEEDED``) from the orders or triggers service,
    under every ConnectRPC code and HTTP status (named in a ConnectRPC message
    alone, which names no service, not under ``unavailable``, ``internal``,
    ``unknown``, ``data_loss``, ``canceled`` or ``deadline_exceeded``); for a
    code the answering service does not define answered ConnectRPC
    ``aborted`` or with an HTTP 4xx other than 401 and 403; and for every
    other refusal, rate limits and a timestamp skew included. Read the order
    or trigger back before retrying.
    """
    known = getattr(err, "_outcome_known", None)
    if known is not None:
        return not known
    verdict = getattr(err, "_verdict", None)
    if verdict is not None:
        return bool(verdict == "unknown")
    return _legacy_outcome_unknown(err)


def _legacy_retryable(err: BaseException) -> bool:
    """An error no answer decided, read by its type and code alone."""
    if _legacy_outcome_unknown(err):
        return False
    if isinstance(err, PolyesterApiError) and err.code in (
        AUTH_TEMPORARILY_UNAVAILABLE,
        "ERROR_CODE_ACCOUNT_REPAIRING",
        REQUEST_DEADLINE_EXCEEDED,
        REQUEST_TIMESTAMP_AHEAD,
    ):
        return True
    return isinstance(
        err,
        (PolyesterTransportError, PolyesterRateLimitError, PolyesterServerError),
    )


def _legacy_outcome_unknown(err: BaseException) -> bool:
    """An error no answer decided, read by its type and code alone."""
    return (
        isinstance(
            err,
            (PolyesterResponseContractError, PolyesterRouteNotFoundError, PolyesterRedirectError),
        )
        or _is_outcome_unknown_api_error(err)
        or (
            isinstance(err, (PolyesterTransportError, PolyesterServerError))
            and not isinstance(err, (PolyesterRateLimitError, PolyesterTimestampSkewError))
            and not (
                isinstance(err, PolyesterServerError)
                and (
                    err._admission_status if err._admission_status is not None else err.status_code
                )
                == 503
                and (
                    _is_known_admission_refusal(err.code)
                    or (
                        err.code == "ERROR_CODE_UNAVAILABLE"
                        and getattr(getattr(err.raw, "DESCRIPTOR", None), "full_name", None)
                        == "orders.v1.ErrorDetail"
                    )
                    # A price alert refused PRICE_UNAVAILABLE changed nothing.
                    or (
                        err.code == "PRICE_UNAVAILABLE"
                        and getattr(getattr(err.raw, "DESCRIPTOR", None), "full_name", None)
                        == "alerts.v1.ErrorDetail"
                    )
                )
            )
        )
    )


# Explicit orders.v1 admission refusals, not arbitrary 5xx responses.
def _is_known_admission_refusal(code: str | None) -> bool:
    return bool(code) and str(code).removeprefix("ERROR_CODE_") in {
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
