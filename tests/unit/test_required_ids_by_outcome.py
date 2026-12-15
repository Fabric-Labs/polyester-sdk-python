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


# --- A transfer leg names its ledger transfer -------------------------------
# A leg exists only once its ledger transfer does: an order's or trade's
# transfer leg (tx_id, the ledger transfer_id) and a daily claim's transfer
# each name it. "0" names none, as "" does.


def _user_trades(tx_id: str) -> Any:
    from polyester.codecs.decode.orders import user_trades_list_from_proto

    return user_trades_list_from_proto(
        orders_read_pb2.GetUserTradesResponse(
            trades=[orders_read_pb2.UserTrade(match_id=1, order_id=2, symbol_id=3)],
            transfers=[orders_read_pb2.OrderTransfer(tx_id=tx_id, asset_id=1)],
        )
    )


def _get_order(tx_id: str) -> Any:
    from polyester.codecs.decode.orders import get_order_from_proto

    return get_order_from_proto(
        orders_read_pb2.GetOrderResponse(
            order={"order_id": 7},
            transfers=[orders_read_pb2.OrderTransfer(tx_id=tx_id, asset_id=1)],
        )
    )


def _daily_claim(transfer_id: str) -> Any:
    from polyester.codecs.decode.daily_claims import daily_claim_from_proto
    from polyester.gen.claims.v1 import claims_pb2

    return daily_claim_from_proto(
        claims_pb2.ClaimDailyRewardResponse(
            claim_id="dcl_0123456789abcdef0123456789abcdef",
            transfers=[claims_pb2.DailyClaimTransfer(asset_id=1, transfer_id=transfer_id)],
        )
    )


_TRANSFER_LEGS = {
    "get_user_trades": _user_trades,
    "get_order": _get_order,
    "daily claim": _daily_claim,
}


@pytest.mark.parametrize("wire", ["0", ""])
@pytest.mark.parametrize("name", _TRANSFER_LEGS)
def test_a_transfer_leg_names_its_ledger_transfer(name: str, wire: str) -> None:
    with pytest.raises(PolyesterResponseContractError, match="transfer_id|tx_id"):
        _TRANSFER_LEGS[name](wire)


@pytest.mark.parametrize("name", _TRANSFER_LEGS)
def test_a_transfer_leg_shows_its_ledger_transfer_prefixed(name: str) -> None:
    assert _TRANSFER_LEGS[name]("77001").transfers[0] is not None


# --- Batch replace items name their order in every phase but rejection ------
# An admitted, working or terminal item names the order it targeted, amended
# or replaced; a terminal item whose order was replaced names its successor
# too (terminal is the successor or the amended order reaching an end). A
# rejected item may name neither.

_PHASES = {
    "admitted": orders_read_pb2.BATCH_REPLACE_PHASE_ADMITTED,
    "working": orders_read_pb2.BATCH_REPLACE_PHASE_WORKING,
    "terminal": orders_read_pb2.BATCH_REPLACE_PHASE_TERMINAL,
    "rejected": orders_read_pb2.BATCH_REPLACE_PHASE_REJECTED,
}


def _status_item(phase: str, action: int, old: int, replacement: int) -> Any:
    rejected = phase == "rejected"
    return batch_replace_status_from_proto(
        orders_read_pb2.GetBatchReplaceStatusResponse(
            batch_request_id=9,
            admission_status=(
                orders_pb2.BATCH_REPLACE_ADMISSION_STATUS_REJECTED
                if rejected
                else orders_pb2.BATCH_REPLACE_ADMISSION_STATUS_ADMITTED
            ),
            items=[
                orders_read_pb2.BatchReplaceStatusItem(
                    phase=_PHASES[phase],
                    old_order_id=old,
                    replacement_order_id=replacement,
                    action_taken=action,
                )
            ],
            accepted_count=int(not rejected),
            rejected_count=int(rejected),
        )
    )


def _admitted_reply_item(action: int, old: int, replacement: int) -> Any:
    return batch_replace_from_proto(
        orders_pb2.BatchReplaceOrdersResponse(
            batch_request_id=9,
            status=orders_pb2.BATCH_REPLACE_ADMISSION_STATUS_ADMITTED,
            results=[
                orders_pb2.BatchReplaceAdmissionItem(
                    status=_ADMITTED,
                    old_order_id=old,
                    replacement_order_id=replacement,
                    action_taken=action,
                )
            ],
            accepted_count=1,
        )
    )


def test_a_terminal_replaced_item_names_its_successor() -> None:
    with pytest.raises(PolyesterResponseContractError, match="replacement_order_id"):
        _status_item("terminal", orders_pb2.REPLACED, 7, 0)


@pytest.mark.parametrize("phase", ["admitted", "working", "terminal"])
@pytest.mark.parametrize(
    ("action", "replacement"), [(orders_pb2.AMENDED, 0), (orders_pb2.REPLACED, 9)]
)
def test_a_status_item_past_admission_names_its_order(
    phase: str, action: int, replacement: int
) -> None:
    with pytest.raises(PolyesterResponseContractError, match="old_order_id"):
        _status_item(phase, action, 0, replacement)


@pytest.mark.parametrize(
    ("action", "replacement"), [(orders_pb2.AMENDED, 0), (orders_pb2.REPLACED, 9)]
)
def test_an_admitted_reply_item_names_its_order(action: int, replacement: int) -> None:
    with pytest.raises(PolyesterResponseContractError, match="old_order_id"):
        _admitted_reply_item(action, 0, replacement)


def test_a_terminal_amended_item_names_its_order_and_no_successor() -> None:
    item = _status_item("terminal", orders_pb2.AMENDED, 7, 0).items[0]
    assert (item.old_order_id, item.replacement_order_id) == ("ord_8", "")


def test_a_terminal_replaced_item_names_its_order_and_successor() -> None:
    item = _status_item("terminal", orders_pb2.REPLACED, 7, 9).items[0]
    assert (item.old_order_id, item.replacement_order_id) == ("ord_8", "ord_A")


def test_a_rejected_item_may_name_neither_order() -> None:
    item = _status_item("rejected", orders_pb2.REPLACED, 0, 0).items[0]
    assert (item.old_order_id, item.replacement_order_id) == ("", "")
    rejected = batch_replace_from_proto(_admission(_ITEM_REJECTED, orders_pb2.REPLACED, 0))
    assert rejected.results[0].replacement_order_id == ""
