from __future__ import annotations

from polyester.codecs.decode.common import api_data_from_proto
from polyester.codecs.enums import resolve_proto_enum
from polyester.gen.auth.v1 import social_verification_pb2 as sv_pb2
from polyester.gen.auth.v1.social_verification_connect import SocialVerificationServiceClient
from polyester.models import ApiData
from polyester.services._base import BaseService
from polyester.services._generated import unary_auth_decoded

_PROVIDER_ALIASES = {
    "twitter": sv_pb2.TWITTER,
    "discord": sv_pb2.DISCORD,
    "telegram": sv_pb2.TELEGRAM,
}

_METHOD_ALIASES = {
    "profile": sv_pb2.METHOD_PROFILE,
    "channel": sv_pb2.METHOD_CHANNEL,
    "dm": sv_pb2.METHOD_DM,
}


class AsyncSocialVerificationService(BaseService):
    async def start(
        self,
        *,
        provider: str,
        method: str | None = None,
        handle: str | None = None,
    ) -> ApiData:
        request = sv_pb2.StartSocialVerificationRequest(
            provider=resolve_proto_enum(
                sv_pb2, provider, aliases=_PROVIDER_ALIASES, field_name="provider"
            ),
        )
        if method is not None:
            request.method = resolve_proto_enum(
                sv_pb2, method, aliases=_METHOD_ALIASES, field_name="method"
            )
        if handle:
            request.handle = handle
        return await unary_auth_decoded(
            self._transport,
            SocialVerificationServiceClient,
            lambda client, req: client.start_social_verification(req),
            request,
            api_data_from_proto,
        )

    async def mark_ready(self, *, provider: str) -> ApiData:
        request = sv_pb2.SocialVerificationReadyRequest(
            provider=resolve_proto_enum(
                sv_pb2, provider, aliases=_PROVIDER_ALIASES, field_name="provider"
            ),
        )
        return await unary_auth_decoded(
            self._transport,
            SocialVerificationServiceClient,
            lambda client, req: client.social_verification_ready(req),
            request,
            api_data_from_proto,
        )

    async def get(self, *, provider: str) -> ApiData:
        """Read the account's social verification for ``provider``.

        An API key needs ``READ_SOCIAL_VERIFICATION`` and must be scoped to the
        main account. It reads the link status only (``provider``, ``method``,
        ``handle``, ``status``, ``verifiedAt``); the other fields stay empty.
        ``start`` and ``mark_ready`` still require an interactive session.
        A Telegram link awaiting the user's confirmation reads
        ``STATUS_AWAITING_CONFIRMATION`` with the ``handle`` of the Telegram
        account that sent the code; confirming and unlinking need a session.

        ``changeAvailableAt`` (RFC 3339 UTC) is when the linked X/Twitter or
        Discord account may be changed or unlinked again: each provider allows
        one change or unlink per 30 days. It is absent when a change is
        allowed now, and always for Telegram. A first link, a link after an
        unlink and a re-verification of the linked X/Twitter handle are not
        changes. A change refused inside the window raises
        ``AUTH_SOCIAL_CHANGE_LIMIT_REACHED`` before any step-up is asked.
        """
        request = sv_pb2.GetSocialVerificationRequest(
            provider=resolve_proto_enum(
                sv_pb2, provider, aliases=_PROVIDER_ALIASES, field_name="provider"
            ),
        )
        return await unary_auth_decoded(
            self._transport,
            SocialVerificationServiceClient,
            lambda client, req: client.get_social_verification(req),
            request,
            api_data_from_proto,
        )
