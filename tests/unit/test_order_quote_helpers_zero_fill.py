"""``Order.cum_quote()``, ``quote_used()`` and ``quote_unspent()`` on an order
with no fills need no base quantity scale: zero is zero at any scale, so an
order read without catalogs (``hydrate_catalogs=False``) and no scale passed
answers zero, not a missing-scale refusal. A filled order still needs the
scale, and a scale passed explicitly is still checked."""

from __future__ import annotations

from decimal import Decimal

import pytest

from polyester.codecs.decode.orders import order_from_proto
from polyester.errors import PolyesterValidationError
from polyester.gen.orders.v1 import orders_read_pb2
from polyester.models import Order
from polyester.models.trading import OrderFeeTotal
from polyester.types.money import Quantity


def _unfilled(**fields: object) -> Order:
    # As an order read without catalogs decodes: quantities carry no scale.
    order = Order(order_id="ord_2", symbol_id=1, cum_qty=Quantity.from_scaled(0), **fields)
    assert order.cum_qty is not None and order.cum_qty.scale is None
    return order


def test_cum_quote_is_zero_without_fills_and_without_a_scale() -> None:
    assert _unfilled().cum_quote() == Decimal(0)
    assert Order(order_id="ord_2", symbol_id=1).cum_quote() == Decimal(0)


def test_quote_used_is_zero_without_fills_and_without_a_scale() -> None:
    assert _unfilled().quote_used() == Decimal(0)
    assert Order(order_id="ord_2", symbol_id=1).quote_used() == Decimal(0)


def test_quote_used_is_zero_when_a_zero_fee_total_covers_no_fills() -> None:
    fee = OrderFeeTotal(amount_e18="0", qty=Quantity.from_scaled(0))
    assert _unfilled(fee_total=fee, fee_asset="quote").quote_used() == Decimal(0)
    assert _unfilled(fee_total=fee, fee_asset="base").quote_used() == Decimal(0)


def test_quote_unspent_is_the_whole_budget_without_fills_and_without_a_base_scale() -> None:
    order = _unfilled(submitted_max_quote_debit_scaled="1250000")
    assert order.quote_unspent(quote_quantity_scale=6) == Decimal("1.25")


def test_an_unfilled_order_read_without_catalogs_answers_zero() -> None:
    order = order_from_proto(orders_read_pb2.Order(order_id=7, symbol_id=1))
    assert order.quote_quantity_scale is None
    assert order.cum_quote() == Decimal(0)
    assert order.quote_used() == Decimal(0)


def test_a_filled_order_still_needs_the_base_scale() -> None:
    order = Order(
        order_id="ord_2",
        symbol_id=1,
        cum_qty=Quantity.from_scaled(1500),
        cum_notional_scaled="15000000000000000",
        fee_total=OrderFeeTotal(amount_e18="0", qty=Quantity.from_scaled(1500)),
        fee_asset="quote",
    )
    with pytest.raises(PolyesterValidationError, match="base_quantity_scale is required"):
        order.cum_quote()
    with pytest.raises(PolyesterValidationError, match="base_quantity_scale is required"):
        order.quote_used()
    assert order.cum_quote(8) == Decimal("0.15")


def test_a_passed_scale_is_still_checked_without_fills() -> None:
    with pytest.raises(PolyesterValidationError, match="base_quantity_scale"):
        _unfilled().cum_quote(37)
    with pytest.raises(PolyesterValidationError, match="base_quantity_scale"):
        _unfilled().quote_used(-1)
    assert _unfilled().cum_quote(8) == Decimal(0)
    assert _unfilled().quote_used(8) == Decimal(0)
