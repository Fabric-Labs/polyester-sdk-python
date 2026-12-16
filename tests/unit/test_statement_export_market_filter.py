"""Order and trade history statement exports, of every market or of one.

``statements.create_export`` takes ``"order_history"`` and ``"trade_history"``
and keeps one market of them with ``symbol`` (a name the loaded catalogs
resolve) or ``symbol_id``, sent as ``symbol_id``. Every read of the export
names that market in ``StatementExport.symbol_id``. The public contract's
``create_statement_export.history_filters`` rule keeps ``symbol_id`` to these
two types, and ``asset_id`` and ``reporting_currency`` to the others, so a
mix it refuses is refused before sending.
"""

from __future__ import annotations

from datetime import UTC, datetime
from typing import Any

import pytest

from polyester import AsyncPolyester
from polyester.errors import PolyesterValidationError
from polyester.gen.ledger.read.v1 import statement_export_pb2 as export_pb2
from polyester.models import (
    STATEMENT_EXPORT_TYPE_ORDER_HISTORY,
    STATEMENT_EXPORT_TYPE_TRADE_HISTORY,
)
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
    """Answers a create with the export it describes, its market included."""

    def __init__(self) -> None:
        self.creates: list[export_pb2.CreateStatementExportRequest] = []
        self.export: export_pb2.StatementExport | None = None

    async def handler(self, req: ParsedRequest) -> HttpScript:
        method = req.path.removeprefix(SERVICE)
        reply: Any
        if method == "CreateStatementExport":
            request = export_pb2.CreateStatementExportRequest.FromString(req.body)
            self.creates.append(request)
            self.export = export_pb2.StatementExport(
                export_id=5, type=request.type, symbol_id=request.symbol_id
            )
            reply = export_pb2.CreateStatementExportResponse(export=self.export)
        elif method == "GetStatementExport":
            reply = export_pb2.GetStatementExportResponse(export=self.export)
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
    client.catalogs.hydrate_spot_config(
        {
            "pairs": [
                {
                    "symbol": "BTC-USDT",
                    "symbol_id": 5,
                    "base_quantity_scale": 8,
                    "quote_quantity_scale": 6,
                }
            ]
        }
    )
    return client, http


@pytest.mark.parametrize(
    ("type_name", "export_type"),
    [
        (STATEMENT_EXPORT_TYPE_ORDER_HISTORY, export_pb2.ORDER_HISTORY),
        (STATEMENT_EXPORT_TYPE_TRADE_HISTORY, export_pb2.TRADE_HISTORY),
    ],
)
@pytest.mark.parametrize(
    ("market", "want"),
    [
        ({"symbol": " BTC-USDT "}, 5),
        ({"symbol_id": 5}, 5),
        ({"symbol": "BTC-USDT", "symbol_id": 5}, 5),
        ({}, 0),
    ],
    ids=["symbol", "symbol_id", "both", "every market"],
)
async def test_a_history_export_keeps_one_market_and_reads_it_back(
    type_name: str, export_type: int, market: dict[str, Any], want: int
) -> None:
    server = _Server()
    client, http = await _client(server)
    try:
        created = await client.statements.create_export(
            type=type_name,
            start_time=START,
            end_time=END,
            idempotency_key=f"history-{type_name}",
            **market,
        )
        got = await client.statements.get_export(export_id=created.export_id)
        page = await client.statements.list_exports()
    finally:
        await client.aclose()
        await http.aclose()
    assert len(server.creates) == 1
    sent = server.creates[0]
    assert sent.type == export_type
    assert sent.symbol_id == want
    assert not sent.HasField("subaccount_id")
    for export in (created, got, page.exports[0]):
        assert export.type == type_name
        assert export.symbol_id == want


@pytest.mark.parametrize(
    "fields",
    [
        {"type": "ledger", "symbol": "BTC-USDT"},
        {"type": "account_statement", "symbol_id": 5},
        {"type": "balances", "symbol_id": 5},
        {"type": STATEMENT_EXPORT_TYPE_ORDER_HISTORY, "asset_id": 3},
        {"type": STATEMENT_EXPORT_TYPE_TRADE_HISTORY, "reporting_currency": "USD"},
        {"type": STATEMENT_EXPORT_TYPE_TRADE_HISTORY, "symbol": "DOGE-USDT"},
        {"type": STATEMENT_EXPORT_TYPE_ORDER_HISTORY, "symbol_id": 0},
    ],
    ids=[
        "symbol on a ledger",
        "symbol_id on an account statement",
        "symbol_id on balances",
        "asset on order history",
        "reporting currency on trade history",
        "unknown symbol",
        "symbol_id 0, which every optional market filter refuses",
    ],
)
async def test_a_market_filter_mix_the_contract_refuses_is_refused_before_sending(
    fields: dict[str, Any],
) -> None:
    server = _Server()
    client, http = await _client(server)
    try:
        with pytest.raises(PolyesterValidationError):
            await client.statements.create_export(
                start_time=START, end_time=END, idempotency_key="history-mix", **fields
            )
    finally:
        await client.aclose()
        await http.aclose()
    assert server.creates == []
