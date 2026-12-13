"""Enum values the contract defines that this SDK's generated protos do not
name yet, because they are generated from the published protos at release.
The SDK reads them by these tables until the next generation names them;
then the tables, and this module, go."""

from __future__ import annotations

import json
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


def json_with_enum_numbers(data: bytes) -> bytes | None:
    """A ProtoJSON body with every name of these tables, in a field that
    carries its enum, as the number; ``None`` when it names none of them, or
    is no JSON, so the body is read as sent."""
    if not any(name in data for name in _NAMES):
        return None
    try:
        value = json.loads(data)
    except ValueError:
        return None
    return json.dumps(with_enum_numbers(value), separators=(",", ":"), ensure_ascii=False).encode()


def with_enum_numbers(value: Any) -> Any:
    """A parsed ProtoJSON value with every name of these tables, in a field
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
