import datetime

from polyester.gen.buf.validate import validate_pb2 as _validate_pb2
from google.protobuf import timestamp_pb2 as _timestamp_pb2
from polyester.gen.polyester.api import options_pb2 as _options_pb2
from polyester.gen.polyester.type.v1 import auto_withdraw_funds_location_pb2 as _auto_withdraw_funds_location_pb2
from polyester.gen.polyester.type.v1 import u128_pb2 as _u128_pb2
from polyester.gen.swap.v1 import swap_pb2 as _swap_pb2
from google.protobuf.internal import containers as _containers
from google.protobuf.internal import enum_type_wrapper as _enum_type_wrapper
from google.protobuf import descriptor as _descriptor
from google.protobuf import message as _message
from collections.abc import Iterable as _Iterable, Mapping as _Mapping
from typing import ClassVar as _ClassVar, Optional as _Optional, Union as _Union

DESCRIPTOR: _descriptor.FileDescriptor

class AutoWithdrawCadence(int, metaclass=_enum_type_wrapper.EnumTypeWrapper):
    __slots__ = ()
    CADENCE_UNSPECIFIED: _ClassVar[AutoWithdrawCadence]
    DAILY: _ClassVar[AutoWithdrawCadence]
    WEEKLY: _ClassVar[AutoWithdrawCadence]
    HOURLY: _ClassVar[AutoWithdrawCadence]
    BIWEEKLY: _ClassVar[AutoWithdrawCadence]
    MONTHLY: _ClassVar[AutoWithdrawCadence]

class AutoWithdrawWeekday(int, metaclass=_enum_type_wrapper.EnumTypeWrapper):
    __slots__ = ()
    WEEKDAY_UNSPECIFIED: _ClassVar[AutoWithdrawWeekday]
    MONDAY: _ClassVar[AutoWithdrawWeekday]
    TUESDAY: _ClassVar[AutoWithdrawWeekday]
    WEDNESDAY: _ClassVar[AutoWithdrawWeekday]
    THURSDAY: _ClassVar[AutoWithdrawWeekday]
    FRIDAY: _ClassVar[AutoWithdrawWeekday]
    SATURDAY: _ClassVar[AutoWithdrawWeekday]
    SUNDAY: _ClassVar[AutoWithdrawWeekday]

class AutoWithdrawRunState(int, metaclass=_enum_type_wrapper.EnumTypeWrapper):
    __slots__ = ()
    RUN_STATE_UNSPECIFIED: _ClassVar[AutoWithdrawRunState]
    RUN_PLANNED: _ClassVar[AutoWithdrawRunState]
    RUN_PAYING: _ClassVar[AutoWithdrawRunState]
    RUN_COMPLETED: _ClassVar[AutoWithdrawRunState]
    RUN_PARTIALLY_FAILED: _ClassVar[AutoWithdrawRunState]
    RUN_FAILED: _ClassVar[AutoWithdrawRunState]
    RUN_SKIPPED: _ClassVar[AutoWithdrawRunState]
    RUN_CONVERTING: _ClassVar[AutoWithdrawRunState]

class AutoWithdrawStepState(int, metaclass=_enum_type_wrapper.EnumTypeWrapper):
    __slots__ = ()
    STEP_STATE_UNSPECIFIED: _ClassVar[AutoWithdrawStepState]
    STEP_PENDING: _ClassVar[AutoWithdrawStepState]
    STEP_SUBMITTING: _ClassVar[AutoWithdrawStepState]
    STEP_SUBMITTED: _ClassVar[AutoWithdrawStepState]
    STEP_COMPLETED: _ClassVar[AutoWithdrawStepState]
    STEP_FAILED: _ClassVar[AutoWithdrawStepState]
    STEP_SKIPPED: _ClassVar[AutoWithdrawStepState]

class AutoWithdrawConversionWaitReason(int, metaclass=_enum_type_wrapper.EnumTypeWrapper):
    __slots__ = ()
    WAIT_REASON_UNSPECIFIED: _ClassVar[AutoWithdrawConversionWaitReason]
    OPEN_SWAP_LIMIT: _ClassVar[AutoWithdrawConversionWaitReason]

class AutoWithdrawCheckOutcome(int, metaclass=_enum_type_wrapper.EnumTypeWrapper):
    __slots__ = ()
    CHECK_OUTCOME_UNSPECIFIED: _ClassVar[AutoWithdrawCheckOutcome]
    NO_PAYOUT: _ClassVar[AutoWithdrawCheckOutcome]
    RUN_STARTED: _ClassVar[AutoWithdrawCheckOutcome]
    DEFERRED: _ClassVar[AutoWithdrawCheckOutcome]
    MISSED: _ClassVar[AutoWithdrawCheckOutcome]

class AutoWithdrawPreviewStatus(int, metaclass=_enum_type_wrapper.EnumTypeWrapper):
    __slots__ = ()
    PREVIEW_STATUS_UNSPECIFIED: _ClassVar[AutoWithdrawPreviewStatus]
    WILL_PAY: _ClassVar[AutoWithdrawPreviewStatus]
    ROLLS_OVER: _ClassVar[AutoWithdrawPreviewStatus]
    NO_DESTINATION: _ClassVar[AutoWithdrawPreviewStatus]
    PAUSED: _ClassVar[AutoWithdrawPreviewStatus]
CADENCE_UNSPECIFIED: AutoWithdrawCadence
DAILY: AutoWithdrawCadence
WEEKLY: AutoWithdrawCadence
HOURLY: AutoWithdrawCadence
BIWEEKLY: AutoWithdrawCadence
MONTHLY: AutoWithdrawCadence
WEEKDAY_UNSPECIFIED: AutoWithdrawWeekday
MONDAY: AutoWithdrawWeekday
TUESDAY: AutoWithdrawWeekday
WEDNESDAY: AutoWithdrawWeekday
THURSDAY: AutoWithdrawWeekday
FRIDAY: AutoWithdrawWeekday
SATURDAY: AutoWithdrawWeekday
SUNDAY: AutoWithdrawWeekday
RUN_STATE_UNSPECIFIED: AutoWithdrawRunState
RUN_PLANNED: AutoWithdrawRunState
RUN_PAYING: AutoWithdrawRunState
RUN_COMPLETED: AutoWithdrawRunState
RUN_PARTIALLY_FAILED: AutoWithdrawRunState
RUN_FAILED: AutoWithdrawRunState
RUN_SKIPPED: AutoWithdrawRunState
RUN_CONVERTING: AutoWithdrawRunState
STEP_STATE_UNSPECIFIED: AutoWithdrawStepState
STEP_PENDING: AutoWithdrawStepState
STEP_SUBMITTING: AutoWithdrawStepState
STEP_SUBMITTED: AutoWithdrawStepState
STEP_COMPLETED: AutoWithdrawStepState
STEP_FAILED: AutoWithdrawStepState
STEP_SKIPPED: AutoWithdrawStepState
WAIT_REASON_UNSPECIFIED: AutoWithdrawConversionWaitReason
OPEN_SWAP_LIMIT: AutoWithdrawConversionWaitReason
CHECK_OUTCOME_UNSPECIFIED: AutoWithdrawCheckOutcome
NO_PAYOUT: AutoWithdrawCheckOutcome
RUN_STARTED: AutoWithdrawCheckOutcome
DEFERRED: AutoWithdrawCheckOutcome
MISSED: AutoWithdrawCheckOutcome
PREVIEW_STATUS_UNSPECIFIED: AutoWithdrawPreviewStatus
WILL_PAY: AutoWithdrawPreviewStatus
ROLLS_OVER: AutoWithdrawPreviewStatus
NO_DESTINATION: AutoWithdrawPreviewStatus
PAUSED: AutoWithdrawPreviewStatus

class AutoWithdrawSchedule(_message.Message):
    __slots__ = ("cadence", "weekday", "minute_of_day", "minute_of_hour", "day_of_month", "anchor_date")
    CADENCE_FIELD_NUMBER: _ClassVar[int]
    WEEKDAY_FIELD_NUMBER: _ClassVar[int]
    MINUTE_OF_DAY_FIELD_NUMBER: _ClassVar[int]
    MINUTE_OF_HOUR_FIELD_NUMBER: _ClassVar[int]
    DAY_OF_MONTH_FIELD_NUMBER: _ClassVar[int]
    ANCHOR_DATE_FIELD_NUMBER: _ClassVar[int]
    cadence: AutoWithdrawCadence
    weekday: AutoWithdrawWeekday
    minute_of_day: int
    minute_of_hour: int
    day_of_month: int
    anchor_date: str
    def __init__(self, cadence: _Optional[_Union[AutoWithdrawCadence, str]] = ..., weekday: _Optional[_Union[AutoWithdrawWeekday, str]] = ..., minute_of_day: _Optional[int] = ..., minute_of_hour: _Optional[int] = ..., day_of_month: _Optional[int] = ..., anchor_date: _Optional[str] = ...) -> None: ...

class AutoWithdrawTarget(_message.Message):
    __slots__ = ("asset_id", "destination_chain_id", "destination_address")
    ASSET_ID_FIELD_NUMBER: _ClassVar[int]
    DESTINATION_CHAIN_ID_FIELD_NUMBER: _ClassVar[int]
    DESTINATION_ADDRESS_FIELD_NUMBER: _ClassVar[int]
    asset_id: int
    destination_chain_id: int
    destination_address: str
    def __init__(self, asset_id: _Optional[int] = ..., destination_chain_id: _Optional[int] = ..., destination_address: _Optional[str] = ...) -> None: ...

class AutoWithdrawSweepDestination(_message.Message):
    __slots__ = ("target", "min_amount_e18", "max_amount_e18", "keep_at_least_e18", "min_floor_e18")
    TARGET_FIELD_NUMBER: _ClassVar[int]
    MIN_AMOUNT_E18_FIELD_NUMBER: _ClassVar[int]
    MAX_AMOUNT_E18_FIELD_NUMBER: _ClassVar[int]
    KEEP_AT_LEAST_E18_FIELD_NUMBER: _ClassVar[int]
    MIN_FLOOR_E18_FIELD_NUMBER: _ClassVar[int]
    target: AutoWithdrawTarget
    min_amount_e18: _u128_pb2.U128
    max_amount_e18: _u128_pb2.U128
    keep_at_least_e18: _u128_pb2.U128
    min_floor_e18: _u128_pb2.U128
    def __init__(self, target: _Optional[_Union[AutoWithdrawTarget, _Mapping]] = ..., min_amount_e18: _Optional[_Union[_u128_pb2.U128, _Mapping]] = ..., max_amount_e18: _Optional[_Union[_u128_pb2.U128, _Mapping]] = ..., keep_at_least_e18: _Optional[_Union[_u128_pb2.U128, _Mapping]] = ..., min_floor_e18: _Optional[_Union[_u128_pb2.U128, _Mapping]] = ...) -> None: ...

class AutoWithdrawSweepPayout(_message.Message):
    __slots__ = ("destinations", "min_usd_value_e18")
    DESTINATIONS_FIELD_NUMBER: _ClassVar[int]
    MIN_USD_VALUE_E18_FIELD_NUMBER: _ClassVar[int]
    destinations: _containers.RepeatedCompositeFieldContainer[AutoWithdrawSweepDestination]
    min_usd_value_e18: _u128_pb2.U128
    def __init__(self, destinations: _Optional[_Iterable[_Union[AutoWithdrawSweepDestination, _Mapping]]] = ..., min_usd_value_e18: _Optional[_Union[_u128_pb2.U128, _Mapping]] = ...) -> None: ...

class AutoWithdrawFixedPayout(_message.Message):
    __slots__ = ("destinations",)
    DESTINATIONS_FIELD_NUMBER: _ClassVar[int]
    destinations: _containers.RepeatedCompositeFieldContainer[AutoWithdrawFixedDestination]
    def __init__(self, destinations: _Optional[_Iterable[_Union[AutoWithdrawFixedDestination, _Mapping]]] = ...) -> None: ...

class AutoWithdrawFixedDestination(_message.Message):
    __slots__ = ("target", "amount_e18", "network_fee_e18")
    TARGET_FIELD_NUMBER: _ClassVar[int]
    AMOUNT_E18_FIELD_NUMBER: _ClassVar[int]
    NETWORK_FEE_E18_FIELD_NUMBER: _ClassVar[int]
    target: AutoWithdrawTarget
    amount_e18: _u128_pb2.U128
    network_fee_e18: _u128_pb2.U128
    def __init__(self, target: _Optional[_Union[AutoWithdrawTarget, _Mapping]] = ..., amount_e18: _Optional[_Union[_u128_pb2.U128, _Mapping]] = ..., network_fee_e18: _Optional[_Union[_u128_pb2.U128, _Mapping]] = ...) -> None: ...

class AutoWithdrawConversionSource(_message.Message):
    __slots__ = ("asset_id", "keep_at_least_e18", "max_per_run_e18")
    ASSET_ID_FIELD_NUMBER: _ClassVar[int]
    KEEP_AT_LEAST_E18_FIELD_NUMBER: _ClassVar[int]
    MAX_PER_RUN_E18_FIELD_NUMBER: _ClassVar[int]
    asset_id: int
    keep_at_least_e18: _u128_pb2.U128
    max_per_run_e18: _u128_pb2.U128
    def __init__(self, asset_id: _Optional[int] = ..., keep_at_least_e18: _Optional[_Union[_u128_pb2.U128, _Mapping]] = ..., max_per_run_e18: _Optional[_Union[_u128_pb2.U128, _Mapping]] = ...) -> None: ...

class AutoWithdrawRuleConversion(_message.Message):
    __slots__ = ("payout_asset_id", "sources", "twap_duration_ms")
    PAYOUT_ASSET_ID_FIELD_NUMBER: _ClassVar[int]
    SOURCES_FIELD_NUMBER: _ClassVar[int]
    TWAP_DURATION_MS_FIELD_NUMBER: _ClassVar[int]
    payout_asset_id: int
    sources: _containers.RepeatedCompositeFieldContainer[AutoWithdrawConversionSource]
    twap_duration_ms: int
    def __init__(self, payout_asset_id: _Optional[int] = ..., sources: _Optional[_Iterable[_Union[AutoWithdrawConversionSource, _Mapping]]] = ..., twap_duration_ms: _Optional[int] = ...) -> None: ...

class AutoWithdrawPause(_message.Message):
    __slots__ = ("asset_id", "reason", "paused_at")
    ASSET_ID_FIELD_NUMBER: _ClassVar[int]
    REASON_FIELD_NUMBER: _ClassVar[int]
    PAUSED_AT_FIELD_NUMBER: _ClassVar[int]
    asset_id: int
    reason: str
    paused_at: _timestamp_pb2.Timestamp
    def __init__(self, asset_id: _Optional[int] = ..., reason: _Optional[str] = ..., paused_at: _Optional[_Union[datetime.datetime, _timestamp_pb2.Timestamp, _Mapping]] = ...) -> None: ...

class AutoWithdrawRule(_message.Message):
    __slots__ = ("rule_id", "subaccount_id", "version", "name", "enabled", "schedule", "sweep", "fixed", "conversion", "pause", "created_at", "created_by_account_id", "updated_at")
    RULE_ID_FIELD_NUMBER: _ClassVar[int]
    SUBACCOUNT_ID_FIELD_NUMBER: _ClassVar[int]
    VERSION_FIELD_NUMBER: _ClassVar[int]
    NAME_FIELD_NUMBER: _ClassVar[int]
    ENABLED_FIELD_NUMBER: _ClassVar[int]
    SCHEDULE_FIELD_NUMBER: _ClassVar[int]
    SWEEP_FIELD_NUMBER: _ClassVar[int]
    FIXED_FIELD_NUMBER: _ClassVar[int]
    CONVERSION_FIELD_NUMBER: _ClassVar[int]
    PAUSE_FIELD_NUMBER: _ClassVar[int]
    CREATED_AT_FIELD_NUMBER: _ClassVar[int]
    CREATED_BY_ACCOUNT_ID_FIELD_NUMBER: _ClassVar[int]
    UPDATED_AT_FIELD_NUMBER: _ClassVar[int]
    rule_id: int
    subaccount_id: int
    version: int
    name: str
    enabled: bool
    schedule: AutoWithdrawSchedule
    sweep: AutoWithdrawSweepPayout
    fixed: AutoWithdrawFixedPayout
    conversion: AutoWithdrawRuleConversion
    pause: AutoWithdrawPause
    created_at: _timestamp_pb2.Timestamp
    created_by_account_id: int
    updated_at: _timestamp_pb2.Timestamp
    def __init__(self, rule_id: _Optional[int] = ..., subaccount_id: _Optional[int] = ..., version: _Optional[int] = ..., name: _Optional[str] = ..., enabled: _Optional[bool] = ..., schedule: _Optional[_Union[AutoWithdrawSchedule, _Mapping]] = ..., sweep: _Optional[_Union[AutoWithdrawSweepPayout, _Mapping]] = ..., fixed: _Optional[_Union[AutoWithdrawFixedPayout, _Mapping]] = ..., conversion: _Optional[_Union[AutoWithdrawRuleConversion, _Mapping]] = ..., pause: _Optional[_Union[AutoWithdrawPause, _Mapping]] = ..., created_at: _Optional[_Union[datetime.datetime, _timestamp_pb2.Timestamp, _Mapping]] = ..., created_by_account_id: _Optional[int] = ..., updated_at: _Optional[_Union[datetime.datetime, _timestamp_pb2.Timestamp, _Mapping]] = ...) -> None: ...

class ListAutoWithdrawRulesRequest(_message.Message):
    __slots__ = ("subaccount_id",)
    SUBACCOUNT_ID_FIELD_NUMBER: _ClassVar[int]
    subaccount_id: int
    def __init__(self, subaccount_id: _Optional[int] = ...) -> None: ...

class ListAutoWithdrawRulesResponse(_message.Message):
    __slots__ = ("rules",)
    RULES_FIELD_NUMBER: _ClassVar[int]
    rules: _containers.RepeatedCompositeFieldContainer[AutoWithdrawRule]
    def __init__(self, rules: _Optional[_Iterable[_Union[AutoWithdrawRule, _Mapping]]] = ...) -> None: ...

class GetAutoWithdrawRuleRequest(_message.Message):
    __slots__ = ("rule_id",)
    RULE_ID_FIELD_NUMBER: _ClassVar[int]
    rule_id: int
    def __init__(self, rule_id: _Optional[int] = ...) -> None: ...

class GetAutoWithdrawRuleResponse(_message.Message):
    __slots__ = ("rule",)
    RULE_FIELD_NUMBER: _ClassVar[int]
    rule: AutoWithdrawRule
    def __init__(self, rule: _Optional[_Union[AutoWithdrawRule, _Mapping]] = ...) -> None: ...

class SetAutoWithdrawRuleRequest(_message.Message):
    __slots__ = ("subaccount_id", "rule_id", "expected_version", "name", "schedule", "sweep", "fixed", "conversion")
    SUBACCOUNT_ID_FIELD_NUMBER: _ClassVar[int]
    RULE_ID_FIELD_NUMBER: _ClassVar[int]
    EXPECTED_VERSION_FIELD_NUMBER: _ClassVar[int]
    NAME_FIELD_NUMBER: _ClassVar[int]
    SCHEDULE_FIELD_NUMBER: _ClassVar[int]
    SWEEP_FIELD_NUMBER: _ClassVar[int]
    FIXED_FIELD_NUMBER: _ClassVar[int]
    CONVERSION_FIELD_NUMBER: _ClassVar[int]
    subaccount_id: int
    rule_id: int
    expected_version: int
    name: str
    schedule: AutoWithdrawSchedule
    sweep: AutoWithdrawSweepPayout
    fixed: AutoWithdrawFixedPayout
    conversion: AutoWithdrawRuleConversion
    def __init__(self, subaccount_id: _Optional[int] = ..., rule_id: _Optional[int] = ..., expected_version: _Optional[int] = ..., name: _Optional[str] = ..., schedule: _Optional[_Union[AutoWithdrawSchedule, _Mapping]] = ..., sweep: _Optional[_Union[AutoWithdrawSweepPayout, _Mapping]] = ..., fixed: _Optional[_Union[AutoWithdrawFixedPayout, _Mapping]] = ..., conversion: _Optional[_Union[AutoWithdrawRuleConversion, _Mapping]] = ...) -> None: ...

class SetAutoWithdrawRuleResponse(_message.Message):
    __slots__ = ("rule",)
    RULE_FIELD_NUMBER: _ClassVar[int]
    rule: AutoWithdrawRule
    def __init__(self, rule: _Optional[_Union[AutoWithdrawRule, _Mapping]] = ...) -> None: ...

class SetAutoWithdrawRuleEnabledRequest(_message.Message):
    __slots__ = ("rule_id", "expected_version", "enabled")
    RULE_ID_FIELD_NUMBER: _ClassVar[int]
    EXPECTED_VERSION_FIELD_NUMBER: _ClassVar[int]
    ENABLED_FIELD_NUMBER: _ClassVar[int]
    rule_id: int
    expected_version: int
    enabled: bool
    def __init__(self, rule_id: _Optional[int] = ..., expected_version: _Optional[int] = ..., enabled: _Optional[bool] = ...) -> None: ...

class SetAutoWithdrawRuleEnabledResponse(_message.Message):
    __slots__ = ("rule",)
    RULE_FIELD_NUMBER: _ClassVar[int]
    rule: AutoWithdrawRule
    def __init__(self, rule: _Optional[_Union[AutoWithdrawRule, _Mapping]] = ...) -> None: ...

class DeleteAutoWithdrawRuleRequest(_message.Message):
    __slots__ = ("rule_id", "expected_version")
    RULE_ID_FIELD_NUMBER: _ClassVar[int]
    EXPECTED_VERSION_FIELD_NUMBER: _ClassVar[int]
    rule_id: int
    expected_version: int
    def __init__(self, rule_id: _Optional[int] = ..., expected_version: _Optional[int] = ...) -> None: ...

class DeleteAutoWithdrawRuleResponse(_message.Message):
    __slots__ = ()
    def __init__(self) -> None: ...

class AutoWithdrawStep(_message.Message):
    __slots__ = ("asset_id", "destination_chain_id", "destination_address", "available_e18", "amount_e18", "state", "reason", "intent_id", "tx_hash", "value_usd_e18", "network_fee_e18", "fixed_amount_e18", "funds_location")
    ASSET_ID_FIELD_NUMBER: _ClassVar[int]
    DESTINATION_CHAIN_ID_FIELD_NUMBER: _ClassVar[int]
    DESTINATION_ADDRESS_FIELD_NUMBER: _ClassVar[int]
    AVAILABLE_E18_FIELD_NUMBER: _ClassVar[int]
    AMOUNT_E18_FIELD_NUMBER: _ClassVar[int]
    STATE_FIELD_NUMBER: _ClassVar[int]
    REASON_FIELD_NUMBER: _ClassVar[int]
    INTENT_ID_FIELD_NUMBER: _ClassVar[int]
    TX_HASH_FIELD_NUMBER: _ClassVar[int]
    VALUE_USD_E18_FIELD_NUMBER: _ClassVar[int]
    NETWORK_FEE_E18_FIELD_NUMBER: _ClassVar[int]
    FIXED_AMOUNT_E18_FIELD_NUMBER: _ClassVar[int]
    FUNDS_LOCATION_FIELD_NUMBER: _ClassVar[int]
    asset_id: int
    destination_chain_id: int
    destination_address: str
    available_e18: _u128_pb2.U128
    amount_e18: _u128_pb2.U128
    state: AutoWithdrawStepState
    reason: str
    intent_id: str
    tx_hash: str
    value_usd_e18: _u128_pb2.U128
    network_fee_e18: _u128_pb2.U128
    fixed_amount_e18: _u128_pb2.U128
    funds_location: _auto_withdraw_funds_location_pb2.AutoWithdrawFundsLocation
    def __init__(self, asset_id: _Optional[int] = ..., destination_chain_id: _Optional[int] = ..., destination_address: _Optional[str] = ..., available_e18: _Optional[_Union[_u128_pb2.U128, _Mapping]] = ..., amount_e18: _Optional[_Union[_u128_pb2.U128, _Mapping]] = ..., state: _Optional[_Union[AutoWithdrawStepState, str]] = ..., reason: _Optional[str] = ..., intent_id: _Optional[str] = ..., tx_hash: _Optional[str] = ..., value_usd_e18: _Optional[_Union[_u128_pb2.U128, _Mapping]] = ..., network_fee_e18: _Optional[_Union[_u128_pb2.U128, _Mapping]] = ..., fixed_amount_e18: _Optional[_Union[_u128_pb2.U128, _Mapping]] = ..., funds_location: _Optional[_Union[_auto_withdraw_funds_location_pb2.AutoWithdrawFundsLocation, str]] = ...) -> None: ...

class AutoWithdrawRun(_message.Message):
    __slots__ = ("run_seq", "rule_version", "scheduled_for", "state", "reason", "steps", "created_at", "finished_at", "conversions", "run_id", "rule_id", "rule_name")
    RUN_SEQ_FIELD_NUMBER: _ClassVar[int]
    RULE_VERSION_FIELD_NUMBER: _ClassVar[int]
    SCHEDULED_FOR_FIELD_NUMBER: _ClassVar[int]
    STATE_FIELD_NUMBER: _ClassVar[int]
    REASON_FIELD_NUMBER: _ClassVar[int]
    STEPS_FIELD_NUMBER: _ClassVar[int]
    CREATED_AT_FIELD_NUMBER: _ClassVar[int]
    FINISHED_AT_FIELD_NUMBER: _ClassVar[int]
    CONVERSIONS_FIELD_NUMBER: _ClassVar[int]
    RUN_ID_FIELD_NUMBER: _ClassVar[int]
    RULE_ID_FIELD_NUMBER: _ClassVar[int]
    RULE_NAME_FIELD_NUMBER: _ClassVar[int]
    run_seq: int
    rule_version: int
    scheduled_for: _timestamp_pb2.Timestamp
    state: AutoWithdrawRunState
    reason: str
    steps: _containers.RepeatedCompositeFieldContainer[AutoWithdrawStep]
    created_at: _timestamp_pb2.Timestamp
    finished_at: _timestamp_pb2.Timestamp
    conversions: _containers.RepeatedCompositeFieldContainer[AutoWithdrawConversion]
    run_id: int
    rule_id: int
    rule_name: str
    def __init__(self, run_seq: _Optional[int] = ..., rule_version: _Optional[int] = ..., scheduled_for: _Optional[_Union[datetime.datetime, _timestamp_pb2.Timestamp, _Mapping]] = ..., state: _Optional[_Union[AutoWithdrawRunState, str]] = ..., reason: _Optional[str] = ..., steps: _Optional[_Iterable[_Union[AutoWithdrawStep, _Mapping]]] = ..., created_at: _Optional[_Union[datetime.datetime, _timestamp_pb2.Timestamp, _Mapping]] = ..., finished_at: _Optional[_Union[datetime.datetime, _timestamp_pb2.Timestamp, _Mapping]] = ..., conversions: _Optional[_Iterable[_Union[AutoWithdrawConversion, _Mapping]]] = ..., run_id: _Optional[int] = ..., rule_id: _Optional[int] = ..., rule_name: _Optional[str] = ...) -> None: ...

class AutoWithdrawConversion(_message.Message):
    __slots__ = ("source_asset_id", "amount_e18", "swap_id", "execution", "status", "reason", "is_terminal", "executed_amount_e18", "unspent_amount_e18", "received_amount_e18", "legs", "skip_reason", "wait_reason", "payout_asset_id")
    SOURCE_ASSET_ID_FIELD_NUMBER: _ClassVar[int]
    AMOUNT_E18_FIELD_NUMBER: _ClassVar[int]
    SWAP_ID_FIELD_NUMBER: _ClassVar[int]
    EXECUTION_FIELD_NUMBER: _ClassVar[int]
    STATUS_FIELD_NUMBER: _ClassVar[int]
    REASON_FIELD_NUMBER: _ClassVar[int]
    IS_TERMINAL_FIELD_NUMBER: _ClassVar[int]
    EXECUTED_AMOUNT_E18_FIELD_NUMBER: _ClassVar[int]
    UNSPENT_AMOUNT_E18_FIELD_NUMBER: _ClassVar[int]
    RECEIVED_AMOUNT_E18_FIELD_NUMBER: _ClassVar[int]
    LEGS_FIELD_NUMBER: _ClassVar[int]
    SKIP_REASON_FIELD_NUMBER: _ClassVar[int]
    WAIT_REASON_FIELD_NUMBER: _ClassVar[int]
    PAYOUT_ASSET_ID_FIELD_NUMBER: _ClassVar[int]
    source_asset_id: int
    amount_e18: _u128_pb2.U128
    swap_id: int
    execution: _swap_pb2.Execution
    status: _swap_pb2.SwapStatus
    reason: _swap_pb2.SwapReason
    is_terminal: bool
    executed_amount_e18: _u128_pb2.U128
    unspent_amount_e18: _u128_pb2.U128
    received_amount_e18: _u128_pb2.U128
    legs: _containers.RepeatedCompositeFieldContainer[_swap_pb2.SwapLeg]
    skip_reason: str
    wait_reason: AutoWithdrawConversionWaitReason
    payout_asset_id: int
    def __init__(self, source_asset_id: _Optional[int] = ..., amount_e18: _Optional[_Union[_u128_pb2.U128, _Mapping]] = ..., swap_id: _Optional[int] = ..., execution: _Optional[_Union[_swap_pb2.Execution, _Mapping]] = ..., status: _Optional[_Union[_swap_pb2.SwapStatus, str]] = ..., reason: _Optional[_Union[_swap_pb2.SwapReason, str]] = ..., is_terminal: _Optional[bool] = ..., executed_amount_e18: _Optional[_Union[_u128_pb2.U128, _Mapping]] = ..., unspent_amount_e18: _Optional[_Union[_u128_pb2.U128, _Mapping]] = ..., received_amount_e18: _Optional[_Union[_u128_pb2.U128, _Mapping]] = ..., legs: _Optional[_Iterable[_Union[_swap_pb2.SwapLeg, _Mapping]]] = ..., skip_reason: _Optional[str] = ..., wait_reason: _Optional[_Union[AutoWithdrawConversionWaitReason, str]] = ..., payout_asset_id: _Optional[int] = ...) -> None: ...

class AutoWithdrawCheckAsset(_message.Message):
    __slots__ = ("asset_id", "available_e18", "keep_at_least_e18", "candidate_e18", "minimum_e18", "fee_e18", "required_gross_e18", "hold_reason", "value_usd_e18", "threshold_usd_e18")
    ASSET_ID_FIELD_NUMBER: _ClassVar[int]
    AVAILABLE_E18_FIELD_NUMBER: _ClassVar[int]
    KEEP_AT_LEAST_E18_FIELD_NUMBER: _ClassVar[int]
    CANDIDATE_E18_FIELD_NUMBER: _ClassVar[int]
    MINIMUM_E18_FIELD_NUMBER: _ClassVar[int]
    FEE_E18_FIELD_NUMBER: _ClassVar[int]
    REQUIRED_GROSS_E18_FIELD_NUMBER: _ClassVar[int]
    HOLD_REASON_FIELD_NUMBER: _ClassVar[int]
    VALUE_USD_E18_FIELD_NUMBER: _ClassVar[int]
    THRESHOLD_USD_E18_FIELD_NUMBER: _ClassVar[int]
    asset_id: int
    available_e18: str
    keep_at_least_e18: str
    candidate_e18: str
    minimum_e18: str
    fee_e18: str
    required_gross_e18: str
    hold_reason: str
    value_usd_e18: str
    threshold_usd_e18: str
    def __init__(self, asset_id: _Optional[int] = ..., available_e18: _Optional[str] = ..., keep_at_least_e18: _Optional[str] = ..., candidate_e18: _Optional[str] = ..., minimum_e18: _Optional[str] = ..., fee_e18: _Optional[str] = ..., required_gross_e18: _Optional[str] = ..., hold_reason: _Optional[str] = ..., value_usd_e18: _Optional[str] = ..., threshold_usd_e18: _Optional[str] = ...) -> None: ...

class AutoWithdrawCheckRead(_message.Message):
    __slots__ = ("trading_epoch", "trading_sequence", "read_at")
    TRADING_EPOCH_FIELD_NUMBER: _ClassVar[int]
    TRADING_SEQUENCE_FIELD_NUMBER: _ClassVar[int]
    READ_AT_FIELD_NUMBER: _ClassVar[int]
    trading_epoch: int
    trading_sequence: int
    read_at: _timestamp_pb2.Timestamp
    def __init__(self, trading_epoch: _Optional[int] = ..., trading_sequence: _Optional[int] = ..., read_at: _Optional[_Union[datetime.datetime, _timestamp_pb2.Timestamp, _Mapping]] = ...) -> None: ...

class AutoWithdrawCheck(_message.Message):
    __slots__ = ("rule_id", "rule_version", "first_slot", "last_slot", "slot_count", "outcome", "reason", "run_id", "blocking_run_id", "destinations", "aggregate_usd_e18", "aggregate_threshold_usd_e18", "first_checked_at", "last_checked_at", "first_read", "last_read")
    RULE_ID_FIELD_NUMBER: _ClassVar[int]
    RULE_VERSION_FIELD_NUMBER: _ClassVar[int]
    FIRST_SLOT_FIELD_NUMBER: _ClassVar[int]
    LAST_SLOT_FIELD_NUMBER: _ClassVar[int]
    SLOT_COUNT_FIELD_NUMBER: _ClassVar[int]
    OUTCOME_FIELD_NUMBER: _ClassVar[int]
    REASON_FIELD_NUMBER: _ClassVar[int]
    RUN_ID_FIELD_NUMBER: _ClassVar[int]
    BLOCKING_RUN_ID_FIELD_NUMBER: _ClassVar[int]
    DESTINATIONS_FIELD_NUMBER: _ClassVar[int]
    AGGREGATE_USD_E18_FIELD_NUMBER: _ClassVar[int]
    AGGREGATE_THRESHOLD_USD_E18_FIELD_NUMBER: _ClassVar[int]
    FIRST_CHECKED_AT_FIELD_NUMBER: _ClassVar[int]
    LAST_CHECKED_AT_FIELD_NUMBER: _ClassVar[int]
    FIRST_READ_FIELD_NUMBER: _ClassVar[int]
    LAST_READ_FIELD_NUMBER: _ClassVar[int]
    rule_id: int
    rule_version: int
    first_slot: _timestamp_pb2.Timestamp
    last_slot: _timestamp_pb2.Timestamp
    slot_count: int
    outcome: AutoWithdrawCheckOutcome
    reason: str
    run_id: int
    blocking_run_id: int
    destinations: _containers.RepeatedCompositeFieldContainer[AutoWithdrawCheckAsset]
    aggregate_usd_e18: str
    aggregate_threshold_usd_e18: str
    first_checked_at: _timestamp_pb2.Timestamp
    last_checked_at: _timestamp_pb2.Timestamp
    first_read: AutoWithdrawCheckRead
    last_read: AutoWithdrawCheckRead
    def __init__(self, rule_id: _Optional[int] = ..., rule_version: _Optional[int] = ..., first_slot: _Optional[_Union[datetime.datetime, _timestamp_pb2.Timestamp, _Mapping]] = ..., last_slot: _Optional[_Union[datetime.datetime, _timestamp_pb2.Timestamp, _Mapping]] = ..., slot_count: _Optional[int] = ..., outcome: _Optional[_Union[AutoWithdrawCheckOutcome, str]] = ..., reason: _Optional[str] = ..., run_id: _Optional[int] = ..., blocking_run_id: _Optional[int] = ..., destinations: _Optional[_Iterable[_Union[AutoWithdrawCheckAsset, _Mapping]]] = ..., aggregate_usd_e18: _Optional[str] = ..., aggregate_threshold_usd_e18: _Optional[str] = ..., first_checked_at: _Optional[_Union[datetime.datetime, _timestamp_pb2.Timestamp, _Mapping]] = ..., last_checked_at: _Optional[_Union[datetime.datetime, _timestamp_pb2.Timestamp, _Mapping]] = ..., first_read: _Optional[_Union[AutoWithdrawCheckRead, _Mapping]] = ..., last_read: _Optional[_Union[AutoWithdrawCheckRead, _Mapping]] = ...) -> None: ...

class ListAutoWithdrawChecksRequest(_message.Message):
    __slots__ = ("subaccount_id", "rule_id", "asset_id", "outcomes", "start_time", "end_time", "limit", "page_token")
    SUBACCOUNT_ID_FIELD_NUMBER: _ClassVar[int]
    RULE_ID_FIELD_NUMBER: _ClassVar[int]
    ASSET_ID_FIELD_NUMBER: _ClassVar[int]
    OUTCOMES_FIELD_NUMBER: _ClassVar[int]
    START_TIME_FIELD_NUMBER: _ClassVar[int]
    END_TIME_FIELD_NUMBER: _ClassVar[int]
    LIMIT_FIELD_NUMBER: _ClassVar[int]
    PAGE_TOKEN_FIELD_NUMBER: _ClassVar[int]
    subaccount_id: int
    rule_id: int
    asset_id: int
    outcomes: _containers.RepeatedScalarFieldContainer[AutoWithdrawCheckOutcome]
    start_time: _timestamp_pb2.Timestamp
    end_time: _timestamp_pb2.Timestamp
    limit: int
    page_token: str
    def __init__(self, subaccount_id: _Optional[int] = ..., rule_id: _Optional[int] = ..., asset_id: _Optional[int] = ..., outcomes: _Optional[_Iterable[_Union[AutoWithdrawCheckOutcome, str]]] = ..., start_time: _Optional[_Union[datetime.datetime, _timestamp_pb2.Timestamp, _Mapping]] = ..., end_time: _Optional[_Union[datetime.datetime, _timestamp_pb2.Timestamp, _Mapping]] = ..., limit: _Optional[int] = ..., page_token: _Optional[str] = ...) -> None: ...

class ListAutoWithdrawChecksResponse(_message.Message):
    __slots__ = ("checks", "next_page_token", "coverage_start", "window_start", "window_end")
    CHECKS_FIELD_NUMBER: _ClassVar[int]
    NEXT_PAGE_TOKEN_FIELD_NUMBER: _ClassVar[int]
    COVERAGE_START_FIELD_NUMBER: _ClassVar[int]
    WINDOW_START_FIELD_NUMBER: _ClassVar[int]
    WINDOW_END_FIELD_NUMBER: _ClassVar[int]
    checks: _containers.RepeatedCompositeFieldContainer[AutoWithdrawCheck]
    next_page_token: str
    coverage_start: _timestamp_pb2.Timestamp
    window_start: _timestamp_pb2.Timestamp
    window_end: _timestamp_pb2.Timestamp
    def __init__(self, checks: _Optional[_Iterable[_Union[AutoWithdrawCheck, _Mapping]]] = ..., next_page_token: _Optional[str] = ..., coverage_start: _Optional[_Union[datetime.datetime, _timestamp_pb2.Timestamp, _Mapping]] = ..., window_start: _Optional[_Union[datetime.datetime, _timestamp_pb2.Timestamp, _Mapping]] = ..., window_end: _Optional[_Union[datetime.datetime, _timestamp_pb2.Timestamp, _Mapping]] = ...) -> None: ...

class GetAutoWithdrawRunRequest(_message.Message):
    __slots__ = ("subaccount_id", "run_id")
    SUBACCOUNT_ID_FIELD_NUMBER: _ClassVar[int]
    RUN_ID_FIELD_NUMBER: _ClassVar[int]
    subaccount_id: int
    run_id: int
    def __init__(self, subaccount_id: _Optional[int] = ..., run_id: _Optional[int] = ...) -> None: ...

class GetAutoWithdrawRunResponse(_message.Message):
    __slots__ = ("run",)
    RUN_FIELD_NUMBER: _ClassVar[int]
    run: AutoWithdrawRun
    def __init__(self, run: _Optional[_Union[AutoWithdrawRun, _Mapping]] = ...) -> None: ...

class ListAutoWithdrawRunsRequest(_message.Message):
    __slots__ = ("subaccount_id", "limit", "page_token", "rule_id")
    SUBACCOUNT_ID_FIELD_NUMBER: _ClassVar[int]
    LIMIT_FIELD_NUMBER: _ClassVar[int]
    PAGE_TOKEN_FIELD_NUMBER: _ClassVar[int]
    RULE_ID_FIELD_NUMBER: _ClassVar[int]
    subaccount_id: int
    limit: int
    page_token: str
    rule_id: int
    def __init__(self, subaccount_id: _Optional[int] = ..., limit: _Optional[int] = ..., page_token: _Optional[str] = ..., rule_id: _Optional[int] = ...) -> None: ...

class ListAutoWithdrawRunsResponse(_message.Message):
    __slots__ = ("runs", "next_page_token")
    RUNS_FIELD_NUMBER: _ClassVar[int]
    NEXT_PAGE_TOKEN_FIELD_NUMBER: _ClassVar[int]
    runs: _containers.RepeatedCompositeFieldContainer[AutoWithdrawRun]
    next_page_token: str
    def __init__(self, runs: _Optional[_Iterable[_Union[AutoWithdrawRun, _Mapping]]] = ..., next_page_token: _Optional[str] = ...) -> None: ...

class PreviewAutoWithdrawRunsRequest(_message.Message):
    __slots__ = ("subaccount_id",)
    SUBACCOUNT_ID_FIELD_NUMBER: _ClassVar[int]
    subaccount_id: int
    def __init__(self, subaccount_id: _Optional[int] = ...) -> None: ...

class AutoWithdrawPreviewAsset(_message.Message):
    __slots__ = ("asset_id", "destination_chain_id", "destination_address", "available_e18", "payable_e18", "held_back_e18", "hold_reason", "minimum_e18", "value_usd_e18", "priced_at", "network_fee_e18", "network_fee_sampled_at", "payable_from", "conversion")
    ASSET_ID_FIELD_NUMBER: _ClassVar[int]
    DESTINATION_CHAIN_ID_FIELD_NUMBER: _ClassVar[int]
    DESTINATION_ADDRESS_FIELD_NUMBER: _ClassVar[int]
    AVAILABLE_E18_FIELD_NUMBER: _ClassVar[int]
    PAYABLE_E18_FIELD_NUMBER: _ClassVar[int]
    HELD_BACK_E18_FIELD_NUMBER: _ClassVar[int]
    HOLD_REASON_FIELD_NUMBER: _ClassVar[int]
    MINIMUM_E18_FIELD_NUMBER: _ClassVar[int]
    VALUE_USD_E18_FIELD_NUMBER: _ClassVar[int]
    PRICED_AT_FIELD_NUMBER: _ClassVar[int]
    NETWORK_FEE_E18_FIELD_NUMBER: _ClassVar[int]
    NETWORK_FEE_SAMPLED_AT_FIELD_NUMBER: _ClassVar[int]
    PAYABLE_FROM_FIELD_NUMBER: _ClassVar[int]
    CONVERSION_FIELD_NUMBER: _ClassVar[int]
    asset_id: int
    destination_chain_id: int
    destination_address: str
    available_e18: _u128_pb2.U128
    payable_e18: _u128_pb2.U128
    held_back_e18: _u128_pb2.U128
    hold_reason: str
    minimum_e18: _u128_pb2.U128
    value_usd_e18: _u128_pb2.U128
    priced_at: _timestamp_pb2.Timestamp
    network_fee_e18: _u128_pb2.U128
    network_fee_sampled_at: _timestamp_pb2.Timestamp
    payable_from: _timestamp_pb2.Timestamp
    conversion: AutoWithdrawPreviewConversion
    def __init__(self, asset_id: _Optional[int] = ..., destination_chain_id: _Optional[int] = ..., destination_address: _Optional[str] = ..., available_e18: _Optional[_Union[_u128_pb2.U128, _Mapping]] = ..., payable_e18: _Optional[_Union[_u128_pb2.U128, _Mapping]] = ..., held_back_e18: _Optional[_Union[_u128_pb2.U128, _Mapping]] = ..., hold_reason: _Optional[str] = ..., minimum_e18: _Optional[_Union[_u128_pb2.U128, _Mapping]] = ..., value_usd_e18: _Optional[_Union[_u128_pb2.U128, _Mapping]] = ..., priced_at: _Optional[_Union[datetime.datetime, _timestamp_pb2.Timestamp, _Mapping]] = ..., network_fee_e18: _Optional[_Union[_u128_pb2.U128, _Mapping]] = ..., network_fee_sampled_at: _Optional[_Union[datetime.datetime, _timestamp_pb2.Timestamp, _Mapping]] = ..., payable_from: _Optional[_Union[datetime.datetime, _timestamp_pb2.Timestamp, _Mapping]] = ..., conversion: _Optional[_Union[AutoWithdrawPreviewConversion, _Mapping]] = ...) -> None: ...

class AutoWithdrawPreviewConversion(_message.Message):
    __slots__ = ("payout_asset_id", "expected_amount_out_e18", "min_amount_out_e18", "price_impact_bps", "execution", "skip_reason", "sell_amount_e18")
    PAYOUT_ASSET_ID_FIELD_NUMBER: _ClassVar[int]
    EXPECTED_AMOUNT_OUT_E18_FIELD_NUMBER: _ClassVar[int]
    MIN_AMOUNT_OUT_E18_FIELD_NUMBER: _ClassVar[int]
    PRICE_IMPACT_BPS_FIELD_NUMBER: _ClassVar[int]
    EXECUTION_FIELD_NUMBER: _ClassVar[int]
    SKIP_REASON_FIELD_NUMBER: _ClassVar[int]
    SELL_AMOUNT_E18_FIELD_NUMBER: _ClassVar[int]
    payout_asset_id: int
    expected_amount_out_e18: _u128_pb2.U128
    min_amount_out_e18: _u128_pb2.U128
    price_impact_bps: int
    execution: _swap_pb2.Execution
    skip_reason: str
    sell_amount_e18: _u128_pb2.U128
    def __init__(self, payout_asset_id: _Optional[int] = ..., expected_amount_out_e18: _Optional[_Union[_u128_pb2.U128, _Mapping]] = ..., min_amount_out_e18: _Optional[_Union[_u128_pb2.U128, _Mapping]] = ..., price_impact_bps: _Optional[int] = ..., execution: _Optional[_Union[_swap_pb2.Execution, _Mapping]] = ..., skip_reason: _Optional[str] = ..., sell_amount_e18: _Optional[_Union[_u128_pb2.U128, _Mapping]] = ...) -> None: ...

class AutoWithdrawRulePreview(_message.Message):
    __slots__ = ("rule_id", "rule_version", "status", "next_run_at", "pause", "min_usd_value_e18", "assets")
    RULE_ID_FIELD_NUMBER: _ClassVar[int]
    RULE_VERSION_FIELD_NUMBER: _ClassVar[int]
    STATUS_FIELD_NUMBER: _ClassVar[int]
    NEXT_RUN_AT_FIELD_NUMBER: _ClassVar[int]
    PAUSE_FIELD_NUMBER: _ClassVar[int]
    MIN_USD_VALUE_E18_FIELD_NUMBER: _ClassVar[int]
    ASSETS_FIELD_NUMBER: _ClassVar[int]
    rule_id: int
    rule_version: int
    status: AutoWithdrawPreviewStatus
    next_run_at: _timestamp_pb2.Timestamp
    pause: AutoWithdrawPause
    min_usd_value_e18: _u128_pb2.U128
    assets: _containers.RepeatedCompositeFieldContainer[AutoWithdrawPreviewAsset]
    def __init__(self, rule_id: _Optional[int] = ..., rule_version: _Optional[int] = ..., status: _Optional[_Union[AutoWithdrawPreviewStatus, str]] = ..., next_run_at: _Optional[_Union[datetime.datetime, _timestamp_pb2.Timestamp, _Mapping]] = ..., pause: _Optional[_Union[AutoWithdrawPause, _Mapping]] = ..., min_usd_value_e18: _Optional[_Union[_u128_pb2.U128, _Mapping]] = ..., assets: _Optional[_Iterable[_Union[AutoWithdrawPreviewAsset, _Mapping]]] = ...) -> None: ...

class PreviewAutoWithdrawRunsResponse(_message.Message):
    __slots__ = ("previews", "computed_at")
    PREVIEWS_FIELD_NUMBER: _ClassVar[int]
    COMPUTED_AT_FIELD_NUMBER: _ClassVar[int]
    previews: _containers.RepeatedCompositeFieldContainer[AutoWithdrawRulePreview]
    computed_at: _timestamp_pb2.Timestamp
    def __init__(self, previews: _Optional[_Iterable[_Union[AutoWithdrawRulePreview, _Mapping]]] = ..., computed_at: _Optional[_Union[datetime.datetime, _timestamp_pb2.Timestamp, _Mapping]] = ...) -> None: ...
