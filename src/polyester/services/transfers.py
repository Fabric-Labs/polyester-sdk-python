from __future__ import annotations

from polyester.codecs.contract_limits import contract_string_length
from polyester.codecs.decode.transfers import transfers_list_from_proto
from polyester.codecs.orderbook import exact_int
from polyester.codecs.orders import parse_optional_subaccount_id
from polyester.codecs.pure_bridge import call, pure
from polyester.codecs.realtime_decode import decode_ledger_transfer_batch_bytes
from polyester.errors import PolyesterValidationError
from polyester.gen.ledger.read.v1.ledger_read_connect import LedgerReadServiceClient
from polyester.gen.ledger.read.v1.ledger_read_pb2 import ListTransfersRequest
from polyester.models import LedgerTransfer, TransfersList
from polyester.models.trading import OrderFieldViolation
from polyester.realtime.client import AsyncRealtimeClient, AsyncSubscription
from polyester.realtime.events import SubscriptionEvent
from polyester.services._base import BaseService
from polyester.services._generated import unary_auth_decoded
from polyester.services._realtime_subscribe import subscribe_account_proto_batch
from polyester.services._scope import AccountScope, ScopedSubAccountMixin
from polyester.services._validation import validate_limit

# ListTransfersRequest's own rule: an upper bound before the lower one, with
# the contract's message.
_RANGE_RULE = "list_transfers.timestamp_range_valid"
_RANGE_MESSAGE = "until must not be before since (UTC epoch microseconds); 0 lists nothing"
_RANGE_CONTRACT = "ts_max_us must be >= ts_min_us when both are set"
_TRANSFER_CODE_MESSAGE = (
    "transfer_code must be a ledger.v1.TransferCode value, or 0 for every reason"
)
# The page token's string.max_len, a field rule of request validation.
_PAGE_TOKEN_MAX_LEN = contract_string_length(ListTransfersRequest, "page_token")[1]
# The handler's own bound check, after request validation and before it
# authorises the sub-account: the largest nanosecond time in int64, in whole
# microseconds, and that time as the server writes it.
_MAX_EPOCH_US = (2**63 - 1) // 1_000
_MAX_EPOCH_TIME = "2262-04-11T23:47:16.854775Z"


def _epoch_us(value: int | None, name: str) -> int | None:
    """``value``, a bound in UTC epoch microseconds that ``uint64`` carries,
    or ``None``; refused before sending when it is not an integer from 0 to
    2**64 - 1."""
    if value is None:
        return None
    if isinstance(value, bool) or not isinstance(value, int) or not 0 <= value < 2**64:
        raise PolyesterValidationError(
            f"{name} must be an integer between 0 and 2**64 - 1 (UTC epoch microseconds)"
        )
    return value


def _page_token_refusal(page_token: object) -> PolyesterValidationError | None:
    """The page token's ``string.max_len`` refusal, with the server's message
    and violation and no code, or ``None``. Its length counts characters, as
    request validation counts them, not bytes."""
    if not isinstance(page_token, str) or len(page_token) <= _PAGE_TOKEN_MAX_LEN:
        return None
    message = f"value length must be at most {_PAGE_TOKEN_MAX_LEN} characters"
    violation = OrderFieldViolation(
        field_path="page_token", rule_id="string.max_len", message=message
    )
    return PolyesterValidationError(
        f"validation error: page_token: {message}", violations=[violation]
    )


def _bound_refusal(since_us: int | None, until_us: int | None) -> PolyesterValidationError | None:
    """The handler's refusal of a bound above the largest time it reads,
    ``ts_min_us`` checked first, with the server's message and no code, or
    ``None``."""
    for field, value in (("ts_min_us", since_us), ("ts_max_us", until_us)):
        if value is not None and value > _MAX_EPOCH_US:
            return PolyesterValidationError(
                f"{field}={value} is outside the supported range 0 to {_MAX_EPOCH_US} "
                f"Unix microseconds (through {_MAX_EPOCH_TIME})"
            )
    return None


def _names_sub_account_zero(sub_account_id: object, account: object) -> bool:
    """Whether the sub-account the call names, by ``sub_account_id`` or
    ``account``, is an ID that decodes to 0 (``0``, ``"1"``): one the request
    carries and the server's handler refuses, after request validation. A
    selector that is no ID, or both given, is the SDK's own refusal."""
    if sub_account_id is not None:
        selector = None if account is not None else sub_account_id
    elif isinstance(account, dict):
        selector = account.get("subaccountId")
        if selector is None:
            selector = account.get("sub_account_id")
    else:
        selector = None if account in (None, "main", "active") else account
    if isinstance(selector, bool) or not isinstance(selector, (str, int)):
        return False
    try:
        return call(pure._parse_id, selector, "sub_account_id", pure._INVALID_ARGUMENT) == 0
    except PolyesterValidationError as exc:
        return exc.code == pure._INVALID_ARGUMENT


class AsyncTransfersService(ScopedSubAccountMixin, BaseService):
    def __init__(
        self,
        transport,
        default_sub_account_id: str | None,
        *,
        default_account_id: str | int | None = None,
        realtime: AsyncRealtimeClient | None = None,
    ) -> None:
        super().__init__(transport)
        self._default_sub_account_id = default_sub_account_id
        self._default_account_id = default_account_id
        self._realtime = realtime

    async def list(
        self,
        *,
        account: AccountScope | None = None,
        sub_account_id: str | int | None = None,
        limit: int = 50,
        reversed: bool = False,
        since: int | None = None,
        until: int | None = None,
        transfer_code: int | None = None,
        page_token: str = "",
    ) -> TransfersList:
        """Read a page; reuse its token with the same scope, filters and direction.

        ``reversed=True`` lists newest first; the default lists oldest first.
        ``since`` and ``until`` are inclusive lower and upper bounds on a
        transfer's time, in UTC epoch microseconds; ``None`` leaves that side
        open. ``until=0`` lists nothing (an empty page, which the server
        answers with no page token and refuses to continue from one), and an
        ``until`` before ``since`` raises :class:`PolyesterValidationError` before
        sending, with the request's rule
        ``list_transfers.timestamp_range_valid`` as its violation and no code,
        as the ledger read service answers it. The server refuses a bound
        above 9223372036854775 (``2**63 - 1`` nanoseconds, in microseconds),
        which the SDK sends as given; with a sub-account of 0, which the SDK
        refuses, it refuses the bound first, with the server's message, as the
        server's handler checks the bounds before the sub-account.
        ``transfer_code`` lists only transfers with that reason: a
        ``ledger.v1.TransferCode`` value, the number a row carries in
        ``LedgerTransfer.transfer_type`` (for example 1000 for ``DEPOSIT``, or
        1083 for ``LENDING_SUPPLY``; ``catalog_pb2.TransferCode`` in
        ``polyester.gen.ledger.v1`` names them all). ``None`` or 0 lists every
        reason. A page token is bound to its filters and bounds, so continue
        a listing with the same ``since``, ``until`` and ``transfer_code``.
        An empty ``next_page_token`` marks the terminal page. A
        ``page_token`` over 512 characters raises
        :class:`PolyesterValidationError` before sending, with its
        ``string.max_len`` violation and no code, as request validation
        answers it.
        """
        # The server's order. First what the request cannot carry: a bound
        # outside uint64, a transfer_code outside int32, a limit that is no
        # integer, a sub-account that is no ID.
        since_us = _epoch_us(since, "since")
        until_us = _epoch_us(until, "until")
        if transfer_code is not None and (
            isinstance(transfer_code, bool)
            or not isinstance(transfer_code, int)
            or not -(2**31) <= transfer_code < 2**31
        ):
            raise PolyesterValidationError(_TRANSFER_CODE_MESSAGE)
        if exact_int(limit) is None:
            validate_limit(limit, ListTransfersRequest)
        held_sub: PolyesterValidationError | None = None
        try:
            parsed_sub = parse_optional_subaccount_id(
                self._resolve_sub_account_id(sub_account_id, account=account)
            )
        except PolyesterValidationError as exc:
            if not _names_sub_account_zero(sub_account_id, account):
                raise
            # One of 0: the handler refuses it, after request validation.
            parsed_sub, held_sub = None, exc
        # Then request validation: the request's own rule (0 is an empty
        # range, which it lets through), then its fields in declaration order.
        if until_us and since_us is not None and until_us < since_us:
            violation = OrderFieldViolation(
                field_path="", rule_id=_RANGE_RULE, message=_RANGE_CONTRACT
            )
            raise PolyesterValidationError(_RANGE_MESSAGE, violations=[violation])
        request = ListTransfersRequest(
            limit=validate_limit(limit, ListTransfersRequest),
            reversed=reversed,
            page_token=page_token,
        )
        if transfer_code is not None:
            # A negative code names no TransferCode: the field's defined_only.
            if transfer_code < 0:
                raise PolyesterValidationError(_TRANSFER_CODE_MESSAGE)
            request.transfer_code = transfer_code  # type: ignore[assignment]
        if (refusal := _page_token_refusal(page_token)) is not None:
            raise refusal
        if held_sub is not None:
            # The handler checks the bounds before it authorises the
            # sub-account. Without a sub-account of 0 to refuse, a bound above
            # its maximum is sent as given, and the server refuses it.
            raise _bound_refusal(since_us, until_us) or held_sub
        if parsed_sub is not None:
            request.subaccount_id = parsed_sub
        if since_us is not None:
            request.ts_min_us = since_us
        if until_us is not None:
            # Sent as given: an explicit 0 is a bound, so it keeps its presence.
            request.ts_max_us = until_us
        return await unary_auth_decoded(
            self._transport,
            LedgerReadServiceClient,
            lambda client, req: client.list_transfers(req),
            request,
            transfers_list_from_proto,
        )

    async def subscribe(
        self,
        *,
        account_id: str | int | None = None,
    ) -> AsyncSubscription[SubscriptionEvent[LedgerTransfer]]:
        return await subscribe_account_proto_batch(
            self._realtime,
            channel_template="private:ledger:transfers:acc_{account_id}:proto",
            account_id=account_id,
            default_account_id=self._default_account_id,
            decode_batch=decode_ledger_transfer_batch_bytes,
        )
