"""The 0.94.10 ladder: a range or custom prices, five size distributions, and
the whole-lot split the contract's ``LadderTrigger`` states.

A ladder create takes either ``ladder_price_min``, ``ladder_price_max`` and
``ladder_levels`` (``LadderRange``) or ``ladder_prices`` (``LadderPrices``),
and a required ``ladder_distribution``: ``even``, ``linear_increasing``,
``linear_decreasing``, ``exponential`` (with ``ladder_ratio_bps``) or
``custom`` (with ``ladder_weights_bps``). A contract rule's refusal carries
the server's own violation text, a handler check its path and rule. The
triggers service previews the split in whole step lots before sending and
refuses a total off the step and a level under the market's minimums.
"""

from __future__ import annotations

from typing import Any
from unittest.mock import MagicMock, patch

import pytest
from google.protobuf import json_format

from polyester.catalogs import CatalogManager
from polyester.codecs.ladders import check_ladder_lots, ladder_lots, ladder_weights
from polyester.codecs.triggers import create_trigger_to_proto
from polyester.errors import LadderLevelRefusal, PolyesterValidationError
from polyester.gen.triggers.v1 import triggers_pb2
from polyester.pure import polyester as pure
from polyester.services.triggers import AsyncTriggersService
from tests.unit.support import CaptureUnary

_BASE: dict[str, Any] = dict(
    symbol="BTC-USDT",
    symbol_id=1,
    trigger_type="ladder",
    side="buy",
    qty="1",
    quantity_scale=8,
)
_RANGE: dict[str, Any] = dict(ladder_price_min="100", ladder_price_max="102", ladder_levels=3)


def _ladder(**kwargs: Any) -> triggers_pb2.CreateTriggerRequest:
    return create_trigger_to_proto(**{**_BASE, **kwargs})


def _sent(**kwargs: Any) -> dict[str, Any]:
    return json_format.MessageToDict(_ladder(**kwargs).trigger.ladder)


def _refusal(**kwargs: Any) -> PolyesterValidationError:
    with pytest.raises(PolyesterValidationError) as refused:
        _ladder(**kwargs)
    return refused.value


def _violation(error: PolyesterValidationError) -> tuple[str, str, str]:
    (violation,) = error.violations
    return violation.field_path, violation.rule_id, violation.message


# --- encoding ------------------------------------------------------------------


def test_a_range_ladder_is_sent_as_ladder_range() -> None:
    assert _sent(**_RANGE, ladder_distribution="even", post_only=True) == {
        "side": "BUY",
        "postOnly": True,
        "range": {"priceMinTicks": "100000000000", "priceMaxTicks": "102000000000", "levels": 3},
        "sizeDistribution": "EVEN",
    }


def test_custom_prices_are_sent_as_ladder_prices() -> None:
    assert _sent(
        ladder_prices=["100", "100.5", "102"],
        ladder_distribution="custom",
        ladder_weights_bps=[5000, 3000, 2000],
    ) == {
        "side": "BUY",
        "customPrices": {"priceTicks": ["100000000000", "100500000000", "102000000000"]},
        "sizeDistribution": "CUSTOM",
        "weightsBps": [5000, 3000, 2000],
    }


@pytest.mark.parametrize(
    ("label", "wire"),
    [
        ("even", triggers_pb2.EVEN),
        ("linear_increasing", triggers_pb2.LINEAR_INCREASING),
        ("LINEAR_DECREASING", triggers_pb2.LINEAR_DECREASING),
    ],
)
def test_each_distribution_without_parameters_is_sent(label: str, wire: int) -> None:
    ladder = _ladder(**_RANGE, ladder_distribution=label).trigger.ladder
    assert ladder.size_distribution == wire
    assert not ladder.HasField("ratio_bps") and list(ladder.weights_bps) == []


def test_an_exponential_ladder_sends_its_ratio() -> None:
    ladder = _ladder(**_RANGE, ladder_distribution="exponential", ladder_ratio_bps=20_000)
    assert ladder.trigger.ladder.size_distribution == triggers_pb2.EXPONENTIAL
    assert ladder.trigger.ladder.ratio_bps == 20_000


def test_a_custom_range_ladder_sends_its_weights() -> None:
    ladder = _ladder(
        **_RANGE, ladder_distribution="custom", ladder_weights_bps=(2000, 3000, 5000)
    ).trigger.ladder
    assert ladder.size_distribution == triggers_pb2.CUSTOM
    assert list(ladder.weights_bps) == [2000, 3000, 5000]


# --- request validation's rules -----------------------------------------------


def test_a_range_and_prices_together_are_refused() -> None:
    error = _refusal(**_RANGE, ladder_prices=["100", "101"], ladder_distribution="even")
    assert "ladder_prices" in str(error)


@pytest.mark.parametrize(
    ("count", "rule", "text"),
    [
        (1, "repeated.min_items", "must contain at least 2 item(s)"),
        (101, "repeated.max_items", "must contain no more than 100 item(s)"),
    ],
)
def test_a_price_count_outside_2_to_100_is_refused(count: int, rule: str, text: str) -> None:
    prices = [str(100 + i) for i in range(count)]
    error = _refusal(ladder_prices=prices, ladder_distribution="even")
    assert error.code == "ERROR_CODE_LADDER_LEVELS_INVALID"
    assert _violation(error) == ("trigger.ladder.custom_prices.price_ticks", rule, text)


def test_a_missing_distribution_is_refused_as_required() -> None:
    error = _refusal(**_RANGE)
    assert error.code == "ERROR_CODE_VALIDATION_ERROR"
    assert _violation(error) == (
        "trigger.ladder.size_distribution",
        "required",
        "value is required",
    )


# An undefined distribution breaks the contract's enum.defined_only, which
# request validation answers before the handler's own check.
UNDEFINED = (
    "trigger.ladder.size_distribution",
    "enum.defined_only",
    "value must be one of the defined enum values",
)


@pytest.mark.parametrize("label", ["linear", "geometric", "weighted_favorable", "EVENLY"])
def test_a_distribution_label_the_contract_does_not_name_is_refused(label: str) -> None:
    error = _refusal(**_RANGE, ladder_distribution=label)
    assert error.code == "ERROR_CODE_VALIDATION_ERROR"
    assert "ladder_distribution" in str(error)
    assert _violation(error) == UNDEFINED


def test_the_single_file_builder_names_an_undefined_distribution() -> None:
    market = {"symbol": "BTC-USDT", "symbol_id": 1, "base_quantity_scale": 8}
    with pytest.raises(ValueError) as refused:
        pure.triggers.create(
            market,
            trigger_type="ladder",
            side="buy",
            qty="1",
            **_RANGE,
            ladder_distribution="linear",
        )
    assert refused.value.code == "ERROR_CODE_VALIDATION_ERROR"  # type: ignore[attr-defined]
    (violation,) = refused.value.violations  # type: ignore[attr-defined]
    assert (violation["field_path"], violation["rule_id"], violation["message"]) == UNDEFINED


@pytest.mark.parametrize(
    ("ratio", "rule", "text"),
    [
        (10_000, "uint32.not_in", "must not be in list [10000]"),
        (
            999,
            "uint32.gte_lte",
            "must be greater than or equal to 1000 and less than or equal to 100000",
        ),
        (
            100_001,
            "uint32.gte_lte",
            "must be greater than or equal to 1000 and less than or equal to 100000",
        ),
    ],
)
def test_a_ratio_outside_the_contract_range_is_refused(ratio: int, rule: str, text: str) -> None:
    error = _refusal(**_RANGE, ladder_distribution="exponential", ladder_ratio_bps=ratio)
    assert error.code == "ERROR_CODE_VALIDATION_ERROR"
    assert _violation(error) == ("trigger.ladder.ratio_bps", rule, text)


@pytest.mark.parametrize("weight", [0, 10_001])
def test_a_weight_outside_1_to_10000_is_refused(weight: int) -> None:
    error = _refusal(
        **_RANGE, ladder_distribution="custom", ladder_weights_bps=[5000, weight, 5000]
    )
    assert error.code == "ERROR_CODE_VALIDATION_ERROR"
    assert _violation(error) == (
        "trigger.ladder.weights_bps[1]",
        "uint32.gt_lte",
        "must be greater than 0 and less than or equal to 10000",
    )


# --- the handler's checks -----------------------------------------------------


def test_prices_that_do_not_increase_strictly_are_refused() -> None:
    error = _refusal(ladder_prices=["100", "101", "101"], ladder_distribution="even")
    assert error.code == "ERROR_CODE_TRIGGER_PRICE_INVALID"
    path, rule, _ = _violation(error)
    assert (path, rule) == ("trigger.ladder.custom_prices.price_ticks[2]", "ascending")


@pytest.mark.parametrize(
    ("options", "path", "rule"),
    [
        ({"ladder_distribution": "exponential"}, "trigger.ladder.ratio_bps", "range"),
        (
            {"ladder_distribution": "even", "ladder_ratio_bps": 20_000},
            "trigger.ladder.ratio_bps",
            "unexpected",
        ),
        (
            {"ladder_distribution": "custom", "ladder_weights_bps": [5000, 5000]},
            "trigger.ladder.weights_bps",
            "count",
        ),
        ({"ladder_distribution": "custom"}, "trigger.ladder.weights_bps", "count"),
        (
            {"ladder_distribution": "custom", "ladder_weights_bps": [3000, 3000, 3000]},
            "trigger.ladder.weights_bps",
            "sum",
        ),
        (
            {"ladder_distribution": "even", "ladder_weights_bps": [3000, 3000, 4000]},
            "trigger.ladder.weights_bps",
            "unexpected",
        ),
    ],
)
def test_a_ratio_or_weights_that_do_not_match_the_distribution_are_refused(
    options: dict[str, Any], path: str, rule: str
) -> None:
    error = _refusal(**_RANGE, **options)
    assert error.code == "ERROR_CODE_VALIDATION_ERROR"
    assert _violation(error)[:2] == (path, rule)


# --- the whole-lot split ------------------------------------------------------


def test_eight_lots_over_three_even_levels_are_2_3_3() -> None:
    assert ladder_lots(8, [1, 1, 1]) == [2, 3, 3]


def test_ties_go_to_the_higher_price_first() -> None:
    assert ladder_lots(1, [1, 1, 1]) == [0, 0, 1]
    assert ladder_lots(2, [1, 1, 1]) == [0, 1, 1]


def test_the_largest_remainder_wins_before_a_tie() -> None:
    # 10 lots by 1:2:3 are 1.67, 3.33 and 5: the remainder 0.67 takes the lot.
    assert ladder_lots(10, [1, 2, 3]) == [2, 3, 5]


def test_linear_weights() -> None:
    assert ladder_weights("LINEAR_INCREASING", 4) == [1, 2, 3, 4]
    assert ladder_weights("LINEAR_DECREASING", 4) == [4, 3, 2, 1]
    assert ladder_weights("EVEN", 3) == [1, 1, 1]
    assert ladder_weights("CUSTOM", 3, weights_bps=[5000, 3000, 2000]) == [5000, 3000, 2000]


@pytest.mark.parametrize("ratio", [1000, 15_000, 100_000])
def test_exponential_weights_are_exact_integers(ratio: int) -> None:
    levels = 100
    weights = ladder_weights("EXPONENTIAL", levels, ratio)
    assert weights == [ratio**i * 10_000 ** (levels - 1 - i) for i in range(levels)]
    # Far past a float's precision, yet the shares add up exactly.
    assert sum(ladder_lots(1_000_003, weights)) == 1_000_003


# A pair whose step is 0.0001 BTC, tick 0.01 USDT, minimum 0.0002 BTC and
# 0.01 USDT. A 100 to 102 range of 3 levels prices them 100, 101 and 102.
_PAIR: dict[str, Any] = {
    "symbol": "BTC-USDT",
    "symbol_id": 1,
    "base_quantity_scale": 8,
    "step_size": "0.0001",
    "tick_size": "0.01",
    "min_qty_base": "0.0002",
    "min_notional_quote": "0.01",
}


def _request(qty: str, **kwargs: Any) -> triggers_pb2.CreateTriggerRequest:
    return _ladder(qty=qty, **{**_RANGE, "ladder_distribution": "even", **kwargs})


def test_a_split_every_level_of_which_passes_the_minimums_is_left_alone() -> None:
    check_ladder_lots(_request("0.0008"), _PAIR)


def test_a_total_off_the_step_is_refused() -> None:
    with pytest.raises(PolyesterValidationError) as refused:
        check_ladder_lots(_request("0.00085"), _PAIR)
    assert refused.value.code == "ERROR_CODE_QTY_STEP_SIZE"
    assert not isinstance(refused.value, LadderLevelRefusal)


def test_a_level_under_the_minimum_size_is_refused_by_its_index() -> None:
    # 5 lots over 3 levels are 1, 2 and 2: the first level is 0.0001 BTC.
    with pytest.raises(LadderLevelRefusal) as refused:
        check_ladder_lots(_request("0.0005"), _PAIR)
    assert refused.value.code == "ERROR_CODE_LADDER_LEVEL_REJECTED"
    assert (refused.value.cause_code, refused.value.level_index) == ("ERROR_CODE_MIN_QTY", 0)


def test_a_level_under_the_minimum_notional_is_refused_by_its_index() -> None:
    # 8 lots are 2, 3 and 3: the first level is 0.0002 BTC at 100, 0.02 USDT.
    pair = {**_PAIR, "min_qty_base": "0.0001", "min_notional_quote": "0.025"}
    with pytest.raises(LadderLevelRefusal) as refused:
        check_ladder_lots(_request("0.0008"), pair)
    assert refused.value.code == "ERROR_CODE_LADDER_LEVEL_REJECTED"
    assert (refused.value.cause_code, refused.value.level_index) == ("ERROR_CODE_MIN_NOTIONAL", 0)


def test_a_linear_decreasing_split_names_the_level_it_starves() -> None:
    # 6 lots by 3:2:1 are 3, 2 and 1: the highest price gets one lot.
    with pytest.raises(LadderLevelRefusal) as refused:
        check_ladder_lots(_request("0.0006", ladder_distribution="linear_decreasing"), _PAIR)
    assert (refused.value.cause_code, refused.value.level_index) == ("ERROR_CODE_MIN_QTY", 2)


@pytest.mark.parametrize("missing", ["step_size", "tick_size"])
def test_a_pair_without_a_step_or_tick_is_left_to_the_server(missing: str) -> None:
    pair = {key: value for key, value in _PAIR.items() if key != missing}
    check_ladder_lots(_request("0.00085"), pair)
    check_ladder_lots(_request("0.0005"), pair)


def test_no_pair_is_left_to_the_server() -> None:
    check_ladder_lots(_request("0.0005"), None)


# A pair whose step is 0.000001 USDC, tick 0.00001 USDT and minimum notional 5
# USDT. A sell of 12.499825 over 2 levels weighted 6000 and 4000 puts 4.99993
# USDC on the upper level, under the minimum at 1.00001 and over it at 1.00002.
_STABLE_PAIR: dict[str, Any] = {
    "symbol": "USDC-USDT",
    "symbol_id": 2,
    "base_quantity_scale": 6,
    "step_size": "0.000001",
    "tick_size": "0.00001",
    "min_qty_base": "0.000001",
    "min_notional_quote": "5",
}


def _stable_request(price_min: str, price_max: str) -> triggers_pb2.CreateTriggerRequest:
    return create_trigger_to_proto(
        symbol="USDC-USDT",
        symbol_id=2,
        trigger_type="ladder",
        side="sell",
        qty="12.499825",
        quantity_scale=6,
        ladder_price_min=price_min,
        ladder_price_max=price_max,
        ladder_levels=2,
        ladder_distribution="custom",
        ladder_weights_bps=(6000, 4000),
    )


def test_a_range_whose_upper_bound_is_off_tick_is_left_to_the_server() -> None:
    # The server refuses 1.000015 with ERROR_CODE_PRICE_TICK_SIZE. Rounding it
    # down to 1.00001 would refuse the upper level for a notional it never has.
    check_ladder_lots(_stable_request("1.000000", "1.000015"), _STABLE_PAIR)


def test_a_range_whose_lower_bound_is_off_tick_is_left_to_the_server() -> None:
    check_ladder_lots(_stable_request("1.000005", "1.000020"), _STABLE_PAIR)


def test_an_on_tick_range_whose_upper_level_misses_the_notional_is_refused() -> None:
    with pytest.raises(LadderLevelRefusal) as refused:
        check_ladder_lots(_stable_request("1.000000", "1.000010"), _STABLE_PAIR)
    assert (refused.value.cause_code, refused.value.level_index) == ("ERROR_CODE_MIN_NOTIONAL", 1)


def test_an_on_tick_range_whose_levels_meet_the_notional_is_left_alone() -> None:
    check_ladder_lots(_stable_request("1.000000", "1.000020"), _STABLE_PAIR)


# --- triggers.create ----------------------------------------------------------


def _service() -> AsyncTriggersService:
    catalogs = CatalogManager()
    catalogs.hydrate_spot_config({"pairs": [_PAIR]})
    return AsyncTriggersService(MagicMock(), catalogs, None)


_CREATE: dict[str, Any] = dict(
    symbol="BTC-USDT",
    trigger_type="ladder",
    side="buy",
    ladder_price_min="100",
    ladder_price_max="102",
    ladder_levels=3,
    ladder_distribution="even",
)


@pytest.mark.asyncio
async def test_create_refuses_a_level_under_the_minimum_before_sending() -> None:
    capture = CaptureUnary(triggers_pb2.CreateTriggerResponse(trigger_id=1))
    with (
        patch("polyester.services.triggers.unary_auth_decoded", capture),
        pytest.raises(LadderLevelRefusal) as refused,
    ):
        await _service().create(**_CREATE, qty="0.0005")
    assert capture.calls == 0
    assert (refused.value.cause_code, refused.value.level_index) == ("ERROR_CODE_MIN_QTY", 0)


@pytest.mark.asyncio
async def test_create_refuses_an_undefined_distribution_at_its_field() -> None:
    capture = CaptureUnary(triggers_pb2.CreateTriggerResponse(trigger_id=1))
    with (
        patch("polyester.services.triggers.unary_auth_decoded", capture),
        pytest.raises(PolyesterValidationError) as refused,
    ):
        await _service().create(**{**_CREATE, "ladder_distribution": "linear"}, qty="0.0008")
    assert capture.calls == 0
    assert refused.value.code == "ERROR_CODE_VALIDATION_ERROR"
    assert _violation(refused.value) == UNDEFINED


@pytest.mark.asyncio
async def test_create_sends_a_split_that_passes() -> None:
    capture = CaptureUnary(triggers_pb2.CreateTriggerResponse(trigger_id=1))
    with patch("polyester.services.triggers.unary_auth_decoded", capture):
        await _service().create(**_CREATE, qty="0.0008")
    assert capture.calls == 1
    assert isinstance(capture.request, triggers_pb2.CreateTriggerRequest)
    assert capture.request.trigger.ladder.range.levels == 3
