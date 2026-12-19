"""A fill's fees as exact decimals: the trading fee signed, positive for a
charge and negative for a rebate, and the integrator fee apart, never negative.
All 128 bits and 18 decimals of the E18 magnitudes are kept."""

from __future__ import annotations

from decimal import Decimal

import pytest

from polyester.models import UserTrade

MAX_U128 = (1 << 128) - 1
# The largest magnitude, written out: Decimal arithmetic would round it.
MAX_FEE = "340282366920938463463.374607431768211455"


def _trade(**fields: object) -> UserTrade:
    return UserTrade(symbol_id=1, match_id="1", order_id="ord_1", side="buy", **fields)  # type: ignore[arg-type]


@pytest.mark.parametrize(
    ("fee", "rebate", "signed"),
    [
        ("95123450000000000", False, Decimal("0.09512345")),
        ("95123450000000000", True, Decimal("-0.09512345")),
        ("0", True, Decimal("0")),
        ("0", False, Decimal("0")),
        (str(MAX_U128), True, Decimal("-" + MAX_FEE)),
    ],
)
def test_signed_fee_is_exact_and_negative_for_a_rebate(
    fee: str, rebate: bool, signed: Decimal
) -> None:
    trade = _trade(fee_amount_e18=fee, fee_is_rebate=rebate)
    assert trade.signed_fee == signed
    assert str(trade.signed_fee) == str(signed)
    # A zero rebate is a plain zero, never -0.
    if signed == 0:
        assert not trade.signed_fee.is_signed()


def test_integrator_fee_is_separate_and_never_negative() -> None:
    trade = _trade(
        fee_amount_e18="4000000000000",
        fee_is_rebate=True,
        integrator_fee_amount_e18="1000000000000000",
    )
    assert trade.signed_fee == Decimal("-0.000004")
    assert trade.integrator_fee == Decimal("0.001")
    assert _trade().integrator_fee == Decimal("0")
    assert _trade(integrator_fee_amount_e18=str(MAX_U128)).integrator_fee == Decimal(MAX_FEE)
