"""Two order checks answer as the exchange's own order check does.

A SELL sized by ``quote_proceeds`` cannot carry ``attached_risk``, and an
iceberg's ``display_qty`` cannot be negative, whatever form it is given in.
Each is refused before sending with ``ERROR_CODE_VALIDATION_ERROR`` and the
field violation the server names, on ``orders.create`` and in ``polyester.pure``,
at the place the server checks it among the order's other fields. A negative
display is refused on each ``orders.batch_create`` item too (``items[i].``); a
batch item with quote proceeds and attached risk is sent, and the API rejects
that item alone.
"""

from __future__ import annotations

from collections.abc import Callable
from datetime import UTC, datetime, timedelta
from decimal import Decimal
from typing import Any

import pytest

from polyester.codecs.orders import (
    batch_create_orders_to_proto,
    normalize_create_order_request,
    order_intent_from_request,
)
from polyester.errors import PolyesterValidationError
from polyester.pure import polyester as pure
from tests.unit.pure_equivalence import MARKET

VALIDATION_ERROR = "ERROR_CODE_VALIDATION_ERROR"
NO_RISK = "quote proceeds sizing cannot carry attached risk"
NON_NEGATIVE = "display_qty must be non-negative"
SELL_ONLY = "quote_proceeds is only valid for sell market or limit IOC orders"
STOP_LOSS = {"stop_loss": {"trigger_price": "90"}}
TAKE_PROFIT = {"take_profit": {"trigger_price": "110"}}

PROCEEDS = {
    "symbol": "BTC-USDT",
    "symbol_id": 1,
    "side": "sell",
    "order_type": "market",
    "quote_proceeds": "5",
}
LIMIT = {
    "symbol": "BTC-USDT",
    "symbol_id": 1,
    "side": "buy",
    "order_type": "limit",
    "tif": "gtc",
    "qty": "0.002",
    "price": "100",
}
GTD_EXPIRY = (datetime.now(UTC) + timedelta(hours=1)).strftime("%Y-%m-%dT%H:%M:%SZ")


def _create(base: dict[str, Any], **changes: Any) -> Callable[[], Any]:
    data = {name: value for name, value in {**base, **changes}.items() if value is not None}
    return lambda: order_intent_from_request(
        normalize_create_order_request(data), quantity_scale=8, quote_quantity_scale=6
    )


def _refusal(call: Callable[[], Any]) -> PolyesterValidationError:
    with pytest.raises(PolyesterValidationError) as caught:
        call()
    return caught.value


def _violations(exc: PolyesterValidationError) -> list[tuple[str, str]]:
    return [(v.field_path, v.rule_id) for v in exc.violations]


@pytest.mark.parametrize(
    ("changes", "path"),
    [
        ({"attached_risk": STOP_LOSS}, "order.quote_proceeds_scaled"),
        ({"attached_risk": TAKE_PROFIT}, "order.quote_proceeds_scaled"),
        # A limit IOC sell takes quote proceeds sizing, and still no risk.
        (
            {"order_type": "limit", "tif": "ioc", "price": "100", "attached_risk": STOP_LOSS},
            "order.quote_proceeds_scaled",
        ),
        # An attached_risk message naming no leg is attached risk to the server.
        ({"attached_risk": {}}, "order.quote_proceeds_scaled"),
    ],
    ids=["stop_loss", "take_profit", "limit_ioc", "no_leg"],
)
def test_quote_proceeds_with_attached_risk_is_refused(changes: dict[str, Any], path: str) -> None:
    err = _refusal(_create(PROCEEDS, **changes))

    assert err.code == VALIDATION_ERROR
    assert str(err) == NO_RISK
    assert _violations(err) == [(path, "no_attached_risk")]


def test_quote_proceeds_without_attached_risk_and_quote_debit_with_it_are_sent() -> None:
    intent = _create(PROCEEDS)()
    assert intent.quote_proceeds_scaled == 5_000_000
    debit = {**PROCEEDS, "side": "buy", "quote_proceeds": None, "max_quote_debit": "5"}
    assert _create(debit, attached_risk=STOP_LOSS)().HasField("attached_risk")


@pytest.mark.parametrize(
    ("changes", "code", "message", "violations"),
    [
        # Not positive, then the side, then the risk: the server's order.
        (
            {"quote_proceeds": "0", "attached_risk": STOP_LOSS},
            "ERROR_CODE_BAD_QTY",
            None,
            [("order.quote_proceeds_scaled", "positive")],
        ),
        (
            {"side": "buy", "attached_risk": STOP_LOSS},
            VALIDATION_ERROR,
            SELL_ONLY,
            [("order.quote_proceeds_scaled", "sell_only")],
        ),
        # The risk before the time in force a GTC sell cannot take.
        (
            {"order_type": "limit", "tif": "gtc", "price": "100", "attached_risk": STOP_LOSS},
            VALIDATION_ERROR,
            NO_RISK,
            [("order.quote_proceeds_scaled", "no_attached_risk")],
        ),
        # The API only falls back to no_attached_risk: a precise code it
        # checks later answers instead.
        (
            {"attached_risk": STOP_LOSS, "fee_asset": "base"},
            "ERROR_CODE_FEE_ASSET_NOT_ALLOWED",
            None,
            [("order.fee_asset", "sell_quote_only")],
        ),
        (
            {"attached_risk": STOP_LOSS, "client_order_id": "a b"},
            "ERROR_CODE_INVALID_CLIENT_ORDER_ID",
            None,
            [("order.client_order_id", "format")],
        ),
        (
            {"attached_risk": STOP_LOSS, "self_trade_prevention_mode": "nope"},
            "ERROR_CODE_INVALID_STP_MODE",
            None,
            [("order.self_trade_prevention_mode", "defined")],
        ),
    ],
    ids=[
        "positive_first",
        "sell_only_first",
        "before_ioc_only",
        "fee_asset_after",
        "client_order_id_after",
        "stp_mode_after",
    ],
)
def test_quote_proceeds_with_attached_risk_in_the_servers_order(
    changes: dict[str, Any], code: str, message: str | None, violations: list[tuple[str, str]]
) -> None:
    err = _refusal(_create(PROCEEDS, **changes))

    assert err.code == code
    if message is not None:
        assert str(err) == message
    assert _violations(err) == violations


@pytest.mark.parametrize(
    ("changes", "path"),
    [
        ({"display_qty": "-1"}, "order.limit_gtc.display_qty_scaled"),
        ({"display_qty": " -0.5 "}, "order.limit_gtc.display_qty_scaled"),
        ({"display_qty": Decimal("-1")}, "order.limit_gtc.display_qty_scaled"),
        ({"display_qty": "-0.000000001"}, "order.limit_gtc.display_qty_scaled"),
        (
            {"tif": "gtd", "expires_at": GTD_EXPIRY, "display_qty": "-0.5"},
            "order.limit_gtd.display_qty_scaled",
        ),
    ],
    ids=["string", "padded_string", "decimal", "past_the_scale", "gtd"],
)
def test_a_negative_display_qty_is_refused_whatever_its_form(
    changes: dict[str, Any], path: str
) -> None:
    err = _refusal(_create(LIMIT, **changes))

    assert err.code == VALIDATION_ERROR
    assert str(err) == NON_NEGATIVE
    assert _violations(err) == [(path, "non_negative")]


def test_polyester_pure_refuses_both_with_the_code_and_violation() -> None:
    """The vendored builders raise ValueError, tagged in CPython."""
    with pytest.raises(ValueError) as caught:
        pure.orders.create(
            MARKET, side="sell", order_type="market", quote_proceeds="5", attached_risk=STOP_LOSS
        )
    assert str(caught.value) == NO_RISK
    assert caught.value.code == VALIDATION_ERROR  # type: ignore[attr-defined]
    violations = caught.value.violations  # type: ignore[attr-defined]
    assert [(v["field_path"], v["rule_id"]) for v in violations] == [
        ("order.quote_proceeds_scaled", "no_attached_risk")
    ]

    with pytest.raises(ValueError) as caught:
        pure.orders.create(
            MARKET, side="buy", order_type="limit", qty="0.002", price="100", display_qty="-1"
        )
    assert str(caught.value) == NON_NEGATIVE
    assert caught.value.code == VALIDATION_ERROR  # type: ignore[attr-defined]
    violations = caught.value.violations  # type: ignore[attr-defined]
    assert [(v["field_path"], v["rule_id"]) for v in violations] == [
        ("order.limit_gtc.display_qty_scaled", "non_negative")
    ]


@pytest.mark.parametrize(
    ("item", "message", "violations"),
    [
        (
            {**LIMIT, "display_qty": "-1"},
            NON_NEGATIVE,
            [("items[1].limit_gtc.display_qty_scaled", "non_negative")],
        ),
    ],
    ids=["negative_display_qty"],
)
def test_a_batch_create_item_is_refused_under_its_index(
    item: dict[str, Any], message: str, violations: list[tuple[str, str]]
) -> None:
    items = [LIMIT, item]
    err = _refusal(lambda: batch_create_orders_to_proto(items=items, item_scales=[(8, 6)] * 2))

    assert err.code == VALIDATION_ERROR
    assert str(err) == message
    assert _violations(err) == violations
