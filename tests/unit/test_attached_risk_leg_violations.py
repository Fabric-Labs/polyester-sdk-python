"""A non-positive price of an order's attached exit leg carries the violation
the API reports for it.

A create's legs are checked by the create handler, which names the field with
its ``positive`` rule (the published order-check vectors, such as
``take_profit_trigger_zero``) and keeps the SDK's sentence; a modify's
``new_attached_risk`` legs by request validation, which names ``int64.gt``
with protovalidate's text.
"""

from __future__ import annotations

from typing import Any

import pytest

from polyester.codecs.pure_bridge import pure as impl
from polyester.pure import polyester as pure
from tests.unit.pure_equivalence import MARKET

TP = "take_profit"
LIMIT_TP = {"trigger_price": "70000", "order_type": "limit", "limit_price": "0"}
CASES = [
    (
        {TP: {"trigger_price": "0"}},
        "ERROR_CODE_TRIGGER_PRICE_INVALID",
        "take_profit.trigger_price_ticks",
    ),
    (
        {"stop_loss": {"trigger_price": "0"}},
        "ERROR_CODE_TRIGGER_PRICE_INVALID",
        "stop_loss.trigger_price_ticks",
    ),
    (
        {TP: {"trigger_price_ticks": 0}},
        "ERROR_CODE_TRIGGER_PRICE_INVALID",
        "take_profit.trigger_price_ticks",
    ),
    ({TP: LIMIT_TP}, "ERROR_CODE_BAD_PRICE", "take_profit.child.limit_gtc.price_ticks"),
]
IDS = ["take-profit trigger", "stop-loss trigger", "take-profit trigger ticks", "take-profit limit"]


def _refusal(call: Any) -> ValueError:
    with pytest.raises(ValueError) as refused:
        call()
    return refused.value


@pytest.mark.parametrize(("risk", "code", "field"), CASES, ids=IDS)
def test_a_creates_leg_names_its_field_with_the_handlers_rule(
    risk: dict[str, Any], code: str, field: str
) -> None:
    exc = _refusal(
        lambda: pure.orders.create(
            MARKET, side="buy", qty="0.01", order_type="limit", price="60000", attached_risk=risk
        )
    )
    assert exc.code == code  # type: ignore[attr-defined]
    assert exc.violations == [  # type: ignore[attr-defined]
        {"field_path": f"order.attached_risk.{field}", "rule_id": "positive", "message": str(exc)}
    ]


@pytest.mark.parametrize(("risk", "code", "field"), CASES, ids=IDS)
def test_a_modifys_leg_names_its_field_with_request_validations_rule(
    risk: dict[str, Any], code: str, field: str
) -> None:
    exc = _refusal(
        lambda: pure.orders.modify(MARKET, key=pure.OrderId("ord_2gX"), new_attached_risk=risk)
    )
    assert exc.code == code  # type: ignore[attr-defined]
    assert exc.violations == [  # type: ignore[attr-defined]
        {
            "field_path": f"new_attached_risk.{field}",
            "rule_id": "int64.gt",
            "message": "must be greater than 0",
        }
    ]


# A limit child without its limit price is sent with a price of 0, which the
# API refuses at the child's price, as it refuses a price of 0.
MISSING_LIMIT = [
    {"trigger_price": "70000", "order_type": "limit"},
    {"trigger_price": "70000", "child": {"limit_gtc": {}}},
]
MISSING_IDS = ["friendly", "child"]
LIMIT_FIELD = "take_profit.child.limit_gtc.price_ticks"


@pytest.mark.parametrize("leg", MISSING_LIMIT, ids=MISSING_IDS)
def test_a_creates_limit_leg_without_a_price_names_its_field(leg: dict[str, Any]) -> None:
    exc = _refusal(
        lambda: pure.orders.create(
            MARKET,
            side="buy",
            qty="0.01",
            order_type="limit",
            price="60000",
            attached_risk={TP: leg},
        )
    )
    assert exc.code == "ERROR_CODE_BAD_PRICE"  # type: ignore[attr-defined]
    assert exc.violations == [  # type: ignore[attr-defined]
        {
            "field_path": f"order.attached_risk.{LIMIT_FIELD}",
            "rule_id": "positive",
            "message": str(exc),
        }
    ]


@pytest.mark.parametrize("leg", MISSING_LIMIT, ids=MISSING_IDS)
@pytest.mark.parametrize("request_kind", ["modify", "oco"])
def test_a_limit_leg_without_a_price_names_its_field_with_request_validations_rule(
    leg: dict[str, Any], request_kind: str
) -> None:
    if request_kind == "modify":
        call = lambda: pure.orders.modify(  # noqa: E731
            MARKET, key=pure.OrderId("ord_2gX"), new_attached_risk={TP: leg}
        )
        path = f"new_attached_risk.{LIMIT_FIELD}"
    else:
        call = lambda: impl._oco_request(  # noqa: E731
            MARKET["symbol"],
            MARKET["symbolId"],
            "sell",
            "0.001",
            leg,
            {"trigger_price": "60000"},
            8,
        )
        path = f"oco.{LIMIT_FIELD}"
    exc = _refusal(call)
    assert exc.code == "ERROR_CODE_BAD_PRICE"  # type: ignore[attr-defined]
    assert exc.violations == [  # type: ignore[attr-defined]
        {"field_path": path, "rule_id": "int64.gt", "message": "must be greater than 0"}
    ]
