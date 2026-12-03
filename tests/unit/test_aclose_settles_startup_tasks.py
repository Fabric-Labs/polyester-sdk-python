"""Closing a client settles its startup catalog tasks: each one's outcome is
retrieved, so nothing reaches the event loop's exception handler, however soon
the client is closed."""

from __future__ import annotations

import asyncio
import gc
from collections.abc import Awaitable, Callable
from typing import Any

import pytest

from polyester import AsyncPolyester
from polyester.gen.chain.zipper.v1 import zipper_pb2
from polyester.gen.marketdata.v1 import marketdata_pb2
from tests.hardening_support import (
    HttpScript,
    MockHttpServer,
    ParsedRequest,
    connect_proto_response,
)

SPOT_PATH = "/marketdata.v1.MarketDataService/GetSpotConfig"
FUNDING_PATH = "/chain.zipper.v1.ZipperService/GetDepositWithdrawConfig"


def _exception_handler_calls(body: Callable[[], Awaitable[None]]) -> list[dict[str, Any]]:
    """Run ``body`` on a new event loop, close the loop, collect garbage, and
    return what the loop's exception handler was called with. An exception a
    task kept unretrieved is reported when the task is collected."""
    seen: list[dict[str, Any]] = []
    loop = asyncio.new_event_loop()
    loop.set_exception_handler(lambda _loop, context: seen.append(context))
    try:
        loop.run_until_complete(body())
    finally:
        loop.close()
    gc.collect()
    return seen


@pytest.mark.parametrize("wire_format", ["json", "binary"])
def test_entering_and_exiting_at_once_leaves_no_unretrieved_task_exception(
    wire_format: str,
) -> None:
    async def body() -> None:
        # Nothing answers: closing at once refuses every startup read.
        async with AsyncPolyester(api_url="http://127.0.0.1:9", wire_format=wire_format):
            pass

    for trial in range(5):
        seen = _exception_handler_calls(body)
        assert seen == [], (trial, [context.get("message") for context in seen])


def test_exiting_after_the_catalogs_load_leaves_no_unretrieved_task_exception() -> None:
    async def handler(req: ParsedRequest) -> HttpScript:
        if req.path == SPOT_PATH:
            spot = marketdata_pb2.GetSpotConfigResponse(
                pairs=[
                    marketdata_pb2.PairConfig(symbol_id=1, symbol="BTC-USDT", base_quantity_scale=8)
                ]
            )
            return connect_proto_response(spot.SerializeToString())
        if req.path == FUNDING_PATH:
            return connect_proto_response(
                zipper_pb2.GetDepositWithdrawConfigResponse().SerializeToString()
            )
        return HttpScript.not_found()

    async def body() -> None:
        http = await MockHttpServer.spawn(handler)
        try:
            async with AsyncPolyester(api_url=http.base_url) as client:
                await client.wait_for_catalogs()
                await client.wait_for_funding_catalog()
        finally:
            await http.aclose()

    seen = _exception_handler_calls(body)
    assert seen == [], [context.get("message") for context in seen]
