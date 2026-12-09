"""Percent-of-volume (POV) triggers: ``triggers.create(trigger_type="pov")``.

A POV is sent as ``TriggerIntent.pov``: its side, limit price, participation
rate and duration, with no execution choice (its slices are always IOC limit
orders at the limit price). What the contract refuses is refused before
sending, in this order and with the code the API answers: the side, the limit
price (``POV_LIMIT_PRICE_REQUIRED``; a malformed one ``BAD_PRICE``), the rate
(``POV_RATE_INVALID``) and the duration (``POV_DURATION_INVALID``). The ranges
are the contract's validation rules.
"""

from __future__ import annotations

from decimal import Decimal
from typing import Any

import pytest
from google.protobuf.json_format import MessageToDict

from polyester.codecs import triggers as codec
from polyester.codecs.refusal_codes import (
    BAD_PRICE,
    FEE_ASSET_NOT_ALLOWED,
    POV_DURATION_INVALID,
    POV_LIMIT_PRICE_REQUIRED,
    POV_RATE_INVALID,
)
from polyester.errors import PolyesterValidationError
from polyester.gen.buf.validate import validate_pb2
from polyester.gen.orders.v1 import orders_pb2
from polyester.gen.triggers.v1 import triggers_pb2
from polyester.types.money import Price
from tests.unit.test_request_builder_regressions import capture_transport, triggers

POV = dict(
    symbol="BTC-USDT",
    symbol_id=1,
    trigger_type="pov",
    side="buy",
    qty="1",
    limit_price="65000",
    pov_participation_rate_bps=1000,
    pov_duration_ms=3_600_000,
    quantity_scale=8,
)


def _pov(**overrides: Any) -> triggers_pb2.CreateTriggerRequest:
    return codec.create_trigger_to_proto(**{**POV, **overrides})


def _refused(**overrides: Any) -> PolyesterValidationError:
    with pytest.raises(PolyesterValidationError) as error:
        _pov(**overrides)
    return error.value


# --- the request ----------------------------------------------------------------


def test_a_pov_is_sent_as_the_contract_example() -> None:
    request = _pov(client_trigger_id="pov-1")
    assert MessageToDict(request) == {
        "trigger": {
            "symbolId": 1,
            "qtyScaled": "100000000",
            "clientTriggerId": "pov-1",
            "pov": {
                "side": "BUY",
                "limitPriceTicks": "65000000000000",
                "participationRateBps": 1000,
                "durationMs": "3600000",
            },
        }
    }


def test_a_pov_without_a_client_trigger_id_gets_one() -> None:
    assert _pov().trigger.client_trigger_id.startswith("trg-")


@pytest.mark.parametrize("trigger_type", ["pov", "POV", "Pov"])
def test_the_type_label_is_pov_in_any_case(trigger_type: str) -> None:
    assert _pov(trigger_type=trigger_type).trigger.WhichOneof("strategy") == "pov"


@pytest.mark.parametrize(("order_type", "tif"), [(None, None), ("limit", "ioc"), ("LIMIT", "IOC")])
def test_a_pov_takes_a_limit_order_type_and_ioc(order_type: str | None, tif: str | None) -> None:
    pov = _pov(order_type=order_type, tif=tif).trigger.pov
    assert (pov.limit_price_ticks, pov.participation_rate_bps) == (65_000 * 10**9, 1000)


def test_fee_asset_self_trade_prevention_and_sub_account_apply_as_for_every_type() -> None:
    request = _pov(
        side="sell", fee_asset="quote", self_trade_prevention_mode="decrement", sub_account_id=9
    )
    assert request.trigger.fee_asset == orders_pb2.QUOTE
    assert request.trigger.self_trade_prevention_mode == orders_pb2.DECREMENT
    assert request.subaccount_id == 9
    assert request.trigger.pov.side == orders_pb2.SELL
    assert _refused(side="sell", fee_asset="base").code == FEE_ASSET_NOT_ALLOWED


def test_a_bound_limit_price_and_a_decimal_are_taken() -> None:
    bound = Price.from_ticks(64_000_500_000_000, symbol="BTC-USDT")
    assert _pov(limit_price=bound).trigger.pov.limit_price_ticks == 64_000_500_000_000
    assert _pov(limit_price=Decimal("0.000000001")).trigger.pov.limit_price_ticks == 1


# --- the contract's ranges ------------------------------------------------------


def _int_rules(name: str, kind: str) -> Any:
    options = triggers_pb2.PovTrigger.DESCRIPTOR.fields_by_name[name].GetOptions()
    return getattr(options.Extensions[validate_pb2.field], kind)


def test_ranges_are_the_contract_published_values() -> None:
    rate = _int_rules("participation_rate_bps", "int32")
    duration = _int_rules("duration_ms", "int64")
    assert (rate.gte, rate.lte) == (
        codec.POV_PARTICIPATION_RATE_BPS_MIN,
        codec.POV_PARTICIPATION_RATE_BPS_MAX,
    )
    assert (duration.gte, duration.lte) == (codec.POV_DURATION_MS_MIN, codec.POV_DURATION_MS_MAX)
    # Published values, so a contract change shows up here too.
    assert (codec.POV_PARTICIPATION_RATE_BPS_MIN, codec.POV_PARTICIPATION_RATE_BPS_MAX) == (
        100,
        5000,
    )
    assert (codec.POV_DURATION_MS_MIN, codec.POV_DURATION_MS_MAX) == (60_000, 86_400_000)


@pytest.mark.parametrize("rate", [100, 5000, 2500])
def test_a_rate_inside_the_range_is_sent(rate: int) -> None:
    assert _pov(pov_participation_rate_bps=rate).trigger.pov.participation_rate_bps == rate


@pytest.mark.parametrize("duration", [60_000, 86_400_000])
def test_a_duration_inside_the_range_is_sent(duration: int) -> None:
    assert _pov(pov_duration_ms=duration).trigger.pov.duration_ms == duration


# --- refusals, each with its code ----------------------------------------------


@pytest.mark.parametrize("rate", [None, 0, 99, 5001, -1, 1000.0, True, "1000", 2**31])
def test_a_rate_missing_or_outside_the_range_is_refused(rate: Any) -> None:
    error = _refused(pov_participation_rate_bps=rate)
    assert "pov_participation_rate_bps" in str(error)
    assert error.code == POV_RATE_INVALID


@pytest.mark.parametrize("duration", [None, 0, 59_999, 86_400_001, 3_600_000.0, False, "60000"])
def test_a_duration_missing_or_outside_the_range_is_refused(duration: Any) -> None:
    error = _refused(pov_duration_ms=duration)
    assert "pov_duration_ms" in str(error)
    assert error.code == POV_DURATION_INVALID


@pytest.mark.parametrize(
    "price", [None, "0", "0.0", Decimal("0"), Decimal("-1"), "-1", " -2.5 ", Price.from_ticks(0)]
)
def test_a_limit_price_missing_or_not_positive_is_refused(price: Any) -> None:
    error = _refused(limit_price=price)
    assert "limit_price" in str(error)
    assert error.code == POV_LIMIT_PRICE_REQUIRED


# Negative is "-" right before an unsigned decimal: "-" alone, or followed by
# whitespace or anything malformed, does not parse.
@pytest.mark.parametrize(
    "price",
    [
        "abc",
        "1.0000000001",
        "-1.0000000001",
        "--1",
        "-",
        "- 1",
        "-\t1",
        "-+1",
        65000.5,
        "1e3",
        "-1e3",
        "\u22121",
    ],
)
def test_a_malformed_limit_price_keeps_the_price_parse_code(price: Any) -> None:
    error = _refused(limit_price=price)
    assert "limit_price" in str(error)
    # A digit past the price scale is off the tick, as for an order's price.
    fine = isinstance(price, str) and price.endswith(".0000000001")
    assert error.code == ("ERROR_CODE_PRICE_TICK_SIZE" if fine else BAD_PRICE)


def test_a_limit_price_bound_to_another_pair_is_refused() -> None:
    error = _refused(limit_price=Price.from_ticks(5, symbol="ETH-USDT"))
    assert error.code == BAD_PRICE


@pytest.mark.parametrize("side", ["hold", ""])
def test_the_side_must_be_buy_or_sell(side: str) -> None:
    error = _refused(side=side)
    assert str(error) == "side must be buy or sell"
    assert error.code == "ERROR_CODE_INVALID_SIDE"


@pytest.mark.parametrize(
    ("overrides", "code"),
    [
        # The side first, then the limit price, the rate and the duration.
        (
            dict(side="hold", limit_price=None, pov_participation_rate_bps=None),
            "ERROR_CODE_INVALID_SIDE",
        ),
        (dict(limit_price=None, pov_participation_rate_bps=1, pov_duration_ms=1), "price"),
        (dict(limit_price="0", pov_participation_rate_bps=1, pov_duration_ms=1), "price"),
        (dict(pov_participation_rate_bps=1, pov_duration_ms=1), POV_RATE_INVALID),
        (dict(pov_duration_ms=1), POV_DURATION_INVALID),
    ],
)
def test_the_checks_run_in_the_contract_order(overrides: dict[str, Any], code: str | None) -> None:
    expected = POV_LIMIT_PRICE_REQUIRED if code == "price" else code
    assert _refused(**overrides).code == expected


def test_a_quantity_is_checked_as_for_every_trigger() -> None:
    assert _refused(qty="0").code == "ERROR_CODE_TRIGGER_QTY_INVALID"


# --- options that do not apply to a pov ---------------------------------------


@pytest.mark.parametrize(
    ("option", "value", "message"),
    [
        ("trigger_price", "100", "trigger_price applies only to stop_loss or take_profit"),
        (
            "trigger_price_source",
            "index",
            "trigger_price_source applies to stop_loss, take_profit and trailing_stop only",
        ),
        ("post_only", True, "post_only applies only to limit GTC stops or ladder"),
        (
            "max_slippage_ticks",
            5,
            "max_slippage_ticks and max_slippage_bps apply only to market children or "
            "trailing_stop",
        ),
        (
            "max_slippage_bps",
            5,
            "max_slippage_ticks and max_slippage_bps apply only to market children or "
            "trailing_stop",
        ),
        ("twap_duration_ms", 60_000, "twap_duration_ms applies only to twap"),
        ("twap_slice_interval_ms", 1_000, "twap_slice_interval_ms applies only to twap"),
        ("ladder_levels", 5, "ladder_levels applies only to ladder"),
        ("ladder_price_min", "1", "ladder_price_min applies only to ladder"),
        ("ladder_distribution", "linear", "ladder_distribution applies only to ladder"),
        ("trailing_distance_bps", 50, "trailing_distance_bps applies only to trailing_stop"),
        ("trailing_distance_ticks", 5, "trailing_distance_ticks applies only to trailing_stop"),
        ("activation_price", "100", "activation_price applies only to trailing_stop"),
    ],
)
def test_an_option_of_another_strategy_is_refused_on_a_pov(
    option: str, value: Any, message: str
) -> None:
    assert str(_refused(**{option: value})) == message


@pytest.mark.parametrize("order_type", ["market", "MARKET", "stop"])
def test_a_pov_refuses_any_order_type_but_limit(order_type: str) -> None:
    assert str(_refused(order_type=order_type)) == (
        f"order_type={order_type!r} does not apply to a pov: a pov places limit IOC orders "
        "only; pass order_type='limit' or leave it out"
    )


@pytest.mark.parametrize("tif", ["gtc", "fok", "GTC"])
def test_a_pov_refuses_any_tif_but_ioc(tif: str) -> None:
    assert str(_refused(tif=tif)) == "tif must be ioc for pov slices"


@pytest.mark.parametrize("tif", ["gtd", "day", 1])
def test_a_tif_no_trigger_takes_is_refused_as_for_every_type(tif: Any) -> None:
    assert str(_refused(tif=tif)) == "tif must be one of 'gtc', 'ioc', or 'fok'"


@pytest.mark.parametrize(
    "trigger_type", ["stop_loss", "take_profit", "trailing_stop", "twap", "ladder"]
)
@pytest.mark.parametrize(
    ("option", "value"), [("pov_participation_rate_bps", 1000), ("pov_duration_ms", 3_600_000)]
)
def test_a_pov_option_on_another_type_is_refused(
    trigger_type: str, option: str, value: int
) -> None:
    with pytest.raises(PolyesterValidationError) as error:
        codec.create_trigger_to_proto(
            symbol="BTC-USDT",
            symbol_id=1,
            trigger_type=trigger_type,
            side="buy",
            qty="1",
            quantity_scale=8,
            **{option: value},
        )
    assert str(error.value) == f"{option} applies only to pov"


# --- the type label elsewhere --------------------------------------------------


def test_the_type_label_maps_to_the_wire_type() -> None:
    assert codec.TRIGGER_TYPE_TO_PROTO["pov"] == "POV"
    assert codec.trigger_type_to_proto("pov") == triggers_pb2.POV
    assert codec.trigger_type_to_proto("POV") == triggers_pb2.POV


@pytest.mark.parametrize("trigger_type", ["oco", "percent_of_volume", "", 6])
def test_an_unknown_type_is_refused_naming_pov(trigger_type: Any) -> None:
    with pytest.raises(PolyesterValidationError) as error:
        codec.trigger_type_to_proto(trigger_type)
    assert str(error.value) == (
        "trigger_type must be stop_loss, take_profit, trailing_stop, twap, ladder, or pov"
    )
    assert str(_refused(trigger_type=trigger_type)) == str(error.value)


def test_cancel_all_takes_pov_among_its_trigger_types() -> None:
    request = codec.cancel_all_triggers_to_proto(trigger_types=["pov", "twap", "POV"])
    assert list(request.trigger_types) == [triggers_pb2.POV, triggers_pb2.TWAP]


# --- through the service ------------------------------------------------------


async def test_triggers_create_sends_a_pov() -> None:
    async with capture_transport() as (transport, requests):
        await triggers(transport).create(
            symbol="BTC-USDT",
            trigger_type="pov",
            side="buy",
            qty="0.5",
            limit_price="65000",
            pov_participation_rate_bps=1000,
            pov_duration_ms=3_600_000,
        )
    assert len(requests) == 1
    intent = triggers_pb2.CreateTriggerRequest.FromString(requests[0].body).trigger
    assert intent.WhichOneof("strategy") == "pov"
    assert (intent.qty_scaled, intent.pov.duration_ms) == (50_000_000, 3_600_000)


async def test_triggers_create_refuses_a_pov_before_sending() -> None:
    async with capture_transport() as (transport, requests):
        with pytest.raises(PolyesterValidationError) as error:
            await triggers(transport).create(
                symbol="BTC-USDT",
                trigger_type="pov",
                side="buy",
                qty="0.5",
                pov_participation_rate_bps=1000,
                pov_duration_ms=3_600_000,
            )
    assert error.value.code == POV_LIMIT_PRICE_REQUIRED
    assert requests == []


async def test_triggers_list_filters_by_pov() -> None:
    async with capture_transport() as (transport, requests):
        await triggers(transport).list(trigger_type="pov")
    assert triggers_pb2.ListTriggersRequest.FromString(requests[0].body).trigger_type == (
        triggers_pb2.POV
    )
