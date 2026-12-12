from __future__ import annotations

import math
import re
from collections.abc import Sequence
from typing import TYPE_CHECKING, Any, TypeVar

import msgspec
from google.protobuf.message import Message

from polyester.codecs.decode.balances import (
    ledger_amount,
    require_equity_values_per_point,
    require_history_window,
)
from polyester.codecs.decode.common import require_id
from polyester.codecs.decode.invariants import (
    qty_scaled_from_response,
    ts_ns_string_from_response,
)
from polyester.codecs.decode.lifecycle import (
    FLOW_ENUM_LABELS,
    flow_summary_from_proto,
)
from polyester.codecs.decode.market_data import _decode_price_field, _decode_volume_field
from polyester.codecs.scalars import TRANSFER_REF_PREFIX, format_id, parse_transfer_ref
from polyester.errors import PolyesterResponseContractError, PolyesterTransportError
from polyester.gen.chain.lifecycle.v1 import lifecycle_read_pb2
from polyester.gen.ledger.v1 import catalog_pb2
from polyester.models.market import (
    Candle,
    CandlesResult,
    MarketOverviewEntry,
    MarketOverviewList,
    MarketOverviewSparkline,
    MarketTrade,
    RollingWindowStats,
)
from polyester.models.trading import (
    ApiKeysList,
    ApiKeySummary,
    AssetBalance,
    BalanceHistory,
    BalanceHistorySeries,
    BalancesList,
    BatchCancelOrdersResult,
    BatchCreateOrdersResult,
    BatchReplaceOrdersResult,
    BatchReplaceStatusResult,
    BucketTransferResult,
    CancelAllAfterResult,
    CancelAllOrdersResult,
    DepositAddress,
    DepositAddressesList,
    EquityHistory,
    EquityHistorySeries,
    GetOrderResult,
    InternalTransferResult,
    LedgerTransfer,
    LifecycleFlowsList,
    LifecycleFlowSummary,
    ModifyOrderResult,
    Order,
    OrderMutationResult,
    OrdersList,
    ResolvedAccount,
    ResolvedAccountsList,
    TransferDestination,
    TransferDestinationsList,
    TransferSide,
    TransfersList,
    Trigger,
    TriggerEvent,
    TriggerEventsList,
    TriggerMutationResult,
    TriggersList,
    UserTrade,
    UserTradesList,
    WithdrawIntentResult,
)

if TYPE_CHECKING:
    from polyester.codecs.decode.orders import OrderMarket, OrderScales, PairSymbols

_M = TypeVar("_M", bound=Message)


def _field(data: dict[str, Any], *keys: str, default: Any = None) -> Any:
    for key in keys:
        if key in data:
            return data[key]
    return default


def _contract_message(data: Any, message: _M, context: str) -> _M:
    """Parse protobuf JSON (camelCase or snake_case names; unknown fields are
    ignored) into ``message``, so the protobuf decoder reads it exactly as it
    reads the binary response. A dict that is not a valid ``context`` raises
    ``PolyesterResponseContractError``."""
    from google.protobuf.json_format import ParseDict, ParseError

    if not isinstance(data, dict):
        raise PolyesterResponseContractError(context, "response is not a JSON object")
    try:
        ParseDict(data, message, ignore_unknown_fields=True)
    except ParseError as exc:
        raise PolyesterResponseContractError(context, f"response is not valid: {exc}") from exc
    return message


def _optional_scaled_field(data: dict[str, Any], *keys: str) -> str | None:
    for key in keys:
        if key in data and data[key] is not None and data[key] != "":
            return str(data[key])
    return None


_WIRE_ENUM_PREFIXES = (
    "SIDE_",
    "ORDER_TYPE_",
    "ORDER_STATUS_",
    "TIF_",
    "FLOW_STEP_",
    "FLOW_KIND_",
    "KIND_",
    "TIME_IN_FORCE_",
)


def _enum_name(value: Any) -> str:
    if value is None:
        return ""
    if isinstance(value, str):
        name = value.strip()
        if not name:
            return ""
        for prefix in _WIRE_ENUM_PREFIXES:
            if name.startswith(prefix):
                return name[len(prefix) :].lower()
        # Already-normalized snake labels stay as-is; other SCREAMING names lower.
        if name == name.lower():
            return name
        return name.lower()
    return str(value)


def _id_str(value: Any) -> str:
    if value is None:
        return ""
    if isinstance(value, str):
        return value
    try:
        return format_id(int(value))
    except (TypeError, ValueError):
        return str(value)


def _require_json_id(operation: str, field: str, value: str) -> None:
    """``require_id`` for an ID read from JSON, where a uint64 ID's absent
    value can also arrive as ``"0"``."""
    require_id(operation, field, "" if value.strip() in ("", "0") else value)


def _require_json_uint64_id(operation: str, field: str, raw: Any) -> None:
    """``require_id`` for a uint64 ID as JSON carries it, read before it is
    converted (``_id_str`` turns the number 0 into the base58 ``"1"``):
    absent, the number 0 and the string ``"0"`` are all zero, which the
    binary path refuses."""
    if isinstance(raw, str):
        zero = raw.strip() in ("", "0")
    else:
        zero = raw is None or isinstance(raw, bool) or raw == 0
    require_id(operation, field, "" if zero else _id_str(raw))


def decode_order(
    data: dict[str, Any],
    *,
    quantity_scale: int | None = None,
    quote_quantity_scale: int | None = None,
    symbol: str | None = None,
) -> Order:
    """Decode an ``orders.v1.Order`` in its protobuf JSON form, exactly as
    ``order_from_proto`` decodes the binary message."""
    from polyester.codecs.decode.orders import order_from_proto
    from polyester.gen.orders.v1 import orders_read_pb2

    return order_from_proto(
        _contract_message(data, orders_read_pb2.Order(), "Order"),
        quantity_scale=quantity_scale,
        quote_quantity_scale=quote_quantity_scale,
        symbol=symbol,
    )


def decode_orders_list(
    data: dict[str, Any],
    *,
    scales: OrderScales | None = None,
    symbols: PairSymbols | None = None,
) -> OrdersList:
    """Decode an open-orders or order-history page in its protobuf JSON form,
    exactly as ``orders_list_from_proto`` decodes the binary response."""
    from polyester.codecs.decode.orders import orders_list_from_proto
    from polyester.gen.orders.v1 import orders_read_pb2

    message = _contract_message(data, orders_read_pb2.GetOpenOrdersResponse(), "ListOrders")
    return orders_list_from_proto(message, scales=scales, symbols=symbols)


def decode_order_mutation(
    data: dict[str, Any], *, market: OrderMarket | None
) -> OrderMutationResult:
    """Decode a create or cancel answer in its protobuf JSON form, exactly as
    ``order_mutation_from_proto`` decodes the binary response. A cancel answer
    carries ``status``; a create answer does not, and needs ``market``, the
    market the order was sent to."""
    from polyester.codecs.decode.orders import order_mutation_from_proto
    from polyester.gen.orders.v1 import orders_pb2

    message: orders_pb2.CreateOrderResponse | orders_pb2.CancelOrderResponse
    if isinstance(data, dict) and "status" in data:
        message = _contract_message(data, orders_pb2.CancelOrderResponse(), "CancelOrder")
    else:
        message = _contract_message(data, orders_pb2.CreateOrderResponse(), "CreateOrder")
    return order_mutation_from_proto(message, market=market)


def decode_get_order(
    data: dict[str, Any],
    *,
    scales: OrderScales | None = None,
    symbols: PairSymbols | None = None,
) -> GetOrderResult:
    """Decode an order read in its protobuf JSON form, exactly as
    ``get_order_from_proto`` decodes the binary response."""
    from polyester.codecs.decode.orders import get_order_from_proto
    from polyester.gen.orders.v1 import orders_read_pb2

    message = _contract_message(data, orders_read_pb2.GetOrderResponse(), "GetOrder")
    return get_order_from_proto(message, scales=scales, symbols=symbols)


def decode_user_trade(
    data: dict[str, Any], *, quantity_scale: int | None = None, symbol: str | None = None
) -> UserTrade:
    """Decode an ``orders.v1.UserTrade`` in its protobuf JSON form, exactly as
    ``user_trade_from_proto`` decodes the binary message."""
    from polyester.codecs.decode.orders import user_trade_from_proto
    from polyester.gen.orders.v1 import orders_read_pb2

    message = _contract_message(data, orders_read_pb2.UserTrade(), "UserTrade")
    return user_trade_from_proto(message, quantity_scale=quantity_scale, symbol=symbol)


def decode_user_trades_list(
    data: dict[str, Any],
    *,
    scales: OrderScales | None = None,
    symbols: PairSymbols | None = None,
) -> UserTradesList:
    """Decode a user trades page in its protobuf JSON form, exactly as
    ``user_trades_list_from_proto`` decodes the binary response."""
    from polyester.codecs.decode.orders import user_trades_list_from_proto
    from polyester.gen.orders.v1 import orders_read_pb2

    message = _contract_message(data, orders_read_pb2.GetUserTradesResponse(), "GetUserTrades")
    return user_trades_list_from_proto(message, scales=scales, symbols=symbols)


def decode_market_trade(
    data: dict[str, Any], *, quantity_scale: int, symbol: str | None = None
) -> MarketTrade:
    """Decode a public trade; its price and quantity are bound to ``symbol``,
    the pair's name, when given."""
    from polyester.types.money import Price, Quantity

    symbol = symbol or None
    symbol_id = int(_field(data, "symbolId", "symbol_id", default=0) or 0)
    qty_raw = _field(data, "qtyScaled", "qty_scaled", default=0) or 0
    price_raw = _field(data, "priceTicks", "price_ticks", default=0) or 0
    return MarketTrade(
        symbol_id=symbol_id,
        match_id=str(_field(data, "matchId", "match_id", default="") or ""),
        is_buy=bool(_field(data, "isBuy", "is_buy", default=False)),
        price=Price.from_ticks(int(price_raw), symbol=symbol) if int(price_raw) else None,
        qty=Quantity.from_scaled(
            qty_scaled_from_response(qty_raw, field="MarketTrade.qty_scaled"),
            scale=quantity_scale,
            symbol=symbol,
            symbol_id=symbol_id,
        ),
        ts_ns=ts_ns_string_from_response(
            _field(data, "tsNs", "ts_ns", default=0) or 0,
            context="MarketTrade",
            empty_when_zero=True,
        ),
    )


def decode_candle(data: dict[str, Any], *, volume_scale: int) -> Candle:
    return Candle(
        ts_sec=int(_field(data, "tsSec", "ts_sec", default=0) or 0),
        open=_decode_price_field(_field(data, "open", default="") or ""),
        high=_decode_price_field(_field(data, "high", default="") or ""),
        low=_decode_price_field(_field(data, "low", default="") or ""),
        close=_decode_price_field(_field(data, "close", default="") or ""),
        volume=_decode_volume_field(
            _field(data, "volume", default="") or "",
            scale=volume_scale,
        ),
        quote_volume=str(_field(data, "quoteVolume", "quote_volume", default="") or ""),
        is_closed=bool(_field(data, "isClosed", "is_closed", default=False)),
    )


def decode_candles_list(
    data: dict[str, Any],
    *,
    volume_scale: int,
    include_incomplete: bool = False,
    page_token: str = "",
) -> CandlesResult:
    """Decode a JSON candles page, row-oriented or columnar.

    Rows keep their ``isClosed``. Columnar rows read the ``isClosed`` column,
    as in :func:`~polyester.codecs.decode.market_data.candles_columns_from_proto`;
    without it (a server that predates it) every columnar row reads closed
    except the newest row of a first page (no ``page_token``) asked with
    ``include_incomplete``, which reads ``False`` (not known to be closed).
    """
    candles = [
        decode_candle(item, volume_scale=volume_scale)
        for item in _field(data, "candles", default=[]) or []
        if isinstance(item, dict)
    ]
    if not candles:
        candles = _decode_columnar_candles(
            data,
            volume_scale=volume_scale,
            tip_may_be_open=include_incomplete and not page_token,
        )
    return CandlesResult(
        next_page_token=str(_field(data, "nextPageToken", "next_page_token", default="") or ""),
        symbol_id=int(_field(data, "symbolId", "symbol_id", default=0) or 0),
        timeframe=str(_field(data, "timeframe", default="") or ""),
        candles=candles,
    )


def _decode_columnar_candles(
    data: dict[str, Any], *, volume_scale: int, tip_may_be_open: bool
) -> list[Candle]:
    ts_list = _field(data, "tsSec", "ts_sec", default=[]) or []
    open_index = (
        max(range(len(ts_list)), key=lambda index: int(ts_list[index]))
        if tip_may_be_open and ts_list
        else None
    )
    opens = _field(data, "open", default=[]) or []
    highs = _field(data, "high", default=[]) or []
    lows = _field(data, "low", default=[]) or []
    closes = _field(data, "close", default=[]) or []
    volumes = _field(data, "volume", default=[]) or []
    quote_volumes = _field(data, "quoteVolume", "quote_volume", default=[]) or []
    closed_flags = _field(data, "isClosed", "is_closed", default=[]) or []
    if closed_flags and len(closed_flags) != len(ts_list):
        raise PolyesterTransportError(
            f"invalid GetCandlesColumns response lengths: ts_sec={len(ts_list)}, "
            f"is_closed={len(closed_flags)}"
        )
    candles: list[Candle] = []
    for index, ts in enumerate(ts_list):
        candles.append(
            Candle(
                ts_sec=int(ts),
                open=_decode_price_field(opens[index]) if index < len(opens) else "",
                high=_decode_price_field(highs[index]) if index < len(highs) else "",
                low=_decode_price_field(lows[index]) if index < len(lows) else "",
                close=_decode_price_field(closes[index]) if index < len(closes) else "",
                volume=_decode_volume_field(
                    volumes[index] if index < len(volumes) else "",
                    scale=volume_scale,
                ),
                quote_volume=str(quote_volumes[index]) if index < len(quote_volumes) else "",
                is_closed=bool(closed_flags[index]) if closed_flags else index != open_index,
            )
        )
    return candles


def decode_market_overview_entry(data: dict[str, Any]) -> MarketOverviewEntry:
    from polyester.types.money import Price, Quantity

    ticks = _field(data, "lastPriceTicks", "last_price_ticks", default=0) or 0
    index_ticks = _field(data, "indexPriceTicks", "index_price_ticks", default=0) or 0
    symbol = str(_field(data, "symbol", default="") or "")
    symbol_id = int(_field(data, "symbolId", "symbol_id", default=0) or 0)

    def price(*keys: str) -> Price | None:
        value = int(_field(data, *keys, default=0) or 0)
        return Price.from_ticks(value, symbol=symbol or None) if value else None

    def book_side(side: str) -> tuple[Price | None, Quantity | None]:
        # An empty side sends neither its price nor its quantity. A negative
        # quantity is refused whether or not the side has a price.
        scaled = qty_scaled_from_response(
            _field(data, f"best{side.title()}QtyScaled", f"best_{side}_qty_scaled", default=0) or 0,
            field=f"MarketOverview.best_{side}_qty_scaled",
        )
        best = price(f"best{side.title()}Ticks", f"best_{side}_ticks")
        if best is None:
            return None, None
        return best, Quantity.from_scaled(scaled, symbol=symbol or None, symbol_id=symbol_id)

    def ts_ns(*keys: str) -> str:
        return ts_ns_string_from_response(
            _field(data, *keys, default=0) or 0,
            context="MarketOverview",
            field_name=keys[-1],
            empty_when_zero=True,
        )

    def window(*keys: str) -> RollingWindowStats | None:
        # Absent while the window's open is unavailable.
        stats = _field(data, *keys, default=None)
        if not isinstance(stats, dict):
            return None

        def window_price(*names: str) -> Price | None:
            value = int(_field(stats, *names, default=0) or 0)
            return Price.from_ticks(value, symbol=symbol or None) if value else None

        return RollingWindowStats(
            open=window_price("openTicks", "open_ticks"),
            high=window_price("highTicks", "high_ticks"),
            low=window_price("lowTicks", "low_ticks"),
            change_bps=int(_field(stats, "changeBps", "change_bps", default=0) or 0),
        )

    # The VWAP is an optional field: sent, even as 0, it is a price.
    vwap_ticks = _field(data, "vwap24hTicks", "vwap_24h_ticks", default=None)
    vwap_24h = (
        Price.from_ticks(int(vwap_ticks), symbol=symbol or None) if vwap_ticks is not None else None
    )
    best_bid, best_bid_qty = book_side("bid")
    best_ask, best_ask_qty = book_side("ask")
    return MarketOverviewEntry(
        symbol_id=symbol_id,
        symbol=symbol,
        last_price=Price.from_ticks(int(ticks), symbol=symbol or None) if int(ticks) else None,
        index_price=Price.from_ticks(int(index_ticks), symbol=symbol or None)
        if int(index_ticks)
        else None,
        change_24h_bp=str(
            _field(
                data, "change24hBps", "change_24h_bps", "change24hBp", "change_24h_bp", default=0
            )
            or 0
        ),
        volume_24h_base_scaled=_optional_scaled_field(
            data, "volume24hBaseScaled", "volume_24h_base_scaled"
        ),
        volume_24h_quote_scaled=_optional_scaled_field(
            data, "volume24hQuoteScaled", "volume_24h_quote_scaled"
        ),
        volume_24h_usd_scaled=_optional_scaled_field(
            data, "volume24hUsdScaled", "volume_24h_usd_scaled"
        ),
        sparklines=[
            _decode_market_overview_sparkline(item, symbol or None)
            for item in _field(data, "sparklines", default=[]) or []
            if isinstance(item, dict)
        ],
        high_24h=price("high24hTicks", "high_24h_ticks"),
        low_24h=price("low24hTicks", "low_24h_ticks"),
        open_24h=price("open24hTicks", "open_24h_ticks"),
        trade_count_24h=int(_field(data, "tradeCount24h", "trade_count_24h", default=0) or 0),
        vwap_24h=vwap_24h,
        open_utc_day=price("openUtcDayTicks", "open_utc_day_ticks"),
        stats_1h=window("stats1h", "stats_1h"),
        stats_4h=window("stats4h", "stats_4h"),
        stats_7d=window("stats7d", "stats_7d"),
        best_bid=best_bid,
        best_bid_qty=best_bid_qty,
        best_ask=best_ask,
        best_ask_qty=best_ask_qty,
        last_trade_ts_ns=ts_ns("lastTradeTsNs", "last_trade_ts_ns"),
        listed_ts_ns=ts_ns("listedTsNs", "listed_ts_ns"),
    )


def _decode_market_overview_sparkline(
    data: dict[str, Any], symbol: str | None
) -> MarketOverviewSparkline:
    from polyester.gen.marketoverview.v1 import marketoverview_pb2
    from polyester.types.money import Price

    interval = _field(data, "interval", default=0) or 0
    if isinstance(interval, int) and interval in marketoverview_pb2.SparklineInterval.values():
        interval = marketoverview_pb2.SparklineInterval.Name(interval)
    ticks = _field(data, "closeTicks", "close_ticks", default=[]) or []
    return MarketOverviewSparkline(
        interval=str(interval),
        close_prices=[Price.from_ticks(int(tick), symbol=symbol) for tick in ticks],
    )


def decode_market_overview_list(data: dict[str, Any]) -> MarketOverviewList:
    markets = [
        decode_market_overview_entry(item)
        for item in _field(data, "markets", default=[]) or []
        if isinstance(item, dict)
    ]
    return MarketOverviewList(
        markets=markets,
        next_page_token=str(_field(data, "nextPageToken", "next_page_token", default="") or ""),
        total=len(markets),
    )


def _u128_str(data: dict[str, Any] | None) -> str:
    if not data:
        return "0"
    hi = int(_field(data, "hi", default=0) or 0)
    lo = int(_field(data, "lo", default=0) or 0)
    return str((hi << 64) + lo)


def decode_asset_balance(data: dict[str, Any]) -> AssetBalance:
    return AssetBalance(
        asset_id=int(_field(data, "assetId", "asset_id", default=0) or 0),
        trading=_u128_str(_field(data, "trading")),
        funding=_u128_str(_field(data, "funding")),
        reserved=_u128_str(_field(data, "reserved")),
        available=_u128_str(_field(data, "available")),
        funding_revision=int(_field(data, "fundingRevision", "funding_revision", default=0) or 0),
    )


def decode_balances_list(data: dict[str, Any]) -> BalancesList:
    balances = [
        decode_asset_balance(item)
        for item in _field(data, "balances", default=[]) or []
        if isinstance(item, dict)
    ]
    # Unsigned 64-bit positions: decimal strings in protobuf JSON.
    return BalancesList(
        balances=balances,
        trading_epoch=int(_field(data, "tradingEpoch", "trading_epoch", default=0) or 0),
        trading_sequence=int(_field(data, "tradingSequence", "trading_sequence", default=0) or 0),
        trading_applied_through_ts_ns=int(
            _field(
                data,
                "tradingAppliedThroughTsNs",
                "trading_applied_through_ts_ns",
                default=0,
            )
            or 0
        ),
    )


def _lifecycle_flow_payload(data: dict[str, Any]) -> dict[str, Any]:
    """Normalize list items (FlowSummaryView) and detail views (FlowDetailView.summary)."""
    summary = _field(data, "summary")
    if isinstance(summary, dict):
        return summary
    return data


_FLOW_SUMMARY = lifecycle_read_pb2.FlowSummaryView.DESCRIPTOR
# Names earlier answers used for a contract field; the contract name wins.
_LEGACY_FLOW_KEYS = {
    "intentId": "flow_id",
    "intent_id": "flow_id",
    "latestStep": "current_step",
    "latest_step": "current_step",
    "reasonCode": "lifecycle_reason",
    "reason_code": "lifecycle_reason",
}
# The LifecycleFlowSummary attribute of each FlowSummaryView enum field.
_FLOW_ENUM_ATTRS = {"current_step": "latest_step"}
# An enum number as text, and the "unknown_<...>_<n>" label a binary decoder
# returns for a number this SDK does not name; both at most int32.
_ENUM_NUMBER = re.compile(r"-?[0-9]+")
_UNKNOWN_LABEL = re.compile(r"unknown_[a-z_]+?_(-?[0-9]{1,10})")
_INT32_MIN, _INT32_MAX = -(2**31), 2**31 - 1
_ENUM_VALUE_NAME = re.compile(r"^[A-Z][A-Z0-9_]*$")

# A path into the summary (field names, and list indexes) to the label of an
# enum value newer than this SDK, which the JSON names but cannot number.
_NewerLabels = dict[tuple[str | int, ...], str]


def _flow_enum_json(
    field: Any, value: Any, path: tuple[str | int, ...], newer: _NewerLabels
) -> Any:
    """A flow enum value as the contract parser takes it: its name or int32
    number as sent, or the number of the ``LifecycleFlowSummary`` label (such
    as ``"withdraw"``, ``"-1"`` or ``"unknown_reason_-1"``) or prefixed name it
    is. A name newer than this SDK parses as 0 and records its label, the name
    without the enum's prefix, lowercased; any other text is refused."""
    if value is None:
        return None
    if not isinstance(value, str):
        return _enum_number_json(field, value)
    text = value.strip()
    enum_type = field.enum_type
    if text in enum_type.values_by_name:
        return text
    if not text:
        return 0
    if _ENUM_NUMBER.fullmatch(text):
        # Any length: digits past int32 are refused, never read as a name.
        # At most 10 significant digits are converted.
        digits = text.lstrip("-").lstrip("0")
        if len(digits) <= 10:
            number = int(digits or "0") * (-1 if text.startswith("-") else 1)
            if _INT32_MIN <= number <= _INT32_MAX:
                return number
        raise _not_an_enum_value(field, value)
    label_of = FLOW_ENUM_LABELS.get(enum_type.full_name)
    if label_of is None:
        # An enum without a summary label (the Zipper reason code): read by
        # its name only, as the contract parser reads it.
        return value
    unknown = _UNKNOWN_LABEL.fullmatch(text)
    if unknown:
        number = int(unknown.group(1))
        if _INT32_MIN <= number <= _INT32_MAX and label_of(number) == text:
            return number
        raise _not_an_enum_value(field, value)
    prefix = enum_type.values_by_number[0].name.removesuffix("UNSPECIFIED")
    labels = {_enum_name(text), text.lower(), text.removeprefix(prefix).lower()}
    for candidate in enum_type.values:
        if label_of(candidate.number) in labels:
            return candidate.number
    if _ENUM_VALUE_NAME.match(text):
        newer[path] = text.removeprefix(prefix).lower()
        return 0
    raise _not_an_enum_value(field, value)


def _enum_number_json(field: Any, value: Any) -> int:
    """A non-text enum value as an int32. The contract parser would read
    ``true`` as 1 and ``2.9`` as 2, so a boolean, a fractional or non-finite
    number, a number out of range or any other type is refused."""
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        raise _not_an_enum_value(field, value)
    if isinstance(value, float):
        if not math.isfinite(value) or not value.is_integer():
            raise _not_an_enum_value(field, value)
        value = int(value)
    if not _INT32_MIN <= value <= _INT32_MAX:
        raise _not_an_enum_value(field, value)
    return value


def _not_an_enum_value(field: Any, value: Any) -> PolyesterResponseContractError:
    return PolyesterResponseContractError(
        "FlowSummaryView",
        f"{field.name} is not a {field.enum_type.name}: {_value_preview(value)}",
    )


def _value_preview(value: Any) -> str:
    """A short description of a refused value that never converts a large
    one: its type, and a bounded preview of text or of a small number."""
    kind = type(value).__name__
    if isinstance(value, str):
        return f"{kind} {value[:32]!r}" + ("..." if len(value) > 32 else "")
    if isinstance(value, bool | float):
        return f"{kind} {value!r}"
    if isinstance(value, int):
        if value.bit_length() <= 64:
            return f"{kind} {value}"
        return f"{kind} of {value.bit_length()} bits"
    return kind


def _flow_json_enums(
    descriptor: Any, data: dict[str, Any], path: tuple[str | int, ...], newer: _NewerLabels
) -> dict[str, Any]:
    """``data`` (a message of ``descriptor`` in protobuf JSON) by field name,
    with every labelled flow enum read back, nested messages included. Keys
    that are not fields of the message are dropped, as the parser ignores
    them."""
    fields = {key: f for f in descriptor.fields for key in (f.name, f.json_name)}
    out: dict[str, Any] = {}
    for key, value in data.items():
        field = fields.get(key)
        if field is None:
            continue
        if field.name in out:
            # Two spellings (field name and JSON name) of one field: refused,
            # never one of them chosen.
            raise PolyesterResponseContractError(
                "FlowSummaryView",
                f"{field.name} is sent twice, as {field.name} and {field.json_name}",
            )
        here = (*path, field.name)
        if field.enum_type is not None:
            value = _flow_enum_json(field, value, here, newer)
        elif field.message_type is not None and isinstance(value, dict):
            value = _flow_json_enums(field.message_type, value, here, newer)
        elif field.message_type is not None and isinstance(value, list):
            value = [
                _flow_json_enums(field.message_type, item, (*here, index), newer)
                if isinstance(item, dict)
                else item
                for index, item in enumerate(value)
            ]
        out[field.name] = value
    return out


def _with_newer_labels(flow: LifecycleFlowSummary, newer: _NewerLabels) -> LifecycleFlowSummary:
    """``flow`` with the labels of enum values newer than this SDK."""
    changes: dict[str, Any] = {}
    timeline = list(flow.progress_timeline)
    for path, label in newer.items():
        if len(path) == 1:
            name = str(path[0])
            changes[_FLOW_ENUM_ATTRS.get(name, name)] = label
        elif path[0] == "request_fee" and flow.request_fee is not None:
            fee = changes.get("request_fee", flow.request_fee)
            changes["request_fee"] = msgspec.structs.replace(fee, **{str(path[1]): label})
        elif path[0] == "progress_timeline" and isinstance(path[1], int):
            index = path[1]
            timeline[index] = msgspec.structs.replace(timeline[index], **{str(path[2]): label})
            changes["progress_timeline"] = timeline
    return msgspec.structs.replace(flow, **changes) if changes else flow


def decode_lifecycle_flow(data: dict[str, Any]) -> LifecycleFlowSummary:
    """Decode a flow summary (a list item, or a detail view's ``summary``) in
    its protobuf JSON form exactly as ``flow_summary_from_proto`` decodes the
    binary one. Earlier names (``intentId``, ``latestStep``, ``reasonCode``)
    and the labels this SDK returns (``"withdraw"``, ``"validation"``) are
    read too. An enum name newer than this SDK reads as the name without its
    prefix, lowercased. A value that breaks the contract raises
    ``PolyesterResponseContractError``."""
    payload = _lifecycle_flow_payload(data)
    contract = dict(payload)
    for key, name in _LEGACY_FLOW_KEYS.items():
        field = _FLOW_SUMMARY.fields_by_name[name]
        if key in payload and name not in payload and field.json_name not in payload:
            contract[name] = contract.pop(key)
    # Server provenance, not modelled: never refused.
    for key in ("latest_lifecycle_source", "latestLifecycleSource"):
        contract.pop(key, None)
    newer: _NewerLabels = {}
    view = _contract_message(
        _flow_json_enums(_FLOW_SUMMARY, contract, (), newer),
        lifecycle_read_pb2.FlowSummaryView(),
        "FlowSummaryView",
    )
    return _with_newer_labels(flow_summary_from_proto(view), newer)


def decode_lifecycle_flows_list(data: dict[str, Any]) -> LifecycleFlowsList:
    flows = [
        decode_lifecycle_flow(item)
        for item in _field(data, "flows", default=[]) or []
        if isinstance(item, dict)
    ]
    for flow in flows:
        _require_json_id("ListFlows", "flow_id", flow.intent_id)
    return LifecycleFlowsList(
        flows=flows,
        next_page_token=str(_field(data, "nextPageToken", "next_page_token", default="") or ""),
    )


def decode_modify_order_result(data: dict[str, Any]) -> ModifyOrderResult:
    """Decode a modify answer in its protobuf JSON form, exactly as
    ``modify_order_from_proto`` decodes the binary response."""
    from polyester.codecs.decode.orders import modify_order_from_proto
    from polyester.gen.orders.v1 import orders_pb2

    message = _contract_message(data, orders_pb2.ModifyOrderResponse(), "ModifyOrder")
    return modify_order_from_proto(message)


def decode_cancel_all_orders_result(data: dict[str, Any]) -> CancelAllOrdersResult:
    """Decode a cancel-all answer in its protobuf JSON form, exactly as
    ``cancel_all_from_proto`` decodes the binary response."""
    from polyester.codecs.decode.orders import cancel_all_from_proto
    from polyester.gen.orders.v1 import orders_pb2

    message = _contract_message(data, orders_pb2.CancelAllOrdersResponse(), "CancelAllOrders")
    return cancel_all_from_proto(message)


def decode_cancel_all_after_result(data: dict[str, Any]) -> CancelAllAfterResult:
    """Decode a cancel-all-after answer in its protobuf JSON form, exactly as
    ``cancel_all_after_from_proto`` decodes the binary response."""
    from polyester.codecs.decode.orders import cancel_all_after_from_proto
    from polyester.gen.orders.v1 import orders_pb2

    message = _contract_message(data, orders_pb2.CancelAllAfterResponse(), "CancelAllAfter")
    return cancel_all_after_from_proto(message)


def decode_batch_create_result(
    data: dict[str, Any], *, markets: Sequence[OrderMarket]
) -> BatchCreateOrdersResult:
    """Decode a batch create answer in its protobuf JSON form, exactly as
    ``batch_create_from_proto`` decodes the binary response. ``markets`` are
    the requested items' markets, in request order."""
    from polyester.codecs.decode.orders import batch_create_from_proto
    from polyester.gen.orders.v1 import orders_pb2

    message = _contract_message(data, orders_pb2.BatchCreateOrdersResponse(), "BatchCreateOrders")
    return batch_create_from_proto(message, markets=markets)


def decode_batch_cancel_result(data: dict[str, Any]) -> BatchCancelOrdersResult:
    """Decode a batch cancel answer in its protobuf JSON form, exactly as
    ``batch_cancel_from_proto`` decodes the binary response."""
    from polyester.codecs.decode.orders import batch_cancel_from_proto
    from polyester.gen.orders.v1 import orders_pb2

    message = _contract_message(data, orders_pb2.BatchCancelOrdersResponse(), "BatchCancelOrders")
    return batch_cancel_from_proto(message)


def decode_trigger(data: dict[str, Any]) -> Trigger:
    from polyester.types.money import Price, Quantity

    stop = _field(data, "stop")
    trigger_price_ticks = 0
    if isinstance(stop, dict):
        trigger_price_ticks = int(
            _field(stop, "triggerPriceTicks", "trigger_price_ticks", default=0) or 0
        )
    if not trigger_price_ticks:
        trigger_price_ticks = int(
            _field(data, "triggerPriceTicks", "trigger_price_ticks", default=0) or 0
        )
    symbol = str(_field(data, "symbol", default="") or "")
    symbol_id = int(_field(data, "symbolId", "symbol_id", default=0) or 0)
    # This read carries no runtime details, but a negative executed quantity
    # in them breaks the contract all the same: refuse it as the protobuf
    # decode does, which reads them before the trigger's own quantity.
    for camel, snake in (
        ("twapState", "twap_state"),
        ("ladderState", "ladder_state"),
        ("povState", "pov_state"),
    ):
        state = _field(data, camel, snake)
        if isinstance(state, dict):
            qty_scaled_from_response(
                _field(state, "executedQtyScaled", "executed_qty_scaled", default=0) or 0,
                field=f"Trigger.{snake}.executed_qty_scaled",
            )
    qty_raw = qty_scaled_from_response(
        _field(data, "qtyScaled", "qty_scaled", default=0) or 0, field="Trigger.qty_scaled"
    )
    return Trigger(
        trigger_id=_id_str(_field(data, "triggerId", "trigger_id")),
        symbol_id=symbol_id,
        symbol=symbol,
        trigger_type=_enum_name(_field(data, "triggerType", "trigger_type")).lower(),
        status=_enum_name(_field(data, "status")).lower(),
        side=_enum_name(_field(data, "side")).lower(),
        qty=Quantity.from_scaled(qty_raw, symbol=symbol or None, symbol_id=symbol_id),
        trigger_price=Price.from_ticks(trigger_price_ticks, symbol=symbol or None)
        if trigger_price_ticks
        else None,
        client_trigger_id=str(
            _field(data, "clientTriggerId", "client_trigger_id", default="") or ""
        ),
        order_list_id=_id_str(_field(data, "orderListId", "order_list_id")),
        client_list_id=str(_field(data, "clientListId", "client_list_id", default="") or ""),
        cancel_reason=str(_field(data, "cancelReason", "cancel_reason", default="") or ""),
        failure_reason=str(_field(data, "failureReason", "failure_reason", default="") or ""),
    )


def decode_triggers_list(data: dict[str, Any]) -> TriggersList:
    items = [item for item in _field(data, "triggers", default=[]) or [] if isinstance(item, dict)]
    for item in items:
        _require_json_uint64_id(
            "ListTriggers", "trigger_id", _field(item, "triggerId", "trigger_id")
        )
    triggers = [decode_trigger(item) for item in items]
    return TriggersList(
        triggers=triggers,
        total=int(_field(data, "total", default=0) or 0),
        next_page_token=str(_field(data, "nextPageToken", "next_page_token", default="") or ""),
    )


def decode_trigger_mutation(data: dict[str, Any]) -> TriggerMutationResult:
    raw_id = _field(data, "triggerId", "trigger_id")
    _require_json_uint64_id("TriggerMutation", "trigger_id", raw_id)
    return TriggerMutationResult(
        trigger_id=_id_str(raw_id),
        status=_enum_name(_field(data, "status")).lower(),
        ts_ns=_json_paired_ts_ns(data),
    )


def _json_paired_ts_ns(data: dict[str, Any]) -> int | None:
    """``paired_ts_ns`` for protobuf JSON: ``tsNs``, else ``ts`` (an RFC 3339
    time) in nanoseconds, else None."""
    exact = int(_field(data, "tsNs", "ts_ns", default=0) or 0)
    if exact:
        return exact
    raw = _field(data, "ts")
    if not raw:
        return None
    from google.protobuf.timestamp_pb2 import Timestamp

    stamp = Timestamp()
    try:
        stamp.FromJsonString(str(raw))
    except ValueError as exc:
        raise PolyesterResponseContractError(
            "TriggerMutation", f"ts {raw!r} is not a time"
        ) from exc
    nanos = int(stamp.seconds) * 1_000_000_000 + int(stamp.nanos)
    return nanos if nanos > 0 else None


def _decode_transfer_side(data: Any) -> TransferSide | None:
    if not isinstance(data, dict):
        return None
    kind = str(_field(data, "kind", default="") or "").lower()
    if kind in ("unspecified", "transfer_side_kind_unspecified"):
        kind = ""
    account_id = str(_field(data, "accountId", "account_id", default="") or "").removeprefix("acc_")
    address = str(_field(data, "address", default="") or "")
    raw_chain = _field(data, "chainId", "chain_id")
    chain_id = int(raw_chain) if raw_chain not in (None, "") else None
    if not kind and not account_id and not address and chain_id is None:
        return None
    return TransferSide(kind=kind, account_id=account_id, address=address, chain_id=chain_id)


def _transfer_code(value: Any) -> int:
    """A ``ledger.v1.TransferCode`` number from its number or its name.

    JSON carries the uppercase enum name (``SYSTEM_ADJUSTMENT``), its
    lowercase label (``system_adjustment``) or the number. A name this SDK's
    contract does not define reads 0 (unspecified).
    """
    if value is None or isinstance(value, bool):
        return 0
    if isinstance(value, int):
        return value
    text = str(value).strip().removeprefix("xfer_code:")
    if not text:
        return 0
    if text.isdigit():
        return int(text)
    if text.lower() in _REST_TRANSFER_CODES:
        return _REST_TRANSFER_CODES[text.lower()]
    try:
        return int(catalog_pb2.TransferCode.Value(text.upper()))
    except ValueError:
        return 0


_LEDGER_DECIMAL = re.compile(r"([0-9]+)(?:\.([0-9]{1,18}))?")

# Transfer codes the REST view names from the ledger catalog that
# ledger.v1.TransferCode does not.
_REST_TRANSFER_CODES = {
    "referral_share": 1043,
    "settlement_refusal_fence": 1071,
    "settlement_owner_fence": 1076,
    "internal_batch_fence": 1079,
}


def _ledger_e18(value: Any) -> str | None:
    """An exact amount at the 18-decimal ledger scale, as the binary row's
    U128 reads: from a REST decimal in whole units (``"0.5"``) or a U128
    object. None when absent."""
    if value is None or value == "":
        return None
    if isinstance(value, dict):
        return _u128_str(value)
    # Split, never through a Decimal context, which would round past its
    # precision (28 digits by default).
    match = _LEDGER_DECIMAL.fullmatch(str(value))
    if match is None:
        raise PolyesterResponseContractError(
            "ListTransfers", f"amount {value!r} is not a ledger amount of at most 18 decimals"
        )
    whole, fraction = match.group(1), match.group(2) or ""
    return str(int(whole) * 10**18 + int(fraction.ljust(18, "0")))


def _transfer_id(value: Any) -> str:
    """The transfer ID as the binary row carries it (decimal), from the REST
    view's ``xfr_<base58>`` or the decimal itself."""
    text = str(value or "")
    if text.startswith(TRANSFER_REF_PREFIX):
        return parse_transfer_ref(text)
    return text


def _account_code(value: Any) -> int:
    """A ``ledger.v1.AccountCode`` number from its number, its REST name
    (``funding``) or the REST view's ``acct_code:<number>``."""
    if value is None or isinstance(value, bool):
        return 0
    if isinstance(value, int):
        return value
    text = str(value).strip().removeprefix("acct_code:")
    if text.isdigit():
        return int(text)
    try:
        return int(catalog_pb2.AccountCode.Value(text.upper()))
    except ValueError:
        return 0


def decode_ledger_transfer(data: dict[str, Any]) -> LedgerTransfer:
    """Decode a transfer row as ``GET /v1/transfers`` answers it, exactly as
    ``ledger_transfer_from_proto`` decodes the binary row. The REST view
    names the asset by symbol (``asset``), which carries no asset ID, so
    ``asset_id`` is read only from ``assetId``. Earlier names (``txId``,
    ``accountCode``, a U128 ``amount``) are read too."""
    link_id = _field(data, "linkId", "link_id")
    return LedgerTransfer(
        asset_id=int(_field(data, "assetId", "asset_id", default=0) or 0),
        amount=_ledger_e18(_field(data, "amount", "amountE18", "amount_e18")) or "0",
        transfer_type=_transfer_code(_field(data, "transferCode", "transfer_code", "type")),
        account_code=_account_code(_field(data, "account", "accountCode", "account_code")),
        timestamp=int(_field(data, "timestamp", "tsUs", "ts_us", default=0) or 0),
        pending=bool(_field(data, "pending", default=False)),
        tx_id=str(_field(data, "flowId", "flow_id", "txId", "tx_id", default="") or ""),
        is_debit=bool(_field(data, "isDebit", "is_debit", default=False)),
        source=_decode_transfer_side(_field(data, "source")),
        destination=_decode_transfer_side(_field(data, "destination")),
        transfer_id=_transfer_id(_field(data, "transferId", "transfer_id", default="")),
        balance_after=_ledger_e18(
            _field(data, "balanceAfter", "balanceAfterE18", "balance_after_e18")
        ),
        link_id=str(link_id) if link_id not in (None, "", 0, "0") else "",
        ts_ns=int(_field(data, "tsNs", "ts_ns", default=0) or 0),
    )


def decode_transfers_list(data: dict[str, Any]) -> TransfersList:
    transfers = [
        decode_ledger_transfer(item)
        for item in _field(data, "transfers", default=[]) or []
        if isinstance(item, dict)
    ]
    return TransfersList(
        transfers=transfers,
        next_page_token=str(_field(data, "nextPageToken", "next_page_token", default="") or ""),
    )


def decode_internal_transfer_result(data: dict[str, Any]) -> InternalTransferResult:
    from polyester.types.money import AssetAmount, QuantityDomain

    asset_id = int(_field(data, "assetId", "asset_id", default=0) or 0)
    qty_raw = _field(
        data, "quantityScaled", "quantity_scaled", "qtyScaled", "qty_scaled", default=0
    )
    scaled = int(qty_raw or 0)
    request_id = str(_field(data, "requestId", "request_id", default="") or "")
    transfer_id = str(_field(data, "transferId", "transfer_id", default="") or "")
    if not request_id.strip() or not transfer_id.strip():
        raise PolyesterResponseContractError(
            "CreateInternalTransfer", "missing request_id or transfer_id"
        )
    return InternalTransferResult(
        request_id=request_id,
        transfer_id=transfer_id,
        asset_id=asset_id,
        asset_code=str(_field(data, "assetCode", "asset_code", default="") or ""),
        quantity=AssetAmount.from_scaled(scaled, domain=QuantityDomain.ASSET, asset_id=asset_id)
        if scaled
        else None,
        flow_id=str(_field(data, "flowId", "flow_id", default="") or ""),
    )


def decode_deposit_address(
    data: dict[str, Any], operation: str = "ListDepositAddresses"
) -> DepositAddress:
    address = str(_field(data, "depositAddress", "deposit_address", default="") or "")
    if not address.strip():
        raise PolyesterTransportError(f"invalid {operation} response: empty deposit address")
    return DepositAddress(
        chain_id=int(_field(data, "chainId", "chain_id", default=0) or 0),
        deposit_address=address,
    )


def decode_deposit_addresses_list(data: dict[str, Any]) -> DepositAddressesList:
    addresses = [
        decode_deposit_address(item)
        for item in _field(data, "depositAddresses", "deposit_addresses", default=[]) or []
        if isinstance(item, dict)
    ]
    return DepositAddressesList(addresses=addresses)


def decode_trigger_event(data: dict[str, Any]) -> TriggerEvent:
    from polyester.types.money import Price

    fire_raw = (
        _field(
            data, "firePriceTicks", "fire_price_ticks", "firePxTicks", "fire_px_ticks", default=0
        )
        or 0
    )
    child_order_raw = _field(data, "childOrderId", "child_order_id", default=0) or 0
    return TriggerEvent(
        trigger_id=_id_str(_field(data, "triggerId", "trigger_id")),
        subaccount_id=_id_str(_field(data, "subaccountId", "subaccount_id")),
        symbol_id=int(_field(data, "symbolId", "symbol_id", default=0) or 0),
        trigger_type=_enum_name(_field(data, "triggerType", "trigger_type")).lower(),
        event_type=_enum_name(_field(data, "eventType", "event_type")).lower(),
        ts_ns=ts_ns_string_from_response(
            _field(data, "tsNs", "ts_ns", default=0) or 0,
            context="TriggerEvent",
            empty_when_zero=True,
        ),
        child_seq=int(_field(data, "childSeq", "child_seq", default=0) or 0),
        child_order_id=_id_str(child_order_raw) if int(child_order_raw) else "",
        fire_price=Price.from_ticks(int(fire_raw)) if int(fire_raw) else None,
        cancel_reason=str(_field(data, "cancelReason", "cancel_reason", default="") or ""),
        failure_reason=str(_field(data, "failureReason", "failure_reason", default="") or ""),
        # ConnectRPC JSON names the reason in full, REST without its prefix.
        fire_refusal_reason=str(
            _field(data, "fireRefusalReason", "fire_refusal_reason", default="") or ""
        )
        .removeprefix("TRIGGER_FAILURE_REASON_")
        .lower(),
    )


def decode_trigger_events_list(data: dict[str, Any]) -> TriggerEventsList:
    items = [item for item in _field(data, "events", default=[]) or [] if isinstance(item, dict)]
    for item in items:
        _require_json_uint64_id(
            "ListTriggerEvents", "trigger_id", _field(item, "triggerId", "trigger_id")
        )
    events = [decode_trigger_event(item) for item in items]
    return TriggerEventsList(
        events=events,
        next_page_token=str(_field(data, "nextPageToken", "next_page_token", default="") or ""),
    )


def _balance_range_label(value: Any) -> str:
    name = _enum_name(value).upper()
    mapping = {
        "DAY_1": "1d",
        "DAY_7": "7d",
        "DAY_30": "30d",
        "DAY_90": "90d",
        "DAY_180": "180d",
        "DAY_365": "365d",
    }
    return mapping.get(name, name.lower() or "")


def decode_balance_history_series(data: dict[str, Any]) -> BalanceHistorySeries:
    asset_id = int(_field(data, "assetId", "asset_id", default=0) or 0)
    balances = _field(data, "balance", default=[]) or []
    return BalanceHistorySeries(
        asset_id=asset_id,
        account_code=int(_field(data, "accountCode", "account_code", default=0) or 0),
        balance=[ledger_amount(_u128_json(item), asset_id) for item in balances],
    )


def _u128_json(value: Any) -> int:
    """A ``polyester.type.v1.U128`` in proto JSON (``{"hi": "..", "lo": ".."}``,
    zero halves omitted), as the exact integer it encodes."""
    if not isinstance(value, dict):
        raise PolyesterResponseContractError("U128", "expected an object with hi and lo")
    halves = []
    for key in ("hi", "lo"):
        raw = value.get(key, 0)
        if isinstance(raw, bool) or not isinstance(raw, int | str):
            raise PolyesterResponseContractError("U128", f"{key} is not an integer")
        text = str(raw)
        if not text.isascii() or not text.isdigit():
            raise PolyesterResponseContractError("U128", f"{key} is not an unsigned integer")
        half = int(text)
        if half >= 1 << 64:
            raise PolyesterResponseContractError("U128", f"{key} exceeds 64 bits")
        halves.append(half)
    return (halves[0] << 64) | halves[1]


def decode_balance_history(data: dict[str, Any]) -> BalanceHistory:
    series = [
        decode_balance_history_series(item)
        for item in _field(data, "series", default=[]) or []
        if isinstance(item, dict)
    ]
    start_ts_sec = int(_field(data, "startTsSec", "start_ts_sec", default=0) or 0)
    end_ts_sec = int(_field(data, "endTsSec", "end_ts_sec", default=0) or 0)
    require_history_window("GetBalanceHistory", start_ts_sec, end_ts_sec)
    points = int(_field(data, "points", default=0) or 0)
    for item in series:
        if len(item.balance) != points:
            raise PolyesterResponseContractError(
                "GetBalanceHistory",
                f"series of asset {item.asset_id} has {len(item.balance)} balances "
                f"for {points} points",
            )
    return BalanceHistory(
        range=_balance_range_label(_field(data, "range")),
        bucket=str(_field(data, "bucket", default="") or ""),
        start_ts_sec=start_ts_sec,
        end_ts_sec=end_ts_sec,
        points=points,
        series=series,
    )


def decode_equity_history_series(data: dict[str, Any]) -> EquityHistorySeries:
    account = _field(data, "account")
    asset = _field(data, "asset")
    portfolio = _field(data, "portfolioAccount", "portfolio_account")
    account_code = 0
    account_name = ""
    asset_id = 0
    asset_symbol = ""
    portfolio_account_id = ""
    portfolio_remaining = False
    if isinstance(account, dict):
        account_code = int(_field(account, "code", default=0) or 0)
        account_name = str(_field(account, "name", default="") or "")
    elif isinstance(asset, dict):
        asset_id = int(_field(asset, "id", default=0) or 0)
        asset_symbol = str(_field(asset, "symbol", default="") or "")
    elif isinstance(portfolio, dict):
        raw_account_id = _field(portfolio, "accountId", "account_id")
        if raw_account_id not in (None, ""):
            portfolio_account_id = _id_str(raw_account_id)
        portfolio_remaining = bool(_field(portfolio, "remaining", default=False))
    equity_q = _field(data, "equityQ", "equity_q", default=[]) or []
    return EquityHistorySeries(
        account_code=account_code,
        account_name=account_name,
        asset_id=asset_id,
        asset_symbol=asset_symbol,
        portfolio_account_id=portfolio_account_id,
        portfolio_remaining=portfolio_remaining,
        equity_q=[int(v) for v in equity_q],
    )


def decode_equity_history(data: dict[str, Any]) -> EquityHistory:
    series = [
        decode_equity_history_series(item)
        for item in _field(data, "series", default=[]) or []
        if isinstance(item, dict)
    ]
    start_ts_sec = int(_field(data, "startTsSec", "start_ts_sec", default=0) or 0)
    end_ts_sec = int(_field(data, "endTsSec", "end_ts_sec", default=0) or 0)
    require_history_window("GetEquityHistorySeries", start_ts_sec, end_ts_sec)
    points = int(_field(data, "points", default=0) or 0)
    btc_prices_q = [int(v) for v in _field(data, "btcPricesQ", "btc_prices_q", default=[]) or []]
    require_equity_values_per_point(series, btc_prices_q, points)
    return EquityHistory(
        range=_balance_range_label(_field(data, "range")),
        bucket=str(_field(data, "bucket", default="") or ""),
        start_ts_sec=start_ts_sec,
        end_ts_sec=end_ts_sec,
        quote_asset=str(_field(data, "quoteAsset", "quote_asset", default="") or ""),
        points=points,
        series=series,
        btc_prices_q=btc_prices_q,
    )


def decode_bucket_transfer_result(data: dict[str, Any]) -> BucketTransferResult:
    return BucketTransferResult(
        transfer_id=str(_field(data, "transferId", "transfer_id", default="") or ""),
        timestamp_ns=str(_field(data, "timestamp", default="") or ""),
    )


def decode_market_trade_bytes(
    payload: bytes, *, quantity_scale: int, symbol: str | None = None
) -> MarketTrade:
    from polyester._wire import protobuf_to_public_dict
    from polyester.gen.marketdata.v1.marketdata_pb2 import MarketTrade as MarketTradePb

    message = MarketTradePb()
    message.ParseFromString(payload)
    return decode_market_trade(
        protobuf_to_public_dict(message), quantity_scale=quantity_scale, symbol=symbol
    )


def decode_api_key(data: dict[str, Any]) -> ApiKeySummary:
    """Decode an ``auth.v1.ApiKey`` in its protobuf JSON form.

    It reads exactly as the binary decoder does: the dict is parsed into the
    generated message (camelCase or snake_case names; unknown fields are
    ignored) and decoded by ``api_key_from_proto``.
    """
    from google.protobuf.json_format import ParseDict, ParseError

    from polyester.codecs.decode.api_keys import api_key_from_proto
    from polyester.gen.auth.v1 import api_keys_pb2

    message = api_keys_pb2.ApiKey()
    try:
        ParseDict(data, message, ignore_unknown_fields=True)
    except ParseError as exc:
        raise PolyesterResponseContractError("ApiKey", f"API key is not valid: {exc}") from exc
    return api_key_from_proto(message)


def decode_api_keys_list(data: dict[str, Any]) -> ApiKeysList:
    keys = [
        decode_api_key(item)
        for item in _field(data, "apiKeys", "api_keys", default=[]) or []
        if isinstance(item, dict)
    ]
    for key in keys:
        _require_json_id("ListApiKeys", "key_id", key.key_id)
    return ApiKeysList(api_keys=keys)


def decode_resolved_account(data: dict[str, Any]) -> ResolvedAccount:
    return ResolvedAccount(
        smart_account_address=str(
            _field(data, "smartAccountAddress", "smart_account_address", default="") or ""
        ),
        kind=str(_field(data, "kind", default="") or ""),
        root_username=str(_field(data, "rootUsername", "root_username", default="") or ""),
        subaccount_label=str(_field(data, "subaccountLabel", "subaccount_label", default="") or ""),
        account_id=_id_str(_field(data, "accountId", "account_id")),
    )


def decode_resolved_accounts(data: dict[str, Any]) -> ResolvedAccountsList:
    matches = [
        decode_resolved_account(item)
        for item in _field(data, "matches", default=[]) or []
        if isinstance(item, dict)
    ]
    return ResolvedAccountsList(matches=matches)


def decode_transfer_destination(data: dict[str, Any]) -> TransferDestination:
    return TransferDestination(
        account_id=_id_str(_field(data, "accountId", "account_id")),
        subaccount_id=_id_str(_field(data, "subaccountId", "subaccount_id")),
        label=str(_field(data, "label", default="") or ""),
        smart_account_address=str(
            _field(data, "smartAccountAddress", "smart_account_address", default="") or ""
        ),
    )


def decode_transfer_destinations(data: dict[str, Any]) -> TransferDestinationsList:
    destinations = [
        decode_transfer_destination(item)
        for item in _field(data, "destinations", default=[]) or []
        if isinstance(item, dict)
    ]
    return TransferDestinationsList(destinations=destinations)


def decode_batch_replace_result(data: dict[str, Any]) -> BatchReplaceOrdersResult:
    """Decode a batch replace answer in its protobuf JSON form, exactly as
    ``batch_replace_from_proto`` decodes the binary response."""
    from polyester.codecs.decode.orders import batch_replace_from_proto
    from polyester.gen.orders.v1 import orders_pb2

    message = _contract_message(data, orders_pb2.BatchReplaceOrdersResponse(), "BatchReplaceOrders")
    return batch_replace_from_proto(message)


def decode_batch_replace_status(data: dict[str, Any]) -> BatchReplaceStatusResult:
    """Decode a batch replace status read in its protobuf JSON form, exactly as
    ``batch_replace_status_from_proto`` decodes the binary response."""
    from polyester.codecs.decode.orders import batch_replace_status_from_proto
    from polyester.gen.orders.v1 import orders_read_pb2

    message = _contract_message(
        data, orders_read_pb2.GetBatchReplaceStatusResponse(), "GetBatchReplaceStatus"
    )
    return batch_replace_status_from_proto(message)


def decode_withdraw_intent(data: dict[str, Any]) -> WithdrawIntentResult:
    return WithdrawIntentResult(
        intent_id=str(_field(data, "intentId", "intent_id", default="") or "")
    )
