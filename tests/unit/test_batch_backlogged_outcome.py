"""A whole ``orders.batch_create`` or ``orders.batch_cancel`` answered
``PAIR_BACKLOGGED``, ``CELL_BACKLOGGED`` or ``SHARD_BACKLOGGED`` may already
have applied some of its items: an unknown outcome, not retryable. The same
answer to a single order is still a refusal that changed nothing. Each call
goes to a local server; nothing is live.
"""

from __future__ import annotations

import base64
from typing import Any

import pytest
from google.protobuf.message import Message

from polyester import AsyncPolyester, format_public_id
from polyester.errors import PolyesterServerError, is_retryable_error, mutation_outcome_unknown
from polyester.gen.marketdata.v1 import marketdata_pb2
from polyester.gen.orders.v1 import orders_pb2
from polyester.models import OrderId
from tests.hardening_support import (
    HttpScript,
    MockHttpServer,
    ParsedRequest,
    make_test_credentials,
)

ORDER: dict[str, Any] = {
    "symbol": "BTC-USDT",
    "side": "buy",
    "order_type": "limit",
    "qty": "0.001",
    "price": "60000",
}
ORDER_ID = format_public_id("order", 44)
SPOT_CONFIG = {
    "pairs": [
        {
            "symbol": "BTC-USDT",
            "symbol_id": 1,
            "base_quantity_scale": 8,
            "quote_quantity_scale": 6,
        }
    ]
}


def _refusal(code: str, form: str) -> HttpScript:
    if form == "rest":
        return HttpScript.json(503, {"code": code, "status": 503, "detail": "busy"})
    if form == "connect_message":
        return HttpScript.json(503, {"code": "unavailable", "message": code})
    detail: Message = (
        marketdata_pb2.ErrorDetail(code=marketdata_pb2.ErrorCode.Value(code))
        if form == "market_data_detail"
        else orders_pb2.ErrorDetail(code=orders_pb2.ErrorCode.Value(f"ERROR_CODE_{code}"))
    )
    value = base64.b64encode(detail.SerializeToString()).decode()
    return HttpScript.json(
        503,
        {
            "code": "unavailable",
            "message": "busy",
            "details": [{"type": detail.DESCRIPTOR.full_name, "value": value}],
        },
    )


async def _refused(method: str, code: str, form: str) -> PolyesterServerError:
    async def handle(_request: ParsedRequest) -> HttpScript:
        return _refusal(code, form)

    http = await MockHttpServer.spawn(handle)
    creds = make_test_credentials()
    client = AsyncPolyester(
        api_url=http.base_url,
        api_key_id=creds.key_id,
        api_private_key=creds.private_key,
        hydrate_catalogs=False,
    )
    client.catalogs.hydrate_spot_config(SPOT_CONFIG)
    calls = {
        "create": lambda: client.orders.create(**ORDER),
        "cancel": lambda: client.orders.cancel(key=OrderId(ORDER_ID)),
        "batch_create": lambda: client.orders.batch_create(items=[ORDER], request_id="batch-1"),
        "batch_cancel": lambda: client.orders.batch_cancel(
            items=[{"key": OrderId(ORDER_ID)}], request_id="batch-1"
        ),
    }
    try:
        with pytest.raises(PolyesterServerError) as caught:
            await calls[method]()
    finally:
        await client.aclose()
        await http.aclose()
    return caught.value


@pytest.mark.parametrize("form", ["connect_detail", "connect_message", "rest"])
@pytest.mark.parametrize("code", ["PAIR_BACKLOGGED", "CELL_BACKLOGGED", "SHARD_BACKLOGGED"])
@pytest.mark.parametrize(
    "method,unknown",
    [("batch_create", True), ("batch_cancel", True), ("create", False), ("cancel", False)],
)
async def test_backlogged_leaves_only_a_batch_outcome_unknown(
    method: str, unknown: bool, code: str, form: str
) -> None:
    error = await _refused(method, code, form)
    assert error.code == f"ERROR_CODE_{code}"
    assert error.status_code == 503
    assert mutation_outcome_unknown(error) is unknown
    assert is_retryable_error(error) is not unknown


@pytest.mark.parametrize("method", ["batch_create", "batch_cancel"])
async def test_another_busy_refusal_of_a_batch_stays_retryable(method: str) -> None:
    error = await _refused(method, "SETTLEMENT_BACKLOGGED", "connect_detail")
    assert is_retryable_error(error)
    assert not mutation_outcome_unknown(error)


@pytest.mark.parametrize("form", ["connect_message", "market_data_detail", "rest"])
@pytest.mark.parametrize("code", ["PRICE_BAND_STALE", "PRICE_BAND_UNKNOWN"])
@pytest.mark.parametrize("method", ["create", "batch_create", "cancel", "batch_cancel"])
async def test_a_price_band_code_never_makes_an_order_write_retryable(
    method: str, code: str, form: str
) -> None:
    # Only the price band read answers these as a refusal to retry. Named by
    # the answer to a write they prove nothing: the write may have applied.
    error = await _refused(method, code, form)
    assert mutation_outcome_unknown(error)
    assert not is_retryable_error(error)
    if form == "connect_message":
        assert error.code is None
