import datetime

from polyester.gen.buf.validate import validate_pb2 as _validate_pb2
from polyester.gen.gnostic.openapi.v3 import annotations_pb2 as _annotations_pb2
from google.protobuf import timestamp_pb2 as _timestamp_pb2
from polyester.gen.lending.v1 import lending_pb2 as _lending_pb2
from polyester.gen.polyester.api import options_pb2 as _options_pb2
from polyester.gen.polyester.type.v1 import u128_pb2 as _u128_pb2
from google.protobuf.internal import containers as _containers
from google.protobuf.internal import enum_type_wrapper as _enum_type_wrapper
from google.protobuf import descriptor as _descriptor
from google.protobuf import message as _message
from collections.abc import Iterable as _Iterable, Mapping as _Mapping
from typing import ClassVar as _ClassVar, Optional as _Optional, Union as _Union

DESCRIPTOR: _descriptor.FileDescriptor

class PoolStatus(int, metaclass=_enum_type_wrapper.EnumTypeWrapper):
    __slots__ = ()
    POOL_STATUS_UNSPECIFIED: _ClassVar[PoolStatus]
    ENABLED: _ClassVar[PoolStatus]
    DISABLED: _ClassVar[PoolStatus]

class RateInterval(int, metaclass=_enum_type_wrapper.EnumTypeWrapper):
    __slots__ = ()
    INTERVAL_UNSPECIFIED: _ClassVar[RateInterval]
    ONE_MINUTE: _ClassVar[RateInterval]
    ONE_HOUR: _ClassVar[RateInterval]
POOL_STATUS_UNSPECIFIED: PoolStatus
ENABLED: PoolStatus
DISABLED: PoolStatus
INTERVAL_UNSPECIFIED: RateInterval
ONE_MINUTE: RateInterval
ONE_HOUR: RateInterval

class PoolRecordPosition(_message.Message):
    __slots__ = ("epoch", "sequence")
    EPOCH_FIELD_NUMBER: _ClassVar[int]
    SEQUENCE_FIELD_NUMBER: _ClassVar[int]
    epoch: int
    sequence: int
    def __init__(self, epoch: _Optional[int] = ..., sequence: _Optional[int] = ...) -> None: ...

class PoolCurve(_message.Message):
    __slots__ = ("base_borrow_apr_percent", "kink_utilization_percent", "kink_borrow_apr_percent", "full_borrow_apr_percent", "utilization_cap_percent", "borrow_apr_ceiling_percent")
    BASE_BORROW_APR_PERCENT_FIELD_NUMBER: _ClassVar[int]
    KINK_UTILIZATION_PERCENT_FIELD_NUMBER: _ClassVar[int]
    KINK_BORROW_APR_PERCENT_FIELD_NUMBER: _ClassVar[int]
    FULL_BORROW_APR_PERCENT_FIELD_NUMBER: _ClassVar[int]
    UTILIZATION_CAP_PERCENT_FIELD_NUMBER: _ClassVar[int]
    BORROW_APR_CEILING_PERCENT_FIELD_NUMBER: _ClassVar[int]
    base_borrow_apr_percent: str
    kink_utilization_percent: str
    kink_borrow_apr_percent: str
    full_borrow_apr_percent: str
    utilization_cap_percent: str
    borrow_apr_ceiling_percent: str
    def __init__(self, base_borrow_apr_percent: _Optional[str] = ..., kink_utilization_percent: _Optional[str] = ..., kink_borrow_apr_percent: _Optional[str] = ..., full_borrow_apr_percent: _Optional[str] = ..., utilization_cap_percent: _Optional[str] = ..., borrow_apr_ceiling_percent: _Optional[str] = ...) -> None: ...

class PoolCovering(_message.Message):
    __slots__ = ("pending_loss_e18", "next_cut_decision_time")
    PENDING_LOSS_E18_FIELD_NUMBER: _ClassVar[int]
    NEXT_CUT_DECISION_TIME_FIELD_NUMBER: _ClassVar[int]
    pending_loss_e18: _u128_pb2.U128
    next_cut_decision_time: _timestamp_pb2.Timestamp
    def __init__(self, pending_loss_e18: _Optional[_Union[_u128_pb2.U128, _Mapping]] = ..., next_cut_decision_time: _Optional[_Union[datetime.datetime, _timestamp_pb2.Timestamp, _Mapping]] = ...) -> None: ...

class Pool(_message.Message):
    __slots__ = ("asset_id", "pool_kind", "status", "supply_available", "borrow_available", "supplied_e18", "borrowed_e18", "utilization_percent", "borrow_apr_percent", "lender_apy_percent", "supply_cap_e18", "borrow_cap_e18", "supply_headroom_e18", "borrow_headroom_e18", "withdrawable_now_e18", "withdrawal_queue_entries", "withdrawal_queue_amount_e18", "curve", "interest_charged_undistributed_e18", "covering", "position")
    ASSET_ID_FIELD_NUMBER: _ClassVar[int]
    POOL_KIND_FIELD_NUMBER: _ClassVar[int]
    STATUS_FIELD_NUMBER: _ClassVar[int]
    SUPPLY_AVAILABLE_FIELD_NUMBER: _ClassVar[int]
    BORROW_AVAILABLE_FIELD_NUMBER: _ClassVar[int]
    SUPPLIED_E18_FIELD_NUMBER: _ClassVar[int]
    BORROWED_E18_FIELD_NUMBER: _ClassVar[int]
    UTILIZATION_PERCENT_FIELD_NUMBER: _ClassVar[int]
    BORROW_APR_PERCENT_FIELD_NUMBER: _ClassVar[int]
    LENDER_APY_PERCENT_FIELD_NUMBER: _ClassVar[int]
    SUPPLY_CAP_E18_FIELD_NUMBER: _ClassVar[int]
    BORROW_CAP_E18_FIELD_NUMBER: _ClassVar[int]
    SUPPLY_HEADROOM_E18_FIELD_NUMBER: _ClassVar[int]
    BORROW_HEADROOM_E18_FIELD_NUMBER: _ClassVar[int]
    WITHDRAWABLE_NOW_E18_FIELD_NUMBER: _ClassVar[int]
    WITHDRAWAL_QUEUE_ENTRIES_FIELD_NUMBER: _ClassVar[int]
    WITHDRAWAL_QUEUE_AMOUNT_E18_FIELD_NUMBER: _ClassVar[int]
    CURVE_FIELD_NUMBER: _ClassVar[int]
    INTEREST_CHARGED_UNDISTRIBUTED_E18_FIELD_NUMBER: _ClassVar[int]
    COVERING_FIELD_NUMBER: _ClassVar[int]
    POSITION_FIELD_NUMBER: _ClassVar[int]
    asset_id: int
    pool_kind: _lending_pb2.PoolKind
    status: PoolStatus
    supply_available: bool
    borrow_available: bool
    supplied_e18: _u128_pb2.U128
    borrowed_e18: _u128_pb2.U128
    utilization_percent: str
    borrow_apr_percent: str
    lender_apy_percent: str
    supply_cap_e18: _u128_pb2.U128
    borrow_cap_e18: _u128_pb2.U128
    supply_headroom_e18: _u128_pb2.U128
    borrow_headroom_e18: _u128_pb2.U128
    withdrawable_now_e18: _u128_pb2.U128
    withdrawal_queue_entries: int
    withdrawal_queue_amount_e18: _u128_pb2.U128
    curve: PoolCurve
    interest_charged_undistributed_e18: _u128_pb2.U128
    covering: PoolCovering
    position: PoolRecordPosition
    def __init__(self, asset_id: _Optional[int] = ..., pool_kind: _Optional[_Union[_lending_pb2.PoolKind, str]] = ..., status: _Optional[_Union[PoolStatus, str]] = ..., supply_available: _Optional[bool] = ..., borrow_available: _Optional[bool] = ..., supplied_e18: _Optional[_Union[_u128_pb2.U128, _Mapping]] = ..., borrowed_e18: _Optional[_Union[_u128_pb2.U128, _Mapping]] = ..., utilization_percent: _Optional[str] = ..., borrow_apr_percent: _Optional[str] = ..., lender_apy_percent: _Optional[str] = ..., supply_cap_e18: _Optional[_Union[_u128_pb2.U128, _Mapping]] = ..., borrow_cap_e18: _Optional[_Union[_u128_pb2.U128, _Mapping]] = ..., supply_headroom_e18: _Optional[_Union[_u128_pb2.U128, _Mapping]] = ..., borrow_headroom_e18: _Optional[_Union[_u128_pb2.U128, _Mapping]] = ..., withdrawable_now_e18: _Optional[_Union[_u128_pb2.U128, _Mapping]] = ..., withdrawal_queue_entries: _Optional[int] = ..., withdrawal_queue_amount_e18: _Optional[_Union[_u128_pb2.U128, _Mapping]] = ..., curve: _Optional[_Union[PoolCurve, _Mapping]] = ..., interest_charged_undistributed_e18: _Optional[_Union[_u128_pb2.U128, _Mapping]] = ..., covering: _Optional[_Union[PoolCovering, _Mapping]] = ..., position: _Optional[_Union[PoolRecordPosition, _Mapping]] = ...) -> None: ...

class ListPoolsRequest(_message.Message):
    __slots__ = ("pool_kind",)
    POOL_KIND_FIELD_NUMBER: _ClassVar[int]
    pool_kind: _lending_pb2.PoolKind
    def __init__(self, pool_kind: _Optional[_Union[_lending_pb2.PoolKind, str]] = ...) -> None: ...

class ListPoolsResponse(_message.Message):
    __slots__ = ("pools",)
    POOLS_FIELD_NUMBER: _ClassVar[int]
    pools: _containers.RepeatedCompositeFieldContainer[Pool]
    def __init__(self, pools: _Optional[_Iterable[_Union[Pool, _Mapping]]] = ...) -> None: ...

class GetPoolRequest(_message.Message):
    __slots__ = ("asset_id", "pool_kind")
    ASSET_ID_FIELD_NUMBER: _ClassVar[int]
    POOL_KIND_FIELD_NUMBER: _ClassVar[int]
    asset_id: int
    pool_kind: _lending_pb2.PoolKind
    def __init__(self, asset_id: _Optional[int] = ..., pool_kind: _Optional[_Union[_lending_pb2.PoolKind, str]] = ...) -> None: ...

class GetPoolResponse(_message.Message):
    __slots__ = ("pool",)
    POOL_FIELD_NUMBER: _ClassVar[int]
    pool: Pool
    def __init__(self, pool: _Optional[_Union[Pool, _Mapping]] = ...) -> None: ...

class RatePoint(_message.Message):
    __slots__ = ("start_time", "borrow_apr_percent", "utilization_percent", "supplied_e18", "borrowed_e18")
    START_TIME_FIELD_NUMBER: _ClassVar[int]
    BORROW_APR_PERCENT_FIELD_NUMBER: _ClassVar[int]
    UTILIZATION_PERCENT_FIELD_NUMBER: _ClassVar[int]
    SUPPLIED_E18_FIELD_NUMBER: _ClassVar[int]
    BORROWED_E18_FIELD_NUMBER: _ClassVar[int]
    start_time: _timestamp_pb2.Timestamp
    borrow_apr_percent: str
    utilization_percent: str
    supplied_e18: _u128_pb2.U128
    borrowed_e18: _u128_pb2.U128
    def __init__(self, start_time: _Optional[_Union[datetime.datetime, _timestamp_pb2.Timestamp, _Mapping]] = ..., borrow_apr_percent: _Optional[str] = ..., utilization_percent: _Optional[str] = ..., supplied_e18: _Optional[_Union[_u128_pb2.U128, _Mapping]] = ..., borrowed_e18: _Optional[_Union[_u128_pb2.U128, _Mapping]] = ...) -> None: ...

class RateGap(_message.Message):
    __slots__ = ("start_time", "end_time")
    START_TIME_FIELD_NUMBER: _ClassVar[int]
    END_TIME_FIELD_NUMBER: _ClassVar[int]
    start_time: _timestamp_pb2.Timestamp
    end_time: _timestamp_pb2.Timestamp
    def __init__(self, start_time: _Optional[_Union[datetime.datetime, _timestamp_pb2.Timestamp, _Mapping]] = ..., end_time: _Optional[_Union[datetime.datetime, _timestamp_pb2.Timestamp, _Mapping]] = ...) -> None: ...

class GetPoolRateHistoryRequest(_message.Message):
    __slots__ = ("asset_id", "pool_kind", "interval", "start_time", "end_time", "limit", "page_token")
    ASSET_ID_FIELD_NUMBER: _ClassVar[int]
    POOL_KIND_FIELD_NUMBER: _ClassVar[int]
    INTERVAL_FIELD_NUMBER: _ClassVar[int]
    START_TIME_FIELD_NUMBER: _ClassVar[int]
    END_TIME_FIELD_NUMBER: _ClassVar[int]
    LIMIT_FIELD_NUMBER: _ClassVar[int]
    PAGE_TOKEN_FIELD_NUMBER: _ClassVar[int]
    asset_id: int
    pool_kind: _lending_pb2.PoolKind
    interval: RateInterval
    start_time: _timestamp_pb2.Timestamp
    end_time: _timestamp_pb2.Timestamp
    limit: int
    page_token: str
    def __init__(self, asset_id: _Optional[int] = ..., pool_kind: _Optional[_Union[_lending_pb2.PoolKind, str]] = ..., interval: _Optional[_Union[RateInterval, str]] = ..., start_time: _Optional[_Union[datetime.datetime, _timestamp_pb2.Timestamp, _Mapping]] = ..., end_time: _Optional[_Union[datetime.datetime, _timestamp_pb2.Timestamp, _Mapping]] = ..., limit: _Optional[int] = ..., page_token: _Optional[str] = ...) -> None: ...

class GetPoolRateHistoryResponse(_message.Message):
    __slots__ = ("points", "gaps", "next_page_token")
    POINTS_FIELD_NUMBER: _ClassVar[int]
    GAPS_FIELD_NUMBER: _ClassVar[int]
    NEXT_PAGE_TOKEN_FIELD_NUMBER: _ClassVar[int]
    points: _containers.RepeatedCompositeFieldContainer[RatePoint]
    gaps: _containers.RepeatedCompositeFieldContainer[RateGap]
    next_page_token: str
    def __init__(self, points: _Optional[_Iterable[_Union[RatePoint, _Mapping]]] = ..., gaps: _Optional[_Iterable[_Union[RateGap, _Mapping]]] = ..., next_page_token: _Optional[str] = ...) -> None: ...
