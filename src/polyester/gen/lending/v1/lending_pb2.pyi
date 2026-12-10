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

class ErrorDetail(_message.Message):
    __slots__ = ("code",)
    CODE_FIELD_NUMBER: _ClassVar[int]
    code: ErrorCode
    def __init__(self, code: _Optional[_Union[ErrorCode, str]] = ...) -> None: ...
