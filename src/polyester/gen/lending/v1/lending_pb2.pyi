from google.protobuf.internal import enum_type_wrapper as _enum_type_wrapper
from google.protobuf import descriptor as _descriptor
from google.protobuf import message as _message
from typing import ClassVar as _ClassVar, Optional as _Optional, Union as _Union

DESCRIPTOR: _descriptor.FileDescriptor

class PoolKind(int, metaclass=_enum_type_wrapper.EnumTypeWrapper):
    __slots__ = ()
    POOL_KIND_UNSPECIFIED: _ClassVar[PoolKind]
    REGULAR: _ClassVar[PoolKind]

class ErrorCode(int, metaclass=_enum_type_wrapper.EnumTypeWrapper):
    __slots__ = ()
    ERROR_UNSPECIFIED: _ClassVar[ErrorCode]
    POOL_NOT_FOUND: _ClassVar[ErrorCode]
    PAGE_TOKEN_INVALID: _ClassVar[ErrorCode]
    SETTINGS_REVISION_CONFLICT: _ClassVar[ErrorCode]
    RANKING_ASSET_UNKNOWN: _ClassVar[ErrorCode]
    AUTO_LEND_UNAVAILABLE: _ClassVar[ErrorCode]
    STEP_UP_REQUIRED: _ClassVar[ErrorCode]
    RECEIPT_NOT_FOUND: _ClassVar[ErrorCode]
    LOSS_NOT_FOUND: _ClassVar[ErrorCode]
    LOT_NOT_FOUND: _ClassVar[ErrorCode]
    SETTINGS_CHANGE_PENDING: _ClassVar[ErrorCode]
    ACCOUNT_NOT_READY: _ClassVar[ErrorCode]
    NOT_AFTER_REQUIRED: _ClassVar[ErrorCode]
    NOT_AFTER_TOO_FAR: _ClassVar[ErrorCode]
    REQUEST_EXPIRED: _ClassVar[ErrorCode]
    REQUEST_ID_IN_USE: _ClassVar[ErrorCode]
    REQUEST_ID_CONFLICT: _ClassVar[ErrorCode]
    POSITION_CHANGED: _ClassVar[ErrorCode]
    POSITION_REVISION_EXHAUSTED: _ClassVar[ErrorCode]
    POOL_UNAVAILABLE: _ClassVar[ErrorCode]
    INSUFFICIENT_FUNDS: _ClassVar[ErrorCode]
    REQUEST_RECEIPTS_EXHAUSTED: _ClassVar[ErrorCode]
    POSITIONS_FULL: _ClassVar[ErrorCode]
    REQUEST_IN_PROGRESS: _ClassVar[ErrorCode]
    OVERLOADED: _ClassVar[ErrorCode]
    OUTCOME_UNKNOWN: _ClassVar[ErrorCode]
    RATE_LIMIT_EXCEEDED: _ClassVar[ErrorCode]
    SYSTEM_RATE_LIMITED: _ClassVar[ErrorCode]
    RATE_LIMIT_POLICY_UNAVAILABLE: _ClassVar[ErrorCode]
    SETTINGS_FROZEN: _ClassVar[ErrorCode]
    POOL_STATE_BEHIND: _ClassVar[ErrorCode]
    ACCOUNT_STATE_UNAVAILABLE: _ClassVar[ErrorCode]
    REPAY_ALREADY_OPEN: _ClassVar[ErrorCode]
    INSUFFICIENT_MARGIN: _ClassVar[ErrorCode]
POOL_KIND_UNSPECIFIED: PoolKind
REGULAR: PoolKind
ERROR_UNSPECIFIED: ErrorCode
POOL_NOT_FOUND: ErrorCode
PAGE_TOKEN_INVALID: ErrorCode
SETTINGS_REVISION_CONFLICT: ErrorCode
RANKING_ASSET_UNKNOWN: ErrorCode
AUTO_LEND_UNAVAILABLE: ErrorCode
STEP_UP_REQUIRED: ErrorCode
RECEIPT_NOT_FOUND: ErrorCode
LOSS_NOT_FOUND: ErrorCode
LOT_NOT_FOUND: ErrorCode
SETTINGS_CHANGE_PENDING: ErrorCode
ACCOUNT_NOT_READY: ErrorCode
NOT_AFTER_REQUIRED: ErrorCode
NOT_AFTER_TOO_FAR: ErrorCode
REQUEST_EXPIRED: ErrorCode
REQUEST_ID_IN_USE: ErrorCode
REQUEST_ID_CONFLICT: ErrorCode
POSITION_CHANGED: ErrorCode
POSITION_REVISION_EXHAUSTED: ErrorCode
POOL_UNAVAILABLE: ErrorCode
INSUFFICIENT_FUNDS: ErrorCode
REQUEST_RECEIPTS_EXHAUSTED: ErrorCode
POSITIONS_FULL: ErrorCode
REQUEST_IN_PROGRESS: ErrorCode
OVERLOADED: ErrorCode
OUTCOME_UNKNOWN: ErrorCode
RATE_LIMIT_EXCEEDED: ErrorCode
SYSTEM_RATE_LIMITED: ErrorCode
RATE_LIMIT_POLICY_UNAVAILABLE: ErrorCode
SETTINGS_FROZEN: ErrorCode
POOL_STATE_BEHIND: ErrorCode
ACCOUNT_STATE_UNAVAILABLE: ErrorCode
REPAY_ALREADY_OPEN: ErrorCode
INSUFFICIENT_MARGIN: ErrorCode

class ErrorDetail(_message.Message):
    __slots__ = ("code", "current_position_revision")
    CODE_FIELD_NUMBER: _ClassVar[int]
    CURRENT_POSITION_REVISION_FIELD_NUMBER: _ClassVar[int]
    code: ErrorCode
    current_position_revision: int
    def __init__(self, code: _Optional[_Union[ErrorCode, str]] = ..., current_position_revision: _Optional[int] = ...) -> None: ...
