"""A string public ID is its kind's prefix, ``_`` and base58, read byte-wise
as the server reads it.

There is no decimal reading of the digits: digit-only digits are base58 too,
and a ``0`` (not in the base58 alphabet) is refused. Only the canonical
spelling, as ``format_public_id`` writes it, is accepted: a leading ``1`` after
the prefix is a base58 zero, so ``"ord_123"`` would name the same ID as
``"ord_23"``, and is refused. Nothing is trimmed: whitespace anywhere is
refused. A typed ``int`` names the ID it is.
"""

from __future__ import annotations

from collections.abc import Callable
from typing import Any

import pytest

from polyester import format_public_id, parse_public_id
from polyester.codecs.address_book import tag_ids_from_public
from polyester.codecs.orders import parse_optional_subaccount_id, set_order_key
from polyester.codecs.scalars import parse_account_id
from polyester.codecs.triggers import modify_trigger_to_proto
from polyester.errors import PolyesterValidationError
from polyester.gen.auth.v1 import address_book_pb2
from polyester.gen.orders.v1 import orders_read_pb2
from polyester.models import OrderId
from tests.ids import base58

_REFUSED = ["100", "00023", "0", "10", " 23", "23 ", "\t23", "2 3", "23\n", "\n", " ", "2٣"]
_NON_CANONICAL = ["123", "1123", "12", "111111111112", "1z"]


@pytest.mark.parametrize("digits", _REFUSED)
def test_digits_that_are_not_base58_are_refused(digits: str) -> None:
    with pytest.raises(PolyesterValidationError, match="order_id"):
        parse_public_id("order", f"ord_{digits}", "order_id")


@pytest.mark.parametrize(("digits", "expected"), [("23", 60), ("2", 1), ("z", 57)])
def test_digit_only_digits_are_base58(digits: str, expected: int) -> None:
    assert parse_public_id("order", f"ord_{digits}", "order_id") == expected


@pytest.mark.parametrize("digits", _NON_CANONICAL)
def test_digits_not_in_canonical_form_are_refused(digits: str) -> None:
    with pytest.raises(PolyesterValidationError, match="order_id.*canonical"):
        parse_public_id("order", f"ord_{digits}", "order_id")
    with pytest.raises(PolyesterValidationError, match="sub_account_id.*canonical"):
        parse_account_id(f"acc_{digits}", "sub_account_id")


def test_canonical_ids_round_trip() -> None:
    ids = [
        *range(1, 5000),
        *(1 << shift for shift in range(64)),
        *((1 << shift) - 1 for shift in range(1, 65)),
        *(58**power for power in range(1, 11)),
    ]
    for value in ids:
        text = format_public_id("order", value)
        assert text == f"ord_{base58(value)}"
        assert parse_public_id("order", text, "order_id") == value
        with pytest.raises(PolyesterValidationError):
            parse_public_id("order", f"ord_1{base58(value)}", "order_id")


@pytest.mark.parametrize("value", [100, 23, 2**64 - 1])
def test_a_typed_integer_id_names_that_id(value: int) -> None:
    assert parse_account_id(value, "sub_account_id") == value
    assert parse_public_id("order", format_public_id("order", value), "order_id") == value


def test_the_largest_id_decodes_and_one_past_it_is_refused() -> None:
    largest = format_public_id("order", 2**64 - 1)
    assert parse_public_id("order", largest, "order_id") == 2**64 - 1
    with pytest.raises(PolyesterValidationError, match="order_id"):
        parse_public_id("order", largest + "1", "order_id")


@pytest.mark.parametrize(
    "call",
    [
        lambda v: set_order_key(orders_read_pb2.GetOrderRequest(), OrderId(v), op="get"),
        lambda v: modify_trigger_to_proto(trigger_id=v, trailing_distance_ticks=1),
        lambda v: parse_optional_subaccount_id(v),
        lambda v: tag_ids_from_public([v], address_book_pb2.CreateAddressBookEntryRequest()),
    ],
)
@pytest.mark.parametrize("digits", ["100", "00023", " 23", "23 ", "123", "1123", "23"])
def test_id_paths_refuse_a_string_that_is_no_public_id(
    call: Callable[[Any], Any], digits: str
) -> None:
    # The bare digits, and the digits after another kind's prefix.
    for value in (digits, f"xyz_{digits}"):
        with pytest.raises(PolyesterValidationError):
            call(value)


def test_id_paths_take_typed_integers_and_their_kinds_public_id() -> None:
    request = orders_read_pb2.GetOrderRequest()
    set_order_key(request, OrderId(100), op="get")
    assert request.order_id == 100
    set_order_key(request, OrderId("ord_23"), op="get")
    assert request.order_id == 60
    assert modify_trigger_to_proto(trigger_id=23, trailing_distance_ticks=1).trigger_id == 23
    assert modify_trigger_to_proto(trigger_id="trg_23", trailing_distance_ticks=1).trigger_id == 60
    assert parse_optional_subaccount_id(100) == 100
    assert parse_optional_subaccount_id("acc_23") == 60
    message = address_book_pb2.CreateAddressBookEntryRequest()
    assert tag_ids_from_public([23, "tag_23"], message) == [23, 60]
