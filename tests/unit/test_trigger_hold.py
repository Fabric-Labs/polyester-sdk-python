"""What a live trigger holds of the trading balance, why its latest fire was
refused, and the cancel reason of an order the margin guard canceled."""

from __future__ import annotations

from decimal import Decimal

import pytest

from polyester.codecs.decode.orders import order_from_proto
from polyester.codecs.decode.triggers import trigger_event_from_proto, trigger_from_proto
from polyester.gen.orders.v1 import orders_read_pb2
from polyester.gen.polyester.type.v1 import u128_pb2
from polyester.gen.triggers.v1 import triggers_pb2


def test_a_live_trigger_reads_its_hold_exactly() -> None:
    trigger = trigger_from_proto(
        triggers_pb2.Trigger(
            trigger_id=5,
            status=triggers_pb2.STATUS_RUNNING,
            hold=triggers_pb2.TriggerHold(
                asset_id=7, amount=u128_pb2.U128(hi=9, lo=12_390_706_187_967_438_848)
            ),
        )
    )
    assert trigger.hold is not None
    assert trigger.hold.asset_id == trigger.hold.amount.asset_id == 7
    assert trigger.hold.amount.scaled == (9 << 64) + 12_390_706_187_967_438_848
    assert trigger.hold.amount.as_decimal() == Decimal("178.411402851353403392")


@pytest.mark.parametrize("amount", [u128_pb2.U128(), None])
def test_a_zero_hold_is_reported(amount: u128_pb2.U128 | None) -> None:
    trigger = trigger_from_proto(
        triggers_pb2.Trigger(trigger_id=5, hold=triggers_pb2.TriggerHold(asset_id=7, amount=amount))
    )
    assert trigger.hold is not None and trigger.hold.amount.scaled == 0


def test_no_hold_is_not_a_zero_one() -> None:
    ended = trigger_from_proto(
        triggers_pb2.Trigger(trigger_id=5, status=triggers_pb2.STATUS_COMPLETED)
    )
    assert ended.hold is None and ended.fire_refusal_reason == ""


@pytest.mark.parametrize(
    ("reason", "label"),
    [
        (
            triggers_pb2.TRIGGER_FAILURE_REASON_EXIT_PRICE_OUT_OF_BOUNDS,
            "exit_price_out_of_bounds",
        ),
        (
            triggers_pb2.TRIGGER_FAILURE_REASON_EXIT_MARGIN_INSUFFICIENT,
            "exit_margin_insufficient",
        ),
    ],
)
def test_a_waiting_exit_names_why_and_stays_live(
    reason: triggers_pb2.TriggerFailureReason, label: str
) -> None:
    trigger = trigger_from_proto(
        triggers_pb2.Trigger(
            trigger_id=5, status=triggers_pb2.STATUS_ARMED, fire_refusal_reason=reason
        )
    )
    assert (trigger.status, trigger.fire_refusal_reason) == ("armed", label)
    assert trigger.failure_reason == ""
    event = trigger_event_from_proto(
        triggers_pb2.TriggerEvent(
            trigger_id=5, event_type=triggers_pb2.EVENT_FIRE_REFUSED, fire_refusal_reason=reason
        )
    )
    assert event.fire_refusal_reason == label and event.failure_reason == ""


def test_an_order_the_margin_guard_canceled_says_so() -> None:
    order = order_from_proto(
        orders_read_pb2.Order(
            order_id=7, symbol_id=1, cancel_reason=orders_read_pb2.CANCEL_REASON_MARGIN_GUARD
        )
    )
    assert order.cancel_reason == "margin_guard"
