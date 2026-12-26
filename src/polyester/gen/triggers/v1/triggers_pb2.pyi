import datetime

from polyester.gen.buf.validate import validate_pb2 as _validate_pb2
from polyester.gen.google.api import annotations_pb2 as _annotations_pb2
from polyester.gen.google.api import field_behavior_pb2 as _field_behavior_pb2
from google.protobuf import timestamp_pb2 as _timestamp_pb2
from polyester.gen.orders.v1 import orders_pb2 as _orders_pb2
from polyester.gen.polyester.type.v1 import u128_pb2 as _u128_pb2
from polyester.gen.polyester.api import options_pb2 as _options_pb2
from google.protobuf.internal import containers as _containers
from google.protobuf.internal import enum_type_wrapper as _enum_type_wrapper
from google.protobuf import descriptor as _descriptor
from google.protobuf import message as _message
from collections.abc import Iterable as _Iterable, Mapping as _Mapping
from typing import ClassVar as _ClassVar, Optional as _Optional, Union as _Union

DESCRIPTOR: _descriptor.FileDescriptor

class TriggerType(int, metaclass=_enum_type_wrapper.EnumTypeWrapper):
    __slots__ = ()
    TRIGGER_TYPE_UNSPECIFIED: _ClassVar[TriggerType]
    STOP_LOSS: _ClassVar[TriggerType]
    TAKE_PROFIT: _ClassVar[TriggerType]
    TRAILING_STOP: _ClassVar[TriggerType]
    TWAP: _ClassVar[TriggerType]
    LADDER: _ClassVar[TriggerType]
    POV: _ClassVar[TriggerType]

class TriggerStatus(int, metaclass=_enum_type_wrapper.EnumTypeWrapper):
    __slots__ = ()
    STATUS_UNSPECIFIED: _ClassVar[TriggerStatus]
    STATUS_CREATED: _ClassVar[TriggerStatus]
    STATUS_ARMED: _ClassVar[TriggerStatus]
    STATUS_RUNNING: _ClassVar[TriggerStatus]
    STATUS_COMPLETED: _ClassVar[TriggerStatus]
    STATUS_CANCELED: _ClassVar[TriggerStatus]
    STATUS_FAILED: _ClassVar[TriggerStatus]
    STATUS_PAUSED: _ClassVar[TriggerStatus]

class TriggerEventType(int, metaclass=_enum_type_wrapper.EnumTypeWrapper):
    __slots__ = ()
    EVENT_UNSPECIFIED: _ClassVar[TriggerEventType]
    EVENT_FIRED: _ClassVar[TriggerEventType]
    EVENT_CANCELED: _ClassVar[TriggerEventType]
    EVENT_UPDATED: _ClassVar[TriggerEventType]
    EVENT_FAILED: _ClassVar[TriggerEventType]
    EVENT_ACTIVATED: _ClassVar[TriggerEventType]
    EVENT_ARMED: _ClassVar[TriggerEventType]
    EVENT_FIRE_REFUSED: _ClassVar[TriggerEventType]
    EVENT_EXIT_MODIFIED: _ClassVar[TriggerEventType]

class TriggerCancelReason(int, metaclass=_enum_type_wrapper.EnumTypeWrapper):
    __slots__ = ()
    TRIGGER_CANCEL_REASON_UNSPECIFIED: _ClassVar[TriggerCancelReason]
    TRIGGER_CANCEL_REASON_USER_REQUEST: _ClassVar[TriggerCancelReason]
    TRIGGER_CANCEL_REASON_OCO: _ClassVar[TriggerCancelReason]
    TRIGGER_CANCEL_REASON_PARENT_CANCELED_NO_FILL: _ClassVar[TriggerCancelReason]
    TRIGGER_CANCEL_REASON_SELF_TRADE_PREVENTION: _ClassVar[TriggerCancelReason]
    TRIGGER_CANCEL_REASON_ACCOUNT_REPAIR: _ClassVar[TriggerCancelReason]
    TRIGGER_CANCEL_REASON_PAIR_DRAIN_TRIGGER: _ClassVar[TriggerCancelReason]
    TRIGGER_CANCEL_REASON_PAIR_DRAIN_TWAP: _ClassVar[TriggerCancelReason]
    TRIGGER_CANCEL_REASON_PAIR_DRAIN_LADDER: _ClassVar[TriggerCancelReason]
    TRIGGER_CANCEL_REASON_PAIR_DRAIN_ATTACHED_LEG: _ClassVar[TriggerCancelReason]
    TRIGGER_CANCEL_REASON_EXPIRED: _ClassVar[TriggerCancelReason]
    TRIGGER_CANCEL_REASON_PAIR_DRAIN_POV: _ClassVar[TriggerCancelReason]
    TRIGGER_CANCEL_REASON_MARKET_HALTED: _ClassVar[TriggerCancelReason]
    TRIGGER_CANCEL_REASON_CANCEL_ALL: _ClassVar[TriggerCancelReason]
    TRIGGER_CANCEL_REASON_LIQUIDATION: _ClassVar[TriggerCancelReason]
    TRIGGER_CANCEL_REASON_MISSING_REASON_CODE: _ClassVar[TriggerCancelReason]
    TRIGGER_CANCEL_REASON_INTERNAL_ERROR: _ClassVar[TriggerCancelReason]

class TriggerFailureReason(int, metaclass=_enum_type_wrapper.EnumTypeWrapper):
    __slots__ = ()
    TRIGGER_FAILURE_REASON_UNSPECIFIED: _ClassVar[TriggerFailureReason]
    TRIGGER_FAILURE_REASON_INSUFFICIENT_FUNDS: _ClassVar[TriggerFailureReason]
    TRIGGER_FAILURE_REASON_UNKNOWN_SYMBOL: _ClassVar[TriggerFailureReason]
    TRIGGER_FAILURE_REASON_BAD_PRICE: _ClassVar[TriggerFailureReason]
    TRIGGER_FAILURE_REASON_BAD_QTY: _ClassVar[TriggerFailureReason]
    TRIGGER_FAILURE_REASON_MIN_NOTIONAL: _ClassVar[TriggerFailureReason]
    TRIGGER_FAILURE_REASON_QTY_STEP_SIZE: _ClassVar[TriggerFailureReason]
    TRIGGER_FAILURE_REASON_CONFLICT_DUPLICATE_CLIENT_ORDER_ID: _ClassVar[TriggerFailureReason]
    TRIGGER_FAILURE_REASON_UNAVAILABLE: _ClassVar[TriggerFailureReason]
    TRIGGER_FAILURE_REASON_FEE_ASSET_NOT_ALLOWED: _ClassVar[TriggerFailureReason]
    TRIGGER_FAILURE_REASON_PAIR_DISABLED: _ClassVar[TriggerFailureReason]
    TRIGGER_FAILURE_REASON_ORDER_UNKNOWN: _ClassVar[TriggerFailureReason]
    TRIGGER_FAILURE_REASON_INTERNAL_ERROR: _ClassVar[TriggerFailureReason]
    TRIGGER_FAILURE_REASON_POLICY_MARKET_DENY: _ClassVar[TriggerFailureReason]
    TRIGGER_FAILURE_REASON_POLICY_MAX_NOTIONAL: _ClassVar[TriggerFailureReason]
    TRIGGER_FAILURE_REASON_POLICY_TRADING_HALTED: _ClassVar[TriggerFailureReason]
    TRIGGER_FAILURE_REASON_POLICY_SPOT_TRADE_DENY: _ClassVar[TriggerFailureReason]
    TRIGGER_FAILURE_REASON_PRICE_TICK_SIZE: _ClassVar[TriggerFailureReason]
    TRIGGER_FAILURE_REASON_MIN_QTY: _ClassVar[TriggerFailureReason]
    TRIGGER_FAILURE_REASON_POLICY_MAX_OPEN_ORDERS: _ClassVar[TriggerFailureReason]
    TRIGGER_FAILURE_REASON_MODIFICATION_REQUIRES_REPLACE: _ClassVar[TriggerFailureReason]
    TRIGGER_FAILURE_REASON_CONFLICT_IDEMPOTENCY_KEY_REUSE: _ClassVar[TriggerFailureReason]
    TRIGGER_FAILURE_REASON_MARKET_PRICE_UNAVAILABLE: _ClassVar[TriggerFailureReason]
    TRIGGER_FAILURE_REASON_TRIGGER_PRICE_INVALID: _ClassVar[TriggerFailureReason]
    TRIGGER_FAILURE_REASON_TRIGGER_PRICE_SOURCE_UNSUPPORTED: _ClassVar[TriggerFailureReason]
    TRIGGER_FAILURE_REASON_TRAILING_DISTANCE_INVALID: _ClassVar[TriggerFailureReason]
    TRIGGER_FAILURE_REASON_MAX_SLIPPAGE_INVALID: _ClassVar[TriggerFailureReason]
    TRIGGER_FAILURE_REASON_PAIR_CANCEL_ONLY: _ClassVar[TriggerFailureReason]
    TRIGGER_FAILURE_REASON_PAIR_POST_ONLY: _ClassVar[TriggerFailureReason]
    TRIGGER_FAILURE_REASON_PAIR_REDUCE_ONLY: _ClassVar[TriggerFailureReason]
    TRIGGER_FAILURE_REASON_RISK_LIMIT: _ClassVar[TriggerFailureReason]
    TRIGGER_FAILURE_REASON_MARKET_HALTED: _ClassVar[TriggerFailureReason]
    TRIGGER_FAILURE_REASON_ACCOUNT_UNKNOWN: _ClassVar[TriggerFailureReason]
    TRIGGER_FAILURE_REASON_POST_ONLY_CROSS: _ClassVar[TriggerFailureReason]
    TRIGGER_FAILURE_REASON_REDUCE_ONLY_BLOCKED: _ClassVar[TriggerFailureReason]
    TRIGGER_FAILURE_REASON_PRICE_BAND_VIOLATION: _ClassVar[TriggerFailureReason]
    TRIGGER_FAILURE_REASON_MARKET_CAP_VIOLATION: _ClassVar[TriggerFailureReason]
    TRIGGER_FAILURE_REASON_EMPTY_BOOK: _ClassVar[TriggerFailureReason]
    TRIGGER_FAILURE_REASON_FOK_INSUFFICIENT_LIQUIDITY: _ClassVar[TriggerFailureReason]
    TRIGGER_FAILURE_REASON_ORDER_ALREADY_TERMINAL: _ClassVar[TriggerFailureReason]
    TRIGGER_FAILURE_REASON_STALE_QUOTE: _ClassVar[TriggerFailureReason]
    TRIGGER_FAILURE_REASON_QUOTE_SIZE_TOO_SMALL: _ClassVar[TriggerFailureReason]
    TRIGGER_FAILURE_REASON_RATE_LIMIT_EXCEEDED: _ClassVar[TriggerFailureReason]
    TRIGGER_FAILURE_REASON_MAX_QTY: _ClassVar[TriggerFailureReason]
    TRIGGER_FAILURE_REASON_MAX_NOTIONAL: _ClassVar[TriggerFailureReason]
    TRIGGER_FAILURE_REASON_INVALID_ORDER_ID: _ClassVar[TriggerFailureReason]
    TRIGGER_FAILURE_REASON_CHILD_QTY_RAISE_NOT_ALLOWED: _ClassVar[TriggerFailureReason]
    TRIGGER_FAILURE_REASON_SETTLEMENT_BACKLOGGED: _ClassVar[TriggerFailureReason]
    TRIGGER_FAILURE_REASON_ATTACHED_LEGS_EXCEEDED: _ClassVar[TriggerFailureReason]
    TRIGGER_FAILURE_REASON_FEE_ASSET_INVALID: _ClassVar[TriggerFailureReason]
    TRIGGER_FAILURE_REASON_FEE_CEILING_INVALID: _ClassVar[TriggerFailureReason]
    TRIGGER_FAILURE_REASON_UNSUPPORTED_FIELD_SET: _ClassVar[TriggerFailureReason]
    TRIGGER_FAILURE_REASON_TRIGGER_FIRE_LIMIT_REACHED: _ClassVar[TriggerFailureReason]
    TRIGGER_FAILURE_REASON_CONDITION_FLAGS_INVALID: _ClassVar[TriggerFailureReason]
    TRIGGER_FAILURE_REASON_CONDITION_PARAMETER_SET: _ClassVar[TriggerFailureReason]
    TRIGGER_FAILURE_REASON_TWAP_CAPACITY_REACHED: _ClassVar[TriggerFailureReason]
    TRIGGER_FAILURE_REASON_CHILD_ORDER_INCONSISTENT: _ClassVar[TriggerFailureReason]
    TRIGGER_FAILURE_REASON_INDEX_PRICE_UNAVAILABLE: _ClassVar[TriggerFailureReason]
    TRIGGER_FAILURE_REASON_TRIGGER_STOPPING: _ClassVar[TriggerFailureReason]
    TRIGGER_FAILURE_REASON_PRICE_LEVEL_QUANTITY_LIMIT: _ClassVar[TriggerFailureReason]
    TRIGGER_FAILURE_REASON_MARKET_QUOTE_STALE: _ClassVar[TriggerFailureReason]
    TRIGGER_FAILURE_REASON_MARKET_QUOTE_UNHEALTHY: _ClassVar[TriggerFailureReason]
    TRIGGER_FAILURE_REASON_INVALID_TIME_IN_FORCE: _ClassVar[TriggerFailureReason]
    TRIGGER_FAILURE_REASON_DUPLICATE_ORDER_ID: _ClassVar[TriggerFailureReason]
    TRIGGER_FAILURE_REASON_MAX_OPEN_ORDERS_TOTAL: _ClassVar[TriggerFailureReason]
    TRIGGER_FAILURE_REASON_STP_MODE_NOT_ALLOWED: _ClassVar[TriggerFailureReason]
    TRIGGER_FAILURE_REASON_PAIR_BACKLOGGED: _ClassVar[TriggerFailureReason]
    TRIGGER_FAILURE_REASON_PRICE_LEVELS_EXHAUSTED: _ClassVar[TriggerFailureReason]
    TRIGGER_FAILURE_REASON_CLIENT_ORDER_IDS_EXHAUSTED: _ClassVar[TriggerFailureReason]
    TRIGGER_FAILURE_REASON_ORDER_ID_CONFLICT: _ClassVar[TriggerFailureReason]
    TRIGGER_FAILURE_REASON_INVALID_SIDE: _ClassVar[TriggerFailureReason]
    TRIGGER_FAILURE_REASON_INVALID_ORDER_TYPE: _ClassVar[TriggerFailureReason]
    TRIGGER_FAILURE_REASON_INVALID_STP_MODE: _ClassVar[TriggerFailureReason]
    TRIGGER_FAILURE_REASON_INVALID_ORDER_FLAGS: _ClassVar[TriggerFailureReason]
    TRIGGER_FAILURE_REASON_ORDER_SEQUENCE_EXHAUSTED: _ClassVar[TriggerFailureReason]
    TRIGGER_FAILURE_REASON_FEE_SCHEDULE_UNAVAILABLE: _ClassVar[TriggerFailureReason]
    TRIGGER_FAILURE_REASON_POLICY_UNAVAILABLE: _ClassVar[TriggerFailureReason]
    TRIGGER_FAILURE_REASON_NEW_ACCOUNT_CAPACITY_REACHED: _ClassVar[TriggerFailureReason]
    TRIGGER_FAILURE_REASON_TRIGGER_TYPE_NOT_SUPPORTED: _ClassVar[TriggerFailureReason]
    TRIGGER_FAILURE_REASON_TRIGGER_DIRECTION_INVALID: _ClassVar[TriggerFailureReason]
    TRIGGER_FAILURE_REASON_TRIGGER_QTY_INVALID: _ClassVar[TriggerFailureReason]
    TRIGGER_FAILURE_REASON_ACCOUNT_ROUTING_INVALID: _ClassVar[TriggerFailureReason]
    TRIGGER_FAILURE_REASON_CLIENT_TRIGGER_ID_INVALID: _ClassVar[TriggerFailureReason]
    TRIGGER_FAILURE_REASON_SLIPPAGE_TICKS_INVALID: _ClassVar[TriggerFailureReason]
    TRIGGER_FAILURE_REASON_SLIPPAGE_BPS_INVALID: _ClassVar[TriggerFailureReason]
    TRIGGER_FAILURE_REASON_TRIGGER_CAPACITY_REACHED: _ClassVar[TriggerFailureReason]
    TRIGGER_FAILURE_REASON_LIMIT_CHILD_SLIPPAGE_SET: _ClassVar[TriggerFailureReason]
    TRIGGER_FAILURE_REASON_SLIPPAGE_BOUNDS_CONFLICT: _ClassVar[TriggerFailureReason]
    TRIGGER_FAILURE_REASON_TWAP_INTERVAL_INVALID: _ClassVar[TriggerFailureReason]
    TRIGGER_FAILURE_REASON_LADDER_RANGE_TOO_NARROW: _ClassVar[TriggerFailureReason]
    TRIGGER_FAILURE_REASON_LADDER_LEVELS_INVALID: _ClassVar[TriggerFailureReason]
    TRIGGER_FAILURE_REASON_ORDER_LIMITS_UNAVAILABLE: _ClassVar[TriggerFailureReason]
    TRIGGER_FAILURE_REASON_ORDER_TYPE_NOT_ALLOWED_IN_AUCTION: _ClassVar[TriggerFailureReason]
    TRIGGER_FAILURE_REASON_POST_ONLY_NOT_ALLOWED_IN_AUCTION: _ClassVar[TriggerFailureReason]
    TRIGGER_FAILURE_REASON_ACCOUNT_REPAIRING: _ClassVar[TriggerFailureReason]
    TRIGGER_FAILURE_REASON_TRIGGER_WOULD_TRIGGER_IMMEDIATELY: _ClassVar[TriggerFailureReason]
    TRIGGER_FAILURE_REASON_MAX_OPEN_ORDERS_PER_PAIR: _ClassVar[TriggerFailureReason]
    TRIGGER_FAILURE_REASON_SELF_TRADE_PREVENTED: _ClassVar[TriggerFailureReason]
    TRIGGER_FAILURE_REASON_POV_RATE_INVALID: _ClassVar[TriggerFailureReason]
    TRIGGER_FAILURE_REASON_POV_DURATION_INVALID: _ClassVar[TriggerFailureReason]
    TRIGGER_FAILURE_REASON_LEG_CHILD_LIMIT: _ClassVar[TriggerFailureReason]
    TRIGGER_FAILURE_REASON_CELL_BOOK_FULL: _ClassVar[TriggerFailureReason]
    TRIGGER_FAILURE_REASON_TWAP_SIZE_VARIANCE_INVALID: _ClassVar[TriggerFailureReason]
    TRIGGER_FAILURE_REASON_INSUFFICIENT_MARGIN: _ClassVar[TriggerFailureReason]
    TRIGGER_FAILURE_REASON_INDEX_PRICE_STALE: _ClassVar[TriggerFailureReason]
    TRIGGER_FAILURE_REASON_LENDING_POOL_UNAVAILABLE: _ClassVar[TriggerFailureReason]
    TRIGGER_FAILURE_REASON_ACCOUNT_LIQUIDATING: _ClassVar[TriggerFailureReason]
    TRIGGER_FAILURE_REASON_CAPITAL_VIEW_UNAVAILABLE: _ClassVar[TriggerFailureReason]
    TRIGGER_FAILURE_REASON_EXIT_PRICE_OUT_OF_BOUNDS: _ClassVar[TriggerFailureReason]
    TRIGGER_FAILURE_REASON_EXIT_MARGIN_INSUFFICIENT: _ClassVar[TriggerFailureReason]

class LadderDistribution(int, metaclass=_enum_type_wrapper.EnumTypeWrapper):
    __slots__ = ()
    LADDER_DISTRIBUTION_UNSPECIFIED: _ClassVar[LadderDistribution]
    EVEN: _ClassVar[LadderDistribution]
    LINEAR_INCREASING: _ClassVar[LadderDistribution]
    LINEAR_DECREASING: _ClassVar[LadderDistribution]
    EXPONENTIAL: _ClassVar[LadderDistribution]
    CUSTOM: _ClassVar[LadderDistribution]

class LadderOutcome(int, metaclass=_enum_type_wrapper.EnumTypeWrapper):
    __slots__ = ()
    LADDER_OUTCOME_UNSPECIFIED: _ClassVar[LadderOutcome]
    ALL_ADMITTED: _ClassVar[LadderOutcome]
    MIXED_REJECTIONS: _ClassVar[LadderOutcome]
    ALL_CHILDREN_REJECTED: _ClassVar[LadderOutcome]
TRIGGER_TYPE_UNSPECIFIED: TriggerType
STOP_LOSS: TriggerType
TAKE_PROFIT: TriggerType
TRAILING_STOP: TriggerType
TWAP: TriggerType
LADDER: TriggerType
POV: TriggerType
STATUS_UNSPECIFIED: TriggerStatus
STATUS_CREATED: TriggerStatus
STATUS_ARMED: TriggerStatus
STATUS_RUNNING: TriggerStatus
STATUS_COMPLETED: TriggerStatus
STATUS_CANCELED: TriggerStatus
STATUS_FAILED: TriggerStatus
STATUS_PAUSED: TriggerStatus
EVENT_UNSPECIFIED: TriggerEventType
EVENT_FIRED: TriggerEventType
EVENT_CANCELED: TriggerEventType
EVENT_UPDATED: TriggerEventType
EVENT_FAILED: TriggerEventType
EVENT_ACTIVATED: TriggerEventType
EVENT_ARMED: TriggerEventType
EVENT_FIRE_REFUSED: TriggerEventType
EVENT_EXIT_MODIFIED: TriggerEventType
TRIGGER_CANCEL_REASON_UNSPECIFIED: TriggerCancelReason
TRIGGER_CANCEL_REASON_USER_REQUEST: TriggerCancelReason
TRIGGER_CANCEL_REASON_OCO: TriggerCancelReason
TRIGGER_CANCEL_REASON_PARENT_CANCELED_NO_FILL: TriggerCancelReason
TRIGGER_CANCEL_REASON_SELF_TRADE_PREVENTION: TriggerCancelReason
TRIGGER_CANCEL_REASON_ACCOUNT_REPAIR: TriggerCancelReason
TRIGGER_CANCEL_REASON_PAIR_DRAIN_TRIGGER: TriggerCancelReason
TRIGGER_CANCEL_REASON_PAIR_DRAIN_TWAP: TriggerCancelReason
TRIGGER_CANCEL_REASON_PAIR_DRAIN_LADDER: TriggerCancelReason
TRIGGER_CANCEL_REASON_PAIR_DRAIN_ATTACHED_LEG: TriggerCancelReason
TRIGGER_CANCEL_REASON_EXPIRED: TriggerCancelReason
TRIGGER_CANCEL_REASON_PAIR_DRAIN_POV: TriggerCancelReason
TRIGGER_CANCEL_REASON_MARKET_HALTED: TriggerCancelReason
TRIGGER_CANCEL_REASON_CANCEL_ALL: TriggerCancelReason
TRIGGER_CANCEL_REASON_LIQUIDATION: TriggerCancelReason
TRIGGER_CANCEL_REASON_MISSING_REASON_CODE: TriggerCancelReason
TRIGGER_CANCEL_REASON_INTERNAL_ERROR: TriggerCancelReason
TRIGGER_FAILURE_REASON_UNSPECIFIED: TriggerFailureReason
TRIGGER_FAILURE_REASON_INSUFFICIENT_FUNDS: TriggerFailureReason
TRIGGER_FAILURE_REASON_UNKNOWN_SYMBOL: TriggerFailureReason
TRIGGER_FAILURE_REASON_BAD_PRICE: TriggerFailureReason
TRIGGER_FAILURE_REASON_BAD_QTY: TriggerFailureReason
TRIGGER_FAILURE_REASON_MIN_NOTIONAL: TriggerFailureReason
TRIGGER_FAILURE_REASON_QTY_STEP_SIZE: TriggerFailureReason
TRIGGER_FAILURE_REASON_CONFLICT_DUPLICATE_CLIENT_ORDER_ID: TriggerFailureReason
TRIGGER_FAILURE_REASON_UNAVAILABLE: TriggerFailureReason
TRIGGER_FAILURE_REASON_FEE_ASSET_NOT_ALLOWED: TriggerFailureReason
TRIGGER_FAILURE_REASON_PAIR_DISABLED: TriggerFailureReason
TRIGGER_FAILURE_REASON_ORDER_UNKNOWN: TriggerFailureReason
TRIGGER_FAILURE_REASON_INTERNAL_ERROR: TriggerFailureReason
TRIGGER_FAILURE_REASON_POLICY_MARKET_DENY: TriggerFailureReason
TRIGGER_FAILURE_REASON_POLICY_MAX_NOTIONAL: TriggerFailureReason
TRIGGER_FAILURE_REASON_POLICY_TRADING_HALTED: TriggerFailureReason
TRIGGER_FAILURE_REASON_POLICY_SPOT_TRADE_DENY: TriggerFailureReason
TRIGGER_FAILURE_REASON_PRICE_TICK_SIZE: TriggerFailureReason
TRIGGER_FAILURE_REASON_MIN_QTY: TriggerFailureReason
TRIGGER_FAILURE_REASON_POLICY_MAX_OPEN_ORDERS: TriggerFailureReason
TRIGGER_FAILURE_REASON_MODIFICATION_REQUIRES_REPLACE: TriggerFailureReason
TRIGGER_FAILURE_REASON_CONFLICT_IDEMPOTENCY_KEY_REUSE: TriggerFailureReason
TRIGGER_FAILURE_REASON_MARKET_PRICE_UNAVAILABLE: TriggerFailureReason
TRIGGER_FAILURE_REASON_TRIGGER_PRICE_INVALID: TriggerFailureReason
TRIGGER_FAILURE_REASON_TRIGGER_PRICE_SOURCE_UNSUPPORTED: TriggerFailureReason
TRIGGER_FAILURE_REASON_TRAILING_DISTANCE_INVALID: TriggerFailureReason
TRIGGER_FAILURE_REASON_MAX_SLIPPAGE_INVALID: TriggerFailureReason
TRIGGER_FAILURE_REASON_PAIR_CANCEL_ONLY: TriggerFailureReason
TRIGGER_FAILURE_REASON_PAIR_POST_ONLY: TriggerFailureReason
TRIGGER_FAILURE_REASON_PAIR_REDUCE_ONLY: TriggerFailureReason
TRIGGER_FAILURE_REASON_RISK_LIMIT: TriggerFailureReason
TRIGGER_FAILURE_REASON_MARKET_HALTED: TriggerFailureReason
TRIGGER_FAILURE_REASON_ACCOUNT_UNKNOWN: TriggerFailureReason
TRIGGER_FAILURE_REASON_POST_ONLY_CROSS: TriggerFailureReason
TRIGGER_FAILURE_REASON_REDUCE_ONLY_BLOCKED: TriggerFailureReason
TRIGGER_FAILURE_REASON_PRICE_BAND_VIOLATION: TriggerFailureReason
TRIGGER_FAILURE_REASON_MARKET_CAP_VIOLATION: TriggerFailureReason
TRIGGER_FAILURE_REASON_EMPTY_BOOK: TriggerFailureReason
TRIGGER_FAILURE_REASON_FOK_INSUFFICIENT_LIQUIDITY: TriggerFailureReason
TRIGGER_FAILURE_REASON_ORDER_ALREADY_TERMINAL: TriggerFailureReason
TRIGGER_FAILURE_REASON_STALE_QUOTE: TriggerFailureReason
TRIGGER_FAILURE_REASON_QUOTE_SIZE_TOO_SMALL: TriggerFailureReason
TRIGGER_FAILURE_REASON_RATE_LIMIT_EXCEEDED: TriggerFailureReason
TRIGGER_FAILURE_REASON_MAX_QTY: TriggerFailureReason
TRIGGER_FAILURE_REASON_MAX_NOTIONAL: TriggerFailureReason
TRIGGER_FAILURE_REASON_INVALID_ORDER_ID: TriggerFailureReason
TRIGGER_FAILURE_REASON_CHILD_QTY_RAISE_NOT_ALLOWED: TriggerFailureReason
TRIGGER_FAILURE_REASON_SETTLEMENT_BACKLOGGED: TriggerFailureReason
TRIGGER_FAILURE_REASON_ATTACHED_LEGS_EXCEEDED: TriggerFailureReason
TRIGGER_FAILURE_REASON_FEE_ASSET_INVALID: TriggerFailureReason
TRIGGER_FAILURE_REASON_FEE_CEILING_INVALID: TriggerFailureReason
TRIGGER_FAILURE_REASON_UNSUPPORTED_FIELD_SET: TriggerFailureReason
TRIGGER_FAILURE_REASON_TRIGGER_FIRE_LIMIT_REACHED: TriggerFailureReason
TRIGGER_FAILURE_REASON_CONDITION_FLAGS_INVALID: TriggerFailureReason
TRIGGER_FAILURE_REASON_CONDITION_PARAMETER_SET: TriggerFailureReason
TRIGGER_FAILURE_REASON_TWAP_CAPACITY_REACHED: TriggerFailureReason
TRIGGER_FAILURE_REASON_CHILD_ORDER_INCONSISTENT: TriggerFailureReason
TRIGGER_FAILURE_REASON_INDEX_PRICE_UNAVAILABLE: TriggerFailureReason
TRIGGER_FAILURE_REASON_TRIGGER_STOPPING: TriggerFailureReason
TRIGGER_FAILURE_REASON_PRICE_LEVEL_QUANTITY_LIMIT: TriggerFailureReason
TRIGGER_FAILURE_REASON_MARKET_QUOTE_STALE: TriggerFailureReason
TRIGGER_FAILURE_REASON_MARKET_QUOTE_UNHEALTHY: TriggerFailureReason
TRIGGER_FAILURE_REASON_INVALID_TIME_IN_FORCE: TriggerFailureReason
TRIGGER_FAILURE_REASON_DUPLICATE_ORDER_ID: TriggerFailureReason
TRIGGER_FAILURE_REASON_MAX_OPEN_ORDERS_TOTAL: TriggerFailureReason
TRIGGER_FAILURE_REASON_STP_MODE_NOT_ALLOWED: TriggerFailureReason
TRIGGER_FAILURE_REASON_PAIR_BACKLOGGED: TriggerFailureReason
TRIGGER_FAILURE_REASON_PRICE_LEVELS_EXHAUSTED: TriggerFailureReason
TRIGGER_FAILURE_REASON_CLIENT_ORDER_IDS_EXHAUSTED: TriggerFailureReason
TRIGGER_FAILURE_REASON_ORDER_ID_CONFLICT: TriggerFailureReason
TRIGGER_FAILURE_REASON_INVALID_SIDE: TriggerFailureReason
TRIGGER_FAILURE_REASON_INVALID_ORDER_TYPE: TriggerFailureReason
TRIGGER_FAILURE_REASON_INVALID_STP_MODE: TriggerFailureReason
TRIGGER_FAILURE_REASON_INVALID_ORDER_FLAGS: TriggerFailureReason
TRIGGER_FAILURE_REASON_ORDER_SEQUENCE_EXHAUSTED: TriggerFailureReason
TRIGGER_FAILURE_REASON_FEE_SCHEDULE_UNAVAILABLE: TriggerFailureReason
TRIGGER_FAILURE_REASON_POLICY_UNAVAILABLE: TriggerFailureReason
TRIGGER_FAILURE_REASON_NEW_ACCOUNT_CAPACITY_REACHED: TriggerFailureReason
TRIGGER_FAILURE_REASON_TRIGGER_TYPE_NOT_SUPPORTED: TriggerFailureReason
TRIGGER_FAILURE_REASON_TRIGGER_DIRECTION_INVALID: TriggerFailureReason
TRIGGER_FAILURE_REASON_TRIGGER_QTY_INVALID: TriggerFailureReason
TRIGGER_FAILURE_REASON_ACCOUNT_ROUTING_INVALID: TriggerFailureReason
TRIGGER_FAILURE_REASON_CLIENT_TRIGGER_ID_INVALID: TriggerFailureReason
TRIGGER_FAILURE_REASON_SLIPPAGE_TICKS_INVALID: TriggerFailureReason
TRIGGER_FAILURE_REASON_SLIPPAGE_BPS_INVALID: TriggerFailureReason
TRIGGER_FAILURE_REASON_TRIGGER_CAPACITY_REACHED: TriggerFailureReason
TRIGGER_FAILURE_REASON_LIMIT_CHILD_SLIPPAGE_SET: TriggerFailureReason
TRIGGER_FAILURE_REASON_SLIPPAGE_BOUNDS_CONFLICT: TriggerFailureReason
TRIGGER_FAILURE_REASON_TWAP_INTERVAL_INVALID: TriggerFailureReason
TRIGGER_FAILURE_REASON_LADDER_RANGE_TOO_NARROW: TriggerFailureReason
TRIGGER_FAILURE_REASON_LADDER_LEVELS_INVALID: TriggerFailureReason
TRIGGER_FAILURE_REASON_ORDER_LIMITS_UNAVAILABLE: TriggerFailureReason
TRIGGER_FAILURE_REASON_ORDER_TYPE_NOT_ALLOWED_IN_AUCTION: TriggerFailureReason
TRIGGER_FAILURE_REASON_POST_ONLY_NOT_ALLOWED_IN_AUCTION: TriggerFailureReason
TRIGGER_FAILURE_REASON_ACCOUNT_REPAIRING: TriggerFailureReason
TRIGGER_FAILURE_REASON_TRIGGER_WOULD_TRIGGER_IMMEDIATELY: TriggerFailureReason
TRIGGER_FAILURE_REASON_MAX_OPEN_ORDERS_PER_PAIR: TriggerFailureReason
TRIGGER_FAILURE_REASON_SELF_TRADE_PREVENTED: TriggerFailureReason
TRIGGER_FAILURE_REASON_POV_RATE_INVALID: TriggerFailureReason
TRIGGER_FAILURE_REASON_POV_DURATION_INVALID: TriggerFailureReason
TRIGGER_FAILURE_REASON_LEG_CHILD_LIMIT: TriggerFailureReason
TRIGGER_FAILURE_REASON_CELL_BOOK_FULL: TriggerFailureReason
TRIGGER_FAILURE_REASON_TWAP_SIZE_VARIANCE_INVALID: TriggerFailureReason
TRIGGER_FAILURE_REASON_INSUFFICIENT_MARGIN: TriggerFailureReason
TRIGGER_FAILURE_REASON_INDEX_PRICE_STALE: TriggerFailureReason
TRIGGER_FAILURE_REASON_LENDING_POOL_UNAVAILABLE: TriggerFailureReason
TRIGGER_FAILURE_REASON_ACCOUNT_LIQUIDATING: TriggerFailureReason
TRIGGER_FAILURE_REASON_CAPITAL_VIEW_UNAVAILABLE: TriggerFailureReason
TRIGGER_FAILURE_REASON_EXIT_PRICE_OUT_OF_BOUNDS: TriggerFailureReason
TRIGGER_FAILURE_REASON_EXIT_MARGIN_INSUFFICIENT: TriggerFailureReason
LADDER_DISTRIBUTION_UNSPECIFIED: LadderDistribution
EVEN: LadderDistribution
LINEAR_INCREASING: LadderDistribution
LINEAR_DECREASING: LadderDistribution
EXPONENTIAL: LadderDistribution
CUSTOM: LadderDistribution
LADDER_OUTCOME_UNSPECIFIED: LadderOutcome
ALL_ADMITTED: LadderOutcome
MIXED_REJECTIONS: LadderOutcome
ALL_CHILDREN_REJECTED: LadderOutcome

class TriggerMarketIoc(_message.Message):
    __slots__ = ("max_slippage_ticks", "max_slippage_bps")
    MAX_SLIPPAGE_TICKS_FIELD_NUMBER: _ClassVar[int]
    MAX_SLIPPAGE_BPS_FIELD_NUMBER: _ClassVar[int]
    max_slippage_ticks: int
    max_slippage_bps: int
    def __init__(self, max_slippage_ticks: _Optional[int] = ..., max_slippage_bps: _Optional[int] = ...) -> None: ...

class TriggerLimitGtc(_message.Message):
    __slots__ = ("price_ticks", "post_only")
    PRICE_TICKS_FIELD_NUMBER: _ClassVar[int]
    POST_ONLY_FIELD_NUMBER: _ClassVar[int]
    price_ticks: int
    post_only: bool
    def __init__(self, price_ticks: _Optional[int] = ..., post_only: _Optional[bool] = ...) -> None: ...

class TriggerLimitIoc(_message.Message):
    __slots__ = ("price_ticks",)
    PRICE_TICKS_FIELD_NUMBER: _ClassVar[int]
    price_ticks: int
    def __init__(self, price_ticks: _Optional[int] = ...) -> None: ...

class TriggerLimitFok(_message.Message):
    __slots__ = ("price_ticks",)
    PRICE_TICKS_FIELD_NUMBER: _ClassVar[int]
    price_ticks: int
    def __init__(self, price_ticks: _Optional[int] = ...) -> None: ...

class ConditionalChildExecution(_message.Message):
    __slots__ = ("market_ioc", "limit_gtc", "limit_ioc", "limit_fok")
    MARKET_IOC_FIELD_NUMBER: _ClassVar[int]
    LIMIT_GTC_FIELD_NUMBER: _ClassVar[int]
    LIMIT_IOC_FIELD_NUMBER: _ClassVar[int]
    LIMIT_FOK_FIELD_NUMBER: _ClassVar[int]
    market_ioc: TriggerMarketIoc
    limit_gtc: TriggerLimitGtc
    limit_ioc: TriggerLimitIoc
    limit_fok: TriggerLimitFok
    def __init__(self, market_ioc: _Optional[_Union[TriggerMarketIoc, _Mapping]] = ..., limit_gtc: _Optional[_Union[TriggerLimitGtc, _Mapping]] = ..., limit_ioc: _Optional[_Union[TriggerLimitIoc, _Mapping]] = ..., limit_fok: _Optional[_Union[TriggerLimitFok, _Mapping]] = ...) -> None: ...

class ConditionalTrigger(_message.Message):
    __slots__ = ("trigger_price_ticks", "side", "child", "trigger_price_source")
    TRIGGER_PRICE_TICKS_FIELD_NUMBER: _ClassVar[int]
    SIDE_FIELD_NUMBER: _ClassVar[int]
    CHILD_FIELD_NUMBER: _ClassVar[int]
    TRIGGER_PRICE_SOURCE_FIELD_NUMBER: _ClassVar[int]
    trigger_price_ticks: int
    side: _orders_pb2.Side
    child: ConditionalChildExecution
    trigger_price_source: _orders_pb2.TriggerPriceSource
    def __init__(self, trigger_price_ticks: _Optional[int] = ..., side: _Optional[_Union[_orders_pb2.Side, str]] = ..., child: _Optional[_Union[ConditionalChildExecution, _Mapping]] = ..., trigger_price_source: _Optional[_Union[_orders_pb2.TriggerPriceSource, str]] = ...) -> None: ...

class TrailingStopTrigger(_message.Message):
    __slots__ = ("trailing_distance_ticks", "trailing_distance_bps", "activation_price_ticks", "max_slippage_ticks", "max_slippage_bps", "side", "limit_price_ticks", "trigger_price_source")
    TRAILING_DISTANCE_TICKS_FIELD_NUMBER: _ClassVar[int]
    TRAILING_DISTANCE_BPS_FIELD_NUMBER: _ClassVar[int]
    ACTIVATION_PRICE_TICKS_FIELD_NUMBER: _ClassVar[int]
    MAX_SLIPPAGE_TICKS_FIELD_NUMBER: _ClassVar[int]
    MAX_SLIPPAGE_BPS_FIELD_NUMBER: _ClassVar[int]
    SIDE_FIELD_NUMBER: _ClassVar[int]
    LIMIT_PRICE_TICKS_FIELD_NUMBER: _ClassVar[int]
    TRIGGER_PRICE_SOURCE_FIELD_NUMBER: _ClassVar[int]
    trailing_distance_ticks: int
    trailing_distance_bps: int
    activation_price_ticks: int
    max_slippage_ticks: int
    max_slippage_bps: int
    side: _orders_pb2.Side
    limit_price_ticks: int
    trigger_price_source: _orders_pb2.TriggerPriceSource
    def __init__(self, trailing_distance_ticks: _Optional[int] = ..., trailing_distance_bps: _Optional[int] = ..., activation_price_ticks: _Optional[int] = ..., max_slippage_ticks: _Optional[int] = ..., max_slippage_bps: _Optional[int] = ..., side: _Optional[_Union[_orders_pb2.Side, str]] = ..., limit_price_ticks: _Optional[int] = ..., trigger_price_source: _Optional[_Union[_orders_pb2.TriggerPriceSource, str]] = ...) -> None: ...

class TwapMarketIoc(_message.Message):
    __slots__ = ("max_slippage_ticks", "max_slippage_bps")
    MAX_SLIPPAGE_TICKS_FIELD_NUMBER: _ClassVar[int]
    MAX_SLIPPAGE_BPS_FIELD_NUMBER: _ClassVar[int]
    max_slippage_ticks: int
    max_slippage_bps: int
    def __init__(self, max_slippage_ticks: _Optional[int] = ..., max_slippage_bps: _Optional[int] = ...) -> None: ...

class TwapLimitGtc(_message.Message):
    __slots__ = ("price_ticks",)
    PRICE_TICKS_FIELD_NUMBER: _ClassVar[int]
    price_ticks: int
    def __init__(self, price_ticks: _Optional[int] = ...) -> None: ...

class TwapTrigger(_message.Message):
    __slots__ = ("side", "duration_ms", "slice_interval_ms", "market_ioc", "limit_gtc", "jitter_enabled", "slice_size_variance_bps")
    SIDE_FIELD_NUMBER: _ClassVar[int]
    DURATION_MS_FIELD_NUMBER: _ClassVar[int]
    SLICE_INTERVAL_MS_FIELD_NUMBER: _ClassVar[int]
    MARKET_IOC_FIELD_NUMBER: _ClassVar[int]
    LIMIT_GTC_FIELD_NUMBER: _ClassVar[int]
    JITTER_ENABLED_FIELD_NUMBER: _ClassVar[int]
    SLICE_SIZE_VARIANCE_BPS_FIELD_NUMBER: _ClassVar[int]
    side: _orders_pb2.Side
    duration_ms: int
    slice_interval_ms: int
    market_ioc: TwapMarketIoc
    limit_gtc: TwapLimitGtc
    jitter_enabled: bool
    slice_size_variance_bps: int
    def __init__(self, side: _Optional[_Union[_orders_pb2.Side, str]] = ..., duration_ms: _Optional[int] = ..., slice_interval_ms: _Optional[int] = ..., market_ioc: _Optional[_Union[TwapMarketIoc, _Mapping]] = ..., limit_gtc: _Optional[_Union[TwapLimitGtc, _Mapping]] = ..., jitter_enabled: _Optional[bool] = ..., slice_size_variance_bps: _Optional[int] = ...) -> None: ...

class LadderRange(_message.Message):
    __slots__ = ("price_min_ticks", "price_max_ticks", "levels")
    PRICE_MIN_TICKS_FIELD_NUMBER: _ClassVar[int]
    PRICE_MAX_TICKS_FIELD_NUMBER: _ClassVar[int]
    LEVELS_FIELD_NUMBER: _ClassVar[int]
    price_min_ticks: int
    price_max_ticks: int
    levels: int
    def __init__(self, price_min_ticks: _Optional[int] = ..., price_max_ticks: _Optional[int] = ..., levels: _Optional[int] = ...) -> None: ...

class LadderPrices(_message.Message):
    __slots__ = ("price_ticks",)
    PRICE_TICKS_FIELD_NUMBER: _ClassVar[int]
    price_ticks: _containers.RepeatedScalarFieldContainer[int]
    def __init__(self, price_ticks: _Optional[_Iterable[int]] = ...) -> None: ...

class LadderTrigger(_message.Message):
    __slots__ = ("side", "post_only", "range", "custom_prices", "size_distribution", "ratio_bps", "weights_bps")
    SIDE_FIELD_NUMBER: _ClassVar[int]
    POST_ONLY_FIELD_NUMBER: _ClassVar[int]
    RANGE_FIELD_NUMBER: _ClassVar[int]
    CUSTOM_PRICES_FIELD_NUMBER: _ClassVar[int]
    SIZE_DISTRIBUTION_FIELD_NUMBER: _ClassVar[int]
    RATIO_BPS_FIELD_NUMBER: _ClassVar[int]
    WEIGHTS_BPS_FIELD_NUMBER: _ClassVar[int]
    side: _orders_pb2.Side
    post_only: bool
    range: LadderRange
    custom_prices: LadderPrices
    size_distribution: LadderDistribution
    ratio_bps: int
    weights_bps: _containers.RepeatedScalarFieldContainer[int]
    def __init__(self, side: _Optional[_Union[_orders_pb2.Side, str]] = ..., post_only: _Optional[bool] = ..., range: _Optional[_Union[LadderRange, _Mapping]] = ..., custom_prices: _Optional[_Union[LadderPrices, _Mapping]] = ..., size_distribution: _Optional[_Union[LadderDistribution, str]] = ..., ratio_bps: _Optional[int] = ..., weights_bps: _Optional[_Iterable[int]] = ...) -> None: ...

class PovTrigger(_message.Message):
    __slots__ = ("side", "limit_price_ticks", "participation_rate_bps", "duration_ms")
    SIDE_FIELD_NUMBER: _ClassVar[int]
    LIMIT_PRICE_TICKS_FIELD_NUMBER: _ClassVar[int]
    PARTICIPATION_RATE_BPS_FIELD_NUMBER: _ClassVar[int]
    DURATION_MS_FIELD_NUMBER: _ClassVar[int]
    side: _orders_pb2.Side
    limit_price_ticks: int
    participation_rate_bps: int
    duration_ms: int
    def __init__(self, side: _Optional[_Union[_orders_pb2.Side, str]] = ..., limit_price_ticks: _Optional[int] = ..., participation_rate_bps: _Optional[int] = ..., duration_ms: _Optional[int] = ...) -> None: ...

class TriggerIntent(_message.Message):
    __slots__ = ("symbol_id", "qty_scaled", "fee_asset", "self_trade_prevention_mode", "client_trigger_id", "stop_loss", "take_profit", "trailing_stop", "twap", "ladder", "pov")
    SYMBOL_ID_FIELD_NUMBER: _ClassVar[int]
    QTY_SCALED_FIELD_NUMBER: _ClassVar[int]
    FEE_ASSET_FIELD_NUMBER: _ClassVar[int]
    SELF_TRADE_PREVENTION_MODE_FIELD_NUMBER: _ClassVar[int]
    CLIENT_TRIGGER_ID_FIELD_NUMBER: _ClassVar[int]
    STOP_LOSS_FIELD_NUMBER: _ClassVar[int]
    TAKE_PROFIT_FIELD_NUMBER: _ClassVar[int]
    TRAILING_STOP_FIELD_NUMBER: _ClassVar[int]
    TWAP_FIELD_NUMBER: _ClassVar[int]
    LADDER_FIELD_NUMBER: _ClassVar[int]
    POV_FIELD_NUMBER: _ClassVar[int]
    symbol_id: int
    qty_scaled: int
    fee_asset: _orders_pb2.FeeAsset
    self_trade_prevention_mode: _orders_pb2.SelfTradePreventionMode
    client_trigger_id: str
    stop_loss: ConditionalTrigger
    take_profit: ConditionalTrigger
    trailing_stop: TrailingStopTrigger
    twap: TwapTrigger
    ladder: LadderTrigger
    pov: PovTrigger
    def __init__(self, symbol_id: _Optional[int] = ..., qty_scaled: _Optional[int] = ..., fee_asset: _Optional[_Union[_orders_pb2.FeeAsset, str]] = ..., self_trade_prevention_mode: _Optional[_Union[_orders_pb2.SelfTradePreventionMode, str]] = ..., client_trigger_id: _Optional[str] = ..., stop_loss: _Optional[_Union[ConditionalTrigger, _Mapping]] = ..., take_profit: _Optional[_Union[ConditionalTrigger, _Mapping]] = ..., trailing_stop: _Optional[_Union[TrailingStopTrigger, _Mapping]] = ..., twap: _Optional[_Union[TwapTrigger, _Mapping]] = ..., ladder: _Optional[_Union[LadderTrigger, _Mapping]] = ..., pov: _Optional[_Union[PovTrigger, _Mapping]] = ...) -> None: ...

class CreateTriggerRequest(_message.Message):
    __slots__ = ("subaccount_id", "trigger")
    SUBACCOUNT_ID_FIELD_NUMBER: _ClassVar[int]
    TRIGGER_FIELD_NUMBER: _ClassVar[int]
    subaccount_id: int
    trigger: TriggerIntent
    def __init__(self, subaccount_id: _Optional[int] = ..., trigger: _Optional[_Union[TriggerIntent, _Mapping]] = ...) -> None: ...

class CreateTriggerResponse(_message.Message):
    __slots__ = ("trigger_id", "client_trigger_id", "accepted_at", "accepted_at_ts_ns")
    TRIGGER_ID_FIELD_NUMBER: _ClassVar[int]
    CLIENT_TRIGGER_ID_FIELD_NUMBER: _ClassVar[int]
    ACCEPTED_AT_FIELD_NUMBER: _ClassVar[int]
    ACCEPTED_AT_TS_NS_FIELD_NUMBER: _ClassVar[int]
    trigger_id: int
    client_trigger_id: str
    accepted_at: _timestamp_pb2.Timestamp
    accepted_at_ts_ns: int
    def __init__(self, trigger_id: _Optional[int] = ..., client_trigger_id: _Optional[str] = ..., accepted_at: _Optional[_Union[datetime.datetime, _timestamp_pb2.Timestamp, _Mapping]] = ..., accepted_at_ts_ns: _Optional[int] = ...) -> None: ...

class OcoLeg(_message.Message):
    __slots__ = ("trigger_price_ticks", "child", "trigger_price_source")
    TRIGGER_PRICE_TICKS_FIELD_NUMBER: _ClassVar[int]
    CHILD_FIELD_NUMBER: _ClassVar[int]
    TRIGGER_PRICE_SOURCE_FIELD_NUMBER: _ClassVar[int]
    trigger_price_ticks: int
    child: _orders_pb2.RiskExecution
    trigger_price_source: _orders_pb2.TriggerPriceSource
    def __init__(self, trigger_price_ticks: _Optional[int] = ..., child: _Optional[_Union[_orders_pb2.RiskExecution, _Mapping]] = ..., trigger_price_source: _Optional[_Union[_orders_pb2.TriggerPriceSource, str]] = ...) -> None: ...

class OcoIntent(_message.Message):
    __slots__ = ("symbol_id", "side", "qty_scaled", "self_trade_prevention_mode", "client_list_id", "take_profit", "stop_loss")
    SYMBOL_ID_FIELD_NUMBER: _ClassVar[int]
    SIDE_FIELD_NUMBER: _ClassVar[int]
    QTY_SCALED_FIELD_NUMBER: _ClassVar[int]
    SELF_TRADE_PREVENTION_MODE_FIELD_NUMBER: _ClassVar[int]
    CLIENT_LIST_ID_FIELD_NUMBER: _ClassVar[int]
    TAKE_PROFIT_FIELD_NUMBER: _ClassVar[int]
    STOP_LOSS_FIELD_NUMBER: _ClassVar[int]
    symbol_id: int
    side: _orders_pb2.Side
    qty_scaled: int
    self_trade_prevention_mode: _orders_pb2.SelfTradePreventionMode
    client_list_id: str
    take_profit: OcoLeg
    stop_loss: OcoLeg
    def __init__(self, symbol_id: _Optional[int] = ..., side: _Optional[_Union[_orders_pb2.Side, str]] = ..., qty_scaled: _Optional[int] = ..., self_trade_prevention_mode: _Optional[_Union[_orders_pb2.SelfTradePreventionMode, str]] = ..., client_list_id: _Optional[str] = ..., take_profit: _Optional[_Union[OcoLeg, _Mapping]] = ..., stop_loss: _Optional[_Union[OcoLeg, _Mapping]] = ...) -> None: ...

class CreateOcoRequest(_message.Message):
    __slots__ = ("subaccount_id", "oco")
    SUBACCOUNT_ID_FIELD_NUMBER: _ClassVar[int]
    OCO_FIELD_NUMBER: _ClassVar[int]
    subaccount_id: int
    oco: OcoIntent
    def __init__(self, subaccount_id: _Optional[int] = ..., oco: _Optional[_Union[OcoIntent, _Mapping]] = ...) -> None: ...

class CreateOcoResponse(_message.Message):
    __slots__ = ("order_list_id", "client_list_id", "take_profit_trigger_id", "stop_loss_trigger_id", "accepted_at", "accepted_at_ts_ns")
    ORDER_LIST_ID_FIELD_NUMBER: _ClassVar[int]
    CLIENT_LIST_ID_FIELD_NUMBER: _ClassVar[int]
    TAKE_PROFIT_TRIGGER_ID_FIELD_NUMBER: _ClassVar[int]
    STOP_LOSS_TRIGGER_ID_FIELD_NUMBER: _ClassVar[int]
    ACCEPTED_AT_FIELD_NUMBER: _ClassVar[int]
    ACCEPTED_AT_TS_NS_FIELD_NUMBER: _ClassVar[int]
    order_list_id: int
    client_list_id: str
    take_profit_trigger_id: int
    stop_loss_trigger_id: int
    accepted_at: _timestamp_pb2.Timestamp
    accepted_at_ts_ns: int
    def __init__(self, order_list_id: _Optional[int] = ..., client_list_id: _Optional[str] = ..., take_profit_trigger_id: _Optional[int] = ..., stop_loss_trigger_id: _Optional[int] = ..., accepted_at: _Optional[_Union[datetime.datetime, _timestamp_pb2.Timestamp, _Mapping]] = ..., accepted_at_ts_ns: _Optional[int] = ...) -> None: ...

class CancelOcoRequest(_message.Message):
    __slots__ = ("order_list_id", "subaccount_id", "dry_run")
    ORDER_LIST_ID_FIELD_NUMBER: _ClassVar[int]
    SUBACCOUNT_ID_FIELD_NUMBER: _ClassVar[int]
    DRY_RUN_FIELD_NUMBER: _ClassVar[int]
    order_list_id: int
    subaccount_id: int
    dry_run: bool
    def __init__(self, order_list_id: _Optional[int] = ..., subaccount_id: _Optional[int] = ..., dry_run: _Optional[bool] = ...) -> None: ...

class CancelOcoResponse(_message.Message):
    __slots__ = ("order_list_id", "status", "ts", "ts_ns", "dry_run_result")
    ORDER_LIST_ID_FIELD_NUMBER: _ClassVar[int]
    STATUS_FIELD_NUMBER: _ClassVar[int]
    TS_FIELD_NUMBER: _ClassVar[int]
    TS_NS_FIELD_NUMBER: _ClassVar[int]
    DRY_RUN_RESULT_FIELD_NUMBER: _ClassVar[int]
    order_list_id: int
    status: TriggerStatus
    ts: _timestamp_pb2.Timestamp
    ts_ns: int
    dry_run_result: _orders_pb2.DryRunResult
    def __init__(self, order_list_id: _Optional[int] = ..., status: _Optional[_Union[TriggerStatus, str]] = ..., ts: _Optional[_Union[datetime.datetime, _timestamp_pb2.Timestamp, _Mapping]] = ..., ts_ns: _Optional[int] = ..., dry_run_result: _Optional[_Union[_orders_pb2.DryRunResult, _Mapping]] = ...) -> None: ...

class GetTriggerRequest(_message.Message):
    __slots__ = ("trigger_id", "subaccount_id")
    TRIGGER_ID_FIELD_NUMBER: _ClassVar[int]
    SUBACCOUNT_ID_FIELD_NUMBER: _ClassVar[int]
    trigger_id: int
    subaccount_id: int
    def __init__(self, trigger_id: _Optional[int] = ..., subaccount_id: _Optional[int] = ...) -> None: ...

class GetTriggerResponse(_message.Message):
    __slots__ = ("trigger",)
    TRIGGER_FIELD_NUMBER: _ClassVar[int]
    trigger: Trigger
    def __init__(self, trigger: _Optional[_Union[Trigger, _Mapping]] = ...) -> None: ...

class ListTriggersRequest(_message.Message):
    __slots__ = ("subaccount_id", "symbol_id", "status", "trigger_type", "parent_order_id", "order_list_id", "client_list_id", "client_trigger_id", "limit", "page_token")
    SUBACCOUNT_ID_FIELD_NUMBER: _ClassVar[int]
    SYMBOL_ID_FIELD_NUMBER: _ClassVar[int]
    STATUS_FIELD_NUMBER: _ClassVar[int]
    TRIGGER_TYPE_FIELD_NUMBER: _ClassVar[int]
    PARENT_ORDER_ID_FIELD_NUMBER: _ClassVar[int]
    ORDER_LIST_ID_FIELD_NUMBER: _ClassVar[int]
    CLIENT_LIST_ID_FIELD_NUMBER: _ClassVar[int]
    CLIENT_TRIGGER_ID_FIELD_NUMBER: _ClassVar[int]
    LIMIT_FIELD_NUMBER: _ClassVar[int]
    PAGE_TOKEN_FIELD_NUMBER: _ClassVar[int]
    subaccount_id: int
    symbol_id: int
    status: _containers.RepeatedScalarFieldContainer[TriggerStatus]
    trigger_type: TriggerType
    parent_order_id: int
    order_list_id: int
    client_list_id: str
    client_trigger_id: str
    limit: int
    page_token: str
    def __init__(self, subaccount_id: _Optional[int] = ..., symbol_id: _Optional[int] = ..., status: _Optional[_Iterable[_Union[TriggerStatus, str]]] = ..., trigger_type: _Optional[_Union[TriggerType, str]] = ..., parent_order_id: _Optional[int] = ..., order_list_id: _Optional[int] = ..., client_list_id: _Optional[str] = ..., client_trigger_id: _Optional[str] = ..., limit: _Optional[int] = ..., page_token: _Optional[str] = ...) -> None: ...

class ListTriggersResponse(_message.Message):
    __slots__ = ("triggers", "next_page_token")
    TRIGGERS_FIELD_NUMBER: _ClassVar[int]
    NEXT_PAGE_TOKEN_FIELD_NUMBER: _ClassVar[int]
    triggers: _containers.RepeatedCompositeFieldContainer[Trigger]
    next_page_token: str
    def __init__(self, triggers: _Optional[_Iterable[_Union[Trigger, _Mapping]]] = ..., next_page_token: _Optional[str] = ...) -> None: ...

class ListTriggerEventsRequest(_message.Message):
    __slots__ = ("trigger_id", "subaccount_id", "limit", "event_type", "page_token")
    TRIGGER_ID_FIELD_NUMBER: _ClassVar[int]
    SUBACCOUNT_ID_FIELD_NUMBER: _ClassVar[int]
    LIMIT_FIELD_NUMBER: _ClassVar[int]
    EVENT_TYPE_FIELD_NUMBER: _ClassVar[int]
    PAGE_TOKEN_FIELD_NUMBER: _ClassVar[int]
    trigger_id: int
    subaccount_id: int
    limit: int
    event_type: TriggerEventType
    page_token: str
    def __init__(self, trigger_id: _Optional[int] = ..., subaccount_id: _Optional[int] = ..., limit: _Optional[int] = ..., event_type: _Optional[_Union[TriggerEventType, str]] = ..., page_token: _Optional[str] = ...) -> None: ...

class TriggerEvent(_message.Message):
    __slots__ = ("trigger_id", "subaccount_id", "symbol_id", "trigger_type", "event_type", "ts_ns", "child_seq", "child_order_id", "fire_price_ticks", "cancel_reason", "failure_reason", "fire_refusal_reason")
    TRIGGER_ID_FIELD_NUMBER: _ClassVar[int]
    SUBACCOUNT_ID_FIELD_NUMBER: _ClassVar[int]
    SYMBOL_ID_FIELD_NUMBER: _ClassVar[int]
    TRIGGER_TYPE_FIELD_NUMBER: _ClassVar[int]
    EVENT_TYPE_FIELD_NUMBER: _ClassVar[int]
    TS_NS_FIELD_NUMBER: _ClassVar[int]
    CHILD_SEQ_FIELD_NUMBER: _ClassVar[int]
    CHILD_ORDER_ID_FIELD_NUMBER: _ClassVar[int]
    FIRE_PRICE_TICKS_FIELD_NUMBER: _ClassVar[int]
    CANCEL_REASON_FIELD_NUMBER: _ClassVar[int]
    FAILURE_REASON_FIELD_NUMBER: _ClassVar[int]
    FIRE_REFUSAL_REASON_FIELD_NUMBER: _ClassVar[int]
    trigger_id: int
    subaccount_id: int
    symbol_id: int
    trigger_type: TriggerType
    event_type: TriggerEventType
    ts_ns: int
    child_seq: int
    child_order_id: int
    fire_price_ticks: int
    cancel_reason: TriggerCancelReason
    failure_reason: TriggerFailureReason
    fire_refusal_reason: TriggerFailureReason
    def __init__(self, trigger_id: _Optional[int] = ..., subaccount_id: _Optional[int] = ..., symbol_id: _Optional[int] = ..., trigger_type: _Optional[_Union[TriggerType, str]] = ..., event_type: _Optional[_Union[TriggerEventType, str]] = ..., ts_ns: _Optional[int] = ..., child_seq: _Optional[int] = ..., child_order_id: _Optional[int] = ..., fire_price_ticks: _Optional[int] = ..., cancel_reason: _Optional[_Union[TriggerCancelReason, str]] = ..., failure_reason: _Optional[_Union[TriggerFailureReason, str]] = ..., fire_refusal_reason: _Optional[_Union[TriggerFailureReason, str]] = ...) -> None: ...

class TriggerEventBatch(_message.Message):
    __slots__ = ("events",)
    EVENTS_FIELD_NUMBER: _ClassVar[int]
    events: _containers.RepeatedCompositeFieldContainer[TriggerEvent]
    def __init__(self, events: _Optional[_Iterable[_Union[TriggerEvent, _Mapping]]] = ...) -> None: ...

class ListTriggerEventsResponse(_message.Message):
    __slots__ = ("events", "next_page_token")
    EVENTS_FIELD_NUMBER: _ClassVar[int]
    NEXT_PAGE_TOKEN_FIELD_NUMBER: _ClassVar[int]
    events: _containers.RepeatedCompositeFieldContainer[TriggerEvent]
    next_page_token: str
    def __init__(self, events: _Optional[_Iterable[_Union[TriggerEvent, _Mapping]]] = ..., next_page_token: _Optional[str] = ...) -> None: ...

class CancelTriggerRequest(_message.Message):
    __slots__ = ("trigger_id", "subaccount_id", "dry_run")
    TRIGGER_ID_FIELD_NUMBER: _ClassVar[int]
    SUBACCOUNT_ID_FIELD_NUMBER: _ClassVar[int]
    DRY_RUN_FIELD_NUMBER: _ClassVar[int]
    trigger_id: int
    subaccount_id: int
    dry_run: bool
    def __init__(self, trigger_id: _Optional[int] = ..., subaccount_id: _Optional[int] = ..., dry_run: _Optional[bool] = ...) -> None: ...

class CancelTriggerResponse(_message.Message):
    __slots__ = ("trigger_id", "status", "ts", "ts_ns", "dry_run_result")
    TRIGGER_ID_FIELD_NUMBER: _ClassVar[int]
    STATUS_FIELD_NUMBER: _ClassVar[int]
    TS_FIELD_NUMBER: _ClassVar[int]
    TS_NS_FIELD_NUMBER: _ClassVar[int]
    DRY_RUN_RESULT_FIELD_NUMBER: _ClassVar[int]
    trigger_id: int
    status: TriggerStatus
    ts: _timestamp_pb2.Timestamp
    ts_ns: int
    dry_run_result: _orders_pb2.DryRunResult
    def __init__(self, trigger_id: _Optional[int] = ..., status: _Optional[_Union[TriggerStatus, str]] = ..., ts: _Optional[_Union[datetime.datetime, _timestamp_pb2.Timestamp, _Mapping]] = ..., ts_ns: _Optional[int] = ..., dry_run_result: _Optional[_Union[_orders_pb2.DryRunResult, _Mapping]] = ...) -> None: ...

class BatchCancelTriggersRequest(_message.Message):
    __slots__ = ("subaccount_id", "request_id", "trigger_ids")
    SUBACCOUNT_ID_FIELD_NUMBER: _ClassVar[int]
    REQUEST_ID_FIELD_NUMBER: _ClassVar[int]
    TRIGGER_IDS_FIELD_NUMBER: _ClassVar[int]
    subaccount_id: int
    request_id: str
    trigger_ids: _containers.RepeatedScalarFieldContainer[int]
    def __init__(self, subaccount_id: _Optional[int] = ..., request_id: _Optional[str] = ..., trigger_ids: _Optional[_Iterable[int]] = ...) -> None: ...

class BatchCancelTriggersResultItem(_message.Message):
    __slots__ = ("status", "trigger_id", "code", "error")
    class Status(int, metaclass=_enum_type_wrapper.EnumTypeWrapper):
        __slots__ = ()
        STATUS_UNSPECIFIED: _ClassVar[BatchCancelTriggersResultItem.Status]
        ACCEPTED: _ClassVar[BatchCancelTriggersResultItem.Status]
        REJECTED: _ClassVar[BatchCancelTriggersResultItem.Status]
    STATUS_UNSPECIFIED: BatchCancelTriggersResultItem.Status
    ACCEPTED: BatchCancelTriggersResultItem.Status
    REJECTED: BatchCancelTriggersResultItem.Status
    STATUS_FIELD_NUMBER: _ClassVar[int]
    TRIGGER_ID_FIELD_NUMBER: _ClassVar[int]
    CODE_FIELD_NUMBER: _ClassVar[int]
    ERROR_FIELD_NUMBER: _ClassVar[int]
    status: BatchCancelTriggersResultItem.Status
    trigger_id: int
    code: str
    error: _orders_pb2.ErrorDetail
    def __init__(self, status: _Optional[_Union[BatchCancelTriggersResultItem.Status, str]] = ..., trigger_id: _Optional[int] = ..., code: _Optional[str] = ..., error: _Optional[_Union[_orders_pb2.ErrorDetail, _Mapping]] = ...) -> None: ...

class BatchCancelTriggersResponse(_message.Message):
    __slots__ = ("results", "accepted_count", "rejected_count", "ts", "ts_ns")
    RESULTS_FIELD_NUMBER: _ClassVar[int]
    ACCEPTED_COUNT_FIELD_NUMBER: _ClassVar[int]
    REJECTED_COUNT_FIELD_NUMBER: _ClassVar[int]
    TS_FIELD_NUMBER: _ClassVar[int]
    TS_NS_FIELD_NUMBER: _ClassVar[int]
    results: _containers.RepeatedCompositeFieldContainer[BatchCancelTriggersResultItem]
    accepted_count: int
    rejected_count: int
    ts: _timestamp_pb2.Timestamp
    ts_ns: int
    def __init__(self, results: _Optional[_Iterable[_Union[BatchCancelTriggersResultItem, _Mapping]]] = ..., accepted_count: _Optional[int] = ..., rejected_count: _Optional[int] = ..., ts: _Optional[_Union[datetime.datetime, _timestamp_pb2.Timestamp, _Mapping]] = ..., ts_ns: _Optional[int] = ...) -> None: ...

class CancelAllTriggersRequest(_message.Message):
    __slots__ = ("subaccount_id", "symbol_ids", "side", "dry_run", "request_id", "trigger_types")
    SUBACCOUNT_ID_FIELD_NUMBER: _ClassVar[int]
    SYMBOL_IDS_FIELD_NUMBER: _ClassVar[int]
    SIDE_FIELD_NUMBER: _ClassVar[int]
    DRY_RUN_FIELD_NUMBER: _ClassVar[int]
    REQUEST_ID_FIELD_NUMBER: _ClassVar[int]
    TRIGGER_TYPES_FIELD_NUMBER: _ClassVar[int]
    subaccount_id: int
    symbol_ids: _containers.RepeatedScalarFieldContainer[int]
    side: _orders_pb2.Side
    dry_run: bool
    request_id: str
    trigger_types: _containers.RepeatedScalarFieldContainer[TriggerType]
    def __init__(self, subaccount_id: _Optional[int] = ..., symbol_ids: _Optional[_Iterable[int]] = ..., side: _Optional[_Union[_orders_pb2.Side, str]] = ..., dry_run: _Optional[bool] = ..., request_id: _Optional[str] = ..., trigger_types: _Optional[_Iterable[_Union[TriggerType, str]]] = ...) -> None: ...

class CancelAllTriggersResponse(_message.Message):
    __slots__ = ("status", "matched_triggers", "ts", "ts_ns")
    class Status(int, metaclass=_enum_type_wrapper.EnumTypeWrapper):
        __slots__ = ()
        STATUS_UNSPECIFIED: _ClassVar[CancelAllTriggersResponse.Status]
        SUBMITTED: _ClassVar[CancelAllTriggersResponse.Status]
        DRY_RUN: _ClassVar[CancelAllTriggersResponse.Status]
    STATUS_UNSPECIFIED: CancelAllTriggersResponse.Status
    SUBMITTED: CancelAllTriggersResponse.Status
    DRY_RUN: CancelAllTriggersResponse.Status
    STATUS_FIELD_NUMBER: _ClassVar[int]
    MATCHED_TRIGGERS_FIELD_NUMBER: _ClassVar[int]
    TS_FIELD_NUMBER: _ClassVar[int]
    TS_NS_FIELD_NUMBER: _ClassVar[int]
    status: CancelAllTriggersResponse.Status
    matched_triggers: int
    ts: _timestamp_pb2.Timestamp
    ts_ns: int
    def __init__(self, status: _Optional[_Union[CancelAllTriggersResponse.Status, str]] = ..., matched_triggers: _Optional[int] = ..., ts: _Optional[_Union[datetime.datetime, _timestamp_pb2.Timestamp, _Mapping]] = ..., ts_ns: _Optional[int] = ...) -> None: ...

class ModifyTriggerRequest(_message.Message):
    __slots__ = ("trigger_id", "subaccount_id", "symbol_id", "trigger_price_ticks", "limit_price_ticks", "trailing_distance_ticks", "trailing_distance_bps", "activation_price_ticks", "max_slippage_ticks", "max_slippage_bps", "dry_run")
    TRIGGER_ID_FIELD_NUMBER: _ClassVar[int]
    SUBACCOUNT_ID_FIELD_NUMBER: _ClassVar[int]
    SYMBOL_ID_FIELD_NUMBER: _ClassVar[int]
    TRIGGER_PRICE_TICKS_FIELD_NUMBER: _ClassVar[int]
    LIMIT_PRICE_TICKS_FIELD_NUMBER: _ClassVar[int]
    TRAILING_DISTANCE_TICKS_FIELD_NUMBER: _ClassVar[int]
    TRAILING_DISTANCE_BPS_FIELD_NUMBER: _ClassVar[int]
    ACTIVATION_PRICE_TICKS_FIELD_NUMBER: _ClassVar[int]
    MAX_SLIPPAGE_TICKS_FIELD_NUMBER: _ClassVar[int]
    MAX_SLIPPAGE_BPS_FIELD_NUMBER: _ClassVar[int]
    DRY_RUN_FIELD_NUMBER: _ClassVar[int]
    trigger_id: int
    subaccount_id: int
    symbol_id: int
    trigger_price_ticks: int
    limit_price_ticks: int
    trailing_distance_ticks: int
    trailing_distance_bps: int
    activation_price_ticks: int
    max_slippage_ticks: int
    max_slippage_bps: int
    dry_run: bool
    def __init__(self, trigger_id: _Optional[int] = ..., subaccount_id: _Optional[int] = ..., symbol_id: _Optional[int] = ..., trigger_price_ticks: _Optional[int] = ..., limit_price_ticks: _Optional[int] = ..., trailing_distance_ticks: _Optional[int] = ..., trailing_distance_bps: _Optional[int] = ..., activation_price_ticks: _Optional[int] = ..., max_slippage_ticks: _Optional[int] = ..., max_slippage_bps: _Optional[int] = ..., dry_run: _Optional[bool] = ...) -> None: ...

class ModifyTriggerResponse(_message.Message):
    __slots__ = ("trigger_id", "status", "ts", "ts_ns", "dry_run_result")
    TRIGGER_ID_FIELD_NUMBER: _ClassVar[int]
    STATUS_FIELD_NUMBER: _ClassVar[int]
    TS_FIELD_NUMBER: _ClassVar[int]
    TS_NS_FIELD_NUMBER: _ClassVar[int]
    DRY_RUN_RESULT_FIELD_NUMBER: _ClassVar[int]
    trigger_id: int
    status: TriggerStatus
    ts: _timestamp_pb2.Timestamp
    ts_ns: int
    dry_run_result: _orders_pb2.DryRunResult
    def __init__(self, trigger_id: _Optional[int] = ..., status: _Optional[_Union[TriggerStatus, str]] = ..., ts: _Optional[_Union[datetime.datetime, _timestamp_pb2.Timestamp, _Mapping]] = ..., ts_ns: _Optional[int] = ..., dry_run_result: _Optional[_Union[_orders_pb2.DryRunResult, _Mapping]] = ...) -> None: ...

class PauseTriggerRequest(_message.Message):
    __slots__ = ("trigger_id", "subaccount_id", "dry_run")
    TRIGGER_ID_FIELD_NUMBER: _ClassVar[int]
    SUBACCOUNT_ID_FIELD_NUMBER: _ClassVar[int]
    DRY_RUN_FIELD_NUMBER: _ClassVar[int]
    trigger_id: int
    subaccount_id: int
    dry_run: bool
    def __init__(self, trigger_id: _Optional[int] = ..., subaccount_id: _Optional[int] = ..., dry_run: _Optional[bool] = ...) -> None: ...

class PauseTriggerResponse(_message.Message):
    __slots__ = ("trigger_id", "status", "ts", "ts_ns", "dry_run_result")
    TRIGGER_ID_FIELD_NUMBER: _ClassVar[int]
    STATUS_FIELD_NUMBER: _ClassVar[int]
    TS_FIELD_NUMBER: _ClassVar[int]
    TS_NS_FIELD_NUMBER: _ClassVar[int]
    DRY_RUN_RESULT_FIELD_NUMBER: _ClassVar[int]
    trigger_id: int
    status: TriggerStatus
    ts: _timestamp_pb2.Timestamp
    ts_ns: int
    dry_run_result: _orders_pb2.DryRunResult
    def __init__(self, trigger_id: _Optional[int] = ..., status: _Optional[_Union[TriggerStatus, str]] = ..., ts: _Optional[_Union[datetime.datetime, _timestamp_pb2.Timestamp, _Mapping]] = ..., ts_ns: _Optional[int] = ..., dry_run_result: _Optional[_Union[_orders_pb2.DryRunResult, _Mapping]] = ...) -> None: ...

class ResumeTriggerRequest(_message.Message):
    __slots__ = ("trigger_id", "subaccount_id", "symbol_id", "dry_run")
    TRIGGER_ID_FIELD_NUMBER: _ClassVar[int]
    SUBACCOUNT_ID_FIELD_NUMBER: _ClassVar[int]
    SYMBOL_ID_FIELD_NUMBER: _ClassVar[int]
    DRY_RUN_FIELD_NUMBER: _ClassVar[int]
    trigger_id: int
    subaccount_id: int
    symbol_id: int
    dry_run: bool
    def __init__(self, trigger_id: _Optional[int] = ..., subaccount_id: _Optional[int] = ..., symbol_id: _Optional[int] = ..., dry_run: _Optional[bool] = ...) -> None: ...

class ResumeTriggerResponse(_message.Message):
    __slots__ = ("trigger_id", "status", "ts", "ts_ns", "dry_run_result")
    TRIGGER_ID_FIELD_NUMBER: _ClassVar[int]
    STATUS_FIELD_NUMBER: _ClassVar[int]
    TS_FIELD_NUMBER: _ClassVar[int]
    TS_NS_FIELD_NUMBER: _ClassVar[int]
    DRY_RUN_RESULT_FIELD_NUMBER: _ClassVar[int]
    trigger_id: int
    status: TriggerStatus
    ts: _timestamp_pb2.Timestamp
    ts_ns: int
    dry_run_result: _orders_pb2.DryRunResult
    def __init__(self, trigger_id: _Optional[int] = ..., status: _Optional[_Union[TriggerStatus, str]] = ..., ts: _Optional[_Union[datetime.datetime, _timestamp_pb2.Timestamp, _Mapping]] = ..., ts_ns: _Optional[int] = ..., dry_run_result: _Optional[_Union[_orders_pb2.DryRunResult, _Mapping]] = ...) -> None: ...

class StopDetails(_message.Message):
    __slots__ = ("trigger_price_ticks", "trigger_price_source", "trigger_direction")
    TRIGGER_PRICE_TICKS_FIELD_NUMBER: _ClassVar[int]
    TRIGGER_PRICE_SOURCE_FIELD_NUMBER: _ClassVar[int]
    TRIGGER_DIRECTION_FIELD_NUMBER: _ClassVar[int]
    trigger_price_ticks: int
    trigger_price_source: _orders_pb2.TriggerPriceSource
    trigger_direction: _orders_pb2.TriggerDirection
    def __init__(self, trigger_price_ticks: _Optional[int] = ..., trigger_price_source: _Optional[_Union[_orders_pb2.TriggerPriceSource, str]] = ..., trigger_direction: _Optional[_Union[_orders_pb2.TriggerDirection, str]] = ...) -> None: ...

class TrailingDetails(_message.Message):
    __slots__ = ("trailing_distance_ticks", "activation_price_ticks", "peak_price_ticks", "trough_price_ticks", "trailing_distance_bps", "max_slippage_ticks", "max_slippage_bps", "trigger_price_source", "trigger_direction", "trigger_price_ticks")
    TRAILING_DISTANCE_TICKS_FIELD_NUMBER: _ClassVar[int]
    ACTIVATION_PRICE_TICKS_FIELD_NUMBER: _ClassVar[int]
    PEAK_PRICE_TICKS_FIELD_NUMBER: _ClassVar[int]
    TROUGH_PRICE_TICKS_FIELD_NUMBER: _ClassVar[int]
    TRAILING_DISTANCE_BPS_FIELD_NUMBER: _ClassVar[int]
    MAX_SLIPPAGE_TICKS_FIELD_NUMBER: _ClassVar[int]
    MAX_SLIPPAGE_BPS_FIELD_NUMBER: _ClassVar[int]
    TRIGGER_PRICE_SOURCE_FIELD_NUMBER: _ClassVar[int]
    TRIGGER_DIRECTION_FIELD_NUMBER: _ClassVar[int]
    TRIGGER_PRICE_TICKS_FIELD_NUMBER: _ClassVar[int]
    trailing_distance_ticks: int
    activation_price_ticks: int
    peak_price_ticks: int
    trough_price_ticks: int
    trailing_distance_bps: int
    max_slippage_ticks: int
    max_slippage_bps: int
    trigger_price_source: _orders_pb2.TriggerPriceSource
    trigger_direction: _orders_pb2.TriggerDirection
    trigger_price_ticks: int
    def __init__(self, trailing_distance_ticks: _Optional[int] = ..., activation_price_ticks: _Optional[int] = ..., peak_price_ticks: _Optional[int] = ..., trough_price_ticks: _Optional[int] = ..., trailing_distance_bps: _Optional[int] = ..., max_slippage_ticks: _Optional[int] = ..., max_slippage_bps: _Optional[int] = ..., trigger_price_source: _Optional[_Union[_orders_pb2.TriggerPriceSource, str]] = ..., trigger_direction: _Optional[_Union[_orders_pb2.TriggerDirection, str]] = ..., trigger_price_ticks: _Optional[int] = ...) -> None: ...

class TwapDetails(_message.Message):
    __slots__ = ("twap_duration_ms", "twap_slice_interval_ms", "slice_idx", "slice_count", "executed_qty_scaled")
    TWAP_DURATION_MS_FIELD_NUMBER: _ClassVar[int]
    TWAP_SLICE_INTERVAL_MS_FIELD_NUMBER: _ClassVar[int]
    SLICE_IDX_FIELD_NUMBER: _ClassVar[int]
    SLICE_COUNT_FIELD_NUMBER: _ClassVar[int]
    EXECUTED_QTY_SCALED_FIELD_NUMBER: _ClassVar[int]
    twap_duration_ms: int
    twap_slice_interval_ms: int
    slice_idx: int
    slice_count: int
    executed_qty_scaled: int
    def __init__(self, twap_duration_ms: _Optional[int] = ..., twap_slice_interval_ms: _Optional[int] = ..., slice_idx: _Optional[int] = ..., slice_count: _Optional[int] = ..., executed_qty_scaled: _Optional[int] = ...) -> None: ...

class LadderDetails(_message.Message):
    __slots__ = ("ladder_price_min_ticks", "ladder_price_max_ticks", "ladder_levels", "ladder_distribution", "executed_qty_scaled", "executed_levels", "requested_levels", "placed_levels", "rejected_levels", "canceled_levels", "outcome", "custom_prices", "post_only", "side")
    LADDER_PRICE_MIN_TICKS_FIELD_NUMBER: _ClassVar[int]
    LADDER_PRICE_MAX_TICKS_FIELD_NUMBER: _ClassVar[int]
    LADDER_LEVELS_FIELD_NUMBER: _ClassVar[int]
    LADDER_DISTRIBUTION_FIELD_NUMBER: _ClassVar[int]
    EXECUTED_QTY_SCALED_FIELD_NUMBER: _ClassVar[int]
    EXECUTED_LEVELS_FIELD_NUMBER: _ClassVar[int]
    REQUESTED_LEVELS_FIELD_NUMBER: _ClassVar[int]
    PLACED_LEVELS_FIELD_NUMBER: _ClassVar[int]
    REJECTED_LEVELS_FIELD_NUMBER: _ClassVar[int]
    CANCELED_LEVELS_FIELD_NUMBER: _ClassVar[int]
    OUTCOME_FIELD_NUMBER: _ClassVar[int]
    CUSTOM_PRICES_FIELD_NUMBER: _ClassVar[int]
    POST_ONLY_FIELD_NUMBER: _ClassVar[int]
    SIDE_FIELD_NUMBER: _ClassVar[int]
    ladder_price_min_ticks: int
    ladder_price_max_ticks: int
    ladder_levels: int
    ladder_distribution: LadderDistribution
    executed_qty_scaled: int
    executed_levels: int
    requested_levels: int
    placed_levels: int
    rejected_levels: int
    canceled_levels: int
    outcome: LadderOutcome
    custom_prices: bool
    post_only: bool
    side: _orders_pb2.Side
    def __init__(self, ladder_price_min_ticks: _Optional[int] = ..., ladder_price_max_ticks: _Optional[int] = ..., ladder_levels: _Optional[int] = ..., ladder_distribution: _Optional[_Union[LadderDistribution, str]] = ..., executed_qty_scaled: _Optional[int] = ..., executed_levels: _Optional[int] = ..., requested_levels: _Optional[int] = ..., placed_levels: _Optional[int] = ..., rejected_levels: _Optional[int] = ..., canceled_levels: _Optional[int] = ..., outcome: _Optional[_Union[LadderOutcome, str]] = ..., custom_prices: _Optional[bool] = ..., post_only: _Optional[bool] = ..., side: _Optional[_Union[_orders_pb2.Side, str]] = ...) -> None: ...

class PovDetails(_message.Message):
    __slots__ = ("executed_qty_scaled", "eligible_volume_scaled", "slices_placed", "beyond_limit", "expires_at")
    EXECUTED_QTY_SCALED_FIELD_NUMBER: _ClassVar[int]
    ELIGIBLE_VOLUME_SCALED_FIELD_NUMBER: _ClassVar[int]
    SLICES_PLACED_FIELD_NUMBER: _ClassVar[int]
    BEYOND_LIMIT_FIELD_NUMBER: _ClassVar[int]
    EXPIRES_AT_FIELD_NUMBER: _ClassVar[int]
    executed_qty_scaled: int
    eligible_volume_scaled: _u128_pb2.U128
    slices_placed: int
    beyond_limit: bool
    expires_at: _timestamp_pb2.Timestamp
    def __init__(self, executed_qty_scaled: _Optional[int] = ..., eligible_volume_scaled: _Optional[_Union[_u128_pb2.U128, _Mapping]] = ..., slices_placed: _Optional[int] = ..., beyond_limit: _Optional[bool] = ..., expires_at: _Optional[_Union[datetime.datetime, _timestamp_pb2.Timestamp, _Mapping]] = ...) -> None: ...

class Trigger(_message.Message):
    __slots__ = ("trigger_id", "subaccount_id", "symbol_id", "status", "parent_order_id", "order_list_id", "cancel_reason", "failure_reason", "qty_scaled", "fee_asset", "self_trade_prevention_mode", "stop_loss", "take_profit", "trailing_stop", "twap", "pov", "stop", "trailing", "twap_state", "ladder_state", "pov_state", "client_trigger_id", "client_list_id", "created_at", "updated_at", "armed_at", "completed_at", "version", "hold", "fire_refusal_reason")
    TRIGGER_ID_FIELD_NUMBER: _ClassVar[int]
    SUBACCOUNT_ID_FIELD_NUMBER: _ClassVar[int]
    SYMBOL_ID_FIELD_NUMBER: _ClassVar[int]
    STATUS_FIELD_NUMBER: _ClassVar[int]
    PARENT_ORDER_ID_FIELD_NUMBER: _ClassVar[int]
    ORDER_LIST_ID_FIELD_NUMBER: _ClassVar[int]
    CANCEL_REASON_FIELD_NUMBER: _ClassVar[int]
    FAILURE_REASON_FIELD_NUMBER: _ClassVar[int]
    QTY_SCALED_FIELD_NUMBER: _ClassVar[int]
    FEE_ASSET_FIELD_NUMBER: _ClassVar[int]
    SELF_TRADE_PREVENTION_MODE_FIELD_NUMBER: _ClassVar[int]
    STOP_LOSS_FIELD_NUMBER: _ClassVar[int]
    TAKE_PROFIT_FIELD_NUMBER: _ClassVar[int]
    TRAILING_STOP_FIELD_NUMBER: _ClassVar[int]
    TWAP_FIELD_NUMBER: _ClassVar[int]
    POV_FIELD_NUMBER: _ClassVar[int]
    STOP_FIELD_NUMBER: _ClassVar[int]
    TRAILING_FIELD_NUMBER: _ClassVar[int]
    TWAP_STATE_FIELD_NUMBER: _ClassVar[int]
    LADDER_STATE_FIELD_NUMBER: _ClassVar[int]
    POV_STATE_FIELD_NUMBER: _ClassVar[int]
    CLIENT_TRIGGER_ID_FIELD_NUMBER: _ClassVar[int]
    CLIENT_LIST_ID_FIELD_NUMBER: _ClassVar[int]
    CREATED_AT_FIELD_NUMBER: _ClassVar[int]
    UPDATED_AT_FIELD_NUMBER: _ClassVar[int]
    ARMED_AT_FIELD_NUMBER: _ClassVar[int]
    COMPLETED_AT_FIELD_NUMBER: _ClassVar[int]
    VERSION_FIELD_NUMBER: _ClassVar[int]
    HOLD_FIELD_NUMBER: _ClassVar[int]
    FIRE_REFUSAL_REASON_FIELD_NUMBER: _ClassVar[int]
    trigger_id: int
    subaccount_id: int
    symbol_id: int
    status: TriggerStatus
    parent_order_id: int
    order_list_id: int
    cancel_reason: TriggerCancelReason
    failure_reason: TriggerFailureReason
    qty_scaled: int
    fee_asset: _orders_pb2.FeeAsset
    self_trade_prevention_mode: _orders_pb2.SelfTradePreventionMode
    stop_loss: ConditionalTrigger
    take_profit: ConditionalTrigger
    trailing_stop: TrailingStopTrigger
    twap: TwapTrigger
    pov: PovTrigger
    stop: StopDetails
    trailing: TrailingDetails
    twap_state: TwapDetails
    ladder_state: LadderDetails
    pov_state: PovDetails
    client_trigger_id: str
    client_list_id: str
    created_at: _timestamp_pb2.Timestamp
    updated_at: _timestamp_pb2.Timestamp
    armed_at: _timestamp_pb2.Timestamp
    completed_at: _timestamp_pb2.Timestamp
    version: int
    hold: TriggerHold
    fire_refusal_reason: TriggerFailureReason
    def __init__(self, trigger_id: _Optional[int] = ..., subaccount_id: _Optional[int] = ..., symbol_id: _Optional[int] = ..., status: _Optional[_Union[TriggerStatus, str]] = ..., parent_order_id: _Optional[int] = ..., order_list_id: _Optional[int] = ..., cancel_reason: _Optional[_Union[TriggerCancelReason, str]] = ..., failure_reason: _Optional[_Union[TriggerFailureReason, str]] = ..., qty_scaled: _Optional[int] = ..., fee_asset: _Optional[_Union[_orders_pb2.FeeAsset, str]] = ..., self_trade_prevention_mode: _Optional[_Union[_orders_pb2.SelfTradePreventionMode, str]] = ..., stop_loss: _Optional[_Union[ConditionalTrigger, _Mapping]] = ..., take_profit: _Optional[_Union[ConditionalTrigger, _Mapping]] = ..., trailing_stop: _Optional[_Union[TrailingStopTrigger, _Mapping]] = ..., twap: _Optional[_Union[TwapTrigger, _Mapping]] = ..., pov: _Optional[_Union[PovTrigger, _Mapping]] = ..., stop: _Optional[_Union[StopDetails, _Mapping]] = ..., trailing: _Optional[_Union[TrailingDetails, _Mapping]] = ..., twap_state: _Optional[_Union[TwapDetails, _Mapping]] = ..., ladder_state: _Optional[_Union[LadderDetails, _Mapping]] = ..., pov_state: _Optional[_Union[PovDetails, _Mapping]] = ..., client_trigger_id: _Optional[str] = ..., client_list_id: _Optional[str] = ..., created_at: _Optional[_Union[datetime.datetime, _timestamp_pb2.Timestamp, _Mapping]] = ..., updated_at: _Optional[_Union[datetime.datetime, _timestamp_pb2.Timestamp, _Mapping]] = ..., armed_at: _Optional[_Union[datetime.datetime, _timestamp_pb2.Timestamp, _Mapping]] = ..., completed_at: _Optional[_Union[datetime.datetime, _timestamp_pb2.Timestamp, _Mapping]] = ..., version: _Optional[int] = ..., hold: _Optional[_Union[TriggerHold, _Mapping]] = ..., fire_refusal_reason: _Optional[_Union[TriggerFailureReason, str]] = ...) -> None: ...

class TriggerHold(_message.Message):
    __slots__ = ("asset_id", "amount")
    ASSET_ID_FIELD_NUMBER: _ClassVar[int]
    AMOUNT_FIELD_NUMBER: _ClassVar[int]
    asset_id: int
    amount: _u128_pb2.U128
    def __init__(self, asset_id: _Optional[int] = ..., amount: _Optional[_Union[_u128_pb2.U128, _Mapping]] = ...) -> None: ...
