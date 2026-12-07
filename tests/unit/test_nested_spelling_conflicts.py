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
from decimal import Decimal
from typing import Any

import pytest

from polyester import AsyncPolyester, Price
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


# The rule, at every level: when an object or a field is given in both
# spellings, each one is checked as it would be alone and raises its own
# refusal (snake_case first); two that pass must encode alike, or the pair is
# refused as differing; otherwise the one encoding is sent.
def _encode(risk: dict[str, Any]) -> tuple[str, Any]:
    try:
        built = risk_policy_from_dict(risk, symbol="BTC-USDT", side="sell")
    except PolyesterValidationError as exc:
        return ("refused", str(exc))
    assert built is not None
    return ("sent", built.SerializeToString())


def _rule(snake: tuple[str, Any], camel: tuple[str, Any], keys: tuple[str, str]) -> tuple[str, Any]:
    for alone in (snake, camel):
        if alone[0] == "refused":
            return alone
    return snake if snake == camel else ("refused", f"{keys[0]} and {keys[1]} differ; pass one")


LEGS = [
    {"trigger_price_ticks": A},
    {"trigger_price_ticks": int(A)},
    {"triggerPriceTicks": "9000.0"},
    {"trigger_price": "40000"},
    {"trigger_price": 40000},
    {"trigger_price": "41000"},
    {"trigger_price": "40000", "bogus": 1},
    {"trigger_price": "40000", "child": {"limitGtc": {"price": "39000"}}},
    {"trigger_price": "40000", "trigger_price_source": None},
]
BRANCHES = [
    {"price_ticks": A},
    {"price": "40000"},
    {"priceTicks": int(A)},
    {"price_ticks": "40000000000000.0"},
    {"price_ticks": A, "bogus": 1},
    {"PriceTicks": A},
    {"price_ticks": B},
    {"price_ticks": None, "priceTicks": A},
    {},
]
TRAILS = [
    {"trailing_distance_bps": 100, "limit_price": "110"},
    {"trailingDistanceBps": "100", "limitPrice": "110.0"},
    {"trailingDistanceTicks": 5, "limitPrice": "110"},
    {"trailing_distance_ticks": 5, "limit_price": 110},
    {"distance_bps": 100, "limit_price_ticks": 110_000_000_000},
    {"trailing_distance_bps": 100, "limit_price": "110", "bogus": 1},
    {"trailing_distance_bps": 100},
]
PRICES = ["40000", "40000.0", Decimal("40000"), Price.from_ticks(int(A)), 40000, "41000", "abc"]
MAXIMUMS = ["110", "110.0", Price.from_ticks(110_000_000_000), 110, "0", "-1", "abc"]


def _in_leg(**fields: Any) -> Any:
    return lambda d: {"take_profit": {**fields, **d}}


def _in_trailing(**fields: Any) -> Any:
    return lambda d: {"trailing_stop": {**fields, **d}}


# (snake key, camel key, values, the risk that holds a dict of those keys).
# A field's values are checked against each other, not against another field:
# a check between two fields (a maximum below the activation price) applies
# to the one value both spellings encode.
LEVELS = [
    ("take_profit", "takeProfit", LEGS, lambda d: d),
    ("limit_gtc", "limitGtc", BRANCHES, lambda d: {"take_profit": _leg(d)}),
    ("market_ioc", "marketIoc", [{}, {"x": 1}, {"x": None}, 5], lambda d: {"take_profit": _leg(d)}),
    ("trailing_stop", "trailingStop", TRAILS, lambda d: d),
    ("trigger_price", "triggerPrice", PRICES, _in_leg()),
    ("trigger_price_ticks", "triggerPriceTicks", [A, int(A), f"{A}.0", 0, -1, True], _in_leg()),
    (
        "trigger_price_source",
        "triggerPriceSource",
        ["last", "LAST", "last_price", "index", "mark", 5],
        _in_leg(trigger_price="40000"),
    ),
    (
        "order_type",
        "orderType",
        ["limit", "LIMIT", "limit_gtc", "stop"],
        _in_leg(trigger_price="40000", limit_price="39000"),
    ),
    (
        "order_type",
        "orderType",
        ["market", "MARKET", "market_ioc", "stop"],
        _in_leg(trigger_price="40000"),
    ),
    (
        "limit_price",
        "limitPrice",
        ["39000", "39000.0", 39000, "0", "abc"],
        _in_leg(trigger_price="40000", order_type="limit"),
    ),
    ("limit_price", "limitPrice", MAXIMUMS, _in_trailing(trailing_distance_bps=100)),
    (
        "limit_price_ticks",
        "limitPriceTicks",
        [110_000_000_000, "110000000000", 0, -1, "1.5"],
        _in_trailing(trailing_distance_bps=100),
    ),
    (
        "trailing_distance_ticks",
        "trailingDistanceTicks",
        [5, "5", "5.0", 0],
        _in_trailing(limit_price="110"),
    ),
    (
        "max_slippage_bps",
        "maxSlippageBps",
        [10, "10", 0, 10000],
        _in_trailing(trailing_distance_bps=100, limit_price="110"),
    ),
    (
        "activation_price",
        "activationPrice",
        ["100", "100.0", 100, "abc", "0"],
        _in_trailing(trailing_distance_bps=100, limit_price="110"),
    ),
]
CASES = [
    pytest.param(snake, camel, a, b, wrap, id=f"{level}-{snake}-{i}-{j}")
    for level, (snake, camel, values, wrap) in enumerate(LEVELS)
    for i, a in enumerate(values)
    for j, b in enumerate(values)
]


@pytest.mark.parametrize(("snake", "camel", "a", "b", "wrap"), CASES)
def test_two_spellings_read_as_each_one_alone(snake, camel, a, b, wrap) -> None:
    expected = _rule(_encode(wrap({snake: a})), _encode(wrap({camel: b})), (snake, camel))
    assert _encode(wrap({snake: a, camel: b})) == expected
    assert _encode(wrap({camel: b, snake: a})) == expected


# The cases a review found: each one refused alone is refused beside a
# spelling that is accepted, and an unknown key in either one is refused.
@pytest.mark.parametrize(
    ("risk", "alone"),
    [
        pytest.param(
            {
                "take_profit": {"triggerPriceTicks": "9000.0"},
                "takeProfit": {"trigger_price_ticks": "9000"},
            },
            {"take_profit": {"triggerPriceTicks": "9000.0"}},
            id="ticks-not-an-integer",
        ),
        pytest.param(
            {
                "trailing_stop": {"trailingDistanceTicks": 5, "limitPrice": "110"},
                "trailingStop": {"trailing_distance_ticks": 5, "limit_price": 110},
            },
            {"trailingStop": {"trailing_distance_ticks": 5, "limit_price": 110}},
            id="int-maximum",
        ),
        pytest.param(
            {
                "take_profit": _leg(
                    {"limit_gtc": {"price_ticks": A}, "limitGtc": {"price_ticks": A, "bogus": 1}}
                )
            },
            {"take_profit": _leg({"limitGtc": {"price_ticks": A, "bogus": 1}})},
            id="unknown-key",
        ),
    ],
)
def test_a_spelling_refused_alone_is_refused_beside_another(risk, alone) -> None:
    refused = _encode(alone)
    assert refused[0] == "refused"
    assert _encode(risk) == refused


# Two objects that set one value through different fields encode alike.
def test_two_objects_that_encode_alike_through_different_fields_are_accepted() -> None:
    both = {"limit_gtc": {"price": "40000"}, "limitGtc": {"price_ticks": A}}
    assert _risk(both) == _risk(CONTROL)
