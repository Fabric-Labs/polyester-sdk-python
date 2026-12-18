"""The text the server's request validation answers for a rule.

A local refusal of a mistake a request's schema names carries the violation
the server answers for it: the field's path, the rule ID and the rule's
message. The message is the one protovalidate v1.3.0 writes for a standard
rule (``must be at most 36 characters``, ``must be greater than 0``,
``value is required``), or a custom rule's own ``message`` from the
contract. Both are read from the generated descriptor's ``buf.validate``
rules, so a bound the contract changes changes here with the next
regeneration.
"""

from __future__ import annotations

import re
from typing import TYPE_CHECKING, Any, Literal, cast

from google.protobuf.descriptor import Descriptor, FieldDescriptor

from polyester.gen.buf.validate import validate_pb2
from polyester.models.trading import OrderFieldViolation

if TYPE_CHECKING:
    from google.protobuf.descriptor_pb2 import FieldOptions, MessageOptions, OneofOptions
    from google.protobuf.internal.extension_dict import _ExtensionFieldDescriptor

# protoc's stubs type each buf.validate extension as a plain FieldDescriptor;
# Extensions[...] takes it typed by the options it extends and the rules it
# holds, which is what it is at runtime.
_MESSAGE_RULES = cast(
    "_ExtensionFieldDescriptor[MessageOptions, validate_pb2.MessageRules]", validate_pb2.message
)
_ONEOF_RULES = cast(
    "_ExtensionFieldDescriptor[OneofOptions, validate_pb2.OneofRules]", validate_pb2.oneof
)
_FIELD_RULES = cast(
    "_ExtensionFieldDescriptor[FieldOptions, validate_pb2.FieldRules]", validate_pb2.field
)

_SEGMENT = re.compile(r"^([A-Za-z_][A-Za-z0-9_]*)(\[\d+\])?$")
_NUMERIC = frozenset(
    {
        "int32",
        "int64",
        "uint32",
        "uint64",
        "sint32",
        "sint64",
        "fixed32",
        "fixed64",
        "sfixed32",
        "sfixed64",
    }
)


def schema_violation(
    request: Any,
    path: str,
    rule: str,
    *,
    oneof: Literal["unset", "several"] = "unset",
) -> OrderFieldViolation:
    """The violation the server's request validation answers for ``path``'s
    ``rule`` in ``request`` (a generated message class): its path, the rule ID
    and the rule's message. ``path`` is ``""`` for a rule on the request
    itself, and names a list item by its index (``items[0].key``,
    ``symbol_ids[2]``). ``oneof`` picks the ``message.oneof`` message: none of
    its fields set, or several.

    A rule the descriptor does not carry raises :class:`LookupError`, so a
    refusal cannot name a rule the server does not have."""
    return OrderFieldViolation(
        field_path=path, rule_id=rule, message=schema_message(request, path, rule, oneof=oneof)
    )


def schema_message(
    request: Any,
    path: str,
    rule: str,
    *,
    oneof: Literal["unset", "several"] = "unset",
) -> str:
    """The message of :func:`schema_violation`."""
    descriptor: Descriptor = request.DESCRIPTOR
    segments = path.split(".") if path else []
    # The message the last segment names (an item of a list of messages
    # included), for a rule on the message itself.
    for index, segment in enumerate(segments):
        match = _SEGMENT.match(segment)
        if match is None:
            raise LookupError(f"{path!r} is not a field path")
        name, item = match.group(1), match.group(2)
        last = index == len(segments) - 1
        if last and name in descriptor.oneofs_by_name and name not in descriptor.fields_by_name:
            return _oneof_message(descriptor, name, rule, path)
        field = descriptor.fields_by_name.get(name)
        if field is None:
            raise LookupError(f"{descriptor.full_name} has no field {name!r} ({path!r})")
        if last:
            message = _field_message(field, item is not None, rule)
            if message is not None:
                return message
            if field.message_type is None:
                raise LookupError(f"{path!r} has no rule {rule!r}")
        if field.message_type is None:
            raise LookupError(f"{path!r} goes through a scalar field")
        descriptor = field.message_type
    return _message_rule(descriptor, rule, path, oneof)


def _message_rule(descriptor: Descriptor, rule: str, path: str, oneof: str) -> str:
    rules = descriptor.GetOptions().Extensions[_MESSAGE_RULES]
    for cel in rules.cel:
        if cel.id == rule:
            return str(cel.message)
    if rule == "message.oneof" and rules.oneof:
        names = ", ".join(rules.oneof[0].fields)
        return (
            f"one of {names} must be set" if oneof == "unset" else f"only one of {names} can be set"
        )
    raise LookupError(f"{descriptor.full_name} ({path!r}) has no rule {rule!r}")


def _oneof_message(descriptor: Descriptor, name: str, rule: str, path: str) -> str:
    rules = descriptor.oneofs_by_name[name].GetOptions().Extensions[_ONEOF_RULES]
    if rule == "required" and rules.required:
        return "exactly one field is required in oneof"
    raise LookupError(f"{descriptor.full_name}.{name} ({path!r}) has no rule {rule!r}")


def _field_message(field: FieldDescriptor, item: bool, rule: str) -> str | None:
    rules = field.GetOptions().Extensions[_FIELD_RULES]
    for cel in rules.cel:
        if cel.id == rule:
            return str(cel.message)
    if rule == "required" and rules.required:
        return "value is required"
    kind, _, name = rule.partition(".")
    if kind == "repeated" and not item:
        return _repeated_message(rules.repeated, name)
    if item:
        # An item of a list: the list's rules for each item.
        rules = rules.repeated.items
    if kind == "enum" and name == "defined_only" and rules.enum.defined_only:
        return "value must be one of the defined enum values"
    if kind == "enum" and name == "not_in" and rules.enum.not_in:
        return f"must not be in list [{', '.join(str(value) for value in rules.enum.not_in)}]"
    if kind in ("string", "bytes") and rules.HasField(kind):
        return _length_message(getattr(rules, kind), kind, name)
    if kind in _NUMERIC and rules.HasField(kind):
        return _numeric_message(getattr(rules, kind), kind, rule)
    return None


def _repeated_message(rules: Any, name: str) -> str | None:
    if name == "min_items" and rules.HasField("min_items"):
        return f"must contain at least {rules.min_items} item(s)"
    if name == "max_items" and rules.HasField("max_items"):
        return f"must contain no more than {rules.max_items} item(s)"
    if name == "unique" and rules.unique:
        return "repeated value must contain unique items"
    return None


def _length_message(rules: Any, kind: str, name: str) -> str | None:
    unit = "characters" if kind == "string" else "bytes"
    if name == "len" and rules.HasField("len"):
        return f"must be {rules.len} {unit}"
    if name == "min_len" and rules.HasField("min_len"):
        return f"must be at least {rules.min_len} {unit}"
    if name == "max_len" and rules.HasField("max_len"):
        return f"must be at most {rules.max_len} {unit}"
    if name == "pattern" and rules.HasField("pattern"):
        if kind == "string":
            return f"does not match regex pattern `{rules.pattern}`"
        return f"must match regex pattern `{rules.pattern}`"
    return None


def _numeric_message(rules: Any, kind: str, rule: str) -> str | None:
    """protovalidate's text for a numeric range, and only for the rule ID it
    answers with: ``uint32.gt`` alone, ``int32.gte_lte`` for both bounds, and
    ``uint32.not_in`` for a value the contract excludes."""
    if rule == f"{kind}.not_in" and rules.not_in:
        return f"must not be in list [{', '.join(str(value) for value in rules.not_in)}]"
    lower = next((bound for bound in ("gt", "gte") if rules.HasField(bound)), None)
    upper = next((bound for bound in ("lt", "lte") if rules.HasField(bound)), None)
    if lower is None and upper is None:
        return None
    words = {
        "gt": "greater than",
        "gte": "greater than or equal to",
        "lt": "less than",
        "lte": "less than or equal to",
    }
    if lower is not None and upper is not None:
        low, high = getattr(rules, lower), getattr(rules, upper)
        normal = high >= low
        expected = f"{kind}.{lower}_{upper}" + ("" if normal else "_exclusive")
        conjunction = "and" if normal else "or"
        text = f"must be {words[lower]} {low} {conjunction} {words[upper]} {high}"
    else:
        bound = lower or upper
        assert bound is not None
        expected = f"{kind}.{bound}"
        text = f"must be {words[bound]} {getattr(rules, bound)}"
    return text if rule == expected else None
