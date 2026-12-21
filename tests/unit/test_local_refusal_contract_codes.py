"""A refusal the SDK makes before sending carries the contract's code for the mistake.

Each row is one local refusal: the call, then the ``orders.v1.ErrorCode`` it
carries, its message (unchanged by the code) and its field violations as
``(field_path, rule_id)``. The error class stays ``PolyesterValidationError``,
or ``FractionalDigitsError`` for a digit past a scale.
"""

from __future__ import annotations

import contextlib
from collections.abc import Callable
from datetime import UTC, datetime, timedelta
from decimal import Decimal
from typing import Any
from unittest.mock import MagicMock

import pytest
from pytest_httpserver import HTTPServer
from werkzeug import Request, Response

from polyester import AsyncPolyester, Price, Quantity, format_public_id
from polyester.catalogs import CatalogManager
from polyester.codecs.oco import create_oco_to_proto
from polyester.codecs.orders import (
    batch_cancel_orders_to_proto,
    batch_create_orders_to_proto,
    batch_replace_orders_to_proto,
    cancel_all_after_to_proto,
    cancel_all_orders_to_proto,
    cancel_side_to_proto,
    check_modify_behavior,
    modify_order_to_proto,
    normalize_create_order_request,
    order_intent_from_request,
    validate_batch_size,
)
from polyester.codecs.pure_bridge import FractionalDigitsError, call
from polyester.codecs.pure_bridge import pure as pure_rules
from polyester.codecs.schema_text import schema_message
from polyester.codecs.triggers import (
    batch_cancel_triggers_to_proto,
    cancel_all_triggers_to_proto,
    create_trigger_to_proto,
    modify_trigger_to_proto,
)
from polyester.errors import PolyesterCatalogHydrationError, PolyesterValidationError
from polyester.gen.orders.v1 import orders_pb2
from polyester.gen.triggers.v1 import triggers_pb2
from polyester.models import ClientOrderId, CreateOrderRequest, OrderId
from polyester.pure import polyester as pure
from polyester.services._symbols import resolve_cancel_all_symbol_ids, resolve_symbol_id
from polyester.services.orders import AsyncOrdersService
from polyester.services.triggers import AsyncTriggersService
from tests.hardening_support import make_test_credentials
from tests.unit.pure_equivalence import MARKET

CID_ALLOWED = "allowed: A-Z a-z 0-9 . _ : / -"
LIMIT = {
    "symbol": "BTC-USDT",
    "symbol_id": 1,
    "side": "buy",
    "order_type": "limit",
    "tif": "gtc",
    "qty": "0.002",
    "price": "100",
}
MARKET_ORDER = {"symbol": "BTC-USDT", "symbol_id": 1, "side": "buy", "order_type": "market"}
TRAILING_LIMIT = "trigger.trailing_stop.limit_price_ticks"
MARKET_PRICE = (
    "price is not valid for market orders; use market_client_ref_price for a reservation reference"
)
SPOT_CONFIG = {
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


def _catalogs() -> CatalogManager:
    catalogs = CatalogManager()
    catalogs.hydrate_spot_config(SPOT_CONFIG)
    return catalogs


ATTACHED_TRAILING_LIMIT = "order.attached_risk.trailing_stop.limit_price_ticks"


def _order(base: dict[str, Any], **changes: Any) -> Callable[[], Any]:
    """orders.create's encoding of ``base`` with ``changes``; None removes a field."""
    data = {**base, **changes}
    data = {name: value for name, value in data.items() if value is not None}
    sizes = ("qty", "max_quote_debit", "quote_proceeds")
    if data["order_type"] == "market" and not any(size in data for size in sizes):
        data["qty"] = "0.002"

    def encode() -> Any:
        return order_intent_from_request(
            normalize_create_order_request(data), quantity_scale=8, quote_quantity_scale=6
        )

    return encode


def _limit(**changes: Any) -> Callable[[], Any]:
    return _order(LIMIT, **changes)


def _market(**changes: Any) -> Callable[[], Any]:
    return _order(MARKET_ORDER, **changes)


def _risk(side: str, attached_risk: dict[str, Any]) -> Callable[[], Any]:
    return _limit(side=side, attached_risk=attached_risk)


def _trigger(**options: Any) -> Callable[[], Any]:
    args: dict[str, Any] = {
        "symbol": "BTC-USDT",
        "symbol_id": 1,
        "trigger_type": "stop_loss",
        "side": "sell",
        "qty": "0.002",
        "trigger_price": "90",
        "quantity_scale": 8,
        **options,
    }
    args = {name: value for name, value in args.items() if value is not None}
    return lambda: create_trigger_to_proto(**args)


def _trailing(side: str, **options: Any) -> Callable[[], Any]:
    return _trigger(
        trigger_type="trailing_stop",
        side=side,
        trigger_price=None,
        trailing_distance_bps=100,
        **options,
    )


def _oco(**options: Any) -> Callable[[], Any]:
    args: dict[str, Any] = {
        "symbol": "BTC-USDT",
        "symbol_id": 1,
        "side": "sell",
        "qty": "0.002",
        "take_profit": {"trigger_price": "110"},
        "stop_loss": {"trigger_price": "90"},
        "quantity_scale": 8,
        **options,
    }
    return lambda: create_oco_to_proto(**args)


def _modify(**changes: Any) -> Callable[[], Any]:
    args: dict[str, Any] = {
        "symbol": "BTC-USDT",
        "symbol_id": 1,
        "key": ClientOrderId("cid-1"),
        "new_price": "101",
        "quantity_scale": 8,
        **changes,
    }
    return lambda: modify_order_to_proto(**args)


def _replace(item: dict[str, Any]) -> Callable[[], Any]:
    return lambda: batch_replace_orders_to_proto(
        items=[{"key": ClientOrderId("cid-1"), "new_price": "101", **item}],
        symbol="BTC-USDT",
        symbol_id=1,
        quantity_scale=8,
    )


def _modify_trigger(**patch: Any) -> Callable[[], Any]:
    return lambda: modify_trigger_to_proto(trigger_id=5, **patch)


# (call, code, message, [(field_path, rule_id)], FractionalDigitsError?)
Row = tuple[Callable[[], Any], "str | None", str, list[tuple[str, str]], bool]

ROWS: dict[str, Row] = {
    # Market order slippage bounds.
    "market bps 0": (
        _market(max_slippage_bps=0),
        "ERROR_CODE_MAX_SLIPPAGE_INVALID",
        "max_slippage_bps must be between 1 and 10000",
        [("order.market_ioc.max_slippage_bps", "range")],
        False,
    ),
    "market bps 10001": (
        _market(max_slippage_bps=10001),
        "ERROR_CODE_MAX_SLIPPAGE_INVALID",
        "max_slippage_bps must be between 1 and 10000",
        [("order.market_ioc.max_slippage_bps", "range")],
        False,
    ),
    "market sell bps 10000": (
        _market(side="sell", max_slippage_bps=10000),
        "ERROR_CODE_MAX_SLIPPAGE_INVALID",
        "max_slippage_bps must be between 1 and 9999",
        [("order.market_ioc.max_slippage_bps", "range")],
        False,
    ),
    "market ticks 0": (
        _market(max_slippage_ticks=0),
        "ERROR_CODE_MAX_SLIPPAGE_INVALID",
        "max_slippage_ticks must be positive",
        [("order.market_ioc.max_slippage_ticks", "positive")],
        False,
    ),
    "market ticks -1": (
        _market(max_slippage_ticks=-1),
        "ERROR_CODE_MAX_SLIPPAGE_INVALID",
        "max_slippage_ticks must be positive",
        [("order.market_ioc.max_slippage_ticks", "positive")],
        False,
    ),
    "market ticks and bps": (
        _market(max_slippage_ticks=5, max_slippage_bps=5),
        "ERROR_CODE_SLIPPAGE_BOUNDS_CONFLICT",
        "market_ioc allows at most one of max_slippage_ticks or max_slippage_bps",
        [],
        False,
    ),
    # Client order IDs.
    "client_order_id 37 characters": (
        _limit(client_order_id="a" * 37),
        "ERROR_CODE_INVALID_CLIENT_ORDER_ID",
        "client_order_id must be 1 to 36 characters",
        [("order.client_order_id", "format")],
        False,
    ),
    "client_order_id bad character": (
        _limit(client_order_id="cid 1"),
        "ERROR_CODE_INVALID_CLIENT_ORDER_ID",
        f"client_order_id contains invalid characters; {CID_ALLOWED}",
        [("order.client_order_id", "format")],
        False,
    ),
    "modify new_client_order_id": (
        _modify(new_client_order_id="cid 2"),
        "ERROR_CODE_INVALID_CLIENT_ORDER_ID",
        f"new_client_order_id contains invalid characters; {CID_ALLOWED}",
        # Request validation's rule on modify; only the create handler says format.
        [("new_client_order_id", "string.pattern")],
        False,
    ),
    "batch_replace item new_client_order_id": (
        _replace({"new_client_order_id": "a" * 37}),
        "ERROR_CODE_INVALID_CLIENT_ORDER_ID",
        "new_client_order_id must be 1 to 36 characters",
        [("items[0].new_client_order_id", "string.max_len")],
        False,
    ),
    "modify key ClientOrderId": (
        _modify(key=ClientOrderId("cid 1")),
        "ERROR_CODE_INVALID_CLIENT_ORDER_ID",
        f"client_order_id contains invalid characters; {CID_ALLOWED}",
        [("client_order_id", "string.pattern")],
        False,
    ),
    "modify key ClientOrderId 37 characters": (
        _modify(key=ClientOrderId("a" * 37)),
        "ERROR_CODE_INVALID_CLIENT_ORDER_ID",
        "client_order_id must be 1 to 36 characters",
        [("client_order_id", "string.max_len")],
        False,
    ),
    "modify new_client_order_id 37 characters": (
        _modify(new_client_order_id="a" * 37),
        "ERROR_CODE_INVALID_CLIENT_ORDER_ID",
        "new_client_order_id must be 1 to 36 characters",
        [("new_client_order_id", "string.max_len")],
        False,
    ),
    "modify new_client_order_id padded": (
        # Sent as given, never trimmed, a padded ID breaks request validation's
        # pattern. A blank one is refused before it, with no code.
        _modify(new_client_order_id=" cid-2"),
        "ERROR_CODE_INVALID_CLIENT_ORDER_ID",
        "new_client_order_id contains invalid characters; allowed: A-Z a-z 0-9 . _ : / -",
        [("new_client_order_id", "string.pattern")],
        False,
    ),
    "batch_replace item key ClientOrderId": (
        _replace({"key": ClientOrderId("cid 1")}),
        "ERROR_CODE_INVALID_CLIENT_ORDER_ID",
        f"client_order_id contains invalid characters; {CID_ALLOWED}",
        [("items[0].client_order_id", "string.pattern")],
        False,
    ),
    "cancel key ClientOrderId": (
        lambda: call(pure_rules._cancel_order, ClientOrderId("a" * 37), 1),
        "ERROR_CODE_INVALID_CLIENT_ORDER_ID",
        "client_order_id must be 1 to 36 characters",
        [("client_order_id", "string.max_len")],
        False,
    ),
    "modify key blank ClientOrderId": (
        _modify(key=ClientOrderId(" ")),
        "ERROR_CODE_INVALID_CLIENT_ORDER_ID",
        "modify requires a non-empty ClientOrderId",
        [("client_order_id", "string.min_len")],
        False,
    ),
    "modify key OrderId 0": (
        _modify(key=OrderId(0)),
        "ERROR_CODE_INVALID_ORDER_ID",
        "order_id must be a non-zero ID, not 0",
        [],
        False,
    ),
    "modify key empty OrderId": (
        _modify(key=OrderId("")),
        "ERROR_CODE_INVALID_ORDER_ID",
        "modify requires a non-empty OrderId",
        [],
        False,
    ),
    # Prices and quantities.
    "market order with price 0": (
        _market(price="0"),
        None,
        MARKET_PRICE,
        [],
        False,
    ),
    "market order with a price finer than the tick": (
        _market(price="1.0000000001"),
        None,
        MARKET_PRICE,
        [],
        False,
    ),
    "market order with a price that does not parse": (
        _market(price="abc"),
        None,
        MARKET_PRICE,
        [],
        False,
    ),
    "limit order without price": (
        _limit(price=None),
        "ERROR_CODE_BAD_PRICE",
        "limit orders require price",
        [("order.limit_gtc.price_ticks", "positive")],
        False,
    ),
    "limit FOK order without price": (
        _limit(price=None, tif="fok"),
        "ERROR_CODE_BAD_PRICE",
        "limit orders require price",
        [("order.limit_fok.price_ticks", "positive")],
        False,
    ),
    "pegged limit order without price": (
        _limit(price=None, peg={"reference": "best_bid"}),
        "ERROR_CODE_BAD_PRICE",
        "limit orders require price",
        [("order.limit_gtc.price_ticks", "positive")],
        False,
    ),
    "limit price 0": (
        _limit(price="0"),
        "ERROR_CODE_BAD_PRICE",
        "price must be positive",
        [("order.limit_gtc.price_ticks", "positive")],
        False,
    ),
    "limit IOC Price(0)": (
        _limit(tif="ioc", price=Price(0)),
        "ERROR_CODE_BAD_PRICE",
        "price must be positive",
        [("order.limit_ioc.price_ticks", "positive")],
        False,
    ),
    "qty 0": (
        _limit(qty="0"),
        "ERROR_CODE_BAD_QTY",
        "qty must be positive",
        [("order.base_qty_scaled", "positive")],
        False,
    ),
    "max_quote_debit 0": (
        _market(max_quote_debit="0"),
        "ERROR_CODE_BAD_QTY",
        "max_quote_debit must be positive",
        [("order.max_quote_debit_scaled", "positive")],
        False,
    ),
    "quote_proceeds 0": (
        _market(side="sell", quote_proceeds="0"),
        "ERROR_CODE_BAD_QTY",
        "quote_proceeds must be positive",
        [("order.quote_proceeds_scaled", "positive")],
        False,
    ),
    # Labels the contract names a code for.
    "side label": (
        _limit(side="hold"),
        "ERROR_CODE_INVALID_SIDE",
        "side must be 'buy' or 'sell'",
        [("order.side", "defined")],
        False,
    ),
    "order_type label": (
        _limit(order_type="stop"),
        "ERROR_CODE_INVALID_ORDER_TYPE",
        "order_type must be 'limit' or 'market'",
        [],
        False,
    ),
    "tif label": (
        _limit(tif="day"),
        "ERROR_CODE_INVALID_TIME_IN_FORCE",
        "tif must be one of 'gtc', 'ioc', 'fok', 'gtd'",
        [],
        False,
    ),
    "stp label": (
        _limit(self_trade_prevention_mode="never"),
        "ERROR_CODE_INVALID_STP_MODE",
        "self_trade_prevention_mode must be expire_taker, expire_maker, expire_both, or decrement",
        [("order.self_trade_prevention_mode", "defined")],
        False,
    ),
    "unknown symbol in the catalog": (
        lambda: resolve_symbol_id(
            _catalogs(), symbol="NOPE-USDT", symbol_id=None, label="orders.create"
        ),
        "ERROR_CODE_UNKNOWN_SYMBOL",
        "Unknown symbol 'NOPE-USDT'; call get_spot_config first or pass symbol_id",
        [],
        False,
    ),
    "unknown symbol with no catalog": (
        lambda: resolve_symbol_id(None, symbol="NOPE-USDT", symbol_id=None, label="orders.create"),
        None,
        "Unknown symbol 'NOPE-USDT'; call get_spot_config first or pass symbol_id",
        [],
        False,
    ),
    # Time in force and its expiry.
    "market tif gtc": (
        _market(tif="gtc"),
        "ERROR_CODE_INVALID_TIME_IN_FORCE",
        "tif='gtc' is only valid for limit orders",
        [],
        False,
    ),
    "market expires_at": (
        _market(expires_at="2099-01-01T00:00:00Z"),
        "ERROR_CODE_INVALID_TIME_IN_FORCE",
        "expires_at is only valid for limit GTD orders",
        [],
        False,
    ),
    "limit gtc expires_at": (
        _limit(expires_at="2099-01-01T00:00:00Z"),
        "ERROR_CODE_INVALID_TIME_IN_FORCE",
        "expires_at is only valid for limit GTD orders",
        [],
        False,
    ),
    "gtd without expires_at": (
        _limit(tif="gtd"),
        "ERROR_CODE_INVALID_TIME_IN_FORCE",
        "tif='gtd' requires expires_at",
        # The create handler's rule for an expiry it cannot read.
        [("order.limit_gtd.expire_at", "timestamp")],
        False,
    ),
    "gtd expires_at outside the window": (
        _limit(tif="gtd", expires_at="2099-01-01T00:00:00Z"),
        "ERROR_CODE_INVALID_TIME_IN_FORCE",
        "expires_at must be between 1 second and 30 days after validation",
        [("order.limit_gtd.expire_at", "range")],
        False,
    ),
    # Order flags.
    "market post_only": (
        _market(post_only=True),
        "ERROR_CODE_POST_ONLY_LIMIT_ONLY",
        "post_only is only valid for limit GTC or GTD orders",
        [],
        False,
    ),
    "limit IOC post_only": (
        _limit(tif="ioc", post_only=True),
        "ERROR_CODE_INVALID_ORDER_FLAGS",
        "post_only is only valid for limit GTC or GTD orders",
        [],
        False,
    ),
    # Iceberg and peg.
    "display_qty on IOC": (
        _limit(tif="ioc", display_qty="0.001"),
        "ERROR_CODE_ICEBERG_NOT_ALLOWED",
        "display_qty is only valid for limit GTC or GTD orders: market, IOC and FOK orders "
        "have no display",
        [],
        False,
    ),
    "display_qty past the scale": (
        _limit(display_qty="0.000000001"),
        "ERROR_CODE_ICEBERG_DISPLAY_INVALID",
        "display_qty supports at most 8 decimal places: 0.000000001",
        [],
        True,
    ),
    "peg without reference": (
        _limit(peg={"offset_increments": 1}),
        "ERROR_CODE_INVALID_PEG",
        "peg requires reference ('best_bid' or 'best_ask')",
        [("order.peg", "combination")],
        False,
    ),
    "peg reference label": (
        _limit(peg={"reference": "mid"}),
        "ERROR_CODE_INVALID_PEG",
        "peg reference must be 'best_bid' or 'best_ask' (got 'mid')",
        [("order.peg", "combination")],
        False,
    ),
    "peg on market": (
        _market(peg={"reference": "best_bid"}),
        "ERROR_CODE_INVALID_PEG",
        "peg is only valid for limit orders: a market order cannot carry a peg",
        [("order.peg", "combination")],
        False,
    ),
    "peg with quote sizing": (
        _limit(tif="ioc", qty=None, max_quote_debit="10", peg={"reference": "best_bid"}),
        "ERROR_CODE_INVALID_PEG",
        "peg is only valid with qty: quote sizing (max_quote_debit or quote_proceeds) cannot "
        "carry a peg",
        [("order.peg", "combination")],
        False,
    ),
    "peg with attached_risk": (
        _limit(
            peg={"reference": "best_bid"}, attached_risk={"take_profit": {"trigger_price": "110"}}
        ),
        "ERROR_CODE_INVALID_PEG",
        "peg cannot be combined with attached_risk",
        [("order.peg", "combination")],
        False,
    ),
    # Attached risk.
    "attached leg without trigger_price": (
        _risk("buy", {"take_profit": {"order_type": "market"}}),
        "ERROR_CODE_TRIGGER_PRICE_INVALID",
        "take_profit requires trigger_price",
        [("order.attached_risk.take_profit.trigger_price_ticks", "positive")],
        False,
    ),
    "attached LIMIT child without limit_price": (
        _risk("buy", {"take_profit": {"trigger_price": "110", "order_type": "limit"}}),
        "ERROR_CODE_BAD_PRICE",
        "take_profit LIMIT child requires limit_price",
        [("order.attached_risk.take_profit.child.limit_gtc.price_ticks", "positive")],
        False,
    ),
    "attached leg order_type label": (
        _risk("buy", {"take_profit": {"trigger_price": "110", "order_type": "stop"}}),
        "ERROR_CODE_INVALID_ORDER_TYPE",
        "take_profit order_type must be 'market' or 'limit' (got 'stop')",
        [],
        False,
    ),
    "attached leg mark source": (
        _risk("buy", {"take_profit": {"trigger_price": "110", "trigger_price_source": "mark"}}),
        "ERROR_CODE_TRIGGER_PRICE_SOURCE_UNSUPPORTED",
        "take_profit.trigger_price_source mark is not supported on spot markets; use last or index",
        # MARK_PRICE is a defined value: the contract has no rule it breaks.
        [],
        False,
    ),
    "attached leg unknown source": (
        _risk("buy", {"stop_loss": {"trigger_price": "90", "trigger_price_source": "bid"}}),
        "ERROR_CODE_TRIGGER_PRICE_SOURCE_UNSUPPORTED",
        "stop_loss.trigger_price_source must be last or index",
        [("order.attached_risk.stop_loss.trigger_price_source", "defined_only")],
        False,
    ),
    "attached trailing mark source": (
        _risk(
            "buy", {"trailing_stop": {"trailing_distance_bps": 100, "trigger_price_source": "mark"}}
        ),
        "ERROR_CODE_TRIGGER_PRICE_SOURCE_UNSUPPORTED",
        "attached_risk.trailing_stop.trigger_price_source mark is not supported on spot markets; "
        "use last or index",
        # MARK_PRICE is a defined value: the contract has no rule it breaks.
        [],
        False,
    ),
    "attached trailing without distance": (
        _risk("buy", {"trailing_stop": {"max_slippage_bps": 50}}),
        "ERROR_CODE_TRAILING_DISTANCE_INVALID",
        "trailing_stop requires trailing_distance_ticks or trailing_distance_bps",
        [("order.attached_risk.trailing_stop.trailing_distance", "required")],
        False,
    ),
    "attached trailing with a maximum on a buy": (
        _risk("buy", {"trailing_stop": {"trailing_distance_bps": 100, "limit_price": "105"}}),
        "ERROR_CODE_TRAILING_LIMIT_PRICE_BUY_ONLY",
        "attached_risk.trailing_stop.limit_price must be unset when the order buys",
        [(ATTACHED_TRAILING_LIMIT, "sell_unset")],
        False,
    ),
    "attached trailing slippage ticks and bps": (
        _risk(
            "buy",
            {
                "trailing_stop": {
                    "trailing_distance_bps": 100,
                    "max_slippage_ticks": 5,
                    "max_slippage_bps": 5,
                }
            },
        ),
        "ERROR_CODE_SLIPPAGE_BOUNDS_CONFLICT",
        "trailing_stop allows at most one of max_slippage_ticks or max_slippage_bps",
        [],
        False,
    ),
    "attached trailing bps 10001": (
        _risk("buy", {"trailing_stop": {"trailing_distance_bps": 100, "max_slippage_bps": 10001}}),
        "ERROR_CODE_MAX_SLIPPAGE_INVALID",
        "max_slippage_bps must be between 1 and 10000",
        [("order.attached_risk.trailing_stop.max_slippage_bps", "range")],
        False,
    ),
    "attached trailing bps 0 keeps its code": (
        _risk("buy", {"trailing_stop": {"trailing_distance_bps": 100, "max_slippage_bps": 0}}),
        "ERROR_CODE_SLIPPAGE_BPS_INVALID",
        "max_slippage_bps must be between 1 and 10000",
        [("order.attached_risk.trailing_stop.max_slippage_bps", "range")],
        False,
    ),
    # Wrong types stay uncoded and name the field.
    "create side not a string": (
        _limit(side=1),
        None,
        "Invalid orders.create request: side",
        [],
        False,
    ),
    "create max_slippage_bps not an integer": (
        _market(max_slippage_bps="x"),
        None,
        "Invalid orders.create request: max_slippage_bps",
        [],
        False,
    ),
    "create post_only not a bool": (
        _limit(post_only="yes"),
        None,
        "Invalid orders.create request: post_only",
        [],
        False,
    ),
    # Modify.
    "modify behavior label": (
        _modify(behavior="fast"),
        "ERROR_CODE_INVALID_MODIFY_BEHAVIOR",
        "behavior must be amend_or_replace, amend_only, or replace_only",
        [],
        False,
    ),
    "modify behavior label, checked first": (
        lambda: check_modify_behavior("fast"),
        "ERROR_CODE_INVALID_MODIFY_BEHAVIOR",
        "behavior must be amend_or_replace, amend_only, or replace_only",
        [],
        False,
    ),
    # Batches and cancels.
    "batch_create 21 items": (
        lambda: validate_batch_size("batch_create", 21),
        "ERROR_CODE_BATCH_TOO_LARGE",
        "batch_create accepts at most 20 items; received 21",
        [("items", "max_items")],
        False,
    ),
    "batch_replace 51 items": (
        lambda: validate_batch_size("batch_replace", 51),
        "ERROR_CODE_BATCH_TOO_LARGE",
        "batch_replace accepts at most 50 items; received 51",
        [("items", "max_items")],
        False,
    ),
    "batch_cancel 51 items": (
        lambda: validate_batch_size("batch_cancel", 51),
        "ERROR_CODE_BATCH_TOO_LARGE",
        "batch_cancel accepts at most 50 items; received 51",
        [("items", "max_items")],
        False,
    ),
    "triggers batch_cancel 51 IDs": (
        lambda: batch_cancel_triggers_to_proto(trigger_ids=list(range(1, 52))),
        "ERROR_CODE_BATCH_TOO_LARGE",
        "batch_cancel accepts at most 50 trigger IDs; received 51",
        [("trigger_ids", "max_items")],
        False,
    ),
    "triggers batch_cancel sub_account 0": (
        lambda: batch_cancel_triggers_to_proto(trigger_ids=[1], sub_account_id=0),
        "ERROR_CODE_INVALID_ARGUMENT",
        "sub_account_id must be a non-zero ID, not 0",
        [],
        False,
    ),
    "triggers batch_cancel sub_account 'acc_11'": (
        lambda: batch_cancel_triggers_to_proto(trigger_ids=[1], sub_account_id="acc_11"),
        "ERROR_CODE_INVALID_ARGUMENT",
        "sub_account_id must be a non-zero ID, not 0 (acc_1)",
        [],
        False,
    ),
    "triggers batch_cancel sub_account 'acc_1'": (
        lambda: batch_cancel_triggers_to_proto(trigger_ids=[1], sub_account_id="acc_1"),
        "ERROR_CODE_INVALID_ARGUMENT",
        "sub_account_id must be a non-zero ID, not 0 (acc_1)",
        [],
        False,
    ),
    "cancel_all 101 symbol_ids": (
        lambda: cancel_all_orders_to_proto(symbol_ids=list(range(1, 102))),
        "ERROR_CODE_CANCEL_SCOPE_TOO_LARGE",
        "cancel_all accepts at most 100 symbol_ids",
        [("symbol_ids", "repeated.max_items")],
        False,
    ),
    "orders.cancel_all 101 symbol_ids": (
        lambda: resolve_cancel_all_symbol_ids(None, symbol_ids=list(range(1, 102))),
        "ERROR_CODE_CANCEL_SCOPE_TOO_LARGE",
        "orders.cancel_all accepts at most 100 symbol_ids",
        [("symbol_ids", "repeated.max_items")],
        False,
    ),
    "triggers.cancel_all 101 pairs": (
        lambda: cancel_all_triggers_to_proto(symbol_ids=list(range(1, 102))),
        "ERROR_CODE_CANCEL_SCOPE_TOO_LARGE",
        "triggers.cancel_all accepts at most 100 pairs",
        [("symbol_ids", "repeated.max_items")],
        False,
    ),
    "cancel_all_after timeout 5": (
        lambda: cancel_all_after_to_proto(timeout_sec=5),
        "ERROR_CODE_CANCEL_ALL_AFTER_TIMEOUT_INVALID",
        "cancel_all_after timeout_sec must be 0 or between 10 and 120; received 5",
        [("timeout_sec", "cancel_all_after.timeout_range")],
        False,
    ),
    "cancel side label": (
        lambda: cancel_side_to_proto("hold"),
        "ERROR_CODE_INVALID_SIDE",
        "side must be buy or sell",
        [],
        False,
    ),
    "triggers.cancel_all side label": (
        lambda: cancel_all_triggers_to_proto(side="hold"),
        "ERROR_CODE_INVALID_SIDE",
        "side must be buy or sell",
        [],
        False,
    ),
    "cancel_all dry_run 'y'": (
        lambda: cancel_all_orders_to_proto(dry_run="y"),  # type: ignore[arg-type]
        None,
        "dry_run must be a bool",
        [],
        False,
    ),
    "cancel_all dry_run 2": (
        lambda: cancel_all_orders_to_proto(dry_run=2),  # type: ignore[arg-type]
        None,
        "dry_run must be a bool",
        [],
        False,
    ),
    "cancel_all dry_run 0": (
        lambda: cancel_all_orders_to_proto(dry_run=0),  # type: ignore[arg-type]
        None,
        "dry_run must be a bool",
        [],
        False,
    ),
    "cancel_all dry_run 1": (
        lambda: cancel_all_orders_to_proto(dry_run=1),  # type: ignore[arg-type]
        None,
        "dry_run must be a bool",
        [],
        False,
    ),
    "triggers.cancel_all dry_run 'y'": (
        lambda: cancel_all_triggers_to_proto(dry_run="y"),  # type: ignore[arg-type]
        None,
        "dry_run must be a bool",
        [],
        False,
    ),
    "triggers.cancel_all dry_run 1": (
        lambda: cancel_all_triggers_to_proto(dry_run=1),  # type: ignore[arg-type]
        None,
        "dry_run must be a bool",
        [],
        False,
    ),
    "triggers.cancel_all dry_run before request_id": (
        lambda: cancel_all_triggers_to_proto(
            dry_run="y",  # type: ignore[arg-type]
            request_id="bad id",
        ),
        None,
        "dry_run must be a bool",
        [],
        False,
    ),
    "triggers.cancel_all trigger type label": (
        lambda: cancel_all_triggers_to_proto(trigger_types=["iceberg"]),
        "ERROR_CODE_INVALID_TRIGGER_TYPE",
        "trigger_type must be stop_loss, take_profit, trailing_stop, twap, ladder, or pov",
        [],
        False,
    ),
    # Trigger create.
    "trigger side not a string": (
        _trigger(side=1),
        None,
        "side must be buy or sell",
        [],
        False,
    ),
    "trigger tif not a string": (
        _trigger(order_type="limit", limit_price="89", tif=1),
        None,
        "tif must be one of 'gtc', 'ioc', or 'fok'",
        [],
        False,
    ),
    "trigger order_type not a string": (
        _trigger(order_type=1),
        None,
        "order_type must be limit or market",
        [],
        False,
    ),
    "trigger type not a string": (
        _trigger(trigger_type=1),
        None,
        "trigger_type must be stop_loss, take_profit, trailing_stop, twap, ladder, or pov",
        [],
        False,
    ),
    "trigger stp not a string": (
        _trigger(self_trade_prevention_mode=1),
        None,
        "self_trade_prevention_mode must be expire_taker, expire_maker, expire_both, or decrement",
        [],
        False,
    ),
    "trigger source not a string": (
        _trigger(trigger_price_source=1),
        None,
        "trigger_price_source must be last or index",
        [],
        False,
    ),
    "oco side not a string": (
        _oco(side=1),
        None,
        "side must be buy or sell",
        [],
        False,
    ),
    "cancel side not a string": (
        lambda: cancel_side_to_proto(1),
        None,
        "side must be buy or sell",
        [],
        False,
    ),
    "triggers.cancel_all side not a string": (
        lambda: cancel_all_triggers_to_proto(side=1),  # type: ignore[arg-type]
        None,
        "side must be buy or sell",
        [],
        False,
    ),
    "modify behavior not a string": (
        _modify(behavior=1),
        None,
        "behavior must be amend_or_replace, amend_only, or replace_only",
        [],
        False,
    ),
    "modify behavior not a string, checked first": (
        lambda: check_modify_behavior(1),
        None,
        "behavior must be amend_or_replace, amend_only, or replace_only",
        [],
        False,
    ),
    "modify key OrderId(True)": (
        _modify(key=OrderId(True)),  # type: ignore[arg-type]
        None,
        "order_id must be a public ID, ord_ and base58, or an int",
        [],
        False,
    ),
    "modify key OrderId(1.5)": (
        _modify(key=OrderId(1.5)),  # type: ignore[arg-type]
        None,
        "order_id must be a public ID, ord_ and base58, or an int",
        [],
        False,
    ),
    "create struct side not a string": (
        lambda: order_intent_from_request(
            CreateOrderRequest(**{**LIMIT, "side": 1}),  # type: ignore[arg-type]
            quantity_scale=8,
        ),
        None,
        "side must be 'buy' or 'sell'",
        [],
        False,
    ),
    "attached leg order_type not a string": (
        _risk("buy", {"take_profit": {"trigger_price": "110", "order_type": 1}}),
        None,
        "take_profit order_type must be 'market' or 'limit' (got 1)",
        [],
        False,
    ),
    "peg reference not a string": (
        _limit(peg={"reference": 1}),
        None,
        "peg reference must be 'best_bid' or 'best_ask' (got 1)",
        [],
        False,
    ),
    "trigger side label": (
        _trigger(side="hold"),
        "ERROR_CODE_INVALID_SIDE",
        "side must be buy or sell",
        [("trigger.stop_loss.side", "enum.defined_only")],
        False,
    ),
    "trigger type label": (
        _trigger(trigger_type="iceberg"),
        "ERROR_CODE_INVALID_TRIGGER_TYPE",
        "trigger_type must be stop_loss, take_profit, trailing_stop, twap, ladder, or pov",
        [],
        False,
    ),
    "trigger order_type label": (
        _trigger(order_type="stop"),
        "ERROR_CODE_INVALID_ORDER_TYPE",
        "order_type must be limit or market",
        [],
        False,
    ),
    "trigger tif label": (
        _trigger(order_type="limit", limit_price="89", tif="day"),
        "ERROR_CODE_INVALID_TIME_IN_FORCE",
        "tif must be one of 'gtc', 'ioc', or 'fok'",
        [],
        False,
    ),
    "trigger market child tif gtc": (
        _trigger(tif="gtc"),
        "ERROR_CODE_INVALID_TIME_IN_FORCE",
        "tif=gtc applies only to limit children: a market child or a trailing_stop executes IOC",
        [],
        False,
    ),
    "pov tif gtc": (
        _trigger(
            trigger_type="pov",
            trigger_price=None,
            limit_price="90",
            pov_participation_rate_bps=500,
            pov_duration_ms=60000,
            tif="gtc",
        ),
        "ERROR_CODE_INVALID_TIME_IN_FORCE",
        "tif must be ioc for pov slices",
        [],
        False,
    ),
    "ladder tif ioc": (
        _trigger(
            trigger_type="ladder",
            trigger_price=None,
            ladder_price_min="90",
            ladder_price_max="95",
            ladder_levels=2,
            tif="ioc",
        ),
        "ERROR_CODE_INVALID_TIME_IN_FORCE",
        "tif must be gtc for ladder or twap limit slices",
        [],
        False,
    ),
    "trailing post_only": (
        _trailing("sell", post_only=True),
        "ERROR_CODE_INVALID_ORDER_FLAGS",
        "post_only applies only to limit GTC stops or ladder",
        [],
        False,
    ),
    "trigger market child post_only": (
        _trigger(post_only=True),
        "ERROR_CODE_INVALID_ORDER_FLAGS",
        "post_only is only valid for limit GTC executions",
        [],
        False,
    ),
    "trigger limit IOC child post_only": (
        _trigger(order_type="limit", limit_price="89", tif="ioc", post_only=True),
        "ERROR_CODE_INVALID_ORDER_FLAGS",
        "post_only is only valid for limit GTC executions",
        [],
        False,
    ),
    "trigger stp label": (
        _trigger(self_trade_prevention_mode="never"),
        "ERROR_CODE_INVALID_STP_MODE",
        "self_trade_prevention_mode must be expire_taker, expire_maker, expire_both, or decrement",
        [("trigger.self_trade_prevention_mode", "enum.defined_only")],
        False,
    ),
    "trigger fee_asset label": (
        _trigger(fee_asset="usd"),
        "ERROR_CODE_FEE_ASSET_INVALID",
        "fee_asset must be quote or base",
        [("trigger.fee_asset", "enum.defined_only")],
        False,
    ),
    "trigger fee_asset not a string": (
        _trigger(fee_asset=1),
        None,
        "fee_asset must be quote or base",
        [],
        False,
    ),
    "trigger mark source": (
        _trigger(trigger_price_source="mark"),
        "ERROR_CODE_TRIGGER_PRICE_SOURCE_UNSUPPORTED",
        "trigger_price_source mark is not supported on spot markets; use last or index",
        # MARK_PRICE is a defined value: the contract has no rule it breaks.
        [],
        False,
    ),
    "trailing MARK_PRICE source": (
        _trailing("sell", trigger_price_source="MARK_PRICE"),
        "ERROR_CODE_TRIGGER_PRICE_SOURCE_UNSUPPORTED",
        "trigger_price_source mark is not supported on spot markets; use last or index",
        [],
        False,
    ),
    "twap mark source": (
        _trigger(
            trigger_type="twap",
            trigger_price=None,
            twap_duration_ms=60000,
            twap_slice_interval_ms=1000,
            trigger_price_source="mark",
        ),
        "ERROR_CODE_TRIGGER_PRICE_SOURCE_UNSUPPORTED",
        "trigger_price_source mark is not supported on spot markets; use last or index",
        [],
        False,
    ),
    "ladder mark source": (
        _trigger(
            trigger_type="ladder",
            trigger_price=None,
            ladder_price_min="90",
            ladder_price_max="95",
            ladder_levels=2,
            trigger_price_source="mark",
        ),
        "ERROR_CODE_TRIGGER_PRICE_SOURCE_UNSUPPORTED",
        "trigger_price_source mark is not supported on spot markets; use last or index",
        [],
        False,
    ),
    "pov mark source": (
        _trigger(
            trigger_type="pov",
            trigger_price=None,
            limit_price="90",
            pov_participation_rate_bps=500,
            pov_duration_ms=60000,
            trigger_price_source="mark",
        ),
        "ERROR_CODE_TRIGGER_PRICE_SOURCE_UNSUPPORTED",
        "trigger_price_source mark is not supported on spot markets; use last or index",
        [],
        False,
    ),
    "trigger unknown source": (
        _trailing("sell", trigger_price_source="bid"),
        "ERROR_CODE_TRIGGER_PRICE_SOURCE_UNSUPPORTED",
        "trigger_price_source must be last or index",
        [("trigger.trailing_stop.trigger_price_source", "defined_only")],
        False,
    ),
    "buy trailing without limit_price": (
        _trailing("buy"),
        "ERROR_CODE_TRIGGER_BUY_REQUIRES_LIMIT",
        "trailing_stop with side=buy requires limit_price (the maximum price)",
        [(TRAILING_LIMIT, "buy_required")],
        False,
    ),
    "buy trailing limit_price 0": (
        _trailing("buy", limit_price="0"),
        "ERROR_CODE_TRIGGER_BUY_REQUIRES_LIMIT",
        "trailing_stop with side=buy: limit_price must be positive (the maximum price)",
        [(TRAILING_LIMIT, "buy_required")],
        False,
    ),
    "buy trailing limit_price negative": (
        _trailing("buy", limit_price=Price(-5)),
        "ERROR_CODE_BAD_PRICE",
        "trailing_stop with side=buy: limit_price must be positive (the maximum price)",
        [],
        False,
    ),
    "buy trailing limit below activation": (
        _trailing("buy", limit_price="100", activation_price="101"),
        "ERROR_CODE_BAD_PRICE",
        "trailing_stop with side=buy requires limit_price at least activation_price",
        [(TRAILING_LIMIT, "buy_at_least_activation")],
        False,
    ),
    "sell trailing with limit_price": (
        _trailing("sell", limit_price="100"),
        "ERROR_CODE_TRAILING_LIMIT_PRICE_BUY_ONLY",
        "trailing_stop with side=sell does not take limit_price; the maximum price applies to "
        "buys only",
        [(TRAILING_LIMIT, "sell_unset")],
        False,
    ),
    "sell trailing order_type limit": (
        _trailing("sell", order_type="limit"),
        "ERROR_CODE_TRAILING_CHILD_NOT_MARKET",
        "order_type=limit applies only to buy trailing_stop children",
        [],
        False,
    ),
    "trailing bps 10001": (
        _trailing("sell", max_slippage_bps=10001),
        "ERROR_CODE_MAX_SLIPPAGE_INVALID",
        "max_slippage_bps must be between 1 and 10000",
        [],
        False,
    ),
    "trailing bps 0 keeps its code": (
        _trailing("sell", max_slippage_bps=0),
        "ERROR_CODE_SLIPPAGE_BPS_INVALID",
        "max_slippage_bps must be between 1 and 10000",
        [],
        False,
    ),
    "trailing ticks 0 keeps its code": (
        _trailing("sell", max_slippage_ticks=0),
        "ERROR_CODE_SLIPPAGE_TICKS_INVALID",
        "max_slippage_ticks must be positive",
        [],
        False,
    ),
    "stop-loss bps 10001 keeps its code": (
        _trigger(max_slippage_bps=10001),
        "ERROR_CODE_SLIPPAGE_BPS_INVALID",
        "max_slippage_bps must be between 1 and 10000",
        [],
        False,
    ),
    "trailing slippage ticks and bps": (
        _trailing("sell", max_slippage_ticks=5, max_slippage_bps=5),
        "ERROR_CODE_SLIPPAGE_BOUNDS_CONFLICT",
        "set at most one of max_slippage_ticks or max_slippage_bps",
        [],
        False,
    ),
    "stop-loss slippage ticks and bps": (
        _trigger(max_slippage_ticks=5, max_slippage_bps=5),
        "ERROR_CODE_SLIPPAGE_BOUNDS_CONFLICT",
        "a market child allows at most one of max_slippage_ticks or max_slippage_bps",
        [],
        False,
    ),
    "twap slippage ticks and bps": (
        _trigger(
            trigger_type="twap",
            trigger_price=None,
            twap_duration_ms=60000,
            twap_slice_interval_ms=1000,
            max_slippage_ticks=5,
            max_slippage_bps=5,
        ),
        "ERROR_CODE_SLIPPAGE_BOUNDS_CONFLICT",
        "twap market_ioc allows at most one of max_slippage_ticks or max_slippage_bps",
        [],
        False,
    ),
    "twap limit slices with slippage": (
        _trigger(
            trigger_type="twap",
            trigger_price=None,
            order_type="limit",
            limit_price="90",
            twap_duration_ms=60000,
            twap_slice_interval_ms=1000,
            max_slippage_bps=5,
        ),
        "ERROR_CODE_LIMIT_CHILD_SLIPPAGE_SET",
        "max_slippage_ticks and max_slippage_bps apply only to market children or trailing_stop",
        [],
        False,
    ),
    # The shape check names a TWAP's window out of range at its field.
    "twap interval 99": (
        _trigger(
            trigger_type="twap",
            trigger_price=None,
            twap_duration_ms=60000,
            twap_slice_interval_ms=99,
        ),
        "ERROR_CODE_TWAP_INTERVAL_INVALID",
        "twap_slice_interval_ms 99 is outside 100..9223372036854775807",
        [("trigger.twap.slice_interval_ms", "range")],
        False,
    ),
    "twap without duration": (
        _trigger(trigger_type="twap", trigger_price=None, twap_slice_interval_ms=1000),
        "ERROR_CODE_TWAP_DURATION_INVALID",
        "twap_duration_ms is required for a twap",
        [("trigger.twap.duration_ms", "range")],
        False,
    ),
    "take_profit sell market child bps 10000": (
        _trigger(trigger_type="take_profit", trigger_price="110", max_slippage_bps=10000),
        "ERROR_CODE_MAX_SLIPPAGE_INVALID",
        "max_slippage_bps must be between 1 and 9999",
        [("trigger.take_profit.child.market_ioc.max_slippage_bps", "sell_below_10000")],
        False,
    ),
    # A modify's trailing stop names no create handler's rule.
    "modify trailing distance 0 names no field": (
        _modify(
            new_price=None, new_attached_risk={"trailing_stop": {"trailing_distance_ticks": 0}}
        ),
        "ERROR_CODE_TRAILING_DISTANCE_INVALID",
        "trailing_distance_ticks must be positive",
        [],
        False,
    ),
    "trigger modify slippage ticks and bps": (
        _modify_trigger(max_slippage_ticks=5, max_slippage_bps=5),
        "ERROR_CODE_SLIPPAGE_BOUNDS_CONFLICT",
        "set at most one of max_slippage_ticks or max_slippage_bps",
        [],
        False,
    ),
    "trigger modify negative bps keeps its code": (
        _modify_trigger(max_slippage_bps=-1),
        "ERROR_CODE_SLIPPAGE_BPS_INVALID",
        "max_slippage_bps must be between 0 and 2147483647",
        [("max_slippage_bps", "int32.gte")],
        False,
    ),
    # A trigger quantity or price finer than its scale.
    "trigger qty past the scale": (
        _trigger(qty="0.000000001"),
        "ERROR_CODE_QTY_STEP_SIZE",
        "qty supports at most 8 decimal places: 0.000000001",
        [("trigger.qty_scaled", "step_size")],
        True,
    ),
    "trigger price past the scale": (
        _trigger(trigger_price="90.0000000001"),
        "ERROR_CODE_PRICE_TICK_SIZE",
        "trigger_price supports at most 9 decimal places: 90.0000000001",
        [("trigger.stop_loss.trigger_price_ticks", "tick_size")],
        True,
    ),
    "trigger limit price past the scale": (
        _trigger(order_type="limit", limit_price="89.0000000001"),
        "ERROR_CODE_PRICE_TICK_SIZE",
        "limit_price supports at most 9 decimal places: 89.0000000001",
        [("trigger.stop_loss.child.limit_gtc.price_ticks", "tick_size")],
        True,
    ),
    "trailing activation past the scale": (
        _trailing("sell", activation_price="99.0000000001"),
        "ERROR_CODE_PRICE_TICK_SIZE",
        "activation_price supports at most 9 decimal places: 99.0000000001",
        [("trigger.trailing_stop.activation_price_ticks", "tick_size")],
        True,
    ),
    "ladder bound past the scale": (
        _trigger(
            trigger_type="ladder",
            trigger_price=None,
            ladder_price_min="90.0000000001",
            ladder_price_max="95",
            ladder_levels=2,
        ),
        "ERROR_CODE_PRICE_TICK_SIZE",
        "ladder_price_min supports at most 9 decimal places: 90.0000000001",
        [("trigger.ladder.range.price_min_ticks", "tick_size")],
        True,
    ),
    "pov limit past the scale": (
        _trigger(
            trigger_type="pov",
            trigger_price=None,
            limit_price="90.0000000001",
            pov_participation_rate_bps=500,
            pov_duration_ms=60000,
        ),
        "ERROR_CODE_PRICE_TICK_SIZE",
        "limit_price supports at most 9 decimal places: 90.0000000001",
        [("trigger.pov.limit_price_ticks", "tick_size")],
        True,
    ),
    "trigger modify price past the scale": (
        _modify_trigger(trigger_price="90.0000000001"),
        "ERROR_CODE_PRICE_TICK_SIZE",
        "trigger_price supports at most 9 decimal places: 90.0000000001",
        [("trigger_price_ticks", "tick_size")],
        True,
    ),
    "oco qty past the scale": (
        _oco(qty="0.000000001"),
        "ERROR_CODE_QTY_STEP_SIZE",
        "qty supports at most 8 decimal places: 0.000000001",
        [("oco.qty_scaled", "step_size")],
        True,
    ),
    # OCO.
    "oco side label": (
        _oco(side="hold"),
        "ERROR_CODE_INVALID_SIDE",
        "side must be buy or sell",
        [],
        False,
    ),
    "oco stp label": (
        _oco(self_trade_prevention_mode="never"),
        "ERROR_CODE_INVALID_STP_MODE",
        "self_trade_prevention_mode must be expire_taker, expire_maker, expire_both, or decrement",
        [],
        False,
    ),
    "oco stp decrement": (
        _oco(self_trade_prevention_mode="decrement"),
        "ERROR_CODE_STP_MODE_NOT_ALLOWED",
        "self_trade_prevention_mode of an OCO must be expire_taker, expire_maker or expire_both; "
        "decrement is not supported on an OCO",
        [],
        False,
    ),
    "oco leg without trigger_price": (
        _oco(take_profit={"order_type": "market"}),
        "ERROR_CODE_TRIGGER_PRICE_INVALID",
        "take_profit requires trigger_price",
        [("oco.take_profit.trigger_price_ticks", "int64.gt")],
        False,
    ),
    "oco leg mark source": (
        _oco(stop_loss={"trigger_price": "90", "trigger_price_source": "mark"}),
        "ERROR_CODE_TRIGGER_PRICE_SOURCE_UNSUPPORTED",
        "stop_loss.trigger_price_source mark is not supported on spot markets; use last or index",
        # MARK_PRICE is a defined value: the contract has no rule it breaks.
        [],
        False,
    ),
}

# A mistake only the contract's request validation names: the server answers
# ERROR_CODE_VALIDATION_ERROR with the refused field's path and rule. A create
# (and a preview, which shares its rules) and a batch create item carry the
# create handler's rule; every other request, request validation's own.
VALIDATION_ERROR = "ERROR_CODE_VALIDATION_ERROR"
GTD_LATER = (datetime.now(UTC) + timedelta(hours=1)).strftime("%Y-%m-%dT%H:%M:%SZ")
KEYLESS = "requires an OrderKey (OrderId or ClientOrderId)"
NO_PATCH = "new_price, new_qty, new_attached_risk, and/or clear_attached_risk"
OCO_LEGS = "oco requires take_profit and exactly one stop leg (stop_loss or trailing_stop)"
OCO_RULE = "risk_policy.oco_requires_tp_and_one_stop"
TP_ONLY_OCO = {"take_profit": {"trigger_price": "110"}, "oco": True}
TRAILING_MAX = "attached_risk.trailing_stop.limit_price must be positive"
RID_CHARS = "request_id contains invalid characters; allowed: A-Z a-z 0-9 . _ : / -"
RID_LENGTH = "request_id must be 1 to 64 characters"
NON_ZERO_TRIGGER = "trigger_id must be a non-zero ID, not 0"
# The same refusal of trg_1, the public ID of 0.
NON_ZERO_TRG = f"{NON_ZERO_TRIGGER} (trg_1)"
SIX_TYPES = ["stop_loss", "take_profit", "trailing_stop", "twap", "ladder", "pov"]


def _create_kwargs(**changes: Any) -> Callable[[], Any]:
    """orders.create's encoding of LIMIT's keywords with ``changes``, exactly:
    None removes a field."""
    data = {name: value for name, value in {**LIMIT, **changes}.items() if value is not None}
    return lambda: order_intent_from_request(
        normalize_create_order_request(data), quantity_scale=8, quote_quantity_scale=6
    )


def _batch_create(*items: dict[str, Any], request_id: str | None = None) -> Callable[[], Any]:
    return lambda: batch_create_orders_to_proto(
        items=list(items), item_scales=[(8, 6)] * len(items), request_id=request_id
    )


def _replace_items(*items: dict[str, Any], **options: Any) -> Callable[[], Any]:
    args: dict[str, Any] = {"symbol": "BTC-USDT", "symbol_id": 1, "quantity_scale": 8, **options}
    return lambda: batch_replace_orders_to_proto(items=list(items), **args)


VALIDATION_ROWS: dict[str, Row] = {
    # orders.create, preview and batch create: the create handler's rules.
    "create without symbol or symbol_id": (
        _limit(symbol=None, symbol_id=None),
        "ERROR_CODE_SYMBOL_REQUIRED",
        "orders.create requires symbol or symbol_id",
        [("order.symbol_id", "required")],
        False,
    ),
    "create symbol_id 0": (
        _limit(symbol=None, symbol_id=0),
        "ERROR_CODE_SYMBOL_REQUIRED",
        "orders.create requires a resolved symbol_id; pass symbol_id or wait for catalogs",
        [("order.symbol_id", "required")],
        False,
    ),
    "create symbol not resolved stays uncoded": (
        _limit(symbol_id=None),
        None,
        "orders.create requires a resolved symbol_id; pass symbol_id or wait for catalogs",
        [],
        False,
    ),
    "create without a size": (
        _limit(qty=None),
        VALIDATION_ERROR,
        "orders.create requires exactly one of qty, max_quote_debit or quote_proceeds",
        [("order.sizing", "required")],
        False,
    ),
    "create with two sizes stays uncoded": (
        _limit(max_quote_debit="5"),
        None,
        "orders.create requires exactly one of qty, max_quote_debit or quote_proceeds",
        [],
        False,
    ),
    "max_quote_debit on a sell": (
        _market(side="sell", max_quote_debit="5"),
        VALIDATION_ERROR,
        "max_quote_debit is only valid for buy market or limit IOC orders",
        [("order.max_quote_debit_scaled", "buy_only")],
        False,
    ),
    "max_quote_debit on a GTC sell names the side first": (
        _limit(side="sell", qty=None, max_quote_debit="5"),
        VALIDATION_ERROR,
        "max_quote_debit is only valid for buy market or limit IOC orders",
        [("order.max_quote_debit_scaled", "buy_only")],
        False,
    ),
    "max_quote_debit on a GTC buy": (
        _limit(qty=None, max_quote_debit="5"),
        VALIDATION_ERROR,
        "max_quote_debit is only valid for buy market or limit IOC orders",
        [("order.max_quote_debit_scaled", "ioc_only")],
        False,
    ),
    "quote_proceeds on a buy": (
        _market(quote_proceeds="5"),
        VALIDATION_ERROR,
        "quote_proceeds is only valid for sell market or limit IOC orders",
        [("order.quote_proceeds_scaled", "sell_only")],
        False,
    ),
    "quote_proceeds on a GTC sell": (
        _limit(side="sell", qty=None, quote_proceeds="5"),
        VALIDATION_ERROR,
        "quote_proceeds is only valid for sell market or limit IOC orders",
        [("order.quote_proceeds_scaled", "ioc_only")],
        False,
    ),
    "display_qty negative": (
        _limit(display_qty=Decimal("-1")),
        VALIDATION_ERROR,
        "display_qty must be non-negative",
        [("order.limit_gtc.display_qty_scaled", "non_negative")],
        False,
    ),
    "display_qty negative on GTD": (
        _limit(tif="gtd", expires_at=GTD_LATER, display_qty=Decimal("-0.5")),
        VALIDATION_ERROR,
        "display_qty must be non-negative",
        [("order.limit_gtd.display_qty_scaled", "non_negative")],
        False,
    ),
    "display_qty 0 stays uncoded": (
        # Zero places a plain order: the server takes it, the SDK refuses it.
        _limit(display_qty="0"),
        None,
        "display_qty must be positive",
        [],
        False,
    ),
    "oco without a stop leg": (
        _limit(attached_risk=TP_ONLY_OCO),
        VALIDATION_ERROR,
        OCO_LEGS,
        [("order.attached_risk.oco", "oco_legs")],
        False,
    ),
    "create without order_type": (
        _create_kwargs(order_type=None),
        VALIDATION_ERROR,
        "Invalid orders.create request: order_type",
        [("order.execution", "required")],
        False,
    ),
    "create order_type not a string stays uncoded": (
        _create_kwargs(order_type=1),
        None,
        "Invalid orders.create request: order_type",
        [],
        False,
    ),
    "create without side": (
        # The create handler answers a side it cannot read with INVALID_SIDE.
        _create_kwargs(side=None),
        "ERROR_CODE_INVALID_SIDE",
        "Invalid orders.create request: side",
        [("order.side", "required")],
        False,
    ),
    "create fee_asset label": (
        # The create handler answers an undefined fee asset with INVALID_FEE_ASSET
        # (a trigger with FEE_ASSET_INVALID).
        _limit(fee_asset="eth"),
        "ERROR_CODE_INVALID_FEE_ASSET",
        "fee_asset must be quote or base",
        [("order.fee_asset", "defined")],
        False,
    ),
    "batch_create without items": (
        _batch_create(),
        VALIDATION_ERROR,
        "batch_create requires at least one item",
        [("items", "min_items")],
        False,
    ),
    "batch_create request_id character": (
        _batch_create(LIMIT, request_id="a b"),
        VALIDATION_ERROR,
        RID_CHARS,
        [("request_id", "format")],
        False,
    ),
    "batch_create request_id empty": (
        _batch_create(LIMIT, request_id=""),
        VALIDATION_ERROR,
        RID_LENGTH,
        [("request_id", "format")],
        False,
    ),
    # orders.modify and batch replace: request validation's rules.
    "modify without a patch": (
        _modify(new_price=None),
        VALIDATION_ERROR,
        f"modify requires {NO_PATCH}",
        [("", "modify_order.patch_required")],
        False,
    ),
    "modify new_price 0": (
        _modify(new_price="0"),
        VALIDATION_ERROR,
        "new_price must be positive; leave it None to keep the order's price",
        [("new_price_ticks", "int64.gt")],
        False,
    ),
    "modify new_price negative": (
        _modify(new_price=Decimal("-1")),
        VALIDATION_ERROR,
        "new_price must be positive; leave it None to keep the order's price",
        [("new_price_ticks", "int64.gt")],
        False,
    ),
    "modify new_qty 0": (
        _modify(new_price=None, new_qty="0"),
        VALIDATION_ERROR,
        "new_qty must be positive; leave it None to keep the order's quantity",
        [("new_qty_scaled", "int64.gt")],
        False,
    ),
    "modify without a key": (
        _modify(key=None),
        VALIDATION_ERROR,
        f"modify {KEYLESS}",
        [("key", "required")],
        False,
    ),
    "modify key not an OrderKey stays uncoded": (
        _modify(key="cid-1"),
        None,
        f"modify {KEYLESS}",
        [],
        False,
    ),
    "modify symbol_id 0": (
        _modify(symbol_id=0),
        VALIDATION_ERROR,
        "modify requires a resolved symbol_id",
        [("symbol_id", "uint32.gt")],
        False,
    ),
    "modify oco without a stop leg": (
        _modify(new_attached_risk=TP_ONLY_OCO),
        VALIDATION_ERROR,
        OCO_LEGS,
        [("new_attached_risk", OCO_RULE)],
        False,
    ),
    "modify trailing maximum negative": (
        _modify(
            new_attached_risk={
                "trailing_stop": {"trailing_distance_bps": 100, "limit_price": Decimal("-1")}
            }
        ),
        "ERROR_CODE_BAD_PRICE",
        TRAILING_MAX,
        [("new_attached_risk.trailing_stop.limit_price_ticks", "positive")],
        False,
    ),
    "modify request_id empty": (
        _modify(request_id=""),
        VALIDATION_ERROR,
        RID_LENGTH,
        [("request_id", "string.min_len")],
        False,
    ),
    "modify request_id 65 characters": (
        _modify(request_id="a" * 65),
        VALIDATION_ERROR,
        RID_LENGTH,
        [("request_id", "string.max_len")],
        False,
    ),
    "modify request_id character": (
        _modify(request_id="a b"),
        VALIDATION_ERROR,
        RID_CHARS,
        [("request_id", "string.pattern")],
        False,
    ),
    "modify request_id not a string stays uncoded": (
        _modify(request_id=5),
        None,
        "request_id must be a string",
        [],
        False,
    ),
    "batch_replace item without a patch": (
        _replace({"new_price": None}),
        VALIDATION_ERROR,
        f"each batch item requires {NO_PATCH}",
        [("items[0]", "batch_replace_item.patch_required")],
        False,
    ),
    "batch_replace item new_price 0": (
        _replace({"new_price": "0"}),
        VALIDATION_ERROR,
        "new_price must be positive; leave it None to keep the order's price",
        [("items[0].new_price_ticks", "int64.gt")],
        False,
    ),
    "batch_replace item new_qty 0": (
        _replace({"new_price": None, "new_qty": "0"}),
        VALIDATION_ERROR,
        "new_qty must be positive; leave it None to keep the order's quantity",
        [("items[0].new_qty_scaled", "int64.gt")],
        False,
    ),
    "batch_replace item without a key": (
        _replace({"key": None}),
        VALIDATION_ERROR,
        f"each batch replace item {KEYLESS}",
        [("items[0].key", "required")],
        False,
    ),
    "batch_replace item oco without a stop leg": (
        _replace({"new_attached_risk": TP_ONLY_OCO}),
        VALIDATION_ERROR,
        f"{OCO_LEGS}",
        [("items[0].new_attached_risk", OCO_RULE)],
        False,
    ),
    "batch_replace symbol_id 0": (
        _replace_items({"key": ClientOrderId("a"), "new_price": "1"}, symbol_id=0),
        VALIDATION_ERROR,
        "batch_replace requires a resolved symbol_id",
        [("symbol_id", "uint32.gt")],
        False,
    ),
    "batch_replace without items": (
        _replace_items(),
        VALIDATION_ERROR,
        "batch_replace requires at least one item",
        [("items", "repeated.min_items")],
        False,
    ),
    "batch_replace repeated target": (
        _replace_items(
            {"key": ClientOrderId("a"), "new_price": "1"},
            {"key": OrderId(5), "new_price": "1"},
            {"key": ClientOrderId("a"), "new_price": "2"},
        ),
        VALIDATION_ERROR,
        "items[2] repeats the order key of items[0]; batch_replace targets must be distinct",
        [("", "batch_replace_orders.unique_targets")],
        False,
    ),
    "batch_replace request_id character": (
        _replace_items({"key": ClientOrderId("a"), "new_price": "1"}, request_id="a b"),
        VALIDATION_ERROR,
        RID_CHARS,
        [("request_id", "string.pattern")],
        False,
    ),
    # Cancels.
    "cancel without a key": (
        lambda: call(pure_rules._cancel_order, None, 1),
        VALIDATION_ERROR,
        f"cancel {KEYLESS}",
        [("", "cancel_order.key_required")],
        False,
    ),
    "batch_cancel without items": (
        lambda: batch_cancel_orders_to_proto(items=[]),
        VALIDATION_ERROR,
        "batch_cancel requires at least one item",
        [("items", "repeated.min_items")],
        False,
    ),
    "batch_cancel item without a key": (
        lambda: batch_cancel_orders_to_proto(items=[{"key": ClientOrderId("a")}, {}]),
        VALIDATION_ERROR,
        f"each batch cancel item {KEYLESS}",
        [("items[1]", "batch_cancel_item.key_required")],
        False,
    ),
    "batch_cancel request_id empty": (
        lambda: batch_cancel_orders_to_proto(items=[{"key": ClientOrderId("a")}], request_id=""),
        VALIDATION_ERROR,
        RID_LENGTH,
        [("request_id", "string.min_len")],
        False,
    ),
    "cancel_all symbol_ids 0": (
        lambda: cancel_all_orders_to_proto(symbol_ids=[1, 1, 0]),
        VALIDATION_ERROR,
        "cancel_all symbol_ids must be positive",
        [("symbol_ids[1]", "uint32.gt")],
        False,
    ),
    "orders.cancel_all symbol_ids 0": (
        lambda: resolve_cancel_all_symbol_ids(
            _catalogs(), symbol_ids=[1, 0], label="orders.cancel_all"
        ),
        VALIDATION_ERROR,
        "orders.cancel_all symbol_ids must be positive",
        [("symbol_ids[1]", "uint32.gt")],
        False,
    ),
    "cancel_all request_id character": (
        lambda: cancel_all_orders_to_proto(request_id="a b"),
        VALIDATION_ERROR,
        RID_CHARS,
        [("request_id", "string.pattern")],
        False,
    ),
    "cancel_all_after request_id 65 characters": (
        lambda: cancel_all_after_to_proto(timeout_sec=0, request_id="a" * 65),
        VALIDATION_ERROR,
        RID_LENGTH,
        [("request_id", "string.max_len")],
        False,
    ),
    # Triggers: request validation's rules.
    "trigger symbol_id 0": (
        _trigger(symbol_id=0),
        VALIDATION_ERROR,
        "create trigger requires a resolved symbol_id",
        [("trigger.symbol_id", "uint32.gt")],
        False,
    ),
    "oco symbol_id 0": (
        _oco(symbol_id=0),
        VALIDATION_ERROR,
        "create OCO requires a resolved symbol_id",
        [("oco.symbol_id", "uint32.gt")],
        False,
    ),
    "trigger modify trigger_id 0": (
        lambda: modify_trigger_to_proto(trigger_id=0, trigger_price="5"),
        VALIDATION_ERROR,
        NON_ZERO_TRIGGER,
        [("trigger_id", "fixed64.gt")],
        False,
    ),
    "trigger modify trigger_id 'trg_1'": (
        # "trg_1" is the public form of 0.
        lambda: modify_trigger_to_proto(trigger_id="trg_1", trigger_price="5"),
        VALIDATION_ERROR,
        NON_ZERO_TRG,
        [("trigger_id", "fixed64.gt")],
        False,
    ),
    "trigger cancel trigger_id 0": (
        lambda: call(pure_rules._cancel_trigger, 0),
        VALIDATION_ERROR,
        NON_ZERO_TRIGGER,
        [("trigger_id", "fixed64.gt")],
        False,
    ),
    "triggers batch_cancel without IDs": (
        lambda: batch_cancel_triggers_to_proto(trigger_ids=[]),
        VALIDATION_ERROR,
        "batch_cancel requires at least one trigger ID",
        [("trigger_ids", "repeated.min_items")],
        False,
    ),
    "triggers batch_cancel ID 0": (
        lambda: batch_cancel_triggers_to_proto(trigger_ids=[1, 0]),
        VALIDATION_ERROR,
        "trigger_ids[1] must be a non-zero ID, not 0",
        [("trigger_ids[1]", "fixed64.gt")],
        False,
    ),
    "triggers batch_cancel repeated ID": (
        lambda: batch_cancel_triggers_to_proto(trigger_ids=[5, 5]),
        VALIDATION_ERROR,
        "trigger_ids[1] repeats trigger ID 5; trigger IDs must be distinct",
        [("trigger_ids", "repeated.unique")],
        False,
    ),
    "triggers batch_cancel request_id empty": (
        lambda: batch_cancel_triggers_to_proto(trigger_ids=[5], request_id=""),
        VALIDATION_ERROR,
        RID_LENGTH,
        [("request_id", "string.min_len")],
        False,
    ),
    "triggers.cancel_all symbol_ids 0": (
        lambda: cancel_all_triggers_to_proto(symbol_ids=[2, 0]),
        VALIDATION_ERROR,
        "triggers.cancel_all symbol_ids must be positive",
        [("symbol_ids[1]", "uint32.gt")],
        False,
    ),
    "triggers.cancel_all six trigger types": (
        lambda: cancel_all_triggers_to_proto(trigger_types=SIX_TYPES),
        VALIDATION_ERROR,
        "trigger_types takes at most 5 distinct types",
        [("trigger_types", "repeated.max_items")],
        False,
    ),
    "triggers.cancel_all request_id character": (
        lambda: cancel_all_triggers_to_proto(request_id="a b"),
        VALIDATION_ERROR,
        RID_CHARS,
        [("request_id", "string.pattern")],
        False,
    ),
}


# Two mistakes in one request: the first in the server's order is refused,
# with its own code. A request request validation checks (all but a create)
# is refused for its first violation: the request's own rules, its oneofs,
# then its fields in declaration order, a field's code applying only when it
# is first; then the handler's checks. A create is refused in its handler's
# order. A batch: too large first, then the envelope (symbol_id, request_id),
# then the items, and an empty batch where the server checks it. A mistake
# that has no wire form (a label naming nothing, a digit past the tick) is
# refused, with its code, where the SDK reads it.
BAD_ID = "bad id!"
BAD_ID_CHARS = f"client_order_id contains invalid characters; {CID_ALLOWED}"
BAD_RID_CHARS = RID_CHARS
FIRST_OF_TWO: dict[str, Row] = {
    # orders.create: the create handler's order
    "create: symbol_id 0 before qty 0": (
        _limit(symbol=None, symbol_id=0, qty="0"),
        "ERROR_CODE_SYMBOL_REQUIRED",
        "orders.create requires a resolved symbol_id; pass symbol_id or wait for catalogs",
        [("order.symbol_id", "required")],
        False,
    ),
    "create: max_quote_debit 0 on a sell is BAD_QTY before buy_only": (
        _market(side="sell", max_quote_debit="0"),
        "ERROR_CODE_BAD_QTY",
        "max_quote_debit must be positive",
        [("order.max_quote_debit_scaled", "positive")],
        False,
    ),
    "create: no size before price 0": (
        _limit(qty=None, price="0"),
        VALIDATION_ERROR,
        "orders.create requires exactly one of qty, max_quote_debit or quote_proceeds",
        [("order.sizing", "required")],
        False,
    ),
    "create: a bad client_order_id's precise code over buy_only": (
        # buy_only answers only when no later field's rule has a precise code.
        _market(side="sell", max_quote_debit="5", client_order_id=BAD_ID),
        "ERROR_CODE_INVALID_CLIENT_ORDER_ID",
        BAD_ID_CHARS,
        [("order.client_order_id", "format")],
        False,
    ),
    "create: price 0 before a negative display_qty": (
        # The API only falls back to the display: the price's precise code answers.
        _limit(price="0", display_qty=Decimal("-1")),
        "ERROR_CODE_BAD_PRICE",
        "price must be positive",
        [("order.limit_gtc.price_ticks", "positive")],
        False,
    ),
    "create: a GTD expiry outside its window before ioc_only": (
        _limit(qty=None, max_quote_debit="5", tif="gtd", expires_at="2099-01-01T00:00:00Z"),
        "ERROR_CODE_INVALID_TIME_IN_FORCE",
        "expires_at must be between 1 second and 30 days after validation",
        [("order.limit_gtd.expire_at", "range")],
        False,
    ),
    "create: a GTD expiry outside its window before price 0": (
        _limit(price="0", tif="gtd", expires_at="2099-01-01T00:00:00Z"),
        "ERROR_CODE_INVALID_TIME_IN_FORCE",
        "expires_at must be between 1 second and 30 days after validation",
        [("order.limit_gtd.expire_at", "range")],
        False,
    ),
    "create: ioc_only before price 0": (
        _limit(qty=None, max_quote_debit="5", price="0"),
        VALIDATION_ERROR,
        "max_quote_debit is only valid for buy market or limit IOC orders",
        [("order.max_quote_debit_scaled", "ioc_only")],
        False,
    ),
    "create: an STP label's precise code over sell_only": (
        _market(side="buy", qty=None, quote_proceeds="5", self_trade_prevention_mode="cancel"),
        "ERROR_CODE_INVALID_STP_MODE",
        "self_trade_prevention_mode must be expire_taker, expire_maker, expire_both, or decrement",
        [("order.self_trade_prevention_mode", "defined")],
        False,
    ),
    # A trailing stop's fields in their order: the activation price, the
    # source, then the limit price.
    "create: a trailing activation price before its source": (
        _limit(
            attached_risk={
                "trailing_stop": {
                    "trailing_distance_bps": 50,
                    "trigger_price_source": "nowhere",
                    "activation_price": "-1",
                }
            }
        ),
        "ERROR_CODE_TRIGGER_ACTIVATION_PRICE_INVALID",
        "attached_risk.trailing_stop.activation_price must be non-negative",
        [("order.attached_risk.trailing_stop.activation_price_ticks", "non_negative")],
        False,
    ),
    "create: a trailing source before its limit price": (
        _limit(
            attached_risk={
                "trailing_stop": {
                    "trailing_distance_bps": 50,
                    "trigger_price_source": "nowhere",
                    "limit_price": "0",
                }
            }
        ),
        "ERROR_CODE_TRIGGER_PRICE_SOURCE_UNSUPPORTED",
        "attached_risk.trailing_stop.trigger_price_source must be last or index",
        [("order.attached_risk.trailing_stop.trigger_price_source", "defined_only")],
        False,
    ),
    "create: a leg without trigger_price before the oco shape": (
        # oco, the policy's last field, answers after its legs.
        _limit(attached_risk={"take_profit": {"order_type": "market"}, "oco": True}),
        "ERROR_CODE_TRIGGER_PRICE_INVALID",
        "take_profit requires trigger_price",
        [("order.attached_risk.take_profit.trigger_price_ticks", "positive")],
        False,
    ),
    "create: a side label, with no wire form, where it is read": (
        _limit(side="hold", qty="0"),
        "ERROR_CODE_INVALID_SIDE",
        "side must be 'buy' or 'sell'",
        [("order.side", "defined")],
        False,
    ),
    # orders.batch_create
    "batch_create: too large before the request_id": (
        lambda: batch_create_orders_to_proto(items=[LIMIT] * 21, request_id=BAD_ID),
        "ERROR_CODE_BATCH_TOO_LARGE",
        "batch_create accepts at most 20 items; received 21",
        [("items", "max_items")],
        False,
    ),
    "batch_create: the request_id before an item's qty 0": (
        _batch_create({**LIMIT, "qty": "0"}, request_id=BAD_ID),
        VALIDATION_ERROR,
        BAD_RID_CHARS,
        [("request_id", "format")],
        False,
    ),
    "batch_create: the request_id before an empty batch": (
        _batch_create(request_id=BAD_ID),
        VALIDATION_ERROR,
        BAD_RID_CHARS,
        [("request_id", "format")],
        False,
    ),
    # orders.batch_cancel
    "batch_cancel: too large before the request_id": (
        lambda: batch_cancel_orders_to_proto(
            items=[{"key": ClientOrderId("a")}] * 51, request_id=BAD_ID
        ),
        "ERROR_CODE_BATCH_TOO_LARGE",
        "batch_cancel accepts at most 50 items; received 51",
        [("items", "max_items")],
        False,
    ),
    "batch_cancel: the request_id before an item's key": (
        lambda: batch_cancel_orders_to_proto(
            items=[{"key": ClientOrderId(BAD_ID)}], request_id=BAD_ID
        ),
        VALIDATION_ERROR,
        BAD_RID_CHARS,
        [("request_id", "string.pattern")],
        False,
    ),
    "batch_cancel: the request_id before an empty batch": (
        lambda: batch_cancel_orders_to_proto(items=[], request_id=""),
        VALIDATION_ERROR,
        RID_LENGTH,
        [("request_id", "string.min_len")],
        False,
    ),
    # orders.batch_replace
    "batch_replace: an item's patch before its key": (
        _replace({"key": None, "new_price": None}),
        VALIDATION_ERROR,
        f"each batch item requires {NO_PATCH}",
        [("items[0]", "batch_replace_item.patch_required")],
        False,
    ),
    "batch_replace: the request_id before an item's key": (
        _replace_items({"key": ClientOrderId(BAD_ID), "new_price": "1"}, request_id=BAD_ID),
        VALIDATION_ERROR,
        BAD_RID_CHARS,
        [("request_id", "string.pattern")],
        False,
    ),
    "batch_replace: symbol_id 0 before the request_id": (
        _replace_items({"key": ClientOrderId("a"), "new_price": "1"}, symbol_id=0, request_id=""),
        VALIDATION_ERROR,
        "batch_replace requires a resolved symbol_id",
        [("symbol_id", "uint32.gt")],
        False,
    ),
    "batch_replace: a repeated target before symbol_id 0": (
        _replace_items(
            {"key": ClientOrderId("a"), "new_price": "1"},
            {"key": ClientOrderId("a"), "new_price": "2"},
            symbol_id=0,
        ),
        VALIDATION_ERROR,
        "items[1] repeats the order key of items[0]; batch_replace targets must be distinct",
        [("", "batch_replace_orders.unique_targets")],
        False,
    ),
    "batch_replace: the request_id before an empty batch": (
        _replace_items(request_id=BAD_ID),
        VALIDATION_ERROR,
        BAD_RID_CHARS,
        [("request_id", "string.pattern")],
        False,
    ),
    "batch_replace: an item's new_price 0 before its new_client_order_id": (
        _replace({"new_price": "0", "new_client_order_id": BAD_ID}),
        VALIDATION_ERROR,
        "new_price must be positive; leave it None to keep the order's price",
        [("items[0].new_price_ticks", "int64.gt")],
        False,
    ),
    # orders.modify
    "modify: no patch before the key's format": (
        _modify(key=ClientOrderId(BAD_ID), new_price=None),
        VALIDATION_ERROR,
        f"modify requires {NO_PATCH}",
        [("", "modify_order.patch_required")],
        False,
    ),
    "modify: no patch before no key": (
        _modify(key=None, new_price=None),
        VALIDATION_ERROR,
        f"modify requires {NO_PATCH}",
        [("", "modify_order.patch_required")],
        False,
    ),
    "modify: the key's format before the request_id": (
        _modify(key=ClientOrderId(BAD_ID), request_id=BAD_ID),
        "ERROR_CODE_INVALID_CLIENT_ORDER_ID",
        BAD_ID_CHARS,
        [("client_order_id", "string.pattern")],
        False,
    ),
    "modify: an OrderId of 0 before the request_id": (
        _modify(key=OrderId(0), request_id=BAD_ID),
        "ERROR_CODE_INVALID_ORDER_ID",
        "order_id must be a non-zero ID, not 0",
        [],
        False,
    ),
    "modify: no key before the request_id": (
        _modify(key=None, request_id=BAD_ID),
        VALIDATION_ERROR,
        f"modify {KEYLESS}",
        [("key", "required")],
        False,
    ),
    "modify: the request_id before new_price 0": (
        _modify(request_id="", new_price="0"),
        VALIDATION_ERROR,
        RID_LENGTH,
        [("request_id", "string.min_len")],
        False,
    ),
    "modify: new_price 0 before new_client_order_id": (
        _modify(new_price="0", new_client_order_id=BAD_ID),
        VALIDATION_ERROR,
        "new_price must be positive; leave it None to keep the order's price",
        [("new_price_ticks", "int64.gt")],
        False,
    ),
    "modify: new_price 0 before symbol_id 0": (
        _modify(symbol_id=0, new_price="0"),
        VALIDATION_ERROR,
        "new_price must be positive; leave it None to keep the order's price",
        [("new_price_ticks", "int64.gt")],
        False,
    ),
    "modify: the oco shape before new_client_order_id": (
        _modify(new_attached_risk=TP_ONLY_OCO, new_client_order_id=BAD_ID),
        VALIDATION_ERROR,
        OCO_LEGS,
        [("new_attached_risk", OCO_RULE)],
        False,
    ),
    "modify: the request_id before new_price past the tick": (
        _modify(request_id=BAD_ID, new_price="0.0000000001", key=ClientOrderId("cid-1")),
        VALIDATION_ERROR,
        BAD_RID_CHARS,
        [("request_id", "string.pattern")],
        False,
    ),
    # Cancel-all and cancel-all-after
    "cancel_all: the scope's size before the request_id": (
        lambda: cancel_all_orders_to_proto(symbol_ids=list(range(1, 102)), request_id=BAD_ID),
        "ERROR_CODE_CANCEL_SCOPE_TOO_LARGE",
        "cancel_all accepts at most 100 symbol_ids",
        [("symbol_ids", "repeated.max_items")],
        False,
    ),
    "cancel_all: a pair ID of 0 before the request_id": (
        lambda: cancel_all_orders_to_proto(symbol_ids=[0], request_id=BAD_ID),
        VALIDATION_ERROR,
        "cancel_all symbol_ids must be positive",
        [("symbol_ids[0]", "uint32.gt")],
        False,
    ),
    "orders.cancel_all: the scope's size before a pair ID of 0": (
        lambda: resolve_cancel_all_symbol_ids(
            _catalogs(), symbol_ids=[0, *range(1, 101)], label="orders.cancel_all"
        ),
        "ERROR_CODE_CANCEL_SCOPE_TOO_LARGE",
        "orders.cancel_all accepts at most 100 symbol_ids",
        [("symbol_ids", "repeated.max_items")],
        False,
    ),
    "cancel_all_after: the timeout before the request_id": (
        lambda: cancel_all_after_to_proto(timeout_sec=5, request_id=BAD_ID),
        "ERROR_CODE_CANCEL_ALL_AFTER_TIMEOUT_INVALID",
        "cancel_all_after timeout_sec must be 0 or between 10 and 120; received 5",
        [("timeout_sec", "cancel_all_after.timeout_range")],
        False,
    ),
    "triggers.cancel_all: the scope's size before the request_id": (
        lambda: cancel_all_triggers_to_proto(symbol_ids=list(range(1, 102)), request_id=BAD_ID),
        "ERROR_CODE_CANCEL_SCOPE_TOO_LARGE",
        "triggers.cancel_all accepts at most 100 pairs",
        [("symbol_ids", "repeated.max_items")],
        False,
    ),
    "triggers.cancel_all: a pair ID of 0 before the request_id": (
        lambda: cancel_all_triggers_to_proto(symbol_ids=[0], request_id=BAD_ID),
        VALIDATION_ERROR,
        "triggers.cancel_all symbol_ids must be positive",
        [("symbol_ids[0]", "uint32.gt")],
        False,
    ),
    "triggers.cancel_all: the request_id before a trigger type label": (
        lambda: cancel_all_triggers_to_proto(trigger_types=["stop"], request_id=BAD_ID),
        VALIDATION_ERROR,
        BAD_RID_CHARS,
        [("request_id", "string.pattern")],
        False,
    ),
    "triggers.cancel_all: the request_id before the handler's sub-account of 0": (
        lambda: cancel_all_triggers_to_proto(sub_account_id=0, request_id=BAD_ID),
        VALIDATION_ERROR,
        BAD_RID_CHARS,
        [("request_id", "string.pattern")],
        False,
    ),
    "modify: new_price 0 before the handler's sub-account of 0": (
        _modify(sub_account_id=0, new_price="0"),
        VALIDATION_ERROR,
        "new_price must be positive; leave it None to keep the order's price",
        [("new_price_ticks", "int64.gt")],
        False,
    ),
    "modify: a sub-account of 0 alone keeps its refusal": (
        _modify(sub_account_id=0),
        None,
        "sub_account_id must be a non-zero ID, not 0",
        [],
        False,
    ),
    "batch_cancel: an item's key before the handler's sub-account of 0": (
        lambda: batch_cancel_orders_to_proto(items=[{}], sub_account_id=0),
        VALIDATION_ERROR,
        f"each batch cancel item {KEYLESS}",
        [("items[0]", "batch_cancel_item.key_required")],
        False,
    ),
    "batch_create: the request_id before the handler's sub-account of 0": (
        lambda: batch_create_orders_to_proto(
            items=[LIMIT], quantity_scale=8, sub_account_id=0, request_id=BAD_ID
        ),
        VALIDATION_ERROR,
        BAD_RID_CHARS,
        [("request_id", "format")],
        False,
    ),
    "triggers.cancel_all: the request_id before six trigger types": (
        lambda: cancel_all_triggers_to_proto(trigger_types=SIX_TYPES, request_id=BAD_ID),
        VALIDATION_ERROR,
        BAD_RID_CHARS,
        [("request_id", "string.pattern")],
        False,
    ),
    # triggers.batch_cancel
    "triggers batch_cancel: too large before the request_id": (
        lambda: batch_cancel_triggers_to_proto(trigger_ids=list(range(2, 53)), request_id=""),
        "ERROR_CODE_BATCH_TOO_LARGE",
        "batch_cancel accepts at most 50 trigger IDs; received 51",
        [("trigger_ids", "max_items")],
        False,
    ),
    "triggers batch_cancel: the request_id before the handler's sub-account of 0": (
        lambda: batch_cancel_triggers_to_proto(trigger_ids=[5], sub_account_id=0, request_id=""),
        VALIDATION_ERROR,
        RID_LENGTH,
        [("request_id", "string.min_len")],
        False,
    ),
    "triggers batch_cancel: the request_id before an ID of 0": (
        lambda: batch_cancel_triggers_to_proto(trigger_ids=[0], request_id=""),
        VALIDATION_ERROR,
        RID_LENGTH,
        [("request_id", "string.min_len")],
        False,
    ),
    "triggers batch_cancel: the request_id before no IDs": (
        lambda: batch_cancel_triggers_to_proto(trigger_ids=[], request_id=""),
        VALIDATION_ERROR,
        RID_LENGTH,
        [("request_id", "string.min_len")],
        False,
    ),
    "triggers batch_cancel: a repeat before an ID of 0": (
        lambda: batch_cancel_triggers_to_proto(trigger_ids=[5, 0, 5]),
        VALIDATION_ERROR,
        "trigger_ids[2] repeats trigger ID 5; trigger IDs must be distinct",
        [("trigger_ids", "repeated.unique")],
        False,
    ),
    # Triggers: create, OCO, modify
    "trigger: a TWAP's duration, the server's shape check, before symbol_id 0": (
        _trigger(
            symbol_id=0,
            trigger_type="twap",
            trigger_price=None,
            twap_duration_ms=999,
            twap_slice_interval_ms=100,
        ),
        "ERROR_CODE_TWAP_DURATION_INVALID",
        "twap_duration_ms 999 is outside 1000..9223372036854775807",
        [("trigger.twap.duration_ms", "range")],
        False,
    ),
    "trigger: a POV's fee asset, the server's shape check, before symbol_id 0": (
        _trigger(
            symbol_id=0,
            trigger_type="pov",
            trigger_price=None,
            fee_asset="base",
            limit_price="90",
            pov_participation_rate_bps=1000,
            pov_duration_ms=60000,
        ),
        "ERROR_CODE_FEE_ASSET_NOT_ALLOWED",
        "a sell trigger must use fee_asset=quote",
        [("trigger.fee_asset", "sell_quote_only")],
        False,
    ),
    "trigger: symbol_id 0 before a stop-loss's fee asset": (
        _trigger(symbol_id=0, fee_asset="base"),
        VALIDATION_ERROR,
        "create trigger requires a resolved symbol_id",
        [("trigger.symbol_id", "uint32.gt")],
        False,
    ),
    "trigger: symbol_id 0 before qty 0": (
        _trigger(symbol_id=0, qty="0"),
        VALIDATION_ERROR,
        "create trigger requires a resolved symbol_id",
        [("trigger.symbol_id", "uint32.gt")],
        False,
    ),
    # Request validation answers the first precise code of the fields it
    # validates: a zero ID's rule answers VALIDATION_ERROR.
    "oco: qty 0's own code over symbol_id 0": (
        _oco(symbol_id=0, qty="0"),
        "ERROR_CODE_TRIGGER_QTY_INVALID",
        "qty must be positive",
        [("oco.qty_scaled", "int64.gt")],
        False,
    ),
    "trigger modify: trigger_price 0's own code over trigger_id 0": (
        lambda: modify_trigger_to_proto(trigger_id=0, trigger_price="0"),
        "ERROR_CODE_TRIGGER_PRICE_INVALID",
        "trigger_price must be positive",
        [("trigger_price_ticks", "int64.gt")],
        False,
    ),
    "trigger modify: trigger_id 0 before the handler's empty patch": (
        lambda: modify_trigger_to_proto(trigger_id=0),
        VALIDATION_ERROR,
        NON_ZERO_TRIGGER,
        [("trigger_id", "fixed64.gt")],
        False,
    ),
}


SUB_ZERO = "sub_account_id must be a non-zero ID, not 0"

# Review follow-ups: a sub-account of 0 is the handler's first check, so it
# comes after request validation and before every other handler check; the
# create handler's missing fields, in its order; a batch's raw keys.
REVIEW_ROWS: dict[str, Row] = {
    # A handler check comes after the handler's sub-account of 0.
    "trigger modify: a sub-account of 0 before the empty patch": (
        lambda: modify_trigger_to_proto(trigger_id=5, sub_account_id=0),
        None,
        SUB_ZERO,
        [],
        False,
    ),
    "trigger modify: trigger_price 0 before a sub-account of 0": (
        lambda: modify_trigger_to_proto(trigger_id=5, trigger_price="0", sub_account_id=0),
        "ERROR_CODE_TRIGGER_PRICE_INVALID",
        "trigger_price must be positive",
        [("trigger_price_ticks", "int64.gt")],
        False,
    ),
    "trigger: a sub-account of 0 before a sell stop's base fee": (
        _trigger(fee_asset="base", sub_account_id=0),
        None,
        SUB_ZERO,
        [],
        False,
    ),
    "trigger: a POV's base fee, the shape check, before a sub-account of 0": (
        _trigger(
            trigger_type="pov",
            trigger_price=None,
            fee_asset="base",
            limit_price="90",
            pov_participation_rate_bps=1000,
            pov_duration_ms=60000,
            sub_account_id=0,
        ),
        "ERROR_CODE_FEE_ASSET_NOT_ALLOWED",
        "a sell trigger must use fee_asset=quote",
        [("trigger.fee_asset", "sell_quote_only")],
        False,
    ),
    "trigger: qty 0 before a sub-account of 0": (
        _trigger(qty="0", sub_account_id=0),
        "ERROR_CODE_TRIGGER_QTY_INVALID",
        "qty must be positive",
        [],
        False,
    ),
    "trigger: a sub-account of 0 before a sell trailing stop's limit": (
        _trailing("sell", limit_price="90", sub_account_id=0),
        None,
        SUB_ZERO,
        [],
        False,
    ),
    "trigger: a sub-account of 0 before a sell trailing stop's limit child": (
        _trailing("sell", order_type="limit", sub_account_id=0),
        None,
        SUB_ZERO,
        [],
        False,
    ),
    "trigger: a sub-account of 0 before a buy trailing stop without a limit": (
        _trailing("buy", sub_account_id=0),
        None,
        SUB_ZERO,
        [],
        False,
    ),
    "trigger: a sub-account of 0 before a limit below activation": (
        _trailing("buy", limit_price="90", activation_price="100", sub_account_id=0),
        None,
        SUB_ZERO,
        [],
        False,
    ),
    "trigger: a sub-account of 0 before a trailing cap of 10000": (
        _trailing("buy", limit_price="110", max_slippage_bps=10000, sub_account_id=0),
        None,
        SUB_ZERO,
        [],
        False,
    ),
    "trigger: a sub-account of 0 before a sell trailing distance of 10000": (
        _trigger(
            trigger_type="trailing_stop",
            trigger_price=None,
            trailing_distance_bps=10000,
            sub_account_id=0,
        ),
        None,
        SUB_ZERO,
        [],
        False,
    ),
    "trigger: a sub-account of 0 before a sell market child's cap of 10000": (
        _trigger(max_slippage_bps=10000, sub_account_id=0),
        None,
        SUB_ZERO,
        [],
        False,
    ),
    "trigger: a sub-account of 0 before a mark source": (
        _trigger(trigger_price_source="mark", sub_account_id=0),
        None,
        SUB_ZERO,
        [],
        False,
    ),
    "oco: a sub-account of 0 before STP decrement": (
        _oco(self_trade_prevention_mode="decrement", sub_account_id=0),
        None,
        SUB_ZERO,
        [],
        False,
    ),
    "oco: a sub-account of 0 before a mark leg": (
        _oco(
            stop_loss={"trigger_price": "90", "trigger_price_source": "mark"},
            sub_account_id=0,
        ),
        None,
        SUB_ZERO,
        [],
        False,
    ),
    "oco: qty 0 before a sub-account of 0": (
        _oco(qty="0", sub_account_id=0),
        "ERROR_CODE_TRIGGER_QTY_INVALID",
        "qty must be positive",
        [("oco.qty_scaled", "int64.gt")],
        False,
    ),
    "modify: a sub-account of 0 before an attached mark leg": (
        _modify(
            new_attached_risk={
                "take_profit": {"trigger_price": "110", "trigger_price_source": "mark"}
            },
            sub_account_id=0,
        ),
        None,
        SUB_ZERO,
        [],
        False,
    ),
    "modify: new_price 0 before a behavior label": (
        _modify(new_price="0", behavior="later"),
        VALIDATION_ERROR,
        "new_price must be positive; leave it None to keep the order's price",
        [("new_price_ticks", "int64.gt")],
        False,
    ),
    # The create handler's order for missing fields: symbol, side, sizing, execution.
    "create: no symbol before no side": (
        _create_kwargs(symbol=None, symbol_id=None, side=None),
        "ERROR_CODE_SYMBOL_REQUIRED",
        "orders.create requires symbol or symbol_id",
        [("order.symbol_id", "required")],
        False,
    ),
    "create: symbol_id 0 before no order_type": (
        _create_kwargs(symbol=None, symbol_id=0, order_type=None),
        "ERROR_CODE_SYMBOL_REQUIRED",
        "orders.create requires a resolved symbol_id; pass symbol_id or wait for catalogs",
        [("order.symbol_id", "required")],
        False,
    ),
    "create: no side before no size": (
        _create_kwargs(side=None, qty=None),
        "ERROR_CODE_INVALID_SIDE",
        "Invalid orders.create request: side",
        [("order.side", "required")],
        False,
    ),
    "create: no side before no order_type": (
        _create_kwargs(side=None, order_type=None),
        "ERROR_CODE_INVALID_SIDE",
        "Invalid orders.create request: side",
        [("order.side", "required")],
        False,
    ),
    "create: no size before no order_type": (
        _create_kwargs(qty=None, order_type=None),
        VALIDATION_ERROR,
        "orders.create requires exactly one of qty, max_quote_debit or quote_proceeds",
        [("order.sizing", "required")],
        False,
    ),
    # The create handler reads the execution after qty, the client order ID,
    # the fee asset and self-trade prevention.
    "create: qty 0 before no order_type": (
        _create_kwargs(order_type=None, qty="0"),
        "ERROR_CODE_BAD_QTY",
        "qty must be positive",
        [("order.base_qty_scaled", "positive")],
        False,
    ),
    "create: a bad client_order_id before no order_type": (
        _create_kwargs(order_type=None, client_order_id=BAD_ID),
        "ERROR_CODE_INVALID_CLIENT_ORDER_ID",
        BAD_ID_CHARS,
        [("order.client_order_id", "format")],
        False,
    ),
    "create: a sell's base fee before no order_type": (
        _create_kwargs(order_type=None, side="sell", fee_asset="base"),
        "ERROR_CODE_FEE_ASSET_NOT_ALLOWED",
        "sell orders must use fee_asset=quote",
        [("order.fee_asset", "sell_quote_only")],
        False,
    ),
    "create: a fee asset label before no order_type": (
        _create_kwargs(order_type=None, fee_asset="eth"),
        "ERROR_CODE_INVALID_FEE_ASSET",
        "fee_asset must be quote or base",
        [("order.fee_asset", "defined")],
        False,
    ),
    "create: an STP label before no order_type": (
        _create_kwargs(order_type=None, self_trade_prevention_mode="cancel"),
        "ERROR_CODE_INVALID_STP_MODE",
        "self_trade_prevention_mode must be expire_taker, expire_maker, expire_both, or decrement",
        [("order.self_trade_prevention_mode", "defined")],
        False,
    ),
    "create: no order_type before a GTD expiry outside its window": (
        _create_kwargs(order_type=None, tif="gtd", expires_at="2099-01-01T00:00:00Z"),
        VALIDATION_ERROR,
        "Invalid orders.create request: order_type",
        [("order.execution", "required")],
        False,
    ),
    "create: an order_type label keeps INVALID_ORDER_TYPE": (
        _create_kwargs(order_type="stop"),
        "ERROR_CODE_INVALID_ORDER_TYPE",
        "order_type must be 'limit' or 'market'",
        [],
        False,
    ),
    # A mistake the request cannot carry keeps its code, at its field's place.
    "create: symbol_id 0 before a market order's tif gtc": (
        _market(symbol=None, symbol_id=0, tif="gtc"),
        "ERROR_CODE_SYMBOL_REQUIRED",
        "orders.create requires a resolved symbol_id; pass symbol_id or wait for catalogs",
        [("order.symbol_id", "required")],
        False,
    ),
    # Item 0's symbol_id 0, with its qty given scaled, is sent for the API to
    # reject alone: item 1's market FOK, which the request cannot carry, is the
    # refusal.
    "batch_create: item 0's symbol_id 0 is sent, item 1's market FOK is not": (
        _batch_create(
            {
                **LIMIT,
                "symbol": None,
                "symbol_id": 0,
                "qty": Quantity.from_scaled(200_000, scale=8),
            },
            {**MARKET_ORDER, "qty": "0.002", "tif": "fok"},
        ),
        "ERROR_CODE_INVALID_TIME_IN_FORCE",
        "items[1]: tif='fok' is only valid for limit orders",
        [],
        False,
    ),
    "batch_create: item 0's market FOK before item 1's symbol_id 0": (
        _batch_create(
            {**MARKET_ORDER, "qty": "0.002", "tif": "fok"},
            {**LIMIT, "symbol": None, "symbol_id": 0},
        ),
        "ERROR_CODE_INVALID_TIME_IN_FORCE",
        "items[0]: tif='fok' is only valid for limit orders",
        [],
        False,
    ),
    # A blank cancel key breaks the cancel's own rule: exactly one key.
    "cancel: a blank ClientOrderId": (
        lambda: call(pure_rules._cancel_order, ClientOrderId(" "), 1),
        "ERROR_CODE_INVALID_CLIENT_ORDER_ID",
        "cancel requires a non-empty ClientOrderId",
        [("", "cancel_order.key_required")],
        False,
    ),
    "batch_cancel: an item's blank ClientOrderId": (
        lambda: batch_cancel_orders_to_proto(items=[{"key": ClientOrderId("")}]),
        "ERROR_CODE_INVALID_CLIENT_ORDER_ID",
        "each batch cancel item requires a non-empty ClientOrderId",
        [("items[0]", "batch_cancel_item.key_required")],
        False,
    ),
    # Batches: an item's key under its index; the request's rule on raw keys.
    "batch_cancel: an item's key named under its index": (
        lambda: batch_cancel_orders_to_proto(
            items=[{"key": ClientOrderId("a")}, {"key": ClientOrderId(BAD_ID)}]
        ),
        "ERROR_CODE_INVALID_CLIENT_ORDER_ID",
        BAD_ID_CHARS,
        [("items[1].client_order_id", "string.pattern")],
        False,
    ),
    "batch_replace: a repeated bad key is a repeated target first": (
        _replace_items(
            {"key": ClientOrderId(BAD_ID), "new_price": "1"},
            {"key": ClientOrderId(BAD_ID), "new_price": "2"},
        ),
        VALIDATION_ERROR,
        "items[1] repeats the order key of items[0]; batch_replace targets must be distinct",
        [("", "batch_replace_orders.unique_targets")],
        False,
    ),
    "batch_replace: two OrderIds of 0 are one target": (
        _replace_items(
            {"key": OrderId(0), "new_price": "1"}, {"key": OrderId(0), "new_price": "2"}
        ),
        VALIDATION_ERROR,
        "items[1] repeats the order key of items[0]; batch_replace targets must be distinct",
        [("", "batch_replace_orders.unique_targets")],
        False,
    ),
}


@pytest.mark.parametrize("name", [*ROWS, *VALIDATION_ROWS, *FIRST_OF_TWO, *REVIEW_ROWS])
def test_a_local_refusal_carries_the_contract_code(name: str) -> None:
    send, code, message, violations, fractional = {
        **ROWS,
        **VALIDATION_ROWS,
        **FIRST_OF_TWO,
        **REVIEW_ROWS,
    }[name]
    with pytest.raises(PolyesterValidationError) as caught:
        send()

    error = caught.value
    assert type(error) is (FractionalDigitsError if fractional else PolyesterValidationError)
    assert str(error) == message
    assert error.code == code
    assert [(v.field_path, v.rule_id) for v in error.violations] == violations
    for v in error.violations:
        if _contract_rule(v.field_path, v.rule_id):
            # The server's text for the contract's rule.
            assert v.message in _server_texts(v.field_path, v.rule_id)
        else:
            # A handler's rule keeps the SDK's sentence; a batch item's message
            # names the item, its violation's the field alone.
            assert message.endswith(v.message)


# The requests whose rules a local refusal of these calls names.
_REQUESTS = (
    orders_pb2.ModifyOrderRequest,
    orders_pb2.CancelOrderRequest,
    orders_pb2.BatchCancelOrdersRequest,
    orders_pb2.BatchReplaceOrdersRequest,
    orders_pb2.CancelAllOrdersRequest,
    orders_pb2.CancelAllAfterRequest,
    triggers_pb2.CreateTriggerRequest,
    triggers_pb2.CreateOcoRequest,
    triggers_pb2.ModifyTriggerRequest,
    triggers_pb2.CancelTriggerRequest,
    triggers_pb2.BatchCancelTriggersRequest,
    triggers_pb2.CancelAllTriggersRequest,
)


def _contract_rule(path: str, rule: str) -> bool:
    """A rule of the contract's request validation: a standard or custom rule
    ID (``string.max_len``, ``modify_order.patch_required``), or an order
    key's oneof. A handler's own rules (``required``, ``format``) name none."""
    return "." in rule or (rule == "required" and path.split(".")[-1] == "key")


def _server_texts(path: str, rule: str) -> set[str]:
    texts = set()
    for request in _REQUESTS:
        # A message rule may be reported on a field (cancel_all_after's).
        for at in (path, ""):
            with contextlib.suppress(LookupError):
                texts.add(schema_message(request, at, rule))
    assert texts, (path, rule)
    return texts


@pytest.mark.parametrize(
    ("changes", "code", "violations"),
    [
        (
            {"max_slippage_bps": 0},
            "ERROR_CODE_MAX_SLIPPAGE_INVALID",
            [("order.market_ioc.max_slippage_bps", "range")],
        ),
        (
            {"client_order_id": None, "side": "hold"},
            "ERROR_CODE_INVALID_SIDE",
            [("order.side", "defined")],
        ),
        ({"tif": "gtc"}, "ERROR_CODE_INVALID_TIME_IN_FORCE", []),
    ],
)
def test_the_single_file_builders_carry_the_same_code(
    changes: dict[str, Any], code: str, violations: list[tuple[str, str]]
) -> None:
    """polyester.pure raises ValueError, tagged with the code and violations in CPython."""
    args = {"side": "buy", "order_type": "market", "qty": "0.002", **changes}
    args = {name: value for name, value in args.items() if value is not None}
    with pytest.raises(ValueError) as caught:
        pure.orders.create(MARKET, **args)

    assert caught.value.code == code  # type: ignore[attr-defined]
    found = getattr(caught.value, "violations", [])
    assert [(v["field_path"], v["rule_id"]) for v in found] == violations


_CREDS = make_test_credentials()


def test_a_rule_codes_only_a_refusal_marked_out_of_bounds() -> None:
    """A field's range refusal is marked as such; the code goes by the mark,
    never by the message."""
    when = pure._sdk["_when"]
    err = pure._sdk["_err"]

    def refuse(message: str, bound: bool) -> None:
        raise err(message, bound=bound)

    rule = ("ERROR_CODE_BAD_QTY", "order.base_qty_scaled", "positive")
    with pytest.raises(ValueError) as caught:
        when(*rule, refuse, "qty must be positive", False)
    assert getattr(caught.value, "code", None) is None
    with pytest.raises(ValueError) as caught:
        when(*rule, refuse, "qty is out of its bounds", True)
    assert getattr(caught.value, "code", None) == "ERROR_CODE_BAD_QTY"
    assert str(caught.value) == "qty is out of its bounds"


def test_a_zero_batch_cancel_sub_account_is_refused_by_one_helper() -> None:
    """One builder makes the coded refusal; the SDK does not read its message."""
    helper = pure._sdk["_batch_cancel_subaccount_id"]
    for value, shown in ((0, "0"), ("acc_1", "0 (acc_1)"), ("acc_11", "0 (acc_1)")):
        with pytest.raises(ValueError) as caught:
            helper(value)
        assert str(caught.value) == f"sub_account_id must be a non-zero ID, not {shown}"
        assert getattr(caught.value, "code", None) == "ERROR_CODE_INVALID_ARGUMENT"
    assert helper("acc_2") == 1
    for value in ("acc_0OO", "1", "2"):
        with pytest.raises(ValueError) as caught:
            helper(value)
        assert getattr(caught.value, "code", None) is None


def test_the_single_file_builders_code_an_unknown_symbol_only_with_a_market() -> None:
    key = pure.ClientOrderId("cid-1")
    with pytest.raises(ValueError) as caught:
        pure.orders.cancel(key=key, symbol="NOPE-USDT")
    assert getattr(caught.value, "code", None) is None
    with pytest.raises(ValueError) as caught:
        pure.orders.cancel(MARKET, key=key, symbol="NOPE-USDT")
    assert getattr(caught.value, "code", None) == "ERROR_CODE_UNKNOWN_SYMBOL"


async def test_the_client_leaves_an_unknown_symbol_uncoded_without_catalogs(
    httpserver: HTTPServer,
) -> None:
    httpserver.expect_request("").respond_with_data("{}", status=500)
    client = AsyncPolyester(
        api_url=httpserver.url_for("").rstrip("/"),
        api_key_id=_CREDS.key_id,
        api_private_key=_CREDS.private_key,
        hydrate_catalogs=False,
    )
    async with client:
        with pytest.raises(PolyesterValidationError) as caught:
            await client.orders.create(
                symbol="NOPE-USDT", side="buy", order_type="limit", qty="0.01", price="1"
            )
    assert caught.value.code is None
    assert str(caught.value).startswith("Unknown symbol 'NOPE-USDT'")
    assert httpserver.log == []


@pytest.mark.parametrize(
    ("send", "code", "message"),
    [
        (
            # A local server only. The dry_run under test is not a bool, so these
            # three never pass dry_run=True: each is refused before sending.
            lambda c: c.orders.cancel_all(dry_run="y"),  # not dry_run=True: refused
            None,
            "dry_run must be a bool",
        ),
        (
            lambda c: c.orders.cancel_all(dry_run=2),  # not dry_run=True: refused
            None,
            "dry_run must be a bool",
        ),
        (
            lambda c: c.orders.cancel_all(dry_run=1),  # not dry_run=True: refused
            None,
            "dry_run must be a bool",
        ),
        (
            lambda c: c.triggers.cancel_all(dry_run="y"),  # not dry_run=True: refused
            None,
            "dry_run must be a bool",
        ),
        (
            lambda c: c.triggers.create(
                symbol="BTC-USDT", trigger_type="stop_loss", side=1, qty="0.002", trigger_price="90"
            ),
            None,
            "side must be buy or sell",
        ),
        (
            lambda c: c.orders.create(
                symbol="NOPE-USDT", side="buy", order_type="limit", qty="0.01", price="1"
            ),
            "ERROR_CODE_UNKNOWN_SYMBOL",
            "Unknown symbol 'NOPE-USDT'; call get_spot_config first or pass symbol_id",
        ),
        (
            lambda c: c.orders.create(
                symbol="BTC-USDT", side="buy", order_type="market", qty="0.01", price="0"
            ),
            None,
            MARKET_PRICE,
        ),
        (
            lambda c: c.orders.create(
                symbol="BTC-USDT", side="buy", order_type="limit", qty="0.01"
            ),
            "ERROR_CODE_BAD_PRICE",
            "limit orders require price",
        ),
        (
            lambda c: c.orders.create(
                symbol="BTC-USDT", side="buy", order_type="market", qty="0.002", max_slippage_bps=0
            ),
            "ERROR_CODE_MAX_SLIPPAGE_INVALID",
            "max_slippage_bps must be between 1 and 10000",
        ),
        (
            lambda c: c.triggers.batch_cancel(trigger_ids=[1], sub_account_id=0),
            "ERROR_CODE_INVALID_ARGUMENT",
            "sub_account_id must be a non-zero ID, not 0",
        ),
        (
            lambda c: c.triggers.batch_cancel(trigger_ids=[1], account={"subaccountId": "1"}),
            None,
            "sub_account_id must be a public ID, acc_ and base58, not '1'",
        ),
        (
            lambda c: c.triggers.batch_cancel(trigger_ids=["trg_2"], account="1"),
            None,
            "sub_account_id must be a public ID, acc_ and base58, not '1'",
        ),
        (
            lambda c: c.triggers.batch_cancel(trigger_ids=["trg_2"], account="11"),
            None,
            "sub_account_id must be a public ID, acc_ and base58, not '11'",
        ),
        (
            lambda c: c.triggers.batch_cancel(trigger_ids=[1], sub_account_id="acc_1"),
            "ERROR_CODE_INVALID_ARGUMENT",
            "sub_account_id must be a non-zero ID, not 0 (acc_1)",
        ),
        (
            lambda c: c.triggers.batch_cancel(trigger_ids=["trg_2"], account="acc_11"),
            "ERROR_CODE_INVALID_ARGUMENT",
            "sub_account_id must be a non-zero ID, not 0 (acc_1)",
        ),
        (
            lambda c: c.triggers.batch_cancel(trigger_ids=[1], account={"subaccountId": "acc_1"}),
            "ERROR_CODE_INVALID_ARGUMENT",
            "sub_account_id must be a non-zero ID, not 0 (acc_1)",
        ),
        (
            lambda c: c.triggers.batch_cancel(trigger_ids=[1], sub_account_id=0, account="main"),
            None,
            "Pass account or sub_account_id, not both",
        ),
        (
            lambda c: c.triggers.batch_cancel(
                trigger_ids=[1], sub_account_id="1", account={"subaccountId": "1"}
            ),
            None,
            "Pass account or sub_account_id, not both",
        ),
    ],
    ids=[
        "cancel_all dry_run 'y'",
        "cancel_all dry_run 2",
        "cancel_all dry_run 1",
        "triggers.cancel_all dry_run 'y'",
        "triggers.create side 1",
        "orders.create unknown symbol",
        "orders.create market price 0",
        "orders.create limit without price",
        "orders.create bps 0",
        "triggers.batch_cancel sub_account_id 0",
        "triggers.batch_cancel account '1'",
        "triggers.batch_cancel account string '1'",
        "triggers.batch_cancel account string '11'",
        "triggers.batch_cancel sub_account_id 'acc_1'",
        "triggers.batch_cancel account string 'acc_11'",
        "triggers.batch_cancel account 'acc_1'",
        "triggers.batch_cancel sub_account_id 0 and account 'main'",
        "triggers.batch_cancel sub_account_id '1' and an account dict",
    ],
)
async def test_the_client_refuses_before_sending(
    httpserver: HTTPServer, send: Callable[[Any], Any], code: str, message: str
) -> None:
    seen: list[Request] = []

    def handler(request: Request) -> Response:
        seen.append(request)
        return Response("{}", status=500, content_type="application/json")

    httpserver.expect_request("").respond_with_handler(handler)
    client = AsyncPolyester(
        api_url=httpserver.url_for("").rstrip("/"),
        api_key_id=_CREDS.key_id,
        api_private_key=_CREDS.private_key,
        hydrate_catalogs=False,
    )
    client.catalogs.hydrate_spot_config(SPOT_CONFIG)
    async with client:
        with pytest.raises(PolyesterValidationError) as caught:
            await send(client)

    assert type(caught.value) is PolyesterValidationError
    assert (caught.value.code, str(caught.value)) == (code, message)
    assert seen == []


def test_batch_replace_targets_are_distinct_by_key_kind() -> None:
    """The server compares order IDs with order IDs and client order IDs with
    client order IDs: an OrderId and a ClientOrderId are two targets."""
    proto = _replace_items(
        {"key": OrderId(5), "new_price": "1"},
        {"key": ClientOrderId("5"), "new_price": "1"},
        {"key": OrderId(6), "new_price": "1"},
    )()
    assert [(item.order_id, item.client_order_id) for item in proto.items] == [
        (5, ""),
        (0, "5"),
        (6, ""),
    ]


_DUPLICATE_TARGETS = [
    {"key": OrderId(5), "new_price": "1"},
    {"key": OrderId(5), "new_qty": "0.002"},
]


@pytest.mark.parametrize(
    ("send", "code", "message", "violations"),
    [
        (
            lambda c: c.orders.create(
                symbol_id=0, side="buy", order_type="limit", qty="0.01", price="1"
            ),
            # 0 is a missing symbol_id on the wire.
            "ERROR_CODE_SYMBOL_REQUIRED",
            "orders.create symbol_id must be non-zero when explicitly supplied",
            [("order.symbol_id", "required")],
        ),
        (
            lambda c: c.orders.modify(key=ClientOrderId("cid-1"), symbol="BTC-USDT", new_price="0"),
            VALIDATION_ERROR,
            "new_price must be positive; leave it None to keep the order's price",
            [("new_price_ticks", "int64.gt")],
        ),
        (
            lambda c: c.orders.modify(key=None, symbol="BTC-USDT", new_price="1"),
            VALIDATION_ERROR,
            f"modify {KEYLESS}",
            [("key", "required")],
        ),
        (
            lambda c: c.orders.modify(key=ClientOrderId("cid-1"), symbol="BTC-USDT"),
            VALIDATION_ERROR,
            f"modify requires {NO_PATCH}",
            [("", "modify_order.patch_required")],
        ),
        (
            lambda c: c.orders.batch_replace(symbol="BTC-USDT", items=_DUPLICATE_TARGETS),
            VALIDATION_ERROR,
            "items[1] repeats the order key of items[0]; batch_replace targets must be distinct",
            [("", "batch_replace_orders.unique_targets")],
        ),
        (
            lambda c: c.orders.cancel(key=None, symbol="BTC-USDT"),
            VALIDATION_ERROR,
            f"cancel {KEYLESS}",
            [("", "cancel_order.key_required")],
        ),
        (
            lambda c: c.orders.batch_cancel(items=[{}]),
            VALIDATION_ERROR,
            f"each batch cancel item {KEYLESS}",
            [("items[0]", "batch_cancel_item.key_required")],
        ),
        (
            lambda c: c.orders.cancel_all(request_id="a b"),  # not dry_run=True: refused
            VALIDATION_ERROR,
            RID_CHARS,
            [("request_id", "string.pattern")],
        ),
        (
            lambda c: c.triggers.cancel(trigger_id=0),
            VALIDATION_ERROR,
            NON_ZERO_TRIGGER,
            [("trigger_id", "fixed64.gt")],
        ),
        (
            lambda c: c.triggers.pause(trigger_id="trg_1"),
            VALIDATION_ERROR,
            NON_ZERO_TRG,
            [("trigger_id", "fixed64.gt")],
        ),
        (
            lambda c: c.triggers.resume(trigger_id=0),
            VALIDATION_ERROR,
            NON_ZERO_TRIGGER,
            [("trigger_id", "fixed64.gt")],
        ),
        (
            lambda c: c.triggers.modify(trigger_id=0, trigger_price="5"),
            VALIDATION_ERROR,
            NON_ZERO_TRIGGER,
            [("trigger_id", "fixed64.gt")],
        ),
        (
            lambda c: c.triggers.batch_cancel(trigger_ids=[5, 5]),
            VALIDATION_ERROR,
            "trigger_ids[1] repeats trigger ID 5; trigger IDs must be distinct",
            [("trigger_ids", "repeated.unique")],
        ),
        (
            lambda c: c.triggers.cancel_all(trigger_types=SIX_TYPES),  # not dry_run=True: refused
            VALIDATION_ERROR,
            "trigger_types takes at most 5 distinct types",
            [("trigger_types", "repeated.max_items")],
        ),
        # The trigger and order reads are answered by a service whose request
        # validation names no ErrorCode: refused there, they stay uncoded.
        (
            lambda c: c.triggers.get(trigger_id=0),
            None,
            NON_ZERO_TRIGGER,
            [],
        ),
        (
            lambda c: c.triggers.list_events(trigger_id=0),
            None,
            NON_ZERO_TRIGGER,
            [],
        ),
        (
            lambda c: c.orders.get_modify_result(request_id=""),
            None,
            RID_LENGTH,
            [],
        ),
        # Two mistakes: the one with a specific code comes first.
        (
            lambda c: c.orders.modify(
                key=ClientOrderId("a b"), symbol="BTC-USDT", new_price="1", request_id=""
            ),
            "ERROR_CODE_INVALID_CLIENT_ORDER_ID",
            f"client_order_id contains invalid characters; {CID_ALLOWED}",
            [("client_order_id", "string.pattern")],
        ),
        (
            lambda c: c.orders.cancel_all(  # not dry_run=True: refused
                symbol_ids=list(range(1, 102)), request_id="a b"
            ),
            "ERROR_CODE_CANCEL_SCOPE_TOO_LARGE",
            "orders.cancel_all accepts at most 100 symbol_ids",
            [("symbol_ids", "repeated.max_items")],
        ),
        (
            lambda c: c.orders.cancel_all_after(timeout_sec=5, request_id="a b"),
            "ERROR_CODE_CANCEL_ALL_AFTER_TIMEOUT_INVALID",
            "cancel_all_after timeout_sec must be 0 or between 10 and 120; received 5",
            [("timeout_sec", "cancel_all_after.timeout_range")],
        ),
        (
            lambda c: c.triggers.cancel_all(  # not dry_run=True: refused
                symbol_ids=[0], side="both"
            ),
            VALIDATION_ERROR,
            "triggers.cancel_all symbol_ids must be positive",
            [("symbol_ids[0]", "uint32.gt")],
        ),
        (
            lambda c: c.triggers.cancel_all(  # not dry_run=True: refused
                symbol_ids=[0], request_id="a b"
            ),
            VALIDATION_ERROR,
            "triggers.cancel_all symbol_ids must be positive",
            [("symbol_ids[0]", "uint32.gt")],
        ),
        (
            lambda c: c.triggers.resume(trigger_id=0, symbol="NOPE-USDT"),
            VALIDATION_ERROR,
            NON_ZERO_TRIGGER,
            [("trigger_id", "fixed64.gt")],
        ),
        (
            lambda c: c.triggers.modify(trigger_id=0, trigger_price="0"),
            "ERROR_CODE_TRIGGER_PRICE_INVALID",
            "trigger_price must be positive",
            [("trigger_price_ticks", "int64.gt")],
        ),
        (
            lambda c: c.orders.batch_create(
                items=[
                    {
                        "symbol_id": 0,
                        "side": "buy",
                        "order_type": "limit",
                        "qty": "1",
                        "price": "1",
                    },
                    {
                        "symbol": "BTC-USDT",
                        "side": "buy",
                        "order_type": "limit",
                        "qty": "0",
                        "price": "1",
                    },
                ],
                request_id="a b",
            ),
            VALIDATION_ERROR,
            RID_CHARS,
            [("request_id", "format")],
        ),
        (
            lambda c: c.orders.batch_create(
                items=[
                    {"symbol_id": 0, "side": "buy", "order_type": "limit", "qty": "1", "price": "1"}
                ],
                request_id="a b",
            ),
            VALIDATION_ERROR,
            RID_CHARS,
            [("request_id", "format")],
        ),
        (
            lambda c: c.orders.batch_replace(
                symbol="BTC-USDT", items=_DUPLICATE_TARGETS, request_id="a b"
            ),
            VALIDATION_ERROR,
            "items[1] repeats the order key of items[0]; batch_replace targets must be distinct",
            [("", "batch_replace_orders.unique_targets")],
        ),
        (
            lambda c: c.orders.cancel(key=None, symbol="NOPE-USDT"),
            VALIDATION_ERROR,
            f"cancel {KEYLESS}",
            [("", "cancel_order.key_required")],
        ),
        (
            lambda c: c.orders.modify(
                key=ClientOrderId("cid-1"), symbol="BTC-USDT", new_price="0", sub_account_id=0
            ),
            VALIDATION_ERROR,
            "new_price must be positive; leave it None to keep the order's price",
            [("new_price_ticks", "int64.gt")],
        ),
        (
            lambda c: c.orders.modify(
                key=ClientOrderId("cid-1"), symbol="BTC-USDT", new_price="1", sub_account_id=0
            ),
            None,
            "sub_account_id must be a non-zero ID, not 0",
            [],
        ),
        (
            lambda c: c.triggers.cancel_all(  # not dry_run=True: refused
                sub_account_id=0, request_id=BAD_ID
            ),
            VALIDATION_ERROR,
            RID_CHARS,
            [("request_id", "string.pattern")],
        ),
        (
            lambda c: c.triggers.create(
                symbol="BTC-USDT",
                trigger_type="twap",
                side="sell",
                qty="0",
                twap_duration_ms=999,
                twap_slice_interval_ms=100,
            ),
            "ERROR_CODE_TWAP_DURATION_INVALID",
            "twap_duration_ms 999 is outside 1000..9223372036854775807",
            [("trigger.twap.duration_ms", "range")],
        ),
    ],
    ids=[
        "orders.create symbol_id 0",
        "orders.modify new_price 0",
        "orders.modify without a key",
        "orders.modify without a patch",
        "orders.batch_replace repeated target",
        "orders.cancel without a key",
        "orders.batch_cancel item without a key",
        "orders.cancel_all request_id character",
        "triggers.cancel trigger_id 0",
        "triggers.pause trigger_id 'trg_1'",
        "triggers.resume trigger_id 0",
        "triggers.modify trigger_id 0",
        "triggers.batch_cancel repeated ID",
        "triggers.cancel_all six trigger types",
        "triggers.get trigger_id 0 stays uncoded",
        "triggers.list_events trigger_id 0 stays uncoded",
        "orders.get_modify_result request_id empty stays uncoded",
        "orders.modify: the key before the request_id",
        "orders.cancel_all: the scope's size before the request_id",
        "orders.cancel_all_after: the timeout before the request_id",
        "triggers.cancel_all: a pair ID of 0 before a side label",
        "triggers.cancel_all: a pair ID of 0 before the request_id",
        "triggers.resume: trigger_id 0 before the handler's market",
        "triggers.modify: trigger_price 0's own code over trigger_id 0",
        "orders.batch_create: the request_id before the items",
        "orders.batch_create: the request_id before an item's market",
        "orders.batch_replace: a repeated target before the request_id",
        "orders.cancel: the key before the handler's market",
        "orders.modify: new_price 0 before the handler's sub-account of 0",
        "orders.modify: a sub-account of 0 alone keeps its refusal",
        "triggers.cancel_all: the request_id before the handler's sub-account of 0",
        "triggers.create: a TWAP's duration, the shape check, before qty 0",
    ],
)
async def test_the_client_refuses_a_validation_mistake_before_sending(
    httpserver: HTTPServer,
    send: Callable[[Any], Any],
    code: str | None,
    message: str,
    violations: list[tuple[str, str]],
) -> None:
    seen: list[Request] = []

    def handler(request: Request) -> Response:
        seen.append(request)
        return Response("{}", status=500, content_type="application/json")

    httpserver.expect_request("").respond_with_handler(handler)
    client = AsyncPolyester(
        api_url=httpserver.url_for("").rstrip("/"),
        api_key_id=_CREDS.key_id,
        api_private_key=_CREDS.private_key,
        hydrate_catalogs=False,
    )
    client.catalogs.hydrate_spot_config(SPOT_CONFIG)
    async with client:
        with pytest.raises(PolyesterValidationError) as caught:
            await send(client)

    error = caught.value
    assert type(error) is PolyesterValidationError
    assert (error.code, str(error)) == (code, message)
    assert [(v.field_path, v.rule_id) for v in error.violations] == violations
    assert seen == []


@pytest.mark.parametrize(
    ("build", "message", "violations"),
    [
        (
            lambda: pure.orders.create(MARKET, side="buy", order_type="limit", price="1"),
            "orders.create requires exactly one of qty, max_quote_debit or quote_proceeds",
            [("order.sizing", "required")],
        ),
        (
            lambda: pure.orders.create(MARKET, side="buy", qty="0.002", price="1"),
            "Invalid orders.create request: order_type",
            [("order.execution", "required")],
        ),
        (
            lambda: pure.orders.create(
                MARKET,
                side="buy",
                order_type="limit",
                qty="0.002",
                price="1",
                attached_risk=TP_ONLY_OCO,
            ),
            OCO_LEGS,
            [("order.attached_risk.oco", "oco_legs")],
        ),
        (
            lambda: pure.orders.modify(MARKET, key=pure.ClientOrderId("cid-1"), new_qty="0"),
            "new_qty must be positive; leave it None to keep the order's quantity",
            [("new_qty_scaled", "int64.gt")],
        ),
        (
            lambda: pure.orders.modify(MARKET, key=None, new_price="1"),
            f"modify {KEYLESS}",
            [("key", "required")],
        ),
        (
            lambda: pure.orders.cancel(MARKET, key=None),
            f"cancel {KEYLESS}",
            [("", "cancel_order.key_required")],
        ),
        (
            lambda: pure.triggers.cancel(trigger_id="trg_1"),
            NON_ZERO_TRG,
            [("trigger_id", "fixed64.gt")],
        ),
        (
            lambda: pure.triggers.modify(trigger_id=0, trigger_price="5"),
            NON_ZERO_TRIGGER,
            [("trigger_id", "fixed64.gt")],
        ),
    ],
    ids=[
        "orders.create without a size",
        "orders.create without order_type",
        "orders.create oco without a stop leg",
        "orders.modify new_qty 0",
        "orders.modify without a key",
        "orders.cancel without a key",
        "triggers.cancel trigger_id 'trg_1'",
        "triggers.modify trigger_id 0",
    ],
)
def test_the_single_file_builders_carry_validation_error(
    build: Callable[[], Any], message: str, violations: list[tuple[str, str]]
) -> None:
    """polyester.pure's own builders refuse these as the SDK does, with the same
    code and violation on the ValueError."""
    with pytest.raises(ValueError) as caught:
        build()

    assert str(caught.value) == message
    assert caught.value.code == VALIDATION_ERROR  # type: ignore[attr-defined]
    found = caught.value.violations  # type: ignore[attr-defined]
    assert [(v["field_path"], v["rule_id"]) for v in found] == violations


def test_the_single_file_builder_reads_symbol_id_0_as_a_missing_one() -> None:
    """A bot leaves the market out only as symbol_id 0, which the wire reads
    as missing: SYMBOL_REQUIRED, as the API answers it."""
    with pytest.raises(ValueError) as caught:
        pure.orders.create(
            MARKET, symbol_id=0, side="buy", order_type="limit", qty="0.002", price="1"
        )

    assert str(caught.value) == "orders.create symbol_id must be non-zero when explicitly supplied"
    assert caught.value.code == "ERROR_CODE_SYMBOL_REQUIRED"  # type: ignore[attr-defined]
    found = caught.value.violations  # type: ignore[attr-defined]
    assert [(v["field_path"], v["rule_id"]) for v in found] == [("order.symbol_id", "required")]


class _CatalogLoadFailed(Exception):
    pass


async def _failed_catalog_load() -> None:
    raise _CatalogLoadFailed


@pytest.mark.parametrize(
    ("send", "message"),
    [
        (
            lambda o: o.modify(
                key=ClientOrderId("cid-1"), symbol="BTC-USDT", new_price="1", request_id=""
            ),
            RID_LENGTH,
        ),
        (
            lambda o: o.batch_replace(
                symbol="BTC-USDT",
                items=[{"key": ClientOrderId("a"), "new_price": "1"}],
                request_id="",
            ),
            RID_LENGTH,
        ),
        (
            lambda o: o.cancel_all(symbol="BTC-USDT", request_id=""),  # not dry_run=True: refused
            RID_LENGTH,
        ),
        (lambda o: o.cancel(key=None, symbol="BTC-USDT"), f"cancel {KEYLESS}"),
    ],
    ids=["modify", "batch_replace", "cancel_all", "cancel without a key"],
)
async def test_a_held_validation_error_does_not_wait_for_the_catalogs(
    send: Callable[[Any], Any], message: str
) -> None:
    """With a VALIDATION_ERROR refusal already held, the catalogs are read as
    they stand: a catalog load that would fail is never awaited."""
    orders = AsyncOrdersService(
        MagicMock(), _catalogs(), None, wait_for_catalogs=_failed_catalog_load
    )
    with pytest.raises(PolyesterValidationError) as caught:
        await send(orders)
    assert (caught.value.code, str(caught.value)) == (VALIDATION_ERROR, message)


async def test_a_request_with_no_held_refusal_still_waits_for_the_catalogs() -> None:
    orders = AsyncOrdersService(
        MagicMock(), _catalogs(), None, wait_for_catalogs=_failed_catalog_load
    )
    with pytest.raises(_CatalogLoadFailed):
        await orders.modify(key=ClientOrderId("cid-1"), symbol="BTC-USDT", new_price="1")


_SUB = format_public_id("account", 44)
_STOP = {
    "symbol": "BTC-USDT",
    "trigger_type": "stop_loss",
    "side": "sell",
    "qty": "0.002",
    "trigger_price": "90",
}
_DOGE_STOP = {**_STOP, "symbol": "DOGE-USDT"}
_DOGE_OCO = {
    "symbol": "DOGE-USDT",
    "side": "sell",
    "qty": "0.002",
    "take_profit": {"trigger_price": "110"},
    "stop_loss": {"trigger_price": "90"},
}
_UNKNOWN_DOGE = "Unknown symbol 'DOGE-USDT'; call get_spot_config first or pass symbol_id"
# Without catalog hydration, a call that sizes an order reads the pair's scale first.
_NO_DOGE_SCALE = (
    "quantity scale for 'DOGE-USDT' is unavailable; await client.wait_for_catalogs() "
    "before placing orders"
)


@pytest.mark.parametrize(
    ("send", "code", "message"),
    [
        # The handler authorises the sub-account before its own checks.
        (lambda c: c.triggers.modify(trigger_id=5, sub_account_id=0), None, SUB_ZERO),
        (lambda c: c.triggers.create(**_STOP, fee_asset="base", sub_account_id=0), None, SUB_ZERO),
        (
            lambda c: c.triggers.create(
                symbol="BTC-USDT",
                trigger_type="trailing_stop",
                side="sell",
                qty="0.002",
                trailing_distance_bps=100,
                limit_price="90",
                sub_account_id=0,
            ),
            None,
            SUB_ZERO,
        ),
        (
            lambda c: c.triggers.create(**{**_STOP, "qty": "0"}, sub_account_id=0),
            "ERROR_CODE_TRIGGER_QTY_INVALID",
            "qty must be positive",
        ),
        # ... and before it looks the market up.
        (
            lambda c: c.orders.modify(
                key=ClientOrderId("cid-1"), symbol="DOGE-USDT", new_price="1", sub_account_id=0
            ),
            None,
            SUB_ZERO,
        ),
        (lambda c: c.triggers.create(**_DOGE_STOP, sub_account_id=0), None, SUB_ZERO),
        (lambda c: c.triggers.create_oco(**_DOGE_OCO, sub_account_id=0), None, SUB_ZERO),
        (
            lambda c: c.orders.batch_replace(
                symbol="DOGE-USDT",
                items=[{"key": ClientOrderId("a"), "new_price": "1"}],
                sub_account_id=0,
            ),
            None,
            SUB_ZERO,
        ),
        (
            lambda c: c.triggers.modify(
                trigger_id=5, symbol="DOGE-USDT", trigger_price="90", sub_account_id=0
            ),
            None,
            SUB_ZERO,
        ),
        (
            lambda c: c.triggers.resume(trigger_id=5, symbol="DOGE-USDT", sub_account_id=0),
            None,
            SUB_ZERO,
        ),
        # A real sub-account lets the market's refusal through unchanged.
        (
            lambda c: c.orders.modify(
                key=ClientOrderId("cid-1"), symbol="DOGE-USDT", new_price="1", sub_account_id=_SUB
            ),
            None,
            _NO_DOGE_SCALE,
        ),
        (
            lambda c: c.triggers.create(**_DOGE_STOP, sub_account_id=_SUB),
            None,
            _NO_DOGE_SCALE,
        ),
        (
            lambda c: c.triggers.create_oco(**_DOGE_OCO, sub_account_id=_SUB),
            None,
            _NO_DOGE_SCALE,
        ),
        (
            lambda c: c.orders.batch_replace(
                symbol="DOGE-USDT",
                items=[{"key": ClientOrderId("a"), "new_price": "1"}],
                sub_account_id=_SUB,
            ),
            "ERROR_CODE_UNKNOWN_SYMBOL",
            _UNKNOWN_DOGE,
        ),
        (
            lambda c: c.triggers.modify(
                trigger_id=5, symbol="DOGE-USDT", trigger_price="90", sub_account_id=_SUB
            ),
            "ERROR_CODE_UNKNOWN_SYMBOL",
            _UNKNOWN_DOGE,
        ),
        (
            lambda c: c.triggers.resume(trigger_id=5, symbol="DOGE-USDT", sub_account_id=_SUB),
            "ERROR_CODE_UNKNOWN_SYMBOL",
            _UNKNOWN_DOGE,
        ),
        # A behavior label is checked at its field, after new_price.
        (
            lambda c: c.orders.modify(
                key=ClientOrderId("cid-1"), symbol="BTC-USDT", new_price="0", behavior="later"
            ),
            VALIDATION_ERROR,
            "new_price must be positive; leave it None to keep the order's price",
        ),
        # A blank cancel key, refused for the cancel's own rule.
        (
            lambda c: c.orders.cancel(key=ClientOrderId(" "), symbol="DOGE-USDT"),
            "ERROR_CODE_INVALID_CLIENT_ORDER_ID",
            "cancel requires a non-empty ClientOrderId",
        ),
        # A create missing a field is refused in the create handler's order.
        (
            lambda c: c.orders.create(
                symbol="BTC-USDT", order_type="limit", qty="0.002", price="1"
            ),
            "ERROR_CODE_INVALID_SIDE",
            "Invalid orders.create request: side",
        ),
        (
            lambda c: c.orders.create(symbol="BTC-USDT", side="buy", qty="0", price="1"),
            "ERROR_CODE_BAD_QTY",
            "qty must be positive",
        ),
    ],
    ids=[
        "triggers.modify empty patch",
        "triggers.create sell stop base fee",
        "triggers.create sell trailing stop with a limit",
        "triggers.create qty 0 still first",
        "orders.modify DOGE-USDT",
        "triggers.create DOGE-USDT",
        "triggers.create_oco DOGE-USDT",
        "orders.batch_replace DOGE-USDT",
        "triggers.modify DOGE-USDT",
        "triggers.resume DOGE-USDT",
        "orders.modify DOGE-USDT, real sub-account",
        "triggers.create DOGE-USDT, real sub-account",
        "triggers.create_oco DOGE-USDT, real sub-account",
        "orders.batch_replace DOGE-USDT, real sub-account",
        "triggers.modify DOGE-USDT, real sub-account",
        "triggers.resume DOGE-USDT, real sub-account",
        "orders.modify new_price 0 before a behavior label",
        "orders.cancel blank key before the market",
        "orders.create without side",
        "orders.create qty 0 before no order_type",
    ],
)
async def test_the_client_refuses_in_the_handler_order(
    httpserver: HTTPServer, send: Callable[[Any], Any], code: str | None, message: str
) -> None:
    """A sub-account of 0, which the handler authorises after request validation,
    comes before the handler's own checks and its market lookup; nothing is sent."""
    seen: list[Request] = []

    def handler(request: Request) -> Response:
        seen.append(request)
        return Response("{}", status=500, content_type="application/json")

    httpserver.expect_request("").respond_with_handler(handler)
    client = AsyncPolyester(
        api_url=httpserver.url_for("").rstrip("/"),
        api_key_id=_CREDS.key_id,
        api_private_key=_CREDS.private_key,
        hydrate_catalogs=False,
    )
    client.catalogs.hydrate_spot_config(SPOT_CONFIG)
    async with client:
        with pytest.raises(PolyesterValidationError) as caught:
            await send(client)

    assert type(caught.value) is PolyesterValidationError
    assert (caught.value.code, str(caught.value)) == (code, message)
    assert seen == []


def _services_with_catalogs_loading() -> tuple[AsyncOrdersService, AsyncTriggersService]:
    """Order and trigger services whose catalogs are empty until awaited, as
    right after a client starts: awaiting them loads BTC-USDT."""
    catalogs = CatalogManager()

    async def load() -> None:
        catalogs.hydrate_spot_config(SPOT_CONFIG)

    orders = AsyncOrdersService(MagicMock(), catalogs, None, wait_for_catalogs=load)
    triggers = AsyncTriggersService(MagicMock(), catalogs, None, wait_for_catalogs=load)
    return orders, triggers


@pytest.mark.parametrize(
    ("send", "code", "message", "violations"),
    [
        (
            lambda o, t: o.modify(
                key=ClientOrderId("cid-1"),
                symbol="BTC-USDT",
                new_price="1",
                new_client_order_id=BAD_ID,
                sub_account_id=0,
            ),
            "ERROR_CODE_INVALID_CLIENT_ORDER_ID",
            f"new_client_order_id contains invalid characters; {CID_ALLOWED}",
            [("new_client_order_id", "string.pattern")],
        ),
        (
            lambda o, t: o.modify(
                key=ClientOrderId("cid-1"),
                symbol="BTC-USDT",
                new_attached_risk=TP_ONLY_OCO,
                sub_account_id=0,
            ),
            VALIDATION_ERROR,
            OCO_LEGS,
            [("new_attached_risk", OCO_RULE)],
        ),
        (
            lambda o, t: t.create(**{**_STOP, "qty": "0"}, sub_account_id=0),
            "ERROR_CODE_TRIGGER_QTY_INVALID",
            "qty must be positive",
            [],
        ),
        (
            lambda o, t: o.batch_replace(
                symbol="BTC-USDT", items=[{"new_price": "1"}], sub_account_id=0
            ),
            VALIDATION_ERROR,
            f"each batch replace item {KEYLESS}",
            [("items[0].key", "required")],
        ),
        (
            lambda o, t: t.create_oco(
                **{**_DOGE_OCO, "symbol": "BTC-USDT", "qty": "0"}, sub_account_id=0
            ),
            "ERROR_CODE_TRIGGER_QTY_INVALID",
            "qty must be positive",
            [("oco.qty_scaled", "int64.gt")],
        ),
        (
            lambda o, t: t.modify(
                trigger_id=5, symbol="BTC-USDT", trigger_price="0", sub_account_id=0
            ),
            "ERROR_CODE_TRIGGER_PRICE_INVALID",
            "trigger_price must be positive",
            [("trigger_price_ticks", "int64.gt")],
        ),
        # An unknown market, once the catalogs are loaded, still gives way.
        (
            lambda o, t: o.modify(
                key=ClientOrderId("cid-1"), symbol="DOGE-USDT", new_price="1", sub_account_id=0
            ),
            None,
            SUB_ZERO,
            [],
        ),
    ],
    ids=[
        "orders.modify bad new_client_order_id",
        "orders.modify one-leg oco",
        "triggers.create qty 0",
        "orders.batch_replace item without a key",
        "triggers.create_oco qty 0",
        "triggers.modify trigger_price 0",
        "orders.modify unknown market",
    ],
)
async def test_a_held_sub_account_awaits_the_catalogs_for_request_validation(
    send: Callable[[Any, Any], Any],
    code: str | None,
    message: str,
    violations: list[tuple[str, str]],
) -> None:
    """A refused sub-account comes after request validation, so the catalogs
    are still awaited: a known market's schema refusal comes first."""
    orders, triggers = _services_with_catalogs_loading()
    with pytest.raises(PolyesterValidationError) as caught:
        await send(orders, triggers)
    assert (caught.value.code, str(caught.value)) == (code, message)
    assert [(v.field_path, v.rule_id) for v in caught.value.violations] == violations


async def _hydration_failed() -> None:
    raise PolyesterCatalogHydrationError("catalog hydration failed", catalog="spot_config")


async def test_a_failed_catalog_load_comes_before_a_held_sub_account() -> None:
    """A catalog load that fails is raised as it is, before a refused
    sub-account, as the Go and Rust SDKs raise it."""
    orders = AsyncOrdersService(
        MagicMock(), CatalogManager(), None, wait_for_catalogs=_hydration_failed
    )
    with pytest.raises(PolyesterCatalogHydrationError):
        await orders.modify(
            key=ClientOrderId("cid-1"), symbol="BTC-USDT", new_price="1", sub_account_id=0
        )


@pytest.mark.parametrize(
    ("send", "message", "violations"),
    [
        (
            _modify(key=ClientOrderId(" ")),
            "modify requires a non-empty ClientOrderId",
            [("client_order_id", "string.min_len")],
        ),
        (
            _replace({"key": ClientOrderId("")}),
            "each batch replace item requires a non-empty ClientOrderId",
            [("items[0].client_order_id", "string.min_len")],
        ),
    ],
    ids=["modify", "batch_replace item"],
)
def test_a_blank_client_order_id_key_breaks_its_min_len(
    send: Callable[[], Any], message: str, violations: list[tuple[str, str]]
) -> None:
    with pytest.raises(PolyesterValidationError) as caught:
        send()
    assert caught.value.code == "ERROR_CODE_INVALID_CLIENT_ORDER_ID"
    assert str(caught.value) == message
    assert [(v.field_path, v.rule_id) for v in caught.value.violations] == violations
