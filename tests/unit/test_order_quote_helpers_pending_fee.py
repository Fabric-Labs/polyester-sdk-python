"""``Order.quote_used()`` and ``quote_unspent()`` answer ``None`` while the fee
is pending (no ``fee_total``, or one that covers fewer fills than ``cum_qty``)
with no scale known, as they do with the scales passed: the missing answer is
decided before any scale is demanded. Once the fee covers every fill, a filled
order still needs the base scale, and a scale passed is still checked."""

from __future__ import annotations

from decimal import Decimal

import pytest

from polyester.errors import PolyesterValidationError
from polyester.models import Order
from polyester.models.trading import OrderFeeTotal
from polyester.types.money import Quantity


def _filled(fee_qty: int | None, **fields: object) -> Order:
    # As an order read without catalogs decodes: quantities carry no scale.
    fee = (
        None
        if fee_qty is None
        else OrderFeeTotal(amount_e18="2000000000000000", qty=Quantity.from_scaled(fee_qty))
    )
    order = Order(
        order_id="ord_2",
        symbol_id=1,
        cum_qty=Quantity.from_scaled(1500),
        cum_notional_scaled="15000000000000000",
        fee_total=fee,
        **{"fee_asset": "quote", **fields},
    )
    assert order.cum_qty is not None and order.cum_qty.scale is None
    return order


def test_quote_used_is_none_while_the_fee_is_pending_without_a_scale() -> None:
    order = _filled(1000)
    assert order.quote_used() is None
    assert order.quote_used(8) is None


def test_quote_used_is_none_without_a_fee_total_and_without_a_scale() -> None:
    order = _filled(None)
    assert order.quote_used() is None
    assert order.quote_used(8) is None


def test_quote_used_is_none_for_an_unknown_fee_asset_without_a_scale() -> None:
    order = _filled(1500, fee_asset=None)
    assert order.quote_used() is None
    assert order.quote_used(8) is None


def test_quote_unspent_is_none_while_the_fee_is_pending_without_a_base_scale() -> None:
    order = _filled(1000, submitted_max_quote_debit_scaled="1250000")
    assert order.quote_unspent(quote_quantity_scale=6) is None
    assert order.quote_unspent(quote_quantity_scale=6, base_quantity_scale=6) is None
    assert (
        _filled(None, submitted_max_quote_debit_scaled="1250000").quote_unspent(
            quote_quantity_scale=6
        )
        is None
    )


def test_quote_unspent_is_none_while_the_fee_is_pending_without_any_scale() -> None:
    order = _filled(1000, submitted_max_quote_debit_scaled="1250000")
    assert order.quote_unspent() is None


def test_a_covered_fee_still_needs_the_base_scale() -> None:
    order = _filled(1500, submitted_max_quote_debit_scaled="1250000")
    with pytest.raises(PolyesterValidationError, match="base_quantity_scale is required"):
        order.quote_used()
    with pytest.raises(PolyesterValidationError, match="base_quantity_scale is required"):
        order.quote_unspent(quote_quantity_scale=6)
    with pytest.raises(PolyesterValidationError, match="quote_quantity_scale is required"):
        order.quote_unspent(base_quantity_scale=8)
    assert order.quote_used(8) == Decimal("0.152")
    assert order.quote_unspent(quote_quantity_scale=6, base_quantity_scale=8) == Decimal("1.098")


def test_a_passed_scale_is_still_checked_while_the_fee_is_pending() -> None:
    order = _filled(1000, submitted_max_quote_debit_scaled="1250000")
    with pytest.raises(PolyesterValidationError, match="base_quantity_scale"):
        order.quote_used(37)
    with pytest.raises(PolyesterValidationError, match="base_quantity_scale"):
        order.quote_unspent(quote_quantity_scale=6, base_quantity_scale=-1)
    with pytest.raises(PolyesterValidationError, match="quote_quantity_scale"):
        order.quote_unspent(quote_quantity_scale=37)
