import pytest

from polyester.codecs.triggers import create_trigger_to_proto, modify_trigger_to_proto
from polyester.errors import PolyesterValidationError
from polyester.gen.orders.v1 import orders_pb2
from polyester.gen.triggers.v1 import triggers_pb2
from polyester.types.money import Price


def test_create_trigger_stop_loss_maps_core_fields() -> None:
    proto = create_trigger_to_proto(
        symbol="BTC-USDT",
        symbol_id=1,
        trigger_type="stop_loss",
        trigger_price="50000",
        side="sell",
        qty="0.1",
        quantity_scale=8,
        order_type="limit",
        limit_price="49900",
        tif="gtc",
        client_trigger_id="trg-1",
        post_only=True,
    )
    trigger = proto.trigger
    assert trigger.symbol_id == 1
    assert trigger.WhichOneof("strategy") == "stop_loss"
    stop = trigger.stop_loss
    assert stop.trigger_price_ticks == 50_000_000_000_000
    assert stop.side == orders_pb2.SELL
    assert stop.child.WhichOneof("execution") == "limit_gtc"
    assert stop.child.limit_gtc.price_ticks == 49_900_000_000_000
    assert stop.child.limit_gtc.post_only is True
    assert trigger.client_trigger_id == "trg-1"


def test_create_trigger_rejects_post_only_on_non_gtc_child() -> None:
    with pytest.raises(PolyesterValidationError):
        create_trigger_to_proto(
            symbol="BTC-USDT",
        symbol_id=1,
            trigger_type="stop_loss",
            trigger_price="50000",
            side="sell",
            qty="0.1",
            quantity_scale=8,
            order_type="limit",
            limit_price="49900",
            tif="ioc",
            post_only=True,
        )


def test_create_trigger_stop_loss_market_child() -> None:
    proto = create_trigger_to_proto(
        symbol="BTC-USDT",
        symbol_id=1,
        trigger_type="take_profit",
        trigger_price="60000",
        side="sell",
        qty="0.1",
        quantity_scale=8,
        order_type="market",
    )
    trigger = proto.trigger
    assert trigger.WhichOneof("strategy") == "take_profit"
    assert trigger.take_profit.trigger_price_ticks == 60_000_000_000_000
    assert trigger.take_profit.child.WhichOneof("execution") == "market_ioc"


def test_create_trigger_trailing_stop_maps_strategy_fields() -> None:
    proto = create_trigger_to_proto(
        symbol="BTC-USDT",
        symbol_id=1,
        trigger_type="trailing_stop",
        side="sell",
        qty="0.1",
        quantity_scale=8,
        trailing_distance_ticks=500_000_000,
        activation_price="51000",
        max_slippage_bps=25,
        fee_asset="quote",
        self_trade_prevention_mode="expire_maker",
    )
    trigger = proto.trigger
    assert trigger.WhichOneof("strategy") == "trailing_stop"
    trailing = trigger.trailing_stop
    assert trailing.side == orders_pb2.SELL
    assert trailing.trailing_distance_ticks == 500_000_000
    assert trailing.activation_price_ticks == 51_000_000_000_000
    assert trailing.max_slippage_bps == 25
    assert trigger.fee_asset == orders_pb2.QUOTE
    assert trigger.self_trade_prevention_mode == orders_pb2.EXPIRE_MAKER


def test_create_trigger_twap_maps_window_fields() -> None:
    proto = create_trigger_to_proto(
        symbol="BTC-USDT",
        symbol_id=1,
        trigger_type="twap",
        side="buy",
        qty="1",
        quantity_scale=8,
        twap_duration_ms=60_000,
        twap_slice_interval_ms=5_000,
    )
    trigger = proto.trigger
    assert trigger.WhichOneof("strategy") == "twap"
    twap = trigger.twap
    assert twap.duration_ms == 60_000
    assert twap.slice_interval_ms == 5_000
    assert twap.side == orders_pb2.BUY
    assert twap.WhichOneof("execution") == "market_ioc"


def test_create_trigger_ladder_maps_range_fields() -> None:
    proto = create_trigger_to_proto(
        symbol="BTC-USDT",
        symbol_id=1,
        trigger_type="ladder",
        side="buy",
        qty="1",
        quantity_scale=8,
        ladder_price_min="48000",
        ladder_price_max="52000",
        ladder_levels=5,
        ladder_distribution="linear_decreasing",
    )
    trigger = proto.trigger
    assert trigger.WhichOneof("strategy") == "ladder"
    ladder = trigger.ladder
    assert ladder.WhichOneof("prices") == "range"
    assert ladder.range.price_min_ticks == 48_000_000_000_000
    assert ladder.range.price_max_ticks == 52_000_000_000_000
    assert ladder.range.levels == 5
    assert ladder.side == orders_pb2.BUY
    assert ladder.size_distribution == triggers_pb2.LINEAR_DECREASING


def test_create_trigger_refuses_the_removed_ladder_distributions() -> None:
    """The 0.94.10 contract removed LINEAR, GEOMETRIC and WEIGHTED_FAVORABLE:
    their labels are refused, with no alias to a new distribution."""
    for distribution in ("linear", "geometric", "weighted_favorable"):
        with pytest.raises(PolyesterValidationError, match="ladder_distribution") as refused:
            create_trigger_to_proto(
                symbol="BTC-USDT",
                symbol_id=1,
                trigger_type="ladder",
                side="buy",
                qty="1",
                quantity_scale=8,
                ladder_price_min="48000",
                ladder_price_max="52000",
                ladder_levels=5,
                ladder_distribution=distribution,
            )
        assert refused.value.code == "ERROR_CODE_VALIDATION_ERROR"


def test_modify_trigger_omits_unset_fields_and_clears_with_zero() -> None:
    cleared = modify_trigger_to_proto(
        trigger_id="trg_2",
        symbol_id=7,
        activation_price=Price.from_ticks(0),
        max_slippage_bps=0,
    )
    assert cleared.HasField("activation_price_ticks")
    assert cleared.activation_price_ticks == 0
    assert cleared.WhichOneof("max_slippage") == "max_slippage_bps"
    assert cleared.max_slippage_bps == 0
    assert not cleared.HasField("trigger_price_ticks")

    preserved = modify_trigger_to_proto(
        trigger_id="trg_2",
        symbol_id=7,
        trigger_price="101",
    )
    assert not preserved.HasField("activation_price_ticks")
    assert preserved.WhichOneof("max_slippage") is None


def test_trigger_slippage_bps_cap() -> None:
    create_trigger_to_proto(
        symbol="BTC-USDT",
        symbol_id=1,
        trigger_type="trailing_stop",
        side="sell",
        qty="0.1",
        quantity_scale=8,
        trailing_distance_bps=100,
        max_slippage_bps=9999,
    )
    with pytest.raises(PolyesterValidationError, match="below 10000 for a SELL trailing stop"):
        create_trigger_to_proto(
            symbol="BTC-USDT",
            symbol_id=1,
            trigger_type="trailing_stop",
            side="sell",
            qty="0.1",
            quantity_scale=8,
            trailing_distance_bps=100,
            max_slippage_bps=10000,
        )
    # Modify takes the contract's bound, any int32 from 0; the server refuses
    # 10000 for a trailing stop, and decides above it by type.
    modified = modify_trigger_to_proto(trigger_id="trg_2", symbol_id=7, max_slippage_bps=10000)
    assert modified.max_slippage_bps == 10000
    modified = modify_trigger_to_proto(trigger_id="trg_2", symbol_id=7, max_slippage_bps=10001)
    assert modified.max_slippage_bps == 10001
    with pytest.raises(PolyesterValidationError, match="0 and 2147483647"):
        modify_trigger_to_proto(trigger_id="trg_2", symbol_id=7, max_slippage_bps=-1)
    modify_trigger_to_proto(trigger_id="trg_2", symbol_id=7, max_slippage_bps=0)
