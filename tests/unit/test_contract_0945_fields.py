"""The 0.94.5 contract's order and trade fields: an order's self-trade
prevention reduction, and a trade's integrator and its fee."""

import pytest

from polyester.codecs.decode.orders import order_from_proto, user_trade_from_proto
from polyester.codecs.proto_helpers import format_uint64_id
from polyester.errors import PolyesterResponseContractError
from polyester.gen.orders.v1 import orders_read_pb2
from polyester.gen.polyester.type.v1 import u128_pb2


def test_order_reads_its_self_trade_prevention_reduction():
    # Absent is unknown (None); a present zero is zero; a quantity names the
    # order's pair and takes its base scale, as the order's other quantities.
    absent = order_from_proto(orders_read_pb2.Order(order_id=1, symbol_id=3))
    assert absent.stp_reduced_quantity is None
    zero = order_from_proto(orders_read_pb2.Order(order_id=1, symbol_id=3, stp_reduced_quantity=0))
    assert zero.stp_reduced_quantity is not None
    assert zero.stp_reduced_quantity.scaled == 0
    got = order_from_proto(
        orders_read_pb2.Order(order_id=1, symbol_id=3, stp_reduced_quantity=250),
        quantity_scale=8,
    )
    assert got.stp_reduced_quantity is not None
    assert got.stp_reduced_quantity.scaled == 250
    assert got.stp_reduced_quantity.scale == 8
    assert got.stp_reduced_quantity.symbol_id == 3
    with pytest.raises(PolyesterResponseContractError):
        order_from_proto(orders_read_pb2.Order(order_id=1, symbol_id=3, stp_reduced_quantity=-7))


def test_user_trade_reads_the_integrator_and_its_fee():
    got = user_trade_from_proto(
        orders_read_pb2.UserTrade(
            order_id=1,
            symbol_id=3,
            fee_amount_e18=u128_pb2.U128(lo=2_500_000_000_000_000),
            integrator_id=77,
            integrator_fee_amount_e18=u128_pb2.U128(hi=1, lo=5),
        )
    )
    assert got.integrator_id == format_uint64_id(77)
    assert got.integrator_fee_amount_e18 == "18446744073709551621"
    assert got.fee_amount_e18 == "2500000000000000"
    plain = user_trade_from_proto(orders_read_pb2.UserTrade(order_id=1, symbol_id=3))
    assert plain.integrator_id == ""
    assert plain.integrator_fee_amount_e18 == "0"
