"""Encode order-list requests for ``orders.v1.OrdersService`` and
``orders.v1.OrdersReadService``.

The amounts, the take-profit and stop-loss legs and the labels are checked and
encoded with ``polyester.pure``'s rules, as an order's and an OCO's are: a
working or pending limit as an order's limit price and quantity, and the
pending OCO's legs as an order's attached take-profit and stop-loss.
"""

from __future__ import annotations

import uuid
from collections.abc import Mapping
from typing import Any

from polyester.codecs.oco import _leg_input, validate_client_list_id
from polyester.codecs.orders import FEE_ASSET_TO_PROTO, ORDER_SIDE_TO_PROTO
from polyester.codecs.pure_bridge import call, message, pure
from polyester.codecs.refusal_codes import BAD_PRICE, BAD_QTY, INVALID_SIDE, validation_refusal
from polyester.errors import PolyesterValidationError
from polyester.gen.orders.v1 import orders_pb2, orders_read_pb2
from polyester.models.trading import OrderFieldViolation, OrderListLimit, OrderListOco

# ``orders.list_order_lists``'s ``phase`` labels, as order list reads name them.
ORDER_LIST_PHASE_TO_PROTO: dict[str, orders_pb2.OrderListPhase] = {
    "waiting_working": orders_pb2.WAITING_WORKING,
    "waiting_settlement": orders_pb2.WAITING_SETTLEMENT,
    "pending_submitted": orders_pb2.PENDING_SUBMITTED,
    "failed": orders_pb2.LIST_FAILED,
    "canceled": orders_pb2.LIST_CANCELED,
    "ended": orders_pb2.LIST_ENDED,
}

_LIMIT_KEYS = frozenset({"side", "qty", "price", "post_only", "fee_asset"})
_OCO_KEYS = frozenset({"side", "qty", "take_profit", "stop_loss"})


def generate_client_list_id() -> str:
    """A fresh ``client_list_id`` for a create that leaves it out."""
    return f"ol-{uuid.uuid4().hex[:12]}"


def _fields(value: object, model: type, keys: frozenset[str], field: str) -> dict[str, Any]:
    """``value``, a model or a dict of its keys, as a dict without the keys
    left unset (``None``)."""
    if isinstance(value, model):
        data = {key: getattr(value, key) for key in keys}
        if isinstance(value, OrderListLimit) and not value.fee_asset:
            data["fee_asset"] = None
        return {key: item for key, item in data.items() if item is not None}
    if not isinstance(value, Mapping):
        raise PolyesterValidationError(
            f"{field} must be a {model.__name__} or a dict, not {type(value).__name__}"
        )
    unknown = sorted(str(key) for key in value if key not in keys)
    if unknown:
        raise PolyesterValidationError(f"{field} has unsupported fields: {', '.join(unknown)}")
    return {str(key): item for key, item in value.items() if item is not None}


def _side(value: object, field: str) -> str:
    key = value.lower() if isinstance(value, str) else ""
    if key not in ORDER_SIDE_TO_PROTO:
        code = INVALID_SIDE if isinstance(value, str) else None
        raise PolyesterValidationError(f"{field}.side must be buy or sell", code=code)
    return ORDER_SIDE_TO_PROTO[key]


def _required(value: object, field: str, path: str, code: str) -> None:
    """A missing amount, refused as a limit order without a price is: with
    ``code`` and ``path``'s ``positive`` violation."""
    if value is None:
        text = f"{field} is required"
        raise PolyesterValidationError(
            text,
            code=code,
            violations=[OrderFieldViolation(field_path=path, rule_id="positive", message=text)],
        )


def _qty_scaled(
    value: object, field: str, path: str, *, symbol: str | None, symbol_id: int, scale: int
) -> int:
    """A base quantity at the pair's scale, refused as an order's ``qty`` is:
    not positive ``ERROR_CODE_BAD_QTY``, off the pair's step
    ``ERROR_CODE_QTY_STEP_SIZE``."""
    _required(value, field, path, BAD_QTY)
    return int(
        call(
            pure._order_amount,
            pure._QTY_STEP_SIZE,
            BAD_QTY,
            path,
            field,
            value,
            pure._resolve_qty_scaled,
            value,
            scale,
            field,
            symbol,
            symbol_id,
        )
    )


def _price_ticks(value: object, field: str, path: str, *, symbol: str | None) -> int:
    """A limit price in 1e-9 ticks, refused as an order's ``price`` is: not
    positive ``ERROR_CODE_BAD_PRICE``, off the 1e-9 grid
    ``ERROR_CODE_PRICE_TICK_SIZE``."""
    _required(value, field, path, BAD_PRICE)
    return int(
        call(
            pure._order_amount,
            pure._PRICE_TICK_SIZE,
            BAD_PRICE,
            path,
            field,
            value,
            pure._resolve_price_ticks,
            value,
            field,
            symbol,
            True,
        )
    )


def _limit_to_json(
    value: object, field: str, *, symbol: str | None, symbol_id: int, scale: int
) -> dict[str, Any]:
    data = _fields(value, OrderListLimit, _LIMIT_KEYS, field)
    limit: dict[str, Any] = {"side": _side(data.get("side"), field)}
    limit["baseQtyScaled"] = str(
        _qty_scaled(
            data.get("qty"),
            f"{field}.qty",
            f"{field}.base_qty_scaled",
            symbol=symbol,
            symbol_id=symbol_id,
            scale=scale,
        )
    )
    limit["priceTicks"] = str(
        _price_ticks(data.get("price"), f"{field}.price", f"{field}.price_ticks", symbol=symbol)
    )
    post_only = data.get("post_only", False)
    if not isinstance(post_only, bool):
        raise PolyesterValidationError(f"{field}.post_only must be a bool")
    if post_only:
        limit["postOnly"] = True
    fee_asset = data.get("fee_asset")
    if fee_asset is not None:
        key = fee_asset.lower() if isinstance(fee_asset, str) else ""
        if key not in FEE_ASSET_TO_PROTO:
            raise PolyesterValidationError(f"{field}.fee_asset must be quote or base")
        limit["feeAsset"] = FEE_ASSET_TO_PROTO[key]
    return limit


def _oco_to_json(
    value: object, *, symbol: str | None, symbol_id: int, scale: int
) -> dict[str, Any]:
    field = "pending_oco"
    data = _fields(value, OrderListOco, _OCO_KEYS, field)
    oco: dict[str, Any] = {"side": _side(data.get("side"), field)}
    oco["baseQtyScaled"] = str(
        _qty_scaled(
            data.get("qty"),
            f"{field}.qty",
            f"{field}.base_qty_scaled",
            symbol=symbol,
            symbol_id=symbol_id,
            scale=scale,
        )
    )
    for key in ("take_profit", "stop_loss"):
        leg = data.get(key)
        if leg is None:
            raise validation_refusal(
                f"{field} requires {key}",
                f"{field}.{key}",
                "required",
                request=orders_pb2.CreateOrderListRequest,
            )
        # The legs of an order's attached risk and of an OCO: a refused trigger
        # price answers TRIGGER_PRICE_INVALID and a refused limit price BAD_PRICE.
        oco["takeProfit" if key == "take_profit" else "stopLoss"] = call(
            pure._risk_leg,
            _leg_input(leg),
            key,
            symbol,
            field,
            pure._TRIGGER_PRICE_INVALID,
            pure._BAD_PRICE,
        )
    return oco


def order_list_quantities(working: object, pending_order: object, pending_oco: object) -> list[Any]:
    """The base quantities a create gives, read to resolve the pair's scale:
    a ``Quantity`` must carry the pair's scale."""
    values = []
    for value in (working, pending_order, pending_oco):
        if isinstance(value, OrderListLimit | OrderListOco):
            values.append(value.qty)
        elif isinstance(value, Mapping):
            values.append(value.get("qty"))
    return [value for value in values if value is not None]


def check_create_order_list_head(
    *,
    pending_order: object,
    pending_oco: object,
    client_list_id: object,
    self_trade_prevention_mode: object,
) -> tuple[str, str | None]:
    """Check what a create needs no market for, as the contract's request
    validation does, and return its ``client_list_id`` (generated when left
    out) and the self-trade prevention mode's wire name (``None`` when left
    out).

    Neither or both of ``pending_order`` and ``pending_oco`` raise
    :class:`PolyesterValidationError` with ``ERROR_CODE_VALIDATION_ERROR`` at
    ``pending`` (``required``). ``decrement`` raises it with
    ``ERROR_CODE_STP_MODE_NOT_ALLOWED`` and a mode the contract does not name
    with ``ERROR_CODE_INVALID_STP_MODE``, as the API answers both. A given
    ``client_list_id`` follows the OCO rule (see
    :func:`~polyester.codecs.oco.validate_client_list_id`) and is sent
    unchanged.
    """
    mode = None
    if self_trade_prevention_mode is not None:
        mode = call(pure._stp_mode, self_trade_prevention_mode)
        if mode == "DECREMENT":
            # A mode the contract names but an order list does not allow, as
            # the API answers it, apart from one it does not name above.
            raise PolyesterValidationError(
                "self_trade_prevention_mode of an order list must be expire_taker, "
                "expire_maker or expire_both, not decrement",
                code="ERROR_CODE_STP_MODE_NOT_ALLOWED",
            )
    if (pending_order is None) == (pending_oco is None):
        raise validation_refusal(
            "orders.create_order_list takes exactly one of pending_order or pending_oco",
            "pending",
            "required",
            request=orders_pb2.CreateOrderListRequest,
        )
    key = (
        generate_client_list_id()
        if client_list_id is None
        else validate_client_list_id(client_list_id)
    )
    return key, mode


def create_order_list_to_proto(
    *,
    symbol: str | None,
    symbol_id: int,
    quantity_scale: int,
    client_list_id: str,
    working: OrderListLimit | Mapping[str, Any],
    pending_order: OrderListLimit | Mapping[str, Any] | None,
    pending_oco: OrderListOco | Mapping[str, Any] | None,
    stp_mode: str | None,
    sub_account_id: int | None,
) -> orders_pb2.CreateOrderListRequest:
    """Encode a create whose head :func:`check_create_order_list_head`
    checked, on the resolved pair: quantities at ``quantity_scale``, prices
    at the 1e-9 price scale."""
    built: dict[str, Any] = {
        "symbolId": symbol_id,
        "clientListId": client_list_id,
        "working": _limit_to_json(
            working, "working", symbol=symbol, symbol_id=symbol_id, scale=quantity_scale
        ),
    }
    if pending_order is not None:
        built["pendingOrder"] = _limit_to_json(
            pending_order, "pending_order", symbol=symbol, symbol_id=symbol_id, scale=quantity_scale
        )
    else:
        built["pendingOco"] = _oco_to_json(
            pending_oco, symbol=symbol, symbol_id=symbol_id, scale=quantity_scale
        )
    if stp_mode is not None:
        built["stpMode"] = stp_mode
    request = message(built, orders_pb2.CreateOrderListRequest())
    if sub_account_id is not None:
        request.subaccount_id = sub_account_id
    return request


def order_list_phase_to_proto(phase: object) -> orders_pb2.OrderListPhase:
    """``orders.list_order_lists``'s ``phase``, a label as order list reads
    name it, in any case. Any other value is refused rather than read as
    every phase."""
    key = phase.lower() if isinstance(phase, str) else ""
    if key not in ORDER_LIST_PHASE_TO_PROTO:
        raise PolyesterValidationError(
            "phase must be waiting_working, waiting_settlement, pending_submitted, "
            "failed, canceled or ended"
        )
    return ORDER_LIST_PHASE_TO_PROTO[key]


def refuse_order_list_selector(order_list_id: object, client_list_id: object) -> None:
    """``orders.get_order_list`` takes exactly one of ``order_list_id`` and
    ``client_list_id``: neither or both raise
    :class:`PolyesterValidationError` with ``ERROR_CODE_VALIDATION_ERROR`` at
    ``selector`` (``required``)."""
    if (order_list_id is None) == (client_list_id is None):
        raise validation_refusal(
            "orders.get_order_list takes exactly one of order_list_id or client_list_id",
            "selector",
            "required",
            request=orders_read_pb2.GetOrderListRequest,
        )
