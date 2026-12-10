from google.protobuf import descriptor_pb2 as _descriptor_pb2
from google.protobuf.internal import enum_type_wrapper as _enum_type_wrapper
from google.protobuf import descriptor as _descriptor
from typing import ClassVar as _ClassVar

DESCRIPTOR: _descriptor.FileDescriptor

class MFARequirement(int, metaclass=_enum_type_wrapper.EnumTypeWrapper):
    __slots__ = ()
    MFA_UNSPECIFIED: _ClassVar[MFARequirement]
    MFA_RECENT: _ClassVar[MFARequirement]
    MFA_FRESH_STEP_UP: _ClassVar[MFARequirement]
    MFA_CONDITIONAL: _ClassVar[MFARequirement]

class AuthenticationMethod(int, metaclass=_enum_type_wrapper.EnumTypeWrapper):
    __slots__ = ()
    AUTH_UNSPECIFIED: _ClassVar[AuthenticationMethod]
    SESSION_TOKEN: _ClassVar[AuthenticationMethod]
    API_KEY: _ClassVar[AuthenticationMethod]
    BROKER_API_KEY: _ClassVar[AuthenticationMethod]
    ADMIN_API_KEY: _ClassVar[AuthenticationMethod]

class IdKind(int, metaclass=_enum_type_wrapper.EnumTypeWrapper):
    __slots__ = ()
    ID_KIND_UNSPECIFIED: _ClassVar[IdKind]
    ID_KIND_ACCOUNT: _ClassVar[IdKind]
    ID_KIND_ORDER: _ClassVar[IdKind]
    ID_KIND_TRIGGER: _ClassVar[IdKind]
    ID_KIND_ORDER_LIST: _ClassVar[IdKind]
    ID_KIND_BATCH_REQUEST: _ClassVar[IdKind]
    ID_KIND_TRANSFER: _ClassVar[IdKind]
    ID_KIND_DUST_CONVERSION: _ClassVar[IdKind]
    ID_KIND_POLICY: _ClassVar[IdKind]
    ID_KIND_INVITE: _ClassVar[IdKind]
    ID_KIND_ADDRESS_BOOK_ENTRY: _ClassVar[IdKind]
    ID_KIND_ADDRESS_BOOK_TAG: _ClassVar[IdKind]
    ID_KIND_COUNTERPARTY: _ClassVar[IdKind]
    ID_KIND_WHITELIST_ENTRY: _ClassVar[IdKind]
    ID_KIND_QUICK_SWAP: _ClassVar[IdKind]
    ID_KIND_SWAP: _ClassVar[IdKind]
    ID_KIND_REFERRAL_PARTNER: _ClassVar[IdKind]
    ID_KIND_AUTO_WITHDRAW_RUN: _ClassVar[IdKind]
    ID_KIND_FEE_CREDIT: _ClassVar[IdKind]
    ID_KIND_ALLOWLIST_CHANGE: _ClassVar[IdKind]
    ID_KIND_PRICE_ALERT: _ClassVar[IdKind]
    ID_KIND_NOTIFICATION: _ClassVar[IdKind]
    ID_KIND_STATUS_EVENT: _ClassVar[IdKind]
    ID_KIND_CHANGELOG_CHANGE: _ClassVar[IdKind]
    ID_KIND_STATEMENT_EXPORT: _ClassVar[IdKind]
    ID_KIND_CONNECTED_APP: _ClassVar[IdKind]
    ID_KIND_STRATEGY: _ClassVar[IdKind]
    ID_KIND_PROPOSAL: _ClassVar[IdKind]
    ID_KIND_BACKTEST: _ClassVar[IdKind]
    ID_KIND_BOT: _ClassVar[IdKind]
    ID_KIND_LISTING: _ClassVar[IdKind]
    ID_KIND_FUNDS_RETURN: _ClassVar[IdKind]
    ID_KIND_CONVERSATION: _ClassVar[IdKind]
    ID_KIND_MESSAGE: _ClassVar[IdKind]
    ID_KIND_ASSISTANT_RUN: _ClassVar[IdKind]
    ID_KIND_APPROVAL: _ClassVar[IdKind]
    ID_KIND_MEMORY: _ClassVar[IdKind]
    ID_KIND_IMAGE: _ClassVar[IdKind]
    ID_KIND_SETUP: _ClassVar[IdKind]
    ID_KIND_FLOW: _ClassVar[IdKind]
    ID_KIND_API_KEY: _ClassVar[IdKind]
    ID_KIND_DUST_QUOTE: _ClassVar[IdKind]
    ID_KIND_WITHDRAW_BATCH: _ClassVar[IdKind]
    ID_KIND_DAILY_CLAIM: _ClassVar[IdKind]
    ID_KIND_FUNDING_CHANGE: _ClassVar[IdKind]
    ID_KIND_AUTO_WITHDRAW_RULE: _ClassVar[IdKind]
    ID_KIND_LIQUIDATION_RECEIPT: _ClassVar[IdKind]
    ID_KIND_LENDING_LOSS: _ClassVar[IdKind]
    ID_KIND_FUND_LOT: _ClassVar[IdKind]
MFA_UNSPECIFIED: MFARequirement
MFA_RECENT: MFARequirement
MFA_FRESH_STEP_UP: MFARequirement
MFA_CONDITIONAL: MFARequirement
AUTH_UNSPECIFIED: AuthenticationMethod
SESSION_TOKEN: AuthenticationMethod
API_KEY: AuthenticationMethod
BROKER_API_KEY: AuthenticationMethod
ADMIN_API_KEY: AuthenticationMethod
ID_KIND_UNSPECIFIED: IdKind
ID_KIND_ACCOUNT: IdKind
ID_KIND_ORDER: IdKind
ID_KIND_TRIGGER: IdKind
ID_KIND_ORDER_LIST: IdKind
ID_KIND_BATCH_REQUEST: IdKind
ID_KIND_TRANSFER: IdKind
ID_KIND_DUST_CONVERSION: IdKind
ID_KIND_POLICY: IdKind
ID_KIND_INVITE: IdKind
ID_KIND_ADDRESS_BOOK_ENTRY: IdKind
ID_KIND_ADDRESS_BOOK_TAG: IdKind
ID_KIND_COUNTERPARTY: IdKind
ID_KIND_WHITELIST_ENTRY: IdKind
ID_KIND_QUICK_SWAP: IdKind
ID_KIND_SWAP: IdKind
ID_KIND_REFERRAL_PARTNER: IdKind
ID_KIND_AUTO_WITHDRAW_RUN: IdKind
ID_KIND_FEE_CREDIT: IdKind
ID_KIND_ALLOWLIST_CHANGE: IdKind
ID_KIND_PRICE_ALERT: IdKind
ID_KIND_NOTIFICATION: IdKind
ID_KIND_STATUS_EVENT: IdKind
ID_KIND_CHANGELOG_CHANGE: IdKind
ID_KIND_STATEMENT_EXPORT: IdKind
ID_KIND_CONNECTED_APP: IdKind
ID_KIND_STRATEGY: IdKind
ID_KIND_PROPOSAL: IdKind
ID_KIND_BACKTEST: IdKind
ID_KIND_BOT: IdKind
ID_KIND_LISTING: IdKind
ID_KIND_FUNDS_RETURN: IdKind
ID_KIND_CONVERSATION: IdKind
ID_KIND_MESSAGE: IdKind
ID_KIND_ASSISTANT_RUN: IdKind
ID_KIND_APPROVAL: IdKind
ID_KIND_MEMORY: IdKind
ID_KIND_IMAGE: IdKind
ID_KIND_SETUP: IdKind
ID_KIND_FLOW: IdKind
ID_KIND_API_KEY: IdKind
ID_KIND_DUST_QUOTE: IdKind
ID_KIND_WITHDRAW_BATCH: IdKind
ID_KIND_DAILY_CLAIM: IdKind
ID_KIND_FUNDING_CHANGE: IdKind
ID_KIND_AUTO_WITHDRAW_RULE: IdKind
ID_KIND_LIQUIDATION_RECEIPT: IdKind
ID_KIND_LENDING_LOSS: IdKind
ID_KIND_FUND_LOT: IdKind
PUBLIC_FIELD_NUMBER: _ClassVar[int]
public: _descriptor.FieldDescriptor
HIDDEN_FIELD_NUMBER: _ClassVar[int]
hidden: _descriptor.FieldDescriptor
MFA_REQUIREMENT_FIELD_NUMBER: _ClassVar[int]
mfa_requirement: _descriptor.FieldDescriptor
AUTHENTICATION_METHODS_FIELD_NUMBER: _ClassVar[int]
authentication_methods: _descriptor.FieldDescriptor
ERROR_CODES_FIELD_NUMBER: _ClassVar[int]
error_codes: _descriptor.FieldDescriptor
DOCS_GROUP_FIELD_NUMBER: _ClassVar[int]
docs_group: _descriptor.FieldDescriptor
ID_PREFIX_FIELD_NUMBER: _ClassVar[int]
id_prefix: _descriptor.FieldDescriptor
ID_KIND_FIELD_NUMBER: _ClassVar[int]
id_kind: _descriptor.FieldDescriptor
