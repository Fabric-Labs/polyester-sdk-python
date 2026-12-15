import pytest
from google.protobuf.timestamp_pb2 import Timestamp

from polyester import format_public_id
from polyester.codecs.decode.orders import (
    get_order_from_proto,
    modify_order_from_proto,
    order_from_proto,
    order_mutation_from_proto,
    orders_list_from_proto,
    preview_order_from_proto,
    user_trades_list_from_proto,
)
from polyester.errors import PolyesterResponseContractError
from polyester.gen.ledger.v1 import catalog_pb2
from polyester.gen.orders.v1 import orders_pb2
from polyester.gen.orders.v1.orders_read_pb2 import (
    GetOpenOrdersResponse,
    GetOrderResponse,
    GetUserTradesResponse,
    Order,
    OrderLineage,
    OrderStatus,
    OrderTransfer,
    UserTrade,
)
from tests.unit.support import btc_market


def test_order_from_proto_maps_enums_and_ids() -> None:
    msg = Order(
        order_id=42,
        symbol_id=3,
        client_order_id="coid-1",
        side=orders_pb2.BUY,
        status=OrderStatus.WORKING,
        order_type=orders_pb2.LIMIT,
        time_in_force=orders_pb2.GTC,
        orig_qty_scaled=100,
        cum_qty_scaled=10,
        leaves_qty_scaled=90,
        price_ticks=5000,
        avg_price_ticks=4990,
        created_ts_ns=1_700_000_000_000_000_000,
        post_only=True,
    )
    order = order_from_proto(msg)
    assert order.order_id == format_public_id("order", 42)
    assert order.side == "buy"
    assert order.status == "working"
    assert order.order_type == "limit"
    assert order.tif == "gtc"
    assert order.expire_at is None
    assert order.post_only is True
    assert order.attached_risk is None
    assert order.orig_qty is not None and order.orig_qty.scaled == 100
    msg.version = 7
    order = order_from_proto(msg)
    assert order.version == 7


def test_order_from_proto_maps_gtd_expire_at() -> None:
    expire_at = Timestamp(seconds=1_700_000_000)
    order = order_from_proto(
        Order(
            order_id=42,
            symbol_id=3,
            time_in_force=orders_pb2.GTD,
            expire_at=expire_at,
        )
    )
    assert order.tif == "gtd"
    assert order.expire_at == "2023-11-14T22:13:20Z"


def test_order_orig_qty_is_current_accepted_total() -> None:
    before = order_from_proto(
        Order(order_id=1, symbol_id=3, orig_qty_scaled=100, leaves_qty_scaled=100)
    )
    after = order_from_proto(
        Order(order_id=1, symbol_id=3, orig_qty_scaled=150, leaves_qty_scaled=150)
    )
    assert before.orig_qty is not None and before.orig_qty.scaled == 100
    assert after.orig_qty is not None and after.orig_qty.scaled == 150


def test_order_from_proto_maps_attached_risk() -> None:
    from polyester.gen.orders.v1.orders_read_pb2 import (
        AttachedRisk as ProtoAttachedRisk,
    )
    from polyester.gen.orders.v1.orders_read_pb2 import (
        AttachedRiskTakeProfit,
        AttachedRiskTrailingStop,
    )

    msg = Order(
        order_id=1,
        symbol_id=1,
        attached_risk=ProtoAttachedRisk(
            take_profit=AttachedRiskTakeProfit(
                policy=orders_pb2.TakeProfitPolicy(
                    trigger_price_ticks=6000,
                    child=orders_pb2.RiskExecution(market_ioc=orders_pb2.RiskMarketIoc()),
                )
            ),
            trailing_stop=AttachedRiskTrailingStop(
                policy=orders_pb2.TrailingStopPolicy(
                    activation_price_ticks=5500,
                    trailing_distance_bps=25,
                    max_slippage_ticks=10,
                )
            ),
            oco=True,
        ),
    )
    order = order_from_proto(msg)
    assert order.attached_risk is not None
    assert order.attached_risk.oco is True
    assert order.attached_risk.take_profit is not None
    assert order.attached_risk.take_profit.trigger_price is not None
    assert order.attached_risk.take_profit.trigger_price.ticks == 6000
    assert order.attached_risk.take_profit.order_type == "market"
    assert order.attached_risk.stop_loss is None
    assert order.attached_risk.trailing_stop is not None
    assert order.attached_risk.trailing_stop.distance_bps == 25
    assert order.attached_risk.trailing_stop.max_slippage_ticks == 10


def test_order_from_proto_omits_trailing_stop_without_distance() -> None:
    from polyester.gen.orders.v1.orders_read_pb2 import (
        AttachedRisk as ProtoAttachedRisk,
    )
    from polyester.gen.orders.v1.orders_read_pb2 import (
        AttachedRiskTrailingStop,
    )

    msg = Order(
        order_id=3,
        symbol_id=1,
        attached_risk=ProtoAttachedRisk(
            trailing_stop=AttachedRiskTrailingStop(
                policy=orders_pb2.TrailingStopPolicy(activation_price_ticks=5500)
            )
        ),
    )
    order = order_from_proto(msg)
    assert order.attached_risk is None


def test_orders_list_from_proto() -> None:
    msg = GetOpenOrdersResponse(
        orders=[Order(order_id=1, symbol_id=1, side=orders_pb2.SELL)],
        next_page_token="tok",
    )
    result = orders_list_from_proto(msg)
    assert len(result.orders) == 1
    assert result.next_page_token == "tok"


def test_get_order_from_proto_includes_trades() -> None:
    from polyester.gen.polyester.type.v1 import u128_pb2

    msg = GetOrderResponse(
        order=Order(order_id=7, symbol_id=2),
        trades=[
            UserTrade(
                symbol_id=2,
                match_id=99,
                order_id=7,
                side=orders_pb2.BUY,
                fee_amount_e18=u128_pb2.U128(hi=0, lo=5),
                fee_asset=orders_pb2.BASE,
                referral_share_amount_e18=u128_pb2.U128(hi=0, lo=2),
                fee_is_rebate=True,
            )
        ],
    )
    result = get_order_from_proto(msg)
    assert result.order is not None
    assert result.order.order_id == format_public_id("order", 7)
    assert len(result.trades) == 1
    assert result.trades[0].match_id == "99"
    assert result.trades[0].fee_amount_e18 == "5"
    assert result.trades[0].fee_asset == "base"
    assert result.trades[0].referral_share_amount_e18 == "2"
    assert result.trades[0].fee_is_rebate is True
    assert result.executions_complete is False


def test_get_order_from_proto_reports_executions_complete() -> None:
    result = get_order_from_proto(
        GetOrderResponse(order=Order(order_id=7, symbol_id=2), executions_complete=True)
    )
    assert result.executions_complete is True


def test_order_from_proto_maps_lineage() -> None:
    order = order_from_proto(
        Order(
            order_id=11,
            symbol_id=2,
            lineage=OrderLineage(id=7, generation=3),
        )
    )
    assert order.lineage is not None
    assert order.lineage.id == format_public_id("order", 7)
    assert order.lineage.generation == 3


def test_get_order_from_proto_includes_transfers_and_page_token() -> None:
    from polyester.gen.polyester.type.v1 import u128_pb2

    msg = GetOrderResponse(
        order=Order(
            order_id=11,
            symbol_id=2,
            lineage=OrderLineage(id=7, generation=2),
        ),
        trades=[
            UserTrade(
                symbol_id=2,
                match_id=99,
                order_id=7,
                lineage=OrderLineage(id=7, generation=1),
            )
        ],
        transfers=[
            OrderTransfer(
                match_id=99,
                symbol_id=2,
                asset_id=1,
                amount_e18=u128_pb2.U128(hi=0, lo=8),
                is_debit=True,
                transfer_code=catalog_pb2.TRADE_QUOTE,
                account_code=catalog_pb2.TRADING,
                ts_ns=1_700_000_000_000_000_000,
                tx_id="tx-1",
            )
        ],
        next_page_token="page-2",
    )
    result = get_order_from_proto(msg)
    assert result.order is not None
    assert result.order.lineage is not None
    assert result.order.lineage.id == format_public_id("order", 7)
    assert result.order.lineage.generation == 2
    assert result.trades[0].lineage is not None
    assert result.trades[0].lineage.generation == 1
    assert len(result.transfers) == 1
    assert result.transfers[0].match_id == "99"
    assert result.transfers[0].symbol_id == 2
    assert result.transfers[0].amount_e18 == "8"
    assert result.transfers[0].is_debit is True
    assert result.transfers[0].tx_id == "tx-1"
    assert result.next_page_token == "page-2"


def test_user_trades_list_from_proto_includes_transfers() -> None:
    from polyester.gen.polyester.type.v1 import u128_pb2

    result = user_trades_list_from_proto(
        GetUserTradesResponse(
            trades=[UserTrade(symbol_id=2, match_id=5, order_id=11)],
            transfers=[
                OrderTransfer(
                    match_id=5,
                    symbol_id=2,
                    amount_e18=u128_pb2.U128(hi=0, lo=3),
                    tx_id="tx-2",
                )
            ],
            next_page_token="more",
        )
    )
    assert len(result.trades) == 1
    assert result.transfers[0].tx_id == "tx-2"
    assert result.next_page_token == "more"


def test_modify_order_from_proto_action_taken_enum() -> None:
    msg = orders_pb2.ModifyOrderResponse(
        action_taken=orders_pb2.AMENDED,
        old_order_id=10,
        final_order_id=11,
        code="ok",
    )
    result = modify_order_from_proto(msg)
    assert result.action_taken == "amended"
    assert result.old_order_id == format_public_id("order", 10)
    assert result.final_order_id == format_public_id("order", 11)


def test_order_mutation_from_proto_create_includes_client_order_id() -> None:
    # CreateOrderResponse no longer carries a status field; decode synthesizes
    # "accepted".
    msg = orders_pb2.CreateOrderResponse(
        order_id=42,
        client_order_id="coid-1",
    )
    result = order_mutation_from_proto(msg, market=btc_market())
    assert result.status == "accepted"
    assert result.order_id == format_public_id("order", 42)
    assert result.client_order_id == "coid-1"


def test_order_mutation_exposes_explicit_sizing() -> None:
    create = order_mutation_from_proto(
        orders_pb2.CreateOrderResponse(
            order_id=42,
            resolved_base_qty_scaled=100,
            submitted_max_quote_debit_scaled=500,
        ),
        market=btc_market(2),
    )
    assert create.resolved_base_qty is not None
    assert create.resolved_base_qty.scaled == 100
    assert create.resolved_base_qty_scaled == "100"
    assert create.submitted_max_quote_debit_scaled == "500"


def test_preview_order_admissible_with_protected_bound() -> None:
    evaluated_at = Timestamp(seconds=1_700_000_000, nanos=500_000_000)
    preview = preview_order_from_proto(
        orders_pb2.PreviewOrderResponse(
            admissible=True,
            resolved_base_qty_scaled=100,
            protected_price_bound_ticks=42_000,
            evaluated_at=evaluated_at,
        ),
        market=btc_market(8),
    )
    assert preview.admissible is True
    assert preview.rejection is None
    assert preview.resolved_base_qty is not None
    assert preview.resolved_base_qty.scaled == 100
    assert preview.resolved_base_qty_scaled == "100"
    assert preview.protected_price_bound is not None
    assert preview.protected_price_bound.ticks == 42_000
    assert preview.evaluated_at_ms == 1_700_000_000_500


def test_preview_order_rejection_with_violations() -> None:
    preview = preview_order_from_proto(
        orders_pb2.PreviewOrderResponse(
            admissible=False,
            rejection=orders_pb2.ErrorDetail(
                code=orders_pb2.ERROR_CODE_BAD_QTY,
                violations=[
                    orders_pb2.FieldViolation(
                        field_path="order.qty",
                        rule_id="qty.min",
                        message="quantity below minimum",
                    )
                ],
            ),
            evaluated_at=Timestamp(seconds=1),
        ),
        market=btc_market(),
    )
    assert preview.admissible is False
    assert preview.rejection is not None
    assert preview.rejection.code == "ERROR_CODE_BAD_QTY"
    assert len(preview.rejection.violations) == 1
    assert preview.rejection.violations[0].field_path == "order.qty"
    assert preview.rejection.violations[0].rule_id == "qty.min"
    assert preview.rejection.violations[0].message == "quantity below minimum"
    assert preview.resolved_base_qty is None
    assert preview.resolved_base_qty_scaled == ""
    assert preview.protected_price_bound is None
    assert preview.evaluated_at_ms == 1_000


def test_preview_order_unknown_rejection_code() -> None:
    preview = preview_order_from_proto(
        orders_pb2.PreviewOrderResponse(
            admissible=False,
            rejection=orders_pb2.ErrorDetail(code=99_999),
            evaluated_at=Timestamp(seconds=1),
        ),
        market=btc_market(),
    )
    assert preview.rejection is not None
    assert preview.rejection.code == "UNKNOWN_ERROR_CODE(99999)"


def test_preview_order_without_scale_keeps_scaled_string() -> None:
    preview = preview_order_from_proto(
        orders_pb2.PreviewOrderResponse(
            resolved_base_qty_scaled=250,
            evaluated_at=Timestamp(seconds=1),
        ),
        market=btc_market(None),
    )
    assert preview.resolved_base_qty_scaled == "250"
    assert preview.resolved_base_qty is None


def test_preview_order_rejects_missing_evaluated_at() -> None:
    with pytest.raises(PolyesterResponseContractError, match="missing evaluated_at"):
        preview_order_from_proto(
            orders_pb2.PreviewOrderResponse(admissible=True), market=btc_market()
        )


def test_order_mutation_from_proto_cancel_omits_client_order_id() -> None:
    msg = orders_pb2.CancelOrderResponse(
        status=orders_pb2.CancelOrderResponse.ACCEPTED, order_id=42
    )
    result = order_mutation_from_proto(msg, market=btc_market())
    assert result.status == "accepted"
    assert result.order_id == format_public_id("order", 42)
    assert result.client_order_id == ""


def test_order_from_proto_omits_not_configured_attached_risk_legs() -> None:
    from polyester.gen.orders.v1.orders_read_pb2 import (
        AttachedRisk as ProtoAttachedRisk,
    )
    from polyester.gen.orders.v1.orders_read_pb2 import (
        AttachedRiskLegState,
        AttachedRiskStopLoss,
        AttachedRiskTakeProfit,
        AttachedRiskTrailingStop,
    )

    not_configured = AttachedRiskLegState(status=AttachedRiskLegState.NOT_CONFIGURED)
    msg = Order(
        order_id=4,
        symbol_id=1,
        attached_risk=ProtoAttachedRisk(
            take_profit=AttachedRiskTakeProfit(
                policy=orders_pb2.TakeProfitPolicy(
                    trigger_price_ticks=2000000000000,
                    child=orders_pb2.RiskExecution(market_ioc=orders_pb2.RiskMarketIoc()),
                ),
                state=AttachedRiskLegState(
                    status=AttachedRiskLegState.CREATED, trigger_id=5584097434927106
                ),
            ),
            stop_loss=AttachedRiskStopLoss(state=not_configured),
            trailing_stop=AttachedRiskTrailingStop(state=not_configured),
            oco=True,
        ),
    )
    risk = order_from_proto(msg).attached_risk
    assert risk is not None
    assert risk.take_profit is not None
    assert risk.stop_loss is None
    assert risk.trailing_stop is None

    only_unconfigured = Order(
        order_id=5,
        symbol_id=1,
        attached_risk=ProtoAttachedRisk(
            trailing_stop=AttachedRiskTrailingStop(state=not_configured)
        ),
    )
    assert order_from_proto(only_unconfigured).attached_risk is None
