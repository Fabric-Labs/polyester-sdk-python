"""A caller's ``request_id`` is sent exactly as given, on every path that takes one.

``request_id`` is a request's idempotency key: a retry with the same one
replays the first answer, and ``orders.get_modify_result`` reads a modify by
it. One that is not 1 to 64 of ``[A-Za-z0-9._:/-]`` is refused with
:class:`PolyesterValidationError` before sending, an empty, blank or padded
one included: never trimmed (the read by the value given would be refused)
and never replaced by a generated one (each retry would be a new request).
Only a ``request_id`` left out (``None``) is generated.
"""

from __future__ import annotations

import asyncio
from collections.abc import Awaitable, Callable
from typing import Any

import pytest
from pytest_httpserver import HTTPServer
from werkzeug import Request, Response

from polyester import AsyncPolyester, Polyester
from polyester.codecs.orders import (
    batch_cancel_orders_to_proto,
    batch_create_orders_to_proto,
    batch_replace_orders_to_proto,
    cancel_all_after_to_proto,
    cancel_all_orders_to_proto,
    modify_order_to_proto,
)
from polyester.codecs.triggers import batch_cancel_triggers_to_proto, cancel_all_triggers_to_proto
from polyester.errors import PolyesterCatalogHydrationError, PolyesterValidationError
from polyester.gen.orders.v1 import orders_pb2, orders_read_pb2
from polyester.models import ClientOrderId, CreateOrderRequest
from tests.hardening_support import make_test_credentials

_KEY = ClientOrderId("cid-1")
_ORDER = {"symbol": "BTC-USDT", "side": "buy", "order_type": "limit", "qty": "0.01", "price": "1"}

Encode = Callable[[Any], Any]

# Each encoder that takes a request_id, and the prefix of the one it generates.
_ENCODERS: dict[str, tuple[Encode, str]] = {
    "modify": (
        lambda r: modify_order_to_proto(
            symbol="BTC-USDT",
            symbol_id=1,
            key=_KEY,
            new_price="2",
            quantity_scale=8,
            request_id=r,
        ),
        "mod-",
    ),
    "batch_replace": (
        lambda r: batch_replace_orders_to_proto(
            items=[{"key": _KEY, "new_price": "2"}],
            symbol_id=1,
            symbol="BTC-USDT",
            quantity_scale=8,
            request_id=r,
        ),
        "batch-replace-",
    ),
    "batch_create": (
        lambda r: batch_create_orders_to_proto(
            items=[CreateOrderRequest(**_ORDER, symbol_id=1)], quantity_scale=8, request_id=r
        ),
        "batch-create-",
    ),
    "batch_cancel": (
        lambda r: batch_cancel_orders_to_proto(items=[{"key": _KEY}], request_id=r),
        "batch-cancel-",
    ),
    "cancel_all_after": (
        lambda r: cancel_all_after_to_proto(timeout_sec=30, request_id=r),
        "cancel-after-",
    ),
    "cancel_all": (
        lambda r: cancel_all_orders_to_proto(request_id=r),
        "cancel-all-",
    ),
    "triggers.batch_cancel": (
        lambda r: batch_cancel_triggers_to_proto(trigger_ids=[1], request_id=r),
        "trg-cancel-",
    ),
    "triggers.cancel_all": (
        lambda r: cancel_all_triggers_to_proto(request_id=r),
        "trg-cancel-all-",
    ),
}

# Empty, blank or padded: each was trimmed or replaced by a generated ID.
REFUSED = ["", " ", "   ", "\t", " X", "X ", " X ", "\tX", "X\n", "r" * 65, "bad id"]
EXACT = ["X", "r" * 64, "quote-7:refresh/42", "A.B_c:1/2-3"]


@pytest.mark.parametrize("value", REFUSED, ids=repr)
@pytest.mark.parametrize("encoder", list(_ENCODERS))
def test_a_request_id_outside_the_rule_is_refused_never_trimmed_or_replaced(
    encoder: str, value: str
) -> None:
    encode, _ = _ENCODERS[encoder]
    with pytest.raises(PolyesterValidationError, match=r"^request_id "):
        encode(value)


@pytest.mark.parametrize("value", EXACT)
@pytest.mark.parametrize("encoder", list(_ENCODERS))
def test_a_request_id_is_sent_exactly_as_given(encoder: str, value: str) -> None:
    encode, _ = _ENCODERS[encoder]
    assert encode(value).request_id == value


@pytest.mark.parametrize("encoder", list(_ENCODERS))
def test_only_a_request_id_left_out_is_generated(encoder: str) -> None:
    encode, prefix = _ENCODERS[encoder]
    first, second = encode(None).request_id, encode(None).request_id
    assert first.startswith(prefix) and second.startswith(prefix)
    assert first != second


# --- through the client: refused before anything is sent ---------------------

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
_CREDS = make_test_credentials()

Send = Callable[[Any, Any], Any]

_CALLS: dict[str, Send] = {
    "orders.modify": lambda c, r: c.orders.modify(
        key=_KEY, symbol="BTC-USDT", new_price="2", request_id=r
    ),
    "orders.batch_replace": lambda c, r: c.orders.batch_replace(
        symbol="BTC-USDT", items=[{"key": _KEY, "new_price": "2"}], request_id=r
    ),
    "orders.batch_create": lambda c, r: c.orders.batch_create(items=[_ORDER], request_id=r),
    "orders.batch_cancel": lambda c, r: c.orders.batch_cancel(items=[{"key": _KEY}], request_id=r),
    "orders.cancel_all_after": lambda c, r: c.orders.cancel_all_after(timeout_sec=10, request_id=r),
    "orders.get_modify_result": lambda c, r: c.orders.get_modify_result(request_id=r),
    "orders.cancel_all": lambda c, r: c.orders.cancel_all(dry_run=True, request_id=r),
    "triggers.batch_cancel": lambda c, r: c.triggers.batch_cancel(trigger_ids=[1], request_id=r),
    "triggers.cancel_all": lambda c, r: c.triggers.cancel_all(dry_run=True, request_id=r),
}
_PADDED_OR_BLANK = ["", "   ", " X", "X ", " X "]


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


@pytest.mark.parametrize("value", _PADDED_OR_BLANK, ids=repr)
@pytest.mark.parametrize("call", list(_CALLS))
async def test_every_call_refuses_a_padded_or_blank_request_id_before_sending(
    httpserver: HTTPServer, call: str, value: str
) -> None:
    seen = _recording(httpserver)
    async with _client(httpserver) as client:
        with pytest.raises(PolyesterValidationError, match=r"^request_id "):
            await _CALLS[call](client, value)
    assert seen == []


@pytest.mark.parametrize("call", list(_CALLS))
def test_the_sync_client_refuses_a_padded_or_blank_request_id_before_sending(
    httpserver: HTTPServer, call: str
) -> None:
    seen = _recording(httpserver)
    with Polyester(
        api_url=httpserver.url_for("").rstrip("/"),
        api_key_id=_CREDS.key_id,
        api_private_key=_CREDS.private_key,
        hydrate_catalogs=False,
    ) as client:
        client.catalogs.hydrate_spot_config(_SPOT_CONFIG)
        for value in _PADDED_OR_BLANK:
            with pytest.raises(PolyesterValidationError, match=r"^request_id "):
                _CALLS[call](client, value)
    assert seen == []


def _catalog_wait(outcome: str, waits: list[str]) -> Callable[[], Awaitable[None]]:
    """A catalog wait that records each call, then fails or never ends."""

    async def wait() -> None:
        waits.append(outcome)
        if outcome == "failed":
            raise PolyesterCatalogHydrationError("spot config unavailable")
        await asyncio.Event().wait()

    return wait


# The calls that load the catalogs check request_id first, as modify checks
# its behavior: a failed or pending catalog load never hides the refusal.
@pytest.mark.parametrize("catalogs", ["failed", "pending"])
@pytest.mark.parametrize("call", ["orders.modify", "orders.batch_replace", "orders.batch_create"])
async def test_a_refused_request_id_is_not_hidden_by_the_catalogs(
    httpserver: HTTPServer, call: str, catalogs: str
) -> None:
    seen = _recording(httpserver)
    waits: list[str] = []
    async with _client(httpserver) as client:
        client.orders._wait_for_catalogs = _catalog_wait(catalogs, waits)
        with pytest.raises(PolyesterValidationError, match=r"^request_id "):
            await asyncio.wait_for(_CALLS[call](client, " X "), timeout=5)
    assert waits == []
    assert seen == []


async def test_modify_sends_the_request_id_get_modify_result_reads_it_by(
    httpserver: HTTPServer,
) -> None:
    seen = _recording(httpserver)
    request_id = "quote-7:refresh/42"
    async with _client(httpserver) as client:
        # The server answers 500: only what was sent matters here.
        with pytest.raises(Exception) as modified:
            await client.orders.modify(
                key=_KEY, symbol="BTC-USDT", new_price="2", request_id=request_id
            )
        assert not isinstance(modified.value, PolyesterValidationError)
        with pytest.raises(Exception) as read:
            await client.orders.get_modify_result(request_id=request_id)
        assert not isinstance(read.value, PolyesterValidationError)
    by_path = {req.path: req.get_data() for req in seen}
    modify = orders_pb2.ModifyOrderRequest.FromString(
        by_path["/orders.v1.OrdersService/ModifyOrder"]
    )
    result = orders_read_pb2.GetModifyOrderResultRequest.FromString(
        by_path["/orders.v1.OrdersReadService/GetModifyOrderResult"]
    )
    assert modify.request_id == result.request_id == request_id
