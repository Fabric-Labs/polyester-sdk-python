"""Reading a batch's refusal by request ID or by idempotency key.

A batch refused before it received a request ID is read only by its key, with
an empty ``request_id``. Once it has a request ID either read retrieves the
refusal, and a read by ID keeps that ID. A source that denies read access
answers ``PERMISSION_DENIED`` by key and ``NOT_FOUND`` by ID; ``UNAVAILABLE``
is retryable with either selector.
"""

from __future__ import annotations

import asyncio
import base64

import pytest
from google.protobuf.message import Message

from polyester import Polyester
from polyester.errors import (
    PolyesterAuthError,
    PolyesterError,
    PolyesterServerError,
    is_not_found,
)
from polyester.gen.transfer.v1 import internal_transfer_pb2 as it_pb2
from polyester.models import InternalTransferLeg
from tests.hardening_support import HttpScript, MockHttpServer, ParsedRequest
from tests.unit.test_internal_transfer_abandon import _CREDS, _GET_PATH, _client, _ok

_REQUEST_ID = "92640625967207661803151833376978068587"
_HASH = bytes(range(32))


def _refused(
    request_id: str = "", request_hash: bytes = b""
) -> it_pb2.GetInternalTransferBatchResponse:
    return it_pb2.GetInternalTransferBatchResponse(
        request_id=request_id,
        status=it_pb2.BATCH_REFUSED,
        legs=[
            it_pb2.InternalTransferBatchLegResult(
                leg_index=0,
                status=it_pb2.LEG_NOT_MOVED,
                asset_id=1,
                error_code=it_pb2.ERROR_CODE_INSUFFICIENT_FUNDS,
                error_message="insufficient funds",
            )
        ],
        request_hash=request_hash,
    )


def _permission_denied(err: BaseException) -> bool:
    return isinstance(err, PolyesterAuthError) and err.code == "ERROR_CODE_PERMISSION_DENIED"


def _error(connect_code: str, code: int, status: int):
    value = base64.b64encode(it_pb2.ErrorDetail(code=code).SerializeToString()).decode()
    body = {
        "code": connect_code,
        "message": it_pb2.ErrorCode.Name(code),
        "details": [{"type": "transfer.v1.ErrorDetail", "value": value}],
    }
    return lambda _req: HttpScript.json(status, body)


async def test_a_batch_refused_before_its_request_id_reads_by_key_with_none() -> None:
    async with _client(_ok(_refused(request_hash=_HASH))) as (client, requests):
        batch = await client.internal_transfers.get_batch_by_key(idempotency_key="rebalance-42")

    assert [req.path for req in requests] == [_GET_PATH]
    assert (batch.status, batch.request_id, batch.request_hash) == ("refused", "", _HASH)
    (leg,) = batch.legs
    assert (leg.status, leg.error_code) == ("not_moved", "insufficient_funds")


async def test_a_batch_refused_after_its_request_id_keeps_it_on_either_read() -> None:
    async with _client(_ok(_refused(_REQUEST_ID, _HASH))) as (client, _):
        by_key = await client.internal_transfers.get_batch_by_key(idempotency_key="rebalance-42")
    async with _client(_ok(_refused(_REQUEST_ID))) as (client, _):
        by_id = await client.internal_transfers.get_batch(request_id=_REQUEST_ID)

    assert (by_key.status, by_key.request_id) == ("refused", _REQUEST_ID)
    assert (by_id.status, by_id.request_id) == ("refused", _REQUEST_ID)


@pytest.mark.parametrize(
    ("code", "label"),
    [
        (it_pb2.ERROR_CODE_FUNDS_LOCK_CONFLICT, "funds_lock_conflict"),
        (it_pb2.ERROR_CODE_INSUFFICIENT_FUNDS, "insufficient_funds"),
    ],
)
@pytest.mark.parametrize("call", ["create", "by_id", "by_key", "abandon"])
async def test_a_refused_batch_is_final_whatever_its_reason(call: str, code, label: str) -> None:
    """As a call's error either code can leave the outcome unknown; as a refused
    leg's reason it is only that, and the call returns the refusal."""
    legs = [
        it_pb2.InternalTransferBatchLegResult(
            leg_index=0, status=it_pb2.LEG_NOT_MOVED, asset_id=1, error_code=code
        )
    ]
    fields = {"request_id": _REQUEST_ID, "status": it_pb2.BATCH_REFUSED, "legs": legs}
    answer: Message
    if call == "create":
        answer = it_pb2.BatchCreateInternalTransfersResponse(**fields)
    elif call == "abandon":
        answer = it_pb2.AbandonInternalTransferBatchResponse(**fields)
    else:
        answer = it_pb2.GetInternalTransferBatchResponse(**fields, request_hash=_HASH)
    async with _client(_ok(answer)) as (client, _):
        transfers = client.internal_transfers
        if call == "create":
            leg = InternalTransferLeg(
                asset_id=1, quantity="1", destination_smart_account_address="0x" + "2" * 40
            )
            batch = await transfers.batch_create(legs=[leg], idempotency_key="k")
        elif call == "by_id":
            batch = await transfers.get_batch(request_id=_REQUEST_ID)
        elif call == "by_key":
            batch = await transfers.get_batch_by_key(idempotency_key="k")
        else:
            batch = await transfers.abandon_batch(idempotency_key="k")
    assert batch.status == "refused"
    assert [(leg.status, leg.error_code) for leg in batch.legs] == [("not_moved", label)]


@pytest.mark.parametrize(
    ("read", "answer", "check"),
    [
        pytest.param(
            "key",
            _error("permission_denied", it_pb2.ERROR_CODE_PERMISSION_DENIED, 403),
            _permission_denied,
            id="key-denied",
        ),
        pytest.param(
            "id",
            _error("not_found", it_pb2.ERROR_CODE_NOT_FOUND, 404),
            is_not_found,
            id="id-not-found",
        ),
    ],
)
async def test_a_source_that_cannot_be_read_answers_by_selector(read, answer, check) -> None:
    async with _client(answer) as (client, _):
        with pytest.raises(PolyesterError) as caught:
            if read == "key":
                await client.internal_transfers.get_batch_by_key(idempotency_key="rebalance-42")
            else:
                await client.internal_transfers.get_batch(request_id=_REQUEST_ID)
    assert check(caught.value)


_UNAVAILABLE = _error("unavailable", it_pb2.ERROR_CODE_SERVICE_UNAVAILABLE, 503)


@pytest.mark.parametrize("read", ["key", "id"])
async def test_an_unavailable_read_is_retried_with_the_same_selector(read, retry_clock) -> None:
    answers = iter([_UNAVAILABLE, _UNAVAILABLE])

    def answer(req: ParsedRequest) -> HttpScript:
        reply = _refused(_REQUEST_ID, _HASH if read == "key" else b"")
        return next(answers, _ok(reply))(req)

    async with _client(answer) as (client, requests):
        if read == "key":
            batch = await client.internal_transfers.get_batch_by_key(idempotency_key="k-42")
        else:
            batch = await client.internal_transfers.get_batch(request_id=_REQUEST_ID)

    assert (batch.status, batch.request_id) == ("refused", _REQUEST_ID)
    sent = [it_pb2.GetInternalTransferBatchRequest.FromString(req.body) for req in requests]
    assert len(sent) == 3
    assert all(req == sent[0] for req in sent)
    assert len(retry_clock.waits) == 2


@pytest.mark.parametrize("read", ["key", "id"])
async def test_a_read_unavailable_past_the_budget_raises(read, retry_clock) -> None:
    async with _client(_UNAVAILABLE) as (client, requests):
        with pytest.raises(PolyesterServerError):
            if read == "key":
                await client.internal_transfers.get_batch_by_key(idempotency_key="k-42")
            else:
                await client.internal_transfers.get_batch(request_id=_REQUEST_ID)
    assert len(requests) > 1
    assert retry_clock.now <= 2.0


async def test_sync_get_batch_by_key_reads_a_refusal_without_a_request_id() -> None:
    replies: list[Message] = [_refused(request_hash=_HASH)]

    async def handler(req: ParsedRequest) -> HttpScript:
        return _ok(replies[0])(req)

    http = await MockHttpServer.spawn(handler)

    def run():
        client = Polyester(
            api_url=http.base_url,
            api_key_id=_CREDS.key_id,
            api_private_key=_CREDS.private_key,
            hydrate_catalogs=False,
        )
        try:
            return client.internal_transfers.get_batch_by_key(idempotency_key="rebalance-42")
        finally:
            client.close()

    try:
        batch = await asyncio.to_thread(run)
    finally:
        await http.aclose()
    assert (batch.status, batch.request_id) == ("refused", "")
