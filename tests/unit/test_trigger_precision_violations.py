"""A trigger's or an OCO's quantity or price with more decimals than the market
takes is refused with its code and one violation, the field the exchange names
for the same refusal and its rule, as an order's is: ``step_size`` for a
quantity, ``tick_size`` for a price."""

from __future__ import annotations

from collections.abc import Callable
from typing import Any

import pytest

from polyester.codecs.triggers import create_trigger_to_proto, modify_trigger_to_proto
from polyester.errors import PolyesterValidationError
from polyester.pure import polyester as pure
from tests.unit.pure_equivalence import MARKET

QTY = "0.000000001"  # 9 decimals on a market of 8
PRICE = "50000.0000000001"  # 10 decimals: finer than any price tick
STEP = ("ERROR_CODE_QTY_STEP_SIZE", "step_size")
TICK = ("ERROR_CODE_PRICE_TICK_SIZE", "tick_size")


def _create(trigger_type: str, side: str = "sell", qty: str = "0.01", **options: Any) -> Any:
    return lambda: pure.triggers.create(
        MARKET, trigger_type=trigger_type, side=side, qty=qty, **options
    )


def _oco(qty: str = "0.01", **legs: Any) -> Any:
    return lambda: pure.triggers.create_oco(
        MARKET,
        side="sell",
        qty=qty,
        take_profit=legs.get("take_profit", {"trigger_price": "60000"}),
        stop_loss={"trigger_price": "40000"},
    )


def _modify(**patch: Any) -> Any:
    return lambda: pure.triggers.modify(MARKET, trigger_id="trg_2", **patch)


CASES: dict[str, tuple[Callable[[], Any], tuple[str, str], str]] = {
    "trigger qty": (
        _create("stop_loss", qty=QTY, trigger_price="40000"),
        STEP,
        "trigger.qty_scaled",
    ),
    "stop loss trigger price": (
        _create("stop_loss", trigger_price=PRICE),
        TICK,
        "trigger.stop_loss.trigger_price_ticks",
    ),
    "take profit trigger price": (
        _create("take_profit", trigger_price=PRICE),
        TICK,
        "trigger.take_profit.trigger_price_ticks",
    ),
    "stop loss limit child": (
        _create("stop_loss", trigger_price="40000", order_type="limit", limit_price=PRICE),
        TICK,
        "trigger.stop_loss.child.limit_gtc.price_ticks",
    ),
    "take profit limit ioc child": (
        _create(
            "take_profit", trigger_price="60000", order_type="limit", tif="ioc", limit_price=PRICE
        ),
        TICK,
        "trigger.take_profit.child.limit_ioc.price_ticks",
    ),
    "trailing maximum": (
        _create("trailing_stop", side="buy", trailing_distance_bps=100, limit_price=PRICE),
        TICK,
        "trigger.trailing_stop.limit_price_ticks",
    ),
    "trailing activation": (
        _create("trailing_stop", trailing_distance_bps=100, activation_price=PRICE),
        TICK,
        "trigger.trailing_stop.activation_price_ticks",
    ),
    "twap limit": (
        _create(
            "twap",
            order_type="limit",
            limit_price=PRICE,
            twap_duration_ms=600_000,
            twap_slice_interval_ms=60_000,
        ),
        TICK,
        "trigger.twap.limit_gtc.price_ticks",
    ),
    "pov limit": (
        _create("pov", limit_price=PRICE, pov_participation_rate_bps=500, pov_duration_ms=600_000),
        TICK,
        "trigger.pov.limit_price_ticks",
    ),
    "ladder minimum": (
        _create(
            "ladder",
            ladder_price_min=PRICE,
            ladder_price_max="60000",
            ladder_levels=5,
            ladder_distribution="even",
        ),
        TICK,
        "trigger.ladder.range.price_min_ticks",
    ),
    "ladder maximum": (
        _create(
            "ladder",
            ladder_price_min="40000",
            ladder_price_max=PRICE,
            ladder_levels=5,
            ladder_distribution="even",
        ),
        TICK,
        "trigger.ladder.range.price_max_ticks",
    ),
    "modify trigger price": (_modify(trigger_price=PRICE), TICK, "trigger_price_ticks"),
    "modify activation price": (_modify(activation_price=PRICE), TICK, "activation_price_ticks"),
    "oco qty": (_oco(qty=QTY), STEP, "oco.qty_scaled"),
    # Already carried a violation: the same shape.
    "oco leg trigger price": (
        _oco(take_profit={"trigger_price": PRICE}),
        TICK,
        "oco.take_profit.trigger_price_ticks",
    ),
}


def _seen(refusal: Exception) -> tuple[Any, list[tuple[str, str]]]:
    violations = getattr(refusal, "violations", None) or []
    return getattr(refusal, "code", None), [
        (v["field_path"], v["rule_id"]) if isinstance(v, dict) else (v.field_path, v.rule_id)
        for v in violations
    ]


@pytest.mark.parametrize(("call", "expected", "path"), CASES.values(), ids=CASES.keys())
def test_a_value_finer_than_the_market_names_its_field(
    call: Callable[[], Any], expected: tuple[str, str], path: str
) -> None:
    code, rule = expected
    with pytest.raises(ValueError) as refused:
        call()
    assert _seen(refused.value) == (code, [(path, rule)])


# The SDK's codecs raise the same, as PolyesterValidationError.
@pytest.mark.parametrize(
    ("call", "expected", "path"),
    [
        (
            lambda: create_trigger_to_proto(
                symbol="BTC-USDT",
                symbol_id=1,
                quantity_scale=8,
                trigger_type="stop_loss",
                side="sell",
                qty=QTY,
                trigger_price="40000",
            ),
            STEP,
            "trigger.qty_scaled",
        ),
        (
            lambda: modify_trigger_to_proto(
                trigger_id="trg_2", symbol="BTC-USDT", trigger_price=PRICE
            ),
            TICK,
            "trigger_price_ticks",
        ),
    ],
    ids=["create", "modify"],
)
def test_the_codecs_carry_the_same_violation(
    call: Callable[[], Any], expected: tuple[str, str], path: str
) -> None:
    code, rule = expected
    with pytest.raises(PolyesterValidationError) as refused:
        call()
    assert _seen(refused.value) == (code, [(path, rule)])
