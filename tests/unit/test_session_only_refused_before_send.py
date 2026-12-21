"""A session-only method is refused before sending when the SDK signs it with
an API key.

The contract marks these methods `(polyester.api.authentication_methods)` =
`SESSION_TOKEN` alone: the API refuses an API key on each with HTTP 403 and
`AUTH_SESSION_KIND_NOT_ALLOWED`, doing nothing. `testdata/rpc_auth.tsv`
lists them as its `session` rows, which `scripts/gen_rpc_auth.py` writes from
the contract. The SDK refuses every one it would sign with an API key with
the error that answer maps to, without signing or sending anything, after the
wrapper's own input checks. A client the SDK does not sign sends them as
before.
"""

from __future__ import annotations

import re
from collections.abc import Awaitable, Callable
from pathlib import Path
from typing import Any

import pytest

from polyester import AsyncPolyester, Polyester
from polyester._session_only import SESSION_ONLY_PROCEDURES
from polyester.errors import (
    AUTH_SESSION_KIND_NOT_ALLOWED,
    PolyesterSessionRequiredError,
    PolyesterValidationError,
    auth_error_code,
    is_retryable_error,
    mutation_outcome_unknown,
)
from polyester.gen.auth.v1 import address_book_pb2
from polyester.gen.auth.v1.address_book_connect import AddressBookServiceClient
from tests.hardening_support import HttpScript, MockHttpServer, make_test_credentials

ROOT = Path(__file__).resolve().parents[2]
TABLE = ROOT / "testdata" / "rpc_auth.tsv"
SERVICES = ROOT / "src" / "polyester" / "services"
ADDRESS = "0x" + "ab" * 20
WALLET_WITHDRAW = {
    "action": "to_funding",
    "asset_id": 1,
    "amount": "1",
    "idempotency_key": "wallet-1",
    "payload_signature": b"\xcc",
    "signer_wallet": ADDRESS,
    "nonce": 42,
    "deadline_ts_sec": 1_800_000_000,
}
WHITELIST_ACTION = {
    "action": "funding_add_external_whitelist",
    "external_polychain_chain_id": 137,
    "external_addresses": [ADDRESS],
}

# Each handwritten wrapper of a session-only method: its procedure, the
# client's service, the method and valid arguments.
WRAPPERS: list[tuple[str, str, str, dict[str, Any]]] = [
    (
        "/auth.v1.AddressBookService/CreateAddressBookEntry",
        "address_book",
        "create_entry",
        {"label": "sdk", "address": "0xabc", "polychain_chain_id": 1},
    ),
    (
        "/auth.v1.AddressBookService/UpdateAddressBookEntry",
        "address_book",
        "update_entry",
        {"address_book_entry_id": 1, "expected_revision": 1, "label": "renamed"},
    ),
    (
        "/auth.v1.AddressBookService/DeleteAddressBookEntry",
        "address_book",
        "delete_entry",
        {"address_book_entry_id": 1},
    ),
    (
        "/auth.v1.AddressBookService/CreateAddressBookTag",
        "address_book",
        "create_tag",
        {"name": "hot"},
    ),
    (
        "/auth.v1.AddressBookService/UpdateAddressBookTag",
        "address_book",
        "update_tag",
        {"tag_id": 2, "name": "warm"},
    ),
    (
        "/auth.v1.AddressBookService/DeleteAddressBookTag",
        "address_book",
        "delete_tag",
        {"tag_id": 2},
    ),
    (
        "/auth.v1.SocialVerificationService/StartSocialVerification",
        "social_verification",
        "start",
        {"provider": "twitter"},
    ),
    (
        "/auth.v1.SocialVerificationService/SocialVerificationReady",
        "social_verification",
        "mark_ready",
        {"provider": "twitter"},
    ),
    (
        "/chain.guard.v1.GuardSignerService/CreateGuardSignerWallet",
        "guard_signer",
        "create_wallet",
        {},
    ),
    (
        "/chain.guard.v1.GuardSignerService/SignProtectedAction",
        "guard_signer",
        "sign_protected_action",
        WHITELIST_ACTION,
    ),
    (
        "/chain.guard.v1.GuardSignerService/BatchSignProtectedActions",
        "guard_signer",
        "batch_sign_protected_actions",
        {"actions": [WHITELIST_ACTION]},
    ),
    (
        "/chain.guard.v1.GuardSignerService/RotateGuardSignerWallet",
        "guard_signer",
        "rotate_wallet",
        {},
    ),
    (
        "/chain.guard.v1.GuardSignerService/ExportGuardSignerWallet",
        "guard_signer",
        "export_wallet",
        {},
    ),
    (
        "/chain.withdraw.v1.WithdrawService/CreateWalletTradingWithdraw",
        "withdraw",
        "create_wallet_trading_withdraw",
        WALLET_WITHDRAW,
    ),
]
WRAPPER_IDS = [f"{service}.{method}" for _, service, method, _ in WRAPPERS]


def _session_rows() -> list[str]:
    return [
        line.split("\t")[0]
        for line in TABLE.read_text().splitlines()
        if line.startswith("/") and line.split("\t")[1] == "session"
    ]


def _snake(name: str) -> str:
    return re.sub(r"(?<!^)(?=[A-Z])", "_", name).lower()


def _assert_refused(err: BaseException, procedure: str) -> None:
    assert isinstance(err, PolyesterSessionRequiredError), repr(err)
    assert err.code == AUTH_SESSION_KIND_NOT_ALLOWED
    assert auth_error_code(err) == AUTH_SESSION_KIND_NOT_ALLOWED
    assert procedure in str(err)
    assert "not sent" in str(err)
    assert not is_retryable_error(err)
    assert not mutation_outcome_unknown(err)


async def _server() -> MockHttpServer:
    # Any answer would do: a request reaching it is the failure.
    return await MockHttpServer.spawn(lambda _req: HttpScript.json(500, {"code": "internal"}))


def _client(url: str) -> AsyncPolyester:
    creds = make_test_credentials()
    return AsyncPolyester(
        api_url=url,
        api_key_id=creds.key_id,
        api_private_key=creds.private_key,
        hydrate_catalogs=False,
    )


def test_the_list_is_the_session_rows_of_the_contract_table() -> None:
    rows = _session_rows()
    assert rows, "testdata/rpc_auth.tsv lists no session RPC"
    assert list(SESSION_ONLY_PROCEDURES) == sorted(set(SESSION_ONLY_PROCEDURES)), (
        "SESSION_ONLY_PROCEDURES must be sorted, without repeats"
    )
    assert list(SESSION_ONLY_PROCEDURES) == sorted(rows)


def test_every_session_only_wrapper_is_covered() -> None:
    """A service that sends a session-only method is in WRAPPERS."""
    sent = set()
    for procedure in _session_rows():
        call = f"client.{_snake(procedure.rsplit('/', 1)[1])}(req)"
        if any(call in path.read_text() for path in SERVICES.glob("*.py")):
            sent.add(procedure)
    assert sent == {procedure for procedure, *_ in WRAPPERS}


@pytest.mark.asyncio
@pytest.mark.parametrize(("procedure", "service", "method", "kwargs"), WRAPPERS, ids=WRAPPER_IDS)
async def test_an_api_key_client_refuses_it_and_sends_nothing(
    procedure: str, service: str, method: str, kwargs: dict[str, Any]
) -> None:
    http = await _server()
    client = _client(http.base_url)
    try:
        call: Callable[..., Awaitable[Any]] = getattr(getattr(client, service), method)
        with pytest.raises(PolyesterSessionRequiredError) as refused:
            await call(**kwargs)
        _assert_refused(refused.value, procedure)
        assert http.request_count == 0
    finally:
        await client.aclose()
        await http.aclose()


@pytest.mark.parametrize(("procedure", "service", "method", "kwargs"), WRAPPERS, ids=WRAPPER_IDS)
def test_the_sync_client_refuses_it_alike(
    procedure: str, service: str, method: str, kwargs: dict[str, Any]
) -> None:
    creds = make_test_credentials()
    # Nothing listens there: a request sent would fail to connect instead.
    with (
        Polyester(
            api_url="http://127.0.0.1:9",
            api_key_id=creds.key_id,
            api_private_key=creds.private_key,
            hydrate_catalogs=False,
        ) as client,
        pytest.raises(PolyesterSessionRequiredError) as refused,
    ):
        getattr(getattr(client, service), method)(**kwargs)
    _assert_refused(refused.value, procedure)


@pytest.mark.asyncio
async def test_the_wrappers_input_checks_come_first() -> None:
    http = await _server()
    client = _client(http.base_url)
    try:
        with pytest.raises(PolyesterValidationError) as refused:
            await client.withdraw.create_wallet_trading_withdraw(
                **{**WALLET_WITHDRAW, "signer_wallet": "not-a-wallet"}
            )
        assert not isinstance(refused.value, PolyesterSessionRequiredError)
        assert http.request_count == 0
    finally:
        await client.aclose()
        await http.aclose()


@pytest.mark.asyncio
async def test_a_client_the_sdk_does_not_sign_still_sends_it() -> None:
    answer = address_book_pb2.CreateAddressBookTagResponse(
        tag=address_book_pb2.AddressBookTag(tag_id=7, name="hot")
    ).SerializeToString()
    http = await MockHttpServer.spawn(
        lambda _req: HttpScript.raw(
            200, headers=[("Content-Type", "application/proto")], body=answer
        )
    )
    client = _client(http.base_url)
    try:
        # As a caller with a session would build it: the SDK's transport
        # without its API-key signing.
        address_book = client._transport.create_public_client(AddressBookServiceClient)
        reply = await address_book.create_address_book_tag(
            address_book_pb2.CreateAddressBookTagRequest(name="hot")
        )
        assert reply.tag.tag_id == 7
        assert http.request_count == 1
    finally:
        await client.aclose()
        await http.aclose()


@pytest.mark.asyncio
async def test_a_signed_method_still_sends() -> None:
    answer = address_book_pb2.ListAddressBooksResponse().SerializeToString()
    http = await MockHttpServer.spawn(
        lambda _req: HttpScript.raw(
            200, headers=[("Content-Type", "application/proto")], body=answer
        )
    )
    client = _client(http.base_url)
    try:
        await client.address_book.list_books()
        assert http.request_count == 1
    finally:
        await client.aclose()
        await http.aclose()
