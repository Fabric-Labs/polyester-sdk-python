"""Decoders for the private WebSocket order stream (``privatews.v1``)."""

from __future__ import annotations

from collections.abc import Iterable

from polyester.codecs.decode.common import required_id_text
from polyester.codecs.decode.invariants import qty_scaled_from_response
from polyester.codecs.decode.orders import (
    OrderScales,
    PairSymbols,
    cancel_reason_label,
    pair_scales,
    pair_symbol,
    reject_reason_label,
    require_order_ids,
    scaled_order_from_proto,
)
from polyester.codecs.proto_helpers import proto_enum_name
from polyester.codecs.public_id import id_text, id_texts
from polyester.errors import PolyesterResponseContractError
from polyester.gen.orders.v1 import orders_pb2
from polyester.gen.orders.v1.orders_read_pb2 import Fill as FillPb
from polyester.gen.orders.v1.orders_read_pb2 import Order as OrderPb
from polyester.gen.privatews.v1 import private_ws_pb2
from polyester.models.private_orders import (
    PrivateOrderCommandOutcome,
    PrivateOrderEvent,
    PrivateOrderFill,
    PrivateOrdersUnit,
)
from polyester.models.trading import Order
from polyester.types.money import Price, Quantity


def private_orders_from_proto(
    orders: Iterable[OrderPb],
    *,
    scales: OrderScales | None = None,
    symbols: PairSymbols | None = None,
) -> list[Order]:
    """Decode stream orders with the same decoder as the order reads. An
    order without its ID is refused, as a read refuses it: the stream keys
    its view by order ID, so a snapshot or unit naming none is not applied."""
    decoded = []
    for item in orders:
        require_order_ids("Order", item)
        decoded.append(scaled_order_from_proto(item, scales, symbols))
    return decoded


def stale_order_ids_from_proto(msg: private_ws_pb2.Unavailable) -> list[str]:
    """Public IDs of the orders an ``ORDER_UNAVAILABLE`` report names, in the
    server's (ascending) order; empty for every other reason, which covers
    the whole view, whatever IDs the frame carries."""
    if msg.reason != private_ws_pb2.ORDER_UNAVAILABLE:
        return []
    return id_texts(msg, "order_ids")


def _fill_from_proto(
    msg: FillPb,
    *,
    quantity_scale: int | None = None,
    symbol: str | None = None,
    symbol_id: int | None = None,
) -> PrivateOrderFill:
    return PrivateOrderFill(
        match_id=str(msg.match_id),
        ordinal=int(msg.ordinal),
        role=proto_enum_name(FillPb.Role, int(msg.role)),
        qty=Quantity.from_scaled(
            qty_scaled_from_response(msg.qty_scaled, field="OrderEvent.fill.qty_scaled"),
            scale=quantity_scale,
            symbol=symbol,
            symbol_id=symbol_id or None,
        ),
        price=Price.from_ticks(int(msg.price_ticks), symbol=symbol) if msg.price_ticks else None,
    )


def _order_event_from_proto(
    msg: private_ws_pb2.OrderEvent,
    *,
    quantity_scale: int | None = None,
    symbol: str | None = None,
    symbol_id: int | None = None,
) -> PrivateOrderEvent:
    return PrivateOrderEvent(
        order_id=required_id_text("OrderEvent", msg, "order_id"),
        version=int(msg.version),
        kind=proto_enum_name(private_ws_pb2.OrderEvent.Kind, msg.kind),
        reject_reason=reject_reason_label(int(msg.reject_reason)) if msg.reject_reason else None,
        cancel_reason=cancel_reason_label(int(msg.cancel_reason)) if msg.cancel_reason else None,
        replacement_order_id=(id_text(msg, "replacement_order_id")),
        fill=(
            _fill_from_proto(
                msg.fill, quantity_scale=quantity_scale, symbol=symbol, symbol_id=symbol_id
            )
            if msg.HasField("fill")
            else None
        ),
        side=proto_enum_name(orders_pb2.Side, int(msg.side)),
        cumulative_qty=Quantity.from_scaled(
            qty_scaled_from_response(
                msg.cumulative_qty_scaled, field="OrderEvent.cumulative_qty_scaled"
            ),
            scale=quantity_scale,
            symbol=symbol,
            symbol_id=symbol_id or None,
        ),
    )


def _command_outcome_from_proto(msg: private_ws_pb2.CommandOutcome) -> PrivateOrderCommandOutcome:
    return PrivateOrderCommandOutcome(
        kind=proto_enum_name(private_ws_pb2.CommandOutcome.Kind, msg.kind),
        order_id=id_text(msg, "order_id"),
        new_order_id=id_text(msg, "new_order_id"),
        client_order_id=msg.client_order_id,
        reason=reject_reason_label(int(msg.reason)) if msg.reason else "",
    )


def private_orders_unit_from_proto(
    msg: private_ws_pb2.Unit,
    *,
    scales: OrderScales | None = None,
    symbols: PairSymbols | None = None,
) -> PrivateOrdersUnit:
    # A fill names its order, not its pair: the unit carries the order it changed.
    symbol_ids = {int(order.order_id): int(order.symbol_id) for order in msg.orders}
    events: list[PrivateOrderEvent | PrivateOrderCommandOutcome] = []
    for event in msg.events:
        kind = event.WhichOneof("kind")
        if kind == "order":
            symbol_id = symbol_ids.get(int(event.order.order_id))
            base = pair_scales(scales, symbol_id)[0] if symbol_id is not None else None
            events.append(
                _order_event_from_proto(
                    event.order,
                    quantity_scale=base,
                    symbol=pair_symbol(symbols, symbol_id) if symbol_id is not None else None,
                    symbol_id=symbol_id,
                )
            )
        elif kind == "outcome":
            events.append(_command_outcome_from_proto(event.outcome))
        # An event kind this SDK does not know is skipped (forward compatibility).
    removed = id_texts(msg, "removed_order_ids")
    if not all(removed):
        raise PolyesterResponseContractError("Unit", "missing removed_order_ids item")
    return PrivateOrdersUnit(
        orders=private_orders_from_proto(msg.orders, scales=scales, symbols=symbols),
        removed_order_ids=removed,
        events=events,
    )
