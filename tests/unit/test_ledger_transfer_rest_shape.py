"""A transfer from ``GET /v1/transfers`` reads as the binary ``TransferRow``
does. The REST answer is the API's REST view of the row (the restview
mapping of ``LedgerReadService_ListTransfers``): ``transferId``; the asset
by symbol (``asset``); ``amount`` and ``balanceAfter`` as decimal strings in
whole units; ``transferCode`` and ``account`` by name; ``timestamp``,
``tsNs`` and ``linkId`` as decimal strings; ``flowId``; ``isDebit``; and each
side's ``kind`` by its enum name and ``accountId`` as a public ID."""

from __future__ import annotations

from polyester.codecs.decode.transfers import ledger_transfer_from_proto
from polyester.codecs.scalars import format_id
from polyester.codecs.wire_decode import decode_ledger_transfer, decode_transfers_list
from polyester.gen.ledger.read.v1 import ledger_read_pb2
from polyester.gen.ledger.v1 import catalog_pb2
from polyester.gen.polyester.type.v1 import u128_pb2

E18 = 10**18
ACCOUNT_ID = 1_234_567


def _u128(value: int) -> u128_pb2.U128:
    return u128_pb2.U128(hi=value >> 64, lo=value & (2**64 - 1))


def _row() -> ledger_read_pb2.TransferRow:
    return ledger_read_pb2.TransferRow(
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


# The same row as GET /v1/transfers answers it.
REST_ROW = {
    "transferId": "1844674407370955161700",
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
    "destination": {"kind": "FUNDING_ACCOUNT", "accountId": format_id(ACCOUNT_ID)},
}


def test_a_rest_transfer_reads_as_the_binary_row() -> None:
    import msgspec

    binary = ledger_transfer_from_proto(_row())
    rest = decode_ledger_transfer(REST_ROW)
    # The REST view names the asset by symbol and carries no asset ID.
    assert rest.asset_id == 0
    assert msgspec.structs.replace(rest, asset_id=binary.asset_id) == binary
    page = decode_transfers_list({"transfers": [REST_ROW], "nextPageToken": "n1"})
    assert page.transfers == [rest] and page.next_page_token == "n1"


def test_codes_the_rest_view_does_not_name_keep_their_number() -> None:
    rest = decode_ledger_transfer(
        {**REST_ROW, "transferCode": "xfer_code:1999", "account": "acct_code:7"}
    )
    assert (rest.transfer_type, rest.account_code) == (1999, 7)


def test_no_balance_after_reads_as_none() -> None:
    row = {key: value for key, value in REST_ROW.items() if key != "balanceAfter"}
    assert decode_ledger_transfer(row).balance_after is None
