"""Public IDs: each kind's prefix, ``_`` and the base58 of the ID.

An order is ``ord_RAi47sggXAD``, an account ``acc_GirjJWxGoSZ``, a transfer
``xfr_Ptc``: REST, the app and every SDK spell an ID so, and the ConnectRPC
wire carries the number (``fixed64``, or decimal text for the 128-bit transfer
and dust conversion IDs).

The contract is the one source of each prefix: the ``(polyester.api.id_kind)``
option of every public ID field names its kind, and the
``(polyester.api.id_prefix)`` option of that ``polyester.api.IdKind`` value its
prefix. This module reads both from the generated descriptors, so a field a
later contract adds takes its prefix from the contract. The rules a string
must follow live in ``polyester.pure``, which the restricted-runtime builders
share.
"""

from __future__ import annotations

from collections.abc import Mapping
from functools import cache
from types import MappingProxyType
from typing import Any

from google.protobuf.descriptor import Descriptor, FieldDescriptor
from google.protobuf.message import Message

from polyester.codecs.pure_bridge import call, exact_index, pure
from polyester.errors import PolyesterValidationError
from polyester.gen.polyester.api import options_pb2

# Kinds the server sends as finished text (``flow_...`` and the 32-hex-digit
# handles ``ak_``, ``dq_``, ``twb_``, ``dcl_``): they name no number, so they
# have no numeric form to format or parse. Their fields are strings.
_TEXT_KINDS = frozenset({"flow", "api_key", "dust_quote", "withdraw_batch", "daily_claim"})
# Kinds whose IDs are unsigned 128-bit: decimal text on the ConnectRPC wire.
WIDE_KINDS = frozenset({"transfer", "dust_conversion"})

# The contract's options, typed loosely as the generated stubs type extensions.
_ID_KIND: Any = options_pb2.id_kind
_ID_PREFIX: Any = options_pb2.id_prefix

_UINT64_MAX = 2**64 - 1
_UINT128_MAX = 2**128 - 1


def _kind_name(value_name: str) -> str:
    return value_name.removeprefix("ID_KIND_").lower()


def _registry() -> dict[str, str]:
    prefixes: dict[str, str] = {}
    for value in options_pb2.IdKind.DESCRIPTOR.values:
        prefix = value.GetOptions().Extensions[_ID_PREFIX]
        kind = _kind_name(value.name)
        if prefix and kind not in _TEXT_KINDS:
            prefixes[kind] = prefix
    return prefixes


PUBLIC_ID_PREFIXES: Mapping[str, str] = MappingProxyType(_registry())
"""Each public ID kind (``"order"``, ``"statement_export"``) and its prefix
(``"ord"``, ``"exp"``), as the contract's ``polyester.api.IdKind`` names them.
Kinds the server sends as finished text (``flow_``, ``ak_``, ``dq_``,
``twb_``, ``dcl_``) are not here."""


def _prefix(kind: str) -> str:
    prefix = PUBLIC_ID_PREFIXES.get(kind) if isinstance(kind, str) else None
    if prefix is None:
        raise PolyesterValidationError(
            f"{kind!r} is no public ID kind; the kinds are {', '.join(sorted(PUBLIC_ID_PREFIXES))}"
        )
    return prefix


def format_public_id(kind: str, value: int) -> str:
    """The public ID of ``value``, an ID of ``kind``: its prefix, ``_`` and
    the base58 of the number, as REST and the app show it.

    ``format_public_id("order", 10411407366224533270)`` is ``"ord_RAi47sggXAD"``.
    ``value`` is an integer from 1 to 2**64 - 1 (2**128 - 1 for ``"transfer"``
    and ``"dust_conversion"``); 0 names no ID. Anything else, and a kind that
    is not in :data:`PUBLIC_ID_PREFIXES`, raises
    :class:`~polyester.errors.PolyesterValidationError`.
    """
    prefix = _prefix(kind)
    value = exact_index(value)  # type: ignore[assignment]
    if isinstance(value, bool) or not isinstance(value, int):
        raise PolyesterValidationError(f"{kind} ID must be an integer, not {type(value).__name__}")
    top = _UINT128_MAX if kind in WIDE_KINDS else _UINT64_MAX
    if not 0 < value <= top:
        raise PolyesterValidationError(f"{kind} ID must be between 1 and {top}, not {value}")
    return f"{prefix}_{pure._encode_id(int(value))}"


def parse_public_id(kind: str, text: str, label: str | None = None) -> int:
    """The ID ``text`` names, a public ID of ``kind`` as REST and the app
    show it (``"ord_RAi47sggXAD"`` is order 10411407366224533270).

    Only the canonical spelling of that kind is taken: its own prefix (lower
    case, once), ``_``, and base58 without a leading ``1``. A bare base58 ID,
    another kind's prefix, whitespace, zero (``ord_1``) and a value out of
    range raise :class:`~polyester.errors.PolyesterValidationError`, naming
    ``label`` (by default the kind) and the prefix expected.
    """
    prefix = _prefix(kind)
    name = label or f"{kind} ID"
    if not isinstance(text, str):
        raise PolyesterValidationError(
            f"{name} must be a public ID string ({prefix}_ and base58), not {type(text).__name__}"
        )
    return int(call(pure._id_to_int, text, name, prefix, None, kind in WIDE_KINDS))


def is_public_id(kind: str, text: object) -> bool:
    """Whether ``text`` is a public ID of ``kind``, as :func:`parse_public_id`
    takes it."""
    if not isinstance(text, str):
        return False
    try:
        parse_public_id(kind, text)
    except PolyesterValidationError:
        return False
    return True


# --- Fields: the kind each public ID field's id_kind option names ----------


def _descriptor(message: Message | type[Message] | Descriptor) -> Any:
    if isinstance(message, Descriptor):
        return message
    return message.DESCRIPTOR


def is_id_field(field: Any) -> bool:
    """Whether the contract marks ``field`` as a public ID (``id_kind``)."""
    return bool(field.GetOptions().HasExtension(_ID_KIND))


@cache
def _field_kind(field: FieldDescriptor) -> str:
    if not is_id_field(field):
        raise TypeError(f"{field.full_name} carries no polyester.api.id_kind")
    return _kind_name(options_pb2.IdKind.Name(field.GetOptions().Extensions[_ID_KIND]))


def field_kind(message: Message | type[Message] | Descriptor, field: str) -> str:
    """The ID kind the contract gives ``field`` of ``message`` (``"order"``).
    A field without ``(polyester.api.id_kind)`` raises ``TypeError``: the SDK
    only renders or reads an annotated field as a public ID."""
    return _field_kind(_descriptor(message).fields_by_name[field])


def render_id(kind: str, value: int | str) -> str:
    """``value``, one ID of ``kind`` as the wire carries it, as text: the
    public ID of a number, "" for one that names none (0, "", "0", or a
    base58 zero such as ``acc_1``: the contract's "none"). A string
    of a kind with a prefix is the decimal of a 128-bit ID or a base58 ID,
    bare or prefixed; a string that is neither, and every string of a kind
    the server sends as finished text, is kept as it is."""
    prefix = PUBLIC_ID_PREFIXES.get(kind)
    if isinstance(value, int):
        if not value:
            return ""
        return f"{prefix}_{pure._encode_id(value)}" if prefix else str(value)
    if prefix is None:
        return value
    if value in ("", "0"):
        return ""
    if kind in WIDE_KINDS:
        if value.isascii() and value.isdigit() and not value.startswith("0"):
            number = int(value) if len(value) <= 39 else _UINT128_MAX + 1
            if number <= _UINT128_MAX:
                return f"{prefix}_{pure._encode_id(number)}"
        if value.startswith(f"{prefix}_"):
            # Already its public ID: kept, or "" for one of zero (xfr_1).
            try:
                number = call(pure._parse_id, value, "id", prefix, None, True)
            except PolyesterValidationError:
                return value
            return value if number else ""
        return value
    digits = value.removeprefix(f"{prefix}_")
    try:
        number = call(pure._parse_id, f"{prefix}_{digits}", "id", prefix)
    except PolyesterValidationError:
        return value
    return f"{prefix}_{digits}" if number else ""


def id_text(msg: Message, field: str) -> str:
    """``msg.<field>``, a public ID field, as its public ID; "" when unset
    (0 or "")."""
    return render_id(field_kind(msg, field), getattr(msg, field))


def id_texts(msg: Message, field: str) -> list[str]:
    """``msg.<field>``, a repeated public ID field, as public IDs."""
    kind = field_kind(msg, field)
    return [render_id(kind, item) for item in getattr(msg, field)]


def id_value(
    message: Message | type[Message] | Descriptor,
    field: str,
    value: object,
    label: str | None = None,
    *,
    zero: str | None = None,
) -> int:
    """The number to send in ``field`` of ``message`` for ``value``, a public
    ID of the field's kind as REST and the app show it (``ord_`` and base58
    for an order) or an ``int``. A bare base58 ID, another kind's ID, a
    non-canonical spelling, 0 and a value out of range raise
    :class:`~polyester.errors.PolyesterValidationError` naming ``label``
    (``field`` by default) and the prefix expected. ``zero`` is the code an
    ID of 0 is refused with, if any.
    """
    kind = field_kind(message, field)
    return int(
        call(
            pure._id_to_int,
            exact_index(value),
            label or field,
            _prefix(kind),
            zero,
            kind in WIDE_KINDS,
        )
    )


def wide_id_value(
    message: Message | type[Message] | Descriptor,
    field: str,
    value: object,
    label: str | None = None,
) -> str:
    """``id_value`` for a 128-bit ID field, which the wire carries as decimal
    text: the decimal to send."""
    return str(id_value(message, field, value, label))


def id_number(kind: str, value: object, label: str, *, zero: str | None = None) -> int:
    """``value``, a public ID of ``kind`` or an ``int``, as its number, as
    :func:`id_value` reads it, for a parameter that names an ID of a kind but
    no one request field (a sub-account the SDK scopes many calls to)."""
    return int(
        call(
            pure._id_to_int,
            exact_index(value),
            label,
            _prefix(kind),
            zero,
            kind in WIDE_KINDS,
        )
    )


def render_public_ids(msg: Message, rendered: dict[str, Any]) -> None:
    """Rewrite, in ``rendered`` (``msg`` as protobuf JSON), every field the
    contract marks as a public ID as its public ID ("" when unset),
    recursively: protobuf JSON writes a ``fixed64`` ID as its decimal."""
    for field in msg.DESCRIPTOR.fields:
        key = field.json_name
        if key not in rendered:
            continue
        if is_id_field(field):
            kind = field_kind(msg, field.name)
            value = getattr(msg, field.name)
            if field.is_repeated:
                rendered[key] = [render_id(kind, item) for item in value]
            else:
                rendered[key] = render_id(kind, value)
        elif (
            field.type == FieldDescriptor.TYPE_MESSAGE
            and field.message_type is not None
            and not field.message_type.GetOptions().map_entry
        ):
            nested = rendered[key]
            if field.is_repeated:
                if isinstance(nested, list):
                    for item, item_rendered in zip(getattr(msg, field.name), nested, strict=True):
                        if isinstance(item_rendered, dict):
                            render_public_ids(item, item_rendered)
            elif isinstance(nested, dict) and msg.HasField(field.name):
                render_public_ids(getattr(msg, field.name), nested)


__all__ = [
    "PUBLIC_ID_PREFIXES",
    "WIDE_KINDS",
    "field_kind",
    "format_public_id",
    "id_number",
    "id_text",
    "id_texts",
    "id_value",
    "is_id_field",
    "is_public_id",
    "parse_public_id",
    "render_id",
    "render_public_ids",
    "wide_id_value",
]
