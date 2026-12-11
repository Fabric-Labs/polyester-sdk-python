"""Values the contract added that the SDK's decoders read by name: the PnL
notice for a Sharpe sample without variance, a holding's mark without a
known cost, and the account activity feed's guard signer, whitelist,
auto-withdraw rule and bridge deposit events."""

from __future__ import annotations

from datetime import UTC, datetime
from decimal import Decimal

from google.protobuf.timestamp_pb2 import Timestamp

from polyester.codecs.decode.pnl import profit_and_loss_from_proto, trading_statistics_from_proto
from polyester.codecs.decode.sub_accounts import subaccount_activity_event_from_proto
from polyester.gen.auth.v1 import subaccounts_pb2 as sa
from polyester.gen.pnl.v1 import pnl_pb2

_BLOCK = datetime(2026, 12, 7, 4, 52, tzinfo=UTC)
_TX = "0x" + "ab" * 32
_ZERO = {"realized_pnl_usd": "0", "fees_usd": "0", "volume_usd": "0"}


def _ts(value: datetime) -> Timestamp:
    ts = Timestamp()
    ts.FromDatetime(value)
    return ts


def test_a_sharpe_sample_without_variance_reads_its_notice_by_name() -> None:
    stats = trading_statistics_from_proto(
        pnl_pb2.GetTradingStatisticsResponse(
            **_ZERO,
            sharpe_days=30,
            notices=[pnl_pb2.PROFIT_AND_LOSS_NOTICE_SHARPE_ZERO_VARIANCE],
        )
    )
    assert stats.notices == ["sharpe_zero_variance"]
    assert stats.sharpe is None
    assert stats.sharpe_days == 30


def test_a_holding_of_unknown_cost_keeps_its_mark_and_no_unrealized_pnl() -> None:
    pnl = profit_and_loss_from_proto(
        pnl_pb2.GetProfitAndLossResponse(
            **_ZERO,
            holdings=[
                pnl_pb2.HoldingProfitAndLoss(
                    asset_id=2,
                    position_quantity="2",
                    untracked_quantity="2",
                    cost_usd="0",
                    mark_price_usd="60000",
                ),
                pnl_pb2.HoldingProfitAndLoss(
                    asset_id=3,
                    position_quantity="1",
                    untracked_quantity="0",
                    cost_usd="10",
                    entry_price_usd="10",
                    mark_price_usd="10",
                    unrealized_pnl_usd="0",
                ),
            ],
        )
    )
    unknown_cost, flat = pnl.holdings
    assert unknown_cost.mark_price_usd == Decimal("60000")
    assert unknown_cost.unrealized_pnl_usd is None
    assert unknown_cost.position_quantity * unknown_cost.mark_price_usd == Decimal("120000")
    # A calculated zero is zero, not unknown.
    assert flat.unrealized_pnl_usd == Decimal(0)


def test_a_guard_signer_export_reads_its_category_action_and_details() -> None:
    event = subaccount_activity_event_from_proto(
        sa.ActivityEvent(
            entity_kind=sa.ACTIVITY_ENTITY_GUARD_SIGNER,
            event_action=sa.ACTIVITY_ACTION_EXPORTED,
            actor=sa.ActivityActor(
                kind=sa.ACTIVITY_ACTOR_SYSTEM,
                system_reason=sa.ACTIVITY_SYSTEM_CHAIN_CONFIRMED,
            ),
            details=sa.ActivityDetails(
                guard_signer=sa.ActivityGuardSignerDetails(
                    signer_address="0x" + "11" * 20,
                    previous_signer_address="0x" + "22" * 20,
                    chain=sa.ActivityChainConfirmation(
                        transaction_hash=_TX, block_time=_ts(_BLOCK)
                    ),
                )
            ),
        )
    )
    assert (event.entity_kind, event.event_action) == ("guard_signer", "exported")
    assert event.actor is not None
    assert (event.actor.kind, event.actor.system_reason) == ("system", "chain_confirmed")
    assert event.details == {
        "guardSigner": {
            "signerAddress": "0x" + "11" * 20,
            "previousSignerAddress": "0x" + "22" * 20,
            "chain": {"transactionHash": _TX, "blockTime": "2026-12-07T04:52:00Z"},
        }
    }


def test_whitelist_auto_withdraw_and_bridge_deposit_events_read_their_details() -> None:
    whitelist = subaccount_activity_event_from_proto(
        sa.ActivityEvent(
            entity_kind=sa.ACTIVITY_ENTITY_WITHDRAW_WHITELIST,
            event_action=sa.ACTIVITY_ACTION_ADDED,
            details=sa.ActivityDetails(
                whitelist=sa.ActivityWhitelistDetails(
                    address="0x" + "33" * 20,
                    destination_chain_id=8453,
                    required=sa.ActivityBoolChange(to=True),
                )
            ),
        )
    )
    assert (whitelist.entity_kind, whitelist.event_action) == ("withdraw_whitelist", "added")
    assert whitelist.details == {
        "whitelist": {
            "address": "0x" + "33" * 20,
            "destinationChainId": "8453",
            "required": {"to": True},
        }
    }
    rule = subaccount_activity_event_from_proto(
        sa.ActivityEvent(
            entity_kind=sa.ACTIVITY_ENTITY_AUTO_WITHDRAW_RULE,
            event_action=sa.ACTIVITY_ACTION_DISABLED,
            actor=sa.ActivityActor(
                kind=sa.ACTIVITY_ACTOR_SYSTEM,
                system_reason=sa.ACTIVITY_SYSTEM_AUTO_WITHDRAW_RULE_PAUSED,
            ),
            details=sa.ActivityDetails(
                auto_withdraw_rule=sa.ActivityAutoWithdrawRuleDetails(
                    pause_reason="destination_not_whitelisted"
                )
            ),
        )
    )
    assert rule.entity_kind == "auto_withdraw_rule"
    assert rule.actor is not None and rule.actor.system_reason == "auto_withdraw_rule_paused"
    assert rule.details == {"autoWithdrawRule": {"pauseReason": "destination_not_whitelisted"}}
    bridge = subaccount_activity_event_from_proto(
        sa.ActivityEvent(
            entity_kind=sa.ACTIVITY_ENTITY_BRIDGE_DEPOSITS,
            event_action=sa.ACTIVITY_ACTION_ENABLED,
            details=sa.ActivityDetails(
                bridge_deposits=sa.ActivityBridgeDepositsDetails(
                    chain=sa.ActivityChainConfirmation(transaction_hash=_TX)
                )
            ),
        )
    )
    assert (bridge.entity_kind, bridge.event_action) == ("bridge_deposits", "enabled")
    assert bridge.details == {"bridgeDeposits": {"chain": {"transactionHash": _TX}}}


def test_an_activity_flag_change_keeps_a_false_value_and_leaves_out_an_unknown_one() -> None:
    # A flag's before and after values are optional: false is shown, and a
    # value the event does not record is absent.
    event = subaccount_activity_event_from_proto(
        sa.ActivityEvent(
            entity_kind=sa.ACTIVITY_ENTITY_AUTO_WITHDRAW_RULE,
            event_action=sa.ACTIVITY_ACTION_DISABLED,
            details=sa.ActivityDetails(
                auto_withdraw_rule=sa.ActivityAutoWithdrawRuleDetails(
                    enabled=sa.ActivityBoolChange(**{"from": True, "to": False})
                )
            ),
        )
    )
    assert event.details == {"autoWithdrawRule": {"enabled": {"from": True, "to": False}}}
    created = subaccount_activity_event_from_proto(
        sa.ActivityEvent(
            entity_kind=sa.ACTIVITY_ENTITY_WITHDRAW_WHITELIST,
            event_action=sa.ACTIVITY_ACTION_ADDED,
            details=sa.ActivityDetails(
                whitelist=sa.ActivityWhitelistDetails(required=sa.ActivityBoolChange(to=False))
            ),
        )
    )
    assert created.details == {"whitelist": {"required": {"to": False}}}
