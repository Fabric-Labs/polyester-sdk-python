"""An ID that an item's outcome requires is refused when it names none.

The contract marks these IDs optional on their own, because an item that
names nothing is valid when it was refused: an accepted batch cancel names the
order it canceled; an admitted or working batch replace item whose order was
replaced names its replacement (an amended one keeps its order and names none);
a published balance update's transfer rows each name their transfer; and an
address book entry names each of its tags by a real tag ID. A reply or
publication that breaks this raises ``PolyesterResponseContractError`` rather
than handing on an empty ID.
"""

from __future__ import annotations

from typing import Any

import pytest

from polyester.codecs.decode.address_book import address_book_view_from_proto
from polyester.codecs.decode.orders import (
    batch_cancel_from_proto,
    batch_replace_from_proto,
    batch_replace_status_from_proto,
)
from polyester.codecs.realtime_decode import decode_balance_update_bytes
from polyester.errors import PolyesterResponseContractError
from polyester.gen.auth.v1 import address_book_pb2
from polyester.gen.ledger.read.v1 import ledger_read_pb2
from polyester.gen.orders.v1 import orders_pb2, orders_read_pb2

_ACCEPTED = orders_pb2.BatchCancelResultItem.ACCEPTED
_REJECTED = orders_pb2.BatchCancelResultItem.REJECTED


def _batch_cancel(status: int, order_id: int) -> orders_pb2.BatchCancelOrdersResponse:
    accepted = status == _ACCEPTED
    return orders_pb2.BatchCancelOrdersResponse(
        results=[orders_pb2.BatchCancelResultItem(status=status, order_id=order_id)],
        accepted_count=int(accepted),
        rejected_count=int(not accepted),
    )


def test_an_accepted_batch_cancel_item_names_its_order() -> None:
    with pytest.raises(PolyesterResponseContractError, match="order_id"):
        batch_cancel_from_proto(_batch_cancel(_ACCEPTED, 0))
    assert batch_cancel_from_proto(_batch_cancel(_ACCEPTED, 7)).results[0].order_id == "ord_8"


def test_a_rejected_batch_cancel_item_may_name_no_order() -> None:
    assert batch_cancel_from_proto(_batch_cancel(_REJECTED, 0)).results[0].order_id == ""


def _admission(item_status: int, action: int, replacement: int) -> Any:
    admitted = item_status == orders_pb2.BATCH_REPLACE_ITEM_ADMISSION_STATUS_ADMITTED
    return orders_pb2.BatchReplaceOrdersResponse(
        batch_request_id=9,
        status=(
            orders_pb2.BATCH_REPLACE_ADMISSION_STATUS_ADMITTED
            if admitted
            else orders_pb2.BATCH_REPLACE_ADMISSION_STATUS_REJECTED
        ),
        results=[
            orders_pb2.BatchReplaceAdmissionItem(
                status=item_status,
                old_order_id=5,
                replacement_order_id=replacement,
                action_taken=action,
            )
        ],
        accepted_count=int(admitted),
        rejected_count=int(not admitted),
    )


def _status(phase: int, action: int, replacement: int) -> Any:
    rejected = phase == orders_read_pb2.BATCH_REPLACE_PHASE_REJECTED
    return orders_read_pb2.GetBatchReplaceStatusResponse(
        batch_request_id=9,
        admission_status=(
            orders_pb2.BATCH_REPLACE_ADMISSION_STATUS_REJECTED
            if rejected
            else orders_pb2.BATCH_REPLACE_ADMISSION_STATUS_ADMITTED
        ),
        items=[
            orders_read_pb2.BatchReplaceStatusItem(
                phase=phase, old_order_id=5, replacement_order_id=replacement, action_taken=action
            )
        ],
        accepted_count=int(not rejected),
        rejected_count=int(rejected),
    )


_ADMITTED = orders_pb2.BATCH_REPLACE_ITEM_ADMISSION_STATUS_ADMITTED
_ITEM_REJECTED = orders_pb2.BATCH_REPLACE_ITEM_ADMISSION_STATUS_REJECTED


@pytest.mark.parametrize(
    "decode",
    [
        pytest.param(
            lambda r: batch_replace_from_proto(_admission(_ADMITTED, orders_pb2.REPLACED, r)),
            id="admitted",
        ),
        pytest.param(
            lambda r: batch_replace_status_from_proto(
                _status(orders_read_pb2.BATCH_REPLACE_PHASE_ADMITTED, orders_pb2.REPLACED, r)
            ),
            id="status admitted",
        ),
        pytest.param(
            lambda r: batch_replace_status_from_proto(
                _status(orders_read_pb2.BATCH_REPLACE_PHASE_WORKING, orders_pb2.REPLACED, r)
            ),
            id="status working",
        ),
    ],
)
def test_a_replaced_order_names_its_replacement(decode: Any) -> None:
    with pytest.raises(PolyesterResponseContractError, match="replacement_order_id"):
        decode(0)
    assert decode(6) is not None


@pytest.mark.parametrize(
    "reply",
    [
        pytest.param(
            lambda: batch_replace_from_proto(_admission(_ADMITTED, orders_pb2.AMENDED, 0)),
            id="amended",
        ),
        pytest.param(
            lambda: batch_replace_from_proto(_admission(_ITEM_REJECTED, orders_pb2.REPLACED, 0)),
            id="rejected",
        ),
        pytest.param(
            lambda: batch_replace_status_from_proto(
                _status(orders_read_pb2.BATCH_REPLACE_PHASE_WORKING, orders_pb2.AMENDED, 0)
            ),
            id="status amended",
        ),
        pytest.param(
            lambda: batch_replace_status_from_proto(
                _status(orders_read_pb2.BATCH_REPLACE_PHASE_REJECTED, orders_pb2.REPLACED, 0)
            ),
            id="status rejected",
        ),
    ],
)
def test_an_amended_or_refused_item_may_name_no_replacement(reply: Any) -> None:
    assert reply() is not None


@pytest.mark.parametrize("transfer_id", ["0", ""])
def test_a_published_balance_update_names_each_transfer(transfer_id: str) -> None:
    update = ledger_read_pb2.BalanceUpdate(
        trading_sequence=1,
        transfers=[
            ledger_read_pb2.TransferRow(transfer_id="77001"),
            ledger_read_pb2.TransferRow(transfer_id=transfer_id, asset_id=1),
        ],
    )
    with pytest.raises(PolyesterResponseContractError, match="transfer_id"):
        decode_balance_update_bytes(update.SerializeToString())


def test_a_published_balance_update_with_named_transfers_decodes() -> None:
    update = ledger_read_pb2.BalanceUpdate(
        trading_sequence=1, transfers=[ledger_read_pb2.TransferRow(transfer_id="77001")]
    )
    assert decode_balance_update_bytes(update.SerializeToString()).transfers[0].transfer_id == (
        "77001"
    )


@pytest.mark.parametrize("kind", ["external", "internal"])
def test_an_address_book_entry_names_each_tag(kind: str) -> None:
    def view(tag_ids: list[int]) -> address_book_pb2.GetAddressBookViewResponse:
        entry = {"address_book_entry_id": 4, "tag_ids": tag_ids}
        return address_book_pb2.GetAddressBookViewResponse(entries={kind: [entry]})

    with pytest.raises(PolyesterResponseContractError, match="tag_ids"):
        address_book_view_from_proto(view([5, 0]))
    decoded = address_book_view_from_proto(view([5]))
    assert decoded.entries is not None
