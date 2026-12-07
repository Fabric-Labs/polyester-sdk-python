"""No public order codec drops an order's attached risk.

Every function of ``polyester.codecs.orders`` that takes an ``orders.create``
request either encodes its ``attached_risk`` or refuses it. A codec that
returned the order without it would let a caller believe a take-profit or
stop-loss was attached when none was.
"""

from __future__ import annotations

import inspect
import typing
from typing import Any

import pytest
from google.protobuf import text_format
from google.protobuf.message import Message

import polyester.codecs
from polyester.codecs import orders
from polyester.errors import PolyesterValidationError
from polyester.models import CreateOrderRequest

RISK = {
    "take_profit": {"trigger_price": "45000", "child": {"market_ioc": {}}},
    "stop_loss": {"trigger_price": "35000", "child": {"market_ioc": {}}},
}

# The order codecs the SDK builds orders.create and orders.preview with.
KNOWN = {"order_intent_from_request", "create_order_to_proto", "preview_order_to_proto"}


def _request_codecs() -> dict[str, Any]:
    """Public functions of the orders codec module whose first parameter is a
    ``CreateOrderRequest``."""
    found = {}
    for name, fn in inspect.getmembers(orders, inspect.isfunction):
        if name.startswith("_") or fn.__module__ != orders.__name__:
            continue
        first = next(iter(inspect.signature(fn).parameters), None)
        if first is not None and typing.get_type_hints(fn).get(first) is CreateOrderRequest:
            found[name] = fn
    return found


CODECS = _request_codecs()


def test_the_sweep_finds_the_order_codecs() -> None:
    assert set(CODECS) >= KNOWN


def _risk_legs(built: object) -> int:
    if isinstance(built, Message):
        text = text_format.MessageToString(built)
        return text.count("take_profit {") + text.count("stop_loss {")
    text = repr(built)
    return sum(text.count(key) for key in ("take_profit", "takeProfit", "stop_loss", "stopLoss"))


@pytest.mark.parametrize("name", sorted(CODECS))
def test_a_codec_encodes_the_attached_risk_or_refuses_it(name: str) -> None:
    request = CreateOrderRequest(
        symbol="BTC-USDT",
        symbol_id=1,
        side="buy",
        order_type="limit",
        qty="0.1",
        price="40000",
        attached_risk=RISK,
    )
    try:
        built = CODECS[name](request, quantity_scale=8)
    except PolyesterValidationError as refused:
        assert "attached_risk" in str(refused)
        return
    assert _risk_legs(built) == 2, f"{name} dropped attached_risk: {built!r}"


def test_the_flat_wire_helper_is_gone() -> None:
    """``create_order_to_wire`` read only an order's own fields; the SDK
    builds the order with ``create_order_to_proto``."""
    assert not hasattr(orders, "create_order_to_wire")
    with pytest.raises(AttributeError):
        polyester.codecs.create_order_to_wire  # noqa: B018
    from polyester.codecs import normalize_create_order_request

    assert normalize_create_order_request is orders.normalize_create_order_request
