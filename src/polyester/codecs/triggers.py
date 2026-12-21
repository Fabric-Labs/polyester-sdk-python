from __future__ import annotations

import uuid
from collections.abc import Iterable, Mapping, Sequence
from typing import Any

from google.protobuf.message import Message

from polyester.catalogs import CatalogManager
from polyester.codecs.contract_limits import contract_repeated_items, contract_string_max_bytes
from polyester.codecs.correlation_id import exact_request_id
from polyester.codecs.orders import (
    batch_too_large,
    cancel_scope_too_large,
    check_dry_run,
    held_sub_account,
)
from polyester.codecs.public_id import id_value
from polyester.codecs.pure_bridge import call, exact_index, message, pure
from polyester.codecs.refusal_codes import (
    INVALID_SIDE,
    VALIDATION_ERROR,
    validation_order,
    validation_refusal,
)
from polyester.codecs.scalars import (
    INT64_MAX,
    market_ids,
    parse_account_id,
)
from polyester.errors import PolyesterValidationError
from polyester.gen.buf.validate import validate_pb2
from polyester.gen.orders.v1 import orders_pb2
from polyester.gen.triggers.v1 import triggers_pb2

TRIGGER_TYPE_TO_PROTO: dict[str, str] = pure._TRIGGER_TYPES
TRIGGER_PRICE_SOURCE_TO_PROTO: dict[str, str] = pure._PRICE_SOURCES


def validate_client_trigger_id(value: object) -> str:
    """Check a client trigger ID as a create does: 1 to 36 bytes of UTF-8
    without NUL (U+0000).

    The ID is returned, and sent, exactly as given. A refusal carries
    ``ERROR_CODE_CLIENT_TRIGGER_ID_INVALID``, the code the API answers.
    """
    return call(pure._client_trigger_id, value)


def _contract_int_range(message: Any, name: str, kind: str, wire_max: int) -> tuple[int, int]:
    """The ``gte``/``gt`` and ``lte``/``lt`` bounds the contract sets on an integer field.

    A bound the contract leaves out is the wire type's own.
    """
    field = message.DESCRIPTOR.fields_by_name[name]
    rules = getattr(field.GetOptions().Extensions[validate_pb2.field], kind)
    low = -wire_max - 1
    if rules.HasField("gte"):
        low = rules.gte
    elif rules.HasField("gt"):
        low = rules.gt + 1
    high = wire_max
    if rules.HasField("lte"):
        high = rules.lte
    elif rules.HasField("lt"):
        high = rules.lt - 1
    return low, high


_INT32_MAX = 2**31 - 1
# TWAP and ladder ranges, read from the contract's validation rules.
TWAP_DURATION_MS_MIN, TWAP_DURATION_MS_MAX = _contract_int_range(
    triggers_pb2.TwapTrigger, "duration_ms", "int64", INT64_MAX
)
TWAP_SLICE_INTERVAL_MS_MIN, TWAP_SLICE_INTERVAL_MS_MAX = _contract_int_range(
    triggers_pb2.TwapTrigger, "slice_interval_ms", "int64", INT64_MAX
)
TWAP_SLICE_SIZE_VARIANCE_BPS_MIN, TWAP_SLICE_SIZE_VARIANCE_BPS_MAX = _contract_int_range(
    triggers_pb2.TwapTrigger, "slice_size_variance_bps", "int32", _INT32_MAX
)
LADDER_LEVELS_MIN, LADDER_LEVELS_MAX = _contract_int_range(
    triggers_pb2.LadderRange, "levels", "int32", _INT32_MAX
)
LADDER_RATIO_BPS_MIN, LADDER_RATIO_BPS_MAX = _contract_int_range(
    triggers_pb2.LadderTrigger, "ratio_bps", "uint32", 2**32 - 1
)
# POV ranges, read from the contract's validation rules as well.
POV_PARTICIPATION_RATE_BPS_MIN, POV_PARTICIPATION_RATE_BPS_MAX = _contract_int_range(
    triggers_pb2.PovTrigger, "participation_rate_bps", "int32", _INT32_MAX
)
POV_DURATION_MS_MIN, POV_DURATION_MS_MAX = _contract_int_range(
    triggers_pb2.PovTrigger, "duration_ms", "int64", INT64_MAX
)


def _trigger_type_key(trigger_type: object) -> str:
    return call(pure._trigger_type_key, trigger_type)


def trigger_type_to_proto(trigger_type: str) -> triggers_pb2.TriggerType:
    """``ListTriggersRequest.trigger_type`` for a ``triggers.create`` label."""
    return getattr(triggers_pb2, TRIGGER_TYPE_TO_PROTO[_trigger_type_key(trigger_type)])


# Spot markets have no mark price; the backend rejects it.
def trigger_price_source_to_proto(
    value: object, field_name: str = "trigger_price_source"
) -> orders_pb2.TriggerPriceSource:
    """Map ``last`` or ``index`` (as trigger reads report it) to the wire enum.

    ``None`` or an empty string leaves the source unset; the server then uses
    the last trade price. Spot markets do not support ``mark``.
    """
    name = call(pure._price_source, value, field_name)
    return getattr(orders_pb2, name) if name else orders_pb2.TRIGGER_PRICE_SOURCE_UNSPECIFIED


FEE_ASSET_TO_PROTO: dict[str, str] = pure._FEE_ASSETS
SELF_TRADE_PREVENTION_MODE_TO_PROTO: dict[str, str] = pure._STP_MODES


def self_trade_prevention_mode_to_proto(value: str) -> orders_pb2.SelfTradePreventionMode:
    """Wire value of ``expire_taker``, ``expire_maker``, ``expire_both`` or
    ``decrement`` (any case).

    ``decrement`` reduces both orders by the quantity that would have traded,
    with no trade; the order left with no quantity is canceled with cancel
    reason ``stp_decrement``. Orders with attached exits and triggers take it
    too.
    """
    return getattr(orders_pb2, call(pure._stp_mode, value))


# A ladder's size distribution labels and their ``LadderDistribution`` names.
LADDER_DISTRIBUTION_TO_PROTO: dict[str, str] = pure._LADDER_SIZES


def _list(values: object, item: Any = None) -> object:
    """A sequence other than a str, bytes or mapping as a list (each item
    through ``item`` when given); anything else unchanged, for the rules to
    refuse."""
    if values is None or isinstance(values, str | bytes | bytearray | memoryview | Mapping):
        return values
    if not isinstance(values, Sequence):
        return values
    return [item(value) if item else value for value in values]


def create_trigger_to_proto(
    *,
    symbol: str,
    symbol_id: int,
    trigger_type: str,
    side: str,
    qty: object,
    trigger_price: Any | None = None,
    order_type: str | None = None,
    limit_price: Any | None = None,
    trigger_price_source: str | None = None,
    tif: str | None = None,
    sub_account_id: str | int | None = None,
    client_trigger_id: str | None = None,
    post_only: bool = False,
    fee_asset: str | None = None,
    self_trade_prevention_mode: str | None = None,
    trailing_distance_ticks: int | None = None,
    trailing_distance_bps: int | None = None,
    activation_price: Any | None = None,
    max_slippage_ticks: int | None = None,
    max_slippage_bps: int | None = None,
    twap_duration_ms: int | None = None,
    twap_slice_interval_ms: int | None = None,
    jitter_enabled: bool | None = None,
    slice_size_variance_bps: int | None = None,
    ladder_price_min: Any | None = None,
    ladder_price_max: Any | None = None,
    ladder_levels: int | None = None,
    ladder_distribution: str | None = None,
    ladder_prices: Sequence[Any] | None = None,
    ladder_ratio_bps: int | None = None,
    ladder_weights_bps: Sequence[int] | None = None,
    pov_participation_rate_bps: int | None = None,
    pov_duration_ms: int | None = None,
    quantity_scale: int,
) -> triggers_pb2.CreateTriggerRequest:
    """Encode a standalone trigger create; the rules are ``polyester.pure``'s.

    ``client_trigger_id`` left out (``None``) is generated; an explicit one,
    even empty, is checked and sent unchanged.
    """
    # The handler authorises the sub-account after request validation and
    # before its own checks.
    held = held_sub_account(sub_account_id)
    with validation_order(held):
        built = call(
            pure._trigger_request,
            symbol,
            symbol_id,
            trigger_type,
            side,
            qty,
            quantity_scale,
            trigger_price=trigger_price,
            order_type=order_type,
            limit_price=limit_price,
            trigger_price_source=trigger_price_source,
            tif=tif,
            sub_account_id=None if held else sub_account_id,
            client_trigger_id=client_trigger_id,
            post_only=post_only,
            fee_asset=fee_asset,
            self_trade_prevention_mode=self_trade_prevention_mode,
            trailing_distance_ticks=trailing_distance_ticks,
            trailing_distance_bps=trailing_distance_bps,
            activation_price=activation_price,
            max_slippage_ticks=max_slippage_ticks,
            max_slippage_bps=max_slippage_bps,
            twap_duration_ms=exact_index(twap_duration_ms),
            twap_slice_interval_ms=exact_index(twap_slice_interval_ms),
            jitter_enabled=jitter_enabled,
            slice_size_variance_bps=exact_index(slice_size_variance_bps),
            ladder_price_min=ladder_price_min,
            ladder_price_max=ladder_price_max,
            ladder_levels=exact_index(ladder_levels),
            ladder_distribution=ladder_distribution,
            ladder_prices=_list(ladder_prices),
            ladder_ratio_bps=exact_index(ladder_ratio_bps),
            ladder_weights_bps=_list(ladder_weights_bps, exact_index),
            pov_participation_rate_bps=exact_index(pov_participation_rate_bps),
            pov_duration_ms=exact_index(pov_duration_ms),
        )
    if client_trigger_id is None:
        built["trigger"]["clientTriggerId"] = f"trg-{uuid.uuid4().hex[:12]}"
    return message(built, triggers_pb2.CreateTriggerRequest())


def quantity_scale_for_symbol(catalogs: CatalogManager | None, symbol: str | None) -> int:
    if not symbol or catalogs is None:
        raise PolyesterValidationError(
            "quantity scale requires symbol and catalogs "
            "(or pass a scaled Quantity / explicit quantity_scale)"
        )
    scale = catalogs.base_quantity_scale_for_symbol(symbol)
    if scale is None:
        raise PolyesterValidationError(
            f"quantity scale for {symbol!r} is unavailable; "
            "await client.wait_for_catalogs() before creating triggers, "
            "or pass a scaled Quantity"
        )
    return scale


def modify_trigger_to_proto(
    *,
    trigger_id: str | int,
    symbol_id: int = 0,
    symbol: str | None = None,
    sub_account_id: str | int | None = None,
    trigger_price: Any | None = None,
    trailing_distance_ticks: int | None = None,
    trailing_distance_bps: int | None = None,
    activation_price: Any | None = None,
    max_slippage_ticks: int | None = None,
    max_slippage_bps: int | None = None,
) -> triggers_pb2.ModifyTriggerRequest:
    """Encode a trigger patch.

    ``symbol_id`` ``0`` targets the trigger's own market; when set, it must be
    that market (an API key limited to specific markets must set it).
    ``symbol`` is that market's name: a ``Price`` bound to another market is
    refused. A child's limit price is fixed at creation: cancel the trigger
    and create a new one to change it. ``max_slippage_bps`` is any int32 from
    0, as the contract takes it; ``0`` clears it. The patch does not say what
    it modifies, so the server decides by side and type: a buy stop-loss or
    take-profit with a market child accepts up to 10000; above that a
    stop-loss or take-profit answers ``SLIPPAGE_BPS_INVALID`` and a trailing
    stop ``MAX_SLIPPAGE_INVALID``, as does a sell's or a trailing stop's
    10000. A negative value raises ``PolyesterValidationError`` with
    ``SLIPPAGE_BPS_INVALID`` before sending. ``trailing_distance_bps`` is
    1 to 10000 for the same reason: a SELL trailing stop takes at most 9999,
    and the server answers ``TRAILING_DISTANCE_INVALID`` for its 10000.
    """
    # The handler authorises the sub-account after request validation and
    # before its own checks (an empty patch among them).
    held = held_sub_account(sub_account_id)
    with validation_order(held):
        built = call(
            pure._modify_trigger,
            trigger_id,
            symbol_id,
            symbol,
            None if held else sub_account_id,
            trigger_price,
            trailing_distance_ticks,
            trailing_distance_bps,
            activation_price,
            max_slippage_ticks,
            max_slippage_bps,
        )
    return message(built, triggers_pb2.ModifyTriggerRequest())


def _contract_max_trigger_ids() -> int:
    """The ``trigger_ids`` limit the public contract sets on a batch cancel."""
    return contract_repeated_items(triggers_pb2.BatchCancelTriggersRequest, "trigger_ids")[1]


# Trigger IDs one BatchCancelTriggers request accepts, from the contract.
BATCH_CANCEL_TRIGGERS_MAX_IDS = _contract_max_trigger_ids()


def batch_cancel_triggers_to_proto(
    *,
    trigger_ids: Sequence[str | int],
    sub_account_id: str | int | None = None,
    request_id: str | None = None,
) -> triggers_pb2.BatchCancelTriggersRequest:
    """Encode a batch trigger cancel.

    ``trigger_ids`` takes 1 to 50 distinct non-zero trigger IDs, each its
    public ID (``trg_`` and base58) or an ``int``, sent in the order given.
    ``request_id`` is the request's idempotency key; left out or empty, one
    is generated.
    """
    if isinstance(trigger_ids, (str, bytes)):
        raise PolyesterValidationError("trigger_ids must be a list of trigger IDs")
    count = len(trigger_ids)
    # A batch too large first; then request validation's order (the
    # request_id, then trigger_ids: its count, its repeats, then each ID); then
    # the handler's refusal of a sub-account of 0.
    if count > BATCH_CANCEL_TRIGGERS_MAX_IDS:
        raise batch_too_large(
            f"batch_cancel accepts at most {BATCH_CANCEL_TRIGGERS_MAX_IDS} trigger IDs; "
            f"received {count}",
            "trigger_ids",
        )
    proto = triggers_pb2.BatchCancelTriggersRequest(
        request_id=exact_request_id(
            request_id, "trg-cancel", request=triggers_pb2.BatchCancelTriggersRequest
        )
    )
    if count == 0:
        raise validation_refusal(
            "batch_cancel requires at least one trigger ID",
            "trigger_ids",
            "repeated.min_items",
            request=triggers_pb2.BatchCancelTriggersRequest,
        )
    ids: list[int] = []
    zero: PolyesterValidationError | None = None
    for index, value in enumerate(trigger_ids):
        try:
            parsed = trigger_id_to_int(value, proto, "trigger_ids", f"trigger_ids[{index}]")
        except PolyesterValidationError as exc:
            if exc.code != VALIDATION_ERROR:
                raise
            # An ID of 0 is refused after the list's own rule, a repeat.
            zero = zero or exc
            continue
        if parsed in ids:
            raise validation_refusal(
                f"trigger_ids[{index}] repeats trigger ID {value!r}; trigger IDs must be distinct",
                "trigger_ids",
                "repeated.unique",
                request=triggers_pb2.BatchCancelTriggersRequest,
            )
        ids.append(parsed)
    if zero is not None:
        raise zero
    proto.trigger_ids.extend(ids)
    if sub_account_id is not None:
        proto.subaccount_id = batch_cancel_subaccount_id(sub_account_id)
    return proto


def trigger_id_to_int(
    value: str | int,
    message: Message | type[Message],
    field: str = "trigger_id",
    label: str = "trigger_id",
) -> int:
    """A trigger ID a write call acts on, for ``field`` of ``message``, as
    :func:`~polyester.codecs.public_id.id_value` reads it (``trg_`` and
    base58, or an ``int``). One that decodes to 0 breaks request validation's
    ``fixed64.gt`` and carries ``ERROR_CODE_VALIDATION_ERROR``, named
    ``label``."""
    return id_value(message, field, value, label, zero=pure._VALIDATION_ERROR)


def batch_cancel_subaccount_id(value: str | int) -> int:
    """A batch trigger cancel's sub-account ID: its public ID (``acc_`` and
    base58) or an ``int``. One that decodes to 0 (``0``, ``"acc_1"``) names no
    account there and is refused with ``ERROR_CODE_INVALID_ARGUMENT``; any
    other refusal is the usual one."""
    return call(pure._batch_cancel_subaccount_id, value)


def cancel_all_trigger_symbol_ids(values: object) -> list[int]:
    """``triggers.cancel_all``'s ``symbol_ids`` as pair IDs, or refused.

    A str, raw bytes (``memoryview`` included) or mapping is refused, never
    iterated, so ``b"\\x01"`` is not pair 1 and an empty buffer never widens
    the cancel to every pair.
    """
    if isinstance(values, memoryview):
        raise PolyesterValidationError(
            "triggers.cancel_all symbol_ids must be a list of integer market IDs, not memoryview"
        )
    return market_ids(values, "triggers.cancel_all symbol_ids")


# The contract's bounds on a CancelAllTriggers request.
CANCEL_ALL_TRIGGERS_MAX_SYMBOLS = 100
CANCEL_ALL_TRIGGERS_MAX_TYPES = 5


def cancel_all_triggers_to_proto(
    *,
    sub_account_id: str | int | None = None,
    symbol_ids: Sequence[int] = (),
    side: str | None = None,
    trigger_types: Sequence[str] | None = None,
    dry_run: bool = False,
    request_id: str | None = None,
) -> triggers_pb2.CancelAllTriggersRequest:
    """Encode a cancel of every matching trigger.

    ``symbol_ids`` are resolved pair IDs (empty matches every pair), ``side``
    is ``buy`` or ``sell`` (``None`` matches both) and ``trigger_types`` takes
    up to 5 ``triggers.create`` type labels (empty matches every type);
    repeats are sent once. ``request_id`` is the request's idempotency key,
    sent exactly as given: one that is not 1 to 64 of ``[A-Za-z0-9._:/-]``,
    an empty or padded one included, is refused, never replaced, so a retry
    cannot become a new cancel. Left out (``None``), one is generated.
    """
    dry_run = check_dry_run(dry_run)
    proto = triggers_pb2.CancelAllTriggersRequest(dry_run=dry_run)
    # A str, raw bytes or mapping is refused, never iterated: b"\x01" is not pair 1.
    unique_ids = list(dict.fromkeys(cancel_all_trigger_symbol_ids(symbol_ids)))
    if len(unique_ids) > CANCEL_ALL_TRIGGERS_MAX_SYMBOLS:
        raise cancel_scope_too_large(
            f"triggers.cancel_all accepts at most {CANCEL_ALL_TRIGGERS_MAX_SYMBOLS} pairs",
            request=triggers_pb2.CancelAllTriggersRequest,
        )
    if 0 in unique_ids:
        raise validation_refusal(
            "triggers.cancel_all symbol_ids must be positive",
            f"symbol_ids[{unique_ids.index(0)}]",
            "uint32.gt",
            request=triggers_pb2.CancelAllTriggersRequest,
        )
    proto.symbol_ids.extend(unique_ids)
    if side is not None:
        key = side.strip().lower() if isinstance(side, str) else ""
        if key not in ("buy", "sell"):
            code = INVALID_SIDE if isinstance(side, str) else None
            raise PolyesterValidationError("side must be buy or sell", code=code)
        proto.side = orders_pb2.BUY if key == "buy" else orders_pb2.SELL
    # Request validation's order: the request_id (field 5) before the trigger
    # types (field 6), a label that names none included.
    proto.request_id = exact_request_id(
        request_id, "trg-cancel-all", request=triggers_pb2.CancelAllTriggersRequest
    )
    if trigger_types is not None:
        if isinstance(
            trigger_types, str | bytes | bytearray | memoryview | Mapping
        ) or not isinstance(trigger_types, Iterable):
            raise PolyesterValidationError("trigger_types must be a list of trigger types")
        types = list(dict.fromkeys(trigger_type_to_proto(value) for value in trigger_types))
        proto.trigger_types.extend(types)
    if len(proto.trigger_types) > CANCEL_ALL_TRIGGERS_MAX_TYPES:
        raise validation_refusal(
            f"trigger_types takes at most {CANCEL_ALL_TRIGGERS_MAX_TYPES} distinct types",
            "trigger_types",
            "repeated.max_items",
            request=triggers_pb2.CancelAllTriggersRequest,
        )
    # The handler's sub-account, after request validation.
    if sub_account_id is not None:
        proto.subaccount_id = parse_account_id(sub_account_id, "sub_account_id")
    return proto


# The contract's rule on TriggerIntent.client_trigger_id: 1 to 36 bytes of
# UTF-8 without NUL (U+0000).
CLIENT_TRIGGER_ID_MAX_BYTES = contract_string_max_bytes(
    triggers_pb2.TriggerIntent, "client_trigger_id"
)


def _client_trigger_id(value: object) -> str:
    """``value`` unchanged when the contract takes it as a client trigger ID."""
    return call(pure._client_trigger_id, value)
