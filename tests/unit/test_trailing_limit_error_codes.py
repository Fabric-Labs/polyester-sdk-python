"""Client-side checks of an attached trailing stop's maximum raise the server's
codes, rule IDs and field paths (contract note 1812Z)."""

from __future__ import annotations

from decimal import Decimal
from typing import Any

import pytest

from polyester import Price
from polyester.codecs.orders import (
    modify_order_to_proto,
    order_intent_from_request,
    risk_policy_from_dict,
)
from polyester.errors import PolyesterValidationError
from polyester.models import AttachedRisk, ClientOrderId, CreateOrderRequest
from polyester.models.trading import TrailingStop
from polyester.pure import polyester as pure
from tests.unit.pure_equivalence import MARKET

CREATE_PATH = "order.attached_risk.trailing_stop.limit_price_ticks"


def _create(side: str, trailing_stop: dict[str, Any]) -> Any:
    return order_intent_from_request(
        CreateOrderRequest(
            symbol="BTC-USDT",
            symbol_id=1,
            side=side,
            order_type="limit",
            tif="gtc",
            qty="0.002",
            price="100",
            attached_risk={"trailing_stop": trailing_stop},
        ),
        quantity_scale=8,
    )


@pytest.mark.parametrize(
    ("side", "trailing_stop", "code", "rule_id"),
    [
        ("buy", {"trailing_distance_bps": 100, "limit_price": "105"},
         "ERROR_CODE_BAD_PRICE", "sell_unset"),
        ("sell", {"trailing_distance_bps": 100},
         "ERROR_CODE_TRIGGER_BUY_REQUIRES_LIMIT", "buy_required"),
        ("sell", {"trailing_distance_bps": 100, "limit_price": "0"},
         "ERROR_CODE_TRIGGER_BUY_REQUIRES_LIMIT", "buy_required"),
        ("sell", {"trailing_distance_bps": 100, "activation_price": "106", "limit_price": "105"},
         "ERROR_CODE_BAD_PRICE", "buy_at_least_activation"),
    ],
    ids=["set-on-buy", "missing-on-sell", "zero-on-sell", "below-activation"],
)
def test_create_refusals_read_like_the_server(
    side: str, trailing_stop: dict[str, Any], code: str, rule_id: str
) -> None:
    with pytest.raises(PolyesterValidationError) as caught:
        _create(side, trailing_stop)

    assert caught.value.code == code
    [violation] = caught.value.violations
    assert (violation.field_path, violation.rule_id) == (CREATE_PATH, rule_id)


def test_modify_names_the_new_attached_risk_field() -> None:
    with pytest.raises(PolyesterValidationError) as caught:
        modify_order_to_proto(
            symbol="BTC-USDT",
            symbol_id=1,
            key=ClientOrderId("cid-1"),
            new_attached_risk=AttachedRisk(
                trailing_stop=TrailingStop(
                    distance_bps=100,
                    activation_price=Price.from_ticks(106),
                    limit_price=Price.from_ticks(105),
                )
            ),
        )

    assert caught.value.code == "ERROR_CODE_BAD_PRICE"
    [violation] = caught.value.violations
    assert violation.field_path == "new_attached_risk.trailing_stop.limit_price_ticks"
    assert violation.rule_id == "buy_at_least_activation"


def test_sdk_only_validation_errors_carry_no_code() -> None:
    with pytest.raises(PolyesterValidationError) as caught:
        _create("sell", {})
    assert caught.value.code is None
    assert caught.value.violations == []


# Every maximum that is not positive reads as limit_price="0" does on a
# selling order, however it is given: decimal string, Decimal, Price or ticks.
NOT_POSITIVE = [
    {"limit_price": "0"},
    {"limit_price": Decimal("0")},
    {"limit_price": Price.from_ticks(0)},
    {"limit_price": "-1"},
    {"limit_price": "-0"},
    {"limit_price": " -0.5 "},
    {"limit_price": Decimal("-1")},
    {"limit_price_ticks": 0},
    {"limit_price_ticks": "0"},
    {"limit_price_ticks": -1},
    {"limit_price_ticks": "-1"},
    {"limitPriceTicks": -1},
]


def _sell_risk(maximum: dict[str, Any]) -> Any:
    return risk_policy_from_dict(
        {"trailing_stop": {"trailing_distance_bps": 100, **maximum}},
        symbol="BTC-USDT",
        side="sell",
        risk_field="order.attached_risk",
    )


@pytest.mark.parametrize("maximum", NOT_POSITIVE, ids=repr)
def test_a_maximum_that_is_not_positive_on_a_sell_is_buy_required(maximum: dict[str, Any]) -> None:
    for encode in (_sell_risk, lambda m: _create("sell", {"trailing_distance_bps": 100, **m})):
        with pytest.raises(PolyesterValidationError, match="must be positive") as caught:
            encode(maximum)
        assert caught.value.code == "ERROR_CODE_TRIGGER_BUY_REQUIRES_LIMIT"
        [violation] = caught.value.violations
        assert (violation.field_path, violation.rule_id) == (CREATE_PATH, "buy_required")


@pytest.mark.parametrize("maximum", [{"limit_price_ticks": 0}, {"limit_price": "-1"}], ids=repr)
def test_pure_py_codes_a_maximum_that_is_not_positive(maximum: dict[str, Any]) -> None:
    with pytest.raises(ValueError, match="must be positive") as caught:
        pure.orders.create(
            MARKET,
            side="sell",
            order_type="limit",
            qty="0.01",
            price="39000",
            attached_risk={"trailing_stop": {"trailing_distance_bps": 100, **maximum}},
        )
    assert getattr(caught.value, "code", None) == "ERROR_CODE_TRIGGER_BUY_REQUIRES_LIMIT"


# A maximum that does not parse keeps its own uncoded error.
@pytest.mark.parametrize(
    ("maximum", "message"),
    [
        ({"limit_price": "abc"}, "limit_price must be a valid decimal string"),
        ({"limit_price": "-abc"}, "limit_price must be a valid decimal string"),
        ({"limit_price_ticks": "abc"}, "limit_price_ticks must be an integer"),
        ({"limit_price_ticks": "-1.5"}, "limit_price_ticks must be an integer"),
        ({"limit_price_ticks": 1.5}, "limit_price_ticks must be an integer"),
        ({"limit_price_ticks": True}, "limit_price_ticks must be an integer"),
    ],
    ids=repr,
)
def test_a_malformed_maximum_keeps_its_error(maximum: dict[str, Any], message: str) -> None:
    with pytest.raises(PolyesterValidationError, match=message) as caught:
        _sell_risk(maximum)
    assert caught.value.code is None
    assert caught.value.violations == []


@pytest.mark.parametrize(
    ("maximum", "ticks"),
    [
        ({"limit_price": "30000"}, 30_000_000_000_000),
        ({"limit_price_ticks": 3_000_000_000_000_000}, 3_000_000_000_000_000),
        ({"limit_price_ticks": "1"}, 1),
    ],
    ids=repr,
)
def test_a_positive_maximum_on_a_sell_still_encodes(maximum: dict[str, Any], ticks: int) -> None:
    assert _sell_risk(maximum).trailing_stop.limit_price_ticks == ticks


# On a buying order any maximum is one too many: a maximum that is not
# positive reads as a positive one does there, BAD_PRICE / sell_unset.
@pytest.mark.parametrize("maximum", NOT_POSITIVE, ids=repr)
def test_a_maximum_that_is_not_positive_on_a_buy_is_sell_unset(maximum: dict[str, Any]) -> None:
    def risk(m: dict[str, Any]) -> Any:
        return risk_policy_from_dict(
            {"trailing_stop": {"trailing_distance_bps": 100, **m}}, symbol="BTC-USDT", side="buy"
        )

    for encode in (risk, lambda m: _create("buy", {"trailing_distance_bps": 100, **m})):
        with pytest.raises(PolyesterValidationError, match="unset when the order buys") as caught:
            encode(maximum)
        assert caught.value.code == "ERROR_CODE_BAD_PRICE"
        [violation] = caught.value.violations
        assert (violation.field_path, violation.rule_id) == (CREATE_PATH, "sell_unset")


# Without the order's side (modify, batch replace) the server applies the
# side rule; a maximum that is not positive is refused before sending, with
# no code and no violation, in either spelling.
@pytest.mark.parametrize("maximum", NOT_POSITIVE, ids=repr)
def test_a_maximum_that_is_not_positive_without_a_side_has_no_code(maximum: dict[str, Any]) -> None:
    def risk(m: dict[str, Any]) -> Any:
        return risk_policy_from_dict(
            {"trailing_stop": {"trailing_distance_bps": 100, **m}},
            symbol="BTC-USDT",
            risk_field="new_attached_risk",
        )

    def modify(m: dict[str, Any]) -> Any:
        return modify_order_to_proto(
            symbol="BTC-USDT",
            symbol_id=1,
            key=ClientOrderId("cid-1"),
            new_attached_risk={"trailing_stop": {"trailing_distance_bps": 100, **m}},
        )

    name = "limit_price_ticks" if "limit_price" not in maximum else "limit_price"
    for encode in (risk, modify):
        with pytest.raises(PolyesterValidationError, match=rf"\.{name} must be positive$") as err:
            encode(maximum)
        assert err.value.code is None
        assert err.value.violations == []
