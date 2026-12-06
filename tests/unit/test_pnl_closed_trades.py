"""Profit and loss on the devnet 0.94.2 contract: completed sells, their win
rate, the trailing Sharpe sample and an explicit UTC range for trading
statistics.

``GetTradingStatisticsRequest`` selects its period with exactly one of a fixed
``window`` and a ``range`` (``TradingStatisticsRange``), a oneof. The closed
figures are optional: absent before their first publication (notice
``closed_trades_pending_publication``), and a zero count with
``closed_trades_as_of`` means no qualifying close. Both keep their presence.
"""

from __future__ import annotations

import asyncio
from datetime import UTC, date, datetime, timedelta, timezone
from decimal import Decimal
from typing import Any

import pytest
from google.protobuf.timestamp_pb2 import Timestamp

from polyester import Polyester
from polyester.codecs.decode.pnl import (
    daily_profit_and_loss_page_from_proto,
    trading_statistics_from_proto,
)
from polyester.errors import PolyesterResponseContractError, PolyesterValidationError
from polyester.gen.pnl.v1 import pnl_pb2
from polyester.services.pnl import AsyncProfitAndLossService
from tests.hardening_support import HttpScript, MockHttpServer, ParsedRequest
from tests.unit.test_contract_74b89c5 import _CREDS, _client, _reply, _request

_AS_OF = datetime(2026, 12, 4, 9, 0, 5, tzinfo=UTC)
_CLOSED_AS_OF = datetime(2026, 12, 4, 8, 59, 58, tzinfo=UTC)
_COVERAGE = datetime(2026, 11, 2, 13, 30, tzinfo=UTC)


def _ts(value: datetime) -> Timestamp:
    ts = Timestamp()
    ts.FromDatetime(value)
    return ts


def _stats(**fields: Any) -> pnl_pb2.GetTradingStatisticsResponse:
    return pnl_pb2.GetTradingStatisticsResponse(
        window_start=_ts(datetime(2026, 12, 1, tzinfo=UTC)),
        as_of=_ts(_AS_OF),
        trade_count=9,
        volume_usd="900",
        fees_usd="0.9",
        realized_pnl_usd="12.5",
        return_days=3,
        **fields,
    )


def _closed_stats() -> pnl_pb2.GetTradingStatisticsResponse:
    return _stats(
        closed_trade_count=4,
        winning_trade_count=3,
        untracked_closed_trade_count=1,
        pre_coverage_closed_trade_count=2,
        unvalued_closed_trade_count=0,
        win_rate_pct="75",
        best_closed_trade_pnl_usd="20.000000000000000001",
        worst_closed_trade_pnl_usd="-7.5",
        closed_trades_as_of=_ts(_CLOSED_AS_OF),
        coverage_start_time=_ts(_COVERAGE),
        sharpe="1.83",
        sharpe_days=30,
    )


# --- GetTradingStatistics: window or range -------------------------------------------------


@pytest.mark.parametrize("wire_format", ["binary", "json"])
async def test_statistics_range_sends_its_utc_days_and_no_window(wire_format: str) -> None:
    def answer(req: ParsedRequest) -> HttpScript:
        assert req.path.endswith("/pnl.v1.ProfitAndLossService/GetTradingStatistics")
        return _reply(_closed_stats(), req)

    async with _client(answer, wire_format=wire_format) as (client, requests):
        await client.pnl.get_trading_statistics(start=date(2026, 12, 1), end=date(2026, 12, 3))

    request = _request(requests[0], pnl_pb2.GetTradingStatisticsRequest)
    assert request.WhichOneof("period") == "range"
    assert not request.HasField("window")
    assert request.range.start_time.ToDatetime(tzinfo=UTC) == datetime(2026, 12, 1, tzinfo=UTC)
    assert request.range.end_time.ToDatetime(tzinfo=UTC) == datetime(2026, 12, 3, tzinfo=UTC)


async def test_statistics_range_without_end_reads_through_the_latest_day() -> None:
    async with _client(lambda req: _reply(_stats(), req)) as (client, requests):
        # An aware datetime at 00:00 UTC in another zone names the same day.
        start = datetime(2026, 12, 1, 1, tzinfo=timezone(timedelta(hours=1)))
        await client.pnl.get_trading_statistics(start=start)

    request = _request(requests[0], pnl_pb2.GetTradingStatisticsRequest)
    assert request.WhichOneof("period") == "range"
    assert request.range.start_time.ToDatetime(tzinfo=UTC) == datetime(2026, 12, 1, tzinfo=UTC)
    assert not request.range.HasField("end_time")


async def test_statistics_window_is_still_sent_as_the_window() -> None:
    async with _client(lambda req: _reply(_stats(), req)) as (client, requests):
        await client.pnl.get_trading_statistics(window="7d")

    request = _request(requests[0], pnl_pb2.GetTradingStatisticsRequest)
    assert request.WhichOneof("period") == "window"
    assert request.window == pnl_pb2.PROFIT_AND_LOSS_WINDOW_DAYS_7


@pytest.mark.parametrize(
    ("kwargs", "match"),
    [
        ({}, "exactly one of window or start"),
        ({"window": "7d", "start": date(2026, 12, 1)}, "exactly one of window or start"),
        ({"end": date(2026, 12, 3)}, "end needs start"),
        ({"window": "7d", "end": date(2026, 12, 3)}, "end needs start"),
        ({"start": date(2026, 12, 3), "end": date(2026, 12, 3)}, "end must be after start"),
        ({"start": date(2026, 12, 3), "end": date(2026, 12, 1)}, "end must be after start"),
        ({"start": datetime(2026, 12, 1)}, "naive"),
        ({"start": datetime(2026, 12, 1, 12, tzinfo=UTC)}, "00:00 UTC"),
        ({"start": date(2026, 12, 1), "end": datetime(2026, 12, 3, 1, tzinfo=UTC)}, "00:00 UTC"),
        ({"start": "2026-12-01"}, "start must be a date"),
    ],
)
async def test_statistics_period_is_refused_before_sending(kwargs: Any, match: str) -> None:
    async with _client(lambda _req: HttpScript.not_found()) as (client, requests):
        with pytest.raises(PolyesterValidationError, match=match):
            await client.pnl.get_trading_statistics(**kwargs)
    assert requests == []


async def test_sync_statistics_take_the_same_range() -> None:
    requests: list[ParsedRequest] = []

    async def handler(req: ParsedRequest) -> HttpScript:
        requests.append(req)
        return _reply(_closed_stats(), req)

    http = await MockHttpServer.spawn(handler)

    def run():
        client = Polyester(
            api_url=http.base_url,
            api_key_id=_CREDS.key_id,
            api_private_key=_CREDS.private_key,
            hydrate_catalogs=False,
        )
        try:
            with pytest.raises(PolyesterValidationError, match="exactly one of window or start"):
                client.pnl.get_trading_statistics(window="30d", start=date(2026, 12, 1))
            return client.pnl.get_trading_statistics(start=date(2026, 12, 1))
        finally:
            client.close()

    try:
        stats = await asyncio.to_thread(run)
    finally:
        await http.aclose()

    (sent,) = requests
    request = _request(sent, pnl_pb2.GetTradingStatisticsRequest)
    assert request.WhichOneof("period") == "range"
    assert stats.closed_trade_count == 4


# --- closed sells -------------------------------------------------------------------------


def test_statistics_read_closed_sells_their_win_rate_and_sharpe_sample() -> None:
    stats = trading_statistics_from_proto(_closed_stats())

    assert stats.closed_trade_count == 4
    assert stats.winning_trade_count == 3
    assert stats.untracked_closed_trade_count == 1
    assert stats.pre_coverage_closed_trade_count == 2
    # A count the server sent as zero is zero, not unknown.
    assert stats.unvalued_closed_trade_count == 0
    assert stats.win_rate_pct == Decimal("75")
    assert stats.best_closed_trade_pnl_usd == Decimal("20.000000000000000001")
    assert stats.worst_closed_trade_pnl_usd == Decimal("-7.5")
    assert stats.closed_trades_as_of == _CLOSED_AS_OF
    assert stats.coverage_start_time == _COVERAGE
    assert stats.sharpe == Decimal("1.83")
    assert stats.sharpe_days == 30


def test_statistics_before_the_first_closed_publication_keep_every_figure_unknown() -> None:
    reply = _stats(notices=[pnl_pb2.PROFIT_AND_LOSS_NOTICE_CLOSED_TRADES_PENDING_PUBLICATION])
    stats = trading_statistics_from_proto(reply)

    assert stats.notices == ["closed_trades_pending_publication"]
    assert (
        stats.closed_trade_count,
        stats.winning_trade_count,
        stats.untracked_closed_trade_count,
        stats.pre_coverage_closed_trade_count,
        stats.unvalued_closed_trade_count,
        stats.win_rate_pct,
        stats.best_closed_trade_pnl_usd,
        stats.worst_closed_trade_pnl_usd,
        stats.closed_trades_as_of,
        stats.coverage_start_time,
    ) == (None,) * 10
    assert stats.sharpe_days == 0


def test_statistics_with_no_qualifying_close_read_zero_with_their_timestamp() -> None:
    stats = trading_statistics_from_proto(
        _stats(closed_trade_count=0, winning_trade_count=0, closed_trades_as_of=_ts(_AS_OF))
    )

    assert (stats.closed_trade_count, stats.winning_trade_count) == (0, 0)
    # No win rate over zero closed sells.
    assert stats.win_rate_pct is None
    assert stats.closed_trades_as_of == _AS_OF


def test_closed_trade_coverage_unavailable_is_a_notice() -> None:
    reply = _stats(
        notices=[
            pnl_pb2.PROFIT_AND_LOSS_NOTICE_CLOSED_TRADE_COVERAGE_UNAVAILABLE,
            pnl_pb2.PROFIT_AND_LOSS_NOTICE_SHARPE_INSUFFICIENT_DAYS,
        ]
    )
    assert trading_statistics_from_proto(reply).notices == [
        "closed_trade_coverage_unavailable",
        "sharpe_insufficient_days",
    ]


@pytest.mark.parametrize(
    "field", ["win_rate_pct", "best_closed_trade_pnl_usd", "worst_closed_trade_pnl_usd"]
)
@pytest.mark.parametrize("text", ["", "75%", "1e2", "NaN"], ids=repr)
def test_a_closed_figure_that_is_not_a_decimal_is_a_contract_violation(
    field: str, text: str
) -> None:
    reply = _closed_stats()
    setattr(reply, field, text)
    with pytest.raises(PolyesterResponseContractError, match=field):
        trading_statistics_from_proto(reply)


# --- ListDailyProfitAndLoss ---------------------------------------------------------------


def _day(day: int, **fields: Any) -> pnl_pb2.DailyProfitAndLoss:
    return pnl_pb2.DailyProfitAndLoss(
        day=_ts(datetime(2026, 12, day, tzinfo=UTC)),
        realized_pnl_usd="0",
        fees_usd="0",
        volume_usd="0",
        **fields,
    )


def test_daily_rows_read_closed_sells_drawdown_and_trailing_sharpe() -> None:
    page = daily_profit_and_loss_page_from_proto(
        pnl_pb2.ListDailyProfitAndLossResponse(
            days=[
                _day(
                    1,
                    closed_trade_count=2,
                    winning_trade_count=1,
                    untracked_closed_trade_count=0,
                    pre_coverage_closed_trade_count=1,
                    unvalued_closed_trade_count=3,
                    win_rate_pct="50",
                    max_drawdown_pct="1.25",
                    sharpe="-0.4",
                    sharpe_days=14,
                ),
                _day(2, notices=[pnl_pb2.PROFIT_AND_LOSS_NOTICE_CLOSED_TRADES_PENDING_PUBLICATION]),
            ],
            as_of=_ts(_AS_OF),
            closed_trades_as_of=_ts(_CLOSED_AS_OF),
        )
    )

    assert page.as_of == _AS_OF
    assert page.closed_trades_as_of == _CLOSED_AS_OF
    first, second = page.days
    assert (
        first.closed_trade_count,
        first.winning_trade_count,
        first.untracked_closed_trade_count,
        first.pre_coverage_closed_trade_count,
        first.unvalued_closed_trade_count,
    ) == (2, 1, 0, 1, 3)
    assert first.win_rate_pct == Decimal("50")
    assert first.max_drawdown_pct == Decimal("1.25")
    assert first.sharpe == Decimal("-0.4")
    assert first.sharpe_days == 14
    assert second.notices == ["closed_trades_pending_publication"]
    assert (
        second.closed_trade_count,
        second.winning_trade_count,
        second.untracked_closed_trade_count,
        second.pre_coverage_closed_trade_count,
        second.unvalued_closed_trade_count,
        second.win_rate_pct,
        second.max_drawdown_pct,
        second.sharpe,
    ) == (None,) * 8
    assert second.sharpe_days == 0


def test_daily_page_before_the_first_closed_publication_has_no_closed_timestamp() -> None:
    page = daily_profit_and_loss_page_from_proto(
        pnl_pb2.ListDailyProfitAndLossResponse(days=[_day(1)], as_of=_ts(_AS_OF))
    )
    assert page.closed_trades_as_of is None


@pytest.mark.parametrize("field", ["win_rate_pct", "max_drawdown_pct", "sharpe"])
def test_a_daily_closed_figure_that_is_not_a_decimal_is_a_contract_violation(field: str) -> None:
    reply = pnl_pb2.ListDailyProfitAndLossResponse(days=[_day(1, **{field: "n/a"})])
    with pytest.raises(PolyesterResponseContractError, match=field):
        daily_profit_and_loss_page_from_proto(reply)


# --- ListDailyProfitAndLoss: freshness is per page ------------------------------------------

_LATER_AS_OF = _AS_OF + timedelta(minutes=5)
_LATER_CLOSED_AS_OF = _CLOSED_AS_OF + timedelta(minutes=5)


def _daily_pages(req: ParsedRequest) -> HttpScript:
    # The second page was published after the first: each carries its own times.
    if not _request(req, pnl_pb2.ListDailyProfitAndLossRequest).page_token:
        page = pnl_pb2.ListDailyProfitAndLossResponse(
            days=[_day(1), _day(2)],
            next_page_token="p2",
            as_of=_ts(_AS_OF),
            closed_trades_as_of=_ts(_CLOSED_AS_OF),
        )
    else:
        page = pnl_pb2.ListDailyProfitAndLossResponse(
            days=[_day(3)],
            as_of=_ts(_LATER_AS_OF),
            closed_trades_as_of=_ts(_LATER_CLOSED_AS_OF),
        )
    return _reply(page, req)


async def test_daily_freshness_is_read_per_page_and_iter_daily_yields_rows_only() -> None:
    start, end = date(2026, 12, 1), date(2026, 12, 4)
    async with _client(_daily_pages) as (client, _requests):
        freshness = []
        token = None
        while True:
            page = await client.pnl.list_daily(start=start, end=end, page_token=token)
            freshness.append(
                ([day.day.day for day in page.days], page.as_of, page.closed_trades_as_of)
            )
            token = page.next_page_token
            if not token:
                break
        rows = [day async for day in client.pnl.iter_daily(start=start, end=end)]

    assert freshness == [
        ([1, 2], _AS_OF, _CLOSED_AS_OF),
        ([3], _LATER_AS_OF, _LATER_CLOSED_AS_OF),
    ]
    assert [type(row).__name__ for row in rows] == ["DailyProfitAndLoss"] * 3
    assert [row.day.day for row in rows] == [1, 2, 3]


def test_iter_daily_docs_send_freshness_readers_to_list_daily() -> None:
    doc = " ".join((AsyncProfitAndLossService.iter_daily.__doc__ or "").split())
    assert "yields DailyProfitAndLoss rows only" in doc
    assert "pages published at different times" in doc
    assert "list_daily" in doc and "as_of" in doc and "closed_trades_as_of" in doc
