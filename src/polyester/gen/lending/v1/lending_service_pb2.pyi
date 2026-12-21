import datetime

from polyester.gen.buf.validate import validate_pb2 as _validate_pb2
from google.protobuf import timestamp_pb2 as _timestamp_pb2
from polyester.gen.lending.v1 import lending_pb2 as _lending_pb2
from polyester.gen.polyester.api import options_pb2 as _options_pb2
from polyester.gen.polyester.type.v1 import u128_pb2 as _u128_pb2
from google.protobuf import descriptor as _descriptor
from google.protobuf import message as _message
from collections.abc import Mapping as _Mapping
from typing import ClassVar as _ClassVar, Optional as _Optional, Union as _Union

DESCRIPTOR: _descriptor.FileDescriptor

class SupplyRequest(_message.Message):
    __slots__ = ("subaccount_id", "asset_id", "pool_kind", "amount_e18", "request_id", "not_after")
    SUBACCOUNT_ID_FIELD_NUMBER: _ClassVar[int]
    ASSET_ID_FIELD_NUMBER: _ClassVar[int]
    POOL_KIND_FIELD_NUMBER: _ClassVar[int]
    AMOUNT_E18_FIELD_NUMBER: _ClassVar[int]
    REQUEST_ID_FIELD_NUMBER: _ClassVar[int]
    NOT_AFTER_FIELD_NUMBER: _ClassVar[int]
    subaccount_id: int
    asset_id: int
    pool_kind: _lending_pb2.PoolKind
    amount_e18: _u128_pb2.U128
    request_id: str
    not_after: _timestamp_pb2.Timestamp
    def __init__(self, subaccount_id: _Optional[int] = ..., asset_id: _Optional[int] = ..., pool_kind: _Optional[_Union[_lending_pb2.PoolKind, str]] = ..., amount_e18: _Optional[_Union[_u128_pb2.U128, _Mapping]] = ..., request_id: _Optional[str] = ..., not_after: _Optional[_Union[datetime.datetime, _timestamp_pb2.Timestamp, _Mapping]] = ...) -> None: ...

class SupplyResponse(_message.Message):
    __slots__ = ("lending_request_id", "admitted_at")
    LENDING_REQUEST_ID_FIELD_NUMBER: _ClassVar[int]
    ADMITTED_AT_FIELD_NUMBER: _ClassVar[int]
    lending_request_id: int
    admitted_at: _timestamp_pb2.Timestamp
    def __init__(self, lending_request_id: _Optional[int] = ..., admitted_at: _Optional[_Union[datetime.datetime, _timestamp_pb2.Timestamp, _Mapping]] = ...) -> None: ...

class WithdrawRequest(_message.Message):
    __slots__ = ("subaccount_id", "asset_id", "pool_kind", "amount_e18", "all", "request_id", "not_after", "expected_position_revision")
    SUBACCOUNT_ID_FIELD_NUMBER: _ClassVar[int]
    ASSET_ID_FIELD_NUMBER: _ClassVar[int]
    POOL_KIND_FIELD_NUMBER: _ClassVar[int]
    AMOUNT_E18_FIELD_NUMBER: _ClassVar[int]
    ALL_FIELD_NUMBER: _ClassVar[int]
    REQUEST_ID_FIELD_NUMBER: _ClassVar[int]
    NOT_AFTER_FIELD_NUMBER: _ClassVar[int]
    EXPECTED_POSITION_REVISION_FIELD_NUMBER: _ClassVar[int]
    subaccount_id: int
    asset_id: int
    pool_kind: _lending_pb2.PoolKind
    amount_e18: _u128_pb2.U128
    all: bool
    request_id: str
    not_after: _timestamp_pb2.Timestamp
    expected_position_revision: int
    def __init__(self, subaccount_id: _Optional[int] = ..., asset_id: _Optional[int] = ..., pool_kind: _Optional[_Union[_lending_pb2.PoolKind, str]] = ..., amount_e18: _Optional[_Union[_u128_pb2.U128, _Mapping]] = ..., all: _Optional[bool] = ..., request_id: _Optional[str] = ..., not_after: _Optional[_Union[datetime.datetime, _timestamp_pb2.Timestamp, _Mapping]] = ..., expected_position_revision: _Optional[int] = ...) -> None: ...

class WithdrawResponse(_message.Message):
    __slots__ = ("lending_request_id", "admitted_at")
    LENDING_REQUEST_ID_FIELD_NUMBER: _ClassVar[int]
    ADMITTED_AT_FIELD_NUMBER: _ClassVar[int]
    lending_request_id: int
    admitted_at: _timestamp_pb2.Timestamp
    def __init__(self, lending_request_id: _Optional[int] = ..., admitted_at: _Optional[_Union[datetime.datetime, _timestamp_pb2.Timestamp, _Mapping]] = ...) -> None: ...

class CancelWithdrawalRequest(_message.Message):
    __slots__ = ("subaccount_id", "lending_request_id", "not_after")
    SUBACCOUNT_ID_FIELD_NUMBER: _ClassVar[int]
    LENDING_REQUEST_ID_FIELD_NUMBER: _ClassVar[int]
    NOT_AFTER_FIELD_NUMBER: _ClassVar[int]
    subaccount_id: int
    lending_request_id: int
    not_after: _timestamp_pb2.Timestamp
    def __init__(self, subaccount_id: _Optional[int] = ..., lending_request_id: _Optional[int] = ..., not_after: _Optional[_Union[datetime.datetime, _timestamp_pb2.Timestamp, _Mapping]] = ...) -> None: ...

class CancelWithdrawalResponse(_message.Message):
    __slots__ = ()
    def __init__(self) -> None: ...

class RepayRequest(_message.Message):
    __slots__ = ("subaccount_id", "asset_id", "pool_kind", "amount_e18", "all", "request_id", "not_after")
    SUBACCOUNT_ID_FIELD_NUMBER: _ClassVar[int]
    ASSET_ID_FIELD_NUMBER: _ClassVar[int]
    POOL_KIND_FIELD_NUMBER: _ClassVar[int]
    AMOUNT_E18_FIELD_NUMBER: _ClassVar[int]
    ALL_FIELD_NUMBER: _ClassVar[int]
    REQUEST_ID_FIELD_NUMBER: _ClassVar[int]
    NOT_AFTER_FIELD_NUMBER: _ClassVar[int]
    subaccount_id: int
    asset_id: int
    pool_kind: _lending_pb2.PoolKind
    amount_e18: _u128_pb2.U128
    all: bool
    request_id: str
    not_after: _timestamp_pb2.Timestamp
    def __init__(self, subaccount_id: _Optional[int] = ..., asset_id: _Optional[int] = ..., pool_kind: _Optional[_Union[_lending_pb2.PoolKind, str]] = ..., amount_e18: _Optional[_Union[_u128_pb2.U128, _Mapping]] = ..., all: _Optional[bool] = ..., request_id: _Optional[str] = ..., not_after: _Optional[_Union[datetime.datetime, _timestamp_pb2.Timestamp, _Mapping]] = ...) -> None: ...

class RepayResponse(_message.Message):
    __slots__ = ("lending_request_id", "admitted_at")
    LENDING_REQUEST_ID_FIELD_NUMBER: _ClassVar[int]
    ADMITTED_AT_FIELD_NUMBER: _ClassVar[int]
    lending_request_id: int
    admitted_at: _timestamp_pb2.Timestamp
    def __init__(self, lending_request_id: _Optional[int] = ..., admitted_at: _Optional[_Union[datetime.datetime, _timestamp_pb2.Timestamp, _Mapping]] = ...) -> None: ...
