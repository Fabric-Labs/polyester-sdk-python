"""ERROR_CODE_CELL_BOOK_FULL (338): an order that cannot rest because the
market's order book holds its maximum number of resting orders. The generated
orders.v1 and triggers.v1 do not name it, or TRIGGER_FAILURE_REASON_CELL_BOOK_FULL
(322), yet, so the SDK names both by number. Answered unavailable (REST 503)
it is a refusal that changed nothing, to retry with backoff, as
PAIR_BACKLOGGED is."""

from __future__ import annotations

from connectrpc.code import Code
from connectrpc.errors import ConnectError

from polyester._contract_codes import has_future_code, is_contract_rest_code
from polyester._wire import map_connect_error
from polyester.codecs.decode.orders import reject_reason_label
from polyester.codecs.decode.triggers import trigger_event_from_proto, trigger_from_proto
from polyester.codecs.proto_helpers import order_error_code, order_error_code_from_name
from polyester.errors import (
    PolyesterApiError,
    PolyesterServerError,
    is_retryable_error,
    mutation_outcome_unknown,
)
from polyester.gen.orders.v1 import orders_pb2
from polyester.gen.triggers.v1 import triggers_pb2
from tests.unit.test_typed_codes_are_definite import _answer

NAME = "ERROR_CODE_CELL_BOOK_FULL"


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
