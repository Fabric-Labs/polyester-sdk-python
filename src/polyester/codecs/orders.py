from __future__ import annotations

import copy
from collections.abc import Iterator, Mapping, Sequence
from contextlib import contextmanager
from datetime import UTC, datetime
from typing import Any

import msgspec
from google.protobuf.timestamp_pb2 import Timestamp

from polyester.catalogs import CatalogManager
from polyester.codecs.correlation_id import (
    REQUEST_ID_MAX_LEN,
    check_correlation_id,
    exact_request_id,
    refuse_liquidation_prefix,
    refuse_trigger_child_prefix,
)
from polyester.codecs.public_id import PUBLIC_ID_PREFIXES, field_kind
from polyester.codecs.pure_bridge import call, message, pure
from polyester.codecs.refusal_codes import (
    BATCH_TOO_LARGE,
    CANCEL_ALL_AFTER_TIMEOUT_INVALID,
    CANCEL_SCOPE_TOO_LARGE,
    INVALID_MODIFY_BEHAVIOR,
    INVALID_SIDE,
    validation_order,
    validation_refusal,
)
from polyester.codecs.scalars import (
    UINT32_MAX,
    exact_integer,
    market_id,
    market_ids,
    parse_account_id,
    refuse_item_scope,
)
from polyester.codecs.schema_text import schema_message, schema_violation
from polyester.errors import PolyesterValidationError
from polyester.gen.buf.validate import validate_pb2
from polyester.gen.orders.v1 import orders_pb2, orders_read_pb2
from polyester.models import BatchReplaceItem, CreateOrderRequest
from polyester.models.order_key import OrderKey
from polyester.models.trading import (
    AttachedRisk,
    OrderFieldViolation,
    OrderPeg,
    RiskLeg,
    TrailingStop,
)

ORDER_SIDE_TO_PROTO: dict[str, str] = pure._SIDES
ORDER_TYPE_TO_PROTO: dict[str, str] = pure._ORDER_TYPES
TIF_TO_PROTO: dict[str, str] = pure._TIFS
FEE_ASSET_TO_PROTO: dict[str, str] = pure._FEE_ASSETS
PEG_REFERENCE_TO_PROTO: dict[str, str] = pure._PEG_REFERENCES
MODIFY_BEHAVIOR_TO_PROTO: dict[str, str] = pure._MODIFY_BEHAVIORS


def _contract_max_items(request: Any) -> int:
    """Return the ``items`` limit the public contract sets on a batch request."""
    options = request.DESCRIPTOR.fields_by_name["items"].GetOptions()
    return int(options.Extensions[validate_pb2.field].repeated.max_items)


# Items each batch operation accepts, from the contract's validation rules.
BATCH_MAX_ITEMS: dict[str, int] = {
    "batch_create": _contract_max_items(orders_pb2.BatchCreateOrdersRequest),
    "batch_cancel": _contract_max_items(orders_pb2.BatchCancelOrdersRequest),
    "batch_replace": _contract_max_items(orders_pb2.BatchReplaceOrdersRequest),
}

QTY_STEP_SIZE: str = pure._QTY_STEP_SIZE
PRICE_TICK_SIZE: str = pure._PRICE_TICK_SIZE


def gtd_expires_at_text(value: object) -> str | None:
    """A caller's ``expires_at``: ``None`` or an RFC3339 string. Any other
    type (an int of seconds or milliseconds, a ``datetime``) is refused by
    name rather than read."""
    return call(pure._gtd_text, value)


def parse_gtd_expire_at(
    value: object,
    *,
    now: datetime | None = None,
) -> Timestamp:
    """Parse a UTC RFC3339 ``expires_at`` and enforce the 1s–30d GTD window."""
    timestamp = Timestamp()
    timestamp.FromJsonString(call(pure._gtd_expire_at, value, now or datetime.now(UTC)))
    return timestamp


def validate_batch_size(operation: str, length: int) -> None:
    refuse_batch_too_large(operation, length)
    if length == 0:
        raise empty_batch_refusal(operation)


def held_sub_account(sub_account_id: object) -> PolyesterValidationError | None:
    """The refusal of a request's sub-account, held to be raised in its place
    (see :func:`~polyester.codecs.refusal_codes.validation_order`): the
    server's handler authorises the sub-account after request validation and
    before its own checks. ``None`` when there is none to refuse."""
    if sub_account_id is None:
        return None
    try:
        parse_account_id(sub_account_id, "sub_account_id")  # type: ignore[arg-type]
    except PolyesterValidationError as exc:
        return exc
    return None


def batch_too_large(message: str, field: str) -> PolyesterValidationError:
    """``ERROR_CODE_BATCH_TOO_LARGE`` with ``message``, naming ``field`` and
    its ``max_items`` rule, as the server answers a batch over its limit."""
    violation = OrderFieldViolation(field_path=field, rule_id="max_items", message=message)
    return PolyesterValidationError(message, code=BATCH_TOO_LARGE, violations=[violation])


def refuse_batch_too_large(operation: str, length: int) -> None:
    """Refuse a batch over its limit, ``ERROR_CODE_BATCH_TOO_LARGE``, which
    the server answers before any other refusal of the batch."""
    limit = BATCH_MAX_ITEMS[operation]
    if length > limit:
        message = f"{operation} accepts at most {limit} items; received {length}"
        raise batch_too_large(message, "items")


# What each batch takes per item, besides a mapping, and how a refusal says it.
_BATCH_ITEM_TYPES: dict[str, tuple[tuple[type, ...], str]] = {
    "batch_create": ((CreateOrderRequest,), "a CreateOrderRequest or a dict"),
    "batch_replace": ((BatchReplaceItem,), "a BatchReplaceItem or a dict"),
    "batch_cancel": ((), "a dict"),
}


def refuse_batch_items(operation: str, items: Sequence[object]) -> None:
    """Refuse a batch too large, then the first item that is no item of
    ``operation``, named under its index (``items[i]: ``) with no code. A
    request with such an item cannot be built, as the server cannot decode
    it, so it comes before the request ID, the sub-account and every item's
    own fields."""
    refuse_batch_too_large(operation, len(items))
    kinds, accepted = _BATCH_ITEM_TYPES[operation]
    for index, item in enumerate(items):
        if not isinstance(item, (Mapping, *kinds)):
            label = operation.replace("_", " ")
            raise PolyesterValidationError(
                f"items[{index}]: each {label} item must be {accepted}, not {type(item).__name__}"
            )


# Each batch's request, for request validation's text.
_BATCH_REQUESTS: dict[str, Any] = {
    "batch_cancel": orders_pb2.BatchCancelOrdersRequest,
    "batch_replace": orders_pb2.BatchReplaceOrdersRequest,
}


def empty_batch_refusal(operation: str) -> PolyesterValidationError:
    """The refusal of a batch with no item: a batch create's handler answers
    ``min_items``, with the SDK's sentence; request validation, which checks
    the other batches, ``repeated.min_items``, with its own text."""
    message = f"{operation} requires at least one item"
    if operation == "batch_create":
        return validation_refusal(message, "items", "min_items", request=None)
    request = _BATCH_REQUESTS[operation]
    return validation_refusal(message, "items", "repeated.min_items", request=request)


def refuse_batch_envelope(
    operation: str, request_id: object, count: int, *, rule: str | None = None
) -> str:
    """A batch's request_id, then an empty batch, refused as the server refuses
    them, after a batch too large and before any item; the request_id to send
    (one is generated for ``None``)."""
    prefix = {"batch_create": "batch-create", "batch_cancel": "batch-cancel"}.get(
        operation, "batch-replace"
    )
    checked = exact_request_id(
        request_id, prefix, request=_BATCH_REQUESTS.get(operation), rule=rule
    )
    if count == 0:
        raise empty_batch_refusal(operation)
    return checked


def require_order_key(
    key: OrderKey, op: str, missing: tuple[str | None, str | None] = (None, None)
) -> OrderKey:
    """Validate a typed OrderKey for ``op`` (get/cancel/modify/batch).

    ``missing`` is the field path and rule of the server's refusal of no key
    (``None``), when it has one: that refusal then carries
    ``ERROR_CODE_VALIDATION_ERROR``."""
    return call(pure._require_order_key, key, op, missing)


def set_order_key(target: Any, key: OrderKey, *, op: str) -> None:
    """Set proto ``order_id`` / ``client_order_id`` oneof from a typed OrderKey."""
    built = call(pure._order_key, key, op)
    if "orderId" in built:
        target.order_id = int(built["orderId"])
    else:
        target.client_order_id = built["clientOrderId"]


def _item_order_key(
    item: dict[str, Any], *, label: str, missing: tuple[str | None, str | None]
) -> OrderKey:
    if "order_id" in item or "client_order_id" in item:
        raise PolyesterValidationError(
            f"{label} items use key=OrderId(...) or key=ClientOrderId(...); "
            "order_id/client_order_id fields are not accepted"
        )
    return require_order_key(item.get("key"), label, missing)  # type: ignore[arg-type]


_CREATE_ORDER_FIELDS = frozenset(f.name for f in msgspec.structs.fields(CreateOrderRequest))


def normalize_create_order_request(
    request: CreateOrderRequest | Mapping[str, Any] | None = None,
    **kwargs: Any,
) -> CreateOrderRequest:
    if request is not None and kwargs:
        raise PolyesterValidationError("Pass either request or keyword arguments, not both")
    return _normalize_create_request(request if request is not None else kwargs)


def normalize_batch_create_item(item: Mapping[str, Any]) -> CreateOrderRequest:
    """A batch create item as a :class:`CreateOrderRequest`. It may lack its
    market, side or sizing: the API rejects such an item alone."""
    return _normalize_create_request(item, send=True)


def _normalize_create_request(
    data: CreateOrderRequest | Mapping[str, Any], send: bool = False
) -> CreateOrderRequest:
    """``data`` as a :class:`CreateOrderRequest`. ``send=True`` reads a batch
    create item, which may lack its market, side or sizing: the API rejects
    such an item alone."""
    if isinstance(data, Mapping):
        # Unknown names, a non-string expires_at, wrong types and floats are
        # refused by name, before the conversion below.
        call(pure._normalize_create, dict(data), 1 if send else 0)
    # A missing order type is refused where the create handler reads the
    # execution, after qty, the client order ID, the fee asset and
    # self-trade prevention: the request is read without one until then. A
    # batch create item may lack its side too, which the API rejects.
    source: object = data
    missing: dict[str, Any] = {}
    if isinstance(data, Mapping):
        missing = {k: None for k in ("side", "order_type") if data.get(k) is None}
        if missing:
            # Placeholders the conversion needs; the missing fields read None.
            source = {
                **data,
                "side": data.get("side") or "buy",
                "order_type": data.get("order_type") or "limit",
            }
    try:
        normalized = msgspec.convert(source, type=CreateOrderRequest)
    except (msgspec.ValidationError, TypeError) as exc:
        raise PolyesterValidationError("Invalid orders.create request") from exc
    if missing:
        normalized = msgspec.structs.replace(normalized, **missing)
    if not isinstance(normalized.allow_borrow, bool):
        # A CreateOrderRequest is not type-checked: "false" would read as true.
        raise PolyesterValidationError("Invalid orders.create request: allow_borrow")
    gtd_expires_at_text(normalized.expires_at)
    call(pure._refuse_float_amounts, _create_fields(normalized))
    return normalized


def _codec_quantity_scale(value: object | None, quantity_scale: int | None) -> int:
    return call(pure._codec_scale, value, quantity_scale)


def _create_fields(request: CreateOrderRequest) -> dict[str, Any]:
    """The request's fields as the shared builder takes them: typed attached
    risk and peg models as dicts."""
    fields = {name: getattr(request, name) for name in _CREATE_ORDER_FIELDS}
    fields["attached_risk"] = _risk_input(fields["attached_risk"])
    peg = fields["peg"]
    if isinstance(peg, OrderPeg):
        fields["peg"] = {
            "reference": peg.reference,
            "offset_increments": peg.offset_increments,
        }
    elif isinstance(peg, Mapping) and not isinstance(peg, dict):
        fields["peg"] = dict(peg)
    return fields


def _risk_input(value: object) -> object:
    return _attached_risk_to_dict(value) if isinstance(value, AttachedRisk) else value


def order_intent_from_request(
    request: CreateOrderRequest,
    *,
    quantity_scale: int | None = None,
    quote_quantity_scale: int | None = None,
    send: bool = False,
) -> orders_pb2.OrderIntent:
    """Build an :class:`OrderIntent` from the flat public request shape.

    The flat ``order_type``/``tif``/``post_only`` inputs are mapped onto the
    explicit execution oneof (``market_ioc``/``limit_gtc``/``limit_ioc``/
    ``limit_fok``/``limit_gtd``). The rules are ``polyester.pure``'s.

    ``send=True`` encodes a batch create item: a mistake the API rejects in
    that item alone, leaving the other items to go on, is sent as given
    instead of refused, and the item's result carries the API's rejection.
    What the request cannot carry is still refused.
    """
    built = call(
        pure._order_intent,
        _create_fields(request),
        quantity_scale,
        quote_quantity_scale,
        datetime.now(UTC),
        1 if send else 0,
    )
    if not send:
        refuse_trigger_child_prefix(built.get("clientOrderId"), "client_order_id")
    return message(built, orders_pb2.OrderIntent())


def create_order_to_proto(
    request: CreateOrderRequest,
    *,
    quantity_scale: int | None = None,
    quote_quantity_scale: int | None = None,
) -> orders_pb2.CreateOrderRequest:
    proto = orders_pb2.CreateOrderRequest(
        order=order_intent_from_request(
            request,
            quantity_scale=quantity_scale,
            quote_quantity_scale=quote_quantity_scale,
        )
    )
    if request.sub_account_id is not None:
        proto.subaccount_id = parse_account_id(request.sub_account_id, "sub_account_id")
    return proto


def preview_order_to_proto(
    request: CreateOrderRequest,
    *,
    quantity_scale: int | None = None,
    quote_quantity_scale: int | None = None,
) -> orders_pb2.PreviewOrderRequest:
    """Build a preview request from the same public shape as ``create``.

    Wire reshape of ``PreviewOrderRequest`` to wrap an ``OrderIntent``
    (``subaccount_id`` + ``order``), matching ``CreateOrderRequest``.
    """
    proto = orders_pb2.PreviewOrderRequest(
        order=order_intent_from_request(
            request,
            quantity_scale=quantity_scale,
            quote_quantity_scale=quote_quantity_scale,
        )
    )
    if request.sub_account_id is not None:
        proto.subaccount_id = parse_account_id(request.sub_account_id, "sub_account_id")
    return proto


def _reject_unknown_keys(data: dict[str, Any], allowed: frozenset[str], *, field_name: str) -> None:
    call(pure._reject_unknown, data, allowed, field_name)


def _risk_leg_model_to_dict(leg: RiskLeg) -> dict[str, Any]:
    out: dict[str, Any] = {}
    if leg.trigger_price is not None:
        out["trigger_price"] = leg.trigger_price
    if leg.order_type:
        out["order_type"] = leg.order_type
    if leg.limit_price is not None:
        out["limit_price"] = leg.limit_price
    if leg.trigger_price_source:
        out["trigger_price_source"] = leg.trigger_price_source
    return out


def _trailing_stop_model_to_dict(stop: TrailingStop) -> dict[str, Any]:
    out: dict[str, Any] = {}
    if stop.distance_ticks:
        out["trailing_distance_ticks"] = stop.distance_ticks
    if stop.distance_bps:
        out["trailing_distance_bps"] = stop.distance_bps
    if stop.max_slippage_ticks:
        out["max_slippage_ticks"] = stop.max_slippage_ticks
    if stop.max_slippage_bps:
        out["max_slippage_bps"] = stop.max_slippage_bps
    if stop.activation_price is not None:
        out["activation_price"] = stop.activation_price
    if stop.limit_price is not None:
        out["limit_price"] = stop.limit_price
    if stop.trigger_price_source:
        out["trigger_price_source"] = stop.trigger_price_source
    if stop.order_type:
        out["order_type"] = stop.order_type
    return out


def _attached_risk_to_dict(risk: AttachedRisk) -> dict[str, Any]:
    out: dict[str, Any] = {}
    if risk.take_profit is not None:
        out["take_profit"] = _risk_leg_model_to_dict(risk.take_profit)
    if risk.stop_loss is not None:
        out["stop_loss"] = _risk_leg_model_to_dict(risk.stop_loss)
    if risk.trailing_stop is not None:
        out["trailing_stop"] = _trailing_stop_model_to_dict(risk.trailing_stop)
    if risk.oco:
        out["oco"] = True
    return out


def risk_policy_from_dict(
    data: dict[str, Any] | AttachedRisk | None,
    *,
    symbol: str | None = None,
    side: str | None = None,
    risk_field: str = "order.attached_risk",
) -> orders_pb2.RiskPolicy | None:
    """Encode public attached-risk input onto the write ``RiskPolicy`` wire.

    Accepts ``AttachedRisk`` / ``RiskLeg`` models, friendly keys
    (``trigger_price``, ``order_type``, ``limit_price``), and proto-JSON
    (``trigger_price_ticks``, ``child.market_ioc`` / ``child.limit_gtc``).
    Unknown fields and the extra ``child.execution`` wrapper are rejected.
    A dict may spell a field in snake_case or camelCase (``trigger_price`` or
    ``triggerPrice``). A key set to ``None`` counts as absent. When a field or an
    object is given in both spellings, each is checked as it would be alone, and
    one that is refused raises its own error; two that pass must encode alike
    (``"90"`` and ``"90.0"``, ``last`` and ``last_price``), or
    :class:`PolyesterValidationError` names both keys. The one encoding is sent.

    ``side`` is the parent order's side when known. A selling order's trailing
    stop buys back, so it requires ``limit_price``; a buying order's must not
    set one. Without a side (modify, batch replace), a positive maximum and a
    maximum of 0, which is no maximum, are sent, and the server applies that
    rule: ``ERROR_CODE_TRAILING_LIMIT_PRICE_BUY_ONLY`` for a maximum when the
    order buys, ``ERROR_CODE_TRIGGER_BUY_REQUIRES_LIMIT`` for none when it
    sells. A maximum below zero is refused before sending with
    ``ERROR_CODE_BAD_PRICE`` / ``positive``, as on create.

    A refused trailing-stop maximum raises :class:`PolyesterValidationError`
    with the code and the violation (rule ID and ``field_path`` under
    ``risk_field``) the server answers for the same mistake: set on a buying
    order, any maximum that parses,
    ``ERROR_CODE_TRAILING_LIMIT_PRICE_BUY_ONLY`` / ``sell_unset``;
    missing or not positive on a selling order
    ``ERROR_CODE_TRIGGER_BUY_REQUIRES_LIMIT`` / ``buy_required``; below the
    activation price on an order that does not buy ``ERROR_CODE_BAD_PRICE`` /
    ``buy_at_least_activation``. A maximum that does not parse, is finer than
    the price tick or is beyond int64 keeps its own error, on every side.

    ``oco`` needs ``take_profit`` and one stop leg: a one-leg OCO policy
    raises :class:`PolyesterValidationError` with the contract's
    ``risk_policy.oco_requires_tp_and_one_stop`` violation at ``risk_field``.
    """
    built = call(pure._risk_policy, _risk_input(data), symbol, side, risk_field)
    return None if built is None else message(built, orders_pb2.RiskPolicy())


# Fields a batch item dictionary may carry. Account scope and order_id /
# client_order_id keys are refused earlier with their own messages.
_BATCH_REPLACE_ITEM_KEYS = frozenset(
    {
        "key",
        "new_price",
        "new_qty",
        "new_client_order_id",
        "new_attached_risk",
        "clear_attached_risk",
    }
)


def replacement_risk_policy(
    new_attached_risk: dict[str, Any] | AttachedRisk | None,
    clear_attached_risk: object,
    *,
    symbol: str | None,
    risk_field: str = "new_attached_risk",
    send: bool = False,
) -> orders_pb2.RiskPolicy | None:
    """The ``new_attached_risk`` of a modify or a batch replace item.

    ``clear_attached_risk=True`` sends an empty ``RiskPolicy``, which removes
    the order's take-profit, stop-loss and trailing stop; with a
    ``new_attached_risk`` it raises. Otherwise ``None`` leaves the legs
    unchanged, and an empty risk raises. ``risk_field`` is the field path a
    violation names: ``items[i].new_attached_risk`` for an item of a whole
    batch request. ``send=True`` encodes a batch replace item: a leg mistake
    the API's handler rejects in that item alone is sent as given.
    """
    built = call(
        pure._replacement_risk,
        _risk_input(new_attached_risk),
        clear_attached_risk,
        symbol,
        risk_field,
        2 if send else 0,
    )
    return None if built is None else message(built, orders_pb2.RiskPolicy())


_BATCH_CANCEL_ITEM_KEYS = frozenset({"key", "symbol_id"})


@contextmanager
def batch_item_refusals(index: int, path_base: str = "") -> Iterator[None]:
    """Name a refusal raised inside under batch item ``index``.

    A :class:`PolyesterValidationError` that names no field (no violation) is
    raised again as ``items[i]: <message>``, with the Go SDK's separator. One
    that names a field keeps its message, as a single request words it, and
    each violation's ``field_path`` is named under the item
    (``items[i].base_qty_scaled``), unless it already is, as the contract's
    ``FieldViolation.field_path`` does for a whole batch request. A
    ``field_path`` under ``path_base`` (a single request's ``order.``, where
    a batch carries the item itself) is named under the item in its place.
    The class, code and every other attribute are kept, and the item's own
    refusal is chained as its cause.
    """
    prefix = f"items[{index}]."

    def named_path(path: str) -> str:
        if path_base and path.startswith(path_base):
            path = path[len(path_base) :]
        # A rule on the item itself ("") names the item.
        return prefix + path if path else prefix[:-1]

    try:
        yield
    except PolyesterValidationError as exc:
        message = str(exc)
        named = message if exc.violations else f"items[{index}]: {message}"
        violations = [
            v
            if f"{v.field_path}.".startswith(prefix)
            else msgspec.structs.replace(v, field_path=named_path(v.field_path))
            for v in exc.violations
        ]
        if named == message and violations == exc.violations:
            raise
        renamed = copy.copy(exc)
        renamed.args = (named,)
        renamed.violations = violations
        raise renamed from exc


def batch_replace_item_to_proto(
    item: BatchReplaceItem | dict[str, Any],
    *,
    quantity_scale: int,
    symbol: str | None = None,
    symbol_id: int | None = None,
    field_prefix: str = "",
    send: bool = False,
) -> orders_pb2.BatchReplaceOrderItem:
    """One batch replace item. A violation of any of its fields names it
    under ``field_prefix``: the field alone by default (``new_price_ticks``),
    under the item's index (``items[i].new_price_ticks``) when
    :func:`batch_replace_orders_to_proto` encodes a whole request, as the
    contract's ``FieldViolation.field_path`` does. A tick or step violation
    names the wire field (``new_price_ticks``, ``new_qty_scaled``). A message
    names the argument alone (``new_price``, ``new_qty``), as a modify does."""
    if isinstance(item, BatchReplaceItem):
        item = {
            "key": item.key,
            "new_price": item.new_price,
            "new_qty": item.new_qty,
            "new_client_order_id": item.new_client_order_id,
            "new_attached_risk": item.new_attached_risk,
            "clear_attached_risk": item.clear_attached_risk,
        }
    refuse_item_scope(item, "batch_replace")
    new_price = item.get("new_price")
    new_qty = item.get("new_qty")
    new_attached_risk = item.get("new_attached_risk")
    clear_attached_risk = item.get("clear_attached_risk", False)
    # Request validation's order: the item's rule, its oneof key, then its
    # fields (new_price, new_qty, new_attached_risk, new_client_order_id).
    if (
        new_price is None
        and new_qty is None
        and new_attached_risk is None
        and clear_attached_risk is False
    ):
        raise validation_refusal(
            "each batch item requires new_price, new_qty, new_attached_risk, "
            "and/or clear_attached_risk",
            field_prefix.removesuffix("."),
            "batch_replace_item.patch_required",
            # An item encoded alone names the item's own rule.
            request=orders_pb2.BatchReplaceOrdersRequest
            if field_prefix
            else orders_pb2.BatchReplaceOrderItem,
        )
    key = _item_order_key(item, label="each batch replace item", missing=("key", "required"))
    _reject_unknown_keys(item, _BATCH_REPLACE_ITEM_KEYS, field_name="batch_replace item")
    proto = orders_pb2.BatchReplaceOrderItem()
    set_order_key(proto, key, op="each batch replace item")
    # The new price and quantity follow a modify's rules.
    if new_price is not None:
        proto.new_price_ticks = call(pure._new_price_ticks, new_price, symbol, field_prefix)
    if new_qty is not None:
        proto.new_qty_scaled = call(
            pure._new_qty_scaled, new_qty, quantity_scale, symbol, symbol_id, field_prefix
        )
    risk = replacement_risk_policy(
        new_attached_risk,
        clear_attached_risk,
        symbol=symbol,
        risk_field=f"{field_prefix}new_attached_risk",
        send=send,
    )
    if risk is not None:
        proto.new_attached_risk.CopyFrom(risk)
    # A modify's rule: None or "" keeps the ID; a blank one or any other
    # non-string is refused, and an ID is sent as given.
    new_client_order_id = call(
        pure._optional_client_id,
        item.get("new_client_order_id"),
        "new_client_order_id",
        path=f"{field_prefix}new_client_order_id",
    )
    if new_client_order_id is not None:
        proto.new_client_order_id = new_client_order_id
    return proto


def batch_create_orders_to_proto(
    *,
    items: Sequence[CreateOrderRequest | Mapping[str, Any]],
    sub_account_id: str | int | None = None,
    request_id: str | None = None,
    quantity_scale: int | None = None,
    item_scales: Sequence[tuple[int | None, int | None]] | None = None,
) -> orders_pb2.BatchCreateOrdersRequest:
    refuse_batch_items("batch_create", items)
    proto = orders_pb2.BatchCreateOrdersRequest()
    if item_scales is not None and len(item_scales) != len(items):
        raise PolyesterValidationError("batch_create requires scales for every item")
    # The batch create handler checks request_id itself: its rule is format.
    proto.request_id = refuse_batch_envelope("batch_create", request_id, len(items), rule="format")
    # The handler's sub-account, after the envelope and before the items.
    if sub_account_id is not None:
        proto.subaccount_id = parse_account_id(sub_account_id, "sub_account_id")
    for index, item in enumerate(items):
        # An item's refusal names it: a violation's path under its index, as
        # the contract's FieldViolation.field_path does (items[i]. in place of
        # order.), and a refusal that names no field items[i]: before it. A
        # repeated client_order_id is sent: the API rejects the later item.
        proto.items.append(_batch_create_item(item, index, quantity_scale, item_scales))
    return proto


def _batch_create_item(
    item: CreateOrderRequest | Mapping[str, Any],
    index: int,
    quantity_scale: int | None,
    item_scales: Sequence[tuple[int | None, int | None]] | None,
) -> orders_pb2.OrderIntent:
    with batch_item_refusals(index, "order."):
        normalized = (
            item if isinstance(item, CreateOrderRequest) else normalize_batch_create_item(item)
        )
        if normalized.sub_account_id is not None:
            raise PolyesterValidationError(
                "batch_create item scope is unsupported; use the batch-level sub_account_id"
            )
        base_scale, quote_scale = (
            item_scales[index] if item_scales is not None else (quantity_scale, None)
        )
        # Sent as given where the API rejects the item alone.
        return order_intent_from_request(
            normalized, quantity_scale=base_scale, quote_quantity_scale=quote_scale, send=True
        )


def batch_cancel_item_to_proto(
    item: dict[str, Any], *, path: str = ""
) -> orders_pb2.BatchCancelItem:
    """One batch cancel item; ``path`` names it in the request
    (``items[i]``), where request validation refuses an item without a key.
    An item that is no mapping is refused with no code in
    :func:`refuse_batch_items`' words, naming no item, as this codec's other
    refusals name none: a batch refuses it under ``items[i]: `` first."""
    if not isinstance(item, Mapping):
        accepted = _BATCH_ITEM_TYPES["batch_cancel"][1]
        raise PolyesterValidationError(
            f"each batch cancel item must be {accepted}, not {type(item).__name__}"
        )
    refuse_item_scope(item, "batch_cancel")
    key = _item_order_key(
        item, label="each batch cancel item", missing=(path, "batch_cancel_item.key_required")
    )
    _reject_unknown_keys(item, _BATCH_CANCEL_ITEM_KEYS, field_name="batch_cancel item")
    symbol_id = item.get("symbol_id")
    proto = orders_pb2.BatchCancelItem()
    try:
        set_order_key(proto, key, op="each batch cancel item")
    except PolyesterValidationError as exc:
        # The key's field by the item's own rules (its client order ID may be
        # empty): under the item in a batch (items[i].client_order_id), or the
        # item's own field when it is encoded alone.
        exc.violations = [
            schema_violation(
                orders_pb2.BatchCancelOrdersRequest, f"{path}.{v.field_path}", v.rule_id
            )
            if path
            else schema_violation(orders_pb2.BatchCancelItem, v.field_path, v.rule_id)
            for v in exc.violations
        ]
        raise
    if symbol_id is not None:
        proto.symbol_id = market_id(symbol_id, "each batch cancel item symbol_id")
    return proto


def batch_cancel_orders_to_proto(
    *,
    items: list[dict[str, Any]],
    sub_account_id: str | int | None = None,
    request_id: str | None = None,
) -> orders_pb2.BatchCancelOrdersRequest:
    refuse_batch_items("batch_cancel", items)
    proto = orders_pb2.BatchCancelOrdersRequest()
    proto.request_id = refuse_batch_envelope("batch_cancel", request_id, len(items))
    for index, item in enumerate(items):
        with batch_item_refusals(index):
            proto.items.append(batch_cancel_item_to_proto(item, path=f"items[{index}]"))
    # The handler's sub-account, after request validation.
    if sub_account_id is not None:
        proto.subaccount_id = parse_account_id(sub_account_id, "sub_account_id")
    return proto


# Dead-man-switch timeouts the contract accepts besides 0 (which disarms it).
# The contract states the range only as a CEL rule on CancelAllAfterRequest;
# a unit test rebuilds that rule from these constants.
CANCEL_ALL_AFTER_MIN_TIMEOUT_SEC = 10
CANCEL_ALL_AFTER_MAX_TIMEOUT_SEC = 120


def _include_triggers(value: object, label: str) -> bool:
    if not isinstance(value, bool):
        raise PolyesterValidationError(f"{label} include_triggers must be a bool")
    return value


def check_modify_behavior(behavior: object) -> None:
    """Refuse a modify ``behavior`` that names none, before anything is awaited.

    ``None`` leaves it to the server. The request builder in ``pure.py`` checks
    the same rule again when it encodes the request.
    """
    if behavior is None:
        return
    name = behavior.lower() if isinstance(behavior, str) else ""
    if name not in pure._MODIFY_BEHAVIORS:
        # A string that names none carries the code; another type does not.
        raise PolyesterValidationError(
            "behavior must be amend_or_replace, amend_only, or replace_only",
            code=INVALID_MODIFY_BEHAVIOR if isinstance(behavior, str) else None,
        )


def cancel_side_to_proto(side: object) -> Any:
    """The one side a cancel, or an order or fill read, narrows to: ``"buy"``
    or ``"sell"``, in any case.

    Only an omitted side (``None``) matches both sides. Any other value, such as
    ``""``, ``0`` or ``False``, is refused rather than read as both sides.
    """
    key = side.lower() if isinstance(side, str) else ""
    if key not in ORDER_SIDE_TO_PROTO:
        code = INVALID_SIDE if isinstance(side, str) else None
        raise PolyesterValidationError("side must be buy or sell", code=code)
    return getattr(orders_pb2, ORDER_SIDE_TO_PROTO[key])


ORDER_HISTORY_STATUSES = ("filled", "canceled", "rejected")


def order_history_status_to_proto(status: object) -> Any:
    """The status an order history narrows to: ``"filled"``, ``"canceled"``
    or ``"rejected"``, in any case. Any other value is refused rather than
    read as every status."""
    key = status.lower() if isinstance(status, str) else ""
    if key not in ORDER_HISTORY_STATUSES:
        raise PolyesterValidationError("status must be filled, canceled or rejected")
    return getattr(orders_read_pb2, key.upper())


def check_dry_run(dry_run: object) -> bool:
    """A cancel-all's ``dry_run``, which must be a ``bool``: any other value,
    ``0`` and ``1`` included, is refused with no code."""
    if not isinstance(dry_run, bool):
        raise PolyesterValidationError("dry_run must be a bool")
    return dry_run


def cancel_scope_too_large(message: str, *, request: Any) -> PolyesterValidationError:
    """The refusal of a cancel-all (``request``) that names too many pairs."""
    violation = schema_violation(request, "symbol_ids", "repeated.max_items")
    return PolyesterValidationError(message, code=CANCEL_SCOPE_TOO_LARGE, violations=[violation])


def cancel_all_after_to_proto(
    *,
    sub_account_id: str | int | None = None,
    timeout_sec: int,
    symbol_id: int | None = None,
    side: str | None = None,
    request_id: str | None = None,
    include_triggers: bool = False,
) -> orders_pb2.CancelAllAfterRequest:
    timeout = exact_integer(
        timeout_sec,
        "cancel_all_after timeout_sec",
        min_value=0,
        max_value=UINT32_MAX,
    )
    if timeout != 0 and not (
        CANCEL_ALL_AFTER_MIN_TIMEOUT_SEC <= timeout <= CANCEL_ALL_AFTER_MAX_TIMEOUT_SEC
    ):
        message = (
            f"cancel_all_after timeout_sec must be 0 or between "
            f"{CANCEL_ALL_AFTER_MIN_TIMEOUT_SEC} and {CANCEL_ALL_AFTER_MAX_TIMEOUT_SEC}; "
            f"received {timeout}"
        )
        # The request's own rule, which the server reports on timeout_sec.
        rule = "cancel_all_after.timeout_range"
        violation = OrderFieldViolation(
            field_path="timeout_sec",
            rule_id=rule,
            message=schema_message(orders_pb2.CancelAllAfterRequest, "", rule),
        )
        raise PolyesterValidationError(
            message, code=CANCEL_ALL_AFTER_TIMEOUT_INVALID, violations=[violation]
        )
    proto = orders_pb2.CancelAllAfterRequest(
        timeout_sec=timeout,
        include_triggers=_include_triggers(include_triggers, "cancel_all_after"),
    )
    if symbol_id is not None:
        # 0 means every market, as when omitted.
        proto.symbol_id = market_id(symbol_id, "cancel_all_after symbol_id")
    if side is not None:
        proto.side = cancel_side_to_proto(side)
    # Request validation's order: the request's rule (the timeout), then its
    # fields, the request_id among the last.
    proto.request_id = exact_request_id(
        request_id, "cancel-after", request=orders_pb2.CancelAllAfterRequest
    )
    # The handler's sub-account, after request validation.
    if sub_account_id is not None:
        proto.subaccount_id = parse_account_id(sub_account_id, "sub_account_id")
    return proto


def batch_replace_orders_to_proto(
    *,
    items: list[BatchReplaceItem | dict[str, Any]],
    symbol_id: int,
    symbol: str | None = None,
    sub_account_id: str | int | None = None,
    request_id: str | None = None,
    quantity_scale: int | None = None,
) -> orders_pb2.BatchReplaceOrdersRequest:
    # A batch too large, then an item that is no item (a request that cannot
    # be built), then request validation's order: the request's rule
    # (distinct targets), its symbol_id, its request_id, then its items.
    refuse_batch_replace_head(items)
    if symbol_id <= 0:
        message = "batch_replace requires a resolved symbol_id"
        if symbol_id == 0:
            raise validation_refusal(
                message, "symbol_id", "uint32.gt", request=orders_pb2.BatchReplaceOrdersRequest
            )
        raise PolyesterValidationError(message)
    proto = orders_pb2.BatchReplaceOrdersRequest(
        symbol_id=symbol_id,
        request_id=refuse_batch_envelope("batch_replace", request_id, len(items)),
    )
    held = held_sub_account(sub_account_id)
    with validation_order(held):
        for index, item in enumerate(items):
            # A refusal of the whole request names the item's field under its
            # index, as the contract's FieldViolation.field_path does: the
            # item's own fields' violations by field_prefix, a refusal that
            # names no field by the wrapper (items[i]: ...).
            proto.items.append(_batch_replace_item(item, index, quantity_scale, symbol, symbol_id))
    # The handler's sub-account, after request validation.
    if sub_account_id is not None:
        proto.subaccount_id = parse_account_id(sub_account_id, "sub_account_id")
    return proto


def refuse_batch_replace_head(items: Sequence[BatchReplaceItem | dict[str, Any]]) -> None:
    """A batch replace's first refusals, which need no catalog: a batch too
    large, an item that is no item, then one naming an order twice (the
    request's own rule)."""
    refuse_batch_items("batch_replace", items)
    repeated = repeated_target_refusal([_replace_target(item) for item in items])
    if repeated is not None:
        raise repeated


def _batch_replace_item(
    item: BatchReplaceItem | dict[str, Any],
    index: int,
    quantity_scale: int | None,
    symbol: str | None,
    symbol_id: int,
) -> orders_pb2.BatchReplaceOrderItem:
    with batch_item_refusals(index):
        new_qty = item.new_qty if isinstance(item, BatchReplaceItem) else item.get("new_qty")
        item_scale = _codec_quantity_scale(new_qty, quantity_scale) if new_qty is not None else 0
        return batch_replace_item_to_proto(
            item,
            quantity_scale=item_scale,
            symbol=symbol,
            symbol_id=symbol_id,
            field_prefix=f"items[{index}].",
            send=True,
        )


def _replace_target(item: BatchReplaceItem | dict[str, Any]) -> tuple[int, str] | None:
    """The order a batch replace item names, as the server's
    ``batch_replace_orders.unique_targets`` rule compares the raw keys, before
    any key is checked: an order ID above 0, or else the client order ID.
    ``None`` for a key the request cannot carry."""
    key = item.key if isinstance(item, BatchReplaceItem) else item.get("key")
    value = getattr(key, "value", None)
    kind = getattr(key, "_polyester_kind", None)
    if kind == "client_order_id" and isinstance(value, str):
        # Compared exactly, as a key's client order ID is sent.
        return (0, value)
    if kind != "order_id" or isinstance(value, bool):
        return None
    if isinstance(value, int):
        order_id = value
    else:
        try:
            order_id = call(
                pure._parse_id,
                value,
                "order_id",
                PUBLIC_ID_PREFIXES[field_kind(orders_pb2.BatchReplaceOrderItem, "order_id")],
            )
        except PolyesterValidationError:
            return None
    return (order_id, "") if order_id > 0 else (0, "")


def repeated_target_refusal(
    targets: Sequence[tuple[int, str] | None],
) -> PolyesterValidationError | None:
    """The refusal of a batch replace that names one order twice, as request
    validation refuses it: by order ID, or by client order ID (an ``OrderId``
    and a ``ClientOrderId`` are two targets, as they are to the server)."""
    seen: dict[tuple[int, str], int] = {}
    for index, target in enumerate(targets):
        if target is None:
            continue
        if target in seen:
            return validation_refusal(
                f"items[{index}] repeats the order key of items[{seen[target]}]; "
                "batch_replace targets must be distinct",
                "",
                "batch_replace_orders.unique_targets",
                request=orders_pb2.BatchReplaceOrdersRequest,
            )
        seen[target] = index
    return None


def modify_order_to_proto(
    *,
    symbol: str,
    symbol_id: int,
    key: OrderKey,
    sub_account_id: str | int | None = None,
    request_id: str | None = None,
    new_price: object | None = None,
    new_qty: object | None = None,
    new_attached_risk: dict[str, Any] | AttachedRisk | None = None,
    behavior: str | None = None,
    new_client_order_id: str | None = None,
    quantity_scale: int | None = None,
    clear_attached_risk: bool = False,
) -> orders_pb2.ModifyOrderRequest:
    """Encode a modify. ``request_id`` is sent exactly as given (see
    :func:`~polyester.codecs.correlation_id.exact_request_id`); left out, a
    ``mod-*`` one is generated."""
    # Request validation's order: the request's rule and its key, then its
    # request_id, then the rest.
    refuse_modify_head(key, new_price, new_qty, new_attached_risk, clear_attached_risk)
    held = held_sub_account(sub_account_id)
    with validation_order(held):
        built = call(
            pure._modify_order,
            symbol,
            symbol_id,
            key,
            None if held else sub_account_id,
            exact_request_id(request_id, "mod", request=orders_pb2.ModifyOrderRequest),
            new_price,
            new_qty,
            _risk_input(new_attached_risk),
            behavior,
            new_client_order_id,
            quantity_scale,
            clear_attached_risk,
        )
        # The handler's check, after request validation's.
        refuse_liquidation_prefix(built.get("newClientOrderId"), "new_client_order_id")
    return message(built, orders_pb2.ModifyOrderRequest())


def refuse_modify_prices(new_price: object, new_qty: object, symbol: str | None) -> None:
    """A modify's ``new_price`` and ``new_qty`` sign, which need no catalog,
    refused in request validation's order, before its ``behavior``."""
    if new_price is not None:
        call(pure._new_price_ticks, new_price, symbol)
    if new_qty is not None:
        call(pure._refuse_non_positive, new_qty, "new_qty")


def refuse_modify_head(
    key: object,
    new_price: object,
    new_qty: object,
    new_attached_risk: object,
    clear_attached_risk: object,
) -> None:
    """A modify's first refusals, which need no catalog: no patch field
    (request validation's rule), then its key."""
    call(pure._modify_head, key, new_price, new_qty, new_attached_risk, clear_attached_risk)


def modify_result_request_id(request_id: object) -> str:
    """The ``request_id`` of a modification whose result is read, exactly as
    given: one that is not 1 to 64 of ``[A-Za-z0-9._:/-]``, an empty or padded
    one included, is refused before sending, never trimmed."""
    if not isinstance(request_id, str):
        raise PolyesterValidationError("request_id must be a string")
    return check_correlation_id(request_id, "request_id", REQUEST_ID_MAX_LEN)


def cancel_all_orders_to_proto(
    *,
    sub_account_id: str | int | None = None,
    symbol_id: int | None = None,
    symbol_ids: list[int] | None = None,
    side: str | None = None,
    dry_run: bool = False,
    request_id: str | None = None,
    include_triggers: bool = False,
) -> orders_pb2.CancelAllOrdersRequest:
    """Encode a cancel-all of open orders.

    ``symbol_ids`` are resolved pair IDs (empty matches every pair).
    ``request_id`` is sent exactly as given (see
    :func:`~polyester.codecs.correlation_id.exact_request_id`); left out, one
    is generated.
    """
    proto = orders_pb2.CancelAllOrdersRequest(
        dry_run=check_dry_run(dry_run),
        include_triggers=_include_triggers(include_triggers, "cancel_all"),
    )
    if symbol_id and symbol_ids:
        raise PolyesterValidationError("cancel_all accepts only one of symbol_id or symbol_ids")
    resolved_ids: list[int] = []
    if symbol_ids is not None:
        resolved_ids = market_ids(symbol_ids, "cancel_all symbol_ids")
    if not resolved_ids and symbol_id is not None:
        # 0 means every market, as when omitted.
        single = market_id(symbol_id, "cancel_all symbol_id")
        resolved_ids = [single] if single else []
    unique_ids = list(dict.fromkeys(resolved_ids))
    # Request validation's order: symbol_ids (their count, then each), the
    # side, then the request_id.
    if len(unique_ids) > 100:
        raise cancel_scope_too_large(
            "cancel_all accepts at most 100 symbol_ids", request=orders_pb2.CancelAllOrdersRequest
        )
    if 0 in unique_ids:
        # Named where the request would carry it, after the IDs before it.
        raise validation_refusal(
            "cancel_all symbol_ids must be positive",
            f"symbol_ids[{unique_ids.index(0)}]",
            "uint32.gt",
            request=orders_pb2.CancelAllOrdersRequest,
        )
    if side is not None:
        proto.side = cancel_side_to_proto(side)
    proto.request_id = exact_request_id(
        request_id, "cancel-all", request=orders_pb2.CancelAllOrdersRequest
    )
    if unique_ids:
        proto.symbol_ids.extend(unique_ids)
    # The handler's sub-account, after request validation.
    if sub_account_id is not None:
        proto.subaccount_id = parse_account_id(sub_account_id, "sub_account_id")
    return proto


def quantity_scale_for_symbol(
    catalogs: CatalogManager | None, symbol: str | None, *, symbol_id: int | None = None
) -> int:
    if catalogs is None or (symbol_id is None and not symbol):
        raise PolyesterValidationError("quantity scale requires symbol or symbol_id and catalogs")
    scale = (
        catalogs.base_quantity_scale_for_symbol_id(symbol_id)
        if symbol_id is not None
        else catalogs.base_quantity_scale_for_symbol(str(symbol))
    )
    if scale is None:
        raise PolyesterValidationError(
            f"quantity scale for {symbol_id if symbol_id is not None else symbol!r} "
            "is unavailable; "
            "await client.wait_for_catalogs() before placing orders"
        )
    return scale


def quote_quantity_scale_for_symbol(
    catalogs: CatalogManager | None, symbol: str | None, *, symbol_id: int | None = None
) -> int:
    if catalogs is not None and symbol_id is not None:
        symbol = catalogs.symbol_for_symbol_id(symbol_id)
    if not symbol or catalogs is None:
        raise PolyesterValidationError("quote quantity scale requires a catalog symbol")
    scale = catalogs.quote_quantity_scale_for_symbol(symbol)
    if scale is None:
        raise PolyesterValidationError(
            f"quote quantity scale for {symbol!r} is unavailable; "
            "await client.wait_for_catalogs() before placing orders"
        )
    return scale


def catalog_order_scales(
    catalogs: CatalogManager | None, symbol_id: int
) -> tuple[int | None, int | None]:
    """A pair's ``(base, quote)`` quantity scales from loaded catalogs.

    ``None`` for a scale the catalogs do not know, such as before they load
    or for a pair they do not list. Reads wait for a spot config load in
    progress; a failed one leaves the scales ``None``.
    """
    if catalogs is None:
        return None, None
    base = catalogs.base_quantity_scale_for_symbol_id(symbol_id)
    symbol = catalogs.symbol_for_symbol_id(symbol_id)
    quote = catalogs.quote_quantity_scale_for_symbol(symbol) if symbol else None
    return base, quote


def resolve_quantity_scale(
    catalogs: CatalogManager | None,
    symbol: str | None,
    *values: object | None,
    symbol_id: int | None = None,
) -> int:
    """Resolve the destination catalog scale, including for raw scaled inputs."""
    scale = quantity_scale_for_symbol(catalogs, symbol, symbol_id=symbol_id)
    return call(pure._value_scale, scale, *values)


def resolve_quote_quantity_scale(
    catalogs: CatalogManager | None,
    symbol: str | None,
    *values: object | None,
    symbol_id: int | None = None,
) -> int:
    """Resolve and validate the catalog scale for quote sizing (a BUY's
    ``max_quote_debit`` or a SELL's ``quote_proceeds``); 0 when none is set."""
    present = [value for value in values if value is not None]
    if not present:
        return 0
    catalog_scale = quote_quantity_scale_for_symbol(catalogs, symbol, symbol_id=symbol_id)
    return call(pure._quote_value_scale, catalog_scale, *present)


def parse_optional_subaccount_id(value: str | int | None) -> int | None:
    """A sub-account ID, or ``None`` for none. Only ``None`` means none: ``""``
    and whitespace are refused, never read as the main account."""
    if value is None:
        return None
    return parse_account_id(value, "sub_account_id")
