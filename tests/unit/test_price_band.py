"""``market_data.get_price_band`` and ``subscribe_price_band``: a pair's live
price band, read and streamed."""

from __future__ import annotations

import asyncio
import base64
import json
import threading
from decimal import Decimal
from typing import Any

import pytest
from connectrpc.code import Code
from connectrpc.errors import ConnectError

from polyester import (
    AsyncPolyester,
    Polyester,
    is_retryable_error,
    mutation_outcome_unknown,
)
from polyester._wire import map_connect_error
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
@pytest.mark.parametrize("coded", [False, True], ids=["message", "message-and-detail"])
async def test_get_price_band_without_a_current_band_is_a_refusal_to_retry(
    code: str, coded: bool
) -> None:
    # Over ConnectRPC the message is the code. Newer servers also send it as
    # the detail's field 2, which the generated ErrorDetail does not have.
    number = {"PRICE_BAND_STALE": 6, "PRICE_BAND_UNKNOWN": 7}[code]
    detail = {
        "type": "marketdata.v1.ErrorDetail",
        "value": base64.b64encode(bytes([2 << 3, number])).decode().rstrip("="),
    }
    refusal = HttpScript.raw(
        503,
        headers=[("Content-Type", "application/json")],
        body=json.dumps(
            {"code": "unavailable", "message": code, "details": [detail] if coded else []}
        ).encode(),
    )
    with pytest.raises(PolyesterServerError, match=code) as caught:
        await _read(refusal, symbol="DOGE-USDT")
    assert caught.value.code == code
    assert is_retryable_error(caught.value)
    assert not mutation_outcome_unknown(caught.value)


@pytest.mark.parametrize(
    ("connect_code", "message"),
    [(Code.UNAVAILABLE, "UNAVAILABLE"), (Code.INTERNAL, "PRICE_BAND_STALE")],
)
def test_other_server_failures_stay_unknown(connect_code: Code, message: str) -> None:
    _assert_unknown(connect_code, message, PATH)


@pytest.mark.parametrize(
    "procedure", ["", "/marketdata.v1.MarketDataService/GetTrades", "/v1/GetPriceBand"]
)
def test_only_the_price_band_read_answers_its_codes(procedure: str) -> None:
    _assert_unknown(Code.UNAVAILABLE, "PRICE_BAND_STALE", procedure)


def _assert_unknown(connect_code: Code, message: str, procedure: str) -> None:
    answer = ConnectError(connect_code, message)
    answer.procedure = procedure  # type: ignore[attr-defined]
    error = map_connect_error(answer)
    assert isinstance(error, PolyesterServerError) and error.code is None
    assert mutation_outcome_unknown(error)
    assert not is_retryable_error(error)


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


@pytest.mark.parametrize("wire_format", ["binary", "json"])
@pytest.mark.parametrize("code", ["PRICE_BAND_STALE", "PRICE_BAND_UNKNOWN"])
@pytest.mark.parametrize(
    "call,refusal", [("get_price_band", True), ("get_trades", False), ("get_spot_config", False)]
)
async def test_a_price_band_problem_reads_only_for_the_price_band_read(
    call: str, refusal: bool, code: str, wire_format: str
) -> None:
    # As the answer to another market data read the code is none of that
    # call's: an unknown outcome, with the code kept.
    async def serve(_: ParsedRequest) -> HttpScript:
        return HttpScript.raw(
            503,
            headers=[("Content-Type", "application/problem+json")],
            body=json.dumps({"code": code, "status": 503, "detail": "try again"}).encode(),
        )

    http = await MockHttpServer.spawn(serve)
    client = AsyncPolyester(api_url=http.base_url, wire_format=wire_format, hydrate_catalogs=False)
    client.catalogs.hydrate_spot_config(PAIRS)
    market = {} if call == "get_spot_config" else {"symbol": "DOGE-USDT"}
    try:
        with pytest.raises(PolyesterServerError) as caught:
            await getattr(client.market_data, call)(**market)
    finally:
        await client.aclose()
        await http.aclose()
    assert caught.value.code == code
    assert is_retryable_error(caught.value) is refusal
    assert mutation_outcome_unknown(caught.value) is not refusal
