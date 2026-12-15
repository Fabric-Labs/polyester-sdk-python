"""Statement exports valued in a reporting currency, and account statements
as PDF.

``statements.create_export`` takes ``reporting_currency`` (``"USD"``, or unset
for none) and ``format`` (``"csv"``, the default, or ``"pdf"``, for an account
statement only); a PDF of any other type is refused before sending. Both are
echoed on ``StatementExport``. A valued file appends its type's columns after
its own: the CSV parsers read them, and a price, value or time left empty, for
want of a price, reads as ``None``, never as zero. A file without them reads as
before.
"""

from __future__ import annotations

from datetime import UTC, datetime
from typing import Any

import pytest

from polyester import AsyncPolyester
from polyester.errors import PolyesterValidationError
from polyester.gen.ledger.read.v1 import statement_export_pb2 as export_pb2
from polyester.models.statements import (
    parse_balances_csv,
    parse_ledger_csv,
    parse_statement_csv,
)
from tests.hardening_support import (
    HttpScript,
    MockHttpServer,
    ParsedRequest,
    connect_proto_response,
    make_test_credentials,
)

PATH = "/ledger.read.v1.StatementExportService/CreateStatementExport"
START = datetime(2026, 11, 1, tzinfo=UTC)
END = datetime(2026, 12, 1, tzinfo=UTC)


class _Server:
    def __init__(self, export: export_pb2.StatementExport) -> None:
        self.export = export
        self.requests: list[export_pb2.CreateStatementExportRequest] = []

    async def handler(self, req: ParsedRequest) -> HttpScript:
        if req.path != PATH:
            return HttpScript.not_found()
        self.requests.append(export_pb2.CreateStatementExportRequest.FromString(req.body))
        reply = export_pb2.CreateStatementExportResponse(export=self.export)
        return connect_proto_response(reply.SerializeToString())


async def _create(export: export_pb2.StatementExport | None = None, **kwargs: Any):
    server = _Server(export or export_pb2.StatementExport(export_id=5))
    http = await MockHttpServer.spawn(server.handler)
    creds = make_test_credentials()
    client = AsyncPolyester(
        api_url=http.base_url,
        api_key_id=creds.key_id,
        api_private_key=creds.private_key,
        hydrate_catalogs=False,
    )
    try:
        created = await client.statements.create_export(
            start_time=START, end_time=END, idempotency_key="key-1", **kwargs
        )
    finally:
        await client.aclose()
        await http.aclose()
    return created, server.requests


async def test_a_valued_pdf_statement_is_sent_and_echoed() -> None:
    export = export_pb2.StatementExport(
        export_id=5, reporting_currency="USD", format=export_pb2.PDF
    )
    created, [request] = await _create(
        export, type="account_statement", reporting_currency="USD", format="pdf"
    )
    assert (request.reporting_currency, request.format) == ("USD", export_pb2.PDF)
    assert (created.reporting_currency, created.format) == ("USD", "pdf")


async def test_unset_options_send_nothing_new() -> None:
    created, [request] = await _create(type="balances")
    assert request.reporting_currency == ""
    assert request.format == export_pb2.STATEMENT_EXPORT_FORMAT_UNSPECIFIED
    assert not request.HasField("subaccount_id")
    assert (created.reporting_currency, created.format) == ("", "")


async def test_csv_is_sent_when_asked() -> None:
    _, [request] = await _create(type="ledger", format="csv", reporting_currency="USD")
    assert (request.format, request.reporting_currency) == (export_pb2.CSV, "USD")


@pytest.mark.parametrize(
    "kwargs",
    [
        pytest.param({"type": "ledger", "format": "pdf"}, id="pdf-ledger"),
        pytest.param({"type": "balances", "format": "pdf"}, id="pdf-balances"),
        pytest.param({"type": "account_statement", "format": "PDF"}, id="upper-case"),
        pytest.param({"type": "account_statement", "format": "XLSX"}, id="upper-case-xlsx"),
        pytest.param({"type": "account_statement", "format": "xls"}, id="unknown"),
        pytest.param({"type": "account_statement", "format": 2}, id="number"),
        pytest.param({"type": "ledger", "reporting_currency": 840}, id="currency-number"),
        pytest.param({"type": "ledger", "reporting_currency": "EUR"}, id="currency-other"),
        pytest.param({"type": "ledger", "reporting_currency": "usd"}, id="currency-lower"),
        pytest.param({"type": "ledger", "reporting_currency": " USD"}, id="currency-padded"),
        pytest.param({"type": "ledger", "reporting_currency": "USD "}, id="currency-trailing"),
    ],
)
async def test_a_format_or_currency_outside_the_contract_is_refused_before_sending(
    kwargs: dict[str, Any],
) -> None:
    server = _Server(export_pb2.StatementExport(export_id=5))
    http = await MockHttpServer.spawn(server.handler)
    creds = make_test_credentials()
    client = AsyncPolyester(
        api_url=http.base_url,
        api_key_id=creds.key_id,
        api_private_key=creds.private_key,
        hydrate_catalogs=False,
    )
    try:
        with pytest.raises(PolyesterValidationError):
            await client.statements.create_export(
                start_time=START, end_time=END, idempotency_key="key-1", **kwargs
            )
    finally:
        await client.aclose()
        await http.aclose()
    assert server.requests == []


STATEMENT_VALUED = (
    "time,entry_id,type,account,asset,amount,fee,balance,link_id,flow_id,"
    "reporting_currency,price,value,fee_value,price_time\r\n"
    "2026-11-02T10:00:00Z,xfr_2,deposit,funding,BTC,1.5,0,1.5,,,USD,"
    "61000.12,91500.18,0,2026-11-02T10:00:00Z\r\n"
    "2026-11-02T11:00:00Z,xfr_3,deposit,funding,NEWCOIN,3,0,3,,,USD,,,0,\r\n"
)


def test_a_valued_statement_reads_its_prices_and_values() -> None:
    priced, unpriced = parse_statement_csv(STATEMENT_VALUED)
    assert (priced.reporting_currency, priced.price, priced.value, priced.fee_value) == (
        "USD",
        "61000.12",
        "91500.18",
        "0",
    )
    assert priced.price_time == datetime(2026, 11, 2, 10, tzinfo=UTC)
    # No price: empty, never zero, but a zero fee values at "0" without one.
    assert (unpriced.price, unpriced.value, unpriced.fee_value, unpriced.price_time) == (
        None,
        None,
        "0",
        None,
    )
    assert unpriced.reporting_currency == "USD"


def test_a_valued_ledger_reads_its_prices_and_values() -> None:
    text = (
        "time,transfer_id,account,asset,type,side,amount,counterparty,balance,link_id,"
        "flow_id,reporting_currency,price,value,price_time\r\n"
        "2026-11-02T10:00:00Z,xfr_8,funding,BTC,deposit,credit,1.5,external_address,1.5,,,USD,"
        "61000.12,91500.18,2026-11-02T10:00:00Z\r\n"
        "2026-11-02T11:00:00Z,xfr_9,funding,NEWCOIN,deposit,credit,3,external_address,3,,,USD,,,\r\n"
    )
    priced, unpriced = parse_ledger_csv(text)
    assert (priced.reporting_currency, priced.price, priced.value) == (
        "USD",
        "61000.12",
        "91500.18",
    )
    assert priced.price_time == datetime(2026, 11, 2, 10, tzinfo=UTC)
    assert (unpriced.price, unpriced.value, unpriced.price_time) == (None, None, None)


def test_valued_balances_read_their_values_and_revaluation() -> None:
    text = (
        "account,asset,opening_balance,credits,debits,closing_balance,movements,"
        "reporting_currency,opening_price,opening_value,credits_value,debits_value,"
        "closing_price,closing_value,revaluation,opening_price_time,closing_price_time\r\n"
        "funding,BTC,1,0.5,0,1.5,1,USD,60000,60000,30500,0,62000,93000,2500,"
        "2026-11-01T00:00:00Z,2026-12-01T00:00:00Z\r\n"
        "funding,NEWCOIN,0,3,0,3,1,USD,,0,,0,,,,,\r\n"
    )
    priced, unpriced = parse_balances_csv(text)
    assert (
        priced.reporting_currency,
        priced.opening_price,
        priced.opening_value,
        priced.credits_value,
        priced.debits_value,
        priced.closing_price,
        priced.closing_value,
        priced.revaluation,
    ) == ("USD", "60000", "60000", "30500", "0", "62000", "93000", "2500")
    assert priced.opening_price_time == datetime(2026, 11, 1, tzinfo=UTC)
    assert priced.closing_price_time == datetime(2026, 12, 1, tzinfo=UTC)
    # A zero amount values at 0 without a price; everything else stays empty.
    assert (unpriced.opening_price, unpriced.opening_value, unpriced.debits_value) == (
        None,
        "0",
        "0",
    )
    assert (
        unpriced.credits_value,
        unpriced.closing_price,
        unpriced.closing_value,
        unpriced.revaluation,
        unpriced.opening_price_time,
        unpriced.closing_price_time,
    ) == (None, None, None, None, None, None)


def test_files_without_valued_columns_read_as_before() -> None:
    [row] = parse_statement_csv(
        "time,entry_id,type,account,asset,amount,fee,balance,link_id,flow_id\r\n"
        "2026-11-02T10:00:00Z,xfr_2,deposit,funding,BTC,1.5,0,1.5,,\r\n"
    )
    assert (row.reporting_currency, row.price, row.value, row.fee_value, row.price_time) == (
        "",
        None,
        None,
        None,
        None,
    )
    [balance] = parse_balances_csv(
        "account,asset,opening_balance,credits,debits,closing_balance,movements\r\n"
        "funding,BTC,1,0.5,0,1.5,1\r\n"
    )
    assert (balance.reporting_currency, balance.opening_value, balance.revaluation) == (
        "",
        None,
        None,
    )
