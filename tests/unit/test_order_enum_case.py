"""``side``, ``order_type`` and ``tif`` are read in any case, never trimmed.

``"GTC"``, ``"Gtc"`` and ``"gtc"`` name the same execution on every order
path: ``orders.create``, a ``orders.batch_create`` item, ``polyester.pure``'s
create, and the trigger and OCO paths, which already lowered them. A label
with surrounding whitespace names nothing and is refused, as is a value that
is not a string.
"""

from __future__ import annotations

from collections.abc import AsyncIterator
from typing import Any

import pytest
from google.protobuf import json_format

from polyester import AsyncPolyester
from polyester.errors import PolyesterValidationError
from polyester.gen.orders.v1 import orders_pb2
from polyester.models import CreateOrderRequest
from polyester.pure import polyester as pure
from tests.unit.pure_equivalence import (
    MARKET,
    SYMBOL,
    Expires,
    Outcome,
    materialize,
    now_utc,
    pure_outcome,
    sdk_client,
    sdk_outcome,
)

# (lowercase arguments, the same arguments in another case)
ORDERS: dict[str, tuple[dict[str, Any], dict[str, Any]]] = {
    "limit gtc upper": (
        dict(side="buy", order_type="limit", tif="gtc", qty="0.5", price="100.25"),
        dict(side="BUY", order_type="LIMIT", tif="GTC", qty="0.5", price="100.25"),
    ),
    "limit gtc mixed": (
        dict(side="buy", order_type="limit", tif="gtc", qty="0.5", price="100.25"),
        dict(side="Buy", order_type="Limit", tif="Gtc", qty="0.5", price="100.25"),
    ),
    "limit ioc sell": (
        dict(side="sell", order_type="limit", tif="ioc", qty="1", price="99"),
        dict(side="SELL", order_type="LIMIT", tif="IOC", qty="1", price="99"),
    ),
    "limit fok": (
        dict(side="buy", order_type="limit", tif="fok", qty="0.01", price="101.5"),
        dict(side="bUY", order_type="lImIt", tif="FoK", qty="0.01", price="101.5"),
    ),
    "limit gtd": (
        dict(side="sell", order_type="limit", tif="gtd", qty="0.2", price="100"),
        dict(side="SELL", order_type="LIMIT", tif="GTD", qty="0.2", price="100"),
    ),
    "market ioc": (
        dict(side="buy", order_type="market", tif="ioc", qty="0.3"),
        dict(side="BUY", order_type="MARKET", tif="IOC", qty="0.3"),
    ),
    "market sell proceeds": (
        dict(side="sell", order_type="market", quote_proceeds="80.5"),
        dict(side="SELL", order_type="Market", quote_proceeds="80.5"),
    ),
    "iceberg post only": (
        dict(
            side="buy",
            order_type="limit",
            tif="gtc",
            qty="2",
            price="50",
            display_qty="0.5",
            post_only=True,
        ),
        dict(
            side="BUY",
            order_type="LIMIT",
            tif="GTC",
            qty="2",
            price="50",
            display_qty="0.5",
            post_only=True,
        ),
    ),
    "peg": (
        dict(
            side="sell",
            order_type="limit",
            qty="1",
            price="90",
            peg={"reference": "best_ask", "offset_increments": -2},
        ),
        dict(
            side="SELL",
            order_type="LIMIT",
            qty="1",
            price="90",
            peg={"reference": "best_ask", "offset_increments": -2},
        ),
    ),
    "attached risk": (
        dict(
            side="buy",
            order_type="limit",
            qty="1",
            price="100",
            attached_risk={
                "take_profit": {"trigger_price": "120", "order_type": "limit", "limit_price": "119"}
            },
        ),
        dict(
            side="BUY",
            order_type="LIMIT",
            qty="1",
            price="100",
            attached_risk={
                "take_profit": {"trigger_price": "120", "order_type": "LIMIT", "limit_price": "119"}
            },
        ),
    ),
}

# A label with whitespace, or of another type: (arguments, code).
REFUSED: dict[str, tuple[dict[str, Any], str | None]] = {
    "tif leading space": (
        dict(side="buy", order_type="limit", tif=" gtc", qty="1", price="100"),
        "ERROR_CODE_INVALID_TIME_IN_FORCE",
    ),
    "tif trailing space upper": (
        dict(side="buy", order_type="limit", tif="GTC ", qty="1", price="100"),
        "ERROR_CODE_INVALID_TIME_IN_FORCE",
    ),
    "side leading space": (
        dict(side=" BUY", order_type="limit", qty="1", price="100"),
        "ERROR_CODE_INVALID_SIDE",
    ),
    "order_type trailing newline": (
        dict(side="buy", order_type="LIMIT\n", qty="1", price="100"),
        "ERROR_CODE_INVALID_ORDER_TYPE",
    ),
    "tif not a str": (dict(side="buy", order_type="limit", tif=1, qty="1", price="100"), None),
    "side not a str": (dict(side=1, order_type="limit", qty="1", price="100"), None),
    "order_type bytes": (dict(side="buy", order_type=b"LIMIT", qty="1", price="100"), None),
}


def _gtd(args: dict[str, Any]) -> dict[str, Any]:
    if str(args.get("tif", "")).lower() == "gtd":
        return {**args, "expires_at": Expires(3600)}
    return args


@pytest.fixture(scope="module")
async def client() -> AsyncIterator[AsyncPolyester]:
    async with sdk_client() as sdk:
        yield sdk


async def _create(client: AsyncPolyester, args: dict[str, Any], now: Any) -> Outcome:
    kwargs = materialize({"symbol": SYMBOL, **_gtd(args)}, sdk=True, now=now)
    return await sdk_outcome(lambda: client.orders.create(**kwargs))


def _sent(outcome: Outcome) -> Any:
    assert outcome.error is None, repr(outcome.error)
    return outcome.request


@pytest.mark.parametrize("name", ORDERS)
async def test_create_sends_any_case_as_lowercase(client: AsyncPolyester, name: str) -> None:
    lower, other = ORDERS[name]
    now = now_utc()
    assert _sent(await _create(client, other, now)) == _sent(await _create(client, lower, now))


@pytest.mark.parametrize("name", ORDERS)
async def test_create_request_model_any_case(client: AsyncPolyester, name: str) -> None:
    lower, other = ORDERS[name]
    now = now_utc()

    def request(args: dict[str, Any]) -> CreateOrderRequest:
        fields = materialize({"symbol": SYMBOL, **_gtd(args)}, sdk=True, now=now)
        return CreateOrderRequest(**fields)

    sent = await sdk_outcome(lambda: client.orders.create(request(other)))
    expected = await sdk_outcome(lambda: client.orders.create(request(lower)))
    assert _sent(sent) == _sent(expected)


@pytest.mark.parametrize("name", ORDERS)
def test_pure_create_builds_any_case_as_lowercase(name: str) -> None:
    lower, other = ORDERS[name]
    now = now_utc()

    def build(args: dict[str, Any]) -> Outcome:
        kwargs = materialize({"symbol": SYMBOL, **_gtd(args)}, sdk=False, now=now)
        return pure_outcome(lambda: pure.orders.create(MARKET, now=now, **kwargs))

    assert _sent(build(other)) == _sent(build(lower))


async def _batch(client: AsyncPolyester, items: list[Any]) -> Outcome:
    return await sdk_outcome(lambda: client.orders.batch_create(items=items, request_id="b-1"))


async def test_batch_create_items_any_case(client: AsyncPolyester) -> None:
    now = now_utc()
    lowers = [
        materialize({"symbol": SYMBOL, **_gtd(lo)}, sdk=True, now=now) for lo, _ in ORDERS.values()
    ]
    others = [
        materialize({"symbol": SYMBOL, **_gtd(ot)}, sdk=True, now=now) for _, ot in ORDERS.values()
    ]
    expected = _sent(await _batch(client, lowers))
    assert isinstance(expected, orders_pb2.BatchCreateOrdersRequest)
    assert len(expected.items) == len(ORDERS)
    assert _sent(await _batch(client, others)) == expected
    models = [CreateOrderRequest(**item) for item in others]
    assert _sent(await _batch(client, models)) == expected


async def test_batch_create_upper_item_is_encoded(client: AsyncPolyester) -> None:
    item = {
        "symbol": SYMBOL,
        "side": "BUY",
        "order_type": "LIMIT",
        "tif": "GTC",
        "qty": "1",
        "price": "100",
    }
    sent = _sent(await _batch(client, [item]))
    (intent,) = sent.items
    assert intent.side == orders_pb2.BUY
    assert intent.WhichOneof("execution") == "limit_gtc"
    assert json_format.MessageToDict(intent)["limitGtc"]["priceTicks"]


@pytest.mark.parametrize("name", REFUSED)
async def test_create_refuses_whitespace_and_non_str(client: AsyncPolyester, name: str) -> None:
    args, code = REFUSED[name]
    now = now_utc()
    refused = await _create(client, args, now)
    assert isinstance(refused.error, PolyesterValidationError), refused
    assert refused.error.code == code
    kwargs = materialize({"symbol": SYMBOL, **args}, sdk=False, now=now)
    built = pure_outcome(lambda: pure.orders.create(MARKET, now=now, **kwargs))
    assert type(built.error) is ValueError, built
    assert str(built.error) == str(refused.error)
    assert getattr(built.error, "code", None) == code


@pytest.mark.parametrize("name", [n for n, (_, code) in REFUSED.items() if code is not None])
async def test_batch_create_refuses_whitespace(client: AsyncPolyester, name: str) -> None:
    args, code = REFUSED[name]
    refused = await _batch(client, [{"symbol": SYMBOL, **args}])
    assert isinstance(refused.error, PolyesterValidationError), refused
    assert refused.error.code == code


TRIGGERS: dict[str, tuple[dict[str, Any], dict[str, Any]]] = {
    "stop limit": (
        dict(
            trigger_type="stop_loss",
            side="buy",
            qty="1",
            trigger_price="105",
            order_type="limit",
            limit_price="106",
            tif="ioc",
        ),
        dict(
            trigger_type="stop_loss",
            side="BUY",
            qty="1",
            trigger_price="105",
            order_type="LIMIT",
            limit_price="106",
            tif="IOC",
        ),
    ),
    "take profit gtc": (
        dict(
            trigger_type="take_profit",
            side="sell",
            qty="1",
            trigger_price="110",
            order_type="limit",
            limit_price="109",
            tif="gtc",
        ),
        dict(
            trigger_type="take_profit",
            side="Sell",
            qty="1",
            trigger_price="110",
            order_type="Limit",
            limit_price="109",
            tif="Gtc",
        ),
    ),
    "twap limit": (
        dict(
            trigger_type="twap",
            side="sell",
            qty="3",
            order_type="limit",
            limit_price="99",
            tif="gtc",
            twap_duration_ms=10_000,
            twap_slice_interval_ms=1_000,
        ),
        dict(
            trigger_type="twap",
            side="SELL",
            qty="3",
            order_type="LIMIT",
            limit_price="99",
            tif="GTC",
            twap_duration_ms=10_000,
            twap_slice_interval_ms=1_000,
        ),
    ),
    "ladder": (
        dict(
            trigger_type="ladder",
            side="buy",
            qty="2",
            order_type="limit",
            ladder_price_min="90",
            ladder_price_max="100",
            ladder_levels=5,
            ladder_distribution="even",
        ),
        dict(
            trigger_type="ladder",
            side="BUY",
            qty="2",
            order_type="LIMIT",
            ladder_price_min="90",
            ladder_price_max="100",
            ladder_levels=5,
            ladder_distribution="EVEN",
        ),
    ),
}


@pytest.mark.parametrize("name", TRIGGERS)
async def test_trigger_create_keeps_accepting_any_case(client: AsyncPolyester, name: str) -> None:
    lower, other = TRIGGERS[name]
    now = now_utc()

    async def create(args: dict[str, Any]) -> Any:
        kwargs = materialize({"symbol": SYMBOL, **args}, sdk=True, now=now)
        sent = _sent(await sdk_outcome(lambda: client.triggers.create(**kwargs)))
        sent.trigger.ClearField("client_trigger_id")
        return sent

    assert await create(other) == await create(lower)


async def test_trigger_create_refuses_tif_with_whitespace(client: AsyncPolyester) -> None:
    lower, _ = TRIGGERS["stop limit"]
    kwargs = {"symbol": SYMBOL, **lower, "tif": " IOC"}
    refused = await sdk_outcome(lambda: client.triggers.create(**kwargs))
    assert isinstance(refused.error, PolyesterValidationError), refused
    assert refused.error.code == "ERROR_CODE_INVALID_TIME_IN_FORCE"


async def test_market_order_refusal_names_the_tif_as_given(client: AsyncPolyester) -> None:
    args = dict(side="BUY", order_type="MARKET", tif="GTC", qty="1")
    now = now_utc()
    refused = await _create(client, args, now)
    assert isinstance(refused.error, PolyesterValidationError), refused
    assert str(refused.error) == "tif='GTC' is only valid for limit orders"
    assert refused.error.code == "ERROR_CODE_INVALID_TIME_IN_FORCE"
    kwargs = materialize({"symbol": SYMBOL, **args}, sdk=False, now=now)
    built = pure_outcome(lambda: pure.orders.create(MARKET, now=now, **kwargs))
    assert str(built.error) == str(refused.error)
