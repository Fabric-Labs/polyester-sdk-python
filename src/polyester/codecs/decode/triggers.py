from __future__ import annotations

from typing import cast

from google.protobuf.internal.enum_type_wrapper import EnumTypeWrapper
from google.protobuf.message import Message

from polyester.codecs.decode.balances import ledger_amount, u128_from_proto
from polyester.codecs.decode.common import require_id, require_result_count
from polyester.codecs.decode.invariants import (
    paired_ts_ns,
    qty_scaled_from_response,
    ts_ns_string_from_response,
)
from polyester.codecs.decode.orders import (
    OrderScales,
    PairSymbols,
    _field_violations_from_proto,
    dry_run_result_from_proto,
    pair_scales,
    pair_symbol,
)
from polyester.codecs.decode.ratelimit import rate_limit_detail_from_proto
from polyester.codecs.proto_helpers import (
    has_field,
    order_refusal_code,
    proto_enum_name,
)
from polyester.codecs.proto_helpers import timestamp_to_datetime as _timestamp
from polyester.codecs.public_id import id_text
from polyester.errors import PolyesterResponseContractError, PolyesterValidationError
from polyester.gen.orders.v1 import orders_pb2
from polyester.gen.triggers.v1 import triggers_pb2
from polyester.models import (
    BatchCancelTriggerResultItem,
    BatchCancelTriggersResult,
    CancelAllTriggersResult,
    CancelOcoResult,
    CreateOcoResult,
    Trigger,
    TriggerDetails,
    TriggerEvent,
    TriggerEventsList,
    TriggerHold,
    TriggerLadderDetails,
    TriggerMutationResult,
    TriggerPovDetails,
    TriggersList,
    TriggerStopDetails,
    TriggerTrailingDetails,
    TriggerTwapDetails,
)
from polyester.types.money import Price, Quantity

# Labels are the contract's enum names, lowercased: a canceled trigger reads
# "canceled" (STATUS_CANCELED), as its "canceled" event does.
_TRIGGER_STATUS_LABELS: dict[int, str] = {
    triggers_pb2.STATUS_CREATED: "created",
    triggers_pb2.STATUS_ARMED: "armed",
    triggers_pb2.STATUS_RUNNING: "running",
    triggers_pb2.STATUS_COMPLETED: "completed",
    triggers_pb2.STATUS_CANCELED: "canceled",
    triggers_pb2.STATUS_FAILED: "failed",
    triggers_pb2.STATUS_PAUSED: "paused",
}

_TRIGGER_STATUS_FROM_LABEL: dict[str, triggers_pb2.TriggerStatus] = {
    "created": triggers_pb2.STATUS_CREATED,
    "armed": triggers_pb2.STATUS_ARMED,
    "running": triggers_pb2.STATUS_RUNNING,
    "completed": triggers_pb2.STATUS_COMPLETED,
    "canceled": triggers_pb2.STATUS_CANCELED,
    "failed": triggers_pb2.STATUS_FAILED,
    "paused": triggers_pb2.STATUS_PAUSED,
}

# Event types are the contract's EVENT_ names, lowercased.
_TRIGGER_EVENT_TYPE_LABELS: dict[int, str] = {
    triggers_pb2.EVENT_FIRED: "fired",
    triggers_pb2.EVENT_CANCELED: "canceled",
    triggers_pb2.EVENT_UPDATED: "updated",
    triggers_pb2.EVENT_FAILED: "failed",
    triggers_pb2.EVENT_ACTIVATED: "activated",
    triggers_pb2.EVENT_ARMED: "armed",
    triggers_pb2.EVENT_FIRE_REFUSED: "fire_refused",
    triggers_pb2.EVENT_EXIT_MODIFIED: "exit_modified",
}
_TRIGGER_EVENT_TYPE_FROM_LABEL: dict[str, int] = {
    "fired": triggers_pb2.EVENT_FIRED,
    "canceled": triggers_pb2.EVENT_CANCELED,
    "updated": triggers_pb2.EVENT_UPDATED,
    "failed": triggers_pb2.EVENT_FAILED,
    "activated": triggers_pb2.EVENT_ACTIVATED,
    "armed": triggers_pb2.EVENT_ARMED,
    "fire_refused": triggers_pb2.EVENT_FIRE_REFUSED,
    "exit_modified": triggers_pb2.EVENT_EXIT_MODIFIED,
}
# Event types after which the trigger has ended. ``fire_refused`` is not one:
# the trigger stays armed or running and fires again. Nor is ``exit_modified``:
# the leg keeps its status.
_TERMINAL_TRIGGER_EVENT_TYPES = frozenset({"canceled", "failed"})


def _trigger_status_label(value: int) -> str:
    if value == 0:
        return ""
    return _TRIGGER_STATUS_LABELS.get(value, proto_enum_name(triggers_pb2.TriggerStatus, value))


def trigger_status_from_label(label: str) -> triggers_pb2.TriggerStatus:
    key = label.strip().lower()
    if key not in _TRIGGER_STATUS_FROM_LABEL:
        raise PolyesterValidationError(
            f"invalid trigger status {label!r}; expected one of: "
            "created, armed, running, completed, canceled, failed, paused"
        )
    return _TRIGGER_STATUS_FROM_LABEL[key]


def _trigger_event_type_label(value: int) -> str:
    if value == 0:
        return ""
    return _TRIGGER_EVENT_TYPE_LABELS.get(
        value, proto_enum_name(triggers_pb2.TriggerEventType, value)
    )


def trigger_event_type_from_label(label: str) -> int:
    # A value that is not a str names no event type, so it is refused.
    key = label.strip().lower() if isinstance(label, str) else ""
    if key not in _TRIGGER_EVENT_TYPE_FROM_LABEL:
        raise PolyesterValidationError(
            f"invalid trigger event type {label!r}; "
            "expected one of: fired, canceled, updated, failed, activated, armed, fire_refused, "
            "exit_modified"
        )
    return _TRIGGER_EVENT_TYPE_FROM_LABEL[key]


def is_terminal_trigger_event(event_type: str) -> bool:
    """Whether a trigger event type ends its trigger (``canceled``, ``failed``).

    ``fire_refused``, ``exit_modified`` and event types this SDK does not know
    return false: read the trigger's ``status`` rather than inferring it from
    its last event.
    """
    return event_type.strip().lower() in _TERMINAL_TRIGGER_EVENT_TYPES


def _price(ticks: int, *, symbol: str | None = None) -> Price | None:
    if not ticks:
        return None
    return Price.from_ticks(int(ticks), symbol=symbol or None)


def _trigger_price_source_label(value: int) -> str:
    name = proto_enum_name(orders_pb2.TriggerPriceSource, value)
    if name.endswith("_price"):
        return name.removesuffix("_price")
    return name


def _trigger_details(
    msg: triggers_pb2.Trigger, *, quantity_scale: int | None = None, symbol: str | None
) -> TriggerDetails | None:
    """Project runtime execution state (``stop``/``trailing``/``twap_state``/
    ``ladder_state``/``pov_state``) onto the discriminated ``TriggerDetails``
    payload, its prices and quantities bound to ``symbol``, the trigger's pair.
    A POV's details also carry its configuration, and are read from the
    configuration alone when no progress is sent."""
    symbol = symbol or None
    symbol_id = int(msg.symbol_id)
    if has_field(msg, "stop"):
        stop = msg.stop
        return TriggerDetails(
            case="stop",
            stop=TriggerStopDetails(
                trigger_price=_price(stop.trigger_price_ticks, symbol=symbol),
                trigger_price_source=_trigger_price_source_label(stop.trigger_price_source),
                trigger_direction=proto_enum_name(
                    orders_pb2.TriggerDirection, stop.trigger_direction
                ),
            ),
        )
    if has_field(msg, "trailing"):
        trailing = msg.trailing
        return TriggerDetails(
            case="trailing",
            trailing=TriggerTrailingDetails(
                trigger_price=_price(trailing.trigger_price_ticks, symbol=symbol),
                trailing_distance=_price(trailing.trailing_distance_ticks, symbol=symbol),
                trailing_distance_bps=int(trailing.trailing_distance_bps),
                activation_price=_price(trailing.activation_price_ticks, symbol=symbol),
                peak_price=_price(trailing.peak_price_ticks, symbol=symbol),
                trough_price=_price(trailing.trough_price_ticks, symbol=symbol),
                max_slippage=_price(int(trailing.max_slippage_ticks), symbol=symbol),
                max_slippage_bps=int(trailing.max_slippage_bps),
                trigger_price_source=_trigger_price_source_label(trailing.trigger_price_source),
                trigger_direction=proto_enum_name(
                    orders_pb2.TriggerDirection, trailing.trigger_direction
                ),
            ),
        )
    if has_field(msg, "twap_state"):
        twap = msg.twap_state
        config = msg.twap
        executed_scaled = int(twap.executed_qty_scaled)
        return TriggerDetails(
            case="twap",
            twap=TriggerTwapDetails(
                twap_duration_ms=int(twap.twap_duration_ms),
                twap_slice_interval_ms=int(twap.twap_slice_interval_ms),
                slice_idx=int(twap.slice_idx),
                slice_count=int(twap.slice_count),
                # Match Rust/TS: only surface executed qty when the wire value is set.
                executed_qty=(
                    Quantity.from_scaled(
                        qty_scaled_from_response(
                            executed_scaled, field="Trigger.twap_state.executed_qty_scaled"
                        ),
                        scale=quantity_scale,
                        symbol=symbol,
                        symbol_id=symbol_id,
                    )
                    if executed_scaled
                    else None
                ),
                jitter_enabled=bool(config.jitter_enabled),
                slice_size_variance_bps=int(config.slice_size_variance_bps),
            ),
        )
    if has_field(msg, "ladder_state"):
        ladder = msg.ladder_state
        executed_scaled = int(ladder.executed_qty_scaled)
        return TriggerDetails(
            case="ladder",
            ladder=TriggerLadderDetails(
                ladder_price_min=_price(ladder.ladder_price_min_ticks, symbol=symbol),
                ladder_price_max=_price(ladder.ladder_price_max_ticks, symbol=symbol),
                ladder_levels=int(ladder.ladder_levels),
                ladder_distribution=proto_enum_name(
                    triggers_pb2.LadderDistribution, ladder.ladder_distribution
                ),
                executed_levels=int(ladder.executed_levels),
                requested_levels=int(ladder.requested_levels),
                placed_levels=int(ladder.placed_levels),
                rejected_levels=int(ladder.rejected_levels),
                canceled_levels=int(ladder.canceled_levels),
                outcome=_ladder_outcome(int(ladder.outcome)),
                custom_prices=bool(ladder.custom_prices),
                post_only=bool(ladder.post_only),
                side=proto_enum_name(orders_pb2.Side, ladder.side),
                executed_qty=(
                    Quantity.from_scaled(
                        qty_scaled_from_response(
                            executed_scaled, field="Trigger.ladder_state.executed_qty_scaled"
                        ),
                        scale=quantity_scale,
                        symbol=symbol,
                        symbol_id=symbol_id,
                    )
                    if executed_scaled
                    else None
                ),
            ),
        )
    if has_field(msg, "pov_state") or has_field(msg, "pov"):
        return TriggerDetails(case="pov", pov=_pov_details(msg, quantity_scale, symbol))
    return None


def _pov_details(
    msg: triggers_pb2.Trigger, quantity_scale: int | None, symbol: str | None
) -> TriggerPovDetails:
    """A POV's configuration (``Trigger.pov``) and progress (``Trigger.pov_state``);
    either one left out reads as zeros."""
    config, state = msg.pov, msg.pov_state
    executed_scaled = int(state.executed_qty_scaled)
    return TriggerPovDetails(
        pov_participation_rate_bps=int(config.participation_rate_bps),
        pov_duration_ms=int(config.duration_ms),
        # As a TWAP's: only surface the executed quantity when the wire value is set.
        executed_qty=(
            Quantity.from_scaled(
                qty_scaled_from_response(
                    executed_scaled, field="Trigger.pov_state.executed_qty_scaled"
                ),
                scale=quantity_scale,
                symbol=symbol,
                symbol_id=int(msg.symbol_id),
            )
            if executed_scaled
            else None
        ),
        eligible_volume_scaled=(
            u128_from_proto(state.eligible_volume_scaled)
            if has_field(state, "eligible_volume_scaled")
            else "0"
        ),
        slices_placed=int(state.slices_placed),
        beyond_limit=bool(state.beyond_limit),
        expires_at=_timestamp(state.expires_at) if has_field(state, "expires_at") else None,
    )


class _TriggerConfig:
    """Thick projection derived from the configuration oneof."""

    __slots__ = (
        "trigger_type",
        "side",
        "order_type",
        "time_in_force",
        "post_only",
        "limit_price",
        "trigger_price",
        "trigger_price_source",
        "max_slippage",
        "max_slippage_bps",
    )

    def __init__(self) -> None:
        self.trigger_type = ""
        self.side = ""
        self.order_type = ""
        self.time_in_force = ""
        self.post_only = False
        self.limit_price: Price | None = None
        self.trigger_price: Price | None = None
        self.trigger_price_source = ""
        self.max_slippage: Price | None = None
        self.max_slippage_bps = 0


def _slippage_cap_projection(config, cfg: _TriggerConfig, *, symbol: str | None) -> None:
    """Copy a ``max_slippage`` oneof (ticks or bps) onto the top-level cap.

    An unset oneof leaves both unset: the pair's default market slippage.
    """
    cap = config.WhichOneof("max_slippage")
    if cap == "max_slippage_ticks":
        cfg.max_slippage = _price(int(config.max_slippage_ticks), symbol=symbol)
    elif cap == "max_slippage_bps":
        cfg.max_slippage_bps = int(config.max_slippage_bps)


def _child_execution_projection(child, cfg: _TriggerConfig, *, symbol: str | None) -> None:
    """Derive order_type/tif/post_only/limit_price from a conditional child."""
    if child.HasField("market_ioc"):
        cfg.order_type = "market"
        cfg.time_in_force = "ioc"
        _slippage_cap_projection(child.market_ioc, cfg, symbol=symbol)
    elif child.HasField("limit_gtc"):
        cfg.order_type = "limit"
        cfg.time_in_force = "gtc"
        cfg.post_only = bool(child.limit_gtc.post_only)
        cfg.limit_price = _price(child.limit_gtc.price_ticks, symbol=symbol)
    elif child.HasField("limit_ioc"):
        cfg.order_type = "limit"
        cfg.time_in_force = "ioc"
        cfg.limit_price = _price(child.limit_ioc.price_ticks, symbol=symbol)
    elif child.HasField("limit_fok"):
        cfg.order_type = "limit"
        cfg.time_in_force = "fok"
        cfg.limit_price = _price(child.limit_fok.price_ticks, symbol=symbol)


def _trigger_config(msg: triggers_pb2.Trigger, *, symbol: str | None) -> _TriggerConfig:
    """Derive the thick trigger projection from the configuration oneof, its
    prices bound to ``symbol``, the trigger's pair."""
    symbol = symbol or None
    cfg = _TriggerConfig()
    if has_field(msg, "stop_loss") or has_field(msg, "take_profit"):
        conditional = msg.stop_loss if has_field(msg, "stop_loss") else msg.take_profit
        cfg.trigger_type = "stop_loss" if has_field(msg, "stop_loss") else "take_profit"
        cfg.side = proto_enum_name(orders_pb2.Side, conditional.side)
        cfg.trigger_price = _price(conditional.trigger_price_ticks, symbol=symbol)
        cfg.trigger_price_source = _trigger_price_source_label(conditional.trigger_price_source)
        if conditional.HasField("child"):
            _child_execution_projection(conditional.child, cfg, symbol=symbol)
    elif has_field(msg, "trailing_stop"):
        # Side is on the wire so attached trailing opposite the parent is
        # preserved on decode. A sell fires a market IOC child; a buy fires an
        # IOC limit child capped at its maximum price (``limit_price``).
        trailing = msg.trailing_stop
        cfg.trigger_type = "trailing_stop"
        cfg.side = proto_enum_name(orders_pb2.Side, trailing.side)
        cfg.trigger_price_source = _trigger_price_source_label(trailing.trigger_price_source)
        cfg.time_in_force = "ioc"
        if trailing.limit_price_ticks:
            cfg.order_type = "limit"
            cfg.limit_price = _price(trailing.limit_price_ticks, symbol=symbol)
        else:
            cfg.order_type = "market"
        _slippage_cap_projection(trailing, cfg, symbol=symbol)
    elif has_field(msg, "trailing"):
        # Runtime state without the configuration: its cap still reads back
        # on the top-level fields (zero there means no cap is set).
        runtime = msg.trailing
        cfg.max_slippage = _price(int(runtime.max_slippage_ticks), symbol=symbol)
        cfg.max_slippage_bps = int(runtime.max_slippage_bps)
    elif has_field(msg, "twap"):
        twap = msg.twap
        cfg.trigger_type = "twap"
        cfg.side = proto_enum_name(orders_pb2.Side, twap.side)
        if twap.HasField("limit_gtc"):
            cfg.order_type = "limit"
            cfg.time_in_force = "gtc"
            cfg.limit_price = _price(twap.limit_gtc.price_ticks, symbol=symbol)
        else:
            cfg.order_type = "market"
            cfg.time_in_force = "ioc"
            if twap.HasField("market_ioc"):
                # Per-slice cap; unset means the pair's default market slippage.
                _slippage_cap_projection(twap.market_ioc, cfg, symbol=symbol)
    elif has_field(msg, "ladder_state"):
        # A ladder reports no configuration, only its summary in ladder_state.
        ladder = msg.ladder_state
        cfg.trigger_type = "ladder"
        cfg.side = proto_enum_name(orders_pb2.Side, ladder.side)
        cfg.order_type = "limit"
        cfg.time_in_force = "gtc"
        cfg.post_only = bool(ladder.post_only)
    elif has_field(msg, "pov"):
        # A POV's slices are limit IOC orders at its limit price; no slippage cap.
        pov = msg.pov
        cfg.trigger_type = "pov"
        cfg.side = proto_enum_name(orders_pb2.Side, pov.side)
        cfg.order_type = "limit"
        cfg.time_in_force = "ioc"
        cfg.limit_price = _price(pov.limit_price_ticks, symbol=symbol)
    return cfg


TriggerSymbols = PairSymbols
"""A pair's name by ``symbol_id`` from loaded catalogs; ``""`` where unknown."""


def trigger_from_proto(
    msg: triggers_pb2.Trigger,
    *,
    quantity_scale: int | None = None,
    symbol: str = "",
) -> Trigger:
    details = _trigger_details(msg, quantity_scale=quantity_scale, symbol=symbol)
    cfg = _trigger_config(msg, symbol=symbol)
    trigger_price = cfg.trigger_price
    if trigger_price is None and details is not None and details.case == "stop" and details.stop:
        trigger_price = details.stop.trigger_price
    parent_order_id = ""
    if has_field(msg, "parent_order_id") and msg.parent_order_id:
        parent_order_id = id_text(msg, "parent_order_id")
    order_list_id = ""
    if has_field(msg, "order_list_id") and msg.order_list_id:
        order_list_id = id_text(msg, "order_list_id")
    return Trigger(
        trigger_id=id_text(msg, "trigger_id"),
        subaccount_id=id_text(msg, "subaccount_id"),
        symbol_id=int(msg.symbol_id),
        symbol=symbol,
        trigger_type=cfg.trigger_type,
        status=_trigger_status_label(msg.status),
        parent_order_id=parent_order_id,
        order_list_id=order_list_id,
        client_list_id=msg.client_list_id,
        side=cfg.side,
        order_type=cfg.order_type,
        time_in_force=cfg.time_in_force,
        qty=Quantity.from_scaled(
            qty_scaled_from_response(msg.qty_scaled, field="Trigger.qty_scaled"),
            scale=quantity_scale,
            symbol=symbol or None,
            symbol_id=int(msg.symbol_id),
        ),
        limit_price=cfg.limit_price,
        max_slippage=cfg.max_slippage,
        max_slippage_bps=cfg.max_slippage_bps,
        fee_asset=proto_enum_name(orders_pb2.FeeAsset, msg.fee_asset),
        self_trade_prevention_mode=proto_enum_name(
            orders_pb2.SelfTradePreventionMode, msg.self_trade_prevention_mode
        ),
        post_only=cfg.post_only,
        trigger_price=trigger_price,
        trigger_price_source=cfg.trigger_price_source,
        client_trigger_id=msg.client_trigger_id,
        created_at=_timestamp(msg.created_at) if has_field(msg, "created_at") else None,
        updated_at=_timestamp(msg.updated_at) if has_field(msg, "updated_at") else None,
        armed_at=_timestamp(msg.armed_at) if has_field(msg, "armed_at") else None,
        completed_at=_timestamp(msg.completed_at) if has_field(msg, "completed_at") else None,
        details=details,
        cancel_reason=_terminal_reason_label(
            triggers_pb2.TriggerCancelReason, msg, "cancel_reason"
        ),
        failure_reason=_terminal_reason_label(
            triggers_pb2.TriggerFailureReason, msg, "failure_reason"
        ),
        version=int(msg.version),
        hold=_trigger_hold(msg),
        fire_refusal_reason=_terminal_reason_label(
            triggers_pb2.TriggerFailureReason, msg, "fire_refusal_reason"
        ),
    )


def _trigger_hold(msg: triggers_pb2.Trigger) -> TriggerHold | None:
    if not has_field(msg, "hold"):
        return None
    asset_id, amount = int(msg.hold.asset_id), msg.hold.amount
    return TriggerHold(
        asset_id=asset_id,
        amount=ledger_amount((int(amount.hi) << 64) | int(amount.lo), asset_id or None),
    )


def scaled_trigger_from_proto(
    msg: triggers_pb2.Trigger,
    scales: OrderScales | None,
    symbols: TriggerSymbols | None = None,
) -> Trigger:
    """Decode a trigger with its pair's base quantity scale from ``scales``
    and its pair's name from ``symbols`` (both catalog lookups)."""
    return trigger_from_proto(
        msg,
        quantity_scale=pair_scales(scales, msg.symbol_id)[0],
        symbol=symbols(int(msg.symbol_id)) if symbols is not None and msg.symbol_id else "",
    )


def triggers_list_from_proto(
    msg: triggers_pb2.ListTriggersResponse,
    *,
    scales: OrderScales | None = None,
    symbols: TriggerSymbols | None = None,
) -> TriggersList:
    for item in msg.triggers:
        require_id("ListTriggers", "trigger_id", item.trigger_id)
    triggers = [scaled_trigger_from_proto(item, scales, symbols) for item in msg.triggers]
    return TriggersList(
        triggers=triggers,
        total=len(triggers),
        next_page_token=msg.next_page_token,
    )


def get_trigger_from_proto(
    msg: triggers_pb2.GetTriggerResponse,
    *,
    scales: OrderScales | None = None,
    symbols: TriggerSymbols | None = None,
) -> Trigger | None:
    # A trigger that does not exist is refused by the API with its own error,
    # never answered with an empty success.
    if not has_field(msg, "trigger"):
        raise PolyesterResponseContractError("GetTrigger", "missing trigger")
    require_id("GetTrigger", "trigger_id", msg.trigger.trigger_id)
    return scaled_trigger_from_proto(msg.trigger, scales, symbols)


def trigger_mutation_from_proto(
    msg: triggers_pb2.CreateTriggerResponse
    | triggers_pb2.CancelTriggerResponse
    | triggers_pb2.ModifyTriggerResponse
    | triggers_pb2.PauseTriggerResponse
    | triggers_pb2.ResumeTriggerResponse,
) -> TriggerMutationResult:
    # CreateTriggerResponse no longer carries a status field:
    # reaching the client means the trigger was admitted, so synthesize
    # "accepted". Cancel/Modify/Pause/Resume still return a status enum.
    if not isinstance(msg, triggers_pb2.CreateTriggerResponse) and msg.HasField("dry_run_result"):
        # A dry run's answer: its status is unspecified and nothing changed.
        return TriggerMutationResult(
            trigger_id=id_text(msg, "trigger_id"),
            ts_ns=paired_ts_ns(msg, "ts_ns", "ts"),
            dry_run_result=dry_run_result_from_proto(msg.dry_run_result),
        )
    require_id(msg.DESCRIPTOR.name.removesuffix("Response"), "trigger_id", msg.trigger_id)
    if any(field.name == "status" for field in msg.DESCRIPTOR.fields):
        # Every response here but a create's carries a status.
        with_status = cast(
            "triggers_pb2.CancelTriggerResponse | triggers_pb2.ModifyTriggerResponse"
            " | triggers_pb2.PauseTriggerResponse | triggers_pb2.ResumeTriggerResponse",
            msg,
        )
        status = _trigger_status_label(with_status.status)
    else:
        status = "accepted"
    return TriggerMutationResult(
        trigger_id=id_text(msg, "trigger_id"),
        status=status,
        accepted_ts_ns=(
            paired_ts_ns(msg, "accepted_at_ts_ns", "accepted_at")
            if isinstance(msg, triggers_pb2.CreateTriggerResponse)
            else None
        ),
        ts_ns=(
            None
            if isinstance(msg, triggers_pb2.CreateTriggerResponse)
            else paired_ts_ns(msg, "ts_ns", "ts")
        ),
    )


def create_oco_from_proto(msg: triggers_pb2.CreateOcoResponse) -> CreateOcoResult:
    require_id("CreateOco", "order_list_id", msg.order_list_id)
    require_id("CreateOco", "take_profit_trigger_id", msg.take_profit_trigger_id)
    require_id("CreateOco", "stop_loss_trigger_id", msg.stop_loss_trigger_id)
    return CreateOcoResult(
        order_list_id=id_text(msg, "order_list_id"),
        client_list_id=msg.client_list_id,
        take_profit_trigger_id=id_text(msg, "take_profit_trigger_id"),
        stop_loss_trigger_id=id_text(msg, "stop_loss_trigger_id"),
        accepted_ts_ns=paired_ts_ns(msg, "accepted_at_ts_ns", "accepted_at"),
    )


def cancel_oco_from_proto(msg: triggers_pb2.CancelOcoResponse) -> CancelOcoResult:
    if msg.HasField("dry_run_result"):
        # A dry run's answer: its status is unspecified and nothing changed.
        return CancelOcoResult(
            order_list_id=id_text(msg, "order_list_id"),
            ts_ns=paired_ts_ns(msg, "ts_ns", "ts"),
            dry_run_result=dry_run_result_from_proto(msg.dry_run_result),
        )
    require_id("CancelOco", "order_list_id", msg.order_list_id)
    return CancelOcoResult(
        order_list_id=id_text(msg, "order_list_id"),
        status=_trigger_status_label(msg.status),
        ts_ns=paired_ts_ns(msg, "ts_ns", "ts"),
    )


def _batch_cancel_trigger_status(value: int) -> str:
    name = proto_enum_name(triggers_pb2.BatchCancelTriggersResultItem.Status, value)
    return name if name in {"accepted", "rejected"} else ""


def batch_cancel_triggers_from_proto(
    msg: triggers_pb2.BatchCancelTriggersResponse, *, items: int | None = None
) -> BatchCancelTriggersResult:
    """Decode a trigger batch cancel answer. ``items`` is the number of
    requested triggers: an answer with another number of results raises
    ``PolyesterResponseContractError``. ``None`` leaves it unchecked."""
    if items is not None:
        require_result_count("BatchCancelTriggers", len(msg.results), items)
    results: list[BatchCancelTriggerResultItem] = []
    for item in msg.results:
        status = _batch_cancel_trigger_status(item.status)
        if not status:
            raise PolyesterResponseContractError(
                "BatchCancelTriggers",
                f"batch trigger cancel response has unknown status: {item.status}",
            )
        # Each item echoes the trigger ID it was asked to cancel.
        require_id("BatchCancelTriggers", "trigger_id", item.trigger_id)
        results.append(
            BatchCancelTriggerResultItem(
                status=status,
                trigger_id=id_text(item, "trigger_id"),
                code=order_refusal_code(item.error, item.code),
                rate_limit=(
                    rate_limit_detail_from_proto(item.error.rate_limit)
                    if item.HasField("error") and item.error.HasField("rate_limit")
                    else None
                ),
                violations=_field_violations_from_proto(item.error),
            )
        )
    decoded_accepted = sum(1 for item in results if item.status == "accepted")
    decoded_rejected = len(results) - decoded_accepted
    accepted_count = int(msg.accepted_count)
    rejected_count = int(msg.rejected_count)
    if accepted_count != decoded_accepted or rejected_count != decoded_rejected:
        raise PolyesterResponseContractError(
            "BatchCancelTriggers",
            "batch trigger cancel response counts do not match decoded outcomes: "
            f"accepted={accepted_count}/{decoded_accepted} "
            f"rejected={rejected_count}/{decoded_rejected} results={len(results)}",
        )
    return BatchCancelTriggersResult(
        results=results,
        accepted_count=accepted_count,
        rejected_count=rejected_count,
        ts_ns=paired_ts_ns(msg, "ts_ns", "ts"),
    )


def cancel_all_triggers_from_proto(
    msg: triggers_pb2.CancelAllTriggersResponse,
) -> CancelAllTriggersResult:
    name = proto_enum_name(triggers_pb2.CancelAllTriggersResponse.Status, msg.status)
    if name not in {"submitted", "dry_run"}:
        raise PolyesterResponseContractError(
            "CancelAllTriggers", f"cancel-all triggers response has unknown status: {msg.status}"
        )
    return CancelAllTriggersResult(
        status=name,
        matched_triggers=int(msg.matched_triggers),
        ts_ns=paired_ts_ns(msg, "ts_ns", "ts"),
    )


def trigger_event_from_proto(
    msg: triggers_pb2.TriggerEvent, *, symbols: TriggerSymbols | None = None
) -> TriggerEvent:
    """Decode a trigger event; ``fire_price`` is bound to the pair name
    ``symbols`` knows for its ``symbol_id``."""
    return TriggerEvent(
        trigger_id=id_text(msg, "trigger_id"),
        subaccount_id=id_text(msg, "subaccount_id"),
        symbol_id=int(msg.symbol_id),
        trigger_type=proto_enum_name(triggers_pb2.TriggerType, msg.trigger_type),
        event_type=_trigger_event_type_label(msg.event_type),
        ts_ns=ts_ns_string_from_response(
            msg.ts_ns,
            context="TriggerEvent",
            empty_when_zero=True,
        ),
        child_seq=int(msg.child_seq),
        child_order_id=id_text(msg, "child_order_id"),
        fire_price=(
            Price.from_ticks(int(msg.fire_price_ticks), symbol=pair_symbol(symbols, msg.symbol_id))
            if msg.HasField("fire_price_ticks")
            else None
        ),
        cancel_reason=_terminal_reason_label(
            triggers_pb2.TriggerCancelReason, msg, "cancel_reason"
        ),
        failure_reason=_terminal_reason_label(
            triggers_pb2.TriggerFailureReason, msg, "failure_reason"
        ),
        fire_refusal_reason=_terminal_reason_label(
            triggers_pb2.TriggerFailureReason, msg, "fire_refusal_reason"
        ),
    )


def _terminal_reason_label(enum_cls: EnumTypeWrapper, msg: Message, field: str) -> str:
    if not has_field(msg, field):
        return ""
    return proto_enum_name(enum_cls, int(getattr(msg, field)))


def trigger_events_list_from_proto(
    msg: triggers_pb2.ListTriggerEventsResponse,
    *,
    symbols: TriggerSymbols | None = None,
) -> TriggerEventsList:
    for item in msg.events:
        require_id("ListTriggerEvents", "trigger_id", item.trigger_id)
    return TriggerEventsList(
        events=[trigger_event_from_proto(item, symbols=symbols) for item in msg.events],
        next_page_token=msg.next_page_token,
    )


def _ladder_outcome(value: int) -> str:
    """A ``LadderOutcome`` as a lowercase label; "" while the ladder runs."""
    if value == 0:
        return ""
    try:
        return str(triggers_pb2.LadderOutcome.Name(value)).lower()
    except ValueError:
        return str(value)
