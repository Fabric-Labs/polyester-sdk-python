"""A required public ID is checked as the SDK shows it, not as the wire sends it.

The wire sends a 128-bit transfer or dust conversion ID as decimal text, where
``"0"`` names no ID as ``""`` does; both show as ``""``. A reply, list item or
realtime payload whose required ID shows as ``""`` is refused with
``PolyesterResponseContractError`` (a realtime batch keeps it as an error in its
slot), never handed on with an empty ID. An optional ID may stay ``""``.
"""

from __future__ import annotations

from collections.abc import Callable
from typing import Any

import pytest

from polyester.codecs.decode.dust import (
    created_dust_conversion_from_proto,
    dust_conversions_page_from_proto,
)
from polyester.codecs.decode.internal_transfers import (
    internal_transfer_batch_from_proto,
    internal_transfer_from_proto,
)
from polyester.codecs.decode.policies import api_policy_from_proto, subaccount_policy_from_proto
from polyester.codecs.decode.private_orders import (
    private_orders_from_proto,
    private_orders_unit_from_proto,
)
from polyester.codecs.decode.transfers import transfers_list_from_proto
from polyester.codecs.realtime_decode import (
    decode_account_identity_bytes,
    decode_api_key_bytes,
    decode_flow_detail_bytes,
    decode_flow_summary_bytes,
    decode_ledger_transfer_batch_bytes,
    decode_ledger_transfer_bytes,
    decode_subaccount_bytes,
    decode_trigger_bytes,
    decode_trigger_event_batch_bytes,
    decode_trigger_event_bytes,
    decode_user_trade_batch_bytes,
    decode_user_trade_bytes,
)
from polyester.errors import PolyesterRealtimeError, PolyesterResponseContractError
from polyester.gen.auth.v1 import api_keys_pb2, policies_pb2, profile_pb2, subaccounts_pb2
from polyester.gen.chain.lifecycle.v1 import lifecycle_read_pb2
from polyester.gen.ledger.read.v1 import ledger_read_pb2
from polyester.gen.orders.v1 import orders_read_pb2
from polyester.gen.privatews.v1 import private_ws_pb2
from polyester.gen.transfer.v1 import dust_conversion_pb2 as dust_pb2
from polyester.gen.transfer.v1 import internal_transfer_pb2 as it_pb2
from polyester.gen.triggers.v1 import triggers_pb2

# What a 128-bit ID's wire text may be when it names none.
NO_WIDE_ID = ["0", ""]


def _credited_leg(transfer_id: str) -> it_pb2.InternalTransferBatchLegResult:
    return it_pb2.InternalTransferBatchLegResult(
        leg_index=0,
        status=it_pb2.LEG_CREDITED,
        transfer_id=transfer_id,
        flow_id="flow_a",
        credited_at_ts_ns=1,
    )


def _batch(status: int, leg: it_pb2.InternalTransferBatchLegResult) -> Any:
    return it_pb2.BatchCreateInternalTransfersResponse(request_id="r-1", status=status, legs=[leg])


# --- 128-bit IDs: "0" is no ID, as "" is ------------------------------------

_WIDE_CASES: dict[str, Callable[[str], object]] = {
    "internal transfer create": lambda tid: internal_transfer_from_proto(
        it_pb2.CreateInternalTransferResponse(request_id="r-1", transfer_id=tid)
    ),
    "credited batch leg": lambda tid: internal_transfer_batch_from_proto(
        _batch(it_pb2.BATCH_ACCEPTED, _credited_leg(tid)), leg_count=1
    ),
    "processing batch leg": lambda tid: internal_transfer_batch_from_proto(
        _batch(
            it_pb2.BATCH_PROCESSING,
            it_pb2.InternalTransferBatchLegResult(status=it_pb2.LEG_PROCESSING, transfer_id=tid),
        ),
        leg_count=1,
    ),
    "transfer list": lambda tid: transfers_list_from_proto(
        ledger_read_pb2.ListTransfersResponse(
            transfers=[ledger_read_pb2.TransferRow(transfer_id=tid)]
        )
    ),
    "dust conversion create": lambda cid: created_dust_conversion_from_proto(
        dust_pb2.CreateDustConversionResponse(conversion={"conversion_id": cid})
    ),
    "dust conversion list": lambda cid: dust_conversions_page_from_proto(
        dust_pb2.ListDustConversionsResponse(conversions=[{"conversion_id": cid}])
    ),
    "realtime ledger transfer": lambda tid: decode_ledger_transfer_bytes(
        ledger_read_pb2.TransferRow(transfer_id=tid, asset_id=1).SerializeToString()
    ),
}


@pytest.mark.parametrize("wire", NO_WIDE_ID)
@pytest.mark.parametrize("name", _WIDE_CASES)
def test_a_required_128_bit_id_that_names_none_is_refused(name: str, wire: str) -> None:
    with pytest.raises(PolyesterResponseContractError):
        _WIDE_CASES[name](wire)


@pytest.mark.parametrize("name", _WIDE_CASES)
def test_a_required_128_bit_id_decodes_prefixed(name: str) -> None:
    assert _WIDE_CASES[name]("77001") is not None


@pytest.mark.parametrize("wire", NO_WIDE_ID)
def test_a_refused_batchs_unmoved_leg_may_name_no_transfer(wire: str) -> None:
    leg = it_pb2.InternalTransferBatchLegResult(status=it_pb2.LEG_NOT_MOVED, transfer_id=wire)
    result = internal_transfer_batch_from_proto(_batch(it_pb2.BATCH_REFUSED, leg), leg_count=1)
    assert result.legs[0].transfer_id == ""


def test_a_realtime_transfer_batch_keeps_a_member_without_its_id_as_an_error() -> None:
    payload = ledger_read_pb2.TransferRowBatch(
        events=[
            ledger_read_pb2.TransferRow(transfer_id="0"),
            ledger_read_pb2.TransferRow(transfer_id="77001"),
        ]
    ).SerializeToString()
    first, second = decode_ledger_transfer_batch_bytes(payload)
    assert isinstance(first, PolyesterRealtimeError)
    assert not isinstance(second, PolyesterRealtimeError)
    assert second.transfer_id == "xfr_Ptc"


# --- Policy lists ----------------------------------------------------------


@pytest.mark.parametrize(
    "decode",
    [
        lambda: subaccount_policy_from_proto(policies_pb2.SubaccountPolicyView()),
        lambda: api_policy_from_proto(policies_pb2.ApiPolicyView()),
    ],
    ids=["subaccount policy", "api policy"],
)
def test_a_policy_without_its_id_is_refused(decode: Callable[[], object]) -> None:
    with pytest.raises(PolyesterResponseContractError, match="id"):
        decode()


# --- Realtime payloads ------------------------------------------------------

_REALTIME_ZERO: dict[str, Callable[[], object]] = {
    "user trade without order": lambda: decode_user_trade_bytes(
        orders_read_pb2.UserTrade(match_id=1, symbol_id=1).SerializeToString()
    ),
    "trigger": lambda: decode_trigger_bytes(triggers_pb2.Trigger(symbol_id=1).SerializeToString()),
    "trigger event": lambda: decode_trigger_event_bytes(
        triggers_pb2.TriggerEvent(symbol_id=1).SerializeToString()
    ),
    "private order snapshot": lambda: private_orders_from_proto(
        [orders_read_pb2.Order(), orders_read_pb2.Order()]
    ),
    "private order unit": lambda: private_orders_unit_from_proto(
        private_ws_pb2.Unit(orders=[orders_read_pb2.Order()])
    ),
    "private order removal": lambda: private_orders_unit_from_proto(
        private_ws_pb2.Unit(removed_order_ids=[0])
    ),
    "private order event": lambda: private_orders_unit_from_proto(
        private_ws_pb2.Unit(events=[{"order": {"order_id": 0}}])
    ),
}


@pytest.mark.parametrize("name", _REALTIME_ZERO)
def test_a_realtime_payload_without_its_id_is_refused(name: str) -> None:
    with pytest.raises(PolyesterResponseContractError):
        _REALTIME_ZERO[name]()


def test_a_command_outcome_may_name_no_order() -> None:
    # A refused create names no order: its outcome's IDs are optional.
    unit = private_orders_unit_from_proto(
        private_ws_pb2.Unit(events=[{"outcome": {"client_order_id": "c-1"}}])
    )
    assert unit.events[0].order_id == ""  # type: ignore[union-attr]


# --- Sweep: every other realtime payload that bypasses its list's check ------

_REALTIME_SWEEP: dict[str, Callable[[], object]] = {
    "api key": lambda: decode_api_key_bytes(api_keys_pb2.ApiKey(label="k").SerializeToString()),
    "sub-account": lambda: decode_subaccount_bytes(
        subaccounts_pb2.Subaccount(label="s").SerializeToString()
    ),
    "flow summary": lambda: decode_flow_summary_bytes(
        lifecycle_read_pb2.FlowSummaryView(smart_account_address="0xabc").SerializeToString()
    ),
    "flow detail": lambda: decode_flow_detail_bytes(
        lifecycle_read_pb2.FlowDetailView(
            summary=lifecycle_read_pb2.FlowSummaryView(smart_account_address="0xabc")
        ).SerializeToString()
    ),
    "account identity": lambda: decode_account_identity_bytes(
        profile_pb2.AccountIdentity(username="u").SerializeToString()
    ),
}


@pytest.mark.parametrize("name", _REALTIME_SWEEP)
def test_another_realtime_payload_without_its_id_is_refused(name: str) -> None:
    with pytest.raises(PolyesterResponseContractError):
        _REALTIME_SWEEP[name]()


def test_a_realtime_trade_or_trigger_event_batch_keeps_a_member_without_its_id_as_an_error() -> (
    None
):
    trades = orders_read_pb2.UserTradeBatch(
        events=[
            orders_read_pb2.UserTrade(match_id=1, symbol_id=1),
            orders_read_pb2.UserTrade(match_id=2, order_id=3, symbol_id=1),
        ]
    ).SerializeToString()
    first, second = decode_user_trade_batch_bytes(trades)
    assert isinstance(first, PolyesterRealtimeError)
    assert not isinstance(second, PolyesterRealtimeError)
    events = triggers_pb2.TriggerEventBatch(
        events=[triggers_pb2.TriggerEvent(symbol_id=1), triggers_pb2.TriggerEvent(trigger_id=5)]
    ).SerializeToString()
    first, second = decode_trigger_event_batch_bytes(events)
    assert isinstance(first, PolyesterRealtimeError)
    assert not isinstance(second, PolyesterRealtimeError)


# --- The REST view's transfer rows read as the binary rows do ----------------


@pytest.mark.parametrize("row", [{"transferId": "0"}, {"transferId": ""}, {"assetId": 1}])
def test_a_rest_transfer_row_without_its_id_is_refused(row: dict[str, Any]) -> None:
    from polyester.codecs.wire_decode import decode_ledger_transfer, decode_transfers_list

    with pytest.raises(PolyesterResponseContractError):
        decode_ledger_transfer(row)
    with pytest.raises(PolyesterResponseContractError):
        decode_transfers_list({"transfers": [row]})


def test_a_rest_transfer_row_shows_its_prefixed_id() -> None:
    from polyester.codecs.wire_decode import decode_ledger_transfer

    assert decode_ledger_transfer({"transferId": "xfr_Ptc"}).transfer_id == "xfr_Ptc"
    assert decode_ledger_transfer({"transferId": "77001"}).transfer_id == "xfr_Ptc"


# --- A 128-bit ID already spelled as a public ID of zero names none too -------


@pytest.mark.parametrize("zero", ["xfr_1", "0", ""])
def test_a_rest_transfer_row_whose_id_is_a_prefixed_zero_is_refused(zero: str) -> None:
    from polyester.codecs.wire_decode import decode_ledger_transfer, decode_transfers_list

    with pytest.raises(PolyesterResponseContractError, match="transfer_id"):
        decode_ledger_transfer({"transferId": zero})
    with pytest.raises(PolyesterResponseContractError, match="transfer_id"):
        decode_transfers_list({"transfers": [{"transferId": zero}]})


@pytest.mark.parametrize(("kind", "text"), [("transfer", "xfr_1"), ("dust_conversion", "cnv_1")])
def test_a_prefixed_128_bit_zero_shows_as_no_id(kind: str, text: str) -> None:
    from polyester.codecs.public_id import render_id

    assert render_id(kind, text) == ""


def test_an_optional_transfer_id_of_a_prefixed_zero_reads_empty() -> None:
    from polyester.codecs.public_id import id_text
    from polyester.gen.chain.lifecycle.v1 import lifecycle_read_pb2 as lifecycle_pb2

    assert id_text(orders_read_pb2.OrderTransfer(tx_id="xfr_1"), "tx_id") == ""
    activity = lifecycle_pb2.FlowStepActivityView(ledger_transfer_id="xfr_1")
    assert id_text(activity, "ledger_transfer_id") == ""
