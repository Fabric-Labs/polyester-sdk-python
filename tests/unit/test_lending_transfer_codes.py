"""The fifteen lending ``ledger.v1.TransferCode`` values of devnet 0.94.2.

Each names a transfer that moves a Trading balance for lending. The SDK keeps a
transfer code as its number: a row decodes to it, a JSON name (upper or lower
case) reads as it, and ``transfers.list(transfer_code=...)`` filters by it. A
code this SDK does not know is kept as its number, never refused.
"""

from __future__ import annotations

from unittest.mock import MagicMock, patch

import pytest

from polyester.codecs.decode.transfers import ledger_transfer_from_proto
from polyester.codecs.wire_decode import decode_ledger_transfer
from polyester.gen.ledger.read.v1 import ledger_read_pb2
from polyester.gen.ledger.v1 import catalog_pb2
from polyester.services.transfers import AsyncTransfersService
from tests.unit.support import CaptureUnary

# The numbers the contract's change notes publish.
LENDING = {
    "LENDING_BORROW": 1080,
    "LENDING_SUPPLY": 1083,
    "LENDING_WITHDRAW": 1085,
    "LENDING_REPAY": 1089,
    "LENDING_LIQUIDATION_PURCHASE": 1095,
    "LENDING_LIQUIDATION_PENALTY": 1096,
    "LENDING_BACKSTOP_RELEASE": 1099,
    "LENDING_TREASURY_RESERVE_CREDIT": 1100,
    "LENDING_REVENUE_SWEEP": 1102,
    "LENDING_EMERGENCY_FUND_CREDIT": 1105,
    "LENDING_CREDIT_LINE_DRAW": 1110,
    "LENDING_YIELD_RESERVE_CREDIT": 1111,
    "LENDING_CREDIT_LINE_RECOVERY": 1114,
    "LENDING_YIELD_RESERVE_RETURN": 1116,
    "LENDING_TAKEOVER_COLLATERAL": 1118,
}


def test_every_lending_code_has_its_published_number() -> None:
    lending = {
        name: number
        for name, number in catalog_pb2.TransferCode.items()
        if name.startswith("LENDING_")
    }
    assert lending == LENDING


@pytest.mark.parametrize(("name", "number"), LENDING.items())
def test_a_lending_row_keeps_its_code(name: str, number: int) -> None:
    row = ledger_read_pb2.TransferRow(  # type: ignore[arg-type]
        asset_id=2, transfer_code=number, is_debit=True, transfer_id="77001"
    )
    assert ledger_transfer_from_proto(row).transfer_type == number


@pytest.mark.parametrize(("name", "number"), LENDING.items())
@pytest.mark.parametrize("spelling", [str.upper, str.lower], ids=["upper", "lower"])
def test_a_lending_code_name_reads_as_its_number(name: str, number: int, spelling) -> None:
    # REST spells it in lower case (lending_supply), ConnectRPC JSON in upper case.
    assert (
        decode_ledger_transfer(
            {"transferCode": spelling(name), "transferId": "xfr_Ptc"}
        ).transfer_type
        == number
    )


def test_an_unknown_code_is_kept_as_its_number() -> None:
    row = ledger_read_pb2.TransferRow(  # type: ignore[arg-type]
        asset_id=2, transfer_code=1999, transfer_id="77001"
    )
    assert ledger_transfer_from_proto(row).transfer_type == 1999
    assert (
        decode_ledger_transfer({"transferCode": 1999, "transferId": "xfr_Ptc"}).transfer_type
        == 1999
    )


@pytest.mark.parametrize("number", sorted(LENDING.values()))
async def test_transfers_list_filters_by_a_lending_code(number: int) -> None:
    capture = CaptureUnary(ledger_read_pb2.ListTransfersResponse())
    service = AsyncTransfersService(MagicMock(), None)
    with patch("polyester.services.transfers.unary_auth_decoded", capture):
        await service.list(transfer_code=number, account="main")
    assert capture.request is not None
    assert capture.request.transfer_code == number  # type: ignore[attr-defined]
