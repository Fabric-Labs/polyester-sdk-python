"""An attached exit's order amended or replaced with ``orders.modify`` is a
non-terminal ``exit_modified`` trigger event, and ``list_events`` filters on it."""

from __future__ import annotations

import pytest

from polyester import is_terminal_trigger_event
from polyester.codecs.decode.triggers import (
    trigger_event_from_proto,
    trigger_event_type_from_label,
)
from polyester.errors import PolyesterValidationError
from polyester.gen.triggers.v1 import triggers_pb2


def test_wire_number_matches_the_published_contract() -> None:
    assert triggers_pb2.EVENT_EXIT_MODIFIED == 8


def test_exit_modified_event_reads_its_label_and_is_not_terminal() -> None:
    event = trigger_event_from_proto(
        triggers_pb2.TriggerEvent(
            trigger_id=9,
            event_type=triggers_pb2.EVENT_EXIT_MODIFIED,
            child_seq=1,
            child_order_id=77,
        )
    )
    assert event.event_type == "exit_modified"
    assert event.child_seq == 1
    assert not is_terminal_trigger_event(event.event_type)


@pytest.mark.parametrize("label", ["exit_modified", "EXIT_MODIFIED", " exit_modified "])
def test_list_events_filters_on_exit_modified(label: str) -> None:
    assert trigger_event_type_from_label(label) == triggers_pb2.EVENT_EXIT_MODIFIED


def test_an_unknown_event_type_names_exit_modified_among_the_choices() -> None:
    with pytest.raises(PolyesterValidationError, match="fire_refused, exit_modified"):
        trigger_event_type_from_label("exit_amended")
