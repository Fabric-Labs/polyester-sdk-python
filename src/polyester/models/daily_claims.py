"""Daily reward (``claims.v1.ClaimsService``) models.

A main account claims one reward per UTC calendar day. Amounts are exact
:class:`~polyester.types.money.AssetAmount` values in 18-decimal unified asset
units (``scale`` 18, domain ``ledger_e18``); none passes through a float.

``state`` is ``"available"`` (today's reward can be claimed), ``"processing"``
(today's claim is being paid; claiming again returns the same claim),
``"claimed"`` (paid), ``"unavailable"`` (no reward is active today) or
``"payout_delayed"`` (today's claim is recorded and its payout is retried
and paid automatically). "" when the server names none; ``"UNKNOWN(n)"`` for
a state this SDK does not know.
"""

from __future__ import annotations

from datetime import datetime

import msgspec

from polyester.types.money import AssetAmount


class DailyClaimReward(msgspec.Struct, kw_only=True, omit_defaults=True):
    """One asset and amount a daily reward offers or a claim granted."""

    asset_id: int = 0
    asset_code: str = ""
    amount: AssetAmount | None = None


class DailyClaimTransfer(msgspec.Struct, kw_only=True, omit_defaults=True):
    """The transfer a claim created for one reward asset."""

    asset_id: int = 0
    transfer_id: str = ""


class DailyClaimCampaign(msgspec.Struct, kw_only=True, omit_defaults=True):
    """The campaign of a reward or claim. A claim keeps the name and
    description that applied when it was created. ``claim_policy`` is
    ``"utc_daily"`` (one claim per main account per UTC day)."""

    campaign_id: str = ""
    name: str = ""
    description: str = ""
    claim_policy: str = ""


class DailyClaimStatus(msgspec.Struct, kw_only=True, omit_defaults=True):
    """Today's reward and claim (``GetDailyClaimStatus``).

    ``rewards`` are the assets available, or already granted, for the current
    UTC day; future rewards are never listed. ``reset_at`` is the start of the
    next UTC day. ``claim_id`` is "" until today's claim is created.
    ``sub_account_id`` is the sub-account that receives today's claim, or
    ``None`` when no claim exists yet or the reward goes to the main account.
    ``payout_delay_reason`` is set only while ``state`` is
    ``"payout_delayed"``: ``ERROR_CODE_CLAIM_TEMPORARILY_UNAVAILABLE`` (the
    reward is temporarily unavailable) or ``ERROR_CODE_CLAIM_PAYOUT_UNAVAILABLE``
    (the campaign's payouts are paused).
    """

    state: str = ""
    reset_at: datetime | None = None
    rewards: list[DailyClaimReward] = []
    claim_id: str = ""
    campaign: DailyClaimCampaign | None = None
    sub_account_id: str | None = None
    payout_delay_reason: str | None = None


class DailyClaim(msgspec.Struct, kw_only=True, omit_defaults=True):
    """Today's claim (``ClaimDailyReward``).

    Claiming again on the same UTC day returns this claim, with its rewards,
    transfers and destination, and pays nothing more. ``claimed_at`` is
    ``None`` and ``transfers`` empty while the claim is processing.
    ``sub_account_id`` is the sub-account that receives the reward, or
    ``None`` for the main account. ``reset_at`` is the start of the next UTC
    day, when the next claim opens.
    """

    claim_id: str = ""
    state: str = ""
    claimed_at: datetime | None = None
    rewards: list[DailyClaimReward] = []
    transfers: list[DailyClaimTransfer] = []
    reset_at: datetime | None = None
    campaign: DailyClaimCampaign | None = None
    sub_account_id: str | None = None
