"""``market_data.get_price_band`` and ``subscribe_price_band``: a pair's live
price band, read and streamed."""

from __future__ import annotations

import asyncio
import json
import threading
from decimal import Decimal
from typing import Any

import pytest

from polyester import AsyncPolyester, Polyester
from polyester.errors import PolyesterResponseContractError, PolyesterServerError
from polyester.gen.marketdata.v1 import marketdata_pb2
from polyester.models import LivePriceBand
from polyester.realtime import Publication
from tests.hardening_support import (
    HttpScript,
    MockHttpServer,
    ParsedRequest,
    connect_proto_response,
)
from tests.unit.test_realtime_stream_recovery import HistoryServer

PATH = "/marketdata.v1.MarketDataService/GetPriceBand"
CHANNEL = "public:spot:market:price_band:7:proto"
PAIRS = {"pairs": [{"symbol": "DOGE-USDT", "symbol_id": 7, "base_quantity_scale": 8}]}


def _band(update_id: int, **fields: Any) -> bytes:
    band = marketdata_pb2.LivePriceBand(
        symbol_id=7,
        state=marketdata_pb2.ACTIVE,
        reference_price_ticks=2_000_000_000,
        reference_source=marketdata_pb2.LAST_TRADE,
        max_buy_price_ticks=2_100_000_000,
        min_sell_price_ticks=1_900_000_000,
        epoch=3,
        update_id=update_id,
        as_of_ts_ns=1_000,
        valid_until_ts_ns=5_000,
    )
    for name, value in fields.items():
        setattr(band, name, value)
    return marketdata_pb2.GetPriceBandResponse(band=band).SerializeToString()


def _unknown_band() -> bytes:
    band = marketdata_pb2.LivePriceBand(
        symbol_id=7, state=marketdata_pb2.UNKNOWN, epoch=3, update_id=41
    )
    return marketdata_pb2.GetPriceBandResponse(band=band).SerializeToString()


def _assert_active(band: LivePriceBand, update_id: int) -> None:
    assert (band.symbol_id, band.state, band.epoch, band.update_id) == (7, "active", 3, update_id)
    assert band.max_buy_price is not None and band.min_sell_price is not None
    assert band.max_buy_price.as_decimal() == Decimal("2.1")
    assert band.min_sell_price.as_decimal() == Decimal("1.9")
    # Bound to the pair, as the other market data prices are.
    assert band.max_buy_price.symbol == "DOGE-USDT"


async def _read(answer: HttpScript, **market: Any) -> tuple[LivePriceBand, list[ParsedRequest]]:
    requests: list[ParsedRequest] = []

    async def serve(request: ParsedRequest) -> HttpScript:
        requests.append(request)
        return answer

    http = await MockHttpServer.spawn(serve)
    client = AsyncPolyester(api_url=http.base_url, hydrate_catalogs=False)
    client.catalogs.hydrate_spot_config(PAIRS)
    try:
        return await client.market_data.get_price_band(**market), requests
    finally:
        await client.aclose()
        await http.aclose()


@pytest.mark.parametrize("market", [{"symbol": "DOGE-USDT"}, {"symbol_id": 7}])
async def test_get_price_band_reads_the_pairs_band(market: dict[str, Any]) -> None:
    band, (request,) = await _read(connect_proto_response(_band(41)), **market)
    assert request.path == PATH
    assert marketdata_pb2.GetPriceBandRequest.FromString(request.body).symbol_id == 7
    _assert_active(band, 41)
    assert band.is_fresh(now_ns=5_000) and not band.is_fresh(now_ns=5_001)


@pytest.mark.parametrize("code", ["PRICE_BAND_STALE", "PRICE_BAND_UNKNOWN"])
async def test_get_price_band_without_a_current_band_raises_its_code(code: str) -> None:
    refusal = HttpScript.raw(
        503,
        headers=[("Content-Type", "application/json")],
        body=json.dumps({"code": "unavailable", "message": code}).encode(),
    )
    with pytest.raises(PolyesterServerError, match=code):
        await _read(refusal, symbol="DOGE-USDT")


async def test_get_price_band_refuses_an_answer_without_a_band() -> None:
    empty = connect_proto_response(marketdata_pb2.GetPriceBandResponse().SerializeToString())
    with pytest.raises(PolyesterResponseContractError, match="LivePriceBand"):
        await _read(empty, symbol="DOGE-USDT")


async def test_subscribe_price_band_streams_the_pairs_band() -> None:
    async with HistoryServer() as ws:
        ws.keep_history(CHANNEL, "e1")
        client = AsyncPolyester(api_url="http://127.0.0.1:9", ws_url=ws.url, hydrate_catalogs=False)
        client.catalogs.hydrate_spot_config(PAIRS)
        try:
            sub = await client.market_data.subscribe_price_band(symbol="DOGE-USDT")
            await ws.publish(CHANNEL, _band(41))
            await ws.publish(CHANNEL, _unknown_band())
            async with asyncio.timeout(5):
                first, second = await anext(sub), await anext(sub)
            assert isinstance(first, Publication) and isinstance(second, Publication)
            _assert_active(first.value, 41)
            assert second.value.state == "unknown"
            assert second.value.max_buy_price is None
            assert not second.value.is_fresh(now_ns=0)
            await sub.aclose()
        finally:
            await client.aclose()


async def test_subscribe_price_band_sync_delivers_to_on_event() -> None:
    events: list[Any] = []
    delivered = threading.Event()

    def on_event(event: Any) -> None:
        events.append(event)
        delivered.set()

    async with HistoryServer() as ws:
        ws.keep_history(CHANNEL, "e1")
        client = Polyester(api_url="http://127.0.0.1:9", ws_url=ws.url, hydrate_catalogs=False)
        client.catalogs.hydrate_spot_config(PAIRS)
        try:
            handle = await asyncio.to_thread(
                client.market_data.subscribe_price_band_sync,
                on_event=on_event,
                symbol="DOGE-USDT",
            )
            await ws.publish(CHANNEL, _band(41))
            assert await asyncio.to_thread(delivered.wait, 5)
            _assert_active(events[0].value, 41)
            await asyncio.to_thread(handle.close)
        finally:
            await asyncio.to_thread(client.close)
