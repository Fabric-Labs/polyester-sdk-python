"""A reply that must name what it created, changed or read refuses ID 0.

0 (or ``""`` for a string ID) is the proto default of an absent field: the
reply is refused with ``PolyesterResponseContractError`` instead of reporting
the ID ``"0"`` or ``""``, and the same reply with a real ID decodes.
"""

from __future__ import annotations

from collections.abc import Callable
from typing import Any

import pytest

from polyester import format_public_id
from polyester.codecs.decode.address_book import (
    address_book_view_from_proto,
    entry_from_create_proto,
    entry_from_update_proto,
    list_counterparties_from_proto,
    list_destinations_from_proto,
    list_entries_from_proto,
    list_internal_whitelist_from_proto,
    tag_from_create_proto,
    tag_from_update_proto,
)
from polyester.codecs.decode.alerts import price_alerts_page_from_proto
from polyester.codecs.decode.api_keys import api_key_from_get_proto, api_keys_list_from_proto
from polyester.codecs.decode.auth import me_from_proto
from polyester.codecs.decode.balances import balance_history_from_proto, balances_list_from_proto
from polyester.codecs.decode.changelog import (
    changelog_changes_page_from_proto,
    changelog_deployment_group_from_proto,
    changelog_post_from_proto,
)
from polyester.codecs.decode.dust import dust_balances_from_proto, dust_quote_from_proto
from polyester.codecs.decode.lifecycle import (
    flow_from_get_response,
    flows_by_tx_list_from_proto,
    flows_list_from_proto,
)
from polyester.codecs.decode.market_overview import market_overview_list_from_proto
from polyester.codecs.decode.orders import (
    cancel_all_from_proto,
    get_order_from_proto,
    orders_list_from_proto,
    user_trades_list_from_proto,
)
from polyester.codecs.decode.resolve import resolved_accounts_from_proto
from polyester.codecs.decode.sub_accounts import (
    get_subaccount_from_proto,
    subaccount_invites_list_from_proto,
    subaccount_members_list_from_proto,
    subaccounts_list_from_proto,
)
from polyester.codecs.decode.system import status_events_page_from_proto
from polyester.codecs.decode.transfers import transfers_list_from_proto
from polyester.codecs.decode.triggers import (
    batch_cancel_triggers_from_proto,
    cancel_oco_from_proto,
    create_oco_from_proto,
    get_trigger_from_proto,
    trigger_events_list_from_proto,
    trigger_mutation_from_proto,
    triggers_list_from_proto,
)
from polyester.codecs.wire_decode import (
    decode_api_keys_list,
    decode_balance_history,
    decode_balances_list,
    decode_internal_transfer_result,
    decode_lifecycle_flows_list,
    decode_market_overview_list,
    decode_trigger_events_list,
    decode_trigger_mutation,
    decode_triggers_list,
    decode_user_trades_list,
)
from polyester.errors import PolyesterResponseContractError
from polyester.gen.alerts.v1 import price_alerts_pb2 as alerts
from polyester.gen.auth.v1 import address_book_pb2 as ab
from polyester.gen.auth.v1 import api_keys_pb2 as api_keys
from polyester.gen.auth.v1 import auth_pb2 as auth
from polyester.gen.auth.v1 import mfa_pb2 as mfa
from polyester.gen.auth.v1 import policies_pb2 as policies
from polyester.gen.auth.v1 import resolve_pb2 as resolve
from polyester.gen.auth.v1 import subaccounts_pb2 as subaccounts
from polyester.gen.chain.analytics.v1 import analytics_read_pb2 as analytics
from polyester.gen.chain.lifecycle.v1 import lifecycle_read_pb2 as lifecycle
from polyester.gen.changelog.v1 import changelog_pb2 as changelog
from polyester.gen.ledger.read.v1 import ledger_read_pb2 as ledger_read
from polyester.gen.marketoverview.v1 import marketoverview_pb2
from polyester.gen.orders.v1 import orders_pb2 as orders
from polyester.gen.orders.v1 import orders_read_pb2 as orders_read
from polyester.gen.system.v1 import system_pb2 as system
from polyester.gen.transfer.v1 import dust_conversion_pb2 as dust_pb2
from polyester.gen.triggers.v1 import triggers_pb2 as triggers
from polyester.services.chain_analytics import zipped_asset_supply_group_from_proto
from tests.unit.support import decode_btc_batch

ARMED = triggers.TriggerStatus.STATUS_ARMED


def _batch_create(order_id: int) -> orders.BatchCreateOrdersResponse:
    return orders.BatchCreateOrdersResponse(
        results=[
            orders.BatchCreateResultItem(
                client_order_id="c1", accepted=orders.BatchCreateAccepted(order_id=order_id)
            )
        ],
        accepted_count=1,
    )


def _cancel_all_reply(order_id: int) -> orders.CancelAllOrdersResponse:
    return orders.CancelAllOrdersResponse(
        status=orders.CancelAllOrdersResponse.SUBMITTED,
        matched_orders=1,
        submitted_cancels=1,
        total_cancelled=1,
        cancelled_orders=[orders.CancelledOrder(order_id=order_id, client_order_id="c1")],
    )


def _batch_cancel_triggers(trigger_id: int) -> triggers.BatchCancelTriggersResponse:
    return triggers.BatchCancelTriggersResponse(
        results=[
            triggers.BatchCancelTriggersResultItem(
                status=triggers.BatchCancelTriggersResultItem.ACCEPTED, trigger_id=trigger_id
            )
        ],
        accepted_count=1,
    )


def _create_oco(order_list_id: int, tp: int, sl: int) -> triggers.CreateOcoResponse:
    return triggers.CreateOcoResponse(
        order_list_id=order_list_id,
        client_list_id="oco-1",
        take_profit_trigger_id=tp,
        stop_loss_trigger_id=sl,
    )


ZERO_REPLIES: dict[str, Callable[[], Any]] = {
    "CreateTrigger": lambda: trigger_mutation_from_proto(triggers.CreateTriggerResponse()),
    "CancelTrigger": lambda: trigger_mutation_from_proto(
        triggers.CancelTriggerResponse(status=ARMED)
    ),
    "PauseTrigger": lambda: trigger_mutation_from_proto(
        triggers.PauseTriggerResponse(status=ARMED)
    ),
    "ResumeTrigger": lambda: trigger_mutation_from_proto(
        triggers.ResumeTriggerResponse(status=ARMED)
    ),
    "ModifyTrigger": lambda: trigger_mutation_from_proto(
        triggers.ModifyTriggerResponse(status=ARMED)
    ),
    "CreateOco order_list_id": lambda: create_oco_from_proto(_create_oco(0, 2, 3)),
    "CreateOco take_profit_trigger_id": lambda: create_oco_from_proto(_create_oco(1, 0, 3)),
    "CreateOco stop_loss_trigger_id": lambda: create_oco_from_proto(_create_oco(1, 2, 0)),
    "CancelOco": lambda: cancel_oco_from_proto(triggers.CancelOcoResponse()),
    "BatchCancelTriggers item": lambda: batch_cancel_triggers_from_proto(_batch_cancel_triggers(0)),
    "BatchCreateOrders accepted item": lambda: decode_btc_batch(_batch_create(0)),
    "CancelAllOrders cancelled order": lambda: cancel_all_from_proto(_cancel_all_reply(0)),
    "CreateAddressBookEntry": lambda: entry_from_create_proto(
        ab.CreateAddressBookEntryResponse(entry=ab.AddressBookEntry())
    ),
    "UpdateAddressBookEntry": lambda: entry_from_update_proto(
        ab.UpdateAddressBookEntryResponse(entry=ab.AddressBookEntry())
    ),
    "CreateAddressBookTag": lambda: tag_from_create_proto(
        ab.CreateAddressBookTagResponse(tag=ab.AddressBookTag())
    ),
    "UpdateAddressBookTag": lambda: tag_from_update_proto(
        ab.UpdateAddressBookTagResponse(tag=ab.AddressBookTag())
    ),
}


@pytest.mark.parametrize("name", sorted(ZERO_REPLIES))
def test_reply_with_zero_required_id_is_refused(name: str) -> None:
    with pytest.raises(PolyesterResponseContractError):
        ZERO_REPLIES[name]()


def test_reply_with_real_required_id_decodes() -> None:
    created = trigger_mutation_from_proto(triggers.CreateTriggerResponse(trigger_id=7))
    assert (created.trigger_id, created.status) == (format_public_id("trigger", 7), "accepted")
    canceled = trigger_mutation_from_proto(
        triggers.CancelTriggerResponse(trigger_id=7, status=triggers.TriggerStatus.STATUS_CANCELED)
    )
    assert canceled.trigger_id == format_public_id("trigger", 7)
    assert create_oco_from_proto(_create_oco(1, 2, 3)).order_list_id == format_public_id(
        "order_list", 1
    )
    assert cancel_oco_from_proto(triggers.CancelOcoResponse(order_list_id=1)).order_list_id == (
        format_public_id("order_list", 1)
    )
    assert batch_cancel_triggers_from_proto(_batch_cancel_triggers(7)).results[0].trigger_id == (
        format_public_id("trigger", 7)
    )
    assert decode_btc_batch(_batch_create(9)).results[0].order_id == format_public_id("order", 9)
    assert cancel_all_from_proto(_cancel_all_reply(9)).cancelled_orders[
        0
    ].order_id == format_public_id("order", 9)
    entry = entry_from_create_proto(
        ab.CreateAddressBookEntryResponse(entry=ab.AddressBookEntry(address_book_entry_id=4))
    )
    assert entry.address_book_entry_id == format_public_id("address_book_entry", 4)
    tag = tag_from_create_proto(ab.CreateAddressBookTagResponse(tag=ab.AddressBookTag(tag_id=5)))
    assert tag.tag_id == format_public_id("address_book_tag", 5)


# Reads: a reply that lists or returns objects refuses one without its ID
# (0, or "" for a string ID). An optional nested message (a lineage, a
# session, a policy, a destination's address-book entry) is checked only when
# present. Each case builds the reply with the given ID and decodes it.
def _order(order_id: int = 7, lineage_id: int | None = None) -> orders_read.Order:
    order = orders_read.Order(order_id=order_id, symbol_id=1)
    if lineage_id is not None:
        order.lineage.CopyFrom(orders_read.OrderLineage(id=lineage_id, generation=1))
    return order


def _trade(lineage_id: int) -> orders_read.UserTrade:
    return orders_read.UserTrade(
        symbol_id=1,
        match_id=1,
        order_id=7,
        lineage=orders_read.OrderLineage(id=lineage_id, generation=1),
    )


def _entry(entry_id: int = 4, tag_id: int = 5) -> ab.AddressBookEntry:
    return ab.AddressBookEntry(
        address_book_entry_id=entry_id, tags=[ab.AddressBookTag(tag_id=tag_id)]
    )


def _invite(invite_id: int = 7, subaccount_id: int = 8) -> subaccounts.SubaccountInvite:
    return subaccounts.SubaccountInvite(id=invite_id, subaccount_id=subaccount_id)


def _change(change_id: int) -> changelog.Change:
    return changelog.Change(id=change_id)


def _post(change_id: int) -> changelog.GetPostResponse:
    return changelog.GetPostResponse(
        post=changelog.Post(
            summary=changelog.PostSummary(slug="post"),
            sections=[changelog.Section(heading="h", changes=[_change(change_id)])],
        )
    )


def _deployment_group(change_id: int) -> changelog.GetDeploymentGroupResponse:
    return changelog.GetDeploymentGroupResponse(
        group=changelog.DeploymentGroup(
            summary=changelog.DeploymentGroupSummary(slug="group"),
            attention=[changelog.DeploymentGroupAttention(change=_change(change_id))],
        )
    )


READ_REPLIES: dict[str, tuple[Callable[[Any], Any], int | str, int | str]] = {
    # A
    "GetTrigger trigger_id": (
        lambda v: get_trigger_from_proto(
            triggers.GetTriggerResponse(trigger=triggers.Trigger(trigger_id=v))
        ),
        0,
        7,
    ),
    # B
    "ListTriggers trigger_id": (
        lambda v: triggers_list_from_proto(
            triggers.ListTriggersResponse(triggers=[triggers.Trigger(trigger_id=v)])
        ),
        0,
        7,
    ),
    # C
    "ListTriggerEvents trigger_id": (
        lambda v: trigger_events_list_from_proto(
            triggers.ListTriggerEventsResponse(events=[triggers.TriggerEvent(trigger_id=v)])
        ),
        0,
        7,
    ),
    # D
    "GetOrder order_id": (
        lambda v: get_order_from_proto(orders_read.GetOrderResponse(order=_order(v))),
        0,
        7,
    ),
    "GetOrder order lineage.id": (
        lambda v: get_order_from_proto(orders_read.GetOrderResponse(order=_order(lineage_id=v))),
        0,
        3,
    ),
    "GetOrder trade lineage.id": (
        lambda v: get_order_from_proto(
            orders_read.GetOrderResponse(order=_order(), trades=[_trade(v)])
        ),
        0,
        3,
    ),
    # E
    "GetOpenOrders order_id": (
        lambda v: orders_list_from_proto(orders_read.GetOpenOrdersResponse(orders=[_order(v)])),
        0,
        7,
    ),
    "GetOpenOrders lineage.id": (
        lambda v: orders_list_from_proto(
            orders_read.GetOpenOrdersResponse(orders=[_order(lineage_id=v)])
        ),
        0,
        3,
    ),
    "GetOrderHistory order_id": (
        lambda v: orders_list_from_proto(orders_read.GetOrderHistoryResponse(orders=[_order(v)])),
        0,
        7,
    ),
    "GetOrderHistory lineage.id": (
        lambda v: orders_list_from_proto(
            orders_read.GetOrderHistoryResponse(orders=[_order(lineage_id=v)])
        ),
        0,
        3,
    ),
    # F
    "GetUserTrades lineage.id": (
        lambda v: user_trades_list_from_proto(
            orders_read.GetUserTradesResponse(trades=[_trade(v)])
        ),
        0,
        3,
    ),
    # G
    "ListAlerts alert_id": (
        lambda v: price_alerts_page_from_proto(
            alerts.ListAlertsResponse(alerts=[alerts.PriceAlert(alert_id=v)]), None
        ),
        0,
        7,
    ),
    # H
    "ListAddressBookEntries address_book_entry_id": (
        lambda v: list_entries_from_proto(
            ab.ListAddressBookEntriesResponse(entries=[_entry(entry_id=v)])
        ),
        0,
        4,
    ),
    "ListAddressBookEntries tag_id": (
        lambda v: list_entries_from_proto(
            ab.ListAddressBookEntriesResponse(entries=[_entry(tag_id=v)])
        ),
        0,
        5,
    ),
    "CreateAddressBookEntry tag_id": (
        lambda v: entry_from_create_proto(
            ab.CreateAddressBookEntryResponse(entry=_entry(tag_id=v))
        ),
        0,
        5,
    ),
    "UpdateAddressBookEntry tag_id": (
        lambda v: entry_from_update_proto(
            ab.UpdateAddressBookEntryResponse(entry=_entry(tag_id=v))
        ),
        0,
        5,
    ),
    # I
    "ListTransferDestinations address_book_entry_id": (
        lambda v: list_destinations_from_proto(
            ab.ListTransferDestinationsResponse(
                destinations=[ab.TransferDestination(address_book_entry=_entry(entry_id=v))]
            )
        ),
        0,
        4,
    ),
    "ListTransferDestinations tag_id": (
        lambda v: list_destinations_from_proto(
            ab.ListTransferDestinationsResponse(
                destinations=[ab.TransferDestination(address_book_entry=_entry(tag_id=v))]
            )
        ),
        0,
        5,
    ),
    # J
    "GetAddressBookView external address_book_entry_id": (
        lambda v: address_book_view_from_proto(
            ab.GetAddressBookViewResponse(
                entries=ab.AddressBookEntriesView(
                    external=[ab.ExternalAddressBookEntry(address_book_entry_id=v)]
                )
            )
        ),
        0,
        4,
    ),
    "GetAddressBookView internal address_book_entry_id": (
        lambda v: address_book_view_from_proto(
            ab.GetAddressBookViewResponse(
                entries=ab.AddressBookEntriesView(
                    internal=[ab.InternalAddressBookEntry(address_book_entry_id=v)]
                )
            )
        ),
        0,
        4,
    ),
    # K
    "ListInternalTransferWhitelistEntries entry_id": (
        lambda v: list_internal_whitelist_from_proto(
            ab.ListInternalTransferWhitelistEntriesResponse(
                entries=[ab.InternalTransferWhitelistEntry(entry_id=v)]
            )
        ),
        0,
        7,
    ),
    # L
    "ListTransferCounterparties counterparty_id": (
        lambda v: list_counterparties_from_proto(
            ab.ListTransferCounterpartiesResponse(
                counterparties=[ab.TransferCounterparty(counterparty_id=v)]
            )
        ),
        0,
        7,
    ),
    # M
    "GetApiKey key_id": (
        lambda v: api_key_from_get_proto(
            api_keys.GetApiKeyResponse(api_key=api_keys.ApiKey(key_id=v))
        ),
        "",
        "key-1",
    ),
    "ListApiKeys key_id": (
        lambda v: api_keys_list_from_proto(
            api_keys.ListApiKeysResponse(api_keys=[api_keys.ApiKey(key_id=v)])
        ),
        "",
        "key-1",
    ),
    "GetSubaccount api_keys key_id": (
        lambda v: get_subaccount_from_proto(
            subaccounts.GetSubaccountResponse(
                subaccount=subaccounts.Subaccount(id=4), api_keys=[api_keys.ApiKey(key_id=v)]
            )
        ),
        "",
        "key-1",
    ),
    # N
    "Me account_id": (lambda v: me_from_proto(auth.MeResponse(account_id=v)), 0, 7),
    "Me session.session_id": (
        lambda v: me_from_proto(
            auth.MeResponse(account_id=7, session=mfa.SessionInfo(session_id=v))
        ),
        "",
        "session-1",
    ),
    # P
    "GetSubaccount subaccount.id": (
        lambda v: get_subaccount_from_proto(
            subaccounts.GetSubaccountResponse(subaccount=subaccounts.Subaccount(id=v))
        ),
        0,
        7,
    ),
    "ListSubaccounts subaccounts.id": (
        lambda v: subaccounts_list_from_proto(
            subaccounts.ListSubaccountsResponse(subaccounts=[subaccounts.Subaccount(id=v)])
        ),
        0,
        7,
    ),
    # Q
    "GetSubaccount invites.id": (
        lambda v: get_subaccount_from_proto(
            subaccounts.GetSubaccountResponse(
                subaccount=subaccounts.Subaccount(id=4), invites=[_invite(invite_id=v)]
            )
        ),
        0,
        7,
    ),
    "GetSubaccount invites.subaccount_id": (
        lambda v: get_subaccount_from_proto(
            subaccounts.GetSubaccountResponse(
                subaccount=subaccounts.Subaccount(id=4), invites=[_invite(subaccount_id=v)]
            )
        ),
        0,
        8,
    ),
    "ListSubaccountInvites invites.id": (
        lambda v: subaccount_invites_list_from_proto(
            subaccounts.ListSubaccountInvitesResponse(invites=[_invite(invite_id=v)])
        ),
        0,
        7,
    ),
    "ListSubaccountInvites invites.subaccount_id": (
        lambda v: subaccount_invites_list_from_proto(
            subaccounts.ListSubaccountInvitesResponse(invites=[_invite(subaccount_id=v)])
        ),
        0,
        8,
    ),
    # R
    "GetSubaccount policy.id": (
        lambda v: get_subaccount_from_proto(
            subaccounts.GetSubaccountResponse(
                subaccount=subaccounts.Subaccount(id=4), policy=policies.SubaccountPolicyView(id=v)
            )
        ),
        0,
        7,
    ),
    # S
    "GetZippedAssetSupplyGroup group_id": (
        lambda v: zipped_asset_supply_group_from_proto(
            analytics.GetZippedAssetSupplyGroupResponse(group_id=v)
        ),
        "",
        "group-1",
    ),
    # T
    "GetFlowById flow_id": (
        lambda v: flow_from_get_response(
            lifecycle.GetFlowResponse(
                flow=lifecycle.FlowDetailView(summary=lifecycle.FlowSummaryView(flow_id=v))
            )
        ),
        "",
        "flow-1",
    ),
    "ListFlows flow_id": (
        lambda v: flows_list_from_proto(
            lifecycle.ListFlowsResponse(flows=[lifecycle.FlowSummaryView(flow_id=v)])
        ),
        "",
        "flow-1",
    ),
    "ListFlowsByTx flow_id": (
        lambda v: flows_by_tx_list_from_proto(
            lifecycle.ListFlowsByTxResponse(matches=[lifecycle.FlowTxMatchView(flow_id=v)])
        ),
        "",
        "flow-1",
    ),
    # U
    "ListChanges change.id": (
        lambda v: changelog_changes_page_from_proto(
            changelog.ListChangesResponse(changes=[changelog.ChangeEntry(change=_change(v))])
        ),
        0,
        7,
    ),
    "GetPost change.id": (lambda v: changelog_post_from_proto(_post(v)), 0, 7),
    "GetDeploymentGroup change.id": (
        lambda v: changelog_deployment_group_from_proto(_deployment_group(v)),
        0,
        7,
    ),
    # V
    "ListTransfers transfer_id": (
        lambda v: transfers_list_from_proto(
            ledger_read.ListTransfersResponse(transfers=[ledger_read.TransferRow(transfer_id=v)])
        ),
        "",
        "tr-1",
    ),
    # The JSON decoders refuse what their binary siblings refuse.
    "ListFlows flow_id (JSON)": (
        lambda v: decode_lifecycle_flows_list({"flows": [{"flowId": v}]}),
        "",
        "flow-1",
    ),
    "CreateInternalTransfer transfer_id (JSON)": (
        lambda v: decode_internal_transfer_result({"requestId": "req-1", "transferId": v}),
        "",
        "tr-1",
    ),
    "ListTriggers trigger_id (JSON)": (
        lambda v: decode_triggers_list({"triggers": [{"triggerId": v}]}),
        "0",
        "7",
    ),
    "CancelTrigger trigger_id (JSON)": (
        lambda v: decode_trigger_mutation({"triggerId": v, "status": "STATUS_CANCELED"}),
        "",
        "7",
    ),
    "ListTriggerEvents trigger_id (JSON)": (
        lambda v: decode_trigger_events_list({"events": [{"triggerId": v}]}),
        "",
        "7",
    ),
    "ListApiKeys key_id (JSON)": (
        lambda v: decode_api_keys_list({"apiKeys": [{"keyId": v}]}),
        "",
        "ak_1",
    ),
    # W
    "ListStatusEvents id": (
        lambda v: status_events_page_from_proto(
            system.ListStatusEventsResponse(events=[system.StatusEvent(id=v)])
        ),
        0,
        7,
    ),
}


# A trigger ID is a uint64: zero is no ID whether JSON carries it as the
# number 0 or the string "0", checked before the number is converted.
JSON_TRIGGER_ID_DECODERS: dict[str, Callable[[Any], Any]] = {
    "ListTriggers": lambda v: decode_triggers_list({"triggers": [{"triggerId": v}]}),
    "CancelTrigger": lambda v: decode_trigger_mutation(
        {"triggerId": v, "status": "STATUS_CANCELED"}
    ),
    "ListTriggerEvents": lambda v: decode_trigger_events_list({"events": [{"triggerId": v}]}),
}


@pytest.mark.parametrize("zero", [0, "0"], ids=["number", "string"])
@pytest.mark.parametrize("operation", sorted(JSON_TRIGGER_ID_DECODERS))
def test_a_json_trigger_id_of_zero_is_refused(operation: str, zero: Any) -> None:
    decode = JSON_TRIGGER_ID_DECODERS[operation]
    with pytest.raises(PolyesterResponseContractError, match=f"{operation}: missing trigger_id"):
        decode(zero)
    decode(7)
    decode("8")


@pytest.mark.parametrize("name", sorted(READ_REPLIES))
def test_read_reply_without_required_id_is_refused(name: str) -> None:
    decode, missing, _real = READ_REPLIES[name]
    operation = name.split(" ", 1)[0]
    with pytest.raises(PolyesterResponseContractError, match=operation):
        decode(missing)


@pytest.mark.parametrize("name", sorted(READ_REPLIES))
def test_read_reply_with_required_id_decodes(name: str) -> None:
    decode, _missing, real = READ_REPLIES[name]
    decode(real)


def test_absent_optional_nested_messages_are_not_checked() -> None:
    assert me_from_proto(auth.MeResponse(account_id=7)).session is None
    destinations = list_destinations_from_proto(
        ab.ListTransferDestinationsResponse(destinations=[ab.TransferDestination()])
    )
    assert destinations.destinations[0].address_book_entry is None
    subaccount = get_subaccount_from_proto(
        subaccounts.GetSubaccountResponse(subaccount=subaccounts.Subaccount(id=4))
    )
    assert subaccount.policy is None


# A successful get without the object it exists to return breaks the contract:
# it is refused, never read as "none" (a real not-found is an API error).
MISSING_OBJECT_REPLIES: dict[str, Callable[[], Any]] = {
    "GetTrigger": lambda: get_trigger_from_proto(triggers.GetTriggerResponse()),
    "GetOrder": lambda: get_order_from_proto(orders_read.GetOrderResponse()),
    "GetApiKey": lambda: api_key_from_get_proto(api_keys.GetApiKeyResponse()),
    "GetSubaccount": lambda: get_subaccount_from_proto(subaccounts.GetSubaccountResponse()),
    "GetFlowById": lambda: flow_from_get_response(lifecycle.GetFlowResponse()),
    "GetFlowById summary": lambda: flow_from_get_response(
        lifecycle.GetFlowResponse(flow=lifecycle.FlowDetailView())
    ),
    "GetPost": lambda: changelog_post_from_proto(changelog.GetPostResponse()),
    "GetDeploymentGroup": lambda: changelog_deployment_group_from_proto(
        changelog.GetDeploymentGroupResponse()
    ),
}


@pytest.mark.parametrize("name", sorted(MISSING_OBJECT_REPLIES))
def test_get_reply_without_its_object_is_refused(name: str) -> None:
    with pytest.raises(PolyesterResponseContractError, match=name.split(" ", 1)[0]):
        MISSING_OBJECT_REPLIES[name]()


NEW_READ_REPLIES: dict[str, tuple[Callable[[Any], Any], int, int]] = {
    "GetAddressBookView tag_id": (
        lambda v: address_book_view_from_proto(
            ab.GetAddressBookViewResponse(tags=[ab.AddressBookTagSummary(tag_id=v)])
        ),
        0,
        7,
    ),
    "ListStatusEvents update id": (
        lambda v: status_events_page_from_proto(
            system.ListStatusEventsResponse(
                events=[system.StatusEvent(id=7, updates=[system.StatusEventUpdate(id=v)])]
            )
        ),
        0,
        1,
    ),
    "GetSubaccount member account_id": (
        lambda v: get_subaccount_from_proto(
            subaccounts.GetSubaccountResponse(
                subaccount=subaccounts.Subaccount(id=4),
                members=[subaccounts.SubaccountMemberView(account_id=v)],
            )
        ),
        0,
        8,
    ),
    "GetSubaccount balances asset_id": (
        lambda v: get_subaccount_from_proto(
            subaccounts.GetSubaccountResponse(
                subaccount=subaccounts.Subaccount(id=4),
                balances=ledger_read.GetBalancesResponse(
                    balances=[ledger_read.AssetBalance(asset_id=v)]
                ),
            )
        ),
        0,
        3,
    ),
    "ListSubaccountMembers member account_id": (
        lambda v: subaccount_members_list_from_proto(
            subaccounts.ListSubaccountMembersResponse(
                members=[subaccounts.SubaccountMemberView(account_id=v)]
            )
        ),
        0,
        8,
    ),
    "ResolveAccount account_id": (
        lambda v: resolved_accounts_from_proto(
            resolve.ResolveAccountResponse(matches=[resolve.ResolvedAccount(account_id=v)])
        ),
        0,
        8,
    ),
}


@pytest.mark.parametrize("name", sorted(NEW_READ_REPLIES))
def test_more_read_replies_refuse_a_zero_required_id(name: str) -> None:
    decode, missing, real = NEW_READ_REPLIES[name]
    with pytest.raises(PolyesterResponseContractError, match=name.split(" ", 1)[0]):
        decode(missing)
    decode(real)


# A list item without its identifying ID is refused as an order, trigger or
# transfer without its ID already is, binary and JSON alike: a trade (of a
# trades page or of an order) without its match_id, order_id or symbol_id, a
# balance, balance history series or dust balance (listed or quoted) without
# its asset_id, and a market without its symbol_id. None of these IDs is ever
# 0: match IDs start above 0, and asset 0 and symbol 0 are "all" in requests.
EMPTY_LIST_ITEMS: dict[str, tuple[Callable[[], Any], str]] = {
    "GetUserTrades": (
        lambda: user_trades_list_from_proto(
            orders_read.GetUserTradesResponse(trades=[orders_read.UserTrade()])
        ),
        "match_id",
    ),
    "GetUserTrades (JSON)": (lambda: decode_user_trades_list({"trades": [{}]}), "match_id"),
    "GetOrder trades": (
        lambda: get_order_from_proto(
            orders_read.GetOrderResponse(order=_order(), trades=[orders_read.UserTrade()])
        ),
        "match_id",
    ),
    "GetBalances": (
        lambda: balances_list_from_proto(
            ledger_read.GetBalancesResponse(balances=[ledger_read.AssetBalance()])
        ),
        "asset_id",
    ),
    "GetBalances (JSON)": (lambda: decode_balances_list({"balances": [{}]}), "asset_id"),
    "GetBalanceHistory": (
        lambda: balance_history_from_proto(
            ledger_read.GetBalanceHistoryResponse(series=[ledger_read.BalanceSeries()])
        ),
        "asset_id",
    ),
    "GetBalanceHistory (JSON)": (lambda: decode_balance_history({"series": [{}]}), "asset_id"),
    "ListDustBalances": (
        lambda: dust_balances_from_proto(
            dust_pb2.ListDustBalancesResponse(balances=[dust_pb2.DustBalance()])
        ),
        "asset_id",
    ),
    "QuoteDustConversion": (
        lambda: dust_quote_from_proto(
            dust_pb2.QuoteDustConversionResponse(balances=[dust_pb2.DustBalance()])
        ),
        "asset_id",
    ),
    "ListMarketOverview": (
        lambda: market_overview_list_from_proto(
            marketoverview_pb2.ListMarketOverviewResponse(
                markets=[marketoverview_pb2.MarketOverview()]
            )
        ),
        "symbol_id",
    ),
    "ListMarketOverview (JSON)": (
        lambda: decode_market_overview_list({"markets": [{}]}),
        "symbol_id",
    ),
}


@pytest.mark.parametrize("name", sorted(EMPTY_LIST_ITEMS))
def test_a_list_item_without_its_id_is_refused(name: str) -> None:
    decode, field = EMPTY_LIST_ITEMS[name]
    operation = name.split(" ", 1)[0]
    with pytest.raises(PolyesterResponseContractError, match=f"^{operation}: missing {field}$"):
        decode()


@pytest.mark.parametrize(
    ("trade", "field"),
    [
        ({"match_id": 0, "order_id": 7, "symbol_id": 1}, "match_id"),
        ({"match_id": 9, "order_id": 0, "symbol_id": 1}, "order_id"),
        ({"match_id": 9, "order_id": 7, "symbol_id": 0}, "symbol_id"),
    ],
)
def test_a_trade_without_one_of_its_ids_is_refused(trade: dict[str, int], field: str) -> None:
    reply = orders_read.GetUserTradesResponse(trades=[orders_read.UserTrade(**trade)])
    with pytest.raises(PolyesterResponseContractError, match=f"^GetUserTrades: missing {field}$"):
        user_trades_list_from_proto(reply)


def test_an_empty_list_stays_empty() -> None:
    assert user_trades_list_from_proto(orders_read.GetUserTradesResponse()).trades == []
    assert decode_user_trades_list({"trades": []}).trades == []
    assert balances_list_from_proto(ledger_read.GetBalancesResponse()).balances == []
    assert decode_balances_list({"balances": []}).balances == []
    assert balance_history_from_proto(ledger_read.GetBalanceHistoryResponse()).series == []
    assert decode_balance_history({"series": []}).series == []
    assert dust_balances_from_proto(dust_pb2.ListDustBalancesResponse()).balances == []
    empty_markets = marketoverview_pb2.ListMarketOverviewResponse()
    assert market_overview_list_from_proto(empty_markets).markets == []
    assert decode_market_overview_list({"markets": []}).markets == []


def test_a_real_item_with_zero_amounts_decodes() -> None:
    trades = user_trades_list_from_proto(
        orders_read.GetUserTradesResponse(
            trades=[orders_read.UserTrade(match_id=9, order_id=7, symbol_id=1, qty_scaled=0)]
        )
    ).trades
    assert [(t.match_id, t.order_id, t.symbol_id, t.qty.scaled) for t in trades] == [
        ("9", format_public_id("order", 7), 1, 0)
    ]
    balances = balances_list_from_proto(
        ledger_read.GetBalancesResponse(balances=[ledger_read.AssetBalance(asset_id=3)])
    ).balances
    assert [(b.asset_id, b.trading, b.available) for b in balances] == [(3, "0", "0")]
    dust = dust_balances_from_proto(
        dust_pb2.ListDustBalancesResponse(balances=[dust_pb2.DustBalance(asset_id=3)])
    ).balances
    assert [(d.asset_id, d.quantity.scaled) for d in dust] == [(3, 0)]
    markets = market_overview_list_from_proto(
        marketoverview_pb2.ListMarketOverviewResponse(
            markets=[marketoverview_pb2.MarketOverview(symbol_id=1)]
        )
    ).markets
    assert [m.symbol_id for m in markets] == [1]


def test_a_series_with_zero_points_and_a_real_asset_decodes() -> None:
    history = balance_history_from_proto(
        ledger_read.GetBalanceHistoryResponse(
            points=0, series=[ledger_read.BalanceSeries(asset_id=3)]
        )
    )
    assert [(s.asset_id, s.balance) for s in history.series] == [(3, [])]
    json_history = decode_balance_history({"points": 0, "series": [{"assetId": 3}]})
    assert [(s.asset_id, s.balance) for s in json_history.series] == [(3, [])]
