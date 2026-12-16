"""Flow lists read one time range (``start`` and ``end``), at most 31 days
when ``start`` is set. Without ``start`` a list in last-activity order covers
the whole flow history up to the end, and one in started-at order the 7 days
before the end."""

from __future__ import annotations

import base64
from collections.abc import Callable
from contextlib import asynccontextmanager
from datetime import UTC, datetime, timedelta, timezone

import pytest
from google.protobuf.message import Message

from polyester import AsyncPolyester
from polyester.errors import PolyesterApiError, PolyesterValidationError
from polyester.gen.chain.lifecycle.v1 import lifecycle_read_pb2 as lr
from polyester.services.lifecycle import FLOWS_MAX_RANGE
from tests.hardening_support import (
    HttpScript,
    MockHttpServer,
    ParsedRequest,
    connect_proto_response,
    make_test_credentials,
)

_CREDS = make_test_credentials()
_START = datetime(2026, 9, 1, tzinfo=UTC)
_START_MS = 1_788_220_800_000
_TOO_LONG = "ERROR_CODE_TIME_RANGE_TOO_LONG"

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


def _lifecycle_error(code: int) -> Answer:
    value = base64.b64encode(lr.ErrorDetail(code=code).SerializeToString()).decode()  # type: ignore[arg-type]
    body = {
        "code": "invalid_argument",
        "message": lr.ErrorCode.Name(code),  # type: ignore[arg-type]
        "details": [{"type": "chain.lifecycle.v1.ErrorDetail", "value": value}],
    }
    return lambda _req: HttpScript.json(400, body)


def test_the_longest_range_is_the_contracts_31_days() -> None:
    assert timedelta(days=31) == FLOWS_MAX_RANGE


async def test_list_account_flows_sends_its_range_in_milliseconds() -> None:
    end = _START + FLOWS_MAX_RANGE
    async with _client(_ok(lr.ListAccountFlowsResponse())) as (client, requests):
        await client.lifecycle.list_account_flows(start=_START, end=end)
    sent = lr.ListAccountFlowsRequest.FromString(requests[0].body)
    assert (sent.start_ms, sent.end_ms) == (_START_MS, _START_MS + 31 * 86_400_000)


async def test_list_account_flows_without_a_range_sends_none() -> None:
    async with _client(_ok(lr.ListAccountFlowsResponse())) as (client, requests):
        await client.lifecycle.list_account_flows()
    sent = lr.ListAccountFlowsRequest.FromString(requests[0].body)
    assert not sent.HasField("start_ms") and not sent.HasField("end_ms")


async def test_a_range_rounds_start_up_and_end_down_to_whole_milliseconds() -> None:
    # Both bounds are inclusive: no flow before start or after end is read.
    start = _START.astimezone(timezone(timedelta(hours=2))) + timedelta(microseconds=1)
    end = _START + timedelta(seconds=1, microseconds=999)
    async with _client(_ok(lr.ListAccountFlowsResponse())) as (client, requests):
        await client.lifecycle.list_account_flows(start=start, end=end)
    sent = lr.ListAccountFlowsRequest.FromString(requests[0].body)
    assert (sent.start_ms, sent.end_ms) == (_START_MS + 1, _START_MS + 1000)


async def test_only_start_or_only_end_is_sent_alone() -> None:
    async with _client(_ok(lr.ListAccountFlowsResponse())) as (client, requests):
        await client.lifecycle.list_account_flows(start=_START)
        await client.lifecycle.list_account_flows(end=_START)
    first, second = (lr.ListAccountFlowsRequest.FromString(r.body) for r in requests)
    assert first.start_ms == _START_MS and not first.HasField("end_ms")
    assert second.end_ms == _START_MS and not second.HasField("start_ms")


async def test_a_range_longer_than_31_days_is_refused_before_sending() -> None:
    async with _client(_ok(lr.ListAccountFlowsResponse())) as (client, requests):
        with pytest.raises(PolyesterValidationError) as raised:
            await client.lifecycle.list_account_flows(
                start=_START, end=_START + FLOWS_MAX_RANGE + timedelta(milliseconds=1)
            )
    assert raised.value.code == _TOO_LONG
    assert requests == []


async def test_a_start_after_its_end_is_refused_with_the_contract_rule() -> None:
    async with _client(_ok(lr.ListAccountFlowsResponse())) as (client, requests):
        with pytest.raises(PolyesterValidationError) as raised:
            await client.lifecycle.list_account_flows(
                start=_START, end=_START - timedelta(milliseconds=1)
            )
    assert [v.rule_id for v in raised.value.violations] == [
        "chain_lifecycle.list_account_flows_ordered_time_range"
    ]
    assert requests == []


@pytest.mark.parametrize(
    "bounds",
    [
        {"start": datetime(2026, 9, 1)},  # naive
        {"end": "2026-09-01T00:00:00Z"},
        {"start": 1_788_220_800_000},
        {"end": datetime(1970, 1, 1, tzinfo=UTC)},  # 0 would mean "now"
        {"start": datetime(1969, 12, 31, tzinfo=UTC)},
    ],
)
async def test_a_bound_that_is_not_an_aware_time_after_the_epoch_is_refused(
    bounds: dict[str, object],
) -> None:
    async with _client(_ok(lr.ListAccountFlowsResponse())) as (client, requests):
        with pytest.raises(PolyesterValidationError):
            await client.lifecycle.list_account_flows(**bounds)  # type: ignore[arg-type]
    assert requests == []


async def test_the_servers_too_long_refusal_reads_its_code() -> None:
    # With start alone the server measures to its own clock.
    answer = _lifecycle_error(lr.ERROR_CODE_TIME_RANGE_TOO_LONG)
    async with _client(answer) as (client, _):
        with pytest.raises(PolyesterApiError) as raised:
            await client.lifecycle.list_account_flows(start=_START - timedelta(days=90))
    assert raised.value.code == _TOO_LONG


async def test_iter_account_flows_keeps_the_range_on_every_page() -> None:
    pages = [
        lr.ListAccountFlowsResponse(next_page_token="p2"),
        lr.ListAccountFlowsResponse(),
    ]

    def answer(_req: ParsedRequest) -> HttpScript:
        return connect_proto_response(pages.pop(0).SerializeToString())

    async with _client(answer) as (client, requests):
        flows = [
            flow
            async for flow in client.lifecycle.iter_account_flows(
                start=_START, end=_START + timedelta(days=1)
            )
        ]
    assert flows == []
    sent = [lr.ListAccountFlowsRequest.FromString(r.body) for r in requests]
    assert [(s.start_ms, s.end_ms, s.page_token) for s in sent] == [
        (_START_MS, _START_MS + 86_400_000, ""),
        (_START_MS, _START_MS + 86_400_000, "p2"),
    ]


async def test_list_flows_sends_and_checks_its_range() -> None:
    async with _client(_ok(lr.ListFlowsResponse())) as (client, requests):
        await client.lifecycle.list_flows(start=_START, end=_START + timedelta(hours=1))
        with pytest.raises(PolyesterValidationError) as too_long:
            await client.lifecycle.list_flows(start=_START, end=_START + timedelta(days=32))
        with pytest.raises(PolyesterValidationError) as reversed_range:
            await client.lifecycle.list_flows(start=_START, end=_START - timedelta(days=1))
    (request,) = requests
    sent = lr.ListFlowsRequest.FromString(request.body)
    assert (sent.start_ms, sent.end_ms) == (_START_MS, _START_MS + 3_600_000)
    assert too_long.value.code == _TOO_LONG
    assert [v.rule_id for v in reversed_range.value.violations] == [
        "chain_lifecycle.list_flows_ordered_time_range"
    ]
