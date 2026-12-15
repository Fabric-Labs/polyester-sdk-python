"""Private realtime channels name the account by its full REST ID.

From devnet 0.94.2 the ID in a private channel name is exactly the account ID
REST returns: ``acc_`` and the base58 public ID. A channel with a bare ID is
refused when its subscription token is minted. Callers pass that public ID,
``acc_`` and base58, or an ``int``; a bare base58 ID is refused. The SDK
builds ``private:...:acc_<id>`` itself, with one ``acc_``, on
``AsyncPolyester`` and ``Polyester`` alike.
"""

from __future__ import annotations

import asyncio
from collections.abc import Awaitable, Callable
from typing import Any

import pytest

from polyester import AsyncPolyester, Polyester, format_public_id
from polyester.errors import PolyesterValidationError
from polyester.realtime.client import AsyncRealtimeClient, AsyncSubscription
from polyester.realtime.private_orders import private_orders_channel
from polyester.realtime.resubscribe import subaccount_channel_id
from tests.ids import base58

ACCOUNT = 2305843009213693953
# The base58 digits, which the channel names after ``acc_``, and the public ID.
B58 = base58(ACCOUNT)
PREFIXED = format_public_id("account", ACCOUNT)

Subscribe = Callable[[Any, Any], Awaitable[Any]]

# Every service subscribe that names an account, and the channel it must use.
CHANNELS: dict[str, tuple[Subscribe, str]] = {
    "balances.subscribe": (
        lambda c, a: c.balances.subscribe(account_id=a),
        f"private:ledger:balances:acc_{B58}:proto",
    ),
    "transfers.subscribe": (
        lambda c, a: c.transfers.subscribe(account_id=a),
        f"private:ledger:transfers:acc_{B58}:proto",
    ),
    "trades.subscribe": (
        lambda c, a: c.trades.subscribe(account_id=a),
        f"private:spot:trades:acc_{B58}:proto",
    ),
    "triggers.subscribe": (
        lambda c, a: c.triggers.subscribe(account_id=a),
        f"private:spot:triggers:acc_{B58}:proto",
    ),
    "triggers.subscribe_events": (
        lambda c, a: c.triggers.subscribe_events(account_id=a),
        f"private:spot:triggers:events:acc_{B58}:proto",
    ),
    "lifecycle.subscribe_open_flows": (
        lambda c, a: c.lifecycle.subscribe_open_flows(account_id=a),
        f"private:chain:lifecycle:flows:acc_{B58}:proto",
    ),
    "sub_accounts.subscribe": (
        lambda c, a: c.sub_accounts.subscribe(account_id=a),
        f"private:auth:subaccounts:acc_{B58}:proto",
    ),
    "sub_accounts.subscribe_api_keys": (
        lambda c, a: c.sub_accounts.subscribe_api_keys(account_id=a),
        f"private:auth:api-keys:acc_{B58}:proto",
    ),
    "api_keys.subscribe": (
        lambda c, a: c.api_keys.subscribe(account_id=a),
        f"private:auth:api-keys:acc_{B58}:proto",
    ),
    "address_book.subscribe_view_invalidations": (
        lambda c, a: c.address_book.subscribe_view_invalidations(root_account_public_id=a),
        f"private:auth:address-books:acc_{B58}:proto",
    ),
    "policies.subscribe_subaccount_policies": (
        lambda c, a: c.policies.subscribe_subaccount_policies(account_id=a),
        f"private:auth:subaccount-policies:acc_{B58}:proto",
    ),
    "policies.subscribe_api_policies": (
        lambda c, a: c.policies.subscribe_api_policies(account_id=a),
        f"private:auth:api-policies:acc_{B58}:proto",
    ),
}


@pytest.fixture
def channels(monkeypatch: pytest.MonkeyPatch) -> list[str]:
    """The channels every realtime subscribe was asked for, in order."""
    seen: list[str] = []

    async def subscribe(self, channel: str, **_kwargs: Any) -> AsyncSubscription:
        seen.append(channel)
        return AsyncSubscription(queue=asyncio.Queue(), close=asyncio.Event())

    monkeypatch.setattr(AsyncRealtimeClient, "subscribe_proto", subscribe)
    monkeypatch.setattr(AsyncRealtimeClient, "subscribe_proto_batch", subscribe)
    return seen


@pytest.mark.parametrize("account", [PREFIXED, ACCOUNT], ids=["acc", "int"])
@pytest.mark.parametrize("name", CHANNELS)
async def test_service_subscribe_names_the_rest_account_id(
    channels: list[str], name: str, account: str | int
) -> None:
    subscribe, expected = CHANNELS[name]
    client = AsyncPolyester(hydrate_catalogs=False)
    try:
        await subscribe(client, account)
    finally:
        await client.aclose()
    assert channels == [expected]


async def test_default_account_names_the_rest_account_id(channels: list[str]) -> None:
    client = AsyncPolyester(hydrate_catalogs=False, default_account_id=PREFIXED)
    try:
        await client.balances.subscribe()
    finally:
        await client.aclose()
    assert channels == [f"private:ledger:balances:acc_{B58}:proto"]


def test_sync_subscribe_names_the_rest_account_id(channels: list[str]) -> None:
    client = Polyester(hydrate_catalogs=False)
    try:
        client.balances.subscribe(account_id=PREFIXED)
        client.triggers.subscribe_events(account_id=ACCOUNT)
    finally:
        client.close()
    assert channels == [
        f"private:ledger:balances:acc_{B58}:proto",
        f"private:spot:triggers:events:acc_{B58}:proto",
    ]


@pytest.mark.parametrize(
    "account", [B58, "acc_", f"acc_acc_{B58}", f"ACC_{B58}", "", "1", "acc_1"], ids=repr
)
async def test_an_account_that_is_no_public_id_is_refused(
    channels: list[str], account: str
) -> None:
    client = AsyncPolyester(hydrate_catalogs=False)
    try:
        with pytest.raises(PolyesterValidationError, match="account_id"):
            await client.balances.subscribe(account_id=account)
    finally:
        await client.aclose()
    assert channels == []


@pytest.mark.parametrize("account", [PREFIXED, ACCOUNT], ids=["acc", "int"])
def test_private_orders_token_names_the_rest_account_id(account: str | int) -> None:
    # The private WebSocket still subscribes with the fixed64 account; only the
    # channel its token is minted for carries the REST ID.
    assert private_orders_channel(account) == f"private:spot:orders:acc_{B58}"


def test_subaccount_channel_reads_the_rest_account_id() -> None:
    for channel in (
        f"private:ledger:balances:acc_{B58}",
        f"private:ledger:balances:acc_{B58}:proto",
        f"private:ledger:transfers:acc_{B58}:proto",
        f"private:spot:trades:acc_{B58}:proto",
        f"private:spot:triggers:events:acc_{B58}:proto",
        f"private:spot:triggers:acc_{B58}:proto",
        f"private:chain:lifecycle:flows:acc_{B58}:proto",
    ):
        assert subaccount_channel_id(channel) == ACCOUNT, channel
    for channel in (
        # A bare ID names no channel the server accepts.
        f"private:ledger:balances:{B58}:proto",
        f"private:ledger:balances:{ACCOUNT}:proto",
        "private:ledger:balances:acc_:proto",
        f"private:ledger:balances:acc_acc_{B58}:proto",
        f"private:ledger:balances:ACC_{B58}:proto",
        f"private:spot:orders:acc_{B58}",
        f"private:auth:subaccounts:acc_{B58}:proto",
    ):
        assert subaccount_channel_id(channel) is None, channel
