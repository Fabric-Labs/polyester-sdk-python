"""A batch cancel, batch replace or trigger batch cancel answer has one result
per requested item, in request order. One with another number of results is
refused, as a batch create's is: a result could not be matched to its item.
Each call goes to a local server; nothing is live.
"""

from __future__ import annotations

from typing import Any

import pytest

from polyester import AsyncPolyester, format_public_id
from polyester.errors import (
    PolyesterResponseContractError,
    is_retryable_error,
    mutation_outcome_unknown,
)
from polyester.gen.orders.v1 import orders_pb2
from polyester.gen.triggers.v1 import triggers_pb2
from polyester.models import OrderId
from tests.hardening_support import (
    HttpScript,
    MockHttpServer,
    ParsedRequest,
    connect_proto_response,
    make_test_credentials,
)

NUMBERS = (44, 45)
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


def _answer(rpc: str, count: int) -> Any:
    """An answer accepting ``count`` items, its own counts in agreement."""
    numbers = range(44, 44 + count)
    if rpc == "BatchCancelOrders":
        return orders_pb2.BatchCancelOrdersResponse(
            results=[
                orders_pb2.BatchCancelResultItem(
                    status=orders_pb2.BatchCancelResultItem.ACCEPTED, order_id=n
                )
                for n in numbers
            ],
            accepted_count=count,
        )
    if rpc == "BatchReplaceOrders":
        return orders_pb2.BatchReplaceOrdersResponse(
            batch_request_id=9,
            status=orders_pb2.BATCH_REPLACE_ADMISSION_STATUS_ADMITTED,
            results=[
                orders_pb2.BatchReplaceAdmissionItem(
                    item_index=index,
                    status=orders_pb2.BATCH_REPLACE_ITEM_ADMISSION_STATUS_ADMITTED,
                    action_taken=orders_pb2.AMENDED,
                    old_order_id=n,
                )
                for index, n in enumerate(numbers)
            ],
            accepted_count=count,
            accepted_ts_ns=1,
        )
    assert rpc == "BatchCancelTriggers", rpc
    return triggers_pb2.BatchCancelTriggersResponse(
        results=[
            triggers_pb2.BatchCancelTriggersResultItem(
                status=triggers_pb2.BatchCancelTriggersResultItem.ACCEPTED, trigger_id=n
            )
            for n in numbers
        ],
        accepted_count=count,
    )


async def _call(rpc: str, count: int) -> Any:
    """Send a batch of two items, answered with ``count`` results."""

    async def handle(request: ParsedRequest) -> HttpScript:
        assert request.path.endswith(f"/{rpc}"), request.path
        return connect_proto_response(_answer(rpc, count).SerializeToString())

    http = await MockHttpServer.spawn(handle)
    creds = make_test_credentials()
    client = AsyncPolyester(
        api_url=http.base_url,
        api_key_id=creds.key_id,
        api_private_key=creds.private_key,
        hydrate_catalogs=False,
    )
    client.catalogs.hydrate_spot_config(SPOT_CONFIG)
    keys = [OrderId(format_public_id("order", n)) for n in NUMBERS]
    try:
        if rpc == "BatchCancelOrders":
            return await client.orders.batch_cancel(items=[{"key": key} for key in keys])
        if rpc == "BatchReplaceOrders":
            return await client.orders.batch_replace(
                symbol="BTC-USDT", items=[{"key": key, "new_qty": "0.001"} for key in keys]
            )
        return await client.triggers.batch_cancel(
            trigger_ids=[format_public_id("trigger", n) for n in NUMBERS]
        )
    finally:
        await client.aclose()
        await http.aclose()


RPCS = ["BatchCancelOrders", "BatchReplaceOrders", "BatchCancelTriggers"]


@pytest.mark.parametrize("count", [0, 1, 3])
@pytest.mark.parametrize("rpc", RPCS)
async def test_another_number_of_results_than_items_is_refused(rpc: str, count: int) -> None:
    with pytest.raises(PolyesterResponseContractError, match=f"results={count} items=2") as caught:
        await _call(rpc, count)
    # The server answered success: the batch may have applied.
    assert mutation_outcome_unknown(caught.value)
    assert not is_retryable_error(caught.value)


@pytest.mark.parametrize("rpc", RPCS)
async def test_one_result_per_item_is_read(rpc: str) -> None:
    result = await _call(rpc, 2)
    assert len(result.results) == 2
