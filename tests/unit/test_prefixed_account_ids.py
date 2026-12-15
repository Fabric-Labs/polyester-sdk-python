"""An account or sub-account ID is taken as the API writes it, ``acc_`` and the
base58 public ID (``GET /v1/auth/me`` returns ``accountId`` so), or as an
``int``. The SDK keeps it as that public ID, and a private channel names it
with one ``acc_``. Only that exact lower-case prefix, once, is taken: a bare
base58 ID and any other spelling are refused before sending.
"""

from __future__ import annotations

import asyncio
import contextlib
from typing import Any
from unittest.mock import MagicMock, patch

import pytest

from polyester import AsyncPolyester, Polyester, format_public_id, parse_public_id
from polyester.auth import ACCOUNT_ID_ENV
from polyester.catalogs import CatalogManager
from polyester.codecs.scalars import parse_account_id
from polyester.errors import PolyesterValidationError
from polyester.gen.auth.v1 import activity_pb2
from polyester.gen.ledger.read.v1 import ledger_read_pb2
from polyester.gen.orders.v1 import orders_pb2
from polyester.gen.transfer.v1 import internal_transfer_pb2
from polyester.models import OrderId
from polyester.realtime.client import AsyncRealtimeClient, AsyncSubscription
from polyester.services._scope import resolve_account_id
from polyester.services.balances import AsyncBalancesService
from polyester.services.internal_transfers import AsyncInternalTransfersService
from polyester.services.orders import AsyncOrdersService
from polyester.services.sub_accounts import AsyncSubAccountsService
from tests.ids import base58
from tests.unit.support import CaptureUnary

ACCOUNT = 2305843009213693953
# The base58 digits, which follow ``acc_`` in a channel name, and the public ID.
B58 = base58(ACCOUNT)
PREFIXED = format_public_id("account", ACCOUNT)

# Spellings that are no account ID: only the exact lower-case ``acc_``, once,
# before a base58 ID is taken.
MISSPELLED = [
    B58,
    "acc_",
    f"acc_acc_{B58}",
    f"ACC_{B58}",
    f"Acc_{B58}",
    f"acc-{B58}",
    f" acc_{B58}",
    f"acc_{B58} ",
    f"acc_ {B58}",
    "acc_1",
]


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


def test_parse_account_id_takes_the_acc_prefix() -> None:
    for value in (1, 60, ACCOUNT, 2**64 - 1):
        bare = base58(value)
        assert parse_account_id(f"acc_{bare}", "account_id") == value
        assert parse_account_id(value, "account_id") == value
        with pytest.raises(PolyesterValidationError, match="account_id.*acc_"):
            parse_account_id(bare, "account_id")
        # Another kind's ID takes its own prefix, not acc_.
        with pytest.raises(PolyesterValidationError, match="order ID.*ord_"):
            parse_public_id("order", f"acc_{bare}")


@pytest.mark.parametrize("value", MISSPELLED, ids=repr)
def test_parse_account_id_refuses_other_spellings(value: str) -> None:
    with pytest.raises(PolyesterValidationError, match="account_id"):
        parse_account_id(value, "account_id")


def test_resolve_account_id_returns_the_public_id() -> None:
    assert resolve_account_id(PREFIXED, None) == PREFIXED
    assert resolve_account_id(None, PREFIXED) == PREFIXED
    assert resolve_account_id(PREFIXED, format_public_id("account", 9)) == PREFIXED
    assert resolve_account_id(ACCOUNT, None) == PREFIXED
    with pytest.raises(PolyesterValidationError, match="account_id.*acc_"):
        resolve_account_id(B58, None)


async def test_env_account_id_with_its_prefix_names_the_channel_once(
    channels: list[str], monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setenv(ACCOUNT_ID_ENV, PREFIXED)
    client = AsyncPolyester.from_env(hydrate_catalogs=False)
    try:
        await client.balances.subscribe()
        await client.triggers.subscribe_events()
    finally:
        await client.aclose()
    assert channels == [
        f"private:ledger:balances:acc_{B58}:proto",
        f"private:spot:triggers:events:acc_{B58}:proto",
    ]


async def test_prefixed_account_names_every_channel_once(channels: list[str]) -> None:
    client = AsyncPolyester(hydrate_catalogs=False, default_account_id=PREFIXED)
    try:
        await client.balances.subscribe()
        await client.balances.subscribe(account_id=PREFIXED)
        await client.transfers.subscribe(account_id=PREFIXED)
        await client.trades.subscribe(account_id=PREFIXED)
        await client.triggers.subscribe()
        await client.lifecycle.subscribe_open_flows(account_id=PREFIXED)
        await client.sub_accounts.subscribe(account_id=PREFIXED)
        await client.api_keys.subscribe()
        await client.address_book.subscribe_view_invalidations(root_account_public_id=PREFIXED)
        await client.policies.subscribe_api_policies()
    finally:
        await client.aclose()
    assert channels == [
        f"private:ledger:balances:acc_{B58}:proto",
        f"private:ledger:balances:acc_{B58}:proto",
        f"private:ledger:transfers:acc_{B58}:proto",
        f"private:spot:trades:acc_{B58}:proto",
        f"private:spot:triggers:acc_{B58}:proto",
        f"private:chain:lifecycle:flows:acc_{B58}:proto",
        f"private:auth:subaccounts:acc_{B58}:proto",
        f"private:auth:api-keys:acc_{B58}:proto",
        f"private:auth:address-books:acc_{B58}:proto",
        f"private:auth:api-policies:acc_{B58}:proto",
    ]


def test_sync_client_takes_a_prefixed_account(channels: list[str]) -> None:
    client = Polyester(hydrate_catalogs=False, default_account_id=PREFIXED)
    try:
        client.balances.subscribe()
        client.trades.subscribe(account_id=PREFIXED)
    finally:
        client.close()
    assert channels == [
        f"private:ledger:balances:acc_{B58}:proto",
        f"private:spot:trades:acc_{B58}:proto",
    ]


@pytest.mark.parametrize("value", MISSPELLED, ids=repr)
async def test_a_misspelled_account_is_refused_before_subscribing(
    channels: list[str], value: str
) -> None:
    client = AsyncPolyester(hydrate_catalogs=False, default_account_id=value)
    try:
        with pytest.raises(PolyesterValidationError, match="account_id"):
            await client.balances.subscribe()
        with pytest.raises(PolyesterValidationError, match="account_id"):
            await client.balances.subscribe(account_id=value)
        with pytest.raises(PolyesterValidationError, match="account_id"):
            await client.orders.subscribe()
    finally:
        await client.aclose()
    assert channels == []


async def test_private_orders_subscribe_takes_a_prefixed_account(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    accounts: list[Any] = []

    async def subscribe_private_orders(self, account_id: Any, **_kwargs: Any) -> object:
        accounts.append(account_id)
        return object()

    monkeypatch.setattr(AsyncRealtimeClient, "subscribe_private_orders", subscribe_private_orders)
    client = AsyncPolyester(hydrate_catalogs=False, default_account_id=PREFIXED)
    try:
        await client.orders.subscribe()
        await client.orders.subscribe(account_id=PREFIXED)
    finally:
        await client.aclose()
    assert accounts == [PREFIXED, PREFIXED]


async def test_default_sub_account_is_kept_as_its_public_id() -> None:
    client = AsyncPolyester(hydrate_catalogs=False, default_sub_account_id=42)
    try:
        assert client.default_sub_account_id == format_public_id("account", 42)
    finally:
        await client.aclose()
    client = AsyncPolyester(
        hydrate_catalogs=False, default_sub_account_id=format_public_id("account", 42)
    )
    try:
        assert client.default_sub_account_id == format_public_id("account", 42)
    finally:
        await client.aclose()


@pytest.mark.parametrize("value", MISSPELLED, ids=repr)
def test_a_misspelled_default_sub_account_is_refused(value: str) -> None:
    with pytest.raises(PolyesterValidationError, match="default_sub_account_id"):
        Polyester(hydrate_catalogs=False, default_sub_account_id=value)


async def test_connect_reads_and_writes_send_a_prefixed_sub_account() -> None:
    sub = format_public_id("account", 42)
    capture = CaptureUnary(ledger_read_pb2.GetBalancesResponse())
    balances = AsyncBalancesService(MagicMock(), default_sub_account_id=sub)
    with patch("polyester.services.balances.unary_auth_decoded_retry_unavailable", capture):
        await balances.list()
        assert capture.request.subaccount_id == 42
        await balances.list(sub_account_id=format_public_id("account", 43))
        assert capture.request.subaccount_id == 43
        await balances.list(account=format_public_id("account", 44))
        assert capture.request.subaccount_id == 44
        await balances.list(account={"subaccountId": format_public_id("account", 45)})
        assert capture.request.subaccount_id == 45

    capture = CaptureUnary(orders_pb2.BatchCancelOrdersResponse())
    orders = AsyncOrdersService(MagicMock(), MagicMock(), None)
    with patch("polyester.services.orders.unary_auth_decoded", capture):
        await orders.batch_cancel(sub_account_id=sub, items=[{"key": OrderId(7)}])
    assert capture.request.subaccount_id == 42

    capture = CaptureUnary(activity_pb2.ListAccountActivityResponse())
    sub_accounts = AsyncSubAccountsService(MagicMock(), None)
    with patch("polyester.services.sub_accounts.unary_auth_decoded", capture):
        await sub_accounts.list_account_activity(
            sub_account_ids=[sub, format_public_id("account", 43)]
        )
    assert list(capture.request.subaccount_ids) == [42, 43]


async def test_internal_transfer_sends_prefixed_accounts() -> None:
    capture = CaptureUnary(internal_transfer_pb2.CreateInternalTransferResponse())
    transfers = AsyncInternalTransfersService(
        MagicMock(), CatalogManager(), format_public_id("account", 42)
    )
    with patch("polyester.services.internal_transfers.unary_auth_decoded", capture):
        for destination, field, want in (
            (
                {"destination_account_id": format_public_id("account", 8)},
                "destination_account_id",
                8,
            ),
            (
                {"destination_subaccount_id": format_public_id("account", 9)},
                "destination_subaccount_id",
                9,
            ),
        ):
            # The empty answer may not decode: the request is what is checked.
            with contextlib.suppress(Exception):
                await transfers.create(
                    asset_id=7,
                    quantity="1",
                    quantity_scale=0,
                    idempotency_key="prefixed-key",
                    **destination,
                )
            assert capture.request is not None
            assert capture.request.subaccount_id == 42
            assert getattr(capture.request, field) == want
    assert capture.calls == 2


@pytest.mark.parametrize("value", MISSPELLED, ids=repr)
async def test_connect_calls_refuse_a_misspelled_sub_account(value: str) -> None:
    capture = CaptureUnary(ledger_read_pb2.GetBalancesResponse())
    balances = AsyncBalancesService(MagicMock())
    with (
        patch("polyester.services.balances.unary_auth_decoded_retry_unavailable", capture),
        pytest.raises(PolyesterValidationError, match="sub_account_id"),
    ):
        await balances.list(sub_account_id=value)
    assert capture.calls == 0


async def test_non_account_ids_take_no_prefix() -> None:
    from polyester.services.alerts import AsyncAlertsService

    alerts = AsyncAlertsService(MagicMock())
    with pytest.raises(PolyesterValidationError, match="alert_id"):
        await alerts.cancel(alert_id=PREFIXED)


async def test_an_account_dict_names_one_sub_account_in_either_form() -> None:
    capture = CaptureUnary(ledger_read_pb2.GetBalancesResponse())
    balances = AsyncBalancesService(MagicMock())
    sub = format_public_id("account", 42)
    with patch("polyester.services.balances.unary_auth_decoded_retry_unavailable", capture):
        for other in (42, sub):
            await balances.list(account={"subaccountId": sub, "sub_account_id": other})
            assert capture.request.subaccount_id == 42
            await balances.list(account={"subaccountId": other, "sub_account_id": sub})
            assert capture.request.subaccount_id == 42
        calls = capture.calls
        for other in (format_public_id("account", 43), base58(42)):
            with pytest.raises(PolyesterValidationError, match="sub"):
                await balances.list(account={"subaccountId": sub, "sub_account_id": other})
    assert capture.calls == calls
