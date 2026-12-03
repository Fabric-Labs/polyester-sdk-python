"""A percent-of-volume (POV) trigger reads back as the SDK reads a TWAP.

Its top-level fields project its configuration (``Trigger.pov``): type
``pov``, its side, a limit IOC child at its limit price. Its details are case
``pov``: the configuration's rate and duration with ``Trigger.pov_state``'s
progress, the eligible volume exact (a U128) as ``Order.cum_notional_scaled``
is. ``participation()`` is executed / (executed + eligible).
"""

from __future__ import annotations

from datetime import UTC, datetime
from fractions import Fraction

import pytest
from google.protobuf.json_format import MessageToDict
from google.protobuf.timestamp_pb2 import Timestamp

from polyester.codecs.decode.orders import order_from_proto
from polyester.codecs.decode.triggers import (
    get_trigger_from_proto,
    trigger_event_from_proto,
    trigger_from_proto,
    triggers_list_from_proto,
)
from polyester.codecs.realtime_decode import decode_trigger_bytes
from polyester.codecs.wire_decode import decode_trigger
from polyester.errors import PolyesterResponseContractError
from polyester.gen.orders.v1 import orders_pb2, orders_read_pb2
from polyester.gen.polyester.type.v1 import u128_pb2
from polyester.gen.triggers.v1 import triggers_pb2
from polyester.types.money import Price, Quantity

EXPIRES = Timestamp(seconds=1_764_000_000, nanos=500_000_000)


def _pov_trigger(**state: object) -> triggers_pb2.Trigger:
    trigger = triggers_pb2.Trigger(
        trigger_id=5,
        symbol_id=1,
        qty_scaled=100_000_000,
        status=triggers_pb2.STATUS_RUNNING,
        pov=triggers_pb2.PovTrigger(
            side=orders_pb2.BUY,
            limit_price_ticks=65_000_000_000_000,
            participation_rate_bps=1000,
            duration_ms=3_600_000,
        ),
    )
    if state:
        trigger.pov_state.CopyFrom(triggers_pb2.PovDetails(**state))  # type: ignore[arg-type]
    return trigger


def _decode(message: triggers_pb2.Trigger):
    return trigger_from_proto(message, quantity_scale=8, symbol="BTC-USDT")


def test_the_configuration_projects_onto_the_top_level_fields() -> None:
    trigger = _decode(_pov_trigger())
    assert trigger.trigger_type == "pov"
    assert (trigger.side, trigger.order_type, trigger.time_in_force) == ("buy", "limit", "ioc")
    assert trigger.limit_price == Price.from_ticks(65_000_000_000_000, symbol="BTC-USDT")
    assert trigger.post_only is False
    assert (trigger.max_slippage, trigger.max_slippage_bps) == (None, 0)
    assert (trigger.trigger_price, trigger.trigger_price_source) == (None, "")


def test_the_details_carry_the_configuration_and_the_progress() -> None:
    state = dict(
        executed_qty_scaled=25_000_000,
        eligible_volume_scaled=u128_pb2.U128(hi=1, lo=5),
        slices_placed=7,
        beyond_limit=True,
        expires_at=EXPIRES,
    )
    details = _decode(_pov_trigger(**state)).details
    assert details is not None
    assert details.case == "pov"
    assert (details.stop, details.trailing, details.twap, details.ladder) == (None,) * 4
    pov = details.pov
    assert (pov.pov_participation_rate_bps, pov.pov_duration_ms) == (1000, 3_600_000)
    assert pov.executed_qty == Quantity.from_scaled(
        25_000_000, scale=8, symbol="BTC-USDT", symbol_id=1
    )
    # Exact past 64 bits: hi * 2**64 + lo, a decimal string as cum_notional_scaled.
    assert pov.eligible_volume_scaled == str(2**64 + 5)
    assert (pov.slices_placed, pov.beyond_limit) == (7, True)
    assert pov.expires_at == datetime(2025, 11, 24, 16, 0, 0, 500_000, tzinfo=UTC)


def test_a_pov_without_its_progress_reads_its_configuration_and_zero_progress() -> None:
    details = _decode(_pov_trigger()).details
    assert details is not None and details.case == "pov"
    pov = details.pov
    assert (pov.pov_participation_rate_bps, pov.pov_duration_ms) == (1000, 3_600_000)
    assert (pov.executed_qty, pov.eligible_volume_scaled) == (None, "0")
    assert (pov.slices_placed, pov.beyond_limit, pov.expires_at) == (0, False, None)
    assert details.participation() is None


def test_progress_without_the_configuration_is_still_case_pov() -> None:
    message = triggers_pb2.Trigger(trigger_id=5, symbol_id=1)
    message.pov_state.slices_placed = 2
    trigger = _decode(message)
    assert trigger.trigger_type == ""
    assert trigger.details is not None and trigger.details.case == "pov"
    assert trigger.details.pov.slices_placed == 2
    assert trigger.details.pov.pov_participation_rate_bps == 0


def test_a_negative_executed_quantity_breaks_the_contract() -> None:
    message = _pov_trigger(executed_qty_scaled=-2)
    error = "Trigger.pov_state.executed_qty_scaled: negative quantity -2"
    with pytest.raises(PolyesterResponseContractError, match=f"^{error}$"):
        _decode(message)
    with pytest.raises(PolyesterResponseContractError, match=f"^{error}$"):
        decode_trigger(MessageToDict(message))


@pytest.mark.parametrize(
    ("executed", "eligible", "expected"),
    [
        (1, u128_pb2.U128(lo=3), 0.25),
        (5, None, 1.0),
        (0, u128_pb2.U128(lo=9), 0.0),
        (0, None, None),
        (2**62, u128_pb2.U128(hi=2**40), float(Fraction(2**62, 2**62 + 2**104))),
    ],
)
def test_participation_is_executed_over_executed_and_eligible(
    executed: int, eligible: u128_pb2.U128 | None, expected: float | None
) -> None:
    state: dict[str, object] = {"executed_qty_scaled": executed}
    if eligible is not None:
        state["eligible_volume_scaled"] = eligible
    details = _decode(_pov_trigger(**state)).details
    assert details is not None
    if expected is None:
        assert details.participation() is None
        assert details.pov.participation() is None
    else:
        assert details.participation() == expected
        assert details.pov.participation() == expected


def test_participation_is_none_for_other_details() -> None:
    message = triggers_pb2.Trigger(trigger_id=5, symbol_id=1)
    message.twap_state.executed_qty_scaled = 5
    details = _decode(message).details
    assert details is not None and details.case == "twap"
    assert details.participation() is None


def test_reads_list_get_and_the_stream_decode_it_alike() -> None:
    message = _pov_trigger(executed_qty_scaled=3, slices_placed=1)
    expected = trigger_from_proto(message)
    listed = triggers_list_from_proto(triggers_pb2.ListTriggersResponse(triggers=[message]))
    got = get_trigger_from_proto(triggers_pb2.GetTriggerResponse(trigger=message))
    streamed = decode_trigger_bytes(message.SerializeToString())
    assert listed.triggers[0] == got == streamed == expected
    assert expected.details is not None and expected.details.case == "pov"


# --- labels -----------------------------------------------------------------


def test_a_pov_slice_order_names_its_origin_pov() -> None:
    order = orders_read_pb2.Order(order_id=9, symbol_id=1)
    order.origin.trigger_type = orders_read_pb2.OrderTriggerType.Value("POV")
    assert order_from_proto(order).origin.trigger_type == "pov"


@pytest.mark.parametrize(
    ("field", "name", "label"),
    [
        ("cancel_reason", "TRIGGER_CANCEL_REASON_EXPIRED", "expired"),
        ("cancel_reason", "TRIGGER_CANCEL_REASON_PAIR_DRAIN_POV", "pair_drain_pov"),
        ("failure_reason", "TRIGGER_FAILURE_REASON_POV_RATE_INVALID", "pov_rate_invalid"),
        ("failure_reason", "TRIGGER_FAILURE_REASON_POV_DURATION_INVALID", "pov_duration_invalid"),
    ],
)
def test_pov_cancel_and_failure_reasons_read_as_labels(field: str, name: str, label: str) -> None:
    enum = (
        triggers_pb2.TriggerCancelReason
        if field == "cancel_reason"
        else triggers_pb2.TriggerFailureReason
    )
    message = triggers_pb2.Trigger(trigger_id=5, **{field: enum.Value(name)})
    assert getattr(trigger_from_proto(message), field) == label
    event = triggers_pb2.TriggerEvent(trigger_id=5, **{field: enum.Value(name)})
    assert getattr(trigger_event_from_proto(event), field) == label


def test_a_pov_event_names_its_type_pov() -> None:
    event = triggers_pb2.TriggerEvent(trigger_id=5, trigger_type=triggers_pb2.POV)
    assert trigger_event_from_proto(event).trigger_type == "pov"
