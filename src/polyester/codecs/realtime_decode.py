from __future__ import annotations

from collections.abc import Callable, Iterable
from typing import Any, TypeVar

from google.protobuf.message import Message

from polyester.catalogs import CatalogManager
from polyester.codecs.decode.api_keys import api_key_from_proto
from polyester.codecs.decode.common import require_id, required_id_text
from polyester.codecs.decode.lifecycle import flow_detail_from_proto, flow_summary_from_proto
from polyester.codecs.decode.market_data import candle_point_from_proto
from polyester.codecs.decode.market_overview import (
    live_price_band_from_response,
    market_overview_entry_from_proto,
)
from polyester.codecs.decode.orders import (
    OrderScales,
    PairSymbols,
    require_trade_ids,
    scaled_user_trade_from_proto,
    user_trade_from_proto,
)
from polyester.codecs.decode.policies import api_policy_from_proto, subaccount_policy_from_proto
from polyester.codecs.decode.sub_accounts import subaccount_from_proto
from polyester.codecs.decode.transfers import ledger_transfer_from_proto
from polyester.codecs.decode.triggers import (
    TriggerSymbols,
    scaled_trigger_from_proto,
    trigger_event_from_proto,
)
from polyester.codecs.proto_helpers import optional_timestamp
from polyester.codecs.public_id import is_id_field
from polyester.errors import PolyesterRealtimeError
from polyester.gen.ledger.read.v1 import ledger_read_pb2
from polyester.models import ApiData, LedgerTransfer, UserTrade
from polyester.models.auth import AccountIdentity
from polyester.models.market import Candle, LivePriceBand, MarketOverviewList, MarketTrade
from polyester.models.policies import ApiPolicy, SubaccountPolicy
from polyester.models.realtime import AddressBookViewInvalidation, OrderBookDeltaUpdate
from polyester.models.sub_accounts import SubAccount
from polyester.models.trading import (
    ApiKeySummary,
    LifecycleFlowDetail,
    LifecycleFlowSummary,
    Trigger,
    TriggerEvent,
)

T = TypeVar("T")
M = TypeVar("M", bound=Message)
MAX_REALTIME_MESSAGE_BYTES = 4 * 1024 * 1024


def _named(msg: M, *fields: str) -> M:
    """``msg``, a published object, once it names each required ``field``: a
    payload that names none (0, ``""``, or ``"0"`` for a 128-bit ID) breaks
    the contract and is refused, naming the message, as a read refuses it."""
    name = msg.DESCRIPTOR.name
    for field in fields:
        if is_id_field(msg.DESCRIPTOR.fields_by_name[field]):
            required_id_text(name, msg, field)
        else:
            require_id(name, field, getattr(msg, field))
    return msg


def _trade(msg: Any) -> Any:
    require_trade_ids("UserTrade", msg)
    return msg


def _parse_proto(payload: bytes, message_cls):
    if not payload:
        raise PolyesterRealtimeError("proto decode: empty publication payload")
    if len(payload) > MAX_REALTIME_MESSAGE_BYTES:
        raise PolyesterRealtimeError(
            f"proto decode: publication exceeds {MAX_REALTIME_MESSAGE_BYTES} bytes"
        )
    message = message_cls()
    try:
        message.ParseFromString(payload)
    except Exception as exc:
        raise PolyesterRealtimeError(f"proto decode: {exc}") from exc
    return message


def _decode_batch_members(
    events: Iterable[Any], decode: Callable[[Any], T]
) -> list[T | PolyesterRealtimeError]:
    """Decode every event of a batch publication in order.

    A member that fails to decode becomes a ``PolyesterRealtimeError`` in its
    slot, so one malformed event never drops the rest of its batch.
    """
    members: list[T | PolyesterRealtimeError] = []
    for index, event in enumerate(events):
        try:
            members.append(decode(event))
        except Exception as exc:
            error = PolyesterRealtimeError(f"batch event {index}: {exc}")
            error.__cause__ = exc
            members.append(error)
    return members


def decode_balance_update_bytes(payload: bytes) -> ledger_read_pb2.BalanceUpdate:
    """A balance stream publication as the generated message, as published:
    field presence and unknown fields are kept, nothing is converted."""
    message: ledger_read_pb2.BalanceUpdate = _parse_proto(payload, ledger_read_pb2.BalanceUpdate)
    # Each transfer row names its transfer, as a transfer read requires.
    for row in message.transfers:
        required_id_text("BalanceUpdate", row, "transfer_id", "transfers.transfer_id")
    return message


def decode_user_trade_bytes(payload: bytes) -> UserTrade:
    from polyester.gen.orders.v1.orders_read_pb2 import UserTrade as UserTradePb

    return user_trade_from_proto(_trade(_parse_proto(payload, UserTradePb)))


def decode_user_trade_batch_bytes(
    payload: bytes,
    *,
    scales: OrderScales | None = None,
    symbols: PairSymbols | None = None,
) -> list[UserTrade | PolyesterRealtimeError]:
    from polyester.gen.orders.v1.orders_read_pb2 import UserTradeBatch

    batch = _parse_proto(payload, UserTradeBatch)
    return _decode_batch_members(
        batch.events, lambda event: scaled_user_trade_from_proto(_trade(event), scales, symbols)
    )


def decode_ledger_transfer_bytes(payload: bytes) -> LedgerTransfer:
    from polyester.gen.ledger.read.v1.ledger_read_pb2 import TransferRow

    return ledger_transfer_from_proto(_parse_proto(payload, TransferRow))


def decode_ledger_transfer_batch_bytes(
    payload: bytes,
) -> list[LedgerTransfer | PolyesterRealtimeError]:
    from polyester.gen.ledger.read.v1.ledger_read_pb2 import TransferRowBatch

    batch = _parse_proto(payload, TransferRowBatch)
    return _decode_batch_members(batch.events, ledger_transfer_from_proto)


def decode_trigger_bytes(
    payload: bytes,
    *,
    scales: OrderScales | None = None,
    symbols: TriggerSymbols | None = None,
) -> Trigger:
    from polyester.gen.triggers.v1.triggers_pb2 import Trigger as TriggerPb

    return scaled_trigger_from_proto(
        _named(_parse_proto(payload, TriggerPb), "trigger_id"), scales, symbols
    )


def decode_trigger_event_bytes(payload: bytes) -> TriggerEvent:
    from polyester.gen.triggers.v1.triggers_pb2 import TriggerEvent as TriggerEventPb

    return trigger_event_from_proto(_named(_parse_proto(payload, TriggerEventPb), "trigger_id"))


def decode_trigger_event_batch_bytes(
    payload: bytes, *, symbols: TriggerSymbols | None = None
) -> list[TriggerEvent | PolyesterRealtimeError]:
    from polyester.gen.triggers.v1.triggers_pb2 import TriggerEventBatch

    batch = _parse_proto(payload, TriggerEventBatch)
    return _decode_batch_members(
        batch.events,
        lambda event: trigger_event_from_proto(_named(event, "trigger_id"), symbols=symbols),
    )


def decode_market_trade_batch_bytes(
    payload: bytes, *, quantity_scale: int, symbol: str | None = None
) -> list[MarketTrade | PolyesterRealtimeError]:
    from polyester._wire import protobuf_to_public_dict
    from polyester.codecs.wire_decode import decode_market_trade
    from polyester.gen.marketdata.v1.marketdata_pb2 import MarketTradeBatch

    batch = _parse_proto(payload, MarketTradeBatch)
    return _decode_batch_members(
        batch.events,
        lambda event: decode_market_trade(
            protobuf_to_public_dict(event), quantity_scale=quantity_scale, symbol=symbol
        ),
    )


def decode_api_key_bytes(payload: bytes) -> ApiKeySummary:
    from polyester.gen.auth.v1.api_keys_pb2 import ApiKey

    return api_key_from_proto(_named(_parse_proto(payload, ApiKey), "key_id"))


def decode_subaccount_bytes(payload: bytes) -> SubAccount:
    from polyester.gen.auth.v1.subaccounts_pb2 import Subaccount

    return subaccount_from_proto(_named(_parse_proto(payload, Subaccount), "id"))


def decode_subaccount_policy_bytes(payload: bytes) -> SubaccountPolicy:
    from polyester.gen.auth.v1.policies_pb2 import SubaccountPolicyView

    return subaccount_policy_from_proto(_parse_proto(payload, SubaccountPolicyView))


def decode_api_policy_bytes(payload: bytes) -> ApiPolicy:
    from polyester.gen.auth.v1.policies_pb2 import ApiPolicyView

    return api_policy_from_proto(_parse_proto(payload, ApiPolicyView))


def decode_flow_summary_bytes(payload: bytes) -> LifecycleFlowSummary:
    from polyester.gen.chain.lifecycle.v1.lifecycle_read_pb2 import FlowSummaryView

    return flow_summary_from_proto(_named(_parse_proto(payload, FlowSummaryView), "flow_id"))


def decode_flow_detail_bytes(payload: bytes) -> LifecycleFlowDetail:
    from polyester.gen.chain.lifecycle.v1.lifecycle_read_pb2 import FlowDetailView

    detail = _parse_proto(payload, FlowDetailView)
    _named(detail.summary, "flow_id")
    return flow_detail_from_proto(detail)


def decode_market_overview_batch_bytes(
    payload: bytes, catalogs: CatalogManager | None = None
) -> MarketOverviewList:
    from polyester.gen.marketoverview.v1.marketoverview_pb2 import MarketOverviewBatch

    batch = _parse_proto(payload, MarketOverviewBatch)
    markets = [market_overview_entry_from_proto(item, catalogs) for item in batch.markets]
    return MarketOverviewList(markets=markets, total=len(markets))


def decode_account_identity_bytes(payload: bytes) -> AccountIdentity:
    from polyester.gen.auth.v1.profile_pb2 import AccountIdentity as AccountIdentityPb

    msg = _parse_proto(payload, AccountIdentityPb)
    return AccountIdentity(
        account_id=required_id_text("AccountIdentity", msg, "account_id"),
        username=msg.username,
        avatar_url=msg.avatar_url,
        root_smart_account_address=msg.root_smart_account_address,
    )


def decode_address_book_invalidation_bytes(payload: bytes) -> AddressBookViewInvalidation:
    from polyester.codecs.decode.address_book import account_scope_from_proto
    from polyester.gen.auth.v1.address_book_pb2 import AddressBookViewInvalidated

    msg = _parse_proto(payload, AddressBookViewInvalidated)
    scope = None
    if msg.HasField("scope"):
        scope = account_scope_from_proto(msg.scope)
    invalidated_at = ""
    if msg.HasField("invalidated_at"):
        invalidated_at = msg.invalidated_at.ToJsonString()
    return AddressBookViewInvalidation(
        scope=scope,
        invalidated_at=invalidated_at,
        view_revision=int(msg.view_revision),
    )


def decode_orderbook_delta_bytes(payload: bytes) -> OrderBookDeltaUpdate:
    from polyester.gen.orderbook.v1.orderbook_pb2 import OrderBookDelta

    msg = _parse_proto(payload, OrderBookDelta)
    return OrderBookDeltaUpdate(
        symbol_id=int(msg.symbol_id),
        book_seq_start=str(msg.book_seq_start),
        book_seq_end=str(msg.book_seq_end),
        reset=bool(msg.reset),
        bids=[(str(level.price_ticks), str(level.qty_scaled)) for level in msg.bids],
        asks=[(str(level.price_ticks), str(level.qty_scaled)) for level in msg.asks],
        ts=optional_timestamp(msg, "ts"),
    )


def decode_candle_point_bytes(
    *,
    symbol_id: int,
    timeframe: str,
    volume_scale: int,
) -> Callable[[bytes], Candle]:
    from polyester.gen.marketdata.v1.marketdata_pb2 import CandlePoint

    def decode(payload: bytes) -> Candle:
        point = _parse_proto(payload, CandlePoint)
        return candle_point_from_proto(point, volume_scale=volume_scale)

    _ = (symbol_id, timeframe)
    return decode


def decode_price_band_bytes(*, symbol: str | None) -> Callable[[bytes], LivePriceBand]:
    from polyester.gen.marketdata.v1.marketdata_pb2 import GetPriceBandResponse

    def decode(payload: bytes) -> LivePriceBand:
        return live_price_band_from_response(_parse_proto(payload, GetPriceBandResponse), symbol)

    return decode


def decode_heatmap_live_bucket_bytes(payload: bytes) -> ApiData:
    from polyester._wire import protobuf_to_public_dict
    from polyester.gen.marketdata.v1.heatmap_pb2 import HeatmapLiveBucket

    msg = _parse_proto(payload, HeatmapLiveBucket)
    return ApiData(raw=protobuf_to_public_dict(msg))


def decode_zipped_asset_supply_batch_bytes(payload: bytes) -> ApiData:
    from polyester._wire import protobuf_to_public_dict
    from polyester.gen.chain.zipper.v1.zipper_pb2 import ZippedAssetSupplyBatch

    msg = _parse_proto(payload, ZippedAssetSupplyBatch)
    return ApiData(raw=protobuf_to_public_dict(msg))
