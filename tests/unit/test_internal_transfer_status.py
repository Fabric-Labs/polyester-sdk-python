"""An internal transfer receipt keeps the status the service sent."""

from __future__ import annotations

import msgspec
import pytest

from polyester import format_public_id
from polyester.codecs.decode.internal_transfers import internal_transfer_from_proto
from polyester.errors import PolyesterResponseContractError
from polyester.gen.polyester.type.v1 import u128_pb2
from polyester.gen.transfer.v1 import internal_transfer_pb2 as pb
from polyester.models import ResolvedDestination
from tests.unit.test_internal_transfer_abandon import _client, _ok


def _receipt(status: int) -> pb.CreateInternalTransferResponse:
    return pb.CreateInternalTransferResponse(
        request_id="req",
        transfer_id="xfer",
        asset_id=7,
        asset_code="USDT",
        amount_e18=u128_pb2.U128(lo=1_000_000_000_000_000_000),
        status=status,  # type: ignore[arg-type]
    )


def test_receipts_that_differ_only_in_status_decode_differently() -> None:
    accepted, rejected, failed = (
        internal_transfer_from_proto(_receipt(status))
        for status in (
            pb.INTERNAL_TRANSFER_STATUS_ACCEPTED,
            pb.INTERNAL_TRANSFER_STATUS_REJECTED,
            pb.INTERNAL_TRANSFER_STATUS_FAILED,
        )
    )
    assert accepted != rejected
    assert accepted != failed
    assert rejected != failed
    assert (accepted.status, rejected.status, failed.status) == ("accepted", "rejected", "failed")
    assert rejected.quantity is not None
    assert rejected.quantity.scaled == 1_000_000_000_000_000_000
    assert (rejected.request_id, rejected.transfer_id) == ("req", "xfer")


def test_unspecified_and_future_statuses() -> None:
    assert internal_transfer_from_proto(_receipt(0)).status == ""
    assert internal_transfer_from_proto(_receipt(42)).status == "UNKNOWN(42)"


def test_missing_ids_still_fail_whatever_the_status() -> None:
    receipt = _receipt(pb.INTERNAL_TRANSFER_STATUS_REJECTED)
    receipt.transfer_id = ""
    with pytest.raises(PolyesterResponseContractError):
        internal_transfer_from_proto(receipt)


@pytest.mark.parametrize("account", [7, 42], ids=["a sub-account", "the main account"])
async def test_create_returns_the_resolved_destination_and_acceptance_time(account: int) -> None:
    """As a batch leg does; an account's main account is its own root."""
    receipt = _receipt(pb.INTERNAL_TRANSFER_STATUS_ACCEPTED)
    receipt.accepted_at_ts_ns = 1_763_330_000_123_456_789
    receipt.destination.root_account_id = 42
    receipt.destination.account_id = account
    receipt.destination.smart_account_address = "0x" + "2" * 40
    async with _client(_ok(receipt)) as (client, _):
        result = await client.internal_transfers.create(
            asset_id=7,
            quantity="1",
            idempotency_key="k",
            destination_smart_account_address="0x" + "2" * 40,
        )
    assert result.accepted_ts_ns == 1_763_330_000_123_456_789
    assert result.destination == ResolvedDestination(
        root_account_id=format_public_id("account", 42),
        account_id=format_public_id("account", account),
        smart_account_address="0x" + "2" * 40,
    )


def test_a_receipt_without_a_destination_or_time_leaves_both_unset() -> None:
    result = internal_transfer_from_proto(_receipt(pb.INTERNAL_TRANSFER_STATUS_ACCEPTED))
    assert (result.destination, result.accepted_ts_ns) == (None, None)
    assert not {"destination", "accepted_ts_ns"} & msgspec.to_builtins(result).keys()
