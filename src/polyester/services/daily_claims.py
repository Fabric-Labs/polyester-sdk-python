from __future__ import annotations

from polyester.codecs.decode.daily_claims import (
    daily_claim_from_proto,
    daily_claim_status_from_proto,
)
from polyester.codecs.orders import parse_optional_subaccount_id
from polyester.gen.claims.v1 import claims_pb2
from polyester.gen.claims.v1.claims_connect import ClaimsServiceClient
from polyester.models.daily_claims import DailyClaim, DailyClaimStatus
from polyester.services._base import BaseService
from polyester.services._generated import unary_auth_decoded


class AsyncDailyClaimsService(BaseService):
    """Daily rewards (``claims.v1.ClaimsService``): one reward per main account
    per UTC calendar day, paid to the main account or to a sub-account it owns.

    An API key must be scoped to the main account; a sub-account key is
    refused. Neither call uses the client's default sub-account.
    """

    async def get_status(self) -> DailyClaimStatus:
        """Today's reward and claim. Future rewards are not returned.

        An API key needs ``READ_DAILY_CLAIMS``.
        """
        return await unary_auth_decoded(
            self._transport,
            ClaimsServiceClient,
            lambda client, req: client.get_daily_claim_status(req),
            claims_pb2.GetDailyClaimStatusRequest(),
            daily_claim_status_from_proto,
        )

    async def claim(self, *, sub_account_id: str | int | None = None) -> DailyClaim:
        """Claim today's reward, once: every reward asset is transferred together.

        ``sub_account_id`` names a sub-account the main account owns to receive
        the reward; ``None`` pays the main account. A sub-account shared with
        the main account but owned by another cannot be chosen. The
        destination is fixed when today's claim is created: claiming again
        the same UTC day returns that claim and its destination, and pays
        nothing more. An API key needs ``CLAIM_DAILY_REWARD``.

        The claim is sent once and never retried for you: the contract
        promises retries return the same claim only within the UTC day.
        After ``ERROR_CODE_CLAIM_OUTCOME_UNKNOWN`` (``err.claim_id`` names the
        claim), a timeout or a server error, read :meth:`get_status` first.
        Claim again only on the same UTC day: after the reset a claim is the
        next day's.
        """
        request = claims_pb2.ClaimDailyRewardRequest()
        parsed = parse_optional_subaccount_id(sub_account_id)
        if parsed is not None:
            request.subaccount_id = parsed
        return await unary_auth_decoded(
            self._transport,
            ClaimsServiceClient,
            lambda client, req: client.claim_daily_reward(req),
            request,
            daily_claim_from_proto,
        )
