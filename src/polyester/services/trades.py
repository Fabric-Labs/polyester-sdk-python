from __future__ import annotations

import functools

from polyester.catalogs import CatalogManager
from polyester.codecs.decode.orders import user_trades_list_from_proto
from polyester.codecs.orders import (
    cancel_side_to_proto,
    catalog_order_scales,
    parse_optional_subaccount_id,
)
from polyester.codecs.public_id import id_value
from polyester.codecs.realtime_decode import decode_user_trade_batch_bytes
from polyester.codecs.scalars import UINT32_MAX, UINT64_MAX, ascii_int
from polyester.errors import PolyesterValidationError
from polyester.gen.orders.v1.orders_read_connect import OrdersReadServiceClient
from polyester.gen.orders.v1.orders_read_pb2 import GetUserTradesRequest
from polyester.models import UserTrade, UserTradesList
from polyester.realtime.client import AsyncRealtimeClient, AsyncSubscription
from polyester.realtime.events import SubscriptionEvent
from polyester.services._base import BaseService, CatalogWait
from polyester.services._generated import unary_auth_decoded
from polyester.services._realtime_subscribe import subscribe_account_proto_batch
from polyester.services._scope import AccountScope, ScopedSubAccountMixin
from polyester.services._symbols import display_symbol_for_id, resolve_symbol_id
from polyester.services._validation import validate_limit, validate_time_range


class AsyncTradesService(ScopedSubAccountMixin, BaseService):
    def __init__(
        self,
        transport,
        catalogs: CatalogManager,
        default_sub_account_id: str | None,
        *,
        default_account_id: str | int | None = None,
        realtime: AsyncRealtimeClient | None = None,
        wait_for_catalogs: CatalogWait | None = None,
    ) -> None:
        super().__init__(transport)
        self._catalogs = catalogs
        self._default_sub_account_id = default_sub_account_id
        self._default_account_id = default_account_id
        self._realtime = realtime
        self._wait_for_catalogs = wait_for_catalogs

    def _order_scales(self, symbol_id: int) -> tuple[int | None, int | None]:
        """The pair's (base, quote) quantity scales the loaded catalogs know."""
        return catalog_order_scales(self._catalogs, symbol_id)

    def _symbol(self, symbol_id: int) -> str:
        """The pair's name the loaded catalogs know, which a trade's quantity
        and price are bound to; ``""`` where unknown."""
        return display_symbol_for_id(self._catalogs, symbol_id)

    async def list(
        self,
        *,
        account: AccountScope | None = None,
        sub_account_id: str | int | None = None,
        symbol: str | None = None,
        symbol_id: int | None = None,
        after_match_id: int | None = None,
        order_id: str | int | None = None,
        lineage_id: str | int | None = None,
        through_generation: int | None = None,
        include_transfers: bool = False,
        limit: int = 100,
        page_token: str | None = None,
        start_ts_ns: int | None = None,
        end_ts_ns: int | None = None,
        side: str | None = None,
    ) -> UserTradesList:
        """List user fills, optionally scoped to one physical order or lineage.

        ``order_id`` and ``lineage_id`` are mutually exclusive. Use
        ``order_id`` for one physical order or ``lineage_id`` for executions
        across accepted replacements. ``through_generation`` is an inclusive
        ceiling and requires ``lineage_id``. Set ``include_transfers`` to
        receive settlement legs; identify a match by ``(symbol_id, match_id)``
        and deduplicate repeated legs across pages by their leg key ``(tx_id,
        account_code, is_debit)``. A leg's ``tx_id`` is the ledger
        ``transfer_id``: join it to ``transfers.list`` on
        ``LedgerTransfer.transfer_id``.

        ``start_ts_ns`` and ``end_ts_ns`` bound the inclusive time range in
        Unix nanoseconds; each is sent only when not ``None``. Without a start
        (or with 0) the list has no lower bound: it covers the whole trade
        history up to the end, and the page tokens lead through all of it.
        Without an end the range ends at the server's clock. A set start limits
        the range to at most 31 days: bounds more than 31 days apart raise
        :class:`PolyesterValidationError` before sending with
        ``ERROR_CODE_TIME_RANGE_TOO_LONG`` naming ``start_ts_ns``, as the
        server refuses a start alone more than 31 days back. Send the same
        bounds with every page token. An explicit ``end_ts_ns=0`` returns an
        empty page, and a start after any other end raises
        :class:`PolyesterValidationError` before sending.

        ``side`` (``"buy"`` or ``"sell"``, in any case) keeps the fills on one
        side; another value raises :class:`PolyesterValidationError` before
        sending.
        """
        start, end = validate_time_range("trades.list", start_ts_ns, end_ts_ns)
        if order_id is not None and lineage_id is not None:
            raise PolyesterValidationError(
                "trades.list order_id and lineage_id are mutually exclusive"
            )
        if through_generation is not None and lineage_id is None:
            raise PolyesterValidationError("trades.list through_generation requires lineage_id")
        if through_generation is not None:
            if isinstance(through_generation, bool) or not isinstance(through_generation, int):
                raise PolyesterValidationError(
                    "trades.list through_generation must be a positive integer"
                )
            if not 0 < through_generation <= UINT32_MAX:
                raise PolyesterValidationError(
                    "trades.list through_generation must be a positive integer up to 2**32 - 1"
                )
        validated_limit = validate_limit(limit, GetUserTradesRequest)
        request = GetUserTradesRequest(limit=validated_limit)
        if start is not None:
            request.start_ts_ns = start
        if end is not None:
            request.end_ts_ns = end
        if order_id is not None:
            request.order_id = id_value(request, "order_id", order_id)
        if lineage_id is not None:
            request.lineage_id = id_value(request, "lineage_id", lineage_id)
        if through_generation is not None:
            request.through_generation = through_generation
        if include_transfers:
            request.include_transfers = True
        if side is not None:
            request.side = cancel_side_to_proto(side)
        if symbol:
            await self._ensure_catalogs()
        if after_match_id is not None:
            try:
                match_id = (
                    ascii_int(after_match_id)
                    if isinstance(after_match_id, str)
                    else int(after_match_id)
                )
            except (TypeError, ValueError) as exc:
                raise PolyesterValidationError(
                    "trades.list after_match_id must be a positive uint64 match id"
                ) from exc
            if not 0 < match_id <= UINT64_MAX:
                raise PolyesterValidationError(
                    "trades.list after_match_id must be a positive uint64 match id"
                )
            request.symbol_id = resolve_symbol_id(
                self._catalogs,
                symbol=symbol,
                symbol_id=symbol_id,
                label="trades.list",
            )
            request.after_match_id = match_id
        elif symbol is not None or symbol_id is not None:
            request.symbol_id = resolve_symbol_id(
                self._catalogs,
                symbol=symbol,
                symbol_id=symbol_id,
                label="trades.list",
            )
        parsed_sub = parse_optional_subaccount_id(
            self._resolve_sub_account_id(sub_account_id, account=account)
        )
        if parsed_sub is not None:
            request.subaccount_id = parsed_sub
        if page_token:
            request.page_token = page_token
        # Decoded with the pair's catalog scale: a load in progress is awaited,
        # and a failed one leaves the quantities unscaled.
        await self._ensure_catalogs(required=False)
        return await unary_auth_decoded(
            self._transport,
            OrdersReadServiceClient,
            lambda client, req: client.get_user_trades(req),
            request,
            functools.partial(
                user_trades_list_from_proto, scales=self._order_scales, symbols=self._symbol
            ),
        )

    async def subscribe(
        self,
        *,
        account_id: str | int | None = None,
    ) -> AsyncSubscription[SubscriptionEvent[UserTrade]]:
        return await subscribe_account_proto_batch(
            self._realtime,
            channel_template="private:spot:trades:{account_id}:proto",
            account_id=account_id,
            default_account_id=self._default_account_id,
            decode_batch=functools.partial(
                decode_user_trade_batch_bytes, scales=self._order_scales, symbols=self._symbol
            ),
        )
