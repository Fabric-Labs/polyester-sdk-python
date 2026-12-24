from __future__ import annotations

import re
from dataclasses import dataclass, field
from typing import Any

from google.protobuf.message import DecodeError

from polyester.auth import ApiKeyCredentials
from polyester.codecs.contract_limits import contract_string_pattern
from polyester.codecs.decode.withdraw import (
    wallet_balances_from_proto,
    withdraw_destination_validation_from_proto,
    withdraw_intent_from_proto,
)
from polyester.codecs.orders import parse_optional_subaccount_id
from polyester.codecs.refusal_codes import (
    INVALID_AMOUNT,
    INVALID_DESTINATION_ADDRESS,
    INVALID_DESTINATION_CHAIN,
    INVALID_REQUEST,
    INVALID_SUBACCOUNT_ID,
    attempt,
    first_handler,
    first_schema,
    first_unsendable,
    handler_refusal,
    nul_refusal,
    raise_first,
    service_schema_refusal,
)
from polyester.codecs.scalars import UINT64_MAX, exact_integer
from polyester.codecs.withdraw import (
    _zero_integer,
    new_trading_withdraw_nonce,
    trading_withdraw_payload_refusal,
    trading_withdraw_payload_to_proto,
)
from polyester.errors import PolyesterAuthError, PolyesterValidationError
from polyester.gen.chain.withdraw.v1 import withdraw_pb2
from polyester.gen.chain.withdraw.v1.withdraw_connect import WithdrawServiceClient
from polyester.models import WalletBalances, WithdrawDestinationValidation, WithdrawIntentResult
from polyester.services._base import BaseService
from polyester.services._generated import unary_auth_decoded
from polyester.services._scope import AccountScope, ScopedSubAccountMixin
from polyester.types.money import AssetAmount


def _u128_value(value) -> int:
    return (int(value.hi) << 64) | int(value.lo)


def _prepared_request_refusal(
    request: withdraw_pb2.CreateTradingWithdrawRequest,
) -> PolyesterValidationError | None:
    """The refusal of a prepared request the withdraw API would refuse, for
    the first mistake it meets: the request's schema (the payload, then
    ``payload_signature``; ``ERROR_CODE_INVALID_REQUEST`` with the field's
    violation), then its handler (the destination chain, the amount, the
    nonce, then an external destination address)."""
    req = type(request)
    if not request.HasField("payload"):
        return service_schema_refusal(
            "prepared withdraw request is missing payload", "payload", "required", request=req
        )
    payload = request.payload
    action_message = "prepared withdraw request has unknown action"
    if payload.action == withdraw_pb2.ACTION_UNSPECIFIED:
        return service_schema_refusal(action_message, "payload.action", "required", request=req)
    if payload.action not in withdraw_pb2.TradingWithdrawAction.values():
        return service_schema_refusal(
            action_message, "payload.action", "enum.defined_only", request=req
        )
    amount_message = "prepared withdraw request has invalid amount_e18"
    nonce_message = "prepared withdraw request has invalid nonce"
    schema = (
        (
            payload.asset_id == 0,
            "prepared withdraw request has invalid asset_id",
            "asset_id",
            "uint32.gt",
        ),
        (not payload.HasField("amount_e18"), amount_message, "amount_e18", "required"),
        (
            payload.deadline_ts_sec == 0,
            "prepared withdraw request has invalid deadline_ts_sec",
            "deadline_ts_sec",
            "uint64.gt",
        ),
        (not payload.HasField("nonce"), nonce_message, "nonce", "required"),
        (
            not payload.idempotency_key,
            "prepared withdraw request is missing idempotency_key",
            "idempotency_key",
            "string.min_len",
        ),
    )
    for refused, message, field_name, rule in schema:
        if refused:
            return service_schema_refusal(message, f"payload.{field_name}", rule, request=req)
    if not request.payload_signature:
        return service_schema_refusal(
            "prepared withdraw request is missing payload_signature",
            "payload_signature",
            "bytes.min_len",
            request=req,
        )
    external = payload.action == withdraw_pb2.TO_EXTERNAL_CHAIN
    handler = (
        (
            not external and payload.destination_chain_id != 0,
            "prepared funding withdraw must have destination_chain_id=0",
            INVALID_DESTINATION_CHAIN,
        ),
        (
            external and payload.destination_chain_id == 0,
            "prepared external withdraw has invalid destination_chain_id",
            INVALID_DESTINATION_CHAIN,
        ),
        (_u128_value(payload.amount_e18) == 0, amount_message, INVALID_AMOUNT),
        (_u128_value(payload.nonce) == 0, nonce_message, INVALID_REQUEST),
        (
            external and not payload.destination_address.strip(),
            "prepared external withdraw is missing destination_address",
            INVALID_DESTINATION_ADDRESS,
        ),
    )
    for refused, message, code in handler:
        if refused:
            return handler_refusal(message, code)
    return None


def _validate_prepared_request(request: withdraw_pb2.CreateTradingWithdrawRequest) -> None:
    refusal = _prepared_request_refusal(request)
    if refusal is not None:
        raise refusal


# The contract's pattern for a wallet withdraw's signer_wallet: a 0x-prefixed
# 20-byte hex address, either case of hex digit.
SIGNER_WALLET_PATTERN = contract_string_pattern(
    withdraw_pb2.CreateWalletTradingWithdrawRequest, "signer_wallet"
)
_SIGNER_WALLET = re.compile(SIGNER_WALLET_PATTERN)


def _signer_wallet_refusal(signer_wallet: object) -> PolyesterValidationError | None:
    """The refusal of a wallet withdraw's ``signer_wallet`` that breaks the
    contract's pattern (an empty one included), which the API's request schema
    refuses after the payload and before ``payload_signature``. One that is no
    string can't be sent at all. The violation carries the server's own text."""
    if not isinstance(signer_wallet, str):
        return PolyesterValidationError("signer_wallet must be a string")
    if _SIGNER_WALLET.fullmatch(signer_wallet) is not None:
        return None
    return service_schema_refusal(
        f"signer_wallet must match {SIGNER_WALLET_PATTERN}",
        "signer_wallet",
        "string.pattern",
        request=withdraw_pb2.CreateWalletTradingWithdrawRequest,
    )


def _signature_refusal(
    payload_signature: bytes, request: Any = withdraw_pb2.CreateTradingWithdrawRequest
) -> PolyesterValidationError | None:
    """The refusal of an empty ``payload_signature``, which the API's request
    schema refuses after the payload."""
    if payload_signature:
        return None
    return service_schema_refusal(
        "payload_signature is required for trading withdraw",
        "payload_signature",
        "bytes.min_len",
        request=request,
    )


def _external_address_refusal(destination_address: str) -> PolyesterValidationError | None:
    """The refusal of an external withdraw without a destination address,
    which the API's handler makes last, when it checks the whitelist."""
    if destination_address:
        return None
    return handler_refusal(
        "destination_address is required for external-chain withdraw",
        INVALID_DESTINATION_ADDRESS,
    )


@dataclass(frozen=True, slots=True)
class PreparedTradingWithdraw:
    """Immutable, persistable API-key-signed trading withdraw request."""

    _request_bytes: bytes = field(repr=False)

    @classmethod
    def from_request_bytes(cls, request_bytes: bytes) -> PreparedTradingWithdraw:
        if not isinstance(request_bytes, bytes):
            raise TypeError("request_bytes must be bytes")
        request = withdraw_pb2.CreateTradingWithdrawRequest()
        try:
            request.ParseFromString(request_bytes)
        except DecodeError as exc:
            raise PolyesterValidationError(f"invalid prepared withdraw bytes: {exc}") from exc
        _validate_prepared_request(request)
        return cls(request.SerializeToString(deterministic=True))

    @classmethod
    def _from_request(
        cls, request: withdraw_pb2.CreateTradingWithdrawRequest
    ) -> PreparedTradingWithdraw:
        _validate_prepared_request(request)
        return cls(request.SerializeToString(deterministic=True))

    def _request(self) -> withdraw_pb2.CreateTradingWithdrawRequest:
        request = withdraw_pb2.CreateTradingWithdrawRequest()
        request.ParseFromString(self._request_bytes)
        return request

    @property
    def request_bytes(self) -> bytes:
        return self._request_bytes

    @property
    def deterministic_payload_bytes(self) -> bytes:
        return self._request().payload.SerializeToString(deterministic=True)

    @property
    def payload_signature(self) -> bytes:
        return bytes(self._request().payload_signature)


class AsyncWithdrawService(ScopedSubAccountMixin, BaseService):
    """Trading withdraw intents (trading → funding or external chain)."""

    def __init__(self, transport, default_sub_account_id: str | None) -> None:
        super().__init__(transport)
        self._default_sub_account_id = default_sub_account_id

    def _credentials(self) -> ApiKeyCredentials:
        credentials = getattr(self._transport, "credentials", None)
        if credentials is None:
            raise PolyesterAuthError(
                "Preparing an API-key withdraw requires Polyester API-key credentials"
            )
        return credentials

    def _prepare_api_key(
        self,
        *,
        action: str,
        asset_id: int,
        quantity: str | AssetAmount,
        idempotency_key: str,
        destination_chain_id: int = 0,
        destination_address: str = "",
        amount_scale: int | None = None,
        deadline_ts_sec: int | None = None,
        nonce: str | int | None = None,
    ) -> PreparedTradingWithdraw:
        resolved_nonce = new_trading_withdraw_nonce() if nonce is None else nonce
        payload = trading_withdraw_payload_to_proto(
            action=action,
            asset_id=asset_id,
            amount=quantity,
            idempotency_key=idempotency_key,
            destination_chain_id=destination_chain_id,
            deadline_ts_sec=deadline_ts_sec,
            nonce=resolved_nonce,
            destination_address=destination_address,
            amount_scale=amount_scale,
        )
        if action == "to_external_chain" and not destination_address.strip():
            # The handler checks the address last, after the payload's checks.
            raise handler_refusal(
                "destination_address is required for external-chain withdraw",
                INVALID_DESTINATION_ADDRESS,
            )
        payload_bytes = payload.SerializeToString(deterministic=True)
        request = withdraw_pb2.CreateTradingWithdrawRequest(
            payload=payload,
            payload_signature=self._credentials().sign_payload(payload_bytes),
        )
        return PreparedTradingWithdraw._from_request(request)

    def prepare_api_key_to_funding(
        self,
        *,
        asset_id: int,
        quantity: str | AssetAmount,
        idempotency_key: str,
        destination_address: str = "",
        amount_scale: int | None = None,
        deadline_ts_sec: int | None = None,
        nonce: str | int | None = None,
    ) -> PreparedTradingWithdraw:
        """Build and sign once; persist before submission or retry.

        ``nonce`` (1 to 2**128 - 1) and ``deadline_ts_sec`` (Unix seconds, 1 to
        2**64 - 1) are an ``int`` or a string of decimal digits, signed exactly
        as given. A ``float``, ``bool``, ``Decimal`` or any other string raises
        ``PolyesterValidationError`` before anything is signed. Left out, the
        nonce is random and the deadline is five minutes from now.
        """
        return self._prepare_api_key(
            action="to_funding",
            asset_id=asset_id,
            quantity=quantity,
            idempotency_key=idempotency_key,
            destination_address=destination_address,
            amount_scale=amount_scale,
            deadline_ts_sec=deadline_ts_sec,
            nonce=nonce,
        )

    def prepare_api_key_to_external_chain(
        self,
        *,
        asset_id: int,
        quantity: str | AssetAmount,
        destination_chain_id: int,
        destination_address: str,
        idempotency_key: str,
        amount_scale: int | None = None,
        deadline_ts_sec: int | None = None,
        nonce: str | int | None = None,
    ) -> PreparedTradingWithdraw:
        return self._prepare_api_key(
            action="to_external_chain",
            asset_id=asset_id,
            quantity=quantity,
            idempotency_key=idempotency_key,
            destination_chain_id=destination_chain_id,
            destination_address=destination_address,
            amount_scale=amount_scale,
            deadline_ts_sec=deadline_ts_sec,
            nonce=nonce,
        )

    prepare_api_key_to_external = prepare_api_key_to_external_chain

    async def submit_prepared(self, prepared: PreparedTradingWithdraw) -> WithdrawIntentResult:
        """Submit the exact request that was prepared or restored.

        While :func:`~polyester.errors.mutation_outcome_unknown` is true of the
        answer (``ERROR_CODE_CONFLICT`` and ``ERROR_CODE_SUPPLY_UNAVAILABLE``
        among others), submit the same prepared request again: its idempotency
        key returns the withdrawal an earlier attempt made. Never prepare a new
        one for it.
        """
        if not isinstance(prepared, PreparedTradingWithdraw):
            raise TypeError("prepared must be PreparedTradingWithdraw")
        return await self._create_trading_withdraw(prepared._request())

    async def create_api_key_to_funding(
        self,
        *,
        asset_id: int,
        quantity: str | AssetAmount,
        idempotency_key: str,
        destination_address: str = "",
        amount_scale: int | None = None,
        deadline_ts_sec: int | None = None,
        nonce: str | int | None = None,
    ) -> WithdrawIntentResult:
        """Prepare with :meth:`prepare_api_key_to_funding`, then submit it."""
        return await self.submit_prepared(
            self.prepare_api_key_to_funding(
                asset_id=asset_id,
                quantity=quantity,
                idempotency_key=idempotency_key,
                destination_address=destination_address,
                amount_scale=amount_scale,
                deadline_ts_sec=deadline_ts_sec,
                nonce=nonce,
            )
        )

    async def create_api_key_to_external_chain(
        self,
        *,
        asset_id: int,
        quantity: str | AssetAmount,
        destination_chain_id: int,
        destination_address: str,
        idempotency_key: str,
        amount_scale: int | None = None,
        deadline_ts_sec: int | None = None,
        nonce: str | int | None = None,
    ) -> WithdrawIntentResult:
        """Prepare with :meth:`prepare_api_key_to_external_chain`, then submit it."""
        return await self.submit_prepared(
            self.prepare_api_key_to_external_chain(
                asset_id=asset_id,
                quantity=quantity,
                destination_chain_id=destination_chain_id,
                destination_address=destination_address,
                idempotency_key=idempotency_key,
                amount_scale=amount_scale,
                deadline_ts_sec=deadline_ts_sec,
                nonce=nonce,
            )
        )

    create_api_key_to_external = create_api_key_to_external_chain

    async def validate_destination(
        self,
        *,
        destination_chain_id: int,
        destination_address: str,
    ) -> WithdrawDestinationValidation:
        """Check one external-chain destination without creating a withdraw.

        Use for form feedback before Trading → external submission; create RPCs
        remain authoritative. An API key needs ``READ_WITHDRAW_VALIDATION`` on
        its policy; ``EXTERNAL_WITHDRAW`` alone no longer allows this check.
        It moves no value, so retrying it is safe.

        ``destination_chain_id`` is the Polyester chain ID of the destination
        network, ``chain_id`` of a chain in
        ``zipper.get_deposit_withdraw_config()``, not its native chain ID
        (``native_chain_id``, such as ``11155111``): a native chain ID answers
        ``valid=False`` with ``code`` ``"unsupported_chain"``. Every withdrawal
        to an external chain takes the same ID and refuses another with
        ``ERROR_CODE_INVALID_DESTINATION_CHAIN``, which is not retryable.
        """
        chain_id, chain_refusal = attempt(
            exact_integer,
            destination_chain_id,
            "destination_chain_id",
            min_value=1,
            max_value=UINT64_MAX,
            allow_str=True,
        )
        if chain_refusal is not None and _zero_integer(
            destination_chain_id, "destination_chain_id", allow_str=True
        ):
            chain_refusal = service_schema_refusal(
                str(chain_refusal),
                "destination_chain_id",
                "uint64.gt",
                request=withdraw_pb2.ValidateWithdrawDestinationRequest,
            )
        address_refusal: PolyesterValidationError | None = None
        if not destination_address:
            address_refusal = service_schema_refusal(
                "destination_address is required",
                "destination_address",
                "string.min_len",
                request=withdraw_pb2.ValidateWithdrawDestinationRequest,
            )
        elif not str(destination_address).strip():
            # Blank passes the schema; the SDK refuses it, as before.
            address_refusal = PolyesterValidationError("destination_address is required")
        raise_first(
            first_unsendable(chain_refusal, address_refusal),
            first_schema(chain_refusal, address_refusal),
            nul_refusal(destination_address, "destination_address"),
        )
        request = withdraw_pb2.ValidateWithdrawDestinationRequest(
            destination_chain_id=chain_id,
            destination_address=str(destination_address),
        )
        return await unary_auth_decoded(
            self._transport,
            WithdrawServiceClient,
            lambda client, req: client.validate_withdraw_destination(req),
            request,
            withdraw_destination_validation_from_proto,
        )

    async def get_wallet_balances(
        self,
        *,
        account: AccountScope | None = None,
        sub_account_id: str | int | None = None,
    ) -> WalletBalances:
        """zTokens the account's smart account wallet holds, read live from
        Polyester Chain.

        A withdrawal Zipper rejects is refunded there, net of its kept fee, as
        zTokens: its flow ends ``refunded``. ``sub_account_id`` (or the
        client's default) selects a sub-account; none reads the main account.
        An API key needs ``READ_BALANCES`` on its policy. A read can be
        incomplete: the zTokens whose balance could not be read are listed in
        ``unavailable_assets``, with an unknown balance, never zero (see
        :class:`~polyester.models.WalletBalances`). When no balance can be read
        at all, it raises a retryable ``unavailable`` error; an account without
        a wallet is refused ``failed_precondition``
        (``SOURCE_SMART_ACCOUNT_UNAVAILABLE``).
        """
        request = withdraw_pb2.GetWalletBalancesRequest()
        parsed_sub = parse_optional_subaccount_id(
            self._resolve_sub_account_id(sub_account_id, account=account)
        )
        if parsed_sub is not None:
            request.subaccount_id = parsed_sub
        return await unary_auth_decoded(
            self._transport,
            WithdrawServiceClient,
            lambda client, req: client.get_wallet_balances(req),
            request,
            wallet_balances_from_proto,
        )

    async def create_to_funding(
        self,
        *,
        asset_id: int,
        quantity: str | AssetAmount,
        payload_signature: bytes,
        idempotency_key: str,
        nonce: str | int,
        account: AccountScope | None = None,
        sub_account_id: str | int | None = None,
        destination_address: str = "",
        amount_scale: int | None = None,
        deadline_ts_sec: int | None = None,
    ) -> WithdrawIntentResult:
        """Move trading balance to funding using the authenticated API key's scope.

        Per-call account selectors are unsupported. The SDK's default subaccount
        applies to wallet withdrawals, not this API-key request.
        """
        self._validate_api_key_scope(account, sub_account_id)
        payload, refusal = trading_withdraw_payload_refusal(
            action="to_funding",
            asset_id=asset_id,
            amount=quantity,
            idempotency_key=idempotency_key,
            deadline_ts_sec=deadline_ts_sec,
            nonce=nonce,
            destination_address=destination_address,
            amount_scale=amount_scale,
            deadline_required=True,
        )
        raise_first(
            first_unsendable(refusal),
            first_schema(refusal, _signature_refusal(payload_signature)),
            first_handler(refusal),
        )
        request = withdraw_pb2.CreateTradingWithdrawRequest(
            payload=payload,
            payload_signature=payload_signature,
        )
        return await self._create_trading_withdraw(request)

    async def create_to_external_chain(
        self,
        *,
        asset_id: int,
        quantity: str | AssetAmount,
        payload_signature: bytes,
        destination_chain_id: int,
        destination_address: str,
        idempotency_key: str,
        nonce: str | int,
        account: AccountScope | None = None,
        sub_account_id: str | int | None = None,
        amount_scale: int | None = None,
        deadline_ts_sec: int | None = None,
    ) -> WithdrawIntentResult:
        """Withdraw using the API key's scope; SDK default subaccounts do not route this call."""
        self._validate_api_key_scope(account, sub_account_id)
        payload, refusal = trading_withdraw_payload_refusal(
            action="to_external_chain",
            asset_id=asset_id,
            amount=quantity,
            idempotency_key=idempotency_key,
            destination_chain_id=destination_chain_id,
            deadline_ts_sec=deadline_ts_sec,
            nonce=nonce,
            destination_address=destination_address,
            amount_scale=amount_scale,
            deadline_required=True,
        )
        raise_first(
            first_unsendable(refusal),
            first_schema(refusal, _signature_refusal(payload_signature)),
            # The API checks the address against the whitelist, after the
            # payload's own checks.
            first_handler(refusal, _external_address_refusal(destination_address)),
        )
        request = withdraw_pb2.CreateTradingWithdrawRequest(
            payload=payload,
            payload_signature=payload_signature,
        )
        return await self._create_trading_withdraw(request)

    @staticmethod
    def _validate_api_key_scope(
        account: AccountScope | None, sub_account_id: str | int | None
    ) -> None:
        if account is not None or sub_account_id is not None:
            raise PolyesterValidationError(
                "API-key withdrawals use the authenticated key's scope; "
                "account and sub_account_id selectors are unsupported. "
                "Omit them and use a key bound to the intended account, "
                "or use create_wallet_trading_withdraw for wallet scope selection."
            )

    async def create_wallet_trading_withdraw(
        self,
        *,
        action: str,
        asset_id: int,
        amount: str | AssetAmount,
        idempotency_key: str,
        payload_signature: bytes,
        signer_wallet: str,
        account: AccountScope | None = None,
        sub_account_id: str | int | None = None,
        destination_chain_id: int = 0,
        deadline_ts_sec: int | None = None,
        nonce: str | int,
        destination_address: str = "",
        amount_scale: int | None = None,
    ) -> WithdrawIntentResult:
        """Withdraw trading balance with a payload a smart account wallet signed.

        ``signer_wallet`` is the wallet that signed: a 0x-prefixed 20-byte hex
        address, either case of hex digit. Any other, an empty one included,
        raises ``PolyesterValidationError`` with ``ERROR_CODE_INVALID_REQUEST``
        naming ``signer_wallet`` / ``string.pattern`` before sending, as the
        API's request schema refuses it: after the payload's own fields, before
        ``payload_signature`` and every check of the API's handler. One that is
        no string, such as ``None``, can't be sent: it raises
        ``PolyesterValidationError`` with no code (``signer_wallet must be a
        string``), ahead of every refusal of the API, an empty
        ``idempotency_key`` included.
        """
        sub_id, selection_refusal, sub_refusal = self._handler_sub_account(
            sub_account_id, account=account, malformed_code=INVALID_SUBACCOUNT_ID
        )
        payload, refusal = trading_withdraw_payload_refusal(
            action=action,
            asset_id=asset_id,
            amount=amount,
            idempotency_key=idempotency_key,
            destination_chain_id=destination_chain_id,
            deadline_ts_sec=deadline_ts_sec,
            nonce=nonce,
            destination_address=destination_address,
            amount_scale=amount_scale,
            deadline_required=True,
            request=withdraw_pb2.CreateWalletTradingWithdrawRequest,
        )
        wallet_refusal = _signer_wallet_refusal(signer_wallet)
        raise_first(
            first_unsendable(selection_refusal, refusal, wallet_refusal),
            # The request's fields in the order it declares them: the payload,
            # signer_wallet, then payload_signature.
            first_schema(
                refusal,
                wallet_refusal,
                _signature_refusal(
                    payload_signature, withdraw_pb2.CreateWalletTradingWithdrawRequest
                ),
            ),
            # The API decodes the sub-account before it reads the payload.
            first_handler(sub_refusal, refusal),
        )
        request = withdraw_pb2.CreateWalletTradingWithdrawRequest(
            payload=payload,
            signer_wallet=signer_wallet,
            payload_signature=payload_signature,
        )
        if sub_id:
            request.subaccount_id = sub_id
        return await unary_auth_decoded(
            self._transport,
            WithdrawServiceClient,
            lambda client, req: client.create_wallet_trading_withdraw(req),
            request,
            withdraw_intent_from_proto,
        )

    async def _create_trading_withdraw(
        self,
        request: withdraw_pb2.CreateTradingWithdrawRequest,
    ) -> WithdrawIntentResult:
        return await unary_auth_decoded(
            self._transport,
            WithdrawServiceClient,
            lambda client, req: client.create_trading_withdraw(req),
            request,
            withdraw_intent_from_proto,
        )
