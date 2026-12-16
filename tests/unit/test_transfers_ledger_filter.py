"""``transfers.list(ledger=...)``: the asset (ledger ID) filter, sent as
``ListTransfersRequest.ledger`` (field 7) only when given. ``None`` sends no
filter; a value that is not an integer from 0 to 2**32 - 1 is refused before
sending, as ``transfer_code`` is."""

from __future__ import annotations

from contextlib import asynccontextmanager
from typing import Any

import pytest

from polyester import AsyncPolyester
from polyester.errors import PolyesterValidationError
from polyester.gen.ledger.read.v1 import ledger_read_pb2
from tests.hardening_support import (
    HttpScript,
    MockHttpServer,
    ParsedRequest,
    connect_proto_response,
    make_test_credentials,
)

_CREDS = make_test_credentials()
_LEDGER_FIELD = ledger_read_pb2.ListTransfersRequest.DESCRIPTOR.fields_by_name["ledger"]


@asynccontextmanager
async def _client():
    requests: list[ParsedRequest] = []

    async def handler(req: ParsedRequest) -> HttpScript:
        requests.append(req)
        return connect_proto_response(ledger_read_pb2.ListTransfersResponse().SerializeToString())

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


async def _sent(**kwargs: Any) -> ledger_read_pb2.ListTransfersRequest:
    async with _client() as (client, requests):
        await client.transfers.list(account="main", **kwargs)
    assert len(requests) == 1
    assert requests[0].path.endswith("/ledger.read.v1.LedgerReadService/ListTransfers")
    return ledger_read_pb2.ListTransfersRequest.FromString(requests[0].body)


def _set_fields(request: ledger_read_pb2.ListTransfersRequest) -> set[str]:
    return {field.name for field, _ in request.ListFields()}


def test_ledger_is_field_7_of_the_request() -> None:
    assert _LEDGER_FIELD.number == 7


@pytest.mark.parametrize("ledger", [1, 7, 2**32 - 1])
async def test_ledger_reaches_the_wire(ledger: int) -> None:
    sent = await _sent(ledger=ledger, transfer_code=1000)
    assert sent.ledger == ledger
    assert "ledger" in _set_fields(sent)
    # The other filters are unchanged by it.
    assert sent.transfer_code == 1000


async def test_ledger_is_absent_when_not_set() -> None:
    sent = await _sent()
    assert "ledger" not in _set_fields(sent)
    assert sent.ledger == 0


async def test_ledger_zero_lists_every_asset() -> None:
    # The field's zero value is the server's "every asset": proto3 leaves it
    # off the wire, as an unset filter.
    sent = await _sent(ledger=0)
    assert "ledger" not in _set_fields(sent)


@pytest.mark.parametrize("ledger", [-1, 2**32, True, False, 1.0, "7"])
async def test_an_invalid_ledger_is_refused_before_sending(ledger: object) -> None:
    async with _client() as (client, requests):
        with pytest.raises(
            PolyesterValidationError, match=r"ledger must be an integer from 0 to 2\*\*32 - 1"
        ) as refused:
            await client.transfers.list(account="main", ledger=ledger)  # type: ignore[arg-type]
    assert requests == []
    assert refused.value.code is None
