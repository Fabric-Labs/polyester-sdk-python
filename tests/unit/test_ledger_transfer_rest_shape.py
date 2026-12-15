"""A transfer from ``GET /v1/transfers`` reads as the binary ``TransferRow``
does. The REST answer is the API's REST view of the row (the restview
mapping of ``LedgerReadService_ListTransfers``): ``transferId``; the asset
by symbol (``asset``); ``amount`` and ``balanceAfter`` as decimal strings in
whole units; ``transferCode`` and ``account`` by name; ``timestamp``,
``tsNs`` and ``linkId`` as decimal strings; ``flowId``; ``isDebit``; and each
side's ``kind`` by its enum name and ``accountId`` as a public ID. The REST
converter spells the transfer ID ``xfr_<base58>`` and an account ID
``acc_<base58>``, writes an absent side as ``{"kind": "UNSPECIFIED",
"address": ""}``, and names every transfer code its ledger catalog names."""

from __future__ import annotations

import msgspec
import pytest

from polyester import format_public_id
from polyester.codecs.decode.transfers import ledger_transfer_from_proto
from polyester.codecs.wire_decode import decode_ledger_transfer, decode_transfers_list
from polyester.gen.ledger.read.v1 import ledger_read_pb2
from polyester.gen.ledger.v1 import catalog_pb2
from polyester.gen.polyester.type.v1 import u128_pb2
from polyester.models import format_transfer_ref

E18 = 10**18
ACCOUNT_ID = 1_234_567


def _u128(value: int) -> u128_pb2.U128:
    return u128_pb2.U128(hi=value >> 64, lo=value & (2**64 - 1))


def _row(**fields: object) -> ledger_read_pb2.TransferRow:
    row = ledger_read_pb2.TransferRow(
        asset_id=2,
        amount_e18=u128_pb2.U128(lo=E18 // 2),
        transfer_code=catalog_pb2.DEPOSIT,
        account_code=catalog_pb2.FUNDING,
        ts_us=1_765_090_000_123_456,
        balance_after_e18=_u128(1250 * E18 + E18 // 2),
        is_debit=False,
        link_id=42,
        flow_id="flow-7",
        source=ledger_read_pb2.TransferSide(
            kind=ledger_read_pb2.EXTERNAL_ADDRESS, address="0xabc", chain_id=1
        ),
        destination=ledger_read_pb2.TransferSide(
            kind=ledger_read_pb2.FUNDING_ACCOUNT, account_id=ACCOUNT_ID
        ),
        transfer_id="1844674407370955161700",
        ts_ns=1_765_090_000_123_456_789,
    )
    for name, value in fields.items():
        if value is None:
            row.ClearField(name)
        elif isinstance(value, u128_pb2.U128):
            getattr(row, name).CopyFrom(value)
        else:
            setattr(row, name, value)
    return row


# The same row as the GET /v1/transfers converter writes it.
REST_ROW = {
    "transferId": format_transfer_ref("1844674407370955161700"),
    "asset": "USDT",
    "amount": "0.5",
    "balanceAfter": "1250.5",
    "transferCode": "deposit",
    "account": "funding",
    "timestamp": "1765090000123456",
    "tsNs": "1765090000123456789",
    "linkId": "42",
    "flowId": "flow-7",
    "isDebit": False,
    "source": {"kind": "EXTERNAL_ADDRESS", "address": "0xabc", "chainId": 1},
    "destination": {
        "kind": "FUNDING_ACCOUNT",
        "accountId": format_public_id("account", ACCOUNT_ID),
    },
}

# (REST row, the binary row it is): the converter's spellings the base row
# does not show.
CASES = {
    "prefixed IDs": (REST_ROW, _row()),
    "absent side": (
        {**REST_ROW, "source": {"kind": "UNSPECIFIED", "address": ""}},
        _row(source=None),
    ),
    "referral_share": (
        {**REST_ROW, "transferCode": "referral_share"},
        _row(transfer_code=1043),
    ),
    "18 decimals": (
        {**REST_ROW, "amount": "12345678901.123456789012345678"},
        _row(amount_e18=_u128(12345678901_123456789012345678)),
    ),
}


@pytest.mark.parametrize(("rest_row", "binary_row"), CASES.values(), ids=CASES.keys())
def test_a_rest_transfer_reads_as_the_binary_row(
    rest_row: dict, binary_row: ledger_read_pb2.TransferRow
) -> None:
    binary = ledger_transfer_from_proto(binary_row)
    rest = decode_ledger_transfer(rest_row)
    # The REST view names the asset by symbol and carries no asset ID.
    assert rest.asset_id == 0
    assert msgspec.structs.replace(rest, asset_id=binary.asset_id) == binary
    page = decode_transfers_list({"transfers": [rest_row], "nextPageToken": "n1"})
    assert page.transfers == [rest] and page.next_page_token == "n1"


def test_codes_the_rest_view_does_not_name_keep_their_number() -> None:
    rest = decode_ledger_transfer(
        {**REST_ROW, "transferCode": "xfer_code:1999", "account": "acct_code:7"}
    )
    assert (rest.transfer_type, rest.account_code) == (1999, 7)


def test_no_balance_after_reads_as_none() -> None:
    row = {key: value for key, value in REST_ROW.items() if key != "balanceAfter"}
    assert decode_ledger_transfer(row).balance_after is None


@pytest.mark.parametrize("amount", ["0.0000000000000000001", "-1", "1e3", "0x10"])
def test_an_amount_that_is_not_a_ledger_amount_is_refused(amount: str) -> None:
    from polyester.errors import PolyesterResponseContractError

    with pytest.raises(PolyesterResponseContractError, match="ListTransfers"):
        decode_ledger_transfer({**REST_ROW, "amount": amount})
