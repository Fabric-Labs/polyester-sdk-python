"""Market overview rows keep the rolling and 24h stats.

Every path that builds ``MarketOverviewEntry`` (``list``, the live
subscription with its snapshot, buffered, drained and live rows, the protobuf
decoder and the JSON decoder) exposes the 24h open, trade count and VWAP, the
UTC-day open and the rolling 1h, 4h and 7-day stats the server sends. A price
the server has no value for is ``None``, never zero.
"""

from __future__ import annotations

from typing import Any
from unittest.mock import MagicMock, patch

import pytest
from google.protobuf.json_format import MessageToDict

from polyester.catalogs import CatalogManager
from polyester.codecs.decode.market_overview import market_overview_entry_from_proto
from polyester.codecs.realtime_decode import decode_market_overview_batch_bytes
from polyester.codecs.wire_decode import decode_market_overview_list
from polyester.gen.marketoverview.v1 import marketoverview_pb2
from polyester.models.market import MarketOverviewEntry, MarketOverviewList, RollingWindowStats
from polyester.services.market_overview import AsyncMarketOverviewService
from polyester.types.money import Price
from tests.unit.support import CaptureUnary

SYMBOL = "BTC-USDT"
SYMBOL_ID = 1

WINDOWS = {
    "stats_1h": (74800000000000, 74950000000000, 74700000000000, 13),
    "stats_4h": (75200000000000, 75300000000000, 74600000000000, -39),
    "stats_7d": (68000000000000, 76167500000000, 67500000000000, 1014),
}


def _catalogs() -> CatalogManager:
    catalogs = CatalogManager()
    catalogs.hydrate_spot_config(
        {"pairs": [{"symbol": SYMBOL, "symbol_id": SYMBOL_ID, "base_quantity_scale": 8}]}
    )
    return catalogs


def _with_stats(**overrides: Any) -> marketoverview_pb2.MarketOverview:
    fields: dict[str, Any] = {
        "symbol_id": SYMBOL_ID,
        "last_price_ticks": 74900000000000,
        "open_24h_ticks": 73000000000000,
        "trade_count_24h": 18_446_744_073_709_551_000,
        "vwap_24h_ticks": 74512340000000,
        "open_utc_day_ticks": 74100000000000,
        **{
            name: marketoverview_pb2.RollingWindowStats(
                open_ticks=open_, high_ticks=high, low_ticks=low, change_bps=change
            )
            for name, (open_, high, low, change) in WINDOWS.items()
        },
    }
    fields.update(overrides)
    return marketoverview_pb2.MarketOverview(**fields)


def _without_stats() -> marketoverview_pb2.MarketOverview:
    return marketoverview_pb2.MarketOverview(symbol_id=SYMBOL_ID, last_price_ticks=74900000000000)


def _stats(row: MarketOverviewEntry) -> dict[str, Any]:
    return {
        name: getattr(row, name, "<missing>")
        for name in ("open_24h", "trade_count_24h", "vwap_24h", "open_utc_day", *WINDOWS)
    }


def _expected(symbol: str | None) -> dict[str, Any]:
    def price(ticks: int) -> Price:
        return Price.from_ticks(ticks, symbol=symbol)

    return {
        "open_24h": price(73000000000000),
        "trade_count_24h": 18_446_744_073_709_551_000,
        "vwap_24h": price(74512340000000),
        "open_utc_day": price(74100000000000),
        **{
            name: RollingWindowStats(
                open=price(open_), high=price(high), low=price(low), change_bps=change
            )
            for name, (open_, high, low, change) in WINDOWS.items()
        },
    }


NO_STATS = {
    "open_24h": None,
    "trade_count_24h": 0,
    "vwap_24h": None,
    "open_utc_day": None,
    "stats_1h": None,
    "stats_4h": None,
    "stats_7d": None,
}


def test_protobuf_decoder_keeps_the_stats() -> None:
    row = market_overview_entry_from_proto(_with_stats(), _catalogs())
    assert _stats(row) == _expected(SYMBOL)
    assert row.stats_7d is not None and row.stats_7d.open.format() == "68000"
    assert _stats(market_overview_entry_from_proto(_without_stats(), _catalogs())) == NO_STATS


def test_a_zero_vwap_is_sent_and_zero_window_prices_are_unset() -> None:
    row = market_overview_entry_from_proto(
        _with_stats(
            vwap_24h_ticks=0,
            stats_1h=marketoverview_pb2.RollingWindowStats(open_ticks=74800000000000),
        )
    )
    assert row.vwap_24h == Price.from_ticks(0)
    assert row.stats_1h == RollingWindowStats(open=Price.from_ticks(74800000000000))


@pytest.mark.parametrize("names", ["json", "proto"])
def test_json_decoder_keeps_the_stats(names: str) -> None:
    payload = MessageToDict(
        marketoverview_pb2.ListMarketOverviewResponse(markets=[_with_stats(), _without_stats()]),
        preserving_proto_field_name=names == "proto",
    )
    page = decode_market_overview_list(payload, _catalogs())
    assert _stats(page.markets[0]) == _expected(SYMBOL)
    assert _stats(page.markets[1]) == NO_STATS


async def test_list_keeps_the_stats() -> None:
    service = AsyncMarketOverviewService(MagicMock(), catalogs=_catalogs())
    capture = CaptureUnary(
        marketoverview_pb2.ListMarketOverviewResponse(markets=[_with_stats(), _without_stats()])
    )
    with patch("polyester.services.market_overview.unary_public_decoded", capture):
        page = await service.list(symbols=[SYMBOL], limit=2)
    assert _stats(page.markets[0]) == _expected(SYMBOL)
    assert _stats(page.markets[1]) == NO_STATS


def test_subscription_publications_keep_the_stats() -> None:
    payload = marketoverview_pb2.MarketOverviewBatch(
        markets=[_with_stats(), _without_stats()]
    ).SerializeToString()
    batch = decode_market_overview_batch_bytes(payload, _catalogs())
    assert _stats(batch.markets[0]) == _expected(SYMBOL)
    assert _stats(batch.markets[1]) == NO_STATS


# --- the managed subscription's merge ------------------------------------------

# Row versions: a buffered or drained row replaces the held one only with a
# greater version.
SNAPSHOT_VERSION = 1_800_000_000_123_456_789
OLDER_VERSION = SNAPSHOT_VERSION - 1_000
NEWER_VERSION = SNAPSHOT_VERSION + 1_000


def _merged_row(symbol_id: int, version: int, open_: int | None) -> MarketOverviewEntry:
    if open_ is None:
        return MarketOverviewEntry(symbol_id=symbol_id, version=version)
    price = Price.from_ticks(open_)
    return MarketOverviewEntry(
        symbol_id=symbol_id,
        version=version,
        open_24h=price,
        trade_count_24h=open_,
        vwap_24h=price,
        open_utc_day=price,
        stats_1h=RollingWindowStats(open=price, high=price, low=price, change_bps=1),
        stats_4h=RollingWindowStats(open=price, change_bps=4),
        stats_7d=RollingWindowStats(open=price, change_bps=7),
    )


async def test_the_merge_keeps_each_rows_stats(monkeypatch: pytest.MonkeyPatch) -> None:
    """The snapshot's, a buffered, a drained and a live row's stats are kept; a
    live row without stats leaves them unset, as the server sent it."""
    captured: dict[str, Any] = {}

    class _Stream:
        def __init__(self, **kwargs: Any) -> None:
            captured.update(kwargs)
            self.ready = False

        def is_ready(self) -> bool:
            return self.ready

        async def start(self) -> None:
            return None

        async def aclose(self) -> None:
            return None

    monkeypatch.setattr(
        "polyester.services.market_overview.AsyncSnapshotThenStreamSubscription", _Stream
    )
    views: list[list[MarketOverviewEntry]] = []
    service = AsyncMarketOverviewService(
        MagicMock(), catalogs=CatalogManager(), realtime=MagicMock()
    )
    sub = await service.create_subscription(on_event=views.append)

    def view() -> dict[int, MarketOverviewEntry]:
        return {row.symbol_id: row for row in views[-1]}

    captured["apply_snapshot"](
        MarketOverviewList(markets=[_merged_row(1, SNAPSHOT_VERSION, 100)]),
        [_merged_row(2, OLDER_VERSION, 200), _merged_row(1, OLDER_VERSION, 101)],
    )
    assert view()[1] == _merged_row(1, SNAPSHOT_VERSION, 100)
    assert view()[2] == _merged_row(2, OLDER_VERSION, 200)
    captured["apply_drained_publications"]([_merged_row(1, NEWER_VERSION, 300)])
    assert view()[1] == _merged_row(1, NEWER_VERSION, 300)
    captured["apply_live_publications"]([_merged_row(2, NEWER_VERSION, 400)])
    assert view()[2] == _merged_row(2, NEWER_VERSION, 400)
    # A newer version of the row: an equal one is the same row sent again.
    captured["apply_live_publications"]([_merged_row(1, NEWER_VERSION + 1, None)])
    assert view()[1] == _merged_row(1, NEWER_VERSION + 1, None)
    await sub.aclose()
