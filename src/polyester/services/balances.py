from __future__ import annotations

import builtins
from typing import TYPE_CHECKING, cast

from polyester.catalogs import CatalogManager
from polyester.codecs.decode.balances import (
    balance_history_from_proto,
    balances_list_from_proto,
    equity_history_from_proto,
)
from polyester.codecs.ledger import resolve_balance_range, resolve_equity_group_by
from polyester.codecs.orders import parse_optional_subaccount_id
from polyester.codecs.realtime_decode import decode_balance_update_bytes
from polyester.codecs.scalars import UINT32_MAX, exact_integer
from polyester.gen.ledger.read.v1 import ledger_read_pb2
from polyester.gen.ledger.read.v1.ledger_read_connect import LedgerReadServiceClient
from polyester.gen.ledger.read.v1.ledger_read_pb2 import (
    GetBalanceHistoryRequest,
    GetBalancesRequest,
    GetEquityHistorySeriesRequest,
)
from polyester.models import (
    BalanceHistory,
    BalancesList,
    EquityHistory,
)
from polyester.realtime.client import AsyncRealtimeClient, AsyncSubscription
from polyester.realtime.events import SubscriptionEvent
from polyester.services._base import BaseService
from polyester.services._generated import unary_auth_decoded
from polyester.services._realtime_subscribe import subscribe_account_proto
from polyester.services._retry import UnavailableRetry, unary_auth_decoded_retry_unavailable
from polyester.services._scope import AccountScope, ScopedSubAccountMixin

if TYPE_CHECKING:
    from polyester.gen.ledger.v1 import catalog_pb2


# GetBalances answers UNAVAILABLE while it cannot yet reflect every balance
# update published before the call; the contract says to retry with a backoff.
BALANCES_READ_RETRY = UnavailableRetry()


def _account_codes(codes: builtins.list[int]) -> builtins.list[int]:
    """The contract's AccountCode numbers as given, each within the enum's
    int32 wire range."""
    return [
        exact_integer(code, "account_codes", min_value=-(2**31), max_value=2**31 - 1)
        for code in codes
    ]


class AsyncBalancesService(ScopedSubAccountMixin, BaseService):
    def __init__(
        self,
        transport,
        catalogs: CatalogManager | None = None,
        default_sub_account_id: str | None = None,
        default_account_id: str | int | None = None,
        *,
        realtime: AsyncRealtimeClient | None = None,
    ) -> None:
        super().__init__(transport)
        self._catalogs = catalogs or CatalogManager()
        self._default_sub_account_id = default_sub_account_id
        self._default_account_id = default_account_id
        self._realtime = realtime

    async def list(
        self,
        *,
        account: AccountScope | None = None,
        sub_account_id: str | int | None = None,
    ) -> BalancesList:
        """Every asset's balances, and the position their Trading values are at.

        The Trading values of every asset are one cut at
        ``(trading_epoch, trading_sequence)``, and reflect every balance update
        published before the call began. When the server cannot answer that
        yet it answers ``unavailable``: the SDK retries for about 2 seconds,
        then raises a retryable ``PolyesterServerError``; retry it with a
        backoff. An API key needs ``READ_BALANCES``.
        """
        request = GetBalancesRequest()
        resolved = parse_optional_subaccount_id(
            self._resolve_sub_account_id(sub_account_id, account=account)
        )
        if resolved is not None:
            request.subaccount_id = resolved
        return await unary_auth_decoded_retry_unavailable(
            self._transport,
            LedgerReadServiceClient,
            lambda client, req: client.get_balances(req),
            request,
            balances_list_from_proto,
            policy=BALANCES_READ_RETRY,
        )

    async def get_balance_history(
        self,
        *,
        account: AccountScope | None = None,
        range: str = "7d",
        sub_account_id: str | int | None = None,
        ledger: int = 0,
        account_codes: builtins.list[int] | None = None,
    ) -> BalanceHistory:
        request = GetBalanceHistoryRequest(
            range=resolve_balance_range(range),
            ledger=exact_integer(ledger, "ledger", min_value=0, max_value=UINT32_MAX),
        )
        parsed_sub = parse_optional_subaccount_id(
            self._resolve_sub_account_id(sub_account_id, account=account)
        )
        if parsed_sub is not None:
            request.subaccount_id = parsed_sub
        if account_codes:
            # Sent as given: the contract's AccountCode numbers.
            request.account_codes.extend(
                cast("list[catalog_pb2.AccountCode]", _account_codes(account_codes))
            )
        return await unary_auth_decoded(
            self._transport,
            LedgerReadServiceClient,
            lambda client, req: client.get_balance_history(req),
            request,
            balance_history_from_proto,
        )

    async def get_equity_history(
        self,
        *,
        account: AccountScope | None = None,
        range: str = "7d",
        sub_account_id: str | int | None = None,
        account_codes: builtins.list[int] | None = None,
        group_by: str = "account",
    ) -> EquityHistory:
        request = GetEquityHistorySeriesRequest(
            range=resolve_balance_range(range),
            group_by=resolve_equity_group_by(group_by),
        )
        parsed_sub = parse_optional_subaccount_id(
            self._resolve_sub_account_id(sub_account_id, account=account)
        )
        if parsed_sub is not None:
            request.subaccount_id = parsed_sub
        if account_codes:
            # Sent as given: the contract's AccountCode numbers.
            request.account_codes.extend(
                cast("list[catalog_pb2.AccountCode]", _account_codes(account_codes))
            )
        return await unary_auth_decoded(
            self._transport,
            LedgerReadServiceClient,
            lambda client, req: client.get_equity_history_series(req),
            request,
            equity_history_from_proto,
        )

    async def subscribe(
        self,
        *,
        account_id: str | int | None = None,
    ) -> AsyncSubscription[SubscriptionEvent[ledger_read_pb2.BalanceUpdate]]:
        """The account's balance stream: each publication, in a
        ``polyester.realtime.Publication``, as the generated
        ``ledger.read.v1.BalanceUpdate``, exactly as published and in the order
        received. Field presence and unknown fields are kept. Between
        publications the stream yields its connection's ``Disconnected`` and
        ``Resumed`` (see :mod:`polyester.realtime.events`).

        ``account`` is ``AccountCode.TRADING`` for one numbered step of the
        Trading balances at ``(trading_epoch, trading_sequence)``, whose
        ``balances`` set only the Trading fields of the assets it changed, and
        ``AccountCode.FUNDING`` for one asset's Funding balance and
        ``funding_revision``, with no position. Amounts are 18-decimal ``U128``
        messages (``(hi << 64) | lo``). The SDK does not
        buffer, reorder or merge them. After ``Disconnected``, hold the
        balances you show until the resume. ``Resumed(recovered=True)`` comes
        after every update missed meanwhile, in order: apply them as usual,
        with no reload. ``Resumed(recovered=False)`` means updates were
        missed: reload.
        Keep exact balances with the loop in the README's "Keeping exact
        balances": buffer, :meth:`list`, apply in sequence order, and reload on
        an epoch change, a gap, a stalled incomplete update or a resume that
        did not recover.

        Read the stream and :meth:`list` for the same account. An unset
        ``account_id`` here is the client's ``default_account_id``, while
        :meth:`list` with no account reads the client's
        ``default_sub_account_id`` or the main account, so name the account in
        both: ``subscribe(account_id=main_account_id)`` with
        ``list(account="main")`` for the main account, and
        ``subscribe(account_id=sub_id)`` with ``list(sub_account_id=sub_id)``
        for a sub-account.
        """
        return await subscribe_account_proto(
            self._realtime,
            channel_template="private:ledger:balances:acc_{account_id}:proto",
            account_id=account_id,
            default_account_id=self._default_account_id,
            decode=decode_balance_update_bytes,
        )
