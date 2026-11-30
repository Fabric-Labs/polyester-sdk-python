from __future__ import annotations

from collections.abc import Mapping
from typing import Any

from polyester.codecs.decode.common import api_data_from_proto
from polyester.errors import PolyesterValidationError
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


def _member(enum: Any, value: object, aliases: Mapping[str, Any], field: str) -> Any:
    """A member of the field's own enum: a short label or the member's full
    name, in any case. A name from another enum, or the unspecified member
    (0), is refused rather than sent as the member with the same number."""
    if isinstance(value, str):
        key = value.lower().replace("-", "_")
        number = aliases.get(key)
        if number is None and key.upper() in enum.DESCRIPTOR.values_by_name:
            number = enum.Value(key.upper())
        if number:
            return number
    raise PolyesterValidationError(f"unknown {field}: {value!r}")


def _provider(value: object) -> Any:
    return _member(sv_pb2.SocialProvider, value, _PROVIDER_ALIASES, "provider")


class AsyncSocialVerificationService(BaseService):
    async def start(
        self,
        *,
        provider: str,
        method: str | None = None,
        handle: str | None = None,
    ) -> ApiData:
        request = sv_pb2.StartSocialVerificationRequest(
            provider=_provider(provider),
        )
        if method is not None:
            request.method = _member(
                sv_pb2.SocialVerificationMethod, method, _METHOD_ALIASES, "method"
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
            provider=_provider(provider),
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
            provider=_provider(provider),
        )
        return await unary_auth_decoded(
            self._transport,
            SocialVerificationServiceClient,
            lambda client, req: client.get_social_verification(req),
            request,
            api_data_from_proto,
        )
