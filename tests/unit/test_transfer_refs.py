"""A statement or ledger file's transfer reference (``xfr_`` and base58) and
the decimal transfer ID ConnectRPC carries, converted both ways.

The vectors are the contract's ``xfr`` public ID vectors
(``descriptor/prefixed-public-ids.json``): ``xfr_`` and the base58 of the
unsigned 128-bit transfer ID, ``xfr_1`` for 0.
"""

from __future__ import annotations

import pytest

from polyester.errors import PolyesterValidationError
from polyester.models import (
    TRANSFER_REF_PREFIX,
    LedgerTransfer,
    format_transfer_ref,
    parse_ledger_csv,
    parse_statement_csv,
    parse_transfer_ref,
)

U128_MAX = str(2**128 - 1)

# (decimal transfer ID, transfer reference), both ways.
VECTORS = [
    ("0", "xfr_1"),
    ("77001", "xfr_Ptc"),
    ("27419385013475392777", "xfr_26eXRnDcxksa"),
    ("18446744073709551616", "xfr_jpXCZedGfVR"),
    (U128_MAX, "xfr_YcVfxkQb6JRzqk5kF2tNLv"),
]


@pytest.mark.parametrize(("decimal", "reference"), VECTORS)
def test_transfer_refs_follow_the_contract_vectors(decimal: str, reference: str) -> None:
    assert format_transfer_ref(decimal) == reference
    assert parse_transfer_ref(reference) == decimal


def test_the_prefix_is_xfr() -> None:
    assert TRANSFER_REF_PREFIX == "xfr_"


@pytest.mark.parametrize(
    "decimal",
    [
        "",
        # A leading zero: the contract's malformed "01".
        "01",
        "00",
        "-1",
        "+1",
        " 1",
        "1 ",
        "1_000",
        "1.0",
        "tb-transfer",
        # Non-ASCII digits, which int() would read.
        "٣",
        # One above the largest 128-bit ID, and far above it.
        str(2**128),
        "9" * 40,
        "9" * 5000,
        "xfr_1",
    ],
)
def test_format_transfer_ref_refuses_what_is_not_a_transfer_id(decimal: str) -> None:
    with pytest.raises(PolyesterValidationError):
        format_transfer_ref(decimal)


@pytest.mark.parametrize("value", [0, 77001, None, b"0", True])
def test_format_transfer_ref_takes_only_the_decimal_string(value: object) -> None:
    with pytest.raises(PolyesterValidationError):
        format_transfer_ref(value)  # type: ignore[arg-type]


@pytest.mark.parametrize(
    "reference",
    [
        "",
        "xfr_",
        # No prefix, or another one.
        "1",
        "2",
        "77001",
        "Ptc",
        "XFR_Ptc",
        "Xfr_Ptc",
        "ord_Ptc",
        "acc_Ptc",
        "flow_2",
        "_Ptc",
        "xfr-Ptc",
        " xfr_Ptc",
        # Not canonical: a leading base58 zero before other digits.
        "xfr_11",
        "xfr_12",
        "xfr_1Ptc",
        # Not base58.
        "xfr_0",
        "xfr_O",
        "xfr_I",
        "xfr_l",
        "xfr_O2222222222222",
        "xfr_Ptc ",
        "xfr_Ptc_2",
        "xfr_ééé",
        "xfr_\U0001f600",
        # Above the largest 128-bit ID: one above it, and far above it.
        "xfr_YcVfxkQb6JRzqk5kF2tNLw",
        "xfr_22222222222222222222222",
        "xfr_" + "z" * 5000,
    ],
)
def test_parse_transfer_ref_refuses_what_is_not_a_transfer_reference(reference: str) -> None:
    with pytest.raises(PolyesterValidationError):
        parse_transfer_ref(reference)


@pytest.mark.parametrize("value", [0, None, b"xfr_1", True])
def test_parse_transfer_ref_takes_only_a_string(value: object) -> None:
    with pytest.raises(PolyesterValidationError):
        parse_transfer_ref(value)  # type: ignore[arg-type]


def test_a_file_row_joins_the_transfer_history_through_the_decimal() -> None:
    ledger = parse_ledger_csv(
        "time,transfer_id,account,asset,type,side,amount,counterparty,balance,link_id,flow_id\r\n"
        "2026-11-02T10:00:00Z,xfr_26eXRnDcxksa,funding,BTC,deposit,credit,1.5,"
        "external_address,1.5,,flow_2\r\n"
    )
    statement = parse_statement_csv(
        "time,entry_id,type,account,asset,amount,fee,balance,link_id,flow_id\r\n"
        "2026-11-02T10:00:00Z,xfr_26eXRnDcxksa,deposit,funding,BTC,1.5,0,1.5,,flow_2\r\n"
    )
    transfer = LedgerTransfer(transfer_id="27419385013475392777")
    # As text an xfr_ row does not match; through the helpers it does, both ways.
    assert ledger[0].transfer_id != transfer.transfer_id
    assert parse_transfer_ref(ledger[0].transfer_id) == transfer.transfer_id
    assert parse_transfer_ref(statement[0].entry_id) == transfer.transfer_id
    assert format_transfer_ref(transfer.transfer_id) == ledger[0].transfer_id


def test_the_parsers_keep_the_ids_as_the_file_writes_them() -> None:
    # A file written before devnet 0.94.2 carries the decimal: still read, as written.
    (old,) = parse_statement_csv(
        "time,entry_id,type,account,asset,amount,fee,balance,link_id,flow_id\r\n"
        "2026-11-02T10:00:00Z,27419385013475392777,deposit,funding,BTC,1.5,0,1.5,,\r\n"
    )
    (new,) = parse_ledger_csv(
        "time,transfer_id,account,asset,type,side,amount,counterparty,balance,link_id,flow_id\r\n"
        "2026-11-02T10:00:00Z,xfr_1,funding,BTC,deposit,credit,1.5,,1.5,,\r\n"
    )
    assert old.entry_id == "27419385013475392777"
    assert new.transfer_id == "xfr_1"


def test_a_join_reads_files_generated_before_and_after_the_change() -> None:
    # A file generated before devnet 0.94.2 keeps the decimal, also when
    # downloaded again; one generated after names the transfer xfr_. The
    # README's join converts only the xfr_ rows.
    header = (
        "time,transfer_id,account,asset,type,side,amount,counterparty,balance,link_id,flow_id\r\n"
    )
    old = parse_ledger_csv(
        header + "2026-11-01T10:00:00Z,27419385013475392777,funding,BTC,deposit,credit,1,,1,,\r\n"
    )
    new = parse_ledger_csv(
        header + "2026-11-02T10:00:00Z,xfr_26eXRnDcxktA,funding,BTC,deposit,credit,1,,2,,\r\n"
    )

    def decimal_transfer_id(file_id: str) -> str:
        return parse_transfer_ref(file_id) if file_id.startswith(TRANSFER_REF_PREFIX) else file_id

    rows = {decimal_transfer_id(row.transfer_id): row for row in old + new}
    assert rows["27419385013475392777"] is old[0]
    assert rows["27419385013475392811"] is new[0]
