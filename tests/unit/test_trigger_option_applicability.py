"""Trigger options must be represented on the wire or refused before transport."""

import pytest

from polyester.errors import PolyesterValidationError
from polyester.gen.triggers.v1 import triggers_pb2
from tests.unit.test_request_builder_regressions import capture_transport, triggers

TYPES = ["stop_loss", "take_profit", "trailing_stop", "twap", "ladder"]
# A POV takes no execution options at all: it is in the option matrix only.
MATRIX_TYPES = [*TYPES, "pov"]
# option, value, supported types, wire field (relative to the strategy)
OPTIONS = [
    ("trailing_distance_ticks", 5, ["trailing_stop"], "trailing_distance_ticks"),
    ("trailing_distance_bps", 50, ["trailing_stop"], "trailing_distance_bps"),
    ("activation_price", "90", ["trailing_stop"], "activation_price_ticks"),
    ("twap_duration_ms", 60000, ["twap"], "duration_ms"),
    ("twap_slice_interval_ms", 10000, ["twap"], "slice_interval_ms"),
    ("ladder_price_min", "90", ["ladder"], "range.price_min_ticks"),
    ("ladder_price_max", "110", ["ladder"], "range.price_max_ticks"),
    ("ladder_levels", 4, ["ladder"], "range.levels"),
    ("ladder_distribution", "linear_increasing", ["ladder"], "size_distribution"),
    ("ladder_ratio_bps", 20_000, ["ladder"], "ratio_bps"),
    ("ladder_weights_bps", [1000, 2000, 3000, 4000], ["ladder"], "weights_bps"),
    ("ladder_prices", ["90", "95", "100", "110"], ["ladder"], "custom_prices.price_ticks"),
    ("pov_participation_rate_bps", 2500, ["pov"], "participation_rate_bps"),
    ("pov_duration_ms", 600_000, ["pov"], "duration_ms"),
    ("trigger_price", "100", ["stop_loss", "take_profit"], "trigger_price_ticks"),
    (
        "trigger_price_source",
        "index",
        ["stop_loss", "take_profit", "trailing_stop"],
        "trigger_price_source",
    ),
]


def base_options(kind):
    kwargs = dict(symbol="BTC-USDT", trigger_type=kind, side="sell", qty="0.01")
    if kind in ("stop_loss", "take_profit"):
        kwargs["trigger_price"] = "100"
    elif kind == "trailing_stop":
        kwargs["trailing_distance_bps"] = 50
    elif kind == "twap":
        kwargs.update(twap_duration_ms=60000, twap_slice_interval_ms=10000)
    elif kind == "pov":
        kwargs.update(limit_price="90", pov_participation_rate_bps=1000, pov_duration_ms=60_000)
    else:
        kwargs.update(
            ladder_price_min="90",
            ladder_price_max="110",
            ladder_levels=4,
            ladder_distribution="even",
        )
    return kwargs


@pytest.mark.parametrize("kind", MATRIX_TYPES)
@pytest.mark.parametrize("option,value,allowed,wire", OPTIONS)
async def test_trigger_type_option_matrix(kind, option, value, allowed, wire):
    kwargs = base_options(kind)
    if option == "trailing_distance_ticks":
        kwargs.pop("trailing_distance_bps", None)
    kwargs[option] = value
    if kind == "ladder":
        # A ratio goes with an exponential ladder, weights with a custom one,
        # and prices replace the range.
        if option == "ladder_ratio_bps":
            kwargs["ladder_distribution"] = "exponential"
        elif option == "ladder_weights_bps":
            kwargs["ladder_distribution"] = "custom"
        elif option == "ladder_prices":
            for name in ("ladder_price_min", "ladder_price_max", "ladder_levels"):
                kwargs.pop(name)
    async with capture_transport() as (transport, requests):
        if kind not in allowed:
            with pytest.raises(PolyesterValidationError, match=option) as error:
                await triggers(transport).create(**kwargs)
            assert len(requests) == 0
            if option in ("trailing_distance_ticks", "trailing_distance_bps", "activation_price"):
                assert "applies only to trailing_stop" in str(error.value)
            if option.startswith("pov_"):
                assert str(error.value) == f"{option} applies only to pov"
        else:
            await triggers(transport).create(**kwargs)
            assert len(requests) == 1
            request = triggers_pb2.CreateTriggerRequest.FromString(requests[0].body)
            assert request.trigger.WhichOneof("strategy") == kind
            strategy = getattr(request.trigger, kind)
            expected = value
            if option == "ladder_prices":
                expected = [int(price) * 10**9 for price in value]
            elif option == "ladder_distribution":
                expected = triggers_pb2.LINEAR_INCREASING
            elif "price" in option and option != "trigger_price_source":
                expected = int(value) * 10**9
            elif option == "trigger_price_source":
                expected = 2  # INDEX_PRICE
            for name in wire.split("."):
                strategy = getattr(strategy, name)
            if option in ("ladder_prices", "ladder_weights_bps"):
                strategy = list(strategy)
            assert strategy == expected


@pytest.mark.parametrize("kind", ["stop_loss", "take_profit", "twap", "ladder"])
@pytest.mark.parametrize("option", ["max_slippage_ticks", "max_slippage_bps"])
@pytest.mark.parametrize("order_type", ["market", "limit"])
async def test_slippage_execution_applicability(kind, option, order_type):
    kwargs = base_options(kind)
    kwargs.update(order_type=order_type, **{option: 5})
    if order_type == "limit" and kind != "ladder":
        kwargs["limit_price"] = "100"
    async with capture_transport() as (transport, requests):
        if kind == "ladder" or order_type == "limit":
            # A ladder refuses a market order type first.
            ladder_market = kind == "ladder" and order_type == "market"
            match = "does not apply to a ladder" if ladder_market else option
            with pytest.raises(PolyesterValidationError, match=match):
                await triggers(transport).create(**kwargs)
            assert len(requests) == 0
        else:
            await triggers(transport).create(**kwargs)
            assert len(requests) == 1
            strategy = getattr(
                triggers_pb2.CreateTriggerRequest.FromString(requests[0].body).trigger, kind
            )
            child = strategy.market_ioc if kind == "twap" else strategy.child.market_ioc
            assert child.WhichOneof("max_slippage") == option
            assert getattr(child, option) == 5


@pytest.mark.parametrize(
    "kind,fields,option",
    [
        (kind, fields, option)
        for kind in TYPES
        for fields, option in [
            ({"post_only": True}, "post_only"),
            ({"limit_price": "100"}, "limit_price"),
            ({"tif": "fok"}, "tif"),
        ]
        if kind != "ladder" or option != "post_only"
    ],
)
async def test_unsupported_execution_options(kind, fields, option):
    kwargs = base_options(kind)
    kwargs.update(fields)
    async with capture_transport() as (transport, requests):
        with pytest.raises(PolyesterValidationError, match=option):
            await triggers(transport).create(**kwargs)
        assert len(requests) == 0


@pytest.mark.parametrize("kind", ["stop_loss", "take_profit", "twap", "ladder"])
async def test_limit_price_and_post_only_controls(kind):
    kwargs = base_options(kind)
    kwargs["order_type"] = "limit"
    if kind != "ladder":
        kwargs["limit_price"] = "100"
    if kind != "twap":
        kwargs["post_only"] = True
    async with capture_transport() as (transport, requests):
        await triggers(transport).create(**kwargs)
        assert len(requests) == 1
        strategy = getattr(
            triggers_pb2.CreateTriggerRequest.FromString(requests[0].body).trigger, kind
        )
        child = (
            strategy
            if kind == "ladder"
            else (strategy.limit_gtc if kind == "twap" else strategy.child.limit_gtc)
        )
        if kind != "ladder":
            assert child.price_ticks == 100 * 10**9
        if kind != "twap":
            assert child.post_only


@pytest.mark.parametrize("kind", ["stop_loss", "trailing_stop"])
# None is no tif: gtc for a limit child, IOC for a market child or trailing stop.
@pytest.mark.parametrize("tif", ["", 1, False])
async def test_invalid_tif_uses_validation_error_before_transport(kind, tif):
    kwargs = base_options(kind)
    kwargs["tif"] = tif
    async with capture_transport() as (transport, requests):
        with pytest.raises(PolyesterValidationError, match="tif"):
            await triggers(transport).create(**kwargs)
        assert len(requests) == 0


@pytest.mark.parametrize(
    "side,order_type", [("sell", "limit"), ("buy", "limit"), ("buy", "market")]
)
async def test_trailing_stop_side_execution_and_buy_maximum(side, order_type):
    kwargs = base_options("trailing_stop")
    kwargs.update(side=side, order_type=order_type)
    if side == "buy":
        kwargs["limit_price"] = "100"
    async with capture_transport() as (transport, requests):
        if side == "sell":
            with pytest.raises(PolyesterValidationError, match="order_type=limit"):
                await triggers(transport).create(**kwargs)
            assert len(requests) == 0
        else:
            await triggers(transport).create(**kwargs)
            assert len(requests) == 1
            intent = triggers_pb2.CreateTriggerRequest.FromString(requests[0].body).trigger
            assert intent.WhichOneof("strategy") == "trailing_stop"
            assert intent.trailing_stop.limit_price_ticks == 100 * 10**9


@pytest.mark.parametrize("option", ["max_slippage_ticks", "max_slippage_bps"])
async def test_trailing_stop_slippage_controls(option):
    kwargs = base_options("trailing_stop")
    kwargs[option] = 5
    async with capture_transport() as (transport, requests):
        await triggers(transport).create(**kwargs)
        assert len(requests) == 1
        trailing = triggers_pb2.CreateTriggerRequest.FromString(
            requests[0].body
        ).trigger.trailing_stop
        assert trailing.WhichOneof("max_slippage") == option
        assert getattr(trailing, option) == 5


@pytest.mark.parametrize("kind", ["stop_loss", "take_profit"])
@pytest.mark.parametrize("tif", ["ioc", "fok"])
async def test_limit_stop_time_in_force_controls(kind, tif):
    kwargs = base_options(kind)
    kwargs.update(order_type="limit", limit_price="100", tif=tif)
    async with capture_transport() as (transport, requests):
        await triggers(transport).create(**kwargs)
        assert len(requests) == 1
        intent = triggers_pb2.CreateTriggerRequest.FromString(requests[0].body).trigger
        assert intent.WhichOneof("strategy") == kind
        child = getattr(intent, kind).child
        assert child.WhichOneof("execution") == f"limit_{tif}"
        assert getattr(child, f"limit_{tif}").price_ticks == 100 * 10**9
