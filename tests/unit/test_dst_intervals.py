"""Time intervals are measured between instants, not wall-clock readings.

Python compares and subtracts two aware datetimes that share one ``tzinfo``
by their wall-clock fields, ignoring the UTC offset. Across a daylight-saving
fall-back that is wrong by the hour the clock repeats: in Europe/Berlin on
2026-10-25, 02:45+02:00 (00:45 UTC) comes 30 minutes before 02:15+01:00
(01:15 UTC), yet reads 30 minutes after it. A real 30-minute interval was
refused, the reversed one was sent, and the heatmap's default start (5 minutes
before the end) became 65 minutes. Every interval is now checked in UTC, so a
zone's times and the same instants in UTC behave the same.
"""

from __future__ import annotations

from collections.abc import Callable
from datetime import UTC, datetime, timedelta
from typing import Any
from zoneinfo import ZoneInfo

import pytest
from pytest_httpserver import HTTPServer
from werkzeug import Request, Response

from polyester import AsyncPolyester
from polyester.errors import PolyesterValidationError
from polyester.gen.auth.v1.activity_pb2 import ListAccountActivityRequest
from polyester.gen.ledger.read.v1 import statement_export_pb2 as export_pb2
from polyester.gen.marketdata.v1 import heatmap_pb2
from tests.hardening_support import make_test_credentials

_CREDS = make_test_credentials()
_BERLIN = ZoneInfo("Europe/Berlin")

# 2026-10-25 in Berlin: 03:00 CEST (+02:00) falls back to 02:00 CET (+01:00),
# so 02:00 to 03:00 happens twice. fold=0 is the first pass, fold=1 the second.
_FIRST = datetime(2026, 10, 25, 2, 45, tzinfo=_BERLIN)  # 00:45 UTC
_SECOND = datetime(2026, 10, 25, 2, 15, tzinfo=_BERLIN, fold=1)  # 01:15 UTC


def _utc(value: datetime) -> datetime:
    return value.astimezone(UTC)


def test_the_fall_back_instants_are_30_minutes_apart_but_read_reversed() -> None:
    assert _utc(_SECOND) - _utc(_FIRST) == timedelta(minutes=30)
    # The wall-clock reading the SDK must not use:
    wall_clock = _SECOND - _FIRST
    assert wall_clock == timedelta(minutes=-30)


# (start, end): the same instants in Berlin time and in UTC.
_VALID = {
    "Berlin": (_FIRST, _SECOND),
    "UTC": (_utc(_FIRST), _utc(_SECOND)),
}
_REVERSED = {
    "Berlin": (_SECOND, _FIRST),
    "UTC": (_utc(_SECOND), _utc(_FIRST)),
}


def _serve(httpserver: HTTPServer, path: str, request_type: Any) -> list[Any]:
    """Keep every request sent to ``path``, decoded, and fail it."""
    sent: list[Any] = []

    def handler(request: Request) -> Response:
        sent.append(request_type.FromString(request.get_data()))
        return Response("{}", status=500, content_type="application/json")

    httpserver.expect_request(path).respond_with_handler(handler)
    return sent


def _client(httpserver: HTTPServer) -> AsyncPolyester:
    return AsyncPolyester(
        api_url=httpserver.url_for("").rstrip("/"),
        api_key_id=_CREDS.key_id,
        api_private_key=_CREDS.private_key,
        hydrate_catalogs=False,
    )


async def _sent_past_validation(call: Callable[[], Any]) -> None:
    """``call`` is sent: it fails only on the test server's answer."""
    with pytest.raises(Exception) as caught:
        await call()
    assert not isinstance(caught.value, PolyesterValidationError), caught.value


def _seconds(value: datetime) -> int:
    return int(value.timestamp())


# --- statements.create_export --------------------------------------------------------------------

_EXPORT_PATH = "/ledger.read.v1.StatementExportService/CreateStatementExport"


def _export(client: AsyncPolyester, start: datetime, end: datetime) -> Any:
    return client.statements.create_export(
        type="ledger", start_time=start, end_time=end, idempotency_key="export-1"
    )


@pytest.mark.parametrize("zone", list(_VALID))
async def test_statement_export_sends_a_real_30_minute_interval(
    httpserver: HTTPServer, zone: str
) -> None:
    sent = _serve(httpserver, _EXPORT_PATH, export_pb2.CreateStatementExportRequest)
    start, end = _VALID[zone]
    async with _client(httpserver) as client:
        await _sent_past_validation(lambda: _export(client, start, end))
    assert [(m.start_time.seconds, m.end_time.seconds) for m in sent] == [
        (_seconds(_FIRST), _seconds(_SECOND))
    ]


@pytest.mark.parametrize("zone", list(_REVERSED))
async def test_statement_export_refuses_a_reversed_interval_before_sending(
    httpserver: HTTPServer, zone: str
) -> None:
    sent = _serve(httpserver, _EXPORT_PATH, export_pb2.CreateStatementExportRequest)
    start, end = _REVERSED[zone]
    async with _client(httpserver) as client:
        with pytest.raises(PolyesterValidationError, match="^end_time must be after start_time"):
            await _export(client, start, end)
    assert sent == []
    assert httpserver.log == []


# 2026-10-26 is after Berlin's fall-back (+01:00); 2027-10-27 is before the
# next one (+02:00). The longest period, 366 days, ends an hour later on the
# wall clock than it starts.
_YEAR_START = datetime(2026, 10, 26, 12, tzinfo=_BERLIN)
_YEAR_END = _utc(_YEAR_START) + timedelta(days=366)


@pytest.mark.parametrize("zone", [_BERLIN, UTC], ids=["Berlin", "UTC"])
async def test_statement_export_longest_period_is_366_days_of_real_time(
    httpserver: HTTPServer, zone: Any
) -> None:
    sent = _serve(httpserver, _EXPORT_PATH, export_pb2.CreateStatementExportRequest)
    start, end = _YEAR_START.astimezone(zone), _YEAR_END.astimezone(zone)
    async with _client(httpserver) as client:
        await _sent_past_validation(lambda: _export(client, start, end))
        with pytest.raises(PolyesterValidationError, match="at most 366 days after it"):
            await _export(client, start, end + timedelta(microseconds=1))
    assert len(sent) == 1


# --- sub_accounts.list_account_activity ----------------------------------------------------------

_ACTIVITY_PATH = "/auth.v1.AccountActivityService/ListAccountActivity"


def _activity(client: AsyncPolyester, start: datetime, end: datetime) -> Any:
    return client.sub_accounts.list_account_activity(start_time=start, end_time=end)


@pytest.mark.parametrize("zone", list(_VALID))
async def test_account_activity_sends_a_real_30_minute_interval(
    httpserver: HTTPServer, zone: str
) -> None:
    sent = _serve(httpserver, _ACTIVITY_PATH, ListAccountActivityRequest)
    start, end = _VALID[zone]
    async with _client(httpserver) as client:
        await _sent_past_validation(lambda: _activity(client, start, end))
    assert [(m.start_time.seconds, m.end_time.seconds) for m in sent] == [
        (_seconds(_FIRST), _seconds(_SECOND))
    ]


@pytest.mark.parametrize("zone", list(_REVERSED))
async def test_account_activity_refuses_a_reversed_interval_before_sending(
    httpserver: HTTPServer, zone: str
) -> None:
    sent = _serve(httpserver, _ACTIVITY_PATH, ListAccountActivityRequest)
    start, end = _REVERSED[zone]
    async with _client(httpserver) as client:
        with pytest.raises(PolyesterValidationError, match="^end_time must be after start_time$"):
            await _activity(client, start, end)
    assert sent == []
    assert httpserver.log == []


# --- heatmap.get ---------------------------------------------------------------------------------

_HEATMAP_PATH = "/marketdata.v1.HeatmapService/GetOrderbookHeatmap"


def _serve_heatmap(httpserver: HTTPServer) -> list[heatmap_pb2.GetOrderbookHeatmapRequest]:
    sent: list[heatmap_pb2.GetOrderbookHeatmapRequest] = []

    def handler(request: Request) -> Response:
        message = heatmap_pb2.GetOrderbookHeatmapRequest.FromString(request.get_data())
        sent.append(message)
        reply = heatmap_pb2.GetOrderbookHeatmapResponse(symbol_id=1, depth=message.depth)
        return Response(reply.SerializeToString(), status=200, content_type="application/proto")

    httpserver.expect_request(_HEATMAP_PATH, method="POST").respond_with_handler(handler)
    return sent


def _span(message: heatmap_pb2.GetOrderbookHeatmapRequest) -> tuple[int, int]:
    return (message.time_range.start_time.seconds, message.time_range.end_time.seconds)


# 02:03 on the second pass: 01:03 UTC. Five minutes earlier is 00:58 UTC,
# 02:58 on the first pass, not 01:58+02:00 (23:58 UTC).
_HEATMAP_END = datetime(2026, 10, 25, 2, 3, tzinfo=_BERLIN, fold=1)


@pytest.mark.parametrize("zone", [_BERLIN, UTC], ids=["Berlin", "UTC"])
async def test_heatmap_default_start_is_5_minutes_of_real_time(
    httpserver: HTTPServer, zone: Any
) -> None:
    sent = _serve_heatmap(httpserver)
    end = _HEATMAP_END.astimezone(zone)
    async with AsyncPolyester(
        api_url=httpserver.url_for("").rstrip("/"), hydrate_catalogs=False
    ) as client:
        await client.heatmap.get(symbol_id=1, end_time=end)
    assert [_span(m) for m in sent] == [(_seconds(end) - 300, _seconds(end))]


@pytest.mark.parametrize("zone", list(_VALID))
async def test_heatmap_sends_a_real_30_minute_interval(httpserver: HTTPServer, zone: str) -> None:
    sent = _serve_heatmap(httpserver)
    start, end = _VALID[zone]
    async with AsyncPolyester(
        api_url=httpserver.url_for("").rstrip("/"), hydrate_catalogs=False
    ) as client:
        await client.heatmap.get(symbol_id=1, start_time=start, end_time=end)
    assert [_span(m) for m in sent] == [(_seconds(_FIRST), _seconds(_SECOND))]


@pytest.mark.parametrize("continuation", [False, True], ids=["first page", "continuation"])
@pytest.mark.parametrize("zone", list(_REVERSED))
async def test_heatmap_refuses_a_reversed_interval_before_sending(
    httpserver: HTTPServer, zone: str, continuation: bool
) -> None:
    sent = _serve_heatmap(httpserver)
    start, end = _REVERSED[zone]
    page_token = "next" if continuation else ""
    async with AsyncPolyester(
        api_url=httpserver.url_for("").rstrip("/"), hydrate_catalogs=False
    ) as client:
        with pytest.raises(
            PolyesterValidationError, match="^end_time must not be before start_time$"
        ):
            await client.heatmap.get(
                symbol_id=1, start_time=start, end_time=end, page_token=page_token
            )
        with pytest.raises(
            PolyesterValidationError, match="^end_time must not be before from_ts_sec$"
        ):
            await client.heatmap.get(
                symbol_id=1, from_ts_sec=_seconds(start), end_time=end, page_token=page_token
            )
    assert sent == []
    assert httpserver.log == []
