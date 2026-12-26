from __future__ import annotations

import asyncio
import functools
import time
from collections.abc import AsyncIterator, Callable, Iterable, Mapping, Sequence
from datetime import datetime
from typing import Any, Unpack, cast, overload

import msgspec

from polyester._wire import retry_delay
from polyester.catalogs import CatalogManager
from polyester.codecs.correlation_id import exact_request_id, request_id_refusal
from polyester.codecs.decode.order_lists import (
    cancel_order_list_from_proto,
    create_order_list_from_proto,
    get_order_list_from_proto,
    order_lists_page_from_proto,
)
from polyester.codecs.decode.orders import (
    OrderMarket,
    batch_cancel_from_proto,
    batch_create_from_proto,
    batch_replace_from_proto,
    batch_replace_status_from_proto,
    cancel_all_after_from_proto,
    cancel_all_from_proto,
    get_order_from_proto,
    modify_order_from_proto,
    modify_result_read_from_proto,
    order_mutation_from_proto,
    orders_list_from_proto,
    preview_order_from_proto,
)
from polyester.codecs.oco import validate_client_list_id
from polyester.codecs.order_lists import (
    check_create_order_list_head,
    create_order_list_to_proto,
    order_list_phase_to_proto,
    order_list_quantities,
    refuse_order_list_selector,
)
from polyester.codecs.orders import (
    batch_cancel_orders_to_proto,
    batch_create_orders_to_proto,
    batch_item_refusals,
    batch_replace_orders_to_proto,
    cancel_all_after_to_proto,
    cancel_all_orders_to_proto,
    cancel_side_to_proto,
    catalog_order_scales,
    check_dry_run,
    check_modify_behavior,
    create_order_to_proto,
    empty_batch_refusal,
    modify_order_to_proto,
    modify_result_request_id,
    normalize_batch_create_item,
    normalize_create_order_request,
    order_history_status_to_proto,
    parse_optional_subaccount_id,
    preview_order_to_proto,
    refuse_batch_items,
    refuse_batch_replace_head,
    refuse_modify_head,
    refuse_modify_prices,
    resolve_quantity_scale,
    resolve_quote_quantity_scale,
    set_order_key,
)
from polyester.codecs.proto_helpers import optional_datetime_to_timestamp
from polyester.codecs.public_id import id_text, id_value
from polyester.codecs.pure_bridge import call, exact_index, message, pure
from polyester.codecs.refusal_codes import held_before, validation_order, validation_refusal
from polyester.codecs.scalars import market_id, market_ids
from polyester.errors import (
    PolyesterApiError,
    PolyesterBatchReplaceTimeoutError,
    PolyesterRateLimitError,
    PolyesterResponseContractError,
    PolyesterServerError,
    PolyesterStopAllTradingIncompleteError,
    PolyesterTransportError,
    PolyesterValidationError,
    is_not_found,
)
from polyester.gen.orders.v1 import orders_pb2
from polyester.gen.orders.v1.orders_connect import OrdersServiceClient
from polyester.gen.orders.v1.orders_pb2 import CancelOrderRequest
from polyester.gen.orders.v1.orders_read_connect import OrdersReadServiceClient
from polyester.gen.orders.v1.orders_read_pb2 import (
    GetBatchReplaceStatusRequest,
    GetBatchReplaceStatusResponse,
    GetModifyOrderResultRequest,
    GetOpenOrdersRequest,
    GetOrderHistoryRequest,
    GetOrderListRequest,
    GetOrderRequest,
    GetOrderResponse,
    ListOrderListsRequest,
)
from polyester.models import (
    AttachedRisk,
    BatchCancelOrdersResult,
    BatchCreateOrdersResult,
    BatchReplaceItem,
    BatchReplaceOrdersResult,
    BatchReplaceStatusResult,
    CancelAllAfterResult,
    CancelAllOrdersResult,
    CancelOrderListResult,
    CreateOrderItem,
    CreateOrderListResult,
    CreateOrderParams,
    CreateOrderRequest,
    GetOrderResult,
    ModifyOrderResult,
    ModifyResultRead,
    OrderId,
    OrderKey,
    OrderList,
    OrderListLimit,
    OrderListOco,
    OrderListsPage,
    OrderMutationResult,
    OrdersList,
    OrderTransfer,
    PreviewOrderResult,
    StopAllTradingResult,
)
from polyester.models.private_orders import PrivateOrdersEvent
from polyester.realtime.client import AsyncRealtimeClient, AsyncSubscription
from polyester.services._base import BaseService, CatalogWait
from polyester.services._echo import echoed
from polyester.services._generated import unary_auth_decoded
from polyester.services._realtime_subscribe import require_realtime
from polyester.services._retry import UnavailableRetry, unary_auth_decoded_retry_unavailable
from polyester.services._scope import AccountScope, ScopedSubAccountMixin, resolve_account_id
from polyester.services._symbols import (
    check_optional_symbol,
    display_symbol_for_id,
    resolve_cancel_all_symbol_ids,
    resolve_optional_symbol_id,
    resolve_order_identity,
    resolve_symbol_id,
)
from polyester.services._validation import validate_limit, validate_time_range
from polyester.types import Quantity

# GetBatchReplaceStatus keeps a batch's status this long from acceptance.
BATCH_REPLACE_STATUS_WINDOW_SECONDS = 90.0
_BATCH_REPLACE_POLL_INITIAL = 0.05
_BATCH_REPLACE_POLL_MAX = 0.5
# The clocks wait_batch_replace polls by; tests replace them with a controlled
# clock. _read_deadline bounds a status read in flight.
_monotonic = time.monotonic
_wall_clock = time.time
_sleep = asyncio.sleep
_read_deadline = asyncio.timeout


def _cancel_all_symbol(symbol: object) -> str | None:
    """``orders.cancel_all``'s ``symbol`` as a pair name, or refused."""
    if symbol is None:
        return None
    if not isinstance(symbol, str):
        raise PolyesterValidationError(
            f"orders.cancel_all symbol must be a pair name, not {type(symbol).__name__}"
        )
    if not symbol.strip():
        raise PolyesterValidationError(
            "orders.cancel_all symbol must not be blank; leave it out to match every pair"
        )
    return symbol


def _cancel_all_symbols(symbols: object) -> list[str] | None:
    """``orders.cancel_all``'s ``symbols`` as a list of pair names, or refused."""
    if symbols is None:
        return None
    if isinstance(symbols, str | bytes | bytearray | memoryview | Mapping) or not isinstance(
        symbols, Iterable
    ):
        raise PolyesterValidationError(
            f"orders.cancel_all symbols must be a list of pair names, not {type(symbols).__name__}"
        )
    names = list(symbols)
    for index, item in enumerate(names):
        if not isinstance(item, str) or not item.strip():
            raise PolyesterValidationError(
                f"orders.cancel_all symbols[{index}] must not be blank; "
                "leave symbols out to match every pair"
            )
    return names


def _cancel_all_symbol_ids(values: object) -> list[int] | None:
    """``orders.cancel_all``'s ``symbol_ids`` as pair IDs, or refused.

    A str, raw bytes (``memoryview`` included) or mapping is refused, never
    iterated, so ``b"\\x01"`` is not pair 1 and an empty buffer never widens
    the cancel to every pair.
    """
    if values is None:
        return None
    if isinstance(values, memoryview):
        raise PolyesterValidationError(
            "orders.cancel_all symbol_ids must be a list of integer market IDs, not memoryview"
        )
    return market_ids(values, "orders.cancel_all symbol_ids")


def _echoed_order(
    request: GetOrderRequest, decode: Callable[[GetOrderResponse], GetOrderResult]
) -> Callable[[GetOrderResponse], GetOrderResult]:
    """``decode`` of a ``GetOrder`` reply, refused when the order it holds is
    not the one ``request`` names, by order ID or by client order ID."""
    if request.WhichOneof("key") == "order_id":
        return echoed(
            "GetOrder",
            "order_id",
            id_text(request, "order_id"),
            lambda msg: id_text(msg.order, "order_id") if msg.HasField("order") else None,
            decode,
        )
    return echoed(
        "GetOrder",
        "client_order_id",
        request.client_order_id,
        lambda msg: msg.order.client_order_id if msg.HasField("order") else None,
        decode,
    )


def _echoed_batch_replace_status(
    request: GetBatchReplaceStatusRequest,
) -> Callable[[GetBatchReplaceStatusResponse], BatchReplaceStatusResult]:
    """``batch_replace_status_from_proto``, refused when the reply names
    another batch than ``request``."""
    return echoed(
        "GetBatchReplaceStatus",
        "batch_request_id",
        id_text(request, "batch_request_id"),
        lambda msg: id_text(msg, "batch_request_id"),
        batch_replace_status_from_proto,
    )


# The most markets one order read filters by.
MAX_READ_MARKETS = 100

# Order list reads answer UNAVAILABLE while history catches up.
ORDER_LIST_READ_RETRY = UnavailableRetry()


class AsyncOrdersService(ScopedSubAccountMixin, BaseService):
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
        """The pair's (base, quote) quantity scales the loaded catalogs know.

        Order reads and the order stream decode with them, so their helpers
        (``cum_quote()``, ``quote_used()``, ``quote_unspent()``) need no scale
        argument. Reads wait for a spot config load in progress, never for the
        funding config; if that load failed, a scale is ``None`` and the
        helpers take it explicitly.
        """
        return catalog_order_scales(self._catalogs, symbol_id)

    def _symbol(self, symbol_id: int) -> str:
        """The pair's name the loaded catalogs know; ``""`` before they load
        or for a pair they do not list. Order reads and the order stream bind
        their quantities and prices to it."""
        return display_symbol_for_id(self._catalogs, symbol_id)

    async def list_open(
        self,
        *,
        account: AccountScope | None = None,
        sub_account_id: str | int | None = None,
        page_token: str | None = None,
        limit: int | None = None,
        include_attached_risk: bool = False,
        include_attached_risk_state: bool = False,
        trigger_id: str | int | None = None,
        lineage_id: str | int | None = None,
        side: str | None = None,
        symbols: Iterable[str] | None = None,
        symbol_ids: Iterable[int] | None = None,
    ) -> OrdersList:
        """List open orders.

        ``side`` (``"buy"`` or ``"sell"``, in any case) keeps one side, and
        ``symbols`` or ``symbol_ids`` (not both) keep the orders of up to 100
        markets, repeats dropped; leave them out for every side and market. A
        page token is bound to its filters: send the same ones with it. Another
        side, a blank name, a name the catalogs don't list, a market of 0 or a
        101st market raises :class:`PolyesterValidationError` before sending.

        When ``trigger_id`` is set, only child orders created by that trigger
        are returned (for example TWAP/ladder slice children).

        ``lineage_id`` lists the open generation of one logical order, by its
        ``Order.lineage`` ID (the order ID of its first generation). One
        generation is open at a time: while a replace is processed it is the
        order being replaced, and its replacement once it was accepted. A
        later generation's order ID matches nothing. An ID that is not an
        order ID, or zero, raises :class:`PolyesterValidationError` before
        sending.
        """
        validated_limit = validate_limit(limit, GetOpenOrdersRequest, allow_none=True)
        request = GetOpenOrdersRequest(
            include_attached_risk=include_attached_risk,
            include_attached_risk_state=include_attached_risk_state,
        )
        parsed_sub = parse_optional_subaccount_id(
            self._resolve_sub_account_id(sub_account_id, account=account)
        )
        if parsed_sub is not None:
            request.subaccount_id = parsed_sub
        if page_token:
            request.page_token = page_token
        if validated_limit is not None:
            request.limit = validated_limit
        if trigger_id is not None:
            request.trigger_id = id_value(request, "trigger_id", trigger_id)
        if lineage_id is not None:
            request.lineage_id = id_value(request, "lineage_id", lineage_id)
        if side is not None:
            request.side = cancel_side_to_proto(side)
        request.symbol_id.extend(
            await self._read_markets(symbols, symbol_ids, "orders.list_open", GetOpenOrdersRequest)
        )
        # Decoded with the pair's catalog scales: a load in progress is
        # awaited, and a failed one leaves the quantities unscaled.
        await self._ensure_catalogs(required=False)
        return await unary_auth_decoded(
            self._transport,
            OrdersReadServiceClient,
            lambda client, req: client.get_open_orders(req),
            request,
            functools.partial(
                orders_list_from_proto, scales=self._order_scales, symbols=self._symbol
            ),
        )

    async def _read_markets(
        self, symbols: object, symbol_ids: object, label: str, request: Any
    ) -> list[int]:
        """An order read's markets, by name or by ID (not both), read once:
        repeats are dropped, and reading stops at a blank name, a name the
        catalogs don't list, a market of 0 or the 101st distinct market."""
        for name, values in (("symbols", symbols), ("symbol_ids", symbol_ids)):
            if values is not None and (
                isinstance(values, str | bytes | bytearray | memoryview | Mapping)
                or not isinstance(values, Iterable)
            ):
                raise PolyesterValidationError(
                    f"{label} {name} must be a list, not {type(values).__name__}"
                )
        if symbols is not None and symbol_ids is not None:
            raise PolyesterValidationError(f"{label} accepts symbols or symbol_ids, not both")
        unique: dict[int, None] = {}

        def add(value: int) -> None:
            if value == 0:
                raise validation_refusal(
                    f"{label} symbol_ids must be positive",
                    f"symbol_id[{len(unique)}]",
                    "uint32.gt",
                    request=request,
                )
            if value in unique:
                return
            if len(unique) == MAX_READ_MARKETS:
                raise validation_refusal(
                    f"{label} accepts at most {MAX_READ_MARKETS} markets",
                    "symbol_id",
                    "repeated.max_items",
                    request=request,
                )
            unique[value] = None

        # Lists are only iterated, never tested for truth: an array-like with
        # no plain truth value reads as its items.
        if symbols is not None:
            loaded = False
            for index, value in enumerate(cast(Iterable[object], symbols)):
                if not isinstance(value, str) or not value.strip():
                    raise PolyesterValidationError(
                        f"{label} symbols[{index}] must not be blank; "
                        "leave symbols out to match every market"
                    )
                # The catalogs are awaited for the first name only: an empty
                # list resolves nothing and sends no filter.
                if not loaded:
                    await self._ensure_catalogs()
                    loaded = True
                add(
                    resolve_symbol_id(
                        self._catalogs,
                        symbol=value.strip(),
                        symbol_id=None,
                        label=f"{label} symbols",
                    )
                )
        elif symbol_ids is not None:
            for value in cast(Iterable[object], symbol_ids):
                add(market_id(value, f"{label} symbol_ids"))
        return list(unique)

    async def list_history(
        self,
        *,
        account: AccountScope | None = None,
        sub_account_id: str | int | None = None,
        symbol: str | None = None,
        symbol_id: int | None = None,
        page_token: str | None = None,
        limit: int = 100,
        include_attached_risk: bool = False,
        include_attached_risk_state: bool = False,
        trigger_id: str | int | None = None,
        start_ts_ns: int | None = None,
        end_ts_ns: int | None = None,
        lineage_id: str | int | None = None,
        side: str | None = None,
        status: str | None = None,
        symbols: Iterable[str] | None = None,
        symbol_ids: Iterable[int] | None = None,
    ) -> OrdersList:
        """List order history, the order that ended last first, however long it
        was open: by ``terminal_ts_ns``, the time the window filters too, not by
        ``created_ts_ns``. To stop paging at a date, compare
        ``terminal_ts_ns``. A page can hold fewer orders than ``limit``, or
        none, and not be the last: only an empty ``next_page_token`` ends the
        list. An order that ends while you page is not on the later pages; read
        the first page again to see it. An order that ended without a fill is
        kept for at least 90 days after it ended, and may be gone after.

        ``side``, ``symbols`` and ``symbol_ids`` filter as for
        :meth:`list_open`, and ``status`` (``"filled"``, ``"canceled"`` or
        ``"rejected"``, in any case) keeps the orders that ended so; another
        status raises :class:`PolyesterValidationError` before sending. The
        single ``symbol`` or ``symbol_id`` cannot be combined with a list.

        When ``trigger_id`` is set, only child orders created by that trigger
        are returned (for example TWAP/ladder slice children).

        ``start_ts_ns`` and ``end_ts_ns`` bound the inclusive time range in
        Unix nanoseconds; each is sent only when not ``None``. Without a start
        (or with 0) the list has no lower bound: it covers the whole order
        history up to the end, and the page tokens lead through all of it.
        Without an end the range ends at the server's clock. A set start limits
        the range to at most 31 days: bounds more than 31 days apart raise
        :class:`PolyesterValidationError` before sending with
        ``ERROR_CODE_TIME_RANGE_TOO_LONG`` naming ``start_ts_ns``, as the
        server refuses a start alone more than 31 days back. Send the same
        bounds with every page token. An explicit ``end_ts_ns=0`` returns an
        empty page, and a start after any other end raises
        :class:`PolyesterValidationError` before sending.

        ``lineage_id`` lists the ended generations of one logical order,
        newest (highest lineage generation) first, by its ``Order.lineage``
        ID; :meth:`list_open` lists its open one. A later generation's order
        ID matches nothing, and a ``page_token`` is bound to the filter: send
        the same ``lineage_id`` with it. An ID that is not an order ID, or
        zero, raises :class:`PolyesterValidationError` before sending.
        """
        start, end = validate_time_range("orders.list_history", start_ts_ns, end_ts_ns)
        validated_limit = validate_limit(limit, GetOrderHistoryRequest)
        request = GetOrderHistoryRequest(
            limit=validated_limit,
            include_attached_risk=include_attached_risk,
            include_attached_risk_state=include_attached_risk_state,
        )
        if start is not None:
            request.start_ts_ns = start
        if end is not None:
            request.end_ts_ns = end
        # Checked before the catalogs are awaited, so a failed load never
        # masks the refusal.
        if lineage_id is not None:
            request.lineage_id = id_value(request, "lineage_id", lineage_id)
        if side is not None:
            request.side = cancel_side_to_proto(side)
        if status is not None:
            request.status = order_history_status_to_proto(status)
        if (symbol is not None or symbol_id is not None) and (
            symbols is not None or symbol_ids is not None
        ):
            raise PolyesterValidationError(
                "orders.list_history accepts symbol or symbol_id, or symbols or symbol_ids, "
                "not both"
            )
        parsed_sub = parse_optional_subaccount_id(
            self._resolve_sub_account_id(sub_account_id, account=account)
        )
        if parsed_sub is not None:
            request.subaccount_id = parsed_sub
        request.symbol_id.extend(
            await self._read_markets(
                symbols, symbol_ids, "orders.list_history", GetOrderHistoryRequest
            )
        )
        # A blank symbol would list every market: refused before any wait.
        if check_optional_symbol(symbol, label="orders.list_history symbol") is not None:
            await self._ensure_catalogs()
        resolved = resolve_optional_symbol_id(
            self._catalogs, symbol=symbol, symbol_id=symbol_id, label="orders.list_history"
        )
        if resolved is not None:
            request.symbol_id.append(resolved)
        if page_token:
            request.page_token = page_token
        if trigger_id is not None:
            request.trigger_id = id_value(request, "trigger_id", trigger_id)
        await self._ensure_catalogs(required=False)
        return await unary_auth_decoded(
            self._transport,
            OrdersReadServiceClient,
            lambda client, req: client.get_order_history(req),
            request,
            functools.partial(
                orders_list_from_proto, scales=self._order_scales, symbols=self._symbol
            ),
        )

    async def get(
        self,
        *,
        key: OrderKey,
        account: AccountScope | None = None,
        sub_account_id: str | int | None = None,
        include_attached_risk: bool = False,
        include_attached_risk_state: bool = False,
        include_execution_history: bool | None = None,
        limit: int | None = None,
        page_token: str | None = None,
    ) -> GetOrderResult:
        """Fetch one order and an optional page of lineage execution history.

        Execution history is enabled by default on the server. Pass
        ``include_execution_history=False`` for state-only polling and omit
        ``limit`` / ``page_token``. Continue pagination with the same physical
        ``order_id`` and ``next_page_token``. An empty page is not a
        settlement watermark; ``cum_qty`` / ``avg_px`` are lineage-cumulative.

        An order that ended without a fill is found for at least 90 days after
        it ended, and may be not found after.
        """
        if include_execution_history is False and (
            limit is not None or (page_token is not None and page_token != "")
        ):
            raise PolyesterValidationError(
                "orders.get limit and page_token require include_execution_history"
            )
        request = GetOrderRequest(
            include_attached_risk=include_attached_risk,
            include_attached_risk_state=include_attached_risk_state,
        )
        if include_execution_history is not None:
            request.include_execution_history = include_execution_history
        validated_limit = validate_limit(limit, GetOrderRequest, allow_none=True)
        if validated_limit is not None:
            request.limit = validated_limit
        if page_token:
            request.page_token = page_token
        set_order_key(request, key, op="get")
        parsed_sub = parse_optional_subaccount_id(
            self._resolve_sub_account_id(sub_account_id, account=account)
        )
        if parsed_sub is not None:
            request.subaccount_id = parsed_sub
        await self._ensure_catalogs(required=False)
        return await unary_auth_decoded(
            self._transport,
            OrdersReadServiceClient,
            lambda client, req: client.get_order(req),
            request,
            _echoed_order(
                request,
                functools.partial(
                    get_order_from_proto, scales=self._order_scales, symbols=self._symbol
                ),
            ),
        )

    @overload
    async def create(
        self, request: CreateOrderRequest, *, account: AccountScope | None = None
    ) -> OrderMutationResult: ...

    @overload
    async def create(
        self, *, account: AccountScope | None = None, **kwargs: Unpack[CreateOrderParams]
    ) -> OrderMutationResult: ...

    async def create(
        self,
        request: CreateOrderRequest | None = None,
        *,
        account: AccountScope | None = None,
        **kwargs: Any,
    ) -> OrderMutationResult:
        """Create an order.

        Pass a :class:`CreateOrderRequest`, or its fields as keyword arguments
        (:class:`CreateOrderParams`), not both. An unknown keyword raises
        ``PolyesterValidationError`` before sending.

        ``client_order_id`` is optional. Set a stable non-empty value so you
        can reconcile after an ambiguous failure. Look up that id before
        creating again; a second create with the same id is a conflict if the
        first attempt admitted.

        A market order on a symbol the exchange does not list is refused with
        ``ERROR_CODE_UNKNOWN_SYMBOL`` before any quote code such as
        ``ERROR_CODE_MARKET_PRICE_UNAVAILABLE``; a disabled or halted pair
        answers ``ERROR_CODE_PAIR_DISABLED`` or ``ERROR_CODE_MARKET_HALTED``
        first, too. An order whose attached take-profit or stop-loss market
        exit has no positive protection price at its trigger price (its
        slippage cap leaves none) is refused at creation with
        ``ERROR_CODE_MAX_SLIPPAGE_INVALID``, for a sell as for a buy.
        """
        normalized = normalize_create_order_request(request, **kwargs)
        normalized = msgspec.structs.replace(
            normalized,
            sub_account_id=self._resolve_sub_account_id(normalized.sub_account_id, account=account),
        )
        await self._ensure_catalogs()
        canonical_symbol, symbol_id = resolve_order_identity(
            self._catalogs,
            symbol=normalized.symbol,
            symbol_id=normalized.symbol_id,
            label="orders.create",
        )
        quantity_scale = resolve_quantity_scale(
            self._catalogs,
            normalized.symbol,
            normalized.qty,
            normalized.display_qty,
            symbol_id=symbol_id,
        )
        quote_quantity_scale = resolve_quote_quantity_scale(
            self._catalogs,
            normalized.symbol,
            normalized.max_quote_debit,
            normalized.quote_proceeds,
            symbol_id=symbol_id,
        )
        normalized = msgspec.structs.replace(
            normalized, symbol_id=symbol_id, symbol=canonical_symbol
        )
        market = OrderMarket(canonical_symbol, symbol_id, quantity_scale)
        proto_request = create_order_to_proto(
            normalized,
            quantity_scale=quantity_scale,
            quote_quantity_scale=quote_quantity_scale,
        )
        return await unary_auth_decoded(
            self._transport,
            OrdersServiceClient,
            lambda client, req: client.create_order(req),
            proto_request,
            lambda response: order_mutation_from_proto(response, market=market),
        )

    @overload
    async def preview(
        self, request: CreateOrderRequest, *, account: AccountScope | None = None
    ) -> PreviewOrderResult: ...

    @overload
    async def preview(
        self, *, account: AccountScope | None = None, **kwargs: Unpack[CreateOrderParams]
    ) -> PreviewOrderResult: ...

    async def preview(
        self,
        request: CreateOrderRequest | None = None,
        *,
        account: AccountScope | None = None,
        **kwargs: Any,
    ) -> PreviewOrderResult:
        """Check current order admissibility without creating an order.

        Returns resolved base size and protected price bound when available.
        Does not return fee or quote-debit estimates. Accepts the same public
        create shape as :meth:`create`, a request or its keyword arguments;
        the wire request wraps an ``OrderIntent``.

        A limit price past the market's price band previews
        ``admissible=False`` with ``rejection.code`` ``"ERROR_CODE_PRICE_BAND_VIOLATION"``
        and ``rejection.price_band_limit``,
        the band edge it is past; :meth:`create` checks the band again. Previews
        are rate limited (``orders.preview``, ``TRADING_READ``): one over the
        limit raises :class:`~polyester.errors.PolyesterRateLimitError` and is
        not evaluated, so debounce previews and back off instead of retrying
        at once.

        A post-only limit order is checked against a recent best opposite
        price, as :meth:`create` checks it: one that would cross previews
        ``admissible=False`` with ``rejection.code`` ``"POST_ONLY_CROSS"``. A
        pegged order is checked at the price its peg sets, never at its cap.
        The check is skipped when no recent price is available or a pegged
        order's price cannot be set from it, and the book can move, so
        :meth:`create` may still refuse the order with ``POST_ONLY_CROSS``.
        """
        normalized = normalize_create_order_request(request, **kwargs)
        normalized = msgspec.structs.replace(
            normalized,
            sub_account_id=self._resolve_sub_account_id(normalized.sub_account_id, account=account),
        )
        await self._ensure_catalogs()
        canonical_symbol, symbol_id = resolve_order_identity(
            self._catalogs,
            symbol=normalized.symbol,
            symbol_id=normalized.symbol_id,
            label="orders.preview",
            require_catalog=False,
        )
        # The response uses the canonical pair's scale, even for a scaled input.
        quantity_scale = self._catalogs.base_quantity_scale_for_symbol_id(symbol_id)
        if quantity_scale is None:
            if isinstance(normalized.qty, Quantity) and normalized.qty.scale is not None:
                quantity_scale = normalized.qty.scale
            else:
                raise PolyesterValidationError(
                    "preview quantity scale is unavailable; hydrate catalogs or pass "
                    "a Quantity with an explicit scale"
                )
        scale_symbol = self._catalogs.symbol_for_symbol_id(symbol_id)
        quote_quantity_scale = resolve_quote_quantity_scale(
            self._catalogs, scale_symbol, normalized.max_quote_debit, normalized.quote_proceeds
        )
        normalized = msgspec.structs.replace(
            normalized, symbol_id=symbol_id, symbol=canonical_symbol
        )
        proto_request = preview_order_to_proto(
            normalized,
            quantity_scale=quantity_scale,
            quote_quantity_scale=quote_quantity_scale,
        )
        return await unary_auth_decoded(
            self._transport,
            OrdersServiceClient,
            lambda client, req: client.preview_order(req),
            proto_request,
            lambda response: preview_order_from_proto(
                response, market=OrderMarket(canonical_symbol, symbol_id, quantity_scale)
            ),
        )

    async def cancel(
        self,
        *,
        key: OrderKey,
        account: AccountScope | None = None,
        symbol: str | None = None,
        symbol_id: int | None = None,
        sub_account_id: str | int | None = None,
        dry_run: bool = False,
    ) -> OrderMutationResult:
        """Cancel one order.

        A cancel of an order that has already ended, by an earlier cancel
        (this one repeated) or otherwise, raises :class:`PolyesterApiError`
        ``ERROR_CODE_ORDER_ALREADY_TERMINAL``; :func:`is_order_already_terminal`
        tells it apart from other refusals. Treat it as "already done" and read
        the order for how it ended. That answer is not guaranteed for every
        ended order: a client order ID names its order for at least 90 seconds
        after the order ends, and an order ID while the exchange can still
        confirm it placed that order. After that the cancel raises
        ``ERROR_CODE_ORDER_UNKNOWN`` (``not_found``), as for an ID never
        placed, so that code does not prove the order never existed: for an
        order you placed, read it with :meth:`get` and treat it as done if it
        ended. Retrying by order ID does not tell the two apart. Every cancel,
        a repeat included, counts against the cancel rate limit.

        ``dry_run=True`` sends the cancel as a preview only: the result's
        ``dry_run_result`` (a :class:`~polyester.models.DryRunResult`) says
        what it would do now, and nothing is changed, reserved or claimed.
        A refusal the cancel itself would get is reported in
        ``dry_run_result.rejection`` with the same code; the exchange decides
        again when it is sent for real. A dry run counts against the
        account's trading read budget. ``dry_run`` that is not a ``bool``
        raises :class:`PolyesterValidationError`. A dry run is sent as JSON
        whatever the client's ``wire_format`` is, so a server that does not
        know this ``dry_run`` refuses it (:class:`PolyesterApiError`,
        ``invalid_argument``) and applies nothing.
        """
        if symbol is not None and symbol_id is not None:
            raise PolyesterValidationError("cancel accepts only one of symbol or symbol_id")
        # Request validation's key comes before the handler's market, and
        # before the catalogs are awaited.
        call(pure._order_key, key, "cancel", ("", "cancel_order.key_required"))
        if symbol is not None:
            await self._ensure_catalogs()
            symbol_id = resolve_symbol_id(
                self._catalogs,
                symbol=symbol,
                symbol_id=None,
                label="cancel",
            )
        # The key and market are checked before the account scope, as before.
        built = call(pure._cancel_order, key, exact_index(symbol_id))
        scope = self._resolve_sub_account_id(sub_account_id, account=account)
        request = message(call(pure._account, built, scope), CancelOrderRequest())
        request.dry_run = check_dry_run(dry_run)
        return await unary_auth_decoded(
            self._transport,
            OrdersServiceClient,
            lambda client, req: client.cancel_order(req),
            request,
            functools.partial(order_mutation_from_proto, market=None),
        )

    async def modify(
        self,
        *,
        key: OrderKey,
        symbol: str,
        account: AccountScope | None = None,
        sub_account_id: str | int | None = None,
        request_id: str | None = None,
        new_price: object | None = None,
        new_qty: object | None = None,
        new_attached_risk: dict | AttachedRisk | None = None,
        behavior: str | None = None,
        new_client_order_id: str | None = None,
        clear_attached_risk: bool = False,
        dry_run: bool = False,
    ) -> ModifyOrderResult:
        """Modify an open order: set at least one of ``new_price``, ``new_qty``,
        ``new_attached_risk`` or ``clear_attached_risk``.

        ``new_attached_risk`` replaces the order's attached take-profit,
        stop-loss or trailing stop; ``None`` leaves them unchanged, and an
        empty one (``{}`` or ``AttachedRisk()``) raises
        :class:`PolyesterValidationError` before sending.
        ``clear_attached_risk=True`` removes every attached leg, alone or with
        a new price or quantity; with ``new_attached_risk`` it raises before
        sending.

        ``request_id`` is the modify's idempotency key and the key
        :meth:`get_modify_result` reads it by. It is sent exactly as given:
        one that is not 1 to 64 of ``[A-Za-z0-9._:/-]``, an empty, blank or
        padded one included, raises :class:`PolyesterValidationError` before
        sending, never trimmed or replaced. Left out (``None``), the SDK
        generates one but does not return it, so the modify cannot be retried
        or read back by it; supply your own whenever a retry or a read may
        follow.

        ``dry_run=True`` sends the modification as a preview only: the
        result's ``dry_run_result`` (a :class:`~polyester.models.DryRunResult`)
        says what it would do now, and nothing is changed, reserved or claimed,
        the ``request_id`` included. A refusal the modification itself would
        get is reported in ``dry_run_result.rejection`` with the same code; the
        exchange decides again when it is sent for real. A dry run counts against the
        account's trading read budget. ``dry_run`` that is not a ``bool``
        raises :class:`PolyesterValidationError`. A dry run is sent as JSON
        whatever the client's ``wire_format`` is, so a server that does not
        know this ``dry_run`` refuses it (:class:`PolyesterApiError`,
        ``invalid_argument``) and applies nothing.
        """
        # Checked before the catalogs are awaited: a failed or pending catalog
        # load never hides them. They come in request validation's order: no
        # patch field, the key, the request_id, new_price and new_qty's sign,
        # then behavior.
        refuse_modify_head(key, new_price, new_qty, new_attached_risk, clear_attached_risk)
        exact_request_id(request_id, "mod", request=orders_pb2.ModifyOrderRequest)
        refuse_modify_prices(new_price, new_qty, symbol)
        check_modify_behavior(behavior)
        # The handler authorises the sub-account first, then looks the market
        # up: a market the catalogs do not list gives way to a refused
        # sub-account, and request validation's refusals of a known market
        # still come before it. A catalog load that fails is raised as it is.
        scope, held_scope = self._held_sub_account_id(sub_account_id, account=account)
        with held_before(held_scope):
            await self._ensure_catalogs()
            symbol_id: int | None = None
            if self._wait_for_catalogs is not None:
                # The catalogs are loaded: an unknown symbol is refused as unknown,
                # not for its scale. Without hydration the scale is checked first.
                symbol_id = resolve_symbol_id(
                    self._catalogs, symbol=symbol, symbol_id=None, label="orders.modify"
                )
            scale = resolve_quantity_scale(self._catalogs, symbol, new_qty)
            if symbol_id is None:
                symbol_id = resolve_symbol_id(
                    self._catalogs, symbol=symbol, symbol_id=None, label="orders.modify"
                )
        with validation_order(held_scope):
            proto_request = modify_order_to_proto(
                symbol=symbol,
                symbol_id=symbol_id,
                key=key,
                sub_account_id=scope,
                request_id=request_id,
                new_price=new_price,
                new_qty=new_qty,
                new_attached_risk=new_attached_risk,
                behavior=behavior,
                new_client_order_id=new_client_order_id,
                quantity_scale=scale,
                clear_attached_risk=clear_attached_risk,
            )
        proto_request.dry_run = check_dry_run(dry_run)
        return await unary_auth_decoded(
            self._transport,
            OrdersServiceClient,
            lambda client, req: client.modify_order(req),
            proto_request,
            functools.partial(modify_order_from_proto, symbol=symbol),
        )

    async def get_modify_result(
        self,
        *,
        request_id: str,
        account: AccountScope | None = None,
        sub_account_id: str | int | None = None,
    ) -> ModifyResultRead:
        """Read the outcome of the modification sent with ``request_id``.

        Readable as soon as :meth:`modify` returns, for 5 minutes. ``phase``
        is ``in_flight`` while the accepted modification has no final answer
        yet (read again shortly), or ``answered`` with ``result``: an applied
        modification has ``action_taken`` and its order IDs, a rejected one an
        empty ``action_taken`` and its ``code``.

        - ``unavailable`` raises the retryable
          :class:`~polyester.errors.PolyesterServerError`: the result can't be
          established yet, so send the same request again.
        - ``not_found`` (:func:`~polyester.errors.is_not_found`) means no
          modification is in flight or retained under this ``request_id``:
          none was accepted with it, :meth:`modify` itself raised the
          rejection, or the 5 minutes ended. It never proves a rejection:
          reconcile the order itself with :meth:`get`, and never modify again
          because a result is not found.

        Use a fresh ``request_id`` for each distinct modification. One used
        again after its 90-second replay names the newest modification
        accepted under it; compare the result's ``ts_ns`` with when the
        modification was sent. A ``request_id`` that is not 1 to 64 of
        ``[A-Za-z0-9._:/-]`` raises :class:`PolyesterValidationError` before
        sending. Each read costs one unit of the account's trading read limit.
        """
        request = GetModifyOrderResultRequest(request_id=modify_result_request_id(request_id))
        parsed_sub = parse_optional_subaccount_id(
            self._resolve_sub_account_id(sub_account_id, account=account)
        )
        if parsed_sub is not None:
            request.subaccount_id = parsed_sub
        return await unary_auth_decoded(
            self._transport,
            OrdersReadServiceClient,
            lambda client, req: client.get_modify_order_result(req),
            request,
            echoed(
                "GetModifyOrderResult",
                "request_id",
                request.request_id,
                lambda msg: msg.request_id or None,
                modify_result_read_from_proto,
            ),
        )

    async def cancel_all(
        self,
        *,
        account: AccountScope | None = None,
        sub_account_id: str | int | None = None,
        symbol: str | None = None,
        symbols: list[str] | None = None,
        symbol_ids: list[int] | None = None,
        side: str | None = None,
        dry_run: bool = False,
        request_id: str | None = None,
        include_triggers: bool = False,
    ) -> CancelAllOrdersResult:
        """Cancel every matching open order, including those triggers placed.

        Canceling those orders (a TWAP's working slice, a ladder's levels, a
        fired stop's order, a working OCO or attached exit) can end their
        strategies, and matching order lists that have not placed their
        pending member end too. Without ``include_triggers``, an unfired
        stop-loss, take-profit or trailing stop stays armed, a running TWAP or
        POV can still place slices and a paused trigger stays paused. A ladder
        ends once none of its levels is open, and canceling a standalone OCO's
        working exit ends both legs. An attached leg whose working exit is
        canceled ends canceled, with the parent's other legs when OCO is set.
        Attached legs without a working exit keep protecting the filled
        position.

        With ``include_triggers=True`` one request halts all automated
        trading on the matched symbols and side: every trigger and attached
        leg created before the request was accepted ends canceled (reason
        ``cancel_all``), releases its reserved funds and places no order
        after the response; ``matched_triggers`` counts the triggers that
        matched. A ``dry_run`` counts them and stops none.

        What a cancel-all covers is fixed when its ``request_id`` is first
        admitted: every matching order admitted before it, from any interface,
        and none admitted after. An order whose create, modify or replace
        answered before the cancel-all was sent is covered; one still in flight
        or with an unknown outcome may be admitted after it and stay open, so
        send a second cancel-all, with a fresh ``request_id``, once those
        calls have answered. A retry with the same ``request_id`` returns the
        original outcome and covers nothing admitted since; send it with the
        same ``include_triggers``. The result confirms admission, not
        completion.

        ``symbol``, ``symbols`` or ``symbol_ids`` select up to 100 pairs (none
        matches every pair). A supplied symbol must name a pair: a blank
        ``symbol``, or a blank entry in ``symbols``, raises
        ``PolyesterValidationError`` instead of matching every pair; leave them
        out to cancel on every pair; more than one of ``symbol``, ``symbols``
        and ``symbol_ids`` is refused before the catalogs are awaited.
        ``side`` (``"buy"`` or ``"sell"``, in any case) cancels one side; left
        out (``None``) it cancels both. Any other value, ``""``, ``0`` or
        ``False`` included, raises ``PolyesterValidationError`` before sending
        instead of cancelling both sides.
        ``request_id`` is sent exactly as given:
        one that is empty, padded or otherwise malformed is refused, never
        replaced. Left out (``None``), the SDK generates one but does not
        return it, so such a request cannot be retried safely; supply your own
        whenever a retry may follow.
        """
        # A malformed filter must never read as "every pair": a blank name, or
        # a str, raw bytes or mapping where a list belongs, is refused before
        # anything is sent or awaited. An empty list is a deliberate "every pair".
        symbol = _cancel_all_symbol(symbol)
        symbol_list = _cancel_all_symbols(symbols)
        id_list = _cancel_all_symbol_ids(symbol_ids)
        # More than one selector is refused before the catalogs are awaited,
        # so a failed or pending catalog load never decides the answer.
        if sum(1 for group in (symbol, symbol_list, id_list) if group) > 1:
            raise PolyesterValidationError(
                "orders.cancel_all accepts only one of symbol, symbols, or symbol_ids"
            )
        # A side that names none would cancel both sides; it is refused before
        # the catalogs are awaited, like the filters above.
        if side is not None:
            cancel_side_to_proto(side)
        check_dry_run(dry_run)
        # A refused request_id is held and the catalogs are read as they stand,
        # not awaited; the request is then refused in the server's order.
        held = request_id_refusal(request_id, request=orders_pb2.CancelAllOrdersRequest)
        if (symbol or symbol_list) and held is None:
            await self._ensure_catalogs()
        with validation_order(held):
            # The handler authorises the sub-account after request validation.
            scope, held_scope = self._held_sub_account_id(sub_account_id, account=account)
            with validation_order(held_scope):
                proto_request = cancel_all_orders_to_proto(
                    sub_account_id=scope,
                    symbol_ids=resolve_cancel_all_symbol_ids(
                        self._catalogs,
                        symbol=symbol,
                        symbols=symbol_list,
                        symbol_ids=id_list,
                        label="orders.cancel_all",
                        request=orders_pb2.CancelAllOrdersRequest,
                    ),
                    side=side,
                    dry_run=dry_run,
                    request_id=request_id,
                    include_triggers=include_triggers,
                )
        return await unary_auth_decoded(
            self._transport,
            OrdersServiceClient,
            lambda client, req: client.cancel_all_orders(req),
            proto_request,
            cancel_all_from_proto,
        )

    async def stop_all_trading(
        self,
        *,
        account: AccountScope | None = None,
        sub_account_id: str | int | None = None,
        symbol: str | None = None,
    ) -> StopAllTradingResult:
        """Stop all automated and resting trading: every trigger and open order.

        One :meth:`cancel_all` with ``include_triggers=True``. It stops every
        matching trigger created before the request is accepted, attached
        legs and both legs of an OCO included, and requests the cancellation
        of every matching open order, those triggers placed included. None of
        those triggers places an order after the answer. ``symbol`` limits it
        to one market. ``result.cancel_all.matched_triggers`` counts the
        triggers it stopped, and ``matched_orders`` the orders. The result
        confirms admission, not completion. A blank ``symbol`` is refused
        before anything is sent.

        A matched order the server could not submit for cancellation is not
        canceled: when ``failed_cancels`` is above 0, or the answer is not
        ``"submitted"``, it raises
        :class:`~polyester.errors.PolyesterStopAllTradingIncompleteError`,
        which carries the result and says to call it again. Per the public
        contract, every matched trigger is still stopped whenever the request
        is accepted and is not a dry run, even when some order cancels fail:
        ``failed_cancels`` counts orders only.

        It lists no triggers first, so no listing can fail before the orders
        are canceled, and a trigger created while it runs is stopped too.

        It takes no ``request_id``: every call, a retry included, cancels
        fresh, with a request ID generated for that call alone, so it stops
        every trigger and open order live when it runs. A reused cancel-all
        ``request_id`` would replay the first answer and leave working every
        order admitted since. After a timeout or an unknown outcome, call it
        again.
        """
        # No request_id: the cancel-all generates a fresh one, so a retried
        # stop never replays an earlier cancel-all.
        cancel_all = await self.cancel_all(
            account=account,
            sub_account_id=sub_account_id,
            symbol=symbol,
            include_triggers=True,
        )
        result = StopAllTradingResult(cancel_all=cancel_all)
        if cancel_all.status != "submitted" or cancel_all.failed_cancels:
            raise PolyesterStopAllTradingIncompleteError(result)
        return result

    async def batch_replace(
        self,
        *,
        account: AccountScope | None = None,
        items: list[BatchReplaceItem | dict],
        sub_account_id: str | int | None = None,
        symbol: str,
        request_id: str | None = None,
    ) -> BatchReplaceOrdersResult:
        """Replace several same-symbol orders and return after admission.

        Reuse the same ``request_id`` when retrying the same logical batch: an
        identical retry replays the admission for 90 seconds from acceptance.
        Read the status with :meth:`get_batch_replace_status` within that
        window; after it, reconcile the individual orders and never send an
        accepted batch again. ``request_id`` is sent exactly as given: one
        that is not 1 to 64 of ``[A-Za-z0-9._:/-]``, an empty, blank or padded
        one included, raises :class:`PolyesterValidationError` before sending,
        never trimmed or replaced. Left out (``None``), the SDK generates one
        but does not return it, so such a batch cannot be retried safely.

        Every refusal of an item before sending names it. One that names a
        field keeps its message, as a modify words it
        (``new_price must be positive...``), and its violation's
        ``field_path`` names the field under the item's index, as the
        contract's ``FieldViolation.field_path`` does:
        ``items[i].new_price_ticks``, ``items[i].new_qty_scaled`` or under
        ``items[i].new_attached_risk``. One that names no field reads
        ``items[i]: <message>``, with the Go SDK's separator
        (``items[i]: quantity scale mismatch: ...``). The error's class and
        code are those of the item's own refusal.
        """
        # Checked before the catalogs are awaited: a failed or pending catalog
        # load never hides a refused batch or request_id. They come in request
        # validation's order: a batch too large, an item that is no item, a
        # repeated target, then the request_id.
        refuse_batch_replace_head(items)
        exact_request_id(request_id, "batch-replace", request=orders_pb2.BatchReplaceOrdersRequest)
        # The handler authorises the sub-account first, then looks the market
        # up: a market the catalogs do not list gives way to a refused
        # sub-account, and request validation's refusals of a known market
        # still come before it. A catalog load that fails is raised as it is.
        scope, held_scope = self._held_sub_account_id(sub_account_id, account=account)
        with held_before(held_scope):
            await self._ensure_catalogs()
            symbol_id = resolve_symbol_id(
                self._catalogs, symbol=symbol, symbol_id=None, label="batch_replace"
            )
            scale = resolve_quantity_scale(self._catalogs, symbol)
            for index, item in enumerate(items):
                # Each item's quantity is checked on its own, so a refusal names it.
                with batch_item_refusals(index):
                    resolve_quantity_scale(
                        self._catalogs,
                        symbol,
                        item.new_qty if isinstance(item, BatchReplaceItem) else item.get("new_qty"),
                    )
        with validation_order(held_scope):
            proto_request = batch_replace_orders_to_proto(
                items=items,
                symbol_id=symbol_id,
                symbol=symbol,
                sub_account_id=scope,
                request_id=request_id,
                quantity_scale=scale,
            )
        return await unary_auth_decoded(
            self._transport,
            OrdersServiceClient,
            lambda client, req: client.batch_replace_orders(req),
            proto_request,
            lambda response: batch_replace_from_proto(response, items=len(proto_request.items)),
        )

    async def get_batch_replace_status(
        self,
        *,
        batch_request_id: str,
        account: AccountScope | None = None,
        sub_account_id: str | int | None = None,
    ) -> BatchReplaceStatusResult:
        """Read the execution status of one accepted batch replacement.

        The status is retained for 90 seconds from the batch's acceptance and
        is readable as soon as :meth:`batch_replace` returns; each item's phase
        then advances asynchronously. ``batch_request_id`` is the exact 64-bit
        ``batch_request_id`` that :meth:`batch_replace` returned.

        - ``unavailable`` raises the retryable
          :class:`~polyester.errors.PolyesterServerError`: the status can't be
          established yet, so send the same request again within the window.
        - ``not_found`` (:func:`~polyester.errors.is_not_found`) means the
          account has no retained batch with this ID: none was accepted for
          it, or the window ended. It never proves that a replacement was
          rejected.

        Only a batch that admitted at least one item keeps its result, with its
        original ``accepted_ts_ns``: one whose every item was rejected keeps
        none, so a repeat under its request ID is evaluated as a new request
        and this read answers ``not_found`` for it.

        After the window, reconcile the individual orders with
        :meth:`get`, by each item's old and replacement order IDs, and never
        send an accepted batch again because its status is not found: a batch
        sent after the window is admitted as a new one. An item's
        ``updated_ts_ns`` is an observation time that can be a later recovery
        time, so two reads may differ for the same refusal; don't use it to
        identify the refusal.
        """
        request = GetBatchReplaceStatusRequest(
            batch_request_id=id_value(
                GetBatchReplaceStatusRequest, "batch_request_id", batch_request_id
            )
        )
        parsed_sub = parse_optional_subaccount_id(
            self._resolve_sub_account_id(sub_account_id, account=account)
        )
        if parsed_sub is not None:
            request.subaccount_id = parsed_sub
        return await unary_auth_decoded(
            self._transport,
            OrdersReadServiceClient,
            lambda client, req: client.get_batch_replace_status(req),
            request,
            _echoed_batch_replace_status(request),
        )

    async def wait_batch_replace(
        self,
        *,
        batch_request_id: str,
        account: AccountScope | None = None,
        sub_account_id: str | int | None = None,
        timeout: float | None = None,
    ) -> BatchReplaceStatusResult:
        """Poll :meth:`get_batch_replace_status` until no item is ``admitted``.

        Returns the first status whose items are all ``working``, ``rejected``
        or ``terminal``. A ``rejected`` item changed nothing: its order keeps
        ``old_order_id`` and its previous price and quantity, and
        ``code`` names the refusal as a single modify would raise it
        (for example ``ERROR_CODE_POST_ONLY_CROSS``).

        Polls start 50 ms apart and back off to 500 ms. ``unavailable``, other
        server errors and network errors keep polling. ``not_found`` keeps
        polling too, because an older API could answer it for a few seconds
        after admission; it never means the batch was rejected. The server
        keeps a batch's status for 90 seconds from acceptance, so the wait
        ends there, or after ``timeout`` seconds when that comes first, even
        during a read, with
        :class:`~polyester.errors.PolyesterBatchReplaceTimeoutError` carrying
        the last status read. A status whose read finishes after that is never
        returned, only carried by the error. A ``not_found`` proves nothing,
        so reconcile the orders themselves. Other errors, rate limits included, are raised as
        they come; cancelling the call cancels it.
        """
        request = GetBatchReplaceStatusRequest(
            batch_request_id=id_value(
                GetBatchReplaceStatusRequest, "batch_request_id", batch_request_id
            )
        )
        parsed_sub = parse_optional_subaccount_id(
            self._resolve_sub_account_id(sub_account_id, account=account)
        )
        if parsed_sub is not None:
            request.subaccount_id = parsed_sub
        task = asyncio.current_task()
        # A task cancelled before this call, such as one running its cleanup,
        # still counts that cancellation: only a new one is this call's.
        cancelling = task.cancelling() if task is not None else 0
        started = _monotonic()
        deadline = started + BATCH_REPLACE_STATUS_WINDOW_SECONDS
        if timeout is not None:
            deadline = min(deadline, started + max(timeout, 0.0))
        window_known = False
        delay = _BATCH_REPLACE_POLL_INITIAL
        last: BatchReplaceStatusResult | None = None

        def expired(cause: BaseException | None = None) -> PolyesterBatchReplaceTimeoutError:
            error = PolyesterBatchReplaceTimeoutError(
                f"batch replace {batch_request_id} has no settled status by the end "
                "of its status window; reconcile the orders with order reads",
                batch_request_id=batch_request_id,
                last_status=last,
            )
            error.__cause__ = cause
            return error

        while True:
            remaining = deadline - _monotonic()
            if remaining <= 0:
                raise expired()
            # The deadline also bounds a read in flight.
            read_deadline = _read_deadline(remaining)
            try:
                async with read_deadline:
                    current = await unary_auth_decoded(
                        self._transport,
                        OrdersReadServiceClient,
                        lambda client, req: client.get_batch_replace_status(req),
                        request,
                        _echoed_batch_replace_status(request),
                    )
            except Exception as exc:
                if read_deadline.expired():
                    raise expired(exc) from exc
                if task is not None and task.cancelling() > cancelling:
                    # connectrpc reports a cancelled request as an error;
                    # the caller cancelled, so cancel.
                    raise asyncio.CancelledError() from exc
                if not _is_transient_status_read_error(exc):
                    raise
                # Never sooner than the Retry-After the answer asked for.
                wait = retry_delay(exc, delay)
            else:
                wait = delay
                last = current
                # A read answered in time can finish after the deadline, for
                # example while it decodes: the timeout cannot fire during
                # that, so check the clock before accepting the status.
                if _monotonic() >= deadline:
                    raise expired()
                if is_batch_replace_settled(last):
                    return last
                if not window_known and last.accepted_ts_ns:
                    # The window runs from acceptance; never extend it past
                    # 90 s from the first read when clocks disagree.
                    window_known = True
                    left = (
                        last.accepted_ts_ns / 1e9
                        + BATCH_REPLACE_STATUS_WINDOW_SECONDS
                        - _wall_clock()
                    )
                    deadline = min(deadline, _monotonic() + max(left, 0.0))
            await _sleep(max(min(wait, deadline - _monotonic()), 0.0))
            delay = min(delay * 2, _BATCH_REPLACE_POLL_MAX)

    async def batch_create(
        self,
        *,
        account: AccountScope | None = None,
        items: Sequence[CreateOrderRequest | CreateOrderItem],
        sub_account_id: str | int | None = None,
        symbol: str | None = None,
        request_id: str | None = None,
    ) -> BatchCreateOrdersResult:
        """Create up to 20 orders in one request, each admitted or rejected on its own.

        A batch is never all-or-nothing: an item the server rejects does not
        stop the others, so a batch with one bad item still places the valid
        ones. Read each item's outcome from ``results``, in the order of
        ``items``: ``status`` is ``"accepted"`` (with ``order_id``) or
        ``"rejected"`` (with ``code`` and any ``violations``), and
        ``accepted_count`` and ``rejected_count`` total them. There is no
        option to make a batch all-or-nothing.

        An item's own mistake that the API answers on the item is sent as
        given, not refused: the item's result is ``"rejected"`` with the
        API's ``code`` and, when the API names a field, its violation. That
        covers a ``symbol_id`` of 0 with its base quantity given scaled, a
        missing side, sizing or order type, an amount or price that is not
        positive, quote sizing on the wrong side or a resting limit order, a
        base fee on a sell, a client order ID's format or ``trg:`` prefix or
        one an earlier item uses (the API rejects the later item), a GTD
        expiry missing or out of range, a peg the order can't take, a
        slippage cap out of range and the attached-risk mistakes the API
        refuses. What can't reach the API as an item, such as a field the
        item's execution has no place for, a malformed or signed decimal, or
        a value the wire would read as none (an attached risk with no leg, an
        activation price of 0, a sell's trailing maximum of 0), is still refused before
        sending.

        ``request_id`` is the batch's idempotency key, sent exactly as given:
        one that is not 1 to 64 of ``[A-Za-z0-9._:/-]``, an empty, blank or
        padded one included, raises :class:`PolyesterValidationError` before
        sending, never trimmed or replaced. Left out (``None``), the SDK
        generates a ``batch-create-*`` one but does not return it, so such a
        batch cannot be retried safely.

        When the whole batch is refused with ``ERROR_CODE_PAIR_BACKLOGGED``,
        ``ERROR_CODE_CELL_BACKLOGGED`` or ``ERROR_CODE_SHARD_BACKLOGGED``,
        other items may be in effect: resend the same request ID and items
        within 90 seconds of the first attempt, otherwise read the orders back.
        :func:`~polyester.errors.mutation_outcome_unknown` is true for it.

        Every refusal of an item before sending names it. One that names a
        field keeps its message, as a single order
        words it (``qty supports at most 8 decimal places: ...``), and its
        violation's ``field_path`` is the item's field, as the contract's
        ``FieldViolation.field_path`` names it: ``items[i].base_qty_scaled``
        or ``items[i].limit_gtc.price_ticks`` where a single order's refusal
        reads ``order.``. One that names no field reads
        ``items[i]: <message>``, with the Go SDK's separator
        (``items[i]: side must be 'buy' or 'sell'``). The error's class and
        code are those of the item's own refusal. A refusal of the whole
        request (its size, ``request_id`` or ``sub_account_id``) names no item.
        """
        # Checked before the catalogs are awaited: a failed or pending catalog
        # load never hides a refused batch or request_id. They come first, as
        # the server checks them: a batch too large, an item that is no item,
        # the request_id, then an empty batch, before any item's fields.
        refuse_batch_items("batch_create", items)
        request_id = exact_request_id(
            request_id, "batch-create", request=orders_pb2.BatchCreateOrdersRequest, rule="format"
        )
        if not items:
            raise empty_batch_refusal("batch_create")
        # The handler authorises the sub-account after the envelope, before the items.
        scope = self._resolve_sub_account_id(sub_account_id, account=account)
        await self._ensure_catalogs()
        resolved_items: list[CreateOrderRequest] = []
        item_scales: list[tuple[int | None, int | None]] = []
        markets: list[OrderMarket] = []
        for index, item in enumerate(items):
            # Each item's refusal names it: items[i]: or its violations' items[i]. paths.
            with batch_item_refusals(index, "order."):
                # Read as a batch item, which may lack its market, side or sizing.
                normalized = (
                    item
                    if isinstance(item, CreateOrderRequest)
                    else normalize_batch_create_item(item)
                )
                if normalized.symbol_id == 0 and normalized.symbol is None:
                    # symbol_id 0: sent, for the API to reject first, when its
                    # base amounts are given scaled; a decimal or quote amount
                    # has no scale to be sent with, and is refused.
                    item_scales.append((None, None))
                    markets.append(OrderMarket(None, 0, None))
                    resolved_items.append(msgspec.structs.replace(normalized, symbol_id=0))
                    continue
                canonical_symbol, symbol_id = resolve_order_identity(
                    self._catalogs,
                    symbol=(
                        normalized.symbol
                        if normalized.symbol_id is not None
                        else normalized.symbol or symbol
                    ),
                    symbol_id=normalized.symbol_id,
                    label="batch_create",
                )
                item_scales.append(
                    (
                        resolve_quantity_scale(
                            self._catalogs,
                            normalized.symbol,
                            normalized.qty,
                            normalized.display_qty,
                            symbol_id=symbol_id,
                        ),
                        resolve_quote_quantity_scale(
                            self._catalogs,
                            normalized.symbol,
                            normalized.max_quote_debit,
                            normalized.quote_proceeds,
                            symbol_id=symbol_id,
                        ),
                    )
                )
                markets.append(OrderMarket(canonical_symbol, symbol_id, item_scales[-1][0]))
                resolved_items.append(
                    msgspec.structs.replace(
                        normalized, symbol_id=symbol_id, symbol=canonical_symbol
                    )
                )
        proto_request = batch_create_orders_to_proto(
            items=resolved_items,
            sub_account_id=scope,
            request_id=request_id,
            item_scales=item_scales,
        )
        return await unary_auth_decoded(
            self._transport,
            OrdersServiceClient,
            lambda client, req: client.batch_create_orders(req),
            proto_request,
            lambda response: batch_create_from_proto(response, markets=markets),
        )

    async def batch_cancel(
        self,
        *,
        account: AccountScope | None = None,
        items: list[dict],
        sub_account_id: str | int | None = None,
        request_id: str | None = None,
    ) -> BatchCancelOrdersResult:
        """Cancel up to 50 orders in one request, each answered on its own.

        ``request_id`` is the batch's idempotency key, sent exactly as given:
        one that is not 1 to 64 of ``[A-Za-z0-9._:/-]``, an empty, blank or
        padded one included, raises :class:`PolyesterValidationError` before
        sending, never trimmed or replaced. Left out (``None``), the SDK
        generates one but does not return it, so such a batch cannot be
        retried safely.

        When the whole batch is refused with ``ERROR_CODE_PAIR_BACKLOGGED``,
        ``ERROR_CODE_CELL_BACKLOGGED`` or ``ERROR_CODE_SHARD_BACKLOGGED``,
        other items may be in effect: resend the same request ID and items
        within 90 seconds of the first attempt, otherwise read the orders back.
        :func:`~polyester.errors.mutation_outcome_unknown` is true for it.
        """
        # A batch too large, or one with an item that is no item, comes first:
        # a refusal with no code would give way to a held sub-account.
        refuse_batch_items("batch_cancel", items)
        # The handler authorises the sub-account after request validation.
        scope, held_scope = self._held_sub_account_id(sub_account_id, account=account)
        with validation_order(held_scope):
            proto_request = batch_cancel_orders_to_proto(
                items=items,
                sub_account_id=scope,
                request_id=request_id,
            )
        return await unary_auth_decoded(
            self._transport,
            OrdersServiceClient,
            lambda client, req: client.batch_cancel_orders(req),
            proto_request,
            lambda response: batch_cancel_from_proto(response, items=len(proto_request.items)),
        )

    async def cancel_all_after(
        self,
        *,
        account: AccountScope | None = None,
        timeout_sec: int,
        sub_account_id: str | int | None = None,
        symbol: str | None = None,
        side: str | None = None,
        request_id: str | None = None,
        include_triggers: bool = False,
    ) -> CancelAllAfterResult:
        """Arm the dead-man switch: cancel open orders after ``timeout_sec``
        unless it is armed again. Like :meth:`cancel_all`, it cancels the
        orders triggers placed too. Without ``include_triggers``, unfired stops
        stay armed and TWAPs and POVs keep running, and an attached leg whose
        working exit it cancels ends canceled (with its OCO siblings). With
        ``include_triggers=True`` the switch also stops every trigger created
        before its expiry time, even when the expiry is processed later; a
        trigger created at or after that time is not stopped.

        ``timeout_sec`` is an ``int``, 10 to 120, or 0 to disarm the switch;
        any other value raises ``PolyesterValidationError`` before sending.
        Each API key has its own switch on an account: this call arms or
        disarms the calling key's alone, and a switch another key armed can
        still fire. One that fires cancels the account's orders in its scope,
        whichever key placed them.

        ``symbol`` limits the switch to one market; left out (``None``) it
        covers every market. A blank ``symbol`` (empty or whitespace-only)
        raises ``PolyesterValidationError`` instead of arming the switch for
        every market, and nothing is sent or awaited.

        ``side`` (``"buy"`` or ``"sell"``, in any case) limits the switch to one
        side; left out (``None``) it covers both. Any other value, ``""``,
        ``0`` or ``False`` included, raises ``PolyesterValidationError`` before
        sending instead of arming the switch for both sides.

        ``request_id`` is the request's idempotency key, sent exactly as
        given: one that is not 1 to 64 of ``[A-Za-z0-9._:/-]``, an empty,
        blank or padded one included, raises ``PolyesterValidationError``
        before sending, never trimmed or replaced. Left out (``None``), the
        SDK generates one."""
        # A blank symbol would arm the switch for every market (and, with
        # include_triggers, stop every trigger on every pair when it fires).
        symbol_given = (
            check_optional_symbol(symbol, label="orders.cancel_all_after symbol") is not None
        )
        # A side that names none would arm the switch for both sides; it is
        # refused before the catalogs are awaited.
        if side is not None:
            cancel_side_to_proto(side)
        # A refused request_id is held and the catalogs are read as they stand,
        # not awaited; the request is then refused in the server's order.
        held = request_id_refusal(request_id, request=orders_pb2.CancelAllAfterRequest)
        if symbol_given and held is None:
            await self._ensure_catalogs()
        with validation_order(held):
            # The handler authorises the sub-account after request validation.
            scope, held_scope = self._held_sub_account_id(sub_account_id, account=account)
            with validation_order(held_scope):
                proto_request = cancel_all_after_to_proto(
                    sub_account_id=scope,
                    timeout_sec=timeout_sec,
                    symbol_id=resolve_optional_symbol_id(
                        self._catalogs, symbol=symbol, label="orders.cancel_all_after symbol"
                    ),
                    side=side,
                    request_id=request_id,
                    include_triggers=include_triggers,
                )
        return await unary_auth_decoded(
            self._transport,
            OrdersServiceClient,
            lambda client, req: client.cancel_all_after(req),
            proto_request,
            cancel_all_after_from_proto,
        )

    async def create_order_list(
        self,
        *,
        working: OrderListLimit | Mapping[str, Any],
        pending_order: OrderListLimit | Mapping[str, Any] | None = None,
        pending_oco: OrderListOco | Mapping[str, Any] | None = None,
        symbol: str | None = None,
        symbol_id: int | None = None,
        client_list_id: str | None = None,
        self_trade_prevention_mode: str | None = None,
        account: AccountScope | None = None,
        sub_account_id: str | int | None = None,
    ) -> CreateOrderListResult:
        """Create an order list on one pair: a working good-till-canceled
        limit order, and a pending member placed once it has fully executed.

        ``working`` is placed and funded now. The pending member, a second
        GTC limit order (``pending_order``, an OTO) or a take-profit and
        stop-loss OCO (``pending_oco``, an OTOCO), is submitted and funded
        only after the working order fully executes and settles, subject to
        available funds and the trading rules then. A partial fill alone never
        submits it. Give exactly one of ``pending_order`` and ``pending_oco``.
        ``working`` and ``pending_order`` are :class:`OrderListLimit` (or
        dicts of its keys) and ``pending_oco`` an :class:`OrderListOco`,
        whose legs are attached take-profit and stop-loss legs, as an order's
        attached risk and ``triggers.create_oco`` take them. With an OCO the
        working order pays its fee in the quote asset. Members cannot be
        modified: cancel the list and create a new one.

        The pair is ``symbol`` or ``symbol_id`` (or both, naming one pair),
        resolved through the catalogs as for :meth:`create`. Quantities are
        encoded at the pair's base quantity scale and prices at the 1e-9 price
        scale.

        ``client_list_id`` is the idempotency key: 1 to 36 ASCII letters,
        digits, ``.``, ``_``, ``:``, ``/`` or ``-``, sent exactly as given,
        as ``triggers.create_oco`` takes it. Left out, the SDK generates one,
        which the result echoes. It stays unique for the account until 90
        seconds after all of the list's obligations close, and resending
        identical terms under it during that time returns the original
        receipt, so keep your own to recover from an ambiguous outcome.

        ``self_trade_prevention_mode`` is shared by both members:
        ``expire_taker``, ``expire_maker`` (the server's default) or
        ``expire_both``.

        Raises :class:`PolyesterValidationError` before sending with
        ``ERROR_CODE_VALIDATION_ERROR`` for neither or both of
        ``pending_order`` and ``pending_oco`` (violation ``pending`` /
        ``required``), ``ERROR_CODE_STP_MODE_NOT_ALLOWED`` for ``decrement``
        and ``ERROR_CODE_INVALID_STP_MODE`` for a mode the contract does not
        name, as the API answers them, ``ERROR_CODE_CLIENT_LIST_ID_INVALID`` for a
        ``client_list_id`` outside its rule, and as :meth:`create` and
        ``triggers.create_oco`` refuse a quantity, price or leg.

        Read each member's fills with :meth:`get`, and a pending OCO's legs
        with ``triggers.get`` (:meth:`get_order_list` names their IDs). Until
        order lists open, the API answers this call with
        ``ERROR_CODE_ORDER_LIST_NOT_SUPPORTED``, raised as
        :class:`PolyesterApiError` with that code.
        """
        client_key, stp_mode = check_create_order_list_head(
            pending_order=pending_order,
            pending_oco=pending_oco,
            client_list_id=client_list_id,
            self_trade_prevention_mode=self_trade_prevention_mode,
        )
        parsed_sub = parse_optional_subaccount_id(
            self._resolve_sub_account_id(sub_account_id, account=account)
        )
        await self._ensure_catalogs()
        canonical_symbol, resolved_id = resolve_order_identity(
            self._catalogs,
            symbol=symbol,
            symbol_id=symbol_id,
            label="orders.create_order_list",
        )
        scale = resolve_quantity_scale(
            self._catalogs,
            canonical_symbol,
            *order_list_quantities(working, pending_order, pending_oco),
            symbol_id=resolved_id,
        )
        request = create_order_list_to_proto(
            symbol=canonical_symbol,
            symbol_id=resolved_id,
            quantity_scale=scale,
            client_list_id=client_key,
            working=working,
            pending_order=pending_order,
            pending_oco=pending_oco,
            stp_mode=stp_mode,
            sub_account_id=parsed_sub,
        )
        return await unary_auth_decoded(
            self._transport,
            OrdersServiceClient,
            lambda client, req: client.create_order_list(req),
            request,
            functools.partial(create_order_list_from_proto, symbols=self._symbol),
        )

    async def cancel_order_list(
        self,
        *,
        order_list_id: str | int,
        account: AccountScope | None = None,
        sub_account_id: str | int | None = None,
        dry_run: bool = False,
    ) -> CancelOrderListResult:
        """Cancel an order list by the ``order_list_id``
        :meth:`create_order_list` returned (``ol_`` and base58, or the ID as
        an int).

        Stops a pending activation and requests cancellation of the live
        member. Executions already committed can still settle. A repeat
        returns the list's current state. An ID of 0 raises
        :class:`PolyesterValidationError` with ``ERROR_CODE_VALIDATION_ERROR``
        before sending, and one that is not an order list ID raises it with no
        code.
        Until order lists open, the API answers this call with
        ``ERROR_CODE_ORDER_LIST_NOT_SUPPORTED``, raised as
        :class:`PolyesterApiError` with that code.

        ``dry_run=True`` sends the cancel as a preview only: the result's
        ``dry_run_result`` (a :class:`~polyester.models.DryRunResult`) says
        what it would do now, and nothing is changed, reserved or claimed.
        A refusal the cancel itself would get is reported in
        ``dry_run_result.rejection`` with the same code; the exchange decides
        again when it is sent for real. A dry run counts against the
        account's trading read budget. ``dry_run`` that is not a ``bool``
        raises :class:`PolyesterValidationError`. A dry run is sent as JSON
        whatever the client's ``wire_format`` is, so a server that does not
        know this ``dry_run`` refuses it (:class:`PolyesterApiError`,
        ``invalid_argument``) and applies nothing.
        """
        request = orders_pb2.CancelOrderListRequest(
            order_list_id=id_value(
                orders_pb2.CancelOrderListRequest,
                "order_list_id",
                order_list_id,
                zero=pure._VALIDATION_ERROR,
            )
        )
        parsed_sub = parse_optional_subaccount_id(
            self._resolve_sub_account_id(sub_account_id, account=account)
        )
        if parsed_sub is not None:
            request.subaccount_id = parsed_sub
        await self._ensure_catalogs(required=False)
        request.dry_run = check_dry_run(dry_run)
        return await unary_auth_decoded(
            self._transport,
            OrdersServiceClient,
            lambda client, req: client.cancel_order_list(req),
            request,
            functools.partial(cancel_order_list_from_proto, symbols=self._symbol),
        )

    async def get_order_list(
        self,
        *,
        order_list_id: str | int | None = None,
        client_list_id: str | None = None,
        account: AccountScope | None = None,
        sub_account_id: str | int | None = None,
    ) -> OrderList:
        """Read one order list by its permanent ``order_list_id``, readable
        after the list ends, or the latest list created under a
        ``client_list_id``. Give exactly one of them.

        A list that does not exist raises :class:`PolyesterApiError` with a
        not-found code (:func:`~polyester.errors.is_not_found`), as
        :meth:`get` does for an order. Neither or both selectors raise
        :class:`PolyesterValidationError` with ``ERROR_CODE_VALIDATION_ERROR``
        (``selector`` / ``required``) before sending, an ``order_list_id`` of
        0 raises it with that code too, one of another kind with no code, and
        a ``client_list_id`` outside
        the :meth:`create_order_list` rule raises it with
        ``ERROR_CODE_CLIENT_LIST_ID_INVALID``.

        While history catches up the server answers ``unavailable`` (HTTP
        503): this method resends the same request, after 25 ms, doubling up
        to 500 ms, for about 2 seconds, as ``triggers.get`` does, then raises
        ``PolyesterServerError``.

        With the catalogs loaded, the list's ``symbol`` names its pair and its
        quantities take the pair's scale. Read member fills with :meth:`get`
        and the pending OCO's legs with ``triggers.get``.
        """
        refuse_order_list_selector(order_list_id, client_list_id)
        request = GetOrderListRequest()
        if order_list_id is not None:
            request.order_list_id = id_value(
                request, "order_list_id", order_list_id, zero=pure._VALIDATION_ERROR
            )
        else:
            request.client_list_id = validate_client_list_id(client_list_id)
        parsed_sub = parse_optional_subaccount_id(
            self._resolve_sub_account_id(sub_account_id, account=account)
        )
        if parsed_sub is not None:
            request.subaccount_id = parsed_sub
        await self._ensure_catalogs(required=False)
        decode = functools.partial(
            get_order_list_from_proto, scales=self._order_scales, symbols=self._symbol
        )
        if request.WhichOneof("selector") == "order_list_id":
            checked = echoed(
                "GetOrderList",
                "order_list_id",
                id_text(request, "order_list_id"),
                lambda msg: (
                    id_text(msg.order_list, "order_list_id") if msg.HasField("order_list") else None
                ),
                decode,
            )
        else:
            checked = echoed(
                "GetOrderList",
                "client_list_id",
                request.client_list_id,
                lambda msg: msg.order_list.client_list_id if msg.HasField("order_list") else None,
                decode,
            )
        return await unary_auth_decoded_retry_unavailable(
            self._transport,
            OrdersReadServiceClient,
            lambda client, req: client.get_order_list(req),
            request,
            checked,
            policy=ORDER_LIST_READ_RETRY,
        )

    async def list_order_lists(
        self,
        *,
        symbol: str | None = None,
        symbol_id: int | None = None,
        phase: str | None = None,
        open_only: bool = False,
        start_time: datetime | None = None,
        end_time: datetime | None = None,
        limit: int | None = None,
        page_token: str | None = None,
        account: AccountScope | None = None,
        sub_account_id: str | int | None = None,
    ) -> OrderListsPage:
        """List the account's order lists, newest creation first.

        ``symbol`` (resolved through the catalogs) or ``symbol_id`` keeps one
        pair, or leave both out for every pair. Both together, a blank
        ``symbol`` or a ``symbol_id`` of 0 raise
        :class:`PolyesterValidationError` before sending, as for
        ``triggers.list``. ``phase`` keeps one phase: ``waiting_working``,
        ``waiting_settlement``, ``pending_submitted``, ``failed``,
        ``canceled`` or ``ended`` (in any case). Another value raises
        :class:`PolyesterValidationError` before sending. ``open_only`` keeps
        the lists whose obligations have not closed.

        ``start_time`` (inclusive) and ``end_time`` (exclusive) bound the
        lists' creation time and are timezone-aware datetimes. Without a
        start the pages cover every list up to the end. With one, the range
        up to the end is at most 31 days, and a longer one is refused with
        ``ERROR_CODE_TIME_RANGE_TOO_LONG``. Without an end the first page
        fixes the server's current time for its page tokens.

        ``limit`` is 0 to 500, where 0 or ``None`` selects the server's 100.
        Above 500 raises :class:`PolyesterValidationError` before sending. A
        page may hold fewer lists than ``limit``, or none, and still carry a
        ``next_page_token``: pass it as ``page_token`` with the same filters
        and bounds until it is empty, or use :meth:`iter_order_lists`.

        Like :meth:`get_order_list`, this read resends the same request while
        the server answers ``unavailable`` (HTTP 503), for about 2 seconds.
        """
        validated_limit = validate_limit(limit, ListOrderListsRequest, allow_none=True)
        request = ListOrderListsRequest()
        if validated_limit is not None:
            request.limit = validated_limit
        if page_token:
            request.page_token = page_token
        if phase is not None:
            request.phase = order_list_phase_to_proto(phase)
        if not isinstance(open_only, bool):
            raise PolyesterValidationError("orders.list_order_lists open_only must be a bool")
        request.open_only = open_only
        start = optional_datetime_to_timestamp(start_time, "start_time")
        if start is not None:
            request.start_time.CopyFrom(start)
        end = optional_datetime_to_timestamp(end_time, "end_time")
        if end is not None:
            request.end_time.CopyFrom(end)
        parsed_sub = parse_optional_subaccount_id(
            self._resolve_sub_account_id(sub_account_id, account=account)
        )
        if parsed_sub is not None:
            request.subaccount_id = parsed_sub
        # A blank symbol would list every pair: refused, never dropped.
        named = check_optional_symbol(symbol, label="orders.list_order_lists symbol")
        if symbol_id is not None:
            resolved_id = resolve_optional_symbol_id(
                self._catalogs, symbol=None, symbol_id=symbol_id, label="orders.list_order_lists"
            )
            if named is not None:
                raise PolyesterValidationError(
                    "orders.list_order_lists accepts symbol or symbol_id, not both"
                )
            request.symbol_id = resolved_id or 0
        elif named is not None:
            await self._ensure_catalogs()
            request.symbol_id = (
                resolve_optional_symbol_id(
                    self._catalogs, symbol=symbol, label="orders.list_order_lists symbol"
                )
                or 0
            )
        # Decoded with the pair's catalog scales: a load in progress is
        # awaited, and a failed one leaves the quantities unscaled.
        await self._ensure_catalogs(required=False)
        return await unary_auth_decoded_retry_unavailable(
            self._transport,
            OrdersReadServiceClient,
            lambda client, req: client.list_order_lists(req),
            request,
            functools.partial(
                order_lists_page_from_proto, scales=self._order_scales, symbols=self._symbol
            ),
            policy=ORDER_LIST_READ_RETRY,
        )

    async def iter_order_lists(
        self,
        *,
        symbol: str | None = None,
        symbol_id: int | None = None,
        phase: str | None = None,
        open_only: bool = False,
        start_time: datetime | None = None,
        end_time: datetime | None = None,
        limit: int | None = None,
        page_token: str | None = None,
        account: AccountScope | None = None,
        sub_account_id: str | int | None = None,
    ) -> AsyncIterator[OrderList]:
        """Every order list :meth:`list_order_lists` lists, newest creation
        first, fetching pages as needed with the same arguments until
        ``next_page_token`` is empty."""
        requested: set[str] = set()
        token = page_token
        while True:
            if token:
                requested.add(token)
            page = await self.list_order_lists(
                symbol=symbol,
                symbol_id=symbol_id,
                phase=phase,
                open_only=open_only,
                start_time=start_time,
                end_time=end_time,
                limit=limit,
                page_token=token,
                account=account,
                sub_account_id=sub_account_id,
            )
            for order_list in page.order_lists:
                yield order_list
            if not page.next_page_token:
                return
            if page.next_page_token in requested:
                raise PolyesterResponseContractError(
                    "ListOrderLists", "next_page_token repeats an earlier page token"
                )
            token = page.next_page_token

    async def subscribe(
        self,
        *,
        account_id: str | int | None = None,
    ) -> AsyncSubscription[PrivateOrdersEvent]:
        """Stream an account's live orders over the private WebSocket.

        Returns once the server confirmed the subscription, or at once when
        joining an account it already confirmed or while the stream waits to
        reconnect (its ``PrivateOrdersConnected`` then follows on the resume,
        and a failure that ends it is raised from iteration). Iterate the
        events: ``PrivateOrdersSnapshot`` (the full live view; replace local
        state), ``PrivateOrdersUnit`` (changed orders, removed order IDs and
        order events), ``PrivateOrdersReady`` (the stream reflects every order
        read made before the subscribe; wait for it before relying on the
        stream), ``PrivateOrdersStale``, ``PrivateOrdersConnected``,
        ``PrivateOrdersDisconnected`` and ``PrivateOrdersError``. Orders are
        the same ``Order`` model the reads return; keep the copy with the
        higher ``version``. Gaps, expired tokens and reconnects resume from
        the last applied position automatically. A failure that ends the
        stream (for example a refused token) is raised from iteration.

        Live events are shared: every subscription of the same account
        receives the same event objects, their lists and the mutable
        ``Order`` models in them, nested ``lineage`` and risk models
        included. Treat events as read-only, and copy what you change,
        nested objects included (``copy.deepcopy(event)``):
        ``list(event.orders)`` alone still shares the orders. The catch-up a
        later subscription starts from is decoded afresh for it.
        """
        client = require_realtime(self._realtime)
        resolved = resolve_account_id(account_id, self._default_account_id)
        return await client.subscribe_private_orders(
            resolved, order_scales=self._order_scales, order_symbols=self._symbol
        )

    async def wait_for_order_trades_complete(
        self,
        *,
        key: OrderKey,
        account: AccountScope | None = None,
        sub_account_id: str | int | None = None,
        timeout: float = 10.0,
        poll_interval: float = 0.1,
    ) -> GetOrderResult:
        """Poll ``get`` until the order is terminal and its trade qtys sum to
        ``cum_qty``, or until ``timeout``.

        Terminal means ``status`` ``filled``, ``canceled`` or ``rejected``.
        GetOrder can report lineage-cumulative ``cum_qty`` before every fill is
        visible on the trades list (eventual consistency). ``executions_complete``
        alone is not completion: it is also true for a working order whose
        fills so far are all recorded, for example after a partial fill, so such
        an order keeps the wait polling until it ends or the timeout passes. To
        check the trades recorded so far on a working order, read it with
        ``get`` and compare its trades to ``cum_qty``. This helper pages
        execution history and does not treat an empty page as a watermark.
        The result holds the last poll's order, trades and transfers, with that
        read's ``executions_complete``. A settlement leg that several execution
        pages repeat (one match's fills on more than one page) is kept once, by
        its leg key ``(tx_id, account_code, is_debit)``, in the order first read.

        ``timeout`` (seconds) bounds the whole wait, page reads included: a read
        still in flight when it passes is abandoned, a read that finishes after
        it is no success, and ``PolyesterTransportError`` is raised; a timeout
        of 0 or less times out before any read. A ``next_page_token`` that
        repeats a page token of the same poll raises
        ``PolyesterResponseContractError``.
        """
        return await wait_for_order_trades_complete(
            self,
            key=key,
            account=account,
            sub_account_id=sub_account_id,
            timeout=timeout,
            poll_interval=poll_interval,
        )


async def wait_for_order_trades_complete(
    orders: AsyncOrdersService,
    *,
    key: OrderKey,
    account: AccountScope | None = None,
    sub_account_id: str | int | None = None,
    timeout: float = 10.0,
    poll_interval: float = 0.1,
) -> GetOrderResult:
    """Poll until the order is terminal and ``sum(trade.qty) == order.cum_qty``,
    or ``timeout`` elapses.

    One deadline bounds every page read and every sleep between polls.
    """
    loop = asyncio.get_running_loop()
    deadline = loop.time() + max(timeout, 0.0)

    def timed_out() -> PolyesterTransportError:
        return PolyesterTransportError(
            f"timed out waiting for order trades to match cum_qty (key={key!r})"
        )

    while True:
        if loop.time() >= deadline:
            raise timed_out()
        budget = asyncio.timeout_at(deadline)
        try:
            async with budget:
                last = await _get_order_execution_pages(
                    orders,
                    key=key,
                    account=account,
                    sub_account_id=sub_account_id,
                )
        except Exception as exc:
            # The transport can report the read the deadline cut short as its
            # own error rather than as a cancellation.
            if budget.expired():
                raise timed_out() from exc
            raise
        # A read answered in time can finish after the deadline, for example
        # while it decodes: the timeout callback cannot run during that, so
        # check the clock before accepting the read.
        if budget.expired() or loop.time() >= deadline:
            raise timed_out()
        if _order_trades_projection_complete(last):
            return last
        remaining = deadline - loop.time()
        if remaining <= 0:
            raise timed_out()
        await asyncio.sleep(min(max(poll_interval, 0.0), remaining))


def _leg_key(leg: OrderTransfer) -> tuple[str, int, bool]:
    """A settlement leg's identity: ``(tx_id, account_code, is_debit)``."""
    return leg.tx_id, leg.account_code, leg.is_debit


async def _get_order_execution_pages(
    orders: AsyncOrdersService,
    *,
    key: OrderKey,
    account: AccountScope | None = None,
    sub_account_id: str | int | None = None,
) -> GetOrderResult:
    """Read one order with every page of its execution history: the order, the
    trades and transfers of all pages, and the final page's
    ``executions_complete``."""
    page_token: str | None = None
    requested: set[str] = set()
    trades: list = []
    transfers: list = []
    # Leg keys (tx_id, account_code, is_debit) of the legs earlier pages
    # returned: a match whose fills span pages repeats its legs on each, and
    # the repeat is kept once. Legs sharing a tx_id are different legs when
    # their account_code or is_debit differ, and are all kept.
    seen_legs: set[tuple[str, int, bool]] = set()
    order = None
    while True:
        page = await orders.get(
            key=key,
            account=account,
            sub_account_id=sub_account_id,
            include_execution_history=True,
            page_token=page_token,
        )
        if page.order is not None:
            if page.order.order_id:
                key = OrderId(page.order.order_id)
            order = page.order
        trades.extend(page.trades)
        transfers.extend(
            leg for leg in page.transfers if not leg.tx_id or _leg_key(leg) not in seen_legs
        )
        seen_legs.update(_leg_key(leg) for leg in page.transfers if leg.tx_id)
        if not page.next_page_token:
            return GetOrderResult(
                order=order,
                trades=trades,
                transfers=transfers,
                next_page_token="",
                executions_complete=page.executions_complete,
            )
        if page.next_page_token in requested:
            raise PolyesterResponseContractError(
                "GetOrder", "next_page_token repeats an earlier page token"
            )
        requested.add(page.next_page_token)
        page_token = page.next_page_token


_TERMINAL_ORDER_STATUSES = frozenset({"filled", "canceled", "rejected"})


def _order_trades_projection_complete(result: GetOrderResult) -> bool:
    """An order that has ended and whose trades add up to its ``cum_qty``: no
    further fill can follow."""
    order = result.order
    if order is None or order.cum_qty is None:
        return False
    if order.status not in _TERMINAL_ORDER_STATUSES:
        return False
    cum = order.cum_qty.scaled
    if cum == 0:
        return True
    trade_sum = 0
    for trade in result.trades:
        if trade.qty is None:
            return False
        trade_sum += trade.qty.scaled
    return trade_sum == cum


def _is_transient_status_read_error(exc: BaseException) -> bool:
    """A status read error worth polling through: the status is not written
    yet (``not_found``), or the server or network failed for now. Rate limits
    are raised to the caller."""
    # This operation only reads status, so an ambiguous gateway timeout is safe
    # to poll through even though its general mutation retry flag is false.
    if isinstance(exc, PolyesterRateLimitError):
        return False
    if is_not_found(exc) or isinstance(exc, (PolyesterServerError, PolyesterTransportError)):
        return True
    return isinstance(exc, PolyesterApiError) and exc.code in (
        "AUTH_TEMPORARILY_UNAVAILABLE",
        "ERROR_CODE_ACCOUNT_REPAIRING",
    )


def is_batch_replace_settled(status: BatchReplaceStatusResult) -> bool:
    """Whether every replacement has left admission and reached a stable phase.

    ``terminal`` means the successor's lifecycle is terminal, not necessarily
    that the original replacement request failed. Poll status to reconcile
    predecessor/successor IDs and phases; do not infer finality from admission.
    """
    return bool(status.items) and all(
        item.phase in {"working", "rejected", "terminal"} for item in status.items
    )
