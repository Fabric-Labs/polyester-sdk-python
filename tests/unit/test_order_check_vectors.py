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

import copy
import json
from decimal import Decimal
from pathlib import Path
from typing import Any

import pytest

from polyester import Price
from polyester.codecs.oco import create_oco_to_proto
from polyester.codecs.orders import (
    batch_create_orders_to_proto,
    create_order_to_proto,
    normalize_create_order_request,
    preview_order_to_proto,
)
from polyester.codecs.pure_bridge import call
from polyester.codecs.triggers import create_trigger_to_proto
from polyester.errors import PolyesterValidationError
from polyester.pure import polyester as pure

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
    "BatchCreateOrders:client_order_id_reserved_for_triggers": ITEM,
    "BatchCreateOrders:client_order_id_reserved_for_liquidations": ITEM,
    "BatchCreateOrders:client_order_id_reserved_before_fee": ITEM,
    "BatchCreateOrders:client_order_id_reserved_before_price": ITEM,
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
EXPECTED_MISMATCH: dict[str, str] = {}


class NotExpressible(Exception):
    """The SDK's inputs cannot state this request."""


def _key(vector: dict[str, Any]) -> str:
    return f"{vector['method'].rsplit('/', 1)[-1]}:{vector['name']}"


def _decimal(scaled: str | int, scale: int) -> str:
    return format(Decimal(int(scaled)).scaleb(-scale), "f")


def _price(ticks: str | int, in_ticks: bool) -> str | Price:
    """A price as a decimal, the SDK's documented input, or in ticks."""
    return Price.from_ticks(int(ticks)) if in_ticks else _decimal(ticks, PRICE_SCALE)


def _label(value: Any) -> str:
    """An enum as the SDK's label: a wire name lowercased, an undefined
    number as a label that names nothing."""
    return str(value).lower()


def _snake(name: str) -> str:
    return "".join(f"_{c.lower()}" if c.isupper() else c for c in name)


# Prices the SDK takes as decimals or as their own ticks field.
_PRICES = {"trigger_price_ticks", "limit_price_ticks", "activation_price_ticks", "price_ticks"}


def _risk(value: Any, in_ticks: bool = False) -> Any:
    """Attached risk or an OCO leg in the SDK's dict shape: the wire's field
    names in snake case, a price as a decimal (or, in_ticks, its ticks field
    as the wire's string), other ticks as integers and enums as labels."""
    if isinstance(value, dict):
        out: dict[str, Any] = {}
        for name, item in value.items():
            field = _snake(name)
            if field == "trigger_price_source":
                out[field] = _label(item)
            elif field in _PRICES and in_ticks:
                out[field] = item
            elif field in _PRICES:
                out[field.removesuffix("_ticks")] = _decimal(item, PRICE_SCALE)
            elif field.endswith("_ticks") and isinstance(item, str):
                out[field] = int(item)
            else:
                out[field] = _risk(item, in_ticks)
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


def _order(intent: dict[str, Any], in_ticks: bool = False) -> dict[str, Any]:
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
        request["attached_risk"] = _risk(risk, in_ticks)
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
            request["price"] = _price(execution["priceTicks"], in_ticks)
        if "postOnly" in execution:
            request["post_only"] = execution["postOnly"]
        if "displayQtyScaled" in execution:
            request["display_qty"] = _decimal(execution["displayQtyScaled"], BASE_SCALE)
        if "expireAt" in execution:
            request["expires_at"] = execution["expireAt"]
        if "clientRefPriceTicks" in execution:
            request["market_client_ref_price"] = _price(execution["clientRefPriceTicks"], in_ticks)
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


def _trigger(intent: dict[str, Any], in_ticks: bool = False) -> dict[str, Any]:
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
            args[field] = _price(strategy[wire], in_ticks)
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
        args["limit_price"] = _price(child["limitGtc"]["priceTicks"], in_ticks)
    return args


# The forms a caller can also state a vector's request in, each driven too:
# a missing symbol_id given as 0, which the wire reads as missing, through the
# codecs and through polyester.pure's orders.create, a bot's only way to leave
# the market out; and every price in ticks, an attached-risk or OCO price as its
# own ticks field (with the wire's string) and any other as Price.from_ticks.
DECIMAL, SYMBOL_ID_0, PURE_SYMBOL_ID_0, TICKS = (
    "decimal",
    "symbol_id 0",
    "pure symbol_id 0",
    "ticks",
)
_ORDER_METHODS = ("CreateOrder", "PreviewOrder", "BatchCreateOrders")
_WIRE_PRICES = {"triggerPriceTicks", "limitPriceTicks", "activationPriceTicks", "priceTicks"}
_WIRE_PRICES |= {"clientRefPriceTicks"}
# A market for polyester.pure's orders.create: the vectors' pair.
MARKET = {
    "symbol": PAIR,
    "symbol_id": PAIR_ID,
    "base_quantity_scale": BASE_SCALE,
    "quote_quantity_scale": QUOTE_SCALE,
}


def _orders(request: dict[str, Any]) -> list[dict[str, Any]]:
    return [request["order"]] if "order" in request else list(request.get("items", []))


def _has_price(value: Any) -> bool:
    if isinstance(value, dict):
        return any(k in _WIRE_PRICES or _has_price(v) for k, v in value.items())
    return isinstance(value, list) and any(_has_price(v) for v in value)


def _forms(vector: dict[str, Any]) -> list[str]:
    """The forms other than the decimal one that ``vector`` is driven in."""
    method = vector["method"].rsplit("/", 1)[-1]
    forms = []
    if method in _ORDER_METHODS and any("symbolId" not in o for o in _orders(vector["request"])):
        forms.append(SYMBOL_ID_0)
        if method != "BatchCreateOrders":
            forms.append(PURE_SYMBOL_ID_0)
    if _has_price(vector["request"]):
        forms.append(TICKS)
    return forms


def _build(vector: dict[str, Any], form: str = DECIMAL) -> None:
    """Encode the vector's request in ``form`` as the SDK does, raising its refusal."""
    method = vector["method"].rsplit("/", 1)[-1]
    request = vector["request"]
    in_ticks = form == TICKS
    if form in (SYMBOL_ID_0, PURE_SYMBOL_ID_0):
        request = copy.deepcopy(request)
        for order in _orders(request):
            order.setdefault("symbolId", 0)
    if form == PURE_SYMBOL_ID_0:
        # The host assigns a bot's client order ID.
        order = {k: v for k, v in _order(request["order"]).items() if k != "client_order_id"}
        call(pure.orders.create, MARKET, **order)
        return
    scales = {"quantity_scale": BASE_SCALE, "quote_quantity_scale": QUOTE_SCALE}
    if method in ("CreateOrder", "PreviewOrder"):
        encode = create_order_to_proto if method == "CreateOrder" else preview_order_to_proto
        encode(normalize_create_order_request(_order(request["order"], in_ticks)), **scales)
    elif method == "BatchCreateOrders":
        items = [_order(item, in_ticks) for item in request["items"]]
        batch_create_orders_to_proto(
            items=items,
            # A request ID left out is empty on the wire; the SDK generates
            # one only when given none.
            request_id=request.get("requestId", ""),
            item_scales=[(BASE_SCALE, QUOTE_SCALE)] * len(items),
        )
    elif method == "CreateTrigger":
        create_trigger_to_proto(**_trigger(request["trigger"], in_ticks))
    elif method == "CreateOco":
        oco = request["oco"]
        create_oco_to_proto(
            symbol=PAIR,
            symbol_id=oco["symbolId"],
            side=_label(oco["side"]),
            qty=_decimal(oco["qtyScaled"], BASE_SCALE),
            take_profit=_risk(oco["takeProfit"], in_ticks),
            stop_loss=_risk(oco["stopLoss"], in_ticks),
            quantity_scale=BASE_SCALE,
            client_list_id=oco.get("clientListId"),
        )
    else:
        raise NotExpressible(f"no SDK call for {method}")


def _short(code: str | None) -> str:
    return (code or "").removeprefix("ERROR_CODE_")


def outcome(vector: dict[str, Any], form: str = DECIMAL) -> tuple[str, str]:
    """``(outcome, what the SDK did)`` for ``vector`` in ``form``."""
    try:
        _build(vector, form)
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


# Vectors whose request in another form answers otherwise than in the decimal
# form: form, then method:name, its outcome and why.
TICKS_ITEM = (
    "sent",
    "a batch item's negative ticks are sent for the API to reject that item; "
    "a signed decimal is refused before sending",
)
FORM_TRIAGE: dict[str, dict[str, tuple[str, str]]] = {
    TICKS: {
        "BatchCreateOrders:trailing_activation_negative": TICKS_ITEM,
        "BatchCreateOrders:trailing_limit_negative": TICKS_ITEM,
    },
}

FORM_CASES = [(vector, form) for vector in VECTORS for form in _forms(vector)]


def _form_id(case: tuple[dict[str, Any], str]) -> str:
    return f"{_key(case[0])} [{case[1]}]"


def test_every_form_entry_names_a_vector_driven_in_that_form() -> None:
    driven = {(form, _key(vector)) for vector, form in FORM_CASES}
    listed = {(form, key) for form, entries in FORM_TRIAGE.items() for key in entries}
    assert sorted(listed - driven) == [], "entries that name no vector driven in that form"
    assert all(reason.strip() for entries in FORM_TRIAGE.values() for _, reason in entries.values())


@pytest.mark.parametrize("case", FORM_CASES, ids=[_form_id(case) for case in FORM_CASES])
def test_each_form_answers_as_the_vector(case: tuple[dict[str, Any], str]) -> None:
    vector, form = case
    key = _key(vector)
    got, detail = outcome(vector, form)
    listed = next((kind for kind, entries in LISTS.items() if key in entries), "match")
    want = FORM_TRIAGE.get(form, {}).get(key, (listed, ""))[0]
    assert got == want, f"{key} [{form}]: {got} ({detail}), triaged as {want}"
