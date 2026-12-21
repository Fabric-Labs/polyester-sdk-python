"""The API's published order-check vectors, run against this SDK's own refusals.

``tests/fixtures/order_check_vectors.json`` is a copy of polyester-proto's
``descriptor/order-check-vectors.json`` (its ``source`` names the commit). Each
vector is a wire request and the code, field path and rule ID the API answers
for it. This test builds the same request through the SDK's encoders
(``orders.create``, ``orders.preview``, ``orders.batch_create``,
``triggers.create`` and ``triggers.create_oco``) and compares code, field path
and rule ID only: messages are the SDK's own.

Every vector has one outcome:

- **match:** the SDK refuses it before sending with the API's code, field path
  and rule ID;
- **sent:** the SDK sends it for the API to answer, as a batch create item's
  own mistake is (listed in ``SENT``);
- **not expressible:** the SDK's inputs cannot state the request (listed in
  ``NOT_EXPRESSIBLE``);
- **mismatch:** the SDK refuses it differently (listed in
  ``EXPECTED_MISMATCH``).

A vector whose outcome is not the one its list gives, a new vector not yet
triaged, and a list entry that names no vector all fail. Each entry is the
vector's ``method:name`` and a short reason. An enum number the API does not
define (99) is given as a label that names nothing, the SDK's way to send an
undefined value.
"""

from __future__ import annotations

import json
from decimal import Decimal
from pathlib import Path
from typing import Any

import pytest

from polyester.codecs.oco import create_oco_to_proto
from polyester.codecs.orders import (
    batch_create_orders_to_proto,
    create_order_to_proto,
    normalize_create_order_request,
    preview_order_to_proto,
)
from polyester.codecs.triggers import create_trigger_to_proto
from polyester.errors import PolyesterValidationError

FIXTURE = Path(__file__).resolve().parents[1] / "fixtures" / "order_check_vectors.json"
VECTORS: list[dict[str, Any]] = json.loads(FIXTURE.read_text())["vectors"]

PAIR = "BTC-USDT"
PAIR_ID = 1
BASE_SCALE = 8
QUOTE_SCALE = 6
PRICE_SCALE = 9

ITEM = "an item's own mistake, sent for the API to reject that item"
NO_CHILD = "the SDK reads a leg without a child as a market child"

# Vectors the SDK sends for the API to answer: method:name and why.
SENT: dict[str, str] = {
    "BatchCreateOrders:side_missing": ITEM,
    "BatchCreateOrders:base_quantity_zero": ITEM,
    "BatchCreateOrders:quote_debit_zero": ITEM,
    "BatchCreateOrders:quote_proceeds_zero": ITEM,
    "BatchCreateOrders:client_order_id_format": ITEM,
    "BatchCreateOrders:sell_fee_in_base": ITEM,
    "BatchCreateOrders:market_slippage_ticks_zero": ITEM,
    "BatchCreateOrders:market_slippage_bps_above_range": ITEM,
    "BatchCreateOrders:gtd_expiry_past": ITEM,
    "BatchCreateOrders:gtd_expiry_missing": ITEM,
    "BatchCreateOrders:limit_price_zero": ITEM,
    "BatchCreateOrders:take_profit_trigger_zero": ITEM,
    "BatchCreateOrders:take_profit_child_zero": ITEM,
    "BatchCreateOrders:stop_loss_trigger_zero": ITEM,
    "BatchCreateOrders:stop_loss_child_zero": ITEM,
    "BatchCreateOrders:trailing_distance_zero": ITEM,
    "BatchCreateOrders:trailing_distance_missing": ITEM,
    "BatchCreateOrders:trailing_slippage_ticks_zero": ITEM,
    "BatchCreateOrders:trailing_slippage_bps_zero": ITEM,
    "BatchCreateOrders:trailing_slippage_bps_above_range": ITEM,
    "BatchCreateOrders:sell_trailing_with_maximum": ITEM,
    "BatchCreateOrders:buy_trailing_without_maximum": ITEM,
    "BatchCreateOrders:quantity_before_sell_base_fee": ITEM,
    "BatchCreateOrders:precise_fee_beside_generic_sizing": ITEM,
    "BatchCreateOrders:leg_trigger_before_oco_shape": ITEM,
    "BatchCreateOrders:order_field_before_leg": ITEM,
    "BatchCreateOrders:quote_debit_on_sell": ITEM,
    "BatchCreateOrders:oco_without_stop": ITEM,
    "BatchCreateOrders:execution_missing": ITEM,
    "BatchCreateOrders:quote_proceeds_on_buy": ITEM,
    "BatchCreateOrders:quote_proceeds_with_attached_risk": ITEM,
    "BatchCreateOrders:sizing_missing": ITEM,
    "BatchCreateOrders:trailing_distance_bps_zero": ITEM,
    "BatchCreateOrders:trailing_distance_bps_above_range": ITEM,
    "BatchCreateOrders:oco_without_take_profit": ITEM,
    "CreateOco:oco_legs_crossed": "the SDK does not check an OCO's leg prices against each other",
}

# Vectors the SDK's inputs cannot state: method:name and why.
NOT_EXPRESSIBLE: dict[str, str] = {
    "CreateOrder:take_profit_child_missing": NO_CHILD,
    "PreviewOrder:take_profit_child_missing": NO_CHILD,
    "BatchCreateOrders:take_profit_child_missing": NO_CHILD,
}

# Vectors the SDK refuses differently today: method:name and what it answers.
EXPECTED_MISMATCH: dict[str, str] = {
    "CreateOrder:side_unknown": "SDK answers INVALID_SIDE, no violation",
    "PreviewOrder:side_unknown": "SDK answers INVALID_SIDE, no violation",
    "BatchCreateOrders:side_unknown": "SDK answers INVALID_SIDE, no violation",
    "CreateOrder:fee_asset_unknown": "SDK refuses it with no code",
    "PreviewOrder:fee_asset_unknown": "SDK refuses it with no code",
    "BatchCreateOrders:fee_asset_unknown": "SDK refuses it with no code",
    "CreateOrder:sell_fee_in_base": "SDK answers FEE_ASSET_NOT_ALLOWED, no violation",
    "PreviewOrder:sell_fee_in_base": "SDK answers FEE_ASSET_NOT_ALLOWED, no violation",
    "CreateOrder:stp_unknown": "SDK answers INVALID_STP_MODE, no violation",
    "PreviewOrder:stp_unknown": "SDK answers INVALID_STP_MODE, no violation",
    "BatchCreateOrders:stp_unknown": "SDK answers INVALID_STP_MODE, no violation",
    "CreateOrder:market_reference_zero": "SDK answers BAD_PRICE, no violation",
    "PreviewOrder:market_reference_zero": "SDK answers BAD_PRICE, no violation",
    "BatchCreateOrders:market_reference_zero": "SDK answers BAD_PRICE, no violation",
    "CreateOrder:trailing_distance_zero": "SDK answers TRAILING_DISTANCE_INVALID, no violation",
    "PreviewOrder:trailing_distance_zero": "SDK answers TRAILING_DISTANCE_INVALID, no violation",
    "CreateOrder:trailing_distance_missing": "SDK answers TRAILING_DISTANCE_INVALID, no violation",
    "PreviewOrder:trailing_distance_missing": "SDK answers TRAILING_DISTANCE_INVALID, no violation",
    "CreateOrder:trailing_slippage_ticks_zero": "SDK answers SLIPPAGE_TICKS_INVALID, no violation",
    "PreviewOrder:trailing_slippage_ticks_zero": "SDK answers SLIPPAGE_TICKS_INVALID, no violation",
    "CreateOrder:trailing_slippage_bps_zero": "SDK answers SLIPPAGE_BPS_INVALID, no violation",
    "PreviewOrder:trailing_slippage_bps_zero": "SDK answers SLIPPAGE_BPS_INVALID, no violation",
    "CreateOrder:trailing_slippage_bps_above_range": (
        "SDK answers MAX_SLIPPAGE_INVALID, no violation"
    ),
    "PreviewOrder:trailing_slippage_bps_above_range": (
        "SDK answers MAX_SLIPPAGE_INVALID, no violation"
    ),
    "CreateOrder:trailing_activation_negative": (
        "SDK answers TRIGGER_ACTIVATION_PRICE_INVALID, no violation"
    ),
    "PreviewOrder:trailing_activation_negative": (
        "SDK answers TRIGGER_ACTIVATION_PRICE_INVALID, no violation"
    ),
    "BatchCreateOrders:trailing_activation_negative": (
        "SDK answers TRIGGER_ACTIVATION_PRICE_INVALID, no violation"
    ),
    "CreateOrder:side_before_quantity": "SDK answers INVALID_SIDE, no violation",
    "PreviewOrder:side_before_quantity": "SDK answers INVALID_SIDE, no violation",
    "BatchCreateOrders:side_before_quantity": "SDK answers INVALID_SIDE, no violation",
    "BatchCreateOrders:quantity_before_unknown_fee": "SDK refuses it with no code",
    "BatchCreateOrders:client_order_id_before_stp": "SDK answers INVALID_STP_MODE, no violation",
    "CreateOrder:fee_before_market_reference": "SDK refuses it with no code",
    "PreviewOrder:fee_before_market_reference": "SDK refuses it with no code",
    "BatchCreateOrders:fee_before_market_reference": "SDK refuses it with no code",
    "CreateOrder:precise_fee_beside_generic_sizing": (
        "SDK answers VALIDATION_ERROR order.max_quote_debit_scaled / buy_only"
    ),
    "PreviewOrder:precise_fee_beside_generic_sizing": (
        "SDK answers VALIDATION_ERROR order.max_quote_debit_scaled / buy_only"
    ),
    "CreateOrder:precise_stp_beside_generic_sizing": (
        "SDK answers VALIDATION_ERROR order.max_quote_debit_scaled / buy_only"
    ),
    "PreviewOrder:precise_stp_beside_generic_sizing": (
        "SDK answers VALIDATION_ERROR order.max_quote_debit_scaled / buy_only"
    ),
    "BatchCreateOrders:precise_stp_beside_generic_sizing": (
        "SDK answers INVALID_STP_MODE, no violation"
    ),
    "BatchCreateOrders:precise_price_beside_negative_display": (
        "SDK answers VALIDATION_ERROR items[1].limit_gtc.display_qty_scaled / non_negative"
    ),
    "CreateOrder:leg_trigger_before_oco_shape": (
        "SDK answers VALIDATION_ERROR order.attached_risk.oco / oco_legs"
    ),
    "PreviewOrder:leg_trigger_before_oco_shape": (
        "SDK answers VALIDATION_ERROR order.attached_risk.oco / oco_legs"
    ),
    "CreateOrder:leg_child_before_source": (
        "SDK answers TRIGGER_PRICE_SOURCE_UNSUPPORTED, take_profit source first"
    ),
    "PreviewOrder:leg_child_before_source": (
        "SDK answers TRIGGER_PRICE_SOURCE_UNSUPPORTED, take_profit source first"
    ),
    "BatchCreateOrders:leg_child_before_source": (
        "SDK answers TRIGGER_PRICE_SOURCE_UNSUPPORTED, take_profit source first"
    ),
    "CreateOrder:trailing_distance_before_source": (
        "SDK answers TRIGGER_PRICE_SOURCE_UNSUPPORTED, trailing_stop source first"
    ),
    "PreviewOrder:trailing_distance_before_source": (
        "SDK answers TRIGGER_PRICE_SOURCE_UNSUPPORTED, trailing_stop source first"
    ),
    "BatchCreateOrders:trailing_distance_before_source": (
        "SDK answers TRIGGER_PRICE_SOURCE_UNSUPPORTED, trailing_stop source first"
    ),
    "CreateOrder:symbol_missing": "SDK answers VALIDATION_ERROR order.symbol_id / required",
    "PreviewOrder:symbol_missing": "SDK answers VALIDATION_ERROR order.symbol_id / required",
    "BatchCreateOrders:symbol_missing": (
        "SDK answers VALIDATION_ERROR items[1].symbol_id / required"
    ),
    "CreateOrder:symbol_before_quantity": "SDK answers VALIDATION_ERROR order.symbol_id / required",
    "PreviewOrder:symbol_before_quantity": (
        "SDK answers VALIDATION_ERROR order.symbol_id / required"
    ),
    "BatchCreateOrders:symbol_before_quantity": (
        "SDK answers VALIDATION_ERROR items[1].symbol_id / required"
    ),
    "CreateOrder:symbol_before_side": "SDK answers VALIDATION_ERROR order.symbol_id / required",
    "PreviewOrder:symbol_before_side": "SDK answers VALIDATION_ERROR order.symbol_id / required",
    "BatchCreateOrders:symbol_before_side": "SDK answers INVALID_SIDE, no violation",
    "BatchCreateOrders:quantity_before_peg_offset": (
        "SDK answers INVALID_PEG items[1].peg / combination"
    ),
    "CreateOrder:trailing_distance_bps_zero": "SDK answers TRAILING_DISTANCE_INVALID, no violation",
    "PreviewOrder:trailing_distance_bps_zero": (
        "SDK answers TRAILING_DISTANCE_INVALID, no violation"
    ),
    "CreateOrder:trailing_distance_bps_above_range": (
        "SDK answers TRAILING_DISTANCE_INVALID, no violation"
    ),
    "PreviewOrder:trailing_distance_bps_above_range": (
        "SDK answers TRAILING_DISTANCE_INVALID, no violation"
    ),
    "BatchCreateOrders:batch_too_large": "SDK answers BATCH_TOO_LARGE, no violation",
    "CreateTrigger:trigger_stop_sell_market_full_slippage": (
        "SDK answers MAX_SLIPPAGE_INVALID, no violation"
    ),
    "CreateTrigger:trigger_sell_fee_in_base": "SDK answers FEE_ASSET_NOT_ALLOWED, no violation",
    "CreateTrigger:trigger_trailing_sell_distance_full": (
        "SDK answers TRAILING_DISTANCE_INVALID, no violation"
    ),
    "CreateTrigger:trigger_twap_duration_short": "SDK answers TWAP_DURATION_INVALID, no violation",
    "CreateTrigger:trigger_twap_interval_above_duration": (
        "SDK answers TWAP_INTERVAL_INVALID, no violation"
    ),
    "CreateTrigger:trigger_pov_side_unknown": "SDK answers INVALID_SIDE, no violation",
    "CreateTrigger:trigger_pov_sell_fee_in_base": "SDK answers FEE_ASSET_NOT_ALLOWED, no violation",
    "CreateTrigger:trigger_pov_fee_asset_unknown": "SDK answers FEE_ASSET_INVALID, no violation",
    "CreateTrigger:trigger_pov_stp_unknown": "SDK answers INVALID_STP_MODE, no violation",
}


class NotExpressible(Exception):
    """The SDK's inputs cannot state this request."""


def _key(vector: dict[str, Any]) -> str:
    return f"{vector['method'].rsplit('/', 1)[-1]}:{vector['name']}"


def _decimal(scaled: str | int, scale: int) -> str:
    return format(Decimal(int(scaled)).scaleb(-scale), "f")


def _label(value: Any) -> str:
    """An enum as the SDK's label: a wire name lowercased, an undefined
    number as a label that names nothing."""
    return str(value).lower()


def _snake(name: str) -> str:
    return "".join(f"_{c.lower()}" if c.isupper() else c for c in name)


# Prices the SDK takes as decimals, its documented input.
_PRICES = {"trigger_price_ticks", "limit_price_ticks", "activation_price_ticks", "price_ticks"}


def _risk(value: Any) -> Any:
    """Attached risk or an OCO leg in the SDK's dict shape: the wire's field
    names in snake case, a price as a decimal, other ticks as integers and
    enums as labels."""
    if isinstance(value, dict):
        out: dict[str, Any] = {}
        for name, item in value.items():
            field = _snake(name)
            if field == "trigger_price_source":
                out[field] = _label(item)
            elif field in _PRICES:
                out[field.removesuffix("_ticks")] = _decimal(item, PRICE_SCALE)
            elif field.endswith("_ticks") and isinstance(item, str):
                out[field] = int(item)
            else:
                out[field] = _risk(item)
        return out
    return value


_EXECUTIONS = {
    "marketIoc": ("market", None),
    "limitGtc": ("limit", "gtc"),
    "limitIoc": ("limit", "ioc"),
    "limitFok": ("limit", "fok"),
    "limitGtd": ("limit", "gtd"),
}
_ORDER_FIELDS = {
    "symbolId",
    "side",
    "baseQtyScaled",
    "maxQuoteDebitScaled",
    "quoteProceedsScaled",
    "clientOrderId",
    "feeAsset",
    "selfTradePreventionMode",
    "attachedRisk",
    "peg",
    *_EXECUTIONS,
}


def _order(intent: dict[str, Any]) -> dict[str, Any]:
    """An ``OrderIntent`` as the SDK's create request."""
    unknown = set(intent) - _ORDER_FIELDS
    if unknown:
        raise NotExpressible(f"no input for {sorted(unknown)}")
    request: dict[str, Any] = {"client_order_id": intent.get("clientOrderId")}
    if "symbolId" in intent:
        request["symbol_id"] = intent["symbolId"]
        if intent["symbolId"] == PAIR_ID:
            request["symbol"] = PAIR
    if "side" in intent:
        request["side"] = _label(intent["side"])
    for wire, field, scale in (
        ("baseQtyScaled", "qty", BASE_SCALE),
        ("maxQuoteDebitScaled", "max_quote_debit", QUOTE_SCALE),
        ("quoteProceedsScaled", "quote_proceeds", QUOTE_SCALE),
    ):
        if wire in intent:
            request[field] = _decimal(intent[wire], scale)
    for wire, field in (
        ("feeAsset", "fee_asset"),
        ("selfTradePreventionMode", "self_trade_prevention_mode"),
    ):
        if wire in intent:
            request[field] = _label(intent[wire])
    if "attachedRisk" in intent:
        risk = intent["attachedRisk"]
        for leg in ("takeProfit", "stopLoss"):
            if leg in risk and "child" not in risk[leg]:
                # The SDK reads a leg without a child as a market child.
                raise NotExpressible(f"attached {leg} without a child")
        request["attached_risk"] = _risk(risk)
    if "peg" in intent:
        peg = intent["peg"]
        request["peg"] = {
            **({"reference": _label(peg["reference"])} if "reference" in peg else {}),
            **(
                {"offset_increments": int(peg["offsetIncrements"])}
                if "offsetIncrements" in peg
                else {}
            ),
        }
    executions = [name for name in _EXECUTIONS if name in intent]
    if len(executions) > 1:
        raise NotExpressible("two executions")
    if executions:
        name = executions[0]
        order_type, tif = _EXECUTIONS[name]
        request["order_type"] = order_type
        if tif is not None:
            request["tif"] = tif
        execution = intent[name]
        if "priceTicks" in execution:
            request["price"] = _decimal(execution["priceTicks"], PRICE_SCALE)
        if "postOnly" in execution:
            request["post_only"] = execution["postOnly"]
        if "displayQtyScaled" in execution:
            request["display_qty"] = _decimal(execution["displayQtyScaled"], BASE_SCALE)
        if "expireAt" in execution:
            request["expires_at"] = execution["expireAt"]
        if "clientRefPriceTicks" in execution:
            request["market_client_ref_price"] = _decimal(
                execution["clientRefPriceTicks"], PRICE_SCALE
            )
        for wire, field in (
            ("maxSlippageTicks", "max_slippage_ticks"),
            ("maxSlippageBps", "max_slippage_bps"),
        ):
            if wire in execution:
                request[field] = int(execution[wire])
    return {name: value for name, value in request.items() if value is not None}


_STRATEGIES = {
    "stopLoss": "stop_loss",
    "takeProfit": "take_profit",
    "trailingStop": "trailing_stop",
    "twap": "twap",
    "pov": "pov",
}


def _trigger(intent: dict[str, Any]) -> dict[str, Any]:
    """A ``TriggerIntent`` as the SDK's trigger create arguments."""
    strategies = [name for name in _STRATEGIES if name in intent]
    if len(strategies) != 1:
        raise NotExpressible("not one strategy")
    name = strategies[0]
    strategy = intent[name]
    args: dict[str, Any] = {
        "symbol": PAIR,
        "symbol_id": intent["symbolId"],
        "trigger_type": _STRATEGIES[name],
        "side": _label(strategy["side"]) if "side" in strategy else None,
        "qty": _decimal(intent["qtyScaled"], BASE_SCALE),
        "client_trigger_id": intent.get("clientTriggerId"),
        "quantity_scale": BASE_SCALE,
    }
    if "feeAsset" in intent:
        args["fee_asset"] = _label(intent["feeAsset"])
    if "selfTradePreventionMode" in intent:
        args["self_trade_prevention_mode"] = _label(intent["selfTradePreventionMode"])
    prices = {
        "triggerPriceTicks": "trigger_price",
        "limitPriceTicks": "limit_price",
        "activationPriceTicks": "activation_price",
    }
    for wire, field in prices.items():
        if wire in strategy:
            args[field] = _decimal(strategy[wire], PRICE_SCALE)
    numbers = {
        "trailingDistanceTicks": "trailing_distance_ticks",
        "trailingDistanceBps": "trailing_distance_bps",
        "maxSlippageTicks": "max_slippage_ticks",
        "maxSlippageBps": "max_slippage_bps",
        "participationRateBps": "pov_participation_rate_bps",
    }
    for wire, field in numbers.items():
        if wire in strategy:
            args[field] = int(strategy[wire])
    if "durationMs" in strategy:
        args["twap_duration_ms" if name == "twap" else "pov_duration_ms"] = int(
            strategy["durationMs"]
        )
    if "sliceIntervalMs" in strategy:
        args["twap_slice_interval_ms"] = int(strategy["sliceIntervalMs"])
    if "triggerPriceSource" in strategy:
        args["trigger_price_source"] = _label(strategy["triggerPriceSource"])
    # The child execution of a stop-loss or take-profit, or a TWAP's slices.
    child = strategy.get("child", strategy)
    if "marketIoc" in child:
        args["order_type"] = "market"
        for wire, field in (
            ("maxSlippageTicks", "max_slippage_ticks"),
            ("maxSlippageBps", "max_slippage_bps"),
        ):
            if wire in child["marketIoc"]:
                args[field] = int(child["marketIoc"][wire])
    elif "limitGtc" in child:
        args["order_type"] = "limit"
        args["limit_price"] = _decimal(child["limitGtc"]["priceTicks"], PRICE_SCALE)
    return args


def _build(vector: dict[str, Any]) -> None:
    """Encode the vector's request as the SDK does, raising its refusal."""
    method = vector["method"].rsplit("/", 1)[-1]
    request = vector["request"]
    scales = {"quantity_scale": BASE_SCALE, "quote_quantity_scale": QUOTE_SCALE}
    if method in ("CreateOrder", "PreviewOrder"):
        encode = create_order_to_proto if method == "CreateOrder" else preview_order_to_proto
        encode(normalize_create_order_request(_order(request["order"])), **scales)
    elif method == "BatchCreateOrders":
        items = [_order(item) for item in request["items"]]
        batch_create_orders_to_proto(
            items=items,
            # A request ID left out is empty on the wire; the SDK generates
            # one only when given none.
            request_id=request.get("requestId", ""),
            item_scales=[(BASE_SCALE, QUOTE_SCALE)] * len(items),
        )
    elif method == "CreateTrigger":
        create_trigger_to_proto(**_trigger(request["trigger"]))
    elif method == "CreateOco":
        oco = request["oco"]
        create_oco_to_proto(
            symbol=PAIR,
            symbol_id=oco["symbolId"],
            side=_label(oco["side"]),
            qty=_decimal(oco["qtyScaled"], BASE_SCALE),
            take_profit=_risk(oco["takeProfit"]),
            stop_loss=_risk(oco["stopLoss"]),
            quantity_scale=BASE_SCALE,
            client_list_id=oco.get("clientListId"),
        )
    else:
        raise NotExpressible(f"no SDK call for {method}")


def _short(code: str | None) -> str:
    return (code or "").removeprefix("ERROR_CODE_")


def outcome(vector: dict[str, Any]) -> tuple[str, str]:
    """``(outcome, what the SDK did)`` for ``vector``."""
    try:
        _build(vector)
    except NotExpressible as exc:
        return "not expressible", str(exc)
    except PolyesterValidationError as exc:
        first = exc.violations[0] if exc.violations else None
        got = (
            _short(exc.code),
            first.field_path if first else "",
            first.rule_id if first else "",
        )
        want = (vector["code"], vector["field_path"], vector["rule_id"])
        if got == want:
            return "match", ""
        return "mismatch", "SDK {} {} / {}".format(*got)
    return "sent", "encoded"


LISTS = {"sent": SENT, "not expressible": NOT_EXPRESSIBLE, "mismatch": EXPECTED_MISMATCH}


def test_the_vendored_vectors_are_the_published_set() -> None:
    names = [_key(vector) for vector in VECTORS]
    assert len(names) == len(set(names)), "two vectors share a method and name"
    for vector in VECTORS:
        assert set(vector) - {"item"} == {
            "name",
            "method",
            "request",
            "code",
            "field_path",
            "rule_id",
        }


def test_every_list_entry_names_a_vector_and_no_vector_is_listed_twice() -> None:
    names = {_key(vector) for vector in VECTORS}
    listed = [name for entries in LISTS.values() for name in entries]
    assert sorted(set(listed) - names) == [], "entries that name no vector"
    assert len(listed) == len(set(listed)), "a vector listed twice"
    assert all(reason.strip() for entries in LISTS.values() for reason in entries.values())


@pytest.mark.parametrize("vector", VECTORS, ids=_key)
def test_each_vector_answers_as_its_triage_says(vector: dict[str, Any]) -> None:
    key = _key(vector)
    got, detail = outcome(vector)
    listed = next((kind for kind, entries in LISTS.items() if key in entries), "match")
    assert got == listed, f"{key}: {got} ({detail}), triaged as {listed}"
