"""Refusals the API's order check answers, refused before sending with the same answer.

Each row is one of the API's order-check vectors (named as the API names it):
a request and the code, field path and rule ID the API answers for it. The
SDK builds the same request with its codecs, which apply ``polyester.pure``'s
rules, and refuses it with the same triple.
"""

from __future__ import annotations

from collections.abc import Callable
from typing import Any

import pytest

from polyester.codecs.orders import (
    batch_create_orders_to_proto,
    normalize_create_order_request,
    order_intent_from_request,
)
from polyester.codecs.triggers import create_trigger_to_proto
from polyester.errors import PolyesterValidationError

LIMIT = {
    "symbol": "BTC-USDT",
    "symbol_id": 1,
    "side": "buy",
    "order_type": "limit",
    "tif": "gtc",
    "qty": "0.01",
    "price": "70000",
    "client_order_id": "vec-1",
}
TRAILING = {"trailing_distance_bps": 100}


def _order(**changes: Any) -> Callable[[], Any]:
    data = {name: value for name, value in {**LIMIT, **changes}.items() if value is not None}
    return lambda: order_intent_from_request(
        normalize_create_order_request(data), quantity_scale=8, quote_quantity_scale=6
    )


def _batch_item(**changes: Any) -> Callable[[], Any]:
    item = {name: value for name, value in {**LIMIT, **changes}.items() if value is not None}
    companion = {**LIMIT, "client_order_id": "companion-1"}
    return lambda: batch_create_orders_to_proto(
        items=[companion, item], item_scales=[(8, 6)] * 2, request_id="vectors"
    )


def _trigger(trigger_type: str, side: str | None, **options: Any) -> Callable[[], Any]:
    args: dict[str, Any] = {
        "symbol": "BTC-USDT",
        "symbol_id": 1,
        "trigger_type": trigger_type,
        "side": side,
        "qty": "0.01",
        "quantity_scale": 8,
        **options,
    }
    return lambda: create_trigger_to_proto(**args)


ROWS: dict[str, tuple[Callable[[], Any], str, str, str]] = {
    # A negative display is the API's fallback: a precise refusal after it answers.
    "precise_price_beside_negative_display": (
        _order(price="0", display_qty="-0.00000001"),
        "ERROR_CODE_BAD_PRICE",
        "order.limit_gtc.price_ticks",
        "positive",
    ),
    # A batch create item's price of 0 is sent, for the API to reject that item
    # alone; its negative display, a signed decimal, is refused on every path.
    "batch_create precise_price_beside_negative_display": (
        _batch_item(price="0", display_qty="-0.00000001"),
        "ERROR_CODE_VALIDATION_ERROR",
        "items[1].limit_gtc.display_qty_scaled",
        "non_negative",
    ),
    "negative display beside an unknown peg reference": (
        _order(display_qty="-1", peg={"reference": "nowhere"}),
        "ERROR_CODE_INVALID_PEG",
        "order.peg",
        "combination",
    ),
    "negative_display": (
        _order(display_qty="-0.00000001"),
        "ERROR_CODE_VALIDATION_ERROR",
        "order.limit_gtc.display_qty_scaled",
        "non_negative",
    ),
    # Recorded before the quote sizing's time in force, so it answers first.
    "negative display before ioc_only": (
        _order(qty=None, max_quote_debit="5", display_qty="-1"),
        "ERROR_CODE_VALIDATION_ERROR",
        "order.limit_gtc.display_qty_scaled",
        "non_negative",
    ),
    "side_missing": (
        _order(side=None),
        "ERROR_CODE_INVALID_SIDE",
        "order.side",
        "required",
    ),
    "trailing_limit_negative": (
        _order(side="sell", attached_risk={"trailing_stop": {**TRAILING, "limit_price_ticks": -1}}),
        "ERROR_CODE_BAD_PRICE",
        "order.attached_risk.trailing_stop.limit_price_ticks",
        "positive",
    ),
    "sell_trailing_with_maximum": (
        _order(
            attached_risk={"trailing_stop": {**TRAILING, "limit_price_ticks": 80_000_000_000_000}}
        ),
        "ERROR_CODE_TRAILING_LIMIT_PRICE_BUY_ONLY",
        "order.attached_risk.trailing_stop.limit_price_ticks",
        "sell_unset",
    ),
    "stop_loss_child_missing": (
        _order(
            attached_risk={"stop_loss": {"trigger_price_ticks": 60_000_000_000_000, "child": {}}}
        ),
        "ERROR_CODE_VALIDATION_ERROR",
        "order.attached_risk.stop_loss.child.execution",
        "required",
    ),
    "trigger_trailing_sell_full_slippage": (
        _trigger("trailing_stop", "sell", **TRAILING, max_slippage_bps=10_000),
        "ERROR_CODE_MAX_SLIPPAGE_INVALID",
        "trigger.trailing_stop.max_slippage_bps",
        "sell_below_10000",
    ),
    "trigger_trailing_buy_without_maximum": (
        _trigger("trailing_stop", "buy", **TRAILING),
        "ERROR_CODE_TRIGGER_BUY_REQUIRES_LIMIT",
        "trigger.trailing_stop.limit_price_ticks",
        "buy_required",
    ),
    "trigger_trailing_sell_with_maximum": (
        _trigger("trailing_stop", "sell", **TRAILING, limit_price="70000"),
        "ERROR_CODE_TRAILING_LIMIT_PRICE_BUY_ONLY",
        "trigger.trailing_stop.limit_price_ticks",
        "sell_unset",
    ),
    "trigger_trailing_buy_maximum_below_activation": (
        _trigger("trailing_stop", "buy", **TRAILING, activation_price="70000", limit_price="60000"),
        "ERROR_CODE_BAD_PRICE",
        "trigger.trailing_stop.limit_price_ticks",
        "buy_at_least_activation",
    ),
    "trigger stop_loss trigger_price_source unknown": (
        _trigger(
            "stop_loss",
            "sell",
            trigger_price="60000",
            order_type="market",
            trigger_price_source="nowhere",
        ),
        "ERROR_CODE_TRIGGER_PRICE_SOURCE_UNSUPPORTED",
        "trigger.stop_loss.trigger_price_source",
        "defined_only",
    ),
    "trigger_pov_side_missing": (
        _trigger(
            "pov",
            None,
            pov_participation_rate_bps=1000,
            pov_duration_ms=600_000,
            limit_price="70000",
        ),
        "ERROR_CODE_INVALID_SIDE",
        "trigger.pov.side",
        "required",
    ),
}


@pytest.mark.parametrize(("call", "code", "path", "rule"), ROWS.values(), ids=list(ROWS))
def test_refused_as_the_api_answers(
    call: Callable[[], Any], code: str, path: str, rule: str
) -> None:
    with pytest.raises(PolyesterValidationError) as caught:
        call()

    assert caught.value.code == code
    assert [(v.field_path, v.rule_id) for v in caught.value.violations] == [(path, rule)]
