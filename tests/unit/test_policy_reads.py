"""Policy list and get reads, on ``AsyncPolyester`` and ``Polyester``.

``policies.list_subaccount_policies``, ``get_subaccount_policy``,
``list_api_policies`` and ``get_api_policy`` call ``auth.v1.PolicyService``
with an API key or a session. A sub-account policy read takes the call's
sub-account (``account`` / ``sub_account_id``, the client's default included)
as its ``subaccount_id``; an API-key policy read takes an optional ``key_id``.
A get names its ``policy_id``. Nothing is sent for a selector the request
cannot carry, and the server's refusals raise as for any read.
"""

from __future__ import annotations

import json
from typing import Any
from unittest.mock import MagicMock, patch

import pytest

from polyester import AsyncPolyester, Polyester, format_public_id
from polyester.errors import (
    PolyesterAuthError,
    PolyesterResponseContractError,
    PolyesterValidationError,
)
from polyester.gen.auth.v1 import policies_pb2
from polyester.models import ApiPoliciesList, ApiPolicy, SubaccountPoliciesList, SubaccountPolicy
from polyester.services.policies import AsyncPoliciesService
from tests.hardening_support import (
    HttpScript,
    MockHttpServer,
    ParsedRequest,
    connect_proto_response,
    make_test_credentials,
)
from tests.unit.support import CaptureUnary

POLICY_ID = 7
SUB_ID = 44
DEFAULT_SUB_ID = 42
KEY_ID = "ak_" + "0123456789abcdef" * 2


def _sub_policy(policy_id: int = POLICY_ID) -> policies_pb2.SubaccountPolicyView:
    return policies_pb2.SubaccountPolicyView(
        id=policy_id,
        name="desk",
        actions=[policies_pb2.READ_API_POLICIES],
        max_open_orders=5,
        revision=3,
    )


def _api_policy(policy_id: int = POLICY_ID) -> policies_pb2.ApiPolicyView:
    return policies_pb2.ApiPolicyView(
        id=policy_id, name="bot", actions=[policies_pb2.READ_SUBACCOUNT_POLICIES], revision=2
    )


def _service(default_sub: int | None = None) -> AsyncPoliciesService:
    return AsyncPoliciesService(
        MagicMock(),
        default_sub_account_id=None
        if default_sub is None
        else format_public_id("account", default_sub),
    )


async def _capture(response: Any, call: str, default_sub: int | None = None, **kwargs: Any):
    capture = CaptureUnary(response)
    with patch("polyester.services.policies.unary_auth_decoded", capture):
        result = await getattr(_service(default_sub), call)(**kwargs)
    assert capture.calls == 1
    return capture.request, result


async def _refused(call: str, default_sub: int | None = None, **kwargs: Any) -> None:
    capture = CaptureUnary(None)
    with (
        patch("polyester.services.policies.unary_auth_decoded", capture),
        pytest.raises(PolyesterValidationError),
    ):
        await getattr(_service(default_sub), call)(**kwargs)
    assert capture.calls == 0


# --- Sub-account policies -------------------------------------------------


@pytest.mark.asyncio
async def test_list_subaccount_policies_sends_no_sub_account_when_none_is_selected() -> None:
    response = policies_pb2.ListSubaccountPoliciesResponse(policies=[_sub_policy(), _sub_policy(8)])
    request, result = await _capture(response, "list_subaccount_policies")
    assert not request.HasField("subaccount_id")
    assert isinstance(result, SubaccountPoliciesList)
    assert [p.id for p in result.policies] == [
        format_public_id("policy", POLICY_ID),
        format_public_id("policy", 8),
    ]
    assert result.policies[0] == SubaccountPolicy(
        id=format_public_id("policy", POLICY_ID),
        name="desk",
        actions=["read_api_policies"],
        max_open_orders=5,
        revision=3,
    )


@pytest.mark.asyncio
@pytest.mark.parametrize(
    ("default_sub", "kwargs", "want"),
    [
        (None, {"sub_account_id": format_public_id("account", SUB_ID)}, SUB_ID),
        (None, {"sub_account_id": SUB_ID}, SUB_ID),
        (DEFAULT_SUB_ID, {}, DEFAULT_SUB_ID),
        (DEFAULT_SUB_ID, {"account": "active"}, DEFAULT_SUB_ID),
        (DEFAULT_SUB_ID, {"account": "main"}, None),
        (DEFAULT_SUB_ID, {"sub_account_id": format_public_id("account", SUB_ID)}, SUB_ID),
    ],
    ids=["explicit", "explicit-int", "default", "active", "main", "explicit-over-default"],
)
async def test_subaccount_policy_reads_send_the_call_s_sub_account(
    default_sub: int | None, kwargs: dict[str, Any], want: int | None
) -> None:
    listed, _ = await _capture(
        policies_pb2.ListSubaccountPoliciesResponse(),
        "list_subaccount_policies",
        default_sub,
        **kwargs,
    )
    got, _ = await _capture(
        policies_pb2.GetSubaccountPolicyResponse(policy=_sub_policy()),
        "get_subaccount_policy",
        default_sub,
        policy_id=format_public_id("policy", POLICY_ID),
        **kwargs,
    )
    for request in (listed, got):
        if want is None:
            assert not request.HasField("subaccount_id")
        else:
            assert request.subaccount_id == want


@pytest.mark.asyncio
@pytest.mark.parametrize("policy_id", [format_public_id("policy", POLICY_ID), POLICY_ID])
async def test_get_subaccount_policy_sends_its_policy_id_and_reads_the_policy(
    policy_id: str | int,
) -> None:
    request, result = await _capture(
        policies_pb2.GetSubaccountPolicyResponse(policy=_sub_policy()),
        "get_subaccount_policy",
        policy_id=policy_id,
    )
    assert request.policy_id == POLICY_ID
    assert not request.HasField("subaccount_id")
    assert isinstance(result, SubaccountPolicy)
    assert result.id == format_public_id("policy", POLICY_ID)


# --- API-key policies ------------------------------------------------------


@pytest.mark.asyncio
async def test_list_api_policies_sends_no_key_when_none_is_named() -> None:
    response = policies_pb2.ListApiPoliciesResponse(policies=[_api_policy()])
    request, result = await _capture(response, "list_api_policies")
    assert not request.HasField("key_id")
    assert isinstance(result, ApiPoliciesList)
    assert result.policies == [
        ApiPolicy(
            id=format_public_id("policy", POLICY_ID),
            name="bot",
            actions=["read_subaccount_policies"],
            revision=2,
        )
    ]


@pytest.mark.asyncio
async def test_api_policy_reads_send_the_key_named_and_never_the_default_sub_account() -> None:
    listed, _ = await _capture(
        policies_pb2.ListApiPoliciesResponse(), "list_api_policies", DEFAULT_SUB_ID, key_id=KEY_ID
    )
    assert listed.key_id == KEY_ID
    got, result = await _capture(
        policies_pb2.GetApiPolicyResponse(policy=_api_policy()),
        "get_api_policy",
        DEFAULT_SUB_ID,
        policy_id=format_public_id("policy", POLICY_ID),
        key_id=KEY_ID,
    )
    assert (got.policy_id, got.key_id) == (POLICY_ID, KEY_ID)
    assert isinstance(result, ApiPolicy) and result.id == format_public_id("policy", POLICY_ID)
    plain, _ = await _capture(
        policies_pb2.GetApiPolicyResponse(policy=_api_policy()),
        "get_api_policy",
        DEFAULT_SUB_ID,
        policy_id=POLICY_ID,
    )
    assert not plain.HasField("key_id")


# --- Refused before sending, and the reply's contract ----------------------


@pytest.mark.asyncio
@pytest.mark.parametrize("policy_id", [0, "1", "", "not base58!", None, 1.5])
@pytest.mark.parametrize("call", ["get_subaccount_policy", "get_api_policy"])
async def test_a_policy_id_the_request_cannot_carry_is_refused_before_sending(
    call: str, policy_id: object
) -> None:
    await _refused(call, policy_id=policy_id)


@pytest.mark.asyncio
@pytest.mark.parametrize("call", ["list_subaccount_policies", "get_subaccount_policy"])
async def test_a_sub_account_selector_the_request_cannot_carry_is_refused(call: str) -> None:
    extra = {"policy_id": POLICY_ID} if call.startswith("get") else {}
    await _refused(call, sub_account_id="not base58!", **extra)
    await _refused(
        call, sub_account_id=format_public_id("account", SUB_ID), account="main", **extra
    )


@pytest.mark.asyncio
@pytest.mark.parametrize("call", ["list_api_policies", "get_api_policy"])
@pytest.mark.parametrize("key_id", [7, b"ak_x"])
async def test_a_key_id_that_is_no_string_is_refused_before_sending(
    call: str, key_id: object
) -> None:
    extra = {"policy_id": POLICY_ID} if call.startswith("get") else {}
    await _refused(call, key_id=key_id, **extra)


@pytest.mark.asyncio
@pytest.mark.parametrize(
    ("call", "response"),
    [
        ("get_subaccount_policy", policies_pb2.GetSubaccountPolicyResponse(policy=_sub_policy(8))),
        ("get_api_policy", policies_pb2.GetApiPolicyResponse(policy=_api_policy(8))),
        ("get_subaccount_policy", policies_pb2.GetSubaccountPolicyResponse()),
        ("get_api_policy", policies_pb2.GetApiPolicyResponse()),
    ],
    ids=["sub-other-policy", "api-other-policy", "sub-no-policy", "api-no-policy"],
)
async def test_a_get_reply_naming_another_policy_or_none_breaks_the_contract(
    call: str, response: Any
) -> None:
    with pytest.raises(PolyesterResponseContractError):
        await _capture(response, call, policy_id=POLICY_ID)


# --- Over the wire, on both clients -----------------------------------------

PATHS = {
    "list_subaccount_policies": (
        "/auth.v1.PolicyService/ListSubaccountPolicies",
        policies_pb2.ListSubaccountPoliciesResponse(policies=[_sub_policy()]),
    ),
    "get_subaccount_policy": (
        "/auth.v1.PolicyService/GetSubaccountPolicy",
        policies_pb2.GetSubaccountPolicyResponse(policy=_sub_policy()),
    ),
    "list_api_policies": (
        "/auth.v1.PolicyService/ListApiPolicies",
        policies_pb2.ListApiPoliciesResponse(policies=[_api_policy()]),
    ),
    "get_api_policy": (
        "/auth.v1.PolicyService/GetApiPolicy",
        policies_pb2.GetApiPolicyResponse(policy=_api_policy()),
    ),
}


async def _server(answer: str) -> tuple[MockHttpServer, list[str]]:
    seen: list[str] = []

    async def handler(req: ParsedRequest) -> HttpScript:
        seen.append(req.path)
        path, response = PATHS[answer]
        if req.path != path:
            return HttpScript.not_found()
        return connect_proto_response(response.SerializeToString())

    return await MockHttpServer.spawn(handler), seen


def _kwargs(call: str) -> dict[str, Any]:
    return {"policy_id": format_public_id("policy", POLICY_ID)} if call.startswith("get") else {}


@pytest.mark.asyncio
@pytest.mark.parametrize("call", list(PATHS))
async def test_each_read_calls_its_rpc_with_an_api_key(call: str) -> None:
    http, seen = await _server(call)
    creds = make_test_credentials()
    client = AsyncPolyester(
        api_url=http.base_url,
        api_key_id=creds.key_id,
        api_private_key=creds.private_key,
        hydrate_catalogs=False,
    )
    try:
        result = await getattr(client.policies, call)(**_kwargs(call))
    finally:
        await client.aclose()
        await http.aclose()
    assert seen == [PATHS[call][0]]
    policies = getattr(result, "policies", [result])
    assert [p.id for p in policies] == [format_public_id("policy", POLICY_ID)]


@pytest.mark.asyncio
async def test_a_refused_read_raises_as_any_read_does() -> None:
    async def handler(req: ParsedRequest) -> HttpScript:
        return HttpScript.raw(
            403,
            headers=[("Content-Type", "application/json")],
            body=json.dumps({"code": "permission_denied", "message": "denied"}).encode(),
        )

    http = await MockHttpServer.spawn(handler)
    creds = make_test_credentials()
    client = AsyncPolyester(
        api_url=http.base_url,
        api_key_id=creds.key_id,
        api_private_key=creds.private_key,
        hydrate_catalogs=False,
    )
    try:
        with pytest.raises(PolyesterAuthError):
            await client.policies.list_api_policies()
    finally:
        await client.aclose()
        await http.aclose()


def test_the_sync_client_reads_policies_alike() -> None:
    capture = CaptureUnary(policies_pb2.ListSubaccountPoliciesResponse(policies=[_sub_policy()]))
    with (
        patch("polyester.services.policies.unary_auth_decoded", capture),
        Polyester(
            api_url="http://127.0.0.1:9",
            hydrate_catalogs=False,
            default_sub_account_id=format_public_id("account", DEFAULT_SUB_ID),
        ) as client,
    ):
        listed = client.policies.list_subaccount_policies()
        assert capture.request.subaccount_id == DEFAULT_SUB_ID
        assert [p.id for p in listed.policies] == [format_public_id("policy", POLICY_ID)]
        capture.response = policies_pb2.GetApiPolicyResponse(policy=_api_policy())
        got = client.policies.get_api_policy(policy_id=POLICY_ID, key_id=KEY_ID)
        assert capture.request.key_id == KEY_ID and got.id == format_public_id("policy", POLICY_ID)
        for name in ("get_subaccount_policy", "list_api_policies"):
            assert callable(getattr(client.policies, name))
