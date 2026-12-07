"""Two spellings of one field must encode alike at every nesting level.

A conflict inside the second spelling of an object used to be folded away
before the two spellings were compared: ``limitGtc: {price_ticks: B,
priceTicks: A}`` read as ``{price_ticks: A}``, matched ``limit_gtc``, and the
order went out with ``A``. Swapping the inner keys raised instead. Each case
now raises, naming both inner keys, whatever the key order, and nothing is
sent.
"""

from __future__ import annotations

from contextlib import asynccontextmanager
from typing import Any

import pytest

from polyester import AsyncPolyester
from polyester.codecs.oco import create_oco_to_proto
from polyester.codecs.orders import risk_policy_from_dict
from polyester.errors import PolyesterValidationError
from polyester.gen.orders.v1 import orders_pb2
from polyester.pure import polyester as pure
from tests.hardening_support import (
    MockHttpServer,
    ParsedRequest,
    connect_proto_response,
    make_test_credentials,
)
from tests.unit.pure_equivalence import MARKET

A, B = "40000000000000", "41000000000000"

CONTROL = {"limit_gtc": {"price_ticks": A}}
SAME_INNER_TWICE = {
    "limit_gtc": {"price_ticks": A},
    "limitGtc": {"price_ticks": A, "priceTicks": A},
}

# (child, the inner keys that differ)
CONFLICTING_CHILDREN = [
    pytest.param(
        {"limit_gtc": {"price_ticks": A}, "limitGtc": {"price_ticks": B, "priceTicks": A}},
        ("price_ticks", "priceTicks"),
        id="masked",
    ),
    pytest.param(
        {"limit_gtc": {"price_ticks": A}, "limitGtc": {"priceTicks": A, "price_ticks": B}},
        ("price_ticks", "priceTicks"),
        id="reversed",
    ),
    pytest.param(
        {"limitGtc": {"price_ticks": B, "priceTicks": A}, "limit_gtc": {"price_ticks": A}},
        ("price_ticks", "priceTicks"),
        id="masked-camel-first",
    ),
]

# Children that spell a branch twice and agree: they encode as CONTROL.
ALIKE_CHILDREN = [
    pytest.param({"limit_gtc": {"price_ticks": A}, "limitGtc": {"price_ticks": A}}, id="same"),
    pytest.param(SAME_INNER_TWICE, id="same-inner-twice"),
    pytest.param(
        {"limit_gtc": {"price_ticks": A, "priceTicks": int(A)}}, id="same-value-int-and-str"
    ),
]


def _both_keys(first: str, second: str) -> str:
    return rf"(?=.*\b{first}\b)(?=.*\b{second}\b)"


def _leg(child: dict[str, Any]) -> dict[str, Any]:
    return {"trigger_price_ticks": A, "child": child}


def _risk(child: dict[str, Any]) -> bytes:
    built = risk_policy_from_dict({"take_profit": _leg(child)}, symbol="BTC-USDT", side="sell")
    assert built is not None
    return built.SerializeToString()


def _oco(child: dict[str, Any]) -> bytes:
    return create_oco_to_proto(
        symbol="BTC-USDT",
        symbol_id=1,
        side="sell",
        qty="0.5",
        take_profit=_leg(child),
        stop_loss={"trigger_price": "35000"},
        quantity_scale=8,
        client_list_id="oco-1",
    ).SerializeToString()


ENCODERS = [
    pytest.param(_risk, id="risk_policy_from_dict"),
    pytest.param(_oco, id="create_oco_to_proto"),
]


@pytest.mark.parametrize("encode", ENCODERS)
@pytest.mark.parametrize(("child", "keys"), CONFLICTING_CHILDREN)
def test_a_conflict_inside_a_child_spelled_twice_is_refused(encode, child, keys) -> None:
    with pytest.raises(PolyesterValidationError, match=_both_keys(*keys)):
        encode(child)


@pytest.mark.parametrize("encode", ENCODERS)
@pytest.mark.parametrize("child", ALIKE_CHILDREN)
def test_a_child_spelled_twice_alike_encodes_as_the_control(encode, child) -> None:
    assert encode(child) == encode(CONTROL)


@pytest.mark.parametrize(("child", "keys"), CONFLICTING_CHILDREN)
def test_pure_py_refuses_the_same_child(child, keys) -> None:
    with pytest.raises(ValueError, match=_both_keys(*keys)):
        pure.orders.create(
            MARKET,
            side="sell",
            order_type="limit",
            qty="0.01",
            price="39000",
            attached_risk={"take_profit": _leg(child)},
        )


# A conflict one level further out: a leg or trailing stop spelled twice,
# whose second spelling disagrees with itself.
@pytest.mark.parametrize(
    ("risk", "keys"),
    [
        pytest.param(
            {
                "take_profit": {"trigger_price_ticks": A, "child": CONTROL},
                "takeProfit": {"trigger_price_ticks": B, "triggerPriceTicks": A, "child": CONTROL},
            },
            ("trigger_price_ticks", "triggerPriceTicks"),
            id="leg",
        ),
        pytest.param(
            {
                "take_profit": {"trigger_price_ticks": A, "child": CONTROL},
                "takeProfit": {
                    "trigger_price_ticks": A,
                    "child": {"limit_gtc": {"price_ticks": B, "priceTicks": A}},
                },
            },
            ("price_ticks", "priceTicks"),
            id="leg-child",
        ),
        pytest.param(
            {
                "trailing_stop": {"trailing_distance_bps": 100, "limit_price": "30000"},
                "trailingStop": {
                    "trailing_distance_bps": 200,
                    "trailingDistanceBps": 100,
                    "limit_price": "30000",
                },
            },
            ("trailing_distance_bps", "trailingDistanceBps"),
            id="trailing-stop",
        ),
    ],
)
def test_a_conflict_inside_a_leg_spelled_twice_is_refused(risk, keys) -> None:
    with pytest.raises(PolyesterValidationError, match=_both_keys(*keys)):
        risk_policy_from_dict(risk, symbol="BTC-USDT", side="sell")


@asynccontextmanager
async def _client():
    seen: list[Any] = []

    async def handler(req: ParsedRequest):
        if req.path.rsplit("/", 1)[-1] != "PreviewOrder":
            raise AssertionError(f"unexpected request: {req.path}")
        seen.append(orders_pb2.PreviewOrderRequest.FromString(req.body))
        response = orders_pb2.PreviewOrderResponse(evaluated_at={"seconds": 1})
        return connect_proto_response(response.SerializeToString())

    http = await MockHttpServer.spawn(handler)
    creds = make_test_credentials()
    client = AsyncPolyester(
        api_url=http.base_url,
        api_key_id=creds.key_id,
        api_private_key=creds.private_key,
        hydrate_catalogs=False,
    )
    client.catalogs.hydrate_spot_config(
        {
            "pairs": [
                {
                    "symbol": "BTC-USDT",
                    "symbol_id": 1,
                    "base_quantity_scale": 8,
                    "quote_quantity_scale": 6,
                    "tick_size": "0.01",
                }
            ]
        }
    )
    try:
        yield client, seen
    finally:
        await client.aclose()
        await http.aclose()


def _preview(client: AsyncPolyester, child: dict[str, Any]) -> Any:
    return client.orders.preview(
        symbol="BTC-USDT",
        side="sell",
        order_type="limit",
        price="39000",
        qty="0.01",
        attached_risk={"take_profit": _leg(child)},
    )


@pytest.mark.asyncio
@pytest.mark.parametrize(("child", "keys"), CONFLICTING_CHILDREN)
async def test_preview_refuses_the_child_before_sending(child, keys) -> None:
    async with _client() as (client, seen):
        with pytest.raises(PolyesterValidationError, match=_both_keys(*keys)):
            await _preview(client, child)
    assert seen == []


@pytest.mark.asyncio
async def test_preview_sends_a_child_spelled_twice_alike_as_the_control() -> None:
    async with _client() as (client, seen):
        await _preview(client, SAME_INNER_TWICE)
        await _preview(client, CONTROL)
    assert len(seen) == 2
    assert seen[0].order.attached_risk.take_profit.child.limit_gtc.price_ticks == int(A)
    assert seen[0] == seen[1]


# An unknown key is refused whichever spelling carries it, at every level,
# with the error the spelling that carries it raises alone: two spellings
# that agree once folded used to send the first and never look at the other.
# (spelled twice, the spelling with the unknown key alone)
UNKNOWN_IN_A_SPELLING = [
    pytest.param(
        {"take_profit": _leg({"limit_gtc": {"price_ticks": A}, "limitGtc": {"PriceTicks": A}})},
        {"take_profit": _leg({"limitGtc": {"PriceTicks": A}})},
        id="child-branch",
    ),
    pytest.param(
        {"take_profit": _leg({"limitGtc": {"PriceTicks": A}, "limit_gtc": {"price_ticks": A}})},
        {"take_profit": _leg({"limitGtc": {"PriceTicks": A}})},
        id="child-branch-unknown-first",
    ),
    pytest.param(
        {
            "take_profit": _leg(CONTROL),
            "takeProfit": _leg({"limit_gtc": {"PriceTicks": A}}),
        },
        {"takeProfit": _leg({"limit_gtc": {"PriceTicks": A}})},
        id="leg-child-branch",
    ),
    pytest.param(
        {
            "take_profit": _leg({"limit_gtc": None, "limitGtc": {"price_ticks": A}}),
            "takeProfit": _leg({"limit_gtc": {"PriceTicks": A}}),
        },
        {"takeProfit": _leg({"limit_gtc": {"PriceTicks": A}})},
        id="leg-child-branch-beside-none",
    ),
    pytest.param(
        {
            "take_profit": _leg(CONTROL),
            "takeProfit": {"Trigger_Price_Ticks": A, "child": CONTROL},
        },
        {"takeProfit": {"Trigger_Price_Ticks": A, "child": CONTROL}},
        id="leg",
    ),
    pytest.param(
        {
            "take_profit": _leg(CONTROL),
            "takeProfit": {"trigger_price_ticks": A, "Child": CONTROL},
        },
        {"takeProfit": {"trigger_price_ticks": A, "Child": CONTROL}},
        id="leg-child-key",
    ),
    pytest.param(
        {
            "trailing_stop": {"trailing_distance_bps": 100, "limit_price": "30000"},
            "trailingStop": {"TrailingDistanceBps": 100, "limit_price": "30000"},
        },
        {"trailingStop": {"TrailingDistanceBps": 100, "limit_price": "30000"}},
        id="trailing-stop",
    ),
]


def _refusal(risk: dict[str, Any]) -> str:
    with pytest.raises(PolyesterValidationError, match="has unsupported fields") as caught:
        risk_policy_from_dict(risk, symbol="BTC-USDT", side="sell")
    return str(caught.value)


@pytest.mark.parametrize(("risk", "alone"), UNKNOWN_IN_A_SPELLING)
def test_an_unknown_key_in_either_spelling_is_refused(risk, alone) -> None:
    assert _refusal(risk) == _refusal(alone)


UNKNOWN_CHILD = {"limit_gtc": {"price_ticks": A}, "limitGtc": {"PriceTicks": A}}
UNSUPPORTED = "take_profit.child.limit_gtc has unsupported fields: PriceTicks"


def test_oco_and_pure_py_refuse_an_unknown_key_in_either_spelling() -> None:
    with pytest.raises(PolyesterValidationError, match=UNSUPPORTED):
        _oco(UNKNOWN_CHILD)
    with pytest.raises(ValueError, match=UNSUPPORTED):
        pure.orders.create(
            MARKET,
            side="sell",
            order_type="limit",
            qty="0.01",
            price="39000",
            attached_risk={"take_profit": _leg(UNKNOWN_CHILD)},
        )


@pytest.mark.asyncio
async def test_preview_refuses_an_unknown_key_in_either_spelling_before_sending() -> None:
    async with _client() as (client, seen):
        with pytest.raises(PolyesterValidationError, match=UNSUPPORTED):
            await _preview(client, UNKNOWN_CHILD)
    assert seen == []
