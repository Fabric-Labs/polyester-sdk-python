from __future__ import annotations

from datetime import datetime
from decimal import Decimal
from typing import Any

import msgspec

from polyester.codecs.scalars import format_qty_scaled, format_scaled, validate_protocol_scale
from polyester.models.order_key import OrderKey
from polyester.models.ratelimit import RateLimitDetail
from polyester.types.money import AssetAmount, Price, Quantity


class Order(msgspec.Struct, kw_only=True, omit_defaults=True):
    """Spot order snapshot.

    ``orig_qty`` is the current accepted total quantity and changes after a
    successful modify. ``cum_qty`` and ``avg_px`` are cumulative execution
    values across the lineage through the returned generation, not values
    limited to one physical order. ``leaves_qty`` is remaining working
    quantity. Retain the first submitted quantity separately if you need it.
    ``inherited_cum_qty`` is the part of ``cum_qty`` carried over from
    predecessors when a replacement was accepted; zero for an order never
    replaced.

    Exact execution totals, across the same lineage:

    - ``avg_price`` is the exact average execution price in quote units per
      base unit (``avg_price_e18``, 18 decimals, rounded half to even);
      ``None`` without fills. Prefer it to ``avg_px``, which is rounded down
      to 9 decimals.
    - ``cum_notional_scaled`` is the quote amount of the fills before fees,
      scaled by ``10^(9 + base_quantity_scale)``; ``"0"`` without fills.
      :meth:`cum_quote` returns it in quote units. Each fill settles its quote
      rounded down to 18 decimals, so it is exactly the settled quote when the
      pair's ``base_quantity_scale`` is at most 9; above that it can exceed
      the settled quote by less than 1e-18 per fill.
    - ``fee_total`` is the fee of those fills net of rebates, in
      ``fee_asset``. Order history reads and single-order reads with
      execution history carry it; open-order reads and stream updates leave it
      ``None``. It can trail the fills: it covers them all once
      ``fee_total.qty`` equals ``cum_qty``.

    :meth:`quote_used` and :meth:`quote_unspent` tell how much of a buy's
    quote amount (``submitted_max_quote_debit_scaled``) its fills used. A sell
    sized by a quote proceeds target (``submitted_quote_proceeds_scaled``)
    reads its proceeds before fees from ``cum_notional_scaled``
    (:meth:`cum_quote`): never above the target, and the target less it is what
    the order did not receive.

    An iceberg order shows ``display_qty`` (the display it was placed with)
    on the order book at a time; ``hidden_qty`` is the part of ``leaves_qty``
    the book does not show, so the book shows ``leaves_qty - hidden_qty``.
    Both are zero for a plain order, and ``hidden_qty`` is zero once the order
    has ended. Lowering an iceberg's quantity in place to its display or below
    keeps its queue priority and shows all of it (``hidden_qty`` zero). A
    replace keeps the display while the new quantity is above it; otherwise
    the new order is a plain limit order with ``display_qty`` zero, and it
    stays plain.

    A refused batch replacement carries no order terms. When a
    ``batch_replace`` item is admitted and then refused as it applies, the
    successor order it would have created never exists, but for 90 seconds
    from the batch's acceptance ``orders.get`` of that successor's ID answers
    it: ``status`` ``"rejected"`` with the refusal in ``reject_reason`` (for
    example ``"modify_apply_expired"``), ``batch_request_id`` set,
    ``version`` 1, ``created_ts_ns`` the batch's admission, no
    ``terminal_ts_ns``, and its own ``lineage`` at generation 1. Its
    ``symbol_id``, ``side``, ``order_type``, ``tif``,
    ``self_trade_prevention_mode`` and ``fee_asset`` are ``None``, and its
    quantities and prices are 0 placeholders that name no pair, so the
    catalogs give them no scale. Take its terms from the batch you sent.
    After the 90 seconds it is not found. Open orders, order history and the
    order streams always carry the terms.
    """

    order_id: str
    # The order's pair. ``None`` only for a refused batch replacement read
    # through ``orders.get`` (see above).
    symbol_id: int | None = None
    client_order_id: str = ""
    # ``buy`` or ``sell``. ``side``, ``order_type``, ``tif``,
    # ``self_trade_prevention_mode`` and ``fee_asset`` are ``None`` when the
    # server does not report them, as for a refused batch replacement.
    side: str | None = None
    status: str = ""
    order_type: str | None = None
    tif: str | None = None
    orig_qty: Quantity | None = None
    cum_qty: Quantity | None = None
    inherited_cum_qty: Quantity | None = None
    leaves_qty: Quantity | None = None
    # Iceberg display quantity, and the part of ``leaves_qty`` the order book
    # does not show; both zero for a plain order (base quantity, as
    # ``leaves_qty``).
    display_qty: Quantity | None = None
    hidden_qty: Quantity | None = None
    # Base quantity self-trade prevention in "decrement" mode removed from this
    # order (as ``orig_qty``); a replacement starts at zero under its new order
    # ID. None when the read does not carry it, as for orders recorded before
    # it was reported: unknown, never zero. A present zero removed nothing.
    stp_reduced_quantity: Quantity | None = None
    # A LIMIT order's limit price. A MARKET order's protection price: the worst
    # price it may fill at (a BUY at or below it, a SELL at or above it), its
    # reference price moved by its maximum slippage, or by the pair's default
    # market slippage, on the tick grid. Every market order has one, whatever
    # placed it: a direct market order, a stop-loss's, take-profit's, trailing
    # stop's or attached leg's market order, or a TWAP slice. A stop's or
    # trailing stop's market order takes the price that fired it as its
    # reference. Tell a market order from a limit order by ``order_type``, never
    # by a missing or zero price.
    price: Price | None = None
    avg_px: Price | None = None
    created_ts_ns: str = ""
    # When the order became terminal, in Unix nanoseconds (UTC) as a decimal
    # string; empty while it is open.
    terminal_ts_ns: str = ""
    version: int = 0
    post_only: bool = False
    # ``quote`` or ``base``; ``None`` when the server does not report it.
    fee_asset: str | None = None
    # ``expire_taker``, ``expire_maker``, ``expire_both`` or ``decrement``,
    # which the order's attached exits use too; ``None`` when unset. A mode
    # newer than this SDK reads as its number.
    self_trade_prevention_mode: str | None = None
    # A BUY's submitted all-in quote budget, scaled by the pair's quote
    # quantity scale; empty when the order was not sized that way.
    submitted_max_quote_debit_scaled: str = ""
    # A SELL's submitted quote proceeds target, scaled by the pair's quote
    # quantity scale; empty when the order was not sized that way.
    submitted_quote_proceeds_scaled: str = ""
    attached_risk: AttachedRisk | None = None
    lineage: OrderLineage | None = None
    # How the order was created; ``None`` when the server does not say.
    origin: OrderOrigin | None = None
    # The order list that placed the order and its role in it; ``None`` for
    # an order no list placed. Order history keeps it once the order ends.
    order_list: OrderListMembership | None = None
    # A MARKET order's slippage protection: the reference price it was
    # measured from, and its cap as a price distance or in basis points.
    # ``None`` or 0 when the order has none of that form.
    market_client_ref_price: Price | None = None
    market_max_slippage: Price | None = None
    market_max_slippage_bps: int = 0
    # RFC3339 UTC expiry for GTD orders; omitted for every other TIF.
    expire_at: str | None = None
    # Public ID of the batch replace that admitted the order, as
    # ``BatchReplaceResult.batch_request_id`` (pass it to
    # ``orders.get_batch_replace_status``); "" for every other origin.
    batch_request_id: str = ""
    # Why a ``rejected`` order was refused: the Orders API error code for the
    # same refusal, in lower case without its ``ERROR_CODE_`` prefix (for
    # example ``post_only_cross``). ``None`` for every other status. A code
    # this SDK does not know reads ``UNKNOWN_ERROR_CODE(n)``.
    reject_reason: str | None = None
    # Why a ``canceled`` order ended, in lower case without the
    # ``CANCEL_REASON_`` prefix (for example ``user_request``, ``replaced`` or
    # ``stp_decrement``). ``None`` for every other
    # status. A number this SDK does not know reads ``UNKNOWN_CANCEL_REASON(n)``.
    cancel_reason: str | None = None
    avg_price: Decimal | None = None
    cum_notional_scaled: str = "0"
    fee_total: OrderFeeTotal | None = None
    # The pair's quote quantity scale from the catalogs, attached when the
    # order was read with the catalogs loaded; ``None`` otherwise. The base
    # quantity scale is ``cum_qty.scale``.
    quote_quantity_scale: int | None = None

    def _base_scale(self, base_quantity_scale: int | None) -> int | None:
        if base_quantity_scale is not None:
            return base_quantity_scale
        return self.cum_qty.scale if self.cum_qty is not None else None

    def cum_quote(self, base_quantity_scale: int | None = None) -> Decimal:
        """The quote amount of the fills, before fees (REST ``cumQuote``).

        ``base_quantity_scale`` is the pair's base quantity scale
        (``CatalogManager.base_quantity_scale_for_symbol_id``); it defaults to
        ``cum_qty.scale``. Zero without fills, with no scale needed (an order
        read with ``hydrate_catalogs=False``). Exactly the settled quote when
        ``base_quantity_scale`` is at most 9; above that it can exceed the
        settled quote by less than 1e-18 per fill. ``base_quantity_scale``
        must be from 0 to 36.
        """
        notional = int(self.cum_notional_scaled or 0)
        return Decimal(format_scaled(notional, self._notional_scale(base_quantity_scale)))

    def _notional_scale(self, base_quantity_scale: int | None) -> int:
        """The scale of ``cum_notional_scaled``, ``9 + base_quantity_scale``.
        Without fills its zero needs none: with no scale known it is 0, where
        a filled order raises :class:`PolyesterValidationError`."""
        filled = self.cum_qty.scaled if self.cum_qty is not None else 0
        if (
            self._base_scale(base_quantity_scale) is None
            and filled == 0
            and int(self.cum_notional_scaled or 0) == 0
        ):
            return 0
        return 9 + self._require_base_scale(base_quantity_scale)

    def _require_base_scale(self, base_quantity_scale: int | None) -> int:
        scale = self._base_scale(base_quantity_scale)
        if scale is None:
            from polyester.errors import PolyesterValidationError

            raise PolyesterValidationError(
                "base_quantity_scale is required: pass the pair's base quantity scale"
            )
        return validate_protocol_scale(scale, field_name="base_quantity_scale")

    def _quote_used_pending(self, base_quantity_scale: int | None) -> bool:
        """Whether :meth:`quote_used` has no answer yet. Decided before any
        missing scale is demanded, though a scale passed is still checked."""
        if self._base_scale(base_quantity_scale) is not None:
            self._require_base_scale(base_quantity_scale)
        filled = self.cum_qty.scaled if self.cum_qty is not None else 0
        fee = self.fee_total
        if fee is None:
            # No fills, so no fee to wait for.
            return filled != 0 or int(self.cum_notional_scaled or 0) != 0
        if (fee.qty.scaled if fee.qty is not None else 0) != filled:
            return True
        return self.fee_asset not in ("base", "quote")

    def _quote_used_scaled(self, base_quantity_scale: int | None) -> tuple[int, int] | None:
        """``(amount, scale)`` of the quote the fills used, or ``None``."""
        if self._quote_used_pending(base_quantity_scale):
            return None
        notional = int(self.cum_notional_scaled or 0)
        notional_scale = self._notional_scale(base_quantity_scale)
        fee = self.fee_total
        if fee is None:
            return 0, notional_scale
        if self.fee_asset == "base":
            # The fee came out of the base received.
            return notional, notional_scale
        scale = max(notional_scale, 18)
        fee_amount = int(fee.amount_e18 or 0) * 10 ** (scale - 18)
        used = notional * 10 ** (scale - notional_scale)
        return (used - fee_amount if fee.is_rebate else used + fee_amount), scale

    def quote_used(self, base_quantity_scale: int | None = None) -> Decimal | None:
        """How much quote the order's fills used, fees included.

        ``cum_quote`` plus the quote fee (less a rebate) when ``fee_asset`` is
        ``quote``; ``cum_quote`` alone when the fee was taken from the base
        received. Zero without fills, with no scale needed, as for
        :meth:`cum_quote`. ``None`` until ``fee_total`` covers every fill
        (read the order again), and for an open-order read, which carries no
        fee total.
        Exact when the pair's ``base_quantity_scale`` is at most 9; above that
        it can exceed the settled debit by less than 1e-18 per fill (see
        :meth:`cum_quote`).
        """
        used = self._quote_used_scaled(base_quantity_scale)
        if used is None:
            return None
        return Decimal(format_scaled(used[0], used[1]))

    def quote_unspent(
        self,
        *,
        quote_quantity_scale: int | None = None,
        base_quantity_scale: int | None = None,
    ) -> Decimal | None:
        """The part of a buy's quote amount its fills did not use.

        ``submitted_max_quote_debit_scaled`` (at the pair's
        ``quote_quantity_scale``) less :meth:`quote_used`. ``None`` for an
        order not sized by a quote amount, or while ``quote_used`` is ``None``.
        ``quote_quantity_scale`` defaults to the scale the order was read
        with (:attr:`quote_quantity_scale`).
        """
        # An order not sized by a quote amount has none to leave unspent,
        # whatever scales are known.
        if not self.submitted_max_quote_debit_scaled:
            return None
        if quote_quantity_scale is None:
            quote_quantity_scale = self.quote_quantity_scale
        if quote_quantity_scale is not None:
            validate_protocol_scale(quote_quantity_scale, field_name="quote_quantity_scale")
        if self._quote_used_pending(base_quantity_scale):
            return None
        if quote_quantity_scale is None:
            from polyester.errors import PolyesterValidationError

            raise PolyesterValidationError(
                "quote_quantity_scale is required: pass the pair's quote quantity scale"
            )
        used = self._quote_used_scaled(base_quantity_scale)
        if used is None:
            return None
        scale = max(used[1], quote_quantity_scale)
        budget = int(self.submitted_max_quote_debit_scaled) * 10 ** (scale - quote_quantity_scale)
        spent = used[0] * 10 ** (scale - used[1])
        return Decimal(format_scaled(budget - spent, scale))


class OrderFeeTotal(msgspec.Struct, kw_only=True, omit_defaults=True):
    """Total fee of an order's fills, net of rebates, in the order's ``fee_asset``.

    ``amount_e18`` is the exact amount scaled by 1e18 (as ``fee_amount_e18`` on
    a trade); ``amount`` is the same in asset units. ``is_rebate`` is true when
    rebates exceeded fees, so the amount was credited. ``qty`` is the executed
    quantity of the fills it covers.
    """

    amount_e18: str = "0"
    is_rebate: bool = False
    qty: Quantity | None = None

    @property
    def amount(self) -> Decimal:
        return Decimal(format_qty_scaled(int(self.amount_e18 or 0), 18))


class OrderLineage(msgspec.Struct, kw_only=True, omit_defaults=True):
    """Stable replacement-chain identity for an order or execution.

    ``id`` is the first generation's public order ID and stays stable across
    accepted replacements. ``generation`` is one-based and identifies the
    accepted replacement generation, not per-order state ``version``.
    """

    id: str = ""
    generation: int = 0


class OrderListMembership(msgspec.Struct, kw_only=True, omit_defaults=True):
    """The order list that placed an order.

    ``order_list_id`` is the list's public ID, as ``orders.get_order_list``
    takes it. ``role`` is ``working`` for the list's working limit or
    ``pending`` for its second limit, placed once the working one settles (a
    role newer than this SDK reads as its number).
    """

    order_list_id: str = ""
    role: str = ""


class OrderOrigin(msgspec.Struct, kw_only=True, omit_defaults=True):
    """How an order was created.

    ``scope`` is ``direct``, ``attached_risk``, ``standalone_trigger``,
    ``system`` or ``swap`` (a scope newer than this SDK reads as its number:
    treat it as an order the user did not place by hand).
    ``trigger_type`` names the trigger strategy that placed the order
    (``stop_loss``, ``take_profit``, ``trailing_stop``, ``twap``, ``ladder``
    or ``pov``) and is empty for a direct order. ``trigger_id`` is that
    trigger, ``parent_order_id`` the parent order of an attached-risk child,
    and ``child_seq`` the child's sequence number in a multi-child strategy
    such as a TWAP; each is empty or 0 when it does not apply. Join a
    trigger's child to its trigger with ``trigger_id`` and ``child_seq``: the
    child's client order ID (``trg:<n>:<child_seq>``) is an opaque name whose
    middle part is not the trigger ID.

    ``swap_id`` names the Swap a ``swap`` order was placed for (every leg of
    a routed Swap and every slice of a TWAP Swap), the ID the Swap's own
    reads take, from the order's first, pending version on; "" for any other
    scope. Such an order has no trigger, parent or child sequence: show it
    under its Swap rather than as an order the user placed. Orders placed
    before Swaps were named keep their earlier origin.
    """

    scope: str = ""
    trigger_type: str = ""
    trigger_id: str = ""
    parent_order_id: str = ""
    child_seq: int = 0
    swap_id: str = ""


class OrderTransfer(msgspec.Struct, kw_only=True, omit_defaults=True):
    """Settlement leg linked to a match on an order or user-trades page.

    Identify a match by ``(symbol_id, match_id)``. ``tx_id`` is the ledger
    ``transfer_id``: join a leg to ``transfers.list`` and ``transfers.subscribe``
    on ``OrderTransfer.tx_id`` = ``LedgerTransfer.transfer_id``. A leg is
    identified by ``(tx_id, account_code, is_debit)``: deduplicate settlement
    legs that several pages repeat by that key.
    """

    match_id: str = ""
    symbol_id: int = 0
    asset_id: int = 0
    amount_e18: str = "0"
    is_debit: bool = False
    transfer_code: int = 0
    account_code: int = 0
    ts_ns: str = ""
    tx_id: str = ""


class AttachedRiskLegState(msgspec.Struct, kw_only=True, omit_defaults=True):
    """Runtime state for one attached take-profit, stop-loss, or trailing leg.

    ``status`` is ``"created"`` while the parent order has no executable
    settled exposure, and ``"running"`` once settled fills move it there, even
    if no full quantity step remains; the leg can fire only while a full
    quantity step is available, and stays ``"running"`` when it fires, with its
    child order in ``child_order_id``. An attached leg never shows ``"armed"``.
    """

    status: str = ""
    armed_ts_ns: str = ""
    terminal_ts_ns: str = ""
    trigger_id: str = ""
    child_order_id: str = ""


class RiskLeg(msgspec.Struct, kw_only=True, omit_defaults=True):
    trigger_price: Price | None = None
    trigger_price_source: str = ""
    order_type: str = ""
    limit_price: Price | None = None
    state: AttachedRiskLegState | None = None


class TrailingStop(msgspec.Struct, kw_only=True, omit_defaults=True):
    """Attached trailing-stop projection.

    Create/modify dicts must supply a positive ``trailing_distance_ticks`` or
    ``trailing_distance_bps`` (and positive slippage when set).
    ``distance_ticks`` (``trailing_distance_ticks`` in a dict) is a price delta in
    1e-9 quote-unit ticks, the scale of every price tick: ``500_000_000`` is 0.5
    quote units, not 500 million of the pair's tick size.
    ``trigger_price_source`` is ``last``, ``index`` or ``mark``; unset on a
    write means the last trade price. ``order_type`` is rejected if supplied
    under ``attached_risk.trailing_stop``.

    ``limit_price`` is the most the exit pays per unit when the trailing stop
    buys back: required when the order sells, unset when it buys, and at least
    ``activation_price`` when both are set. Order reads return it as the server
    sends it, and ``None`` when it sends none, as for an order that buys. When
    a trailing stop with a ``limit_price`` fires, its child is a limit IOC order
    at that price (lower when a slippage cap sets it below): it fills what it
    can at or below the limit and the rest is canceled, not left resting.
    Without one the child is a market order.
    """

    distance_ticks: int = 0
    distance_bps: int = 0
    max_slippage_ticks: int = 0
    max_slippage_bps: int = 0
    activation_price: Price | None = None
    limit_price: Price | None = None
    trigger_price_source: str = ""
    order_type: str = ""
    state: AttachedRiskLegState | None = None


class OrderPeg(msgspec.Struct, kw_only=True, omit_defaults=True):
    """A static entry peg: a limit order's price, chosen once at entry.

    ``reference`` is ``"best_bid"`` or ``"best_ask"`` (any case): the highest
    live bid or lowest live ask when the order arrives. ``offset_increments``
    is a signed count of the pair's price increments (its tick size) added to
    that reference: on a pair whose price increment is 0.01, ``-2`` prices the
    order 0.02 below it. It is not a count of 1e-9 price ticks, as
    ``trailing_distance_ticks`` is, and it does not select occupied book
    levels. The price never follows later book changes.

    The limit order still needs its ``price``: a BUY's cap or a SELL's floor.
    A derived price beyond it is refused ``PEG_LIMIT_VIOLATION``, an empty
    reference side ``PEG_REFERENCE_UNAVAILABLE``, and unsupported terms
    ``INVALID_PEG``.
    """

    reference: str
    offset_increments: int = 0


class AttachedRisk(msgspec.Struct, kw_only=True, omit_defaults=True):
    take_profit: RiskLeg | None = None
    stop_loss: RiskLeg | None = None
    trailing_stop: TrailingStop | None = None
    oco: bool = False


class OrdersList(msgspec.Struct, kw_only=True, omit_defaults=True):
    orders: list[Order]
    next_page_token: str = ""


class OrderMutationResult(msgspec.Struct, kw_only=True, omit_defaults=True):
    status: str
    order_id: str = ""
    client_order_id: str = ""
    resolved_base_qty_scaled: str = ""
    resolved_base_qty: Quantity | None = None
    # The create's quote sizing echoed back, scaled by the pair's quote
    # quantity scale: a BUY's all-in budget or a SELL's proceeds target.
    # Empty when the order was not sized that way.
    submitted_max_quote_debit_scaled: str = ""
    submitted_quote_proceeds_scaled: str = ""
    # Trigger IDs of the attached-risk legs this order configured; empty for a
    # leg the order does not have.
    take_profit_trigger_id: str = ""
    stop_loss_trigger_id: str = ""
    trailing_stop_trigger_id: str = ""
    # When a create's admission completed, in nanoseconds since the Unix
    # epoch; None when the server sent no time, and on a cancel.
    accepted_ts_ns: int | None = None
    # What the request would do, when it was sent with ``dry_run=True``;
    # the other fields are then empty. ``None`` for every other request.
    dry_run_result: DryRunResult | None = None


class OrderFieldViolation(msgspec.Struct, kw_only=True, omit_defaults=True):
    field_path: str = ""
    rule_id: str = ""
    message: str = ""


class OrderErrorDetail(msgspec.Struct, kw_only=True, omit_defaults=True):
    """Why an order would be refused (``PreviewOrderResult.rejection``).

    ``code`` names the refusal as ``PolyesterApiError.code`` and every other
    order path do: the full ``orders.v1.ErrorCode`` name
    (``"ERROR_CODE_MIN_QTY"``), or ``UNKNOWN_ERROR_CODE(n)`` for a number this
    SDK does not know.

    ``price_band_limit`` is set only on a preview refused with ``code``
    ``"ERROR_CODE_PRICE_BAND_VIOLATION"``: the band limit the order's limit price
    is past, the highest admitted price for a buy and the lowest for a sell,
    as the market last published its band. ``None`` otherwise.
    """

    code: str = ""
    violations: list[OrderFieldViolation] = []
    rate_limit: RateLimitDetail | None = None
    price_band_limit: Price | None = None


class DryRunHold(msgspec.Struct, kw_only=True, omit_defaults=True):
    """What a submit would take from and give back to one asset's free
    balance. Amounts are decimal strings in asset units.

    ``reserve`` is taken when the submit is accepted (and when the change
    applies, if it then takes more than it gives back); ``fee_reserve`` is
    the part of it held for the most fee the order can pay. ``release`` is
    given back when the change applies, net of what it then takes;
    ``fee_release`` is the part of it held for fees.
    """

    asset_id: int
    reserve: str = "0"
    fee_reserve: str = "0"
    release: str = "0"
    fee_release: str = "0"


class DryRunOrderEffect(msgspec.Struct, kw_only=True, omit_defaults=True):
    """What a submit would do to an order: ``amended`` (in place, keeping its
    queue priority), ``replaced`` (by a new order under a new ID),
    ``canceled``, or ``ends_at_filled_quantity`` (a new total at or below the
    filled quantity ends it with no replacement)."""

    order_id: str
    effect: str = ""


class DryRunTriggerEffect(msgspec.Struct, kw_only=True, omit_defaults=True):
    """What a submit would do to a trigger or an attached leg.

    ``effect`` is ``ends``, ``moves_to_replacement`` (keeps its ID and moves
    to the replacement order, its pause state included), ``replaced`` (a new
    leg under a new ID takes its place, never paused), ``kept``, ``changed``,
    ``paused``, ``resumed``, ``installed`` (new: ``trigger_id`` is "" and
    ``replaces_trigger_id`` names the leg it replaces, if any) or
    ``ends_below_minimum`` (the order's filled quantity is too small for this
    exit to place an order: once the fill has settled the exit ends failed,
    and what was filled is left without it). Read an effect this SDK does not
    name as "cannot preview", never as "no effect". ``leg`` is
    ``stop_loss``, ``take_profit`` or ``trailing_stop``, and "" for a
    standalone trigger. ``if_unfilled`` is true when the effect happens only
    if the order is still unfilled when the submit applies. ``pause_kept`` is
    true when the leg keeps its pause state.

    ``trigger_price`` and ``self_trade_prevention_mode`` are the terms a
    ``resumed`` trigger resumes with, and unset for any other effect: the
    trigger price of a stop-loss or take-profit (``None`` for a trailing stop,
    whose trigger price follows the market), and the mode of the order the
    trigger places (``expire_taker``, ``expire_maker``, ``expire_both`` or
    ``decrement``).
    """

    trigger_id: str = ""
    effect: str = ""
    leg: str = ""
    if_unfilled: bool = False
    pause_kept: bool = False
    replaces_trigger_id: str = ""
    trigger_price: Price | None = None
    self_trade_prevention_mode: str = ""


class DryRunUnplacedLeg(msgspec.Struct, kw_only=True, omit_defaults=True):
    """An attached leg the request declares that a submit would never place:
    ``leg`` (``stop_loss``, ``take_profit`` or ``trailing_stop``) and
    ``code``, the error code a submit refusing it returns
    (``ERROR_CODE_...``)."""

    leg: str = ""
    code: str = ""


class MarketCheck(msgspec.Struct, kw_only=True, omit_defaults=True):
    """A check against a recently published market price, or of a trigger's
    state.

    ``kind`` is ``price_band``, ``post_only_cross``, ``peg_price``,
    ``fok_visible_liquidity``, ``trigger_state`` or ``trailing_exit_bid``.
    ``result`` is ``passed``, ``refused`` (a submit would be refused unless
    the market moves), ``not_checked`` (no recent price, nothing checked) or
    ``at_risk`` (advisory: a submit may still be refused). ``price`` is the
    price the check used and ``observed_at_ms`` when it was published, in
    Unix milliseconds; both unset for ``not_checked``. The exchange decides
    again when a submit arrives.
    """

    kind: str = ""
    result: str = ""
    price: Price | None = None
    observed_at_ms: int | None = None


class DryRunResult(msgspec.Struct, kw_only=True, omit_defaults=True):
    """What a request sent with ``dry_run=True`` would do now. Nothing is
    changed, reserved or claimed, the request's ``request_id`` included.

    ``admissible`` is true when a submit at ``evaluated_at_ms`` would pass
    every check reported here (a ``not_checked`` or ``at_risk`` market check
    does not make it false); otherwise ``rejection`` is the refusal a submit
    would get, with the same code. ``holds`` lists, per asset, what a submit
    would take from and give back to the free balance (empty when not
    admissible). ``orders``, ``triggers`` and ``ended_order_list_ids`` are
    what it would amend, replace, end, move, keep, change, pause, resume or
    install; ``unplaced_legs`` the declared attached legs it would never
    place; ``market_checks`` the price and trigger state checks, in the order
    a submit meets them. ``replays_earlier_request`` is true when
    ``request_id`` names an earlier request, whose result a submit would
    return, changing nothing. ``modify_action`` is ``amended`` or
    ``replaced`` for an admissible modification, "" otherwise.
    """

    admissible: bool = False
    rejection: OrderErrorDetail | None = None
    evaluated_at_ms: int = 0
    holds: list[DryRunHold] = []
    orders: list[DryRunOrderEffect] = []
    triggers: list[DryRunTriggerEffect] = []
    ended_order_list_ids: list[str] = []
    unplaced_legs: list[DryRunUnplacedLeg] = []
    market_checks: list[MarketCheck] = []
    replays_earlier_request: bool = False
    modify_action: str = ""


class PreviewOrderResult(msgspec.Struct, kw_only=True, omit_defaults=True):
    admissible: bool | None = None
    rejection: OrderErrorDetail | None = None
    resolved_base_qty_scaled: str = ""
    resolved_base_qty: Quantity | None = None
    # Protective execution boundary (not expected fill price).
    protected_price_bound: Price | None = None
    evaluated_at_ms: int = 0


class GetOrderResult(msgspec.Struct, kw_only=True, omit_defaults=True):
    order: Order | None = None
    trades: list[UserTrade] = []
    transfers: list[OrderTransfer] = []
    next_page_token: str = ""
    # True when the order's trades across every page add up to its filled
    # quantity; false while a recent execution is still being recorded.
    executions_complete: bool = False


class UserTrade(msgspec.Struct, kw_only=True, omit_defaults=True):
    symbol_id: int
    match_id: str = ""
    order_id: str = ""
    side: str = ""
    # The order's role in the fill: ``"maker"`` (it rested), ``"taker"`` (it
    # took resting liquidity) or ``"auction"`` (a call auction, where neither
    # side took liquidity; the fill keeps its own side and ``match_id``, which
    # the auction's public print covers). A role newer than this SDK reads as
    # its number.
    liquidity: str = ""
    price: Price | None = None
    qty: Quantity | None = None
    fee_amount_e18: str = "0"
    fee_asset: str = ""
    referral_share_amount_e18: str = "0"
    ts_ns: str = ""
    # True when fee_amount_e18 is a rebate credit instead of a fee debit.
    # Proto3 omits false, so sparse wire encoding only sets this for rebates.
    fee_is_rebate: bool = False
    lineage: OrderLineage | None = None
    # Public account ID of the main account of the integrator the order was
    # placed for; "" when the order names none.
    integrator_id: str = ""
    # Exact integrator fee magnitude in fixed 18-decimal units of fee_asset,
    # charged on top of fee_amount_e18 and never part of it; "0" without an
    # integrator.
    integrator_fee_amount_e18: str = "0"

    @property
    def signed_fee(self) -> Decimal:
        """The fill's trading fee in whole units of ``fee_asset``, exact: all
        128 bits and 18 decimals of ``fee_amount_e18``, positive for a charge
        and negative for a rebate (``fee_is_rebate``). Zero when the fill paid
        no fee and earned no rebate. The integrator fee is never part of it,
        see :attr:`integrator_fee`."""
        magnitude = format_qty_scaled(int(self.fee_amount_e18 or 0), 18)
        rebate = self.fee_is_rebate and magnitude != "0"
        return Decimal(f"-{magnitude}" if rebate else magnitude)

    @property
    def integrator_fee(self) -> Decimal:
        """The fill's integrator fee in whole units of ``fee_asset``, exact and
        never negative: ``integrator_fee_amount_e18``, charged on top of
        :attr:`signed_fee`. Zero when the order names no integrator."""
        return Decimal(format_qty_scaled(int(self.integrator_fee_amount_e18 or 0), 18))


class UserTradesList(msgspec.Struct, kw_only=True, omit_defaults=True):
    trades: list[UserTrade]
    transfers: list[OrderTransfer] = []
    next_page_token: str = ""


class AssetBalance(msgspec.Struct, kw_only=True, omit_defaults=True):
    """One asset's balances, exact integers at the 18-decimal ledger scale.

    ``trading``, ``reserved`` and ``available`` are the Trading values;
    ``funding`` and ``funding_revision`` the Funding ones. A Funding value is
    newer than another of the same asset when its ``funding_revision`` is
    higher. Trading values are ordered by the position of the read or update
    that carries them (``trading_epoch``, ``trading_sequence``), not per asset.
    """

    asset_id: int
    trading: str = "0"
    funding: str = "0"
    reserved: str = "0"
    available: str = "0"
    funding_revision: int = 0


class BalancesList(msgspec.Struct, kw_only=True, omit_defaults=True):
    """``balances.list``: every asset's balances, and the position the Trading
    values are at.

    The Trading values of every asset are one cut, taken at
    ``(trading_epoch, trading_sequence)``: apply the balance stream's Trading
    updates of that epoch from ``trading_sequence + 1`` on. Compare
    ``trading_epoch`` only for equality; it is an opaque number that changes
    when the numbering restarts. Every Trading transfer of the account with a
    ``ts_ns`` at or below ``trading_applied_through_ts_ns`` is applied in
    these balances. The three are 0 from a server that predates them.
    """

    balances: list[AssetBalance]
    trading_epoch: int = 0
    trading_sequence: int = 0
    trading_applied_through_ts_ns: int = 0


class ZipperReasonDetails(msgspec.Struct, kw_only=True, omit_defaults=True):
    """The bridge's reason on a lifecycle flow, as the server sent it.

    ``code`` is the bridge's code (0 when it gave none), ``reason_id`` a stable
    identifier to localize, and ``message`` English text to show. Prefer
    ``reason_id`` or ``message`` over text keyed by ``code``: a withdrawal
    whose execution failed (lifecycle reason
    ``zipper_withdraw_execution_failed``) reads ``reason_id``
    ``withdrawal.execution_failed.under_review`` whatever its code, and its
    ``message`` says it is under review by the bridge operator and its funds
    were not returned to the account. It is not a refund, and the user may
    have received the funds on the destination chain.
    """

    code: int = 0
    reason_id: str = ""
    message: str = ""


class LifecycleFlowSummary(msgspec.Struct, kw_only=True, omit_defaults=True):
    intent_id: str
    flow_kind: str = ""
    latest_step: str = ""
    is_open: bool = False
    is_terminal: bool = False
    # The account the flow belongs to, by its public identity on Polyester
    # Chain: its smart account address.
    smart_account_address: str = ""
    # Why the flow ended or stalled, as a lowercase label such as
    # "zipper_validation_rejected"; "unspecified" when there is none. One
    # completed flow carries a reason too: "zipper_deposit_delivered_to_wallet",
    # a deposit delivered as zTokens to the account's own Polyester Chain
    # wallet (``smart_account_address``) instead of its Funding or Trading
    # balance, which was not credited. It is a completed outcome, not a
    # failure. A reason newer than this SDK reads "unknown_reason_<n>".
    lifecycle_reason: str = "unspecified"
    zipper_reason: ZipperReasonDetails | None = None
    # True when an open flow has made no progress for well beyond its expected
    # step time. Always false for terminal flows and transaction lookups.
    is_delayed: bool = False
    # How the selected account takes part in the flow, on a row of a list_flows
    # that selects an account, of list_account_flows and of get_account_flow:
    # "owner" (its deposit, withdrawal or a transfer it sent, including a move
    # between its own balances) or "recipient" (a transfer another account sent
    # to it). "unspecified" on an unscoped list, get_flow and a realtime
    # update; empty on a transaction lookup.
    participation: str = ""
    # For a transfer, the counterparty is destination_address when the account
    # sent it and source_address when it received it.
    source_address: str = ""
    destination_address: str = ""
    # The flow's asset: the chain-specific asset mapping (zToken) row, and the
    # unified asset Funding, Trading and the other balances count it in. 0 when
    # the server sends none.
    zipped_asset_id: int = 0
    unified_asset_id: int = 0
    # The Polyester Chain the flow belongs to; 0 when it is not known.
    polyester_chain_id: int = 0
    # The flow's gross principal, exact, at the 18-decimal ledger scale
    # (domain ``ledger_e18``) in units of ``unified_asset_id``; never a float.
    # It does not include the request fee (``request_fee``). A deposit keeps
    # its deposited amount after Zipper returned it or transferred it out,
    # which is not the amount Zipper paid. None when the server sends none.
    amount: AssetAmount | None = None
    # The request's fee when one applies and is visible for the current step;
    # None otherwise. Transaction lookups do not carry it.
    request_fee: LifecycleRequestFee | None = None
    # The first observed source transaction of the flow; for a transfer
    # between Trading accounts, the Polyester Chain transaction that records
    # the settled transfer. Empty until it is observed.
    source_tx_hash: str = ""
    # Tells apart the flows of one transaction: the leg index of a batched
    # source-chain deposit, or the log (or equivalent) index of an on-chain
    # fact. 0 when none is available, which is also a first leg's index.
    tx_occurrence_index: int = 0
    # The latest transaction behind the current visible state. Opaque: a chain
    # transaction hash or another reference, such as a decimal ID, depending
    # on the step. Empty when there is none.
    latest_tx_ref: str = ""
    # The Zipper request behind a deposit or withdrawal, to cross-reference
    # the flow with it: an unsigned base-10 integer as text, kept as text so
    # it stays exact ("0" is request zero). None before the request is
    # observed and for a flow without a Zipper request. Every flow read
    # carries it, transaction lookups and flow updates included.
    zipper_request_id: str | None = None
    # The product domains where the whole flow starts and where it ends or
    # currently settles, for route labels such as Funding to Trading:
    # "external_chain", "zipper", "funding", "trading" or "lending";
    # "unspecified" when the server sends none, and "unknown_domain_<n>" for a
    # domain newer than this SDK.
    source_domain: str = "unspecified"
    destination_domain: str = "unspecified"
    # The flow's first observed business time and the summary's last update,
    # as aware UTC datetimes; None when the server sends none. Transaction
    # lookups carry neither.
    started_at: datetime | None = None
    updated_at: datetime | None = None
    # When the flow reached its final state; None while it is open.
    # Transaction lookups do not carry it.
    terminal_at: datetime | None = None
    # The time lists order flows by; None when the server sends none.
    last_activity_at: datetime | None = None
    # When the flow is expected to complete; None when the server sends none,
    # as transaction lookups do.
    #
    # The contract sends no estimate (None here) while ``is_delayed`` is true,
    # because no reliable one exists then.
    #
    # The contract does not say what a terminal flow carries here. Devnet
    # sends the flow's terminal time, the same as ``terminal_at``, but do not
    # rely on that: read ``terminal_at`` for when a flow ended.
    estimated_completion_at: datetime | None = None
    # The one-based position of ``latest_step`` in ``progress_timeline``; 0
    # when the server sends none.
    current_step_sequence: int = 0
    # The current step's progress while the flow is open; None when the server
    # sends none. On a flow that is no longer open it may be present with
    # every field zero. Transaction lookups do not carry it.
    current_progress: LifecycleFlowProgress | None = None
    # The flow's expected steps in order, for a progress bar. Its current step
    # may be derived ahead of the latest step actually observed. Empty when
    # the server sends none, as transaction lookups do.
    progress_timeline: list[LifecycleFlowTimelineItem] = []


class LifecycleRequestFee(msgspec.Struct, kw_only=True, omit_defaults=True):
    """The fee a lifecycle flow's request pays, apart from the flow's gross
    ``amount``.

    ``zipped_asset_id`` and ``unified_asset_id`` name the fee asset, as on
    :class:`LifecycleFlowSummary`. ``amount`` is the fee, exact, at the
    18-decimal ledger scale in units of the fee asset; None when the server
    sends none. ``recipient_address`` receives the fee once it settles on
    chain; empty before. ``status`` is ``"locked"`` (the request locked the fee
    when it was created), ``"settled"`` (the request completed far enough for
    the fee to settle) or ``"kept"`` (the request did not complete and the fee
    was charged anyway: Zipper does not refund a withdrawal's fee when it
    rejects the withdrawal or its execution fails); ``"unspecified"`` when the
    server sends none, and ``"unknown_fee_status_<n>"`` for a status newer than
    this SDK.
    """

    zipped_asset_id: int = 0
    unified_asset_id: int = 0
    amount: AssetAmount | None = None
    recipient_address: str = ""
    status: str = "unspecified"


class LifecycleFlowProgress(msgspec.Struct, kw_only=True, omit_defaults=True):
    """The progress of an open lifecycle flow's current step.

    ``current_step_started_at`` is when the current step started (aware UTC;
    None when the server sends none), and ``current_step_expected_duration_ms``
    how long it is expected to take, in milliseconds. The counts are 0 when
    they do not apply to the step: confirmations to a step waiting on
    source-chain confirmations, approvals and rejections to a validation step.
    ``validator_count`` is the validator set's size, ``required_approvals`` the
    approvals the step needs and ``required_rejections`` the rejections that
    would fail it.
    """

    current_step_started_at: datetime | None = None
    current_step_expected_duration_ms: int = 0
    current_confirmations: int = 0
    required_confirmations: int = 0
    approve_count: int = 0
    reject_count: int = 0
    validator_count: int = 0
    required_approvals: int = 0
    required_rejections: int = 0


class LifecycleFlowTimelineItem(msgspec.Struct, kw_only=True, omit_defaults=True):
    """One step of a lifecycle flow's progress timeline.

    ``sequence`` is the step's one-based position in the timeline, and
    ``step`` names the step as :attr:`LifecycleFlowSummary.latest_step` does.
    ``status`` is ``"completed"`` (observed, or behind the current step),
    ``"current"`` or ``"planned"`` (expected, not observed yet);
    ``"unspecified"`` when the server sends none, and
    ``"unknown_timeline_status_<n>"`` for a status newer than this SDK.
    ``expected_duration_ms`` is how long the step is expected to take, in
    milliseconds, from recent timing of the same kind of flow; 0 when there is
    no estimate.
    """

    sequence: int = 0
    step: str = "unspecified"
    status: str = "unspecified"
    expected_duration_ms: int = 0


class LifecycleFlowStepActivity(msgspec.Struct, kw_only=True, omit_defaults=True):
    """One activity under an observed lifecycle step: the on-chain or ledger
    evidence that advanced it, such as one validator's vote or one credit.

    ``sequence`` is the activity's one-based position within its step; it
    starts again at 1 in each step.
    ``tx_ref`` is its transaction reference, opaque as
    :attr:`LifecycleFlowStep.milestone_tx_ref` is, and ``tx_chain_id`` the
    chain that holds it, as :attr:`LifecycleFlowStep.milestone_tx_chain_id`
    names one (0 when ``tx_ref`` is empty or not a chain transaction).
    ``occurred_at`` is when it happened (aware UTC; None when the server sends
    none). ``lifecycle_source`` names what observed it, as
    :attr:`LifecycleFlowStep.lifecycle_source` does, and ``lifecycle_reason``
    and ``zipper_reason`` read as on :class:`LifecycleFlowSummary`. The counts
    read as on :class:`LifecycleFlowStep`. ``kind`` groups it for display:
    ``"minted"`` (the zToken was minted on Polyester Chain), ``"funding"`` or
    ``"trading"`` (that balance was credited); ``"unspecified"`` when the
    server sends none, and ``"unknown_activity_kind_<n>"`` for a kind newer
    than this SDK. ``amount`` is the amount the movement posted, exact, at the
    18-decimal ledger scale in units of its step's ``unified_asset_id``; it
    may be net of a fee, and is None when the server sends none.
    ``ledger_transfer_id`` is the ledger transfer of a ledger settlement, as
    ``transfers.list`` and :attr:`LedgerTransfer.transfer_id` name it, its
    public ID (``xfr_`` and base58); empty for other activities.
    """

    sequence: int = 0
    tx_ref: str = ""
    tx_chain_id: int = 0
    occurred_at: datetime | None = None
    lifecycle_source: str = "unspecified"
    lifecycle_reason: str = "unspecified"
    zipper_reason: ZipperReasonDetails | None = None
    current_confirmations: int = 0
    required_confirmations: int = 0
    approve_count: int = 0
    reject_count: int = 0
    validator_count: int = 0
    kind: str = "unspecified"
    required_approvals: int = 0
    required_rejections: int = 0
    amount: AssetAmount | None = None
    ledger_transfer_id: str = ""


class LifecycleFlowStep(msgspec.Struct, kw_only=True, omit_defaults=True):
    """One step a lifecycle flow was observed to take, as a flow detail read
    returns it in :attr:`LifecycleFlowDetail.observed_steps`.

    ``sequence`` is its one-based position among the observed steps, and
    ``step`` names it as :attr:`LifecycleFlowSummary.latest_step` does.
    ``zipped_asset_id``, ``unified_asset_id`` and ``polyester_chain_id`` read
    as on :class:`LifecycleFlowSummary`. ``amount`` is the amount the step
    represents, exact, at the 18-decimal ledger scale in units of
    ``unified_asset_id``; a step after the fee was taken may carry the net
    amount, and the step that pays out a deposit Zipper's compliance screening
    rejected carries none (None), because Zipper does not report what it paid.
    ``request_fee`` is the request's fee when one applies to the step.

    ``milestone_tx_ref`` is the transaction most relevant to the step, opaque:
    a chain transaction hash or another reference, such as a ledger transfer's
    decimal ID. ``milestone_tx_chain_id`` is the chain that holds it, as the
    ``chain_id`` of a chain ``zipper.get_deposit_withdraw_config`` returns (link it with that
    chain's explorer); 0 when it is empty or not a chain transaction.

    ``lifecycle_source`` names what observed the step: ``"relayer"``,
    ``"polyester_chain"``, ``"executor"``, ``"ledger"`` or ``"lifecycle"``;
    ``"unspecified"`` when the server sends none, and
    ``"unknown_source_<n>"`` for a source newer than this SDK.
    ``lifecycle_reason`` and ``zipper_reason`` say why a step failed, was
    dropped or is otherwise notable, as on :class:`LifecycleFlowSummary`.

    The counts are 0 where they do not apply, as on
    :class:`LifecycleFlowProgress`: source-chain confirmations, and the
    validation step's votes, validator set size and the approvals and
    rejections that decide it. ``occurred_at`` is when the step happened
    (aware UTC; None when the server sends none), and
    ``block_time_moving_average_ms`` the source chain's recent average block
    time in milliseconds (0 when not known). ``activities`` are the
    evidence under the step, in order.

    ``refund_address`` is set only on the ``"refunded"`` step of a
    withdrawal: Zipper rejected it and returned ``amount``, net of the request
    fee it kept, as zTokens to this Polyester Chain smart account, which sent
    it. The zTokens stay there; nothing moves them back to Funding or Trading.
    """

    sequence: int = 0
    step: str = "unspecified"
    zipped_asset_id: int = 0
    unified_asset_id: int = 0
    polyester_chain_id: int = 0
    amount: AssetAmount | None = None
    request_fee: LifecycleRequestFee | None = None
    milestone_tx_ref: str = ""
    milestone_tx_chain_id: int = 0
    lifecycle_source: str = "unspecified"
    lifecycle_reason: str = "unspecified"
    zipper_reason: ZipperReasonDetails | None = None
    current_confirmations: int = 0
    required_confirmations: int = 0
    approve_count: int = 0
    reject_count: int = 0
    validator_count: int = 0
    required_approvals: int = 0
    required_rejections: int = 0
    occurred_at: datetime | None = None
    block_time_moving_average_ms: int = 0
    activities: list[LifecycleFlowStepActivity] = []
    refund_address: str = ""


class LifecycleFlowDetail(LifecycleFlowSummary, kw_only=True, omit_defaults=True):
    """A lifecycle flow as ``lifecycle.get_flow``, ``get_account_flow`` and
    the flow detail stream return it: its summary (every
    :class:`LifecycleFlowSummary` field) and ``observed_steps``, the steps the
    flow was observed to take, ordered by ``sequence``. An open flow's
    ``latest_step`` may be ahead of its last observed step;
    ``progress_timeline`` is the expected path, and the observed steps what
    happened, with their amounts, fees, transactions and activities."""

    observed_steps: list[LifecycleFlowStep] = []


class LifecycleFlowsList(msgspec.Struct, kw_only=True, omit_defaults=True):
    flows: list[LifecycleFlowSummary]
    next_page_token: str = ""


class ModifyOrderResult(msgspec.Struct, kw_only=True, omit_defaults=True):
    action_taken: str = ""
    old_order_id: str = ""
    final_order_id: str = ""
    # A rejected modification's refusal, named as every order path names one:
    # the full ``ErrorCode`` name (``ERROR_CODE_MIN_QTY``); a name this SDK
    # does not know is kept as sent. Empty when it was applied.
    code: str = ""
    # Trigger IDs of the attached-risk legs this order configured; empty for a
    # leg the order does not have.
    take_profit_trigger_id: str = ""
    stop_loss_trigger_id: str = ""
    trailing_stop_trigger_id: str = ""
    # When the server answered the modify, in nanoseconds since the Unix
    # epoch; None when it sent no time.
    ts_ns: int | None = None
    # What the request would do, when it was sent with ``dry_run=True``;
    # the other fields are then empty. ``None`` for every other request.
    dry_run_result: DryRunResult | None = None


class ModifyResultRead(msgspec.Struct, kw_only=True, omit_defaults=True):
    """The outcome of a modification, read by its ``request_id``.

    ``phase`` is ``in_flight`` while the accepted modification has no final
    answer yet (``result`` is ``None``: read again shortly), or ``answered``
    with ``result``, the answer ``orders.modify`` returns: an applied
    modification has ``action_taken`` and its order IDs, a rejected one an
    empty ``action_taken`` and its ``code``.
    """

    request_id: str
    phase: str
    result: ModifyOrderResult | None = None


class CancelledOrder(msgspec.Struct, kw_only=True, omit_defaults=True):
    """One order whose cancellation a cancel-all requested."""

    order_id: str
    client_order_id: str = ""


class CancelAllOrdersResult(msgspec.Struct, kw_only=True, omit_defaults=True):
    """Cancel-all outcome.

    ``cancelled_orders`` lists up to 200 orders whose cancellation was
    requested, oldest first; ``total_cancelled`` counts all of them and
    ``truncated`` is true when the list is shorter than that. Each order's
    final state comes from the order stream and reads. Empty for a dry run.

    ``listing_status`` is ``included`` when ``cancelled_orders`` is the list
    for this request. A retry with the same ``request_id`` within 120 seconds
    returns the original counts with an empty ``cancelled_orders`` and
    ``not_retained_read_open_orders``: the empty list does not mean nothing
    was cancelled, so read open orders instead. An unknown value keeps its
    number.

    ``matched_triggers`` counts the matching order lists whose working order
    already filled and, with ``include_triggers=True``, also the matching
    triggers and the lists still waiting on their working order, as they were
    when the request was accepted. Each is stopped unless it is a dry run. A
    list whose working order this request cancels shows as that order in
    ``cancelled_orders``.
    """

    status: str = ""
    matched_orders: int = 0
    submitted_cancels: int = 0
    failed_cancels: int = 0
    cancelled_orders: list[CancelledOrder] = []
    total_cancelled: int = 0
    truncated: bool = False
    listing_status: str = ""
    matched_triggers: int = 0
    # When the server answered, in nanoseconds since the Unix epoch; None when
    # it sent no time. A retry with the same request_id returns the original
    # cancel-all's time.
    ts_ns: int | None = None


class StopAllTradingResult(msgspec.Struct, kw_only=True, omit_defaults=True):
    """Outcome of ``orders.stop_all_trading``: its one cancel-all, sent with
    ``include_triggers``. ``cancel_all.matched_triggers`` counts the triggers
    it stopped and ``cancel_all.matched_orders`` the open orders it covered,
    those triggers placed included.
    """

    cancel_all: CancelAllOrdersResult | None = None


class TriggerStopDetails(msgspec.Struct, kw_only=True, omit_defaults=True):
    trigger_price: Price | None = None
    trigger_price_source: str = ""
    trigger_direction: str = ""


class TriggerTrailingDetails(msgspec.Struct, kw_only=True, omit_defaults=True):
    """Runtime state of a trailing stop; ``trigger_price`` is the current
    threshold, which moves with the peak (sell) or trough (buy)."""

    trigger_price: Price | None = None
    trailing_distance: Price | None = None
    trailing_distance_bps: int = 0
    activation_price: Price | None = None
    peak_price: Price | None = None
    trough_price: Price | None = None
    max_slippage: Price | None = None
    max_slippage_bps: int = 0
    trigger_price_source: str = ""
    trigger_direction: str = ""


class TriggerTwapDetails(msgspec.Struct, kw_only=True, omit_defaults=True):
    """A TWAP's window and progress.

    ``jitter_enabled`` and ``slice_size_variance_bps`` read the TWAP's
    configuration (``Trigger.twap``): whether each slice starts at a random
    time within its interval, and how far, in basis points of the even slice,
    each slice's size may vary (0 for even slices)."""

    twap_duration_ms: int = 0
    twap_slice_interval_ms: int = 0
    slice_idx: int = 0
    slice_count: int = 0
    executed_qty: Quantity | None = None
    jitter_enabled: bool = False
    slice_size_variance_bps: int = 0


class TriggerLadderDetails(msgspec.Struct, kw_only=True, omit_defaults=True):
    """A ladder trigger's levels and how their placement went.

    ``requested_levels`` counts the child orders the ladder requested, one per
    level; ``placed_levels`` those placed on the book, open ones included;
    ``rejected_levels`` those rejected before they were placed; and
    ``canceled_levels`` placed ones canceled or expired, partly filled or not
    (when the ladder itself ends, its open child orders count here). A placed
    child rejected after a partial fill counts as neither rejected nor
    canceled. ``outcome`` is ``"all_admitted"``, ``"mixed_rejections"`` or
    ``"all_children_rejected"`` once the ladder has ended, "" while it runs
    (and for a ladder rejected at its creation); an outcome this SDK does not
    know reads as its decimal string.

    ``ladder_distribution`` is ``"even"``, ``"linear_increasing"``,
    ``"linear_decreasing"``, ``"exponential"`` or ``"custom"``. The bounds and
    ``ladder_levels`` are the lowest and highest price and the level count,
    for a range as for ``custom_prices`` (``True`` when each price was set).
    ``side`` and ``post_only`` hold for every level. The trigger keeps no
    ratio or weights: read the child orders for each level's price and size.
    """

    ladder_price_min: Price | None = None
    ladder_price_max: Price | None = None
    ladder_levels: int = 0
    ladder_distribution: str = ""
    executed_levels: int = 0
    executed_qty: Quantity | None = None
    requested_levels: int = 0
    placed_levels: int = 0
    rejected_levels: int = 0
    canceled_levels: int = 0
    outcome: str = ""
    custom_prices: bool = False
    post_only: bool = False
    side: str = ""


class TriggerPovDetails(msgspec.Struct, kw_only=True, omit_defaults=True):
    """A percent-of-volume (POV) trigger's configuration and progress.

    ``pov_participation_rate_bps`` (100 to 5000) and ``pov_duration_ms`` are
    the configuration it was created with. ``executed_qty`` is the base
    quantity its slices have filled (``None`` before any fill), and
    ``eligible_volume_scaled`` the market volume it could have taken part in
    since, as a decimal string of base units scaled by the pair's base
    quantity scale (``"0"`` when none; exact past 64 bits, as
    ``Order.cum_notional_scaled`` is). ``slices_placed`` counts its slice
    orders, ``beyond_limit`` is true while the market trades beyond its limit
    price, and ``expires_at`` is when its duration ends (``None`` if not
    sent). No target quantity is published: :meth:`participation` is the share
    it has traded so far.

    When a target-sized slice would leave less than the market's smallest
    order and the whole remainder fits in one limit order, the slice requests
    the whole remainder, so ``executed_qty`` can exceed the share by less than
    one smallest order. A POV left with less than the smallest order after a
    slice completes with that remainder unfilled: compare ``executed_qty``
    with the trigger's ``qty``.
    """

    pov_participation_rate_bps: int = 0
    pov_duration_ms: int = 0
    executed_qty: Quantity | None = None
    eligible_volume_scaled: str = "0"
    slices_placed: int = 0
    beyond_limit: bool = False
    expires_at: datetime | None = None

    def participation(self) -> float | None:
        """executed / (executed + eligible), from the exact integers; ``None``
        while both are 0. Compare it with ``pov_participation_rate_bps / 10000``."""
        executed = self.executed_qty.scaled if self.executed_qty is not None else 0
        total = executed + int(self.eligible_volume_scaled or 0)
        return executed / total if total else None


class TriggerDetails(msgspec.Struct, kw_only=True, omit_defaults=True):
    """Discriminated trigger strategy payload. ``case`` is stop|trailing|twap|ladder|pov."""

    case: str
    stop: TriggerStopDetails | None = None
    trailing: TriggerTrailingDetails | None = None
    twap: TriggerTwapDetails | None = None
    ladder: TriggerLadderDetails | None = None
    pov: TriggerPovDetails | None = None

    def participation(self) -> float | None:
        """A POV's :meth:`TriggerPovDetails.participation`; ``None`` for other
        details, and while the POV's executed and eligible volume are both 0."""
        if self.case != "pov" or self.pov is None:
            return None
        return self.pov.participation()


class TriggerHold(msgspec.Struct, kw_only=True, omit_defaults=True):
    """The part of the account's reserved trading balance a trigger holds itself.

    ``asset_id`` is the held asset: the pair's base asset for a sell trigger, its
    quote asset for a buy trigger. ``amount`` is exact, at the 18-decimal ledger
    scale, fees included where the hold covers them. It leaves out what the orders
    the trigger placed hold. It is zero for a TWAP, a ladder, and the sell
    triggers attached to a buy order until its first fill settles, and it can be
    zero while an exit order the trigger or its pair placed is working.

    Triggers that protect one position share one hold: the two triggers of an OCO
    (the same ``Trigger.order_list_id``) and the triggers attached to one order
    (the same ``Trigger.parent_order_id``). Each shows the whole amount, so count
    it once.
    """

    asset_id: int
    amount: AssetAmount


class Trigger(msgspec.Struct, kw_only=True, omit_defaults=True):
    trigger_id: str = ""
    subaccount_id: str = ""
    symbol_id: int = 0
    # The pair's name from the loaded catalogs (``triggers.get``,
    # ``triggers.list`` and ``triggers.subscribe``); empty without them.
    symbol: str = ""
    trigger_type: str = ""
    status: str = ""
    parent_order_id: str = ""
    # Both triggers of an OCO created with ``triggers.create_oco`` carry the
    # OCO's ``order_list_id`` (a public ID, the one ``triggers.cancel_oco``
    # takes) and the ``client_list_id`` it was created with, and neither has a
    # parent order. Both are empty for any other trigger.
    order_list_id: str = ""
    client_list_id: str = ""
    side: str = ""
    order_type: str = ""
    time_in_force: str = ""
    qty: Quantity | None = None
    limit_price: Price | None = None
    # Slippage cap, as configured: of a stop-loss or take-profit market
    # child, of a trailing stop, or of each market TWAP slice.
    # ``max_slippage`` in ticks (as a Price delta) or ``max_slippage_bps``,
    # whichever was set; both unset means the pair's default market slippage
    # (no explicit cap), not an unprotected order. A trailing stop also
    # reports its cap on ``details.trailing``.
    max_slippage: Price | None = None
    max_slippage_bps: int = 0
    fee_asset: str = ""
    self_trade_prevention_mode: str = ""
    post_only: bool = False
    trigger_price: Price | None = None
    # Price a stop-loss, take-profit or trailing stop watches: ``last``,
    # ``index`` or ``mark``. Pass it to ``triggers.create`` unchanged.
    trigger_price_source: str = ""
    client_trigger_id: str = ""
    created_at: datetime | None = None
    updated_at: datetime | None = None
    armed_at: datetime | None = None
    completed_at: datetime | None = None
    details: TriggerDetails | None = None
    cancel_reason: str = ""
    failure_reason: str = ""
    # 1 for the first state, higher for every later state change. Reads and
    # realtime updates carry the same version for the same state: keep the
    # copy with the highest version and ignore any copy that is not higher, but
    # take ``hold`` from the latest read, whatever its version.
    # 0 from a server that does not send it.
    version: int = 0
    # What the trigger itself holds of the trading balance at the time of the
    # read. ``triggers.get`` and ``triggers.list`` set it while the trigger is
    # live. ``None`` once the trigger ended, in realtime trigger updates (there
    # it means not reported, not zero), and from a server that predates it.
    hold: TriggerHold | None = None
    # Why the latest fire was refused while the trigger stays live, with the
    # ``failure_reason`` labels: for example ``exit_price_out_of_bounds`` or
    # ``exit_margin_insufficient``, for which the trigger waits and tries again.
    # A ladder shows its last refused level's reason while its other levels
    # work. Empty after the next accepted fire and once the trigger ended: read
    # ``status`` to know whether it ended.
    fire_refusal_reason: str = ""


class TriggersList(msgspec.Struct, kw_only=True, omit_defaults=True):
    triggers: list[Trigger]
    total: int = 0
    next_page_token: str = ""


class TriggerMutationResult(msgspec.Struct, kw_only=True, omit_defaults=True):
    trigger_id: str = ""
    status: str = ""
    # When a create's admission completed, in nanoseconds since the Unix
    # epoch, as CreateOcoResult.accepted_ts_ns; None when the server sent no
    # time, and for a cancel, modify, pause or resume.
    accepted_ts_ns: int | None = None
    # The server time of a cancel, modify, pause or resume, in nanoseconds
    # since the Unix epoch, as CancelAllTriggersResult.ts_ns; None when the
    # server sent no time, and for a create.
    ts_ns: int | None = None
    # What the request would do, when it was sent with ``dry_run=True``;
    # the other fields are then empty. ``None`` for every other request.
    dry_run_result: DryRunResult | None = None


class CreateOcoResult(msgspec.Struct, kw_only=True, omit_defaults=True):
    """An admitted OCO: its ID and the trigger IDs of its two legs.

    ``order_list_id`` is the ID ``triggers.cancel_oco`` takes; both legs carry
    it. The legs are triggers: read, modify or cancel them by their trigger IDs.
    """

    order_list_id: str = ""
    client_list_id: str = ""
    take_profit_trigger_id: str = ""
    stop_loss_trigger_id: str = ""
    # When admission completed, in nanoseconds since the Unix epoch; None when
    # the server sent no time.
    accepted_ts_ns: int | None = None


class CancelOcoResult(msgspec.Struct, kw_only=True, omit_defaults=True):
    order_list_id: str = ""
    # Both legs' status after the cancel: ``canceled``.
    status: str = ""
    # When the cancel was answered, in nanoseconds since the Unix epoch; None
    # when the server sent no time.
    ts_ns: int | None = None
    # What the request would do, when it was sent with ``dry_run=True``;
    # the other fields are then empty. ``None`` for every other request.
    dry_run_result: DryRunResult | None = None


class OrderListLimit(msgspec.Struct, kw_only=True, omit_defaults=True):
    """One independent good-till-canceled limit order of an order list: its
    ``working`` order, or its ``pending_order``.

    ``orders.create_order_list`` takes it, or a dict with the same keys:
    ``side`` (``"buy"`` or ``"sell"``, in any case), ``qty`` (the base
    quantity, a decimal string, ``Decimal`` or ``Quantity``), ``price`` (the
    limit price, a decimal string, ``Decimal`` or ``Price``), ``post_only``
    (refuse the order if it would take liquidity at once, ``False`` by default)
    and ``fee_asset`` (``"quote"``, the server's default, or ``"base"``, which
    only eligible buys may use).

    Order list reads return ``qty`` at the pair's base quantity scale from the
    catalogs, its raw scaled value when the catalogs do not know the pair, and
    ``price`` at the 1e-9 price scale. ``fee_asset`` reads ``"quote"`` or
    ``"base"``, and ``""`` when the server sent none.
    """

    side: str = ""
    qty: Quantity | None = None
    price: Price | None = None
    post_only: bool = False
    fee_asset: str = ""


class OrderListOco(msgspec.Struct, kw_only=True, omit_defaults=True):
    """An order list's pending take-profit and stop-loss OCO, over ``qty``.

    Both legs trade ``side``: ``"sell"`` sells base, ``"buy"`` buys it back.
    ``qty`` is the base quantity, at most the working order's.
    ``take_profit`` and ``stop_loss`` are attached legs, as an order's
    attached risk and ``triggers.create_oco`` take them: a ``RiskLeg`` or a
    dict with ``trigger_price``, ``order_type`` (``"market"``, the default,
    places a market IOC order, ``"limit"`` a limit GTC order at
    ``limit_price``) and ``trigger_price_source`` (``"last"``, the default, or
    ``"index"``). For a sell the take-profit's trigger price is above the
    stop-loss's, for a buy below it.

    Once the working order has fully executed and settled, both legs are
    placed together and then behave as an OCO created with
    ``triggers.create_oco``: the first leg to reach its trigger price places
    its order for the remaining quantity, and the other leg keeps protecting
    what that order leaves unfilled. Cancelling either leg, or the list,
    cancels both. Both legs pay their fee in the quote asset.

    ``orders.create_order_list`` takes it, or a dict with the same keys.
    """

    side: str = ""
    qty: Quantity | None = None
    take_profit: RiskLeg | None = None
    stop_loss: RiskLeg | None = None


class OrderList(msgspec.Struct, kw_only=True, omit_defaults=True):
    """The latest committed revision of an order list (OTO or OTOCO).

    The working order is placed and funded at creation. The pending member,
    ``pending_order`` (a second limit order) or ``pending_oco`` (a
    take-profit and stop-loss OCO), is submitted and funded only after the
    working order fully executes and settles. A partial fill alone never
    submits it. Members cannot be modified: cancel the list and create a new
    one.

    Read each member's fills with ``orders.get``, by ``working_order_id`` and
    ``pending_order_id``, and the OCO legs with ``triggers.get``, by
    ``take_profit_trigger_id`` and ``stop_loss_trigger_id``.
    """

    # Permanent list ID (``ol_``), readable after the list ends.
    order_list_id: str = ""
    # The caller's idempotency key the list was created with.
    client_list_id: str = ""
    symbol_id: int = 0
    # The pair's name from the loaded catalogs, empty without them.
    symbol: str = ""
    # Admission time and last revision time, in nanoseconds since the Unix
    # epoch, or None when the server sent no time.
    created_ts_ns: int | None = None
    updated_ts_ns: int | None = None
    # 1 for the first state, higher for every later state change.
    revision: int = 0
    # ``waiting_working``, ``waiting_settlement``, ``pending_submitted``,
    # ``failed``, ``canceled`` or ``ended``, "" when unset. A phase newer than
    # this SDK reads as its number.
    phase: str = ""
    # True once all of the list's obligations have closed.
    drained: bool = False
    working: OrderListLimit | None = None
    # The pending member's terms, as created: one of the two is set.
    pending_order: OrderListLimit | None = None
    pending_oco: OrderListOco | None = None
    # The working order's public ID (``ord_``), assigned at admission.
    working_order_id: str = ""
    # The pending limit order's public ID, "" until it is submitted.
    pending_order_id: str = ""
    # The pending OCO legs' trigger IDs (``trg_``), "" until it is submitted.
    take_profit_trigger_id: str = ""
    stop_loss_trigger_id: str = ""
    # ``expire_taker``, ``expire_maker`` or ``expire_both``, shared by both
    # members, None when unset. A mode newer than this SDK reads as its number.
    self_trade_prevention_mode: str | None = None
    # The refusal of the working member, the activation or the submitted
    # pending member: the Orders API error code in lower case without its
    # ``ERROR_CODE_`` prefix (``insufficient_funds``), as
    # ``Order.reject_reason`` names it. None without a refusal.
    failure: str | None = None
    # Which step was refused: ``working_refused``, ``activation_refused`` or
    # ``pending_refused``. None without a refusal.
    failure_stage: str | None = None
    # True when a bulk cancellation (cancel all) ended the list.
    canceled_by_cancel_all: bool = False
    # When funds are checked and locked for the pending member:
    # ``on_activation``, "" when unset.
    funding_policy: str = ""


class OrderListsPage(msgspec.Struct, kw_only=True, omit_defaults=True):
    """One page of ``orders.list_order_lists``, newest creation first. Pass
    ``next_page_token`` back with the same filters for the next page. It is
    empty after the last page."""

    order_lists: list[OrderList]
    next_page_token: str = ""


class CreateOrderListResult(msgspec.Struct, kw_only=True, omit_defaults=True):
    """An admitted order list. A create repeated with the same
    ``client_list_id`` and identical terms returns the original receipt."""

    order_list_id: str = ""
    client_list_id: str = ""
    symbol_id: int = 0
    # The pair's name from the loaded catalogs.
    symbol: str = ""
    # Read the working order's status and fills with ``orders.get``.
    working_order_id: str = ""
    # The original admission time, in nanoseconds since the Unix epoch, or
    # None when the server sent no time.
    accepted_ts_ns: int | None = None


class CancelOrderListResult(msgspec.Struct, kw_only=True, omit_defaults=True):
    """An order list's state after a cancel, also when the cancel is a repeat."""

    order_list_id: str = ""
    # The latest committed list revision.
    revision: int = 0
    # The phase after the cancel, as ``OrderList.phase``.
    phase: str = ""
    # True once all of the list's obligations have closed.
    drained: bool = False
    working_order_id: str = ""
    symbol_id: int = 0
    # The pair's name from the loaded catalogs, empty without them.
    symbol: str = ""
    # The last update time, in nanoseconds since the Unix epoch, or None when
    # the server sent no time.
    updated_ts_ns: int | None = None
    client_list_id: str = ""
    # What the request would do, when it was sent with ``dry_run=True``;
    # the other fields are then empty. ``None`` for every other request.
    dry_run_result: DryRunResult | None = None


class BatchCancelTriggerResultItem(msgspec.Struct, kw_only=True, omit_defaults=True):
    status: str = ""
    trigger_id: str = ""
    # A rejected item's refusal as ``PolyesterApiError.code`` and every other
    # order path name it (``ERROR_CODE_ORDER_UNKNOWN``), or
    # ``UNKNOWN_ERROR_CODE(n)`` for a number this SDK does not know; empty for
    # an accepted item.
    code: str = ""
    rate_limit: RateLimitDetail | None = None
    # Field violations a rejection names, in the order the server sent them;
    # empty for an accepted item or a rejection that names no field.
    violations: list[OrderFieldViolation] = []


class BatchCancelTriggersResult(msgspec.Struct, kw_only=True, omit_defaults=True):
    results: list[BatchCancelTriggerResultItem]
    accepted_count: int = 0
    rejected_count: int = 0
    # The server time of the answer, in nanoseconds since the Unix epoch; None
    # when the server sent no time.
    ts_ns: int | None = None


class CancelAllTriggersResult(msgspec.Struct, kw_only=True, omit_defaults=True):
    """Outcome of ``triggers.cancel_all``.

    ``status`` is ``"submitted"``, or ``"dry_run"`` for a dry run, which
    cancels nothing. ``matched_triggers`` counts every trigger that matched,
    each leg canceled together with a matching one included (an order's
    attached legs, an OCO's two legs). The answer lists no trigger IDs: read
    the triggers again for their state. ``ts_ns`` is the server time of the
    answer in nanoseconds since the Unix epoch; None when the server sent no
    time.
    """

    status: str = ""
    matched_triggers: int = 0
    ts_ns: int | None = None


class TransferSide(msgspec.Struct, kw_only=True, omit_defaults=True):
    """One display side of a ledger transfer.

    ``kind`` is a snake_case label (funding_account, trading_account,
    external_address, private_counterparty, fee_account, system_account).
    ``chain_id`` is the Zipper ``ChainConfig.chain_id`` for external-address
    sides, not an EIP-155 or Polyester chain id.
    """

    kind: str = ""
    account_id: str = ""
    address: str = ""
    chain_id: int | None = None


class LedgerTransfer(msgspec.Struct, kw_only=True, omit_defaults=True):
    asset_id: int = 0
    amount: str = "0"
    # The ``ledger.v1.TransferCode`` number, such as 1074 (SYSTEM_ADJUSTMENT);
    # 0 when the server names none or a name this SDK does not know. It names
    # the reason, not the direction: read ``is_debit``. A system adjustment
    # can credit (account seeding) or debit (a correction) the account.
    # 1065 (TRADING_WITHDRAW_REQUEST_FEE) and 1075 (WITHDRAW_FAILED) are the
    # debit of a withdrawal that was rejected or failed to execute, from the
    # Trading and the Funding account respectively: its whole amount, request
    # fee included, not a fee. A rejected withdrawal is refunded less the
    # request fee to the account's own wallet; one that failed to execute is
    # not refunded. The fifteen LENDING_* codes (1080 to 1118) move a Trading
    # balance for lending: supply, withdraw (interest earned included), borrow,
    # repay (interest first), liquidation, credit lines and lending reserves.
    # An unknown code number is kept as it is.
    transfer_type: int = 0
    account_code: int = 0
    timestamp: int = 0
    pending: bool = False
    # The transfer's lifecycle flow ID (the contract's ``flow_id``), for
    # ``client.lifecycle.get_flow(flow_id=...)``; empty when it has none. The
    # ``withdraw_failed`` (1075) debit of a failed withdrawal carries its
    # withdrawal's flow ID in ``transfers.list``, joined when read, so an
    # early read may still show it empty; the realtime transfer stream does
    # not carry it for that debit. A new Trading-to-Funding transfer carries
    # it on its first realtime update.
    tx_id: str = ""
    is_debit: bool = False
    source: TransferSide | None = None
    destination: TransferSide | None = None
    # Public ID (``xfr_`` and base58 of an unsigned 128-bit ID) shared by both
    # legs of one transfer; with ``account_code`` and ``is_debit`` it
    # identifies a leg, and a later leg with the same identity replaces the
    # earlier one: it can carry details the first one lacked. An
    # order's settlement legs carry it as ``OrderTransfer.tx_id``. Statement
    # and ledger files generated before devnet 0.94.2 carry the decimal:
    # ``format_transfer_ref`` and ``parse_transfer_ref`` (``polyester.models``)
    # convert between the two.
    transfer_id: str = ""
    # The account bucket's balance after this transfer, an exact integer at the
    # fixed 18-decimal ledger scale like ``amount``. None when the server sent
    # none; a zero balance is "0". A leg of a TRADING balance update that counts
    # the transfer before its balance after it is final carries none, and does
    # not arrive again: read it from the transfer list or stream by
    # ``transfer_id``. Never read None as zero.
    balance_after: str | None = None
    # Decimal correlation ID that groups related transfer legs; empty when none.
    link_id: str = ""
    # The transfer's exact time in Unix nanoseconds; ``timestamp`` is the same
    # time in microseconds. 0 from a server that predates it. A Trading
    # transfer with ``ts_ns`` at or below a ``trading_applied_through_ts_ns``
    # of the account's current epoch is applied in those balances.
    ts_ns: int = 0


class TransfersList(msgspec.Struct, kw_only=True, omit_defaults=True):
    transfers: list[LedgerTransfer]
    # Opaque continuation token; empty means the terminal page.
    next_page_token: str = ""


class InternalTransferResult(msgspec.Struct, kw_only=True, omit_defaults=True):
    """The receipt of an internal transfer request.

    ``status`` is how the service answered the request: ``"accepted"``,
    ``"rejected"`` or ``"failed"``; empty when the response names none, and
    ``"UNKNOWN(n)"`` for a status this SDK version does not know.
    ``"accepted"`` means the transfer has a durable transfer ID, not that it
    has settled.

    ``flow_id`` is the transfer's lifecycle flow ID, for
    ``client.lifecycle.get_flow(flow_id=...)``; empty when the response names none.

    ``destination`` is the destination the server resolved for the transfer, as
    a batch leg's is, ``None`` when the response carries none.
    ``accepted_ts_ns`` is when the service accepted the transfer, in
    nanoseconds since the Unix epoch (server time), ``None`` when the server
    sent no time.
    """

    request_id: str = ""
    transfer_id: str = ""
    asset_id: int = 0
    asset_code: str = ""
    quantity: AssetAmount | None = None
    status: str = ""
    flow_id: str = ""
    destination: ResolvedDestination | None = None
    accepted_ts_ns: int | None = None


class InternalTransferLeg(msgspec.Struct, kw_only=True):
    """One transfer of :meth:`internal_transfers.batch_create
    <polyester.services.AsyncInternalTransfersService.batch_create>`.

    It takes the arguments of ``internal_transfers.create`` except the
    idempotency key, which the batch carries: ``asset_id``, ``quantity`` (a
    decimal string, ``Decimal`` or ``AssetAmount`` in whole units of the
    asset, or at ``quantity_scale``; never a float), exactly one destination,
    and the source account by ``account`` or ``sub_account_id``, resolved as
    for ``create``: with neither, the client's default sub-account. Legs of
    one batch may debit different source accounts.
    """

    asset_id: int
    quantity: str | Decimal | AssetAmount
    destination_account_id: str | int | None = None
    destination_subaccount_id: str | int | None = None
    destination_smart_account_address: str | None = None
    sub_account_id: str | int | None = None
    account: str | dict[str, Any] | None = None
    quantity_scale: int | None = None


class InternalTransferBatchLegResult(msgspec.Struct, kw_only=True, omit_defaults=True):
    """The state of one leg of a batch, in request order.

    A batch moves as one, so every leg has the status its batch's status
    admits: ``"credited"`` (the leg is credited to its destination;
    ``credited_at_ts_ns`` and ``flow_id`` say when and which lifecycle flow),
    ``"processing"`` (the leg's outcome is the batch's, not known yet) or
    ``"not_moved"`` (its batch was refused and the leg moved nothing).
    ``transfer_id`` is the leg's stable transfer identifier, set once the
    batch is processing or accepted. ``error_code`` is set only on the legs
    that caused a refusal: the transfer error as a lowercase label without
    the ``ERROR_CODE_`` prefix, such as ``"insufficient_funds"``, and
    ``"UNKNOWN_ERROR_CODE(n)"`` for a code this SDK does not know.
    ``credited_at_ts_ns`` is the credit time in nanoseconds since the Unix
    epoch, ``None`` before the leg is credited. ``quantity`` is the echoed
    amount, exact at 18 decimals. ``destination`` is the destination the
    server resolved for the leg, ``None`` when the reply carries none.
    """

    leg_index: int = 0
    status: str = ""
    transfer_id: str = ""
    flow_id: str = ""
    credited_at_ts_ns: int | None = None
    asset_id: int = 0
    asset_code: str = ""
    quantity: AssetAmount | None = None
    destination: ResolvedDestination | None = None
    error_code: str = ""
    error_message: str = ""


class ResolvedDestination(msgspec.Struct, kw_only=True, omit_defaults=True):
    """The destination the server resolved for a transfer. ``account_id`` is
    the public ID of the account that receives it, a sub-account or the main
    account itself, and ``root_account_id`` its main account's: the two are
    equal when the main account receives it. ``smart_account_address`` is its
    smart account address. Each is "" when the server does not name it."""

    root_account_id: str = ""
    account_id: str = ""
    smart_account_address: str = ""


class InternalTransferBatchResult(msgspec.Struct, kw_only=True, omit_defaults=True):
    """A batch of internal transfers, which moves as one: every leg is
    credited, or none moves.

    ``status`` is ``"accepted"`` (every leg is credited), ``"processing"``
    (the outcome is not known yet; the batch completes on its own and ends
    accepted or refused: read it with ``internal_transfers.get_batch`` or
    ``wait_batch``) or ``"refused"`` (nothing moved, and nothing will under
    this idempotency key; the legs that caused it carry ``error_code``).
    ``"abandoned"``, which only ``internal_transfers.abandon_batch`` and
    ``internal_transfers.get_batch_by_key`` answer,
    means no batch was ever submitted under the idempotency key and none ever
    will be: nothing moved, ``request_id`` is "" and ``legs`` is empty.
    ``request_id`` is the batch's identifier, "" when it was refused before it
    was accepted for processing or its key was abandoned. ``legs`` holds one
    result per requested leg, in request order.
    """

    request_id: str = ""
    status: str = ""
    legs: list[InternalTransferBatchLegResult] = []
    # The 32-byte fingerprint of the create request stored with the batch
    # (``internal_transfer_batch_request_hash`` of its legs). Only
    # ``internal_transfers.get_batch_by_key`` sets it, and not for an abandoned
    # key; ``None`` otherwise.
    request_hash: bytes | None = None


class DepositAddress(msgspec.Struct, kw_only=True, omit_defaults=True):
    chain_id: int = 0
    deposit_address: str = ""


class DepositAddressesList(msgspec.Struct, kw_only=True, omit_defaults=True):
    addresses: list[DepositAddress]


class TriggerEvent(msgspec.Struct, kw_only=True, omit_defaults=True):
    """One step of a trigger's history.

    ``event_type`` is ``fired``, ``canceled``, ``updated``, ``failed``,
    ``activated``, ``armed``, ``fire_refused`` or ``exit_modified``; a type
    newer than this SDK reads as its lowercase name or number.
    ``exit_modified`` records an attached exit leg's working order amended or
    replaced with ``orders.modify``: ``child_order_id`` is the leg's working
    order right after the change (the replacement after a replace), and the
    leg keeps its status and configuration, so it is not terminal; read the
    order's price and remaining quantity from the order itself. ``fire_refused`` records an attempt
    whose order was refused while the trigger stayed live (armed or running):
    ``child_seq`` is the refused attempt and ``fire_refusal_reason`` says why,
    as a ``failure_reason`` label (``rate_limit_exceeded``, ``account_repairing``,
    ``market_halted``, ``min_notional``, ``self_trade_prevented``, ...). It is
    set only on ``fire_refused``; a refusal that ends the trigger is a
    ``failed`` event with ``failure_reason``. With ``self_trade_prevented``
    the attempt placed an order that self-trade prevention expired against
    another of the account's resting orders: ``child_seq`` names that order,
    which ends ``canceled`` with ``stp_expire_taker`` or ``stp_expire_both``.
    Every other refusal placed no order. A ladder keeps working when the
    order book rejects one of its levels on arrival (a post-only level that
    would cross, for example): that level's ``fired`` event, which names the
    rejected child order, is followed by a ``fire_refused`` event with the
    same ``child_seq``, its ``fire_refusal_reason`` and the level's price as
    ``fire_price``. Such a level was not placed: do not count it among the
    ladder's placed levels. A ladder ends ``failed`` only when every level was
    rejected. See
    :func:`polyester.codecs.decode.triggers.is_terminal_trigger_event`.
    """

    trigger_id: str = ""
    subaccount_id: str = ""
    symbol_id: int = 0
    trigger_type: str = ""
    event_type: str = ""
    ts_ns: str = ""
    child_seq: int = 0
    child_order_id: str = ""
    fire_price: Price | None = None
    cancel_reason: str = ""
    failure_reason: str = ""
    fire_refusal_reason: str = ""


class TriggerEventsList(msgspec.Struct, kw_only=True, omit_defaults=True):
    events: list[TriggerEvent]
    next_page_token: str = ""


class BalanceHistorySeries(msgspec.Struct, kw_only=True, omit_defaults=True):
    """One asset's balance in one account bucket over the history window.

    ``balance`` holds the exact balance at each point, aligned 1:1 with the
    response's points (``points`` of them, from ``start_ts_sec`` every
    ``bucket``): an :class:`~polyester.types.money.AssetAmount` in 18-decimal
    ledger units (``scale`` 18, domain ``ledger_e18``) for ``asset_id``. Read
    whole units with ``amount.as_decimal()`` or ``amount.format()``; never
    through a float.
    """

    asset_id: int = 0
    account_code: int = 0
    balance: list[AssetAmount] = []


class BalanceHistory(msgspec.Struct, kw_only=True, omit_defaults=True):
    range: str = ""
    bucket: str = ""
    start_ts_sec: int = 0
    end_ts_sec: int = 0
    points: int = 0
    series: list[BalanceHistorySeries] = []


class EquityHistorySeries(msgspec.Struct, kw_only=True, omit_defaults=True):
    account_code: int = 0
    account_name: str = ""
    asset_id: int = 0
    asset_symbol: str = ""
    portfolio_account_id: str = ""
    portfolio_remaining: bool = False
    equity_q: list[int] = []


class EquityHistory(msgspec.Struct, kw_only=True, omit_defaults=True):
    range: str = ""
    bucket: str = ""
    start_ts_sec: int = 0
    end_ts_sec: int = 0
    quote_asset: str = ""
    points: int = 0
    series: list[EquityHistorySeries] = []
    # Raw BTC-USDT closes scaled by 1e9, aligned to the implicit timestamps.
    btc_prices_q: list[int] = []


class BucketTransferResult(msgspec.Struct, kw_only=True, omit_defaults=True):
    transfer_id: str = ""
    timestamp_ns: str = "0"


class ApiKeySummary(msgspec.Struct, kw_only=True, omit_defaults=True):
    key_id: str = ""
    label: str = ""
    # User-chosen icon or emoji and color token for display, as sent (at
    # most 32 characters each); "" when none is set.
    icon: str = ""
    color: str = ""
    # Read-only label of who created the key, such as a username or account
    # label; "" when the server sends none.
    created_by_actor: str = ""
    status: str = ""
    # Public ID of the sub-account the key is scoped to; "" for a key of the
    # main account.
    subaccount_id: str = ""
    created_at: datetime | None = None
    last_used_at: datetime | None = None
    updated_at: datetime | None = None
    revision: int = 0
    # "standard" for a key the user created, "assistant" for a key of the
    # Polyester assistant, "admin_key" for an admin key, "strategy_bot" for a
    # strategy bot's trade key; "" when the server does not say. A strategy
    # bot manages its key: an update, policy change or delete of it is
    # refused with AUTH_STRATEGY_BOT_MANAGED.
    purpose: str = ""
    # Public ID of the API policy attached to the key, as ``ApiPolicy.id``;
    # "" when none is attached, in which case the key has no permissions.
    policy_id: str = ""
    # CIDR allowlist of the addresses the key may be used from, as sent;
    # empty means no IP restriction.
    ip_whitelist: list[str] = []
    # UTC time after which the key cannot authenticate, whatever its status;
    # ``None`` when the key does not expire.
    expires_at: datetime | None = None
    # Hex of the key's Ed25519 public key; "" when the server sends none.
    public_key_ed25519: str = ""
    # Public ID of the strategy bot a "strategy_bot" key trades for; "" on
    # every other key.
    strategy_bot_id: str = ""


class ApiKeysList(msgspec.Struct, kw_only=True, omit_defaults=True):
    api_keys: list[ApiKeySummary]


class ResolvedAccount(msgspec.Struct, kw_only=True, omit_defaults=True):
    smart_account_address: str = ""
    kind: str = ""
    root_username: str = ""
    subaccount_label: str = ""
    account_id: str = ""


class ResolvedAccountsList(msgspec.Struct, kw_only=True, omit_defaults=True):
    matches: list[ResolvedAccount]


class TransferDestination(msgspec.Struct, kw_only=True, omit_defaults=True):
    account_id: str = ""
    subaccount_id: str = ""
    label: str = ""
    smart_account_address: str = ""


class TransferDestinationsList(msgspec.Struct, kw_only=True, omit_defaults=True):
    destinations: list[TransferDestination]


class BatchReplaceItem(msgspec.Struct, kw_only=True, omit_defaults=True):
    """One item of ``orders.batch_replace``.

    ``new_attached_risk`` replaces the order's attached risk, as on
    ``orders.modify``; an empty one raises ``PolyesterValidationError``. A
    trailing stop's ``limit_price`` is sent as given: the request does not
    carry the order's side, so the server applies the side rule and answers
    ``ERROR_CODE_BAD_PRICE`` when it is broken. ``clear_attached_risk=True``
    removes the order's take-profit, stop-loss and trailing stop, alone or
    with a new price or quantity; with ``new_attached_risk`` it raises.
    """

    key: OrderKey
    new_price: Any | None = None
    new_qty: Any | None = None
    new_client_order_id: str | None = None
    new_attached_risk: AttachedRisk | dict[str, Any] | None = None
    clear_attached_risk: bool = False


class BatchReplaceAdmissionItem(msgspec.Struct, kw_only=True, omit_defaults=True):
    """One item of a batch replace receipt.

    ``action_taken`` is ``"replaced"`` when the order is replaced by the
    successor ``replacement_order_id``, and ``"amended"`` when the order keeps
    ``old_order_id``: amended in place, or ended at its filled quantity. Empty
    when unset.

    ``replacement_order_id`` is the planned successor ID, not proof of an
    order: the item can still be refused after admission, and then that ID
    never becomes an order. Confirm it with ``wait_batch_replace``,
    ``get_batch_replace_status`` or order reads.
    """

    item_index: int
    status: str = ""
    client_order_id: str = ""
    old_order_id: str = ""
    replacement_order_id: str = ""
    # A refused item's refusal as ``PolyesterApiError.code`` and every other
    # order path name it (``ERROR_CODE_MIN_QTY``), or ``UNKNOWN_ERROR_CODE(n)``
    # for a number this SDK does not know; empty for an admitted item.
    code: str = ""
    rate_limit: RateLimitDetail | None = None
    action_taken: str = ""
    # Field violations a rejection names, in the order the server sent them,
    # under the item's index in the request (for example
    # ``items[1].new_price_ticks`` or ``items[1].new_attached_risk.stop_loss``;
    # REST: ``items[1].newPrice``): the index is ``item_index``. Empty for an
    # accepted item or a rejection that names no field.
    violations: list[OrderFieldViolation] = []
    # On a duplicate-client-order-ID rejection: the order that already holds
    # the client order ID, when known; empty otherwise.
    existing_order_id: str = ""


class BatchReplaceOrdersResult(msgspec.Struct, kw_only=True, omit_defaults=True):
    batch_request_id: str
    status: str
    results: list[BatchReplaceAdmissionItem]
    accepted_count: int = 0
    rejected_count: int = 0
    # When the account's trading engine admitted the batch, in nanoseconds
    # since the Unix epoch; a replay under the same request ID returns the
    # same value.
    accepted_ts_ns: int = 0


class BatchReplaceStatusItem(msgspec.Struct, kw_only=True, omit_defaults=True):
    """One item of a batch replace status read; ``action_taken`` as on admission.

    ``phase`` is ``admitted``, ``working``, ``rejected`` or ``terminal``. An
    item refused after admission (for example a post-only price that would
    cross) reads ``rejected``: the order kept its previous price and quantity
    and keeps ``old_order_id``, and ``replacement_order_id`` is empty.

    ``code`` names a rejected item's refusal as ``PolyesterApiError.code``
    and every other order path do (``ERROR_CODE_POST_ONLY_CROSS``, the code a
    single modify raises). The server sends only its name, so a name this SDK
    does not know stays as sent.
    """

    item_index: int
    phase: str
    old_order_id: str = ""
    replacement_order_id: str = ""
    order_status: str = ""
    code: str = ""
    updated_ts_ns: int = 0
    action_taken: str = ""


class BatchReplaceStatusResult(msgspec.Struct, kw_only=True, omit_defaults=True):
    batch_request_id: str
    admission_status: str
    items: list[BatchReplaceStatusItem]
    accepted_count: int = 0
    rejected_count: int = 0
    accepted_ts_ns: int = 0
    updated_ts_ns: int = 0


class BatchCreateResultItem(msgspec.Struct, kw_only=True, omit_defaults=True):
    status: str = ""
    order_id: str = ""
    client_order_id: str = ""
    # A rejected item's refusal as ``PolyesterApiError.code`` and every other
    # order path name it (``ERROR_CODE_MIN_QTY``), or ``UNKNOWN_ERROR_CODE(n)``
    # for a number this SDK does not know; empty for an accepted item.
    code: str = ""
    rate_limit: RateLimitDetail | None = None
    # On a duplicate-client-order-ID rejection: the order that already holds the
    # client order ID, when known; empty otherwise.
    existing_order_id: str = ""
    # Trigger IDs of the attached-risk legs this order configured; empty for a
    # leg the order does not have.
    take_profit_trigger_id: str = ""
    stop_loss_trigger_id: str = ""
    trailing_stop_trigger_id: str = ""
    # Field violations a rejection names, in the order the server sent them,
    # under the item's index in the request (for example
    # ``items[1].limit_gtc.price_ticks``; REST: ``items[1].limitGtc.price``):
    # the index is this result's position in ``results``. Empty for an
    # accepted item or a rejection that names no field.
    violations: list[OrderFieldViolation] = []
    # An accepted item's quote sizing echoed back, scaled by the pair's quote
    # quantity scale: a BUY's all-in budget or a SELL's proceeds target.
    # Empty when the item was not sized that way, and for a rejection.
    submitted_max_quote_debit_scaled: str = ""
    submitted_quote_proceeds_scaled: str = ""
    # An accepted item's gross base quantity resolved for execution, as on a
    # single create: scaled by the pair's base quantity scale, which
    # ``resolved_base_qty`` carries when the catalogs know the pair. Empty and
    # None for a rejection.
    resolved_base_qty_scaled: str = ""
    resolved_base_qty: Quantity | None = None


class BatchCreateOrdersResult(msgspec.Struct, kw_only=True, omit_defaults=True):
    results: list[BatchCreateResultItem]
    accepted_count: int = 0
    rejected_count: int = 0
    # When the server answered the batch, in nanoseconds since the Unix epoch;
    # None when it sent no time.
    ts_ns: int | None = None


class BatchCancelResultItem(msgspec.Struct, kw_only=True, omit_defaults=True):
    status: str = ""
    order_id: str = ""
    client_order_id: str = ""
    # A rejected item's refusal as ``PolyesterApiError.code`` and every other
    # order path name it (``ERROR_CODE_ORDER_UNKNOWN``), or
    # ``UNKNOWN_ERROR_CODE(n)`` for a number this SDK does not know; empty for
    # an accepted item.
    code: str = ""
    rate_limit: RateLimitDetail | None = None
    # Field violations a rejection names, in the order the server sent them;
    # empty for an accepted item or a rejection that names no field.
    violations: list[OrderFieldViolation] = []


class BatchCancelOrdersResult(msgspec.Struct, kw_only=True, omit_defaults=True):
    results: list[BatchCancelResultItem]
    accepted_count: int = 0
    rejected_count: int = 0
    # When the server answered the batch cancel, in nanoseconds since the Unix
    # epoch; None when it sent no time.
    ts_ns: int | None = None


class DeadManSwitchScope(msgspec.Struct, kw_only=True, omit_defaults=True):
    """Orders an armed cancel-all-after switch cancels on expiry.

    ``symbol_id`` 0 covers every symbol; an empty ``side`` covers both sides.
    Waiting triggers stay active when the switch expires.
    """

    account_id: str = ""
    symbol_id: int = 0
    side: str = ""


class CancelAllAfterResult(msgspec.Struct, kw_only=True, omit_defaults=True):
    status: str = ""
    effective_timeout_sec: int = 0
    expires_at_ts_ns: str = "0"
    # Scope the armed switch covers; None when the switch is disabled.
    effective_scope: DeadManSwitchScope | None = None
    # When the server answered, in nanoseconds since the Unix epoch; None when
    # it sent no time. Not the switch's expiry, which is expires_at_ts_ns.
    ts_ns: int | None = None


class WithdrawIntentResult(msgspec.Struct, kw_only=True, omit_defaults=True):
    intent_id: str = ""


class WithdrawDestinationValidation(msgspec.Struct, kw_only=True, omit_defaults=True):
    """User-safe outcome of ``WithdrawService.validate_destination``."""

    valid: bool = False
    code: str = "unspecified"
    message: str = ""
    canonical_destination_address: str = ""


class WalletBalance(msgspec.Struct, kw_only=True, omit_defaults=True):
    """One nonzero zToken balance of the account's smart account wallet.

    ``amount_e18`` is the exact amount scaled by 1e18; ``amount`` is the same
    in whole units of the asset. ``zipped_asset_id`` names the zToken,
    ``unified_asset_id`` the asset it wraps and ``chain_id`` the chain it
    came from.
    """

    zipped_asset_id: int = 0
    unified_asset_id: int = 0
    chain_id: int = 0
    ztoken_address: str = ""
    amount_e18: str = "0"

    @property
    def amount(self) -> Decimal:
        return Decimal(format_qty_scaled(int(self.amount_e18 or 0), 18))


class UnavailableWalletAsset(msgspec.Struct, kw_only=True, omit_defaults=True):
    """A zToken whose balance a wallet read could not read: its balance is
    unknown, not zero, and the wallet may hold some of it.

    ``reason`` is ``"no_contract"`` (no zToken contract exists at
    ``ztoken_address`` on Polyester Chain), ``"read_failed"`` (the chain
    answered the read with an error) or ``"invalid_balance"`` (the read
    returned a value that is not a valid balance); "" when the server names
    none, and a reason this SDK does not know reads as its decimal string.
    """

    zipped_asset_id: int = 0
    unified_asset_id: int = 0
    chain_id: int = 0
    ztoken_address: str = ""
    reason: str = ""


class WalletBalances(msgspec.Struct, kw_only=True, omit_defaults=True):
    """zTokens held by the account's smart account wallet, read live from
    Polyester Chain, such as the refund of a rejected withdrawal. Ordered by
    ``zipped_asset_id``.

    A read can be incomplete: ``unavailable_assets`` lists, by
    ``zipped_asset_id``, the zTokens whose balance could not be read. An asset
    missing from ``balances`` is held at zero only when the read
    :attr:`is_complete`; otherwise it may be in ``unavailable_assets``, with
    an unknown balance. Show those as unavailable, never as zero, leave them
    out of any total, and decide nothing that depends on their balance until
    a later read returns it.
    """

    smart_account_address: str = ""
    balances: list[WalletBalance] = msgspec.field(default_factory=list)
    unavailable_assets: list[UnavailableWalletAsset] = msgspec.field(default_factory=list)

    @property
    def is_complete(self) -> bool:
        """True when every zToken's balance was read."""
        return not self.unavailable_assets
