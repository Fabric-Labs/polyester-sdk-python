"""Client-side checks of an attached trailing stop's maximum raise the server's
codes, rule IDs and field paths (contract note 1812Z)."""

from __future__ import annotations

import re
from decimal import Decimal
from typing import Any

import pytest

from polyester import Price
from polyester.codecs.orders import (
    batch_create_orders_to_proto,
    batch_replace_orders_to_proto,
    modify_order_to_proto,
    order_intent_from_request,
    risk_policy_from_dict,
)
from polyester.codecs.scalars import FractionalDigitsError
from polyester.codecs.triggers import create_trigger_to_proto
from polyester.errors import PolyesterValidationError
from polyester.models import AttachedRisk, ClientOrderId, CreateOrderRequest, OrderId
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
        (
            "buy",
            {"trailing_distance_bps": 100, "limit_price": "105"},
            "ERROR_CODE_TRAILING_LIMIT_PRICE_BUY_ONLY",
            "sell_unset",
        ),
        (
            "sell",
            {"trailing_distance_bps": 100},
            "ERROR_CODE_TRIGGER_BUY_REQUIRES_LIMIT",
            "buy_required",
        ),
        (
            "sell",
            {"trailing_distance_bps": 100, "limit_price": "0"},
            "ERROR_CODE_TRIGGER_BUY_REQUIRES_LIMIT",
            "buy_required",
        ),
        (
            "sell",
            {"trailing_distance_bps": 100, "activation_price": "106", "limit_price": "105"},
            "ERROR_CODE_BAD_PRICE",
            "buy_at_least_activation",
        ),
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
    # Both distances: the oneof cannot carry them, and no code names it.
    with pytest.raises(PolyesterValidationError) as caught:
        _create("sell", {"trailing_distance_ticks": 5, "trailing_distance_bps": 5})
    assert caught.value.code is None
    assert caught.value.violations == []


def test_a_trailing_stop_without_a_distance_is_trailing_distance_invalid() -> None:
    with pytest.raises(PolyesterValidationError) as caught:
        _create("sell", {})
    assert caught.value.code == "ERROR_CODE_TRAILING_DISTANCE_INVALID"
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
# The ones below zero: request validation's int64.gt refuses them, while a
# zero maximum is no maximum to the server.
NEGATIVE = [
    {"limit_price": "-1"},
    {"limit_price": " -0.5 "},
    {"limit_price": Decimal("-1")},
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


# On a selling order a maximum below zero is a bad price, as the API's order
# check reads the price before the side rule; zero is no maximum, buy_required.
@pytest.mark.parametrize("maximum", NOT_POSITIVE, ids=repr)
def test_a_maximum_that_is_not_positive_on_a_sell_is_refused_by_sign(
    maximum: dict[str, Any],
) -> None:
    negative = maximum in NEGATIVE
    for encode in (_sell_risk, lambda m: _create("sell", {"trailing_distance_bps": 100, **m})):
        with pytest.raises(PolyesterValidationError, match="must be positive") as caught:
            encode(maximum)
        assert caught.value.code == (
            "ERROR_CODE_BAD_PRICE" if negative else "ERROR_CODE_TRIGGER_BUY_REQUIRES_LIMIT"
        )
        [violation] = caught.value.violations
        assert (violation.field_path, violation.rule_id) == (
            CREATE_PATH,
            "positive" if negative else "buy_required",
        )


@pytest.mark.parametrize(
    ("maximum", "code"),
    [
        ({"limit_price_ticks": 0}, "ERROR_CODE_TRIGGER_BUY_REQUIRES_LIMIT"),
        ({"limit_price": "-1"}, "ERROR_CODE_BAD_PRICE"),
    ],
    ids=repr,
)
def test_pure_py_codes_a_maximum_that_is_not_positive(maximum: dict[str, Any], code: str) -> None:
    with pytest.raises(ValueError, match="must be positive") as caught:
        pure.orders.create(
            MARKET,
            side="sell",
            order_type="limit",
            qty="0.01",
            price="39000",
            attached_risk={"trailing_stop": {"trailing_distance_bps": 100, **maximum}},
        )
    assert getattr(caught.value, "code", None) == code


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


# On a buying order any maximum is one too many: zero reads as a positive one
# does there, TRAILING_LIMIT_PRICE_BUY_ONLY / sell_unset; one below zero is a
# bad price first.
@pytest.mark.parametrize("maximum", NOT_POSITIVE, ids=repr)
def test_a_maximum_that_is_not_positive_on_a_buy_is_refused(maximum: dict[str, Any]) -> None:
    negative = maximum in NEGATIVE

    def risk(m: dict[str, Any]) -> Any:
        return risk_policy_from_dict(
            {"trailing_stop": {"trailing_distance_bps": 100, **m}}, symbol="BTC-USDT", side="buy"
        )

    for encode in (risk, lambda m: _create("buy", {"trailing_distance_bps": 100, **m})):
        match = "must be positive" if negative else "unset when the order buys"
        with pytest.raises(PolyesterValidationError, match=match) as caught:
            encode(maximum)
        assert caught.value.code == (
            "ERROR_CODE_BAD_PRICE" if negative else "ERROR_CODE_TRAILING_LIMIT_PRICE_BUY_ONLY"
        )
        [violation] = caught.value.violations
        assert (violation.field_path, violation.rule_id) == (
            CREATE_PATH,
            "positive" if negative else "sell_unset",
        )


# Without the order's side (modify, batch replace) the server applies the
# side rule to a zero maximum; one that is not positive is refused before
# sending, in either spelling: below zero with request validation's
# ERROR_CODE_VALIDATION_ERROR and int64.gt, zero with no code.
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
        _assert_side_rule(err.value, maximum, "new_attached_risk.trailing_stop.limit_price_ticks")


def _assert_side_rule(error: PolyesterValidationError, maximum: dict[str, Any], path: str) -> None:
    if maximum in NEGATIVE:
        assert error.code == "ERROR_CODE_VALIDATION_ERROR"
        assert [(v.field_path, v.rule_id) for v in error.violations] == [(path, "int64.gt")]
    else:
        assert error.code is None
        assert error.violations == []


def _batch_create(side: str, trailing_stop: dict[str, Any]) -> Any:
    item = CreateOrderRequest(
        symbol="BTC-USDT",
        symbol_id=1,
        side=side,
        order_type="limit",
        tif="gtc",
        qty="0.002",
        price="100",
        attached_risk={"trailing_stop": trailing_stop},
    )
    return batch_create_orders_to_proto(items=[item], quantity_scale=8)


def _batch_replace(trailing_stop: dict[str, Any]) -> Any:
    item = {"key": OrderId(42), "new_attached_risk": {"trailing_stop": trailing_stop}}
    return batch_replace_orders_to_proto(
        items=[item], symbol_id=1, symbol="BTC-USDT", quantity_scale=8
    )


def _refusal(encode: Any, stop: dict[str, Any], match: str) -> PolyesterValidationError:
    with pytest.raises(PolyesterValidationError, match=match) as caught:
        encode(stop)
    return caught.value


def _side_encoders(side: str) -> list[Any]:
    return [
        lambda s: risk_policy_from_dict({"trailing_stop": s}, symbol="BTC-USDT", side=side),
        lambda s: _create(side, s),
    ]


def _assert_rule(error: PolyesterValidationError, code: str, rule_id: str) -> None:
    assert error.code == code
    [violation] = error.violations
    assert violation.field_path.endswith("trailing_stop.limit_price_ticks")
    assert violation.rule_id == rule_id


# A batch create item's negative maximum in ticks is sent as given: the API
# applies the side rule to that item alone, and the other items go on. A
# maximum of 0, which the wire reads as none, and a signed decimal, which is
# malformed, keep the codes a single create refuses them with.
@pytest.mark.parametrize("maximum", NOT_POSITIVE, ids=repr)
def test_batch_create_sends_only_a_negative_maximum_in_ticks(maximum: dict[str, Any]) -> None:
    stop = {"trailing_distance_bps": 100, **maximum}
    [value] = maximum.values()
    in_ticks = "limit_price" not in maximum
    if in_ticks and int(value) < 0:
        for side in ("sell", "buy"):
            sent = _batch_create(side, stop).items[0].attached_risk.trailing_stop
            assert sent.limit_price_ticks == int(value)
        return
    sell = _refusal(lambda s: _batch_create("sell", s), stop, "must be positive")
    if maximum in NEGATIVE:
        _assert_rule(sell, "ERROR_CODE_BAD_PRICE", "positive")
        buy = _refusal(lambda s: _batch_create("buy", s), stop, "must be positive")
        _assert_rule(buy, "ERROR_CODE_BAD_PRICE", "positive")
        return
    _assert_rule(sell, "ERROR_CODE_TRIGGER_BUY_REQUIRES_LIMIT", "buy_required")
    signed = isinstance(value, str | Decimal) and str(value).strip().startswith("-")
    if not signed and (in_ticks or isinstance(value, str | Decimal | Price)):
        # On a buy parent a maximum of 0 is no maximum, as the API reads it.
        sent = _batch_create("buy", stop).items[0].attached_risk.trailing_stop
        assert sent.limit_price_ticks == 0
        return
    buy = _refusal(lambda s: _batch_create("buy", s), stop, "unset when the order buys")
    _assert_rule(buy, "ERROR_CODE_TRAILING_LIMIT_PRICE_BUY_ONLY", "sell_unset")


# Batch replace knows no side, as modify: the same rule as modify.
@pytest.mark.parametrize("maximum", NOT_POSITIVE, ids=repr)
def test_batch_replace_refuses_a_maximum_that_is_not_positive_without_a_code(
    maximum: dict[str, Any],
) -> None:
    error = _refusal(_batch_replace, {"trailing_distance_bps": 100, **maximum}, "must be positive")
    _assert_side_rule(error, maximum, "items[0].new_attached_risk.trailing_stop.limit_price_ticks")


# On a buying order a maximum that parses is refused as set, before it is
# compared with the activation price.
@pytest.mark.parametrize(
    "maximum",
    [
        {"limit_price": "90"},
        {"limit_price": "110"},
        {"limitPrice": "90"},
        {"limit_price": Price.from_ticks(90_000_000_000)},
        {"limit_price_ticks": 90_000_000_000},
        {"limit_price_ticks": "110000000000"},
    ],
    ids=repr,
)
def test_any_maximum_on_a_buy_is_sell_unset_before_the_activation_check(
    maximum: dict[str, Any],
) -> None:
    stop = {"trailing_distance_bps": 100, "activation_price": "100", **maximum}
    for encode in _side_encoders("buy"):
        error = _refusal(encode, stop, "unset when the order buys")
        _assert_rule(error, "ERROR_CODE_TRAILING_LIMIT_PRICE_BUY_ONLY", "sell_unset")


TICK_SIZE = "ERROR_CODE_PRICE_TICK_SIZE"


# A maximum that does not parse keeps its own error on a buying order.
@pytest.mark.parametrize(
    ("maximum", "message", "code"),
    [
        ({"limit_price": "abc"}, "limit_price must be a valid decimal string", None),
        ({"limit_price": "90.0000000001"}, "at most 9 decimal places", TICK_SIZE),
        ({"limit_price": 90}, "limit_price must be a decimal string", None),
        ({"limit_price_ticks": 2**63}, "limit_price_ticks exceeds int64 range", None),
        ({"limit_price_ticks": "1.5"}, "limit_price_ticks must be an integer", None),
    ],
    ids=repr,
)
def test_a_malformed_maximum_on_a_buy_keeps_its_error(
    maximum: dict[str, Any], message: str, code: str | None
) -> None:
    for encode in _side_encoders("buy"):
        error = _refusal(encode, {"trailing_distance_bps": 100, **maximum}, message)
        assert error.code == code
        assert all(v.rule_id != "sell_unset" for v in error.violations)


# A refusal that echoes a negative price keeps its minus sign, and is the
# same refusal, of the same class, as for the price without it.
@pytest.mark.parametrize("digits", ["0.00000000001", "1.0000000001"])
def test_an_off_grid_negative_price_is_echoed_with_its_sign(digits: str) -> None:
    def pov(price: str) -> Any:
        return create_trigger_to_proto(
            symbol="BTC-USDT",
            symbol_id=1,
            trigger_type="pov",
            side="buy",
            qty="1",
            limit_price=price,
            pov_participation_rate_bps=1000,
            pov_duration_ms=3_600_000,
            quantity_scale=8,
        )

    def trailing(price: str) -> Any:
        return _sell_risk_stop({"trailing_distance_bps": 100, "limit_price": price})

    for encode in (pov, trailing):
        negative = _refusal(encode, f"-{digits}", rf"places: -{re.escape(digits)}$")
        positive = _refusal(encode, digits, rf"places: {re.escape(digits)}$")
        assert type(negative) is type(positive)
        assert (negative.code, negative.violations) == (positive.code, positive.violations)
    assert isinstance(_refusal(pov, f"-{digits}", "places"), FractionalDigitsError)
    assert isinstance(_refusal(pov, digits, "places"), FractionalDigitsError)


def _sell_risk_stop(stop: dict[str, Any]) -> Any:
    return risk_policy_from_dict({"trailing_stop": stop}, symbol="BTC-USDT", side="sell")


# A refused limit_price_ticks names the field as limit_price does, under the
# trailing stop, whatever its sign.
@pytest.mark.parametrize(
    ("ticks", "reason"),
    [
        (-(2**70), "exceeds int64 range"),
        (2**63, "exceeds int64 range"),
        ("abc", "must be an integer"),
        (-1, "must be positive"),
    ],
    ids=repr,
)
def test_a_refused_maximum_in_ticks_names_the_trailing_stop_field(ticks: Any, reason: str) -> None:
    stop = {"trailing_distance_bps": 100, "limit_price_ticks": ticks}
    _refusal(_sell_risk_stop, stop, rf"^attached_risk\.trailing_stop\.limit_price_ticks {reason}$")
