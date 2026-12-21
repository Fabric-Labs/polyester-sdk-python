from __future__ import annotations

from collections.abc import Sequence

from polyester.codecs.decode.invariants import qty_scaled_from_response, ts_ns_string_from_response
from polyester.codecs.proto_helpers import proto_enum_name
from polyester.codecs.scalars import format_price_ticks, format_qty_scaled
from polyester.errors import PolyesterTransportError, PolyesterValidationError
from polyester.gen.marketdata.v1 import marketdata_pb2
from polyester.models.market import (
    Candle,
    CandlesResult,
    IndexPriceCandle,
    IndexPriceCandlesResult,
    MarketTrade,
    MarketTradesResult,
    TradeEpochEnd,
)

_TIMEFRAME_LABELS: dict[int, str] = {
    marketdata_pb2.SEC_1: "1s",
    marketdata_pb2.MIN_1: "1m",
    marketdata_pb2.MIN_5: "5m",
    marketdata_pb2.MIN_15: "15m",
    marketdata_pb2.MIN_30: "30m",
    marketdata_pb2.HOUR_1: "1h",
    marketdata_pb2.HOUR_4: "4h",
    marketdata_pb2.HOUR_12: "12h",
    marketdata_pb2.DAY_1: "1d",
    marketdata_pb2.WEEK_1: "1w",
    marketdata_pb2.MONTH_1: "1mo",
    marketdata_pb2.MIN_3: "3m",
    marketdata_pb2.HOUR_2: "2h",
    marketdata_pb2.HOUR_6: "6h",
    marketdata_pb2.HOUR_8: "8h",
    marketdata_pb2.DAY_3: "3d",
}


def _timeframe_label(value: int) -> str:
    if value in _TIMEFRAME_LABELS:
        return _TIMEFRAME_LABELS[value]
    return proto_enum_name(marketdata_pb2.Timeframe, value)


def market_trade_from_proto(
    msg: marketdata_pb2.MarketTrade,
    *,
    quantity_scale: int | None = None,
    symbol: str | None = None,
) -> MarketTrade:
    """Decode a public trade; its price and quantity are bound to ``symbol``,
    the pair's name, when given."""
    from polyester.types.money import Price, Quantity

    symbol = symbol or None
    symbol_id = int(msg.symbol_id)
    return MarketTrade(
        symbol_id=symbol_id,
        first_trade_id=int(msg.first_trade_id),
        last_trade_id=int(msg.last_trade_id),
        aggressor_side=proto_enum_name(
            marketdata_pb2.MarketTrade.AggressorSide, int(msg.aggressor_side)
        ),
        trade_type=proto_enum_name(marketdata_pb2.MarketTrade.TradeType, int(msg.trade_type)),
        price=Price.from_ticks(int(msg.price_ticks), symbol=symbol),
        qty=Quantity.from_scaled(
            qty_scaled_from_response(msg.qty_scaled, field="MarketTrade.qty_scaled"),
            scale=quantity_scale,
            symbol=symbol,
            symbol_id=symbol_id,
        ),
        ts_ns=ts_ns_string_from_response(
            msg.ts_ns,
            context="MarketTrade",
            empty_when_zero=True,
        ),
    )


def market_trades_from_proto(
    msg: marketdata_pb2.GetTradesResponse, *, quantity_scale: int, symbol: str | None = None
) -> MarketTradesResult:
    return MarketTradesResult(
        trades=[
            market_trade_from_proto(item, quantity_scale=quantity_scale, symbol=symbol)
            for item in msg.trades
        ],
        next_page_token=msg.next_page_token,
        complete_through_trade_id=int(msg.complete_through_trade_id),
        next_after_trade_id=int(msg.next_after_trade_id),
        epoch_ends=[
            TradeEpochEnd(epoch=int(item.epoch), last_trade_id=int(item.last_trade_id))
            for item in msg.epoch_ends
        ],
    )


def _decode_price_field(value: object, *, scale: int | None = None) -> str:
    if value is None or value == "":
        return ""
    text = str(value)
    if "." in text:
        return text
    if scale is None:
        return format_price_ticks(int(text))
    return format_qty_scaled(int(text), scale)


def _decode_volume_field(value: object, *, scale: int) -> str:
    if value is None or value == "":
        return ""
    text = str(value)
    if "." in text:
        return text
    return format_qty_scaled(int(text), scale)


def candle_point_from_proto(
    msg: marketdata_pb2.CandlePoint,
    *,
    volume_scale: int,
    price_scale: int | None = None,
) -> Candle:
    return Candle(
        ts_sec=int(msg.ts_sec),
        open=_decode_price_field(msg.open, scale=price_scale),
        high=_decode_price_field(msg.high, scale=price_scale),
        low=_decode_price_field(msg.low, scale=price_scale),
        close=_decode_price_field(msg.close, scale=price_scale),
        volume=_decode_volume_field(msg.volume, scale=volume_scale),
        quote_volume=str(msg.quote_volume or ""),
        is_closed=bool(msg.is_closed),
    )


def candles_from_proto(
    msg: marketdata_pb2.GetCandlesResponse,
    *,
    volume_scale: int,
    reference_price_scale: int | None = None,
) -> CandlesResult:
    reference = list(msg.reference_candles)
    if reference and reference_price_scale is None:
        raise PolyesterValidationError(
            "candle reference prices require reference_price_scale from GetSpotConfig"
        )
    return CandlesResult(
        next_page_token=msg.next_page_token,
        symbol_id=int(msg.symbol_id),
        timeframe=_timeframe_label(msg.timeframe),
        candles=[candle_point_from_proto(item, volume_scale=volume_scale) for item in msg.candles],
        reference_candles=[
            candle_point_from_proto(
                item,
                volume_scale=volume_scale,
                price_scale=reference_price_scale,
            )
            for item in reference
        ],
    )


def _newest_row_open(
    ts_secs: Sequence[int], *, include_incomplete: bool, page_token: str
) -> int | None:
    """The primary row whose ``is_closed`` reads ``False`` in a columnar page
    from a server that sends no ``is_closed`` column, if any.

    Only a first page (no ``page_token``) asked with ``include_incomplete``
    can end with the open candle, so its newest row is not known to be closed.
    A continuation cursor pages only older closed candles.
    """
    if not include_incomplete or page_token or not ts_secs:
        return None
    return max(range(len(ts_secs)), key=lambda index: int(ts_secs[index]))


def candles_columns_from_proto(
    msg: marketdata_pb2.GetCandlesColumnsResponse,
    *,
    volume_scale: int,
    reference_price_scale: int | None = None,
    include_incomplete: bool = False,
    page_token: str = "",
) -> CandlesResult:
    """Decode a ``GetCandlesColumns`` page into rows, oldest-first.

    Each primary row's ``is_closed`` is the server's ``is_closed[i]``, a
    column aligned with ``ts_sec``. Every reference row, always a closed
    bucket, reads ``True``. A server that predates the column sends it empty;
    then ``is_closed`` follows the request the page answers (its
    ``include_incomplete`` and ``page_token``): every row reads ``True``
    except the newest primary row of a first page (no ``page_token``) asked
    with ``include_incomplete``, which reads ``False``, not known to be
    closed. A column of another length is a contract violation.
    """
    row_count = len(msg.ts_sec)
    lengths = {
        "open": len(msg.open),
        "high": len(msg.high),
        "low": len(msg.low),
        "close": len(msg.close),
        "volume": len(msg.volume),
    }
    quote_volumes = list(msg.quote_volume)
    if quote_volumes and len(quote_volumes) != row_count:
        lengths["quote_volume"] = len(quote_volumes)
    closed_flags = list(msg.is_closed)
    if closed_flags and len(closed_flags) != row_count:
        lengths["is_closed"] = len(closed_flags)
    if any(length != row_count for length in lengths.values()):
        rendered = ", ".join(
            [f"ts_sec={row_count}", *(f"{name}={length}" for name, length in lengths.items())]
        )
        raise PolyesterTransportError(f"invalid GetCandlesColumns response lengths: {rendered}")

    open_index = _newest_row_open(
        msg.ts_sec, include_incomplete=include_incomplete, page_token=page_token
    )
    candles: list[Candle] = []
    for index, ts in enumerate(msg.ts_sec):
        candles.append(
            Candle(
                ts_sec=int(ts),
                open=_decode_price_field(msg.open[index]),
                high=_decode_price_field(msg.high[index]),
                low=_decode_price_field(msg.low[index]),
                close=_decode_price_field(msg.close[index]),
                volume=_decode_volume_field(
                    msg.volume[index],
                    scale=volume_scale,
                ),
                quote_volume=str(quote_volumes[index]) if index < len(quote_volumes) else "",
                is_closed=bool(closed_flags[index]) if closed_flags else index != open_index,
            )
        )
    reference = _reference_candles_from_columns(
        msg, volume_scale=volume_scale, reference_price_scale=reference_price_scale
    )
    return CandlesResult(
        next_page_token=msg.next_page_token,
        symbol_id=int(msg.symbol_id),
        timeframe=_timeframe_label(msg.timeframe),
        candles=candles,
        reference_candles=reference,
    )


def _reference_candles_from_columns(
    msg: marketdata_pb2.GetCandlesColumnsResponse,
    *,
    volume_scale: int,
    reference_price_scale: int | None,
) -> list[Candle]:
    row_count = len(msg.reference_ts_sec)
    lengths = {
        "reference_open": len(msg.reference_open),
        "reference_high": len(msg.reference_high),
        "reference_low": len(msg.reference_low),
        "reference_close": len(msg.reference_close),
        "reference_volume": len(msg.reference_volume),
    }
    if row_count == 0 and all(length == 0 for length in lengths.values()):
        return []
    if any(length != row_count for length in lengths.values()):
        rendered = ", ".join(
            [
                f"reference_ts_sec={row_count}",
                *(f"{name}={length}" for name, length in lengths.items()),
            ]
        )
        raise PolyesterTransportError(f"invalid GetCandlesColumns reference lengths: {rendered}")
    if reference_price_scale is None:
        raise PolyesterValidationError(
            "candle reference prices require reference_price_scale from GetSpotConfig"
        )
    candles: list[Candle] = []
    for index, ts in enumerate(msg.reference_ts_sec):
        candles.append(
            Candle(
                ts_sec=int(ts),
                open=_decode_price_field(msg.reference_open[index], scale=reference_price_scale),
                high=_decode_price_field(msg.reference_high[index], scale=reference_price_scale),
                low=_decode_price_field(msg.reference_low[index], scale=reference_price_scale),
                close=_decode_price_field(msg.reference_close[index], scale=reference_price_scale),
                volume=_decode_volume_field(msg.reference_volume[index], scale=volume_scale),
                # The reference series is never extended with an open candle.
                is_closed=True,
            )
        )
    return candles


def _index_price_candle_source(value: int) -> str:
    return proto_enum_name(marketdata_pb2.IndexPriceCandleSource, value).removeprefix(
        "index_price_candle_source_"
    )


def index_price_candles_from_proto(
    msg: marketdata_pb2.GetIndexPriceCandlesResponse,
    *,
    reference_price_scale: int,
) -> IndexPriceCandlesResult:
    """Decode a ``GetIndexPriceCandles`` page into rows, newest first as sent.

    Element ``i`` of every column is the same candle; a column of another
    length is a contract violation. Both series use the pair's
    ``reference_price_scale``.
    """
    row_count = len(msg.ts_sec)
    lengths = {
        "open": len(msg.open),
        "high": len(msg.high),
        "low": len(msg.low),
        "close": len(msg.close),
        "source": len(msg.source),
    }
    if any(length != row_count for length in lengths.values()):
        rendered = ", ".join(
            [f"ts_sec={row_count}", *(f"{name}={length}" for name, length in lengths.items())]
        )
        raise PolyesterTransportError(f"invalid GetIndexPriceCandles response lengths: {rendered}")
    return IndexPriceCandlesResult(
        symbol_id=int(msg.symbol_id),
        timeframe=_timeframe_label(msg.timeframe),
        candles=[
            IndexPriceCandle(
                ts_sec=int(ts),
                open=format_qty_scaled(int(msg.open[index]), reference_price_scale),
                high=format_qty_scaled(int(msg.high[index]), reference_price_scale),
                low=format_qty_scaled(int(msg.low[index]), reference_price_scale),
                close=format_qty_scaled(int(msg.close[index]), reference_price_scale),
                source=_index_price_candle_source(msg.source[index]),
            )
            for index, ts in enumerate(msg.ts_sec)
        ],
        next_page_token=msg.next_page_token,
    )
