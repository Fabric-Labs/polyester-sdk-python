import datetime

from polyester.gen.buf.validate import validate_pb2 as _validate_pb2
from polyester.gen.google.api import field_behavior_pb2 as _field_behavior_pb2
from google.protobuf import field_mask_pb2 as _field_mask_pb2
from google.protobuf import timestamp_pb2 as _timestamp_pb2
from polyester.gen.polyester.api import options_pb2 as _options_pb2
from google.protobuf.internal import containers as _containers
from google.protobuf.internal import enum_type_wrapper as _enum_type_wrapper
from google.protobuf import descriptor as _descriptor
from google.protobuf import message as _message
from collections.abc import Iterable as _Iterable, Mapping as _Mapping
from typing import ClassVar as _ClassVar, Optional as _Optional, Union as _Union

DESCRIPTOR: _descriptor.FileDescriptor

class IntegratorStatus(int, metaclass=_enum_type_wrapper.EnumTypeWrapper):
    __slots__ = ()
    STATUS_UNSPECIFIED: _ClassVar[IntegratorStatus]
    ACTIVE: _ClassVar[IntegratorStatus]
    SUSPENDED: _ClassVar[IntegratorStatus]
    DEREGISTERED: _ClassVar[IntegratorStatus]

class IntegratorErrorCode(int, metaclass=_enum_type_wrapper.EnumTypeWrapper):
    __slots__ = ()
    INTEGRATOR_UNSPECIFIED: _ClassVar[IntegratorErrorCode]
    INTEGRATOR_SESSION_REQUIRED: _ClassVar[IntegratorErrorCode]
    INTEGRATOR_NOT_ACTIVE: _ClassVar[IntegratorErrorCode]
    INTEGRATOR_PROFILE_EXISTS: _ClassVar[IntegratorErrorCode]
    INTEGRATOR_APPROVAL_LIMIT_REACHED: _ClassVar[IntegratorErrorCode]
    INTEGRATOR_DISABLED: _ClassVar[IntegratorErrorCode]
    INTEGRATOR_NOT_FOUND: _ClassVar[IntegratorErrorCode]
    INTEGRATOR_FEE_ABOVE_DECLARED_MAX: _ClassVar[IntegratorErrorCode]
    INTEGRATOR_PAYOUT_ACCOUNT_INVALID: _ClassVar[IntegratorErrorCode]
STATUS_UNSPECIFIED: IntegratorStatus
ACTIVE: IntegratorStatus
SUSPENDED: IntegratorStatus
DEREGISTERED: IntegratorStatus
INTEGRATOR_UNSPECIFIED: IntegratorErrorCode
INTEGRATOR_SESSION_REQUIRED: IntegratorErrorCode
INTEGRATOR_NOT_ACTIVE: IntegratorErrorCode
INTEGRATOR_PROFILE_EXISTS: IntegratorErrorCode
INTEGRATOR_APPROVAL_LIMIT_REACHED: IntegratorErrorCode
INTEGRATOR_DISABLED: IntegratorErrorCode
INTEGRATOR_NOT_FOUND: IntegratorErrorCode
INTEGRATOR_FEE_ABOVE_DECLARED_MAX: IntegratorErrorCode
INTEGRATOR_PAYOUT_ACCOUNT_INVALID: IntegratorErrorCode

class IntegratorErrorDetail(_message.Message):
    __slots__ = ("code", "message")
    CODE_FIELD_NUMBER: _ClassVar[int]
    MESSAGE_FIELD_NUMBER: _ClassVar[int]
    code: IntegratorErrorCode
    message: str
    def __init__(self, code: _Optional[_Union[IntegratorErrorCode, str]] = ..., message: _Optional[str] = ...) -> None: ...

class Integrator(_message.Message):
    __slots__ = ("integrator_id", "name", "website", "max_fee_tenth_bps", "status")
    INTEGRATOR_ID_FIELD_NUMBER: _ClassVar[int]
    NAME_FIELD_NUMBER: _ClassVar[int]
    WEBSITE_FIELD_NUMBER: _ClassVar[int]
    MAX_FEE_TENTH_BPS_FIELD_NUMBER: _ClassVar[int]
    STATUS_FIELD_NUMBER: _ClassVar[int]
    integrator_id: int
    name: str
    website: str
    max_fee_tenth_bps: int
    status: IntegratorStatus
    def __init__(self, integrator_id: _Optional[int] = ..., name: _Optional[str] = ..., website: _Optional[str] = ..., max_fee_tenth_bps: _Optional[int] = ..., status: _Optional[_Union[IntegratorStatus, str]] = ...) -> None: ...

class IntegratorProfile(_message.Message):
    __slots__ = ("integrator", "payout_account_id", "revision", "status_since", "registered_at")
    INTEGRATOR_FIELD_NUMBER: _ClassVar[int]
    PAYOUT_ACCOUNT_ID_FIELD_NUMBER: _ClassVar[int]
    REVISION_FIELD_NUMBER: _ClassVar[int]
    STATUS_SINCE_FIELD_NUMBER: _ClassVar[int]
    REGISTERED_AT_FIELD_NUMBER: _ClassVar[int]
    integrator: Integrator
    payout_account_id: int
    revision: int
    status_since: _timestamp_pb2.Timestamp
    registered_at: _timestamp_pb2.Timestamp
    def __init__(self, integrator: _Optional[_Union[Integrator, _Mapping]] = ..., payout_account_id: _Optional[int] = ..., revision: _Optional[int] = ..., status_since: _Optional[_Union[datetime.datetime, _timestamp_pb2.Timestamp, _Mapping]] = ..., registered_at: _Optional[_Union[datetime.datetime, _timestamp_pb2.Timestamp, _Mapping]] = ...) -> None: ...

class IntegratorProfileSpec(_message.Message):
    __slots__ = ("name", "website", "payout_account_id", "max_fee_tenth_bps")
    NAME_FIELD_NUMBER: _ClassVar[int]
    WEBSITE_FIELD_NUMBER: _ClassVar[int]
    PAYOUT_ACCOUNT_ID_FIELD_NUMBER: _ClassVar[int]
    MAX_FEE_TENTH_BPS_FIELD_NUMBER: _ClassVar[int]
    name: str
    website: str
    payout_account_id: int
    max_fee_tenth_bps: int
    def __init__(self, name: _Optional[str] = ..., website: _Optional[str] = ..., payout_account_id: _Optional[int] = ..., max_fee_tenth_bps: _Optional[int] = ...) -> None: ...

class RegisterIntegratorRequest(_message.Message):
    __slots__ = ("profile",)
    PROFILE_FIELD_NUMBER: _ClassVar[int]
    profile: IntegratorProfileSpec
    def __init__(self, profile: _Optional[_Union[IntegratorProfileSpec, _Mapping]] = ...) -> None: ...

class RegisterIntegratorResponse(_message.Message):
    __slots__ = ("profile",)
    PROFILE_FIELD_NUMBER: _ClassVar[int]
    profile: IntegratorProfile
    def __init__(self, profile: _Optional[_Union[IntegratorProfile, _Mapping]] = ...) -> None: ...

class GetIntegratorProfileRequest(_message.Message):
    __slots__ = ()
    def __init__(self) -> None: ...

class GetIntegratorProfileResponse(_message.Message):
    __slots__ = ("profile",)
    PROFILE_FIELD_NUMBER: _ClassVar[int]
    profile: IntegratorProfile
    def __init__(self, profile: _Optional[_Union[IntegratorProfile, _Mapping]] = ...) -> None: ...

class UpdateIntegratorRequest(_message.Message):
    __slots__ = ("profile", "update_mask", "expected_revision")
    PROFILE_FIELD_NUMBER: _ClassVar[int]
    UPDATE_MASK_FIELD_NUMBER: _ClassVar[int]
    EXPECTED_REVISION_FIELD_NUMBER: _ClassVar[int]
    profile: IntegratorProfileSpec
    update_mask: _field_mask_pb2.FieldMask
    expected_revision: int
    def __init__(self, profile: _Optional[_Union[IntegratorProfileSpec, _Mapping]] = ..., update_mask: _Optional[_Union[_field_mask_pb2.FieldMask, _Mapping]] = ..., expected_revision: _Optional[int] = ...) -> None: ...

class UpdateIntegratorResponse(_message.Message):
    __slots__ = ("profile",)
    PROFILE_FIELD_NUMBER: _ClassVar[int]
    profile: IntegratorProfile
    def __init__(self, profile: _Optional[_Union[IntegratorProfile, _Mapping]] = ...) -> None: ...

class DeregisterIntegratorRequest(_message.Message):
    __slots__ = ()
    def __init__(self) -> None: ...

class DeregisterIntegratorResponse(_message.Message):
    __slots__ = ("profile",)
    PROFILE_FIELD_NUMBER: _ClassVar[int]
    profile: IntegratorProfile
    def __init__(self, profile: _Optional[_Union[IntegratorProfile, _Mapping]] = ...) -> None: ...

class IntegratorFeeApproval(_message.Message):
    __slots__ = ("account_id", "integrator_id", "max_fee_tenth_bps", "approved_at")
    ACCOUNT_ID_FIELD_NUMBER: _ClassVar[int]
    INTEGRATOR_ID_FIELD_NUMBER: _ClassVar[int]
    MAX_FEE_TENTH_BPS_FIELD_NUMBER: _ClassVar[int]
    APPROVED_AT_FIELD_NUMBER: _ClassVar[int]
    account_id: int
    integrator_id: int
    max_fee_tenth_bps: int
    approved_at: _timestamp_pb2.Timestamp
    def __init__(self, account_id: _Optional[int] = ..., integrator_id: _Optional[int] = ..., max_fee_tenth_bps: _Optional[int] = ..., approved_at: _Optional[_Union[datetime.datetime, _timestamp_pb2.Timestamp, _Mapping]] = ...) -> None: ...

class GetIntegratorRequest(_message.Message):
    __slots__ = ("integrator_id",)
    INTEGRATOR_ID_FIELD_NUMBER: _ClassVar[int]
    integrator_id: int
    def __init__(self, integrator_id: _Optional[int] = ...) -> None: ...

class GetIntegratorResponse(_message.Message):
    __slots__ = ("integrator",)
    INTEGRATOR_FIELD_NUMBER: _ClassVar[int]
    integrator: Integrator
    def __init__(self, integrator: _Optional[_Union[Integrator, _Mapping]] = ...) -> None: ...

class ApproveIntegratorFeeRequest(_message.Message):
    __slots__ = ("account_id", "integrator_id", "max_fee_tenth_bps")
    ACCOUNT_ID_FIELD_NUMBER: _ClassVar[int]
    INTEGRATOR_ID_FIELD_NUMBER: _ClassVar[int]
    MAX_FEE_TENTH_BPS_FIELD_NUMBER: _ClassVar[int]
    account_id: int
    integrator_id: int
    max_fee_tenth_bps: int
    def __init__(self, account_id: _Optional[int] = ..., integrator_id: _Optional[int] = ..., max_fee_tenth_bps: _Optional[int] = ...) -> None: ...

class ApproveIntegratorFeeResponse(_message.Message):
    __slots__ = ("approval",)
    APPROVAL_FIELD_NUMBER: _ClassVar[int]
    approval: IntegratorFeeApproval
    def __init__(self, approval: _Optional[_Union[IntegratorFeeApproval, _Mapping]] = ...) -> None: ...

class RevokeIntegratorFeeRequest(_message.Message):
    __slots__ = ("account_id", "integrator_id")
    ACCOUNT_ID_FIELD_NUMBER: _ClassVar[int]
    INTEGRATOR_ID_FIELD_NUMBER: _ClassVar[int]
    account_id: int
    integrator_id: int
    def __init__(self, account_id: _Optional[int] = ..., integrator_id: _Optional[int] = ...) -> None: ...

class RevokeIntegratorFeeResponse(_message.Message):
    __slots__ = ()
    def __init__(self) -> None: ...

class ListIntegratorFeeApprovalsRequest(_message.Message):
    __slots__ = ("account_id",)
    ACCOUNT_ID_FIELD_NUMBER: _ClassVar[int]
    account_id: int
    def __init__(self, account_id: _Optional[int] = ...) -> None: ...

class ListIntegratorFeeApprovalsResponse(_message.Message):
    __slots__ = ("approvals",)
    APPROVALS_FIELD_NUMBER: _ClassVar[int]
    approvals: _containers.RepeatedCompositeFieldContainer[IntegratorFeeApproval]
    def __init__(self, approvals: _Optional[_Iterable[_Union[IntegratorFeeApproval, _Mapping]]] = ...) -> None: ...
