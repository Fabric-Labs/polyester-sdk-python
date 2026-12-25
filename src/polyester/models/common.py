from __future__ import annotations

from datetime import datetime
from decimal import Decimal
from typing import Any, Required, TypedDict

import msgspec

from polyester.models.trading import Order, OrderMutationResult, OrderPeg, OrdersList
from polyester.types.money import Price, Quantity

# Backward-compatible aliases for early alpha imports.
OpenOrdersResult = OrdersList
CreateOrderResult = OrderMutationResult

# Public write inputs: human decimal or resolved typed scalars.
QtyInput = str | Decimal | Quantity
PriceInput = str | Decimal | Price


class OrderbookLevel(msgspec.Struct, kw_only=True, omit_defaults=True):
    price: Price | None = None
    qty: Quantity | None = None


class OrderbookData(msgspec.Struct, kw_only=True, omit_defaults=True):
    """An order book at ``book_seq``.

    ``available`` is ``False`` while the server is building the book or after
    it invalidated it: its levels are then unknown, not empty, so do not read
    empty sides as no liquidity; request the snapshot again later. Only a
    snapshot carries it: a subscription's book reports the value of the last
    snapshot it applied, and deltas, resets included, do not change it.

    ``book_epoch`` is set only on a snapshot from ``orderbook.get``; a managed
    subscription's views carry ``""``, since the delta stream names no epoch.
    It is the epoch of ``book_seq`` (a decimal string, like ``book_seq``;
    ``"0"`` while ``available`` is ``False``): order snapshots by
    ``(book_epoch, book_seq)`` with :func:`polyester.orderbook.compare_snapshots`,
    since a higher epoch is newer whatever its ``book_seq`` and a new epoch may
    restart ``book_seq``. ``depth`` is the levels per side of the tier a
    snapshot was served at, or of a view. A snapshot is a frozen view at its
    own ``(book_epoch, book_seq)``: never apply stream deltas to it.

    ``ts`` is the server's best-effort time for this view, an aware UTC
    datetime exact to the microsecond: a snapshot's own time, or on a managed
    subscription's view that of the latest snapshot or delta applied to the
    book. ``None`` when the server sent none; it is never the local receipt
    time. Order snapshots by ``(book_epoch, book_seq)``, not by ``ts``.
    """

    symbol: str
    depth: int
    book_seq: str
    bids: list[OrderbookLevel]
    asks: list[OrderbookLevel]
    available: bool = True
    book_epoch: str = ""
    ts: datetime | None = None


class ApiData(msgspec.Struct, kw_only=True, omit_defaults=True):
    """Escape hatch for responses not yet modeled as typed structs."""

    raw: dict[str, Any]


class PriceBand(msgspec.Struct, kw_only=True, omit_defaults=True):
    """How far from the market a pair's orders may be priced or trade.

    The band's reference price R follows the pair's last trade, updated at
    most once per ``reference_window_ms`` (zero moves it with every order),
    and moves to the pair's index price when the two diverge by more than the
    band; the last trade price is a close estimate of R. The lower limit is
    ``ceil(R * (1 - lower_bps / 10000) / tick) * tick`` and the upper limit
    ``floor(R * (1 + upper_bps / 10000) / tick) * tick``, with ``tick`` the
    pair's tick size (1 bp = 0.01%).

    A limit buy priced above the upper limit, or a limit sell priced below the
    lower limit, is refused ``PRICE_BAND_VIOLATION``. A market order, or
    another order whose price the exchange sets, trades only up to the limit,
    and its unfilled remainder is canceled with cancel reason ``price_band``.
    A resting order is never canceled by the band, and a limit order priced
    away from the market on the passive side is accepted.
    """

    lower_bps: int = 0
    upper_bps: int = 0
    reference_window_ms: int = 0


class PairOrderLimits(msgspec.Struct, kw_only=True, omit_defaults=True):
    """Per-order and open-order limits of one spot pair.

    The decimal maxima are ``None`` when the pair has no maximum.
    ``max_open_orders_per_pair`` is the venue default for a typical account
    (``0`` when unpublished); an account may have a lower limit of its own.
    ``price_band`` is the pair's :class:`PriceBand`, ``None`` when the pair
    has none.
    """

    symbol: str
    symbol_id: int
    # Largest quantity of one limit order in base units; a replacement counts
    # its new total less the filled quantity.
    max_limit_qty_base: str | None = None
    # Largest quantity of one market order in base units, after converting a
    # quote-sized order to base.
    max_market_qty_base: str | None = None
    # Largest notional of one order in quote units: quantity times limit price,
    # or times protection price for a market order.
    max_order_notional_quote: str | None = None
    # Largest notional of one market order in quote units, valued at the top
    # of its band: a buy at its protection price, a sell at its reference price.
    max_market_notional_quote: str | None = None
    # Default resting-order (GTC and GTD) limit on this pair.
    max_open_orders_per_pair: int = 0
    price_band: PriceBand | None = None


class SpotAssetConfig(msgspec.Struct, kw_only=True, omit_defaults=True):
    """One asset of the spot config.

    ``included_in_equity`` says whether the asset counts in the account's total
    equity: value only the assets where it is ``True`` and list the ``False``
    ones by amount, with no value. ``None`` means unknown (a server that
    predates the field): show no value for it, and never call it outside
    equity.
    """

    asset: str
    ledger_id: int = 0
    name: str = ""
    quantity_scale: int = 0
    quantity_display_decimals: int = 0
    market_data_volume_scale: int = 0
    included_in_equity: bool | None = None


class SpotConfig(msgspec.Struct, kw_only=True, omit_defaults=True):
    """Spot pair catalog payload. Prefer resolving symbols via ``client.catalogs``."""

    raw: dict[str, Any]
    pair_order_limits: list[PairOrderLimits] = []
    assets: list[SpotAssetConfig] = []
    # Default resting-order limit for a typical account across all pairs
    # (``0`` when unpublished); an account may have a lower limit of its own.
    max_open_orders_total: int = 0


class CreateOrderRequest(msgspec.Struct, kw_only=True, omit_defaults=True):
    symbol: str | None = None
    symbol_id: int | None = None
    side: str
    order_type: str
    tif: str | None = None
    # Any: msgspec accepts str | Decimal | Quantity at runtime.
    qty: Any | None = None
    # BUY market-IOC and limit-IOC orders may instead specify a quote budget.
    # Decimal/str inputs use the hydrated catalog quote_quantity_scale.
    # Typed Quantity values must use QuantityDomain.ORDER_QUOTE and embed that
    # same catalog scale (Quantity.from_quote_scaled / from_quote_decimal).
    max_quote_debit: Any | None = None
    # SELL market-IOC and limit-IOC orders may instead specify a quote
    # proceeds target: the order sells until its proceeds before fees reach
    # it, never more. Same accepted types and quote scale as max_quote_debit.
    # Set exactly one of qty, max_quote_debit and quote_proceeds.
    quote_proceeds: Any | None = None
    price: Any | None = None
    # A public ID string, or the numeric ID as an int; 0 is refused.
    sub_account_id: str | int | None = None
    # Optional. Set a stable non-empty value so you can reconcile after an
    # ambiguous failure. Look up that id before creating again; a second
    # create with the same id is always a conflict if the first attempt admitted.
    client_order_id: str | None = None
    post_only: bool = False
    # Required RFC3339 UTC timestamp when tif="gtd"; rejected otherwise.
    # Maps to proto LimitGtd.expire_at (1 second–30 days after validation).
    expires_at: str | None = None
    # Friendly dict, proto-JSON, or AttachedRisk. Encoded in risk_policy_from_dict.
    attached_risk: Any | None = None
    # Market-order reference price. Rejected on limit orders. Omitted, the
    # server prices the order; a zero or negative one raises
    # PolyesterValidationError with code ERROR_CODE_BAD_PRICE before sending.
    market_client_ref_price: Any | None = None
    fee_asset: str | None = None
    # Market-IOC execution protection. Set at most one; both omitted keeps
    # pair defaults. Rejected on limit orders. ``max_slippage_bps`` is 1–10000.
    max_slippage_ticks: int | None = None
    max_slippage_bps: int | None = None
    # ``expire_taker``, ``expire_maker``, ``expire_both`` or ``decrement``;
    # omitted keeps the server default. The order's attached take-profit,
    # stop-loss and trailing stop exits use the same mode: they have none of
    # their own.
    self_trade_prevention_mode: str | None = None
    # Iceberg display quantity of a limit GTC or GTD order, in base units
    # (same accepted types and base scale as qty): the order book shows at
    # most this much of the order at a time. Positive; omit for a plain order.
    display_qty: Any | None = None
    # Static entry peg of a limit order: an OrderPeg or a dict with
    # ``reference`` and ``offset_increments``. The order still needs its price
    # (a BUY's cap, a SELL's floor). Not with market orders, quote sizing or
    # attached_risk.
    peg: Any | None = None
    # Lets the order be funded by borrowing when the free balance and the
    # account's own lent funds do not cover it; False never borrows. Needs the
    # TRADE_MARGIN action whatever funds the order, margin enabled for the
    # account and borrowing open for the asset. Refused, it is never placed as
    # a cash order instead. Not with attached_risk.
    allow_borrow: bool = False


class CreateOrderItem(TypedDict, total=False):
    """An ``orders.batch_create`` item as a dict: the fields of
    :class:`CreateOrderRequest` but ``sub_account_id``, since a batch has one
    scope, its own ``sub_account_id`` or ``account``. A type checker refuses
    any other key, as the client does at runtime."""

    symbol: str | None
    symbol_id: int | None
    side: Required[str]
    order_type: Required[str]
    tif: str | None
    qty: Any | None
    max_quote_debit: Any | None
    quote_proceeds: Any | None
    price: Any | None
    client_order_id: str | None
    post_only: bool
    expires_at: str | None
    attached_risk: Any | None
    market_client_ref_price: Any | None
    fee_asset: str | None
    max_slippage_ticks: int | None
    max_slippage_bps: int | None
    self_trade_prevention_mode: str | None
    display_qty: Any | None
    peg: OrderPeg | dict[str, Any] | None
    allow_borrow: bool


class CreateOrderParams(CreateOrderItem, total=False):
    """The keyword arguments of ``orders.create`` and ``orders.preview``:
    the fields of :class:`CreateOrderRequest`."""

    sub_account_id: str | int | None


__all__ = [
    "CreateOrderItem",
    "CreateOrderParams",
    "CreateOrderRequest",
    "CreateOrderResult",
    "OpenOrdersResult",
    "Order",
    "OrderbookData",
    "OrderbookLevel",
    "PairOrderLimits",
    "PriceBand",
    "SpotConfig",
]
