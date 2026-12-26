from polyester.gen.buf.validate import validate_pb2 as _validate_pb2
from polyester.gen.polyester.api import options_pb2 as _options_pb2
from google.protobuf.internal import containers as _containers
from google.protobuf.internal import enum_type_wrapper as _enum_type_wrapper
from google.protobuf import descriptor as _descriptor
from google.protobuf import message as _message
from collections.abc import Iterable as _Iterable
from typing import ClassVar as _ClassVar, Optional as _Optional, Union as _Union

DESCRIPTOR: _descriptor.FileDescriptor

class AudienceChannel(int, metaclass=_enum_type_wrapper.EnumTypeWrapper):
    __slots__ = ()
    CHANNEL_UNSPECIFIED: _ClassVar[AudienceChannel]
    X: _ClassVar[AudienceChannel]
    YOUTUBE: _ClassVar[AudienceChannel]
    DISCORD: _ClassVar[AudienceChannel]
    TELEGRAM: _ClassVar[AudienceChannel]
    WEBSITE_OR_NEWSLETTER: _ClassVar[AudienceChannel]
    OTHER: _ClassVar[AudienceChannel]

class AudienceSize(int, metaclass=_enum_type_wrapper.EnumTypeWrapper):
    __slots__ = ()
    SIZE_UNSPECIFIED: _ClassVar[AudienceSize]
    UNDER_1K: _ClassVar[AudienceSize]
    FROM_1K_TO_10K: _ClassVar[AudienceSize]
    FROM_10K_TO_100K: _ClassVar[AudienceSize]
    AT_LEAST_100K: _ClassVar[AudienceSize]
    NOT_SURE_YET: _ClassVar[AudienceSize]
CHANNEL_UNSPECIFIED: AudienceChannel
X: AudienceChannel
YOUTUBE: AudienceChannel
DISCORD: AudienceChannel
TELEGRAM: AudienceChannel
WEBSITE_OR_NEWSLETTER: AudienceChannel
OTHER: AudienceChannel
SIZE_UNSPECIFIED: AudienceSize
UNDER_1K: AudienceSize
FROM_1K_TO_10K: AudienceSize
FROM_10K_TO_100K: AudienceSize
AT_LEAST_100K: AudienceSize
NOT_SURE_YET: AudienceSize

class SubmitBrokerApplicationRequest(_message.Message):
    __slots__ = ("full_name", "email", "telegram", "discord", "company_or_project", "about", "quickswap_integration", "x_profile_url", "launch_timeframe", "links")
    FULL_NAME_FIELD_NUMBER: _ClassVar[int]
    EMAIL_FIELD_NUMBER: _ClassVar[int]
    TELEGRAM_FIELD_NUMBER: _ClassVar[int]
    DISCORD_FIELD_NUMBER: _ClassVar[int]
    COMPANY_OR_PROJECT_FIELD_NUMBER: _ClassVar[int]
    ABOUT_FIELD_NUMBER: _ClassVar[int]
    QUICKSWAP_INTEGRATION_FIELD_NUMBER: _ClassVar[int]
    X_PROFILE_URL_FIELD_NUMBER: _ClassVar[int]
    LAUNCH_TIMEFRAME_FIELD_NUMBER: _ClassVar[int]
    LINKS_FIELD_NUMBER: _ClassVar[int]
    full_name: str
    email: str
    telegram: str
    discord: str
    company_or_project: str
    about: str
    quickswap_integration: str
    x_profile_url: str
    launch_timeframe: str
    links: _containers.RepeatedScalarFieldContainer[str]
    def __init__(self, full_name: _Optional[str] = ..., email: _Optional[str] = ..., telegram: _Optional[str] = ..., discord: _Optional[str] = ..., company_or_project: _Optional[str] = ..., about: _Optional[str] = ..., quickswap_integration: _Optional[str] = ..., x_profile_url: _Optional[str] = ..., launch_timeframe: _Optional[str] = ..., links: _Optional[_Iterable[str]] = ...) -> None: ...

class SubmitBrokerApplicationResponse(_message.Message):
    __slots__ = ()
    def __init__(self) -> None: ...

class SubmitAmbassadorApplicationRequest(_message.Message):
    __slots__ = ("name", "email", "telegram", "discord", "audience_channels", "other_audience", "audience_size", "pitch", "links")
    NAME_FIELD_NUMBER: _ClassVar[int]
    EMAIL_FIELD_NUMBER: _ClassVar[int]
    TELEGRAM_FIELD_NUMBER: _ClassVar[int]
    DISCORD_FIELD_NUMBER: _ClassVar[int]
    AUDIENCE_CHANNELS_FIELD_NUMBER: _ClassVar[int]
    OTHER_AUDIENCE_FIELD_NUMBER: _ClassVar[int]
    AUDIENCE_SIZE_FIELD_NUMBER: _ClassVar[int]
    PITCH_FIELD_NUMBER: _ClassVar[int]
    LINKS_FIELD_NUMBER: _ClassVar[int]
    name: str
    email: str
    telegram: str
    discord: str
    audience_channels: _containers.RepeatedScalarFieldContainer[AudienceChannel]
    other_audience: str
    audience_size: AudienceSize
    pitch: str
    links: _containers.RepeatedScalarFieldContainer[str]
    def __init__(self, name: _Optional[str] = ..., email: _Optional[str] = ..., telegram: _Optional[str] = ..., discord: _Optional[str] = ..., audience_channels: _Optional[_Iterable[_Union[AudienceChannel, str]]] = ..., other_audience: _Optional[str] = ..., audience_size: _Optional[_Union[AudienceSize, str]] = ..., pitch: _Optional[str] = ..., links: _Optional[_Iterable[str]] = ...) -> None: ...

class SubmitAmbassadorApplicationResponse(_message.Message):
    __slots__ = ()
    def __init__(self) -> None: ...
