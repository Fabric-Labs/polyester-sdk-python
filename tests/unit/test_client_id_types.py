"""A client ID that is not a string is refused before sending, on every path.

``orders.modify(new_client_order_id=12345)`` used to raise a bare
``AttributeError`` (``.strip()`` on an int), and ``orders.batch_replace``
sent ``str()`` of it: ``"12345"``, ``"True"``, ``"1.5"``. A falsy one (``0``,
``False``) was dropped without a word. Each client-chosen ID now refuses any
other type with :class:`PolyesterValidationError` naming it, as
``orders.cancel_all`` refuses a ``request_id`` that is not a string. An order
given as keywords or a mapping keeps its type check of every field, refused
as ``Invalid orders.create request``.
"""

from __future__ import annotations

from collections.abc import Callable
from typing import Any

import pytest
from pytest_httpserver import HTTPServer
from werkzeug import Request, Response

from polyester import AsyncPolyester
from polyester.codecs.triggers import batch_cancel_triggers_to_proto
from polyester.errors import PolyesterValidationError
from polyester.gen.orders.v1 import orders_pb2
from polyester.models import BatchReplaceItem, ClientOrderId, CreateOrderRequest
from tests.hardening_support import make_test_credentials

_CREDS = make_test_credentials()
_SPOT_CONFIG = {
    "pairs": [
        {
            "symbol": "BTC-USDT",
            "symbol_id": 1,
            "base_asset": "BTC",
            "base_quantity_scale": 8,
            "quote_quantity_scale": 6,
            "reference_price_scale": 2,
        }
    ],
    "assets": [{"asset": "BTC", "market_data_volume_scale": 8}],
}
_ORDER = {"symbol": "BTC-USDT", "side": "buy", "order_type": "limit", "qty": "0.01", "price": "1"}
_KEY = ClientOrderId("cid-1")

# Every non-string, falsy ones included: none is a client ID.
NOT_STRINGS = [12345, True, 1.5, 0, False, b"cid-1", ["cid-1"]]

Call = Callable[[Any, Any], Any]
# The type check of an order given as keywords or a mapping, every field at once.
_CREATE_TYPES = "Invalid orders.create request"

_CALLS: dict[str, tuple[Call, str]] = {
    "modify new_client_order_id": (
        lambda c, v: c.orders.modify(
            key=_KEY, symbol="BTC-USDT", new_price="2", new_client_order_id=v
        ),
        "new_client_order_id",
    ),
    "modify request_id": (
        lambda c, v: c.orders.modify(key=_KEY, symbol="BTC-USDT", new_price="2", request_id=v),
        "request_id",
    ),
    "modify ClientOrderId key": (
        lambda c, v: c.orders.modify(key=ClientOrderId(v), symbol="BTC-USDT", new_price="2"),
        "client_order_id",
    ),
    "batch_replace dict new_client_order_id": (
        lambda c, v: c.orders.batch_replace(
            symbol="BTC-USDT",
            items=[{"key": _KEY, "new_price": "2", "new_client_order_id": v}],
        ),
        "new_client_order_id",
    ),
    "batch_replace BatchReplaceItem new_client_order_id": (
        lambda c, v: c.orders.batch_replace(
            symbol="BTC-USDT",
            items=[BatchReplaceItem(key=_KEY, new_price="2", new_client_order_id=v)],
        ),
        "new_client_order_id",
    ),
    "batch_replace request_id": (
        lambda c, v: c.orders.batch_replace(
            symbol="BTC-USDT", items=[{"key": _KEY, "new_price": "2"}], request_id=v
        ),
        "request_id",
    ),
    "create keywords client_order_id": (
        lambda c, v: c.orders.create(**_ORDER, client_order_id=v),
        _CREATE_TYPES,
    ),
    "create CreateOrderRequest client_order_id": (
        lambda c, v: c.orders.create(CreateOrderRequest(**_ORDER, client_order_id=v)),
        "client_order_id",
    ),
    "preview client_order_id": (
        lambda c, v: c.orders.preview(**_ORDER, client_order_id=v),
        _CREATE_TYPES,
    ),
    "batch_create dict client_order_id": (
        lambda c, v: c.orders.batch_create(items=[{**_ORDER, "client_order_id": v}]),
        _CREATE_TYPES,
    ),
    "batch_create CreateOrderRequest client_order_id": (
        lambda c, v: c.orders.batch_create(items=[CreateOrderRequest(**_ORDER, client_order_id=v)]),
        "client_order_id",
    ),
    "batch_create request_id": (
        lambda c, v: c.orders.batch_create(items=[_ORDER], request_id=v),
        "request_id",
    ),
    "batch_cancel request_id": (
        lambda c, v: c.orders.batch_cancel(items=[{"key": _KEY}], request_id=v),
        "request_id",
    ),
    "cancel_all_after request_id": (
        lambda c, v: c.orders.cancel_all_after(timeout_sec=10, request_id=v),
        "request_id",
    ),
    "cancel ClientOrderId key": (
        lambda c, v: c.orders.cancel(key=ClientOrderId(v)),
        "client_order_id",
    ),
    "internal_transfers.create idempotency_key": (
        lambda c, v: c.internal_transfers.create(
            asset_id=1,
            quantity="1",
            quantity_scale=6,
            destination_subaccount_id=2,
            idempotency_key=v,
        ),
        "idempotency_key",
    ),
}


def _recording(httpserver: HTTPServer) -> list[Request]:
    seen: list[Request] = []

    def handler(request: Request) -> Response:
        seen.append(request)
        return Response("{}", status=500, content_type="application/json")

    httpserver.expect_request("").respond_with_handler(handler)
    return seen


def _client(httpserver: HTTPServer) -> AsyncPolyester:
    client = AsyncPolyester(
        api_url=httpserver.url_for("").rstrip("/"),
        api_key_id=_CREDS.key_id,
        api_private_key=_CREDS.private_key,
        hydrate_catalogs=False,
    )
    client.catalogs.hydrate_spot_config(_SPOT_CONFIG)
    return client


@pytest.mark.parametrize("value", NOT_STRINGS, ids=repr)
@pytest.mark.parametrize("call", list(_CALLS))
async def test_client_ids_refuse_other_types_before_sending(
    httpserver: HTTPServer, call: str, value: Any
) -> None:
    seen = _recording(httpserver)
    send, field = _CALLS[call]
    refusal = field if field == _CREATE_TYPES else f"{field} must be a string"
    async with _client(httpserver) as client:
        with pytest.raises(PolyesterValidationError, match=rf"^{refusal}$"):
            await send(client, value)
    assert seen == []


@pytest.mark.parametrize("value", NOT_STRINGS, ids=repr)
def test_trigger_batch_cancel_request_id_refuses_other_types(value: Any) -> None:
    with pytest.raises(PolyesterValidationError, match=r"^request_id must be a string$"):
        batch_cancel_triggers_to_proto(trigger_ids=[1], request_id=value)


def _serve_orders(httpserver: HTTPServer) -> dict[str, list[Any]]:
    sent: dict[str, list[Any]] = {"ModifyOrder": [], "BatchReplaceOrders": []}
    request_types = {
        "ModifyOrder": orders_pb2.ModifyOrderRequest,
        "BatchReplaceOrders": orders_pb2.BatchReplaceOrdersRequest,
    }
    for method, request_type in request_types.items():

        def handler(request: Request, method: str = method, request_type: Any = request_type):
            sent[method].append(request_type.FromString(request.get_data()))
            return Response("{}", status=500, content_type="application/json")

        httpserver.expect_request(f"/orders.v1.OrdersService/{method}").respond_with_handler(
            handler
        )
    return sent


@pytest.mark.parametrize(("value", "wire"), [("cid-2", "cid-2"), (None, ""), ("", "")])
async def test_new_client_order_id_string_or_none_is_sent_as_before(
    httpserver: HTTPServer, value: Any, wire: str
) -> None:
    sent = _serve_orders(httpserver)
    async with _client(httpserver) as client:
        with pytest.raises(Exception) as caught:
            await client.orders.modify(
                key=_KEY, symbol="BTC-USDT", new_price="2", new_client_order_id=value
            )
        assert not isinstance(caught.value, PolyesterValidationError)
        with pytest.raises(Exception) as caught:
            await client.orders.batch_replace(
                symbol="BTC-USDT",
                items=[{"key": _KEY, "new_price": "2", "new_client_order_id": value}],
            )
        assert not isinstance(caught.value, PolyesterValidationError)
    assert [m.new_client_order_id for m in sent["ModifyOrder"]] == [wire]
    assert [m.items[0].new_client_order_id for m in sent["BatchReplaceOrders"]] == [wire]
