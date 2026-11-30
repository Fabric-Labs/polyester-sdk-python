"""``orders.get_modify_result`` reads the outcome of a modification by its
``request_id``.

``GetModifyOrderResult`` answers ``in_flight`` while an accepted modification
has no final answer yet, and ``answered`` with the result ``orders.modify``
would have returned: an applied one with its action and order IDs, or a
rejected one with an empty action and its code. A ``request_id`` that is not 1
to 64 of ``[A-Za-z0-9._:/-]`` is refused before sending. A reply that names
another ``request_id`` is refused.
"""

from __future__ import annotations

import asyncio
from typing import Any

import pytest

from polyester import AsyncPolyester, Polyester
from polyester.codecs.orders import parse_optional_subaccount_id
from polyester.codecs.proto_helpers import format_uint64_id
from polyester.errors import PolyesterResponseContractError, PolyesterValidationError
from polyester.gen.orders.v1 import orders_pb2, orders_read_pb2
from tests.hardening_support import (
    HttpScript,
    MockHttpServer,
    ParsedRequest,
    connect_proto_response,
    make_test_credentials,
)

PATH = "/orders.v1.OrdersReadService/GetModifyOrderResult"


class _Server:
    def __init__(self, reply: orders_read_pb2.GetModifyOrderResultResponse) -> None:
        self.reply = reply
        self.requests: list[orders_read_pb2.GetModifyOrderResultRequest] = []

    async def handler(self, req: ParsedRequest) -> HttpScript:
        if req.path != PATH:
            return HttpScript.not_found()
        self.requests.append(orders_read_pb2.GetModifyOrderResultRequest.FromString(req.body))
        return connect_proto_response(self.reply.SerializeToString())


async def _read(reply: orders_read_pb2.GetModifyOrderResultResponse, **kwargs: Any):
    server = _Server(reply)
    http = await MockHttpServer.spawn(server.handler)
    creds = make_test_credentials()
    client = AsyncPolyester(
        api_url=http.base_url,
        api_key_id=creds.key_id,
        api_private_key=creds.private_key,
        hydrate_catalogs=False,
    )
    try:
        result = await client.orders.get_modify_result(**kwargs)
    finally:
        await client.aclose()
        await http.aclose()
    return result, server.requests


def _reply(
    phase: int,
    result: orders_pb2.ModifyOrderResponse | None = None,
    request_id: str = "mm-quote-7:refresh/42",
):
    reply = orders_read_pb2.GetModifyOrderResultResponse(request_id=request_id, phase=phase)
    if result is not None:
        reply.result.CopyFrom(result)
    return reply


async def test_an_in_flight_modification_has_no_result_yet() -> None:
    result, [request] = await _read(
        _reply(orders_read_pb2.MODIFY_ORDER_RESULT_PHASE_IN_FLIGHT),
        request_id="mm-quote-7:refresh/42",
        sub_account_id="7",
    )
    assert (request.request_id, request.subaccount_id) == (
        "mm-quote-7:refresh/42",
        parse_optional_subaccount_id("7"),
    )
    assert (result.request_id, result.phase, result.result) == (
        "mm-quote-7:refresh/42",
        "in_flight",
        None,
    )


async def test_an_applied_modification_carries_its_result() -> None:
    applied = orders_pb2.ModifyOrderResponse(
        action_taken=orders_pb2.AMENDED,
        old_order_id=11,
        final_order_id=11,
    )
    result, [request] = await _read(
        _reply(orders_read_pb2.MODIFY_ORDER_RESULT_PHASE_ANSWERED, applied),
        request_id="mm-quote-7:refresh/42",
    )
    assert not request.HasField("subaccount_id")
    assert result.phase == "answered"
    assert result.result is not None
    assert (result.result.old_order_id, result.result.final_order_id) == (
        format_uint64_id(11),
        format_uint64_id(11),
    )
    assert result.result.action_taken


async def test_a_rejected_modification_has_its_code_and_no_action() -> None:
    rejected = orders_pb2.ModifyOrderResponse(code="ERROR_CODE_MIN_QTY")
    result, _ = await _read(
        _reply(orders_read_pb2.MODIFY_ORDER_RESULT_PHASE_ANSWERED, rejected),
        request_id="mm-quote-7:refresh/42",
    )
    assert result.result is not None
    assert (result.result.action_taken, result.result.code) == ("", "ERROR_CODE_MIN_QTY")


@pytest.mark.parametrize(
    ("sent", "named"),
    [
        ("MIN_QTY", "ERROR_CODE_MIN_QTY"),
        ("ERROR_CODE_POST_ONLY_CROSS", "ERROR_CODE_POST_ONLY_CROSS"),
        ("SOME_FUTURE_CODE", "SOME_FUTURE_CODE"),
    ],
)
async def test_a_recovered_refusal_is_named_as_every_order_path_names_it(
    sent: str, named: str
) -> None:
    rejected = orders_pb2.ModifyOrderResponse(code=sent)
    result, _ = await _read(
        _reply(orders_read_pb2.MODIFY_ORDER_RESULT_PHASE_ANSWERED, rejected),
        request_id="mm-quote-7:refresh/42",
    )
    assert result.result is not None
    assert result.result.code == named


@pytest.mark.parametrize("request_id", ["", " padded ", "x" * 65, "no spaces", "bad#char", 42])
async def test_a_request_id_outside_the_contract_is_refused_before_sending(
    request_id: Any,
) -> None:
    server = _Server(_reply(orders_read_pb2.MODIFY_ORDER_RESULT_PHASE_IN_FLIGHT))
    http = await MockHttpServer.spawn(server.handler)
    creds = make_test_credentials()
    client = AsyncPolyester(
        api_url=http.base_url,
        api_key_id=creds.key_id,
        api_private_key=creds.private_key,
        hydrate_catalogs=False,
    )
    try:
        with pytest.raises(PolyesterValidationError, match="request_id"):
            await client.orders.get_modify_result(request_id=request_id)
    finally:
        await client.aclose()
        await http.aclose()
    assert server.requests == []


@pytest.mark.parametrize(
    "reply",
    [
        pytest.param(
            _reply(orders_read_pb2.MODIFY_ORDER_RESULT_PHASE_IN_FLIGHT, request_id="other"),
            id="another-request-id",
        ),
        pytest.param(_reply(orders_read_pb2.MODIFY_ORDER_RESULT_PHASE_UNSPECIFIED), id="no-phase"),
        pytest.param(
            _reply(orders_read_pb2.MODIFY_ORDER_RESULT_PHASE_ANSWERED), id="answered-without-result"
        ),
        pytest.param(
            _reply(
                orders_read_pb2.MODIFY_ORDER_RESULT_PHASE_ANSWERED,
                orders_pb2.ModifyOrderResponse(),
            ),
            id="answered-with-neither-action-nor-code",
        ),
    ],
)
async def test_a_malformed_reply_is_refused(
    reply: orders_read_pb2.GetModifyOrderResultResponse,
) -> None:
    with pytest.raises(PolyesterResponseContractError):
        await _read(reply, request_id="mm-quote-7:refresh/42")


async def test_the_sync_client_reads_the_same_result() -> None:
    server = _Server(_reply(orders_read_pb2.MODIFY_ORDER_RESULT_PHASE_IN_FLIGHT))
    http = await MockHttpServer.spawn(server.handler)
    creds = make_test_credentials()

    def call() -> Any:
        with Polyester(
            api_url=http.base_url,
            api_key_id=creds.key_id,
            api_private_key=creds.private_key,
            hydrate_catalogs=False,
        ) as client:
            return client.orders.get_modify_result(request_id="mm-quote-7:refresh/42")

    try:
        result = await asyncio.to_thread(call)
    finally:
        await http.aclose()
    assert result.phase == "in_flight"
    assert len(server.requests) == 1
