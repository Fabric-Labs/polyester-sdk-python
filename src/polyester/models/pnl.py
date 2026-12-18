"""Profit and loss (``pnl.v1.ProfitAndLossService``) models.

USD amounts, quantities, prices and percentages are exact
:class:`~decimal.Decimal` values parsed from the server's base-10 strings,
never floats. A figure the server omits because a price it needs is not
available reads ``None``: unknown, never zero, and ``notices`` says why.
Notices are lowercase labels such as ``"mark_unavailable"``; a notice this
SDK does not know reads as its number.
"""

from __future__ import annotations

from datetime import datetime
from decimal import Decimal

import msgspec


class ProductProfitAndLoss(msgspec.Struct, kw_only=True, omit_defaults=True):
    """The profit and loss of one product (``"spot"``) in the period.

    ``realized_pnl_usd`` is after fees; ``fees_usd`` is net of rebates and
    negative when rebates exceed fees.
    """

    product: str = ""
    realized_pnl_usd: Decimal = Decimal(0)
    fees_usd: Decimal = Decimal(0)
    volume_usd: Decimal = Decimal(0)


class MarketProfitAndLoss(msgspec.Struct, kw_only=True, omit_defaults=True):
    """The realized side of one market in the period.

    ``symbol`` is the pair's name the loaded catalogs know, ``""`` before they
    load. ``realized_pnl_usd`` is after fees: each sale realizes its proceeds
    minus the average cost of what it sold, and each fee is a realized
    expense. ``trade_count`` counts the account's fills. A dust conversion is
    in no market: it counts in the totals only.
    """

    symbol_id: int = 0
    symbol: str = ""
    product: str = ""
    realized_pnl_usd: Decimal = Decimal(0)
    fees_usd: Decimal = Decimal(0)
    volume_usd: Decimal = Decimal(0)
    trade_count: int = 0


class HoldingProfitAndLoss(msgspec.Struct, kw_only=True, omit_defaults=True):
    """One asset the account holds now, in whole units of the asset.

    ``position_quantity`` is the quantity with a known cost plus
    ``untracked_quantity``, the quantity whose cost is unknown (deposited
    coins, for example), which never counts toward profit and loss.
    ``cost_usd`` is the cost of the quantity with a known cost.
    ``entry_price_usd`` (average entry price) is ``None`` when no quantity has
    a known cost. ``mark_price_usd`` is the current USD price whenever one is
    available, even when no quantity has a known cost, so
    ``position_quantity * mark_price_usd`` values the whole holding;
    ``None`` when no current price is available. ``unrealized_pnl_usd``
    covers only the quantity with a known cost: ``None`` when no quantity has
    a known cost or no current price is available, and ``Decimal(0)`` for a
    calculated zero. The asset a dust conversion pays is quantity with a
    known cost, its USD value when the conversion completed.
    """

    asset_id: int = 0
    position_quantity: Decimal = Decimal(0)
    untracked_quantity: Decimal = Decimal(0)
    cost_usd: Decimal = Decimal(0)
    entry_price_usd: Decimal | None = None
    mark_price_usd: Decimal | None = None
    unrealized_pnl_usd: Decimal | None = None


class ProfitAndLoss(msgspec.Struct, kw_only=True, omit_defaults=True):
    """``pnl.get``: the account's profit and loss in USD over a window.

    ``pnl_usd`` is ``realized_pnl_usd`` plus ``unrealized_pnl_change_usd``,
    the change in unrealized profit and loss since ``window_start``, with
    deposits, withdrawals and transfers neutral. ``unrealized_pnl_usd`` is
    the holdings' unrealized profit and loss now, valued at ``mark_time``.
    A dust conversion counts as a sale of the balances it converted: its
    proceeds, the asset paid plus the conversion's fee valued at the paid
    asset's USD price when it completed, are shared among the converted
    balances by their quoted values. Each share realizes its proceeds minus
    the balance's average cost (nothing for quantity of unknown cost), the
    fee counts in ``realized_pnl_usd`` and ``fees_usd``, and nothing enters
    or leaves the account.
    The three are ``None`` when a price they need is not available.
    ``as_of`` is when the figures were last published: a trade settled just
    before it may not be included yet. ``markets`` is ordered by symbol ID,
    ``holdings`` by asset ID; the totals and holdings are never filtered by
    market.
    """

    window_start: datetime | None = None
    as_of: datetime | None = None
    mark_time: datetime | None = None
    pnl_usd: Decimal | None = None
    realized_pnl_usd: Decimal = Decimal(0)
    unrealized_pnl_change_usd: Decimal | None = None
    unrealized_pnl_usd: Decimal | None = None
    fees_usd: Decimal = Decimal(0)
    volume_usd: Decimal = Decimal(0)
    products: list[ProductProfitAndLoss] = []
    markets: list[MarketProfitAndLoss] = []
    holdings: list[HoldingProfitAndLoss] = []
    notices: list[str] = []


class DailyProfitAndLoss(msgspec.Struct, kw_only=True, omit_defaults=True):
    """One UTC day of the account; ``day`` is its 00:00 UTC.

    ``pnl_usd`` is the day's realized profit and loss plus the change in
    unrealized profit and loss from the previous close.
    ``unrealized_pnl_at_close_usd`` is ``None`` for today until it closes.
    ``start_equity_usd`` and ``end_equity_usd`` are the account's equity at
    the 00:00 UTC that starts and ends the day; ``net_flow_usd`` its deposits
    and transfers in minus withdrawals and transfers out. A day's return is
    ``(end - start - flow) / (start + flow / 2)``; a day that starts with no
    equity starts at its first deposit, with return ``(end - flow) / flow``.
    Each is ``None`` when a price it needs is not available
    (``end_equity_usd`` also for today).

    The day's completed sells are counted as for :class:`TradingStatistics`,
    each ``None`` until the closed figures are published.
    ``max_drawdown_pct`` is the largest fall in percent of the flow-adjusted
    return since the requested ``start``, through this day's close
    (``None`` before a final close, before funding, or without equity or net
    flow). ``sharpe`` is the annualized Sharpe ratio at this close over the
    trailing 30 UTC days from ``start`` on, computed as for
    :class:`TradingStatistics`, and ``sharpe_days`` the usable daily returns
    in its sample (0 to 30), counted the same way. It needs at least 14
    (``"sharpe_insufficient_days"``), and is ``None`` with
    ``"sharpe_zero_variance"`` when they are all equal. Today's row lists
    neither closing figure until the day closes, and ``"mark_unavailable"``
    always means prices are missing, never a day that has not started.
    """

    day: datetime | None = None
    pnl_usd: Decimal | None = None
    realized_pnl_usd: Decimal = Decimal(0)
    unrealized_pnl_at_close_usd: Decimal | None = None
    fees_usd: Decimal = Decimal(0)
    volume_usd: Decimal = Decimal(0)
    trade_count: int = 0
    notices: list[str] = []
    start_equity_usd: Decimal | None = None
    end_equity_usd: Decimal | None = None
    net_flow_usd: Decimal | None = None
    closed_trade_count: int | None = None
    winning_trade_count: int | None = None
    untracked_closed_trade_count: int | None = None
    pre_coverage_closed_trade_count: int | None = None
    unvalued_closed_trade_count: int | None = None
    win_rate_pct: Decimal | None = None
    max_drawdown_pct: Decimal | None = None
    sharpe: Decimal | None = None
    sharpe_days: int = 0


class DailyProfitAndLossPage(msgspec.Struct, kw_only=True, omit_defaults=True):
    """One page of ``pnl.list_daily``, oldest day first. Every day of the
    range through the current UTC day is listed, days without activity
    included; days after it are not, and a range that starts after it has no
    days and no ``next_page_token``, with ``as_of`` set. Read each row's
    ``day`` rather than counting rows. Pass ``next_page_token`` back as
    ``page_token``; empty on the last page.
    ``as_of`` is when realized profit and loss was last published.
    ``closed_trades_as_of`` is the time through which the inputs for the
    closed sells were observed, at or before ``as_of``, and ``None`` until
    the closed-sell figures are first published."""

    days: list[DailyProfitAndLoss] = []
    next_page_token: str = ""
    as_of: datetime | None = None
    closed_trades_as_of: datetime | None = None


class TradingStatistics(msgspec.Struct, kw_only=True, omit_defaults=True):
    """``pnl.get_trading_statistics``: the account's trading over a window
    or a range of UTC days.

    ``trade_count``, ``volume_usd``, ``fees_usd`` and ``realized_pnl_usd``
    cover the period, today included, filtered by product and market.
    The return figures cover the whole account over closed UTC days only: for
    ``"7d"`` and ``"30d"``, the 7 or 30 closed UTC days ending at the latest
    00:00 UTC whose prices are final, every closed day for ``"lifetime"``, and
    none for ``"today"``. ``return_days`` counts the daily returns they use.
    ``return_pct`` is the time-weighted return and ``max_drawdown_pct``
    the largest fall from a previous peak, both in percent (``1.25`` is
    1.25%). ``sharpe`` is the annualized Sharpe ratio, a plain ratio, over
    the trailing 30 UTC days ending at the last final close (never before a
    range's ``start``). It is the mean daily return over its sample standard
    deviation, times the square root of 365, with a zero risk-free rate.
    ``sharpe_days`` counts the usable daily returns in its sample (0 to 30).
    A funded day with a zero return counts, and days before the first funding
    do not. For ``today`` no sample is computed and the count is 0. Below 14
    it is ``None`` with notice ``"sharpe_insufficient_days"``, and a full
    sample of identical daily returns leaves it ``None`` with notice
    ``"sharpe_zero_variance"``: show it as undefined, the returns did not
    vary. Each is ``None`` when it cannot
    be computed. Without a market filter, the trading figures include dust
    conversions, as sales.

    Completed sells: ``closed_trade_count`` counts the closed sells with a
    known cost and a USD value (break-even ones included),
    ``winning_trade_count`` those with a strictly positive profit after their
    share of fees, and ``win_rate_pct`` is winners as a percentage of closed
    sells (``None`` when there are none). ``best_closed_trade_pnl_usd`` and
    ``worst_closed_trade_pnl_usd`` are the highest and lowest of their
    realized profits. Sells left out are counted apart:
    ``untracked_closed_trade_count`` (every unit of unknown cost),
    ``pre_coverage_closed_trade_count`` (earlier orders before the available
    order history) and ``unvalued_closed_trade_count`` (no USD price).
    ``closed_trades_as_of`` is the time through which the inputs for these sells
    were observed, at or before ``as_of``: compare the two, as a sell closed between them counts
    in one and not yet in the other. Before their first publication every
    closed figure and ``closed_trades_as_of`` are ``None``, with notice
    ``"closed_trades_pending_publication"``; a ``0`` count with a timestamp
    means no qualifying close. Notice ``"closed_trade_coverage_unavailable"``
    means order history does not cover the period, and
    ``coverage_start_time`` is the earliest covered time of the requested
    market when the period starts before it.
    """

    window_start: datetime | None = None
    as_of: datetime | None = None
    trade_count: int = 0
    volume_usd: Decimal = Decimal(0)
    fees_usd: Decimal = Decimal(0)
    realized_pnl_usd: Decimal = Decimal(0)
    notices: list[str] = []
    return_pct: Decimal | None = None
    max_drawdown_pct: Decimal | None = None
    sharpe: Decimal | None = None
    return_days: int = 0
    closed_trade_count: int | None = None
    winning_trade_count: int | None = None
    untracked_closed_trade_count: int | None = None
    pre_coverage_closed_trade_count: int | None = None
    unvalued_closed_trade_count: int | None = None
    win_rate_pct: Decimal | None = None
    best_closed_trade_pnl_usd: Decimal | None = None
    worst_closed_trade_pnl_usd: Decimal | None = None
    closed_trades_as_of: datetime | None = None
    coverage_start_time: datetime | None = None
    sharpe_days: int = 0
