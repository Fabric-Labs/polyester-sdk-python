from __future__ import annotations

from google.protobuf.message import Message

from polyester.codecs.decode.balances import ledger_amount
from polyester.codecs.decode.common import require_id, required_id_text
from polyester.codecs.proto_helpers import (
    error_code_name,
    optional_timestamp,
)
from polyester.codecs.public_id import id_text
from polyester.gen.claims.v1 import claims_pb2
from polyester.models.daily_claims import (
    DailyClaim,
    DailyClaimCampaign,
    DailyClaimReward,
    DailyClaimStatus,
    DailyClaimTransfer,
)


def _label(enum, value: int, prefix: str) -> str:
    if value == 0:
        return ""
    try:
        name: str = enum.Name(value)
    except ValueError:
        return f"UNKNOWN({value})"
    return name.removeprefix(prefix).lower()


def _state(value: int) -> str:
    return _label(claims_pb2.DailyClaimState, value, "CLAIM_")


def _reward(msg: claims_pb2.DailyClaimReward) -> DailyClaimReward:
    asset_id = int(msg.asset_id)
    scaled = (int(msg.amount_e18.hi) << 64) | int(msg.amount_e18.lo)
    return DailyClaimReward(
        asset_id=asset_id,
        asset_code=msg.asset_code,
        amount=ledger_amount(scaled, asset_id or None),
    )


def _campaign(msg, operation: str) -> DailyClaimCampaign | None:
    if not msg.HasField("campaign"):
        return None
    campaign = msg.campaign
    require_id(operation, "campaign.campaign_id", campaign.campaign_id)
    return DailyClaimCampaign(
        campaign_id=campaign.campaign_id,
        name=campaign.name,
        description=campaign.description,
        claim_policy=_label(claims_pb2.ClaimPolicy, int(campaign.claim_policy), ""),
    )


def _destination(msg: Message) -> str | None:
    # 0 or omitted: the main account.
    return id_text(msg, "subaccount_id") or None


def daily_claim_status_from_proto(msg: claims_pb2.GetDailyClaimStatusResponse) -> DailyClaimStatus:
    reason = int(msg.payout_delay_reason)
    return DailyClaimStatus(
        state=_state(int(msg.state)),
        reset_at=optional_timestamp(msg, "reset_at"),
        rewards=[_reward(item) for item in msg.rewards],
        claim_id=msg.claim_id,
        campaign=_campaign(msg, "GetDailyClaimStatus"),
        sub_account_id=_destination(msg),
        payout_delay_reason=error_code_name(claims_pb2.ErrorCode, reason) if reason else None,
    )


def daily_claim_from_proto(msg: claims_pb2.ClaimDailyRewardResponse) -> DailyClaim:
    require_id("ClaimDailyReward", "claim_id", msg.claim_id)
    return DailyClaim(
        claim_id=msg.claim_id,
        state=_state(int(msg.state)),
        claimed_at=optional_timestamp(msg, "claimed_at"),
        rewards=[_reward(item) for item in msg.rewards],
        transfers=[
            DailyClaimTransfer(
                asset_id=int(item.asset_id),
                # A paid transfer names its ledger transfer ("0" names none).
                transfer_id=required_id_text("ClaimDailyReward", item, "transfer_id"),
            )
            for item in msg.transfers
        ],
        reset_at=optional_timestamp(msg, "reset_at"),
        campaign=_campaign(msg, "ClaimDailyReward"),
        sub_account_id=_destination(msg),
    )
