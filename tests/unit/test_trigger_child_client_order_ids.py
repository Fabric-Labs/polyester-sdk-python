"""A client order ID that starts with ``trg:`` is refused where a new order is created.

The API reserves the prefix for the orders a trigger places, and refuses it
with ``ERROR_CODE_INVALID_CLIENT_ORDER_ID``. The SDK refuses it before sending,
with the same code, in the order intent of a create, a preview and a batch
create. The check is case-sensitive and reads the literal prefix only.

A modify's or batch replace's new client order ID is sent as given: an order a
trigger placed may keep its own ``trg:`` name, and only the API knows whether
it is that order's own. A trigger's child keeps its ``trg:`` name: reading,
cancelling or modifying it by that client order ID is sent as before.
"""

from __future__ import annotations

from typing import Any

import pytest
from pytest_httpserver import HTTPServer

from polyester.errors import PolyesterValidationError
from polyester.models import BatchReplaceItem, ClientOrderId, CreateOrderRequest
from tests.unit.test_client_id_types import _KEY, _ORDER, _client, _recording

INVALID_CLIENT_ORDER_ID = "ERROR_CODE_INVALID_CLIENT_ORDER_ID"
NEW_ORDER_CALLS: dict[str, Any] = {
    "create keywords": lambda c, v: c.orders.create(**_ORDER, client_order_id=v),
    "create CreateOrderRequest": lambda c, v: c.orders.create(
        CreateOrderRequest(**_ORDER, client_order_id=v)
    ),
    "batch_create dict": lambda c, v: c.orders.batch_create(
        items=[{**_ORDER, "client_order_id": v}]
    ),
    "batch_create CreateOrderRequest": lambda c, v: c.orders.batch_create(
        items=[CreateOrderRequest(**_ORDER, client_order_id=v)]
    ),
    "preview keywords": lambda c, v: c.orders.preview(**_ORDER, client_order_id=v),
}
# A new client order ID on an existing order: the API decides.
RENAME_CALLS: dict[str, Any] = {
    "modify new_client_order_id": lambda c, v: c.orders.modify(
        key=_KEY, symbol="BTC-USDT", new_price="2", new_client_order_id=v
    ),
    "batch_replace dict": lambda c, v: c.orders.batch_replace(
        symbol="BTC-USDT", items=[{"key": _KEY, "new_price": "2", "new_client_order_id": v}]
    ),
    "batch_replace BatchReplaceItem": lambda c, v: c.orders.batch_replace(
        symbol="BTC-USDT",
        items=[BatchReplaceItem(key=_KEY, new_price="2", new_client_order_id=v)],
    ),
}


@pytest.mark.parametrize("value", ["trg:1", "trg:40:1", "trg:"])
@pytest.mark.parametrize("call", list(NEW_ORDER_CALLS))
async def test_a_new_order_named_trg_is_refused_before_sending(
    httpserver: HTTPServer, call: str, value: str
) -> None:
    seen = _recording(httpserver)
    field = "client_order_id"
    async with _client(httpserver) as client:
        with pytest.raises(PolyesterValidationError) as error:
            await NEW_ORDER_CALLS[call](client, value)
    assert seen == []
    assert error.value.code == INVALID_CLIENT_ORDER_ID
    assert str(error.value) == (
        f"{field} must not start with 'trg:': the API reserves it for the orders a trigger places"
    )


async def test_a_create_trims_the_id_before_the_prefix_is_read(httpserver: HTTPServer) -> None:
    seen = _recording(httpserver)
    async with _client(httpserver) as client:
        with pytest.raises(PolyesterValidationError) as error:
            await client.orders.create(**_ORDER, client_order_id="  trg:1 ")
    assert (seen, error.value.code) == ([], INVALID_CLIENT_ORDER_ID)


@pytest.mark.parametrize("value", ["TRG:1", "Trg:1", "xtrg:1", "trg1", "trg-1", "tr:g"])
@pytest.mark.parametrize("call", [*NEW_ORDER_CALLS, *RENAME_CALLS])
async def test_only_the_literal_prefix_is_refused(
    httpserver: HTTPServer, call: str, value: str
) -> None:
    seen = _recording(httpserver)
    async with _client(httpserver) as client:
        # The server is down: the request was sent, and its error is not a refusal.
        with pytest.raises(Exception) as error:  # noqa: PT011 - any error once sent
            await {**NEW_ORDER_CALLS, **RENAME_CALLS}[call](client, value)
    assert not isinstance(error.value, PolyesterValidationError), error.value
    assert len(seen) >= 1


@pytest.mark.parametrize("call", list(RENAME_CALLS))
async def test_a_new_client_order_id_on_modify_or_replace_is_sent_as_given(
    httpserver: HTTPServer, call: str
) -> None:
    seen = _recording(httpserver)
    async with _client(httpserver) as client:
        with pytest.raises(Exception) as error:  # noqa: PT011 - any error once sent
            await RENAME_CALLS[call](client, "trg:40:1")
    assert not isinstance(error.value, PolyesterValidationError), error.value
    assert len(seen) >= 1
    assert b"trg:40:1" in seen[0].get_data()


LOOKUPS: dict[str, Any] = {
    "cancel": lambda c: c.orders.cancel(key=ClientOrderId("trg:40:1")),
    "modify": lambda c: c.orders.modify(
        key=ClientOrderId("trg:40:1"), symbol="BTC-USDT", new_price="2"
    ),
    "batch_cancel": lambda c: c.orders.batch_cancel(items=[{"key": ClientOrderId("trg:40:1")}]),
    "batch_replace": lambda c: c.orders.batch_replace(
        symbol="BTC-USDT", items=[{"key": ClientOrderId("trg:40:1"), "new_price": "2"}]
    ),
}


@pytest.mark.parametrize("call", list(LOOKUPS))
async def test_a_trigger_child_is_still_reached_by_its_trg_name(
    httpserver: HTTPServer, call: str
) -> None:
    seen = _recording(httpserver)
    async with _client(httpserver) as client:
        with pytest.raises(Exception) as error:  # noqa: PT011 - any error once sent
            await LOOKUPS[call](client)
    assert not isinstance(error.value, PolyesterValidationError), error.value
    assert len(seen) >= 1
    assert b"trg:40:1" in seen[0].get_data()


def test_the_order_wire_codec_refuses_it_too() -> None:
    from polyester.codecs.orders import create_order_to_wire

    request = CreateOrderRequest(**_ORDER, symbol_id=1, client_order_id="trg:1")
    with pytest.raises(PolyesterValidationError) as error:
        create_order_to_wire(request, quantity_scale=8)
    assert error.value.code == INVALID_CLIENT_ORDER_ID
