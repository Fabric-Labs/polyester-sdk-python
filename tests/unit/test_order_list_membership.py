"""An order an order list placed names its list and its role in it: every
order read, the private order stream and ``polyester/pure_models.py`` alike.
"""

from __future__ import annotations

from typing import Any

import pytest
from google.protobuf.json_format import MessageToDict

from polyester import format_public_id
from polyester.codecs.decode.orders import get_order_from_proto, orders_list_from_proto
from polyester.codecs.decode.private_orders import private_orders_from_proto
from polyester.gen.orders.v1 import orders_read_pb2
from polyester.models import OrderListMembership
from polyester.models.trading import Order
from tests.unit import pure_models_support as support

MODELS: Any = support.load()["polyester_models"]
LIST_ID = 2**64 - 5


def _read_paths(msg: orders_read_pb2.Order) -> dict[str, Any]:
    get = get_order_from_proto(orders_read_pb2.GetOrderResponse(order=msg)).order
    assert get is not None
    reads: dict[str, Order] = {
        "get": get,
        "open orders": orders_list_from_proto(
            orders_read_pb2.GetOpenOrdersResponse(orders=[msg])
        ).orders[0],
        "history": orders_list_from_proto(
            orders_read_pb2.GetOrderHistoryResponse(orders=[msg])
        ).orders[0],
        "order stream": private_orders_from_proto([msg])[0],
    }
    return {**reads, "pure_models": MODELS.order(MessageToDict(msg))}


@pytest.mark.parametrize(
    ("role", "label"),
    [
        (orders_read_pb2.LIST_WORKING, "working"),
        (orders_read_pb2.LIST_PENDING, "pending"),
        # A role newer than this SDK reads as its number.
        (7, "7"),
    ],
)
def test_a_list_member_names_its_list_and_role(role: int, label: str) -> None:
    msg = orders_read_pb2.Order(
        order_id=11,
        symbol_id=1,
        status=orders_read_pb2.CANCELED,
        order_list=orders_read_pb2.OrderListMembership(order_list_id=LIST_ID, role=role),  # type: ignore[arg-type]
    )
    want = OrderListMembership(order_list_id=format_public_id("order_list", LIST_ID), role=label)
    for path, order in _read_paths(msg).items():
        assert order.order_list is not None, path
        assert (order.order_list.order_list_id, order.order_list.role) == (
            want.order_list_id,
            want.role,
        ), path


def test_an_order_outside_a_list_has_no_membership() -> None:
    msg = orders_read_pb2.Order(order_id=12, symbol_id=1, status=orders_read_pb2.PENDING)
    for path, order in _read_paths(msg).items():
        assert order.order_list is None, path
