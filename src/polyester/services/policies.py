from __future__ import annotations

from polyester.catalogs import CatalogManager
from polyester.codecs.decode.policies import api_policy_from_proto, subaccount_policy_from_proto
from polyester.codecs.orders import parse_optional_subaccount_id
from polyester.codecs.public_id import id_text, id_value
from polyester.codecs.realtime_decode import (
    decode_api_policy_bytes,
    decode_subaccount_policy_bytes,
)
from polyester.errors import PolyesterResponseContractError, PolyesterValidationError
from polyester.gen.auth.v1.policies_connect import PolicyServiceClient
from polyester.gen.auth.v1.policies_pb2 import (
    GetApiPolicyRequest,
    GetApiPolicyResponse,
    GetSubaccountPolicyRequest,
    GetSubaccountPolicyResponse,
    ListApiPoliciesRequest,
    ListApiPoliciesResponse,
    ListSubaccountPoliciesRequest,
    ListSubaccountPoliciesResponse,
)
from polyester.models.policies import (
    ApiPoliciesList,
    ApiPolicy,
    SubaccountPoliciesList,
    SubaccountPolicy,
)
from polyester.realtime.client import AsyncRealtimeClient, AsyncSubscription
from polyester.realtime.events import SubscriptionEvent
from polyester.services._base import BaseService
from polyester.services._echo import echoed
from polyester.services._generated import unary_auth_decoded
from polyester.services._realtime_subscribe import subscribe_account_proto
from polyester.services._scope import AccountScope, ScopedSubAccountMixin


def _key_id(key_id: object) -> str:
    """An API-key policy read's ``key_id``, sent as given; the server checks
    its form (``ak_`` and 32 lowercase hex digits)."""
    if not isinstance(key_id, str):
        raise PolyesterValidationError(f"key_id must be a string, not {type(key_id).__name__}")
    return key_id


class AsyncPoliciesService(ScopedSubAccountMixin, BaseService):
    """Sub-account and API-key policies (``auth.v1.PolicyService``): their
    list and get reads, and realtime subscriptions to their updates. Policy
    writes take an interactive session and are not wrapped."""

    def __init__(
        self,
        transport,
        *,
        default_account_id: str | int | None = None,
        realtime: AsyncRealtimeClient | None = None,
        default_sub_account_id: str | None = None,
        catalogs: CatalogManager | None = None,
    ) -> None:
        super().__init__(transport)
        self._default_account_id = default_account_id
        self._realtime = realtime
        self._default_sub_account_id = default_sub_account_id
        self._catalogs = catalogs

    def _sub_account_context(
        self, sub_account_id: str | int | None, account: AccountScope | None
    ) -> int | None:
        return parse_optional_subaccount_id(
            self._resolve_sub_account_id(sub_account_id, account=account)
        )

    async def list_subaccount_policies(
        self,
        *,
        account: AccountScope | None = None,
        sub_account_id: str | int | None = None,
    ) -> SubaccountPoliciesList:
        """The sub-account policies the caller may read, for loading them at
        start-up or after a gap in :meth:`subscribe_subaccount_policies`.

        An API key needs ``READ_SUBACCOUNT_POLICIES``. Without a sub-account
        (``account="main"``, or no default sub-account), the policies the
        caller's main account owns are listed. With one (``account`` /
        ``sub_account_id``, or the client's default sub-account), a current
        member reads the policy attached to that sub-account, and the owner
        still sees every policy their main account owns. A key scoped to a
        sub-account sees only the policy attached to it.
        """
        request = ListSubaccountPoliciesRequest()
        sub = self._sub_account_context(sub_account_id, account)
        if sub is not None:
            request.subaccount_id = sub
        catalogs = self._catalogs

        def decode(msg: ListSubaccountPoliciesResponse) -> SubaccountPoliciesList:
            return SubaccountPoliciesList(
                policies=[
                    subaccount_policy_from_proto(item, catalogs, "ListSubaccountPolicies")
                    for item in msg.policies
                ]
            )

        return await unary_auth_decoded(
            self._transport,
            PolicyServiceClient,
            lambda client, req: client.list_subaccount_policies(req),
            request,
            decode,
        )

    async def get_subaccount_policy(
        self,
        *,
        policy_id: str | int,
        account: AccountScope | None = None,
        sub_account_id: str | int | None = None,
    ) -> SubaccountPolicy:
        """One sub-account policy by its ID (a public ID or an ``int``).

        An API key needs ``READ_SUBACCOUNT_POLICIES``. Without a sub-account,
        the policy must be owned by the caller's main account; with one, as
        for :meth:`list_subaccount_policies`, a current member may read the
        policy attached to that sub-account. A ``policy_id`` that names no ID
        is refused with :class:`~polyester.errors.PolyesterValidationError`
        before sending.
        """
        request = GetSubaccountPolicyRequest(
            policy_id=id_value(GetSubaccountPolicyRequest, "policy_id", policy_id)
        )
        sub = self._sub_account_context(sub_account_id, account)
        if sub is not None:
            request.subaccount_id = sub
        catalogs = self._catalogs

        def decode(msg: GetSubaccountPolicyResponse) -> SubaccountPolicy:
            if not msg.HasField("policy"):
                raise PolyesterResponseContractError("GetSubaccountPolicy", "missing policy")
            return subaccount_policy_from_proto(msg.policy, catalogs)

        return await unary_auth_decoded(
            self._transport,
            PolicyServiceClient,
            lambda client, req: client.get_subaccount_policy(req),
            request,
            echoed(
                "GetSubaccountPolicy",
                "policy_id",
                id_text(request, "policy_id"),
                lambda msg: id_text(msg.policy, "id") if msg.HasField("policy") else None,
                decode,
            ),
        )

    async def list_api_policies(self, *, key_id: str | None = None) -> ApiPoliciesList:
        """The API-key policies the caller may read, for loading them at
        start-up or after a gap in :meth:`subscribe_api_policies`.

        An API key needs ``READ_API_POLICIES``. Without ``key_id``, the
        policies the caller's main account owns are listed; ``key_id`` names
        an API key (``ak_...``) for delegated administration. A key scoped to
        a sub-account sees only the policies attached to that sub-account's
        keys. This read takes no sub-account.
        """
        request = ListApiPoliciesRequest()
        if key_id is not None:
            request.key_id = _key_id(key_id)
        catalogs = self._catalogs

        def decode(msg: ListApiPoliciesResponse) -> ApiPoliciesList:
            return ApiPoliciesList(
                policies=[
                    api_policy_from_proto(item, catalogs, "ListApiPolicies")
                    for item in msg.policies
                ]
            )

        return await unary_auth_decoded(
            self._transport,
            PolicyServiceClient,
            lambda client, req: client.list_api_policies(req),
            request,
            decode,
        )

    async def get_api_policy(self, *, policy_id: str | int, key_id: str | None = None) -> ApiPolicy:
        """One API-key policy by its ID (a public ID or an ``int``).

        An API key needs ``READ_API_POLICIES``. Without ``key_id``, the policy
        must be owned by the caller's main account; ``key_id`` names an API
        key for delegated administration, as for :meth:`list_api_policies`.
        A ``policy_id`` that names no ID is refused with
        :class:`~polyester.errors.PolyesterValidationError` before sending.
        """
        request = GetApiPolicyRequest(
            policy_id=id_value(GetApiPolicyRequest, "policy_id", policy_id)
        )
        if key_id is not None:
            request.key_id = _key_id(key_id)
        catalogs = self._catalogs

        def decode(msg: GetApiPolicyResponse) -> ApiPolicy:
            if not msg.HasField("policy"):
                raise PolyesterResponseContractError("GetApiPolicy", "missing policy")
            return api_policy_from_proto(msg.policy, catalogs)

        return await unary_auth_decoded(
            self._transport,
            PolicyServiceClient,
            lambda client, req: client.get_api_policy(req),
            request,
            echoed(
                "GetApiPolicy",
                "policy_id",
                id_text(request, "policy_id"),
                lambda msg: id_text(msg.policy, "id") if msg.HasField("policy") else None,
                decode,
            ),
        )

    async def subscribe_subaccount_policies(
        self,
        *,
        account_id: str | int | None = None,
    ) -> AsyncSubscription[SubscriptionEvent[SubaccountPolicy]]:
        """Updates of the account's own sub-account policies. An API key needs
        ``READ_SUBACCOUNT_POLICIES``; a token refusal raises with the read's
        own error code. Records reached through a delegated sub-account role stream on a separate
        channel for signed-in sessions only; an API key cannot subscribe to it.
        """
        return await subscribe_account_proto(
            self._realtime,
            channel_template="private:auth:subaccount-policies:{account_id}:proto",
            account_id=account_id,
            default_account_id=self._default_account_id,
            decode=decode_subaccount_policy_bytes,
        )

    async def subscribe_api_policies(
        self,
        *,
        account_id: str | int | None = None,
    ) -> AsyncSubscription[SubscriptionEvent[ApiPolicy]]:
        """Updates of the account's own API-key policies. An API key needs
        ``READ_API_POLICIES``; a token refusal raises with the read's own
        error code. Records reached through a delegated sub-account role stream on a separate
        channel for signed-in sessions only; an API key cannot subscribe to it.
        """
        return await subscribe_account_proto(
            self._realtime,
            channel_template="private:auth:api-policies:{account_id}:proto",
            account_id=account_id,
            default_account_id=self._default_account_id,
            decode=decode_api_policy_bytes,
        )
