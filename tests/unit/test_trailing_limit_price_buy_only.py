"""A maximum price on a trailing stop that sells is refused before sending with
the API's own code, ``ERROR_CODE_TRAILING_LIMIT_PRICE_BUY_ONLY`` (329), its
field path and rule ``sell_unset``, wherever the SDK checks it: an attached
trailing stop on an order that buys, and a standalone trailing stop trigger
that sells, through the codecs and ``polyester.pure``."""

from __future__ import annotations

from collections.abc import Callable
from decimal import Decimal
from typing import Any

import pytest

from polyester.codecs.orders import (
    batch_replace_orders_to_proto,
    modify_order_to_proto,
    order_intent_from_request,
    preview_order_to_proto,
    risk_policy_from_dict,
)
from polyester.codecs.triggers import create_trigger_to_proto
from polyester.errors import PolyesterValidationError
from polyester.gen.orders.v1 import orders_pb2
from polyester.models import ClientOrderId, CreateOrderRequest, OrderId
from polyester.pure import polyester as pure
from polyester.types import Price
from tests.unit.pure_equivalence import MARKET

CODE = "ERROR_CODE_TRAILING_LIMIT_PRICE_BUY_ONLY"
ATTACHED = "order.attached_risk.trailing_stop.limit_price_ticks"
TRIGGER = "trigger.trailing_stop.limit_price_ticks"
TRAILING = {"trailing_distance_bps": 100, "limit_price": "105"}


def test_the_code_is_the_contracts_329() -> None:
    assert orders_pb2.ErrorCode.Value(CODE) == 329


BUY = CreateOrderRequest(
    symbol="BTC-USDT",
    symbol_id=1,
    side="buy",
    order_type="limit",
    tif="gtc",
    qty="0.002",
    price="100",
    attached_risk={"trailing_stop": TRAILING},
)


def _pure_create() -> Any:
    return pure.orders.create(
        MARKET,
        side="buy",
        order_type="limit",
        qty="0.01",
        price="39000",
        attached_risk={"trailing_stop": TRAILING},
    )


def _trigger(side: str = "sell", **maximum: Any) -> Any:
    return create_trigger_to_proto(
        symbol="BTC-USDT",
        symbol_id=1,
        quantity_scale=8,
        trigger_type="trailing_stop",
        side=side,
        qty="0.002",
        trailing_distance_bps=100,
        **(maximum if side == "buy" else {"limit_price": "105"}),
    )


def _pure_trigger(side: str = "sell", **maximum: Any) -> Any:
    return pure.triggers.create(
        MARKET,
        trigger_type="trailing_stop",
        side=side,
        qty="0.002",
        trailing_distance_bps=100,
        **(maximum if side == "buy" else {"limit_price": "105"}),
    )


def _seen(refusal: Exception) -> tuple[Any, list[tuple[str, str]]]:
    violations = getattr(refusal, "violations", None) or []
    return getattr(refusal, "code", None), [
        (v["field_path"], v["rule_id"]) if isinstance(v, dict) else (v.field_path, v.rule_id)
        for v in violations
    ]


@pytest.mark.parametrize(
    ("check", "path"),
    [
        (lambda: order_intent_from_request(BUY, quantity_scale=8), ATTACHED),
        (lambda: preview_order_to_proto(BUY, quantity_scale=8), ATTACHED),
        (
            lambda: risk_policy_from_dict(
                {"trailing_stop": TRAILING}, symbol="BTC-USDT", side="buy"
            ),
            ATTACHED,
        ),
        (_pure_create, ATTACHED),
        (_trigger, TRIGGER),
        (_pure_trigger, TRIGGER),
    ],
    ids=["create", "preview", "risk-policy", "pure-create", "trigger", "pure-trigger"],
)
def test_a_maximum_on_a_selling_trailing_stop_is_refused_with_its_code(
    check: Callable[[], Any], path: str
) -> None:
    with pytest.raises((PolyesterValidationError, ValueError)) as refused:
        check()
    assert _seen(refused.value) == (CODE, [(path, "sell_unset")])


# A standalone trailing stop names its maximum at the trigger's own
# trailing_stop, never under a strategy: the same path for both side rules.
@pytest.mark.parametrize("check", [_trigger, _pure_trigger], ids=["trigger", "pure-trigger"])
@pytest.mark.parametrize("maximum", [{}, {"limit_price": "0"}], ids=["missing", "zero"])
def test_a_buying_trailing_trigger_without_a_maximum_names_the_same_field(
    check: Callable[..., Any], maximum: dict[str, Any]
) -> None:
    with pytest.raises((PolyesterValidationError, ValueError)) as refused:
        check("buy", **maximum)
    assert _seen(refused.value) == (
        "ERROR_CODE_TRIGGER_BUY_REQUIRES_LIMIT",
        [(TRIGGER, "buy_required")],
    )


# Without the order's side (a modify, a batch replace item, the risk codec
# given none), a maximum of zero is no maximum: it is sent, and the API
# answers TRIGGER_BUY_REQUIRES_LIMIT when the order sells. One below zero is
# ERROR_CODE_BAD_PRICE on every order operation, with the path create names.
def _modify(stop: dict[str, Any]) -> Any:
    return modify_order_to_proto(
        symbol="BTC-USDT",
        symbol_id=1,
        key=ClientOrderId("cid-1"),
        new_attached_risk={"trailing_stop": stop},
    ).new_attached_risk.trailing_stop


def _replace(stop: dict[str, Any]) -> Any:
    item = {"key": OrderId(42), "new_attached_risk": {"trailing_stop": stop}}
    request = batch_replace_orders_to_proto(
        items=[item], symbol_id=1, symbol="BTC-USDT", quantity_scale=8
    )
    return request.items[0].new_attached_risk.trailing_stop


def _sideless(stop: dict[str, Any]) -> Any:
    return risk_policy_from_dict(
        {"trailing_stop": stop}, symbol="BTC-USDT", risk_field="new_attached_risk"
    ).trailing_stop


SIDELESS = {
    "modify": (_modify, "new_attached_risk.trailing_stop.limit_price_ticks"),
    "batch-replace": (_replace, "items[0].new_attached_risk.trailing_stop.limit_price_ticks"),
    "risk-policy": (_sideless, "new_attached_risk.trailing_stop.limit_price_ticks"),
}
ZERO = [
    {"limit_price": "0"},
    {"limit_price": "-0"},
    {"limit_price": Decimal("0")},
    {"limit_price": Price.from_ticks(0)},
    {"limit_price_ticks": 0},
    {"limit_price_ticks": "0"},
]
BELOW_ZERO = [
    {"limit_price": "-1"},
    {"limit_price": " -0.5 "},
    {"limit_price": Decimal("-1")},
    {"limit_price_ticks": -1},
    {"limit_price_ticks": "-1"},
    {"limitPriceTicks": -1},
]


@pytest.mark.parametrize(("encode", "path"), SIDELESS.values(), ids=SIDELESS.keys())
@pytest.mark.parametrize("maximum", ZERO + BELOW_ZERO, ids=repr)
def test_without_the_orders_side_zero_is_sent_and_below_zero_is_a_bad_price(
    encode: Callable[[dict[str, Any]], Any], path: str, maximum: dict[str, Any]
) -> None:
    stop = {"trailing_distance_bps": 100, **maximum}
    if maximum in ZERO:
        sent = encode(stop)
        assert sent.trailing_distance_bps == 100
        assert sent.limit_price_ticks == 0
        return
    with pytest.raises(PolyesterValidationError) as refused:
        encode(stop)
    assert _seen(refused.value) == ("ERROR_CODE_BAD_PRICE", [(path, "positive")])
