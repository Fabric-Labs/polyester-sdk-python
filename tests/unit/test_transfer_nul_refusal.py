"""A transfer, dust conversion or withdraw string that holds NUL (U+0000) is
refused before sending, as the API refuses it.

The API refuses NUL in every request string after the field's own schema
rules and before its handler, with ``ERROR_CODE_INVALID_REQUEST`` and the
message ``<field path>: must not contain NUL (U+0000)``. Such a string could
never be stored, so the request could never succeed. The SDK refuses it in the
strings it already checks locally: the idempotency keys, a dust quote ID and
page token, and a withdraw's destination address.
"""

from __future__ import annotations

from collections.abc import Awaitable, Callable
from contextlib import asynccontextmanager
from typing import Any
from unittest.mock import MagicMock

import pytest

from polyester import AsyncPolyester, PolyesterValidationError
from polyester.errors import is_retryable_error
from polyester.models import InternalTransferLeg
from polyester.services.withdraw import AsyncWithdrawService
from tests.hardening_support import HttpScript, MockHttpServer, ParsedRequest, make_test_credentials

_CREDS = make_test_credentials()
NUL_KEY = "batch\x00key"


@asynccontextmanager
async def _client():
    requests: list[ParsedRequest] = []

    async def handler(req: ParsedRequest) -> HttpScript:
        requests.append(req)
        return HttpScript.json(500, {"code": "internal", "message": "unexpected request"})

    http = await MockHttpServer.spawn(handler)
    client = AsyncPolyester(
        api_url=http.base_url,
        api_key_id=_CREDS.key_id,
        api_private_key=_CREDS.private_key,
        hydrate_catalogs=False,
    )
    try:
        yield client, requests
    finally:
        await client.aclose()
        await http.aclose()


def _leg() -> InternalTransferLeg:
    return InternalTransferLeg(
        asset_id=1,
        quantity="1",
        quantity_scale=18,
        destination_smart_account_address="0x2222222222222222222222222222222222222222",
    )


def _assert_nul_refusal(error: PolyesterValidationError, path: str) -> None:
    assert error.code == "ERROR_CODE_INVALID_REQUEST"
    assert str(error) == f"{path}: must not contain NUL (U+0000)"
    assert not is_retryable_error(error)


Call = Callable[[AsyncPolyester], Awaitable[Any]]

_CALLS: dict[str, tuple[Call, str]] = {
    "transfer create": (
        lambda c: c.internal_transfers.create(
            asset_id=1,
            quantity="1",
            quantity_scale=18,
            idempotency_key=NUL_KEY,
            destination_smart_account_address="0x2222222222222222222222222222222222222222",
        ),
        "idempotency_key",
    ),
    "transfer batch_create": (
        lambda c: c.internal_transfers.batch_create(legs=[_leg()], idempotency_key=NUL_KEY),
        "idempotency_key",
    ),
    "transfer get_batch_by_key": (
        lambda c: c.internal_transfers.get_batch_by_key(idempotency_key=NUL_KEY),
        "idempotency_key",
    ),
    "transfer abandon_batch": (
        lambda c: c.internal_transfers.abandon_batch(idempotency_key=NUL_KEY),
        "idempotency_key",
    ),
    "dust convert key": (
        lambda c: c.dust_conversions.convert(quote_id="q1", idempotency_key=NUL_KEY),
        "idempotency_key",
    ),
    "dust convert quote": (
        lambda c: c.dust_conversions.convert(quote_id="q\x001", idempotency_key="k1"),
        "quote_id",
    ),
    "dust list page token": (
        lambda c: c.dust_conversions.list(page_token="a\x00b"),
        "page_token",
    ),
}


@pytest.mark.parametrize("name", sorted(_CALLS))
async def test_a_string_with_nul_is_refused_before_sending(name: str) -> None:
    call, path = _CALLS[name]
    async with _client() as (client, requests):
        with pytest.raises(PolyesterValidationError) as caught:
            await call(client)
    _assert_nul_refusal(caught.value, path)
    assert requests == []


def _withdraw() -> AsyncWithdrawService:
    return AsyncWithdrawService(transport=MagicMock(), default_sub_account_id=None)


async def test_a_withdraw_key_with_nul_is_refused_before_sending() -> None:
    with pytest.raises(PolyesterValidationError) as caught:
        await _withdraw().create_to_funding(
            asset_id=1,
            quantity="1",
            payload_signature=b"\x01",
            idempotency_key=NUL_KEY,
            nonce=42,
            deadline_ts_sec=1_800_000_000,
        )
    _assert_nul_refusal(caught.value, "payload.idempotency_key")


async def test_a_withdraw_address_with_nul_is_refused_before_its_key() -> None:
    # Both hold NUL: the address comes first, in the payload's field order.
    with pytest.raises(PolyesterValidationError) as caught:
        await _withdraw().create_to_external_chain(
            asset_id=1,
            quantity="1",
            payload_signature=b"\x01",
            destination_chain_id=6,
            destination_address="0xabc\x00",
            idempotency_key=NUL_KEY,
            nonce=42,
            deadline_ts_sec=1_800_000_000,
        )
    _assert_nul_refusal(caught.value, "payload.destination_address")


async def test_a_destination_check_with_nul_is_refused_before_sending() -> None:
    with pytest.raises(PolyesterValidationError) as caught:
        await _withdraw().validate_destination(
            destination_chain_id=6, destination_address="0xabc\x00"
        )
    _assert_nul_refusal(caught.value, "destination_address")


async def test_a_schema_mistake_comes_before_nul() -> None:
    # A key over 128 characters breaks its length rule first.
    async with _client() as (client, requests):
        with pytest.raises(PolyesterValidationError) as caught:
            await client.internal_transfers.abandon_batch(idempotency_key="\x00" + "k" * 200)
    assert "must not contain NUL" not in str(caught.value)
    assert requests == []


async def test_nul_comes_before_a_handler_mistake() -> None:
    # A nonce of 0 is the handler's refusal: NUL in the key is met first.
    with pytest.raises(PolyesterValidationError) as caught:
        await _withdraw().create_to_funding(
            asset_id=1,
            quantity="1",
            payload_signature=b"\x01",
            idempotency_key=NUL_KEY,
            nonce=0,
            deadline_ts_sec=1_800_000_000,
        )
    _assert_nul_refusal(caught.value, "payload.idempotency_key")


async def test_other_characters_are_sent_as_given() -> None:
    # Spaces inside, other control characters and non-ASCII text are not NUL.
    for key in ("k \x01 é", "�"):
        with pytest.raises(Exception) as caught:
            await _withdraw().create_to_funding(
                asset_id=1,
                quantity="1",
                payload_signature=b"\x01",
                idempotency_key=key,
                nonce=42,
                deadline_ts_sec=1_800_000_000,
            )
        assert "NUL" not in str(caught.value)
