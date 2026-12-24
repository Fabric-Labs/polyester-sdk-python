from __future__ import annotations

from polyester.codecs.contract_limits import contract_string_length
from polyester.codecs.decode.transfers import transfers_list_from_proto
from polyester.codecs.orderbook import exact_int
from polyester.codecs.orders import parse_optional_subaccount_id
from polyester.codecs.public_id import PUBLIC_ID_PREFIXES
from polyester.codecs.pure_bridge import call, pure
from polyester.codecs.realtime_decode import decode_ledger_transfer_batch_bytes
from polyester.codecs.schema_text import schema_violation
from polyester.errors import PolyesterValidationError
from polyester.gen.ledger.read.v1.ledger_read_connect import LedgerReadServiceClient
from polyester.gen.ledger.read.v1.ledger_read_pb2 import ListTransfersRequest
from polyester.models import LedgerTransfer, TransfersList
from polyester.realtime.client import AsyncRealtimeClient, AsyncSubscription
from polyester.realtime.events import SubscriptionEvent
from polyester.services._base import BaseService
from polyester.services._generated import unary_auth_decoded
from polyester.services._realtime_subscribe import subscribe_account_proto_batch
from polyester.services._scope import AccountScope, ScopedSubAccountMixin, account_dict_selector
from polyester.services._validation import (
    HISTORY_MAX_RANGE_S,
    TIME_RANGE_TOO_LONG,
    validate_limit,
)

# ListTransfersRequest's own rule: an upper bound before the lower one.
_RANGE_RULE = "list_transfers.timestamp_range_valid"
_RANGE_MESSAGE = "until must not be before since (UTC epoch microseconds); 0 lists nothing"
_TRANSFER_CODE_MESSAGE = (
    "transfer_code must be a ledger.v1.TransferCode value, or 0 for every reason"
)
_LEDGER_MESSAGE = "ledger must be an integer from 0 to 2**32 - 1: an asset ID, or 0 for every asset"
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
    violation = schema_violation(ListTransfersRequest, "page_token", "string.max_len")
    # The exception is request validation's own top-level message, as the
    # server answers it.
    return PolyesterValidationError(
        f"validation error: page_token: {violation.message}", violations=[violation]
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
        # A dict whose two keys disagree is the SDK's own refusal, too.
        selector, conflict = account_dict_selector(account)
        if conflict:
            return False
    else:
        selector = None if account in (None, "main", "active") else account
    if isinstance(selector, bool) or not isinstance(selector, (str, int)):
        return False
    try:
        return (
            call(
                pure._parse_id,
                selector,
                "sub_account_id",
                PUBLIC_ID_PREFIXES["account"],
                pure._INVALID_ARGUMENT,
            )
            == 0
        )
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
        ledger: int | None = None,
        page_token: str = "",
    ) -> TransfersList:
        """Read a page; reuse its token with the same scope, filters and direction.

        ``reversed=True`` lists newest first; the default lists oldest first.
        ``since`` and ``until`` are inclusive lower and upper bounds on a
        transfer's time, in UTC epoch microseconds. Without ``since`` (or with
        0) the pages lead through the whole transfer history up to ``until``,
        so follow ``next_page_token`` until it is empty. A set ``since`` limits
        the range to at most 31 days: without ``until`` the range ends at the
        server's clock, which refuses a ``since`` alone more than 31 days back
        with ``ERROR_CODE_TIME_RANGE_TOO_LONG``, and bounds more than 31 days
        apart raise :class:`PolyesterValidationError` with that code before
        sending. Send the same bounds with every page token. ``until=0`` lists
        nothing (an empty page, which the server answers with no page token
        and refuses to continue from one), and an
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
        reason. ``ledger`` lists only transfers in that asset: its ledger ID,
        the number a row carries in ``LedgerTransfer.asset_id``, an integer
        from 0 to 2**32 - 1 (another value raises
        :class:`PolyesterValidationError` before sending). ``None`` or 0
        lists every asset. A page token is bound to its filters and bounds,
        so continue a listing with the same ``since``, ``until``,
        ``transfer_code`` and ``ledger``.
        An empty ``next_page_token`` marks the terminal page. A
        ``page_token`` over 512 characters raises
        :class:`PolyesterValidationError` before sending, with its
        ``string.max_len`` violation and no code, as request validation
        answers it.
        """
        # The server's order. First what the request cannot carry: a bound
        # outside uint64, a transfer_code outside int32, a ledger outside
        # uint32, a limit that is no integer, a sub-account that is no ID.
        since_us = _epoch_us(since, "since")
        until_us = _epoch_us(until, "until")
        if transfer_code is not None and (
            isinstance(transfer_code, bool)
            or not isinstance(transfer_code, int)
            or not -(2**31) <= transfer_code < 2**31
        ):
            raise PolyesterValidationError(_TRANSFER_CODE_MESSAGE)
        if ledger is not None and (
            isinstance(ledger, bool) or not isinstance(ledger, int) or not 0 <= ledger < 2**32
        ):
            raise PolyesterValidationError(_LEDGER_MESSAGE)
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
            violation = schema_violation(ListTransfersRequest, "", _RANGE_RULE)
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
        if ledger is not None:
            request.ledger = ledger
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
        # Last, as the handler checks it: one call reads at most 31 days. A
        # bound alone is the server's to resolve against its own clock, and a
        # bound above its maximum is sent for the server to refuse first.
        if (
            since_us
            and until_us
            and _bound_refusal(since_us, until_us) is None
            and until_us - since_us > HISTORY_MAX_RANGE_S * 10**6
        ):
            raise PolyesterValidationError(
                "since is more than 31 days before until; ask for at most 31 days per call",
                code=TIME_RANGE_TOO_LONG,
            )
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
        """Stream the account's ledger transfer legs.

        ``(transfer_id, account_code, is_debit)`` identifies a leg, and a later
        leg with the same identity replaces the earlier one: do not drop it as a
        duplicate, it can carry details the first one lacked. A deposit or
        withdrawal leg whose details take longer than a few minutes arrives
        without its flow ID, external chain or address, and usually again once
        they are known.
        """
        return await subscribe_account_proto_batch(
            self._realtime,
            channel_template="private:ledger:transfers:{account_id}:proto",
            account_id=account_id,
            default_account_id=self._default_account_id,
            decode_batch=decode_ledger_transfer_batch_bytes,
        )
