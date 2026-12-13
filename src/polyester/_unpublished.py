"""Enum values the contract defines that this SDK's generated protos do not
name yet, because they are generated from the published protos at release.
The SDK reads them by these tables until the next generation names them;
then the tables, and this module, go."""

from __future__ import annotations

from json.decoder import scanstring  # type: ignore[attr-defined]
from typing import Any

# ``orders.v1.ErrorCode`` values, by number, as their full names.
ORDER_CODES: dict[int, str] = {338: "ERROR_CODE_CELL_BOOK_FULL"}

# ``triggers.v1.TriggerFailureReason`` values, by number, as their full names.
TRIGGER_FAILURE_REASONS: dict[int, str] = {322: "TRIGGER_FAILURE_REASON_CELL_BOOK_FULL"}

# The ProtoJSON fields that carry each table's enum: the generated JSON parse
# does not know these names and reads them as the unspecified value, so they
# are handed to it as numbers, which ProtoJSON reads for any enum value.
_JSON_FIELDS: tuple[tuple[frozenset[str], dict[int, str]], ...] = (
    (frozenset({"rejectReason", "reject_reason"}), ORDER_CODES),
    (
        frozenset({"failureReason", "failure_reason", "fireRefusalReason", "fire_refusal_reason"}),
        TRIGGER_FAILURE_REASONS,
    ),
)
_NAMES = tuple(name.encode() for _, table in _JSON_FIELDS for name in table.values())
_SCALAR_END = frozenset(",}] \t\n\r")


def json_with_enum_numbers(data: bytes) -> bytes | None:
    """A ProtoJSON body with every name of these tables, as the string value
    of a field that carries its enum, replaced by the number; every other byte
    is the body's own. ``None`` when the body names none of them, or can't be
    walked, so it is parsed as sent and the parse's own errors (trailing data,
    a repeated field, bad syntax) surface exactly as they would without this
    table."""
    if not any(name in data for name in _NAMES):
        return None
    try:
        text = data.decode("utf-8")
        spans = _enum_name_spans(text)
    except (UnicodeDecodeError, ValueError):
        return None
    if not spans:
        return None
    out: list[str] = []
    last = 0
    for start, end, number in spans:
        out.append(text[last:start])
        out.append(str(number))
        last = end
    out.append(text[last:])
    return "".join(out).encode("utf-8")


def _enum_name_spans(text: str) -> list[tuple[int, int, int]]:
    """The spans, quotes included, of the string values that name a table's
    value in a field that carries its enum, in order. Raises ``ValueError``
    for a body that is not one closed JSON value or sequence of them."""
    # Each open container: [is an object, a key comes next, the last key].
    stack: list[list[Any]] = []
    spans: list[tuple[int, int, int]] = []
    i, n = 0, len(text)
    while i < n:
        char = text[i]
        top = stack[-1] if stack else None
        if char in "{[":
            if top is not None and top[0]:
                top[1] = True
            stack.append([char == "{", char == "{", None])
            i += 1
        elif char in "}]":
            if top is None or top[0] != (char == "}"):
                raise ValueError("unbalanced")
            stack.pop()
            i += 1
        elif char in ",: \t\n\r":
            i += 1
        elif char == '"':
            value, end = scanstring(text, i + 1)
            if top is not None and top[0] and top[1]:
                top[2], top[1] = value, False
            else:
                if top is not None and top[0]:
                    number = _enum_number(top[2], value)
                    if number is not None:
                        spans.append((i, end, number))
                    top[1] = True
            i = end
        else:
            while i < n and text[i] not in _SCALAR_END:
                i += 1
            if top is not None and top[0]:
                top[1] = True
    if stack:
        raise ValueError("unclosed")
    return spans


def _enum_number(key: str | None, name: str) -> int | None:
    for keys, table in _JSON_FIELDS:
        if key in keys:
            for number, known in table.items():
                if known == name:
                    return number
    return None


def with_enum_numbers(value: Any) -> Any:
    """A ProtoJSON value already parsed into dicts and lists (which hold no
    repeated key or trailing data) with every name of these tables, in a field
    that carries its enum, as the number; the value itself is not changed."""
    return _replace(value)


def _replace(value: Any) -> Any:
    if isinstance(value, dict):
        return {key: _field(key, field) for key, field in value.items()}
    if isinstance(value, list):
        return [_replace(item) for item in value]
    return value


def _field(key: str, field: Any) -> Any:
    if isinstance(field, str):
        for keys, table in _JSON_FIELDS:
            if key in keys:
                for number, name in table.items():
                    if name == field:
                        return number
        return field
    return _replace(field)
