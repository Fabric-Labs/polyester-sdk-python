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
