"""A maximum price on a trailing stop that sells is refused before sending with
the API's own code, ``ERROR_CODE_TRAILING_LIMIT_PRICE_BUY_ONLY`` (329), its
field path and rule ``sell_unset``, wherever the SDK checks it: an attached
trailing stop on an order that buys, and a standalone trailing stop trigger
that sells, through the codecs and ``polyester.pure``."""

from __future__ import annotations

from collections.abc import Callable
from typing import Any

import pytest

from polyester.codecs.orders import (
    order_intent_from_request,
    preview_order_to_proto,
    risk_policy_from_dict,
)
from polyester.codecs.triggers import create_trigger_to_proto
from polyester.errors import PolyesterValidationError
from polyester.gen.orders.v1 import orders_pb2
from polyester.models import CreateOrderRequest
from polyester.pure import polyester as pure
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
