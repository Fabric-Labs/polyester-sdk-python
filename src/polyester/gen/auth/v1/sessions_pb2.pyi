import datetime

from polyester.gen.buf.validate import validate_pb2 as _validate_pb2
from google.protobuf import timestamp_pb2 as _timestamp_pb2
from google.protobuf.internal import containers as _containers
from google.protobuf.internal import enum_type_wrapper as _enum_type_wrapper
from google.protobuf import descriptor as _descriptor
from google.protobuf import message as _message
from collections.abc import Iterable as _Iterable, Mapping as _Mapping
from typing import ClassVar as _ClassVar, Optional as _Optional, Union as _Union

DESCRIPTOR: _descriptor.FileDescriptor

class SessionEndScope(int, metaclass=_enum_type_wrapper.EnumTypeWrapper):
    __slots__ = ()
    END_SCOPE_UNSPECIFIED: _ClassVar[SessionEndScope]
    SESSION: _ClassVar[SessionEndScope]
    DEVICE: _ClassVar[SessionEndScope]
    OTHER_SESSIONS: _ClassVar[SessionEndScope]
    ALL_SESSIONS: _ClassVar[SessionEndScope]
    SIGN_OUT: _ClassVar[SessionEndScope]
END_SCOPE_UNSPECIFIED: SessionEndScope
SESSION: SessionEndScope
DEVICE: SessionEndScope
OTHER_SESSIONS: SessionEndScope
ALL_SESSIONS: SessionEndScope
SIGN_OUT: SessionEndScope

class ListSessionsRequest(_message.Message):
    __slots__ = ("limit", "page_token")
    LIMIT_FIELD_NUMBER: _ClassVar[int]
    PAGE_TOKEN_FIELD_NUMBER: _ClassVar[int]
    limit: int
    page_token: str
    def __init__(self, limit: _Optional[int] = ..., page_token: _Optional[str] = ...) -> None: ...

class ListSessionsResponse(_message.Message):
    __slots__ = ("devices", "next_page_token")
    DEVICES_FIELD_NUMBER: _ClassVar[int]
    NEXT_PAGE_TOKEN_FIELD_NUMBER: _ClassVar[int]
    devices: _containers.RepeatedCompositeFieldContainer[SessionDevice]
    next_page_token: str
    def __init__(self, devices: _Optional[_Iterable[_Union[SessionDevice, _Mapping]]] = ..., next_page_token: _Optional[str] = ...) -> None: ...

class SessionDevice(_message.Message):
    __slots__ = ("device_id", "current", "sessions")
    DEVICE_ID_FIELD_NUMBER: _ClassVar[int]
    CURRENT_FIELD_NUMBER: _ClassVar[int]
    SESSIONS_FIELD_NUMBER: _ClassVar[int]
    device_id: str
    current: bool
    sessions: _containers.RepeatedCompositeFieldContainer[Session]
    def __init__(self, device_id: _Optional[str] = ..., current: _Optional[bool] = ..., sessions: _Optional[_Iterable[_Union[Session, _Mapping]]] = ...) -> None: ...

class Session(_message.Message):
    __slots__ = ("session_id", "current", "browser", "os", "masked_ip", "location", "authentication_methods", "signed_in_at", "last_active_at", "expires_at", "mfa_at")
    SESSION_ID_FIELD_NUMBER: _ClassVar[int]
    CURRENT_FIELD_NUMBER: _ClassVar[int]
    BROWSER_FIELD_NUMBER: _ClassVar[int]
    OS_FIELD_NUMBER: _ClassVar[int]
    MASKED_IP_FIELD_NUMBER: _ClassVar[int]
    LOCATION_FIELD_NUMBER: _ClassVar[int]
    AUTHENTICATION_METHODS_FIELD_NUMBER: _ClassVar[int]
    SIGNED_IN_AT_FIELD_NUMBER: _ClassVar[int]
    LAST_ACTIVE_AT_FIELD_NUMBER: _ClassVar[int]
    EXPIRES_AT_FIELD_NUMBER: _ClassVar[int]
    MFA_AT_FIELD_NUMBER: _ClassVar[int]
    session_id: str
    current: bool
    browser: str
    os: str
    masked_ip: str
    location: ApproximateLocation
    authentication_methods: _containers.RepeatedScalarFieldContainer[str]
    signed_in_at: _timestamp_pb2.Timestamp
    last_active_at: _timestamp_pb2.Timestamp
    expires_at: _timestamp_pb2.Timestamp
    mfa_at: _timestamp_pb2.Timestamp
    def __init__(self, session_id: _Optional[str] = ..., current: _Optional[bool] = ..., browser: _Optional[str] = ..., os: _Optional[str] = ..., masked_ip: _Optional[str] = ..., location: _Optional[_Union[ApproximateLocation, _Mapping]] = ..., authentication_methods: _Optional[_Iterable[str]] = ..., signed_in_at: _Optional[_Union[datetime.datetime, _timestamp_pb2.Timestamp, _Mapping]] = ..., last_active_at: _Optional[_Union[datetime.datetime, _timestamp_pb2.Timestamp, _Mapping]] = ..., expires_at: _Optional[_Union[datetime.datetime, _timestamp_pb2.Timestamp, _Mapping]] = ..., mfa_at: _Optional[_Union[datetime.datetime, _timestamp_pb2.Timestamp, _Mapping]] = ...) -> None: ...

class ApproximateLocation(_message.Message):
    __slots__ = ("country_code", "city")
    COUNTRY_CODE_FIELD_NUMBER: _ClassVar[int]
    CITY_FIELD_NUMBER: _ClassVar[int]
    country_code: str
    city: str
    def __init__(self, country_code: _Optional[str] = ..., city: _Optional[str] = ...) -> None: ...

class EndSessionsRequest(_message.Message):
    __slots__ = ("idempotency_key", "scope", "target_id")
    IDEMPOTENCY_KEY_FIELD_NUMBER: _ClassVar[int]
    SCOPE_FIELD_NUMBER: _ClassVar[int]
    TARGET_ID_FIELD_NUMBER: _ClassVar[int]
    idempotency_key: str
    scope: SessionEndScope
    target_id: str
    def __init__(self, idempotency_key: _Optional[str] = ..., scope: _Optional[_Union[SessionEndScope, str]] = ..., target_id: _Optional[str] = ...) -> None: ...

class SignOutRequest(_message.Message):
    __slots__ = ()
    def __init__(self) -> None: ...

class SignOutResponse(_message.Message):
    __slots__ = ("acknowledgement",)
    ACKNOWLEDGEMENT_FIELD_NUMBER: _ClassVar[int]
    acknowledgement: SessionEndAcknowledgement
    def __init__(self, acknowledgement: _Optional[_Union[SessionEndAcknowledgement, _Mapping]] = ...) -> None: ...

class EndSessionsResponse(_message.Message):
    __slots__ = ("acknowledgement",)
    ACKNOWLEDGEMENT_FIELD_NUMBER: _ClassVar[int]
    acknowledgement: SessionEndAcknowledgement
    def __init__(self, acknowledgement: _Optional[_Union[SessionEndAcknowledgement, _Mapping]] = ...) -> None: ...

class SessionEndAcknowledgement(_message.Message):
    __slots__ = ("ended_at", "ended_session_count", "current_session_ended", "replayed")
    ENDED_AT_FIELD_NUMBER: _ClassVar[int]
    ENDED_SESSION_COUNT_FIELD_NUMBER: _ClassVar[int]
    CURRENT_SESSION_ENDED_FIELD_NUMBER: _ClassVar[int]
    REPLAYED_FIELD_NUMBER: _ClassVar[int]
    ended_at: _timestamp_pb2.Timestamp
    ended_session_count: int
    current_session_ended: bool
    replayed: bool
    def __init__(self, ended_at: _Optional[_Union[datetime.datetime, _timestamp_pb2.Timestamp, _Mapping]] = ..., ended_session_count: _Optional[int] = ..., current_session_ended: _Optional[bool] = ..., replayed: _Optional[bool] = ...) -> None: ...
