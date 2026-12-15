"""A lifecycle flow detail read keeps its observed steps and their activities:
get_flow, get_account_flow and the flow detail stream, over the binary and the
JSON wire formats, and the JSON decoder. A list read stays a summary."""

from __future__ import annotations

import copy
import json
from collections.abc import Callable
from contextlib import asynccontextmanager
from datetime import UTC, datetime, timedelta
from typing import Any

import pytest
from google.protobuf import json_format
from google.protobuf.message import Message

from polyester import AsyncPolyester, format_public_id
from polyester.codecs.decode.lifecycle import flow_detail_from_proto, flow_summary_from_proto
from polyester.codecs.realtime_decode import decode_flow_detail_bytes
from polyester.codecs.wire_decode import decode_lifecycle_flow, decode_lifecycle_flows_list
from polyester.errors import PolyesterResponseContractError
from polyester.gen.chain.lifecycle.v1 import lifecycle_read_pb2 as lr
from polyester.gen.chain.zipper.v1 import reason_pb2
from polyester.models import (
    LifecycleFlowDetail,
    LifecycleFlowStep,
    LifecycleFlowStepActivity,
    LifecycleFlowSummary,
    LifecycleRequestFee,
    ZipperReasonDetails,
)
from polyester.types.money import AssetAmount, QuantityDomain
from tests.hardening_support import (
    HttpScript,
    MockHttpServer,
    ParsedRequest,
    connect_proto_response,
    make_test_credentials,
)

_CREDS = make_test_credentials()
_FLOW_ID = "flow_StepsTestAb"

# A refunded withdrawal in the shape of the API's JSON answer. Its first step
# sets every FlowStepView field and its activity every FlowStepActivityView
# field; its last step is the refund, with the amount returned, the fee kept,
# the refund transaction, the smart account refunded and Zipper's reason.
DETAIL_JSON = """{
 "summary": {
  "flowId": "flow_StepsTestAb",
  "flowKind": "KIND_WITHDRAW",
  "currentStep": "FLOW_STEP_REFUNDED",
  "isTerminal": true,
  "assetIds": {"zippedAssetId": 4, "unifiedAssetId": 4},
  "amountE18": {"lo": "2500000000000001"},
  "lifecycleReason": "ZIPPER_VALIDATION_REJECTED"
 },
 "observedSteps": [
  {
   "sequence": 1,
   "step": "FLOW_STEP_VALIDATION",
   "assetIds": {"zippedAssetId": 3, "unifiedAssetId": 1},
   "polyesterChainId": 2,
   "amountE18": {"hi": "1", "lo": "5400000000000000000"},
   "requestFee": {
    "assetIds": {"zippedAssetId": 3, "unifiedAssetId": 1},
    "amountE18": {"lo": "720000000000000000"},
    "recipientAddress": "0x00000000000000000000000000000000000000f1",
    "status": "REQUEST_FEE_STATUS_LOCKED"
   },
   "milestoneTxRef": "0x00000000000000000000000000000000000000000000000000000000000000a3",
   "milestoneTxChainId": 888168,
   "lifecycleSource": "SOURCE_POLYESTER_CHAIN",
   "lifecycleReason": "ZIPPER_EXECUTION_REJECTED",
   "zipperReason": {"code": "DEPOSIT_AMOUNT_BELOW_MINIMUM", "reasonId": "r.step", "message": "m"},
   "currentConfirmations": 1,
   "requiredConfirmations": 12,
   "approveCount": 3,
   "rejectCount": 1,
   "validatorCount": 4,
   "requiredApprovals": 3,
   "requiredRejections": 2,
   "occurredAtUnixMs": "1797188195000",
   "blockTimeMovingAverageMs": "2000",
   "activities": [
    {
     "sequence": 2,
     "txRef": "0x00000000000000000000000000000000000000000000000000000000000000bc",
     "txChainId": 888168,
     "occurredAtUnixMs": "1797188194000",
     "lifecycleSource": "SOURCE_LEDGER",
     "lifecycleReason": "LEDGER_MIRROR_REJECTED",
     "zipperReason": {"code": 1003, "reasonId": "r.activity", "message": "n"},
     "currentConfirmations": 5,
     "requiredConfirmations": 6,
     "approveCount": 7,
     "rejectCount": 8,
     "validatorCount": 9,
     "kind": "ACTIVITY_FUNDING",
     "requiredApprovals": 10,
     "requiredRejections": 11,
     "amountE18": {"lo": "4680000000000000000"},
     "ledgerTransferId": "333030704870562447072956002232205656728"
    }
   ],
   "refundAddress": "0x00000000000000000000000000000000000000c4"
  },
  {
   "sequence": 2,
   "step": "FLOW_STEP_REFUNDED",
   "assetIds": {"zippedAssetId": 4, "unifiedAssetId": 4},
   "polyesterChainId": 3,
   "amountE18": {"lo": "2200000000000001"},
   "requestFee": {
    "assetIds": {"zippedAssetId": 4, "unifiedAssetId": 4},
    "amountE18": {"lo": "300000000000000"},
    "recipientAddress": "0x00000000000000000000000000000000000000f1",
    "status": "REQUEST_FEE_STATUS_KEPT"
   },
   "milestoneTxRef": "0x00000000000000000000000000000000000000000000000000000000000055a1",
   "milestoneTxChainId": 888168,
   "lifecycleSource": "SOURCE_POLYESTER_CHAIN",
   "lifecycleReason": "ZIPPER_VALIDATION_REJECTED",
   "zipperReason": {
    "code": "WITHDRAWAL_AMOUNT_INVALID",
    "reasonId": "reject.withdrawal.amount_invalid",
    "message": "Withdrawal amount in the request is invalid."
   },
   "occurredAtUnixMs": "1797132022000",
   "refundAddress": "0x00000000000000000000000000000000000000d4"
  }
 ],
 "fromLiveState": true
}"""


def _ms(value: int) -> datetime:
    return datetime(1970, 1, 1, tzinfo=UTC) + timedelta(milliseconds=value)


def _amount(scaled: int, asset_id: int | None) -> AssetAmount:
    return AssetAmount(scaled=scaled, scale=18, domain=QuantityDomain.LEDGER_E18, asset_id=asset_id)


def _detail_view() -> lr.FlowDetailView:
    return json_format.Parse(DETAIL_JSON, lr.FlowDetailView())


def _expected_steps() -> list[LifecycleFlowStep]:
    return [
        LifecycleFlowStep(
            sequence=1,
            step="validation",
            zipped_asset_id=3,
            unified_asset_id=1,
            polyester_chain_id=2,
            amount=_amount((1 << 64) + 5400000000000000000, 1),
            request_fee=LifecycleRequestFee(
                zipped_asset_id=3,
                unified_asset_id=1,
                amount=_amount(720000000000000000, 1),
                recipient_address="0x00000000000000000000000000000000000000f1",
                status="locked",
            ),
            milestone_tx_ref="0x00000000000000000000000000000000000000000000000000000000000000a3",
            milestone_tx_chain_id=888168,
            lifecycle_source="polyester_chain",
            lifecycle_reason="zipper_execution_rejected",
            zipper_reason=ZipperReasonDetails(
                code=int(reason_pb2.DEPOSIT_AMOUNT_BELOW_MINIMUM), reason_id="r.step", message="m"
            ),
            current_confirmations=1,
            required_confirmations=12,
            approve_count=3,
            reject_count=1,
            validator_count=4,
            required_approvals=3,
            required_rejections=2,
            occurred_at=_ms(1797188195000),
            block_time_moving_average_ms=2000,
            activities=[
                LifecycleFlowStepActivity(
                    sequence=2,
                    tx_ref="0x00000000000000000000000000000000000000000000000000000000000000bc",
                    tx_chain_id=888168,
                    occurred_at=_ms(1797188194000),
                    lifecycle_source="ledger",
                    lifecycle_reason="ledger_mirror_rejected",
                    zipper_reason=ZipperReasonDetails(
                        code=1003, reason_id="r.activity", message="n"
                    ),
                    current_confirmations=5,
                    required_confirmations=6,
                    approve_count=7,
                    reject_count=8,
                    validator_count=9,
                    kind="funding",
                    required_approvals=10,
                    required_rejections=11,
                    # In units of its step's unified asset.
                    amount=_amount(4680000000000000000, 1),
                    ledger_transfer_id=format_public_id(
                        "transfer", 333030704870562447072956002232205656728
                    ),
                )
            ],
            refund_address="0x00000000000000000000000000000000000000c4",
        ),
        LifecycleFlowStep(
            sequence=2,
            step="refunded",
            zipped_asset_id=4,
            unified_asset_id=4,
            polyester_chain_id=3,
            amount=_amount(2200000000000001, 4),
            request_fee=LifecycleRequestFee(
                zipped_asset_id=4,
                unified_asset_id=4,
                amount=_amount(300000000000000, 4),
                recipient_address="0x00000000000000000000000000000000000000f1",
                status="kept",
            ),
            milestone_tx_ref="0x00000000000000000000000000000000000000000000000000000000000055a1",
            milestone_tx_chain_id=888168,
            lifecycle_source="polyester_chain",
            lifecycle_reason="zipper_validation_rejected",
            zipper_reason=ZipperReasonDetails(
                code=int(reason_pb2.WITHDRAWAL_AMOUNT_INVALID),
                reason_id="reject.withdrawal.amount_invalid",
                message="Withdrawal amount in the request is invalid.",
            ),
            occurred_at=_ms(1797132022000),
            refund_address="0x00000000000000000000000000000000000000d4",
        ),
    ]


def test_the_fixture_sets_every_step_and_activity_field() -> None:
    step = _detail_view().observed_steps[0]
    assert {f.name for f, _ in step.ListFields()} == {
        f.name for f in lr.FlowStepView.DESCRIPTOR.fields
    }
    activity = step.activities[0]
    assert {f.name for f, _ in activity.ListFields()} == {
        f.name for f in lr.FlowStepActivityView.DESCRIPTOR.fields
    }


def _check_detail(flow: LifecycleFlowSummary) -> None:
    assert type(flow) is LifecycleFlowDetail
    assert isinstance(flow, LifecycleFlowSummary)
    # Every summary field reads as from the summary itself.
    summary = flow_summary_from_proto(_detail_view().summary)
    for name in LifecycleFlowSummary.__struct_fields__:
        assert getattr(flow, name) == getattr(summary, name), name
    assert flow.observed_steps == _expected_steps()
    for step in flow.observed_steps:
        assert step.occurred_at is not None and step.occurred_at.tzinfo is UTC
        assert step.amount is not None and isinstance(step.amount.scaled, int)


def test_binary_detail_keeps_its_observed_steps() -> None:
    _check_detail(flow_detail_from_proto(_detail_view()))


def test_realtime_flow_detail_keeps_its_observed_steps() -> None:
    _check_detail(decode_flow_detail_bytes(_detail_view().SerializeToString()))


@pytest.mark.parametrize(
    "encoding",
    [
        {},
        {"preserving_proto_field_name": True},
        {"use_integers_for_enums": True},
        {"use_integers_for_enums": True, "preserving_proto_field_name": True},
    ],
    ids=["camel-names", "snake-names", "camel-numbers", "snake-numbers"],
)
def test_json_detail_matches_the_binary_decoder(encoding) -> None:
    binary = flow_detail_from_proto(_detail_view())
    flow = decode_lifecycle_flow(json_format.MessageToDict(_detail_view(), **encoding))
    _check_detail(flow)
    assert flow == binary


def test_json_detail_reads_the_api_answer_as_sent() -> None:
    _check_detail(decode_lifecycle_flow(json.loads(DETAIL_JSON)))


def test_a_detail_without_steps_reads_no_steps() -> None:
    view = lr.FlowDetailView(summary=lr.FlowSummaryView(flow_id=_FLOW_ID))
    for flow in (
        flow_detail_from_proto(view),
        decode_lifecycle_flow(json_format.MessageToDict(view)),
    ):
        assert type(flow) is LifecycleFlowDetail
        assert flow.observed_steps == []


def test_a_step_without_optional_fields_leaves_them_unset() -> None:
    view = lr.FlowDetailView(
        summary=lr.FlowSummaryView(flow_id=_FLOW_ID),
        observed_steps=[lr.FlowStepView(sequence=1, activities=[lr.FlowStepActivityView()])],
    )
    expected = [
        LifecycleFlowStep(sequence=1, activities=[LifecycleFlowStepActivity()]),
    ]
    for flow in (
        flow_detail_from_proto(view),
        decode_lifecycle_flow(json_format.MessageToDict(view)),
    ):
        assert isinstance(flow, LifecycleFlowDetail)
        assert flow.observed_steps == expected
        step = flow.observed_steps[0]
        assert (step.step, step.lifecycle_source, step.lifecycle_reason) == (
            "unspecified",
            "unspecified",
            "unspecified",
        )
        assert step.amount is None and step.request_fee is None and step.zipper_reason is None
        assert step.occurred_at is None and step.refund_address == ""
        activity = step.activities[0]
        assert (activity.kind, activity.lifecycle_source) == ("unspecified", "unspecified")
        assert activity.amount is None and activity.ledger_transfer_id == ""


def test_values_newer_than_the_sdk_read_as_fallback_labels() -> None:
    view = lr.FlowDetailView(
        summary=lr.FlowSummaryView(flow_id=_FLOW_ID),
        observed_steps=[
            lr.FlowStepView(
                sequence=1,
                lifecycle_source=99,  # type: ignore[arg-type]
                lifecycle_reason=2001,  # type: ignore[arg-type]
                activities=[
                    lr.FlowStepActivityView(kind=99, lifecycle_source=-1)  # type: ignore[arg-type]
                ],
            )
        ],
    )
    binary = flow_detail_from_proto(view)
    step = binary.observed_steps[0]
    assert (step.lifecycle_source, step.lifecycle_reason) == (
        "unknown_source_99",
        "unknown_reason_2001",
    )
    activity = step.activities[0]
    assert (activity.kind, activity.lifecycle_source) == (
        "unknown_activity_kind_99",
        "unknown_source_-1",
    )
    # And each label reads back as itself.
    labelled = {
        "summary": {"flowId": _FLOW_ID},
        "observedSteps": [
            {
                "sequence": 1,
                "lifecycleSource": step.lifecycle_source,
                "lifecycleReason": step.lifecycle_reason,
                "activities": [
                    {"kind": activity.kind, "lifecycleSource": activity.lifecycle_source}
                ],
            }
        ],
    }
    assert decode_lifecycle_flow(labelled) == binary


# Each labelled enum of a step and of its activity: where its JSON value goes,
# the name of a value newer than this SDK, and the label the flow reads.
_StepSet = Callable[[dict[str, Any], Any], None]
_StepGet = Callable[[LifecycleFlowDetail], str]


def _in_step(key: str, *nested: str) -> _StepSet:
    def put(detail: dict[str, Any], value: Any) -> None:
        node = detail["observedSteps"][0]
        for name in nested:
            node = node[name]
        node[key] = value

    return put


def _in_activity(key: str) -> _StepSet:
    def put(detail: dict[str, Any], value: Any) -> None:
        detail["observedSteps"][0]["activities"][0][key] = value

    return put


def _step(flow: LifecycleFlowDetail) -> LifecycleFlowStep:
    return flow.observed_steps[0]


def _fee_status(flow: LifecycleFlowDetail) -> str:
    fee = _step(flow).request_fee
    assert fee is not None
    return fee.status


_STEP_ENUMS: dict[str, tuple[str, _StepSet, _StepGet]] = {
    "step": ("FLOW_STEP_SYNTHETIC_FUTURE", _in_step("step"), lambda f: _step(f).step),
    "step-source": (
        "SOURCE_SYNTHETIC_FUTURE",
        _in_step("lifecycleSource"),
        lambda f: _step(f).lifecycle_source,
    ),
    "step-reason": (
        "ZIPPER_SYNTHETIC_FUTURE",
        _in_step("lifecycleReason"),
        lambda f: _step(f).lifecycle_reason,
    ),
    "step-fee-status": (
        "REQUEST_FEE_STATUS_SYNTHETIC_FUTURE",
        _in_step("status", "requestFee"),
        _fee_status,
    ),
    "activity-kind": (
        "ACTIVITY_SYNTHETIC_FUTURE",
        _in_activity("kind"),
        lambda f: _step(f).activities[0].kind,
    ),
    "activity-source": (
        "SOURCE_SYNTHETIC_FUTURE",
        _in_activity("lifecycleSource"),
        lambda f: _step(f).activities[0].lifecycle_source,
    ),
    "activity-reason": (
        "ZIPPER_SYNTHETIC_FUTURE",
        _in_activity("lifecycleReason"),
        lambda f: _step(f).activities[0].lifecycle_reason,
    ),
}


@pytest.mark.parametrize("enum", sorted(_STEP_ENUMS))
def test_a_newer_step_enum_name_reads_as_its_label_and_back(enum) -> None:
    name, put, get = _STEP_ENUMS[enum]
    detail = json.loads(DETAIL_JSON)
    put(detail, name)
    first = decode_lifecycle_flow(detail)
    assert isinstance(first, LifecycleFlowDetail)
    # A reason name carries no prefix to drop.
    assert get(first) == ("zipper_synthetic_future" if "reason" in enum else "synthetic_future")
    put(detail, get(first))
    again = decode_lifecycle_flow(copy.deepcopy(detail))
    assert again == first
    # Everything else reads as without the newer value.
    assert again.observed_steps[1] == _expected_steps()[1]


@pytest.mark.parametrize("value", ["synthetic future", True, 2.5, 2**31, "unknown_domain_3"])
@pytest.mark.parametrize("enum", sorted(_STEP_ENUMS))
def test_a_step_enum_value_that_is_no_name_number_or_label_is_refused(enum, value) -> None:
    _, put, _ = _STEP_ENUMS[enum]
    detail = json.loads(DETAIL_JSON)
    put(detail, value)
    with pytest.raises(PolyesterResponseContractError):
        decode_lifecycle_flow(detail)


Answer = Callable[[ParsedRequest], HttpScript]


@asynccontextmanager
async def _client(message: Message, wire_format: str):
    if wire_format == "json":
        body = json_format.MessageToDict(message)

        def answer(_req: ParsedRequest) -> HttpScript:
            return HttpScript.json(200, body)
    else:

        def answer(_req: ParsedRequest) -> HttpScript:
            return connect_proto_response(message.SerializeToString())

    http = await MockHttpServer.spawn(answer)
    client = AsyncPolyester(
        api_url=http.base_url,
        api_key_id=_CREDS.key_id,
        api_private_key=_CREDS.private_key,
        hydrate_catalogs=False,
        wire_format=wire_format,  # type: ignore[arg-type]
    )
    try:
        yield client
    finally:
        await client.aclose()
        await http.aclose()


@pytest.mark.parametrize("wire_format", ["binary", "json"])
async def test_get_flow_keeps_its_observed_steps(wire_format) -> None:
    reply = lr.GetFlowResponse(flow=_detail_view())
    async with _client(reply, wire_format) as client:
        flow = await client.lifecycle.get_flow(flow_id=_FLOW_ID)
    _check_detail(flow)


@pytest.mark.parametrize("wire_format", ["binary", "json"])
async def test_get_account_flow_keeps_its_observed_steps(wire_format) -> None:
    reply = lr.GetAccountFlowResponse(flow=_detail_view())
    async with _client(reply, wire_format) as client:
        flow = await client.lifecycle.get_account_flow(flow_id=_FLOW_ID)
    _check_detail(flow)


@pytest.mark.parametrize("wire_format", ["binary", "json"])
async def test_list_flows_stays_a_summary(wire_format) -> None:
    reply = lr.ListFlowsResponse(flows=[_detail_view().summary])
    async with _client(reply, wire_format) as client:
        page = await client.lifecycle.list_flows(limit=1)
    assert [type(flow) for flow in page.flows] == [LifecycleFlowSummary]
    assert page.flows[0] == flow_summary_from_proto(_detail_view().summary)
    listed = decode_lifecycle_flows_list({"flows": [json.loads(DETAIL_JSON)["summary"]]})
    assert [type(flow) for flow in listed.flows] == [LifecycleFlowSummary]
