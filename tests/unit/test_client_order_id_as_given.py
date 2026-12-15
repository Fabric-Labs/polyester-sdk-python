"""A client order ID is sent exactly as given, never trimmed.

The contract allows 1 to 36 of ``A-Z a-z 0-9 . _ : / -``: whitespace anywhere
breaks it, and the API refuses such an ID with
``ERROR_CODE_INVALID_CLIENT_ORDER_ID``. The SDK checks the rule before sending,
so an ID with surrounding whitespace keeps it and is refused, never trimmed
and placed under a shorter ID; a batch create item sends it for the API to
refuse that item alone. ``None`` or ``""`` sends no ID; a whitespace-only ID is
refused before sending, never sent as no ID.
"""

from __future__ import annotations

from typing import Any

import pytest

from polyester.codecs.orders import (
    batch_cancel_orders_to_proto,
    batch_replace_orders_to_proto,
    modify_order_to_proto,
    order_intent_from_request,
    set_order_key,
)
from polyester.errors import PolyesterValidationError
from polyester.gen.orders.v1 import orders_pb2, orders_read_pb2
from polyester.models import BatchReplaceItem, ClientOrderId, CreateOrderRequest, OrderId

INVALID = "ERROR_CODE_INVALID_CLIENT_ORDER_ID"
PADDED = ["qa-r115v-658e810bc72a44 ", " qa-r115v-658e810bc72a44", "\tqa-1"]
BLANK = [" ", "  ", "\t", "\n"]


def _intent(client_order_id: str | None, *, send: bool = False) -> orders_pb2.OrderIntent:
    request = CreateOrderRequest(
        symbol_id=1,
        side="buy",
        order_type="limit",
        qty="1",
        price="1",
        client_order_id=client_order_id,
    )
    return order_intent_from_request(request, quantity_scale=0, send=send)


@pytest.mark.parametrize("value", PADDED)
def test_create_refuses_a_padded_id_with_the_apis_code(value: str) -> None:
    with pytest.raises(PolyesterValidationError) as raised:
        _intent(value)
    assert raised.value.code == INVALID
    assert [(v.field_path, v.rule_id) for v in raised.value.violations] == [
        ("order.client_order_id", "format")
    ]


@pytest.mark.parametrize("value", PADDED)
def test_a_batch_create_item_sends_a_padded_id_as_given(value: str) -> None:
    assert _intent(value, send=True).client_order_id == value


@pytest.mark.parametrize("send", [False, True], ids=["create", "batch create item"])
@pytest.mark.parametrize("value", BLANK)
def test_a_whitespace_only_id_is_refused_never_sent_as_none(value: str, send: bool) -> None:
    with pytest.raises(PolyesterValidationError, match="client_order_id must not be blank"):
        _intent(value, send=send)


@pytest.mark.parametrize("send", [False, True], ids=["create", "batch create item"])
@pytest.mark.parametrize("value", [None, ""])
def test_none_or_empty_sends_no_id(value: str | None, send: bool) -> None:
    assert _intent(value, send=send).client_order_id == ""


def test_a_valid_id_is_sent_as_given() -> None:
    assert _intent("qa-r115v-658e810bc72a44").client_order_id == "qa-r115v-658e810bc72a44"


def _modify(new_client_order_id: str | None) -> orders_pb2.ModifyOrderRequest:
    return modify_order_to_proto(
        symbol="BTC-USDT",
        symbol_id=1,
        key=OrderId(10),
        new_qty="1",
        new_client_order_id=new_client_order_id,
        quantity_scale=0,
    )


def _replace(new_client_order_id: str | None) -> orders_pb2.BatchReplaceOrdersRequest:
    return batch_replace_orders_to_proto(
        items=[
            BatchReplaceItem(key=OrderId(10), new_qty="1", new_client_order_id=new_client_order_id)
        ],
        symbol_id=1,
        quantity_scale=0,
    )


_NEW_ID = {
    "modify": lambda v: _modify(v).new_client_order_id,
    "batch replace": lambda v: _replace(v).items[0].new_client_order_id,
}


@pytest.mark.parametrize("value", PADDED)
@pytest.mark.parametrize("name", _NEW_ID)
def test_a_padded_new_client_order_id_is_refused(name: str, value: str) -> None:
    with pytest.raises(PolyesterValidationError) as raised:
        _NEW_ID[name](value)
    assert raised.value.code == INVALID


@pytest.mark.parametrize("value", BLANK)
@pytest.mark.parametrize("name", _NEW_ID)
def test_a_whitespace_only_new_client_order_id_is_refused(name: str, value: str) -> None:
    with pytest.raises(PolyesterValidationError, match="new_client_order_id must not be blank"):
        _NEW_ID[name](value)


@pytest.mark.parametrize("name", _NEW_ID)
def test_a_new_client_order_id_is_sent_as_given_and_none_or_empty_keeps_it(name: str) -> None:
    assert _NEW_ID[name]("qa-2") == "qa-2"
    assert _NEW_ID[name](None) == ""
    assert _NEW_ID[name]("") == ""


def _key(value: str) -> orders_read_pb2.GetOrderRequest:
    request = orders_read_pb2.GetOrderRequest()
    set_order_key(request, ClientOrderId(value), op="get")
    return request


@pytest.mark.parametrize("value", PADDED)
def test_a_padded_client_order_id_key_is_refused(value: str) -> None:
    with pytest.raises(PolyesterValidationError) as raised:
        _key(value)
    assert raised.value.code == INVALID
    with pytest.raises(PolyesterValidationError) as raised:
        batch_cancel_orders_to_proto(items=[{"key": ClientOrderId(value)}])
    assert raised.value.code == INVALID


def test_a_client_order_id_key_is_sent_as_given() -> None:
    assert _key("qa-3").client_order_id == "qa-3"


@pytest.mark.parametrize("value", BLANK)
def test_a_blank_client_order_id_key_is_still_refused_as_empty(value: str) -> None:
    with pytest.raises(PolyesterValidationError, match="non-empty ClientOrderId"):
        _key(value)


def test_batch_replace_targets_are_compared_exactly() -> None:
    # Two keys that differ only by padding are not one target: the padded one
    # is refused for its own format, not as a repeat.
    items: list[Any] = [
        BatchReplaceItem(key=ClientOrderId("qa-4"), new_qty="1"),
        BatchReplaceItem(key=ClientOrderId("qa-4 "), new_qty="1"),
    ]
    with pytest.raises(PolyesterValidationError) as raised:
        batch_replace_orders_to_proto(items=items, symbol_id=1, quantity_scale=0)
    assert "repeat" not in str(raised.value)
    assert raised.value.code == INVALID
