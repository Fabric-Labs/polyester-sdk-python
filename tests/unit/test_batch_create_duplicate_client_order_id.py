"""A batch create whose items repeat a ``client_order_id`` is sent whole.

The API checks it itself: an item that reuses an earlier item's client order
ID is rejected alone with ``ERROR_CODE_CONFLICT_DUPLICATE_CLIENT_ORDER_ID``,
naming no field and no existing order, whatever the earlier item's outcome;
the earlier item, and every other, is judged on its own.
"""

from __future__ import annotations

from typing import Any
from unittest.mock import MagicMock, patch

import pytest

from polyester.catalogs import CatalogManager
from polyester.gen.orders.v1 import orders_pb2
from polyester.services.orders import AsyncOrdersService

GOOD: dict[str, Any] = {
    "symbol": "BTC-USDT",
    "side": "buy",
    "order_type": "limit",
    "qty": "0.01",
    "price": "100",
    "client_order_id": "mine-1",
}

# As the API answers each item: a code, and its refusal of a repeat.
DUPLICATE = orders_pb2.ErrorDetail(code=orders_pb2.ERROR_CODE_CONFLICT_DUPLICATE_CLIENT_ORDER_ID)
BAD_QTY = orders_pb2.ErrorDetail(code=orders_pb2.ERROR_CODE_BAD_QTY)


def _catalogs() -> CatalogManager:
    catalogs = CatalogManager()
    catalogs.hydrate_spot_config(
        {
            "pairs": [
                {
                    "symbol": "BTC-USDT",
                    "symbol_id": 1,
                    "base_quantity_scale": 8,
                    "quote_quantity_scale": 6,
                }
            ]
        }
    )
    return catalogs


class _Server:
    """Answers a batch as the API does: an item whose client order ID an
    earlier item used is a duplicate; a zero quantity is BAD_QTY; the rest
    are accepted."""

    def __init__(self) -> None:
        self.requests: list[orders_pb2.BatchCreateOrdersRequest] = []

    async def __call__(self, _t: Any, _c: Any, _call: Any, request: Any, decoder: Any) -> Any:
        self.requests.append(request)
        seen: set[str] = set()
        results = []
        for index, item in enumerate(request.items):
            if item.client_order_id in seen:
                outcome = {"rejected": orders_pb2.BatchCreateRejected(error=DUPLICATE)}
            elif item.base_qty_scaled == 0:
                outcome = {"rejected": orders_pb2.BatchCreateRejected(error=BAD_QTY)}
            else:
                outcome = {"accepted": orders_pb2.BatchCreateAccepted(order_id=index + 1)}
            seen.add(item.client_order_id)
            results.append(
                orders_pb2.BatchCreateResultItem(client_order_id=item.client_order_id, **outcome)
            )
        rejected = sum(1 for r in results if r.HasField("rejected"))
        return decoder(
            orders_pb2.BatchCreateOrdersResponse(
                results=results,
                accepted_count=len(results) - rejected,
                rejected_count=rejected,
            )
        )


async def _batch(items: list[dict[str, Any]]):
    server = _Server()
    service = AsyncOrdersService(MagicMock(), _catalogs(), None)
    with patch("polyester.services.orders.unary_auth_decoded", server):
        result = await service.batch_create(items=items, request_id="b-1")
    (request,) = server.requests
    return request, result


@pytest.mark.asyncio
async def test_the_later_duplicate_is_rejected_alone() -> None:
    other = {**GOOD, "client_order_id": "mine-2"}
    request, result = await _batch([GOOD, {**GOOD, "price": "101"}, other])
    assert [item.client_order_id for item in request.items] == ["mine-1", "mine-1", "mine-2"]
    first, repeat, third = result.results
    assert (first.status, third.status) == ("accepted", "accepted")
    assert (repeat.status, repeat.code) == (
        "rejected",
        "ERROR_CODE_CONFLICT_DUPLICATE_CLIENT_ORDER_ID",
    )
    assert repeat.client_order_id == "mine-1"
    assert repeat.violations == []
    assert repeat.existing_order_id == ""
    assert (result.accepted_count, result.rejected_count) == (2, 1)


@pytest.mark.asyncio
async def test_a_repeat_of_a_refused_item_is_still_a_duplicate() -> None:
    _, result = await _batch([{**GOOD, "qty": "0"}, GOOD])
    assert [(r.status, r.code) for r in result.results] == [
        ("rejected", "ERROR_CODE_BAD_QTY"),
        ("rejected", "ERROR_CODE_CONFLICT_DUPLICATE_CLIENT_ORDER_ID"),
    ]
