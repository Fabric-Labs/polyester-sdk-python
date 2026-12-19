import datetime

from polyester.gen.buf.validate import validate_pb2 as _validate_pb2
from polyester.gen.gnostic.openapi.v3 import annotations_pb2 as _annotations_pb2
from google.protobuf import struct_pb2 as _struct_pb2
from google.protobuf import timestamp_pb2 as _timestamp_pb2
from polyester.gen.marketdata.v1 import marketdata_pb2 as _marketdata_pb2
from polyester.gen.orders.v1 import orders_pb2 as _orders_pb2
from polyester.gen.polyester.api import options_pb2 as _options_pb2
from polyester.gen.triggers.v1 import triggers_pb2 as _triggers_pb2
from google.protobuf.internal import containers as _containers
from google.protobuf.internal import enum_type_wrapper as _enum_type_wrapper
from google.protobuf import descriptor as _descriptor
from google.protobuf import message as _message
from collections.abc import Iterable as _Iterable, Mapping as _Mapping
from typing import ClassVar as _ClassVar, Optional as _Optional, Union as _Union

DESCRIPTOR: _descriptor.FileDescriptor

class ErrorCode(int, metaclass=_enum_type_wrapper.EnumTypeWrapper):
    __slots__ = ()
    ERROR_UNSPECIFIED: _ClassVar[ErrorCode]
    VERSION_NOT_FOUND: _ClassVar[ErrorCode]
    BACKTEST_NOT_FOUND: _ClassVar[ErrorCode]
    PROPOSAL_NOT_FOUND: _ClassVar[ErrorCode]
    BOT_NOT_FOUND: _ClassVar[ErrorCode]
    RUNTIME_VERSION_UNSUPPORTED: _ClassVar[ErrorCode]
    MANIFEST_TOO_LARGE: _ClassVar[ErrorCode]
    SETTINGS_INVALID: _ClassVar[ErrorCode]
    FUNDING_INVALID: _ClassVar[ErrorCode]
    VERSION_INVALID: _ClassVar[ErrorCode]
    SCENARIOS_FAILING: _ClassVar[ErrorCode]
    BACKTEST_MISSING: _ClassVar[ErrorCode]
    MARKET_NOT_ALLOWED: _ClassVar[ErrorCode]
    INSUFFICIENT_FUNDS: _ClassVar[ErrorCode]
    BOT_CAP_REACHED: _ClassVar[ErrorCode]
    WINDOW_HAS_NO_DATA: _ClassVar[ErrorCode]
    NOT_BACKTESTABLE: _ClassVar[ErrorCode]
    SCENARIO_RUN_LIMIT_REACHED: _ClassVar[ErrorCode]
    BACKTEST_LIMIT_REACHED: _ClassVar[ErrorCode]
    INDICATOR_SETTINGS_LIMIT_REACHED: _ClassVar[ErrorCode]
    IDEMPOTENCY_CONFLICT: _ClassVar[ErrorCode]
    SERVICE_UNAVAILABLE: _ClassVar[ErrorCode]
    FUNDING_SUBACCOUNT_NOT_FOUND: _ClassVar[ErrorCode]
    BOT_NOT_RUNNING: _ClassVar[ErrorCode]
    BOT_ALREADY_STOPPING: _ClassVar[ErrorCode]
    STRATEGY_NOT_FOUND: _ClassVar[ErrorCode]
    DRAFT_REVISION_CONFLICT: _ClassVar[ErrorCode]
    STRATEGY_CAP_REACHED: _ClassVar[ErrorCode]
    TEMPLATE_NOT_FOUND: _ClassVar[ErrorCode]
    STRATEGY_IN_USE: _ClassVar[ErrorCode]
    REVISION_NOT_FOUND: _ClassVar[ErrorCode]
    BACKTEST_NOT_DONE: _ClassVar[ErrorCode]
    MFA_ELEVATION_REQUIRED: _ClassVar[ErrorCode]
    PROPOSAL_EXPIRED: _ClassVar[ErrorCode]
    SUBACCOUNT_AUTHORIZATION_REQUIRED: _ClassVar[ErrorCode]
    NOTES_REVISION_CONFLICT: _ClassVar[ErrorCode]
    LISTING_NOT_FOUND: _ClassVar[ErrorCode]
    LISTING_CAP_REACHED: _ClassVar[ErrorCode]
    USERNAME_REQUIRED: _ClassVar[ErrorCode]
    PUBLISH_LIMIT_REACHED: _ClassVar[ErrorCode]
    LISTING_HELD: _ClassVar[ErrorCode]
    CANNOT_REPORT_OWN_LISTING: _ClassVar[ErrorCode]
    REPORT_LIMIT_REACHED: _ClassVar[ErrorCode]
    FUNDING_SOURCE_IS_BOT: _ClassVar[ErrorCode]
    BOT_NOT_STOPPED: _ClassVar[ErrorCode]
    BOT_NOT_PAUSED: _ClassVar[ErrorCode]
    FUNDING_BELOW_SPEND: _ClassVar[ErrorCode]
    FUNDING_CHANGE_IN_PROGRESS: _ClassVar[ErrorCode]
    BOT_FUNDING_CLOSED: _ClassVar[ErrorCode]
    BOT_PAUSE_ID_MISMATCH: _ClassVar[ErrorCode]
    WINDOW_TOO_LONG: _ClassVar[ErrorCode]

class NotBacktestableReason(int, metaclass=_enum_type_wrapper.EnumTypeWrapper):
    __slots__ = ()
    NOT_BACKTESTABLE_REASON_UNSPECIFIED: _ClassVar[NotBacktestableReason]
    REACTS_TO_TRADES_OR_QUOTES: _ClassVar[NotBacktestableReason]
    READS_SOCIAL_SIGNALS: _ClassVar[NotBacktestableReason]
    MIXED_QUOTE_ASSETS: _ClassVar[NotBacktestableReason]
    NO_REFERENCE_CANDLES: _ClassVar[NotBacktestableReason]
    READS_VOLUME: _ClassVar[NotBacktestableReason]

class OrderSide(int, metaclass=_enum_type_wrapper.EnumTypeWrapper):
    __slots__ = ()
    SIDE_UNSPECIFIED: _ClassVar[OrderSide]
    BUY: _ClassVar[OrderSide]
    SELL: _ClassVar[OrderSide]

class Weekday(int, metaclass=_enum_type_wrapper.EnumTypeWrapper):
    __slots__ = ()
    WEEKDAY_UNSPECIFIED: _ClassVar[Weekday]
    MONDAY: _ClassVar[Weekday]
    TUESDAY: _ClassVar[Weekday]
    WEDNESDAY: _ClassVar[Weekday]
    THURSDAY: _ClassVar[Weekday]
    FRIDAY: _ClassVar[Weekday]
    SATURDAY: _ClassVar[Weekday]
    SUNDAY: _ClassVar[Weekday]

class CrossDirection(int, metaclass=_enum_type_wrapper.EnumTypeWrapper):
    __slots__ = ()
    CROSS_DIRECTION_UNSPECIFIED: _ClassVar[CrossDirection]
    ABOVE: _ClassVar[CrossDirection]
    BELOW: _ClassVar[CrossDirection]

class EvidenceGrade(int, metaclass=_enum_type_wrapper.EnumTypeWrapper):
    __slots__ = ()
    EVIDENCE_GRADE_UNSPECIFIED: _ClassVar[EvidenceGrade]
    NOT_ENOUGH: _ClassVar[EvidenceGrade]
    LOW: _ClassVar[EvidenceGrade]
    MEDIUM: _ClassVar[EvidenceGrade]
    HIGH: _ClassVar[EvidenceGrade]

class BotRefusalCode(int, metaclass=_enum_type_wrapper.EnumTypeWrapper):
    __slots__ = ()
    REFUSAL_CODE_UNSPECIFIED: _ClassVar[BotRefusalCode]
    NOT_SENT_EXPIRED: _ClassVar[BotRefusalCode]
    NOT_SENT_SERVICE_BUSY: _ClassVar[BotRefusalCode]
    NOT_SENT_BOT_STARTING: _ClassVar[BotRefusalCode]
    NOT_SENT_BOT_NOT_STARTED: _ClassVar[BotRefusalCode]
    NOT_SENT_BOT_RECOVERING: _ClassVar[BotRefusalCode]
    NOT_SENT_BOT_HANDED_OVER: _ClassVar[BotRefusalCode]
    NOT_SENT_LIMITS_NOT_LOADED: _ClassVar[BotRefusalCode]
    NOT_SENT_TRADING_KEY_UNAVAILABLE: _ClassVar[BotRefusalCode]
    NOT_SENT: _ClassVar[BotRefusalCode]
    NOT_PLACED: _ClassVar[BotRefusalCode]
    NOT_PLACED_PLATFORM_RESTARTED: _ClassVar[BotRefusalCode]
    MAX_OPEN_ORDERS: _ClassVar[BotRefusalCode]
    MAX_ORDER_SIZE: _ClassVar[BotRefusalCode]
    BASE_CAP_NEEDS_BASE_SIZE: _ClassVar[BotRefusalCode]
    PRICE_UNKNOWN: _ClassVar[BotRefusalCode]
    INVALID_ORDER: _ClassVar[BotRefusalCode]
    UNREADABLE_REQUEST: _ClassVar[BotRefusalCode]
    EXITS_UNAVAILABLE: _ClassVar[BotRefusalCode]
    UNAVAILABLE: _ClassVar[BotRefusalCode]
    RESTING_CHILD_UNAVAILABLE: _ClassVar[BotRefusalCode]
    POV_UNAVAILABLE: _ClassVar[BotRefusalCode]
    SETTLEMENT_BACKLOG: _ClassVar[BotRefusalCode]
    SETTLEMENT_REFUSED: _ClassVar[BotRefusalCode]
    POSITION_UNKNOWN: _ClassVar[BotRefusalCode]
    BOT_LIMIT_SIZE: _ClassVar[BotRefusalCode]
    BOT_LIMIT_MARKET: _ClassVar[BotRefusalCode]
    BOT_LIMIT_ACCOUNT: _ClassVar[BotRefusalCode]
    BOT_KEY_MISSING: _ClassVar[BotRefusalCode]
    BOT_SIGNING_FAILED: _ClassVar[BotRefusalCode]
    BOT_OCO_NOT_BOUND: _ClassVar[BotRefusalCode]
    BOT_TRIGGER_NOT_BOUND: _ClassVar[BotRefusalCode]
    EXCHANGE_REFUSED: _ClassVar[BotRefusalCode]
    EXCHANGE_REJECTED: _ClassVar[BotRefusalCode]
    AUTH_TEMPORARILY_UNAVAILABLE: _ClassVar[BotRefusalCode]
    AUTH_TIMESTAMP_SKEW: _ClassVar[BotRefusalCode]
    AUTH_MISSING_HEADERS: _ClassVar[BotRefusalCode]
    AUTH_KEY_EXPIRED: _ClassVar[BotRefusalCode]
    AUTH_KEY_DISABLED: _ClassVar[BotRefusalCode]
    AUTH_IP_NOT_ALLOWED: _ClassVar[BotRefusalCode]
    AUTH_RECV_WINDOW_INVALID: _ClassVar[BotRefusalCode]
    AUTH_REPLAY_CAPACITY_EXHAUSTED: _ClassVar[BotRefusalCode]
    AUTH_REFUSED: _ClassVar[BotRefusalCode]
    GATEWAY_RATE_LIMITED: _ClassVar[BotRefusalCode]
    NOT_SENT_NOT_ENABLED: _ClassVar[BotRefusalCode]
    SHARE_BASIS_UNKNOWN: _ClassVar[BotRefusalCode]
    SHARE_TOO_SMALL: _ClassVar[BotRefusalCode]
    QUANTITY_BELOW_STEP: _ClassVar[BotRefusalCode]

class StopMode(int, metaclass=_enum_type_wrapper.EnumTypeWrapper):
    __slots__ = ()
    STOP_UNSPECIFIED: _ClassVar[StopMode]
    KEEP_ORDERS: _ClassVar[StopMode]
    CANCEL_ORDERS: _ClassVar[StopMode]

class BotFundsReturnStatus(int, metaclass=_enum_type_wrapper.EnumTypeWrapper):
    __slots__ = ()
    BOT_FUNDS_RETURN_STATUS_UNSPECIFIED: _ClassVar[BotFundsReturnStatus]
    RETURN_PROCESSING: _ClassVar[BotFundsReturnStatus]
    RETURN_COMPLETED: _ClassVar[BotFundsReturnStatus]
    RETURN_NOTHING_MOVED: _ClassVar[BotFundsReturnStatus]

class BotOrderDecisionState(int, metaclass=_enum_type_wrapper.EnumTypeWrapper):
    __slots__ = ()
    DECISION_STATE_UNSPECIFIED: _ClassVar[BotOrderDecisionState]
    DECISION_FOUND: _ClassVar[BotOrderDecisionState]
    DECISION_PENDING: _ClassVar[BotOrderDecisionState]
    DECISION_UNAVAILABLE: _ClassVar[BotOrderDecisionState]
    DECISION_ARCHIVED: _ClassVar[BotOrderDecisionState]

class StrategyTag(int, metaclass=_enum_type_wrapper.EnumTypeWrapper):
    __slots__ = ()
    TAG_UNSPECIFIED: _ClassVar[StrategyTag]
    TREND: _ClassVar[StrategyTag]
    MEAN_REVERSION: _ClassVar[StrategyTag]
    GRID: _ClassVar[StrategyTag]
    DCA: _ClassVar[StrategyTag]
    MARKET_MAKING: _ClassVar[StrategyTag]
    ARBITRAGE: _ClassVar[StrategyTag]
    SIGNALS: _ClassVar[StrategyTag]

class ReportReason(int, metaclass=_enum_type_wrapper.EnumTypeWrapper):
    __slots__ = ()
    REPORT_REASON_UNSPECIFIED: _ClassVar[ReportReason]
    MISLEADING_RESULTS: _ClassVar[ReportReason]
    HARMFUL_CODE: _ClassVar[ReportReason]
    SPAM: _ClassVar[ReportReason]
    COPIED_WITHOUT_CREDIT: _ClassVar[ReportReason]
    OTHER: _ClassVar[ReportReason]

class FilmPane(int, metaclass=_enum_type_wrapper.EnumTypeWrapper):
    __slots__ = ()
    PANE_UNSPECIFIED: _ClassVar[FilmPane]
    CHART: _ClassVar[FilmPane]
    WATCH: _ClassVar[FilmPane]
    MEASURE: _ClassVar[FilmPane]
    BALANCE: _ClassVar[FilmPane]
ERROR_UNSPECIFIED: ErrorCode
VERSION_NOT_FOUND: ErrorCode
BACKTEST_NOT_FOUND: ErrorCode
PROPOSAL_NOT_FOUND: ErrorCode
BOT_NOT_FOUND: ErrorCode
RUNTIME_VERSION_UNSUPPORTED: ErrorCode
MANIFEST_TOO_LARGE: ErrorCode
SETTINGS_INVALID: ErrorCode
FUNDING_INVALID: ErrorCode
VERSION_INVALID: ErrorCode
SCENARIOS_FAILING: ErrorCode
BACKTEST_MISSING: ErrorCode
MARKET_NOT_ALLOWED: ErrorCode
INSUFFICIENT_FUNDS: ErrorCode
BOT_CAP_REACHED: ErrorCode
WINDOW_HAS_NO_DATA: ErrorCode
NOT_BACKTESTABLE: ErrorCode
SCENARIO_RUN_LIMIT_REACHED: ErrorCode
BACKTEST_LIMIT_REACHED: ErrorCode
INDICATOR_SETTINGS_LIMIT_REACHED: ErrorCode
IDEMPOTENCY_CONFLICT: ErrorCode
SERVICE_UNAVAILABLE: ErrorCode
FUNDING_SUBACCOUNT_NOT_FOUND: ErrorCode
BOT_NOT_RUNNING: ErrorCode
BOT_ALREADY_STOPPING: ErrorCode
STRATEGY_NOT_FOUND: ErrorCode
DRAFT_REVISION_CONFLICT: ErrorCode
STRATEGY_CAP_REACHED: ErrorCode
TEMPLATE_NOT_FOUND: ErrorCode
STRATEGY_IN_USE: ErrorCode
REVISION_NOT_FOUND: ErrorCode
BACKTEST_NOT_DONE: ErrorCode
MFA_ELEVATION_REQUIRED: ErrorCode
PROPOSAL_EXPIRED: ErrorCode
SUBACCOUNT_AUTHORIZATION_REQUIRED: ErrorCode
NOTES_REVISION_CONFLICT: ErrorCode
LISTING_NOT_FOUND: ErrorCode
LISTING_CAP_REACHED: ErrorCode
USERNAME_REQUIRED: ErrorCode
PUBLISH_LIMIT_REACHED: ErrorCode
LISTING_HELD: ErrorCode
CANNOT_REPORT_OWN_LISTING: ErrorCode
REPORT_LIMIT_REACHED: ErrorCode
FUNDING_SOURCE_IS_BOT: ErrorCode
BOT_NOT_STOPPED: ErrorCode
BOT_NOT_PAUSED: ErrorCode
FUNDING_BELOW_SPEND: ErrorCode
FUNDING_CHANGE_IN_PROGRESS: ErrorCode
BOT_FUNDING_CLOSED: ErrorCode
BOT_PAUSE_ID_MISMATCH: ErrorCode
WINDOW_TOO_LONG: ErrorCode
NOT_BACKTESTABLE_REASON_UNSPECIFIED: NotBacktestableReason
REACTS_TO_TRADES_OR_QUOTES: NotBacktestableReason
READS_SOCIAL_SIGNALS: NotBacktestableReason
MIXED_QUOTE_ASSETS: NotBacktestableReason
NO_REFERENCE_CANDLES: NotBacktestableReason
READS_VOLUME: NotBacktestableReason
SIDE_UNSPECIFIED: OrderSide
BUY: OrderSide
SELL: OrderSide
WEEKDAY_UNSPECIFIED: Weekday
MONDAY: Weekday
TUESDAY: Weekday
WEDNESDAY: Weekday
THURSDAY: Weekday
FRIDAY: Weekday
SATURDAY: Weekday
SUNDAY: Weekday
CROSS_DIRECTION_UNSPECIFIED: CrossDirection
ABOVE: CrossDirection
BELOW: CrossDirection
EVIDENCE_GRADE_UNSPECIFIED: EvidenceGrade
NOT_ENOUGH: EvidenceGrade
LOW: EvidenceGrade
MEDIUM: EvidenceGrade
HIGH: EvidenceGrade
REFUSAL_CODE_UNSPECIFIED: BotRefusalCode
NOT_SENT_EXPIRED: BotRefusalCode
NOT_SENT_SERVICE_BUSY: BotRefusalCode
NOT_SENT_BOT_STARTING: BotRefusalCode
NOT_SENT_BOT_NOT_STARTED: BotRefusalCode
NOT_SENT_BOT_RECOVERING: BotRefusalCode
NOT_SENT_BOT_HANDED_OVER: BotRefusalCode
NOT_SENT_LIMITS_NOT_LOADED: BotRefusalCode
NOT_SENT_TRADING_KEY_UNAVAILABLE: BotRefusalCode
NOT_SENT: BotRefusalCode
NOT_PLACED: BotRefusalCode
NOT_PLACED_PLATFORM_RESTARTED: BotRefusalCode
MAX_OPEN_ORDERS: BotRefusalCode
MAX_ORDER_SIZE: BotRefusalCode
BASE_CAP_NEEDS_BASE_SIZE: BotRefusalCode
PRICE_UNKNOWN: BotRefusalCode
INVALID_ORDER: BotRefusalCode
UNREADABLE_REQUEST: BotRefusalCode
EXITS_UNAVAILABLE: BotRefusalCode
UNAVAILABLE: BotRefusalCode
RESTING_CHILD_UNAVAILABLE: BotRefusalCode
POV_UNAVAILABLE: BotRefusalCode
SETTLEMENT_BACKLOG: BotRefusalCode
SETTLEMENT_REFUSED: BotRefusalCode
POSITION_UNKNOWN: BotRefusalCode
BOT_LIMIT_SIZE: BotRefusalCode
BOT_LIMIT_MARKET: BotRefusalCode
BOT_LIMIT_ACCOUNT: BotRefusalCode
BOT_KEY_MISSING: BotRefusalCode
BOT_SIGNING_FAILED: BotRefusalCode
BOT_OCO_NOT_BOUND: BotRefusalCode
BOT_TRIGGER_NOT_BOUND: BotRefusalCode
EXCHANGE_REFUSED: BotRefusalCode
EXCHANGE_REJECTED: BotRefusalCode
AUTH_TEMPORARILY_UNAVAILABLE: BotRefusalCode
AUTH_TIMESTAMP_SKEW: BotRefusalCode
AUTH_MISSING_HEADERS: BotRefusalCode
AUTH_KEY_EXPIRED: BotRefusalCode
AUTH_KEY_DISABLED: BotRefusalCode
AUTH_IP_NOT_ALLOWED: BotRefusalCode
AUTH_RECV_WINDOW_INVALID: BotRefusalCode
AUTH_REPLAY_CAPACITY_EXHAUSTED: BotRefusalCode
AUTH_REFUSED: BotRefusalCode
GATEWAY_RATE_LIMITED: BotRefusalCode
NOT_SENT_NOT_ENABLED: BotRefusalCode
SHARE_BASIS_UNKNOWN: BotRefusalCode
SHARE_TOO_SMALL: BotRefusalCode
QUANTITY_BELOW_STEP: BotRefusalCode
STOP_UNSPECIFIED: StopMode
KEEP_ORDERS: StopMode
CANCEL_ORDERS: StopMode
BOT_FUNDS_RETURN_STATUS_UNSPECIFIED: BotFundsReturnStatus
RETURN_PROCESSING: BotFundsReturnStatus
RETURN_COMPLETED: BotFundsReturnStatus
RETURN_NOTHING_MOVED: BotFundsReturnStatus
DECISION_STATE_UNSPECIFIED: BotOrderDecisionState
DECISION_FOUND: BotOrderDecisionState
DECISION_PENDING: BotOrderDecisionState
DECISION_UNAVAILABLE: BotOrderDecisionState
DECISION_ARCHIVED: BotOrderDecisionState
TAG_UNSPECIFIED: StrategyTag
TREND: StrategyTag
MEAN_REVERSION: StrategyTag
GRID: StrategyTag
DCA: StrategyTag
MARKET_MAKING: StrategyTag
ARBITRAGE: StrategyTag
SIGNALS: StrategyTag
REPORT_REASON_UNSPECIFIED: ReportReason
MISLEADING_RESULTS: ReportReason
HARMFUL_CODE: ReportReason
SPAM: ReportReason
COPIED_WITHOUT_CREDIT: ReportReason
OTHER: ReportReason
PANE_UNSPECIFIED: FilmPane
CHART: FilmPane
WATCH: FilmPane
MEASURE: FilmPane
BALANCE: FilmPane

class BotCapDetail(_message.Message):
    __slots__ = ("vip_tier", "bot_cap", "bots", "next_vip_tier", "next_bot_cap")
    VIP_TIER_FIELD_NUMBER: _ClassVar[int]
    BOT_CAP_FIELD_NUMBER: _ClassVar[int]
    BOTS_FIELD_NUMBER: _ClassVar[int]
    NEXT_VIP_TIER_FIELD_NUMBER: _ClassVar[int]
    NEXT_BOT_CAP_FIELD_NUMBER: _ClassVar[int]
    vip_tier: int
    bot_cap: int
    bots: int
    next_vip_tier: int
    next_bot_cap: int
    def __init__(self, vip_tier: _Optional[int] = ..., bot_cap: _Optional[int] = ..., bots: _Optional[int] = ..., next_vip_tier: _Optional[int] = ..., next_bot_cap: _Optional[int] = ...) -> None: ...

class StrategyCapDetail(_message.Message):
    __slots__ = ("strategy_cap", "strategies")
    STRATEGY_CAP_FIELD_NUMBER: _ClassVar[int]
    STRATEGIES_FIELD_NUMBER: _ClassVar[int]
    strategy_cap: int
    strategies: int
    def __init__(self, strategy_cap: _Optional[int] = ..., strategies: _Optional[int] = ...) -> None: ...

class ListingCapDetail(_message.Message):
    __slots__ = ("listing_cap", "listings")
    LISTING_CAP_FIELD_NUMBER: _ClassVar[int]
    LISTINGS_FIELD_NUMBER: _ClassVar[int]
    listing_cap: int
    listings: int
    def __init__(self, listing_cap: _Optional[int] = ..., listings: _Optional[int] = ...) -> None: ...

class RevisionConflictDetail(_message.Message):
    __slots__ = ("revision", "head_version_id")
    REVISION_FIELD_NUMBER: _ClassVar[int]
    HEAD_VERSION_ID_FIELD_NUMBER: _ClassVar[int]
    revision: int
    head_version_id: str
    def __init__(self, revision: _Optional[int] = ..., head_version_id: _Optional[str] = ...) -> None: ...

class ErrorDetail(_message.Message):
    __slots__ = ("code", "field_path", "retry_after", "bot_cap", "markets", "shortfall", "strategy_cap", "revision_conflict", "not_backtestable_reason", "backtest_limit", "notes_conflict", "listing_cap", "required_funding")
    CODE_FIELD_NUMBER: _ClassVar[int]
    FIELD_PATH_FIELD_NUMBER: _ClassVar[int]
    RETRY_AFTER_FIELD_NUMBER: _ClassVar[int]
    BOT_CAP_FIELD_NUMBER: _ClassVar[int]
    MARKETS_FIELD_NUMBER: _ClassVar[int]
    SHORTFALL_FIELD_NUMBER: _ClassVar[int]
    STRATEGY_CAP_FIELD_NUMBER: _ClassVar[int]
    REVISION_CONFLICT_FIELD_NUMBER: _ClassVar[int]
    NOT_BACKTESTABLE_REASON_FIELD_NUMBER: _ClassVar[int]
    BACKTEST_LIMIT_FIELD_NUMBER: _ClassVar[int]
    NOTES_CONFLICT_FIELD_NUMBER: _ClassVar[int]
    LISTING_CAP_FIELD_NUMBER: _ClassVar[int]
    REQUIRED_FUNDING_FIELD_NUMBER: _ClassVar[int]
    code: ErrorCode
    field_path: str
    retry_after: _timestamp_pb2.Timestamp
    bot_cap: BotCapDetail
    markets: _containers.RepeatedScalarFieldContainer[str]
    shortfall: _containers.RepeatedCompositeFieldContainer[Money]
    strategy_cap: StrategyCapDetail
    revision_conflict: RevisionConflictDetail
    not_backtestable_reason: NotBacktestableReason
    backtest_limit: BacktestLimitDetail
    notes_conflict: NotesConflictDetail
    listing_cap: ListingCapDetail
    required_funding: Money
    def __init__(self, code: _Optional[_Union[ErrorCode, str]] = ..., field_path: _Optional[str] = ..., retry_after: _Optional[_Union[datetime.datetime, _timestamp_pb2.Timestamp, _Mapping]] = ..., bot_cap: _Optional[_Union[BotCapDetail, _Mapping]] = ..., markets: _Optional[_Iterable[str]] = ..., shortfall: _Optional[_Iterable[_Union[Money, _Mapping]]] = ..., strategy_cap: _Optional[_Union[StrategyCapDetail, _Mapping]] = ..., revision_conflict: _Optional[_Union[RevisionConflictDetail, _Mapping]] = ..., not_backtestable_reason: _Optional[_Union[NotBacktestableReason, str]] = ..., backtest_limit: _Optional[_Union[BacktestLimitDetail, _Mapping]] = ..., notes_conflict: _Optional[_Union[NotesConflictDetail, _Mapping]] = ..., listing_cap: _Optional[_Union[ListingCapDetail, _Mapping]] = ..., required_funding: _Optional[_Union[Money, _Mapping]] = ...) -> None: ...

class NotesConflictDetail(_message.Message):
    __slots__ = ("notes_revision",)
    NOTES_REVISION_FIELD_NUMBER: _ClassVar[int]
    notes_revision: int
    def __init__(self, notes_revision: _Optional[int] = ...) -> None: ...

class BacktestLimitDetail(_message.Message):
    __slots__ = ("daily_limit", "daily_used", "active_limit", "active")
    DAILY_LIMIT_FIELD_NUMBER: _ClassVar[int]
    DAILY_USED_FIELD_NUMBER: _ClassVar[int]
    ACTIVE_LIMIT_FIELD_NUMBER: _ClassVar[int]
    ACTIVE_FIELD_NUMBER: _ClassVar[int]
    daily_limit: int
    daily_used: int
    active_limit: int
    active: int
    def __init__(self, daily_limit: _Optional[int] = ..., daily_used: _Optional[int] = ..., active_limit: _Optional[int] = ..., active: _Optional[int] = ...) -> None: ...

class Money(_message.Message):
    __slots__ = ("asset", "amount")
    ASSET_FIELD_NUMBER: _ClassVar[int]
    AMOUNT_FIELD_NUMBER: _ClassVar[int]
    asset: str
    amount: str
    def __init__(self, asset: _Optional[str] = ..., amount: _Optional[str] = ...) -> None: ...

class TimeWindow(_message.Message):
    __slots__ = ("start_time", "end_time")
    START_TIME_FIELD_NUMBER: _ClassVar[int]
    END_TIME_FIELD_NUMBER: _ClassVar[int]
    start_time: _timestamp_pb2.Timestamp
    end_time: _timestamp_pb2.Timestamp
    def __init__(self, start_time: _Optional[_Union[datetime.datetime, _timestamp_pb2.Timestamp, _Mapping]] = ..., end_time: _Optional[_Union[datetime.datetime, _timestamp_pb2.Timestamp, _Mapping]] = ...) -> None: ...

class IndicatorLibrary(_message.Message):
    __slots__ = ("name", "version")
    NAME_FIELD_NUMBER: _ClassVar[int]
    VERSION_FIELD_NUMBER: _ClassVar[int]
    name: str
    version: str
    def __init__(self, name: _Optional[str] = ..., version: _Optional[str] = ...) -> None: ...

class IndicatorParameter(_message.Message):
    __slots__ = ("name", "description", "minimum", "maximum", "default_value", "integer")
    NAME_FIELD_NUMBER: _ClassVar[int]
    DESCRIPTION_FIELD_NUMBER: _ClassVar[int]
    MINIMUM_FIELD_NUMBER: _ClassVar[int]
    MAXIMUM_FIELD_NUMBER: _ClassVar[int]
    DEFAULT_VALUE_FIELD_NUMBER: _ClassVar[int]
    INTEGER_FIELD_NUMBER: _ClassVar[int]
    name: str
    description: str
    minimum: str
    maximum: str
    default_value: str
    integer: bool
    def __init__(self, name: _Optional[str] = ..., description: _Optional[str] = ..., minimum: _Optional[str] = ..., maximum: _Optional[str] = ..., default_value: _Optional[str] = ..., integer: _Optional[bool] = ...) -> None: ...

class Indicator(_message.Message):
    __slots__ = ("name", "description", "parameters", "outputs", "warmup_bars")
    NAME_FIELD_NUMBER: _ClassVar[int]
    DESCRIPTION_FIELD_NUMBER: _ClassVar[int]
    PARAMETERS_FIELD_NUMBER: _ClassVar[int]
    OUTPUTS_FIELD_NUMBER: _ClassVar[int]
    WARMUP_BARS_FIELD_NUMBER: _ClassVar[int]
    name: str
    description: str
    parameters: _containers.RepeatedCompositeFieldContainer[IndicatorParameter]
    outputs: _containers.RepeatedScalarFieldContainer[str]
    warmup_bars: str
    def __init__(self, name: _Optional[str] = ..., description: _Optional[str] = ..., parameters: _Optional[_Iterable[_Union[IndicatorParameter, _Mapping]]] = ..., outputs: _Optional[_Iterable[str]] = ..., warmup_bars: _Optional[str] = ...) -> None: ...

class StrategyLimits(_message.Message):
    __slots__ = ("cpu_ms_per_call", "memory_bytes_per_call", "state_bytes", "code_bytes", "manifest_bytes", "scenario_runs_per_minute")
    CPU_MS_PER_CALL_FIELD_NUMBER: _ClassVar[int]
    MEMORY_BYTES_PER_CALL_FIELD_NUMBER: _ClassVar[int]
    STATE_BYTES_FIELD_NUMBER: _ClassVar[int]
    CODE_BYTES_FIELD_NUMBER: _ClassVar[int]
    MANIFEST_BYTES_FIELD_NUMBER: _ClassVar[int]
    SCENARIO_RUNS_PER_MINUTE_FIELD_NUMBER: _ClassVar[int]
    cpu_ms_per_call: int
    memory_bytes_per_call: int
    state_bytes: int
    code_bytes: int
    manifest_bytes: int
    scenario_runs_per_minute: int
    def __init__(self, cpu_ms_per_call: _Optional[int] = ..., memory_bytes_per_call: _Optional[int] = ..., state_bytes: _Optional[int] = ..., code_bytes: _Optional[int] = ..., manifest_bytes: _Optional[int] = ..., scenario_runs_per_minute: _Optional[int] = ...) -> None: ...

class GetStrategyReferenceRequest(_message.Message):
    __slots__ = ("runtime_version",)
    RUNTIME_VERSION_FIELD_NUMBER: _ClassVar[int]
    runtime_version: str
    def __init__(self, runtime_version: _Optional[str] = ...) -> None: ...

class GetStrategyReferenceResponse(_message.Message):
    __slots__ = ("runtime_version", "indicator_library", "reference", "manifest_schema", "indicators", "limits", "skill_pack", "skill_pack_version", "bot_markets")
    RUNTIME_VERSION_FIELD_NUMBER: _ClassVar[int]
    INDICATOR_LIBRARY_FIELD_NUMBER: _ClassVar[int]
    REFERENCE_FIELD_NUMBER: _ClassVar[int]
    MANIFEST_SCHEMA_FIELD_NUMBER: _ClassVar[int]
    INDICATORS_FIELD_NUMBER: _ClassVar[int]
    LIMITS_FIELD_NUMBER: _ClassVar[int]
    SKILL_PACK_FIELD_NUMBER: _ClassVar[int]
    SKILL_PACK_VERSION_FIELD_NUMBER: _ClassVar[int]
    BOT_MARKETS_FIELD_NUMBER: _ClassVar[int]
    runtime_version: str
    indicator_library: IndicatorLibrary
    reference: str
    manifest_schema: _struct_pb2.Struct
    indicators: _containers.RepeatedCompositeFieldContainer[Indicator]
    limits: StrategyLimits
    skill_pack: _containers.RepeatedCompositeFieldContainer[SkillDocument]
    skill_pack_version: str
    bot_markets: _containers.RepeatedScalarFieldContainer[str]
    def __init__(self, runtime_version: _Optional[str] = ..., indicator_library: _Optional[_Union[IndicatorLibrary, _Mapping]] = ..., reference: _Optional[str] = ..., manifest_schema: _Optional[_Union[_struct_pb2.Struct, _Mapping]] = ..., indicators: _Optional[_Iterable[_Union[Indicator, _Mapping]]] = ..., limits: _Optional[_Union[StrategyLimits, _Mapping]] = ..., skill_pack: _Optional[_Iterable[_Union[SkillDocument, _Mapping]]] = ..., skill_pack_version: _Optional[str] = ..., bot_markets: _Optional[_Iterable[str]] = ...) -> None: ...

class SkillDocument(_message.Message):
    __slots__ = ("name", "markdown")
    NAME_FIELD_NUMBER: _ClassVar[int]
    MARKDOWN_FIELD_NUMBER: _ClassVar[int]
    name: str
    markdown: str
    def __init__(self, name: _Optional[str] = ..., markdown: _Optional[str] = ...) -> None: ...

class StrategyTemplate(_message.Message):
    __slots__ = ("template_id", "name", "description", "manifest", "code", "runtime_version", "money_card", "version_id", "price_history", "rules")
    TEMPLATE_ID_FIELD_NUMBER: _ClassVar[int]
    NAME_FIELD_NUMBER: _ClassVar[int]
    DESCRIPTION_FIELD_NUMBER: _ClassVar[int]
    MANIFEST_FIELD_NUMBER: _ClassVar[int]
    CODE_FIELD_NUMBER: _ClassVar[int]
    RUNTIME_VERSION_FIELD_NUMBER: _ClassVar[int]
    MONEY_CARD_FIELD_NUMBER: _ClassVar[int]
    VERSION_ID_FIELD_NUMBER: _ClassVar[int]
    PRICE_HISTORY_FIELD_NUMBER: _ClassVar[int]
    RULES_FIELD_NUMBER: _ClassVar[int]
    template_id: str
    name: str
    description: str
    manifest: _struct_pb2.Struct
    code: str
    runtime_version: str
    money_card: MoneyCard
    version_id: str
    price_history: PriceHistory
    rules: _containers.RepeatedCompositeFieldContainer[TemplateRule]
    def __init__(self, template_id: _Optional[str] = ..., name: _Optional[str] = ..., description: _Optional[str] = ..., manifest: _Optional[_Union[_struct_pb2.Struct, _Mapping]] = ..., code: _Optional[str] = ..., runtime_version: _Optional[str] = ..., money_card: _Optional[_Union[MoneyCard, _Mapping]] = ..., version_id: _Optional[str] = ..., price_history: _Optional[_Union[PriceHistory, _Mapping]] = ..., rules: _Optional[_Iterable[_Union[TemplateRule, _Mapping]]] = ...) -> None: ...

class TemplateRule(_message.Message):
    __slots__ = ("text",)
    TEXT_FIELD_NUMBER: _ClassVar[int]
    text: str
    def __init__(self, text: _Optional[str] = ...) -> None: ...

class PriceHistory(_message.Message):
    __slots__ = ("series", "ready_at")
    SERIES_FIELD_NUMBER: _ClassVar[int]
    READY_AT_FIELD_NUMBER: _ClassVar[int]
    series: _containers.RepeatedCompositeFieldContainer[SeriesHistory]
    ready_at: _timestamp_pb2.Timestamp
    def __init__(self, series: _Optional[_Iterable[_Union[SeriesHistory, _Mapping]]] = ..., ready_at: _Optional[_Union[datetime.datetime, _timestamp_pb2.Timestamp, _Mapping]] = ...) -> None: ...

class SeriesHistory(_message.Message):
    __slots__ = ("market", "timeframe", "bars_needed", "bars_available", "ready_at")
    MARKET_FIELD_NUMBER: _ClassVar[int]
    TIMEFRAME_FIELD_NUMBER: _ClassVar[int]
    BARS_NEEDED_FIELD_NUMBER: _ClassVar[int]
    BARS_AVAILABLE_FIELD_NUMBER: _ClassVar[int]
    READY_AT_FIELD_NUMBER: _ClassVar[int]
    market: str
    timeframe: _marketdata_pb2.Timeframe
    bars_needed: int
    bars_available: int
    ready_at: _timestamp_pb2.Timestamp
    def __init__(self, market: _Optional[str] = ..., timeframe: _Optional[_Union[_marketdata_pb2.Timeframe, str]] = ..., bars_needed: _Optional[int] = ..., bars_available: _Optional[int] = ..., ready_at: _Optional[_Union[datetime.datetime, _timestamp_pb2.Timestamp, _Mapping]] = ...) -> None: ...

class ListStrategyTemplatesRequest(_message.Message):
    __slots__ = ()
    def __init__(self) -> None: ...

class ListStrategyTemplatesResponse(_message.Message):
    __slots__ = ("templates",)
    TEMPLATES_FIELD_NUMBER: _ClassVar[int]
    templates: _containers.RepeatedCompositeFieldContainer[StrategyTemplate]
    def __init__(self, templates: _Optional[_Iterable[_Union[StrategyTemplate, _Mapping]]] = ...) -> None: ...

class ValidationIssue(_message.Message):
    __slots__ = ("manifest_path", "line", "column", "rule", "message", "hint")
    MANIFEST_PATH_FIELD_NUMBER: _ClassVar[int]
    LINE_FIELD_NUMBER: _ClassVar[int]
    COLUMN_FIELD_NUMBER: _ClassVar[int]
    RULE_FIELD_NUMBER: _ClassVar[int]
    MESSAGE_FIELD_NUMBER: _ClassVar[int]
    HINT_FIELD_NUMBER: _ClassVar[int]
    manifest_path: str
    line: int
    column: int
    rule: str
    message: str
    hint: str
    def __init__(self, manifest_path: _Optional[str] = ..., line: _Optional[int] = ..., column: _Optional[int] = ..., rule: _Optional[str] = ..., message: _Optional[str] = ..., hint: _Optional[str] = ...) -> None: ...

class MoneyCard(_message.Message):
    __slots__ = ("budget", "max_order", "max_open_gtc_orders", "daily_loss_threshold", "markets", "events")
    BUDGET_FIELD_NUMBER: _ClassVar[int]
    MAX_ORDER_FIELD_NUMBER: _ClassVar[int]
    MAX_OPEN_GTC_ORDERS_FIELD_NUMBER: _ClassVar[int]
    DAILY_LOSS_THRESHOLD_FIELD_NUMBER: _ClassVar[int]
    MARKETS_FIELD_NUMBER: _ClassVar[int]
    EVENTS_FIELD_NUMBER: _ClassVar[int]
    budget: Money
    max_order: Money
    max_open_gtc_orders: int
    daily_loss_threshold: Money
    markets: _containers.RepeatedScalarFieldContainer[str]
    events: _containers.RepeatedCompositeFieldContainer[StrategyEvent]
    def __init__(self, budget: _Optional[_Union[Money, _Mapping]] = ..., max_order: _Optional[_Union[Money, _Mapping]] = ..., max_open_gtc_orders: _Optional[int] = ..., daily_loss_threshold: _Optional[_Union[Money, _Mapping]] = ..., markets: _Optional[_Iterable[str]] = ..., events: _Optional[_Iterable[_Union[StrategyEvent, _Mapping]]] = ...) -> None: ...

class StrategyEvent(_message.Message):
    __slots__ = ("schedule", "candles", "price_cross", "trades", "quotes", "handler")
    SCHEDULE_FIELD_NUMBER: _ClassVar[int]
    CANDLES_FIELD_NUMBER: _ClassVar[int]
    PRICE_CROSS_FIELD_NUMBER: _ClassVar[int]
    TRADES_FIELD_NUMBER: _ClassVar[int]
    QUOTES_FIELD_NUMBER: _ClassVar[int]
    HANDLER_FIELD_NUMBER: _ClassVar[int]
    schedule: StrategySchedule
    candles: StrategyCandles
    price_cross: StrategyPriceCross
    trades: StrategyMarketFeed
    quotes: StrategyMarketFeed
    handler: str
    def __init__(self, schedule: _Optional[_Union[StrategySchedule, _Mapping]] = ..., candles: _Optional[_Union[StrategyCandles, _Mapping]] = ..., price_cross: _Optional[_Union[StrategyPriceCross, _Mapping]] = ..., trades: _Optional[_Union[StrategyMarketFeed, _Mapping]] = ..., quotes: _Optional[_Union[StrategyMarketFeed, _Mapping]] = ..., handler: _Optional[str] = ...) -> None: ...

class StrategySchedule(_message.Message):
    __slots__ = ("interval_sec", "weekly")
    INTERVAL_SEC_FIELD_NUMBER: _ClassVar[int]
    WEEKLY_FIELD_NUMBER: _ClassVar[int]
    interval_sec: int
    weekly: StrategyWeeklyTime
    def __init__(self, interval_sec: _Optional[int] = ..., weekly: _Optional[_Union[StrategyWeeklyTime, _Mapping]] = ...) -> None: ...

class StrategyWeeklyTime(_message.Message):
    __slots__ = ("weekday", "minute_of_day")
    WEEKDAY_FIELD_NUMBER: _ClassVar[int]
    MINUTE_OF_DAY_FIELD_NUMBER: _ClassVar[int]
    weekday: Weekday
    minute_of_day: int
    def __init__(self, weekday: _Optional[_Union[Weekday, str]] = ..., minute_of_day: _Optional[int] = ...) -> None: ...

class StrategyCandles(_message.Message):
    __slots__ = ("market", "timeframe")
    MARKET_FIELD_NUMBER: _ClassVar[int]
    TIMEFRAME_FIELD_NUMBER: _ClassVar[int]
    market: str
    timeframe: _marketdata_pb2.Timeframe
    def __init__(self, market: _Optional[str] = ..., timeframe: _Optional[_Union[_marketdata_pb2.Timeframe, str]] = ...) -> None: ...

class StrategyPriceCross(_message.Message):
    __slots__ = ("market", "direction", "level", "key")
    MARKET_FIELD_NUMBER: _ClassVar[int]
    DIRECTION_FIELD_NUMBER: _ClassVar[int]
    LEVEL_FIELD_NUMBER: _ClassVar[int]
    KEY_FIELD_NUMBER: _ClassVar[int]
    market: str
    direction: CrossDirection
    level: str
    key: str
    def __init__(self, market: _Optional[str] = ..., direction: _Optional[_Union[CrossDirection, str]] = ..., level: _Optional[str] = ..., key: _Optional[str] = ...) -> None: ...

class StrategyMarketFeed(_message.Message):
    __slots__ = ("market",)
    MARKET_FIELD_NUMBER: _ClassVar[int]
    market: str
    def __init__(self, market: _Optional[str] = ...) -> None: ...

class SettingField(_message.Message):
    __slots__ = ("name", "description", "kind", "asset", "default_value", "minimum", "maximum", "spend", "options")
    class Spend(int, metaclass=_enum_type_wrapper.EnumTypeWrapper):
        __slots__ = ()
        SPEND_UNSPECIFIED: _ClassVar[SettingField.Spend]
        PER_ORDER: _ClassVar[SettingField.Spend]
        TOTAL: _ClassVar[SettingField.Spend]
    SPEND_UNSPECIFIED: SettingField.Spend
    PER_ORDER: SettingField.Spend
    TOTAL: SettingField.Spend
    NAME_FIELD_NUMBER: _ClassVar[int]
    DESCRIPTION_FIELD_NUMBER: _ClassVar[int]
    KIND_FIELD_NUMBER: _ClassVar[int]
    ASSET_FIELD_NUMBER: _ClassVar[int]
    DEFAULT_VALUE_FIELD_NUMBER: _ClassVar[int]
    MINIMUM_FIELD_NUMBER: _ClassVar[int]
    MAXIMUM_FIELD_NUMBER: _ClassVar[int]
    SPEND_FIELD_NUMBER: _ClassVar[int]
    OPTIONS_FIELD_NUMBER: _ClassVar[int]
    name: str
    description: str
    kind: str
    asset: str
    default_value: str
    minimum: str
    maximum: str
    spend: SettingField.Spend
    options: _containers.RepeatedScalarFieldContainer[str]
    def __init__(self, name: _Optional[str] = ..., description: _Optional[str] = ..., kind: _Optional[str] = ..., asset: _Optional[str] = ..., default_value: _Optional[str] = ..., minimum: _Optional[str] = ..., maximum: _Optional[str] = ..., spend: _Optional[_Union[SettingField.Spend, str]] = ..., options: _Optional[_Iterable[str]] = ...) -> None: ...

class VersionValidation(_message.Message):
    __slots__ = ("version_id", "runtime_version", "valid", "errors", "warnings", "money_card", "settings_form", "flow")
    VERSION_ID_FIELD_NUMBER: _ClassVar[int]
    RUNTIME_VERSION_FIELD_NUMBER: _ClassVar[int]
    VALID_FIELD_NUMBER: _ClassVar[int]
    ERRORS_FIELD_NUMBER: _ClassVar[int]
    WARNINGS_FIELD_NUMBER: _ClassVar[int]
    MONEY_CARD_FIELD_NUMBER: _ClassVar[int]
    SETTINGS_FORM_FIELD_NUMBER: _ClassVar[int]
    FLOW_FIELD_NUMBER: _ClassVar[int]
    version_id: str
    runtime_version: str
    valid: bool
    errors: _containers.RepeatedCompositeFieldContainer[ValidationIssue]
    warnings: _containers.RepeatedCompositeFieldContainer[ValidationIssue]
    money_card: MoneyCard
    settings_form: _containers.RepeatedCompositeFieldContainer[SettingField]
    flow: StrategyFlow
    def __init__(self, version_id: _Optional[str] = ..., runtime_version: _Optional[str] = ..., valid: _Optional[bool] = ..., errors: _Optional[_Iterable[_Union[ValidationIssue, _Mapping]]] = ..., warnings: _Optional[_Iterable[_Union[ValidationIssue, _Mapping]]] = ..., money_card: _Optional[_Union[MoneyCard, _Mapping]] = ..., settings_form: _Optional[_Iterable[_Union[SettingField, _Mapping]]] = ..., flow: _Optional[_Union[StrategyFlow, _Mapping]] = ...) -> None: ...

class RunScenariosRequest(_message.Message):
    __slots__ = ("version_id",)
    VERSION_ID_FIELD_NUMBER: _ClassVar[int]
    version_id: str
    def __init__(self, version_id: _Optional[str] = ...) -> None: ...

class ScenarioResult(_message.Message):
    __slots__ = ("name", "passed", "expected", "actual", "logs", "error")
    NAME_FIELD_NUMBER: _ClassVar[int]
    PASSED_FIELD_NUMBER: _ClassVar[int]
    EXPECTED_FIELD_NUMBER: _ClassVar[int]
    ACTUAL_FIELD_NUMBER: _ClassVar[int]
    LOGS_FIELD_NUMBER: _ClassVar[int]
    ERROR_FIELD_NUMBER: _ClassVar[int]
    name: str
    passed: bool
    expected: _containers.RepeatedCompositeFieldContainer[ScenarioAction]
    actual: _containers.RepeatedCompositeFieldContainer[ScenarioAction]
    logs: _containers.RepeatedScalarFieldContainer[str]
    error: str
    def __init__(self, name: _Optional[str] = ..., passed: _Optional[bool] = ..., expected: _Optional[_Iterable[_Union[ScenarioAction, _Mapping]]] = ..., actual: _Optional[_Iterable[_Union[ScenarioAction, _Mapping]]] = ..., logs: _Optional[_Iterable[str]] = ..., error: _Optional[str] = ...) -> None: ...

class ScenarioAction(_message.Message):
    __slots__ = ("order", "trigger", "oco", "cancel", "watch", "refused")
    ORDER_FIELD_NUMBER: _ClassVar[int]
    TRIGGER_FIELD_NUMBER: _ClassVar[int]
    OCO_FIELD_NUMBER: _ClassVar[int]
    CANCEL_FIELD_NUMBER: _ClassVar[int]
    WATCH_FIELD_NUMBER: _ClassVar[int]
    REFUSED_FIELD_NUMBER: _ClassVar[int]
    order: ScenarioOrder
    trigger: ScenarioTrigger
    oco: ScenarioOco
    cancel: ScenarioCancel
    watch: ScenarioWatch
    refused: ScenarioRefusal
    def __init__(self, order: _Optional[_Union[ScenarioOrder, _Mapping]] = ..., trigger: _Optional[_Union[ScenarioTrigger, _Mapping]] = ..., oco: _Optional[_Union[ScenarioOco, _Mapping]] = ..., cancel: _Optional[_Union[ScenarioCancel, _Mapping]] = ..., watch: _Optional[_Union[ScenarioWatch, _Mapping]] = ..., refused: _Optional[_Union[ScenarioRefusal, _Mapping]] = ...) -> None: ...

class ScenarioOrder(_message.Message):
    __slots__ = ("market", "side", "qty", "quote", "limit", "time_in_force", "post_only", "max_slippage_bps")
    MARKET_FIELD_NUMBER: _ClassVar[int]
    SIDE_FIELD_NUMBER: _ClassVar[int]
    QTY_FIELD_NUMBER: _ClassVar[int]
    QUOTE_FIELD_NUMBER: _ClassVar[int]
    LIMIT_FIELD_NUMBER: _ClassVar[int]
    TIME_IN_FORCE_FIELD_NUMBER: _ClassVar[int]
    POST_ONLY_FIELD_NUMBER: _ClassVar[int]
    MAX_SLIPPAGE_BPS_FIELD_NUMBER: _ClassVar[int]
    market: str
    side: OrderSide
    qty: str
    quote: str
    limit: str
    time_in_force: _orders_pb2.TimeInForce
    post_only: bool
    max_slippage_bps: int
    def __init__(self, market: _Optional[str] = ..., side: _Optional[_Union[OrderSide, str]] = ..., qty: _Optional[str] = ..., quote: _Optional[str] = ..., limit: _Optional[str] = ..., time_in_force: _Optional[_Union[_orders_pb2.TimeInForce, str]] = ..., post_only: _Optional[bool] = ..., max_slippage_bps: _Optional[int] = ...) -> None: ...

class ScenarioTrigger(_message.Message):
    __slots__ = ("market", "type", "side", "qty", "trigger_price", "price_source", "limit", "time_in_force", "post_only", "activation_price", "price_min", "price_max", "max_slippage_bps", "max_slippage_ticks", "distance_bps", "distance_ticks", "duration_ms", "slice_interval_ms", "levels")
    MARKET_FIELD_NUMBER: _ClassVar[int]
    TYPE_FIELD_NUMBER: _ClassVar[int]
    SIDE_FIELD_NUMBER: _ClassVar[int]
    QTY_FIELD_NUMBER: _ClassVar[int]
    TRIGGER_PRICE_FIELD_NUMBER: _ClassVar[int]
    PRICE_SOURCE_FIELD_NUMBER: _ClassVar[int]
    LIMIT_FIELD_NUMBER: _ClassVar[int]
    TIME_IN_FORCE_FIELD_NUMBER: _ClassVar[int]
    POST_ONLY_FIELD_NUMBER: _ClassVar[int]
    ACTIVATION_PRICE_FIELD_NUMBER: _ClassVar[int]
    PRICE_MIN_FIELD_NUMBER: _ClassVar[int]
    PRICE_MAX_FIELD_NUMBER: _ClassVar[int]
    MAX_SLIPPAGE_BPS_FIELD_NUMBER: _ClassVar[int]
    MAX_SLIPPAGE_TICKS_FIELD_NUMBER: _ClassVar[int]
    DISTANCE_BPS_FIELD_NUMBER: _ClassVar[int]
    DISTANCE_TICKS_FIELD_NUMBER: _ClassVar[int]
    DURATION_MS_FIELD_NUMBER: _ClassVar[int]
    SLICE_INTERVAL_MS_FIELD_NUMBER: _ClassVar[int]
    LEVELS_FIELD_NUMBER: _ClassVar[int]
    market: str
    type: _triggers_pb2.TriggerType
    side: OrderSide
    qty: str
    trigger_price: str
    price_source: _orders_pb2.TriggerPriceSource
    limit: str
    time_in_force: _orders_pb2.TimeInForce
    post_only: bool
    activation_price: str
    price_min: str
    price_max: str
    max_slippage_bps: int
    max_slippage_ticks: int
    distance_bps: int
    distance_ticks: int
    duration_ms: int
    slice_interval_ms: int
    levels: int
    def __init__(self, market: _Optional[str] = ..., type: _Optional[_Union[_triggers_pb2.TriggerType, str]] = ..., side: _Optional[_Union[OrderSide, str]] = ..., qty: _Optional[str] = ..., trigger_price: _Optional[str] = ..., price_source: _Optional[_Union[_orders_pb2.TriggerPriceSource, str]] = ..., limit: _Optional[str] = ..., time_in_force: _Optional[_Union[_orders_pb2.TimeInForce, str]] = ..., post_only: _Optional[bool] = ..., activation_price: _Optional[str] = ..., price_min: _Optional[str] = ..., price_max: _Optional[str] = ..., max_slippage_bps: _Optional[int] = ..., max_slippage_ticks: _Optional[int] = ..., distance_bps: _Optional[int] = ..., distance_ticks: _Optional[int] = ..., duration_ms: _Optional[int] = ..., slice_interval_ms: _Optional[int] = ..., levels: _Optional[int] = ...) -> None: ...

class ScenarioOco(_message.Message):
    __slots__ = ("market", "side", "qty", "take_profit", "stop_loss", "take_profit_limit", "stop_loss_limit", "take_profit_price_source", "stop_loss_price_source")
    MARKET_FIELD_NUMBER: _ClassVar[int]
    SIDE_FIELD_NUMBER: _ClassVar[int]
    QTY_FIELD_NUMBER: _ClassVar[int]
    TAKE_PROFIT_FIELD_NUMBER: _ClassVar[int]
    STOP_LOSS_FIELD_NUMBER: _ClassVar[int]
    TAKE_PROFIT_LIMIT_FIELD_NUMBER: _ClassVar[int]
    STOP_LOSS_LIMIT_FIELD_NUMBER: _ClassVar[int]
    TAKE_PROFIT_PRICE_SOURCE_FIELD_NUMBER: _ClassVar[int]
    STOP_LOSS_PRICE_SOURCE_FIELD_NUMBER: _ClassVar[int]
    market: str
    side: OrderSide
    qty: str
    take_profit: str
    stop_loss: str
    take_profit_limit: str
    stop_loss_limit: str
    take_profit_price_source: _orders_pb2.TriggerPriceSource
    stop_loss_price_source: _orders_pb2.TriggerPriceSource
    def __init__(self, market: _Optional[str] = ..., side: _Optional[_Union[OrderSide, str]] = ..., qty: _Optional[str] = ..., take_profit: _Optional[str] = ..., stop_loss: _Optional[str] = ..., take_profit_limit: _Optional[str] = ..., stop_loss_limit: _Optional[str] = ..., take_profit_price_source: _Optional[_Union[_orders_pb2.TriggerPriceSource, str]] = ..., stop_loss_price_source: _Optional[_Union[_orders_pb2.TriggerPriceSource, str]] = ...) -> None: ...

class ScenarioCancel(_message.Message):
    __slots__ = ("ordinal", "client_order_id", "unresolved")
    ORDINAL_FIELD_NUMBER: _ClassVar[int]
    CLIENT_ORDER_ID_FIELD_NUMBER: _ClassVar[int]
    UNRESOLVED_FIELD_NUMBER: _ClassVar[int]
    ordinal: int
    client_order_id: str
    unresolved: bool
    def __init__(self, ordinal: _Optional[int] = ..., client_order_id: _Optional[str] = ..., unresolved: _Optional[bool] = ...) -> None: ...

class ScenarioWatch(_message.Message):
    __slots__ = ("market", "direction", "level")
    MARKET_FIELD_NUMBER: _ClassVar[int]
    DIRECTION_FIELD_NUMBER: _ClassVar[int]
    LEVEL_FIELD_NUMBER: _ClassVar[int]
    market: str
    direction: CrossDirection
    level: str
    def __init__(self, market: _Optional[str] = ..., direction: _Optional[_Union[CrossDirection, str]] = ..., level: _Optional[str] = ...) -> None: ...

class ScenarioRefusal(_message.Message):
    __slots__ = ("order", "trigger", "oco", "modify", "code", "exchange_code")
    ORDER_FIELD_NUMBER: _ClassVar[int]
    TRIGGER_FIELD_NUMBER: _ClassVar[int]
    OCO_FIELD_NUMBER: _ClassVar[int]
    MODIFY_FIELD_NUMBER: _ClassVar[int]
    CODE_FIELD_NUMBER: _ClassVar[int]
    EXCHANGE_CODE_FIELD_NUMBER: _ClassVar[int]
    order: ScenarioOrder
    trigger: ScenarioTrigger
    oco: ScenarioOco
    modify: ScenarioModify
    code: BotRefusalCode
    exchange_code: _orders_pb2.ErrorCode
    def __init__(self, order: _Optional[_Union[ScenarioOrder, _Mapping]] = ..., trigger: _Optional[_Union[ScenarioTrigger, _Mapping]] = ..., oco: _Optional[_Union[ScenarioOco, _Mapping]] = ..., modify: _Optional[_Union[ScenarioModify, _Mapping]] = ..., code: _Optional[_Union[BotRefusalCode, str]] = ..., exchange_code: _Optional[_Union[_orders_pb2.ErrorCode, str]] = ...) -> None: ...

class ScenarioModify(_message.Message):
    __slots__ = ("market",)
    MARKET_FIELD_NUMBER: _ClassVar[int]
    market: str
    def __init__(self, market: _Optional[str] = ...) -> None: ...

class RunScenariosResponse(_message.Message):
    __slots__ = ("version_id", "passed", "failed", "results")
    VERSION_ID_FIELD_NUMBER: _ClassVar[int]
    PASSED_FIELD_NUMBER: _ClassVar[int]
    FAILED_FIELD_NUMBER: _ClassVar[int]
    RESULTS_FIELD_NUMBER: _ClassVar[int]
    version_id: str
    passed: int
    failed: int
    results: _containers.RepeatedCompositeFieldContainer[ScenarioResult]
    def __init__(self, version_id: _Optional[str] = ..., passed: _Optional[int] = ..., failed: _Optional[int] = ..., results: _Optional[_Iterable[_Union[ScenarioResult, _Mapping]]] = ...) -> None: ...

class BacktestMetrics(_message.Message):
    __slots__ = ("return_percent", "max_drawdown_percent", "trades", "win_rate_percent", "fees", "exposure_percent", "sharpe_ratio", "realized_pnl", "max_drawdown_start", "max_drawdown_end", "start_equity", "end_equity")
    RETURN_PERCENT_FIELD_NUMBER: _ClassVar[int]
    MAX_DRAWDOWN_PERCENT_FIELD_NUMBER: _ClassVar[int]
    TRADES_FIELD_NUMBER: _ClassVar[int]
    WIN_RATE_PERCENT_FIELD_NUMBER: _ClassVar[int]
    FEES_FIELD_NUMBER: _ClassVar[int]
    EXPOSURE_PERCENT_FIELD_NUMBER: _ClassVar[int]
    SHARPE_RATIO_FIELD_NUMBER: _ClassVar[int]
    REALIZED_PNL_FIELD_NUMBER: _ClassVar[int]
    MAX_DRAWDOWN_START_FIELD_NUMBER: _ClassVar[int]
    MAX_DRAWDOWN_END_FIELD_NUMBER: _ClassVar[int]
    START_EQUITY_FIELD_NUMBER: _ClassVar[int]
    END_EQUITY_FIELD_NUMBER: _ClassVar[int]
    return_percent: str
    max_drawdown_percent: str
    trades: int
    win_rate_percent: str
    fees: Money
    exposure_percent: str
    sharpe_ratio: str
    realized_pnl: str
    max_drawdown_start: _timestamp_pb2.Timestamp
    max_drawdown_end: _timestamp_pb2.Timestamp
    start_equity: str
    end_equity: str
    def __init__(self, return_percent: _Optional[str] = ..., max_drawdown_percent: _Optional[str] = ..., trades: _Optional[int] = ..., win_rate_percent: _Optional[str] = ..., fees: _Optional[_Union[Money, _Mapping]] = ..., exposure_percent: _Optional[str] = ..., sharpe_ratio: _Optional[str] = ..., realized_pnl: _Optional[str] = ..., max_drawdown_start: _Optional[_Union[datetime.datetime, _timestamp_pb2.Timestamp, _Mapping]] = ..., max_drawdown_end: _Optional[_Union[datetime.datetime, _timestamp_pb2.Timestamp, _Mapping]] = ..., start_equity: _Optional[str] = ..., end_equity: _Optional[str] = ...) -> None: ...

class BacktestScenario(_message.Message):
    __slots__ = ("name", "slippage_bps", "metrics", "held_back_metrics")
    NAME_FIELD_NUMBER: _ClassVar[int]
    SLIPPAGE_BPS_FIELD_NUMBER: _ClassVar[int]
    METRICS_FIELD_NUMBER: _ClassVar[int]
    HELD_BACK_METRICS_FIELD_NUMBER: _ClassVar[int]
    name: str
    slippage_bps: int
    metrics: BacktestMetrics
    held_back_metrics: BacktestMetrics
    def __init__(self, name: _Optional[str] = ..., slippage_bps: _Optional[int] = ..., metrics: _Optional[_Union[BacktestMetrics, _Mapping]] = ..., held_back_metrics: _Optional[_Union[BacktestMetrics, _Mapping]] = ...) -> None: ...

class EquityPoint(_message.Message):
    __slots__ = ("time", "equity", "buy_and_hold_equity")
    TIME_FIELD_NUMBER: _ClassVar[int]
    EQUITY_FIELD_NUMBER: _ClassVar[int]
    BUY_AND_HOLD_EQUITY_FIELD_NUMBER: _ClassVar[int]
    time: _timestamp_pb2.Timestamp
    equity: str
    buy_and_hold_equity: str
    def __init__(self, time: _Optional[_Union[datetime.datetime, _timestamp_pb2.Timestamp, _Mapping]] = ..., equity: _Optional[str] = ..., buy_and_hold_equity: _Optional[str] = ...) -> None: ...

class Baseline(_message.Message):
    __slots__ = ("name", "metrics")
    NAME_FIELD_NUMBER: _ClassVar[int]
    METRICS_FIELD_NUMBER: _ClassVar[int]
    name: str
    metrics: BacktestMetrics
    def __init__(self, name: _Optional[str] = ..., metrics: _Optional[_Union[BacktestMetrics, _Mapping]] = ...) -> None: ...

class BacktestTrade(_message.Message):
    __slots__ = ("time", "market", "side", "price", "quantity", "fee", "reason", "realized_pnl", "trade_index", "after_gap")
    TIME_FIELD_NUMBER: _ClassVar[int]
    MARKET_FIELD_NUMBER: _ClassVar[int]
    SIDE_FIELD_NUMBER: _ClassVar[int]
    PRICE_FIELD_NUMBER: _ClassVar[int]
    QUANTITY_FIELD_NUMBER: _ClassVar[int]
    FEE_FIELD_NUMBER: _ClassVar[int]
    REASON_FIELD_NUMBER: _ClassVar[int]
    REALIZED_PNL_FIELD_NUMBER: _ClassVar[int]
    TRADE_INDEX_FIELD_NUMBER: _ClassVar[int]
    AFTER_GAP_FIELD_NUMBER: _ClassVar[int]
    time: _timestamp_pb2.Timestamp
    market: str
    side: OrderSide
    price: str
    quantity: str
    fee: Money
    reason: str
    realized_pnl: str
    trade_index: int
    after_gap: bool
    def __init__(self, time: _Optional[_Union[datetime.datetime, _timestamp_pb2.Timestamp, _Mapping]] = ..., market: _Optional[str] = ..., side: _Optional[_Union[OrderSide, str]] = ..., price: _Optional[str] = ..., quantity: _Optional[str] = ..., fee: _Optional[_Union[Money, _Mapping]] = ..., reason: _Optional[str] = ..., realized_pnl: _Optional[str] = ..., trade_index: _Optional[int] = ..., after_gap: _Optional[bool] = ...) -> None: ...

class DataGap(_message.Message):
    __slots__ = ("market", "timeframe", "window", "affected")
    MARKET_FIELD_NUMBER: _ClassVar[int]
    TIMEFRAME_FIELD_NUMBER: _ClassVar[int]
    WINDOW_FIELD_NUMBER: _ClassVar[int]
    AFFECTED_FIELD_NUMBER: _ClassVar[int]
    market: str
    timeframe: _marketdata_pb2.Timeframe
    window: TimeWindow
    affected: bool
    def __init__(self, market: _Optional[str] = ..., timeframe: _Optional[_Union[_marketdata_pb2.Timeframe, str]] = ..., window: _Optional[_Union[TimeWindow, _Mapping]] = ..., affected: _Optional[bool] = ...) -> None: ...

class BacktestReport(_message.Message):
    __slots__ = ("fidelity", "period", "held_back_period", "metrics", "held_back_metrics", "baselines", "trades", "data_gaps", "evidence_grade", "held_back_baselines", "scenarios", "equity", "held_back_start", "held_back_seen", "data_gaps_left_out", "failed_calls", "first_failed_call", "window_metrics", "window_baselines", "warnings")
    FIDELITY_FIELD_NUMBER: _ClassVar[int]
    PERIOD_FIELD_NUMBER: _ClassVar[int]
    HELD_BACK_PERIOD_FIELD_NUMBER: _ClassVar[int]
    METRICS_FIELD_NUMBER: _ClassVar[int]
    HELD_BACK_METRICS_FIELD_NUMBER: _ClassVar[int]
    BASELINES_FIELD_NUMBER: _ClassVar[int]
    TRADES_FIELD_NUMBER: _ClassVar[int]
    DATA_GAPS_FIELD_NUMBER: _ClassVar[int]
    EVIDENCE_GRADE_FIELD_NUMBER: _ClassVar[int]
    HELD_BACK_BASELINES_FIELD_NUMBER: _ClassVar[int]
    SCENARIOS_FIELD_NUMBER: _ClassVar[int]
    EQUITY_FIELD_NUMBER: _ClassVar[int]
    HELD_BACK_START_FIELD_NUMBER: _ClassVar[int]
    HELD_BACK_SEEN_FIELD_NUMBER: _ClassVar[int]
    DATA_GAPS_LEFT_OUT_FIELD_NUMBER: _ClassVar[int]
    FAILED_CALLS_FIELD_NUMBER: _ClassVar[int]
    FIRST_FAILED_CALL_FIELD_NUMBER: _ClassVar[int]
    WINDOW_METRICS_FIELD_NUMBER: _ClassVar[int]
    WINDOW_BASELINES_FIELD_NUMBER: _ClassVar[int]
    WARNINGS_FIELD_NUMBER: _ClassVar[int]
    fidelity: str
    period: TimeWindow
    held_back_period: TimeWindow
    metrics: BacktestMetrics
    held_back_metrics: BacktestMetrics
    baselines: _containers.RepeatedCompositeFieldContainer[Baseline]
    trades: _containers.RepeatedCompositeFieldContainer[BacktestTrade]
    data_gaps: _containers.RepeatedCompositeFieldContainer[DataGap]
    evidence_grade: EvidenceGrade
    held_back_baselines: _containers.RepeatedCompositeFieldContainer[Baseline]
    scenarios: _containers.RepeatedCompositeFieldContainer[BacktestScenario]
    equity: _containers.RepeatedCompositeFieldContainer[EquityPoint]
    held_back_start: _timestamp_pb2.Timestamp
    held_back_seen: bool
    data_gaps_left_out: int
    failed_calls: int
    first_failed_call: BotError
    window_metrics: BacktestMetrics
    window_baselines: _containers.RepeatedCompositeFieldContainer[Baseline]
    warnings: _containers.RepeatedCompositeFieldContainer[BacktestWarning]
    def __init__(self, fidelity: _Optional[str] = ..., period: _Optional[_Union[TimeWindow, _Mapping]] = ..., held_back_period: _Optional[_Union[TimeWindow, _Mapping]] = ..., metrics: _Optional[_Union[BacktestMetrics, _Mapping]] = ..., held_back_metrics: _Optional[_Union[BacktestMetrics, _Mapping]] = ..., baselines: _Optional[_Iterable[_Union[Baseline, _Mapping]]] = ..., trades: _Optional[_Iterable[_Union[BacktestTrade, _Mapping]]] = ..., data_gaps: _Optional[_Iterable[_Union[DataGap, _Mapping]]] = ..., evidence_grade: _Optional[_Union[EvidenceGrade, str]] = ..., held_back_baselines: _Optional[_Iterable[_Union[Baseline, _Mapping]]] = ..., scenarios: _Optional[_Iterable[_Union[BacktestScenario, _Mapping]]] = ..., equity: _Optional[_Iterable[_Union[EquityPoint, _Mapping]]] = ..., held_back_start: _Optional[_Union[datetime.datetime, _timestamp_pb2.Timestamp, _Mapping]] = ..., held_back_seen: _Optional[bool] = ..., data_gaps_left_out: _Optional[int] = ..., failed_calls: _Optional[int] = ..., first_failed_call: _Optional[_Union[BotError, _Mapping]] = ..., window_metrics: _Optional[_Union[BacktestMetrics, _Mapping]] = ..., window_baselines: _Optional[_Iterable[_Union[Baseline, _Mapping]]] = ..., warnings: _Optional[_Iterable[_Union[BacktestWarning, _Mapping]]] = ...) -> None: ...

class BacktestWarning(_message.Message):
    __slots__ = ("text", "buy_funds_ran_out")
    TEXT_FIELD_NUMBER: _ClassVar[int]
    BUY_FUNDS_RAN_OUT_FIELD_NUMBER: _ClassVar[int]
    text: str
    buy_funds_ran_out: BuyFundsRanOut
    def __init__(self, text: _Optional[str] = ..., buy_funds_ran_out: _Optional[_Union[BuyFundsRanOut, _Mapping]] = ...) -> None: ...

class BuyFundsRanOut(_message.Message):
    __slots__ = ("asset", "first_unfunded_at", "buys_attempted", "buys_made", "buys_unfunded", "buys_made_before", "spent_before", "starting_balance", "sale_proceeds_before")
    ASSET_FIELD_NUMBER: _ClassVar[int]
    FIRST_UNFUNDED_AT_FIELD_NUMBER: _ClassVar[int]
    BUYS_ATTEMPTED_FIELD_NUMBER: _ClassVar[int]
    BUYS_MADE_FIELD_NUMBER: _ClassVar[int]
    BUYS_UNFUNDED_FIELD_NUMBER: _ClassVar[int]
    BUYS_MADE_BEFORE_FIELD_NUMBER: _ClassVar[int]
    SPENT_BEFORE_FIELD_NUMBER: _ClassVar[int]
    STARTING_BALANCE_FIELD_NUMBER: _ClassVar[int]
    SALE_PROCEEDS_BEFORE_FIELD_NUMBER: _ClassVar[int]
    asset: str
    first_unfunded_at: _timestamp_pb2.Timestamp
    buys_attempted: int
    buys_made: int
    buys_unfunded: int
    buys_made_before: int
    spent_before: Money
    starting_balance: Money
    sale_proceeds_before: Money
    def __init__(self, asset: _Optional[str] = ..., first_unfunded_at: _Optional[_Union[datetime.datetime, _timestamp_pb2.Timestamp, _Mapping]] = ..., buys_attempted: _Optional[int] = ..., buys_made: _Optional[int] = ..., buys_unfunded: _Optional[int] = ..., buys_made_before: _Optional[int] = ..., spent_before: _Optional[_Union[Money, _Mapping]] = ..., starting_balance: _Optional[_Union[Money, _Mapping]] = ..., sale_proceeds_before: _Optional[_Union[Money, _Mapping]] = ...) -> None: ...

class Backtest(_message.Message):
    __slots__ = ("backtest_id", "version_id", "status", "window", "created_at", "finished_at", "report", "failure", "attempts", "not_backtestable_reason", "settings", "initial_balances")
    class Status(int, metaclass=_enum_type_wrapper.EnumTypeWrapper):
        __slots__ = ()
        STATUS_UNSPECIFIED: _ClassVar[Backtest.Status]
        QUEUED: _ClassVar[Backtest.Status]
        RUNNING: _ClassVar[Backtest.Status]
        DONE: _ClassVar[Backtest.Status]
        FAILED: _ClassVar[Backtest.Status]
        NOT_BACKTESTABLE: _ClassVar[Backtest.Status]
    STATUS_UNSPECIFIED: Backtest.Status
    QUEUED: Backtest.Status
    RUNNING: Backtest.Status
    DONE: Backtest.Status
    FAILED: Backtest.Status
    NOT_BACKTESTABLE: Backtest.Status
    BACKTEST_ID_FIELD_NUMBER: _ClassVar[int]
    VERSION_ID_FIELD_NUMBER: _ClassVar[int]
    STATUS_FIELD_NUMBER: _ClassVar[int]
    WINDOW_FIELD_NUMBER: _ClassVar[int]
    CREATED_AT_FIELD_NUMBER: _ClassVar[int]
    FINISHED_AT_FIELD_NUMBER: _ClassVar[int]
    REPORT_FIELD_NUMBER: _ClassVar[int]
    FAILURE_FIELD_NUMBER: _ClassVar[int]
    ATTEMPTS_FIELD_NUMBER: _ClassVar[int]
    NOT_BACKTESTABLE_REASON_FIELD_NUMBER: _ClassVar[int]
    SETTINGS_FIELD_NUMBER: _ClassVar[int]
    INITIAL_BALANCES_FIELD_NUMBER: _ClassVar[int]
    backtest_id: int
    version_id: str
    status: Backtest.Status
    window: TimeWindow
    created_at: _timestamp_pb2.Timestamp
    finished_at: _timestamp_pb2.Timestamp
    report: BacktestReport
    failure: str
    attempts: int
    not_backtestable_reason: NotBacktestableReason
    settings: _containers.RepeatedCompositeFieldContainer[SettingValue]
    initial_balances: _containers.RepeatedCompositeFieldContainer[Money]
    def __init__(self, backtest_id: _Optional[int] = ..., version_id: _Optional[str] = ..., status: _Optional[_Union[Backtest.Status, str]] = ..., window: _Optional[_Union[TimeWindow, _Mapping]] = ..., created_at: _Optional[_Union[datetime.datetime, _timestamp_pb2.Timestamp, _Mapping]] = ..., finished_at: _Optional[_Union[datetime.datetime, _timestamp_pb2.Timestamp, _Mapping]] = ..., report: _Optional[_Union[BacktestReport, _Mapping]] = ..., failure: _Optional[str] = ..., attempts: _Optional[int] = ..., not_backtestable_reason: _Optional[_Union[NotBacktestableReason, str]] = ..., settings: _Optional[_Iterable[_Union[SettingValue, _Mapping]]] = ..., initial_balances: _Optional[_Iterable[_Union[Money, _Mapping]]] = ...) -> None: ...

class StartBacktestRequest(_message.Message):
    __slots__ = ("version_id", "start_time", "end_time", "settings", "initial_balances", "idempotency_key")
    VERSION_ID_FIELD_NUMBER: _ClassVar[int]
    START_TIME_FIELD_NUMBER: _ClassVar[int]
    END_TIME_FIELD_NUMBER: _ClassVar[int]
    SETTINGS_FIELD_NUMBER: _ClassVar[int]
    INITIAL_BALANCES_FIELD_NUMBER: _ClassVar[int]
    IDEMPOTENCY_KEY_FIELD_NUMBER: _ClassVar[int]
    version_id: str
    start_time: _timestamp_pb2.Timestamp
    end_time: _timestamp_pb2.Timestamp
    settings: _containers.RepeatedCompositeFieldContainer[SettingInput]
    initial_balances: _containers.RepeatedCompositeFieldContainer[Money]
    idempotency_key: str
    def __init__(self, version_id: _Optional[str] = ..., start_time: _Optional[_Union[datetime.datetime, _timestamp_pb2.Timestamp, _Mapping]] = ..., end_time: _Optional[_Union[datetime.datetime, _timestamp_pb2.Timestamp, _Mapping]] = ..., settings: _Optional[_Iterable[_Union[SettingInput, _Mapping]]] = ..., initial_balances: _Optional[_Iterable[_Union[Money, _Mapping]]] = ..., idempotency_key: _Optional[str] = ...) -> None: ...

class StartBacktestResponse(_message.Message):
    __slots__ = ("backtest_id", "status", "estimated_seconds")
    BACKTEST_ID_FIELD_NUMBER: _ClassVar[int]
    STATUS_FIELD_NUMBER: _ClassVar[int]
    ESTIMATED_SECONDS_FIELD_NUMBER: _ClassVar[int]
    backtest_id: int
    status: Backtest.Status
    estimated_seconds: int
    def __init__(self, backtest_id: _Optional[int] = ..., status: _Optional[_Union[Backtest.Status, str]] = ..., estimated_seconds: _Optional[int] = ...) -> None: ...

class GetBacktestRequest(_message.Message):
    __slots__ = ("backtest_id",)
    BACKTEST_ID_FIELD_NUMBER: _ClassVar[int]
    backtest_id: int
    def __init__(self, backtest_id: _Optional[int] = ...) -> None: ...

class GetBacktestResponse(_message.Message):
    __slots__ = ("backtest",)
    BACKTEST_FIELD_NUMBER: _ClassVar[int]
    backtest: Backtest
    def __init__(self, backtest: _Optional[_Union[Backtest, _Mapping]] = ...) -> None: ...

class ListBacktestTradesRequest(_message.Message):
    __slots__ = ("backtest_id", "page_token", "limit")
    BACKTEST_ID_FIELD_NUMBER: _ClassVar[int]
    PAGE_TOKEN_FIELD_NUMBER: _ClassVar[int]
    LIMIT_FIELD_NUMBER: _ClassVar[int]
    backtest_id: int
    page_token: str
    limit: int
    def __init__(self, backtest_id: _Optional[int] = ..., page_token: _Optional[str] = ..., limit: _Optional[int] = ...) -> None: ...

class ListBacktestTradesResponse(_message.Message):
    __slots__ = ("trades", "next_page_token")
    TRADES_FIELD_NUMBER: _ClassVar[int]
    NEXT_PAGE_TOKEN_FIELD_NUMBER: _ClassVar[int]
    trades: _containers.RepeatedCompositeFieldContainer[BacktestTrade]
    next_page_token: str
    def __init__(self, trades: _Optional[_Iterable[_Union[BacktestTrade, _Mapping]]] = ..., next_page_token: _Optional[str] = ...) -> None: ...

class ScenarioSummary(_message.Message):
    __slots__ = ("name", "outcome")
    class Outcome(int, metaclass=_enum_type_wrapper.EnumTypeWrapper):
        __slots__ = ()
        OUTCOME_UNSPECIFIED: _ClassVar[ScenarioSummary.Outcome]
        NOT_RUN: _ClassVar[ScenarioSummary.Outcome]
        PASSED: _ClassVar[ScenarioSummary.Outcome]
        FAILED: _ClassVar[ScenarioSummary.Outcome]
    OUTCOME_UNSPECIFIED: ScenarioSummary.Outcome
    NOT_RUN: ScenarioSummary.Outcome
    PASSED: ScenarioSummary.Outcome
    FAILED: ScenarioSummary.Outcome
    NAME_FIELD_NUMBER: _ClassVar[int]
    OUTCOME_FIELD_NUMBER: _ClassVar[int]
    name: str
    outcome: ScenarioSummary.Outcome
    def __init__(self, name: _Optional[str] = ..., outcome: _Optional[_Union[ScenarioSummary.Outcome, str]] = ...) -> None: ...

class BacktestSummary(_message.Message):
    __slots__ = ("backtest_id", "status", "metrics", "held_back_metrics", "attempts", "failed_calls", "first_failed_call")
    BACKTEST_ID_FIELD_NUMBER: _ClassVar[int]
    STATUS_FIELD_NUMBER: _ClassVar[int]
    METRICS_FIELD_NUMBER: _ClassVar[int]
    HELD_BACK_METRICS_FIELD_NUMBER: _ClassVar[int]
    ATTEMPTS_FIELD_NUMBER: _ClassVar[int]
    FAILED_CALLS_FIELD_NUMBER: _ClassVar[int]
    FIRST_FAILED_CALL_FIELD_NUMBER: _ClassVar[int]
    backtest_id: int
    status: Backtest.Status
    metrics: BacktestMetrics
    held_back_metrics: BacktestMetrics
    attempts: int
    failed_calls: int
    first_failed_call: BotError
    def __init__(self, backtest_id: _Optional[int] = ..., status: _Optional[_Union[Backtest.Status, str]] = ..., metrics: _Optional[_Union[BacktestMetrics, _Mapping]] = ..., held_back_metrics: _Optional[_Union[BacktestMetrics, _Mapping]] = ..., attempts: _Optional[int] = ..., failed_calls: _Optional[int] = ..., first_failed_call: _Optional[_Union[BotError, _Mapping]] = ...) -> None: ...

class ExplainStrategyRequest(_message.Message):
    __slots__ = ("version_id", "settings")
    VERSION_ID_FIELD_NUMBER: _ClassVar[int]
    SETTINGS_FIELD_NUMBER: _ClassVar[int]
    version_id: str
    settings: _containers.RepeatedCompositeFieldContainer[SettingInput]
    def __init__(self, version_id: _Optional[str] = ..., settings: _Optional[_Iterable[_Union[SettingInput, _Mapping]]] = ...) -> None: ...

class ExplainStrategyResponse(_message.Message):
    __slots__ = ("version_id", "money_card", "settings", "scenarios", "backtest", "backtest_absent_reason", "warnings", "limitations", "effective_settings", "required_funding", "price_history")
    VERSION_ID_FIELD_NUMBER: _ClassVar[int]
    MONEY_CARD_FIELD_NUMBER: _ClassVar[int]
    SETTINGS_FIELD_NUMBER: _ClassVar[int]
    SCENARIOS_FIELD_NUMBER: _ClassVar[int]
    BACKTEST_FIELD_NUMBER: _ClassVar[int]
    BACKTEST_ABSENT_REASON_FIELD_NUMBER: _ClassVar[int]
    WARNINGS_FIELD_NUMBER: _ClassVar[int]
    LIMITATIONS_FIELD_NUMBER: _ClassVar[int]
    EFFECTIVE_SETTINGS_FIELD_NUMBER: _ClassVar[int]
    REQUIRED_FUNDING_FIELD_NUMBER: _ClassVar[int]
    PRICE_HISTORY_FIELD_NUMBER: _ClassVar[int]
    version_id: str
    money_card: MoneyCard
    settings: _containers.RepeatedCompositeFieldContainer[SettingField]
    scenarios: _containers.RepeatedCompositeFieldContainer[ScenarioSummary]
    backtest: BacktestSummary
    backtest_absent_reason: str
    warnings: _containers.RepeatedScalarFieldContainer[str]
    limitations: _containers.RepeatedScalarFieldContainer[str]
    effective_settings: _containers.RepeatedCompositeFieldContainer[SettingValue]
    required_funding: Money
    price_history: PriceHistory
    def __init__(self, version_id: _Optional[str] = ..., money_card: _Optional[_Union[MoneyCard, _Mapping]] = ..., settings: _Optional[_Iterable[_Union[SettingField, _Mapping]]] = ..., scenarios: _Optional[_Iterable[_Union[ScenarioSummary, _Mapping]]] = ..., backtest: _Optional[_Union[BacktestSummary, _Mapping]] = ..., backtest_absent_reason: _Optional[str] = ..., warnings: _Optional[_Iterable[str]] = ..., limitations: _Optional[_Iterable[str]] = ..., effective_settings: _Optional[_Iterable[_Union[SettingValue, _Mapping]]] = ..., required_funding: _Optional[_Union[Money, _Mapping]] = ..., price_history: _Optional[_Union[PriceHistory, _Mapping]] = ...) -> None: ...

class SettingValue(_message.Message):
    __slots__ = ("name", "value", "description", "kind", "asset")
    NAME_FIELD_NUMBER: _ClassVar[int]
    VALUE_FIELD_NUMBER: _ClassVar[int]
    DESCRIPTION_FIELD_NUMBER: _ClassVar[int]
    KIND_FIELD_NUMBER: _ClassVar[int]
    ASSET_FIELD_NUMBER: _ClassVar[int]
    name: str
    value: str
    description: str
    kind: str
    asset: str
    def __init__(self, name: _Optional[str] = ..., value: _Optional[str] = ..., description: _Optional[str] = ..., kind: _Optional[str] = ..., asset: _Optional[str] = ...) -> None: ...

class SettingInput(_message.Message):
    __slots__ = ("name", "value")
    NAME_FIELD_NUMBER: _ClassVar[int]
    VALUE_FIELD_NUMBER: _ClassVar[int]
    name: str
    value: str
    def __init__(self, name: _Optional[str] = ..., value: _Optional[str] = ...) -> None: ...

class DeployProposalSummary(_message.Message):
    __slots__ = ("version_id", "bot_name", "money_card", "settings", "funding_subaccount_id", "funding", "scenarios_passed", "backtest", "strategy_id", "revision", "not_backtestable_reason", "required_funding", "price_history")
    VERSION_ID_FIELD_NUMBER: _ClassVar[int]
    BOT_NAME_FIELD_NUMBER: _ClassVar[int]
    MONEY_CARD_FIELD_NUMBER: _ClassVar[int]
    SETTINGS_FIELD_NUMBER: _ClassVar[int]
    FUNDING_SUBACCOUNT_ID_FIELD_NUMBER: _ClassVar[int]
    FUNDING_FIELD_NUMBER: _ClassVar[int]
    SCENARIOS_PASSED_FIELD_NUMBER: _ClassVar[int]
    BACKTEST_FIELD_NUMBER: _ClassVar[int]
    STRATEGY_ID_FIELD_NUMBER: _ClassVar[int]
    REVISION_FIELD_NUMBER: _ClassVar[int]
    NOT_BACKTESTABLE_REASON_FIELD_NUMBER: _ClassVar[int]
    REQUIRED_FUNDING_FIELD_NUMBER: _ClassVar[int]
    PRICE_HISTORY_FIELD_NUMBER: _ClassVar[int]
    version_id: str
    bot_name: str
    money_card: MoneyCard
    settings: _containers.RepeatedCompositeFieldContainer[SettingValue]
    funding_subaccount_id: int
    funding: _containers.RepeatedCompositeFieldContainer[Money]
    scenarios_passed: int
    backtest: BacktestSummary
    strategy_id: int
    revision: int
    not_backtestable_reason: NotBacktestableReason
    required_funding: Money
    price_history: PriceHistory
    def __init__(self, version_id: _Optional[str] = ..., bot_name: _Optional[str] = ..., money_card: _Optional[_Union[MoneyCard, _Mapping]] = ..., settings: _Optional[_Iterable[_Union[SettingValue, _Mapping]]] = ..., funding_subaccount_id: _Optional[int] = ..., funding: _Optional[_Iterable[_Union[Money, _Mapping]]] = ..., scenarios_passed: _Optional[int] = ..., backtest: _Optional[_Union[BacktestSummary, _Mapping]] = ..., strategy_id: _Optional[int] = ..., revision: _Optional[int] = ..., not_backtestable_reason: _Optional[_Union[NotBacktestableReason, str]] = ..., required_funding: _Optional[_Union[Money, _Mapping]] = ..., price_history: _Optional[_Union[PriceHistory, _Mapping]] = ...) -> None: ...

class ProposeDeployRequest(_message.Message):
    __slots__ = ("strategy_id", "revision", "bot_name", "settings", "funding", "idempotency_key", "funding_subaccount_id")
    STRATEGY_ID_FIELD_NUMBER: _ClassVar[int]
    REVISION_FIELD_NUMBER: _ClassVar[int]
    BOT_NAME_FIELD_NUMBER: _ClassVar[int]
    SETTINGS_FIELD_NUMBER: _ClassVar[int]
    FUNDING_FIELD_NUMBER: _ClassVar[int]
    IDEMPOTENCY_KEY_FIELD_NUMBER: _ClassVar[int]
    FUNDING_SUBACCOUNT_ID_FIELD_NUMBER: _ClassVar[int]
    strategy_id: int
    revision: int
    bot_name: str
    settings: _containers.RepeatedCompositeFieldContainer[SettingInput]
    funding: _containers.RepeatedCompositeFieldContainer[Money]
    idempotency_key: str
    funding_subaccount_id: int
    def __init__(self, strategy_id: _Optional[int] = ..., revision: _Optional[int] = ..., bot_name: _Optional[str] = ..., settings: _Optional[_Iterable[_Union[SettingInput, _Mapping]]] = ..., funding: _Optional[_Iterable[_Union[Money, _Mapping]]] = ..., idempotency_key: _Optional[str] = ..., funding_subaccount_id: _Optional[int] = ...) -> None: ...

class ProposeDeployResponse(_message.Message):
    __slots__ = ("proposal_id", "deploy_url", "summary", "expires_at")
    PROPOSAL_ID_FIELD_NUMBER: _ClassVar[int]
    DEPLOY_URL_FIELD_NUMBER: _ClassVar[int]
    SUMMARY_FIELD_NUMBER: _ClassVar[int]
    EXPIRES_AT_FIELD_NUMBER: _ClassVar[int]
    proposal_id: int
    deploy_url: str
    summary: DeployProposalSummary
    expires_at: _timestamp_pb2.Timestamp
    def __init__(self, proposal_id: _Optional[int] = ..., deploy_url: _Optional[str] = ..., summary: _Optional[_Union[DeployProposalSummary, _Mapping]] = ..., expires_at: _Optional[_Union[datetime.datetime, _timestamp_pb2.Timestamp, _Mapping]] = ...) -> None: ...

class DeployStatus(_message.Message):
    __slots__ = ("proposal_id", "state", "step", "bot_id", "subaccount_id", "failure", "expires_at", "updated_at", "failed_at", "wait")
    class State(int, metaclass=_enum_type_wrapper.EnumTypeWrapper):
        __slots__ = ()
        STATE_UNSPECIFIED: _ClassVar[DeployStatus.State]
        PROPOSED: _ClassVar[DeployStatus.State]
        VALIDATING: _ClassVar[DeployStatus.State]
        CREATING_SUBACCOUNT: _ClassVar[DeployStatus.State]
        SETTING_ACCESS: _ClassVar[DeployStatus.State]
        FUNDING: _ClassVar[DeployStatus.State]
        DEPLOYING: _ClassVar[DeployStatus.State]
        LIVE: _ClassVar[DeployStatus.State]
        FAILED: _ClassVar[DeployStatus.State]
        EXPIRED: _ClassVar[DeployStatus.State]
    STATE_UNSPECIFIED: DeployStatus.State
    PROPOSED: DeployStatus.State
    VALIDATING: DeployStatus.State
    CREATING_SUBACCOUNT: DeployStatus.State
    SETTING_ACCESS: DeployStatus.State
    FUNDING: DeployStatus.State
    DEPLOYING: DeployStatus.State
    LIVE: DeployStatus.State
    FAILED: DeployStatus.State
    EXPIRED: DeployStatus.State
    PROPOSAL_ID_FIELD_NUMBER: _ClassVar[int]
    STATE_FIELD_NUMBER: _ClassVar[int]
    STEP_FIELD_NUMBER: _ClassVar[int]
    BOT_ID_FIELD_NUMBER: _ClassVar[int]
    SUBACCOUNT_ID_FIELD_NUMBER: _ClassVar[int]
    FAILURE_FIELD_NUMBER: _ClassVar[int]
    EXPIRES_AT_FIELD_NUMBER: _ClassVar[int]
    UPDATED_AT_FIELD_NUMBER: _ClassVar[int]
    FAILED_AT_FIELD_NUMBER: _ClassVar[int]
    WAIT_FIELD_NUMBER: _ClassVar[int]
    proposal_id: int
    state: DeployStatus.State
    step: str
    bot_id: int
    subaccount_id: int
    failure: str
    expires_at: _timestamp_pb2.Timestamp
    updated_at: _timestamp_pb2.Timestamp
    failed_at: DeployStatus.State
    wait: DeployWait
    def __init__(self, proposal_id: _Optional[int] = ..., state: _Optional[_Union[DeployStatus.State, str]] = ..., step: _Optional[str] = ..., bot_id: _Optional[int] = ..., subaccount_id: _Optional[int] = ..., failure: _Optional[str] = ..., expires_at: _Optional[_Union[datetime.datetime, _timestamp_pb2.Timestamp, _Mapping]] = ..., updated_at: _Optional[_Union[datetime.datetime, _timestamp_pb2.Timestamp, _Mapping]] = ..., failed_at: _Optional[_Union[DeployStatus.State, str]] = ..., wait: _Optional[_Union[DeployWait, _Mapping]] = ...) -> None: ...

class DeployWait(_message.Message):
    __slots__ = ("reason", "address")
    class Reason(int, metaclass=_enum_type_wrapper.EnumTypeWrapper):
        __slots__ = ()
        REASON_UNSPECIFIED: _ClassVar[DeployWait.Reason]
        WHITELIST_REQUIRED: _ClassVar[DeployWait.Reason]
    REASON_UNSPECIFIED: DeployWait.Reason
    WHITELIST_REQUIRED: DeployWait.Reason
    REASON_FIELD_NUMBER: _ClassVar[int]
    ADDRESS_FIELD_NUMBER: _ClassVar[int]
    reason: DeployWait.Reason
    address: str
    def __init__(self, reason: _Optional[_Union[DeployWait.Reason, str]] = ..., address: _Optional[str] = ...) -> None: ...

class GetDeployStatusRequest(_message.Message):
    __slots__ = ("proposal_id",)
    PROPOSAL_ID_FIELD_NUMBER: _ClassVar[int]
    proposal_id: int
    def __init__(self, proposal_id: _Optional[int] = ...) -> None: ...

class GetDeployStatusResponse(_message.Message):
    __slots__ = ("status",)
    STATUS_FIELD_NUMBER: _ClassVar[int]
    status: DeployStatus
    def __init__(self, status: _Optional[_Union[DeployStatus, _Mapping]] = ...) -> None: ...

class SubaccountAuthorization(_message.Message):
    __slots__ = ("smart_account_address", "message", "signature")
    SMART_ACCOUNT_ADDRESS_FIELD_NUMBER: _ClassVar[int]
    MESSAGE_FIELD_NUMBER: _ClassVar[int]
    SIGNATURE_FIELD_NUMBER: _ClassVar[int]
    smart_account_address: str
    message: str
    signature: str
    def __init__(self, smart_account_address: _Optional[str] = ..., message: _Optional[str] = ..., signature: _Optional[str] = ...) -> None: ...

class DeployBotRequest(_message.Message):
    __slots__ = ("proposal_id", "subaccount_authorization")
    PROPOSAL_ID_FIELD_NUMBER: _ClassVar[int]
    SUBACCOUNT_AUTHORIZATION_FIELD_NUMBER: _ClassVar[int]
    proposal_id: int
    subaccount_authorization: SubaccountAuthorization
    def __init__(self, proposal_id: _Optional[int] = ..., subaccount_authorization: _Optional[_Union[SubaccountAuthorization, _Mapping]] = ...) -> None: ...

class DeployBotResponse(_message.Message):
    __slots__ = ("status",)
    STATUS_FIELD_NUMBER: _ClassVar[int]
    status: DeployStatus
    def __init__(self, status: _Optional[_Union[DeployStatus, _Mapping]] = ...) -> None: ...

class GetDeployProposalRequest(_message.Message):
    __slots__ = ("proposal_id",)
    PROPOSAL_ID_FIELD_NUMBER: _ClassVar[int]
    proposal_id: int
    def __init__(self, proposal_id: _Optional[int] = ...) -> None: ...

class GetDeployProposalResponse(_message.Message):
    __slots__ = ("proposal_id", "summary", "status", "created_at", "funding_subaccount_label")
    PROPOSAL_ID_FIELD_NUMBER: _ClassVar[int]
    SUMMARY_FIELD_NUMBER: _ClassVar[int]
    STATUS_FIELD_NUMBER: _ClassVar[int]
    CREATED_AT_FIELD_NUMBER: _ClassVar[int]
    FUNDING_SUBACCOUNT_LABEL_FIELD_NUMBER: _ClassVar[int]
    proposal_id: int
    summary: DeployProposalSummary
    status: DeployStatus
    created_at: _timestamp_pb2.Timestamp
    funding_subaccount_label: str
    def __init__(self, proposal_id: _Optional[int] = ..., summary: _Optional[_Union[DeployProposalSummary, _Mapping]] = ..., status: _Optional[_Union[DeployStatus, _Mapping]] = ..., created_at: _Optional[_Union[datetime.datetime, _timestamp_pb2.Timestamp, _Mapping]] = ..., funding_subaccount_label: _Optional[str] = ...) -> None: ...

class Bot(_message.Message):
    __slots__ = ("bot_id", "name", "subaccount_id", "status", "status_reason", "version_id", "last_decision_at", "created_at", "quote_asset", "markets", "funding", "uptime_ratio", "running_since", "pause_reason", "activity", "strategy_id", "revision", "pause_id", "attention", "call_failures")
    class Status(int, metaclass=_enum_type_wrapper.EnumTypeWrapper):
        __slots__ = ()
        STATUS_UNSPECIFIED: _ClassVar[Bot.Status]
        DEPLOYING: _ClassVar[Bot.Status]
        RUNNING: _ClassVar[Bot.Status]
        STOPPING: _ClassVar[Bot.Status]
        STOPPED: _ClassVar[Bot.Status]
        PAUSED: _ClassVar[Bot.Status]
    STATUS_UNSPECIFIED: Bot.Status
    DEPLOYING: Bot.Status
    RUNNING: Bot.Status
    STOPPING: Bot.Status
    STOPPED: Bot.Status
    PAUSED: Bot.Status
    class PauseReason(int, metaclass=_enum_type_wrapper.EnumTypeWrapper):
        __slots__ = ()
        PAUSE_REASON_UNSPECIFIED: _ClassVar[Bot.PauseReason]
        BOT_DECIDED: _ClassVar[Bot.PauseReason]
        ENVIRONMENT_RESET: _ClassVar[Bot.PauseReason]
        UNRECORDED_ORDER: _ClassVar[Bot.PauseReason]
        UNCONFIRMED_TRIGGER: _ClassVar[Bot.PauseReason]
        REPLACED_ORDER_UNTRACKED: _ClassVar[Bot.PauseReason]
        ORDER_UPDATE_UNREADABLE: _ClassVar[Bot.PauseReason]
        START_FAILED: _ClassVar[Bot.PauseReason]
        MISSING_EXIT_ORDER: _ClassVar[Bot.PauseReason]
    PAUSE_REASON_UNSPECIFIED: Bot.PauseReason
    BOT_DECIDED: Bot.PauseReason
    ENVIRONMENT_RESET: Bot.PauseReason
    UNRECORDED_ORDER: Bot.PauseReason
    UNCONFIRMED_TRIGGER: Bot.PauseReason
    REPLACED_ORDER_UNTRACKED: Bot.PauseReason
    ORDER_UPDATE_UNREADABLE: Bot.PauseReason
    START_FAILED: Bot.PauseReason
    MISSING_EXIT_ORDER: Bot.PauseReason
    BOT_ID_FIELD_NUMBER: _ClassVar[int]
    NAME_FIELD_NUMBER: _ClassVar[int]
    SUBACCOUNT_ID_FIELD_NUMBER: _ClassVar[int]
    STATUS_FIELD_NUMBER: _ClassVar[int]
    STATUS_REASON_FIELD_NUMBER: _ClassVar[int]
    VERSION_ID_FIELD_NUMBER: _ClassVar[int]
    LAST_DECISION_AT_FIELD_NUMBER: _ClassVar[int]
    CREATED_AT_FIELD_NUMBER: _ClassVar[int]
    QUOTE_ASSET_FIELD_NUMBER: _ClassVar[int]
    MARKETS_FIELD_NUMBER: _ClassVar[int]
    FUNDING_FIELD_NUMBER: _ClassVar[int]
    UPTIME_RATIO_FIELD_NUMBER: _ClassVar[int]
    RUNNING_SINCE_FIELD_NUMBER: _ClassVar[int]
    PAUSE_REASON_FIELD_NUMBER: _ClassVar[int]
    ACTIVITY_FIELD_NUMBER: _ClassVar[int]
    STRATEGY_ID_FIELD_NUMBER: _ClassVar[int]
    REVISION_FIELD_NUMBER: _ClassVar[int]
    PAUSE_ID_FIELD_NUMBER: _ClassVar[int]
    ATTENTION_FIELD_NUMBER: _ClassVar[int]
    CALL_FAILURES_FIELD_NUMBER: _ClassVar[int]
    bot_id: int
    name: str
    subaccount_id: int
    status: Bot.Status
    status_reason: str
    version_id: str
    last_decision_at: _timestamp_pb2.Timestamp
    created_at: _timestamp_pb2.Timestamp
    quote_asset: str
    markets: _containers.RepeatedScalarFieldContainer[str]
    funding: BotFunding
    uptime_ratio: str
    running_since: _timestamp_pb2.Timestamp
    pause_reason: Bot.PauseReason
    activity: _containers.RepeatedCompositeFieldContainer[BotActivityHour]
    strategy_id: int
    revision: int
    pause_id: str
    attention: BotAttention
    call_failures: BotCallFailures
    def __init__(self, bot_id: _Optional[int] = ..., name: _Optional[str] = ..., subaccount_id: _Optional[int] = ..., status: _Optional[_Union[Bot.Status, str]] = ..., status_reason: _Optional[str] = ..., version_id: _Optional[str] = ..., last_decision_at: _Optional[_Union[datetime.datetime, _timestamp_pb2.Timestamp, _Mapping]] = ..., created_at: _Optional[_Union[datetime.datetime, _timestamp_pb2.Timestamp, _Mapping]] = ..., quote_asset: _Optional[str] = ..., markets: _Optional[_Iterable[str]] = ..., funding: _Optional[_Union[BotFunding, _Mapping]] = ..., uptime_ratio: _Optional[str] = ..., running_since: _Optional[_Union[datetime.datetime, _timestamp_pb2.Timestamp, _Mapping]] = ..., pause_reason: _Optional[_Union[Bot.PauseReason, str]] = ..., activity: _Optional[_Iterable[_Union[BotActivityHour, _Mapping]]] = ..., strategy_id: _Optional[int] = ..., revision: _Optional[int] = ..., pause_id: _Optional[str] = ..., attention: _Optional[_Union[BotAttention, _Mapping]] = ..., call_failures: _Optional[_Union[BotCallFailures, _Mapping]] = ...) -> None: ...

class BotCallFailures(_message.Message):
    __slots__ = ("failed_calls", "since", "first", "latest", "failing_handlers")
    FAILED_CALLS_FIELD_NUMBER: _ClassVar[int]
    SINCE_FIELD_NUMBER: _ClassVar[int]
    FIRST_FIELD_NUMBER: _ClassVar[int]
    LATEST_FIELD_NUMBER: _ClassVar[int]
    FAILING_HANDLERS_FIELD_NUMBER: _ClassVar[int]
    failed_calls: int
    since: _timestamp_pb2.Timestamp
    first: BotError
    latest: BotError
    failing_handlers: _containers.RepeatedScalarFieldContainer[str]
    def __init__(self, failed_calls: _Optional[int] = ..., since: _Optional[_Union[datetime.datetime, _timestamp_pb2.Timestamp, _Mapping]] = ..., first: _Optional[_Union[BotError, _Mapping]] = ..., latest: _Optional[_Union[BotError, _Mapping]] = ..., failing_handlers: _Optional[_Iterable[str]] = ...) -> None: ...

class BotAttention(_message.Message):
    __slots__ = ("latest", "refused_orders", "since")
    LATEST_FIELD_NUMBER: _ClassVar[int]
    REFUSED_ORDERS_FIELD_NUMBER: _ClassVar[int]
    SINCE_FIELD_NUMBER: _ClassVar[int]
    latest: BotRefusal
    refused_orders: int
    since: _timestamp_pb2.Timestamp
    def __init__(self, latest: _Optional[_Union[BotRefusal, _Mapping]] = ..., refused_orders: _Optional[int] = ..., since: _Optional[_Union[datetime.datetime, _timestamp_pb2.Timestamp, _Mapping]] = ...) -> None: ...

class BotRefusal(_message.Message):
    __slots__ = ("code", "exchange_code", "message", "market", "client_order_id", "at")
    CODE_FIELD_NUMBER: _ClassVar[int]
    EXCHANGE_CODE_FIELD_NUMBER: _ClassVar[int]
    MESSAGE_FIELD_NUMBER: _ClassVar[int]
    MARKET_FIELD_NUMBER: _ClassVar[int]
    CLIENT_ORDER_ID_FIELD_NUMBER: _ClassVar[int]
    AT_FIELD_NUMBER: _ClassVar[int]
    code: BotRefusalCode
    exchange_code: _orders_pb2.ErrorCode
    message: str
    market: str
    client_order_id: str
    at: _timestamp_pb2.Timestamp
    def __init__(self, code: _Optional[_Union[BotRefusalCode, str]] = ..., exchange_code: _Optional[_Union[_orders_pb2.ErrorCode, str]] = ..., message: _Optional[str] = ..., market: _Optional[str] = ..., client_order_id: _Optional[str] = ..., at: _Optional[_Union[datetime.datetime, _timestamp_pb2.Timestamp, _Mapping]] = ...) -> None: ...

class BotActivityHour(_message.Message):
    __slots__ = ("start", "decisions", "fills", "expired", "acted", "failed", "idle")
    START_FIELD_NUMBER: _ClassVar[int]
    DECISIONS_FIELD_NUMBER: _ClassVar[int]
    FILLS_FIELD_NUMBER: _ClassVar[int]
    EXPIRED_FIELD_NUMBER: _ClassVar[int]
    ACTED_FIELD_NUMBER: _ClassVar[int]
    FAILED_FIELD_NUMBER: _ClassVar[int]
    IDLE_FIELD_NUMBER: _ClassVar[int]
    start: _timestamp_pb2.Timestamp
    decisions: int
    fills: int
    expired: int
    acted: int
    failed: int
    idle: int
    def __init__(self, start: _Optional[_Union[datetime.datetime, _timestamp_pb2.Timestamp, _Mapping]] = ..., decisions: _Optional[int] = ..., fills: _Optional[int] = ..., expired: _Optional[int] = ..., acted: _Optional[int] = ..., failed: _Optional[int] = ..., idle: _Optional[int] = ...) -> None: ...

class BotFunding(_message.Message):
    __slots__ = ("subaccount_id", "subaccount_label", "initial_funding", "added")
    SUBACCOUNT_ID_FIELD_NUMBER: _ClassVar[int]
    SUBACCOUNT_LABEL_FIELD_NUMBER: _ClassVar[int]
    INITIAL_FUNDING_FIELD_NUMBER: _ClassVar[int]
    ADDED_FIELD_NUMBER: _ClassVar[int]
    subaccount_id: int
    subaccount_label: str
    initial_funding: _containers.RepeatedCompositeFieldContainer[Money]
    added: _containers.RepeatedCompositeFieldContainer[Money]
    def __init__(self, subaccount_id: _Optional[int] = ..., subaccount_label: _Optional[str] = ..., initial_funding: _Optional[_Iterable[_Union[Money, _Mapping]]] = ..., added: _Optional[_Iterable[_Union[Money, _Mapping]]] = ...) -> None: ...

class BotStatusCount(_message.Message):
    __slots__ = ("status", "count")
    STATUS_FIELD_NUMBER: _ClassVar[int]
    COUNT_FIELD_NUMBER: _ClassVar[int]
    status: Bot.Status
    count: int
    def __init__(self, status: _Optional[_Union[Bot.Status, str]] = ..., count: _Optional[int] = ...) -> None: ...

class ListBotsRequest(_message.Message):
    __slots__ = ("limit", "page_token")
    LIMIT_FIELD_NUMBER: _ClassVar[int]
    PAGE_TOKEN_FIELD_NUMBER: _ClassVar[int]
    limit: int
    page_token: str
    def __init__(self, limit: _Optional[int] = ..., page_token: _Optional[str] = ...) -> None: ...

class ListBotsResponse(_message.Message):
    __slots__ = ("bots", "next_page_token", "status_counts")
    BOTS_FIELD_NUMBER: _ClassVar[int]
    NEXT_PAGE_TOKEN_FIELD_NUMBER: _ClassVar[int]
    STATUS_COUNTS_FIELD_NUMBER: _ClassVar[int]
    bots: _containers.RepeatedCompositeFieldContainer[Bot]
    next_page_token: str
    status_counts: _containers.RepeatedCompositeFieldContainer[BotStatusCount]
    def __init__(self, bots: _Optional[_Iterable[_Union[Bot, _Mapping]]] = ..., next_page_token: _Optional[str] = ..., status_counts: _Optional[_Iterable[_Union[BotStatusCount, _Mapping]]] = ...) -> None: ...

class BotDecision(_message.Message):
    __slots__ = ("decided_at", "event", "actions", "logs", "call_seq", "error", "pause_message")
    DECIDED_AT_FIELD_NUMBER: _ClassVar[int]
    EVENT_FIELD_NUMBER: _ClassVar[int]
    ACTIONS_FIELD_NUMBER: _ClassVar[int]
    LOGS_FIELD_NUMBER: _ClassVar[int]
    CALL_SEQ_FIELD_NUMBER: _ClassVar[int]
    ERROR_FIELD_NUMBER: _ClassVar[int]
    PAUSE_MESSAGE_FIELD_NUMBER: _ClassVar[int]
    decided_at: _timestamp_pb2.Timestamp
    event: str
    actions: _containers.RepeatedCompositeFieldContainer[BotAction]
    logs: _containers.RepeatedScalarFieldContainer[str]
    call_seq: int
    error: str
    pause_message: str
    def __init__(self, decided_at: _Optional[_Union[datetime.datetime, _timestamp_pb2.Timestamp, _Mapping]] = ..., event: _Optional[str] = ..., actions: _Optional[_Iterable[_Union[BotAction, _Mapping]]] = ..., logs: _Optional[_Iterable[str]] = ..., call_seq: _Optional[int] = ..., error: _Optional[str] = ..., pause_message: _Optional[str] = ...) -> None: ...

class BotAction(_message.Message):
    __slots__ = ("order", "trigger", "oco", "cancel", "refused")
    ORDER_FIELD_NUMBER: _ClassVar[int]
    TRIGGER_FIELD_NUMBER: _ClassVar[int]
    OCO_FIELD_NUMBER: _ClassVar[int]
    CANCEL_FIELD_NUMBER: _ClassVar[int]
    REFUSED_FIELD_NUMBER: _ClassVar[int]
    order: BotOrderAction
    trigger: BotTriggerAction
    oco: BotOcoAction
    cancel: BotCancelAction
    refused: BotRefusedAction
    def __init__(self, order: _Optional[_Union[BotOrderAction, _Mapping]] = ..., trigger: _Optional[_Union[BotTriggerAction, _Mapping]] = ..., oco: _Optional[_Union[BotOcoAction, _Mapping]] = ..., cancel: _Optional[_Union[BotCancelAction, _Mapping]] = ..., refused: _Optional[_Union[BotRefusedAction, _Mapping]] = ...) -> None: ...

class BotActionMarket(_message.Message):
    __slots__ = ("symbol_id", "name", "unscaled", "base_scale", "quote_scale", "price_scale")
    SYMBOL_ID_FIELD_NUMBER: _ClassVar[int]
    NAME_FIELD_NUMBER: _ClassVar[int]
    UNSCALED_FIELD_NUMBER: _ClassVar[int]
    BASE_SCALE_FIELD_NUMBER: _ClassVar[int]
    QUOTE_SCALE_FIELD_NUMBER: _ClassVar[int]
    PRICE_SCALE_FIELD_NUMBER: _ClassVar[int]
    symbol_id: int
    name: str
    unscaled: bool
    base_scale: int
    quote_scale: int
    price_scale: int
    def __init__(self, symbol_id: _Optional[int] = ..., name: _Optional[str] = ..., unscaled: _Optional[bool] = ..., base_scale: _Optional[int] = ..., quote_scale: _Optional[int] = ..., price_scale: _Optional[int] = ...) -> None: ...

class BotOrderAction(_message.Message):
    __slots__ = ("intent", "market", "reason")
    INTENT_FIELD_NUMBER: _ClassVar[int]
    MARKET_FIELD_NUMBER: _ClassVar[int]
    REASON_FIELD_NUMBER: _ClassVar[int]
    intent: _orders_pb2.OrderIntent
    market: BotActionMarket
    reason: str
    def __init__(self, intent: _Optional[_Union[_orders_pb2.OrderIntent, _Mapping]] = ..., market: _Optional[_Union[BotActionMarket, _Mapping]] = ..., reason: _Optional[str] = ...) -> None: ...

class BotTriggerAction(_message.Message):
    __slots__ = ("intent", "market", "reason")
    INTENT_FIELD_NUMBER: _ClassVar[int]
    MARKET_FIELD_NUMBER: _ClassVar[int]
    REASON_FIELD_NUMBER: _ClassVar[int]
    intent: _triggers_pb2.TriggerIntent
    market: BotActionMarket
    reason: str
    def __init__(self, intent: _Optional[_Union[_triggers_pb2.TriggerIntent, _Mapping]] = ..., market: _Optional[_Union[BotActionMarket, _Mapping]] = ..., reason: _Optional[str] = ...) -> None: ...

class BotOcoAction(_message.Message):
    __slots__ = ("intent", "market", "reason")
    INTENT_FIELD_NUMBER: _ClassVar[int]
    MARKET_FIELD_NUMBER: _ClassVar[int]
    REASON_FIELD_NUMBER: _ClassVar[int]
    intent: _triggers_pb2.OcoIntent
    market: BotActionMarket
    reason: str
    def __init__(self, intent: _Optional[_Union[_triggers_pb2.OcoIntent, _Mapping]] = ..., market: _Optional[_Union[BotActionMarket, _Mapping]] = ..., reason: _Optional[str] = ...) -> None: ...

class BotCancelAction(_message.Message):
    __slots__ = ("client_order_id", "order_id", "trigger_id", "order_list_id")
    CLIENT_ORDER_ID_FIELD_NUMBER: _ClassVar[int]
    ORDER_ID_FIELD_NUMBER: _ClassVar[int]
    TRIGGER_ID_FIELD_NUMBER: _ClassVar[int]
    ORDER_LIST_ID_FIELD_NUMBER: _ClassVar[int]
    client_order_id: str
    order_id: int
    trigger_id: int
    order_list_id: int
    def __init__(self, client_order_id: _Optional[str] = ..., order_id: _Optional[int] = ..., trigger_id: _Optional[int] = ..., order_list_id: _Optional[int] = ...) -> None: ...

class BotRefusedAction(_message.Message):
    __slots__ = ("market", "client_order_id", "reason", "code", "exchange_code")
    MARKET_FIELD_NUMBER: _ClassVar[int]
    CLIENT_ORDER_ID_FIELD_NUMBER: _ClassVar[int]
    REASON_FIELD_NUMBER: _ClassVar[int]
    CODE_FIELD_NUMBER: _ClassVar[int]
    EXCHANGE_CODE_FIELD_NUMBER: _ClassVar[int]
    market: BotActionMarket
    client_order_id: str
    reason: str
    code: BotRefusalCode
    exchange_code: _orders_pb2.ErrorCode
    def __init__(self, market: _Optional[_Union[BotActionMarket, _Mapping]] = ..., client_order_id: _Optional[str] = ..., reason: _Optional[str] = ..., code: _Optional[_Union[BotRefusalCode, str]] = ..., exchange_code: _Optional[_Union[_orders_pb2.ErrorCode, str]] = ...) -> None: ...

class BotError(_message.Message):
    __slots__ = ("time", "event", "message", "call_seq")
    TIME_FIELD_NUMBER: _ClassVar[int]
    EVENT_FIELD_NUMBER: _ClassVar[int]
    MESSAGE_FIELD_NUMBER: _ClassVar[int]
    CALL_SEQ_FIELD_NUMBER: _ClassVar[int]
    time: _timestamp_pb2.Timestamp
    event: str
    message: str
    call_seq: int
    def __init__(self, time: _Optional[_Union[datetime.datetime, _timestamp_pb2.Timestamp, _Mapping]] = ..., event: _Optional[str] = ..., message: _Optional[str] = ..., call_seq: _Optional[int] = ...) -> None: ...

class GetBotRequest(_message.Message):
    __slots__ = ("bot_id",)
    BOT_ID_FIELD_NUMBER: _ClassVar[int]
    bot_id: int
    def __init__(self, bot_id: _Optional[int] = ...) -> None: ...

class StopBotRequest(_message.Message):
    __slots__ = ("bot_id", "mode", "idempotency_key")
    BOT_ID_FIELD_NUMBER: _ClassVar[int]
    MODE_FIELD_NUMBER: _ClassVar[int]
    IDEMPOTENCY_KEY_FIELD_NUMBER: _ClassVar[int]
    bot_id: int
    mode: StopMode
    idempotency_key: str
    def __init__(self, bot_id: _Optional[int] = ..., mode: _Optional[_Union[StopMode, str]] = ..., idempotency_key: _Optional[str] = ...) -> None: ...

class StopBotResponse(_message.Message):
    __slots__ = ("bot", "mode")
    BOT_FIELD_NUMBER: _ClassVar[int]
    MODE_FIELD_NUMBER: _ClassVar[int]
    bot: Bot
    mode: StopMode
    def __init__(self, bot: _Optional[_Union[Bot, _Mapping]] = ..., mode: _Optional[_Union[StopMode, str]] = ...) -> None: ...

class ResumeBotRequest(_message.Message):
    __slots__ = ("bot_id", "idempotency_key", "expected_pause_id")
    BOT_ID_FIELD_NUMBER: _ClassVar[int]
    IDEMPOTENCY_KEY_FIELD_NUMBER: _ClassVar[int]
    EXPECTED_PAUSE_ID_FIELD_NUMBER: _ClassVar[int]
    bot_id: int
    idempotency_key: str
    expected_pause_id: str
    def __init__(self, bot_id: _Optional[int] = ..., idempotency_key: _Optional[str] = ..., expected_pause_id: _Optional[str] = ...) -> None: ...

class ResumeBotResponse(_message.Message):
    __slots__ = ("bot",)
    BOT_FIELD_NUMBER: _ClassVar[int]
    bot: Bot
    def __init__(self, bot: _Optional[_Union[Bot, _Mapping]] = ...) -> None: ...

class BotFundsReturn(_message.Message):
    __slots__ = ("return_id", "bot_id", "status", "assets", "requested_at", "finished_at", "held")
    RETURN_ID_FIELD_NUMBER: _ClassVar[int]
    BOT_ID_FIELD_NUMBER: _ClassVar[int]
    STATUS_FIELD_NUMBER: _ClassVar[int]
    ASSETS_FIELD_NUMBER: _ClassVar[int]
    REQUESTED_AT_FIELD_NUMBER: _ClassVar[int]
    FINISHED_AT_FIELD_NUMBER: _ClassVar[int]
    HELD_FIELD_NUMBER: _ClassVar[int]
    return_id: int
    bot_id: int
    status: BotFundsReturnStatus
    assets: _containers.RepeatedCompositeFieldContainer[Money]
    requested_at: _timestamp_pb2.Timestamp
    finished_at: _timestamp_pb2.Timestamp
    held: _containers.RepeatedCompositeFieldContainer[Money]
    def __init__(self, return_id: _Optional[int] = ..., bot_id: _Optional[int] = ..., status: _Optional[_Union[BotFundsReturnStatus, str]] = ..., assets: _Optional[_Iterable[_Union[Money, _Mapping]]] = ..., requested_at: _Optional[_Union[datetime.datetime, _timestamp_pb2.Timestamp, _Mapping]] = ..., finished_at: _Optional[_Union[datetime.datetime, _timestamp_pb2.Timestamp, _Mapping]] = ..., held: _Optional[_Iterable[_Union[Money, _Mapping]]] = ...) -> None: ...

class ReturnBotFundsRequest(_message.Message):
    __slots__ = ("bot_id", "idempotency_key")
    BOT_ID_FIELD_NUMBER: _ClassVar[int]
    IDEMPOTENCY_KEY_FIELD_NUMBER: _ClassVar[int]
    bot_id: int
    idempotency_key: str
    def __init__(self, bot_id: _Optional[int] = ..., idempotency_key: _Optional[str] = ...) -> None: ...

class ReturnBotFundsResponse(_message.Message):
    __slots__ = ("funds_return",)
    FUNDS_RETURN_FIELD_NUMBER: _ClassVar[int]
    funds_return: BotFundsReturn
    def __init__(self, funds_return: _Optional[_Union[BotFundsReturn, _Mapping]] = ...) -> None: ...

class GetBotFundsReturnRequest(_message.Message):
    __slots__ = ("return_id", "bot_id")
    RETURN_ID_FIELD_NUMBER: _ClassVar[int]
    BOT_ID_FIELD_NUMBER: _ClassVar[int]
    return_id: int
    bot_id: int
    def __init__(self, return_id: _Optional[int] = ..., bot_id: _Optional[int] = ...) -> None: ...

class GetBotFundsReturnResponse(_message.Message):
    __slots__ = ("funds_return",)
    FUNDS_RETURN_FIELD_NUMBER: _ClassVar[int]
    funds_return: BotFundsReturn
    def __init__(self, funds_return: _Optional[_Union[BotFundsReturn, _Mapping]] = ...) -> None: ...

class BotFundingChange(_message.Message):
    __slots__ = ("change_id", "bot_id", "status", "funding", "refusal", "requested_at", "completed_at", "delivery", "total_budget_before", "total_budget_requested", "total_budget_applied", "settings_revision", "budget_decline_reason")
    class Status(int, metaclass=_enum_type_wrapper.EnumTypeWrapper):
        __slots__ = ()
        STATUS_UNSPECIFIED: _ClassVar[BotFundingChange.Status]
        FUNDING_CHANGE_PROCESSING: _ClassVar[BotFundingChange.Status]
        FUNDING_CHANGE_COMPLETED: _ClassVar[BotFundingChange.Status]
        FUNDING_CHANGE_REFUSED: _ClassVar[BotFundingChange.Status]
    STATUS_UNSPECIFIED: BotFundingChange.Status
    FUNDING_CHANGE_PROCESSING: BotFundingChange.Status
    FUNDING_CHANGE_COMPLETED: BotFundingChange.Status
    FUNDING_CHANGE_REFUSED: BotFundingChange.Status
    class Refusal(int, metaclass=_enum_type_wrapper.EnumTypeWrapper):
        __slots__ = ()
        REFUSAL_UNSPECIFIED: _ClassVar[BotFundingChange.Refusal]
        SOURCE_INSUFFICIENT_FUNDS: _ClassVar[BotFundingChange.Refusal]
        TRANSFER_NOT_SENT: _ClassVar[BotFundingChange.Refusal]
        TRANSFER_NOT_READY: _ClassVar[BotFundingChange.Refusal]
        ENVIRONMENT_RESET: _ClassVar[BotFundingChange.Refusal]
        TRANSFER_REFUSED: _ClassVar[BotFundingChange.Refusal]
    REFUSAL_UNSPECIFIED: BotFundingChange.Refusal
    SOURCE_INSUFFICIENT_FUNDS: BotFundingChange.Refusal
    TRANSFER_NOT_SENT: BotFundingChange.Refusal
    TRANSFER_NOT_READY: BotFundingChange.Refusal
    ENVIRONMENT_RESET: BotFundingChange.Refusal
    TRANSFER_REFUSED: BotFundingChange.Refusal
    class Delivery(int, metaclass=_enum_type_wrapper.EnumTypeWrapper):
        __slots__ = ()
        DELIVERY_UNSPECIFIED: _ClassVar[BotFundingChange.Delivery]
        DELIVERY_PENDING: _ClassVar[BotFundingChange.Delivery]
        DELIVERED: _ClassVar[BotFundingChange.Delivery]
        NOT_DELIVERED: _ClassVar[BotFundingChange.Delivery]
    DELIVERY_UNSPECIFIED: BotFundingChange.Delivery
    DELIVERY_PENDING: BotFundingChange.Delivery
    DELIVERED: BotFundingChange.Delivery
    NOT_DELIVERED: BotFundingChange.Delivery
    CHANGE_ID_FIELD_NUMBER: _ClassVar[int]
    BOT_ID_FIELD_NUMBER: _ClassVar[int]
    STATUS_FIELD_NUMBER: _ClassVar[int]
    FUNDING_FIELD_NUMBER: _ClassVar[int]
    REFUSAL_FIELD_NUMBER: _ClassVar[int]
    REQUESTED_AT_FIELD_NUMBER: _ClassVar[int]
    COMPLETED_AT_FIELD_NUMBER: _ClassVar[int]
    DELIVERY_FIELD_NUMBER: _ClassVar[int]
    TOTAL_BUDGET_BEFORE_FIELD_NUMBER: _ClassVar[int]
    TOTAL_BUDGET_REQUESTED_FIELD_NUMBER: _ClassVar[int]
    TOTAL_BUDGET_APPLIED_FIELD_NUMBER: _ClassVar[int]
    SETTINGS_REVISION_FIELD_NUMBER: _ClassVar[int]
    BUDGET_DECLINE_REASON_FIELD_NUMBER: _ClassVar[int]
    change_id: int
    bot_id: int
    status: BotFundingChange.Status
    funding: _containers.RepeatedCompositeFieldContainer[Money]
    refusal: BotFundingChange.Refusal
    requested_at: _timestamp_pb2.Timestamp
    completed_at: _timestamp_pb2.Timestamp
    delivery: BotFundingChange.Delivery
    total_budget_before: Money
    total_budget_requested: Money
    total_budget_applied: Money
    settings_revision: int
    budget_decline_reason: ErrorCode
    def __init__(self, change_id: _Optional[int] = ..., bot_id: _Optional[int] = ..., status: _Optional[_Union[BotFundingChange.Status, str]] = ..., funding: _Optional[_Iterable[_Union[Money, _Mapping]]] = ..., refusal: _Optional[_Union[BotFundingChange.Refusal, str]] = ..., requested_at: _Optional[_Union[datetime.datetime, _timestamp_pb2.Timestamp, _Mapping]] = ..., completed_at: _Optional[_Union[datetime.datetime, _timestamp_pb2.Timestamp, _Mapping]] = ..., delivery: _Optional[_Union[BotFundingChange.Delivery, str]] = ..., total_budget_before: _Optional[_Union[Money, _Mapping]] = ..., total_budget_requested: _Optional[_Union[Money, _Mapping]] = ..., total_budget_applied: _Optional[_Union[Money, _Mapping]] = ..., settings_revision: _Optional[int] = ..., budget_decline_reason: _Optional[_Union[ErrorCode, str]] = ...) -> None: ...

class AddBotFundsRequest(_message.Message):
    __slots__ = ("bot_id", "funding", "idempotency_key", "total_budget", "validate_only")
    BOT_ID_FIELD_NUMBER: _ClassVar[int]
    FUNDING_FIELD_NUMBER: _ClassVar[int]
    IDEMPOTENCY_KEY_FIELD_NUMBER: _ClassVar[int]
    TOTAL_BUDGET_FIELD_NUMBER: _ClassVar[int]
    VALIDATE_ONLY_FIELD_NUMBER: _ClassVar[int]
    bot_id: int
    funding: _containers.RepeatedCompositeFieldContainer[Money]
    idempotency_key: str
    total_budget: Money
    validate_only: bool
    def __init__(self, bot_id: _Optional[int] = ..., funding: _Optional[_Iterable[_Union[Money, _Mapping]]] = ..., idempotency_key: _Optional[str] = ..., total_budget: _Optional[_Union[Money, _Mapping]] = ..., validate_only: _Optional[bool] = ...) -> None: ...

class AddBotFundsResponse(_message.Message):
    __slots__ = ("change", "required_funding")
    CHANGE_FIELD_NUMBER: _ClassVar[int]
    REQUIRED_FUNDING_FIELD_NUMBER: _ClassVar[int]
    change: BotFundingChange
    required_funding: Money
    def __init__(self, change: _Optional[_Union[BotFundingChange, _Mapping]] = ..., required_funding: _Optional[_Union[Money, _Mapping]] = ...) -> None: ...

class GetBotFundingChangeRequest(_message.Message):
    __slots__ = ("change_id", "bot_id")
    CHANGE_ID_FIELD_NUMBER: _ClassVar[int]
    BOT_ID_FIELD_NUMBER: _ClassVar[int]
    change_id: int
    bot_id: int
    def __init__(self, change_id: _Optional[int] = ..., bot_id: _Optional[int] = ...) -> None: ...

class GetBotFundingChangeResponse(_message.Message):
    __slots__ = ("change",)
    CHANGE_FIELD_NUMBER: _ClassVar[int]
    change: BotFundingChange
    def __init__(self, change: _Optional[_Union[BotFundingChange, _Mapping]] = ...) -> None: ...

class ListBotFundingChangesRequest(_message.Message):
    __slots__ = ("bot_id", "limit", "page_token")
    BOT_ID_FIELD_NUMBER: _ClassVar[int]
    LIMIT_FIELD_NUMBER: _ClassVar[int]
    PAGE_TOKEN_FIELD_NUMBER: _ClassVar[int]
    bot_id: int
    limit: int
    page_token: str
    def __init__(self, bot_id: _Optional[int] = ..., limit: _Optional[int] = ..., page_token: _Optional[str] = ...) -> None: ...

class ListBotFundingChangesResponse(_message.Message):
    __slots__ = ("changes", "next_page_token")
    CHANGES_FIELD_NUMBER: _ClassVar[int]
    NEXT_PAGE_TOKEN_FIELD_NUMBER: _ClassVar[int]
    changes: _containers.RepeatedCompositeFieldContainer[BotFundingChange]
    next_page_token: str
    def __init__(self, changes: _Optional[_Iterable[_Union[BotFundingChange, _Mapping]]] = ..., next_page_token: _Optional[str] = ...) -> None: ...

class GetBotResponse(_message.Message):
    __slots__ = ("bot", "money_card", "settings", "decisions", "errors", "version", "settings_revision")
    BOT_FIELD_NUMBER: _ClassVar[int]
    MONEY_CARD_FIELD_NUMBER: _ClassVar[int]
    SETTINGS_FIELD_NUMBER: _ClassVar[int]
    DECISIONS_FIELD_NUMBER: _ClassVar[int]
    ERRORS_FIELD_NUMBER: _ClassVar[int]
    VERSION_FIELD_NUMBER: _ClassVar[int]
    SETTINGS_REVISION_FIELD_NUMBER: _ClassVar[int]
    bot: Bot
    money_card: MoneyCard
    settings: _containers.RepeatedCompositeFieldContainer[SettingValue]
    decisions: _containers.RepeatedCompositeFieldContainer[BotDecision]
    errors: _containers.RepeatedCompositeFieldContainer[BotError]
    version: int
    settings_revision: int
    def __init__(self, bot: _Optional[_Union[Bot, _Mapping]] = ..., money_card: _Optional[_Union[MoneyCard, _Mapping]] = ..., settings: _Optional[_Iterable[_Union[SettingValue, _Mapping]]] = ..., decisions: _Optional[_Iterable[_Union[BotDecision, _Mapping]]] = ..., errors: _Optional[_Iterable[_Union[BotError, _Mapping]]] = ..., version: _Optional[int] = ..., settings_revision: _Optional[int] = ...) -> None: ...

class BotUpdate(_message.Message):
    __slots__ = ("bot", "decisions", "errors", "version")
    BOT_FIELD_NUMBER: _ClassVar[int]
    DECISIONS_FIELD_NUMBER: _ClassVar[int]
    ERRORS_FIELD_NUMBER: _ClassVar[int]
    VERSION_FIELD_NUMBER: _ClassVar[int]
    bot: Bot
    decisions: _containers.RepeatedCompositeFieldContainer[BotDecision]
    errors: _containers.RepeatedCompositeFieldContainer[BotError]
    version: int
    def __init__(self, bot: _Optional[_Union[Bot, _Mapping]] = ..., decisions: _Optional[_Iterable[_Union[BotDecision, _Mapping]]] = ..., errors: _Optional[_Iterable[_Union[BotError, _Mapping]]] = ..., version: _Optional[int] = ...) -> None: ...

class ListBotVersionsRequest(_message.Message):
    __slots__ = ("bot_id", "limit", "page_token")
    BOT_ID_FIELD_NUMBER: _ClassVar[int]
    LIMIT_FIELD_NUMBER: _ClassVar[int]
    PAGE_TOKEN_FIELD_NUMBER: _ClassVar[int]
    bot_id: int
    limit: int
    page_token: str
    def __init__(self, bot_id: _Optional[int] = ..., limit: _Optional[int] = ..., page_token: _Optional[str] = ...) -> None: ...

class BotVersion(_message.Message):
    __slots__ = ("version_id", "name", "runtime_version", "started_at", "stopped_at", "strategy_id", "revision")
    VERSION_ID_FIELD_NUMBER: _ClassVar[int]
    NAME_FIELD_NUMBER: _ClassVar[int]
    RUNTIME_VERSION_FIELD_NUMBER: _ClassVar[int]
    STARTED_AT_FIELD_NUMBER: _ClassVar[int]
    STOPPED_AT_FIELD_NUMBER: _ClassVar[int]
    STRATEGY_ID_FIELD_NUMBER: _ClassVar[int]
    REVISION_FIELD_NUMBER: _ClassVar[int]
    version_id: str
    name: str
    runtime_version: str
    started_at: _timestamp_pb2.Timestamp
    stopped_at: _timestamp_pb2.Timestamp
    strategy_id: int
    revision: int
    def __init__(self, version_id: _Optional[str] = ..., name: _Optional[str] = ..., runtime_version: _Optional[str] = ..., started_at: _Optional[_Union[datetime.datetime, _timestamp_pb2.Timestamp, _Mapping]] = ..., stopped_at: _Optional[_Union[datetime.datetime, _timestamp_pb2.Timestamp, _Mapping]] = ..., strategy_id: _Optional[int] = ..., revision: _Optional[int] = ...) -> None: ...

class ListBotVersionsResponse(_message.Message):
    __slots__ = ("versions", "next_page_token")
    VERSIONS_FIELD_NUMBER: _ClassVar[int]
    NEXT_PAGE_TOKEN_FIELD_NUMBER: _ClassVar[int]
    versions: _containers.RepeatedCompositeFieldContainer[BotVersion]
    next_page_token: str
    def __init__(self, versions: _Optional[_Iterable[_Union[BotVersion, _Mapping]]] = ..., next_page_token: _Optional[str] = ...) -> None: ...

class GetStrategyVersionRequest(_message.Message):
    __slots__ = ("version_id",)
    VERSION_ID_FIELD_NUMBER: _ClassVar[int]
    version_id: str
    def __init__(self, version_id: _Optional[str] = ...) -> None: ...

class GetStrategyVersionResponse(_message.Message):
    __slots__ = ("version_id", "name", "runtime_version", "manifest", "code", "settings_form", "valid", "created_at", "flow", "validation")
    VERSION_ID_FIELD_NUMBER: _ClassVar[int]
    NAME_FIELD_NUMBER: _ClassVar[int]
    RUNTIME_VERSION_FIELD_NUMBER: _ClassVar[int]
    MANIFEST_FIELD_NUMBER: _ClassVar[int]
    CODE_FIELD_NUMBER: _ClassVar[int]
    SETTINGS_FORM_FIELD_NUMBER: _ClassVar[int]
    VALID_FIELD_NUMBER: _ClassVar[int]
    CREATED_AT_FIELD_NUMBER: _ClassVar[int]
    FLOW_FIELD_NUMBER: _ClassVar[int]
    VALIDATION_FIELD_NUMBER: _ClassVar[int]
    version_id: str
    name: str
    runtime_version: str
    manifest: _struct_pb2.Struct
    code: str
    settings_form: _containers.RepeatedCompositeFieldContainer[SettingField]
    valid: bool
    created_at: _timestamp_pb2.Timestamp
    flow: StrategyFlow
    validation: VersionValidation
    def __init__(self, version_id: _Optional[str] = ..., name: _Optional[str] = ..., runtime_version: _Optional[str] = ..., manifest: _Optional[_Union[_struct_pb2.Struct, _Mapping]] = ..., code: _Optional[str] = ..., settings_form: _Optional[_Iterable[_Union[SettingField, _Mapping]]] = ..., valid: _Optional[bool] = ..., created_at: _Optional[_Union[datetime.datetime, _timestamp_pb2.Timestamp, _Mapping]] = ..., flow: _Optional[_Union[StrategyFlow, _Mapping]] = ..., validation: _Optional[_Union[VersionValidation, _Mapping]] = ...) -> None: ...

class StrategyFlow(_message.Message):
    __slots__ = ("nodes", "edges", "notes", "complete")
    NODES_FIELD_NUMBER: _ClassVar[int]
    EDGES_FIELD_NUMBER: _ClassVar[int]
    NOTES_FIELD_NUMBER: _ClassVar[int]
    COMPLETE_FIELD_NUMBER: _ClassVar[int]
    nodes: _containers.RepeatedCompositeFieldContainer[FlowNode]
    edges: _containers.RepeatedCompositeFieldContainer[FlowEdge]
    notes: _containers.RepeatedScalarFieldContainer[str]
    complete: bool
    def __init__(self, nodes: _Optional[_Iterable[_Union[FlowNode, _Mapping]]] = ..., edges: _Optional[_Iterable[_Union[FlowEdge, _Mapping]]] = ..., notes: _Optional[_Iterable[str]] = ..., complete: _Optional[bool] = ...) -> None: ...

class FlowNode(_message.Message):
    __slots__ = ("node_id", "kind", "label", "span", "event", "action", "settings")
    class Kind(int, metaclass=_enum_type_wrapper.EnumTypeWrapper):
        __slots__ = ()
        KIND_UNSPECIFIED: _ClassVar[FlowNode.Kind]
        TRIGGER: _ClassVar[FlowNode.Kind]
        CONDITION: _ClassVar[FlowNode.Kind]
        ACTION: _ClassVar[FlowNode.Kind]
    KIND_UNSPECIFIED: FlowNode.Kind
    TRIGGER: FlowNode.Kind
    CONDITION: FlowNode.Kind
    ACTION: FlowNode.Kind
    NODE_ID_FIELD_NUMBER: _ClassVar[int]
    KIND_FIELD_NUMBER: _ClassVar[int]
    LABEL_FIELD_NUMBER: _ClassVar[int]
    SPAN_FIELD_NUMBER: _ClassVar[int]
    EVENT_FIELD_NUMBER: _ClassVar[int]
    ACTION_FIELD_NUMBER: _ClassVar[int]
    SETTINGS_FIELD_NUMBER: _ClassVar[int]
    node_id: str
    kind: FlowNode.Kind
    label: str
    span: SourceSpan
    event: StrategyEvent
    action: str
    settings: _containers.RepeatedScalarFieldContainer[str]
    def __init__(self, node_id: _Optional[str] = ..., kind: _Optional[_Union[FlowNode.Kind, str]] = ..., label: _Optional[str] = ..., span: _Optional[_Union[SourceSpan, _Mapping]] = ..., event: _Optional[_Union[StrategyEvent, _Mapping]] = ..., action: _Optional[str] = ..., settings: _Optional[_Iterable[str]] = ...) -> None: ...

class FlowEdge(_message.Message):
    __slots__ = ("from_node_id", "to_node_id", "branch")
    FROM_NODE_ID_FIELD_NUMBER: _ClassVar[int]
    TO_NODE_ID_FIELD_NUMBER: _ClassVar[int]
    BRANCH_FIELD_NUMBER: _ClassVar[int]
    from_node_id: str
    to_node_id: str
    branch: str
    def __init__(self, from_node_id: _Optional[str] = ..., to_node_id: _Optional[str] = ..., branch: _Optional[str] = ...) -> None: ...

class SourceSpan(_message.Message):
    __slots__ = ("start_line", "end_line")
    START_LINE_FIELD_NUMBER: _ClassVar[int]
    END_LINE_FIELD_NUMBER: _ClassVar[int]
    start_line: int
    end_line: int
    def __init__(self, start_line: _Optional[int] = ..., end_line: _Optional[int] = ...) -> None: ...

class Strategy(_message.Message):
    __slots__ = ("strategy_id", "name", "revision", "head_version_id", "valid", "origin", "created_at", "updated_at", "bot", "markets", "summary", "listing", "scenarios")
    STRATEGY_ID_FIELD_NUMBER: _ClassVar[int]
    NAME_FIELD_NUMBER: _ClassVar[int]
    REVISION_FIELD_NUMBER: _ClassVar[int]
    HEAD_VERSION_ID_FIELD_NUMBER: _ClassVar[int]
    VALID_FIELD_NUMBER: _ClassVar[int]
    ORIGIN_FIELD_NUMBER: _ClassVar[int]
    CREATED_AT_FIELD_NUMBER: _ClassVar[int]
    UPDATED_AT_FIELD_NUMBER: _ClassVar[int]
    BOT_FIELD_NUMBER: _ClassVar[int]
    MARKETS_FIELD_NUMBER: _ClassVar[int]
    SUMMARY_FIELD_NUMBER: _ClassVar[int]
    LISTING_FIELD_NUMBER: _ClassVar[int]
    SCENARIOS_FIELD_NUMBER: _ClassVar[int]
    strategy_id: int
    name: str
    revision: int
    head_version_id: str
    valid: bool
    origin: StrategyOrigin
    created_at: _timestamp_pb2.Timestamp
    updated_at: _timestamp_pb2.Timestamp
    bot: StrategyBot
    markets: _containers.RepeatedScalarFieldContainer[str]
    summary: str
    listing: StrategyListing
    scenarios: ScenarioTally
    def __init__(self, strategy_id: _Optional[int] = ..., name: _Optional[str] = ..., revision: _Optional[int] = ..., head_version_id: _Optional[str] = ..., valid: _Optional[bool] = ..., origin: _Optional[_Union[StrategyOrigin, _Mapping]] = ..., created_at: _Optional[_Union[datetime.datetime, _timestamp_pb2.Timestamp, _Mapping]] = ..., updated_at: _Optional[_Union[datetime.datetime, _timestamp_pb2.Timestamp, _Mapping]] = ..., bot: _Optional[_Union[StrategyBot, _Mapping]] = ..., markets: _Optional[_Iterable[str]] = ..., summary: _Optional[str] = ..., listing: _Optional[_Union[StrategyListing, _Mapping]] = ..., scenarios: _Optional[_Union[ScenarioTally, _Mapping]] = ...) -> None: ...

class ScenarioTally(_message.Message):
    __slots__ = ("state", "total", "passed", "failed")
    class State(int, metaclass=_enum_type_wrapper.EnumTypeWrapper):
        __slots__ = ()
        STATE_UNSPECIFIED: _ClassVar[ScenarioTally.State]
        NOT_RUN: _ClassVar[ScenarioTally.State]
        RUNNING: _ClassVar[ScenarioTally.State]
        DONE: _ClassVar[ScenarioTally.State]
    STATE_UNSPECIFIED: ScenarioTally.State
    NOT_RUN: ScenarioTally.State
    RUNNING: ScenarioTally.State
    DONE: ScenarioTally.State
    STATE_FIELD_NUMBER: _ClassVar[int]
    TOTAL_FIELD_NUMBER: _ClassVar[int]
    PASSED_FIELD_NUMBER: _ClassVar[int]
    FAILED_FIELD_NUMBER: _ClassVar[int]
    state: ScenarioTally.State
    total: int
    passed: int
    failed: int
    def __init__(self, state: _Optional[_Union[ScenarioTally.State, str]] = ..., total: _Optional[int] = ..., passed: _Optional[int] = ..., failed: _Optional[int] = ...) -> None: ...

class StrategyListing(_message.Message):
    __slots__ = ("listing_id", "state", "version_id", "published_at", "hold_reason")
    class State(int, metaclass=_enum_type_wrapper.EnumTypeWrapper):
        __slots__ = ()
        LISTING_STATE_UNSPECIFIED: _ClassVar[StrategyListing.State]
        PUBLIC: _ClassVar[StrategyListing.State]
        HIDDEN: _ClassVar[StrategyListing.State]
        HELD: _ClassVar[StrategyListing.State]
    LISTING_STATE_UNSPECIFIED: StrategyListing.State
    PUBLIC: StrategyListing.State
    HIDDEN: StrategyListing.State
    HELD: StrategyListing.State
    LISTING_ID_FIELD_NUMBER: _ClassVar[int]
    STATE_FIELD_NUMBER: _ClassVar[int]
    VERSION_ID_FIELD_NUMBER: _ClassVar[int]
    PUBLISHED_AT_FIELD_NUMBER: _ClassVar[int]
    HOLD_REASON_FIELD_NUMBER: _ClassVar[int]
    listing_id: int
    state: StrategyListing.State
    version_id: str
    published_at: _timestamp_pb2.Timestamp
    hold_reason: str
    def __init__(self, listing_id: _Optional[int] = ..., state: _Optional[_Union[StrategyListing.State, str]] = ..., version_id: _Optional[str] = ..., published_at: _Optional[_Union[datetime.datetime, _timestamp_pb2.Timestamp, _Mapping]] = ..., hold_reason: _Optional[str] = ...) -> None: ...

class StrategyBot(_message.Message):
    __slots__ = ("bot_id", "status")
    BOT_ID_FIELD_NUMBER: _ClassVar[int]
    STATUS_FIELD_NUMBER: _ClassVar[int]
    bot_id: int
    status: Bot.Status
    def __init__(self, bot_id: _Optional[int] = ..., status: _Optional[_Union[Bot.Status, str]] = ...) -> None: ...

class StrategyOrigin(_message.Message):
    __slots__ = ("template_id", "duplicate", "fork")
    TEMPLATE_ID_FIELD_NUMBER: _ClassVar[int]
    DUPLICATE_FIELD_NUMBER: _ClassVar[int]
    FORK_FIELD_NUMBER: _ClassVar[int]
    template_id: str
    duplicate: StrategyDuplicateOrigin
    fork: StrategyForkOrigin
    def __init__(self, template_id: _Optional[str] = ..., duplicate: _Optional[_Union[StrategyDuplicateOrigin, _Mapping]] = ..., fork: _Optional[_Union[StrategyForkOrigin, _Mapping]] = ...) -> None: ...

class StrategyForkOrigin(_message.Message):
    __slots__ = ("listing_id", "title", "author_username", "source_version_id")
    LISTING_ID_FIELD_NUMBER: _ClassVar[int]
    TITLE_FIELD_NUMBER: _ClassVar[int]
    AUTHOR_USERNAME_FIELD_NUMBER: _ClassVar[int]
    SOURCE_VERSION_ID_FIELD_NUMBER: _ClassVar[int]
    listing_id: int
    title: str
    author_username: str
    source_version_id: str
    def __init__(self, listing_id: _Optional[int] = ..., title: _Optional[str] = ..., author_username: _Optional[str] = ..., source_version_id: _Optional[str] = ...) -> None: ...

class StrategyDuplicateOrigin(_message.Message):
    __slots__ = ("source_version_id",)
    SOURCE_VERSION_ID_FIELD_NUMBER: _ClassVar[int]
    source_version_id: str
    def __init__(self, source_version_id: _Optional[str] = ...) -> None: ...

class StrategyRevision(_message.Message):
    __slots__ = ("revision", "version_id", "valid", "saved_at", "saved_by", "scenarios")
    class SavedBy(int, metaclass=_enum_type_wrapper.EnumTypeWrapper):
        __slots__ = ()
        SAVED_BY_UNSPECIFIED: _ClassVar[StrategyRevision.SavedBy]
        SESSION: _ClassVar[StrategyRevision.SavedBy]
        API_KEY: _ClassVar[StrategyRevision.SavedBy]
        CONNECTED_APP: _ClassVar[StrategyRevision.SavedBy]
    SAVED_BY_UNSPECIFIED: StrategyRevision.SavedBy
    SESSION: StrategyRevision.SavedBy
    API_KEY: StrategyRevision.SavedBy
    CONNECTED_APP: StrategyRevision.SavedBy
    REVISION_FIELD_NUMBER: _ClassVar[int]
    VERSION_ID_FIELD_NUMBER: _ClassVar[int]
    VALID_FIELD_NUMBER: _ClassVar[int]
    SAVED_AT_FIELD_NUMBER: _ClassVar[int]
    SAVED_BY_FIELD_NUMBER: _ClassVar[int]
    SCENARIOS_FIELD_NUMBER: _ClassVar[int]
    revision: int
    version_id: str
    valid: bool
    saved_at: _timestamp_pb2.Timestamp
    saved_by: StrategyRevision.SavedBy
    scenarios: ScenarioTally
    def __init__(self, revision: _Optional[int] = ..., version_id: _Optional[str] = ..., valid: _Optional[bool] = ..., saved_at: _Optional[_Union[datetime.datetime, _timestamp_pb2.Timestamp, _Mapping]] = ..., saved_by: _Optional[_Union[StrategyRevision.SavedBy, str]] = ..., scenarios: _Optional[_Union[ScenarioTally, _Mapping]] = ...) -> None: ...

class CreateStrategyRequest(_message.Message):
    __slots__ = ("name", "template_id", "version_id", "idempotency_key")
    NAME_FIELD_NUMBER: _ClassVar[int]
    TEMPLATE_ID_FIELD_NUMBER: _ClassVar[int]
    VERSION_ID_FIELD_NUMBER: _ClassVar[int]
    IDEMPOTENCY_KEY_FIELD_NUMBER: _ClassVar[int]
    name: str
    template_id: str
    version_id: str
    idempotency_key: str
    def __init__(self, name: _Optional[str] = ..., template_id: _Optional[str] = ..., version_id: _Optional[str] = ..., idempotency_key: _Optional[str] = ...) -> None: ...

class CreateStrategyResponse(_message.Message):
    __slots__ = ("strategy", "version")
    STRATEGY_FIELD_NUMBER: _ClassVar[int]
    VERSION_FIELD_NUMBER: _ClassVar[int]
    strategy: Strategy
    version: VersionValidation
    def __init__(self, strategy: _Optional[_Union[Strategy, _Mapping]] = ..., version: _Optional[_Union[VersionValidation, _Mapping]] = ...) -> None: ...

class SaveDraftVersionRequest(_message.Message):
    __slots__ = ("strategy_id", "expected_revision", "name", "manifest", "code", "runtime_version", "idempotency_key", "expected_notes_revision")
    STRATEGY_ID_FIELD_NUMBER: _ClassVar[int]
    EXPECTED_REVISION_FIELD_NUMBER: _ClassVar[int]
    NAME_FIELD_NUMBER: _ClassVar[int]
    MANIFEST_FIELD_NUMBER: _ClassVar[int]
    CODE_FIELD_NUMBER: _ClassVar[int]
    RUNTIME_VERSION_FIELD_NUMBER: _ClassVar[int]
    IDEMPOTENCY_KEY_FIELD_NUMBER: _ClassVar[int]
    EXPECTED_NOTES_REVISION_FIELD_NUMBER: _ClassVar[int]
    strategy_id: int
    expected_revision: int
    name: str
    manifest: _struct_pb2.Struct
    code: str
    runtime_version: str
    idempotency_key: str
    expected_notes_revision: int
    def __init__(self, strategy_id: _Optional[int] = ..., expected_revision: _Optional[int] = ..., name: _Optional[str] = ..., manifest: _Optional[_Union[_struct_pb2.Struct, _Mapping]] = ..., code: _Optional[str] = ..., runtime_version: _Optional[str] = ..., idempotency_key: _Optional[str] = ..., expected_notes_revision: _Optional[int] = ...) -> None: ...

class SaveDraftVersionResponse(_message.Message):
    __slots__ = ("revision", "version")
    REVISION_FIELD_NUMBER: _ClassVar[int]
    VERSION_FIELD_NUMBER: _ClassVar[int]
    revision: int
    version: VersionValidation
    def __init__(self, revision: _Optional[int] = ..., version: _Optional[_Union[VersionValidation, _Mapping]] = ...) -> None: ...

class GetStrategyRequest(_message.Message):
    __slots__ = ("strategy_id",)
    STRATEGY_ID_FIELD_NUMBER: _ClassVar[int]
    strategy_id: int
    def __init__(self, strategy_id: _Optional[int] = ...) -> None: ...

class GetStrategyResponse(_message.Message):
    __slots__ = ("strategy", "head", "notes")
    STRATEGY_FIELD_NUMBER: _ClassVar[int]
    HEAD_FIELD_NUMBER: _ClassVar[int]
    NOTES_FIELD_NUMBER: _ClassVar[int]
    strategy: Strategy
    head: GetStrategyVersionResponse
    notes: StrategyNotes
    def __init__(self, strategy: _Optional[_Union[Strategy, _Mapping]] = ..., head: _Optional[_Union[GetStrategyVersionResponse, _Mapping]] = ..., notes: _Optional[_Union[StrategyNotes, _Mapping]] = ...) -> None: ...

class ListStrategiesRequest(_message.Message):
    __slots__ = ("limit", "page_token")
    LIMIT_FIELD_NUMBER: _ClassVar[int]
    PAGE_TOKEN_FIELD_NUMBER: _ClassVar[int]
    limit: int
    page_token: str
    def __init__(self, limit: _Optional[int] = ..., page_token: _Optional[str] = ...) -> None: ...

class ListStrategiesResponse(_message.Message):
    __slots__ = ("strategies", "next_page_token")
    STRATEGIES_FIELD_NUMBER: _ClassVar[int]
    NEXT_PAGE_TOKEN_FIELD_NUMBER: _ClassVar[int]
    strategies: _containers.RepeatedCompositeFieldContainer[Strategy]
    next_page_token: str
    def __init__(self, strategies: _Optional[_Iterable[_Union[Strategy, _Mapping]]] = ..., next_page_token: _Optional[str] = ...) -> None: ...

class ListStrategyRevisionsRequest(_message.Message):
    __slots__ = ("strategy_id", "limit", "page_token")
    STRATEGY_ID_FIELD_NUMBER: _ClassVar[int]
    LIMIT_FIELD_NUMBER: _ClassVar[int]
    PAGE_TOKEN_FIELD_NUMBER: _ClassVar[int]
    strategy_id: int
    limit: int
    page_token: str
    def __init__(self, strategy_id: _Optional[int] = ..., limit: _Optional[int] = ..., page_token: _Optional[str] = ...) -> None: ...

class ListStrategyRevisionsResponse(_message.Message):
    __slots__ = ("revisions", "next_page_token")
    REVISIONS_FIELD_NUMBER: _ClassVar[int]
    NEXT_PAGE_TOKEN_FIELD_NUMBER: _ClassVar[int]
    revisions: _containers.RepeatedCompositeFieldContainer[StrategyRevision]
    next_page_token: str
    def __init__(self, revisions: _Optional[_Iterable[_Union[StrategyRevision, _Mapping]]] = ..., next_page_token: _Optional[str] = ...) -> None: ...

class RenameStrategyRequest(_message.Message):
    __slots__ = ("strategy_id", "name")
    STRATEGY_ID_FIELD_NUMBER: _ClassVar[int]
    NAME_FIELD_NUMBER: _ClassVar[int]
    strategy_id: int
    name: str
    def __init__(self, strategy_id: _Optional[int] = ..., name: _Optional[str] = ...) -> None: ...

class RenameStrategyResponse(_message.Message):
    __slots__ = ("strategy",)
    STRATEGY_FIELD_NUMBER: _ClassVar[int]
    strategy: Strategy
    def __init__(self, strategy: _Optional[_Union[Strategy, _Mapping]] = ...) -> None: ...

class DeleteStrategyRequest(_message.Message):
    __slots__ = ("strategy_id",)
    STRATEGY_ID_FIELD_NUMBER: _ClassVar[int]
    strategy_id: int
    def __init__(self, strategy_id: _Optional[int] = ...) -> None: ...

class DeleteStrategyResponse(_message.Message):
    __slots__ = ()
    def __init__(self) -> None: ...

class StrategyNotes(_message.Message):
    __slots__ = ("strategy_id", "notes_revision", "summary", "body", "saved_at", "saved_by")
    STRATEGY_ID_FIELD_NUMBER: _ClassVar[int]
    NOTES_REVISION_FIELD_NUMBER: _ClassVar[int]
    SUMMARY_FIELD_NUMBER: _ClassVar[int]
    BODY_FIELD_NUMBER: _ClassVar[int]
    SAVED_AT_FIELD_NUMBER: _ClassVar[int]
    SAVED_BY_FIELD_NUMBER: _ClassVar[int]
    strategy_id: int
    notes_revision: int
    summary: str
    body: str
    saved_at: _timestamp_pb2.Timestamp
    saved_by: StrategyRevision.SavedBy
    def __init__(self, strategy_id: _Optional[int] = ..., notes_revision: _Optional[int] = ..., summary: _Optional[str] = ..., body: _Optional[str] = ..., saved_at: _Optional[_Union[datetime.datetime, _timestamp_pb2.Timestamp, _Mapping]] = ..., saved_by: _Optional[_Union[StrategyRevision.SavedBy, str]] = ...) -> None: ...

class GetStrategyNotesRequest(_message.Message):
    __slots__ = ("strategy_id",)
    STRATEGY_ID_FIELD_NUMBER: _ClassVar[int]
    strategy_id: int
    def __init__(self, strategy_id: _Optional[int] = ...) -> None: ...

class GetStrategyNotesResponse(_message.Message):
    __slots__ = ("notes",)
    NOTES_FIELD_NUMBER: _ClassVar[int]
    notes: StrategyNotes
    def __init__(self, notes: _Optional[_Union[StrategyNotes, _Mapping]] = ...) -> None: ...

class SaveStrategyNotesRequest(_message.Message):
    __slots__ = ("strategy_id", "expected_notes_revision", "summary", "body", "idempotency_key", "expected_revision")
    STRATEGY_ID_FIELD_NUMBER: _ClassVar[int]
    EXPECTED_NOTES_REVISION_FIELD_NUMBER: _ClassVar[int]
    SUMMARY_FIELD_NUMBER: _ClassVar[int]
    BODY_FIELD_NUMBER: _ClassVar[int]
    IDEMPOTENCY_KEY_FIELD_NUMBER: _ClassVar[int]
    EXPECTED_REVISION_FIELD_NUMBER: _ClassVar[int]
    strategy_id: int
    expected_notes_revision: int
    summary: str
    body: str
    idempotency_key: str
    expected_revision: int
    def __init__(self, strategy_id: _Optional[int] = ..., expected_notes_revision: _Optional[int] = ..., summary: _Optional[str] = ..., body: _Optional[str] = ..., idempotency_key: _Optional[str] = ..., expected_revision: _Optional[int] = ...) -> None: ...

class SaveStrategyNotesResponse(_message.Message):
    __slots__ = ("notes",)
    NOTES_FIELD_NUMBER: _ClassVar[int]
    notes: StrategyNotes
    def __init__(self, notes: _Optional[_Union[StrategyNotes, _Mapping]] = ...) -> None: ...

class ListStrategyNotesRevisionsRequest(_message.Message):
    __slots__ = ("strategy_id", "limit", "page_token")
    STRATEGY_ID_FIELD_NUMBER: _ClassVar[int]
    LIMIT_FIELD_NUMBER: _ClassVar[int]
    PAGE_TOKEN_FIELD_NUMBER: _ClassVar[int]
    strategy_id: int
    limit: int
    page_token: str
    def __init__(self, strategy_id: _Optional[int] = ..., limit: _Optional[int] = ..., page_token: _Optional[str] = ...) -> None: ...

class ListStrategyNotesRevisionsResponse(_message.Message):
    __slots__ = ("revisions", "next_page_token")
    REVISIONS_FIELD_NUMBER: _ClassVar[int]
    NEXT_PAGE_TOKEN_FIELD_NUMBER: _ClassVar[int]
    revisions: _containers.RepeatedCompositeFieldContainer[StrategyNotes]
    next_page_token: str
    def __init__(self, revisions: _Optional[_Iterable[_Union[StrategyNotes, _Mapping]]] = ..., next_page_token: _Optional[str] = ...) -> None: ...

class ListBacktestsRequest(_message.Message):
    __slots__ = ("strategy_id", "limit", "page_token")
    STRATEGY_ID_FIELD_NUMBER: _ClassVar[int]
    LIMIT_FIELD_NUMBER: _ClassVar[int]
    PAGE_TOKEN_FIELD_NUMBER: _ClassVar[int]
    strategy_id: int
    limit: int
    page_token: str
    def __init__(self, strategy_id: _Optional[int] = ..., limit: _Optional[int] = ..., page_token: _Optional[str] = ...) -> None: ...

class StrategyBacktest(_message.Message):
    __slots__ = ("summary", "version_id", "revision", "window", "created_at", "finished_at", "settings", "initial_balances")
    SUMMARY_FIELD_NUMBER: _ClassVar[int]
    VERSION_ID_FIELD_NUMBER: _ClassVar[int]
    REVISION_FIELD_NUMBER: _ClassVar[int]
    WINDOW_FIELD_NUMBER: _ClassVar[int]
    CREATED_AT_FIELD_NUMBER: _ClassVar[int]
    FINISHED_AT_FIELD_NUMBER: _ClassVar[int]
    SETTINGS_FIELD_NUMBER: _ClassVar[int]
    INITIAL_BALANCES_FIELD_NUMBER: _ClassVar[int]
    summary: BacktestSummary
    version_id: str
    revision: int
    window: TimeWindow
    created_at: _timestamp_pb2.Timestamp
    finished_at: _timestamp_pb2.Timestamp
    settings: _containers.RepeatedCompositeFieldContainer[SettingValue]
    initial_balances: _containers.RepeatedCompositeFieldContainer[Money]
    def __init__(self, summary: _Optional[_Union[BacktestSummary, _Mapping]] = ..., version_id: _Optional[str] = ..., revision: _Optional[int] = ..., window: _Optional[_Union[TimeWindow, _Mapping]] = ..., created_at: _Optional[_Union[datetime.datetime, _timestamp_pb2.Timestamp, _Mapping]] = ..., finished_at: _Optional[_Union[datetime.datetime, _timestamp_pb2.Timestamp, _Mapping]] = ..., settings: _Optional[_Iterable[_Union[SettingValue, _Mapping]]] = ..., initial_balances: _Optional[_Iterable[_Union[Money, _Mapping]]] = ...) -> None: ...

class ListBacktestsResponse(_message.Message):
    __slots__ = ("backtests", "next_page_token")
    BACKTESTS_FIELD_NUMBER: _ClassVar[int]
    NEXT_PAGE_TOKEN_FIELD_NUMBER: _ClassVar[int]
    backtests: _containers.RepeatedCompositeFieldContainer[StrategyBacktest]
    next_page_token: str
    def __init__(self, backtests: _Optional[_Iterable[_Union[StrategyBacktest, _Mapping]]] = ..., next_page_token: _Optional[str] = ...) -> None: ...

class BotLogEntry(_message.Message):
    __slots__ = ("sequence", "time", "kind", "message")
    class Kind(int, metaclass=_enum_type_wrapper.EnumTypeWrapper):
        __slots__ = ()
        KIND_UNSPECIFIED: _ClassVar[BotLogEntry.Kind]
        LOG: _ClassVar[BotLogEntry.Kind]
        DECISION: _ClassVar[BotLogEntry.Kind]
        ERROR: _ClassVar[BotLogEntry.Kind]
    KIND_UNSPECIFIED: BotLogEntry.Kind
    LOG: BotLogEntry.Kind
    DECISION: BotLogEntry.Kind
    ERROR: BotLogEntry.Kind
    SEQUENCE_FIELD_NUMBER: _ClassVar[int]
    TIME_FIELD_NUMBER: _ClassVar[int]
    KIND_FIELD_NUMBER: _ClassVar[int]
    MESSAGE_FIELD_NUMBER: _ClassVar[int]
    sequence: int
    time: _timestamp_pb2.Timestamp
    kind: BotLogEntry.Kind
    message: str
    def __init__(self, sequence: _Optional[int] = ..., time: _Optional[_Union[datetime.datetime, _timestamp_pb2.Timestamp, _Mapping]] = ..., kind: _Optional[_Union[BotLogEntry.Kind, str]] = ..., message: _Optional[str] = ...) -> None: ...

class ListBotLogsRequest(_message.Message):
    __slots__ = ("bot_id", "start_time", "limit", "page_token")
    BOT_ID_FIELD_NUMBER: _ClassVar[int]
    START_TIME_FIELD_NUMBER: _ClassVar[int]
    LIMIT_FIELD_NUMBER: _ClassVar[int]
    PAGE_TOKEN_FIELD_NUMBER: _ClassVar[int]
    bot_id: int
    start_time: _timestamp_pb2.Timestamp
    limit: int
    page_token: str
    def __init__(self, bot_id: _Optional[int] = ..., start_time: _Optional[_Union[datetime.datetime, _timestamp_pb2.Timestamp, _Mapping]] = ..., limit: _Optional[int] = ..., page_token: _Optional[str] = ...) -> None: ...

class ListBotLogsResponse(_message.Message):
    __slots__ = ("entries", "next_page_token", "follow_token")
    ENTRIES_FIELD_NUMBER: _ClassVar[int]
    NEXT_PAGE_TOKEN_FIELD_NUMBER: _ClassVar[int]
    FOLLOW_TOKEN_FIELD_NUMBER: _ClassVar[int]
    entries: _containers.RepeatedCompositeFieldContainer[BotLogEntry]
    next_page_token: str
    follow_token: str
    def __init__(self, entries: _Optional[_Iterable[_Union[BotLogEntry, _Mapping]]] = ..., next_page_token: _Optional[str] = ..., follow_token: _Optional[str] = ...) -> None: ...

class ListBotDecisionsRequest(_message.Message):
    __slots__ = ("bot_id", "start_time", "end_time", "errors_only", "limit", "page_token")
    BOT_ID_FIELD_NUMBER: _ClassVar[int]
    START_TIME_FIELD_NUMBER: _ClassVar[int]
    END_TIME_FIELD_NUMBER: _ClassVar[int]
    ERRORS_ONLY_FIELD_NUMBER: _ClassVar[int]
    LIMIT_FIELD_NUMBER: _ClassVar[int]
    PAGE_TOKEN_FIELD_NUMBER: _ClassVar[int]
    bot_id: int
    start_time: _timestamp_pb2.Timestamp
    end_time: _timestamp_pb2.Timestamp
    errors_only: bool
    limit: int
    page_token: str
    def __init__(self, bot_id: _Optional[int] = ..., start_time: _Optional[_Union[datetime.datetime, _timestamp_pb2.Timestamp, _Mapping]] = ..., end_time: _Optional[_Union[datetime.datetime, _timestamp_pb2.Timestamp, _Mapping]] = ..., errors_only: _Optional[bool] = ..., limit: _Optional[int] = ..., page_token: _Optional[str] = ...) -> None: ...

class ListBotDecisionsResponse(_message.Message):
    __slots__ = ("decisions", "next_page_token", "archived")
    DECISIONS_FIELD_NUMBER: _ClassVar[int]
    NEXT_PAGE_TOKEN_FIELD_NUMBER: _ClassVar[int]
    ARCHIVED_FIELD_NUMBER: _ClassVar[int]
    decisions: _containers.RepeatedCompositeFieldContainer[BotDecision]
    next_page_token: str
    archived: BotHistoryArchive
    def __init__(self, decisions: _Optional[_Iterable[_Union[BotDecision, _Mapping]]] = ..., next_page_token: _Optional[str] = ..., archived: _Optional[_Union[BotHistoryArchive, _Mapping]] = ...) -> None: ...

class BotHistoryArchive(_message.Message):
    __slots__ = ("through_call_seq", "newest_time", "archived_at")
    THROUGH_CALL_SEQ_FIELD_NUMBER: _ClassVar[int]
    NEWEST_TIME_FIELD_NUMBER: _ClassVar[int]
    ARCHIVED_AT_FIELD_NUMBER: _ClassVar[int]
    through_call_seq: int
    newest_time: _timestamp_pb2.Timestamp
    archived_at: _timestamp_pb2.Timestamp
    def __init__(self, through_call_seq: _Optional[int] = ..., newest_time: _Optional[_Union[datetime.datetime, _timestamp_pb2.Timestamp, _Mapping]] = ..., archived_at: _Optional[_Union[datetime.datetime, _timestamp_pb2.Timestamp, _Mapping]] = ...) -> None: ...

class GetBotOrderDecisionRequest(_message.Message):
    __slots__ = ("bot_id", "client_order_id")
    BOT_ID_FIELD_NUMBER: _ClassVar[int]
    CLIENT_ORDER_ID_FIELD_NUMBER: _ClassVar[int]
    bot_id: int
    client_order_id: str
    def __init__(self, bot_id: _Optional[int] = ..., client_order_id: _Optional[str] = ...) -> None: ...

class GetBotOrderDecisionResponse(_message.Message):
    __slots__ = ("state", "created_by", "cancelled_by", "archive")
    STATE_FIELD_NUMBER: _ClassVar[int]
    CREATED_BY_FIELD_NUMBER: _ClassVar[int]
    CANCELLED_BY_FIELD_NUMBER: _ClassVar[int]
    ARCHIVE_FIELD_NUMBER: _ClassVar[int]
    state: BotOrderDecisionState
    created_by: BotDecision
    cancelled_by: _containers.RepeatedCompositeFieldContainer[BotDecision]
    archive: BotHistoryArchive
    def __init__(self, state: _Optional[_Union[BotOrderDecisionState, str]] = ..., created_by: _Optional[_Union[BotDecision, _Mapping]] = ..., cancelled_by: _Optional[_Iterable[_Union[BotDecision, _Mapping]]] = ..., archive: _Optional[_Union[BotHistoryArchive, _Mapping]] = ...) -> None: ...

class ListBotActivityHoursRequest(_message.Message):
    __slots__ = ("bot_id", "start_time", "end_time")
    BOT_ID_FIELD_NUMBER: _ClassVar[int]
    START_TIME_FIELD_NUMBER: _ClassVar[int]
    END_TIME_FIELD_NUMBER: _ClassVar[int]
    bot_id: int
    start_time: _timestamp_pb2.Timestamp
    end_time: _timestamp_pb2.Timestamp
    def __init__(self, bot_id: _Optional[int] = ..., start_time: _Optional[_Union[datetime.datetime, _timestamp_pb2.Timestamp, _Mapping]] = ..., end_time: _Optional[_Union[datetime.datetime, _timestamp_pb2.Timestamp, _Mapping]] = ...) -> None: ...

class ListBotActivityHoursResponse(_message.Message):
    __slots__ = ("hours", "kept_since")
    HOURS_FIELD_NUMBER: _ClassVar[int]
    KEPT_SINCE_FIELD_NUMBER: _ClassVar[int]
    hours: _containers.RepeatedCompositeFieldContainer[BotActivityHour]
    kept_since: _timestamp_pb2.Timestamp
    def __init__(self, hours: _Optional[_Iterable[_Union[BotActivityHour, _Mapping]]] = ..., kept_since: _Optional[_Union[datetime.datetime, _timestamp_pb2.Timestamp, _Mapping]] = ...) -> None: ...

class CommunityBacktest(_message.Message):
    __slots__ = ("status", "not_backtestable_reason", "window", "metrics", "report", "failure", "sparkline")
    STATUS_FIELD_NUMBER: _ClassVar[int]
    NOT_BACKTESTABLE_REASON_FIELD_NUMBER: _ClassVar[int]
    WINDOW_FIELD_NUMBER: _ClassVar[int]
    METRICS_FIELD_NUMBER: _ClassVar[int]
    REPORT_FIELD_NUMBER: _ClassVar[int]
    FAILURE_FIELD_NUMBER: _ClassVar[int]
    SPARKLINE_FIELD_NUMBER: _ClassVar[int]
    status: Backtest.Status
    not_backtestable_reason: NotBacktestableReason
    window: TimeWindow
    metrics: BacktestMetrics
    report: BacktestReport
    failure: str
    sparkline: _containers.RepeatedCompositeFieldContainer[EquityPoint]
    def __init__(self, status: _Optional[_Union[Backtest.Status, str]] = ..., not_backtestable_reason: _Optional[_Union[NotBacktestableReason, str]] = ..., window: _Optional[_Union[TimeWindow, _Mapping]] = ..., metrics: _Optional[_Union[BacktestMetrics, _Mapping]] = ..., report: _Optional[_Union[BacktestReport, _Mapping]] = ..., failure: _Optional[str] = ..., sparkline: _Optional[_Iterable[_Union[EquityPoint, _Mapping]]] = ...) -> None: ...

class CommunityStrategySummary(_message.Message):
    __slots__ = ("listing_id", "title", "tags", "markets", "author_username", "backtest", "published_at", "forks")
    LISTING_ID_FIELD_NUMBER: _ClassVar[int]
    TITLE_FIELD_NUMBER: _ClassVar[int]
    TAGS_FIELD_NUMBER: _ClassVar[int]
    MARKETS_FIELD_NUMBER: _ClassVar[int]
    AUTHOR_USERNAME_FIELD_NUMBER: _ClassVar[int]
    BACKTEST_FIELD_NUMBER: _ClassVar[int]
    PUBLISHED_AT_FIELD_NUMBER: _ClassVar[int]
    FORKS_FIELD_NUMBER: _ClassVar[int]
    listing_id: int
    title: str
    tags: _containers.RepeatedScalarFieldContainer[StrategyTag]
    markets: _containers.RepeatedScalarFieldContainer[str]
    author_username: str
    backtest: CommunityBacktest
    published_at: _timestamp_pb2.Timestamp
    forks: int
    def __init__(self, listing_id: _Optional[int] = ..., title: _Optional[str] = ..., tags: _Optional[_Iterable[_Union[StrategyTag, str]]] = ..., markets: _Optional[_Iterable[str]] = ..., author_username: _Optional[str] = ..., backtest: _Optional[_Union[CommunityBacktest, _Mapping]] = ..., published_at: _Optional[_Union[datetime.datetime, _timestamp_pb2.Timestamp, _Mapping]] = ..., forks: _Optional[int] = ...) -> None: ...

class CommunityForkSource(_message.Message):
    __slots__ = ("listing_id", "title", "author_username")
    LISTING_ID_FIELD_NUMBER: _ClassVar[int]
    TITLE_FIELD_NUMBER: _ClassVar[int]
    AUTHOR_USERNAME_FIELD_NUMBER: _ClassVar[int]
    listing_id: int
    title: str
    author_username: str
    def __init__(self, listing_id: _Optional[int] = ..., title: _Optional[str] = ..., author_username: _Optional[str] = ...) -> None: ...

class CommunityStrategy(_message.Message):
    __slots__ = ("listing_id", "title", "description", "tags", "markets", "author_username", "published_at", "version_id", "runtime_version", "manifest", "code", "settings_form", "money_card", "flow", "backtest", "forks", "forked_from")
    LISTING_ID_FIELD_NUMBER: _ClassVar[int]
    TITLE_FIELD_NUMBER: _ClassVar[int]
    DESCRIPTION_FIELD_NUMBER: _ClassVar[int]
    TAGS_FIELD_NUMBER: _ClassVar[int]
    MARKETS_FIELD_NUMBER: _ClassVar[int]
    AUTHOR_USERNAME_FIELD_NUMBER: _ClassVar[int]
    PUBLISHED_AT_FIELD_NUMBER: _ClassVar[int]
    VERSION_ID_FIELD_NUMBER: _ClassVar[int]
    RUNTIME_VERSION_FIELD_NUMBER: _ClassVar[int]
    MANIFEST_FIELD_NUMBER: _ClassVar[int]
    CODE_FIELD_NUMBER: _ClassVar[int]
    SETTINGS_FORM_FIELD_NUMBER: _ClassVar[int]
    MONEY_CARD_FIELD_NUMBER: _ClassVar[int]
    FLOW_FIELD_NUMBER: _ClassVar[int]
    BACKTEST_FIELD_NUMBER: _ClassVar[int]
    FORKS_FIELD_NUMBER: _ClassVar[int]
    FORKED_FROM_FIELD_NUMBER: _ClassVar[int]
    listing_id: int
    title: str
    description: str
    tags: _containers.RepeatedScalarFieldContainer[StrategyTag]
    markets: _containers.RepeatedScalarFieldContainer[str]
    author_username: str
    published_at: _timestamp_pb2.Timestamp
    version_id: str
    runtime_version: str
    manifest: _struct_pb2.Struct
    code: str
    settings_form: _containers.RepeatedCompositeFieldContainer[SettingField]
    money_card: MoneyCard
    flow: StrategyFlow
    backtest: CommunityBacktest
    forks: int
    forked_from: CommunityForkSource
    def __init__(self, listing_id: _Optional[int] = ..., title: _Optional[str] = ..., description: _Optional[str] = ..., tags: _Optional[_Iterable[_Union[StrategyTag, str]]] = ..., markets: _Optional[_Iterable[str]] = ..., author_username: _Optional[str] = ..., published_at: _Optional[_Union[datetime.datetime, _timestamp_pb2.Timestamp, _Mapping]] = ..., version_id: _Optional[str] = ..., runtime_version: _Optional[str] = ..., manifest: _Optional[_Union[_struct_pb2.Struct, _Mapping]] = ..., code: _Optional[str] = ..., settings_form: _Optional[_Iterable[_Union[SettingField, _Mapping]]] = ..., money_card: _Optional[_Union[MoneyCard, _Mapping]] = ..., flow: _Optional[_Union[StrategyFlow, _Mapping]] = ..., backtest: _Optional[_Union[CommunityBacktest, _Mapping]] = ..., forks: _Optional[int] = ..., forked_from: _Optional[_Union[CommunityForkSource, _Mapping]] = ...) -> None: ...

class PublishStrategyVersionRequest(_message.Message):
    __slots__ = ("strategy_id", "version_id", "title", "description", "tags", "idempotency_key")
    STRATEGY_ID_FIELD_NUMBER: _ClassVar[int]
    VERSION_ID_FIELD_NUMBER: _ClassVar[int]
    TITLE_FIELD_NUMBER: _ClassVar[int]
    DESCRIPTION_FIELD_NUMBER: _ClassVar[int]
    TAGS_FIELD_NUMBER: _ClassVar[int]
    IDEMPOTENCY_KEY_FIELD_NUMBER: _ClassVar[int]
    strategy_id: int
    version_id: str
    title: str
    description: str
    tags: _containers.RepeatedScalarFieldContainer[StrategyTag]
    idempotency_key: str
    def __init__(self, strategy_id: _Optional[int] = ..., version_id: _Optional[str] = ..., title: _Optional[str] = ..., description: _Optional[str] = ..., tags: _Optional[_Iterable[_Union[StrategyTag, str]]] = ..., idempotency_key: _Optional[str] = ...) -> None: ...

class PublishStrategyVersionResponse(_message.Message):
    __slots__ = ("listing",)
    LISTING_FIELD_NUMBER: _ClassVar[int]
    listing: StrategyListing
    def __init__(self, listing: _Optional[_Union[StrategyListing, _Mapping]] = ...) -> None: ...

class UnpublishStrategyRequest(_message.Message):
    __slots__ = ("listing_id",)
    LISTING_ID_FIELD_NUMBER: _ClassVar[int]
    listing_id: int
    def __init__(self, listing_id: _Optional[int] = ...) -> None: ...

class UnpublishStrategyResponse(_message.Message):
    __slots__ = ("listing",)
    LISTING_FIELD_NUMBER: _ClassVar[int]
    listing: StrategyListing
    def __init__(self, listing: _Optional[_Union[StrategyListing, _Mapping]] = ...) -> None: ...

class ListCommunityStrategiesRequest(_message.Message):
    __slots__ = ("tags", "markets", "limit", "page_token")
    TAGS_FIELD_NUMBER: _ClassVar[int]
    MARKETS_FIELD_NUMBER: _ClassVar[int]
    LIMIT_FIELD_NUMBER: _ClassVar[int]
    PAGE_TOKEN_FIELD_NUMBER: _ClassVar[int]
    tags: _containers.RepeatedScalarFieldContainer[StrategyTag]
    markets: _containers.RepeatedScalarFieldContainer[str]
    limit: int
    page_token: str
    def __init__(self, tags: _Optional[_Iterable[_Union[StrategyTag, str]]] = ..., markets: _Optional[_Iterable[str]] = ..., limit: _Optional[int] = ..., page_token: _Optional[str] = ...) -> None: ...

class ListCommunityStrategiesResponse(_message.Message):
    __slots__ = ("strategies", "next_page_token")
    STRATEGIES_FIELD_NUMBER: _ClassVar[int]
    NEXT_PAGE_TOKEN_FIELD_NUMBER: _ClassVar[int]
    strategies: _containers.RepeatedCompositeFieldContainer[CommunityStrategySummary]
    next_page_token: str
    def __init__(self, strategies: _Optional[_Iterable[_Union[CommunityStrategySummary, _Mapping]]] = ..., next_page_token: _Optional[str] = ...) -> None: ...

class ForkStrategyRequest(_message.Message):
    __slots__ = ("listing_id", "name", "idempotency_key")
    LISTING_ID_FIELD_NUMBER: _ClassVar[int]
    NAME_FIELD_NUMBER: _ClassVar[int]
    IDEMPOTENCY_KEY_FIELD_NUMBER: _ClassVar[int]
    listing_id: int
    name: str
    idempotency_key: str
    def __init__(self, listing_id: _Optional[int] = ..., name: _Optional[str] = ..., idempotency_key: _Optional[str] = ...) -> None: ...

class ForkStrategyResponse(_message.Message):
    __slots__ = ("strategy", "version")
    STRATEGY_FIELD_NUMBER: _ClassVar[int]
    VERSION_FIELD_NUMBER: _ClassVar[int]
    strategy: Strategy
    version: VersionValidation
    def __init__(self, strategy: _Optional[_Union[Strategy, _Mapping]] = ..., version: _Optional[_Union[VersionValidation, _Mapping]] = ...) -> None: ...

class ReportCommunityStrategyRequest(_message.Message):
    __slots__ = ("listing_id", "version_id", "reason", "note")
    LISTING_ID_FIELD_NUMBER: _ClassVar[int]
    VERSION_ID_FIELD_NUMBER: _ClassVar[int]
    REASON_FIELD_NUMBER: _ClassVar[int]
    NOTE_FIELD_NUMBER: _ClassVar[int]
    listing_id: int
    version_id: str
    reason: ReportReason
    note: str
    def __init__(self, listing_id: _Optional[int] = ..., version_id: _Optional[str] = ..., reason: _Optional[_Union[ReportReason, str]] = ..., note: _Optional[str] = ...) -> None: ...

class ReportCommunityStrategyResponse(_message.Message):
    __slots__ = ("reported_at",)
    REPORTED_AT_FIELD_NUMBER: _ClassVar[int]
    reported_at: _timestamp_pb2.Timestamp
    def __init__(self, reported_at: _Optional[_Union[datetime.datetime, _timestamp_pb2.Timestamp, _Mapping]] = ...) -> None: ...

class GetCommunityStrategyRequest(_message.Message):
    __slots__ = ("listing_id",)
    LISTING_ID_FIELD_NUMBER: _ClassVar[int]
    listing_id: int
    def __init__(self, listing_id: _Optional[int] = ...) -> None: ...

class GetCommunityStrategyResponse(_message.Message):
    __slots__ = ("strategy",)
    STRATEGY_FIELD_NUMBER: _ClassVar[int]
    strategy: CommunityStrategy
    def __init__(self, strategy: _Optional[_Union[CommunityStrategy, _Mapping]] = ...) -> None: ...

class GetStrategyFilmRequest(_message.Message):
    __slots__ = ("version_id", "settings")
    VERSION_ID_FIELD_NUMBER: _ClassVar[int]
    SETTINGS_FIELD_NUMBER: _ClassVar[int]
    version_id: str
    settings: _containers.RepeatedCompositeFieldContainer[SettingInput]
    def __init__(self, version_id: _Optional[str] = ..., settings: _Optional[_Iterable[_Union[SettingInput, _Mapping]]] = ...) -> None: ...

class GetStrategyFilmResponse(_message.Message):
    __slots__ = ("film",)
    FILM_FIELD_NUMBER: _ClassVar[int]
    film: StrategyFilm
    def __init__(self, film: _Optional[_Union[StrategyFilm, _Mapping]] = ...) -> None: ...

class GetStrategyTemplateFilmRequest(_message.Message):
    __slots__ = ("template_id", "settings")
    TEMPLATE_ID_FIELD_NUMBER: _ClassVar[int]
    SETTINGS_FIELD_NUMBER: _ClassVar[int]
    template_id: str
    settings: _containers.RepeatedCompositeFieldContainer[SettingInput]
    def __init__(self, template_id: _Optional[str] = ..., settings: _Optional[_Iterable[_Union[SettingInput, _Mapping]]] = ...) -> None: ...

class GetStrategyTemplateFilmResponse(_message.Message):
    __slots__ = ("film",)
    FILM_FIELD_NUMBER: _ClassVar[int]
    film: StrategyFilm
    def __init__(self, film: _Optional[_Union[StrategyFilm, _Mapping]] = ...) -> None: ...

class GetCommunityStrategyFilmRequest(_message.Message):
    __slots__ = ("listing_id",)
    LISTING_ID_FIELD_NUMBER: _ClassVar[int]
    listing_id: int
    def __init__(self, listing_id: _Optional[int] = ...) -> None: ...

class GetCommunityStrategyFilmResponse(_message.Message):
    __slots__ = ("film",)
    FILM_FIELD_NUMBER: _ClassVar[int]
    film: StrategyFilm
    def __init__(self, film: _Optional[_Union[StrategyFilm, _Mapping]] = ...) -> None: ...

class StrategyFilm(_message.Message):
    __slots__ = ("status", "absent_reason", "version_id", "effective_settings", "default_settings_film", "film_id", "format", "data", "scenes")
    class Status(int, metaclass=_enum_type_wrapper.EnumTypeWrapper):
        __slots__ = ()
        STATUS_UNSPECIFIED: _ClassVar[StrategyFilm.Status]
        READY: _ClassVar[StrategyFilm.Status]
        PREPARING: _ClassVar[StrategyFilm.Status]
        ABSENT: _ClassVar[StrategyFilm.Status]
    STATUS_UNSPECIFIED: StrategyFilm.Status
    READY: StrategyFilm.Status
    PREPARING: StrategyFilm.Status
    ABSENT: StrategyFilm.Status
    class AbsentReason(int, metaclass=_enum_type_wrapper.EnumTypeWrapper):
        __slots__ = ()
        ABSENT_REASON_UNSPECIFIED: _ClassVar[StrategyFilm.AbsentReason]
        NOT_STARTED: _ClassVar[StrategyFilm.AbsentReason]
        VERSION_NOT_READY: _ClassVar[StrategyFilm.AbsentReason]
        SETTINGS_INCOMPLETE: _ClassVar[StrategyFilm.AbsentReason]
        CANNOT_BE_SIMULATED: _ClassVar[StrategyFilm.AbsentReason]
        NO_ACTION_ON_ANY_PATH: _ClassVar[StrategyFilm.AbsentReason]
        FILM_CHECK_FAILED: _ClassVar[StrategyFilm.AbsentReason]
        TOO_LARGE: _ClassVar[StrategyFilm.AbsentReason]
        TIMED_OUT: _ClassVar[StrategyFilm.AbsentReason]
        CHECKS_NOT_PASSED: _ClassVar[StrategyFilm.AbsentReason]
        NARRATION_FAILED: _ClassVar[StrategyFilm.AbsentReason]
        DAILY_LIMIT: _ClassVar[StrategyFilm.AbsentReason]
        FILM_FAILED: _ClassVar[StrategyFilm.AbsentReason]
        SETTINGS_UNSUPPORTED: _ClassVar[StrategyFilm.AbsentReason]
    ABSENT_REASON_UNSPECIFIED: StrategyFilm.AbsentReason
    NOT_STARTED: StrategyFilm.AbsentReason
    VERSION_NOT_READY: StrategyFilm.AbsentReason
    SETTINGS_INCOMPLETE: StrategyFilm.AbsentReason
    CANNOT_BE_SIMULATED: StrategyFilm.AbsentReason
    NO_ACTION_ON_ANY_PATH: StrategyFilm.AbsentReason
    FILM_CHECK_FAILED: StrategyFilm.AbsentReason
    TOO_LARGE: StrategyFilm.AbsentReason
    TIMED_OUT: StrategyFilm.AbsentReason
    CHECKS_NOT_PASSED: StrategyFilm.AbsentReason
    NARRATION_FAILED: StrategyFilm.AbsentReason
    DAILY_LIMIT: StrategyFilm.AbsentReason
    FILM_FAILED: StrategyFilm.AbsentReason
    SETTINGS_UNSUPPORTED: StrategyFilm.AbsentReason
    STATUS_FIELD_NUMBER: _ClassVar[int]
    ABSENT_REASON_FIELD_NUMBER: _ClassVar[int]
    VERSION_ID_FIELD_NUMBER: _ClassVar[int]
    EFFECTIVE_SETTINGS_FIELD_NUMBER: _ClassVar[int]
    DEFAULT_SETTINGS_FILM_FIELD_NUMBER: _ClassVar[int]
    FILM_ID_FIELD_NUMBER: _ClassVar[int]
    FORMAT_FIELD_NUMBER: _ClassVar[int]
    DATA_FIELD_NUMBER: _ClassVar[int]
    SCENES_FIELD_NUMBER: _ClassVar[int]
    status: StrategyFilm.Status
    absent_reason: StrategyFilm.AbsentReason
    version_id: str
    effective_settings: _containers.RepeatedCompositeFieldContainer[SettingValue]
    default_settings_film: bool
    film_id: str
    format: int
    data: FilmData
    scenes: _containers.RepeatedCompositeFieldContainer[FilmScene]
    def __init__(self, status: _Optional[_Union[StrategyFilm.Status, str]] = ..., absent_reason: _Optional[_Union[StrategyFilm.AbsentReason, str]] = ..., version_id: _Optional[str] = ..., effective_settings: _Optional[_Iterable[_Union[SettingValue, _Mapping]]] = ..., default_settings_film: _Optional[bool] = ..., film_id: _Optional[str] = ..., format: _Optional[int] = ..., data: _Optional[_Union[FilmData, _Mapping]] = ..., scenes: _Optional[_Iterable[_Union[FilmScene, _Mapping]]] = ...) -> None: ...

class FilmScene(_message.Message):
    __slots__ = ("caption", "cue", "icon", "title", "duration_ms", "voice", "hook", "watch", "rule", "trade_moment", "fast_forward", "stretch", "primer", "close_up", "decision", "recap")
    class Icon(int, metaclass=_enum_type_wrapper.EnumTypeWrapper):
        __slots__ = ()
        ICON_UNSPECIFIED: _ClassVar[FilmScene.Icon]
        BOT: _ClassVar[FilmScene.Icon]
        WATCH: _ClassVar[FilmScene.Icon]
        DIP: _ClassVar[FilmScene.Icon]
        RISE: _ClassVar[FilmScene.Icon]
        FALL: _ClassVar[FilmScene.Icon]
        BUY: _ClassVar[FilmScene.Icon]
        SELL: _ClassVar[FilmScene.Icon]
        SWITCH: _ClassVar[FilmScene.Icon]
        ZONE: _ClassVar[FilmScene.Icon]
        CLOCK: _ClassVar[FilmScene.Icon]
        FAST: _ClassVar[FilmScene.Icon]
        WARNING: _ClassVar[FilmScene.Icon]
        SHIELD: _ClassVar[FilmScene.Icon]
        LOOP: _ClassVar[FilmScene.Icon]
        CROWN: _ClassVar[FilmScene.Icon]
        CASH: _ClassVar[FilmScene.Icon]
        BOLT: _ClassVar[FilmScene.Icon]
        FLAG: _ClassVar[FilmScene.Icon]
    ICON_UNSPECIFIED: FilmScene.Icon
    BOT: FilmScene.Icon
    WATCH: FilmScene.Icon
    DIP: FilmScene.Icon
    RISE: FilmScene.Icon
    FALL: FilmScene.Icon
    BUY: FilmScene.Icon
    SELL: FilmScene.Icon
    SWITCH: FilmScene.Icon
    ZONE: FilmScene.Icon
    CLOCK: FilmScene.Icon
    FAST: FilmScene.Icon
    WARNING: FilmScene.Icon
    SHIELD: FilmScene.Icon
    LOOP: FilmScene.Icon
    CROWN: FilmScene.Icon
    CASH: FilmScene.Icon
    BOLT: FilmScene.Icon
    FLAG: FilmScene.Icon
    CAPTION_FIELD_NUMBER: _ClassVar[int]
    CUE_FIELD_NUMBER: _ClassVar[int]
    ICON_FIELD_NUMBER: _ClassVar[int]
    TITLE_FIELD_NUMBER: _ClassVar[int]
    DURATION_MS_FIELD_NUMBER: _ClassVar[int]
    VOICE_FIELD_NUMBER: _ClassVar[int]
    HOOK_FIELD_NUMBER: _ClassVar[int]
    WATCH_FIELD_NUMBER: _ClassVar[int]
    RULE_FIELD_NUMBER: _ClassVar[int]
    TRADE_MOMENT_FIELD_NUMBER: _ClassVar[int]
    FAST_FORWARD_FIELD_NUMBER: _ClassVar[int]
    STRETCH_FIELD_NUMBER: _ClassVar[int]
    PRIMER_FIELD_NUMBER: _ClassVar[int]
    CLOSE_UP_FIELD_NUMBER: _ClassVar[int]
    DECISION_FIELD_NUMBER: _ClassVar[int]
    RECAP_FIELD_NUMBER: _ClassVar[int]
    caption: str
    cue: str
    icon: FilmScene.Icon
    title: str
    duration_ms: int
    voice: FilmVoice
    hook: FilmHookScene
    watch: FilmWatchScene
    rule: FilmRuleScene
    trade_moment: FilmTradeMomentScene
    fast_forward: FilmFastForwardScene
    stretch: FilmStretchScene
    primer: FilmPrimerScene
    close_up: FilmCloseUpScene
    decision: FilmDecisionScene
    recap: FilmRecapScene
    def __init__(self, caption: _Optional[str] = ..., cue: _Optional[str] = ..., icon: _Optional[_Union[FilmScene.Icon, str]] = ..., title: _Optional[str] = ..., duration_ms: _Optional[int] = ..., voice: _Optional[_Union[FilmVoice, _Mapping]] = ..., hook: _Optional[_Union[FilmHookScene, _Mapping]] = ..., watch: _Optional[_Union[FilmWatchScene, _Mapping]] = ..., rule: _Optional[_Union[FilmRuleScene, _Mapping]] = ..., trade_moment: _Optional[_Union[FilmTradeMomentScene, _Mapping]] = ..., fast_forward: _Optional[_Union[FilmFastForwardScene, _Mapping]] = ..., stretch: _Optional[_Union[FilmStretchScene, _Mapping]] = ..., primer: _Optional[_Union[FilmPrimerScene, _Mapping]] = ..., close_up: _Optional[_Union[FilmCloseUpScene, _Mapping]] = ..., decision: _Optional[_Union[FilmDecisionScene, _Mapping]] = ..., recap: _Optional[_Union[FilmRecapScene, _Mapping]] = ...) -> None: ...

class FilmHookScene(_message.Message):
    __slots__ = ("pictures",)
    PICTURES_FIELD_NUMBER: _ClassVar[int]
    pictures: _containers.RepeatedCompositeFieldContainer[FilmHookPicture]
    def __init__(self, pictures: _Optional[_Iterable[_Union[FilmHookPicture, _Mapping]]] = ...) -> None: ...

class FilmHookPicture(_message.Message):
    __slots__ = ("icon", "coin", "label")
    ICON_FIELD_NUMBER: _ClassVar[int]
    COIN_FIELD_NUMBER: _ClassVar[int]
    LABEL_FIELD_NUMBER: _ClassVar[int]
    icon: FilmScene.Icon
    coin: str
    label: str
    def __init__(self, icon: _Optional[_Union[FilmScene.Icon, str]] = ..., coin: _Optional[str] = ..., label: _Optional[str] = ...) -> None: ...

class FilmWatchScene(_message.Message):
    __slots__ = ("pane", "series_ids", "level_ids", "range", "near_step_id", "tight", "sizing_step_id")
    PANE_FIELD_NUMBER: _ClassVar[int]
    SERIES_IDS_FIELD_NUMBER: _ClassVar[int]
    LEVEL_IDS_FIELD_NUMBER: _ClassVar[int]
    RANGE_FIELD_NUMBER: _ClassVar[int]
    NEAR_STEP_ID_FIELD_NUMBER: _ClassVar[int]
    TIGHT_FIELD_NUMBER: _ClassVar[int]
    SIZING_STEP_ID_FIELD_NUMBER: _ClassVar[int]
    pane: FilmPane
    series_ids: _containers.RepeatedScalarFieldContainer[str]
    level_ids: _containers.RepeatedScalarFieldContainer[str]
    range: bool
    near_step_id: str
    tight: bool
    sizing_step_id: str
    def __init__(self, pane: _Optional[_Union[FilmPane, str]] = ..., series_ids: _Optional[_Iterable[str]] = ..., level_ids: _Optional[_Iterable[str]] = ..., range: _Optional[bool] = ..., near_step_id: _Optional[str] = ..., tight: _Optional[bool] = ..., sizing_step_id: _Optional[str] = ...) -> None: ...

class FilmRuleScene(_message.Message):
    __slots__ = ("pane", "level_id", "side", "tone", "held")
    class Side(int, metaclass=_enum_type_wrapper.EnumTypeWrapper):
        __slots__ = ()
        SIDE_UNSPECIFIED: _ClassVar[FilmRuleScene.Side]
        ABOVE: _ClassVar[FilmRuleScene.Side]
        BELOW: _ClassVar[FilmRuleScene.Side]
    SIDE_UNSPECIFIED: FilmRuleScene.Side
    ABOVE: FilmRuleScene.Side
    BELOW: FilmRuleScene.Side
    class Tone(int, metaclass=_enum_type_wrapper.EnumTypeWrapper):
        __slots__ = ()
        TONE_UNSPECIFIED: _ClassVar[FilmRuleScene.Tone]
        BUY: _ClassVar[FilmRuleScene.Tone]
        SELL: _ClassVar[FilmRuleScene.Tone]
        NEUTRAL: _ClassVar[FilmRuleScene.Tone]
    TONE_UNSPECIFIED: FilmRuleScene.Tone
    BUY: FilmRuleScene.Tone
    SELL: FilmRuleScene.Tone
    NEUTRAL: FilmRuleScene.Tone
    PANE_FIELD_NUMBER: _ClassVar[int]
    LEVEL_ID_FIELD_NUMBER: _ClassVar[int]
    SIDE_FIELD_NUMBER: _ClassVar[int]
    TONE_FIELD_NUMBER: _ClassVar[int]
    HELD_FIELD_NUMBER: _ClassVar[int]
    pane: FilmPane
    level_id: str
    side: FilmRuleScene.Side
    tone: FilmRuleScene.Tone
    held: bool
    def __init__(self, pane: _Optional[_Union[FilmPane, str]] = ..., level_id: _Optional[str] = ..., side: _Optional[_Union[FilmRuleScene.Side, str]] = ..., tone: _Optional[_Union[FilmRuleScene.Tone, str]] = ..., held: _Optional[bool] = ...) -> None: ...

class FilmTradeMomentScene(_message.Message):
    __slots__ = ("pane", "step_id", "lead_step_id", "tight", "does")
    class Does(int, metaclass=_enum_type_wrapper.EnumTypeWrapper):
        __slots__ = ()
        DOES_UNSPECIFIED: _ClassVar[FilmTradeMomentScene.Does]
        BUY: _ClassVar[FilmTradeMomentScene.Does]
        SELL: _ClassVar[FilmTradeMomentScene.Does]
        STOP_LOSS: _ClassVar[FilmTradeMomentScene.Does]
        TAKE_PROFIT: _ClassVar[FilmTradeMomentScene.Does]
    DOES_UNSPECIFIED: FilmTradeMomentScene.Does
    BUY: FilmTradeMomentScene.Does
    SELL: FilmTradeMomentScene.Does
    STOP_LOSS: FilmTradeMomentScene.Does
    TAKE_PROFIT: FilmTradeMomentScene.Does
    PANE_FIELD_NUMBER: _ClassVar[int]
    STEP_ID_FIELD_NUMBER: _ClassVar[int]
    LEAD_STEP_ID_FIELD_NUMBER: _ClassVar[int]
    TIGHT_FIELD_NUMBER: _ClassVar[int]
    DOES_FIELD_NUMBER: _ClassVar[int]
    pane: FilmPane
    step_id: str
    lead_step_id: str
    tight: bool
    does: FilmTradeMomentScene.Does
    def __init__(self, pane: _Optional[_Union[FilmPane, str]] = ..., step_id: _Optional[str] = ..., lead_step_id: _Optional[str] = ..., tight: _Optional[bool] = ..., does: _Optional[_Union[FilmTradeMomentScene.Does, str]] = ...) -> None: ...

class FilmFastForwardScene(_message.Message):
    __slots__ = ("pane",)
    PANE_FIELD_NUMBER: _ClassVar[int]
    pane: FilmPane
    def __init__(self, pane: _Optional[_Union[FilmPane, str]] = ...) -> None: ...

class FilmStretchScene(_message.Message):
    __slots__ = ("pane", "stretch_id", "figure", "limit")
    class Figure(int, metaclass=_enum_type_wrapper.EnumTypeWrapper):
        __slots__ = ()
        FIGURE_UNSPECIFIED: _ClassVar[FilmStretchScene.Figure]
        CHANGE: _ClassVar[FilmStretchScene.Figure]
        LENGTH: _ClassVar[FilmStretchScene.Figure]
    FIGURE_UNSPECIFIED: FilmStretchScene.Figure
    CHANGE: FilmStretchScene.Figure
    LENGTH: FilmStretchScene.Figure
    class Limit(int, metaclass=_enum_type_wrapper.EnumTypeWrapper):
        __slots__ = ()
        LIMIT_UNSPECIFIED: _ClassVar[FilmStretchScene.Limit]
        STOP_LOSS: _ClassVar[FilmStretchScene.Limit]
        NO_STOP_LOSS: _ClassVar[FilmStretchScene.Limit]
    LIMIT_UNSPECIFIED: FilmStretchScene.Limit
    STOP_LOSS: FilmStretchScene.Limit
    NO_STOP_LOSS: FilmStretchScene.Limit
    PANE_FIELD_NUMBER: _ClassVar[int]
    STRETCH_ID_FIELD_NUMBER: _ClassVar[int]
    FIGURE_FIELD_NUMBER: _ClassVar[int]
    LIMIT_FIELD_NUMBER: _ClassVar[int]
    pane: FilmPane
    stretch_id: str
    figure: FilmStretchScene.Figure
    limit: FilmStretchScene.Limit
    def __init__(self, pane: _Optional[_Union[FilmPane, str]] = ..., stretch_id: _Optional[str] = ..., figure: _Optional[_Union[FilmStretchScene.Figure, str]] = ..., limit: _Optional[_Union[FilmStretchScene.Limit, str]] = ...) -> None: ...

class FilmPrimerScene(_message.Message):
    __slots__ = ("primer",)
    class Primer(int, metaclass=_enum_type_wrapper.EnumTypeWrapper):
        __slots__ = ()
        PRIMER_UNSPECIFIED: _ClassVar[FilmPrimerScene.Primer]
        MARKET_ORDER: _ClassVar[FilmPrimerScene.Primer]
        LIMIT_ORDER: _ClassVar[FilmPrimerScene.Primer]
        TAKE_PROFIT: _ClassVar[FilmPrimerScene.Primer]
        STOP_LOSS: _ClassVar[FilmPrimerScene.Primer]
        TRAILING_STOP: _ClassVar[FilmPrimerScene.Primer]
        OCO: _ClassVar[FilmPrimerScene.Primer]
        AVERAGE_PRICE: _ClassVar[FilmPrimerScene.Primer]
        SHORT: _ClassVar[FilmPrimerScene.Primer]
        FUNDING: _ClassVar[FilmPrimerScene.Primer]
    PRIMER_UNSPECIFIED: FilmPrimerScene.Primer
    MARKET_ORDER: FilmPrimerScene.Primer
    LIMIT_ORDER: FilmPrimerScene.Primer
    TAKE_PROFIT: FilmPrimerScene.Primer
    STOP_LOSS: FilmPrimerScene.Primer
    TRAILING_STOP: FilmPrimerScene.Primer
    OCO: FilmPrimerScene.Primer
    AVERAGE_PRICE: FilmPrimerScene.Primer
    SHORT: FilmPrimerScene.Primer
    FUNDING: FilmPrimerScene.Primer
    PRIMER_FIELD_NUMBER: _ClassVar[int]
    primer: FilmPrimerScene.Primer
    def __init__(self, primer: _Optional[_Union[FilmPrimerScene.Primer, str]] = ...) -> None: ...

class FilmCloseUpScene(_message.Message):
    __slots__ = ("step_id",)
    STEP_ID_FIELD_NUMBER: _ClassVar[int]
    step_id: str
    def __init__(self, step_id: _Optional[str] = ...) -> None: ...

class FilmDecisionScene(_message.Message):
    __slots__ = ("step_id", "readings")
    STEP_ID_FIELD_NUMBER: _ClassVar[int]
    READINGS_FIELD_NUMBER: _ClassVar[int]
    step_id: str
    readings: _containers.RepeatedCompositeFieldContainer[FilmReading]
    def __init__(self, step_id: _Optional[str] = ..., readings: _Optional[_Iterable[_Union[FilmReading, _Mapping]]] = ...) -> None: ...

class FilmReading(_message.Message):
    __slots__ = ("label", "value_key", "limit_key", "pass_key", "bound", "unit")
    class Bound(int, metaclass=_enum_type_wrapper.EnumTypeWrapper):
        __slots__ = ()
        BOUND_UNSPECIFIED: _ClassVar[FilmReading.Bound]
        AT_MOST: _ClassVar[FilmReading.Bound]
        AT_LEAST: _ClassVar[FilmReading.Bound]
    BOUND_UNSPECIFIED: FilmReading.Bound
    AT_MOST: FilmReading.Bound
    AT_LEAST: FilmReading.Bound
    class Unit(int, metaclass=_enum_type_wrapper.EnumTypeWrapper):
        __slots__ = ()
        UNIT_UNSPECIFIED: _ClassVar[FilmReading.Unit]
        BPS: _ClassVar[FilmReading.Unit]
        PERCENT: _ClassVar[FilmReading.Unit]
    UNIT_UNSPECIFIED: FilmReading.Unit
    BPS: FilmReading.Unit
    PERCENT: FilmReading.Unit
    LABEL_FIELD_NUMBER: _ClassVar[int]
    VALUE_KEY_FIELD_NUMBER: _ClassVar[int]
    LIMIT_KEY_FIELD_NUMBER: _ClassVar[int]
    PASS_KEY_FIELD_NUMBER: _ClassVar[int]
    BOUND_FIELD_NUMBER: _ClassVar[int]
    UNIT_FIELD_NUMBER: _ClassVar[int]
    label: str
    value_key: str
    limit_key: str
    pass_key: str
    bound: FilmReading.Bound
    unit: FilmReading.Unit
    def __init__(self, label: _Optional[str] = ..., value_key: _Optional[str] = ..., limit_key: _Optional[str] = ..., pass_key: _Optional[str] = ..., bound: _Optional[_Union[FilmReading.Bound, str]] = ..., unit: _Optional[_Union[FilmReading.Unit, str]] = ...) -> None: ...

class FilmRecapScene(_message.Message):
    __slots__ = ()
    def __init__(self) -> None: ...

class FilmVoice(_message.Message):
    __slots__ = ("url", "url_expires_at", "start_ms", "duration_ms", "word_start_ms", "word_end_ms")
    URL_FIELD_NUMBER: _ClassVar[int]
    URL_EXPIRES_AT_FIELD_NUMBER: _ClassVar[int]
    START_MS_FIELD_NUMBER: _ClassVar[int]
    DURATION_MS_FIELD_NUMBER: _ClassVar[int]
    WORD_START_MS_FIELD_NUMBER: _ClassVar[int]
    WORD_END_MS_FIELD_NUMBER: _ClassVar[int]
    url: str
    url_expires_at: _timestamp_pb2.Timestamp
    start_ms: int
    duration_ms: int
    word_start_ms: _containers.RepeatedScalarFieldContainer[int]
    word_end_ms: _containers.RepeatedScalarFieldContainer[int]
    def __init__(self, url: _Optional[str] = ..., url_expires_at: _Optional[_Union[datetime.datetime, _timestamp_pb2.Timestamp, _Mapping]] = ..., start_ms: _Optional[int] = ..., duration_ms: _Optional[int] = ..., word_start_ms: _Optional[_Iterable[int]] = ..., word_end_ms: _Optional[_Iterable[int]] = ...) -> None: ...

class FilmData(_message.Message):
    __slots__ = ("start_time", "end_time", "slots", "markets", "charts", "lines", "lines_left_out", "levels", "levels_left_out", "marks", "mark_counts", "steps", "biggest_fall", "longest_wait", "best_run", "biggest_held_fall", "recap", "stop_state", "risks", "coins", "checks", "not_shown", "tape", "bars")
    class StopState(int, metaclass=_enum_type_wrapper.EnumTypeWrapper):
        __slots__ = ()
        STOP_STATE_UNSPECIFIED: _ClassVar[FilmData.StopState]
        SEEN: _ClassVar[FilmData.StopState]
        NONE: _ClassVar[FilmData.StopState]
        UNKNOWN: _ClassVar[FilmData.StopState]
        BOT_RUN: _ClassVar[FilmData.StopState]
    STOP_STATE_UNSPECIFIED: FilmData.StopState
    SEEN: FilmData.StopState
    NONE: FilmData.StopState
    UNKNOWN: FilmData.StopState
    BOT_RUN: FilmData.StopState
    class Risk(int, metaclass=_enum_type_wrapper.EnumTypeWrapper):
        __slots__ = ()
        RISK_UNSPECIFIED: _ClassVar[FilmData.Risk]
        FELL_WHILE_HOLDING: _ClassVar[FilmData.Risk]
        FEES_ATE_THE_GAIN: _ClassVar[FilmData.Risk]
        NO_STOP: _ClassVar[FilmData.Risk]
        LONG_WAITS: _ClassVar[FilmData.Risk]
        STOPPED_OUT_AT_A_LOSS: _ClassVar[FilmData.Risk]
    RISK_UNSPECIFIED: FilmData.Risk
    FELL_WHILE_HOLDING: FilmData.Risk
    FEES_ATE_THE_GAIN: FilmData.Risk
    NO_STOP: FilmData.Risk
    LONG_WAITS: FilmData.Risk
    STOPPED_OUT_AT_A_LOSS: FilmData.Risk
    START_TIME_FIELD_NUMBER: _ClassVar[int]
    END_TIME_FIELD_NUMBER: _ClassVar[int]
    SLOTS_FIELD_NUMBER: _ClassVar[int]
    MARKETS_FIELD_NUMBER: _ClassVar[int]
    CHARTS_FIELD_NUMBER: _ClassVar[int]
    LINES_FIELD_NUMBER: _ClassVar[int]
    LINES_LEFT_OUT_FIELD_NUMBER: _ClassVar[int]
    LEVELS_FIELD_NUMBER: _ClassVar[int]
    LEVELS_LEFT_OUT_FIELD_NUMBER: _ClassVar[int]
    MARKS_FIELD_NUMBER: _ClassVar[int]
    MARK_COUNTS_FIELD_NUMBER: _ClassVar[int]
    STEPS_FIELD_NUMBER: _ClassVar[int]
    BIGGEST_FALL_FIELD_NUMBER: _ClassVar[int]
    LONGEST_WAIT_FIELD_NUMBER: _ClassVar[int]
    BEST_RUN_FIELD_NUMBER: _ClassVar[int]
    BIGGEST_HELD_FALL_FIELD_NUMBER: _ClassVar[int]
    RECAP_FIELD_NUMBER: _ClassVar[int]
    STOP_STATE_FIELD_NUMBER: _ClassVar[int]
    RISKS_FIELD_NUMBER: _ClassVar[int]
    COINS_FIELD_NUMBER: _ClassVar[int]
    CHECKS_FIELD_NUMBER: _ClassVar[int]
    NOT_SHOWN_FIELD_NUMBER: _ClassVar[int]
    TAPE_FIELD_NUMBER: _ClassVar[int]
    BARS_FIELD_NUMBER: _ClassVar[int]
    start_time: _timestamp_pb2.Timestamp
    end_time: _timestamp_pb2.Timestamp
    slots: int
    markets: _containers.RepeatedScalarFieldContainer[str]
    charts: _containers.RepeatedCompositeFieldContainer[FilmChart]
    lines: _containers.RepeatedCompositeFieldContainer[FilmLine]
    lines_left_out: int
    levels: _containers.RepeatedCompositeFieldContainer[FilmLevel]
    levels_left_out: int
    marks: _containers.RepeatedCompositeFieldContainer[FilmMark]
    mark_counts: _containers.RepeatedCompositeFieldContainer[FilmMarkCount]
    steps: _containers.RepeatedCompositeFieldContainer[FilmStep]
    biggest_fall: FilmStretch
    longest_wait: FilmStretch
    best_run: FilmStretch
    biggest_held_fall: FilmHeldFall
    recap: FilmRecap
    stop_state: FilmData.StopState
    risks: _containers.RepeatedCompositeFieldContainer[FilmRisk]
    coins: _containers.RepeatedCompositeFieldContainer[FilmCoin]
    checks: _containers.RepeatedCompositeFieldContainer[StrategyEvent]
    not_shown: _containers.RepeatedCompositeFieldContainer[FilmNotShown]
    tape: FilmTape
    bars: _containers.RepeatedCompositeFieldContainer[FilmBars]
    def __init__(self, start_time: _Optional[_Union[datetime.datetime, _timestamp_pb2.Timestamp, _Mapping]] = ..., end_time: _Optional[_Union[datetime.datetime, _timestamp_pb2.Timestamp, _Mapping]] = ..., slots: _Optional[int] = ..., markets: _Optional[_Iterable[str]] = ..., charts: _Optional[_Iterable[_Union[FilmChart, _Mapping]]] = ..., lines: _Optional[_Iterable[_Union[FilmLine, _Mapping]]] = ..., lines_left_out: _Optional[int] = ..., levels: _Optional[_Iterable[_Union[FilmLevel, _Mapping]]] = ..., levels_left_out: _Optional[int] = ..., marks: _Optional[_Iterable[_Union[FilmMark, _Mapping]]] = ..., mark_counts: _Optional[_Iterable[_Union[FilmMarkCount, _Mapping]]] = ..., steps: _Optional[_Iterable[_Union[FilmStep, _Mapping]]] = ..., biggest_fall: _Optional[_Union[FilmStretch, _Mapping]] = ..., longest_wait: _Optional[_Union[FilmStretch, _Mapping]] = ..., best_run: _Optional[_Union[FilmStretch, _Mapping]] = ..., biggest_held_fall: _Optional[_Union[FilmHeldFall, _Mapping]] = ..., recap: _Optional[_Union[FilmRecap, _Mapping]] = ..., stop_state: _Optional[_Union[FilmData.StopState, str]] = ..., risks: _Optional[_Iterable[_Union[FilmRisk, _Mapping]]] = ..., coins: _Optional[_Iterable[_Union[FilmCoin, _Mapping]]] = ..., checks: _Optional[_Iterable[_Union[StrategyEvent, _Mapping]]] = ..., not_shown: _Optional[_Iterable[_Union[FilmNotShown, _Mapping]]] = ..., tape: _Optional[_Union[FilmTape, _Mapping]] = ..., bars: _Optional[_Iterable[_Union[FilmBars, _Mapping]]] = ...) -> None: ...

class FilmBars(_message.Message):
    __slots__ = ("market", "first_open_time", "bar_sec", "opens", "highs", "lows", "closes", "timeframe")
    MARKET_FIELD_NUMBER: _ClassVar[int]
    FIRST_OPEN_TIME_FIELD_NUMBER: _ClassVar[int]
    BAR_SEC_FIELD_NUMBER: _ClassVar[int]
    OPENS_FIELD_NUMBER: _ClassVar[int]
    HIGHS_FIELD_NUMBER: _ClassVar[int]
    LOWS_FIELD_NUMBER: _ClassVar[int]
    CLOSES_FIELD_NUMBER: _ClassVar[int]
    TIMEFRAME_FIELD_NUMBER: _ClassVar[int]
    market: int
    first_open_time: _timestamp_pb2.Timestamp
    bar_sec: int
    opens: _containers.RepeatedScalarFieldContainer[str]
    highs: _containers.RepeatedScalarFieldContainer[str]
    lows: _containers.RepeatedScalarFieldContainer[str]
    closes: _containers.RepeatedScalarFieldContainer[str]
    timeframe: _marketdata_pb2.Timeframe
    def __init__(self, market: _Optional[int] = ..., first_open_time: _Optional[_Union[datetime.datetime, _timestamp_pb2.Timestamp, _Mapping]] = ..., bar_sec: _Optional[int] = ..., opens: _Optional[_Iterable[str]] = ..., highs: _Optional[_Iterable[str]] = ..., lows: _Optional[_Iterable[str]] = ..., closes: _Optional[_Iterable[str]] = ..., timeframe: _Optional[_Union[_marketdata_pb2.Timeframe, str]] = ...) -> None: ...

class FilmChart(_message.Message):
    __slots__ = ("id", "line_ids")
    ID_FIELD_NUMBER: _ClassVar[int]
    LINE_IDS_FIELD_NUMBER: _ClassVar[int]
    id: str
    line_ids: _containers.RepeatedScalarFieldContainer[str]
    def __init__(self, id: _Optional[str] = ..., line_ids: _Optional[_Iterable[str]] = ...) -> None: ...

class FilmLine(_message.Message):
    __slots__ = ("id", "kind", "chart_id", "market", "indicator", "timeframe", "parameters", "extra", "drawn")
    class Kind(int, metaclass=_enum_type_wrapper.EnumTypeWrapper):
        __slots__ = ()
        KIND_UNSPECIFIED: _ClassVar[FilmLine.Kind]
        PRICE: _ClassVar[FilmLine.Kind]
        INDICATOR: _ClassVar[FilmLine.Kind]
        BALANCE: _ClassVar[FilmLine.Kind]
    KIND_UNSPECIFIED: FilmLine.Kind
    PRICE: FilmLine.Kind
    INDICATOR: FilmLine.Kind
    BALANCE: FilmLine.Kind
    ID_FIELD_NUMBER: _ClassVar[int]
    KIND_FIELD_NUMBER: _ClassVar[int]
    CHART_ID_FIELD_NUMBER: _ClassVar[int]
    MARKET_FIELD_NUMBER: _ClassVar[int]
    INDICATOR_FIELD_NUMBER: _ClassVar[int]
    TIMEFRAME_FIELD_NUMBER: _ClassVar[int]
    PARAMETERS_FIELD_NUMBER: _ClassVar[int]
    EXTRA_FIELD_NUMBER: _ClassVar[int]
    DRAWN_FIELD_NUMBER: _ClassVar[int]
    id: str
    kind: FilmLine.Kind
    chart_id: str
    market: str
    indicator: str
    timeframe: _marketdata_pb2.Timeframe
    parameters: _containers.RepeatedScalarFieldContainer[str]
    extra: str
    drawn: FilmDrawn
    def __init__(self, id: _Optional[str] = ..., kind: _Optional[_Union[FilmLine.Kind, str]] = ..., chart_id: _Optional[str] = ..., market: _Optional[str] = ..., indicator: _Optional[str] = ..., timeframe: _Optional[_Union[_marketdata_pb2.Timeframe, str]] = ..., parameters: _Optional[_Iterable[str]] = ..., extra: _Optional[str] = ..., drawn: _Optional[_Union[FilmDrawn, _Mapping]] = ...) -> None: ...

class FilmDrawn(_message.Message):
    __slots__ = ("mins", "maxs", "max_first", "at_steps", "from_slot")
    MINS_FIELD_NUMBER: _ClassVar[int]
    MAXS_FIELD_NUMBER: _ClassVar[int]
    MAX_FIRST_FIELD_NUMBER: _ClassVar[int]
    AT_STEPS_FIELD_NUMBER: _ClassVar[int]
    FROM_SLOT_FIELD_NUMBER: _ClassVar[int]
    mins: _containers.RepeatedScalarFieldContainer[str]
    maxs: _containers.RepeatedScalarFieldContainer[str]
    max_first: _containers.RepeatedScalarFieldContainer[bool]
    at_steps: _containers.RepeatedScalarFieldContainer[str]
    from_slot: int
    def __init__(self, mins: _Optional[_Iterable[str]] = ..., maxs: _Optional[_Iterable[str]] = ..., max_first: _Optional[_Iterable[bool]] = ..., at_steps: _Optional[_Iterable[str]] = ..., from_slot: _Optional[int] = ...) -> None: ...

class FilmLevel(_message.Message):
    __slots__ = ("id", "kind", "oco_leg", "market", "side", "above", "chart_id", "reason", "placed_at", "spans", "moving", "end", "ended_at", "line_id", "condition")
    class Kind(int, metaclass=_enum_type_wrapper.EnumTypeWrapper):
        __slots__ = ()
        KIND_UNSPECIFIED: _ClassVar[FilmLevel.Kind]
        WATCH: _ClassVar[FilmLevel.Kind]
        LIMIT: _ClassVar[FilmLevel.Kind]
        STOP_LOSS: _ClassVar[FilmLevel.Kind]
        TAKE_PROFIT: _ClassVar[FilmLevel.Kind]
        TRAILING_STOP: _ClassVar[FilmLevel.Kind]
        TWAP: _ClassVar[FilmLevel.Kind]
        THRESHOLD: _ClassVar[FilmLevel.Kind]
        BOT_STOP: _ClassVar[FilmLevel.Kind]
        BOT_TAKE_PROFIT: _ClassVar[FilmLevel.Kind]
    KIND_UNSPECIFIED: FilmLevel.Kind
    WATCH: FilmLevel.Kind
    LIMIT: FilmLevel.Kind
    STOP_LOSS: FilmLevel.Kind
    TAKE_PROFIT: FilmLevel.Kind
    TRAILING_STOP: FilmLevel.Kind
    TWAP: FilmLevel.Kind
    THRESHOLD: FilmLevel.Kind
    BOT_STOP: FilmLevel.Kind
    BOT_TAKE_PROFIT: FilmLevel.Kind
    class End(int, metaclass=_enum_type_wrapper.EnumTypeWrapper):
        __slots__ = ()
        END_UNSPECIFIED: _ClassVar[FilmLevel.End]
        FILLED: _ClassVar[FilmLevel.End]
        FIRED: _ClassVar[FilmLevel.End]
        COMPLETED: _ClassVar[FilmLevel.End]
        CANCELLED: _ClassVar[FilmLevel.End]
        EXPIRED: _ClassVar[FilmLevel.End]
        FAILED: _ClassVar[FilmLevel.End]
        CROSSED: _ClassVar[FilmLevel.End]
        REMOVED: _ClassVar[FilmLevel.End]
        WINDOW_END: _ClassVar[FilmLevel.End]
    END_UNSPECIFIED: FilmLevel.End
    FILLED: FilmLevel.End
    FIRED: FilmLevel.End
    COMPLETED: FilmLevel.End
    CANCELLED: FilmLevel.End
    EXPIRED: FilmLevel.End
    FAILED: FilmLevel.End
    CROSSED: FilmLevel.End
    REMOVED: FilmLevel.End
    WINDOW_END: FilmLevel.End
    ID_FIELD_NUMBER: _ClassVar[int]
    KIND_FIELD_NUMBER: _ClassVar[int]
    OCO_LEG_FIELD_NUMBER: _ClassVar[int]
    MARKET_FIELD_NUMBER: _ClassVar[int]
    SIDE_FIELD_NUMBER: _ClassVar[int]
    ABOVE_FIELD_NUMBER: _ClassVar[int]
    CHART_ID_FIELD_NUMBER: _ClassVar[int]
    REASON_FIELD_NUMBER: _ClassVar[int]
    PLACED_AT_FIELD_NUMBER: _ClassVar[int]
    SPANS_FIELD_NUMBER: _ClassVar[int]
    MOVING_FIELD_NUMBER: _ClassVar[int]
    END_FIELD_NUMBER: _ClassVar[int]
    ENDED_AT_FIELD_NUMBER: _ClassVar[int]
    LINE_ID_FIELD_NUMBER: _ClassVar[int]
    CONDITION_FIELD_NUMBER: _ClassVar[int]
    id: str
    kind: FilmLevel.Kind
    oco_leg: bool
    market: str
    side: OrderSide
    above: bool
    chart_id: str
    reason: str
    placed_at: _timestamp_pb2.Timestamp
    spans: _containers.RepeatedCompositeFieldContainer[FilmSpan]
    moving: FilmDrawn
    end: FilmLevel.End
    ended_at: _timestamp_pb2.Timestamp
    line_id: str
    condition: str
    def __init__(self, id: _Optional[str] = ..., kind: _Optional[_Union[FilmLevel.Kind, str]] = ..., oco_leg: _Optional[bool] = ..., market: _Optional[str] = ..., side: _Optional[_Union[OrderSide, str]] = ..., above: _Optional[bool] = ..., chart_id: _Optional[str] = ..., reason: _Optional[str] = ..., placed_at: _Optional[_Union[datetime.datetime, _timestamp_pb2.Timestamp, _Mapping]] = ..., spans: _Optional[_Iterable[_Union[FilmSpan, _Mapping]]] = ..., moving: _Optional[_Union[FilmDrawn, _Mapping]] = ..., end: _Optional[_Union[FilmLevel.End, str]] = ..., ended_at: _Optional[_Union[datetime.datetime, _timestamp_pb2.Timestamp, _Mapping]] = ..., line_id: _Optional[str] = ..., condition: _Optional[str] = ...) -> None: ...

class FilmSpan(_message.Message):
    __slots__ = ("start_time", "end_time", "price")
    START_TIME_FIELD_NUMBER: _ClassVar[int]
    END_TIME_FIELD_NUMBER: _ClassVar[int]
    PRICE_FIELD_NUMBER: _ClassVar[int]
    start_time: _timestamp_pb2.Timestamp
    end_time: _timestamp_pb2.Timestamp
    price: str
    def __init__(self, start_time: _Optional[_Union[datetime.datetime, _timestamp_pb2.Timestamp, _Mapping]] = ..., end_time: _Optional[_Union[datetime.datetime, _timestamp_pb2.Timestamp, _Mapping]] = ..., price: _Optional[str] = ...) -> None: ...

class FilmMark(_message.Message):
    __slots__ = ("time", "market", "side", "price", "qty", "step_id")
    TIME_FIELD_NUMBER: _ClassVar[int]
    MARKET_FIELD_NUMBER: _ClassVar[int]
    SIDE_FIELD_NUMBER: _ClassVar[int]
    PRICE_FIELD_NUMBER: _ClassVar[int]
    QTY_FIELD_NUMBER: _ClassVar[int]
    STEP_ID_FIELD_NUMBER: _ClassVar[int]
    time: _timestamp_pb2.Timestamp
    market: int
    side: OrderSide
    price: str
    qty: str
    step_id: str
    def __init__(self, time: _Optional[_Union[datetime.datetime, _timestamp_pb2.Timestamp, _Mapping]] = ..., market: _Optional[int] = ..., side: _Optional[_Union[OrderSide, str]] = ..., price: _Optional[str] = ..., qty: _Optional[str] = ..., step_id: _Optional[str] = ...) -> None: ...

class FilmMarkCount(_message.Message):
    __slots__ = ("slot", "market", "side", "fills")
    SLOT_FIELD_NUMBER: _ClassVar[int]
    MARKET_FIELD_NUMBER: _ClassVar[int]
    SIDE_FIELD_NUMBER: _ClassVar[int]
    FILLS_FIELD_NUMBER: _ClassVar[int]
    slot: int
    market: int
    side: OrderSide
    fills: int
    def __init__(self, slot: _Optional[int] = ..., market: _Optional[int] = ..., side: _Optional[_Union[OrderSide, str]] = ..., fills: _Optional[int] = ...) -> None: ...

class FilmStep(_message.Message):
    __slots__ = ("id", "kind", "time", "last_time", "actions", "log", "placed_by_step_id", "level_id", "causes", "sizing")
    class Kind(int, metaclass=_enum_type_wrapper.EnumTypeWrapper):
        __slots__ = ()
        KIND_UNSPECIFIED: _ClassVar[FilmStep.Kind]
        BUY: _ClassVar[FilmStep.Kind]
        SELL: _ClassVar[FilmStep.Kind]
        SWITCH: _ClassVar[FilmStep.Kind]
        PLACE: _ClassVar[FilmStep.Kind]
        SKIP: _ClassVar[FilmStep.Kind]
        LIMIT_FILL: _ClassVar[FilmStep.Kind]
        STOP_LOSS: _ClassVar[FilmStep.Kind]
        TAKE_PROFIT: _ClassVar[FilmStep.Kind]
        TRAILING_STOP: _ClassVar[FilmStep.Kind]
        TWAP: _ClassVar[FilmStep.Kind]
    KIND_UNSPECIFIED: FilmStep.Kind
    BUY: FilmStep.Kind
    SELL: FilmStep.Kind
    SWITCH: FilmStep.Kind
    PLACE: FilmStep.Kind
    SKIP: FilmStep.Kind
    LIMIT_FILL: FilmStep.Kind
    STOP_LOSS: FilmStep.Kind
    TAKE_PROFIT: FilmStep.Kind
    TRAILING_STOP: FilmStep.Kind
    TWAP: FilmStep.Kind
    ID_FIELD_NUMBER: _ClassVar[int]
    KIND_FIELD_NUMBER: _ClassVar[int]
    TIME_FIELD_NUMBER: _ClassVar[int]
    LAST_TIME_FIELD_NUMBER: _ClassVar[int]
    ACTIONS_FIELD_NUMBER: _ClassVar[int]
    LOG_FIELD_NUMBER: _ClassVar[int]
    PLACED_BY_STEP_ID_FIELD_NUMBER: _ClassVar[int]
    LEVEL_ID_FIELD_NUMBER: _ClassVar[int]
    CAUSES_FIELD_NUMBER: _ClassVar[int]
    SIZING_FIELD_NUMBER: _ClassVar[int]
    id: str
    kind: FilmStep.Kind
    time: _timestamp_pb2.Timestamp
    last_time: _timestamp_pb2.Timestamp
    actions: _containers.RepeatedCompositeFieldContainer[FilmStepAction]
    log: str
    placed_by_step_id: str
    level_id: str
    causes: _containers.RepeatedCompositeFieldContainer[FilmCause]
    sizing: FilmSizing
    def __init__(self, id: _Optional[str] = ..., kind: _Optional[_Union[FilmStep.Kind, str]] = ..., time: _Optional[_Union[datetime.datetime, _timestamp_pb2.Timestamp, _Mapping]] = ..., last_time: _Optional[_Union[datetime.datetime, _timestamp_pb2.Timestamp, _Mapping]] = ..., actions: _Optional[_Iterable[_Union[FilmStepAction, _Mapping]]] = ..., log: _Optional[str] = ..., placed_by_step_id: _Optional[str] = ..., level_id: _Optional[str] = ..., causes: _Optional[_Iterable[_Union[FilmCause, _Mapping]]] = ..., sizing: _Optional[_Union[FilmSizing, _Mapping]] = ...) -> None: ...

class FilmSizing(_message.Message):
    __slots__ = ("price", "atr", "stop_distance", "risk_quote", "equity", "qty", "stop_level_id")
    PRICE_FIELD_NUMBER: _ClassVar[int]
    ATR_FIELD_NUMBER: _ClassVar[int]
    STOP_DISTANCE_FIELD_NUMBER: _ClassVar[int]
    RISK_QUOTE_FIELD_NUMBER: _ClassVar[int]
    EQUITY_FIELD_NUMBER: _ClassVar[int]
    QTY_FIELD_NUMBER: _ClassVar[int]
    STOP_LEVEL_ID_FIELD_NUMBER: _ClassVar[int]
    price: str
    atr: str
    stop_distance: str
    risk_quote: str
    equity: str
    qty: str
    stop_level_id: str
    def __init__(self, price: _Optional[str] = ..., atr: _Optional[str] = ..., stop_distance: _Optional[str] = ..., risk_quote: _Optional[str] = ..., equity: _Optional[str] = ..., qty: _Optional[str] = ..., stop_level_id: _Optional[str] = ...) -> None: ...

class FilmStepAction(_message.Message):
    __slots__ = ("side", "market", "what", "reason", "level_id")
    SIDE_FIELD_NUMBER: _ClassVar[int]
    MARKET_FIELD_NUMBER: _ClassVar[int]
    WHAT_FIELD_NUMBER: _ClassVar[int]
    REASON_FIELD_NUMBER: _ClassVar[int]
    LEVEL_ID_FIELD_NUMBER: _ClassVar[int]
    side: OrderSide
    market: str
    what: str
    reason: str
    level_id: str
    def __init__(self, side: _Optional[_Union[OrderSide, str]] = ..., market: _Optional[str] = ..., what: _Optional[str] = ..., reason: _Optional[str] = ..., level_id: _Optional[str] = ...) -> None: ...

class FilmCause(_message.Message):
    __slots__ = ("line_id", "level_id", "other_line_id", "above")
    LINE_ID_FIELD_NUMBER: _ClassVar[int]
    LEVEL_ID_FIELD_NUMBER: _ClassVar[int]
    OTHER_LINE_ID_FIELD_NUMBER: _ClassVar[int]
    ABOVE_FIELD_NUMBER: _ClassVar[int]
    line_id: str
    level_id: str
    other_line_id: str
    above: bool
    def __init__(self, line_id: _Optional[str] = ..., level_id: _Optional[str] = ..., other_line_id: _Optional[str] = ..., above: _Optional[bool] = ...) -> None: ...

class FilmStretch(_message.Message):
    __slots__ = ("start_time", "from_value", "end_time", "to_value")
    START_TIME_FIELD_NUMBER: _ClassVar[int]
    FROM_VALUE_FIELD_NUMBER: _ClassVar[int]
    END_TIME_FIELD_NUMBER: _ClassVar[int]
    TO_VALUE_FIELD_NUMBER: _ClassVar[int]
    start_time: _timestamp_pb2.Timestamp
    from_value: str
    end_time: _timestamp_pb2.Timestamp
    to_value: str
    def __init__(self, start_time: _Optional[_Union[datetime.datetime, _timestamp_pb2.Timestamp, _Mapping]] = ..., from_value: _Optional[str] = ..., end_time: _Optional[_Union[datetime.datetime, _timestamp_pb2.Timestamp, _Mapping]] = ..., to_value: _Optional[str] = ...) -> None: ...

class FilmHeldFall(_message.Message):
    __slots__ = ("market", "fall")
    MARKET_FIELD_NUMBER: _ClassVar[int]
    FALL_FIELD_NUMBER: _ClassVar[int]
    market: int
    fall: FilmStretch
    def __init__(self, market: _Optional[int] = ..., fall: _Optional[_Union[FilmStretch, _Mapping]] = ...) -> None: ...

class FilmRecap(_message.Message):
    __slots__ = ("filled_orders", "closes_held", "closes", "upside")
    FILLED_ORDERS_FIELD_NUMBER: _ClassVar[int]
    CLOSES_HELD_FIELD_NUMBER: _ClassVar[int]
    CLOSES_FIELD_NUMBER: _ClassVar[int]
    UPSIDE_FIELD_NUMBER: _ClassVar[int]
    filled_orders: int
    closes_held: int
    closes: int
    upside: bool
    def __init__(self, filled_orders: _Optional[int] = ..., closes_held: _Optional[int] = ..., closes: _Optional[int] = ..., upside: _Optional[bool] = ...) -> None: ...

class FilmRisk(_message.Message):
    __slots__ = ("risk", "title", "sentence")
    RISK_FIELD_NUMBER: _ClassVar[int]
    TITLE_FIELD_NUMBER: _ClassVar[int]
    SENTENCE_FIELD_NUMBER: _ClassVar[int]
    risk: FilmData.Risk
    title: str
    sentence: str
    def __init__(self, risk: _Optional[_Union[FilmData.Risk, str]] = ..., title: _Optional[str] = ..., sentence: _Optional[str] = ...) -> None: ...

class FilmCoin(_message.Message):
    __slots__ = ("asset", "market")
    ASSET_FIELD_NUMBER: _ClassVar[int]
    MARKET_FIELD_NUMBER: _ClassVar[int]
    asset: str
    market: str
    def __init__(self, asset: _Optional[str] = ..., market: _Optional[str] = ...) -> None: ...

class FilmNotShown(_message.Message):
    __slots__ = ("label",)
    LABEL_FIELD_NUMBER: _ClassVar[int]
    label: str
    def __init__(self, label: _Optional[str] = ...) -> None: ...

class FilmTape(_message.Message):
    __slots__ = ("tick_size", "step_size", "base_ticks", "feed_latency_ms", "order_latency_ms", "settlement_delay_ms", "interval_ms", "counts", "buckets", "close_ups", "moments", "levels", "mark_offset_ms", "step_offset_ms", "start_time", "end_time", "settings", "trades_read", "snapshots", "plot_keys")
    TICK_SIZE_FIELD_NUMBER: _ClassVar[int]
    STEP_SIZE_FIELD_NUMBER: _ClassVar[int]
    BASE_TICKS_FIELD_NUMBER: _ClassVar[int]
    FEED_LATENCY_MS_FIELD_NUMBER: _ClassVar[int]
    ORDER_LATENCY_MS_FIELD_NUMBER: _ClassVar[int]
    SETTLEMENT_DELAY_MS_FIELD_NUMBER: _ClassVar[int]
    INTERVAL_MS_FIELD_NUMBER: _ClassVar[int]
    COUNTS_FIELD_NUMBER: _ClassVar[int]
    BUCKETS_FIELD_NUMBER: _ClassVar[int]
    CLOSE_UPS_FIELD_NUMBER: _ClassVar[int]
    MOMENTS_FIELD_NUMBER: _ClassVar[int]
    LEVELS_FIELD_NUMBER: _ClassVar[int]
    MARK_OFFSET_MS_FIELD_NUMBER: _ClassVar[int]
    STEP_OFFSET_MS_FIELD_NUMBER: _ClassVar[int]
    START_TIME_FIELD_NUMBER: _ClassVar[int]
    END_TIME_FIELD_NUMBER: _ClassVar[int]
    SETTINGS_FIELD_NUMBER: _ClassVar[int]
    TRADES_READ_FIELD_NUMBER: _ClassVar[int]
    SNAPSHOTS_FIELD_NUMBER: _ClassVar[int]
    PLOT_KEYS_FIELD_NUMBER: _ClassVar[int]
    tick_size: str
    step_size: str
    base_ticks: int
    feed_latency_ms: int
    order_latency_ms: int
    settlement_delay_ms: int
    interval_ms: int
    counts: FilmTapeCounts
    buckets: _containers.RepeatedCompositeFieldContainer[FilmBucket]
    close_ups: _containers.RepeatedCompositeFieldContainer[FilmCloseUp]
    moments: _containers.RepeatedCompositeFieldContainer[FilmTapeMoment]
    levels: _containers.RepeatedCompositeFieldContainer[FilmTapeLevel]
    mark_offset_ms: _containers.RepeatedScalarFieldContainer[int]
    step_offset_ms: _containers.RepeatedScalarFieldContainer[int]
    start_time: _timestamp_pb2.Timestamp
    end_time: _timestamp_pb2.Timestamp
    settings: _containers.RepeatedCompositeFieldContainer[FilmTapeSetting]
    trades_read: int
    snapshots: _containers.RepeatedCompositeFieldContainer[FilmTapeSnapshot]
    plot_keys: _containers.RepeatedScalarFieldContainer[str]
    def __init__(self, tick_size: _Optional[str] = ..., step_size: _Optional[str] = ..., base_ticks: _Optional[int] = ..., feed_latency_ms: _Optional[int] = ..., order_latency_ms: _Optional[int] = ..., settlement_delay_ms: _Optional[int] = ..., interval_ms: _Optional[int] = ..., counts: _Optional[_Union[FilmTapeCounts, _Mapping]] = ..., buckets: _Optional[_Iterable[_Union[FilmBucket, _Mapping]]] = ..., close_ups: _Optional[_Iterable[_Union[FilmCloseUp, _Mapping]]] = ..., moments: _Optional[_Iterable[_Union[FilmTapeMoment, _Mapping]]] = ..., levels: _Optional[_Iterable[_Union[FilmTapeLevel, _Mapping]]] = ..., mark_offset_ms: _Optional[_Iterable[int]] = ..., step_offset_ms: _Optional[_Iterable[int]] = ..., start_time: _Optional[_Union[datetime.datetime, _timestamp_pb2.Timestamp, _Mapping]] = ..., end_time: _Optional[_Union[datetime.datetime, _timestamp_pb2.Timestamp, _Mapping]] = ..., settings: _Optional[_Iterable[_Union[FilmTapeSetting, _Mapping]]] = ..., trades_read: _Optional[int] = ..., snapshots: _Optional[_Iterable[_Union[FilmTapeSnapshot, _Mapping]]] = ..., plot_keys: _Optional[_Iterable[str]] = ...) -> None: ...

class FilmTapeCounts(_message.Message):
    __slots__ = ("quotes", "trades", "calls", "replaced", "dropped")
    QUOTES_FIELD_NUMBER: _ClassVar[int]
    TRADES_FIELD_NUMBER: _ClassVar[int]
    CALLS_FIELD_NUMBER: _ClassVar[int]
    REPLACED_FIELD_NUMBER: _ClassVar[int]
    DROPPED_FIELD_NUMBER: _ClassVar[int]
    quotes: int
    trades: int
    calls: int
    replaced: int
    dropped: int
    def __init__(self, quotes: _Optional[int] = ..., trades: _Optional[int] = ..., calls: _Optional[int] = ..., replaced: _Optional[int] = ..., dropped: _Optional[int] = ...) -> None: ...

class FilmCloseUp(_message.Message):
    __slots__ = ("step_id", "start_time", "end_time", "counts", "quotes", "trades", "calls", "buckets", "call_step_ids", "readings")
    STEP_ID_FIELD_NUMBER: _ClassVar[int]
    START_TIME_FIELD_NUMBER: _ClassVar[int]
    END_TIME_FIELD_NUMBER: _ClassVar[int]
    COUNTS_FIELD_NUMBER: _ClassVar[int]
    QUOTES_FIELD_NUMBER: _ClassVar[int]
    TRADES_FIELD_NUMBER: _ClassVar[int]
    CALLS_FIELD_NUMBER: _ClassVar[int]
    BUCKETS_FIELD_NUMBER: _ClassVar[int]
    CALL_STEP_IDS_FIELD_NUMBER: _ClassVar[int]
    READINGS_FIELD_NUMBER: _ClassVar[int]
    step_id: str
    start_time: _timestamp_pb2.Timestamp
    end_time: _timestamp_pb2.Timestamp
    counts: FilmTapeCounts
    quotes: _containers.RepeatedCompositeFieldContainer[FilmQuote]
    trades: _containers.RepeatedCompositeFieldContainer[FilmTrade]
    calls: _containers.RepeatedCompositeFieldContainer[FilmCall]
    buckets: _containers.RepeatedCompositeFieldContainer[FilmBucket]
    call_step_ids: _containers.RepeatedScalarFieldContainer[str]
    readings: _containers.RepeatedCompositeFieldContainer[FilmCallReadings]
    def __init__(self, step_id: _Optional[str] = ..., start_time: _Optional[_Union[datetime.datetime, _timestamp_pb2.Timestamp, _Mapping]] = ..., end_time: _Optional[_Union[datetime.datetime, _timestamp_pb2.Timestamp, _Mapping]] = ..., counts: _Optional[_Union[FilmTapeCounts, _Mapping]] = ..., quotes: _Optional[_Iterable[_Union[FilmQuote, _Mapping]]] = ..., trades: _Optional[_Iterable[_Union[FilmTrade, _Mapping]]] = ..., calls: _Optional[_Iterable[_Union[FilmCall, _Mapping]]] = ..., buckets: _Optional[_Iterable[_Union[FilmBucket, _Mapping]]] = ..., call_step_ids: _Optional[_Iterable[str]] = ..., readings: _Optional[_Iterable[_Union[FilmCallReadings, _Mapping]]] = ...) -> None: ...

class FilmCallReadings(_message.Message):
    __slots__ = ("call_index", "values")
    CALL_INDEX_FIELD_NUMBER: _ClassVar[int]
    VALUES_FIELD_NUMBER: _ClassVar[int]
    call_index: int
    values: _containers.RepeatedCompositeFieldContainer[FilmTapeReading]
    def __init__(self, call_index: _Optional[int] = ..., values: _Optional[_Iterable[_Union[FilmTapeReading, _Mapping]]] = ...) -> None: ...

class FilmTapeReading(_message.Message):
    __slots__ = ("key_index", "value")
    KEY_INDEX_FIELD_NUMBER: _ClassVar[int]
    VALUE_FIELD_NUMBER: _ClassVar[int]
    key_index: int
    value: str
    def __init__(self, key_index: _Optional[int] = ..., value: _Optional[str] = ...) -> None: ...

class FilmTapeMoment(_message.Message):
    __slots__ = ("step_id", "decided_at", "reason", "filled_at", "fill_price", "fill_qty", "limit_price", "arrival_touch", "outcome", "level_id", "settled_at")
    STEP_ID_FIELD_NUMBER: _ClassVar[int]
    DECIDED_AT_FIELD_NUMBER: _ClassVar[int]
    REASON_FIELD_NUMBER: _ClassVar[int]
    FILLED_AT_FIELD_NUMBER: _ClassVar[int]
    FILL_PRICE_FIELD_NUMBER: _ClassVar[int]
    FILL_QTY_FIELD_NUMBER: _ClassVar[int]
    LIMIT_PRICE_FIELD_NUMBER: _ClassVar[int]
    ARRIVAL_TOUCH_FIELD_NUMBER: _ClassVar[int]
    OUTCOME_FIELD_NUMBER: _ClassVar[int]
    LEVEL_ID_FIELD_NUMBER: _ClassVar[int]
    SETTLED_AT_FIELD_NUMBER: _ClassVar[int]
    step_id: str
    decided_at: _timestamp_pb2.Timestamp
    reason: str
    filled_at: _timestamp_pb2.Timestamp
    fill_price: str
    fill_qty: str
    limit_price: str
    arrival_touch: str
    outcome: str
    level_id: str
    settled_at: _timestamp_pb2.Timestamp
    def __init__(self, step_id: _Optional[str] = ..., decided_at: _Optional[_Union[datetime.datetime, _timestamp_pb2.Timestamp, _Mapping]] = ..., reason: _Optional[str] = ..., filled_at: _Optional[_Union[datetime.datetime, _timestamp_pb2.Timestamp, _Mapping]] = ..., fill_price: _Optional[str] = ..., fill_qty: _Optional[str] = ..., limit_price: _Optional[str] = ..., arrival_touch: _Optional[str] = ..., outcome: _Optional[str] = ..., level_id: _Optional[str] = ..., settled_at: _Optional[_Union[datetime.datetime, _timestamp_pb2.Timestamp, _Mapping]] = ...) -> None: ...

class FilmTapeLevel(_message.Message):
    __slots__ = ("level_id", "installed_at", "fired_at", "ended_at")
    LEVEL_ID_FIELD_NUMBER: _ClassVar[int]
    INSTALLED_AT_FIELD_NUMBER: _ClassVar[int]
    FIRED_AT_FIELD_NUMBER: _ClassVar[int]
    ENDED_AT_FIELD_NUMBER: _ClassVar[int]
    level_id: str
    installed_at: _timestamp_pb2.Timestamp
    fired_at: _timestamp_pb2.Timestamp
    ended_at: _timestamp_pb2.Timestamp
    def __init__(self, level_id: _Optional[str] = ..., installed_at: _Optional[_Union[datetime.datetime, _timestamp_pb2.Timestamp, _Mapping]] = ..., fired_at: _Optional[_Union[datetime.datetime, _timestamp_pb2.Timestamp, _Mapping]] = ..., ended_at: _Optional[_Union[datetime.datetime, _timestamp_pb2.Timestamp, _Mapping]] = ...) -> None: ...

class FilmTapeSetting(_message.Message):
    __slots__ = ("name", "kind", "value")
    NAME_FIELD_NUMBER: _ClassVar[int]
    KIND_FIELD_NUMBER: _ClassVar[int]
    VALUE_FIELD_NUMBER: _ClassVar[int]
    name: str
    kind: str
    value: str
    def __init__(self, name: _Optional[str] = ..., kind: _Optional[str] = ..., value: _Optional[str] = ...) -> None: ...

class FilmTapeSnapshot(_message.Message):
    __slots__ = ("step_id", "quote", "trades")
    STEP_ID_FIELD_NUMBER: _ClassVar[int]
    QUOTE_FIELD_NUMBER: _ClassVar[int]
    TRADES_FIELD_NUMBER: _ClassVar[int]
    step_id: str
    quote: FilmSnapshotQuote
    trades: _containers.RepeatedCompositeFieldContainer[FilmSnapshotTrade]
    def __init__(self, step_id: _Optional[str] = ..., quote: _Optional[_Union[FilmSnapshotQuote, _Mapping]] = ..., trades: _Optional[_Iterable[_Union[FilmSnapshotTrade, _Mapping]]] = ...) -> None: ...

class FilmBucket(_message.Message):
    __slots__ = ("slot", "bid_low", "bid_high", "ask_low", "ask_high", "spread_min", "spread_max", "bought_lots", "sold_lots")
    SLOT_FIELD_NUMBER: _ClassVar[int]
    BID_LOW_FIELD_NUMBER: _ClassVar[int]
    BID_HIGH_FIELD_NUMBER: _ClassVar[int]
    ASK_LOW_FIELD_NUMBER: _ClassVar[int]
    ASK_HIGH_FIELD_NUMBER: _ClassVar[int]
    SPREAD_MIN_FIELD_NUMBER: _ClassVar[int]
    SPREAD_MAX_FIELD_NUMBER: _ClassVar[int]
    BOUGHT_LOTS_FIELD_NUMBER: _ClassVar[int]
    SOLD_LOTS_FIELD_NUMBER: _ClassVar[int]
    slot: int
    bid_low: int
    bid_high: int
    ask_low: int
    ask_high: int
    spread_min: int
    spread_max: int
    bought_lots: int
    sold_lots: int
    def __init__(self, slot: _Optional[int] = ..., bid_low: _Optional[int] = ..., bid_high: _Optional[int] = ..., ask_low: _Optional[int] = ..., ask_high: _Optional[int] = ..., spread_min: _Optional[int] = ..., spread_max: _Optional[int] = ..., bought_lots: _Optional[int] = ..., sold_lots: _Optional[int] = ...) -> None: ...

class FilmQuote(_message.Message):
    __slots__ = ("offset_ms", "update_id", "bid", "ask", "bid_lots", "ask_lots")
    OFFSET_MS_FIELD_NUMBER: _ClassVar[int]
    UPDATE_ID_FIELD_NUMBER: _ClassVar[int]
    BID_FIELD_NUMBER: _ClassVar[int]
    ASK_FIELD_NUMBER: _ClassVar[int]
    BID_LOTS_FIELD_NUMBER: _ClassVar[int]
    ASK_LOTS_FIELD_NUMBER: _ClassVar[int]
    offset_ms: int
    update_id: int
    bid: int
    ask: int
    bid_lots: int
    ask_lots: int
    def __init__(self, offset_ms: _Optional[int] = ..., update_id: _Optional[int] = ..., bid: _Optional[int] = ..., ask: _Optional[int] = ..., bid_lots: _Optional[int] = ..., ask_lots: _Optional[int] = ...) -> None: ...

class FilmTrade(_message.Message):
    __slots__ = ("offset_ms", "trade_id", "price", "lots")
    OFFSET_MS_FIELD_NUMBER: _ClassVar[int]
    TRADE_ID_FIELD_NUMBER: _ClassVar[int]
    PRICE_FIELD_NUMBER: _ClassVar[int]
    LOTS_FIELD_NUMBER: _ClassVar[int]
    offset_ms: int
    trade_id: int
    price: int
    lots: int
    def __init__(self, offset_ms: _Optional[int] = ..., trade_id: _Optional[int] = ..., price: _Optional[int] = ..., lots: _Optional[int] = ...) -> None: ...

class FilmCall(_message.Message):
    __slots__ = ("offset_ms", "trade_id", "update_id", "replaced", "dropped")
    OFFSET_MS_FIELD_NUMBER: _ClassVar[int]
    TRADE_ID_FIELD_NUMBER: _ClassVar[int]
    UPDATE_ID_FIELD_NUMBER: _ClassVar[int]
    REPLACED_FIELD_NUMBER: _ClassVar[int]
    DROPPED_FIELD_NUMBER: _ClassVar[int]
    offset_ms: int
    trade_id: int
    update_id: int
    replaced: int
    dropped: int
    def __init__(self, offset_ms: _Optional[int] = ..., trade_id: _Optional[int] = ..., update_id: _Optional[int] = ..., replaced: _Optional[int] = ..., dropped: _Optional[int] = ...) -> None: ...

class FilmSnapshotQuote(_message.Message):
    __slots__ = ("age_ms", "update_id", "bid", "ask", "bid_lots", "ask_lots")
    AGE_MS_FIELD_NUMBER: _ClassVar[int]
    UPDATE_ID_FIELD_NUMBER: _ClassVar[int]
    BID_FIELD_NUMBER: _ClassVar[int]
    ASK_FIELD_NUMBER: _ClassVar[int]
    BID_LOTS_FIELD_NUMBER: _ClassVar[int]
    ASK_LOTS_FIELD_NUMBER: _ClassVar[int]
    age_ms: int
    update_id: int
    bid: int
    ask: int
    bid_lots: int
    ask_lots: int
    def __init__(self, age_ms: _Optional[int] = ..., update_id: _Optional[int] = ..., bid: _Optional[int] = ..., ask: _Optional[int] = ..., bid_lots: _Optional[int] = ..., ask_lots: _Optional[int] = ...) -> None: ...

class FilmSnapshotTrade(_message.Message):
    __slots__ = ("age_ms", "trade_id", "price", "lots")
    AGE_MS_FIELD_NUMBER: _ClassVar[int]
    TRADE_ID_FIELD_NUMBER: _ClassVar[int]
    PRICE_FIELD_NUMBER: _ClassVar[int]
    LOTS_FIELD_NUMBER: _ClassVar[int]
    age_ms: int
    trade_id: int
    price: int
    lots: int
    def __init__(self, age_ms: _Optional[int] = ..., trade_id: _Optional[int] = ..., price: _Optional[int] = ..., lots: _Optional[int] = ...) -> None: ...
