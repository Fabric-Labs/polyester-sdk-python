"""The JSON lifecycle decoders read back every label they return, a label of an
enum name newer than this SDK included, and refuse other text."""

from __future__ import annotations

from collections.abc import Callable
from typing import Any

import pytest
from google.protobuf import json_format

from polyester.codecs.wire_decode import decode_lifecycle_flow, decode_lifecycle_flows_list
from polyester.errors import PolyesterResponseContractError
from polyester.gen.chain.lifecycle.v1 import lifecycle_read_pb2 as lr
from polyester.gen.chain.lifecycle.v1 import types_pb2
from polyester.models import LifecycleFlowSummary


def _summary_json() -> dict[str, Any]:
    view = lr.FlowSummaryView(
        flow_id="flow_newer",
        flow_kind=types_pb2.KIND_WITHDRAW,
        current_step=lr.FLOW_STEP_VALIDATION,
        request_fee=types_pb2.RequestFee(status=types_pb2.REQUEST_FEE_STATUS_LOCKED),
        progress_timeline=[
            lr.FlowTimelineItemView(
                sequence=1, step=lr.FLOW_STEP_REQUEST, status=lr.TIMELINE_STATUS_COMPLETED
            )
        ],
    )
    return json_format.MessageToDict(view)


def test_a_newer_step_label_reads_back_as_the_same_label() -> None:
    # The reported case: a step newer than this SDK, then its label fed back.
    item = _summary_json()
    item["currentStep"] = "FLOW_STEP_SYNTHETIC_FUTURE"
    first = decode_lifecycle_flow(item)
    assert first.latest_step == "synthetic_future"
    again = decode_lifecycle_flow({**item, "currentStep": first.latest_step})
    assert again == first
    listed = decode_lifecycle_flows_list({"flows": [{**item, "currentStep": first.latest_step}]})
    assert listed.flows[0] == first


# Each labelled enum of a flow summary: where its JSON value goes, and the
# label the decoded flow reads for it.
_Set = Callable[[dict[str, Any], Any], None]
_Get = Callable[[LifecycleFlowSummary], str]


def _top(key: str) -> _Set:
    def put(item: dict[str, Any], value: Any) -> None:
        item[key] = value

    return put


def _fee_status(item: dict[str, Any], value: Any) -> None:
    item["requestFee"]["status"] = value


def _timeline(key: str) -> _Set:
    def put(item: dict[str, Any], value: Any) -> None:
        item["progressTimeline"][0][key] = value

    return put


def _fee_label(flow: LifecycleFlowSummary) -> str:
    assert flow.request_fee is not None
    return flow.request_fee.status


_SUMMARY_ENUMS: dict[str, tuple[str, _Set, _Get]] = {
    "kind": ("KIND_SYNTHETIC_FUTURE", _top("flowKind"), lambda f: f.flow_kind),
    "step": ("FLOW_STEP_SYNTHETIC_FUTURE", _top("currentStep"), lambda f: f.latest_step),
    "source-domain": (
        "DOMAIN_SYNTHETIC_FUTURE",
        _top("sourceDomain"),
        lambda f: f.source_domain,
    ),
    "destination-domain": (
        "DOMAIN_SYNTHETIC_FUTURE",
        _top("destinationDomain"),
        lambda f: f.destination_domain,
    ),
    "participation": (
        "PARTICIPATION_SYNTHETIC_FUTURE",
        _top("participation"),
        lambda f: f.participation,
    ),
    # Reason values carry no common prefix but REASON_UNSPECIFIED's.
    "reason": ("ZIPPER_SYNTHETIC_FUTURE", _top("lifecycleReason"), lambda f: f.lifecycle_reason),
    "fee-status": ("REQUEST_FEE_STATUS_SYNTHETIC_FUTURE", _fee_status, _fee_label),
    "timeline-step": (
        "FLOW_STEP_SYNTHETIC_FUTURE",
        _timeline("step"),
        lambda f: f.progress_timeline[0].step,
    ),
    "timeline-status": (
        "TIMELINE_STATUS_SYNTHETIC_FUTURE",
        _timeline("status"),
        lambda f: f.progress_timeline[0].status,
    ),
}

# Newer names whose label without the prefix would read as something else:
# nothing, a number, or another field's fallback label.
_AWKWARD_SUFFIXES = ["SYNTHETIC_FUTURE", "5", "", "2X", "UNKNOWN_STEP_5", "UNSPECIFIED"]


@pytest.mark.parametrize("suffix", _AWKWARD_SUFFIXES)
@pytest.mark.parametrize("enum", sorted(_SUMMARY_ENUMS))
def test_every_label_of_a_newer_name_reads_back_as_the_same_label(enum, suffix) -> None:
    name, put, get = _SUMMARY_ENUMS[enum]
    name = name.removesuffix("SYNTHETIC_FUTURE") + suffix
    item = _summary_json()
    put(item, name)
    first = decode_lifecycle_flow(item)
    label = get(first)
    assert label
    put(item, label)
    for again in (
        decode_lifecycle_flow(item),
        decode_lifecycle_flows_list({"flows": [item]}).flows[0],
    ):
        assert get(again) == label
        assert again == first
    # A detail view's summary reads the same.
    detail = decode_lifecycle_flow({"summary": item})
    assert get(detail) == label
    assert _summary_of(detail) == first


def _summary_of(flow: LifecycleFlowSummary) -> LifecycleFlowSummary:
    fields = LifecycleFlowSummary.__struct_fields__
    return LifecycleFlowSummary(**{name: getattr(flow, name) for name in fields})


@pytest.mark.parametrize(
    "text",
    ["synthetic future", "Synthetic-Future", "synthetic.future", "-synthetic", "²", "é"],
)
@pytest.mark.parametrize("enum", sorted(_SUMMARY_ENUMS))
def test_text_that_is_no_name_number_or_label_is_still_refused(enum, text) -> None:
    _, put, _ = _SUMMARY_ENUMS[enum]
    item = _summary_json()
    put(item, text)
    with pytest.raises(PolyesterResponseContractError):
        decode_lifecycle_flow(item)
    with pytest.raises(PolyesterResponseContractError):
        decode_lifecycle_flows_list({"flows": [item]})


@pytest.mark.parametrize("name", ["UNKNOWN_REASON_5", "UNKNOWN_DOMAIN_" + "9" * 20])
def test_a_newer_name_with_no_label_of_its_own_is_refused(name) -> None:
    # Its label would be a fallback label, which reads back as a number.
    item = _summary_json()
    item["lifecycleReason"] = name
    with pytest.raises(PolyesterResponseContractError):
        decode_lifecycle_flow(item)
