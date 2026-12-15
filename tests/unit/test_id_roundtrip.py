"""Regression tests for base58/decimal ID ambiguity in format_public_id /
parse_public_id: the digits after the prefix are base58, never decimal."""

from __future__ import annotations

import pytest

from polyester import format_public_id, parse_public_id
from polyester.errors import PolyesterValidationError
from tests.ids import base58

# Known collisions: base58(n) is all-digit and must round-trip as base58.
# 0 (digits "1") is no public ID: parse_public_id refuses it.
_KNOWN_ALL_DIGIT_COLLISIONS = (1, 2, 3, 4, 5, 6, 7, 8, 58, 59, 116, 174)


def test_order_4_round_trips() -> None:
    encoded = format_public_id("order", 4)
    assert encoded == "ord_5"
    assert parse_public_id("order", encoded) == 4


@pytest.mark.parametrize("value", _KNOWN_ALL_DIGIT_COLLISIONS)
def test_known_all_digit_ids_round_trip(value: int) -> None:
    assert base58(value).isdigit()
    encoded = format_public_id("order", value)
    assert parse_public_id("order", encoded) == value


def test_round_trip_1_to_200() -> None:
    for value in range(1, 201):
        assert parse_public_id("order", format_public_id("order", value)) == value


def test_digit_only_digits_are_base58_never_decimal() -> None:
    # "10" has '0', which is not base58: refused, never read as decimal 10.
    assert not base58(10).isdigit()
    with pytest.raises(PolyesterValidationError):
        parse_public_id("order", "ord_10")
    # "123" would be base58 60, another spelling of base58(60) == "23":
    # only the canonical spelling is accepted.
    assert parse_public_id("order", "ord_23") == 60
    with pytest.raises(PolyesterValidationError, match="canonical"):
        parse_public_id("order", "ord_123")


def test_non_digit_ids_are_base58_only() -> None:
    assert parse_public_id("order", format_public_id("order", 123456)) == 123456
    assert parse_public_id("order", "ord_A") == 9  # base58(9) == "A"


@pytest.mark.parametrize("text", ["not a valid id", "", "ord_", "A", "trg_A", "ord_1"])
def test_invalid_ids_still_error(text: str) -> None:
    with pytest.raises(PolyesterValidationError):
        parse_public_id("order", text)


@pytest.mark.parametrize("value", [True, -1, 0, 2**64])
def test_format_refuses_what_names_no_id(value: int) -> None:
    with pytest.raises(PolyesterValidationError):
        format_public_id("order", value)
