"""``Order.quote_unspent()`` is ``None`` for an order not sized by a quote
amount, before any scale is needed: a base-sized order read without catalogs
(no ``quote_quantity_scale``) answers ``None``, not a missing-scale refusal. A
quote-sized order still needs the scale."""

from __future__ import annotations

import pytest

from polyester.errors import PolyesterValidationError
from polyester.models import Order
from polyester.types.money import Quantity


def test_a_base_sized_order_has_no_unspent_quote_without_a_scale() -> None:
    order = Order(order_id="ord_2", symbol_id=1, cum_qty=Quantity.from_scaled(1500))
    assert order.quote_quantity_scale is None
    assert order.quote_unspent() is None
    assert order.quote_unspent(base_quantity_scale=8) is None


def test_a_quote_sized_order_still_needs_the_quote_scale() -> None:
    order = Order(order_id="ord_2", symbol_id=1, submitted_max_quote_debit_scaled="1000000")
    with pytest.raises(PolyesterValidationError, match="quote_quantity_scale is required"):
        order.quote_unspent()
