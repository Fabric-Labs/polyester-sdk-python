from __future__ import annotations

from collections.abc import Iterable, Mapping
from typing import Any

from polyester.codecs.contract_limits import contract_repeated_items
from polyester.codecs.decode.guard_signer import (
    batch_sign_from_proto,
    create_wallet_from_proto,
    export_wallet_from_proto,
    rotate_wallet_from_proto,
    sign_protected_action_from_proto,
    status_from_proto,
)
from polyester.codecs.guard_signer import (
    protected_action_args_to_proto,
    protected_action_from_label,
)
from polyester.codecs.orders import parse_optional_subaccount_id
from polyester.codecs.scalars import refuse_item_scope
from polyester.errors import PolyesterValidationError
from polyester.gen.chain.guard.v1.guard_signer_connect import GuardSignerServiceClient
from polyester.gen.chain.guard.v1.guard_signer_pb2 import (
    PROTECTED_ACTION_UNSPECIFIED,
    BatchSignProtectedActionItem,
    BatchSignProtectedActionsRequest,
    CreateGuardSignerWalletRequest,
    ExportGuardSignerWalletRequest,
    GetGuardSignerStatusRequest,
    RotateGuardSignerWalletRequest,
    SignProtectedActionRequest,
)
from polyester.models.guard_signer import (
    BatchSignProtectedActionsResult,
    CreateGuardSignerWalletResult,
    ExportGuardSignerWalletResult,
    GuardApproval,
    GuardSignerStatus,
    RotateGuardSignerWalletResult,
)
from polyester.models.trading import OrderFieldViolation
from polyester.services._base import BaseService
from polyester.services._generated import unary_auth_decoded
from polyester.services._scope import AccountScope, ScopedSubAccountMixin

# The contract's bounds on a batch's actions (repeated min_items and max_items).
BATCH_SIGN_ACTIONS_MIN, BATCH_SIGN_ACTIONS_MAX = contract_repeated_items(
    BatchSignProtectedActionsRequest, "actions"
)
# The guard signer service has no error codes: its request validation answers
# invalid_argument, which the SDK reads as the error's code.
_INVALID_ARGUMENT = "invalid_argument"


def _schema_refusal(
    message: str, violations: list[OrderFieldViolation]
) -> PolyesterValidationError:
    """The mistakes the guard signer contract's request validation refuses:
    its code, and every violation it reports, in its order, each carrying
    protovalidate v1.3.0's native text, as the API sends them. ``message``
    names the first."""
    return PolyesterValidationError(message, code=_INVALID_ARGUMENT, violations=violations)


def _batch_actions(actions: object) -> list[object]:
    """``actions`` as a list, or the refusal of one that is no list of actions
    (a string, bytes, one mapping, or nothing iterable): never read one
    character or key at a time."""
    if isinstance(actions, str | bytes | bytearray | memoryview | Mapping) or not isinstance(
        actions, Iterable
    ):
        raise PolyesterValidationError(
            f"actions must be a list of action mappings, not {type(actions).__name__}"
        )
    return list(actions)


class AsyncGuardSignerService(ScopedSubAccountMixin, BaseService):
    def __init__(self, transport, default_sub_account_id: str | None) -> None:
        super().__init__(transport)
        self._default_sub_account_id = default_sub_account_id

    async def create_wallet(
        self,
        *,
        account: AccountScope | None = None,
        sub_account_id: str | int | None = None,
    ) -> CreateGuardSignerWalletResult:
        request = CreateGuardSignerWalletRequest()
        parsed_sub = parse_optional_subaccount_id(
            self._resolve_sub_account_id(sub_account_id, account=account)
        )
        if parsed_sub is not None:
            request.subaccount_id = parsed_sub
        return await unary_auth_decoded(
            self._transport,
            GuardSignerServiceClient,
            lambda client, req: client.create_guard_signer_wallet(req),
            request,
            create_wallet_from_proto,
        )

    async def get_status(
        self,
        *,
        account: AccountScope | None = None,
        sub_account_id: str | int | None = None,
    ) -> GuardSignerStatus | None:
        """Read Guard Signer status. An API key needs ``READ_GUARD_SIGNER_STATUS``
        and is refused (``AUTH_API_KEY_ACCESS_DENIED``) for a sub-account that
        another main account shares with its own."""
        request = GetGuardSignerStatusRequest()
        parsed_sub = parse_optional_subaccount_id(
            self._resolve_sub_account_id(sub_account_id, account=account)
        )
        if parsed_sub is not None:
            request.subaccount_id = parsed_sub
        return await unary_auth_decoded(
            self._transport,
            GuardSignerServiceClient,
            lambda client, req: client.get_guard_signer_status(req),
            request,
            status_from_proto,
        )

    async def sign_protected_action(
        self,
        *,
        action: str,
        account: AccountScope | None = None,
        sub_account_id: str | int | None = None,
        external_polychain_chain_id: int | None = None,
        external_addresses: list[str] | None = None,
        internal_addresses: list[str] | None = None,
        whitelist_required: bool | None = None,
    ) -> GuardApproval | None:
        request = SignProtectedActionRequest(
            action=protected_action_from_label(action),
            args=protected_action_args_to_proto(
                external_polychain_chain_id=external_polychain_chain_id,
                external_addresses=external_addresses,
                internal_addresses=internal_addresses,
                whitelist_required=whitelist_required,
            ),
        )
        parsed_sub = parse_optional_subaccount_id(
            self._resolve_sub_account_id(sub_account_id, account=account)
        )
        if parsed_sub is not None:
            request.subaccount_id = parsed_sub
        return await unary_auth_decoded(
            self._transport,
            GuardSignerServiceClient,
            lambda client, req: client.sign_protected_action(req),
            request,
            sign_protected_action_from_proto,
        )

    async def batch_sign_protected_actions(
        self,
        *,
        actions: list[dict[str, Any]],
        account: AccountScope | None = None,
        sub_account_id: str | int | None = None,
    ) -> BatchSignProtectedActionsResult:
        """Sign several protected actions in one request, one mapping per
        action. An action that is no mapping is refused with
        ``PolyesterValidationError`` and no code, named under its index
        (``actions[i]: ``), before any action's own fields and the
        sub-account: such a request cannot be built. Nothing is sent.

        ``actions`` that is no list (a string, bytes, one mapping) is refused
        whole, with no code. The contract's rules are checked as the API
        checks them, each with code ``invalid_argument`` and one violation in
        protovalidate's words: 1 to ``BATCH_SIGN_ACTIONS_MAX`` (20) actions
        (``repeated.min_items`` / ``repeated.max_items`` on ``actions``), then
        each action's ``action`` (``required`` on ``actions[i].action``, for a
        missing, ``None``, empty, blank or unspecified one, named
        ``actions[i]: ``). As the API, one refusal lists every such violation
        in that order, its message naming the first. A mistake the request
        cannot carry, such as an unknown action label, comes before them, and
        all come before the sub-account."""
        actions = _batch_actions(actions)  # type: ignore[assignment]
        for index, item in enumerate(actions):
            if not isinstance(item, Mapping):
                raise PolyesterValidationError(
                    f"actions[{index}]: each batch sign protected actions item must be a dict, "
                    f"not {type(item).__name__}"
                )
        items = []
        missing_actions: list[int] = []
        for index, item in enumerate(actions):
            refuse_item_scope(item, "batch_sign_protected_actions")
            label = item.get("action")
            # No label, or an empty or blank one, is no action: sent as
            # unspecified, which the contract refuses as required.
            action = (
                PROTECTED_ACTION_UNSPECIFIED
                if label is None or (isinstance(label, str) and not label.strip())
                else protected_action_from_label(str(label))
            )
            if action == PROTECTED_ACTION_UNSPECIFIED:
                missing_actions.append(index)
            items.append(
                BatchSignProtectedActionItem(
                    action=action,
                    args=protected_action_args_to_proto(
                        external_polychain_chain_id=item.get("external_polychain_chain_id"),
                        external_addresses=item.get("external_addresses"),
                        internal_addresses=item.get("internal_addresses"),
                        whitelist_required=item.get("whitelist_required"),
                    ),
                )
            )
        # Every violation of the request's validation, in its order: the
        # list's bounds, then each action's, by index. The message names the
        # first.
        violations: list[OrderFieldViolation] = []
        messages: list[str] = []
        if len(items) < BATCH_SIGN_ACTIONS_MIN:
            messages.append("batch_sign_protected_actions requires at least one action")
            violations.append(
                OrderFieldViolation(
                    field_path="actions",
                    rule_id="repeated.min_items",
                    message=f"must contain at least {BATCH_SIGN_ACTIONS_MIN} item(s)",
                )
            )
        elif len(items) > BATCH_SIGN_ACTIONS_MAX:
            messages.append(
                f"batch_sign_protected_actions accepts at most {BATCH_SIGN_ACTIONS_MAX} actions; "
                f"received {len(items)}"
            )
            violations.append(
                OrderFieldViolation(
                    field_path="actions",
                    rule_id="repeated.max_items",
                    message=f"must contain no more than {BATCH_SIGN_ACTIONS_MAX} item(s)",
                )
            )
        for index in missing_actions:
            messages.append(f"actions[{index}]: action is required")
            violations.append(
                OrderFieldViolation(
                    field_path=f"actions[{index}].action",
                    rule_id="required",
                    message="value is required",
                )
            )
        if violations:
            raise _schema_refusal(messages[0], violations)
        request = BatchSignProtectedActionsRequest(actions=items)
        parsed_sub = parse_optional_subaccount_id(
            self._resolve_sub_account_id(sub_account_id, account=account)
        )
        if parsed_sub is not None:
            request.subaccount_id = parsed_sub
        return await unary_auth_decoded(
            self._transport,
            GuardSignerServiceClient,
            lambda client, req: client.batch_sign_protected_actions(req),
            request,
            batch_sign_from_proto,
        )

    async def rotate_wallet(
        self,
        *,
        account: AccountScope | None = None,
        sub_account_id: str | int | None = None,
    ) -> RotateGuardSignerWalletResult:
        request = RotateGuardSignerWalletRequest()
        parsed_sub = parse_optional_subaccount_id(
            self._resolve_sub_account_id(sub_account_id, account=account)
        )
        if parsed_sub is not None:
            request.subaccount_id = parsed_sub
        return await unary_auth_decoded(
            self._transport,
            GuardSignerServiceClient,
            lambda client, req: client.rotate_guard_signer_wallet(req),
            request,
            rotate_wallet_from_proto,
        )

    async def export_wallet(
        self,
        *,
        account: AccountScope | None = None,
        sub_account_id: str | int | None = None,
    ) -> ExportGuardSignerWalletResult:
        request = ExportGuardSignerWalletRequest()
        parsed_sub = parse_optional_subaccount_id(
            self._resolve_sub_account_id(sub_account_id, account=account)
        )
        if parsed_sub is not None:
            request.subaccount_id = parsed_sub
        return await unary_auth_decoded(
            self._transport,
            GuardSignerServiceClient,
            lambda client, req: client.export_guard_signer_wallet(req),
            request,
            export_wallet_from_proto,
        )
