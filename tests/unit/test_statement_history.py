"""``statements.get_history`` reads where the balance history behind balances
and PDF statements starts (``StatementExportService/GetStatementHistory``)."""

from __future__ import annotations

import inspect
from collections.abc import Callable
from contextlib import asynccontextmanager
from datetime import UTC, datetime

import pytest
from google.protobuf.timestamp_pb2 import Timestamp

from polyester import AsyncPolyester
from polyester.errors import PolyesterError
from polyester.gen.ledger.read.v1 import statement_export_pb2 as export_pb2
from polyester.models import StatementHistory
from polyester.services.statements import AsyncStatementsService
from tests.hardening_support import (
    HttpScript,
    MockHttpServer,
    ParsedRequest,
    connect_proto_response,
    make_test_credentials,
)

_CREDS = make_test_credentials()
_START = datetime(2026, 3, 1, 0, 0, 0, 250000, tzinfo=UTC)


@asynccontextmanager
async def _client(answer: Callable[[ParsedRequest], HttpScript]):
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


def _ok(reply: export_pb2.GetStatementHistoryResponse) -> Callable[[ParsedRequest], HttpScript]:
    return lambda _req: connect_proto_response(reply.SerializeToString())


def _ts(value: datetime, nanos: int | None = None) -> Timestamp:
    ts = Timestamp()
    ts.FromDatetime(value)
    if nanos is not None:
        ts.nanos = nanos
    return ts


async def test_get_history_reads_the_earliest_balances_start() -> None:
    reply = export_pb2.GetStatementHistoryResponse(history_available_from=_ts(_START))
    async with _client(_ok(reply)) as (client, requests):
        history = await client.statements.get_history()
    (request,) = requests
    assert request.path == "/ledger.read.v1.StatementExportService/GetStatementHistory"
    assert export_pb2.GetStatementHistoryRequest.FromString(request.body) == (
        export_pb2.GetStatementHistoryRequest()
    )
    assert request.headers.get("x-api-signature")
    assert history == StatementHistory(history_available_from=_START)


async def test_get_history_without_a_balance_history_yet_is_none() -> None:
    async with _client(_ok(export_pb2.GetStatementHistoryResponse())) as (client, _):
        history = await client.statements.get_history()
    assert history == StatementHistory()
    assert history.history_available_from is None


async def test_get_history_rounds_a_sub_microsecond_start_up() -> None:
    # Passed back as a start_time, the instant must not be before the server's.
    reply = export_pb2.GetStatementHistoryResponse(
        history_available_from=_ts(_START, nanos=250_000_001)
    )
    async with _client(_ok(reply)) as (client, _):
        history = await client.statements.get_history()
    assert history.history_available_from == datetime(2026, 3, 1, 0, 0, 0, 250001, tzinfo=UTC)


@pytest.mark.parametrize(("status", "code"), [(403, "permission_denied"), (503, "unavailable")])
async def test_get_history_raises_the_servers_refusal(status: int, code: str) -> None:
    refusal = HttpScript.json(status, {"code": code, "message": "history read refused"})
    async with _client(lambda _req: refusal) as (client, _):
        with pytest.raises(PolyesterError):
            await client.statements.get_history()


def test_get_history_takes_no_account() -> None:
    # The start is the same for every account and sub-account.
    assert list(inspect.signature(AsyncStatementsService.get_history).parameters) == ["self"]
