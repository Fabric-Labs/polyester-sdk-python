"""An order placed for one of the user's Swaps names it: ``origin.scope`` is
``"swap"`` and ``origin.swap_id`` the Swap's ID, on every order read, the
private order stream and ``polyester/pure_models.py`` alike."""

from __future__ import annotations

from typing import Any

import pytest

from polyester import format_public_id
from polyester.codecs.decode.orders import get_order_from_proto, orders_list_from_proto
from polyester.codecs.decode.private_orders import private_orders_from_proto
from polyester.gen.orders.v1 import orders_read_pb2
from polyester.models import OrderOrigin
from polyester.models.trading import Order
from tests.unit import pure_models_support as support

MODELS: Any = support.load()["polyester_models"]
SWAP_ID = 2**64 - 3


def _read_paths(msg: orders_read_pb2.Order) -> dict[str, Order]:
    get = get_order_from_proto(orders_read_pb2.GetOrderResponse(order=msg)).order
    assert get is not None
    return {
        "get": get,
        "open orders": orders_list_from_proto(
            orders_read_pb2.GetOpenOrdersResponse(orders=[msg])
        ).orders[0],
        "history": orders_list_from_proto(
            orders_read_pb2.GetOrderHistoryResponse(orders=[msg])
        ).orders[0],
        "order stream": private_orders_from_proto([msg])[0],
    }


@pytest.mark.parametrize("swap_id", [SWAP_ID, 1, 0])
def test_every_order_read_names_the_swap(swap_id: int) -> None:
    msg = orders_read_pb2.Order(
        order_id=11,
        symbol_id=1,
        status=orders_read_pb2.PENDING,
        origin=orders_read_pb2.OrderOrigin(scope=orders_read_pb2.SWAP, swap_id=swap_id),
    )
    # A Swap of ID 0 is still a Swap (scope "swap"); its ID reads "" as unset.
    want = OrderOrigin(scope="swap", swap_id=format_public_id("swap", swap_id) if swap_id else "")
    for path, order in _read_paths(msg).items():
        assert order.origin == want, path


def test_an_order_without_a_swap_has_no_swap_id() -> None:
    msg = orders_read_pb2.Order(
        order_id=12,
        symbol_id=1,
        origin=orders_read_pb2.OrderOrigin(scope=orders_read_pb2.DIRECT),
    )
    for path, order in _read_paths(msg).items():
        assert order.origin is not None, path
        assert (order.origin.scope, order.origin.swap_id) == ("direct", ""), path


def test_pure_models_read_the_swap_from_proto_json() -> None:
    order = MODELS.order({"orderId": "11", "origin": {"scope": "SWAP", "swapId": str(SWAP_ID)}})
    assert (order.origin.scope, order.origin.swap_id) == ("swap", format_public_id("swap", SWAP_ID))
    # Request zero is still a Swap: present, not absent; its ID reads "" as unset.
    zero = MODELS.order({"orderId": "11", "origin": {"scope": "SWAP", "swapId": "0"}})
    assert (zero.origin.scope, zero.origin.swap_id) == ("swap", "")
    direct = MODELS.order({"orderId": "11", "origin": {"scope": "DIRECT"}})
    assert direct.origin.swap_id == ""
