import datetime

from polyester.gen.buf.validate import validate_pb2 as _validate_pb2
from polyester.gen.gnostic.openapi.v3 import annotations_pb2 as _annotations_pb2
from google.protobuf import timestamp_pb2 as _timestamp_pb2
from polyester.gen.lending.v1 import lending_pb2 as _lending_pb2
from polyester.gen.lending.v1 import lending_read_pb2 as _lending_read_pb2
from polyester.gen.polyester.api import options_pb2 as _options_pb2
from polyester.gen.polyester.type.v1 import u128_pb2 as _u128_pb2
from google.protobuf.internal import containers as _containers
from google.protobuf.internal import enum_type_wrapper as _enum_type_wrapper
from google.protobuf import descriptor as _descriptor
from google.protobuf import message as _message
from collections.abc import Iterable as _Iterable, Mapping as _Mapping
from typing import ClassVar as _ClassVar, Optional as _Optional, Union as _Union

DESCRIPTOR: _descriptor.FileDescriptor

class FundOwner(int, metaclass=_enum_type_wrapper.EnumTypeWrapper):
    __slots__ = ()
    OWNER_UNSPECIFIED: _ClassVar[FundOwner]
    FUND: _ClassVar[FundOwner]
    TREASURY: _ClassVar[FundOwner]

class FundEntryKind(int, metaclass=_enum_type_wrapper.EnumTypeWrapper):
    __slots__ = ()
    ENTRY_KIND_UNSPECIFIED: _ClassVar[FundEntryKind]
    SPREAD_IN: _ClassVar[FundEntryKind]
    PENALTY_IN: _ClassVar[FundEntryKind]
    COVER_OUT: _ClassVar[FundEntryKind]
    PURCHASE_OUT: _ClassVar[FundEntryKind]
    DISPOSAL_PROCEEDS_IN: _ClassVar[FundEntryKind]
    FUNDING_IN: _ClassVar[FundEntryKind]
    RELEASE_OUT: _ClassVar[FundEntryKind]

class LossBearer(int, metaclass=_enum_type_wrapper.EnumTypeWrapper):
    __slots__ = ()
    BEARER_UNSPECIFIED: _ClassVar[LossBearer]
    POOL_SPREAD: _ClassVar[LossBearer]
    EMERGENCY_FUND: _ClassVar[LossBearer]
    TREASURY_BACKSTOP: _ClassVar[LossBearer]
    LENDERS: _ClassVar[LossBearer]

class LossStatus(int, metaclass=_enum_type_wrapper.EnumTypeWrapper):
    __slots__ = ()
    LOSS_STATUS_UNSPECIFIED: _ClassVar[LossStatus]
    COVERING: _ClassVar[LossStatus]
    PAID: _ClassVar[LossStatus]
    CUT: _ClassVar[LossStatus]

class CutKind(int, metaclass=_enum_type_wrapper.EnumTypeWrapper):
    __slots__ = ()
    CUT_KIND_UNSPECIFIED: _ClassVar[CutKind]
    WINDOW_END: _ClassVar[CutKind]
    DUST: _ClassVar[CutKind]

class LotState(int, metaclass=_enum_type_wrapper.EnumTypeWrapper):
    __slots__ = ()
    LOT_STATE_UNSPECIFIED: _ClassVar[LotState]
    HELD: _ClassVar[LotState]
    DISPOSING: _ClassVar[LotState]
    CLOSED: _ClassVar[LotState]

class LiquidationEndReason(int, metaclass=_enum_type_wrapper.EnumTypeWrapper):
    __slots__ = ()
    END_REASON_UNSPECIFIED: _ClassVar[LiquidationEndReason]
    TARGET_MET: _ClassVar[LiquidationEndReason]
    RESTORED_BY_USER: _ClassVar[LiquidationEndReason]
    BACKSTOP_TAKEOVER: _ClassVar[LiquidationEndReason]
    REEVALUATED: _ClassVar[LiquidationEndReason]

class LiquidationStepKind(int, metaclass=_enum_type_wrapper.EnumTypeWrapper):
    __slots__ = ()
    STEP_KIND_UNSPECIFIED: _ClassVar[LiquidationStepKind]
    CANCEL_ORDERS: _ClassVar[LiquidationStepKind]
    SALE: _ClassVar[LiquidationStepKind]
    COLLATERAL_PULL: _ClassVar[LiquidationStepKind]
    WITHDRAWAL_CANCEL: _ClassVar[LiquidationStepKind]
    CLAIM_SALE: _ClassVar[LiquidationStepKind]
    TAKEOVER: _ClassVar[LiquidationStepKind]
    REPAY: _ClassVar[LiquidationStepKind]

class LiquidationStepOutcome(int, metaclass=_enum_type_wrapper.EnumTypeWrapper):
    __slots__ = ()
    OUTCOME_UNSPECIFIED: _ClassVar[LiquidationStepOutcome]
    COMPLETED: _ClassVar[LiquidationStepOutcome]
    PARTIAL: _ClassVar[LiquidationStepOutcome]
    INCOMPLETE: _ClassVar[LiquidationStepOutcome]
    UNFILLED: _ClassVar[LiquidationStepOutcome]
    REFUSED: _ClassVar[LiquidationStepOutcome]
    ALREADY_SERVED: _ClassVar[LiquidationStepOutcome]

class FillSide(int, metaclass=_enum_type_wrapper.EnumTypeWrapper):
    __slots__ = ()
    FILL_SIDE_UNSPECIFIED: _ClassVar[FillSide]
    BUY: _ClassVar[FillSide]
    SELL: _ClassVar[FillSide]
OWNER_UNSPECIFIED: FundOwner
FUND: FundOwner
TREASURY: FundOwner
ENTRY_KIND_UNSPECIFIED: FundEntryKind
SPREAD_IN: FundEntryKind
PENALTY_IN: FundEntryKind
COVER_OUT: FundEntryKind
PURCHASE_OUT: FundEntryKind
DISPOSAL_PROCEEDS_IN: FundEntryKind
FUNDING_IN: FundEntryKind
RELEASE_OUT: FundEntryKind
BEARER_UNSPECIFIED: LossBearer
POOL_SPREAD: LossBearer
EMERGENCY_FUND: LossBearer
TREASURY_BACKSTOP: LossBearer
LENDERS: LossBearer
LOSS_STATUS_UNSPECIFIED: LossStatus
COVERING: LossStatus
PAID: LossStatus
CUT: LossStatus
CUT_KIND_UNSPECIFIED: CutKind
WINDOW_END: CutKind
DUST: CutKind
LOT_STATE_UNSPECIFIED: LotState
HELD: LotState
DISPOSING: LotState
CLOSED: LotState
END_REASON_UNSPECIFIED: LiquidationEndReason
TARGET_MET: LiquidationEndReason
RESTORED_BY_USER: LiquidationEndReason
BACKSTOP_TAKEOVER: LiquidationEndReason
REEVALUATED: LiquidationEndReason
STEP_KIND_UNSPECIFIED: LiquidationStepKind
CANCEL_ORDERS: LiquidationStepKind
SALE: LiquidationStepKind
COLLATERAL_PULL: LiquidationStepKind
WITHDRAWAL_CANCEL: LiquidationStepKind
CLAIM_SALE: LiquidationStepKind
TAKEOVER: LiquidationStepKind
REPAY: LiquidationStepKind
OUTCOME_UNSPECIFIED: LiquidationStepOutcome
COMPLETED: LiquidationStepOutcome
PARTIAL: LiquidationStepOutcome
INCOMPLETE: LiquidationStepOutcome
UNFILLED: LiquidationStepOutcome
REFUSED: LiquidationStepOutcome
ALREADY_SERVED: LiquidationStepOutcome
FILL_SIDE_UNSPECIFIED: FillSide
BUY: FillSide
SELL: FillSide

class EmergencyFund(_message.Message):
    __slots__ = ("asset_id", "pool_kind", "cash_e18", "treasury_backstop_cash_e18", "borrowed_e18", "target_percent_of_borrows", "target_e18", "progress_percent", "spread_share_percent", "covering_loss_id", "value_usd_e18", "position")
    ASSET_ID_FIELD_NUMBER: _ClassVar[int]
    POOL_KIND_FIELD_NUMBER: _ClassVar[int]
    CASH_E18_FIELD_NUMBER: _ClassVar[int]
    TREASURY_BACKSTOP_CASH_E18_FIELD_NUMBER: _ClassVar[int]
    BORROWED_E18_FIELD_NUMBER: _ClassVar[int]
    TARGET_PERCENT_OF_BORROWS_FIELD_NUMBER: _ClassVar[int]
    TARGET_E18_FIELD_NUMBER: _ClassVar[int]
    PROGRESS_PERCENT_FIELD_NUMBER: _ClassVar[int]
    SPREAD_SHARE_PERCENT_FIELD_NUMBER: _ClassVar[int]
    COVERING_LOSS_ID_FIELD_NUMBER: _ClassVar[int]
    VALUE_USD_E18_FIELD_NUMBER: _ClassVar[int]
    POSITION_FIELD_NUMBER: _ClassVar[int]
    asset_id: int
    pool_kind: _lending_pb2.PoolKind
    cash_e18: _u128_pb2.U128
    treasury_backstop_cash_e18: _u128_pb2.U128
    borrowed_e18: _u128_pb2.U128
    target_percent_of_borrows: str
    target_e18: _u128_pb2.U128
    progress_percent: str
    spread_share_percent: str
    covering_loss_id: int
    value_usd_e18: _u128_pb2.U128
    position: _lending_read_pb2.PoolRecordPosition
    def __init__(self, asset_id: _Optional[int] = ..., pool_kind: _Optional[_Union[_lending_pb2.PoolKind, str]] = ..., cash_e18: _Optional[_Union[_u128_pb2.U128, _Mapping]] = ..., treasury_backstop_cash_e18: _Optional[_Union[_u128_pb2.U128, _Mapping]] = ..., borrowed_e18: _Optional[_Union[_u128_pb2.U128, _Mapping]] = ..., target_percent_of_borrows: _Optional[str] = ..., target_e18: _Optional[_Union[_u128_pb2.U128, _Mapping]] = ..., progress_percent: _Optional[str] = ..., spread_share_percent: _Optional[str] = ..., covering_loss_id: _Optional[int] = ..., value_usd_e18: _Optional[_Union[_u128_pb2.U128, _Mapping]] = ..., position: _Optional[_Union[_lending_read_pb2.PoolRecordPosition, _Mapping]] = ...) -> None: ...

class GetEmergencyFundRequest(_message.Message):
    __slots__ = ()
    def __init__(self) -> None: ...

class GetEmergencyFundResponse(_message.Message):
    __slots__ = ("funds", "total_value_usd_e18", "unvalued_count", "valued_at")
    FUNDS_FIELD_NUMBER: _ClassVar[int]
    TOTAL_VALUE_USD_E18_FIELD_NUMBER: _ClassVar[int]
    UNVALUED_COUNT_FIELD_NUMBER: _ClassVar[int]
    VALUED_AT_FIELD_NUMBER: _ClassVar[int]
    funds: _containers.RepeatedCompositeFieldContainer[EmergencyFund]
    total_value_usd_e18: _u128_pb2.U128
    unvalued_count: int
    valued_at: _timestamp_pb2.Timestamp
    def __init__(self, funds: _Optional[_Iterable[_Union[EmergencyFund, _Mapping]]] = ..., total_value_usd_e18: _Optional[_Union[_u128_pb2.U128, _Mapping]] = ..., unvalued_count: _Optional[int] = ..., valued_at: _Optional[_Union[datetime.datetime, _timestamp_pb2.Timestamp, _Mapping]] = ...) -> None: ...

class FundEntry(_message.Message):
    __slots__ = ("asset_id", "pool_kind", "kind", "owner", "amount_e18", "balance_after_e18", "committed_at", "receipt_id", "loss_id", "lot_id")
    ASSET_ID_FIELD_NUMBER: _ClassVar[int]
    POOL_KIND_FIELD_NUMBER: _ClassVar[int]
    KIND_FIELD_NUMBER: _ClassVar[int]
    OWNER_FIELD_NUMBER: _ClassVar[int]
    AMOUNT_E18_FIELD_NUMBER: _ClassVar[int]
    BALANCE_AFTER_E18_FIELD_NUMBER: _ClassVar[int]
    COMMITTED_AT_FIELD_NUMBER: _ClassVar[int]
    RECEIPT_ID_FIELD_NUMBER: _ClassVar[int]
    LOSS_ID_FIELD_NUMBER: _ClassVar[int]
    LOT_ID_FIELD_NUMBER: _ClassVar[int]
    asset_id: int
    pool_kind: _lending_pb2.PoolKind
    kind: FundEntryKind
    owner: FundOwner
    amount_e18: _u128_pb2.U128
    balance_after_e18: _u128_pb2.U128
    committed_at: _timestamp_pb2.Timestamp
    receipt_id: int
    loss_id: int
    lot_id: int
    def __init__(self, asset_id: _Optional[int] = ..., pool_kind: _Optional[_Union[_lending_pb2.PoolKind, str]] = ..., kind: _Optional[_Union[FundEntryKind, str]] = ..., owner: _Optional[_Union[FundOwner, str]] = ..., amount_e18: _Optional[_Union[_u128_pb2.U128, _Mapping]] = ..., balance_after_e18: _Optional[_Union[_u128_pb2.U128, _Mapping]] = ..., committed_at: _Optional[_Union[datetime.datetime, _timestamp_pb2.Timestamp, _Mapping]] = ..., receipt_id: _Optional[int] = ..., loss_id: _Optional[int] = ..., lot_id: _Optional[int] = ...) -> None: ...

class ListEmergencyFundEntriesRequest(_message.Message):
    __slots__ = ("asset_id", "pool_kind", "kind", "owner", "start_time", "end_time", "limit", "page_token")
    ASSET_ID_FIELD_NUMBER: _ClassVar[int]
    POOL_KIND_FIELD_NUMBER: _ClassVar[int]
    KIND_FIELD_NUMBER: _ClassVar[int]
    OWNER_FIELD_NUMBER: _ClassVar[int]
    START_TIME_FIELD_NUMBER: _ClassVar[int]
    END_TIME_FIELD_NUMBER: _ClassVar[int]
    LIMIT_FIELD_NUMBER: _ClassVar[int]
    PAGE_TOKEN_FIELD_NUMBER: _ClassVar[int]
    asset_id: int
    pool_kind: _lending_pb2.PoolKind
    kind: FundEntryKind
    owner: FundOwner
    start_time: _timestamp_pb2.Timestamp
    end_time: _timestamp_pb2.Timestamp
    limit: int
    page_token: str
    def __init__(self, asset_id: _Optional[int] = ..., pool_kind: _Optional[_Union[_lending_pb2.PoolKind, str]] = ..., kind: _Optional[_Union[FundEntryKind, str]] = ..., owner: _Optional[_Union[FundOwner, str]] = ..., start_time: _Optional[_Union[datetime.datetime, _timestamp_pb2.Timestamp, _Mapping]] = ..., end_time: _Optional[_Union[datetime.datetime, _timestamp_pb2.Timestamp, _Mapping]] = ..., limit: _Optional[int] = ..., page_token: _Optional[str] = ...) -> None: ...

class ListEmergencyFundEntriesResponse(_message.Message):
    __slots__ = ("entries", "next_page_token")
    ENTRIES_FIELD_NUMBER: _ClassVar[int]
    NEXT_PAGE_TOKEN_FIELD_NUMBER: _ClassVar[int]
    entries: _containers.RepeatedCompositeFieldContainer[FundEntry]
    next_page_token: str
    def __init__(self, entries: _Optional[_Iterable[_Union[FundEntry, _Mapping]]] = ..., next_page_token: _Optional[str] = ...) -> None: ...

class LossDeclaration(_message.Message):
    __slots__ = ("amount_e18", "declared_at", "receipt_id")
    AMOUNT_E18_FIELD_NUMBER: _ClassVar[int]
    DECLARED_AT_FIELD_NUMBER: _ClassVar[int]
    RECEIPT_ID_FIELD_NUMBER: _ClassVar[int]
    amount_e18: _u128_pb2.U128
    declared_at: _timestamp_pb2.Timestamp
    receipt_id: int
    def __init__(self, amount_e18: _Optional[_Union[_u128_pb2.U128, _Mapping]] = ..., declared_at: _Optional[_Union[datetime.datetime, _timestamp_pb2.Timestamp, _Mapping]] = ..., receipt_id: _Optional[int] = ...) -> None: ...

class LossPayment(_message.Message):
    __slots__ = ("bearer", "amount_e18", "paid_at")
    BEARER_FIELD_NUMBER: _ClassVar[int]
    AMOUNT_E18_FIELD_NUMBER: _ClassVar[int]
    PAID_AT_FIELD_NUMBER: _ClassVar[int]
    bearer: LossBearer
    amount_e18: _u128_pb2.U128
    paid_at: _timestamp_pb2.Timestamp
    def __init__(self, bearer: _Optional[_Union[LossBearer, str]] = ..., amount_e18: _Optional[_Union[_u128_pb2.U128, _Mapping]] = ..., paid_at: _Optional[_Union[datetime.datetime, _timestamp_pb2.Timestamp, _Mapping]] = ...) -> None: ...

class LossCut(_message.Message):
    __slots__ = ("kind", "amount_e18", "cut_at")
    KIND_FIELD_NUMBER: _ClassVar[int]
    AMOUNT_E18_FIELD_NUMBER: _ClassVar[int]
    CUT_AT_FIELD_NUMBER: _ClassVar[int]
    kind: CutKind
    amount_e18: _u128_pb2.U128
    cut_at: _timestamp_pb2.Timestamp
    def __init__(self, kind: _Optional[_Union[CutKind, str]] = ..., amount_e18: _Optional[_Union[_u128_pb2.U128, _Mapping]] = ..., cut_at: _Optional[_Union[datetime.datetime, _timestamp_pb2.Timestamp, _Mapping]] = ...) -> None: ...

class PoolLoss(_message.Message):
    __slots__ = ("loss_id", "asset_id", "pool_kind", "status", "started_at", "ended_at", "pending_e18", "next_cut_decision_time", "declarations", "payments", "cut")
    LOSS_ID_FIELD_NUMBER: _ClassVar[int]
    ASSET_ID_FIELD_NUMBER: _ClassVar[int]
    POOL_KIND_FIELD_NUMBER: _ClassVar[int]
    STATUS_FIELD_NUMBER: _ClassVar[int]
    STARTED_AT_FIELD_NUMBER: _ClassVar[int]
    ENDED_AT_FIELD_NUMBER: _ClassVar[int]
    PENDING_E18_FIELD_NUMBER: _ClassVar[int]
    NEXT_CUT_DECISION_TIME_FIELD_NUMBER: _ClassVar[int]
    DECLARATIONS_FIELD_NUMBER: _ClassVar[int]
    PAYMENTS_FIELD_NUMBER: _ClassVar[int]
    CUT_FIELD_NUMBER: _ClassVar[int]
    loss_id: int
    asset_id: int
    pool_kind: _lending_pb2.PoolKind
    status: LossStatus
    started_at: _timestamp_pb2.Timestamp
    ended_at: _timestamp_pb2.Timestamp
    pending_e18: _u128_pb2.U128
    next_cut_decision_time: _timestamp_pb2.Timestamp
    declarations: _containers.RepeatedCompositeFieldContainer[LossDeclaration]
    payments: _containers.RepeatedCompositeFieldContainer[LossPayment]
    cut: LossCut
    def __init__(self, loss_id: _Optional[int] = ..., asset_id: _Optional[int] = ..., pool_kind: _Optional[_Union[_lending_pb2.PoolKind, str]] = ..., status: _Optional[_Union[LossStatus, str]] = ..., started_at: _Optional[_Union[datetime.datetime, _timestamp_pb2.Timestamp, _Mapping]] = ..., ended_at: _Optional[_Union[datetime.datetime, _timestamp_pb2.Timestamp, _Mapping]] = ..., pending_e18: _Optional[_Union[_u128_pb2.U128, _Mapping]] = ..., next_cut_decision_time: _Optional[_Union[datetime.datetime, _timestamp_pb2.Timestamp, _Mapping]] = ..., declarations: _Optional[_Iterable[_Union[LossDeclaration, _Mapping]]] = ..., payments: _Optional[_Iterable[_Union[LossPayment, _Mapping]]] = ..., cut: _Optional[_Union[LossCut, _Mapping]] = ...) -> None: ...

class ListPoolLossesRequest(_message.Message):
    __slots__ = ("asset_id", "pool_kind", "limit", "page_token")
    ASSET_ID_FIELD_NUMBER: _ClassVar[int]
    POOL_KIND_FIELD_NUMBER: _ClassVar[int]
    LIMIT_FIELD_NUMBER: _ClassVar[int]
    PAGE_TOKEN_FIELD_NUMBER: _ClassVar[int]
    asset_id: int
    pool_kind: _lending_pb2.PoolKind
    limit: int
    page_token: str
    def __init__(self, asset_id: _Optional[int] = ..., pool_kind: _Optional[_Union[_lending_pb2.PoolKind, str]] = ..., limit: _Optional[int] = ..., page_token: _Optional[str] = ...) -> None: ...

class ListPoolLossesResponse(_message.Message):
    __slots__ = ("losses", "next_page_token")
    LOSSES_FIELD_NUMBER: _ClassVar[int]
    NEXT_PAGE_TOKEN_FIELD_NUMBER: _ClassVar[int]
    losses: _containers.RepeatedCompositeFieldContainer[PoolLoss]
    next_page_token: str
    def __init__(self, losses: _Optional[_Iterable[_Union[PoolLoss, _Mapping]]] = ..., next_page_token: _Optional[str] = ...) -> None: ...

class GetPoolLossRequest(_message.Message):
    __slots__ = ("loss_id",)
    LOSS_ID_FIELD_NUMBER: _ClassVar[int]
    loss_id: int
    def __init__(self, loss_id: _Optional[int] = ...) -> None: ...

class GetPoolLossResponse(_message.Message):
    __slots__ = ("loss",)
    LOSS_FIELD_NUMBER: _ClassVar[int]
    loss: PoolLoss
    def __init__(self, loss: _Optional[_Union[PoolLoss, _Mapping]] = ...) -> None: ...

class LotContent(_message.Message):
    __slots__ = ("asset_id", "claim_pool_kind", "amount_e18")
    ASSET_ID_FIELD_NUMBER: _ClassVar[int]
    CLAIM_POOL_KIND_FIELD_NUMBER: _ClassVar[int]
    AMOUNT_E18_FIELD_NUMBER: _ClassVar[int]
    asset_id: int
    claim_pool_kind: _lending_pb2.PoolKind
    amount_e18: _u128_pb2.U128
    def __init__(self, asset_id: _Optional[int] = ..., claim_pool_kind: _Optional[_Union[_lending_pb2.PoolKind, str]] = ..., amount_e18: _Optional[_Union[_u128_pb2.U128, _Mapping]] = ...) -> None: ...

class FundLot(_message.Message):
    __slots__ = ("lot_id", "owner", "debt_asset_id", "opened_at", "receipt_id", "content", "consideration_e18", "recovered_e18", "parent_lot_id", "state")
    LOT_ID_FIELD_NUMBER: _ClassVar[int]
    OWNER_FIELD_NUMBER: _ClassVar[int]
    DEBT_ASSET_ID_FIELD_NUMBER: _ClassVar[int]
    OPENED_AT_FIELD_NUMBER: _ClassVar[int]
    RECEIPT_ID_FIELD_NUMBER: _ClassVar[int]
    CONTENT_FIELD_NUMBER: _ClassVar[int]
    CONSIDERATION_E18_FIELD_NUMBER: _ClassVar[int]
    RECOVERED_E18_FIELD_NUMBER: _ClassVar[int]
    PARENT_LOT_ID_FIELD_NUMBER: _ClassVar[int]
    STATE_FIELD_NUMBER: _ClassVar[int]
    lot_id: int
    owner: FundOwner
    debt_asset_id: int
    opened_at: _timestamp_pb2.Timestamp
    receipt_id: int
    content: LotContent
    consideration_e18: _u128_pb2.U128
    recovered_e18: _u128_pb2.U128
    parent_lot_id: int
    state: LotState
    def __init__(self, lot_id: _Optional[int] = ..., owner: _Optional[_Union[FundOwner, str]] = ..., debt_asset_id: _Optional[int] = ..., opened_at: _Optional[_Union[datetime.datetime, _timestamp_pb2.Timestamp, _Mapping]] = ..., receipt_id: _Optional[int] = ..., content: _Optional[_Union[LotContent, _Mapping]] = ..., consideration_e18: _Optional[_Union[_u128_pb2.U128, _Mapping]] = ..., recovered_e18: _Optional[_Union[_u128_pb2.U128, _Mapping]] = ..., parent_lot_id: _Optional[int] = ..., state: _Optional[_Union[LotState, str]] = ...) -> None: ...

class ListFundHoldingsRequest(_message.Message):
    __slots__ = ("debt_asset_id", "owner", "state", "limit", "page_token")
    DEBT_ASSET_ID_FIELD_NUMBER: _ClassVar[int]
    OWNER_FIELD_NUMBER: _ClassVar[int]
    STATE_FIELD_NUMBER: _ClassVar[int]
    LIMIT_FIELD_NUMBER: _ClassVar[int]
    PAGE_TOKEN_FIELD_NUMBER: _ClassVar[int]
    debt_asset_id: int
    owner: FundOwner
    state: LotState
    limit: int
    page_token: str
    def __init__(self, debt_asset_id: _Optional[int] = ..., owner: _Optional[_Union[FundOwner, str]] = ..., state: _Optional[_Union[LotState, str]] = ..., limit: _Optional[int] = ..., page_token: _Optional[str] = ...) -> None: ...

class ListFundHoldingsResponse(_message.Message):
    __slots__ = ("lots", "next_page_token")
    LOTS_FIELD_NUMBER: _ClassVar[int]
    NEXT_PAGE_TOKEN_FIELD_NUMBER: _ClassVar[int]
    lots: _containers.RepeatedCompositeFieldContainer[FundLot]
    next_page_token: str
    def __init__(self, lots: _Optional[_Iterable[_Union[FundLot, _Mapping]]] = ..., next_page_token: _Optional[str] = ...) -> None: ...

class GetFundLotRequest(_message.Message):
    __slots__ = ("lot_id",)
    LOT_ID_FIELD_NUMBER: _ClassVar[int]
    lot_id: int
    def __init__(self, lot_id: _Optional[int] = ...) -> None: ...

class GetFundLotResponse(_message.Message):
    __slots__ = ("lot",)
    LOT_FIELD_NUMBER: _ClassVar[int]
    lot: FundLot
    def __init__(self, lot: _Optional[_Union[FundLot, _Mapping]] = ...) -> None: ...

class TriggerPrice(_message.Message):
    __slots__ = ("asset_id", "index_price_usd_e18", "price_time")
    ASSET_ID_FIELD_NUMBER: _ClassVar[int]
    INDEX_PRICE_USD_E18_FIELD_NUMBER: _ClassVar[int]
    PRICE_TIME_FIELD_NUMBER: _ClassVar[int]
    asset_id: int
    index_price_usd_e18: _u128_pb2.U128
    price_time: _timestamp_pb2.Timestamp
    def __init__(self, asset_id: _Optional[int] = ..., index_price_usd_e18: _Optional[_Union[_u128_pb2.U128, _Mapping]] = ..., price_time: _Optional[_Union[datetime.datetime, _timestamp_pb2.Timestamp, _Mapping]] = ...) -> None: ...

class LiquidationTrigger(_message.Message):
    __slots__ = ("health_factor", "collateral_value_usd_e18", "debt_value_usd_e18", "prices")
    HEALTH_FACTOR_FIELD_NUMBER: _ClassVar[int]
    COLLATERAL_VALUE_USD_E18_FIELD_NUMBER: _ClassVar[int]
    DEBT_VALUE_USD_E18_FIELD_NUMBER: _ClassVar[int]
    PRICES_FIELD_NUMBER: _ClassVar[int]
    health_factor: str
    collateral_value_usd_e18: _u128_pb2.U128
    debt_value_usd_e18: _u128_pb2.U128
    prices: _containers.RepeatedCompositeFieldContainer[TriggerPrice]
    def __init__(self, health_factor: _Optional[str] = ..., collateral_value_usd_e18: _Optional[_Union[_u128_pb2.U128, _Mapping]] = ..., debt_value_usd_e18: _Optional[_Union[_u128_pb2.U128, _Mapping]] = ..., prices: _Optional[_Iterable[_Union[TriggerPrice, _Mapping]]] = ...) -> None: ...

class LiquidationFill(_message.Message):
    __slots__ = ("price", "quantity_e18", "filled_at")
    PRICE_FIELD_NUMBER: _ClassVar[int]
    QUANTITY_E18_FIELD_NUMBER: _ClassVar[int]
    FILLED_AT_FIELD_NUMBER: _ClassVar[int]
    price: str
    quantity_e18: _u128_pb2.U128
    filled_at: _timestamp_pb2.Timestamp
    def __init__(self, price: _Optional[str] = ..., quantity_e18: _Optional[_Union[_u128_pb2.U128, _Mapping]] = ..., filled_at: _Optional[_Union[datetime.datetime, _timestamp_pb2.Timestamp, _Mapping]] = ...) -> None: ...

class SaleLeg(_message.Message):
    __slots__ = ("leg_number", "symbol_id", "side", "outcome", "fills")
    LEG_NUMBER_FIELD_NUMBER: _ClassVar[int]
    SYMBOL_ID_FIELD_NUMBER: _ClassVar[int]
    SIDE_FIELD_NUMBER: _ClassVar[int]
    OUTCOME_FIELD_NUMBER: _ClassVar[int]
    FILLS_FIELD_NUMBER: _ClassVar[int]
    leg_number: int
    symbol_id: int
    side: FillSide
    outcome: LiquidationStepOutcome
    fills: _containers.RepeatedCompositeFieldContainer[LiquidationFill]
    def __init__(self, leg_number: _Optional[int] = ..., symbol_id: _Optional[int] = ..., side: _Optional[_Union[FillSide, str]] = ..., outcome: _Optional[_Union[LiquidationStepOutcome, str]] = ..., fills: _Optional[_Iterable[_Union[LiquidationFill, _Mapping]]] = ...) -> None: ...

class LiquidationSale(_message.Message):
    __slots__ = ("sold_asset_id", "quantity_e18", "sold_e18", "debt_asset_id", "proceeds_floor_e18", "proceeds_e18", "retained_asset_id", "retained_e18", "legs")
    SOLD_ASSET_ID_FIELD_NUMBER: _ClassVar[int]
    QUANTITY_E18_FIELD_NUMBER: _ClassVar[int]
    SOLD_E18_FIELD_NUMBER: _ClassVar[int]
    DEBT_ASSET_ID_FIELD_NUMBER: _ClassVar[int]
    PROCEEDS_FLOOR_E18_FIELD_NUMBER: _ClassVar[int]
    PROCEEDS_E18_FIELD_NUMBER: _ClassVar[int]
    RETAINED_ASSET_ID_FIELD_NUMBER: _ClassVar[int]
    RETAINED_E18_FIELD_NUMBER: _ClassVar[int]
    LEGS_FIELD_NUMBER: _ClassVar[int]
    sold_asset_id: int
    quantity_e18: _u128_pb2.U128
    sold_e18: _u128_pb2.U128
    debt_asset_id: int
    proceeds_floor_e18: _u128_pb2.U128
    proceeds_e18: _u128_pb2.U128
    retained_asset_id: int
    retained_e18: _u128_pb2.U128
    legs: _containers.RepeatedCompositeFieldContainer[SaleLeg]
    def __init__(self, sold_asset_id: _Optional[int] = ..., quantity_e18: _Optional[_Union[_u128_pb2.U128, _Mapping]] = ..., sold_e18: _Optional[_Union[_u128_pb2.U128, _Mapping]] = ..., debt_asset_id: _Optional[int] = ..., proceeds_floor_e18: _Optional[_Union[_u128_pb2.U128, _Mapping]] = ..., proceeds_e18: _Optional[_Union[_u128_pb2.U128, _Mapping]] = ..., retained_asset_id: _Optional[int] = ..., retained_e18: _Optional[_Union[_u128_pb2.U128, _Mapping]] = ..., legs: _Optional[_Iterable[_Union[SaleLeg, _Mapping]]] = ...) -> None: ...

class CollateralPull(_message.Message):
    __slots__ = ("asset_id", "pool_kind", "requested_e18", "received_e18")
    ASSET_ID_FIELD_NUMBER: _ClassVar[int]
    POOL_KIND_FIELD_NUMBER: _ClassVar[int]
    REQUESTED_E18_FIELD_NUMBER: _ClassVar[int]
    RECEIVED_E18_FIELD_NUMBER: _ClassVar[int]
    asset_id: int
    pool_kind: _lending_pb2.PoolKind
    requested_e18: _u128_pb2.U128
    received_e18: _u128_pb2.U128
    def __init__(self, asset_id: _Optional[int] = ..., pool_kind: _Optional[_Union[_lending_pb2.PoolKind, str]] = ..., requested_e18: _Optional[_Union[_u128_pb2.U128, _Mapping]] = ..., received_e18: _Optional[_Union[_u128_pb2.U128, _Mapping]] = ...) -> None: ...

class WithdrawalCancel(_message.Message):
    __slots__ = ("asset_id", "pool_kind")
    ASSET_ID_FIELD_NUMBER: _ClassVar[int]
    POOL_KIND_FIELD_NUMBER: _ClassVar[int]
    asset_id: int
    pool_kind: _lending_pb2.PoolKind
    def __init__(self, asset_id: _Optional[int] = ..., pool_kind: _Optional[_Union[_lending_pb2.PoolKind, str]] = ...) -> None: ...

class ClaimSale(_message.Message):
    __slots__ = ("claim_asset_id", "claim_pool_kind", "claim_amount_e18", "debt_asset_id", "price_e18", "buyer", "in_kind", "lot_id")
    CLAIM_ASSET_ID_FIELD_NUMBER: _ClassVar[int]
    CLAIM_POOL_KIND_FIELD_NUMBER: _ClassVar[int]
    CLAIM_AMOUNT_E18_FIELD_NUMBER: _ClassVar[int]
    DEBT_ASSET_ID_FIELD_NUMBER: _ClassVar[int]
    PRICE_E18_FIELD_NUMBER: _ClassVar[int]
    BUYER_FIELD_NUMBER: _ClassVar[int]
    IN_KIND_FIELD_NUMBER: _ClassVar[int]
    LOT_ID_FIELD_NUMBER: _ClassVar[int]
    claim_asset_id: int
    claim_pool_kind: _lending_pb2.PoolKind
    claim_amount_e18: _u128_pb2.U128
    debt_asset_id: int
    price_e18: _u128_pb2.U128
    buyer: FundOwner
    in_kind: bool
    lot_id: int
    def __init__(self, claim_asset_id: _Optional[int] = ..., claim_pool_kind: _Optional[_Union[_lending_pb2.PoolKind, str]] = ..., claim_amount_e18: _Optional[_Union[_u128_pb2.U128, _Mapping]] = ..., debt_asset_id: _Optional[int] = ..., price_e18: _Optional[_Union[_u128_pb2.U128, _Mapping]] = ..., buyer: _Optional[_Union[FundOwner, str]] = ..., in_kind: _Optional[bool] = ..., lot_id: _Optional[int] = ...) -> None: ...

class TakeoverItem(_message.Message):
    __slots__ = ("content", "in_kind", "lot_id")
    CONTENT_FIELD_NUMBER: _ClassVar[int]
    IN_KIND_FIELD_NUMBER: _ClassVar[int]
    LOT_ID_FIELD_NUMBER: _ClassVar[int]
    content: LotContent
    in_kind: bool
    lot_id: int
    def __init__(self, content: _Optional[_Union[LotContent, _Mapping]] = ..., in_kind: _Optional[bool] = ..., lot_id: _Optional[int] = ...) -> None: ...

class Takeover(_message.Message):
    __slots__ = ("buyer", "debt_asset_id", "paid_e18", "items")
    BUYER_FIELD_NUMBER: _ClassVar[int]
    DEBT_ASSET_ID_FIELD_NUMBER: _ClassVar[int]
    PAID_E18_FIELD_NUMBER: _ClassVar[int]
    ITEMS_FIELD_NUMBER: _ClassVar[int]
    buyer: FundOwner
    debt_asset_id: int
    paid_e18: _u128_pb2.U128
    items: _containers.RepeatedCompositeFieldContainer[TakeoverItem]
    def __init__(self, buyer: _Optional[_Union[FundOwner, str]] = ..., debt_asset_id: _Optional[int] = ..., paid_e18: _Optional[_Union[_u128_pb2.U128, _Mapping]] = ..., items: _Optional[_Iterable[_Union[TakeoverItem, _Mapping]]] = ...) -> None: ...

class Repay(_message.Message):
    __slots__ = ("asset_id", "pool_kind", "amount_e18")
    ASSET_ID_FIELD_NUMBER: _ClassVar[int]
    POOL_KIND_FIELD_NUMBER: _ClassVar[int]
    AMOUNT_E18_FIELD_NUMBER: _ClassVar[int]
    asset_id: int
    pool_kind: _lending_pb2.PoolKind
    amount_e18: _u128_pb2.U128
    def __init__(self, asset_id: _Optional[int] = ..., pool_kind: _Optional[_Union[_lending_pb2.PoolKind, str]] = ..., amount_e18: _Optional[_Union[_u128_pb2.U128, _Mapping]] = ...) -> None: ...

class LiquidationStep(_message.Message):
    __slots__ = ("step_number", "kind", "outcome", "ended_at", "orders_cancelled_count", "sale", "pull", "withdrawal_cancel", "claim_sale", "takeover", "repay")
    STEP_NUMBER_FIELD_NUMBER: _ClassVar[int]
    KIND_FIELD_NUMBER: _ClassVar[int]
    OUTCOME_FIELD_NUMBER: _ClassVar[int]
    ENDED_AT_FIELD_NUMBER: _ClassVar[int]
    ORDERS_CANCELLED_COUNT_FIELD_NUMBER: _ClassVar[int]
    SALE_FIELD_NUMBER: _ClassVar[int]
    PULL_FIELD_NUMBER: _ClassVar[int]
    WITHDRAWAL_CANCEL_FIELD_NUMBER: _ClassVar[int]
    CLAIM_SALE_FIELD_NUMBER: _ClassVar[int]
    TAKEOVER_FIELD_NUMBER: _ClassVar[int]
    REPAY_FIELD_NUMBER: _ClassVar[int]
    step_number: int
    kind: LiquidationStepKind
    outcome: LiquidationStepOutcome
    ended_at: _timestamp_pb2.Timestamp
    orders_cancelled_count: int
    sale: LiquidationSale
    pull: CollateralPull
    withdrawal_cancel: WithdrawalCancel
    claim_sale: ClaimSale
    takeover: Takeover
    repay: Repay
    def __init__(self, step_number: _Optional[int] = ..., kind: _Optional[_Union[LiquidationStepKind, str]] = ..., outcome: _Optional[_Union[LiquidationStepOutcome, str]] = ..., ended_at: _Optional[_Union[datetime.datetime, _timestamp_pb2.Timestamp, _Mapping]] = ..., orders_cancelled_count: _Optional[int] = ..., sale: _Optional[_Union[LiquidationSale, _Mapping]] = ..., pull: _Optional[_Union[CollateralPull, _Mapping]] = ..., withdrawal_cancel: _Optional[_Union[WithdrawalCancel, _Mapping]] = ..., claim_sale: _Optional[_Union[ClaimSale, _Mapping]] = ..., takeover: _Optional[_Union[Takeover, _Mapping]] = ..., repay: _Optional[_Union[Repay, _Mapping]] = ...) -> None: ...

class LiquidationPenalty(_message.Message):
    __slots__ = ("asset_id", "total_e18", "liquidator_part_e18", "fund_part_e18")
    ASSET_ID_FIELD_NUMBER: _ClassVar[int]
    TOTAL_E18_FIELD_NUMBER: _ClassVar[int]
    LIQUIDATOR_PART_E18_FIELD_NUMBER: _ClassVar[int]
    FUND_PART_E18_FIELD_NUMBER: _ClassVar[int]
    asset_id: int
    total_e18: _u128_pb2.U128
    liquidator_part_e18: _u128_pb2.U128
    fund_part_e18: _u128_pb2.U128
    def __init__(self, asset_id: _Optional[int] = ..., total_e18: _Optional[_Union[_u128_pb2.U128, _Mapping]] = ..., liquidator_part_e18: _Optional[_Union[_u128_pb2.U128, _Mapping]] = ..., fund_part_e18: _Optional[_Union[_u128_pb2.U128, _Mapping]] = ...) -> None: ...

class BadDebtShare(_message.Message):
    __slots__ = ("bearer", "amount_e18")
    BEARER_FIELD_NUMBER: _ClassVar[int]
    AMOUNT_E18_FIELD_NUMBER: _ClassVar[int]
    bearer: LossBearer
    amount_e18: _u128_pb2.U128
    def __init__(self, bearer: _Optional[_Union[LossBearer, str]] = ..., amount_e18: _Optional[_Union[_u128_pb2.U128, _Mapping]] = ...) -> None: ...

class BadDebt(_message.Message):
    __slots__ = ("asset_id", "amount_e18", "absorbed", "loss_id")
    ASSET_ID_FIELD_NUMBER: _ClassVar[int]
    AMOUNT_E18_FIELD_NUMBER: _ClassVar[int]
    ABSORBED_FIELD_NUMBER: _ClassVar[int]
    LOSS_ID_FIELD_NUMBER: _ClassVar[int]
    asset_id: int
    amount_e18: _u128_pb2.U128
    absorbed: _containers.RepeatedCompositeFieldContainer[BadDebtShare]
    loss_id: int
    def __init__(self, asset_id: _Optional[int] = ..., amount_e18: _Optional[_Union[_u128_pb2.U128, _Mapping]] = ..., absorbed: _Optional[_Iterable[_Union[BadDebtShare, _Mapping]]] = ..., loss_id: _Optional[int] = ...) -> None: ...

class LiquidationReceipt(_message.Message):
    __slots__ = ("receipt_id", "started_at", "ended_at", "end_reason", "trigger", "steps", "penalty", "remaining_equity_usd_e18", "health_factor_after", "bad_debt")
    RECEIPT_ID_FIELD_NUMBER: _ClassVar[int]
    STARTED_AT_FIELD_NUMBER: _ClassVar[int]
    ENDED_AT_FIELD_NUMBER: _ClassVar[int]
    END_REASON_FIELD_NUMBER: _ClassVar[int]
    TRIGGER_FIELD_NUMBER: _ClassVar[int]
    STEPS_FIELD_NUMBER: _ClassVar[int]
    PENALTY_FIELD_NUMBER: _ClassVar[int]
    REMAINING_EQUITY_USD_E18_FIELD_NUMBER: _ClassVar[int]
    HEALTH_FACTOR_AFTER_FIELD_NUMBER: _ClassVar[int]
    BAD_DEBT_FIELD_NUMBER: _ClassVar[int]
    receipt_id: int
    started_at: _timestamp_pb2.Timestamp
    ended_at: _timestamp_pb2.Timestamp
    end_reason: LiquidationEndReason
    trigger: LiquidationTrigger
    steps: _containers.RepeatedCompositeFieldContainer[LiquidationStep]
    penalty: LiquidationPenalty
    remaining_equity_usd_e18: _u128_pb2.U128
    health_factor_after: str
    bad_debt: _containers.RepeatedCompositeFieldContainer[BadDebt]
    def __init__(self, receipt_id: _Optional[int] = ..., started_at: _Optional[_Union[datetime.datetime, _timestamp_pb2.Timestamp, _Mapping]] = ..., ended_at: _Optional[_Union[datetime.datetime, _timestamp_pb2.Timestamp, _Mapping]] = ..., end_reason: _Optional[_Union[LiquidationEndReason, str]] = ..., trigger: _Optional[_Union[LiquidationTrigger, _Mapping]] = ..., steps: _Optional[_Iterable[_Union[LiquidationStep, _Mapping]]] = ..., penalty: _Optional[_Union[LiquidationPenalty, _Mapping]] = ..., remaining_equity_usd_e18: _Optional[_Union[_u128_pb2.U128, _Mapping]] = ..., health_factor_after: _Optional[str] = ..., bad_debt: _Optional[_Iterable[_Union[BadDebt, _Mapping]]] = ...) -> None: ...

class ListLiquidationReceiptsRequest(_message.Message):
    __slots__ = ("asset_id", "start_time", "end_time", "limit", "page_token")
    ASSET_ID_FIELD_NUMBER: _ClassVar[int]
    START_TIME_FIELD_NUMBER: _ClassVar[int]
    END_TIME_FIELD_NUMBER: _ClassVar[int]
    LIMIT_FIELD_NUMBER: _ClassVar[int]
    PAGE_TOKEN_FIELD_NUMBER: _ClassVar[int]
    asset_id: int
    start_time: _timestamp_pb2.Timestamp
    end_time: _timestamp_pb2.Timestamp
    limit: int
    page_token: str
    def __init__(self, asset_id: _Optional[int] = ..., start_time: _Optional[_Union[datetime.datetime, _timestamp_pb2.Timestamp, _Mapping]] = ..., end_time: _Optional[_Union[datetime.datetime, _timestamp_pb2.Timestamp, _Mapping]] = ..., limit: _Optional[int] = ..., page_token: _Optional[str] = ...) -> None: ...

class ListLiquidationReceiptsResponse(_message.Message):
    __slots__ = ("receipts", "next_page_token")
    RECEIPTS_FIELD_NUMBER: _ClassVar[int]
    NEXT_PAGE_TOKEN_FIELD_NUMBER: _ClassVar[int]
    receipts: _containers.RepeatedCompositeFieldContainer[LiquidationReceipt]
    next_page_token: str
    def __init__(self, receipts: _Optional[_Iterable[_Union[LiquidationReceipt, _Mapping]]] = ..., next_page_token: _Optional[str] = ...) -> None: ...

class GetLiquidationReceiptRequest(_message.Message):
    __slots__ = ("receipt_id",)
    RECEIPT_ID_FIELD_NUMBER: _ClassVar[int]
    receipt_id: int
    def __init__(self, receipt_id: _Optional[int] = ...) -> None: ...

class GetLiquidationReceiptResponse(_message.Message):
    __slots__ = ("receipt",)
    RECEIPT_FIELD_NUMBER: _ClassVar[int]
    receipt: LiquidationReceipt
    def __init__(self, receipt: _Optional[_Union[LiquidationReceipt, _Mapping]] = ...) -> None: ...
