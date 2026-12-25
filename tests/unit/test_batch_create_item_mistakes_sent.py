"""A batch create item the API rejects on its own is sent, not refused.

The API checks a batch's envelope (its size and request ID) before the items,
then admits or rejects each item on its own: a rejected item gets a rejected
result naming its field under ``order.``, and the other items go on. So an
item mistake the API answers per item is sent as given, the valid items
beside it are placed, and the item's rejection reaches the caller unchanged in
``results``. Only what the request cannot carry, and the whole request's own
mistakes, are still refused before sending.
"""

from __future__ import annotations

from collections.abc import Callable
from datetime import UTC, datetime
from decimal import Decimal
from typing import Any
from unittest.mock import MagicMock, patch

import pytest
from google.protobuf import json_format

from polyester import Price, Quantity
from polyester.catalogs import CatalogManager
from polyester.codecs.pure_bridge import pure
from polyester.errors import PolyesterValidationError
from polyester.gen.orders.v1 import orders_pb2
from polyester.models import ClientOrderId, CreateOrderRequest, OrderFieldViolation
from polyester.services.orders import AsyncOrdersService

GOOD: dict[str, Any] = {
    "symbol": "BTC-USDT",
    "side": "buy",
    "order_type": "limit",
    "qty": "0.01",
    "price": "100",
}
MARKET: dict[str, Any] = {
    "symbol": "BTC-USDT",
    "side": "buy",
    "order_type": "market",
    "qty": "0.01",
}
TP = {"trigger_price": "110"}
SCALED = Quantity.from_scaled(1_000_000, scale=8)
SL = {"trigger_price": "90"}

# The rejection the API answers for the bad item; the SDK hands it on as it is.
REJECTION = orders_pb2.ErrorDetail(
    code=orders_pb2.ERROR_CODE_VALIDATION_ERROR,
    violations=[
        orders_pb2.FieldViolation(
            field_path="order.side", rule_id="defined", message="side must be BUY or SELL"
        )
    ],
)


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


class _Server:
    """Answers a batch: the items at ``rejected`` with ``REJECTION``, the
    others accepted, as the API answers a batch it admitted item by item."""

    def __init__(self, rejected: frozenset[int]) -> None:
        self.rejected = rejected
        self.requests: list[orders_pb2.BatchCreateOrdersRequest] = []

    async def __call__(self, _t: Any, _c: Any, _call: Any, request: Any, decoder: Any) -> Any:
        self.requests.append(request)
        results = []
        for index, item in enumerate(request.items):
            if index in self.rejected:
                outcome = {"rejected": orders_pb2.BatchCreateRejected(error=REJECTION)}
            else:
                outcome = {"accepted": orders_pb2.BatchCreateAccepted(order_id=index + 1)}
            results.append(
                orders_pb2.BatchCreateResultItem(client_order_id=item.client_order_id, **outcome)
            )
        return decoder(
            orders_pb2.BatchCreateOrdersResponse(
                results=results,
                accepted_count=len(request.items) - len(self.rejected),
                rejected_count=len(self.rejected),
            )
        )


async def _batch(items: list[Any], rejected: frozenset[int] = frozenset({1}), **kwargs: Any):
    server = _Server(rejected)
    service = AsyncOrdersService(MagicMock(), _catalogs(), None)
    with patch("polyester.services.orders.unary_auth_decoded", server):
        result = await service.batch_create(items=items, request_id="b-1", **kwargs)
    (request,) = server.requests
    return request, result


async def _refused(items: list[Any]) -> PolyesterValidationError:
    server = _Server(frozenset())
    service = AsyncOrdersService(MagicMock(), _catalogs(), None)
    with (
        patch("polyester.services.orders.unary_auth_decoded", server),
        pytest.raises(PolyesterValidationError) as refused,
    ):
        await service.batch_create(items=items, request_id="b-1")
    assert server.requests == []
    return refused.value


def _ticks(price: str) -> int:
    """The wire ticks of a positive price, as a valid order sends it."""
    from polyester.codecs.orders import batch_create_orders_to_proto

    proto = batch_create_orders_to_proto(
        items=[{**GOOD, "symbol_id": 1, "price": price}], request_id="t", quantity_scale=8
    )
    return int(proto.items[0].limit_gtc.price_ticks)


Check = Callable[[orders_pb2.OrderIntent], bool]

# (the bad item, what its wire form carries as given)
SENT: dict[str, tuple[dict[str, Any], Check]] = {
    # Without a market, an amount given scaled is sent; a decimal one has no scale.
    "symbol_id 0": (
        {**GOOD, "symbol": None, "symbol_id": 0, "qty": SCALED},
        lambda i: i.symbol_id == 0 and i.base_qty_scaled == 1_000_000,
    ),
    "no side": (
        {k: v for k, v in GOOD.items() if k != "side"},
        lambda i: i.side == orders_pb2.SIDE_UNSPECIFIED and i.limit_gtc.price_ticks > 0,
    ),
    "no sizing": (
        {k: v for k, v in GOOD.items() if k != "qty"},
        lambda i: i.WhichOneof("sizing") is None and i.limit_gtc.price_ticks > 0,
    ),
    "no order_type": (
        {k: v for k, v in GOOD.items() if k not in ("order_type", "price")},
        lambda i: i.WhichOneof("execution") is None and i.base_qty_scaled == 1_000_000,
    ),
    "qty 0": (
        {**GOOD, "qty": "0"},
        lambda i: i.WhichOneof("sizing") == "base_qty_scaled" and i.base_qty_scaled == 0,
    ),
    "price 0": (
        {**GOOD, "price": "0"},
        lambda i: i.WhichOneof("execution") == "limit_gtc" and i.limit_gtc.price_ticks == 0,
    ),
    "limit without price": (
        {k: v for k, v in GOOD.items() if k != "price"},
        lambda i: i.WhichOneof("execution") == "limit_gtc" and i.limit_gtc.price_ticks == 0,
    ),
    # A price given in ticks is sent as given, its sign kept.
    "price given in ticks, negative": (
        {**GOOD, "price": Price(ticks=-5)},
        lambda i: i.limit_gtc.price_ticks == -5,
    ),
    # The market reference price never turns the item's checks off.
    "a market order with a reference price and a mark take profit": (
        {
            **MARKET,
            "market_client_ref_price": "100",
            "attached_risk": {"take_profit": {**TP, "trigger_price_source": "mark"}},
        },
        lambda i: (
            i.market_ioc.client_ref_price_ticks == _ticks("100")
            and i.attached_risk.take_profit.trigger_price_source == orders_pb2.MARK_PRICE
        ),
    ),
    "a market order with a reference price and slippage 20000 bps": (
        {**MARKET, "market_client_ref_price": "100", "max_slippage_bps": 20000},
        lambda i: (
            i.market_ioc.client_ref_price_ticks == _ticks("100")
            and i.market_ioc.max_slippage_bps == 20000
        ),
    ),
    "a market order with a Decimal reference price and slippage 0": (
        {**MARKET, "market_client_ref_price": Decimal("100"), "max_slippage_bps": 0},
        lambda i: (
            i.market_ioc.WhichOneof("max_slippage") == "max_slippage_bps"
            and i.market_ioc.max_slippage_bps == 0
        ),
    ),
    # A bps field is an int32: a negative one that fits is sent.
    "slippage bps negative": (
        {**MARKET, "max_slippage_bps": -1},
        lambda i: i.market_ioc.max_slippage_bps == -1,
    ),
    "trailing distance bps negative": (
        {**GOOD, "attached_risk": {"trailing_stop": {"trailing_distance_bps": -(2**31)}}},
        lambda i: i.attached_risk.trailing_stop.trailing_distance_bps == -(2**31),
    ),
    "trailing activation price negative": (
        {
            **GOOD,
            "attached_risk": {
                "trailing_stop": {"trailing_distance_bps": 50, "activation_price_ticks": -5}
            },
        },
        lambda i: i.attached_risk.trailing_stop.activation_price_ticks == -5,
    ),
    "trailing maximum in ticks, negative": (
        {
            **GOOD,
            "side": "sell",
            "attached_risk": {
                "trailing_stop": {"trailing_distance_bps": 50, "limit_price_ticks": -5}
            },
        },
        lambda i: i.attached_risk.trailing_stop.limit_price_ticks == -5,
    ),
    # On a buy parent a maximum of 0 is no maximum, as the API reads it.
    "trailing maximum 0 on a buy": (
        {
            **GOOD,
            "attached_risk": {"trailing_stop": {"trailing_distance_bps": 50, "limit_price": "0"}},
        },
        lambda i: (
            i.attached_risk.HasField("trailing_stop")
            and i.attached_risk.trailing_stop.limit_price_ticks == 0
        ),
    ),
    "trailing maximum 0 ticks on a buy": (
        {
            **GOOD,
            "attached_risk": {
                "trailing_stop": {"trailing_distance_bps": 50, "limit_price_ticks": 0}
            },
        },
        lambda i: i.attached_risk.trailing_stop.limit_price_ticks == 0,
    ),
    "trailing maximum Price(0) on a buy": (
        {
            **GOOD,
            "attached_risk": {
                "trailing_stop": {"trailing_distance_bps": 50, "limit_price": Price(ticks=0)}
            },
        },
        lambda i: i.attached_risk.trailing_stop.limit_price_ticks == 0,
    ),
    "trailing maximum limitPriceTicks 0 on a buy": (
        {
            **GOOD,
            "attached_risk": {"trailing_stop": {"trailing_distance_bps": 50, "limitPriceTicks": 0}},
        },
        lambda i: "limitPriceTicks" not in json_format.MessageToDict(i.attached_risk.trailing_stop),
    ),
    # A tick count that fits int64 is sent, its minimum included.
    "trailing maximum at the int64 minimum": (
        {
            **GOOD,
            "side": "sell",
            "attached_risk": {
                "trailing_stop": {"trailing_distance_bps": 50, "limit_price_ticks": -(2**63)}
            },
        },
        lambda i: i.attached_risk.trailing_stop.limit_price_ticks == -(2**63),
    ),
    "max_quote_debit on a sell": (
        {**MARKET, "side": "sell", "qty": None, "max_quote_debit": "5"},
        lambda i: i.side == orders_pb2.SELL and i.max_quote_debit_scaled == 5_000_000,
    ),
    "quote_proceeds on a buy": (
        {**MARKET, "qty": None, "quote_proceeds": "5"},
        lambda i: i.side == orders_pb2.BUY and i.quote_proceeds_scaled == 5_000_000,
    ),
    "quote_proceeds with attached risk": (
        {
            **MARKET,
            "side": "sell",
            "qty": None,
            "quote_proceeds": "5",
            "attached_risk": {"stop_loss": SL},
        },
        lambda i: (
            i.quote_proceeds_scaled == 5_000_000
            and i.attached_risk.stop_loss.trigger_price_ticks > 0
        ),
    ),
    "quote sizing on a limit GTC": (
        {**GOOD, "qty": None, "max_quote_debit": "5"},
        lambda i: (
            i.max_quote_debit_scaled == 5_000_000 and i.WhichOneof("execution") == "limit_gtc"
        ),
    ),
    "base fee on a sell": (
        {**GOOD, "side": "sell", "fee_asset": "base"},
        lambda i: i.side == orders_pb2.SELL and i.fee_asset == orders_pb2.BASE,
    ),
    "client_order_id format": (
        {**GOOD, "client_order_id": "has space"},
        lambda i: i.client_order_id == "has space",
    ),
    "client_order_id too long": (
        {**GOOD, "client_order_id": "c" * 37},
        lambda i: i.client_order_id == "c" * 37,
    ),
    "client_order_id trg:": (
        {**GOOD, "client_order_id": "trg:mine"},
        lambda i: i.client_order_id == "trg:mine",
    ),
    "GTD in the past": (
        {**GOOD, "tif": "gtd", "expires_at": "2020-01-01T00:00:00Z"},
        lambda i: i.limit_gtd.expire_at.ToJsonString() == "2020-01-01T00:00:00Z",
    ),
    "GTD too far": (
        {**GOOD, "tif": "gtd", "expires_at": "2200-01-01T00:00:00Z"},
        lambda i: i.limit_gtd.expire_at.ToJsonString() == "2200-01-01T00:00:00Z",
    ),
    "peg on a market order": (
        {**MARKET, "peg": {"reference": "best_bid"}},
        lambda i: i.WhichOneof("execution") == "market_ioc" and i.peg.reference != 0,
    ),
    "peg with quote sizing": (
        {
            **GOOD,
            "qty": None,
            "max_quote_debit": "5",
            "tif": "ioc",
            "peg": {"reference": "best_bid"},
        },
        lambda i: i.max_quote_debit_scaled == 5_000_000 and i.HasField("peg"),
    ),
    "peg with attached risk": (
        {**GOOD, "peg": {"reference": "best_bid"}, "attached_risk": {"take_profit": TP}},
        lambda i: i.HasField("peg") and i.attached_risk.HasField("take_profit"),
    ),
    "slippage bps 0": (
        {**MARKET, "max_slippage_bps": 0},
        lambda i: (
            i.market_ioc.WhichOneof("max_slippage") == "max_slippage_bps"
            and i.market_ioc.max_slippage_bps == 0
        ),
    ),
    "slippage bps above 10000": (
        {**MARKET, "max_slippage_bps": 10001},
        lambda i: i.market_ioc.max_slippage_bps == 10001,
    ),
    "slippage bps 10000 on a sell": (
        {**MARKET, "side": "sell", "max_slippage_bps": 10000},
        lambda i: i.market_ioc.max_slippage_bps == 10000,
    ),
    "slippage ticks 0": (
        {**MARKET, "max_slippage_ticks": 0},
        lambda i: (
            i.market_ioc.WhichOneof("max_slippage") == "max_slippage_ticks"
            and i.market_ioc.max_slippage_ticks == 0
        ),
    ),
    "oco without a stop leg": (
        {**GOOD, "attached_risk": {"take_profit": TP, "oco": True}},
        lambda i: i.attached_risk.oco and not i.attached_risk.HasField("stop_loss"),
    ),
    "take profit at 0": (
        {**GOOD, "attached_risk": {"take_profit": {"trigger_price": "0"}}},
        lambda i: (
            i.attached_risk.HasField("take_profit")
            and i.attached_risk.take_profit.trigger_price_ticks == 0
        ),
    ),
    "limit child at 0": (
        {**GOOD, "attached_risk": {"stop_loss": {**SL, "order_type": "limit", "limit_price": "0"}}},
        lambda i: i.attached_risk.stop_loss.child.limit_gtc.price_ticks == 0,
    ),
    "trailing stop without a distance": (
        {**GOOD, "attached_risk": {"trailing_stop": {}}},
        lambda i: (
            i.attached_risk.HasField("trailing_stop")
            and i.attached_risk.trailing_stop.WhichOneof("trailing_distance") is None
        ),
    ),
    "trailing distance 0": (
        {**GOOD, "attached_risk": {"trailing_stop": {"trailing_distance_ticks": 0}}},
        lambda i: (
            i.attached_risk.trailing_stop.WhichOneof("trailing_distance")
            == "trailing_distance_ticks"
            and i.attached_risk.trailing_stop.trailing_distance_ticks == 0
        ),
    ),
    "trailing distance above 10000 bps": (
        {**GOOD, "attached_risk": {"trailing_stop": {"trailing_distance_bps": 10001}}},
        lambda i: i.attached_risk.trailing_stop.trailing_distance_bps == 10001,
    ),
    "trailing slippage bps 0": (
        {
            **GOOD,
            "attached_risk": {
                "trailing_stop": {"trailing_distance_bps": 50, "max_slippage_bps": 0}
            },
        },
        lambda i: (
            i.attached_risk.trailing_stop.WhichOneof("max_slippage") == "max_slippage_bps"
            and i.attached_risk.trailing_stop.max_slippage_bps == 0
        ),
    ),
    "trailing limit price on a buy": (
        {
            **GOOD,
            "attached_risk": {"trailing_stop": {"trailing_distance_bps": 50, "limit_price": "120"}},
        },
        lambda i: i.attached_risk.trailing_stop.limit_price_ticks == _ticks("120"),
    ),
    "trailing stop of a sell without a limit price": (
        {**GOOD, "side": "sell", "attached_risk": {"trailing_stop": {"trailing_distance_bps": 50}}},
        lambda i: (
            i.side == orders_pb2.SELL
            and i.attached_risk.HasField("trailing_stop")
            and i.attached_risk.trailing_stop.limit_price_ticks == 0
        ),
    ),
    "trailing limit price below activation": (
        {
            **GOOD,
            "side": "sell",
            "attached_risk": {
                "trailing_stop": {
                    "trailing_distance_bps": 50,
                    "activation_price": "120",
                    "limit_price": "110",
                }
            },
        },
        lambda i: (
            i.attached_risk.trailing_stop.activation_price_ticks == _ticks("120")
            and i.attached_risk.trailing_stop.limit_price_ticks == _ticks("110")
        ),
    ),
}


@pytest.mark.asyncio
@pytest.mark.parametrize("case", sorted(SENT))
async def test_an_item_the_api_rejects_alone_is_sent_beside_a_valid_one(case: str) -> None:
    bad, carries = SENT[case]
    bad = {k: v for k, v in bad.items() if v is not None}
    request, result = await _batch([GOOD, bad])
    assert len(request.items) == 2
    alone, _ = await _batch([GOOD], rejected=frozenset())
    # The valid item is sent as it is sent alone; the bad one as given.
    assert request.items[0] == alone.items[0]
    assert carries(request.items[1]), request.items[1]
    # Each item's outcome is the API's: the bad item's rejection unchanged.
    good, rejected = result.results
    assert (good.status, good.order_id) == ("accepted", "ord_2")
    assert (rejected.status, rejected.code) == ("rejected", "ERROR_CODE_VALIDATION_ERROR")
    assert rejected.violations == [
        OrderFieldViolation(
            field_path="order.side", rule_id="defined", message="side must be BUY or SELL"
        )
    ]
    assert (result.accepted_count, result.rejected_count) == (1, 1)


@pytest.mark.asyncio
async def test_a_repeated_client_order_id_is_sent_and_the_api_rejects_the_later_item() -> None:
    first = {**GOOD, "client_order_id": "mine-1"}
    request, result = await _batch([first, {**first, "price": "101"}])
    assert [item.client_order_id for item in request.items] == ["mine-1", "mine-1"]
    assert [r.status for r in result.results] == ["accepted", "rejected"]
    assert result.results[1].client_order_id == "mine-1"


@pytest.mark.asyncio
async def test_several_bad_items_are_all_sent() -> None:
    items = [GOOD, {**GOOD, "qty": "0"}, {**GOOD, "client_order_id": "trg:x"}, GOOD]
    request, result = await _batch(items, rejected=frozenset({1, 2}))
    assert [i.base_qty_scaled for i in request.items] == [1_000_000, 0, 1_000_000, 1_000_000]
    assert [r.status for r in result.results] == ["accepted", "rejected", "rejected", "accepted"]


# What the request cannot carry, or the whole request refuses, is still refused
# before sending, named under the item.
KEPT: dict[str, dict[str, Any]] = {
    "display on a market order": {**MARKET, "display_qty": "0.001"},
    "display on an IOC order": {**GOOD, "tif": "ioc", "display_qty": "0.001"},
    "post_only on a market order": {**MARKET, "post_only": True},
    "post_only on an IOC order": {**GOOD, "tif": "ioc", "post_only": True},
    "price on a market order": {**MARKET, "price": "100"},
    "tif on a market order": {**MARKET, "tif": "gtc"},
    "expires_at on a GTC order": {**GOOD, "expires_at": "2100-01-01T00:00:00Z"},
    "slippage on a limit order": {**GOOD, "max_slippage_bps": 50},
    "reference price on a limit order": {**GOOD, "market_client_ref_price": "100"},
    "stop_loss and trailing_stop": {
        **GOOD,
        "attached_risk": {"stop_loss": SL, "trailing_stop": {"trailing_distance_bps": 50}},
    },
    # 0 or empty on the wire means none: sent, it would drop the field.
    "attached risk with no legs": {**GOOD, "attached_risk": {}},
    "attached risk with only oco": {**GOOD, "attached_risk": {"oco": True}},
    "trailing activation price 0": {
        **GOOD,
        "attached_risk": {"trailing_stop": {"trailing_distance_bps": 50, "activation_price": "0"}},
    },
    "display_qty 0": {**GOOD, "display_qty": "0"},
    "market_client_ref_price 0": {**MARKET, "market_client_ref_price": "0"},
    # Without a market, a decimal amount has no scale to be sent with.
    "symbol_id 0 with a decimal qty": {**GOOD, "symbol": None, "symbol_id": 0},
    "no market with a decimal qty": {k: v for k, v in GOOD.items() if k != "symbol"},
    # Without a market, only symbol_id 0 with its base amounts given scaled is sent.
    "a symbol name with symbol_id 0": {**GOOD, "symbol_id": 0, "qty": SCALED},
    "no market at all": {**{k: v for k, v in GOOD.items() if k != "symbol"}, "qty": SCALED},
    "symbol_id 0 with a scaled quote amount": {
        **MARKET,
        "symbol": None,
        "symbol_id": 0,
        "qty": None,
        "max_quote_debit": Quantity.from_quote_scaled(5_000_000, 6),
    },
    # An execution's fields without an order_type have no place.
    "a price without an order_type": {k: v for k, v in GOOD.items() if k != "order_type"},
    "a tif without an order_type": {
        **{k: v for k, v in GOOD.items() if k not in ("order_type", "price")},
        "tif": "gtc",
    },
    "post_only without an order_type": {
        **{k: v for k, v in GOOD.items() if k not in ("order_type", "price")},
        "post_only": True,
    },
    "a peg without a reference": {**GOOD, "peg": {"offset_increments": 1}},
    "take profit without a trigger price": {
        **GOOD,
        "attached_risk": {"take_profit": {"order_type": "market"}},
    },
    "limit child without a price": {
        **GOOD,
        "attached_risk": {"stop_loss": {**SL, "order_type": "limit"}},
    },
    # A signed decimal is malformed, as on every path.
    "qty negative": {**GOOD, "qty": "-0.01"},
    "qty minus zero": {**GOOD, "qty": "-0"},
    "price negative": {**GOOD, "price": "-100"},
    "negative display_qty": {**GOOD, "display_qty": "-0.01"},
    "negative Decimal display_qty": {**GOOD, "display_qty": Decimal("-0.01")},
    "trailing maximum negative": {
        **GOOD,
        "side": "sell",
        "attached_risk": {"trailing_stop": {"trailing_distance_bps": 50, "limit_price": "-1"}},
    },
    # 0 on the wire is none: sent, it would drop the trailing maximum.
    "trailing maximum 0": {
        **GOOD,
        "side": "sell",
        "attached_risk": {"trailing_stop": {"trailing_distance_bps": 50, "limit_price": "0"}},
    },
    # Without a side, a maximum of 0 has no reading: refused.
    "trailing maximum 0 without a side": {
        **{k: v for k, v in GOOD.items() if k != "side"},
        "attached_risk": {"trailing_stop": {"trailing_distance_bps": 50, "limit_price": "0"}},
    },
    "trailing maximum -0 on a buy": {
        **GOOD,
        "attached_risk": {"trailing_stop": {"trailing_distance_bps": 50, "limit_price": "-0"}},
    },
    "trailing maximum 0 ticks": {
        **GOOD,
        "side": "sell",
        "attached_risk": {"trailing_stop": {"trailing_distance_bps": 50, "limit_price_ticks": 0}},
    },
    # A value past its wire type is refused with its code, never as a parse error.
    "slippage bps past int32": {**MARKET, "max_slippage_bps": 3_000_000_000},
    "trailing distance bps past int32": {
        **GOOD,
        "attached_risk": {"trailing_stop": {"trailing_distance_bps": 3_000_000_000}},
    },
    "trailing slippage bps past int32": {
        **GOOD,
        "attached_risk": {
            "trailing_stop": {"trailing_distance_bps": 50, "max_slippage_bps": 3_000_000_000}
        },
    },
    "trailing distance ticks below int64": {
        **GOOD,
        "attached_risk": {"trailing_stop": {"trailing_distance_ticks": -(2**63) - 1}},
    },
    "both slippage bounds": {**MARKET, "max_slippage_bps": 50, "max_slippage_ticks": 5},
    "a side naming nothing": {**GOOD, "side": "long"},
    "an order type naming nothing": {**GOOD, "order_type": "stop"},
    "two sizings": {**GOOD, "max_quote_debit": "5"},
    "a qty past the pair's scale": {**GOOD, "qty": "0.000000001"},
    "a float qty": {**GOOD, "qty": 0.01},
    "an unknown symbol": {**GOOD, "symbol": "NOPE-USDT"},
    "an unknown field": {**GOOD, "colour": "red"},
    "an expiry that is no timestamp": {**GOOD, "tif": "gtd", "expires_at": "tomorrow"},
    "a qty and a post_only on a market order": {**MARKET, "qty": "0", "post_only": True},
}


@pytest.mark.asyncio
@pytest.mark.parametrize("case", sorted(KEPT))
async def test_what_the_request_cannot_carry_is_still_refused(case: str) -> None:
    refused = await _refused([GOOD, KEPT[case]])
    # Named under the item: its message, or its field's violation.
    paths = [v.field_path for v in refused.violations]
    assert str(refused).startswith("items[1]") or (
        paths and all(p.startswith("items[1]") for p in paths)
    )


# --- batch replace -------------------------------------------------------------------------------


@pytest.mark.asyncio
@pytest.mark.parametrize(
    ("risk", "carries"),
    [
        (
            {"take_profit": {"trigger_price": "110", "trigger_price_source": "mark"}},
            lambda r: r.take_profit.trigger_price_source == orders_pb2.MARK_PRICE,
        ),
        (
            {"trailing_stop": {"trailing_distance_bps": 50, "max_slippage_bps": 10000}},
            lambda r: r.trailing_stop.max_slippage_bps == 10000,
        ),
        (
            {"trailing_stop": {}},
            lambda r: (
                r.HasField("trailing_stop")
                and r.trailing_stop.WhichOneof("trailing_distance") is None
            ),
        ),
    ],
)
async def test_a_batch_replace_item_the_api_rejects_alone_is_sent(
    risk: dict[str, Any], carries: Callable[[Any], bool]
) -> None:
    from tests.unit.support import CaptureUnary

    capture = CaptureUnary(orders_pb2.BatchReplaceOrdersResponse())
    service = AsyncOrdersService(MagicMock(), _catalogs(), None)
    items = [
        {"key": ClientOrderId("c-2"), "new_price": "100"},
        {"key": ClientOrderId("c-3"), "new_attached_risk": risk},
    ]
    with patch("polyester.services.orders.unary_auth_decoded", capture):
        try:
            await service.batch_replace(symbol="BTC-USDT", items=items, request_id="r-1")
        except PolyesterValidationError:
            raise
        except Exception:
            # The fake answer may not decode; the request was sent.
            pass
    assert capture.calls == 1
    assert isinstance(capture.request, orders_pb2.BatchReplaceOrdersRequest)
    assert carries(capture.request.items[1].new_attached_risk), capture.request.items[1]


def _single_create_refusal(order: dict[str, Any]) -> PolyesterValidationError:
    from polyester.codecs.orders import create_order_to_proto, normalize_create_order_request

    with pytest.raises(PolyesterValidationError) as refused:
        create_order_to_proto(
            normalize_create_order_request({**order, "symbol_id": 1}), quantity_scale=8
        )
    return refused.value


# A value past its wire type keeps the code a single create refuses it with.
@pytest.mark.asyncio
@pytest.mark.parametrize(
    "case",
    [
        "slippage bps past int32",
        "trailing distance bps past int32",
        "trailing slippage bps past int32",
        "trailing distance ticks below int64",
        "trailing maximum 0",
        "trailing maximum 0 ticks",
    ],
)
async def test_a_kept_item_mistake_has_its_single_create_code(case: str) -> None:
    refused = await _refused([GOOD, KEPT[case]])
    single = _single_create_refusal(KEPT[case])
    assert single.code is not None
    assert refused.code == single.code


# A single create's market reference price never turns its checks off.
@pytest.mark.parametrize(
    ("risk", "code"),
    [
        (
            {"take_profit": {**TP, "trigger_price_source": "mark"}},
            "ERROR_CODE_TRIGGER_PRICE_SOURCE_UNSUPPORTED",
        ),
        ({"trailing_stop": {}}, "ERROR_CODE_TRAILING_DISTANCE_INVALID"),
    ],
)
def test_a_single_market_order_with_a_reference_price_keeps_its_checks(
    risk: dict[str, Any], code: str
) -> None:
    order = {**MARKET, "market_client_ref_price": "100", "attached_risk": risk}
    assert _single_create_refusal(order).code == code


# Without a side, a trailing maximum of 0 has no reading, so the item is
# refused with the API's first answer for it, as for a create: its missing side.
@pytest.mark.asyncio
async def test_a_trailing_maximum_of_0_without_a_side_answers_the_side() -> None:
    refused = await _refused([GOOD, KEPT["trailing maximum 0 without a side"]])
    assert refused.code == "ERROR_CODE_INVALID_SIDE"
    assert [(v.field_path, v.rule_id) for v in refused.violations] == [
        ("items[1].side", "required")
    ]


# A CreateOrderRequest does not check its fields' types, and a batch create
# reads a typed item as it is: only the request builder refuses these.
WRONG_EXPIRY = [0, 1_700_000_000, 0.0, False, b""]
WRONG_BORROW = ["false", "true", 1, 0, None]
EXECUTIONS: dict[str, dict[str, Any]] = {
    "limit gtc": {},
    "limit ioc": {"tif": "ioc"},
    "limit fok": {"tif": "fok"},
    "limit gtd": {"tif": "gtd"},
    "market": {"order_type": "market", "price": None},
}


def _built(item: dict[str, Any], send: int) -> ValueError:
    """The refusal of ``polyester.pure``'s builder, which both clients use."""
    with pytest.raises(ValueError) as refused:
        pure._order_intent({**item, "symbol_id": 1}, 8, 6, datetime.now(UTC), send)
    return refused.value


@pytest.mark.parametrize("execution", EXECUTIONS)
@pytest.mark.parametrize("value", WRONG_EXPIRY, ids=repr)
async def test_a_typed_items_expiry_that_is_no_string_is_refused(
    value: Any, execution: str
) -> None:
    item = {**GOOD, **EXECUTIONS[execution], "expires_at": value}
    message = f"expires_at must be an RFC3339 UTC timestamp string, not {type(value).__name__}"

    refusal = await _refused([GOOD, CreateOrderRequest(**item)])
    assert str(refusal) == f"items[1]: {message}"
    for send in (0, 1):
        assert str(_built(item, send)) == message


@pytest.mark.parametrize("typed", [True, False], ids=["typed", "dict"])
@pytest.mark.parametrize("value", WRONG_BORROW, ids=repr)
async def test_an_items_allow_borrow_that_is_no_bool_is_refused_at_its_field(
    value: Any, typed: bool
) -> None:
    item = {**GOOD, "allow_borrow": value}

    refusal = await _refused([GOOD, CreateOrderRequest(**item) if typed else item])
    assert str(refusal) == "allow_borrow must be a bool"
    assert [v.field_path for v in refusal.violations] == ["items[1].allow_borrow"]
    for send in (0, 1):
        built = _built(item, send)
        assert str(built) == "allow_borrow must be a bool"
        assert [v["field_path"] for v in built.violations] == ["order.allow_borrow"]  # type: ignore[attr-defined]
