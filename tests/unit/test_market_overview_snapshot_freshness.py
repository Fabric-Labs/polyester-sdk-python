"""A Market Overview subscription merges buffered updates into its snapshot by
row version.

Publications that arrive while the snapshot loads are buffered and merged into
it once it is read, and so are those drained while it is being applied. Every
change to a row gives it a strictly greater ``version``. A buffered or drained
row replaces the held row for its market only when the held row has no version
(0) or the buffered row's version is greater, whatever the last-trade times,
and so does every live update after it. A market missing from the snapshot is
added.
"""

from __future__ import annotations

from typing import Any
from unittest.mock import MagicMock

import pytest
from google.protobuf import json_format

from polyester.catalogs import CatalogManager
from polyester.codecs.decode.market_overview import market_overview_entry_from_proto
from polyester.gen.marketoverview.v1 import marketoverview_pb2
from polyester.models.market import LivePriceBand, MarketOverviewEntry, MarketOverviewList
from polyester.services.market_overview import AsyncMarketOverviewService
from polyester.types.money import Price

TRADE = "1795721087978971514"
V_SNAPSHOT = 1_800_000_000_123_456_789
V_OLDER = V_SNAPSHOT - 1_000
V_NEWER = V_SNAPSHOT + 1_000


def _band(update_id: int) -> LivePriceBand:
    return LivePriceBand(symbol_id=1, state="active", epoch=1, update_id=update_id)


def _row(
    symbol_id: int, version: int, last: int, *, trade_ts: str = TRADE, band: int = 0, **fields: Any
) -> MarketOverviewEntry:
    return MarketOverviewEntry(
        symbol_id=symbol_id,
        last_price=Price.from_ticks(last),
        last_trade_ts_ns=trade_ts,
        price_band=_band(band) if band else None,
        version=version,
        **fields,
    )


async def _merge(
    monkeypatch: pytest.MonkeyPatch,
    snapshot: list[MarketOverviewEntry],
    buffered: list[MarketOverviewEntry],
    drained: list[MarketOverviewEntry] | None = None,
    live: list[MarketOverviewEntry] | None = None,
    live_while_refreshing: list[MarketOverviewEntry] | None = None,
) -> dict[int, MarketOverviewEntry]:
    """The last view a subscription emits, merging ``buffered`` into ``snapshot``.

    Like the snapshot engine, the fake applies the snapshot with the
    publications buffered while it loaded, then ``drained``, the ones that
    arrived while it was being applied, through ``apply_drained_publications``
    before it is ready, then marks it ready and applies ``live``.
    ``live_while_refreshing`` were dispatched live, but a refresh marks the
    stream not ready before their callback runs.
    """
    captured: dict[str, Any] = {}

    class _Stream:
        def __init__(self, **kwargs: Any) -> None:
            captured.update(kwargs)
            self.ready = False

        def is_ready(self) -> bool:
            return self.ready

        async def start(self) -> None:
            captured["apply_snapshot"](MarketOverviewList(markets=snapshot), buffered)
            if drained:
                captured["apply_drained_publications"](drained)
            self.ready = True
            if live:
                captured["apply_live_publications"](live)
            if live_while_refreshing:
                self.ready = False
                captured["apply_live_publications"](live_while_refreshing)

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
    await sub.aclose()
    return {row.symbol_id: row for row in views[-1]}


@pytest.mark.parametrize("trade_ts", [TRADE, ""], ids=["traded", "no-trade"])
async def test_an_older_version_with_an_equal_trade_time_does_not_replace_the_snapshot_row(
    monkeypatch: pytest.MonkeyPatch, trade_ts: str
) -> None:
    view = await _merge(
        monkeypatch,
        snapshot=[_row(1, V_SNAPSHOT, 61_000, trade_ts=trade_ts, band=200)],
        buffered=[_row(1, V_OLDER, 60_000, trade_ts=trade_ts, band=100)],
    )
    assert view[1].version == V_SNAPSHOT
    assert view[1].price_band is not None and view[1].price_band.update_id == 200
    assert view[1].last_price == Price.from_ticks(61_000)


async def test_an_older_version_drained_while_the_snapshot_is_applied_does_not_replace_it(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    view = await _merge(
        monkeypatch,
        snapshot=[_row(1, V_SNAPSHOT, 61_000)],
        buffered=[],
        drained=[_row(1, V_OLDER, 60_000)],
    )
    assert view[1].version == V_SNAPSHOT
    assert view[1].last_price == Price.from_ticks(61_000)


async def test_a_newer_version_replaces_the_snapshot_row(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    view = await _merge(
        monkeypatch,
        snapshot=[_row(1, V_SNAPSHOT, 61_000, band=100, index_price=Price.from_ticks(60_990))],
        buffered=[_row(1, V_NEWER, 61_000, band=200, index_price=Price.from_ticks(61_005))],
    )
    assert view[1].version == V_NEWER
    assert view[1].price_band is not None and view[1].price_band.update_id == 200
    assert view[1].index_price == Price.from_ticks(61_005)


async def test_a_newer_version_with_an_older_trade_time_still_replaces_the_snapshot_row(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    view = await _merge(
        monkeypatch,
        snapshot=[_row(1, V_SNAPSHOT, 61_000)],
        buffered=[_row(1, V_NEWER, 60_000, trade_ts="1795721087185742363")],
    )
    assert view[1].version == V_NEWER


async def test_an_equal_version_does_not_replace_the_snapshot_row(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    view = await _merge(
        monkeypatch,
        snapshot=[_row(1, V_SNAPSHOT, 61_000, index_price=Price.from_ticks(60_990))],
        buffered=[_row(1, V_SNAPSHOT, 61_000, index_price=Price.from_ticks(61_005))],
    )
    assert view[1].index_price == Price.from_ticks(60_990)


@pytest.mark.parametrize("incoming", [V_OLDER, 0], ids=["versioned", "unversioned"])
async def test_a_held_row_without_a_version_takes_the_incoming_row(
    monkeypatch: pytest.MonkeyPatch, incoming: int
) -> None:
    view = await _merge(
        monkeypatch,
        snapshot=[_row(1, 0, 61_000, band=200)],
        buffered=[_row(1, incoming, 60_000, band=100)],
    )
    assert view[1].version == incoming
    assert view[1].last_price == Price.from_ticks(60_000)


async def test_an_incoming_row_without_a_version_does_not_replace_a_versioned_row(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    view = await _merge(
        monkeypatch,
        snapshot=[_row(1, V_SNAPSHOT, 61_000)],
        buffered=[_row(1, 0, 60_000)],
    )
    assert view[1].version == V_SNAPSHOT
    assert view[1].last_price == Price.from_ticks(61_000)


async def test_buffered_markets_missing_from_the_snapshot_are_added(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    view = await _merge(
        monkeypatch,
        snapshot=[_row(1, V_SNAPSHOT, 61_000)],
        buffered=[_row(2, V_OLDER, 3_000), _row(1, V_OLDER, 60_000)],
    )
    assert set(view) == {1, 2}
    assert view[1].version == V_SNAPSHOT


async def test_an_older_live_row_after_a_newer_one_is_skipped(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    view = await _merge(
        monkeypatch,
        snapshot=[_row(1, V_SNAPSHOT, 61_000)],
        buffered=[],
        live=[_row(1, V_NEWER, 62_000), _row(1, V_NEWER - 1, 60_000)],
    )
    assert view[1].version == V_NEWER
    assert view[1].last_price == Price.from_ticks(62_000)


async def test_an_equal_version_live_resend_is_skipped(monkeypatch: pytest.MonkeyPatch) -> None:
    view = await _merge(
        monkeypatch,
        snapshot=[_row(1, V_SNAPSHOT, 61_000, index_price=Price.from_ticks(60_990))],
        buffered=[],
        live=[_row(1, V_SNAPSHOT, 61_000, index_price=Price.from_ticks(61_005))],
    )
    assert view[1].index_price == Price.from_ticks(60_990)


async def test_a_newer_live_row_applies(monkeypatch: pytest.MonkeyPatch) -> None:
    view = await _merge(
        monkeypatch,
        snapshot=[_row(1, V_SNAPSHOT, 61_000, band=100)],
        buffered=[],
        live=[_row(1, V_NEWER, 62_000, band=200)],
    )
    assert view[1].version == V_NEWER
    assert view[1].price_band is not None and view[1].price_band.update_id == 200


@pytest.mark.parametrize("incoming", [V_OLDER, 0], ids=["versioned", "unversioned"])
async def test_a_held_row_without_a_version_takes_any_live_row(
    monkeypatch: pytest.MonkeyPatch, incoming: int
) -> None:
    view = await _merge(
        monkeypatch,
        snapshot=[_row(1, 0, 61_000)],
        buffered=[],
        live=[_row(1, incoming, 60_000)],
    )
    assert view[1].version == incoming
    assert view[1].last_price == Price.from_ticks(60_000)


async def test_a_live_row_without_a_version_does_not_replace_a_versioned_row(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    view = await _merge(
        monkeypatch,
        snapshot=[_row(1, V_SNAPSHOT, 61_000)],
        buffered=[],
        live=[_row(1, 0, 60_000)],
    )
    assert view[1].version == V_SNAPSHOT


async def test_a_live_dispatched_row_applies_even_if_a_refresh_starts_before_it(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    # The engine dispatched it live; readiness at callback time does not matter,
    # only its version.
    view = await _merge(
        monkeypatch,
        snapshot=[_row(1, V_SNAPSHOT, 61_000)],
        buffered=[],
        live_while_refreshing=[_row(1, V_NEWER, 62_000)],
    )
    assert view[1].version == V_NEWER


def test_the_version_reads_from_binary_and_protojson() -> None:
    message = marketoverview_pb2.MarketOverview(symbol_id=1, version=V_SNAPSHOT)
    assert market_overview_entry_from_proto(message).version == V_SNAPSHOT
    as_json = json_format.MessageToDict(message)
    assert as_json["version"] == str(V_SNAPSHOT)
    parsed = json_format.ParseDict(as_json, marketoverview_pb2.MarketOverview())
    assert market_overview_entry_from_proto(parsed).version == V_SNAPSHOT
    unset = marketoverview_pb2.MarketOverview(symbol_id=1)
    assert market_overview_entry_from_proto(unset).version == 0
