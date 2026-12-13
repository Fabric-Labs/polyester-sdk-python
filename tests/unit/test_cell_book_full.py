"""ERROR_CODE_CELL_BOOK_FULL (338): an order that cannot rest because the
market's order book holds its maximum number of resting orders. The generated
orders.v1 and triggers.v1 do not name it, or TRIGGER_FAILURE_REASON_CELL_BOOK_FULL
(322), yet, so the SDK names both by number. Answered unavailable (REST 503)
it is a refusal that changed nothing, to retry with backoff, as
PAIR_BACKLOGGED is."""

from __future__ import annotations

import json
from typing import Any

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


def test_json_names_in_enum_fields_become_numbers() -> None:
    body = json.dumps(
        {
            "order": {"rejectReason": NAME, "clientOrderId": NAME},
            "events": [
                {
                    "failureReason": FAILURE,
                    "fireRefusalReason": FAILURE,
                    "rejectReason": "ERROR_CODE_MIN_QTY",
                }
            ],
        }
    ).encode()
    assert json.loads(json_with_enum_numbers(body) or b"") == {
        "order": {"rejectReason": 338, "clientOrderId": NAME},
        "events": [
            {"failureReason": 322, "fireRefusalReason": 322, "rejectReason": "ERROR_CODE_MIN_QTY"}
        ],
    }
    # A name in another enum's field stays; a body naming none is read as sent.
    assert json.loads(
        json_with_enum_numbers(b'{"rejectReason":"' + FAILURE.encode() + b'"}') or b""
    ) == {"rejectReason": FAILURE}
    assert json_with_enum_numbers(b'{"rejectReason":"ERROR_CODE_MIN_QTY"}') is None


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


def test_protojson_dict_decoders_keep_the_names() -> None:
    order = decode_get_order(ORDER_JSON).order
    assert order is not None
    assert order.reject_reason == "cell_book_full"
    assert decode_trigger_event(EVENTS_JSON["events"][0]).failure_reason == "cell_book_full"
    assert decode_trigger_event(EVENTS_JSON["events"][1]).fire_refusal_reason == "cell_book_full"
