"""A TWAP's ``jitter_enabled`` and ``slice_size_variance_bps`` (0 to 2000):
sent as given, refused before sending outside the range with
ERROR_CODE_TWAP_SIZE_VARIANCE_INVALID (343) after the window checks, as the
server's TWAP shape check orders them, and read back from the TWAP's
configuration. TRIGGER_FAILURE_REASON_TWAP_SIZE_VARIANCE_INVALID (329) reads by
its name."""

from __future__ import annotations

from typing import Any

import pytest
from connectrpc.code import Code
from connectrpc.errors import ConnectError
from google.protobuf.json_format import MessageToDict

from polyester._wire import map_connect_error
from polyester.codecs.decode.orders import reject_reason_label
from polyester.codecs.decode.triggers import trigger_event_from_proto, trigger_from_proto
from polyester.codecs.proto_helpers import order_error_code, order_error_code_from_name
from polyester.codecs.triggers import create_trigger_to_proto
from polyester.errors import (
    PolyesterApiError,
    PolyesterValidationError,
    is_retryable_error,
    mutation_outcome_unknown,
)
from polyester.gen.orders.v1 import orders_pb2
from polyester.gen.triggers.v1 import triggers_pb2
from polyester.pure import polyester as pure
from tests.unit import pure_models_support as support
from tests.unit.pure_equivalence import (
    MARKET,
    SYMBOL,
    assert_same,
    pure_outcome,
    sdk_client,
    sdk_outcome,
)

CODE = "ERROR_CODE_TWAP_SIZE_VARIANCE_INVALID"
FAILURE = "TRIGGER_FAILURE_REASON_TWAP_SIZE_VARIANCE_INVALID"
WINDOW = {"twap_duration_ms": 60_000, "twap_slice_interval_ms": 10_000}


def _twap(**options: Any) -> triggers_pb2.TwapTrigger:
    request = create_trigger_to_proto(
        symbol=SYMBOL,
        symbol_id=7,
        trigger_type="twap",
        side="sell",
        qty="0.01",
        quantity_scale=8,
        client_trigger_id="twap-jitter",
        **{**WINDOW, **options},
    )
    return request.trigger.twap


@pytest.mark.parametrize("variance", [0, 1, 1999, 2000])
def test_a_variance_in_range_is_sent(variance: int) -> None:
    twap = _twap(jitter_enabled=True, slice_size_variance_bps=variance)
    assert twap.jitter_enabled is True
    assert twap.slice_size_variance_bps == variance


def test_left_out_both_are_off() -> None:
    twap = _twap()
    assert twap.jitter_enabled is False
    assert twap.slice_size_variance_bps == 0
    assert _twap(jitter_enabled=False).jitter_enabled is False


@pytest.mark.parametrize("variance", [2001, -1, 2**31, True, 1.5, "100"])
def test_a_variance_outside_the_range_is_refused(variance: Any) -> None:
    with pytest.raises(PolyesterValidationError, match="slice_size_variance_bps") as caught:
        _twap(slice_size_variance_bps=variance)
    assert caught.value.code == CODE


def test_the_window_is_refused_before_the_variance() -> None:
    with pytest.raises(PolyesterValidationError) as caught:
        _twap(twap_duration_ms=999, slice_size_variance_bps=2001)
    assert caught.value.code == "ERROR_CODE_TWAP_DURATION_INVALID"
    with pytest.raises(PolyesterValidationError) as caught:
        _twap(twap_slice_interval_ms=99, slice_size_variance_bps=2001)
    assert caught.value.code == "ERROR_CODE_TWAP_INTERVAL_INVALID"


@pytest.mark.parametrize("jitter", [1, 0, "true"])
def test_jitter_enabled_must_be_a_bool(jitter: Any) -> None:
    with pytest.raises(PolyesterValidationError, match="jitter_enabled must be a bool"):
        _twap(jitter_enabled=jitter)


@pytest.mark.parametrize("option", [{"jitter_enabled": False}, {"slice_size_variance_bps": 0}])
def test_another_strategy_refuses_them(option: dict[str, Any]) -> None:
    with pytest.raises(PolyesterValidationError, match="applies only to twap"):
        create_trigger_to_proto(
            symbol=SYMBOL,
            symbol_id=7,
            trigger_type="stop_loss",
            side="sell",
            qty="0.01",
            trigger_price="60000",
            quantity_scale=8,
            client_trigger_id="twap-jitter",
            **option,
        )


@pytest.mark.parametrize(
    "options",
    [
        {"jitter_enabled": True, "slice_size_variance_bps": 0},
        {"jitter_enabled": True, "slice_size_variance_bps": 2000},
        {"slice_size_variance_bps": 2001},
        {"slice_size_variance_bps": -1},
        {"twap_duration_ms": 999, "slice_size_variance_bps": 2001},
    ],
)
async def test_pure_builds_and_refuses_as_the_sdk(options: dict[str, Any]) -> None:
    fields = {**WINDOW, **options}
    async with sdk_client() as client:
        sdk = await sdk_outcome(
            lambda: client.triggers.create(
                symbol=SYMBOL, trigger_type="twap", side="sell", qty="0.01", **fields
            )
        )
    built = pure_outcome(
        lambda: pure.triggers.create(MARKET, trigger_type="twap", side="sell", qty="0.01", **fields)
    )
    assert_same(sdk, built, generated=(("trigger.client_trigger_id", "trg-"),))


def _read(jitter: bool, variance: int) -> triggers_pb2.Trigger:
    return triggers_pb2.Trigger(
        trigger_id=1,
        symbol_id=support.SYMBOL_ID,
        twap=triggers_pb2.TwapTrigger(
            side=orders_pb2.SELL,
            duration_ms=60_000,
            slice_interval_ms=10_000,
            market_ioc=triggers_pb2.TwapMarketIoc(),
            jitter_enabled=jitter,
            slice_size_variance_bps=variance,
        ),
        twap_state=triggers_pb2.TwapDetails(
            twap_duration_ms=60_000, twap_slice_interval_ms=10_000, slice_count=6
        ),
    )


@pytest.mark.parametrize(("jitter", "variance"), [(True, 2000), (True, 0), (False, 750)])
def test_the_configuration_reads_back(jitter: bool, variance: int) -> None:
    sent = _twap(jitter_enabled=jitter, slice_size_variance_bps=variance)
    read = _read(sent.jitter_enabled, sent.slice_size_variance_bps)
    details = trigger_from_proto(read).details
    assert details is not None and details.twap is not None
    assert details.twap.jitter_enabled is jitter
    assert details.twap.slice_size_variance_bps == variance
    models = support.load()["polyester_models"]
    twap = models.trigger(MessageToDict(read), support.SPEC).details.twap
    assert twap.jitter_enabled is jitter
    assert twap.slice_size_variance_bps == variance


def test_a_read_without_them_is_off() -> None:
    read = _read(False, 0)
    read.ClearField("twap")
    details = trigger_from_proto(read).details
    assert details is not None and details.twap is not None
    assert details.twap.jitter_enabled is False
    assert details.twap.slice_size_variance_bps == 0
    twap = (
        support.load()["polyester_models"].trigger(MessageToDict(read), support.SPEC).details.twap
    )
    assert (twap.jitter_enabled, twap.slice_size_variance_bps) == (False, 0)


def test_the_codes_are_named() -> None:
    assert orders_pb2.ErrorCode.Name(343) == CODE
    assert triggers_pb2.TriggerFailureReason.Name(329) == FAILURE
    assert order_error_code(343) == CODE
    assert order_error_code_from_name("TWAP_SIZE_VARIANCE_INVALID") == CODE
    assert reject_reason_label(343) == "twap_size_variance_invalid"


def test_the_server_refusal_is_a_final_refusal() -> None:
    detail = orders_pb2.ErrorDetail(code=343)  # type: ignore[arg-type]
    mapped = map_connect_error(ConnectError(Code.INVALID_ARGUMENT, "variance", details=[detail]))
    assert isinstance(mapped, PolyesterApiError), mapped
    assert mapped.code == CODE
    assert not is_retryable_error(mapped)
    assert not mutation_outcome_unknown(mapped)


def test_a_trigger_failure_reason_reads_its_label() -> None:
    trigger = trigger_from_proto(triggers_pb2.Trigger(trigger_id=1, failure_reason=329))  # type: ignore[arg-type]
    assert trigger.failure_reason == "twap_size_variance_invalid"
    event = trigger_event_from_proto(
        triggers_pb2.TriggerEvent(
            trigger_id=1,
            event_type=triggers_pb2.EVENT_FAILED,
            failure_reason=329,  # type: ignore[arg-type]
        )
    )
    assert event.failure_reason == "twap_size_variance_invalid"
    failed = support.load()["polyester_models"].trigger(
        {"triggerId": "1", "failureReason": FAILURE}, None
    )
    assert failed.failure_reason == "twap_size_variance_invalid"
