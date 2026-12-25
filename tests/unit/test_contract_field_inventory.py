"""Every field of the requests and replies public contracts 1945423c, 5c2119f and
later ones added or changed, and of the lifecycle flow views, is classified.

``testdata/contract_field_inventory.tsv`` lists each field of those messages,
and of the messages nested in their new replies, as ``covered`` (naming the
SDK argument or model attribute that carries it) or ``omitted`` with a reason.
A field the contract adds, a listed field that is gone, or a covered model
attribute the SDK no longer has fails this test.
"""

from __future__ import annotations

import inspect
import re
from pathlib import Path

from google.protobuf import descriptor_pool

import polyester.errors
import polyester.gen.ai.v1.assistant_pb2  # noqa: F401
import polyester.gen.auth.v1.auth_pb2  # noqa: F401
import polyester.gen.auth.v1.sessions_pb2  # noqa: F401
import polyester.gen.auth.v1.subaccounts_pb2  # noqa: F401
import polyester.gen.chain.lifecycle.v1.lifecycle_read_pb2  # noqa: F401
import polyester.gen.changelog.v1.changelog_pb2  # noqa: F401
import polyester.gen.ledger.read.v1.ledger_read_pb2  # noqa: F401
import polyester.gen.ledger.read.v1.statement_export_pb2  # noqa: F401
import polyester.gen.lending.v1.lending_explorer_pb2  # noqa: F401
import polyester.gen.lending.v1.lending_read_pb2  # noqa: F401
import polyester.gen.marketdata.v1.marketdata_pb2  # noqa: F401
import polyester.gen.notifications.v1.notifications_pb2  # noqa: F401
import polyester.gen.orderbook.v1.orderbook_pb2  # noqa: F401
import polyester.gen.orders.v1.orders_pb2  # noqa: F401
import polyester.gen.orders.v1.orders_read_pb2  # noqa: F401
import polyester.gen.partner.v1.partner_pb2  # noqa: F401
import polyester.gen.pnl.v1.pnl_pb2  # noqa: F401
import polyester.gen.tradews.v1.trade_ws_pb2  # noqa: F401
import polyester.gen.transfer.v1.dust_conversion_pb2  # noqa: F401
import polyester.gen.transfer.v1.internal_transfer_pb2  # noqa: F401
import polyester.gen.triggers.v1.triggers_pb2  # noqa: F401
import polyester.gen.vip.v1.vip_pb2  # noqa: F401
import polyester.models
from polyester.services.dust_conversions import AsyncDustConversionsService
from polyester.services.internal_transfers import AsyncInternalTransfersService
from polyester.services.lifecycle import AsyncLifecycleService
from polyester.services.market_data import AsyncMarketDataService
from polyester.services.orderbook import AsyncOrderbookService
from polyester.services.orders import AsyncOrdersService
from polyester.services.pnl import AsyncProfitAndLossService
from polyester.services.statements import AsyncStatementsService
from polyester.services.sub_accounts import AsyncSubAccountsService
from polyester.services.triggers import AsyncTriggersService

INVENTORY = Path(__file__).parents[2] / "testdata" / "contract_field_inventory.tsv"

MESSAGES = [
    "auth.v1.AuthErrorDetail",
    "chain.lifecycle.v1.GetAccountFlowRequest",
    "chain.lifecycle.v1.GetAccountFlowResponse",
    "chain.lifecycle.v1.ListAccountFlowsRequest",
    "chain.lifecycle.v1.ListAccountFlowsResponse",
    # The lifecycle flow views every flow read and update decodes.
    "chain.lifecycle.v1.FlowSummaryView",
    "chain.lifecycle.v1.FlowTxMatchView",
    "chain.lifecycle.v1.AssetIds",
    "chain.lifecycle.v1.RequestFee",
    "chain.lifecycle.v1.FlowSummaryProgressView",
    "chain.lifecycle.v1.FlowTimelineItemView",
    # The lifecycle flow detail views get_flow, get_account_flow and the flow
    # detail stream decode.
    "chain.lifecycle.v1.FlowDetailView",
    "chain.lifecycle.v1.FlowStepView",
    "chain.lifecycle.v1.FlowStepActivityView",
    "ledger.read.v1.BalanceSeries",
    "ledger.read.v1.GetBalanceHistoryResponse",
    "ledger.read.v1.CreateStatementExportRequest",
    "ledger.read.v1.CreateStatementExportResponse",
    "ledger.read.v1.GetStatementExportRequest",
    "ledger.read.v1.GetStatementExportResponse",
    "ledger.read.v1.ListStatementExportsRequest",
    "ledger.read.v1.ListStatementExportsResponse",
    "ledger.read.v1.StatementExport",
    "orderbook.v1.GetOrderBookRequest",
    "orderbook.v1.GetOrderBookResponse",
    "orders.v1.ErrorDetail",
    "ledger.read.v1.ErrorDetail",
    "transfer.v1.BatchCreateInternalTransfersRequest",
    "transfer.v1.InternalTransferBatchLeg",
    "transfer.v1.BatchCreateInternalTransfersResponse",
    "transfer.v1.InternalTransferBatchLegResult",
    "transfer.v1.ResolvedDestination",
    "transfer.v1.ListDustBalancesRequest",
    "transfer.v1.ListDustBalancesResponse",
    "transfer.v1.QuoteDustConversionRequest",
    "transfer.v1.QuoteDustConversionResponse",
    "transfer.v1.CreateDustConversionRequest",
    "transfer.v1.CreateDustConversionResponse",
    "transfer.v1.GetDustConversionRequest",
    "transfer.v1.GetDustConversionResponse",
    "transfer.v1.ListDustConversionsRequest",
    "transfer.v1.ListDustConversionsResponse",
    "transfer.v1.DustBalance",
    "transfer.v1.DustAssetPrice",
    "transfer.v1.DustSource",
    "transfer.v1.DustConversion",
    # Public contract c35662b (0.93.5).
    "auth.v1.TimestampWindow",
    "auth.v1.ListAccountActivityRequest",
    "auth.v1.ListAccountActivityResponse",
    "chain.withdraw.v1.GetWalletBalancesResponse",
    "chain.withdraw.v1.UnavailableWalletAsset",
    "chain.zipper.v1.ZippedAssetSupplyUpdate",
    "ledger.read.v1.CancelStatementExportRequest",
    "ledger.read.v1.CancelStatementExportResponse",
    "ledger.read.v1.GetStatementExportDownloadUrlRequest",
    "ledger.read.v1.GetStatementExportDownloadUrlResponse",
    "marketdata.v1.AssetMarketFlag",
    "marketdata.v1.AssetMarketStats",
    "marketdata.v1.AssetMarketValue",
    "system.v1.GetTimeResponse",
    "system.v1.GetVersionResponse",
    "system.v1.SDKVersion",
    "transfer.v1.GetInternalTransferBatchRequest",
    "transfer.v1.GetInternalTransferBatchResponse",
    "triggers.v1.LadderDetails",
    # Public contract ebfc83b (0.93.9).
    "auth.v1.ActivityEvent",
    "auth.v1.ActivityActor",
    "auth.v1.ActivityItem",
    "marketdata.v1.GetIndexPriceCandlesRequest",
    "marketdata.v1.GetIndexPriceCandlesResponse",
    # Public contract da1aa89 (0.93.11).
    "transfer.v1.AbandonInternalTransferBatchRequest",
    "transfer.v1.AbandonInternalTransferBatchResponse",
    # Public contract 72d5cf6 (0.94.1).
    "triggers.v1.PovTrigger",
    "triggers.v1.PovDetails",
    "changelog.v1.PostArtwork",
    # Public contract ec4b8d8 (0.94.2).
    "orders.v1.StaticPeg",
    "pnl.v1.GetTradingStatisticsRequest",
    "pnl.v1.TradingStatisticsRange",
    "pnl.v1.GetTradingStatisticsResponse",
    "pnl.v1.DailyProfitAndLoss",
    "pnl.v1.ListDailyProfitAndLossResponse",
    # Public contract 0.94.5.
    "ledger.read.v1.GetStatementHistoryRequest",
    "ledger.read.v1.GetStatementHistoryResponse",
    # Public contract 0.94.10.
    "triggers.v1.LadderTrigger",
    "triggers.v1.LadderRange",
    "triggers.v1.LadderPrices",
    "auth.v1.ActivitySessionsEnded",
    "auth.v1.ApproximateLocation",
    "auth.v1.EndSessionsRequest",
    "auth.v1.EndSessionsResponse",
    "auth.v1.ListSessionsRequest",
    "auth.v1.ListSessionsResponse",
    "auth.v1.Session",
    "auth.v1.SessionDevice",
    "auth.v1.SessionEndAcknowledgement",
    "auth.v1.SignOutResponse",
    "lending.v1.GetLendingAccountRequest",
    "lending.v1.GetLendingAccountResponse",
    "lending.v1.LendingPosition",
    "orders.v1.CancelOrderListRequest",
    "orders.v1.CancelOrderListResponse",
    "orders.v1.CreateOrderListRequest",
    "orders.v1.CreateOrderListResponse",
    "orders.v1.GetOrderListRequest",
    "orders.v1.GetOrderListResponse",
    "orders.v1.ListOrderListsRequest",
    "orders.v1.ListOrderListsResponse",
    "orders.v1.OrderList",
    "orders.v1.OrderListLimit",
    "orders.v1.OrderListMembership",
    "orders.v1.OrderListOco",
    # The sub-account list and its limit.
    "auth.v1.ListSubaccountsResponse",
    "auth.v1.SubaccountLimit",
    # Public contract 0.94.16.
    "ai.v1.BalancesTable",
    "lending.v1.AccountLiquidation",
    "marketdata.v1.ErrorDetail",
    "orderbook.v1.ErrorDetail",
    "orders.v1.DryRunTriggerEffect",
    "partner.v1.SubmitAmbassadorApplicationRequest",
    "partner.v1.SubmitBrokerApplicationRequest",
    "triggers.v1.TriggerHold",
    "vip.v1.VIPTier",
]

# Fields a contract added to a message whose other fields are not listed.
FIELDS = [
    # Public contract 0.94.10.
    "auth.v1.ActivitySessionDetails.sessions_ended",
    "auth.v1.LoginWithWalletRequest.installation_id",
    "ledger.read.v1.TransferRow.flow_id",
    "lending.v1.EmergencyFund.pool_version",
    "lending.v1.Pool.version",
    "notifications.v1.BotNotice.held_back_messages",
    "notifications.v1.BotNotice.message",
    "orders.v1.Order.order_list",
    "tradews.v1.AckResponse.cancel_order_list",
    "tradews.v1.AckResponse.create_order_list",
    "tradews.v1.ClientFrame.cancel_order_list",
    "tradews.v1.ClientFrame.create_order_list",
    # Public contract 0.94.16.
    "auth.v1.LoginWithWalletRequest.invitation_code",
    "triggers.v1.Trigger.fire_refusal_reason",
    "triggers.v1.Trigger.hold",
]

METHODS = {
    "lifecycle.list_account_flows": AsyncLifecycleService.list_account_flows,
    "lifecycle.get_account_flow": AsyncLifecycleService.get_account_flow,
    "statements.create_export": AsyncStatementsService.create_export,
    "statements.get_export": AsyncStatementsService.get_export,
    "statements.list_exports": AsyncStatementsService.list_exports,
    "statements.cancel_export": AsyncStatementsService.cancel_export,
    "statements.get_export_download_url": AsyncStatementsService.get_export_download_url,
    "statements.get_history": AsyncStatementsService.get_history,
    "internal_transfers.get_batch": AsyncInternalTransfersService.get_batch,
    "internal_transfers.abandon_batch": AsyncInternalTransfersService.abandon_batch,
    "internal_transfers.abandon_batch_matching": (
        AsyncInternalTransfersService.abandon_batch_matching
    ),
    "internal_transfers.get_batch_by_key": AsyncInternalTransfersService.get_batch_by_key,
    "sub_accounts.list_account_activity": AsyncSubAccountsService.list_account_activity,
    "dust_conversions.list_balances": AsyncDustConversionsService.list_balances,
    "dust_conversions.quote": AsyncDustConversionsService.quote,
    "dust_conversions.convert": AsyncDustConversionsService.convert,
    "dust_conversions.get": AsyncDustConversionsService.get,
    "dust_conversions.list": AsyncDustConversionsService.list,
    "internal_transfers.batch_create": AsyncInternalTransfersService.batch_create,
    "orderbook.get": AsyncOrderbookService.get,
    "market_data.get_index_price_candles": AsyncMarketDataService.get_index_price_candles,
    "triggers.create": AsyncTriggersService.create,
    "pnl.get_trading_statistics": AsyncProfitAndLossService.get_trading_statistics,
    "pnl.list_daily": AsyncProfitAndLossService.list_daily,
    "orders.create_order_list": AsyncOrdersService.create_order_list,
    "orders.cancel_order_list": AsyncOrdersService.cancel_order_list,
    "orders.get_order_list": AsyncOrdersService.get_order_list,
    "orders.list_order_lists": AsyncOrdersService.list_order_lists,
}


def _inventory() -> dict[str, tuple[str, str]]:
    listed: dict[str, tuple[str, str]] = {}
    for line in INVENTORY.read_text().splitlines():
        if not line or line.startswith("#"):
            continue
        field, kind, name = line.split("\t")
        assert kind in ("covered", "omitted"), line
        assert name, f"{field} needs a name or a reason"
        assert field not in listed, f"{field} is listed twice"
        listed[field] = (kind, name)
    return listed


def _check_covered(field: str, name: str) -> list[str]:
    """Each comma-separated name must exist: ``Model.attr`` (or a bare
    ``attr`` of the previous model), ``service.method arg`` (or a bare ``arg``
    of the previous method), or a whole ``Model``."""
    problems: list[str] = []
    owner: object | None = None
    params: set[str] | None = None
    for part in re.sub(r"\s*\(.*?\)", "", name).split(","):
        words = part.strip().split(" ")
        if words[0] in METHODS:
            params = set(inspect.signature(METHODS[words[0]]).parameters)
            owner = None
            words = words[1:]
        elif "." in words[0]:
            model_name, attr = words[0].rsplit(".", 1)
            owner = getattr(polyester.models, model_name, None) or getattr(
                polyester.errors, model_name, None
            )
            params = None
            if owner is None:
                problems.append(f"{field}: no model {model_name}")
                continue
            words = [attr]
        elif getattr(polyester.models, words[0], None) is not None and len(words) == 1:
            continue
        for word in words:
            if params is not None:
                if word not in params:
                    problems.append(f"{field}: no argument {word}")
            elif owner is not None:
                # An error's fields are its parameters or its class attributes.
                attrs = set(getattr(owner, "__struct_fields__", ())) or {
                    *inspect.signature(owner.__init__).parameters,  # type: ignore[misc]
                    *vars(owner),
                }
                if word not in attrs:
                    problems.append(f"{field}: {owner.__name__} has no {word}")  # type: ignore[attr-defined]
            else:
                problems.append(f"{field}: cannot resolve {word!r}")
    return problems


def test_contract_field_inventory_covers_every_new_field() -> None:
    listed = _inventory()
    pool = descriptor_pool.Default()
    present = {
        f"{name}.{field.name}"
        for name in MESSAGES
        for field in pool.FindMessageTypeByName(name).fields
    } | {
        name
        for name in FIELDS
        if name.rsplit(".", 1)[1]
        in pool.FindMessageTypeByName(name.rsplit(".", 1)[0]).fields_by_name
    }
    unlisted = sorted(present - set(listed))
    gone = sorted(set(listed) - present)
    assert not unlisted and not gone, f"unlisted: {unlisted}; listed but gone: {gone}"
    problems = [
        problem
        for field, (kind, name) in listed.items()
        if kind == "covered"
        for problem in _check_covered(field, name)
    ]
    assert not problems, problems
