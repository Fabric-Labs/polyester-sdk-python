"""A dict input that spells one field both ways, snake_case and camelCase, with
different values is refused, naming both keys. It used to take the snake_case
value silently. The same value under both spellings, or one spelling, is
accepted.
"""

from __future__ import annotations

from decimal import Decimal
from typing import Any

import pytest

from polyester.codecs.oco import create_oco_to_proto
from polyester.codecs.orders import (
    create_order_to_proto,
    normalize_create_order_request,
    risk_policy_from_dict,
)
from polyester.errors import PolyesterValidationError
from polyester.types import Price

# A risk leg field's two spellings, and two values that differ.
LEG_CONFLICTS = [
    ("trigger_price", "triggerPrice", "90", "91"),
    ("trigger_price_ticks", "triggerPriceTicks", 90_000_000_000, 91_000_000_000),
    ("trigger_price_source", "triggerPriceSource", "last", "index"),
    ("order_type", "orderType", "limit", "market"),
    ("limit_price", "limitPrice", "89", "88"),
]


def _leg(snake: str, camel: str, a: Any, b: Any) -> dict[str, Any]:
    leg: dict[str, Any] = {snake: a, camel: b}
    if snake not in ("trigger_price", "trigger_price_ticks"):
        leg["trigger_price"] = "90"
    if snake == "order_type":
        leg["limit_price"] = "89"
    if snake == "limit_price":
        leg["order_type"] = "limit"
    return leg


def _oco(stop_loss: dict[str, Any]):
    return create_oco_to_proto(
        symbol="BTC-USDT",
        symbol_id=1,
        side="sell",
        qty="0.1",
        take_profit={"trigger_price": "110"},
        stop_loss=stop_loss,
        quantity_scale=8,
    )


def _order(attached_risk: dict[str, Any]):
    request = normalize_create_order_request(
        {
            "symbol": "BTC-USDT",
            "symbol_id": 1,
            "side": "buy",
            "order_type": "limit",
            "qty": "0.1",
            "price": "100",
            "attached_risk": attached_risk,
        }
    )
    return create_order_to_proto(request, quantity_scale=8)


def _both_keys(snake: str, camel: str) -> str:
    return rf"(?=.*\b{snake}\b)(?=.*\b{camel}\b)"


@pytest.mark.parametrize(("snake", "camel", "a", "b"), LEG_CONFLICTS, ids=lambda v: str(v))
def test_an_oco_leg_with_conflicting_spellings_is_refused(snake, camel, a, b) -> None:
    with pytest.raises(PolyesterValidationError, match=_both_keys(snake, camel)):
        _oco(_leg(snake, camel, a, b))


@pytest.mark.parametrize(("snake", "camel", "a", "b"), LEG_CONFLICTS, ids=lambda v: str(v))
def test_an_attached_leg_with_conflicting_spellings_is_refused(snake, camel, a, b) -> None:
    with pytest.raises(PolyesterValidationError, match=_both_keys(snake, camel)):
        _order({"stop_loss": _leg(snake, camel, a, b)})


@pytest.mark.parametrize(("snake", "camel", "a", "b"), LEG_CONFLICTS, ids=lambda v: str(v))
def test_one_value_under_both_spellings_is_accepted(snake, camel, a, b) -> None:
    both = _leg(snake, camel, a, a)
    single = {k: v for k, v in both.items() if k != camel}
    assert _oco(both).oco.stop_loss == _oco(single).oco.stop_loss
    attached = _order({"stop_loss": both}).order.attached_risk
    assert attached == _order({"stop_loss": single}).order.attached_risk
    assert attached.HasField("stop_loss")


@pytest.mark.parametrize(
    ("risk", "snake", "camel"),
    [
        (
            {"take_profit": {"trigger_price": "110"}, "takeProfit": {"trigger_price": "120"}},
            "take_profit",
            "takeProfit",
        ),
        (
            {"trailing_stop": {"trailing_distance_bps": 50, "trailingDistanceBps": 60}},
            "trailing_distance_bps",
            "trailingDistanceBps",
        ),
        (
            {"trailing_stop": {"trailing_distance_ticks": 5, "distance_ticks": 6}},
            "trailing_distance_ticks",
            "distance_ticks",
        ),
        (
            {
                "trailing_stop": {
                    "trailing_distance_bps": 50,
                    "max_slippage_bps": 10,
                    "maxSlippageBps": 20,
                }
            },
            "max_slippage_bps",
            "maxSlippageBps",
        ),
        (
            {
                "trailing_stop": {
                    "trailing_distance_bps": 50,
                    "activation_price": "95",
                    "activationPrice": "96",
                }
            },
            "activation_price",
            "activationPrice",
        ),
        (
            {
                "stop_loss": {
                    "trigger_price": "90",
                    "child": {"limit_gtc": {"price": "89"}, "limitGtc": {"price": "88"}},
                }
            },
            "limit_gtc",
            "limitGtc",
        ),
        (
            {
                "stop_loss": {
                    "trigger_price": "90",
                    "child": {"limit_gtc": {"price_ticks": 89, "priceTicks": 88}},
                }
            },
            "price_ticks",
            "priceTicks",
        ),
    ],
    ids=lambda v: v if isinstance(v, str) else "",
)
def test_every_dict_encoder_refuses_conflicting_spellings(risk, snake, camel) -> None:
    with pytest.raises(PolyesterValidationError, match=_both_keys(snake, camel)):
        risk_policy_from_dict(risk, symbol="BTC-USDT", side="buy")


def test_a_peg_with_conflicting_offset_spellings_is_refused() -> None:
    both = _both_keys("offset_increments", "offsetIncrements")
    with pytest.raises(PolyesterValidationError, match=both):
        _order_with_peg({"reference": "best_bid", "offset_increments": 1, "offsetIncrements": 2})


def _order_with_peg(peg: dict[str, Any]):
    request = normalize_create_order_request(
        {
            "symbol": "BTC-USDT",
            "symbol_id": 1,
            "side": "buy",
            "order_type": "limit",
            "qty": "0.1",
            "price": "100",
            "peg": peg,
        }
    )
    return create_order_to_proto(request, quantity_scale=8)


# Two spellings whose values encode alike: accepted, and sent as the
# snake_case spelling alone would be.
ALIKE = [
    ("trigger_price", "triggerPrice", "90", Decimal("90")),
    ("trigger_price", "triggerPrice", "90", "90.0"),
    ("trigger_price", "triggerPrice", "90", Price.from_ticks(90_000_000_000)),
    ("trigger_price_ticks", "triggerPriceTicks", 90_000_000_000, "90000000000"),
    ("trigger_price_source", "triggerPriceSource", "last", "LAST"),
    ("trigger_price_source", "triggerPriceSource", "index", " index_price"),
    ("order_type", "orderType", "limit", "LIMIT"),
    ("order_type", "orderType", "limit", "limit_gtc"),
    ("limit_price", "limitPrice", "89", Decimal("89.00")),
]


@pytest.mark.parametrize(("snake", "camel", "a", "b"), ALIKE, ids=lambda v: repr(v))
def test_spellings_that_encode_alike_are_accepted(snake, camel, a, b) -> None:
    both = _leg(snake, camel, a, b)
    single = {k: v for k, v in both.items() if k != camel}
    assert _oco(both).oco.stop_loss == _oco(single).oco.stop_loss
    attached = _order({"stop_loss": both}).order.attached_risk
    assert attached == _order({"stop_loss": single}).order.attached_risk
    assert attached.HasField("stop_loss")


@pytest.mark.parametrize(
    ("both", "single"),
    [
        (
            {"take_profit": {"trigger_price": "110"}, "takeProfit": {"triggerPrice": "110.0"}},
            {"take_profit": {"trigger_price": "110"}},
        ),
        (
            {"trailing_stop": {"trailing_distance_bps": 50, "trailingDistanceBps": "50"}},
            {"trailing_stop": {"trailing_distance_bps": 50}},
        ),
        (
            {"trailing_stop": {"trailing_distance_ticks": 5, "distance_ticks": "5"}},
            {"trailing_stop": {"trailing_distance_ticks": 5}},
        ),
    ],
    ids=["take_profit", "trailing_distance_bps", "distance_ticks"],
)
def test_nested_and_other_spellings_that_encode_alike_are_accepted(both, single) -> None:
    def encode(risk):
        return risk_policy_from_dict(risk, symbol="BTC-USDT", side="buy")

    assert encode(both) == encode(single)


def test_a_peg_offset_spelled_twice_alike_is_accepted() -> None:
    both = _order_with_peg({"reference": "best_bid", "offset_increments": 1, "offsetIncrements": 1})
    single = _order_with_peg({"reference": "best_bid", "offset_increments": 1})
    assert both.order.peg == single.order.peg


@pytest.mark.parametrize(
    ("leg", "name"),
    [
        ({"trigger_price": "90", "triggerPrice": None}, "trigger_price"),
        ({"trigger_price": None, "triggerPrice": "90"}, "triggerPrice"),
    ],
)
def test_a_spelling_set_to_none_counts_as_absent(leg, name) -> None:
    assert _oco(leg).oco.stop_loss == _oco({name: "90"}).oco.stop_loss


@pytest.mark.parametrize(
    ("snake", "camel", "a", "b"),
    [
        ("trigger_price", "triggerPrice", "90", "90.5"),
        ("trigger_price", "triggerPrice", "90", Decimal("90.000000001")),
        ("trigger_price_source", "triggerPriceSource", "last", "index_price"),
    ],
    ids=lambda v: repr(v),
)
def test_spellings_that_encode_differently_are_still_refused(snake, camel, a, b) -> None:
    with pytest.raises(PolyesterValidationError, match=_both_keys(snake, camel)):
        _oco(_leg(snake, camel, a, b))


# A spelling refused alone is refused beside one that is accepted, with its
# own error: an int price, or an order type a risk leg does not take.
@pytest.mark.parametrize(
    ("snake", "camel", "a", "b", "message"),
    [
        ("trigger_price", "triggerPrice", "90", 90, "trigger_price must be a decimal string"),
        ("order_type", "orderType", "limit", "limit_ioc", "order_type must be 'market' or 'limit'"),
    ],
    ids=lambda v: repr(v),
)
def test_a_spelling_refused_alone_is_refused_with_its_own_error(
    snake, camel, a, b, message
) -> None:
    for leg in (_leg(snake, camel, a, b), _leg(snake, camel, b, a)):
        with pytest.raises(PolyesterValidationError, match=message):
            _oco(leg)


# A nested object whose key is not a string is compared like any other, and
# refused by the encoder as main refuses it: never a bare AttributeError.
def test_a_non_string_key_in_a_nested_spelling_is_refused_by_the_encoder() -> None:
    leg = {"trigger_price": "90", "trigger_price_source": {1: "x"}, "triggerPriceSource": {1: "x"}}
    with pytest.raises(
        PolyesterValidationError, match="trigger_price_source must be last or index"
    ):
        _oco(leg)


def test_a_non_string_key_in_a_spelled_twice_leg_is_an_unsupported_field() -> None:
    risk = {"take_profit": {1: "x"}, "takeProfit": {1: "x"}}
    with pytest.raises(PolyesterValidationError, match="take_profit has unsupported fields: 1"):
        risk_policy_from_dict(risk, symbol="BTC-USDT", side="buy")
