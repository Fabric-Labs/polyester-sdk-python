from __future__ import annotations

from polyester.codecs.decode.transfers import transfers_list_from_proto
from polyester.codecs.orders import parse_optional_subaccount_id
from polyester.codecs.realtime_decode import decode_ledger_transfer_batch_bytes
from polyester.errors import PolyesterValidationError
from polyester.gen.ledger.read.v1.ledger_read_connect import LedgerReadServiceClient
from polyester.gen.ledger.read.v1.ledger_read_pb2 import ListTransfersRequest
from polyester.models import LedgerTransfer, TransfersList
from polyester.realtime.client import AsyncRealtimeClient, AsyncSubscription
from polyester.realtime.events import SubscriptionEvent
from polyester.services._base import BaseService
from polyester.services._generated import unary_auth_decoded
from polyester.services._realtime_subscribe import subscribe_account_proto_batch
from polyester.services._scope import AccountScope, ScopedSubAccountMixin
from polyester.services._validation import validate_limit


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
        transfer_code: int | None = None,
        page_token: str = "",
    ) -> TransfersList:
        """Read a page; reuse its token with the same scope, filters and direction.

        ``reversed=True`` lists newest first; the default lists oldest first.
        ``since`` is an inclusive lower timestamp bound in microseconds.
        ``transfer_code`` lists only transfers with that reason: a
        ``ledger.v1.TransferCode`` value, the number a row carries in
        ``LedgerTransfer.transfer_type`` (for example 1000 for ``DEPOSIT``, or
        1083 for ``LENDING_SUPPLY``; ``catalog_pb2.TransferCode`` in
        ``polyester.gen.ledger.v1`` names them all). ``None`` or 0 lists every
        reason. A page token is bound to its filters,
        so continue a filtered listing with the same ``transfer_code``.
        An empty ``next_page_token`` marks the terminal page.
        """
        request = ListTransfersRequest(
            limit=validate_limit(limit, ListTransfersRequest),
            reversed=reversed,
            page_token=page_token,
        )
        if transfer_code is not None:
            if (
                isinstance(transfer_code, bool)
                or not isinstance(transfer_code, int)
                or not 0 <= transfer_code < 2**31
            ):
                raise PolyesterValidationError(
                    "transfer_code must be a ledger.v1.TransferCode value, or 0 for every reason"
                )
            request.transfer_code = transfer_code  # type: ignore[assignment]
        parsed_sub = parse_optional_subaccount_id(
            self._resolve_sub_account_id(sub_account_id, account=account)
        )
        if parsed_sub is not None:
            request.subaccount_id = parsed_sub
        if since is not None:
            if isinstance(since, bool) or not isinstance(since, int) or not 0 <= since < 2**64:
                raise PolyesterValidationError(
                    "since must be an integer between 0 and 2**64 - 1 (UTC epoch microseconds)"
                )
            request.ts_min_us = since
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
