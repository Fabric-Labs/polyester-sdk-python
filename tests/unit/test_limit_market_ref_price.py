"""market_client_ref_price is a market-order field: the public contract carries
client_ref_price_ticks on MarketIoc only. A limit order with it is refused
before sending instead of having the reference price silently dropped, and so
is a market order with a zero or negative one."""

from datetime import UTC, datetime, timedelta
from decimal import Decimal
from unittest.mock import MagicMock, patch

import pytest
from google.protobuf.message import Message
from google.protobuf.timestamp_pb2 import Timestamp

from polyester.catalogs import CatalogManager
from polyester.errors import PolyesterValidationError
from polyester.gen.orders.v1 import orders_pb2
from polyester.pure import polyester as pure
from polyester.services.orders import AsyncOrdersService
from polyester.types import Price
from tests.unit.pure_equivalence import MARKET
from tests.unit.support import CaptureUnary

REFUSAL = "market_client_ref_price is only valid for market orders"

RESPONSES: dict[str, Message] = {
    "create": orders_pb2.CreateOrderResponse(order_id=42),
    "preview": orders_pb2.PreviewOrderResponse(
        admissible=True, evaluated_at=Timestamp(seconds=1_700_000_000)
    ),
    "batch_create": orders_pb2.BatchCreateOrdersResponse(),
}


def _catalogs() -> CatalogManager:
    catalogs = CatalogManager()
    catalogs.hydrate_spot_config(
        {
            "pairs": [
                {
                    "symbol": "BTC-USDT",
                    "symbol_id": 1,
                    "base_quantity_scale": 8,
                    "quote_quantity_scale": 6,
                }
            ]
        }
    )
    return catalogs


def _order(side: str, order_type: str, tif: str | None = None) -> dict[str, object]:
    order: dict[str, object] = {
        "symbol": "BTC-USDT",
        "side": side,
        "order_type": order_type,
        "qty": "0.01",
        "market_client_ref_price": "100",
    }
    if order_type == "limit":
        order["tif"] = tif
        order["price"] = "100"
        if tif == "gtd":
            expires = datetime.now(UTC) + timedelta(hours=1)
            order["expires_at"] = expires.strftime("%Y-%m-%dT%H:%M:%SZ")
    return order


@pytest.mark.asyncio
@pytest.mark.parametrize("method", ["create", "preview", "batch_create"])
@pytest.mark.parametrize("side", ["buy", "sell"])
@pytest.mark.parametrize("tif", ["gtc", "gtd", "ioc", "fok"])
async def test_limit_order_refuses_market_client_ref_price_before_sending(
    method: str, side: str, tif: str
) -> None:
    capture = CaptureUnary(RESPONSES[method])
    service = AsyncOrdersService(MagicMock(), _catalogs(), None)
    order = _order(side, "limit", tif)
    # A batch item's refusal names the item.
    item = r"items\[0\]: " if method == "batch_create" else ""
    with (
        patch("polyester.services.orders.unary_auth_decoded", capture),
        pytest.raises(PolyesterValidationError, match=f"^{item}{REFUSAL}$"),
    ):
        if method == "batch_create":
            await service.batch_create(items=[order])  # type: ignore[list-item]
        else:
            await getattr(service, method)(**order)
    assert capture.calls == 0


@pytest.mark.asyncio
@pytest.mark.parametrize("side", ["buy", "sell"])
async def test_market_order_sends_market_client_ref_price(side: str) -> None:
    capture = CaptureUnary(orders_pb2.CreateOrderResponse(order_id=42))
    service = AsyncOrdersService(MagicMock(), _catalogs(), None)
    with patch("polyester.services.orders.unary_auth_decoded", capture):
        await service.create(**_order(side, "market"))  # type: ignore[arg-type]
    assert capture.calls == 1
    assert capture.request is not None
    assert capture.request.order.market_ioc.client_ref_price_ticks == 100_000_000_000


# An explicit reference price is never treated as omitted: a zero on the wire
# reads as omitted, so a well-formed number at or below zero is refused before
# sending, with code ERROR_CODE_BAD_PRICE. Once trimmed, "-" and a magnitude
# in the strict decimal grammar is such a number whatever its scale or size,
# as is any finite negative Decimal. A value that is not a number, whitespace
# after the sign included, keeps the uncoded decimal refusal.
POSITIVE = "market_client_ref_price must be positive"
NOT_A_DECIMAL = "market_client_ref_price must be a valid decimal string"
BAD_PRICE = "ERROR_CODE_BAD_PRICE"
CODED: list[object] = [
    "0",
    "0.00",
    "-0",
    "-0.00",
    "-1",
    " -1 ",
    "-0.000000001",
    "-0.0000000001",
    "-1.0000000001",
    "-99999999999999999999",
    "-9223372036854775808",
    "-92233720368.54775808",
    Decimal("0"),
    Decimal("-0"),
    Decimal("-1"),
    Decimal("-1E-10"),
    Decimal("-1.0000000001"),
    Decimal("-99999999999999999999"),
    Decimal("-1E+30"),
    Price.from_ticks(0),
    Price.from_ticks(0, symbol="BTC-USDT"),
    Price(-5),
]
UNCODED: list[object] = [
    "+1",
    "--1",
    "-",
    "-abc",
    "- 1",
    "-\t1",
    "-\n1",
    " - 1",
    "-.5",
    "-1.",
    "",
    "abc",
    "-1e5",
]
NON_POSITIVE: list[tuple[object, str, str | None]] = [
    *[(value, POSITIVE, BAD_PRICE) for value in CODED],
    *[(value, NOT_A_DECIMAL, None) for value in UNCODED],
]


@pytest.mark.asyncio
@pytest.mark.parametrize("method", ["create", "preview", "batch_create"])
@pytest.mark.parametrize("side", ["buy", "sell"])
@pytest.mark.parametrize(("ref_price", "refusal", "code"), NON_POSITIVE)
async def test_market_order_refuses_non_positive_market_client_ref_price_before_sending(
    method: str, side: str, ref_price: object, refusal: str, code: str | None
) -> None:
    capture = CaptureUnary(RESPONSES[method])
    service = AsyncOrdersService(MagicMock(), _catalogs(), None)
    order = {**_order(side, "market"), "market_client_ref_price": ref_price}
    # The refused order is the batch's second item: a coded refusal names it in
    # its violation's path, as the API does, any other in its message.
    batch = method == "batch_create"
    item = "items[1]: " if batch and code is None else ""
    with (
        patch("polyester.services.orders.unary_auth_decoded", capture),
        pytest.raises(PolyesterValidationError) as refused,
    ):
        if method == "batch_create":
            await service.batch_create(items=[_order(side, "market"), order])  # type: ignore[list-item]
        else:
            await getattr(service, method)(**order)
    assert capture.calls == 0
    assert str(refused.value) == f"{item}{refusal}"
    assert refused.value.code == code
    path = f"{'items[1]' if batch else 'order'}.market_ioc.client_ref_price_ticks"
    violations = [(v.field_path, v.rule_id) for v in refused.value.violations]
    assert violations == ([(path, "positive")] if code else [])


@pytest.mark.asyncio
@pytest.mark.parametrize("method", ["create", "preview", "batch_create"])
async def test_market_order_without_market_client_ref_price_leaves_it_to_the_server(
    method: str,
) -> None:
    accepted = orders_pb2.BatchCreateResultItem(
        accepted=orders_pb2.BatchCreateAccepted(order_id=42)
    )
    response = (
        orders_pb2.BatchCreateOrdersResponse(results=[accepted], accepted_count=1)
        if method == "batch_create"
        else RESPONSES[method]
    )
    capture = CaptureUnary(response)
    service = AsyncOrdersService(MagicMock(), _catalogs(), None)
    order = _order("buy", "market")
    del order["market_client_ref_price"]
    with patch("polyester.services.orders.unary_auth_decoded", capture):
        if method == "batch_create":
            await service.batch_create(items=[order])  # type: ignore[list-item]
        else:
            await getattr(service, method)(**order)
    assert capture.calls == 1
    request = capture.request
    assert request is not None
    intent = request.items[0] if method == "batch_create" else request.order
    assert intent.WhichOneof("execution") == "market_ioc"
    assert intent.market_ioc.SerializeToString() == b""


@pytest.mark.parametrize(("ref_price", "refusal", "code"), NON_POSITIVE)
def test_pure_refuses_non_positive_market_client_ref_price(
    ref_price: object, refusal: str, code: str | None
) -> None:
    if isinstance(ref_price, Price):
        ref_price = pure.Price(ref_price.ticks, ref_price.symbol)
    with pytest.raises(ValueError, match=f"^{refusal}$") as refused:
        pure.orders.create(
            MARKET,
            side="buy",
            order_type="market",
            qty="0.003",
            market_client_ref_price=ref_price,
        )
    assert getattr(refused.value, "code", None) == code


def test_pure_omitted_market_client_ref_price_stays_omitted() -> None:
    built = pure.orders.create(MARKET, side="buy", order_type="market", qty="0.003")
    assert built["order"]["marketIoc"] == {}
    built = pure.orders.create(
        MARKET, side="buy", order_type="market", qty="0.003", market_client_ref_price="0.5"
    )
    assert built["order"]["marketIoc"] == {"clientRefPriceTicks": "500000000"}
