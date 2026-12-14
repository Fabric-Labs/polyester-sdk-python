from polyester.gen.buf.validate import validate_pb2 as _validate_pb2
from polyester.gen.gnostic.openapi.v3 import annotations_pb2 as _annotations_pb2
from polyester.gen.google.api import annotations_pb2 as _annotations_pb2_1
from polyester.gen.google.api import field_behavior_pb2 as _field_behavior_pb2
from polyester.gen.polyester.api import options_pb2 as _options_pb2
from polyester.gen.polyester.type.v1 import u128_pb2 as _u128_pb2
from google.protobuf.internal import containers as _containers
from google.protobuf.internal import enum_type_wrapper as _enum_type_wrapper
from google.protobuf import descriptor as _descriptor
from google.protobuf import message as _message
from collections.abc import Iterable as _Iterable, Mapping as _Mapping
from typing import ClassVar as _ClassVar, Optional as _Optional, Union as _Union

DESCRIPTOR: _descriptor.FileDescriptor

class ErrorCode(int, metaclass=_enum_type_wrapper.EnumTypeWrapper):
    __slots__ = ()
    ERROR_CODE_UNSPECIFIED: _ClassVar[ErrorCode]
    ERROR_CODE_INSUFFICIENT_FUNDS: _ClassVar[ErrorCode]
    ERROR_CODE_INVALID_REQUEST: _ClassVar[ErrorCode]
    ERROR_CODE_UNAUTHENTICATED: _ClassVar[ErrorCode]
    ERROR_CODE_PERMISSION_DENIED: _ClassVar[ErrorCode]
    ERROR_CODE_RATE_LIMIT_EXCEEDED: _ClassVar[ErrorCode]
    ERROR_CODE_SERVICE_UNAVAILABLE: _ClassVar[ErrorCode]
    ERROR_CODE_INTERNAL_ERROR: _ClassVar[ErrorCode]
    ERROR_CODE_INVALID_SUBACCOUNT_ID: _ClassVar[ErrorCode]
    ERROR_CODE_SUBACCOUNT_NOT_FOUND: _ClassVar[ErrorCode]
    ERROR_CODE_SOURCE_ACCOUNT_INACTIVE: _ClassVar[ErrorCode]
    ERROR_CODE_UNSUPPORTED_ASSET: _ClassVar[ErrorCode]
    ERROR_CODE_INVALID_AMOUNT: _ClassVar[ErrorCode]
    ERROR_CODE_INVALID_DESTINATION: _ClassVar[ErrorCode]
    ERROR_CODE_DESTINATION_NOT_FOUND: _ClassVar[ErrorCode]
    ERROR_CODE_DESTINATION_INACTIVE: _ClassVar[ErrorCode]
    ERROR_CODE_SAME_SOURCE_DESTINATION: _ClassVar[ErrorCode]
    ERROR_CODE_DESTINATION_NOT_WHITELISTED: _ClassVar[ErrorCode]
    ERROR_CODE_SMART_ACCOUNT_UNAVAILABLE: _ClassVar[ErrorCode]
    ERROR_CODE_STEP_UP_UNAVAILABLE: _ClassVar[ErrorCode]
    ERROR_CODE_IDEMPOTENCY_CONFLICT: _ClassVar[ErrorCode]
    ERROR_CODE_FUNDS_LOCK_CONFLICT: _ClassVar[ErrorCode]
    ERROR_CODE_CAPITAL_VIEW_UNAVAILABLE: _ClassVar[ErrorCode]
    ERROR_CODE_ACCOUNT_SHARD_UNAVAILABLE: _ClassVar[ErrorCode]
    ERROR_CODE_POLICY_DENIED: _ClassVar[ErrorCode]
    ERROR_CODE_FAILED_PRECONDITION: _ClassVar[ErrorCode]
    ERROR_CODE_NOT_FOUND: _ClassVar[ErrorCode]
    ERROR_CODE_CONFLICT: _ClassVar[ErrorCode]
    ERROR_CODE_DUST_QUOTE_EXPIRED: _ClassVar[ErrorCode]
    ERROR_CODE_DUST_PRICE_MOVED: _ClassVar[ErrorCode]
    ERROR_CODE_DUST_NOT_ELIGIBLE: _ClassVar[ErrorCode]
    ERROR_CODE_DUST_WINDOW_ACTIVE: _ClassVar[ErrorCode]
    ERROR_CODE_DUST_DAILY_LIMIT: _ClassVar[ErrorCode]
    ERROR_CODE_DUST_BUSY: _ClassVar[ErrorCode]
    ERROR_CODE_DUST_TARGET_UNAVAILABLE: _ClassVar[ErrorCode]
    ERROR_CODE_DUST_BALANCE_CHANGED: _ClassVar[ErrorCode]
    ERROR_CODE_DUST_CONVERSION_FAILED: _ClassVar[ErrorCode]
    ERROR_CODE_BATCH_TOO_MANY_SOURCES: _ClassVar[ErrorCode]
    ERROR_CODE_IDEMPOTENCY_KEY_ABANDONED: _ClassVar[ErrorCode]
    ERROR_CODE_BATCH_REQUEST_HASH_MISMATCH: _ClassVar[ErrorCode]
    ERROR_CODE_BATCH_OUTCOME_UNAVAILABLE: _ClassVar[ErrorCode]
    ERROR_CODE_PAGE_TOKEN_INVALID: _ClassVar[ErrorCode]
    ERROR_CODE_ACCOUNT_LIQUIDATING: _ClassVar[ErrorCode]

class InternalTransferStatus(int, metaclass=_enum_type_wrapper.EnumTypeWrapper):
    __slots__ = ()
    INTERNAL_TRANSFER_STATUS_UNSPECIFIED: _ClassVar[InternalTransferStatus]
    INTERNAL_TRANSFER_STATUS_ACCEPTED: _ClassVar[InternalTransferStatus]
    INTERNAL_TRANSFER_STATUS_REJECTED: _ClassVar[InternalTransferStatus]
    INTERNAL_TRANSFER_STATUS_FAILED: _ClassVar[InternalTransferStatus]

class InternalTransferBatchStatus(int, metaclass=_enum_type_wrapper.EnumTypeWrapper):
    __slots__ = ()
    BATCH_STATUS_UNSPECIFIED: _ClassVar[InternalTransferBatchStatus]
    BATCH_REFUSED: _ClassVar[InternalTransferBatchStatus]
    BATCH_PROCESSING: _ClassVar[InternalTransferBatchStatus]
    BATCH_ACCEPTED: _ClassVar[InternalTransferBatchStatus]
    BATCH_ABANDONED: _ClassVar[InternalTransferBatchStatus]

class InternalTransferBatchLegStatus(int, metaclass=_enum_type_wrapper.EnumTypeWrapper):
    __slots__ = ()
    LEG_STATUS_UNSPECIFIED: _ClassVar[InternalTransferBatchLegStatus]
    LEG_PROCESSING: _ClassVar[InternalTransferBatchLegStatus]
    LEG_CREDITED: _ClassVar[InternalTransferBatchLegStatus]
    LEG_NOT_MOVED: _ClassVar[InternalTransferBatchLegStatus]
ERROR_CODE_UNSPECIFIED: ErrorCode
ERROR_CODE_INSUFFICIENT_FUNDS: ErrorCode
ERROR_CODE_INVALID_REQUEST: ErrorCode
ERROR_CODE_UNAUTHENTICATED: ErrorCode
ERROR_CODE_PERMISSION_DENIED: ErrorCode
ERROR_CODE_RATE_LIMIT_EXCEEDED: ErrorCode
ERROR_CODE_SERVICE_UNAVAILABLE: ErrorCode
ERROR_CODE_INTERNAL_ERROR: ErrorCode
ERROR_CODE_INVALID_SUBACCOUNT_ID: ErrorCode
ERROR_CODE_SUBACCOUNT_NOT_FOUND: ErrorCode
ERROR_CODE_SOURCE_ACCOUNT_INACTIVE: ErrorCode
ERROR_CODE_UNSUPPORTED_ASSET: ErrorCode
ERROR_CODE_INVALID_AMOUNT: ErrorCode
ERROR_CODE_INVALID_DESTINATION: ErrorCode
ERROR_CODE_DESTINATION_NOT_FOUND: ErrorCode
ERROR_CODE_DESTINATION_INACTIVE: ErrorCode
ERROR_CODE_SAME_SOURCE_DESTINATION: ErrorCode
ERROR_CODE_DESTINATION_NOT_WHITELISTED: ErrorCode
ERROR_CODE_SMART_ACCOUNT_UNAVAILABLE: ErrorCode
ERROR_CODE_STEP_UP_UNAVAILABLE: ErrorCode
ERROR_CODE_IDEMPOTENCY_CONFLICT: ErrorCode
ERROR_CODE_FUNDS_LOCK_CONFLICT: ErrorCode
ERROR_CODE_CAPITAL_VIEW_UNAVAILABLE: ErrorCode
ERROR_CODE_ACCOUNT_SHARD_UNAVAILABLE: ErrorCode
ERROR_CODE_POLICY_DENIED: ErrorCode
ERROR_CODE_FAILED_PRECONDITION: ErrorCode
ERROR_CODE_NOT_FOUND: ErrorCode
ERROR_CODE_CONFLICT: ErrorCode
ERROR_CODE_DUST_QUOTE_EXPIRED: ErrorCode
ERROR_CODE_DUST_PRICE_MOVED: ErrorCode
ERROR_CODE_DUST_NOT_ELIGIBLE: ErrorCode
ERROR_CODE_DUST_WINDOW_ACTIVE: ErrorCode
ERROR_CODE_DUST_DAILY_LIMIT: ErrorCode
ERROR_CODE_DUST_BUSY: ErrorCode
ERROR_CODE_DUST_TARGET_UNAVAILABLE: ErrorCode
ERROR_CODE_DUST_BALANCE_CHANGED: ErrorCode
ERROR_CODE_DUST_CONVERSION_FAILED: ErrorCode
ERROR_CODE_BATCH_TOO_MANY_SOURCES: ErrorCode
ERROR_CODE_IDEMPOTENCY_KEY_ABANDONED: ErrorCode
ERROR_CODE_BATCH_REQUEST_HASH_MISMATCH: ErrorCode
ERROR_CODE_BATCH_OUTCOME_UNAVAILABLE: ErrorCode
ERROR_CODE_PAGE_TOKEN_INVALID: ErrorCode
ERROR_CODE_ACCOUNT_LIQUIDATING: ErrorCode
INTERNAL_TRANSFER_STATUS_UNSPECIFIED: InternalTransferStatus
INTERNAL_TRANSFER_STATUS_ACCEPTED: InternalTransferStatus
INTERNAL_TRANSFER_STATUS_REJECTED: InternalTransferStatus
INTERNAL_TRANSFER_STATUS_FAILED: InternalTransferStatus
BATCH_STATUS_UNSPECIFIED: InternalTransferBatchStatus
BATCH_REFUSED: InternalTransferBatchStatus
BATCH_PROCESSING: InternalTransferBatchStatus
BATCH_ACCEPTED: InternalTransferBatchStatus
BATCH_ABANDONED: InternalTransferBatchStatus
LEG_STATUS_UNSPECIFIED: InternalTransferBatchLegStatus
LEG_PROCESSING: InternalTransferBatchLegStatus
LEG_CREDITED: InternalTransferBatchLegStatus
LEG_NOT_MOVED: InternalTransferBatchLegStatus

class CreateInternalTransferRequest(_message.Message):
    __slots__ = ("subaccount_id", "destination_account_id", "destination_subaccount_id", "destination_smart_account_address", "asset_id", "amount_e18", "idempotency_key")
    SUBACCOUNT_ID_FIELD_NUMBER: _ClassVar[int]
    DESTINATION_ACCOUNT_ID_FIELD_NUMBER: _ClassVar[int]
    DESTINATION_SUBACCOUNT_ID_FIELD_NUMBER: _ClassVar[int]
    DESTINATION_SMART_ACCOUNT_ADDRESS_FIELD_NUMBER: _ClassVar[int]
    ASSET_ID_FIELD_NUMBER: _ClassVar[int]
    AMOUNT_E18_FIELD_NUMBER: _ClassVar[int]
    IDEMPOTENCY_KEY_FIELD_NUMBER: _ClassVar[int]
    subaccount_id: int
    destination_account_id: int
    destination_subaccount_id: int
    destination_smart_account_address: str
    asset_id: int
    amount_e18: _u128_pb2.U128
    idempotency_key: str
    def __init__(self, subaccount_id: _Optional[int] = ..., destination_account_id: _Optional[int] = ..., destination_subaccount_id: _Optional[int] = ..., destination_smart_account_address: _Optional[str] = ..., asset_id: _Optional[int] = ..., amount_e18: _Optional[_Union[_u128_pb2.U128, _Mapping]] = ..., idempotency_key: _Optional[str] = ...) -> None: ...

class ResolvedDestination(_message.Message):
    __slots__ = ("root_account_public_id", "subaccount_public_id", "smart_account_address")
    ROOT_ACCOUNT_PUBLIC_ID_FIELD_NUMBER: _ClassVar[int]
    SUBACCOUNT_PUBLIC_ID_FIELD_NUMBER: _ClassVar[int]
    SMART_ACCOUNT_ADDRESS_FIELD_NUMBER: _ClassVar[int]
    root_account_public_id: str
    subaccount_public_id: str
    smart_account_address: str
    def __init__(self, root_account_public_id: _Optional[str] = ..., subaccount_public_id: _Optional[str] = ..., smart_account_address: _Optional[str] = ...) -> None: ...

class ErrorDetail(_message.Message):
    __slots__ = ("code",)
    CODE_FIELD_NUMBER: _ClassVar[int]
    code: ErrorCode
    def __init__(self, code: _Optional[_Union[ErrorCode, str]] = ...) -> None: ...

class CreateInternalTransferResponse(_message.Message):
    __slots__ = ("request_id", "transfer_id", "accepted_at_ts_ns", "asset_id", "asset_code", "u_asset_id", "amount_e18", "destination", "status", "flow_id")
    REQUEST_ID_FIELD_NUMBER: _ClassVar[int]
    TRANSFER_ID_FIELD_NUMBER: _ClassVar[int]
    ACCEPTED_AT_TS_NS_FIELD_NUMBER: _ClassVar[int]
    ASSET_ID_FIELD_NUMBER: _ClassVar[int]
    ASSET_CODE_FIELD_NUMBER: _ClassVar[int]
    U_ASSET_ID_FIELD_NUMBER: _ClassVar[int]
    AMOUNT_E18_FIELD_NUMBER: _ClassVar[int]
    DESTINATION_FIELD_NUMBER: _ClassVar[int]
    STATUS_FIELD_NUMBER: _ClassVar[int]
    FLOW_ID_FIELD_NUMBER: _ClassVar[int]
    request_id: str
    transfer_id: str
    accepted_at_ts_ns: int
    asset_id: int
    asset_code: str
    u_asset_id: str
    amount_e18: _u128_pb2.U128
    destination: ResolvedDestination
    status: InternalTransferStatus
    flow_id: str
    def __init__(self, request_id: _Optional[str] = ..., transfer_id: _Optional[str] = ..., accepted_at_ts_ns: _Optional[int] = ..., asset_id: _Optional[int] = ..., asset_code: _Optional[str] = ..., u_asset_id: _Optional[str] = ..., amount_e18: _Optional[_Union[_u128_pb2.U128, _Mapping]] = ..., destination: _Optional[_Union[ResolvedDestination, _Mapping]] = ..., status: _Optional[_Union[InternalTransferStatus, str]] = ..., flow_id: _Optional[str] = ...) -> None: ...

class InternalTransferBatchLeg(_message.Message):
    __slots__ = ("subaccount_id", "destination_account_id", "destination_subaccount_id", "destination_smart_account_address", "asset_id", "amount_e18")
    SUBACCOUNT_ID_FIELD_NUMBER: _ClassVar[int]
    DESTINATION_ACCOUNT_ID_FIELD_NUMBER: _ClassVar[int]
    DESTINATION_SUBACCOUNT_ID_FIELD_NUMBER: _ClassVar[int]
    DESTINATION_SMART_ACCOUNT_ADDRESS_FIELD_NUMBER: _ClassVar[int]
    ASSET_ID_FIELD_NUMBER: _ClassVar[int]
    AMOUNT_E18_FIELD_NUMBER: _ClassVar[int]
    subaccount_id: int
    destination_account_id: int
    destination_subaccount_id: int
    destination_smart_account_address: str
    asset_id: int
    amount_e18: _u128_pb2.U128
    def __init__(self, subaccount_id: _Optional[int] = ..., destination_account_id: _Optional[int] = ..., destination_subaccount_id: _Optional[int] = ..., destination_smart_account_address: _Optional[str] = ..., asset_id: _Optional[int] = ..., amount_e18: _Optional[_Union[_u128_pb2.U128, _Mapping]] = ...) -> None: ...

class BatchCreateInternalTransfersRequest(_message.Message):
    __slots__ = ("legs", "idempotency_key")
    LEGS_FIELD_NUMBER: _ClassVar[int]
    IDEMPOTENCY_KEY_FIELD_NUMBER: _ClassVar[int]
    legs: _containers.RepeatedCompositeFieldContainer[InternalTransferBatchLeg]
    idempotency_key: str
    def __init__(self, legs: _Optional[_Iterable[_Union[InternalTransferBatchLeg, _Mapping]]] = ..., idempotency_key: _Optional[str] = ...) -> None: ...

class InternalTransferBatchLegResult(_message.Message):
    __slots__ = ("leg_index", "status", "transfer_id", "flow_id", "credited_at_ts_ns", "asset_id", "asset_code", "amount_e18", "destination", "error_code", "error_message")
    LEG_INDEX_FIELD_NUMBER: _ClassVar[int]
    STATUS_FIELD_NUMBER: _ClassVar[int]
    TRANSFER_ID_FIELD_NUMBER: _ClassVar[int]
    FLOW_ID_FIELD_NUMBER: _ClassVar[int]
    CREDITED_AT_TS_NS_FIELD_NUMBER: _ClassVar[int]
    ASSET_ID_FIELD_NUMBER: _ClassVar[int]
    ASSET_CODE_FIELD_NUMBER: _ClassVar[int]
    AMOUNT_E18_FIELD_NUMBER: _ClassVar[int]
    DESTINATION_FIELD_NUMBER: _ClassVar[int]
    ERROR_CODE_FIELD_NUMBER: _ClassVar[int]
    ERROR_MESSAGE_FIELD_NUMBER: _ClassVar[int]
    leg_index: int
    status: InternalTransferBatchLegStatus
    transfer_id: str
    flow_id: str
    credited_at_ts_ns: int
    asset_id: int
    asset_code: str
    amount_e18: _u128_pb2.U128
    destination: ResolvedDestination
    error_code: ErrorCode
    error_message: str
    def __init__(self, leg_index: _Optional[int] = ..., status: _Optional[_Union[InternalTransferBatchLegStatus, str]] = ..., transfer_id: _Optional[str] = ..., flow_id: _Optional[str] = ..., credited_at_ts_ns: _Optional[int] = ..., asset_id: _Optional[int] = ..., asset_code: _Optional[str] = ..., amount_e18: _Optional[_Union[_u128_pb2.U128, _Mapping]] = ..., destination: _Optional[_Union[ResolvedDestination, _Mapping]] = ..., error_code: _Optional[_Union[ErrorCode, str]] = ..., error_message: _Optional[str] = ...) -> None: ...

class BatchCreateInternalTransfersResponse(_message.Message):
    __slots__ = ("request_id", "status", "legs")
    REQUEST_ID_FIELD_NUMBER: _ClassVar[int]
    STATUS_FIELD_NUMBER: _ClassVar[int]
    LEGS_FIELD_NUMBER: _ClassVar[int]
    request_id: str
    status: InternalTransferBatchStatus
    legs: _containers.RepeatedCompositeFieldContainer[InternalTransferBatchLegResult]
    def __init__(self, request_id: _Optional[str] = ..., status: _Optional[_Union[InternalTransferBatchStatus, str]] = ..., legs: _Optional[_Iterable[_Union[InternalTransferBatchLegResult, _Mapping]]] = ...) -> None: ...

class GetInternalTransferBatchRequest(_message.Message):
    __slots__ = ("request_id", "idempotency_key", "expected_request_hash")
    REQUEST_ID_FIELD_NUMBER: _ClassVar[int]
    IDEMPOTENCY_KEY_FIELD_NUMBER: _ClassVar[int]
    EXPECTED_REQUEST_HASH_FIELD_NUMBER: _ClassVar[int]
    request_id: str
    idempotency_key: str
    expected_request_hash: bytes
    def __init__(self, request_id: _Optional[str] = ..., idempotency_key: _Optional[str] = ..., expected_request_hash: _Optional[bytes] = ...) -> None: ...

class GetInternalTransferBatchResponse(_message.Message):
    __slots__ = ("request_id", "status", "legs", "request_hash")
    REQUEST_ID_FIELD_NUMBER: _ClassVar[int]
    STATUS_FIELD_NUMBER: _ClassVar[int]
    LEGS_FIELD_NUMBER: _ClassVar[int]
    REQUEST_HASH_FIELD_NUMBER: _ClassVar[int]
    request_id: str
    status: InternalTransferBatchStatus
    legs: _containers.RepeatedCompositeFieldContainer[InternalTransferBatchLegResult]
    request_hash: bytes
    def __init__(self, request_id: _Optional[str] = ..., status: _Optional[_Union[InternalTransferBatchStatus, str]] = ..., legs: _Optional[_Iterable[_Union[InternalTransferBatchLegResult, _Mapping]]] = ..., request_hash: _Optional[bytes] = ...) -> None: ...

class AbandonInternalTransferBatchRequest(_message.Message):
    __slots__ = ("idempotency_key", "expected_request_hash")
    IDEMPOTENCY_KEY_FIELD_NUMBER: _ClassVar[int]
    EXPECTED_REQUEST_HASH_FIELD_NUMBER: _ClassVar[int]
    idempotency_key: str
    expected_request_hash: bytes
    def __init__(self, idempotency_key: _Optional[str] = ..., expected_request_hash: _Optional[bytes] = ...) -> None: ...

class AbandonInternalTransferBatchResponse(_message.Message):
    __slots__ = ("request_id", "status", "legs")
    REQUEST_ID_FIELD_NUMBER: _ClassVar[int]
    STATUS_FIELD_NUMBER: _ClassVar[int]
    LEGS_FIELD_NUMBER: _ClassVar[int]
    request_id: str
    status: InternalTransferBatchStatus
    legs: _containers.RepeatedCompositeFieldContainer[InternalTransferBatchLegResult]
    def __init__(self, request_id: _Optional[str] = ..., status: _Optional[_Union[InternalTransferBatchStatus, str]] = ..., legs: _Optional[_Iterable[_Union[InternalTransferBatchLegResult, _Mapping]]] = ...) -> None: ...

class GetInternalTransferRequest(_message.Message):
    __slots__ = ("subaccount_id", "request_id", "transfer_id")
    SUBACCOUNT_ID_FIELD_NUMBER: _ClassVar[int]
    REQUEST_ID_FIELD_NUMBER: _ClassVar[int]
    TRANSFER_ID_FIELD_NUMBER: _ClassVar[int]
    subaccount_id: int
    request_id: str
    transfer_id: str
    def __init__(self, subaccount_id: _Optional[int] = ..., request_id: _Optional[str] = ..., transfer_id: _Optional[str] = ...) -> None: ...

class GetInternalTransferResponse(_message.Message):
    __slots__ = ("request_id", "transfer_id", "flow_id", "accepted_at_ts_ns")
    REQUEST_ID_FIELD_NUMBER: _ClassVar[int]
    TRANSFER_ID_FIELD_NUMBER: _ClassVar[int]
    FLOW_ID_FIELD_NUMBER: _ClassVar[int]
    ACCEPTED_AT_TS_NS_FIELD_NUMBER: _ClassVar[int]
    request_id: str
    transfer_id: str
    flow_id: str
    accepted_at_ts_ns: int
    def __init__(self, request_id: _Optional[str] = ..., transfer_id: _Optional[str] = ..., flow_id: _Optional[str] = ..., accepted_at_ts_ns: _Optional[int] = ...) -> None: ...
