"""Public trades bounded to the nanosecond: ``start_ts_ns`` / ``end_ts_ns``.

A trade's ``ts_ns`` (13:39:53.193339465Z) cannot be sent as a ``datetime``
bound without losing its last 465 ns. ``market_data.get_trades`` takes the
bounds as Unix nanoseconds too, as ``trades.list`` does, and maps them to the
request's inclusive ``start_time`` / ``end_time`` Timestamps exactly. Each
call is captured before sending; nothing is live.
"""

from __future__ import annotations

from datetime import UTC, datetime
from typing import Any
from unittest.mock import MagicMock, patch

import pytest

from polyester import Polyester
from polyester.catalogs import CatalogManager
from polyester.errors import PolyesterValidationError
from polyester.gen.marketdata.v1 import marketdata_pb2
from polyester.services.market_data import AsyncMarketDataService
from tests.unit.support import CaptureUnary

# 2026-11-30T13:39:53.193339465Z, a trade's ts_ns.
TRADE_TS_NS = 1_796_045_993_193_339_465
TRADE_SECONDS, TRADE_NANOS = divmod(TRADE_TS_NS, 1_000_000_000)
PAIRS = {"pairs": [{"symbol": "BTC-USDT", "symbol_id": 1, "base_quantity_scale": 8}]}


def _service() -> AsyncMarketDataService:
    catalogs = CatalogManager()
    catalogs.hydrate_spot_config(PAIRS)
    return AsyncMarketDataService(MagicMock(), catalogs)


async def _request(**kwargs: Any) -> marketdata_pb2.GetTradesRequest:
    capture = CaptureUnary(marketdata_pb2.GetTradesResponse())
    with patch("polyester.services.market_data.unary_public_decoded", capture):
        await _service().get_trades(symbol="BTC-USDT", **kwargs)
    assert isinstance(capture.request, marketdata_pb2.GetTradesRequest)
    return capture.request


def _bound(request: marketdata_pb2.GetTradesRequest, field: str) -> tuple[int, int] | None:
    if not request.HasField(field):
        return None
    timestamp = getattr(request, field)
    return timestamp.seconds, timestamp.nanos


@pytest.mark.asyncio
async def test_a_returned_ts_ns_reused_as_both_bounds_maps_exactly() -> None:
    request = await _request(start_ts_ns=TRADE_TS_NS, end_ts_ns=TRADE_TS_NS)
    assert _bound(request, "start_time") == (TRADE_SECONDS, TRADE_NANOS)
    assert _bound(request, "end_time") == (TRADE_SECONDS, TRADE_NANOS)
    assert TRADE_NANOS == 193_339_465


@pytest.mark.asyncio
@pytest.mark.parametrize(
    ("start", "end"),
    [
        (TRADE_TS_NS - 1, TRADE_TS_NS + 1),
        # Across a second boundary both ways.
        (TRADE_SECONDS * 1_000_000_000 - 1, TRADE_SECONDS * 1_000_000_000),
        (0, 1),
    ],
)
async def test_bounds_one_nanosecond_apart_map_exactly(start: int, end: int) -> None:
    request = await _request(start_ts_ns=start, end_ts_ns=end)
    assert _bound(request, "start_time") == divmod(start, 1_000_000_000)
    assert _bound(request, "end_time") == divmod(end, 1_000_000_000)


@pytest.mark.asyncio
async def test_one_bound_alone_leaves_the_other_unset() -> None:
    request = await _request(end_ts_ns=TRADE_TS_NS)
    assert _bound(request, "start_time") is None
    assert _bound(request, "end_time") == (TRADE_SECONDS, TRADE_NANOS)


@pytest.mark.asyncio
async def test_a_datetime_and_a_nanosecond_bound_combine() -> None:
    start = datetime(2026, 11, 29, 13, 0, tzinfo=UTC)
    request = await _request(start_time=start, end_ts_ns=TRADE_TS_NS)
    assert _bound(request, "start_time") == (int(start.timestamp()), 0)
    assert _bound(request, "end_time") == (TRADE_SECONDS, TRADE_NANOS)


@pytest.mark.asyncio
@pytest.mark.parametrize(
    "kwargs",
    [
        {"start_time": datetime(2026, 11, 29, tzinfo=UTC), "start_ts_ns": TRADE_TS_NS},
        {"end_time": datetime(2026, 11, 29, tzinfo=UTC), "end_ts_ns": TRADE_TS_NS},
    ],
)
async def test_both_forms_of_one_bound_are_refused_before_sending(kwargs: dict[str, Any]) -> None:
    capture = CaptureUnary(marketdata_pb2.GetTradesResponse())
    with (
        patch("polyester.services.market_data.unary_public_decoded", capture),
        pytest.raises(PolyesterValidationError, match="cannot both be set"),
    ):
        await _service().get_trades(symbol="BTC-USDT", **kwargs)
    assert capture.calls == 0


@pytest.mark.asyncio
@pytest.mark.parametrize(
    ("kwargs", "match"),
    [
        ({"start_ts_ns": -1}, "start_ts_ns"),
        ({"end_ts_ns": 2**64}, "end_ts_ns"),
        ({"start_ts_ns": True}, "start_ts_ns"),
        ({"start_ts_ns": 1.5}, "start_ts_ns"),
        ({"end_ts_ns": str(TRADE_TS_NS)}, "end_ts_ns"),
        ({"start_ts_ns": TRADE_TS_NS + 1, "end_ts_ns": TRADE_TS_NS}, "must be <="),
        ({"after_trade_id": 0, "start_ts_ns": TRADE_TS_NS}, "cannot be combined"),
        ({"after_trade_id": 0, "end_ts_ns": TRADE_TS_NS}, "cannot be combined"),
        # The datetime fields still take only an aware datetime.
        ({"start_time": TRADE_TS_NS}, "start_time"),
        ({"end_time": "2026-11-29T13:39:53.193339465Z"}, "end_time"),
    ],
)
async def test_invalid_bounds_are_refused_before_sending(
    kwargs: dict[str, Any], match: str
) -> None:
    capture = CaptureUnary(marketdata_pb2.GetTradesResponse())
    with (
        patch("polyester.services.market_data.unary_public_decoded", capture),
        pytest.raises(PolyesterValidationError, match=match),
    ):
        await _service().get_trades(symbol="BTC-USDT", **kwargs)
    assert capture.calls == 0


@pytest.mark.asyncio
async def test_datetime_bounds_keep_their_mapping() -> None:
    start = datetime(2026, 11, 29, 13, 39, 53, 193_339, tzinfo=UTC)
    end = datetime(2026, 11, 29, 14, 0, tzinfo=UTC)
    request = await _request(start_time=start, end_time=end)
    assert _bound(request, "start_time") == (
        int(start.replace(microsecond=0).timestamp()),
        193_339_000,
    )
    assert _bound(request, "end_time") == (int(end.timestamp()), 0)
    # Datetime bounds alone are not ordered by the SDK; the server checks them.
    request = await _request(start_time=end, end_time=start)
    assert _bound(request, "start_time") == (int(end.timestamp()), 0)


def test_the_sync_client_takes_nanosecond_bounds() -> None:
    capture = CaptureUnary(marketdata_pb2.GetTradesResponse())
    with Polyester(hydrate_catalogs=False) as client:
        client.catalogs.hydrate_spot_config(PAIRS)
        with patch("polyester.services.market_data.unary_public_decoded", capture):
            client.market_data.get_trades(
                symbol="BTC-USDT", start_ts_ns=TRADE_TS_NS - 1, end_ts_ns=TRADE_TS_NS
            )
        with pytest.raises(PolyesterValidationError, match="cannot both be set"):
            client.market_data.get_trades(
                symbol="BTC-USDT",
                end_time=datetime(2026, 11, 29, tzinfo=UTC),
                end_ts_ns=TRADE_TS_NS,
            )
    request = capture.request
    assert isinstance(request, marketdata_pb2.GetTradesRequest)
    assert _bound(request, "start_time") == divmod(TRADE_TS_NS - 1, 1_000_000_000)
    assert _bound(request, "end_time") == (TRADE_SECONDS, TRADE_NANOS)
    assert capture.calls == 1
