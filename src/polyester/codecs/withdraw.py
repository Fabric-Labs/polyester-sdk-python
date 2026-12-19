from __future__ import annotations

import secrets
import time
import uuid
from collections.abc import Callable
from decimal import Decimal
from typing import Any, TypeVar

from polyester.codecs.refusal_codes import (
    INVALID_AMOUNT,
    INVALID_DESTINATION_CHAIN,
    INVALID_REQUEST,
    attempt,
    first_handler,
    first_refusal,
    first_schema,
    first_unsendable,
    handler_refusal,
    nul_refusal,
    service_schema_refusal,
)
from polyester.codecs.scalars import UINT32_MAX, UINT64_MAX, exact_integer
from polyester.errors import PolyesterValidationError, _is_not_positive
from polyester.gen.chain.withdraw.v1 import withdraw_pb2
from polyester.gen.polyester.type.v1 import u128_pb2
from polyester.types.money import (
    AssetAmount,
    resolve_asset_amount_scaled_with_input_scale,
)

R = TypeVar("R")

DEFAULT_TRADING_WITHDRAW_DEADLINE_SECONDS = 5 * 60
UINT128_MAX = 2**128 - 1


def str_to_u128_proto(
    value: str | Decimal | AssetAmount,
    *,
    scale: int | None = None,
    asset_id: int | None = None,
) -> u128_pb2.U128:
    """Encode an amount declared at ``scale`` into exact ledger scale-18 units."""
    big = resolve_asset_amount_scaled_with_input_scale(
        value,
        scale if isinstance(value, AssetAmount) or scale is not None else 18,
        18,
        "amount",
        asset_id=asset_id,
    )
    return u128_pb2.U128(hi=big >> 64, lo=big & ((1 << 64) - 1))


def _nonce_to_u128(value: str | int) -> u128_pb2.U128:
    big = exact_integer(value, "nonce", min_value=1, max_value=UINT128_MAX, allow_str=True)
    return u128_pb2.U128(hi=big >> 64, lo=big & ((1 << 64) - 1))


def trading_withdraw_deadline(value: str | int) -> int:
    """A caller's ``deadline_ts_sec``: an integer or decimal-integer string, 1 to 2**64 - 1."""
    return exact_integer(
        value, "deadline_ts_sec", min_value=1, max_value=UINT64_MAX, allow_str=True
    )


def _default_deadline_ts_sec() -> int:
    now = int(time.time())
    if now < 0:
        raise PolyesterValidationError("system clock is before UNIX_EPOCH")
    return now + DEFAULT_TRADING_WITHDRAW_DEADLINE_SECONDS


def _zero_integer(value: object, field_name: str, *, allow_str: bool = False) -> bool:
    """Whether ``value`` is exactly the integer 0, as :func:`exact_integer`
    reads it (``0``, and ``"0"`` with ``allow_str``)."""
    _, refusal = attempt(
        exact_integer, value, field_name, min_value=0, max_value=0, allow_str=allow_str
    )
    return refusal is None


def _payload_field(
    read: Callable[[], R], value: object, field_name: str, *, allow_str: bool = False
) -> tuple[R | None, PolyesterValidationError | None, bool]:
    """``read()``, a payload field's value, or its refusal and whether the
    value refused is 0."""
    resolved, refusal = attempt(read)
    zero = refusal is not None and _zero_integer(value, field_name, allow_str=allow_str)
    return resolved, refusal, zero


def _payload_schema_refusal(
    refusal: PolyesterValidationError, field: str, rule: str, request: Any
) -> PolyesterValidationError:
    return service_schema_refusal(str(refusal), f"payload.{field}", rule, request=request)


def trading_withdraw_payload_refusal(
    *,
    action: str,
    asset_id: int,
    amount: str | Decimal | AssetAmount,
    idempotency_key: str,
    destination_chain_id: int = 0,
    deadline_ts_sec: str | int | None = None,
    nonce: str | int,
    destination_address: str = "",
    amount_scale: int | None = None,
    deadline_required: bool = False,
    request: Any = withdraw_pb2.CreateTradingWithdrawRequest,
) -> tuple[withdraw_pb2.TradingWithdrawIntentPayload | None, PolyesterValidationError | None]:
    """The payload :func:`trading_withdraw_payload_to_proto` builds, or
    ``None`` and its refusal, held for a service to rank with its own (see
    :func:`~polyester.codecs.refusal_codes.first_refusal`). With
    ``deadline_required`` (a payload signed before the call), a missing
    ``deadline_ts_sec`` is refused rather than set five minutes from now.
    ``request`` is the request that carries the payload, for its rules'
    text."""
    action_enum = (
        {
            "to_funding": withdraw_pb2.TO_FUNDING,
            "to_external_chain": withdraw_pb2.TO_EXTERNAL_CHAIN,
        }.get(action.lower().replace("-", "_"))
        if isinstance(action, str)
        else None
    )
    action_refusal = (
        PolyesterValidationError(f"unknown trading withdraw action: {action}")
        if action_enum is None
        else None
    )
    # Every integer the payload signs is exactly the caller's: never truncated
    # or cast (nonce 1.5 must not sign as nonce 1).
    resolved_asset_id, asset_refusal, asset_zero = _payload_field(
        lambda: exact_integer(asset_id, "asset_id", min_value=1, max_value=UINT32_MAX),
        asset_id,
        "asset_id",
    )
    if asset_zero and asset_refusal is not None:
        asset_refusal = _payload_schema_refusal(asset_refusal, "asset_id", "uint32.gt", request)
    resolved_chain_id, chain_refusal = attempt(
        exact_integer,
        destination_chain_id,
        "destination_chain_id",
        min_value=0,
        max_value=UINT64_MAX,
    )
    # The server's handler checks the destination chain first: a funding
    # withdraw names none, an external one names one.
    if action_enum == withdraw_pb2.TO_FUNDING and resolved_chain_id:
        chain_refusal = handler_refusal(
            "destination_chain_id must be omitted for trading to funding withdrawals",
            INVALID_DESTINATION_CHAIN,
        )
    elif action_enum == withdraw_pb2.TO_EXTERNAL_CHAIN and resolved_chain_id == 0:
        chain_refusal = handler_refusal(
            "destination_chain_id is required for external-chain withdraw",
            INVALID_DESTINATION_CHAIN,
        )
    amount_e18, amount_refusal = attempt(
        str_to_u128_proto, amount, scale=amount_scale, asset_id=resolved_asset_id
    )
    if amount_refusal is not None and _is_not_positive(amount_refusal):
        amount_refusal = handler_refusal(amount_refusal, INVALID_AMOUNT)
    resolved_deadline: int | None = None
    deadline_refusal: PolyesterValidationError | None = None
    if deadline_ts_sec is None and deadline_required:
        deadline_refusal = service_schema_refusal(
            "deadline_ts_sec is required when payload_signature is precomputed",
            "payload.deadline_ts_sec",
            "uint64.gt",
            request=request,
        )
    elif deadline_ts_sec is None:
        resolved_deadline = _default_deadline_ts_sec()
    else:
        resolved_deadline, deadline_refusal, deadline_zero = _payload_field(
            lambda: trading_withdraw_deadline(deadline_ts_sec),
            deadline_ts_sec,
            "deadline_ts_sec",
            allow_str=True,
        )
        if deadline_zero and deadline_refusal is not None:
            deadline_refusal = _payload_schema_refusal(
                deadline_refusal, "deadline_ts_sec", "uint64.gt", request
            )
    resolved_nonce, nonce_refusal, nonce_zero = _payload_field(
        lambda: _nonce_to_u128(nonce), nonce, "nonce", allow_str=True
    )
    if nonce_zero and nonce_refusal is not None:
        # A plain invalid argument the server's handler codes INVALID_REQUEST.
        nonce_refusal = handler_refusal(nonce_refusal, INVALID_REQUEST)
    # Signed exactly as given, never trimmed: the contract only requires a
    # non-empty key.
    key_refusal: PolyesterValidationError | None = None
    if not isinstance(idempotency_key, str):
        key_refusal = PolyesterValidationError("idempotency_key must be a string")
    elif not idempotency_key:
        key_refusal = service_schema_refusal(
            "idempotency_key is required",
            "payload.idempotency_key",
            "string.min_len",
            request=request,
        )
    refusals = (
        action_refusal,
        asset_refusal,
        chain_refusal,
        amount_refusal,
        deadline_refusal,
        nonce_refusal,
        key_refusal,
    )
    refusal = first_refusal(
        first_unsendable(*refusals),
        first_schema(asset_refusal, deadline_refusal, key_refusal),
        # After the schema, before the handler: in field order.
        nul_refusal(destination_address, "payload.destination_address"),
        nul_refusal(idempotency_key, "payload.idempotency_key"),
        first_handler(chain_refusal, amount_refusal, nonce_refusal),
    )
    if refusal is not None:
        return None, refusal
    return withdraw_pb2.TradingWithdrawIntentPayload(
        action=action_enum,
        asset_id=resolved_asset_id,
        destination_chain_id=resolved_chain_id,
        amount_e18=amount_e18,
        deadline_ts_sec=resolved_deadline,
        nonce=resolved_nonce,
        destination_address=destination_address,
        idempotency_key=idempotency_key,
    ), None


def trading_withdraw_payload_to_proto(
    *,
    action: str,
    asset_id: int,
    amount: str | Decimal | AssetAmount,
    idempotency_key: str,
    destination_chain_id: int = 0,
    deadline_ts_sec: str | int | None = None,
    nonce: str | int,
    destination_address: str = "",
    amount_scale: int | None = None,
) -> withdraw_pb2.TradingWithdrawIntentPayload:
    """The signed payload of a trading withdraw.

    A payload the withdraw API would refuse raises
    :class:`~polyester.errors.PolyesterValidationError` for the first mistake
    the API meets: one the payload cannot carry (an unknown ``action``, a
    value of the wrong type or out of its range, a malformed amount), then one
    its schema refuses (``asset_id``, ``deadline_ts_sec``, then
    ``idempotency_key``; ``ERROR_CODE_INVALID_REQUEST`` with the field's
    violation), then one its handler refuses: a funding withdraw's
    ``destination_chain_id`` other than 0, or an external one's of 0
    (``ERROR_CODE_INVALID_DESTINATION_CHAIN``),
    an amount of 0 (``ERROR_CODE_INVALID_AMOUNT``), then a nonce of 0
    (``ERROR_CODE_INVALID_REQUEST``). Left out, ``deadline_ts_sec`` is five
    minutes from now.
    """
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
    )
    if refusal is not None:
        raise refusal
    assert payload is not None
    return payload


def new_trading_withdraw_idempotency_key() -> str:
    return str(uuid.uuid4())


def new_trading_withdraw_nonce() -> int:
    """Return a cryptographically random, non-zero uint128 nonce."""
    while True:
        nonce = secrets.randbits(128)
        if nonce:
            return nonce
