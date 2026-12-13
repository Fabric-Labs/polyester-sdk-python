"""ERROR_CODE_CELL_BOOK_FULL (338): an order that cannot rest because the
market's order book holds its maximum number of resting orders. The generated
orders.v1 and triggers.v1 do not name it, or TRIGGER_FAILURE_REASON_CELL_BOOK_FULL
(322), yet, so the SDK names both by number. Answered unavailable (REST 503)
it is a refusal that changed nothing, to retry with backoff, as
PAIR_BACKLOGGED is."""

from __future__ import annotations

from typing import Any

import pytest
from connectrpc.code import Code
from connectrpc.errors import ConnectError

from polyester import AsyncPolyester
from polyester._contract_codes import has_future_code, is_contract_rest_code
from polyester._unpublished import json_with_enum_numbers
from polyester._wire import map_connect_error
from polyester.codecs.decode.orders import reject_reason_label
from polyester.codecs.decode.triggers import trigger_event_from_proto, trigger_from_proto
from polyester.codecs.proto_helpers import (
    format_uint64_id,
    order_error_code,
    order_error_code_from_name,
)
from polyester.codecs.wire_decode import decode_get_order, decode_trigger_event
from polyester.errors import (
    PolyesterApiError,
    PolyesterError,
    PolyesterServerError,
    is_retryable_error,
    mutation_outcome_unknown,
)
from polyester.gen.orders.v1 import orders_pb2
from polyester.gen.triggers.v1 import triggers_pb2
from polyester.models import OrderId
from tests.hardening_support import HttpScript, MockHttpServer, make_test_credentials
from tests.unit.test_typed_codes_are_definite import _answer

NAME = "ERROR_CODE_CELL_BOOK_FULL"
FAILURE = "TRIGGER_FAILURE_REASON_CELL_BOOK_FULL"


def test_the_generated_enums_do_not_name_it_yet() -> None:
    assert 338 not in orders_pb2.ErrorCode.DESCRIPTOR.values_by_number
    assert 322 not in triggers_pb2.TriggerFailureReason.DESCRIPTOR.values_by_number


def test_it_is_named_by_number_and_by_name() -> None:
    assert order_error_code(338) == NAME
    assert order_error_code(9999) == "UNKNOWN_ERROR_CODE(9999)"
    assert order_error_code_from_name("CELL_BOOK_FULL") == NAME
    assert order_error_code_from_name(NAME) == NAME
    assert reject_reason_label(338) == "cell_book_full"
    assert is_contract_rest_code("CELL_BOOK_FULL")


def test_answered_unavailable_it_is_a_retryable_refusal() -> None:
    detail = orders_pb2.ErrorDetail(code=338)  # type: ignore[arg-type]
    assert not has_future_code(detail)
    mapped = map_connect_error(ConnectError(Code.UNAVAILABLE, "book full", details=[detail]))
    assert isinstance(mapped, PolyesterServerError), mapped
    assert mapped.code == NAME
    assert is_retryable_error(mapped)
    assert not mutation_outcome_unknown(mapped)
    other = map_connect_error(ConnectError(Code.FAILED_PRECONDITION, "book full", details=[detail]))
    assert isinstance(other, PolyesterApiError), other
    assert other.code == NAME


async def test_a_rest_503_is_a_retryable_refusal(httpserver) -> None:
    mapped = await _answer(
        httpserver,
        "orders.v1.OrdersService/CreateOrder",
        503,
        {"code": "CELL_BOOK_FULL", "status": 503, "detail": "book full"},
        content_type="application/problem+json",
    )
    assert isinstance(mapped, PolyesterServerError), mapped
    assert mapped.code == NAME
    assert is_retryable_error(mapped)
    assert not mutation_outcome_unknown(mapped)


def test_a_trigger_failure_reason_reads_cell_book_full() -> None:
    trigger = trigger_from_proto(triggers_pb2.Trigger(trigger_id=1, failure_reason=322))  # type: ignore[arg-type]
    assert trigger.failure_reason == "cell_book_full"
    event = trigger_event_from_proto(
        triggers_pb2.TriggerEvent(
            trigger_id=1,
            event_type=triggers_pb2.EVENT_FAILED,
            failure_reason=322,  # type: ignore[arg-type]
        )
    )
    assert event.failure_reason == "cell_book_full"


def test_a_fire_refused_for_a_full_book_reads_cell_book_full() -> None:
    event = trigger_event_from_proto(
        triggers_pb2.TriggerEvent(
            trigger_id=1,
            event_type=triggers_pb2.EVENT_FIRE_REFUSED,
            fire_refusal_reason=322,  # type: ignore[arg-type]
        )
    )
    assert event.fire_refusal_reason == "cell_book_full"


def test_json_names_in_enum_fields_are_spliced_as_numbers() -> None:
    body = (
        '{ "order" : {"rejectReason":"ERROR_CODE_CELL_BOOK_FULL", "clientOrderId":'
        '"ERROR_CODE_CELL_BOOK_FULL","big":12345678901234567890,"note":"caf\u00e9 \\"q\\""},'
        '"events":[{"failureReason" :"TRIGGER_FAILURE_REASON_CELL_BOOK_FULL",'
        '"fireRefusalReason":"TRIGGER_FAILURE_REASON_CELL_BOOK_FULL","rejectReason":'
        '"ERROR_CODE_MIN_QTY","nested":{"reject_reason":"ERROR_CODE_CELL_BOOK_FULL"}}]}'
    )
    want = (
        '{ "order" : {"rejectReason":338, "clientOrderId":'
        '"ERROR_CODE_CELL_BOOK_FULL","big":12345678901234567890,"note":"caf\u00e9 \\"q\\""},'
        '"events":[{"failureReason" :322,'
        '"fireRefusalReason":322,"rejectReason":'
        '"ERROR_CODE_MIN_QTY","nested":{"reject_reason":338}}]}'
    )
    assert json_with_enum_numbers(body.encode()) == want.encode()
    # Every other byte is the body's own: trailing data and a repeated field
    # stay for the parse to refuse.
    assert json_with_enum_numbers(b'{"order":{"rejectReason":"' + NAME.encode() + b'"}}{}') == (
        b'{"order":{"rejectReason":338}}{}'
    )
    assert json_with_enum_numbers(
        b'{"order":{"orderId":"41","orderId":"42","rejectReason":"' + NAME.encode() + b'"}}'
    ) == (b'{"order":{"orderId":"41","orderId":"42","rejectReason":338}}')
    for unchanged in (
        # A name in another enum's field, or a key, is left alone.
        b'{"rejectReason":"' + FAILURE.encode() + b'"}',
        b'{"' + NAME.encode() + b'":"x"}',
        b'{"rejectReason":"ERROR_CODE_MIN_QTY"}',
        # A body the walk can't read is parsed as sent.
        b'{"rejectReason":"' + NAME.encode() + b'"',
        b'{"rejectReason":"' + NAME.encode() + b'"]',
        b'{"rejectReason":"' + NAME.encode(),
    ):
        assert json_with_enum_numbers(unchanged) is None, unchanged


ORDER_JSON = {"order": {"orderId": "42", "status": "ORDER_STATUS_REJECTED", "rejectReason": NAME}}
EVENTS_JSON = {
    "events": [
        {"triggerId": "7", "eventType": "EVENT_FAILED", "failureReason": FAILURE},
        {"triggerId": "7", "eventType": "EVENT_FIRE_REFUSED", "fireRefusalReason": FAILURE},
    ]
}


async def test_json_answers_keep_the_names() -> None:
    answers = {"GetOrder": ORDER_JSON, "ListTriggerEvents": EVENTS_JSON}

    def handler(req: Any) -> HttpScript:
        return HttpScript.json(200, answers[req.path.rsplit("/", 1)[-1]])

    http = await MockHttpServer.spawn(handler)
    creds = make_test_credentials()
    client = AsyncPolyester(
        api_url=http.base_url,
        api_key_id=creds.key_id,
        api_private_key=creds.private_key,
        hydrate_catalogs=False,
        wire_format="json",
    )
    try:
        read = await client.orders.get(key=OrderId(format_uint64_id(42)))
        assert read.order is not None
        assert read.order.reject_reason == "cell_book_full"
        events = await client.triggers.list_events(trigger_id=format_uint64_id(7))
        assert [e.failure_reason for e in events.events][0] == "cell_book_full"
        assert events.events[1].fire_refusal_reason == "cell_book_full"
    finally:
        await client.aclose()
        await http.aclose()


@pytest.mark.parametrize(
    "body",
    [
        b'{"order":{"orderId":"41","orderId":"42","status":"ORDER_STATUS_REJECTED",'
        b'"rejectReason":"ERROR_CODE_CELL_BOOK_FULL"}}',
        b'{"order":{"orderId":"42","status":"ORDER_STATUS_REJECTED",'
        b'"rejectReason":"ERROR_CODE_CELL_BOOK_FULL"}}{}',
    ],
    ids=["repeated field", "trailing data"],
)
async def test_json_answers_naming_the_names_stay_strict(body: bytes) -> None:
    http = await MockHttpServer.spawn(lambda _req: HttpScript.json(200, body))
    creds = make_test_credentials()
    client = AsyncPolyester(
        api_url=http.base_url,
        api_key_id=creds.key_id,
        api_private_key=creds.private_key,
        hydrate_catalogs=False,
        wire_format="json",
    )
    try:
        with pytest.raises(PolyesterError):
            await client.orders.get(key=OrderId(format_uint64_id(42)))
    finally:
        await client.aclose()
        await http.aclose()


def test_protojson_dict_decoders_keep_the_names() -> None:
    order = decode_get_order(ORDER_JSON).order
    assert order is not None
    assert order.reject_reason == "cell_book_full"
    assert decode_trigger_event(EVENTS_JSON["events"][0]).failure_reason == "cell_book_full"
    assert decode_trigger_event(EVENTS_JSON["events"][1]).fire_refusal_reason == "cell_book_full"
