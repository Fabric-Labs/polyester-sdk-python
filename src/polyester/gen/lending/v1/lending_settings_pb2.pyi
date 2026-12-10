from polyester.gen.buf.validate import validate_pb2 as _validate_pb2
from polyester.gen.gnostic.openapi.v3 import annotations_pb2 as _annotations_pb2
from google.protobuf import field_mask_pb2 as _field_mask_pb2
from polyester.gen.lending.v1 import lending_pb2 as _lending_pb2
from polyester.gen.polyester.api import options_pb2 as _options_pb2
from polyester.gen.polyester.type.v1 import u128_pb2 as _u128_pb2
from google.protobuf.internal import containers as _containers
from google.protobuf.internal import enum_type_wrapper as _enum_type_wrapper
from google.protobuf import descriptor as _descriptor
from google.protobuf import message as _message
from collections.abc import Iterable as _Iterable, Mapping as _Mapping
from typing import ClassVar as _ClassVar, Optional as _Optional, Union as _Union

DESCRIPTOR: _descriptor.FileDescriptor

class OpenOrderPriority(int, metaclass=_enum_type_wrapper.EnumTypeWrapper):
    __slots__ = ()
    PRIORITY_UNSPECIFIED: _ClassVar[OpenOrderPriority]
    CANCEL_ORDERS_FIRST: _ClassVar[OpenOrderPriority]
    KEEP_QUOTES: _ClassVar[OpenOrderPriority]
PRIORITY_UNSPECIFIED: OpenOrderPriority
CANCEL_ORDERS_FIRST: OpenOrderPriority
KEEP_QUOTES: OpenOrderPriority

class LendingSettings(_message.Message):
    __slots__ = ("margin_enabled", "max_borrow_apr_percent", "open_order_priority", "asset_ranking")
    MARGIN_ENABLED_FIELD_NUMBER: _ClassVar[int]
    MAX_BORROW_APR_PERCENT_FIELD_NUMBER: _ClassVar[int]
    OPEN_ORDER_PRIORITY_FIELD_NUMBER: _ClassVar[int]
    ASSET_RANKING_FIELD_NUMBER: _ClassVar[int]
    margin_enabled: bool
    max_borrow_apr_percent: str
    open_order_priority: OpenOrderPriority
    asset_ranking: _containers.RepeatedScalarFieldContainer[int]
    def __init__(self, margin_enabled: _Optional[bool] = ..., max_borrow_apr_percent: _Optional[str] = ..., open_order_priority: _Optional[_Union[OpenOrderPriority, str]] = ..., asset_ranking: _Optional[_Iterable[int]] = ...) -> None: ...

class StoredLendingSettings(_message.Message):
    __slots__ = ("settings", "revision")
    SETTINGS_FIELD_NUMBER: _ClassVar[int]
    REVISION_FIELD_NUMBER: _ClassVar[int]
    settings: LendingSettings
    revision: int
    def __init__(self, settings: _Optional[_Union[LendingSettings, _Mapping]] = ..., revision: _Optional[int] = ...) -> None: ...

class AutoLend(_message.Message):
    __slots__ = ("enabled", "floor_e18")
    ENABLED_FIELD_NUMBER: _ClassVar[int]
    FLOOR_E18_FIELD_NUMBER: _ClassVar[int]
    enabled: bool
    floor_e18: _u128_pb2.U128
    def __init__(self, enabled: _Optional[bool] = ..., floor_e18: _Optional[_Union[_u128_pb2.U128, _Mapping]] = ...) -> None: ...

class StoredAutoLend(_message.Message):
    __slots__ = ("auto_lend", "revision")
    AUTO_LEND_FIELD_NUMBER: _ClassVar[int]
    REVISION_FIELD_NUMBER: _ClassVar[int]
    auto_lend: AutoLend
    revision: int
    def __init__(self, auto_lend: _Optional[_Union[AutoLend, _Mapping]] = ..., revision: _Optional[int] = ...) -> None: ...

class AutoLendSetting(_message.Message):
    __slots__ = ("asset_id", "pool_kind", "stored", "applied", "pending_fields")
    ASSET_ID_FIELD_NUMBER: _ClassVar[int]
    POOL_KIND_FIELD_NUMBER: _ClassVar[int]
    STORED_FIELD_NUMBER: _ClassVar[int]
    APPLIED_FIELD_NUMBER: _ClassVar[int]
    PENDING_FIELDS_FIELD_NUMBER: _ClassVar[int]
    asset_id: int
    pool_kind: _lending_pb2.PoolKind
    stored: StoredAutoLend
    applied: AutoLend
    pending_fields: _containers.RepeatedScalarFieldContainer[str]
    def __init__(self, asset_id: _Optional[int] = ..., pool_kind: _Optional[_Union[_lending_pb2.PoolKind, str]] = ..., stored: _Optional[_Union[StoredAutoLend, _Mapping]] = ..., applied: _Optional[_Union[AutoLend, _Mapping]] = ..., pending_fields: _Optional[_Iterable[str]] = ...) -> None: ...

class GetLendingSettingsRequest(_message.Message):
    __slots__ = ("subaccount_id",)
    SUBACCOUNT_ID_FIELD_NUMBER: _ClassVar[int]
    subaccount_id: int
    def __init__(self, subaccount_id: _Optional[int] = ...) -> None: ...

class GetLendingSettingsResponse(_message.Message):
    __slots__ = ("stored", "applied", "pending_fields", "auto_lend")
    STORED_FIELD_NUMBER: _ClassVar[int]
    APPLIED_FIELD_NUMBER: _ClassVar[int]
    PENDING_FIELDS_FIELD_NUMBER: _ClassVar[int]
    AUTO_LEND_FIELD_NUMBER: _ClassVar[int]
    stored: StoredLendingSettings
    applied: LendingSettings
    pending_fields: _containers.RepeatedScalarFieldContainer[str]
    auto_lend: _containers.RepeatedCompositeFieldContainer[AutoLendSetting]
    def __init__(self, stored: _Optional[_Union[StoredLendingSettings, _Mapping]] = ..., applied: _Optional[_Union[LendingSettings, _Mapping]] = ..., pending_fields: _Optional[_Iterable[str]] = ..., auto_lend: _Optional[_Iterable[_Union[AutoLendSetting, _Mapping]]] = ...) -> None: ...

class UpdateLendingSettingsRequest(_message.Message):
    __slots__ = ("subaccount_id", "settings", "update_mask", "expected_revision")
    SUBACCOUNT_ID_FIELD_NUMBER: _ClassVar[int]
    SETTINGS_FIELD_NUMBER: _ClassVar[int]
    UPDATE_MASK_FIELD_NUMBER: _ClassVar[int]
    EXPECTED_REVISION_FIELD_NUMBER: _ClassVar[int]
    subaccount_id: int
    settings: LendingSettings
    update_mask: _field_mask_pb2.FieldMask
    expected_revision: int
    def __init__(self, subaccount_id: _Optional[int] = ..., settings: _Optional[_Union[LendingSettings, _Mapping]] = ..., update_mask: _Optional[_Union[_field_mask_pb2.FieldMask, _Mapping]] = ..., expected_revision: _Optional[int] = ...) -> None: ...

class UpdateLendingSettingsResponse(_message.Message):
    __slots__ = ("stored",)
    STORED_FIELD_NUMBER: _ClassVar[int]
    stored: StoredLendingSettings
    def __init__(self, stored: _Optional[_Union[StoredLendingSettings, _Mapping]] = ...) -> None: ...

class SetAutoLendRequest(_message.Message):
    __slots__ = ("subaccount_id", "asset_id", "pool_kind", "enabled", "floor_e18", "expected_revision")
    SUBACCOUNT_ID_FIELD_NUMBER: _ClassVar[int]
    ASSET_ID_FIELD_NUMBER: _ClassVar[int]
    POOL_KIND_FIELD_NUMBER: _ClassVar[int]
    ENABLED_FIELD_NUMBER: _ClassVar[int]
    FLOOR_E18_FIELD_NUMBER: _ClassVar[int]
    EXPECTED_REVISION_FIELD_NUMBER: _ClassVar[int]
    subaccount_id: int
    asset_id: int
    pool_kind: _lending_pb2.PoolKind
    enabled: bool
    floor_e18: _u128_pb2.U128
    expected_revision: int
    def __init__(self, subaccount_id: _Optional[int] = ..., asset_id: _Optional[int] = ..., pool_kind: _Optional[_Union[_lending_pb2.PoolKind, str]] = ..., enabled: _Optional[bool] = ..., floor_e18: _Optional[_Union[_u128_pb2.U128, _Mapping]] = ..., expected_revision: _Optional[int] = ...) -> None: ...

class SetAutoLendResponse(_message.Message):
    __slots__ = ("asset_id", "pool_kind", "stored")
    ASSET_ID_FIELD_NUMBER: _ClassVar[int]
    POOL_KIND_FIELD_NUMBER: _ClassVar[int]
    STORED_FIELD_NUMBER: _ClassVar[int]
    asset_id: int
    pool_kind: _lending_pb2.PoolKind
    stored: StoredAutoLend
    def __init__(self, asset_id: _Optional[int] = ..., pool_kind: _Optional[_Union[_lending_pb2.PoolKind, str]] = ..., stored: _Optional[_Union[StoredAutoLend, _Mapping]] = ...) -> None: ...
