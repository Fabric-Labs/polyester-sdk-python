"""A refusal the SDK makes before sending carries the contract's code for the mistake.

Each row is one local refusal: the call, then the ``orders.v1.ErrorCode`` it
carries, its message (unchanged by the code) and its field violations as
``(field_path, rule_id)``. The error class stays ``PolyesterValidationError``,
or ``FractionalDigitsError`` for a digit past a scale.
"""

from __future__ import annotations

from collections.abc import Callable
from typing import Any

import pytest
from pytest_httpserver import HTTPServer
from werkzeug import Request, Response

from polyester import AsyncPolyester, Price
from polyester.catalogs import CatalogManager
from polyester.codecs.oco import create_oco_to_proto
from polyester.codecs.orders import (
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
from polyester.codecs.pure_bridge import FractionalDigitsError
from polyester.codecs.triggers import (
    batch_cancel_triggers_to_proto,
    cancel_all_triggers_to_proto,
    create_trigger_to_proto,
    modify_trigger_to_proto,
)
from polyester.errors import PolyesterValidationError
from polyester.models import ClientOrderId, CreateOrderRequest, OrderId
from polyester.pure import polyester as pure
from polyester.services._symbols import resolve_cancel_all_symbol_ids, resolve_symbol_id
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
TRAILING_LIMIT = "trigger.strategy.trailing_stop.limit_price_ticks"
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
    "batch_create item market bps 0": (
        lambda: batch_create_orders_to_proto(
            items=[{**MARKET_ORDER, "qty": "0.002", "max_slippage_bps": 0}], quantity_scale=8
        ),
        "ERROR_CODE_MAX_SLIPPAGE_INVALID",
        "items[0].max_slippage_bps must be between 1 and 10000",
        [("items[0].market_ioc.max_slippage_bps", "range")],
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
    "batch_create item client_order_id": (
        lambda: batch_create_orders_to_proto(
            items=[LIMIT, {**LIMIT, "client_order_id": "a" * 37}], quantity_scale=8
        ),
        "ERROR_CODE_INVALID_CLIENT_ORDER_ID",
        "items[1].client_order_id must be 1 to 36 characters",
        [("items[1].client_order_id", "format")],
        False,
    ),
    "modify new_client_order_id": (
        _modify(new_client_order_id="cid 2"),
        "ERROR_CODE_INVALID_CLIENT_ORDER_ID",
        f"new_client_order_id contains invalid characters; {CID_ALLOWED}",
        [("new_client_order_id", "format")],
        False,
    ),
    "batch_replace item new_client_order_id": (
        _replace({"new_client_order_id": "a" * 37}),
        "ERROR_CODE_INVALID_CLIENT_ORDER_ID",
        "items[0].new_client_order_id must be 1 to 36 characters",
        [("items[0].new_client_order_id", "format")],
        False,
    ),
    "modify key ClientOrderId": (
        _modify(key=ClientOrderId("cid 1")),
        "ERROR_CODE_INVALID_CLIENT_ORDER_ID",
        f"client_order_id contains invalid characters; {CID_ALLOWED}",
        [("client_order_id", "format")],
        False,
    ),
    "modify key blank ClientOrderId": (
        _modify(key=ClientOrderId(" ")),
        "ERROR_CODE_INVALID_CLIENT_ORDER_ID",
        "modify requires a non-empty ClientOrderId",
        [],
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
    "batch_create item without price": (
        lambda: batch_create_orders_to_proto(
            items=[LIMIT, {**LIMIT, "price": None}], quantity_scale=8
        ),
        "ERROR_CODE_BAD_PRICE",
        "items[1].limit orders require price",
        [("items[1].limit_gtc.price_ticks", "positive")],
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
        [],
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
        [],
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
        [("order.limit_gtd.expire_at", "required")],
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
        [],
        False,
    ),
    "attached LIMIT child without limit_price": (
        _risk("buy", {"take_profit": {"trigger_price": "110", "order_type": "limit"}}),
        "ERROR_CODE_BAD_PRICE",
        "take_profit LIMIT child requires limit_price",
        [],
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
        [],
        False,
    ),
    "attached trailing with a maximum on a buy": (
        _risk("buy", {"trailing_stop": {"trailing_distance_bps": 100, "limit_price": "105"}}),
        "ERROR_CODE_TRAILING_CHILD_NOT_MARKET",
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
        [],
        False,
    ),
    "attached trailing bps 0 keeps its code": (
        _risk("buy", {"trailing_stop": {"trailing_distance_bps": 100, "max_slippage_bps": 0}}),
        "ERROR_CODE_SLIPPAGE_BPS_INVALID",
        "max_slippage_bps must be between 1 and 10000",
        [],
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
        [],
        False,
    ),
    "batch_replace 51 items": (
        lambda: validate_batch_size("batch_replace", 51),
        "ERROR_CODE_BATCH_TOO_LARGE",
        "batch_replace accepts at most 50 items; received 51",
        [],
        False,
    ),
    "batch_cancel 51 items": (
        lambda: validate_batch_size("batch_cancel", 51),
        "ERROR_CODE_BATCH_TOO_LARGE",
        "batch_cancel accepts at most 50 items; received 51",
        [],
        False,
    ),
    "triggers batch_cancel 51 IDs": (
        lambda: batch_cancel_triggers_to_proto(trigger_ids=list(range(1, 52))),
        "ERROR_CODE_BATCH_TOO_LARGE",
        "batch_cancel accepts at most 50 trigger IDs; received 51",
        [],
        False,
    ),
    "triggers batch_cancel sub_account 0": (
        lambda: batch_cancel_triggers_to_proto(trigger_ids=[1], sub_account_id=0),
        "ERROR_CODE_INVALID_ARGUMENT",
        "sub_account_id must be a non-zero ID, not 0",
        [],
        False,
    ),
    "triggers batch_cancel sub_account '11'": (
        lambda: batch_cancel_triggers_to_proto(trigger_ids=[1], sub_account_id="11"),
        "ERROR_CODE_INVALID_ARGUMENT",
        "sub_account_id must be a non-zero ID, not 0",
        [],
        False,
    ),
    "triggers batch_cancel sub_account '1'": (
        lambda: batch_cancel_triggers_to_proto(trigger_ids=[1], sub_account_id="1"),
        "ERROR_CODE_INVALID_ARGUMENT",
        "sub_account_id must be a non-zero ID, not 0",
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
        "order_id must be a base58 string or an integer ID",
        [],
        False,
    ),
    "modify key OrderId(1.5)": (
        _modify(key=OrderId(1.5)),  # type: ignore[arg-type]
        None,
        "order_id must be a base58 string or an integer ID",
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
        [],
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
        [],
        False,
    ),
    "trigger fee_asset label": (
        _trigger(fee_asset="usd"),
        "ERROR_CODE_FEE_ASSET_INVALID",
        "fee_asset must be quote or base",
        [],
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
        [("trigger.strategy.trailing_stop.trigger_price_source", "defined_only")],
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
        [],
        False,
    ),
    "sell trailing with limit_price": (
        _trailing("sell", limit_price="100"),
        "ERROR_CODE_TRAILING_CHILD_NOT_MARKET",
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
    "trigger modify slippage ticks and bps": (
        _modify_trigger(max_slippage_ticks=5, max_slippage_bps=5),
        "ERROR_CODE_SLIPPAGE_BOUNDS_CONFLICT",
        "set at most one of max_slippage_ticks or max_slippage_bps",
        [],
        False,
    ),
    "trigger modify bps 10001 keeps its code": (
        _modify_trigger(max_slippage_bps=10001),
        "ERROR_CODE_SLIPPAGE_BPS_INVALID",
        "max_slippage_bps must be between 1 and 10000",
        [],
        False,
    ),
    # A trigger quantity or price finer than its scale.
    "trigger qty past the scale": (
        _trigger(qty="0.000000001"),
        "ERROR_CODE_QTY_STEP_SIZE",
        "qty supports at most 8 decimal places: 0.000000001",
        [],
        True,
    ),
    "trigger price past the scale": (
        _trigger(trigger_price="90.0000000001"),
        "ERROR_CODE_PRICE_TICK_SIZE",
        "trigger_price supports at most 9 decimal places: 90.0000000001",
        [],
        True,
    ),
    "trigger limit price past the scale": (
        _trigger(order_type="limit", limit_price="89.0000000001"),
        "ERROR_CODE_PRICE_TICK_SIZE",
        "limit_price supports at most 9 decimal places: 89.0000000001",
        [],
        True,
    ),
    "trailing activation past the scale": (
        _trailing("sell", activation_price="99.0000000001"),
        "ERROR_CODE_PRICE_TICK_SIZE",
        "activation_price supports at most 9 decimal places: 99.0000000001",
        [],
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
        [],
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
        [],
        True,
    ),
    "trigger modify price past the scale": (
        _modify_trigger(trigger_price="90.0000000001"),
        "ERROR_CODE_PRICE_TICK_SIZE",
        "trigger_price supports at most 9 decimal places: 90.0000000001",
        [],
        True,
    ),
    "oco qty past the scale": (
        _oco(qty="0.000000001"),
        "ERROR_CODE_QTY_STEP_SIZE",
        "qty supports at most 8 decimal places: 0.000000001",
        [],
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
        [],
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


@pytest.mark.parametrize("name", list(ROWS))
def test_a_local_refusal_carries_the_contract_code(name: str) -> None:
    call, code, message, violations, fractional = ROWS[name]
    with pytest.raises(PolyesterValidationError) as caught:
        call()

    error = caught.value
    assert type(error) is (FractionalDigitsError if fractional else PolyesterValidationError)
    assert str(error) == message
    assert error.code == code
    assert [(v.field_path, v.rule_id) for v in error.violations] == violations
    # A batch item's message names the item; its violation's keeps the field's own.
    assert all(message.endswith(v.message) for v in error.violations)


@pytest.mark.parametrize(
    ("changes", "code", "violations"),
    [
        (
            {"max_slippage_bps": 0},
            "ERROR_CODE_MAX_SLIPPAGE_INVALID",
            [("order.market_ioc.max_slippage_bps", "range")],
        ),
        ({"client_order_id": None, "side": "hold"}, "ERROR_CODE_INVALID_SIDE", []),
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


def test_a_rule_codes_only_its_own_field_and_rule() -> None:
    """A refusal is coded only when its message is exactly the field's rule."""
    when = pure._sdk["_when"]

    def refuse(message: str) -> None:
        raise ValueError(message)

    rule = ("qty must be positive", "ERROR_CODE_BAD_QTY", "order.base_qty_scaled", "positive")
    with pytest.raises(ValueError) as caught:
        when(*rule, refuse, "display_qty must be positive")
    assert getattr(caught.value, "code", None) is None
    with pytest.raises(ValueError) as caught:
        when(*rule, refuse, "qty must be positive")
    assert getattr(caught.value, "code", None) == "ERROR_CODE_BAD_QTY"


def test_a_zero_batch_cancel_sub_account_is_refused_by_one_helper() -> None:
    """One builder makes the coded refusal; the SDK does not read its message."""
    helper = pure._sdk["_batch_cancel_subaccount_id"]
    for value in (0, "1", "11"):
        with pytest.raises(ValueError) as caught:
            helper(value)
        assert str(caught.value) == "sub_account_id must be a non-zero ID, not 0"
        assert getattr(caught.value, "code", None) == "ERROR_CODE_INVALID_ARGUMENT"
    assert helper("2") == 1
    with pytest.raises(ValueError) as caught:
        helper("0OO")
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
            "ERROR_CODE_INVALID_ARGUMENT",
            "sub_account_id must be a non-zero ID, not 0",
        ),
        (
            lambda c: c.triggers.batch_cancel(trigger_ids=["2"], account="1"),
            "ERROR_CODE_INVALID_ARGUMENT",
            "sub_account_id must be a non-zero ID, not 0",
        ),
        (
            lambda c: c.triggers.batch_cancel(trigger_ids=["2"], account="11"),
            "ERROR_CODE_INVALID_ARGUMENT",
            "sub_account_id must be a non-zero ID, not 0",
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
