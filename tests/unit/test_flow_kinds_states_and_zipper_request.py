"""Flow lists select several kinds and several states (``flow_kinds`` and
``flow_states``, which replace the single ``flow_kind`` and ``flow_state``),
and every flow read and update carries the Zipper request it was observed
with (``zipper_request_id``)."""

from __future__ import annotations

from collections.abc import Callable
from contextlib import asynccontextmanager

import pytest
from google.protobuf import json_format
from google.protobuf.message import Message

from polyester import AsyncPolyester
from polyester.codecs.contract_limits import contract_repeated_items
from polyester.codecs.realtime_decode import decode_flow_detail_bytes, decode_flow_summary_bytes
from polyester.codecs.wire_decode import decode_lifecycle_flow
from polyester.errors import PolyesterValidationError
from polyester.gen.chain.lifecycle.v1 import lifecycle_read_pb2 as lr
from polyester.gen.chain.lifecycle.v1 import types_pb2
from polyester.services.lifecycle import FLOW_FILTER_MAX_VALUES
from tests.hardening_support import (
    HttpScript,
    MockHttpServer,
    ParsedRequest,
    connect_proto_response,
    make_test_credentials,
)

_CREDS = make_test_credentials()
_FLOW_ID = "flow_UZBpp6Kx7uX"
# Above 2**64: the ID is text, and must stay exact.
_BIG_REQUEST_ID = "340282366920938463463374607431768211455"

Answer = Callable[[ParsedRequest], HttpScript]


@asynccontextmanager
async def _client(answer: Answer):
    requests: list[ParsedRequest] = []

    async def handler(req: ParsedRequest) -> HttpScript:
        requests.append(req)
        return answer(req)

    http = await MockHttpServer.spawn(handler)
    client = AsyncPolyester(
        api_url=http.base_url,
        api_key_id=_CREDS.key_id,
        api_private_key=_CREDS.private_key,
        hydrate_catalogs=False,
    )
    try:
        yield client, requests
    finally:
        await client.aclose()
        await http.aclose()


def _ok(message: Message) -> Answer:
    return lambda _req: connect_proto_response(message.SerializeToString())


# --- flow_kinds and flow_states ------------------------------------------------------------------


async def test_list_account_flows_sends_every_kind_and_state_in_order() -> None:
    async with _client(_ok(lr.ListAccountFlowsResponse())) as (client, requests):
        await client.lifecycle.list_account_flows(
            flow_kinds=["deposit", "WITHDRAW"],
            flow_states=["pending_source", "STATE_FAILED"],
        )
    sent = lr.ListAccountFlowsRequest.FromString(requests[0].body)
    assert list(sent.flow_kinds) == [types_pb2.KIND_DEPOSIT, types_pb2.KIND_WITHDRAW]
    assert list(sent.flow_states) == [types_pb2.STATE_PENDING_SOURCE, types_pb2.STATE_FAILED]


async def test_list_flows_sends_every_kind_and_state() -> None:
    async with _client(_ok(lr.ListFlowsResponse())) as (client, requests):
        await client.lifecycle.list_flows(
            flow_kinds=["transfer"], flow_states=["completed", "dropped"]
        )
    sent = lr.ListFlowsRequest.FromString(requests[0].body)
    assert list(sent.flow_kinds) == [types_pb2.KIND_TRANSFER]
    assert list(sent.flow_states) == [types_pb2.STATE_COMPLETED, types_pb2.STATE_DROPPED]


async def test_repeated_kinds_are_sent_as_given_up_to_the_contract_maximum() -> None:
    # The contract takes up to 100 entries, duplicates included; nothing is
    # deduplicated.
    async with _client(_ok(lr.ListAccountFlowsResponse())) as (client, requests):
        await client.lifecycle.list_account_flows(
            flow_kinds=["deposit"] * 99 + ["withdraw"], flow_states=["failed", "failed"]
        )
    sent = lr.ListAccountFlowsRequest.FromString(requests[0].body)
    assert list(sent.flow_kinds) == [types_pb2.KIND_DEPOSIT] * 99 + [types_pb2.KIND_WITHDRAW]
    assert list(sent.flow_states) == [types_pb2.STATE_FAILED] * 2


@pytest.mark.parametrize("empty", [None, [], ()])
async def test_no_selection_sends_no_filter(empty) -> None:
    async with _client(_ok(lr.ListAccountFlowsResponse())) as (client, requests):
        await client.lifecycle.list_account_flows(flow_kinds=empty, flow_states=empty)
    sent = lr.ListAccountFlowsRequest.FromString(requests[0].body)
    assert list(sent.flow_kinds) == []
    assert list(sent.flow_states) == []


async def test_iter_account_flows_sends_the_selection_on_every_page() -> None:
    pages = [
        lr.ListAccountFlowsResponse(
            flows=[lr.FlowSummaryView(flow_id=_FLOW_ID)], next_page_token="p2"
        ),
        lr.ListAccountFlowsResponse(),
    ]
    async with _client(lambda _req: connect_proto_response(pages.pop(0).SerializeToString())) as (
        client,
        requests,
    ):
        flows = [
            flow
            async for flow in client.lifecycle.iter_account_flows(
                flow_kinds=["withdraw"], flow_states=["pending_ledger", "failed"]
            )
        ]
    assert [flow.intent_id for flow in flows] == [_FLOW_ID]
    for request in requests:
        sent = lr.ListAccountFlowsRequest.FromString(request.body)
        assert list(sent.flow_kinds) == [types_pb2.KIND_WITHDRAW]
        assert list(sent.flow_states) == [types_pb2.STATE_PENDING_LEDGER, types_pb2.STATE_FAILED]


@pytest.mark.parametrize("method", ["list_flows", "list_account_flows"])
@pytest.mark.parametrize(
    "kwargs",
    [
        {"flow_kinds": ["sideways"]},
        {"flow_kinds": ["unspecified"]},
        {"flow_kinds": [""]},
        {"flow_kinds": [1]},
        {"flow_kinds": "deposit"},
        {"flow_kinds": ["deposit"] * 101},
        {"flow_states": ["sideways"]},
        {"flow_states": ["STATE_UNSPECIFIED"]},
        {"flow_states": "failed"},
        {"flow_states": ["failed"] * 101},
    ],
)
async def test_out_of_contract_selections_are_refused_before_sending(method, kwargs) -> None:
    async with _client(_ok(lr.ListFlowsResponse())) as (client, requests):
        with pytest.raises(PolyesterValidationError):
            await getattr(client.lifecycle, method)(**kwargs)
    assert requests == []


@pytest.mark.parametrize("request_type", [lr.ListFlowsRequest, lr.ListAccountFlowsRequest])
@pytest.mark.parametrize("field", ["flow_kinds", "flow_states"])
def test_the_one_limit_is_each_filter_fields_own_max_items(request_type, field) -> None:
    # The SDK reads its limit from one field and checks all four with it:
    # each field's own contract rule must be that limit.
    assert contract_repeated_items(request_type, field)[1] == FLOW_FILTER_MAX_VALUES


@pytest.mark.parametrize("method", ["list_flows", "list_account_flows"])
@pytest.mark.parametrize("field", ["flow_kinds", "flow_states"])
async def test_each_filter_takes_exactly_the_limit(method, field) -> None:
    label = {"flow_kinds": "deposit", "flow_states": "failed"}[field]
    async with _client(_ok(lr.ListFlowsResponse())) as (client, requests):
        await getattr(client.lifecycle, method)(**{field: [label] * FLOW_FILTER_MAX_VALUES})
        with pytest.raises(PolyesterValidationError):
            await getattr(client.lifecycle, method)(
                **{field: [label] * (FLOW_FILTER_MAX_VALUES + 1)}
            )
    assert len(requests) == 1


@pytest.mark.parametrize("old", ["flow_kind", "flow_state"])
async def test_the_single_value_filters_are_gone(old) -> None:
    async with _client(_ok(lr.ListAccountFlowsResponse())) as (client, requests):
        with pytest.raises(TypeError):
            await client.lifecycle.list_account_flows(**{old: "deposit"})
    assert requests == []


# --- zipper_request_id ---------------------------------------------------------------------------


def _summary(**fields) -> lr.FlowSummaryView:
    return lr.FlowSummaryView(flow_id=_FLOW_ID, flow_kind=types_pb2.KIND_DEPOSIT, **fields)


@pytest.mark.parametrize("request_id", ["0", "42", _BIG_REQUEST_ID])
async def test_every_flow_read_carries_the_zipper_request_id(request_id) -> None:
    summary = _summary(zipper_request_id=request_id)
    match = lr.FlowTxMatchView(
        flow_id=_FLOW_ID, flow_kind=types_pb2.KIND_DEPOSIT, zipper_request_id=request_id
    )
    answers: dict[str, Message] = {
        "ListFlows": lr.ListFlowsResponse(flows=[summary]),
        "ListAccountFlows": lr.ListAccountFlowsResponse(flows=[summary]),
        "GetFlowById": lr.GetFlowResponse(flow=lr.FlowDetailView(summary=summary)),
        "GetAccountFlow": lr.GetAccountFlowResponse(flow=lr.FlowDetailView(summary=summary)),
        "ListFlowsByTx": lr.ListFlowsByTxResponse(matches=[match]),
    }

    def answer(req: ParsedRequest) -> HttpScript:
        return connect_proto_response(answers[req.path.rsplit("/", 1)[1]].SerializeToString())

    async with _client(answer) as (client, _requests):
        read = [
            (await client.lifecycle.list_flows()).flows[0],
            (await client.lifecycle.list_account_flows()).flows[0],
            await client.lifecycle.get_flow(flow_id=_FLOW_ID),
            await client.lifecycle.get_account_flow(flow_id=_FLOW_ID),
            (await client.lifecycle.list_flows_by_tx(tx_hash="0x" + "ab" * 32)).flows[0],
        ]
    assert [flow.zipper_request_id for flow in read] == [request_id] * 5


def test_flow_updates_and_json_carry_the_zipper_request_id() -> None:
    summary = _summary(zipper_request_id=_BIG_REQUEST_ID)
    detail = lr.FlowDetailView(summary=summary)
    assert decode_flow_summary_bytes(summary.SerializeToString()).zipper_request_id == (
        _BIG_REQUEST_ID
    )
    assert decode_flow_detail_bytes(detail.SerializeToString()).zipper_request_id == (
        _BIG_REQUEST_ID
    )
    as_json = json_format.MessageToDict(summary)
    assert as_json["zipperRequestId"] == _BIG_REQUEST_ID
    assert decode_lifecycle_flow(as_json).zipper_request_id == _BIG_REQUEST_ID
    assert decode_lifecycle_flow({"summary": as_json}).zipper_request_id == (_BIG_REQUEST_ID)


def test_a_flow_without_a_zipper_request_reads_none() -> None:
    summary = _summary()
    assert decode_flow_summary_bytes(summary.SerializeToString()).zipper_request_id is None
    assert decode_lifecycle_flow(json_format.MessageToDict(summary)).zipper_request_id is None
