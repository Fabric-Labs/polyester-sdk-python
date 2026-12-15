"""The public ID codec follows the contract it is generated from.

Each prefix is the ``id_prefix`` of a ``polyester.api.IdKind`` value and each
field's kind its ``id_kind`` option, read from the generated descriptors. Two
facts the descriptors do not state are named by kind: which kinds are 128-bit
(decimal text on the wire) and which the server sends as finished text. These
tests hold both to how the contract types every annotated field, and hold
``polyester.pure``'s copy of the prefixes, which the restricted runtime needs
without protobuf, to the descriptors.
"""

from __future__ import annotations

import importlib
import pkgutil

import pytest
from google.protobuf.descriptor import Descriptor, FieldDescriptor

import polyester.gen
from polyester import pure
from polyester._wire import protobuf_to_public_dict
from polyester.codecs.public_id import (
    _TEXT_KINDS,
    PUBLIC_ID_PREFIXES,
    WIDE_KINDS,
    field_kind,
    id_text,
    is_id_field,
    render_id,
)
from polyester.errors import PolyesterValidationError
from polyester.gen.orders.v1 import orders_read_pb2
from polyester.gen.system.v1 import system_pb2
from polyester.gen.triggers.v1 import triggers_pb2

_INTEGER = (FieldDescriptor.TYPE_FIXED64, FieldDescriptor.TYPE_UINT64)


def _annotated_fields() -> list[tuple[Descriptor, FieldDescriptor]]:
    found: list[tuple[Descriptor, FieldDescriptor]] = []
    seen: set[str] = set()

    def walk(message: Descriptor) -> None:
        if message.full_name in seen:
            return
        seen.add(message.full_name)
        for field in message.fields:
            if is_id_field(field):
                found.append((message, field))
        for nested in message.nested_types:
            walk(nested)

    for module in pkgutil.walk_packages(polyester.gen.__path__, "polyester.gen."):
        if module.name.endswith("_pb2"):
            for message in importlib.import_module(
                module.name
            ).DESCRIPTOR.message_types_by_name.values():
                walk(message)
    return found


ANNOTATED = _annotated_fields()


def test_the_restricted_runtime_prefixes_are_the_contracts() -> None:
    held = pure.polyester._sdk["_ID_PREFIXES"]
    assert held == {kind: PUBLIC_ID_PREFIXES[kind] for kind in held}


def test_every_prefix_is_unique() -> None:
    prefixes = list(PUBLIC_ID_PREFIXES.values())
    assert len(set(prefixes)) == len(prefixes)


def test_an_integer_id_field_is_of_a_64_bit_kind_with_a_prefix() -> None:
    wrong = [
        f"{message.full_name}.{field.name}: {field_kind(message, field.name)}"
        for message, field in ANNOTATED
        if field.type in _INTEGER
        and (
            field_kind(message, field.name) not in PUBLIC_ID_PREFIXES
            or field_kind(message, field.name) in WIDE_KINDS
        )
    ]
    assert wrong == []


def test_a_text_id_field_is_finished_text_128_bit_or_an_account() -> None:
    # A string field of a 64-bit kind other than account would be a new
    # shape for the codec to decide about.
    allowed = _TEXT_KINDS | WIDE_KINDS | {"account"}
    wrong = [
        f"{message.full_name}.{field.name}: {field_kind(message, field.name)}"
        for message, field in ANNOTATED
        if field.type == FieldDescriptor.TYPE_STRING
        and field_kind(message, field.name) not in allowed
    ]
    assert wrong == []
    for kind in WIDE_KINDS:
        assert any(
            field_kind(message, field.name) == kind
            for message, field in ANNOTATED
            if field.type == FieldDescriptor.TYPE_STRING
        ), kind


def test_a_field_without_id_kind_is_no_public_id() -> None:
    with pytest.raises(TypeError, match="id_kind"):
        field_kind(orders_read_pb2.Order, "symbol_id")


def test_unset_ids_read_empty() -> None:
    trigger = triggers_pb2.Trigger(trigger_id=58)
    assert id_text(trigger, "trigger_id") == "trg_21"
    assert id_text(trigger, "order_list_id") == ""
    assert id_text(trigger, "subaccount_id") == ""


def test_generic_protobuf_json_shows_annotated_ids_by_their_kind() -> None:
    rendered = protobuf_to_public_dict(system_pb2.StatusEvent(id=58))
    assert rendered["id"] == "sev_21"
    rendered = protobuf_to_public_dict(triggers_pb2.Trigger(trigger_id=58, parent_order_id=1))
    assert rendered["triggerId"] == "trg_21"
    assert rendered["parentOrderId"] == "ord_2"
    # An unset ID with no presence shows as "", never as protobuf JSON's "0".
    assert rendered["subaccountId"] == ""
    assert rendered.get("orderListId", "") == ""


def test_a_kind_the_contract_does_not_name_is_refused() -> None:
    from polyester import format_public_id, parse_public_id

    for call in (lambda: format_public_id("flow", 1), lambda: parse_public_id("ordr", "ord_2")):
        with pytest.raises(PolyesterValidationError, match="is no public ID kind"):
            call()
    with pytest.raises(PolyesterValidationError, match="order ID must be a public ID string"):
        parse_public_id("order", 1)  # type: ignore[arg-type]


def test_is_public_id_says_whether_parse_takes_it() -> None:
    from polyester import is_public_id

    assert is_public_id("order", "ord_RAi47sggXAD")
    assert not is_public_id("order", "trg_RAi47sggXAD")
    assert not is_public_id("order", "RAi47sggXAD")
    assert not is_public_id("order", 10411407366224533270)


@pytest.mark.parametrize(
    ("kind", "value", "shown"),
    [
        ("account", "GirjJWxGoSZ", "acc_GirjJWxGoSZ"),  # a bare base58 string gains its prefix
        ("account", "acc_GirjJWxGoSZ", "acc_GirjJWxGoSZ"),
        ("account", "not an id", "not an id"),  # kept as it is
        ("account", "acc_1", ""),  # a base58 zero names no account
        ("transfer", "77001", "xfr_Ptc"),
        ("transfer", "xfr_Ptc", "xfr_Ptc"),
        ("transfer", "007", "007"),
        ("transfer", str(2**128), str(2**128)),
        ("flow", "flow_abc", "flow_abc"),
        ("order", "", ""),
        ("order", "0", ""),
    ],
)
def test_a_text_id_is_shown_prefixed_when_it_is_one(kind: str, value: str, shown: str) -> None:
    assert render_id(kind, value) == shown
