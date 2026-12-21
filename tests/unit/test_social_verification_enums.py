"""Social verification reads a provider or method from its own field's enum.

``provider`` names a ``SocialProvider`` and ``method`` a
``SocialVerificationMethod``: a short label (``"twitter"``, ``"dm"``) or the
member's full name (``"TWITTER"``, ``"METHOD_DM"``), in any case. A name from
another enum, or the unspecified member, is refused before sending, never sent
as the member with the same number. Only an omitted method (``None``) leaves
it to the server's default.
"""

from __future__ import annotations

from collections.abc import AsyncIterator
from typing import Any

import pytest
import pytest_asyncio

from polyester import AsyncPolyester
from polyester.errors import PolyesterValidationError
from polyester.gen.auth.v1 import social_verification_pb2 as sv
from tests.hardening_support import (
    HttpScript,
    MockHttpServer,
    ParsedRequest,
    connect_proto_response,
    make_test_credentials,
    without_api_key_signing,
)

SERVICE = "/auth.v1.SocialVerificationService/"
REQUESTS: dict[str, Any] = {
    "StartSocialVerification": (
        sv.StartSocialVerificationRequest,
        sv.StartSocialVerificationResponse(),
    ),
    "SocialVerificationReady": (
        sv.SocialVerificationReadyRequest,
        sv.SocialVerificationReadyResponse(),
    ),
    "GetSocialVerification": (sv.GetSocialVerificationRequest, sv.GetSocialVerificationResponse()),
}


@pytest_asyncio.fixture(loop_scope="function")
async def client() -> AsyncIterator[tuple[AsyncPolyester, list[Any]]]:
    seen: list[Any] = []

    async def handler(req: ParsedRequest) -> HttpScript:
        method = req.path.removeprefix(SERVICE)
        if method not in REQUESTS:
            seen.append(req.path)
            return HttpScript.not_found()
        request_type, response = REQUESTS[method]
        seen.append(request_type.FromString(req.body))
        return connect_proto_response(response.SerializeToString())

    http = await MockHttpServer.spawn(handler)
    creds = make_test_credentials()
    out = AsyncPolyester(
        api_url=http.base_url,
        api_key_id=creds.key_id,
        api_private_key=creds.private_key,
        hydrate_catalogs=False,
    )
    # Start and ready are session-only, refused before sending when signed
    # with an API key: their requests are captured from a client that is not.
    without_api_key_signing(out._transport)
    yield out, seen
    await out.aclose()
    await http.aclose()


@pytest.mark.parametrize(
    "kwargs",
    [
        {"provider": "twitter", "method": "TWITTER"},
        {"provider": "twitter", "method": "METHOD_UNSPECIFIED"},
        {"provider": "twitter", "method": "status_verified"},
        {"provider": "twitter", "method": "PROVIDER_UNSPECIFIED"},
        {"provider": "METHOD_DM"},
        {"provider": "PROVIDER_UNSPECIFIED"},
        {"provider": "STATUS_VERIFIED"},
    ],
    ids=repr,
)
async def test_start_refuses_a_name_from_another_enum_or_the_unspecified_member(
    client: tuple[AsyncPolyester, list[Any]], kwargs: dict[str, Any]
) -> None:
    polyester, seen = client
    with pytest.raises(PolyesterValidationError, match="unknown (provider|method)"):
        await polyester.social_verification.start(**kwargs)
    assert seen == []


@pytest.mark.parametrize("provider", ["METHOD_DM", "PROVIDER_UNSPECIFIED", "STATUS_FAILED"])
async def test_ready_and_get_refuse_a_provider_from_another_enum(
    client: tuple[AsyncPolyester, list[Any]], provider: str
) -> None:
    polyester, seen = client
    with pytest.raises(PolyesterValidationError, match="unknown provider"):
        await polyester.social_verification.mark_ready(provider=provider)
    with pytest.raises(PolyesterValidationError, match="unknown provider"):
        await polyester.social_verification.get(provider=provider)
    assert seen == []


@pytest.mark.parametrize(
    ("provider", "method", "want_provider", "want_method"),
    [
        ("twitter", "profile", sv.TWITTER, sv.METHOD_PROFILE),
        ("TWITTER", "METHOD_PROFILE", sv.TWITTER, sv.METHOD_PROFILE),
        ("Discord", "method_channel", sv.DISCORD, sv.METHOD_CHANNEL),
        ("telegram", "DM", sv.TELEGRAM, sv.METHOD_DM),
        ("discord", None, sv.DISCORD, sv.METHOD_UNSPECIFIED),
    ],
)
async def test_start_sends_each_valid_spelling(
    client: tuple[AsyncPolyester, list[Any]],
    provider: str,
    method: str | None,
    want_provider: int,
    want_method: int,
) -> None:
    polyester, seen = client
    await polyester.social_verification.start(provider=provider, method=method)
    assert len(seen) == 1
    assert seen[0].provider == want_provider
    assert seen[0].method == want_method
