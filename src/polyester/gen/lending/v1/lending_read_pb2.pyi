import datetime

from polyester.gen.buf.validate import validate_pb2 as _validate_pb2
from google.protobuf import timestamp_pb2 as _timestamp_pb2
from polyester.gen.lending.v1 import lending_pb2 as _lending_pb2
from polyester.gen.lending.v1 import lending_explorer_pb2 as _lending_explorer_pb2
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

class LendingCommand(int, metaclass=_enum_type_wrapper.EnumTypeWrapper):
    __slots__ = ()
    COMMAND_UNSPECIFIED: _ClassVar[LendingCommand]
    SUPPLY: _ClassVar[LendingCommand]
    WITHDRAW: _ClassVar[LendingCommand]
    REPAY_DEBT: _ClassVar[LendingCommand]

class LendingRequestAnswer(int, metaclass=_enum_type_wrapper.EnumTypeWrapper):
    __slots__ = ()
    ANSWER_UNSPECIFIED: _ClassVar[LendingRequestAnswer]
    ADMITTED: _ClassVar[LendingRequestAnswer]
    NO_EFFECT: _ClassVar[LendingRequestAnswer]
    UNRESOLVED: _ClassVar[LendingRequestAnswer]

class UnresolvedReason(int, metaclass=_enum_type_wrapper.EnumTypeWrapper):
    __slots__ = ()
    UNRESOLVED_REASON_UNSPECIFIED: _ClassVar[UnresolvedReason]
    DEADLINE_NOT_PASSED: _ClassVar[UnresolvedReason]
    TERMS_REQUIRED: _ClassVar[UnresolvedReason]
    CONFIRMATION_PENDING: _ClassVar[UnresolvedReason]
    CONFIRMATION_BLOCKED: _ClassVar[UnresolvedReason]
    REQUEST_ID_REUSED: _ClassVar[UnresolvedReason]

class LendingRequestResult(int, metaclass=_enum_type_wrapper.EnumTypeWrapper):
    __slots__ = ()
    RESULT_UNSPECIFIED: _ClassVar[LendingRequestResult]
    PENDING: _ClassVar[LendingRequestResult]
    QUEUED: _ClassVar[LendingRequestResult]
    DONE: _ClassVar[LendingRequestResult]
    CANCELLED: _ClassVar[LendingRequestResult]
    POOL_REFUSED: _ClassVar[LendingRequestResult]

class PoolRefusal(int, metaclass=_enum_type_wrapper.EnumTypeWrapper):
    __slots__ = ()
    POOL_REFUSAL_UNSPECIFIED: _ClassVar[PoolRefusal]
    SUPPLY_CAP_REACHED: _ClassVar[PoolRefusal]
    POOL_COVERING: _ClassVar[PoolRefusal]
    POOL_NOT_ENABLED: _ClassVar[PoolRefusal]
    AMOUNT_BELOW_MINIMUM: _ClassVar[PoolRefusal]
    ROUNDING_COST_TOO_HIGH: _ClassVar[PoolRefusal]
    POOL_INTERVAL_BUDGET_SPENT: _ClassVar[PoolRefusal]
    SUPPLY_SHARES_LIMIT: _ClassVar[PoolRefusal]
    POOL_BUSY: _ClassVar[PoolRefusal]
    SHARE_PRICE_UNAVAILABLE: _ClassVar[PoolRefusal]
    SUPPLY_NOT_SETTLED: _ClassVar[PoolRefusal]
    WITHDRAWAL_PAYS_NOTHING: _ClassVar[PoolRefusal]
    POOL_CHANGED: _ClassVar[PoolRefusal]
    POSITION_OUTDATED: _ClassVar[PoolRefusal]
    NOT_PROCESSED: _ClassVar[PoolRefusal]
    POOL_QUEUE_FULL: _ClassVar[PoolRefusal]
    WITHDRAWAL_RESUPPLIED: _ClassVar[PoolRefusal]
    NOTHING_OWED: _ClassVar[PoolRefusal]
    REPAY_ALL_NOT_COVERED: _ClassVar[PoolRefusal]

class HealthStatus(int, metaclass=_enum_type_wrapper.EnumTypeWrapper):
    __slots__ = ()
    HEALTH_STATUS_UNSPECIFIED: _ClassVar[HealthStatus]
    VALUED: _ClassVar[HealthStatus]
    NO_DEBT: _ClassVar[HealthStatus]
    PRICE_UNAVAILABLE: _ClassVar[HealthStatus]
    HEALTH_UNAVAILABLE: _ClassVar[HealthStatus]

class LiquidationStatus(int, metaclass=_enum_type_wrapper.EnumTypeWrapper):
    __slots__ = ()
    LIQUIDATION_STATUS_UNSPECIFIED: _ClassVar[LiquidationStatus]
    LIQUIDATING: _ClassVar[LiquidationStatus]
    NOT_LIQUIDATING: _ClassVar[LiquidationStatus]
    LIQUIDATION_UNAVAILABLE: _ClassVar[LiquidationStatus]
POOL_STATUS_UNSPECIFIED: PoolStatus
ENABLED: PoolStatus
DISABLED: PoolStatus
INTERVAL_UNSPECIFIED: RateInterval
ONE_MINUTE: RateInterval
ONE_HOUR: RateInterval
COMMAND_UNSPECIFIED: LendingCommand
SUPPLY: LendingCommand
WITHDRAW: LendingCommand
REPAY_DEBT: LendingCommand
ANSWER_UNSPECIFIED: LendingRequestAnswer
ADMITTED: LendingRequestAnswer
NO_EFFECT: LendingRequestAnswer
UNRESOLVED: LendingRequestAnswer
UNRESOLVED_REASON_UNSPECIFIED: UnresolvedReason
DEADLINE_NOT_PASSED: UnresolvedReason
TERMS_REQUIRED: UnresolvedReason
CONFIRMATION_PENDING: UnresolvedReason
CONFIRMATION_BLOCKED: UnresolvedReason
REQUEST_ID_REUSED: UnresolvedReason
RESULT_UNSPECIFIED: LendingRequestResult
PENDING: LendingRequestResult
QUEUED: LendingRequestResult
DONE: LendingRequestResult
CANCELLED: LendingRequestResult
POOL_REFUSED: LendingRequestResult
POOL_REFUSAL_UNSPECIFIED: PoolRefusal
SUPPLY_CAP_REACHED: PoolRefusal
POOL_COVERING: PoolRefusal
POOL_NOT_ENABLED: PoolRefusal
AMOUNT_BELOW_MINIMUM: PoolRefusal
ROUNDING_COST_TOO_HIGH: PoolRefusal
POOL_INTERVAL_BUDGET_SPENT: PoolRefusal
SUPPLY_SHARES_LIMIT: PoolRefusal
POOL_BUSY: PoolRefusal
SHARE_PRICE_UNAVAILABLE: PoolRefusal
SUPPLY_NOT_SETTLED: PoolRefusal
WITHDRAWAL_PAYS_NOTHING: PoolRefusal
POOL_CHANGED: PoolRefusal
POSITION_OUTDATED: PoolRefusal
NOT_PROCESSED: PoolRefusal
POOL_QUEUE_FULL: PoolRefusal
WITHDRAWAL_RESUPPLIED: PoolRefusal
NOTHING_OWED: PoolRefusal
REPAY_ALL_NOT_COVERED: PoolRefusal
HEALTH_STATUS_UNSPECIFIED: HealthStatus
VALUED: HealthStatus
NO_DEBT: HealthStatus
PRICE_UNAVAILABLE: HealthStatus
HEALTH_UNAVAILABLE: HealthStatus
LIQUIDATION_STATUS_UNSPECIFIED: LiquidationStatus
LIQUIDATING: LiquidationStatus
NOT_LIQUIDATING: LiquidationStatus
LIQUIDATION_UNAVAILABLE: LiquidationStatus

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
    __slots__ = ("asset_id", "pool_kind", "status", "supply_available", "borrow_available", "supplied_e18", "borrowed_e18", "utilization_percent", "borrow_apr_percent", "lender_apy_percent", "supply_cap_e18", "borrow_cap_e18", "supply_headroom_e18", "borrow_headroom_e18", "withdrawable_now_e18", "withdrawal_queue_entries", "withdrawal_queue_amount_e18", "curve", "interest_charged_undistributed_e18", "covering", "version", "lender_ratio", "min_supply_e18", "amount_decimals")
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
    VERSION_FIELD_NUMBER: _ClassVar[int]
    LENDER_RATIO_FIELD_NUMBER: _ClassVar[int]
    MIN_SUPPLY_E18_FIELD_NUMBER: _ClassVar[int]
    AMOUNT_DECIMALS_FIELD_NUMBER: _ClassVar[int]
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
    version: str
    lender_ratio: str
    min_supply_e18: _u128_pb2.U128
    amount_decimals: int
    def __init__(self, asset_id: _Optional[int] = ..., pool_kind: _Optional[_Union[_lending_pb2.PoolKind, str]] = ..., status: _Optional[_Union[PoolStatus, str]] = ..., supply_available: _Optional[bool] = ..., borrow_available: _Optional[bool] = ..., supplied_e18: _Optional[_Union[_u128_pb2.U128, _Mapping]] = ..., borrowed_e18: _Optional[_Union[_u128_pb2.U128, _Mapping]] = ..., utilization_percent: _Optional[str] = ..., borrow_apr_percent: _Optional[str] = ..., lender_apy_percent: _Optional[str] = ..., supply_cap_e18: _Optional[_Union[_u128_pb2.U128, _Mapping]] = ..., borrow_cap_e18: _Optional[_Union[_u128_pb2.U128, _Mapping]] = ..., supply_headroom_e18: _Optional[_Union[_u128_pb2.U128, _Mapping]] = ..., borrow_headroom_e18: _Optional[_Union[_u128_pb2.U128, _Mapping]] = ..., withdrawable_now_e18: _Optional[_Union[_u128_pb2.U128, _Mapping]] = ..., withdrawal_queue_entries: _Optional[int] = ..., withdrawal_queue_amount_e18: _Optional[_Union[_u128_pb2.U128, _Mapping]] = ..., curve: _Optional[_Union[PoolCurve, _Mapping]] = ..., interest_charged_undistributed_e18: _Optional[_Union[_u128_pb2.U128, _Mapping]] = ..., covering: _Optional[_Union[PoolCovering, _Mapping]] = ..., version: _Optional[str] = ..., lender_ratio: _Optional[str] = ..., min_supply_e18: _Optional[_Union[_u128_pb2.U128, _Mapping]] = ..., amount_decimals: _Optional[int] = ...) -> None: ...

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
    __slots__ = ("start_time", "borrow_apr_percent", "utilization_percent", "supplied_e18", "borrowed_e18", "lender_apr_percent")
    START_TIME_FIELD_NUMBER: _ClassVar[int]
    BORROW_APR_PERCENT_FIELD_NUMBER: _ClassVar[int]
    UTILIZATION_PERCENT_FIELD_NUMBER: _ClassVar[int]
    SUPPLIED_E18_FIELD_NUMBER: _ClassVar[int]
    BORROWED_E18_FIELD_NUMBER: _ClassVar[int]
    LENDER_APR_PERCENT_FIELD_NUMBER: _ClassVar[int]
    start_time: _timestamp_pb2.Timestamp
    borrow_apr_percent: str
    utilization_percent: str
    supplied_e18: _u128_pb2.U128
    borrowed_e18: _u128_pb2.U128
    lender_apr_percent: str
    def __init__(self, start_time: _Optional[_Union[datetime.datetime, _timestamp_pb2.Timestamp, _Mapping]] = ..., borrow_apr_percent: _Optional[str] = ..., utilization_percent: _Optional[str] = ..., supplied_e18: _Optional[_Union[_u128_pb2.U128, _Mapping]] = ..., borrowed_e18: _Optional[_Union[_u128_pb2.U128, _Mapping]] = ..., lender_apr_percent: _Optional[str] = ...) -> None: ...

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

class LendingRequestTerms(_message.Message):
    __slots__ = ("asset_id", "pool_kind", "command", "amount_e18", "all", "not_after", "expected_position_revision")
    ASSET_ID_FIELD_NUMBER: _ClassVar[int]
    POOL_KIND_FIELD_NUMBER: _ClassVar[int]
    COMMAND_FIELD_NUMBER: _ClassVar[int]
    AMOUNT_E18_FIELD_NUMBER: _ClassVar[int]
    ALL_FIELD_NUMBER: _ClassVar[int]
    NOT_AFTER_FIELD_NUMBER: _ClassVar[int]
    EXPECTED_POSITION_REVISION_FIELD_NUMBER: _ClassVar[int]
    asset_id: int
    pool_kind: _lending_pb2.PoolKind
    command: LendingCommand
    amount_e18: _u128_pb2.U128
    all: bool
    not_after: _timestamp_pb2.Timestamp
    expected_position_revision: int
    def __init__(self, asset_id: _Optional[int] = ..., pool_kind: _Optional[_Union[_lending_pb2.PoolKind, str]] = ..., command: _Optional[_Union[LendingCommand, str]] = ..., amount_e18: _Optional[_Union[_u128_pb2.U128, _Mapping]] = ..., all: _Optional[bool] = ..., not_after: _Optional[_Union[datetime.datetime, _timestamp_pb2.Timestamp, _Mapping]] = ..., expected_position_revision: _Optional[int] = ...) -> None: ...

class LendingRequest(_message.Message):
    __slots__ = ("lending_request_id", "terms", "admitted_at", "result", "settled_e18", "pool_refusal", "covered_until", "withdrawal_queue")
    LENDING_REQUEST_ID_FIELD_NUMBER: _ClassVar[int]
    TERMS_FIELD_NUMBER: _ClassVar[int]
    ADMITTED_AT_FIELD_NUMBER: _ClassVar[int]
    RESULT_FIELD_NUMBER: _ClassVar[int]
    SETTLED_E18_FIELD_NUMBER: _ClassVar[int]
    POOL_REFUSAL_FIELD_NUMBER: _ClassVar[int]
    COVERED_UNTIL_FIELD_NUMBER: _ClassVar[int]
    WITHDRAWAL_QUEUE_FIELD_NUMBER: _ClassVar[int]
    lending_request_id: int
    terms: LendingRequestTerms
    admitted_at: _timestamp_pb2.Timestamp
    result: LendingRequestResult
    settled_e18: _u128_pb2.U128
    pool_refusal: PoolRefusal
    covered_until: _timestamp_pb2.Timestamp
    withdrawal_queue: WithdrawalQueue
    def __init__(self, lending_request_id: _Optional[int] = ..., terms: _Optional[_Union[LendingRequestTerms, _Mapping]] = ..., admitted_at: _Optional[_Union[datetime.datetime, _timestamp_pb2.Timestamp, _Mapping]] = ..., result: _Optional[_Union[LendingRequestResult, str]] = ..., settled_e18: _Optional[_Union[_u128_pb2.U128, _Mapping]] = ..., pool_refusal: _Optional[_Union[PoolRefusal, str]] = ..., covered_until: _Optional[_Union[datetime.datetime, _timestamp_pb2.Timestamp, _Mapping]] = ..., withdrawal_queue: _Optional[_Union[WithdrawalQueue, _Mapping]] = ...) -> None: ...

class WithdrawalQueue(_message.Message):
    __slots__ = ("withdrawals_ahead",)
    WITHDRAWALS_AHEAD_FIELD_NUMBER: _ClassVar[int]
    withdrawals_ahead: int
    def __init__(self, withdrawals_ahead: _Optional[int] = ...) -> None: ...

class GetLendingRequestRequest(_message.Message):
    __slots__ = ("subaccount_id", "lending_request_id", "request_id", "terms")
    SUBACCOUNT_ID_FIELD_NUMBER: _ClassVar[int]
    LENDING_REQUEST_ID_FIELD_NUMBER: _ClassVar[int]
    REQUEST_ID_FIELD_NUMBER: _ClassVar[int]
    TERMS_FIELD_NUMBER: _ClassVar[int]
    subaccount_id: int
    lending_request_id: int
    request_id: str
    terms: LendingRequestTerms
    def __init__(self, subaccount_id: _Optional[int] = ..., lending_request_id: _Optional[int] = ..., request_id: _Optional[str] = ..., terms: _Optional[_Union[LendingRequestTerms, _Mapping]] = ...) -> None: ...

class GetLendingRequestResponse(_message.Message):
    __slots__ = ("answer", "request", "unresolved_reason", "admissions")
    ANSWER_FIELD_NUMBER: _ClassVar[int]
    REQUEST_FIELD_NUMBER: _ClassVar[int]
    UNRESOLVED_REASON_FIELD_NUMBER: _ClassVar[int]
    ADMISSIONS_FIELD_NUMBER: _ClassVar[int]
    answer: LendingRequestAnswer
    request: LendingRequest
    unresolved_reason: UnresolvedReason
    admissions: _containers.RepeatedScalarFieldContainer[int]
    def __init__(self, answer: _Optional[_Union[LendingRequestAnswer, str]] = ..., request: _Optional[_Union[LendingRequest, _Mapping]] = ..., unresolved_reason: _Optional[_Union[UnresolvedReason, str]] = ..., admissions: _Optional[_Iterable[int]] = ...) -> None: ...

class ListLendingRequestsRequest(_message.Message):
    __slots__ = ("subaccount_id", "limit", "page_token")
    SUBACCOUNT_ID_FIELD_NUMBER: _ClassVar[int]
    LIMIT_FIELD_NUMBER: _ClassVar[int]
    PAGE_TOKEN_FIELD_NUMBER: _ClassVar[int]
    subaccount_id: int
    limit: int
    page_token: str
    def __init__(self, subaccount_id: _Optional[int] = ..., limit: _Optional[int] = ..., page_token: _Optional[str] = ...) -> None: ...

class ListLendingRequestsResponse(_message.Message):
    __slots__ = ("requests", "next_page_token")
    REQUESTS_FIELD_NUMBER: _ClassVar[int]
    NEXT_PAGE_TOKEN_FIELD_NUMBER: _ClassVar[int]
    requests: _containers.RepeatedCompositeFieldContainer[LendingRequest]
    next_page_token: str
    def __init__(self, requests: _Optional[_Iterable[_Union[LendingRequest, _Mapping]]] = ..., next_page_token: _Optional[str] = ...) -> None: ...

class LendingPosition(_message.Message):
    __slots__ = ("asset_id", "pool_kind", "supplied_e18", "supplied_principal_e18", "supplied_interest_e18", "supply_shares", "borrowed_e18", "borrowed_unbooked_e18", "pool_version")
    ASSET_ID_FIELD_NUMBER: _ClassVar[int]
    POOL_KIND_FIELD_NUMBER: _ClassVar[int]
    SUPPLIED_E18_FIELD_NUMBER: _ClassVar[int]
    SUPPLIED_PRINCIPAL_E18_FIELD_NUMBER: _ClassVar[int]
    SUPPLIED_INTEREST_E18_FIELD_NUMBER: _ClassVar[int]
    SUPPLY_SHARES_FIELD_NUMBER: _ClassVar[int]
    BORROWED_E18_FIELD_NUMBER: _ClassVar[int]
    BORROWED_UNBOOKED_E18_FIELD_NUMBER: _ClassVar[int]
    POOL_VERSION_FIELD_NUMBER: _ClassVar[int]
    asset_id: int
    pool_kind: _lending_pb2.PoolKind
    supplied_e18: _u128_pb2.U128
    supplied_principal_e18: _u128_pb2.U128
    supplied_interest_e18: _u128_pb2.U128
    supply_shares: _u128_pb2.U128
    borrowed_e18: _u128_pb2.U128
    borrowed_unbooked_e18: _u128_pb2.U128
    pool_version: str
    def __init__(self, asset_id: _Optional[int] = ..., pool_kind: _Optional[_Union[_lending_pb2.PoolKind, str]] = ..., supplied_e18: _Optional[_Union[_u128_pb2.U128, _Mapping]] = ..., supplied_principal_e18: _Optional[_Union[_u128_pb2.U128, _Mapping]] = ..., supplied_interest_e18: _Optional[_Union[_u128_pb2.U128, _Mapping]] = ..., supply_shares: _Optional[_Union[_u128_pb2.U128, _Mapping]] = ..., borrowed_e18: _Optional[_Union[_u128_pb2.U128, _Mapping]] = ..., borrowed_unbooked_e18: _Optional[_Union[_u128_pb2.U128, _Mapping]] = ..., pool_version: _Optional[str] = ...) -> None: ...

class LendingAccountHealth(_message.Message):
    __slots__ = ("health_factor", "valued_at")
    HEALTH_FACTOR_FIELD_NUMBER: _ClassVar[int]
    VALUED_AT_FIELD_NUMBER: _ClassVar[int]
    health_factor: str
    valued_at: _timestamp_pb2.Timestamp
    def __init__(self, health_factor: _Optional[str] = ..., valued_at: _Optional[_Union[datetime.datetime, _timestamp_pb2.Timestamp, _Mapping]] = ...) -> None: ...

class AccountLiquidation(_message.Message):
    __slots__ = ("receipt_id", "started_at", "ended_at", "end_reason")
    RECEIPT_ID_FIELD_NUMBER: _ClassVar[int]
    STARTED_AT_FIELD_NUMBER: _ClassVar[int]
    ENDED_AT_FIELD_NUMBER: _ClassVar[int]
    END_REASON_FIELD_NUMBER: _ClassVar[int]
    receipt_id: int
    started_at: _timestamp_pb2.Timestamp
    ended_at: _timestamp_pb2.Timestamp
    end_reason: _lending_explorer_pb2.LiquidationEndReason
    def __init__(self, receipt_id: _Optional[int] = ..., started_at: _Optional[_Union[datetime.datetime, _timestamp_pb2.Timestamp, _Mapping]] = ..., ended_at: _Optional[_Union[datetime.datetime, _timestamp_pb2.Timestamp, _Mapping]] = ..., end_reason: _Optional[_Union[_lending_explorer_pb2.LiquidationEndReason, str]] = ...) -> None: ...

class GetLendingAccountRequest(_message.Message):
    __slots__ = ("subaccount_id",)
    SUBACCOUNT_ID_FIELD_NUMBER: _ClassVar[int]
    subaccount_id: int
    def __init__(self, subaccount_id: _Optional[int] = ...) -> None: ...

class GetLendingAccountResponse(_message.Message):
    __slots__ = ("version", "positions", "health_status", "health", "liquidation_status", "liquidation", "last_liquidation")
    VERSION_FIELD_NUMBER: _ClassVar[int]
    POSITIONS_FIELD_NUMBER: _ClassVar[int]
    HEALTH_STATUS_FIELD_NUMBER: _ClassVar[int]
    HEALTH_FIELD_NUMBER: _ClassVar[int]
    LIQUIDATION_STATUS_FIELD_NUMBER: _ClassVar[int]
    LIQUIDATION_FIELD_NUMBER: _ClassVar[int]
    LAST_LIQUIDATION_FIELD_NUMBER: _ClassVar[int]
    version: str
    positions: _containers.RepeatedCompositeFieldContainer[LendingPosition]
    health_status: HealthStatus
    health: LendingAccountHealth
    liquidation_status: LiquidationStatus
    liquidation: AccountLiquidation
    last_liquidation: AccountLiquidation
    def __init__(self, version: _Optional[str] = ..., positions: _Optional[_Iterable[_Union[LendingPosition, _Mapping]]] = ..., health_status: _Optional[_Union[HealthStatus, str]] = ..., health: _Optional[_Union[LendingAccountHealth, _Mapping]] = ..., liquidation_status: _Optional[_Union[LiquidationStatus, str]] = ..., liquidation: _Optional[_Union[AccountLiquidation, _Mapping]] = ..., last_liquidation: _Optional[_Union[AccountLiquidation, _Mapping]] = ...) -> None: ...
