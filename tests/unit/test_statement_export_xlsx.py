"""Statement exports as XLSX.

The contract offers XLSX, one worksheet with every CSV field stored as text,
for every export type: ``statements.create_export(format="xlsx")`` sends
``XLSX`` for an account statement, a ledger and balances, valued or not, and
every read of an export (create, get, cancel, list) names the format
``"xlsx"``.
"""

from __future__ import annotations

from datetime import UTC, datetime
from typing import Any

import pytest

from polyester import AsyncPolyester, format_public_id
from polyester.gen.ledger.read.v1 import statement_export_pb2 as export_pb2
from tests.hardening_support import (
    HttpScript,
    MockHttpServer,
    ParsedRequest,
    connect_proto_response,
    make_test_credentials,
)

SERVICE = "/ledger.read.v1.StatementExportService/"
START = datetime(2026, 11, 1, tzinfo=UTC)
END = datetime(2026, 12, 1, tzinfo=UTC)


class _Server:
    def __init__(self, export: export_pb2.StatementExport) -> None:
        self.export = export
        self.creates: list[export_pb2.CreateStatementExportRequest] = []

    async def handler(self, req: ParsedRequest) -> HttpScript:
        method = req.path.removeprefix(SERVICE)
        reply: Any
        if method == "CreateStatementExport":
            self.creates.append(export_pb2.CreateStatementExportRequest.FromString(req.body))
            reply = export_pb2.CreateStatementExportResponse(export=self.export)
        elif method == "GetStatementExport":
            reply = export_pb2.GetStatementExportResponse(export=self.export)
        elif method == "CancelStatementExport":
            reply = export_pb2.CancelStatementExportResponse(export=self.export)
        elif method == "ListStatementExports":
            reply = export_pb2.ListStatementExportsResponse(exports=[self.export])
        else:
            return HttpScript.not_found()
        return connect_proto_response(reply.SerializeToString())


async def _client(server: _Server) -> tuple[AsyncPolyester, MockHttpServer]:
    http = await MockHttpServer.spawn(server.handler)
    creds = make_test_credentials()
    client = AsyncPolyester(
        api_url=http.base_url,
        api_key_id=creds.key_id,
        api_private_key=creds.private_key,
        hydrate_catalogs=False,
    )
    return client, http


def _xlsx_export(export_type: int, **fields: Any) -> export_pb2.StatementExport:
    return export_pb2.StatementExport(
        export_id=5, type=export_type, format=export_pb2.XLSX, **fields
    )


@pytest.mark.parametrize(
    ("type_name", "export_type"),
    [
        ("account_statement", export_pb2.ACCOUNT_STATEMENT),
        ("ledger", export_pb2.LEDGER),
        ("balances", export_pb2.BALANCES),
    ],
)
@pytest.mark.parametrize("reporting_currency", [None, "USD"])
async def test_an_xlsx_export_of_every_type_is_sent_and_echoed(
    type_name: str, export_type: int, reporting_currency: str | None
) -> None:
    server = _Server(_xlsx_export(export_type, reporting_currency=reporting_currency or ""))
    client, http = await _client(server)
    try:
        created = await client.statements.create_export(
            type=type_name,
            start_time=START,
            end_time=END,
            idempotency_key="key-1",
            reporting_currency=reporting_currency,
            format="xlsx",
        )
    finally:
        await client.aclose()
        await http.aclose()
    [request] = server.creates
    assert (request.type, request.format) == (export_type, export_pb2.XLSX)
    assert request.reporting_currency == (reporting_currency or "")
    assert (created.type, created.format) == (type_name, "xlsx")


async def test_the_xlsx_constant_names_the_format() -> None:
    from polyester.models import STATEMENT_EXPORT_FORMAT_XLSX

    assert STATEMENT_EXPORT_FORMAT_XLSX == "xlsx"
    server = _Server(_xlsx_export(export_pb2.LEDGER))
    client, http = await _client(server)
    try:
        await client.statements.create_export(
            type="ledger",
            start_time=START,
            end_time=END,
            idempotency_key="key-1",
            format=STATEMENT_EXPORT_FORMAT_XLSX,
        )
    finally:
        await client.aclose()
        await http.aclose()
    assert [request.format for request in server.creates] == [export_pb2.XLSX]


async def test_every_read_of_an_xlsx_export_names_its_format() -> None:
    server = _Server(_xlsx_export(export_pb2.BALANCES))
    client, http = await _client(server)
    try:
        export_id = format_public_id("statement_export", 5)
        got = await client.statements.get_export(export_id=export_id)
        canceled = await client.statements.cancel_export(export_id=export_id)
        page = await client.statements.list_exports()
    finally:
        await client.aclose()
        await http.aclose()
    assert (got.type, got.format) == ("balances", "xlsx")
    assert canceled.format == "xlsx"
    assert [export.format for export in page.exports] == ["xlsx"]
