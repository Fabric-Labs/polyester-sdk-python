"""Decode order-list answers of ``orders.v1.OrdersService`` and
``orders.v1.OrdersReadService``.

Quantities take the pair's base quantity scale from the catalogs (their raw
scaled value when the catalogs do not know the pair) and prices the 1e-9
price scale, as order reads decode them.
"""

from __future__ import annotations

from google.protobuf.message import Message

from polyester.codecs.decode.common import require_id
from polyester.codecs.decode.invariants import ts_ns_from_response
from polyester.codecs.decode.orders import (
    OrderScales,
    PairSymbols,
    _price,
    _qty,
    _risk_leg_from_policy,
    dry_run_result_from_proto,
    pair_scales,
    pair_symbol,
    reject_reason_label,
)
from polyester.codecs.proto_helpers import has_field, proto_enum_name
from polyester.codecs.public_id import id_text
from polyester.errors import PolyesterResponseContractError
from polyester.gen.orders.v1 import orders_pb2, orders_read_pb2
from polyester.models import (
    CancelOrderListResult,
    CreateOrderListResult,
    OrderList,
    OrderListLimit,
    OrderListOco,
    OrderListsPage,
)

# Labels: the contract's names, lowercased, without the LIST_ prefix some
# carry.
_PHASE_LABELS: dict[int, str] = {
    orders_pb2.WAITING_WORKING: "waiting_working",
    orders_pb2.WAITING_SETTLEMENT: "waiting_settlement",
    orders_pb2.PENDING_SUBMITTED: "pending_submitted",
    orders_pb2.LIST_FAILED: "failed",
    orders_pb2.LIST_CANCELED: "canceled",
    orders_pb2.LIST_ENDED: "ended",
}
_FAILURE_STAGE_LABELS: dict[int, str] = {
    orders_read_pb2.LIST_WORKING_REFUSED: "working_refused",
    orders_read_pb2.LIST_ACTIVATION_REFUSED: "activation_refused",
    orders_read_pb2.LIST_PENDING_REFUSED: "pending_refused",
}
_FUNDING_POLICY_LABELS: dict[int, str] = {
    orders_read_pb2.ON_ACTIVATION: "on_activation",
}


def _label(labels: dict[int, str], value: int) -> str:
    """An enum value's label: ``""`` when unset (0), and the number as text
    for a value this SDK does not know, as other enum reads name it."""
    value = int(value)
    if not value:
        return ""
    return labels.get(value, str(value))


def order_list_phase_label(value: int) -> str:
    """An ``OrderListPhase`` as order list reads name it."""
    return _label(_PHASE_LABELS, value)


def _ts_ns(msg: Message, field: str, context: str) -> int | None:
    return ts_ns_from_response(getattr(msg, field), context=context, field_name=field) or None


def _limit_from_proto(
    msg: orders_pb2.OrderListLimit,
    *,
    field: str,
    symbol: str | None,
    symbol_id: int,
    scale: int | None,
) -> OrderListLimit:
    return OrderListLimit(
        side=proto_enum_name(orders_pb2.Side, msg.side),
        qty=_qty(msg.base_qty_scaled, field=field, symbol=symbol, symbol_id=symbol_id, scale=scale),
        price=_price(msg.price_ticks, symbol=symbol) if msg.price_ticks else None,
        post_only=bool(msg.post_only),
        fee_asset=proto_enum_name(orders_pb2.FeeAsset, msg.fee_asset),
    )


def _oco_from_proto(
    msg: orders_pb2.OrderListOco, *, symbol: str | None, symbol_id: int, scale: int | None
) -> OrderListOco:
    return OrderListOco(
        side=proto_enum_name(orders_pb2.Side, msg.side),
        qty=_qty(
            msg.base_qty_scaled,
            field="OrderListOco.base_qty_scaled",
            symbol=symbol,
            symbol_id=symbol_id,
            scale=scale,
        ),
        take_profit=(
            _risk_leg_from_policy(msg.take_profit, symbol=symbol)
            if msg.HasField("take_profit")
            else None
        ),
        stop_loss=(
            _risk_leg_from_policy(msg.stop_loss, symbol=symbol)
            if msg.HasField("stop_loss")
            else None
        ),
    )


def _optional_id(msg: Message, field: str) -> str:
    return id_text(msg, field) if has_field(msg, field) else ""


def order_list_from_proto(
    msg: orders_read_pb2.OrderList,
    *,
    scales: OrderScales | None = None,
    symbols: PairSymbols | None = None,
    operation: str = "OrderList",
) -> OrderList:
    """Decode an order list with its pair's base quantity scale from
    ``scales`` and its pair's name from ``symbols`` (both catalog lookups)."""
    require_id(operation, "order_list_id", msg.order_list_id)
    symbol_id = int(msg.symbol_id)
    symbol = pair_symbol(symbols, symbol_id)
    scale, _ = pair_scales(scales, symbol_id)
    pending = msg.WhichOneof("pending")
    return OrderList(
        order_list_id=id_text(msg, "order_list_id"),
        client_list_id=msg.client_list_id,
        symbol_id=symbol_id,
        symbol=symbol or "",
        created_ts_ns=_ts_ns(msg, "created_at_ts_ns", operation),
        updated_ts_ns=_ts_ns(msg, "updated_at_ts_ns", operation),
        revision=int(msg.revision),
        phase=order_list_phase_label(msg.phase),
        drained=bool(msg.drained),
        working=(
            _limit_from_proto(
                msg.working,
                field="OrderList.working.base_qty_scaled",
                symbol=symbol,
                symbol_id=symbol_id,
                scale=scale,
            )
            if msg.HasField("working")
            else None
        ),
        pending_order=(
            _limit_from_proto(
                msg.pending_order,
                field="OrderList.pending_order.base_qty_scaled",
                symbol=symbol,
                symbol_id=symbol_id,
                scale=scale,
            )
            if pending == "pending_order"
            else None
        ),
        pending_oco=(
            _oco_from_proto(msg.pending_oco, symbol=symbol, symbol_id=symbol_id, scale=scale)
            if pending == "pending_oco"
            else None
        ),
        working_order_id=id_text(msg, "working_order_id"),
        pending_order_id=_optional_id(msg, "pending_order_id"),
        take_profit_trigger_id=_optional_id(msg, "take_profit_trigger_id"),
        stop_loss_trigger_id=_optional_id(msg, "stop_loss_trigger_id"),
        self_trade_prevention_mode=(
            proto_enum_name(orders_pb2.SelfTradePreventionMode, int(msg.stp_mode)) or None
        ),
        failure=(
            reject_reason_label(int(msg.failure))
            if has_field(msg, "failure") and msg.failure
            else None
        ),
        failure_stage=(
            _label(_FAILURE_STAGE_LABELS, msg.failure_stage) or None
            if has_field(msg, "failure_stage")
            else None
        ),
        canceled_by_cancel_all=bool(msg.canceled_by_cancel_all),
        funding_policy=_label(_FUNDING_POLICY_LABELS, msg.funding_policy),
    )


def get_order_list_from_proto(
    msg: orders_read_pb2.GetOrderListResponse,
    *,
    scales: OrderScales | None = None,
    symbols: PairSymbols | None = None,
) -> OrderList:
    # A list that does not exist is refused by the API with its own error,
    # never answered with an empty success.
    if not msg.HasField("order_list"):
        raise PolyesterResponseContractError("GetOrderList", "missing order_list")
    return order_list_from_proto(
        msg.order_list, scales=scales, symbols=symbols, operation="GetOrderList"
    )


def order_lists_page_from_proto(
    msg: orders_read_pb2.ListOrderListsResponse,
    *,
    scales: OrderScales | None = None,
    symbols: PairSymbols | None = None,
) -> OrderListsPage:
    return OrderListsPage(
        order_lists=[
            order_list_from_proto(item, scales=scales, symbols=symbols, operation="ListOrderLists")
            for item in msg.order_lists
        ],
        next_page_token=msg.next_page_token,
    )


def create_order_list_from_proto(
    msg: orders_pb2.CreateOrderListResponse, *, symbols: PairSymbols | None = None
) -> CreateOrderListResult:
    require_id("CreateOrderList", "order_list_id", msg.order_list_id)
    require_id("CreateOrderList", "working_order_id", msg.working_order_id)
    return CreateOrderListResult(
        order_list_id=id_text(msg, "order_list_id"),
        client_list_id=msg.client_list_id,
        symbol_id=int(msg.symbol_id),
        symbol=pair_symbol(symbols, int(msg.symbol_id)) or "",
        working_order_id=id_text(msg, "working_order_id"),
        accepted_ts_ns=_ts_ns(msg, "accepted_at_ts_ns", "CreateOrderList"),
    )


def cancel_order_list_from_proto(
    msg: orders_pb2.CancelOrderListResponse, *, symbols: PairSymbols | None = None
) -> CancelOrderListResult:
    if msg.HasField("dry_run_result"):
        # A dry run's answer: the other fields but the list's ID are empty.
        return CancelOrderListResult(
            order_list_id=id_text(msg, "order_list_id"),
            dry_run_result=dry_run_result_from_proto(msg.dry_run_result),
        )
    require_id("CancelOrderList", "order_list_id", msg.order_list_id)
    return CancelOrderListResult(
        order_list_id=id_text(msg, "order_list_id"),
        revision=int(msg.revision),
        phase=order_list_phase_label(msg.phase),
        drained=bool(msg.drained),
        working_order_id=id_text(msg, "working_order_id"),
        symbol_id=int(msg.symbol_id),
        symbol=pair_symbol(symbols, int(msg.symbol_id)) or "",
        updated_ts_ns=_ts_ns(msg, "updated_at_ts_ns", "CancelOrderList"),
        client_list_id=msg.client_list_id,
    )
