import datetime

from polyester.gen.alerts.v1 import price_alerts_pb2 as _price_alerts_pb2
from polyester.gen.buf.validate import validate_pb2 as _validate_pb2
from polyester.gen.chain.deposit.v1 import deposit_pb2 as _deposit_pb2
from google.protobuf import field_mask_pb2 as _field_mask_pb2
from google.protobuf import struct_pb2 as _struct_pb2
from google.protobuf import timestamp_pb2 as _timestamp_pb2
from polyester.gen.ledger.read.v1 import ledger_read_pb2 as _ledger_read_pb2
from polyester.gen.marketdata.v1 import marketdata_pb2 as _marketdata_pb2
from polyester.gen.orders.v1 import orders_pb2 as _orders_pb2
from polyester.gen.orders.v1 import orders_read_pb2 as _orders_read_pb2
from polyester.gen.polyester.api import options_pb2 as _options_pb2
from polyester.gen.triggers.v1 import triggers_pb2 as _triggers_pb2
from google.protobuf.internal import containers as _containers
from google.protobuf.internal import enum_type_wrapper as _enum_type_wrapper
from google.protobuf import descriptor as _descriptor
from google.protobuf import message as _message
from collections.abc import Iterable as _Iterable, Mapping as _Mapping
from typing import ClassVar as _ClassVar, Optional as _Optional, Union as _Union

DESCRIPTOR: _descriptor.FileDescriptor

class ErrorCode(int, metaclass=_enum_type_wrapper.EnumTypeWrapper):
    __slots__ = ()
    ERROR_UNSPECIFIED: _ClassVar[ErrorCode]
    CONVERSATION_NOT_FOUND: _ClassVar[ErrorCode]
    RUN_NOT_FOUND: _ClassVar[ErrorCode]
    APPROVAL_NOT_FOUND: _ClassVar[ErrorCode]
    MEMORY_NOT_FOUND: _ClassVar[ErrorCode]
    RUN_ACTIVE: _ClassVar[ErrorCode]
    IDEMPOTENCY_CONFLICT: _ClassVar[ErrorCode]
    APPROVAL_ALREADY_DECIDED: _ClassVar[ErrorCode]
    APPROVAL_EXPIRED: _ClassVar[ErrorCode]
    USAGE_LIMIT_REACHED: _ClassVar[ErrorCode]
    SERVICE_UNAVAILABLE: _ClassVar[ErrorCode]
    KEY_SETUP_NOT_FOUND: _ClassVar[ErrorCode]
    KEY_SETUP_NOT_REGISTERED: _ClassVar[ErrorCode]
    CONVERSATION_ADVANCED: _ClassVar[ErrorCode]
    MODEL_KEY_REJECTED: _ClassVar[ErrorCode]
    MODEL_KEY_NO_QUOTA: _ClassVar[ErrorCode]
    MODEL_KEY_MODEL_UNAVAILABLE: _ClassVar[ErrorCode]
    IMAGE_TOO_LARGE: _ClassVar[ErrorCode]
    IMAGE_TYPE_UNSUPPORTED: _ClassVar[ErrorCode]
    TOO_MANY_IMAGES: _ClassVar[ErrorCode]
    IMAGE_NOT_FOUND: _ClassVar[ErrorCode]
    CONVERSATION_SUBJECT_MISMATCH: _ClassVar[ErrorCode]
    APPROVAL_RUN_ENDED: _ClassVar[ErrorCode]
    UI_TOOL_CALL_NOT_FOUND: _ClassVar[ErrorCode]
    UI_TOOL_ALREADY_RESOLVED: _ClassVar[ErrorCode]
    UI_TOOL_SESSION_MISMATCH: _ClassVar[ErrorCode]
    UI_TOOL_RESULT_TOO_LARGE: _ClassVar[ErrorCode]
    PAGE_TOKEN_INVALID: _ClassVar[ErrorCode]
    TELEGRAM_APPROVAL_LIMITS_REVISION_CONFLICT: _ClassVar[ErrorCode]
    MODEL_KEY_RATE_LIMITED: _ClassVar[ErrorCode]
    MODEL_KEY_CHECK_REFUSED: _ClassVar[ErrorCode]
    MODEL_KEY_SAVE_UNCONFIRMED: _ClassVar[ErrorCode]

class MessageRole(int, metaclass=_enum_type_wrapper.EnumTypeWrapper):
    __slots__ = ()
    ROLE_UNSPECIFIED: _ClassVar[MessageRole]
    USER: _ClassVar[MessageRole]
    ASSISTANT: _ClassVar[MessageRole]

class FailureCategory(int, metaclass=_enum_type_wrapper.EnumTypeWrapper):
    __slots__ = ()
    FAILURE_UNSPECIFIED: _ClassVar[FailureCategory]
    CANCELLED: _ClassVar[FailureCategory]
    BUDGET_EXCEEDED: _ClassVar[FailureCategory]
    PERMISSION_DENIED: _ClassVar[FailureCategory]
    MODEL_UNAVAILABLE: _ClassVar[FailureCategory]
    UNEXPECTED_ERROR: _ClassVar[FailureCategory]
    MODEL_KEY_REFUSED: _ClassVar[FailureCategory]
    DAILY_LIMIT_REACHED: _ClassVar[FailureCategory]
    ASSISTANT_PAUSED: _ClassVar[FailureCategory]

class ApprovalDecision(int, metaclass=_enum_type_wrapper.EnumTypeWrapper):
    __slots__ = ()
    DECISION_UNSPECIFIED: _ClassVar[ApprovalDecision]
    APPROVE: _ClassVar[ApprovalDecision]
    REJECT: _ClassVar[ApprovalDecision]

class ApprovalStatus(int, metaclass=_enum_type_wrapper.EnumTypeWrapper):
    __slots__ = ()
    APPROVAL_UNSPECIFIED: _ClassVar[ApprovalStatus]
    PENDING: _ClassVar[ApprovalStatus]
    APPROVED: _ClassVar[ApprovalStatus]
    REJECTED: _ClassVar[ApprovalStatus]
    EXPIRED: _ClassVar[ApprovalStatus]
    APPROVAL_CANCELLED: _ClassVar[ApprovalStatus]

class MemoryKind(int, metaclass=_enum_type_wrapper.EnumTypeWrapper):
    __slots__ = ()
    KIND_UNSPECIFIED: _ClassVar[MemoryKind]
    FACT: _ClassVar[MemoryKind]
    PLANNING_FIGURE: _ClassVar[MemoryKind]
    PROFILE: _ClassVar[MemoryKind]

class AssistantKeyState(int, metaclass=_enum_type_wrapper.EnumTypeWrapper):
    __slots__ = ()
    KEY_STATE_UNSPECIFIED: _ClassVar[AssistantKeyState]
    ACTIVE: _ClassVar[AssistantKeyState]
    DISABLED: _ClassVar[AssistantKeyState]

class AccountSelection(int, metaclass=_enum_type_wrapper.EnumTypeWrapper):
    __slots__ = ()
    ACCOUNT_SELECTION_UNSPECIFIED: _ClassVar[AccountSelection]
    ACCOUNT_SELECTION_NONE: _ClassVar[AccountSelection]

class AssistantKeyView(int, metaclass=_enum_type_wrapper.EnumTypeWrapper):
    __slots__ = ()
    ASSISTANT_KEY_VIEW_UNSPECIFIED: _ClassVar[AssistantKeyView]
    ASSISTANT_KEY_VIEW_FULL: _ClassVar[AssistantKeyView]

class ModelKeyCheck(int, metaclass=_enum_type_wrapper.EnumTypeWrapper):
    __slots__ = ()
    KEY_CHECK_UNSPECIFIED: _ClassVar[ModelKeyCheck]
    KEY_VALID: _ClassVar[ModelKeyCheck]
    KEY_REJECTED: _ClassVar[ModelKeyCheck]
    KEY_NO_QUOTA: _ClassVar[ModelKeyCheck]
    KEY_MODEL_UNAVAILABLE: _ClassVar[ModelKeyCheck]

class FundingMode(int, metaclass=_enum_type_wrapper.EnumTypeWrapper):
    __slots__ = ()
    FUNDING_UNSPECIFIED: _ClassVar[FundingMode]
    CREDITS: _ClassVar[FundingMode]
    OWN_KEY: _ClassVar[FundingMode]
    SPONSORED: _ClassVar[FundingMode]

class BalanceSide(int, metaclass=_enum_type_wrapper.EnumTypeWrapper):
    __slots__ = ()
    SIDE_UNSPECIFIED: _ClassVar[BalanceSide]
    FUNDING: _ClassVar[BalanceSide]
    TRADING: _ClassVar[BalanceSide]

class DisplaySetting(int, metaclass=_enum_type_wrapper.EnumTypeWrapper):
    __slots__ = ()
    SETTING_UNSPECIFIED: _ClassVar[DisplaySetting]
    APPEARANCE: _ClassVar[DisplaySetting]
    LANGUAGE: _ClassVar[DisplaySetting]
    CURRENCY: _ClassVar[DisplaySetting]
    DATE_FORMAT: _ClassVar[DisplaySetting]
    TIME_FORMAT: _ClassVar[DisplaySetting]
    NUMBER_FORMAT: _ClassVar[DisplaySetting]
    WEEK_START: _ClassVar[DisplaySetting]
    SOUNDS: _ClassVar[DisplaySetting]

class ReferencePriceSource(int, metaclass=_enum_type_wrapper.EnumTypeWrapper):
    __slots__ = ()
    PRICE_SOURCE_UNSPECIFIED: _ClassVar[ReferencePriceSource]
    BEST_BID: _ClassVar[ReferencePriceSource]
    BEST_ASK: _ClassVar[ReferencePriceSource]
    LAST_PRICE: _ClassVar[ReferencePriceSource]
    INDEX_PRICE: _ClassVar[ReferencePriceSource]

class TriggerDirection(int, metaclass=_enum_type_wrapper.EnumTypeWrapper):
    __slots__ = ()
    DIRECTION_UNSPECIFIED: _ClassVar[TriggerDirection]
    AT_OR_ABOVE: _ClassVar[TriggerDirection]
    AT_OR_BELOW: _ClassVar[TriggerDirection]

class OrderPriceField(int, metaclass=_enum_type_wrapper.EnumTypeWrapper):
    __slots__ = ()
    PRICE_FIELD_UNSPECIFIED: _ClassVar[OrderPriceField]
    LIMIT_PRICE: _ClassVar[OrderPriceField]
    TRIGGER_PRICE: _ClassVar[OrderPriceField]
    ACTIVATION_PRICE: _ClassVar[OrderPriceField]
    LADDER_LOW_PRICE: _ClassVar[OrderPriceField]
    LADDER_HIGH_PRICE: _ClassVar[OrderPriceField]
    TAKE_PROFIT_TRIGGER_PRICE: _ClassVar[OrderPriceField]
    TAKE_PROFIT_LIMIT_PRICE: _ClassVar[OrderPriceField]
    STOP_LOSS_TRIGGER_PRICE: _ClassVar[OrderPriceField]
    STOP_LOSS_LIMIT_PRICE: _ClassVar[OrderPriceField]
    TRAILING_STOP_ACTIVATION_PRICE: _ClassVar[OrderPriceField]
    TRAILING_STOP_LIMIT_PRICE: _ClassVar[OrderPriceField]

class PriceOffsetDirection(int, metaclass=_enum_type_wrapper.EnumTypeWrapper):
    __slots__ = ()
    OFFSET_DIRECTION_UNSPECIFIED: _ClassVar[PriceOffsetDirection]
    ABOVE: _ClassVar[PriceOffsetDirection]
    BELOW: _ClassVar[PriceOffsetDirection]

class PriceRounding(int, metaclass=_enum_type_wrapper.EnumTypeWrapper):
    __slots__ = ()
    ROUNDING_UNSPECIFIED: _ClassVar[PriceRounding]
    DOWN: _ClassVar[PriceRounding]
    UP: _ClassVar[PriceRounding]

class UnfilledSlicePolicy(int, metaclass=_enum_type_wrapper.EnumTypeWrapper):
    __slots__ = ()
    UNFILLED_SLICE_UNSPECIFIED: _ClassVar[UnfilledSlicePolicy]
    CANCEL_BEFORE_NEXT: _ClassVar[UnfilledSlicePolicy]

class TriggerChangeAction(int, metaclass=_enum_type_wrapper.EnumTypeWrapper):
    __slots__ = ()
    TRIGGER_CHANGE_UNSPECIFIED: _ClassVar[TriggerChangeAction]
    MODIFY: _ClassVar[TriggerChangeAction]
    PAUSE: _ClassVar[TriggerChangeAction]
    RESUME: _ClassVar[TriggerChangeAction]

class UiTool(int, metaclass=_enum_type_wrapper.EnumTypeWrapper):
    __slots__ = ()
    UI_TOOL_UNSPECIFIED: _ClassVar[UiTool]
    UI_SNAPSHOT: _ClassVar[UiTool]
    UI_QUERY: _ClassVar[UiTool]
    UI_OPEN_DESTINATION: _ClassVar[UiTool]
    UI_ACT: _ClassVar[UiTool]

class UiToolStatus(int, metaclass=_enum_type_wrapper.EnumTypeWrapper):
    __slots__ = ()
    UI_TOOL_STATUS_UNSPECIFIED: _ClassVar[UiToolStatus]
    TOOL_DONE: _ClassVar[UiToolStatus]
    TOOL_FAILED: _ClassVar[UiToolStatus]
    TOOL_DECLINED: _ClassVar[UiToolStatus]
    TOOL_INTERRUPTED: _ClassVar[UiToolStatus]
    TOOL_TIMED_OUT: _ClassVar[UiToolStatus]
    TOOL_CANCELLED: _ClassVar[UiToolStatus]
ERROR_UNSPECIFIED: ErrorCode
CONVERSATION_NOT_FOUND: ErrorCode
RUN_NOT_FOUND: ErrorCode
APPROVAL_NOT_FOUND: ErrorCode
MEMORY_NOT_FOUND: ErrorCode
RUN_ACTIVE: ErrorCode
IDEMPOTENCY_CONFLICT: ErrorCode
APPROVAL_ALREADY_DECIDED: ErrorCode
APPROVAL_EXPIRED: ErrorCode
USAGE_LIMIT_REACHED: ErrorCode
SERVICE_UNAVAILABLE: ErrorCode
KEY_SETUP_NOT_FOUND: ErrorCode
KEY_SETUP_NOT_REGISTERED: ErrorCode
CONVERSATION_ADVANCED: ErrorCode
MODEL_KEY_REJECTED: ErrorCode
MODEL_KEY_NO_QUOTA: ErrorCode
MODEL_KEY_MODEL_UNAVAILABLE: ErrorCode
IMAGE_TOO_LARGE: ErrorCode
IMAGE_TYPE_UNSUPPORTED: ErrorCode
TOO_MANY_IMAGES: ErrorCode
IMAGE_NOT_FOUND: ErrorCode
CONVERSATION_SUBJECT_MISMATCH: ErrorCode
APPROVAL_RUN_ENDED: ErrorCode
UI_TOOL_CALL_NOT_FOUND: ErrorCode
UI_TOOL_ALREADY_RESOLVED: ErrorCode
UI_TOOL_SESSION_MISMATCH: ErrorCode
UI_TOOL_RESULT_TOO_LARGE: ErrorCode
PAGE_TOKEN_INVALID: ErrorCode
TELEGRAM_APPROVAL_LIMITS_REVISION_CONFLICT: ErrorCode
MODEL_KEY_RATE_LIMITED: ErrorCode
MODEL_KEY_CHECK_REFUSED: ErrorCode
MODEL_KEY_SAVE_UNCONFIRMED: ErrorCode
ROLE_UNSPECIFIED: MessageRole
USER: MessageRole
ASSISTANT: MessageRole
FAILURE_UNSPECIFIED: FailureCategory
CANCELLED: FailureCategory
BUDGET_EXCEEDED: FailureCategory
PERMISSION_DENIED: FailureCategory
MODEL_UNAVAILABLE: FailureCategory
UNEXPECTED_ERROR: FailureCategory
MODEL_KEY_REFUSED: FailureCategory
DAILY_LIMIT_REACHED: FailureCategory
ASSISTANT_PAUSED: FailureCategory
DECISION_UNSPECIFIED: ApprovalDecision
APPROVE: ApprovalDecision
REJECT: ApprovalDecision
APPROVAL_UNSPECIFIED: ApprovalStatus
PENDING: ApprovalStatus
APPROVED: ApprovalStatus
REJECTED: ApprovalStatus
EXPIRED: ApprovalStatus
APPROVAL_CANCELLED: ApprovalStatus
KIND_UNSPECIFIED: MemoryKind
FACT: MemoryKind
PLANNING_FIGURE: MemoryKind
PROFILE: MemoryKind
KEY_STATE_UNSPECIFIED: AssistantKeyState
ACTIVE: AssistantKeyState
DISABLED: AssistantKeyState
ACCOUNT_SELECTION_UNSPECIFIED: AccountSelection
ACCOUNT_SELECTION_NONE: AccountSelection
ASSISTANT_KEY_VIEW_UNSPECIFIED: AssistantKeyView
ASSISTANT_KEY_VIEW_FULL: AssistantKeyView
KEY_CHECK_UNSPECIFIED: ModelKeyCheck
KEY_VALID: ModelKeyCheck
KEY_REJECTED: ModelKeyCheck
KEY_NO_QUOTA: ModelKeyCheck
KEY_MODEL_UNAVAILABLE: ModelKeyCheck
FUNDING_UNSPECIFIED: FundingMode
CREDITS: FundingMode
OWN_KEY: FundingMode
SPONSORED: FundingMode
SIDE_UNSPECIFIED: BalanceSide
FUNDING: BalanceSide
TRADING: BalanceSide
SETTING_UNSPECIFIED: DisplaySetting
APPEARANCE: DisplaySetting
LANGUAGE: DisplaySetting
CURRENCY: DisplaySetting
DATE_FORMAT: DisplaySetting
TIME_FORMAT: DisplaySetting
NUMBER_FORMAT: DisplaySetting
WEEK_START: DisplaySetting
SOUNDS: DisplaySetting
PRICE_SOURCE_UNSPECIFIED: ReferencePriceSource
BEST_BID: ReferencePriceSource
BEST_ASK: ReferencePriceSource
LAST_PRICE: ReferencePriceSource
INDEX_PRICE: ReferencePriceSource
DIRECTION_UNSPECIFIED: TriggerDirection
AT_OR_ABOVE: TriggerDirection
AT_OR_BELOW: TriggerDirection
PRICE_FIELD_UNSPECIFIED: OrderPriceField
LIMIT_PRICE: OrderPriceField
TRIGGER_PRICE: OrderPriceField
ACTIVATION_PRICE: OrderPriceField
LADDER_LOW_PRICE: OrderPriceField
LADDER_HIGH_PRICE: OrderPriceField
TAKE_PROFIT_TRIGGER_PRICE: OrderPriceField
TAKE_PROFIT_LIMIT_PRICE: OrderPriceField
STOP_LOSS_TRIGGER_PRICE: OrderPriceField
STOP_LOSS_LIMIT_PRICE: OrderPriceField
TRAILING_STOP_ACTIVATION_PRICE: OrderPriceField
TRAILING_STOP_LIMIT_PRICE: OrderPriceField
OFFSET_DIRECTION_UNSPECIFIED: PriceOffsetDirection
ABOVE: PriceOffsetDirection
BELOW: PriceOffsetDirection
ROUNDING_UNSPECIFIED: PriceRounding
DOWN: PriceRounding
UP: PriceRounding
UNFILLED_SLICE_UNSPECIFIED: UnfilledSlicePolicy
CANCEL_BEFORE_NEXT: UnfilledSlicePolicy
TRIGGER_CHANGE_UNSPECIFIED: TriggerChangeAction
MODIFY: TriggerChangeAction
PAUSE: TriggerChangeAction
RESUME: TriggerChangeAction
UI_TOOL_UNSPECIFIED: UiTool
UI_SNAPSHOT: UiTool
UI_QUERY: UiTool
UI_OPEN_DESTINATION: UiTool
UI_ACT: UiTool
UI_TOOL_STATUS_UNSPECIFIED: UiToolStatus
TOOL_DONE: UiToolStatus
TOOL_FAILED: UiToolStatus
TOOL_DECLINED: UiToolStatus
TOOL_INTERRUPTED: UiToolStatus
TOOL_TIMED_OUT: UiToolStatus
TOOL_CANCELLED: UiToolStatus

class ErrorDetail(_message.Message):
    __slots__ = ("code", "pending_approval_id", "ui_tool_status")
    CODE_FIELD_NUMBER: _ClassVar[int]
    PENDING_APPROVAL_ID_FIELD_NUMBER: _ClassVar[int]
    UI_TOOL_STATUS_FIELD_NUMBER: _ClassVar[int]
    code: ErrorCode
    pending_approval_id: int
    ui_tool_status: UiToolStatus
    def __init__(self, code: _Optional[_Union[ErrorCode, str]] = ..., pending_approval_id: _Optional[int] = ..., ui_tool_status: _Optional[_Union[UiToolStatus, str]] = ...) -> None: ...

class Conversation(_message.Message):
    __slots__ = ("conversation_id", "title", "created_at", "updated_at", "subject", "last_account")
    CONVERSATION_ID_FIELD_NUMBER: _ClassVar[int]
    TITLE_FIELD_NUMBER: _ClassVar[int]
    CREATED_AT_FIELD_NUMBER: _ClassVar[int]
    UPDATED_AT_FIELD_NUMBER: _ClassVar[int]
    SUBJECT_FIELD_NUMBER: _ClassVar[int]
    LAST_ACCOUNT_FIELD_NUMBER: _ClassVar[int]
    conversation_id: int
    title: str
    created_at: _timestamp_pb2.Timestamp
    updated_at: _timestamp_pb2.Timestamp
    subject: Subject
    last_account: ConversationAccount
    def __init__(self, conversation_id: _Optional[int] = ..., title: _Optional[str] = ..., created_at: _Optional[_Union[datetime.datetime, _timestamp_pb2.Timestamp, _Mapping]] = ..., updated_at: _Optional[_Union[datetime.datetime, _timestamp_pb2.Timestamp, _Mapping]] = ..., subject: _Optional[_Union[Subject, _Mapping]] = ..., last_account: _Optional[_Union[ConversationAccount, _Mapping]] = ...) -> None: ...

class ConversationAccount(_message.Message):
    __slots__ = ("account_selection", "subaccount_id")
    ACCOUNT_SELECTION_FIELD_NUMBER: _ClassVar[int]
    SUBACCOUNT_ID_FIELD_NUMBER: _ClassVar[int]
    account_selection: AccountSelection
    subaccount_id: int
    def __init__(self, account_selection: _Optional[_Union[AccountSelection, str]] = ..., subaccount_id: _Optional[int] = ...) -> None: ...

class Message(_message.Message):
    __slots__ = ("message_id", "role", "text", "created_at", "run_id", "images", "choices")
    MESSAGE_ID_FIELD_NUMBER: _ClassVar[int]
    ROLE_FIELD_NUMBER: _ClassVar[int]
    TEXT_FIELD_NUMBER: _ClassVar[int]
    CREATED_AT_FIELD_NUMBER: _ClassVar[int]
    RUN_ID_FIELD_NUMBER: _ClassVar[int]
    IMAGES_FIELD_NUMBER: _ClassVar[int]
    CHOICES_FIELD_NUMBER: _ClassVar[int]
    message_id: int
    role: MessageRole
    text: str
    created_at: _timestamp_pb2.Timestamp
    run_id: int
    images: _containers.RepeatedCompositeFieldContainer[MessageImage]
    choices: ChoicesOffered
    def __init__(self, message_id: _Optional[int] = ..., role: _Optional[_Union[MessageRole, str]] = ..., text: _Optional[str] = ..., created_at: _Optional[_Union[datetime.datetime, _timestamp_pb2.Timestamp, _Mapping]] = ..., run_id: _Optional[int] = ..., images: _Optional[_Iterable[_Union[MessageImage, _Mapping]]] = ..., choices: _Optional[_Union[ChoicesOffered, _Mapping]] = ...) -> None: ...

class MessageImage(_message.Message):
    __slots__ = ("image_id", "mime_type", "width", "height", "size_bytes")
    IMAGE_ID_FIELD_NUMBER: _ClassVar[int]
    MIME_TYPE_FIELD_NUMBER: _ClassVar[int]
    WIDTH_FIELD_NUMBER: _ClassVar[int]
    HEIGHT_FIELD_NUMBER: _ClassVar[int]
    SIZE_BYTES_FIELD_NUMBER: _ClassVar[int]
    image_id: int
    mime_type: str
    width: int
    height: int
    size_bytes: int
    def __init__(self, image_id: _Optional[int] = ..., mime_type: _Optional[str] = ..., width: _Optional[int] = ..., height: _Optional[int] = ..., size_bytes: _Optional[int] = ...) -> None: ...

class ImageAttachment(_message.Message):
    __slots__ = ("data", "mime_type")
    DATA_FIELD_NUMBER: _ClassVar[int]
    MIME_TYPE_FIELD_NUMBER: _ClassVar[int]
    data: bytes
    mime_type: str
    def __init__(self, data: _Optional[bytes] = ..., mime_type: _Optional[str] = ...) -> None: ...

class Memory(_message.Message):
    __slots__ = ("memory_id", "text", "created_at", "conversation_id", "kind")
    MEMORY_ID_FIELD_NUMBER: _ClassVar[int]
    TEXT_FIELD_NUMBER: _ClassVar[int]
    CREATED_AT_FIELD_NUMBER: _ClassVar[int]
    CONVERSATION_ID_FIELD_NUMBER: _ClassVar[int]
    KIND_FIELD_NUMBER: _ClassVar[int]
    memory_id: int
    text: str
    created_at: _timestamp_pb2.Timestamp
    conversation_id: int
    kind: MemoryKind
    def __init__(self, memory_id: _Optional[int] = ..., text: _Optional[str] = ..., created_at: _Optional[_Union[datetime.datetime, _timestamp_pb2.Timestamp, _Mapping]] = ..., conversation_id: _Optional[int] = ..., kind: _Optional[_Union[MemoryKind, str]] = ...) -> None: ...

class Usage(_message.Message):
    __slots__ = ("input_tokens", "output_tokens", "cached_input_tokens")
    INPUT_TOKENS_FIELD_NUMBER: _ClassVar[int]
    OUTPUT_TOKENS_FIELD_NUMBER: _ClassVar[int]
    CACHED_INPUT_TOKENS_FIELD_NUMBER: _ClassVar[int]
    input_tokens: int
    output_tokens: int
    cached_input_tokens: int
    def __init__(self, input_tokens: _Optional[int] = ..., output_tokens: _Optional[int] = ..., cached_input_tokens: _Optional[int] = ...) -> None: ...

class OrdersTable(_message.Message):
    __slots__ = ("orders", "truncated", "account_id")
    ORDERS_FIELD_NUMBER: _ClassVar[int]
    TRUNCATED_FIELD_NUMBER: _ClassVar[int]
    ACCOUNT_ID_FIELD_NUMBER: _ClassVar[int]
    orders: _containers.RepeatedCompositeFieldContainer[_orders_read_pb2.Order]
    truncated: bool
    account_id: int
    def __init__(self, orders: _Optional[_Iterable[_Union[_orders_read_pb2.Order, _Mapping]]] = ..., truncated: _Optional[bool] = ..., account_id: _Optional[int] = ...) -> None: ...

class TriggersTable(_message.Message):
    __slots__ = ("triggers", "truncated", "account_id")
    TRIGGERS_FIELD_NUMBER: _ClassVar[int]
    TRUNCATED_FIELD_NUMBER: _ClassVar[int]
    ACCOUNT_ID_FIELD_NUMBER: _ClassVar[int]
    triggers: _containers.RepeatedCompositeFieldContainer[_triggers_pb2.Trigger]
    truncated: bool
    account_id: int
    def __init__(self, triggers: _Optional[_Iterable[_Union[_triggers_pb2.Trigger, _Mapping]]] = ..., truncated: _Optional[bool] = ..., account_id: _Optional[int] = ...) -> None: ...

class BalancesTable(_message.Message):
    __slots__ = ("balances", "account_id", "side", "total_value")
    BALANCES_FIELD_NUMBER: _ClassVar[int]
    ACCOUNT_ID_FIELD_NUMBER: _ClassVar[int]
    SIDE_FIELD_NUMBER: _ClassVar[int]
    TOTAL_VALUE_FIELD_NUMBER: _ClassVar[int]
    balances: _containers.RepeatedCompositeFieldContainer[_ledger_read_pb2.AssetBalance]
    account_id: int
    side: BalanceSide
    total_value: str
    def __init__(self, balances: _Optional[_Iterable[_Union[_ledger_read_pb2.AssetBalance, _Mapping]]] = ..., account_id: _Optional[int] = ..., side: _Optional[_Union[BalanceSide, str]] = ..., total_value: _Optional[str] = ...) -> None: ...

class PriceChart(_message.Message):
    __slots__ = ("symbol_id", "timeframe", "candles")
    SYMBOL_ID_FIELD_NUMBER: _ClassVar[int]
    TIMEFRAME_FIELD_NUMBER: _ClassVar[int]
    CANDLES_FIELD_NUMBER: _ClassVar[int]
    symbol_id: int
    timeframe: _marketdata_pb2.Timeframe
    candles: _containers.RepeatedCompositeFieldContainer[_marketdata_pb2.Candle]
    def __init__(self, symbol_id: _Optional[int] = ..., timeframe: _Optional[_Union[_marketdata_pb2.Timeframe, str]] = ..., candles: _Optional[_Iterable[_Union[_marketdata_pb2.Candle, _Mapping]]] = ...) -> None: ...

class MarkdownTableRow(_message.Message):
    __slots__ = ("cells",)
    CELLS_FIELD_NUMBER: _ClassVar[int]
    cells: _containers.RepeatedScalarFieldContainer[str]
    def __init__(self, cells: _Optional[_Iterable[str]] = ...) -> None: ...

class MarkdownTable(_message.Message):
    __slots__ = ("columns", "rows", "truncated")
    COLUMNS_FIELD_NUMBER: _ClassVar[int]
    ROWS_FIELD_NUMBER: _ClassVar[int]
    TRUNCATED_FIELD_NUMBER: _ClassVar[int]
    columns: _containers.RepeatedScalarFieldContainer[str]
    rows: _containers.RepeatedCompositeFieldContainer[MarkdownTableRow]
    truncated: bool
    def __init__(self, columns: _Optional[_Iterable[str]] = ..., rows: _Optional[_Iterable[_Union[MarkdownTableRow, _Mapping]]] = ..., truncated: _Optional[bool] = ...) -> None: ...

class DepositAddressCard(_message.Message):
    __slots__ = ("deposit_address", "asset_id", "account_id")
    DEPOSIT_ADDRESS_FIELD_NUMBER: _ClassVar[int]
    ASSET_ID_FIELD_NUMBER: _ClassVar[int]
    ACCOUNT_ID_FIELD_NUMBER: _ClassVar[int]
    deposit_address: _deposit_pb2.DepositAddress
    asset_id: int
    account_id: int
    def __init__(self, deposit_address: _Optional[_Union[_deposit_pb2.DepositAddress, _Mapping]] = ..., asset_id: _Optional[int] = ..., account_id: _Optional[int] = ...) -> None: ...

class BalanceHistoryChart(_message.Message):
    __slots__ = ("history", "account_id")
    HISTORY_FIELD_NUMBER: _ClassVar[int]
    ACCOUNT_ID_FIELD_NUMBER: _ClassVar[int]
    history: _ledger_read_pb2.GetBalanceHistoryResponse
    account_id: int
    def __init__(self, history: _Optional[_Union[_ledger_read_pb2.GetBalanceHistoryResponse, _Mapping]] = ..., account_id: _Optional[int] = ...) -> None: ...

class EquityHistoryChart(_message.Message):
    __slots__ = ("history", "account_id")
    HISTORY_FIELD_NUMBER: _ClassVar[int]
    ACCOUNT_ID_FIELD_NUMBER: _ClassVar[int]
    history: _ledger_read_pb2.GetEquityHistorySeriesResponse
    account_id: int
    def __init__(self, history: _Optional[_Union[_ledger_read_pb2.GetEquityHistorySeriesResponse, _Mapping]] = ..., account_id: _Optional[int] = ...) -> None: ...

class TransfersTable(_message.Message):
    __slots__ = ("transfers", "truncated", "account_id")
    TRANSFERS_FIELD_NUMBER: _ClassVar[int]
    TRUNCATED_FIELD_NUMBER: _ClassVar[int]
    ACCOUNT_ID_FIELD_NUMBER: _ClassVar[int]
    transfers: _containers.RepeatedCompositeFieldContainer[_ledger_read_pb2.TransferRow]
    truncated: bool
    account_id: int
    def __init__(self, transfers: _Optional[_Iterable[_Union[_ledger_read_pb2.TransferRow, _Mapping]]] = ..., truncated: _Optional[bool] = ..., account_id: _Optional[int] = ...) -> None: ...

class View(_message.Message):
    __slots__ = ("orders_table", "balances_table", "price_chart", "markdown_table", "price_alert", "triggers_table", "deposit_address", "balance_history_chart", "equity_history_chart", "transfers_table")
    ORDERS_TABLE_FIELD_NUMBER: _ClassVar[int]
    BALANCES_TABLE_FIELD_NUMBER: _ClassVar[int]
    PRICE_CHART_FIELD_NUMBER: _ClassVar[int]
    MARKDOWN_TABLE_FIELD_NUMBER: _ClassVar[int]
    PRICE_ALERT_FIELD_NUMBER: _ClassVar[int]
    TRIGGERS_TABLE_FIELD_NUMBER: _ClassVar[int]
    DEPOSIT_ADDRESS_FIELD_NUMBER: _ClassVar[int]
    BALANCE_HISTORY_CHART_FIELD_NUMBER: _ClassVar[int]
    EQUITY_HISTORY_CHART_FIELD_NUMBER: _ClassVar[int]
    TRANSFERS_TABLE_FIELD_NUMBER: _ClassVar[int]
    orders_table: OrdersTable
    balances_table: BalancesTable
    price_chart: PriceChart
    markdown_table: MarkdownTable
    price_alert: _price_alerts_pb2.PriceAlert
    triggers_table: TriggersTable
    deposit_address: DepositAddressCard
    balance_history_chart: BalanceHistoryChart
    equity_history_chart: EquityHistoryChart
    transfers_table: TransfersTable
    def __init__(self, orders_table: _Optional[_Union[OrdersTable, _Mapping]] = ..., balances_table: _Optional[_Union[BalancesTable, _Mapping]] = ..., price_chart: _Optional[_Union[PriceChart, _Mapping]] = ..., markdown_table: _Optional[_Union[MarkdownTable, _Mapping]] = ..., price_alert: _Optional[_Union[_price_alerts_pb2.PriceAlert, _Mapping]] = ..., triggers_table: _Optional[_Union[TriggersTable, _Mapping]] = ..., deposit_address: _Optional[_Union[DepositAddressCard, _Mapping]] = ..., balance_history_chart: _Optional[_Union[BalanceHistoryChart, _Mapping]] = ..., equity_history_chart: _Optional[_Union[EquityHistoryChart, _Mapping]] = ..., transfers_table: _Optional[_Union[TransfersTable, _Mapping]] = ...) -> None: ...

class TextDelta(_message.Message):
    __slots__ = ("text",)
    TEXT_FIELD_NUMBER: _ClassVar[int]
    text: str
    def __init__(self, text: _Optional[str] = ...) -> None: ...

class DiscardPartial(_message.Message):
    __slots__ = ("from_seq",)
    FROM_SEQ_FIELD_NUMBER: _ClassVar[int]
    from_seq: int
    def __init__(self, from_seq: _Optional[int] = ...) -> None: ...

class ToolStarted(_message.Message):
    __slots__ = ("tool_call_id", "name", "input", "subagent_id")
    TOOL_CALL_ID_FIELD_NUMBER: _ClassVar[int]
    NAME_FIELD_NUMBER: _ClassVar[int]
    INPUT_FIELD_NUMBER: _ClassVar[int]
    SUBAGENT_ID_FIELD_NUMBER: _ClassVar[int]
    tool_call_id: str
    name: str
    input: _struct_pb2.Struct
    subagent_id: str
    def __init__(self, tool_call_id: _Optional[str] = ..., name: _Optional[str] = ..., input: _Optional[_Union[_struct_pb2.Struct, _Mapping]] = ..., subagent_id: _Optional[str] = ...) -> None: ...

class ToolFinished(_message.Message):
    __slots__ = ("tool_call_id", "name", "ok", "error_message", "subagent_id")
    TOOL_CALL_ID_FIELD_NUMBER: _ClassVar[int]
    NAME_FIELD_NUMBER: _ClassVar[int]
    OK_FIELD_NUMBER: _ClassVar[int]
    ERROR_MESSAGE_FIELD_NUMBER: _ClassVar[int]
    SUBAGENT_ID_FIELD_NUMBER: _ClassVar[int]
    tool_call_id: str
    name: str
    ok: bool
    error_message: str
    subagent_id: str
    def __init__(self, tool_call_id: _Optional[str] = ..., name: _Optional[str] = ..., ok: _Optional[bool] = ..., error_message: _Optional[str] = ..., subagent_id: _Optional[str] = ...) -> None: ...

class RecalledMemory(_message.Message):
    __slots__ = ("memory_id", "text", "kind")
    MEMORY_ID_FIELD_NUMBER: _ClassVar[int]
    TEXT_FIELD_NUMBER: _ClassVar[int]
    KIND_FIELD_NUMBER: _ClassVar[int]
    memory_id: int
    text: str
    kind: MemoryKind
    def __init__(self, memory_id: _Optional[int] = ..., text: _Optional[str] = ..., kind: _Optional[_Union[MemoryKind, str]] = ...) -> None: ...

class MemoriesRecalled(_message.Message):
    __slots__ = ("tool_call_id", "memories")
    TOOL_CALL_ID_FIELD_NUMBER: _ClassVar[int]
    MEMORIES_FIELD_NUMBER: _ClassVar[int]
    tool_call_id: str
    memories: _containers.RepeatedCompositeFieldContainer[RecalledMemory]
    def __init__(self, tool_call_id: _Optional[str] = ..., memories: _Optional[_Iterable[_Union[RecalledMemory, _Mapping]]] = ...) -> None: ...

class DestinationsSuggested(_message.Message):
    __slots__ = ("tool_call_id", "destination_ids")
    TOOL_CALL_ID_FIELD_NUMBER: _ClassVar[int]
    DESTINATION_IDS_FIELD_NUMBER: _ClassVar[int]
    tool_call_id: str
    destination_ids: _containers.RepeatedScalarFieldContainer[str]
    def __init__(self, tool_call_id: _Optional[str] = ..., destination_ids: _Optional[_Iterable[str]] = ...) -> None: ...

class DisplaySettingAction(_message.Message):
    __slots__ = ("tool_call_id", "setting", "value")
    TOOL_CALL_ID_FIELD_NUMBER: _ClassVar[int]
    SETTING_FIELD_NUMBER: _ClassVar[int]
    VALUE_FIELD_NUMBER: _ClassVar[int]
    tool_call_id: str
    setting: DisplaySetting
    value: str
    def __init__(self, tool_call_id: _Optional[str] = ..., setting: _Optional[_Union[DisplaySetting, str]] = ..., value: _Optional[str] = ...) -> None: ...

class ChoiceOption(_message.Message):
    __slots__ = ("label",)
    LABEL_FIELD_NUMBER: _ClassVar[int]
    label: str
    def __init__(self, label: _Optional[str] = ...) -> None: ...

class ChoicesOffered(_message.Message):
    __slots__ = ("tool_call_id", "options", "allow_other", "multi_select")
    TOOL_CALL_ID_FIELD_NUMBER: _ClassVar[int]
    OPTIONS_FIELD_NUMBER: _ClassVar[int]
    ALLOW_OTHER_FIELD_NUMBER: _ClassVar[int]
    MULTI_SELECT_FIELD_NUMBER: _ClassVar[int]
    tool_call_id: str
    options: _containers.RepeatedCompositeFieldContainer[ChoiceOption]
    allow_other: bool
    multi_select: bool
    def __init__(self, tool_call_id: _Optional[str] = ..., options: _Optional[_Iterable[_Union[ChoiceOption, _Mapping]]] = ..., allow_other: _Optional[bool] = ..., multi_select: _Optional[bool] = ...) -> None: ...

class SkillLoaded(_message.Message):
    __slots__ = ("name",)
    NAME_FIELD_NUMBER: _ClassVar[int]
    name: str
    def __init__(self, name: _Optional[str] = ...) -> None: ...

class SubagentStarted(_message.Message):
    __slots__ = ("subagent_id", "name", "funding", "credit_cap")
    SUBAGENT_ID_FIELD_NUMBER: _ClassVar[int]
    NAME_FIELD_NUMBER: _ClassVar[int]
    FUNDING_FIELD_NUMBER: _ClassVar[int]
    CREDIT_CAP_FIELD_NUMBER: _ClassVar[int]
    subagent_id: str
    name: str
    funding: FundingMode
    credit_cap: int
    def __init__(self, subagent_id: _Optional[str] = ..., name: _Optional[str] = ..., funding: _Optional[_Union[FundingMode, str]] = ..., credit_cap: _Optional[int] = ...) -> None: ...

class SubagentFinished(_message.Message):
    __slots__ = ("subagent_id", "name", "ok", "summary", "deploy_url", "draft_version")
    SUBAGENT_ID_FIELD_NUMBER: _ClassVar[int]
    NAME_FIELD_NUMBER: _ClassVar[int]
    OK_FIELD_NUMBER: _ClassVar[int]
    SUMMARY_FIELD_NUMBER: _ClassVar[int]
    DEPLOY_URL_FIELD_NUMBER: _ClassVar[int]
    DRAFT_VERSION_FIELD_NUMBER: _ClassVar[int]
    subagent_id: str
    name: str
    ok: bool
    summary: str
    deploy_url: str
    draft_version: DraftVersion
    def __init__(self, subagent_id: _Optional[str] = ..., name: _Optional[str] = ..., ok: _Optional[bool] = ..., summary: _Optional[str] = ..., deploy_url: _Optional[str] = ..., draft_version: _Optional[_Union[DraftVersion, _Mapping]] = ...) -> None: ...

class DraftVersion(_message.Message):
    __slots__ = ("strategy_id", "revision", "version_id")
    STRATEGY_ID_FIELD_NUMBER: _ClassVar[int]
    REVISION_FIELD_NUMBER: _ClassVar[int]
    VERSION_ID_FIELD_NUMBER: _ClassVar[int]
    strategy_id: int
    revision: int
    version_id: str
    def __init__(self, strategy_id: _Optional[int] = ..., revision: _Optional[int] = ..., version_id: _Optional[str] = ...) -> None: ...

class ApprovalParameter(_message.Message):
    __slots__ = ("label", "value")
    LABEL_FIELD_NUMBER: _ClassVar[int]
    VALUE_FIELD_NUMBER: _ClassVar[int]
    label: str
    value: str
    def __init__(self, label: _Optional[str] = ..., value: _Optional[str] = ...) -> None: ...

class ReferencePrice(_message.Message):
    __slots__ = ("price", "source", "observed_at")
    PRICE_FIELD_NUMBER: _ClassVar[int]
    SOURCE_FIELD_NUMBER: _ClassVar[int]
    OBSERVED_AT_FIELD_NUMBER: _ClassVar[int]
    price: str
    source: ReferencePriceSource
    observed_at: _timestamp_pb2.Timestamp
    def __init__(self, price: _Optional[str] = ..., source: _Optional[_Union[ReferencePriceSource, str]] = ..., observed_at: _Optional[_Union[datetime.datetime, _timestamp_pb2.Timestamp, _Mapping]] = ...) -> None: ...

class RelativePrice(_message.Message):
    __slots__ = ("field", "price", "direction", "offset_bps", "market", "limit_price", "rounding", "tick_size")
    FIELD_FIELD_NUMBER: _ClassVar[int]
    PRICE_FIELD_NUMBER: _ClassVar[int]
    DIRECTION_FIELD_NUMBER: _ClassVar[int]
    OFFSET_BPS_FIELD_NUMBER: _ClassVar[int]
    MARKET_FIELD_NUMBER: _ClassVar[int]
    LIMIT_PRICE_FIELD_NUMBER: _ClassVar[int]
    ROUNDING_FIELD_NUMBER: _ClassVar[int]
    TICK_SIZE_FIELD_NUMBER: _ClassVar[int]
    field: OrderPriceField
    price: str
    direction: PriceOffsetDirection
    offset_bps: int
    market: ReferencePrice
    limit_price: str
    rounding: PriceRounding
    tick_size: str
    def __init__(self, field: _Optional[_Union[OrderPriceField, str]] = ..., price: _Optional[str] = ..., direction: _Optional[_Union[PriceOffsetDirection, str]] = ..., offset_bps: _Optional[int] = ..., market: _Optional[_Union[ReferencePrice, _Mapping]] = ..., limit_price: _Optional[str] = ..., rounding: _Optional[_Union[PriceRounding, str]] = ..., tick_size: _Optional[str] = ...) -> None: ...

class AttachedExit(_message.Message):
    __slots__ = ("trigger_price", "limit_price", "trigger_price_source")
    TRIGGER_PRICE_FIELD_NUMBER: _ClassVar[int]
    LIMIT_PRICE_FIELD_NUMBER: _ClassVar[int]
    TRIGGER_PRICE_SOURCE_FIELD_NUMBER: _ClassVar[int]
    trigger_price: str
    limit_price: str
    trigger_price_source: _orders_pb2.TriggerPriceSource
    def __init__(self, trigger_price: _Optional[str] = ..., limit_price: _Optional[str] = ..., trigger_price_source: _Optional[_Union[_orders_pb2.TriggerPriceSource, str]] = ...) -> None: ...

class AttachedTrailingStop(_message.Message):
    __slots__ = ("distance", "distance_bps", "activation_price", "limit_price", "trigger_price_source", "max_slippage_bps", "max_slippage")
    DISTANCE_FIELD_NUMBER: _ClassVar[int]
    DISTANCE_BPS_FIELD_NUMBER: _ClassVar[int]
    ACTIVATION_PRICE_FIELD_NUMBER: _ClassVar[int]
    LIMIT_PRICE_FIELD_NUMBER: _ClassVar[int]
    TRIGGER_PRICE_SOURCE_FIELD_NUMBER: _ClassVar[int]
    MAX_SLIPPAGE_BPS_FIELD_NUMBER: _ClassVar[int]
    MAX_SLIPPAGE_FIELD_NUMBER: _ClassVar[int]
    distance: str
    distance_bps: int
    activation_price: str
    limit_price: str
    trigger_price_source: _orders_pb2.TriggerPriceSource
    max_slippage_bps: int
    max_slippage: str
    def __init__(self, distance: _Optional[str] = ..., distance_bps: _Optional[int] = ..., activation_price: _Optional[str] = ..., limit_price: _Optional[str] = ..., trigger_price_source: _Optional[_Union[_orders_pb2.TriggerPriceSource, str]] = ..., max_slippage_bps: _Optional[int] = ..., max_slippage: _Optional[str] = ...) -> None: ...

class AttachedExits(_message.Message):
    __slots__ = ("take_profit", "stop_loss", "trailing_stop", "oco")
    TAKE_PROFIT_FIELD_NUMBER: _ClassVar[int]
    STOP_LOSS_FIELD_NUMBER: _ClassVar[int]
    TRAILING_STOP_FIELD_NUMBER: _ClassVar[int]
    OCO_FIELD_NUMBER: _ClassVar[int]
    take_profit: AttachedExit
    stop_loss: AttachedExit
    trailing_stop: AttachedTrailingStop
    oco: bool
    def __init__(self, take_profit: _Optional[_Union[AttachedExit, _Mapping]] = ..., stop_loss: _Optional[_Union[AttachedExit, _Mapping]] = ..., trailing_stop: _Optional[_Union[AttachedTrailingStop, _Mapping]] = ..., oco: _Optional[bool] = ...) -> None: ...

class MarketOrderPreview(_message.Message):
    __slots__ = ("max_slippage_bps", "attached", "max_slippage")
    MAX_SLIPPAGE_BPS_FIELD_NUMBER: _ClassVar[int]
    ATTACHED_FIELD_NUMBER: _ClassVar[int]
    MAX_SLIPPAGE_FIELD_NUMBER: _ClassVar[int]
    max_slippage_bps: int
    attached: AttachedExits
    max_slippage: str
    def __init__(self, max_slippage_bps: _Optional[int] = ..., attached: _Optional[_Union[AttachedExits, _Mapping]] = ..., max_slippage: _Optional[str] = ...) -> None: ...

class LimitOrderPreview(_message.Message):
    __slots__ = ("price", "time_in_force", "expire_at", "post_only", "attached", "display_quantity")
    PRICE_FIELD_NUMBER: _ClassVar[int]
    TIME_IN_FORCE_FIELD_NUMBER: _ClassVar[int]
    EXPIRE_AT_FIELD_NUMBER: _ClassVar[int]
    POST_ONLY_FIELD_NUMBER: _ClassVar[int]
    ATTACHED_FIELD_NUMBER: _ClassVar[int]
    DISPLAY_QUANTITY_FIELD_NUMBER: _ClassVar[int]
    price: str
    time_in_force: _orders_pb2.TimeInForce
    expire_at: _timestamp_pb2.Timestamp
    post_only: bool
    attached: AttachedExits
    display_quantity: str
    def __init__(self, price: _Optional[str] = ..., time_in_force: _Optional[_Union[_orders_pb2.TimeInForce, str]] = ..., expire_at: _Optional[_Union[datetime.datetime, _timestamp_pb2.Timestamp, _Mapping]] = ..., post_only: _Optional[bool] = ..., attached: _Optional[_Union[AttachedExits, _Mapping]] = ..., display_quantity: _Optional[str] = ...) -> None: ...

class PeggedLimitOrderPreview(_message.Message):
    __slots__ = ("reference", "offset_increments", "tick_size", "current_price", "bound_price", "time_in_force", "expire_at", "post_only")
    REFERENCE_FIELD_NUMBER: _ClassVar[int]
    OFFSET_INCREMENTS_FIELD_NUMBER: _ClassVar[int]
    TICK_SIZE_FIELD_NUMBER: _ClassVar[int]
    CURRENT_PRICE_FIELD_NUMBER: _ClassVar[int]
    BOUND_PRICE_FIELD_NUMBER: _ClassVar[int]
    TIME_IN_FORCE_FIELD_NUMBER: _ClassVar[int]
    EXPIRE_AT_FIELD_NUMBER: _ClassVar[int]
    POST_ONLY_FIELD_NUMBER: _ClassVar[int]
    reference: _orders_pb2.PegReference
    offset_increments: int
    tick_size: str
    current_price: str
    bound_price: str
    time_in_force: _orders_pb2.TimeInForce
    expire_at: _timestamp_pb2.Timestamp
    post_only: bool
    def __init__(self, reference: _Optional[_Union[_orders_pb2.PegReference, str]] = ..., offset_increments: _Optional[int] = ..., tick_size: _Optional[str] = ..., current_price: _Optional[str] = ..., bound_price: _Optional[str] = ..., time_in_force: _Optional[_Union[_orders_pb2.TimeInForce, str]] = ..., expire_at: _Optional[_Union[datetime.datetime, _timestamp_pb2.Timestamp, _Mapping]] = ..., post_only: _Optional[bool] = ...) -> None: ...

class StopOrderPreview(_message.Message):
    __slots__ = ("trigger_price", "trigger_price_source", "direction", "limit_price", "time_in_force", "post_only", "max_slippage_bps", "funds_reserved")
    TRIGGER_PRICE_FIELD_NUMBER: _ClassVar[int]
    TRIGGER_PRICE_SOURCE_FIELD_NUMBER: _ClassVar[int]
    DIRECTION_FIELD_NUMBER: _ClassVar[int]
    LIMIT_PRICE_FIELD_NUMBER: _ClassVar[int]
    TIME_IN_FORCE_FIELD_NUMBER: _ClassVar[int]
    POST_ONLY_FIELD_NUMBER: _ClassVar[int]
    MAX_SLIPPAGE_BPS_FIELD_NUMBER: _ClassVar[int]
    FUNDS_RESERVED_FIELD_NUMBER: _ClassVar[int]
    trigger_price: str
    trigger_price_source: _orders_pb2.TriggerPriceSource
    direction: TriggerDirection
    limit_price: str
    time_in_force: _orders_pb2.TimeInForce
    post_only: bool
    max_slippage_bps: int
    funds_reserved: bool
    def __init__(self, trigger_price: _Optional[str] = ..., trigger_price_source: _Optional[_Union[_orders_pb2.TriggerPriceSource, str]] = ..., direction: _Optional[_Union[TriggerDirection, str]] = ..., limit_price: _Optional[str] = ..., time_in_force: _Optional[_Union[_orders_pb2.TimeInForce, str]] = ..., post_only: _Optional[bool] = ..., max_slippage_bps: _Optional[int] = ..., funds_reserved: _Optional[bool] = ...) -> None: ...

class TrailingStopPreview(_message.Message):
    __slots__ = ("distance", "distance_bps", "activation_price", "trigger_price_source", "limit_price", "max_slippage_bps", "funds_reserved")
    DISTANCE_FIELD_NUMBER: _ClassVar[int]
    DISTANCE_BPS_FIELD_NUMBER: _ClassVar[int]
    ACTIVATION_PRICE_FIELD_NUMBER: _ClassVar[int]
    TRIGGER_PRICE_SOURCE_FIELD_NUMBER: _ClassVar[int]
    LIMIT_PRICE_FIELD_NUMBER: _ClassVar[int]
    MAX_SLIPPAGE_BPS_FIELD_NUMBER: _ClassVar[int]
    FUNDS_RESERVED_FIELD_NUMBER: _ClassVar[int]
    distance: str
    distance_bps: int
    activation_price: str
    trigger_price_source: _orders_pb2.TriggerPriceSource
    limit_price: str
    max_slippage_bps: int
    funds_reserved: bool
    def __init__(self, distance: _Optional[str] = ..., distance_bps: _Optional[int] = ..., activation_price: _Optional[str] = ..., trigger_price_source: _Optional[_Union[_orders_pb2.TriggerPriceSource, str]] = ..., limit_price: _Optional[str] = ..., max_slippage_bps: _Optional[int] = ..., funds_reserved: _Optional[bool] = ...) -> None: ...

class TwapPreview(_message.Message):
    __slots__ = ("duration_ms", "slice_interval_ms", "slice_count", "slice_quantity", "limit_price", "max_slippage_bps", "unfilled_slice_policy", "first_slice_immediate")
    DURATION_MS_FIELD_NUMBER: _ClassVar[int]
    SLICE_INTERVAL_MS_FIELD_NUMBER: _ClassVar[int]
    SLICE_COUNT_FIELD_NUMBER: _ClassVar[int]
    SLICE_QUANTITY_FIELD_NUMBER: _ClassVar[int]
    LIMIT_PRICE_FIELD_NUMBER: _ClassVar[int]
    MAX_SLIPPAGE_BPS_FIELD_NUMBER: _ClassVar[int]
    UNFILLED_SLICE_POLICY_FIELD_NUMBER: _ClassVar[int]
    FIRST_SLICE_IMMEDIATE_FIELD_NUMBER: _ClassVar[int]
    duration_ms: int
    slice_interval_ms: int
    slice_count: int
    slice_quantity: str
    limit_price: str
    max_slippage_bps: int
    unfilled_slice_policy: UnfilledSlicePolicy
    first_slice_immediate: bool
    def __init__(self, duration_ms: _Optional[int] = ..., slice_interval_ms: _Optional[int] = ..., slice_count: _Optional[int] = ..., slice_quantity: _Optional[str] = ..., limit_price: _Optional[str] = ..., max_slippage_bps: _Optional[int] = ..., unfilled_slice_policy: _Optional[_Union[UnfilledSlicePolicy, str]] = ..., first_slice_immediate: _Optional[bool] = ...) -> None: ...

class LadderLevel(_message.Message):
    __slots__ = ("price", "quantity")
    PRICE_FIELD_NUMBER: _ClassVar[int]
    QUANTITY_FIELD_NUMBER: _ClassVar[int]
    price: str
    quantity: str
    def __init__(self, price: _Optional[str] = ..., quantity: _Optional[str] = ...) -> None: ...

class LadderPreview(_message.Message):
    __slots__ = ("low_price", "high_price", "levels", "post_only", "time_in_force", "all_levels_at_once")
    LOW_PRICE_FIELD_NUMBER: _ClassVar[int]
    HIGH_PRICE_FIELD_NUMBER: _ClassVar[int]
    LEVELS_FIELD_NUMBER: _ClassVar[int]
    POST_ONLY_FIELD_NUMBER: _ClassVar[int]
    TIME_IN_FORCE_FIELD_NUMBER: _ClassVar[int]
    ALL_LEVELS_AT_ONCE_FIELD_NUMBER: _ClassVar[int]
    low_price: str
    high_price: str
    levels: _containers.RepeatedCompositeFieldContainer[LadderLevel]
    post_only: bool
    time_in_force: _orders_pb2.TimeInForce
    all_levels_at_once: bool
    def __init__(self, low_price: _Optional[str] = ..., high_price: _Optional[str] = ..., levels: _Optional[_Iterable[_Union[LadderLevel, _Mapping]]] = ..., post_only: _Optional[bool] = ..., time_in_force: _Optional[_Union[_orders_pb2.TimeInForce, str]] = ..., all_levels_at_once: _Optional[bool] = ...) -> None: ...

class PovPreview(_message.Message):
    __slots__ = ("limit_price", "participation_rate_bps", "duration_ms")
    LIMIT_PRICE_FIELD_NUMBER: _ClassVar[int]
    PARTICIPATION_RATE_BPS_FIELD_NUMBER: _ClassVar[int]
    DURATION_MS_FIELD_NUMBER: _ClassVar[int]
    limit_price: str
    participation_rate_bps: int
    duration_ms: int
    def __init__(self, limit_price: _Optional[str] = ..., participation_rate_bps: _Optional[int] = ..., duration_ms: _Optional[int] = ...) -> None: ...

class OcoLegPreview(_message.Message):
    __slots__ = ("trigger_price", "trigger_price_source", "direction", "limit_price")
    TRIGGER_PRICE_FIELD_NUMBER: _ClassVar[int]
    TRIGGER_PRICE_SOURCE_FIELD_NUMBER: _ClassVar[int]
    DIRECTION_FIELD_NUMBER: _ClassVar[int]
    LIMIT_PRICE_FIELD_NUMBER: _ClassVar[int]
    trigger_price: str
    trigger_price_source: _orders_pb2.TriggerPriceSource
    direction: TriggerDirection
    limit_price: str
    def __init__(self, trigger_price: _Optional[str] = ..., trigger_price_source: _Optional[_Union[_orders_pb2.TriggerPriceSource, str]] = ..., direction: _Optional[_Union[TriggerDirection, str]] = ..., limit_price: _Optional[str] = ...) -> None: ...

class OcoPreview(_message.Message):
    __slots__ = ("take_profit", "stop_loss", "reserved_asset")
    TAKE_PROFIT_FIELD_NUMBER: _ClassVar[int]
    STOP_LOSS_FIELD_NUMBER: _ClassVar[int]
    RESERVED_ASSET_FIELD_NUMBER: _ClassVar[int]
    take_profit: OcoLegPreview
    stop_loss: OcoLegPreview
    reserved_asset: str
    def __init__(self, take_profit: _Optional[_Union[OcoLegPreview, _Mapping]] = ..., stop_loss: _Optional[_Union[OcoLegPreview, _Mapping]] = ..., reserved_asset: _Optional[str] = ...) -> None: ...

class OrderPreview(_message.Message):
    __slots__ = ("symbol_id", "symbol", "base_asset", "quote_asset", "side", "quantity", "quote_amount", "quote_proceeds", "estimated_value", "reserved_amount", "reference_price", "market", "limit", "stop_loss", "take_profit", "trailing_stop", "twap", "ladder", "oco", "pegged_limit", "pov", "relative_prices")
    SYMBOL_ID_FIELD_NUMBER: _ClassVar[int]
    SYMBOL_FIELD_NUMBER: _ClassVar[int]
    BASE_ASSET_FIELD_NUMBER: _ClassVar[int]
    QUOTE_ASSET_FIELD_NUMBER: _ClassVar[int]
    SIDE_FIELD_NUMBER: _ClassVar[int]
    QUANTITY_FIELD_NUMBER: _ClassVar[int]
    QUOTE_AMOUNT_FIELD_NUMBER: _ClassVar[int]
    QUOTE_PROCEEDS_FIELD_NUMBER: _ClassVar[int]
    ESTIMATED_VALUE_FIELD_NUMBER: _ClassVar[int]
    RESERVED_AMOUNT_FIELD_NUMBER: _ClassVar[int]
    REFERENCE_PRICE_FIELD_NUMBER: _ClassVar[int]
    MARKET_FIELD_NUMBER: _ClassVar[int]
    LIMIT_FIELD_NUMBER: _ClassVar[int]
    STOP_LOSS_FIELD_NUMBER: _ClassVar[int]
    TAKE_PROFIT_FIELD_NUMBER: _ClassVar[int]
    TRAILING_STOP_FIELD_NUMBER: _ClassVar[int]
    TWAP_FIELD_NUMBER: _ClassVar[int]
    LADDER_FIELD_NUMBER: _ClassVar[int]
    OCO_FIELD_NUMBER: _ClassVar[int]
    PEGGED_LIMIT_FIELD_NUMBER: _ClassVar[int]
    POV_FIELD_NUMBER: _ClassVar[int]
    RELATIVE_PRICES_FIELD_NUMBER: _ClassVar[int]
    symbol_id: int
    symbol: str
    base_asset: str
    quote_asset: str
    side: _orders_pb2.Side
    quantity: str
    quote_amount: str
    quote_proceeds: str
    estimated_value: str
    reserved_amount: str
    reference_price: ReferencePrice
    market: MarketOrderPreview
    limit: LimitOrderPreview
    stop_loss: StopOrderPreview
    take_profit: StopOrderPreview
    trailing_stop: TrailingStopPreview
    twap: TwapPreview
    ladder: LadderPreview
    oco: OcoPreview
    pegged_limit: PeggedLimitOrderPreview
    pov: PovPreview
    relative_prices: _containers.RepeatedCompositeFieldContainer[RelativePrice]
    def __init__(self, symbol_id: _Optional[int] = ..., symbol: _Optional[str] = ..., base_asset: _Optional[str] = ..., quote_asset: _Optional[str] = ..., side: _Optional[_Union[_orders_pb2.Side, str]] = ..., quantity: _Optional[str] = ..., quote_amount: _Optional[str] = ..., quote_proceeds: _Optional[str] = ..., estimated_value: _Optional[str] = ..., reserved_amount: _Optional[str] = ..., reference_price: _Optional[_Union[ReferencePrice, _Mapping]] = ..., market: _Optional[_Union[MarketOrderPreview, _Mapping]] = ..., limit: _Optional[_Union[LimitOrderPreview, _Mapping]] = ..., stop_loss: _Optional[_Union[StopOrderPreview, _Mapping]] = ..., take_profit: _Optional[_Union[StopOrderPreview, _Mapping]] = ..., trailing_stop: _Optional[_Union[TrailingStopPreview, _Mapping]] = ..., twap: _Optional[_Union[TwapPreview, _Mapping]] = ..., ladder: _Optional[_Union[LadderPreview, _Mapping]] = ..., oco: _Optional[_Union[OcoPreview, _Mapping]] = ..., pegged_limit: _Optional[_Union[PeggedLimitOrderPreview, _Mapping]] = ..., pov: _Optional[_Union[PovPreview, _Mapping]] = ..., relative_prices: _Optional[_Iterable[_Union[RelativePrice, _Mapping]]] = ...) -> None: ...

class QuoteValue(_message.Message):
    __slots__ = ("quote_asset", "value")
    QUOTE_ASSET_FIELD_NUMBER: _ClassVar[int]
    VALUE_FIELD_NUMBER: _ClassVar[int]
    quote_asset: str
    value: str
    def __init__(self, quote_asset: _Optional[str] = ..., value: _Optional[str] = ...) -> None: ...

class PlaceOrdersPreview(_message.Message):
    __slots__ = ("orders", "total_values")
    ORDERS_FIELD_NUMBER: _ClassVar[int]
    TOTAL_VALUES_FIELD_NUMBER: _ClassVar[int]
    orders: _containers.RepeatedCompositeFieldContainer[OrderPreview]
    total_values: _containers.RepeatedCompositeFieldContainer[QuoteValue]
    def __init__(self, orders: _Optional[_Iterable[_Union[OrderPreview, _Mapping]]] = ..., total_values: _Optional[_Iterable[_Union[QuoteValue, _Mapping]]] = ...) -> None: ...

class SwapLegPreview(_message.Message):
    __slots__ = ("symbol", "side", "average_price", "price_impact_bps", "taker_fee_rate_percent", "fee", "fee_asset")
    SYMBOL_FIELD_NUMBER: _ClassVar[int]
    SIDE_FIELD_NUMBER: _ClassVar[int]
    AVERAGE_PRICE_FIELD_NUMBER: _ClassVar[int]
    PRICE_IMPACT_BPS_FIELD_NUMBER: _ClassVar[int]
    TAKER_FEE_RATE_PERCENT_FIELD_NUMBER: _ClassVar[int]
    FEE_FIELD_NUMBER: _ClassVar[int]
    FEE_ASSET_FIELD_NUMBER: _ClassVar[int]
    symbol: str
    side: _orders_pb2.Side
    average_price: str
    price_impact_bps: int
    taker_fee_rate_percent: str
    fee: str
    fee_asset: str
    def __init__(self, symbol: _Optional[str] = ..., side: _Optional[_Union[_orders_pb2.Side, str]] = ..., average_price: _Optional[str] = ..., price_impact_bps: _Optional[int] = ..., taker_fee_rate_percent: _Optional[str] = ..., fee: _Optional[str] = ..., fee_asset: _Optional[str] = ...) -> None: ...

class SwapPreview(_message.Message):
    __slots__ = ("source_asset", "destination_asset", "amount", "expected_amount_out", "min_amount_out", "max_slippage_bps", "legs", "quoted_at", "expires_at", "twap")
    SOURCE_ASSET_FIELD_NUMBER: _ClassVar[int]
    DESTINATION_ASSET_FIELD_NUMBER: _ClassVar[int]
    AMOUNT_FIELD_NUMBER: _ClassVar[int]
    EXPECTED_AMOUNT_OUT_FIELD_NUMBER: _ClassVar[int]
    MIN_AMOUNT_OUT_FIELD_NUMBER: _ClassVar[int]
    MAX_SLIPPAGE_BPS_FIELD_NUMBER: _ClassVar[int]
    LEGS_FIELD_NUMBER: _ClassVar[int]
    QUOTED_AT_FIELD_NUMBER: _ClassVar[int]
    EXPIRES_AT_FIELD_NUMBER: _ClassVar[int]
    TWAP_FIELD_NUMBER: _ClassVar[int]
    source_asset: str
    destination_asset: str
    amount: str
    expected_amount_out: str
    min_amount_out: str
    max_slippage_bps: int
    legs: _containers.RepeatedCompositeFieldContainer[SwapLegPreview]
    quoted_at: _timestamp_pb2.Timestamp
    expires_at: _timestamp_pb2.Timestamp
    twap: SwapTwapPreview
    def __init__(self, source_asset: _Optional[str] = ..., destination_asset: _Optional[str] = ..., amount: _Optional[str] = ..., expected_amount_out: _Optional[str] = ..., min_amount_out: _Optional[str] = ..., max_slippage_bps: _Optional[int] = ..., legs: _Optional[_Iterable[_Union[SwapLegPreview, _Mapping]]] = ..., quoted_at: _Optional[_Union[datetime.datetime, _timestamp_pb2.Timestamp, _Mapping]] = ..., expires_at: _Optional[_Union[datetime.datetime, _timestamp_pb2.Timestamp, _Mapping]] = ..., twap: _Optional[_Union[SwapTwapPreview, _Mapping]] = ...) -> None: ...

class SwapTwapPreview(_message.Message):
    __slots__ = ("duration_ms", "slice_interval_ms", "slice_count", "jitter_enabled")
    DURATION_MS_FIELD_NUMBER: _ClassVar[int]
    SLICE_INTERVAL_MS_FIELD_NUMBER: _ClassVar[int]
    SLICE_COUNT_FIELD_NUMBER: _ClassVar[int]
    JITTER_ENABLED_FIELD_NUMBER: _ClassVar[int]
    duration_ms: int
    slice_interval_ms: int
    slice_count: int
    jitter_enabled: bool
    def __init__(self, duration_ms: _Optional[int] = ..., slice_interval_ms: _Optional[int] = ..., slice_count: _Optional[int] = ..., jitter_enabled: _Optional[bool] = ...) -> None: ...

class OrderToCancel(_message.Message):
    __slots__ = ("order_id", "symbol", "side", "price", "quantity", "filled_quantity", "client_order_id")
    ORDER_ID_FIELD_NUMBER: _ClassVar[int]
    SYMBOL_FIELD_NUMBER: _ClassVar[int]
    SIDE_FIELD_NUMBER: _ClassVar[int]
    PRICE_FIELD_NUMBER: _ClassVar[int]
    QUANTITY_FIELD_NUMBER: _ClassVar[int]
    FILLED_QUANTITY_FIELD_NUMBER: _ClassVar[int]
    CLIENT_ORDER_ID_FIELD_NUMBER: _ClassVar[int]
    order_id: int
    symbol: str
    side: _orders_pb2.Side
    price: str
    quantity: str
    filled_quantity: str
    client_order_id: str
    def __init__(self, order_id: _Optional[int] = ..., symbol: _Optional[str] = ..., side: _Optional[_Union[_orders_pb2.Side, str]] = ..., price: _Optional[str] = ..., quantity: _Optional[str] = ..., filled_quantity: _Optional[str] = ..., client_order_id: _Optional[str] = ...) -> None: ...

class CancelOrdersPreview(_message.Message):
    __slots__ = ("orders", "cancel_all", "symbols", "side", "live_triggers_kept", "live_triggers_kept_lower_bound", "triggers")
    ORDERS_FIELD_NUMBER: _ClassVar[int]
    CANCEL_ALL_FIELD_NUMBER: _ClassVar[int]
    SYMBOLS_FIELD_NUMBER: _ClassVar[int]
    SIDE_FIELD_NUMBER: _ClassVar[int]
    LIVE_TRIGGERS_KEPT_FIELD_NUMBER: _ClassVar[int]
    LIVE_TRIGGERS_KEPT_LOWER_BOUND_FIELD_NUMBER: _ClassVar[int]
    TRIGGERS_FIELD_NUMBER: _ClassVar[int]
    orders: _containers.RepeatedCompositeFieldContainer[OrderToCancel]
    cancel_all: bool
    symbols: _containers.RepeatedScalarFieldContainer[str]
    side: _orders_pb2.Side
    live_triggers_kept: int
    live_triggers_kept_lower_bound: bool
    triggers: _containers.RepeatedCompositeFieldContainer[CancelTriggerPreview]
    def __init__(self, orders: _Optional[_Iterable[_Union[OrderToCancel, _Mapping]]] = ..., cancel_all: _Optional[bool] = ..., symbols: _Optional[_Iterable[str]] = ..., side: _Optional[_Union[_orders_pb2.Side, str]] = ..., live_triggers_kept: _Optional[int] = ..., live_triggers_kept_lower_bound: _Optional[bool] = ..., triggers: _Optional[_Iterable[_Union[CancelTriggerPreview, _Mapping]]] = ...) -> None: ...

class CancelTriggerPreview(_message.Message):
    __slots__ = ("trigger_id", "symbol_id", "symbol", "type", "side", "quantity", "trigger_price", "filled_quantity", "slices_done", "slice_count", "levels_filled", "level_count", "cancels_open_orders")
    TRIGGER_ID_FIELD_NUMBER: _ClassVar[int]
    SYMBOL_ID_FIELD_NUMBER: _ClassVar[int]
    SYMBOL_FIELD_NUMBER: _ClassVar[int]
    TYPE_FIELD_NUMBER: _ClassVar[int]
    SIDE_FIELD_NUMBER: _ClassVar[int]
    QUANTITY_FIELD_NUMBER: _ClassVar[int]
    TRIGGER_PRICE_FIELD_NUMBER: _ClassVar[int]
    FILLED_QUANTITY_FIELD_NUMBER: _ClassVar[int]
    SLICES_DONE_FIELD_NUMBER: _ClassVar[int]
    SLICE_COUNT_FIELD_NUMBER: _ClassVar[int]
    LEVELS_FILLED_FIELD_NUMBER: _ClassVar[int]
    LEVEL_COUNT_FIELD_NUMBER: _ClassVar[int]
    CANCELS_OPEN_ORDERS_FIELD_NUMBER: _ClassVar[int]
    trigger_id: int
    symbol_id: int
    symbol: str
    type: _triggers_pb2.TriggerType
    side: _orders_pb2.Side
    quantity: str
    trigger_price: str
    filled_quantity: str
    slices_done: int
    slice_count: int
    levels_filled: int
    level_count: int
    cancels_open_orders: bool
    def __init__(self, trigger_id: _Optional[int] = ..., symbol_id: _Optional[int] = ..., symbol: _Optional[str] = ..., type: _Optional[_Union[_triggers_pb2.TriggerType, str]] = ..., side: _Optional[_Union[_orders_pb2.Side, str]] = ..., quantity: _Optional[str] = ..., trigger_price: _Optional[str] = ..., filled_quantity: _Optional[str] = ..., slices_done: _Optional[int] = ..., slice_count: _Optional[int] = ..., levels_filled: _Optional[int] = ..., level_count: _Optional[int] = ..., cancels_open_orders: _Optional[bool] = ...) -> None: ...

class CancelTriggersPreview(_message.Message):
    __slots__ = ("triggers",)
    TRIGGERS_FIELD_NUMBER: _ClassVar[int]
    triggers: _containers.RepeatedCompositeFieldContainer[CancelTriggerPreview]
    def __init__(self, triggers: _Optional[_Iterable[_Union[CancelTriggerPreview, _Mapping]]] = ...) -> None: ...

class OrderChange(_message.Message):
    __slots__ = ("order_id", "side", "price", "new_price", "quantity", "new_quantity", "filled_quantity", "replaced", "attached", "new_attached", "changes_attached")
    ORDER_ID_FIELD_NUMBER: _ClassVar[int]
    SIDE_FIELD_NUMBER: _ClassVar[int]
    PRICE_FIELD_NUMBER: _ClassVar[int]
    NEW_PRICE_FIELD_NUMBER: _ClassVar[int]
    QUANTITY_FIELD_NUMBER: _ClassVar[int]
    NEW_QUANTITY_FIELD_NUMBER: _ClassVar[int]
    FILLED_QUANTITY_FIELD_NUMBER: _ClassVar[int]
    REPLACED_FIELD_NUMBER: _ClassVar[int]
    ATTACHED_FIELD_NUMBER: _ClassVar[int]
    NEW_ATTACHED_FIELD_NUMBER: _ClassVar[int]
    CHANGES_ATTACHED_FIELD_NUMBER: _ClassVar[int]
    order_id: int
    side: _orders_pb2.Side
    price: str
    new_price: str
    quantity: str
    new_quantity: str
    filled_quantity: str
    replaced: bool
    attached: AttachedExits
    new_attached: AttachedExits
    changes_attached: bool
    def __init__(self, order_id: _Optional[int] = ..., side: _Optional[_Union[_orders_pb2.Side, str]] = ..., price: _Optional[str] = ..., new_price: _Optional[str] = ..., quantity: _Optional[str] = ..., new_quantity: _Optional[str] = ..., filled_quantity: _Optional[str] = ..., replaced: _Optional[bool] = ..., attached: _Optional[_Union[AttachedExits, _Mapping]] = ..., new_attached: _Optional[_Union[AttachedExits, _Mapping]] = ..., changes_attached: _Optional[bool] = ...) -> None: ...

class OrderChangePreview(_message.Message):
    __slots__ = ("symbol_id", "symbol", "base_asset", "quote_asset", "orders", "behavior")
    SYMBOL_ID_FIELD_NUMBER: _ClassVar[int]
    SYMBOL_FIELD_NUMBER: _ClassVar[int]
    BASE_ASSET_FIELD_NUMBER: _ClassVar[int]
    QUOTE_ASSET_FIELD_NUMBER: _ClassVar[int]
    ORDERS_FIELD_NUMBER: _ClassVar[int]
    BEHAVIOR_FIELD_NUMBER: _ClassVar[int]
    symbol_id: int
    symbol: str
    base_asset: str
    quote_asset: str
    orders: _containers.RepeatedCompositeFieldContainer[OrderChange]
    behavior: _orders_pb2.ModifyBehavior
    def __init__(self, symbol_id: _Optional[int] = ..., symbol: _Optional[str] = ..., base_asset: _Optional[str] = ..., quote_asset: _Optional[str] = ..., orders: _Optional[_Iterable[_Union[OrderChange, _Mapping]]] = ..., behavior: _Optional[_Union[_orders_pb2.ModifyBehavior, str]] = ...) -> None: ...

class TriggerSettings(_message.Message):
    __slots__ = ("status", "trigger_price", "trailing_distance_price", "trailing_distance_bps", "activation_price", "max_slippage_bps", "max_slippage_price", "limit_price")
    STATUS_FIELD_NUMBER: _ClassVar[int]
    TRIGGER_PRICE_FIELD_NUMBER: _ClassVar[int]
    TRAILING_DISTANCE_PRICE_FIELD_NUMBER: _ClassVar[int]
    TRAILING_DISTANCE_BPS_FIELD_NUMBER: _ClassVar[int]
    ACTIVATION_PRICE_FIELD_NUMBER: _ClassVar[int]
    MAX_SLIPPAGE_BPS_FIELD_NUMBER: _ClassVar[int]
    MAX_SLIPPAGE_PRICE_FIELD_NUMBER: _ClassVar[int]
    LIMIT_PRICE_FIELD_NUMBER: _ClassVar[int]
    status: _triggers_pb2.TriggerStatus
    trigger_price: str
    trailing_distance_price: str
    trailing_distance_bps: int
    activation_price: str
    max_slippage_bps: int
    max_slippage_price: str
    limit_price: str
    def __init__(self, status: _Optional[_Union[_triggers_pb2.TriggerStatus, str]] = ..., trigger_price: _Optional[str] = ..., trailing_distance_price: _Optional[str] = ..., trailing_distance_bps: _Optional[int] = ..., activation_price: _Optional[str] = ..., max_slippage_bps: _Optional[int] = ..., max_slippage_price: _Optional[str] = ..., limit_price: _Optional[str] = ...) -> None: ...

class TriggerChangePreview(_message.Message):
    __slots__ = ("trigger_id", "symbol_id", "symbol", "base_asset", "quote_asset", "type", "side", "quantity", "action", "before", "after", "reference_price", "direction", "reserve_increase", "reserve_release", "fires_on_resume")
    TRIGGER_ID_FIELD_NUMBER: _ClassVar[int]
    SYMBOL_ID_FIELD_NUMBER: _ClassVar[int]
    SYMBOL_FIELD_NUMBER: _ClassVar[int]
    BASE_ASSET_FIELD_NUMBER: _ClassVar[int]
    QUOTE_ASSET_FIELD_NUMBER: _ClassVar[int]
    TYPE_FIELD_NUMBER: _ClassVar[int]
    SIDE_FIELD_NUMBER: _ClassVar[int]
    QUANTITY_FIELD_NUMBER: _ClassVar[int]
    ACTION_FIELD_NUMBER: _ClassVar[int]
    BEFORE_FIELD_NUMBER: _ClassVar[int]
    AFTER_FIELD_NUMBER: _ClassVar[int]
    REFERENCE_PRICE_FIELD_NUMBER: _ClassVar[int]
    DIRECTION_FIELD_NUMBER: _ClassVar[int]
    RESERVE_INCREASE_FIELD_NUMBER: _ClassVar[int]
    RESERVE_RELEASE_FIELD_NUMBER: _ClassVar[int]
    FIRES_ON_RESUME_FIELD_NUMBER: _ClassVar[int]
    trigger_id: int
    symbol_id: int
    symbol: str
    base_asset: str
    quote_asset: str
    type: _triggers_pb2.TriggerType
    side: _orders_pb2.Side
    quantity: str
    action: TriggerChangeAction
    before: TriggerSettings
    after: TriggerSettings
    reference_price: ReferencePrice
    direction: TriggerDirection
    reserve_increase: str
    reserve_release: str
    fires_on_resume: bool
    def __init__(self, trigger_id: _Optional[int] = ..., symbol_id: _Optional[int] = ..., symbol: _Optional[str] = ..., base_asset: _Optional[str] = ..., quote_asset: _Optional[str] = ..., type: _Optional[_Union[_triggers_pb2.TriggerType, str]] = ..., side: _Optional[_Union[_orders_pb2.Side, str]] = ..., quantity: _Optional[str] = ..., action: _Optional[_Union[TriggerChangeAction, str]] = ..., before: _Optional[_Union[TriggerSettings, _Mapping]] = ..., after: _Optional[_Union[TriggerSettings, _Mapping]] = ..., reference_price: _Optional[_Union[ReferencePrice, _Mapping]] = ..., direction: _Optional[_Union[TriggerDirection, str]] = ..., reserve_increase: _Optional[str] = ..., reserve_release: _Optional[str] = ..., fires_on_resume: _Optional[bool] = ...) -> None: ...

class ApprovalRequested(_message.Message):
    __slots__ = ("approval_id", "summary", "expires_at", "parameters", "account_id", "order_preview", "cancel_orders", "order_change", "trigger_change", "place_orders", "swap", "cancel_trigger", "cancel_triggers")
    APPROVAL_ID_FIELD_NUMBER: _ClassVar[int]
    SUMMARY_FIELD_NUMBER: _ClassVar[int]
    EXPIRES_AT_FIELD_NUMBER: _ClassVar[int]
    PARAMETERS_FIELD_NUMBER: _ClassVar[int]
    ACCOUNT_ID_FIELD_NUMBER: _ClassVar[int]
    ORDER_PREVIEW_FIELD_NUMBER: _ClassVar[int]
    CANCEL_ORDERS_FIELD_NUMBER: _ClassVar[int]
    ORDER_CHANGE_FIELD_NUMBER: _ClassVar[int]
    TRIGGER_CHANGE_FIELD_NUMBER: _ClassVar[int]
    PLACE_ORDERS_FIELD_NUMBER: _ClassVar[int]
    SWAP_FIELD_NUMBER: _ClassVar[int]
    CANCEL_TRIGGER_FIELD_NUMBER: _ClassVar[int]
    CANCEL_TRIGGERS_FIELD_NUMBER: _ClassVar[int]
    approval_id: int
    summary: str
    expires_at: _timestamp_pb2.Timestamp
    parameters: _containers.RepeatedCompositeFieldContainer[ApprovalParameter]
    account_id: int
    order_preview: OrderPreview
    cancel_orders: CancelOrdersPreview
    order_change: OrderChangePreview
    trigger_change: TriggerChangePreview
    place_orders: PlaceOrdersPreview
    swap: SwapPreview
    cancel_trigger: CancelTriggerPreview
    cancel_triggers: CancelTriggersPreview
    def __init__(self, approval_id: _Optional[int] = ..., summary: _Optional[str] = ..., expires_at: _Optional[_Union[datetime.datetime, _timestamp_pb2.Timestamp, _Mapping]] = ..., parameters: _Optional[_Iterable[_Union[ApprovalParameter, _Mapping]]] = ..., account_id: _Optional[int] = ..., order_preview: _Optional[_Union[OrderPreview, _Mapping]] = ..., cancel_orders: _Optional[_Union[CancelOrdersPreview, _Mapping]] = ..., order_change: _Optional[_Union[OrderChangePreview, _Mapping]] = ..., trigger_change: _Optional[_Union[TriggerChangePreview, _Mapping]] = ..., place_orders: _Optional[_Union[PlaceOrdersPreview, _Mapping]] = ..., swap: _Optional[_Union[SwapPreview, _Mapping]] = ..., cancel_trigger: _Optional[_Union[CancelTriggerPreview, _Mapping]] = ..., cancel_triggers: _Optional[_Union[CancelTriggersPreview, _Mapping]] = ...) -> None: ...

class ApprovalResolved(_message.Message):
    __slots__ = ("approval_id", "status")
    APPROVAL_ID_FIELD_NUMBER: _ClassVar[int]
    STATUS_FIELD_NUMBER: _ClassVar[int]
    approval_id: int
    status: ApprovalStatus
    def __init__(self, approval_id: _Optional[int] = ..., status: _Optional[_Union[ApprovalStatus, str]] = ...) -> None: ...

class UiSnapshot(_message.Message):
    __slots__ = ()
    def __init__(self) -> None: ...

class UiQuery(_message.Message):
    __slots__ = ("text", "within", "kind", "closed")
    TEXT_FIELD_NUMBER: _ClassVar[int]
    WITHIN_FIELD_NUMBER: _ClassVar[int]
    KIND_FIELD_NUMBER: _ClassVar[int]
    CLOSED_FIELD_NUMBER: _ClassVar[int]
    FROM_FIELD_NUMBER: _ClassVar[int]
    text: str
    within: str
    kind: str
    closed: bool
    def __init__(self, text: _Optional[str] = ..., within: _Optional[str] = ..., kind: _Optional[str] = ..., closed: _Optional[bool] = ..., **kwargs) -> None: ...

class UiOpenDestination(_message.Message):
    __slots__ = ("destination_id",)
    DESTINATION_ID_FIELD_NUMBER: _ClassVar[int]
    destination_id: str
    def __init__(self, destination_id: _Optional[str] = ...) -> None: ...

class UiStep(_message.Message):
    __slots__ = ("ref", "action", "args")
    REF_FIELD_NUMBER: _ClassVar[int]
    ACTION_FIELD_NUMBER: _ClassVar[int]
    ARGS_FIELD_NUMBER: _ClassVar[int]
    ref: str
    action: str
    args: _struct_pb2.ListValue
    def __init__(self, ref: _Optional[str] = ..., action: _Optional[str] = ..., args: _Optional[_Union[_struct_pb2.ListValue, _Mapping]] = ...) -> None: ...

class UiAct(_message.Message):
    __slots__ = ("steps",)
    STEPS_FIELD_NUMBER: _ClassVar[int]
    steps: _containers.RepeatedCompositeFieldContainer[UiStep]
    def __init__(self, steps: _Optional[_Iterable[_Union[UiStep, _Mapping]]] = ...) -> None: ...

class UiToolRequested(_message.Message):
    __slots__ = ("tool_call_id", "client_session_id", "expires_at", "snapshot", "query", "open_destination", "act")
    TOOL_CALL_ID_FIELD_NUMBER: _ClassVar[int]
    CLIENT_SESSION_ID_FIELD_NUMBER: _ClassVar[int]
    EXPIRES_AT_FIELD_NUMBER: _ClassVar[int]
    SNAPSHOT_FIELD_NUMBER: _ClassVar[int]
    QUERY_FIELD_NUMBER: _ClassVar[int]
    OPEN_DESTINATION_FIELD_NUMBER: _ClassVar[int]
    ACT_FIELD_NUMBER: _ClassVar[int]
    tool_call_id: str
    client_session_id: str
    expires_at: _timestamp_pb2.Timestamp
    snapshot: UiSnapshot
    query: UiQuery
    open_destination: UiOpenDestination
    act: UiAct
    def __init__(self, tool_call_id: _Optional[str] = ..., client_session_id: _Optional[str] = ..., expires_at: _Optional[_Union[datetime.datetime, _timestamp_pb2.Timestamp, _Mapping]] = ..., snapshot: _Optional[_Union[UiSnapshot, _Mapping]] = ..., query: _Optional[_Union[UiQuery, _Mapping]] = ..., open_destination: _Optional[_Union[UiOpenDestination, _Mapping]] = ..., act: _Optional[_Union[UiAct, _Mapping]] = ...) -> None: ...

class UiToolResolved(_message.Message):
    __slots__ = ("tool_call_id", "status")
    TOOL_CALL_ID_FIELD_NUMBER: _ClassVar[int]
    STATUS_FIELD_NUMBER: _ClassVar[int]
    tool_call_id: str
    status: UiToolStatus
    def __init__(self, tool_call_id: _Optional[str] = ..., status: _Optional[_Union[UiToolStatus, str]] = ...) -> None: ...

class RunCompleted(_message.Message):
    __slots__ = ("usage",)
    USAGE_FIELD_NUMBER: _ClassVar[int]
    usage: Usage
    def __init__(self, usage: _Optional[_Union[Usage, _Mapping]] = ...) -> None: ...

class RunFailed(_message.Message):
    __slots__ = ("category", "message", "usage")
    CATEGORY_FIELD_NUMBER: _ClassVar[int]
    MESSAGE_FIELD_NUMBER: _ClassVar[int]
    USAGE_FIELD_NUMBER: _ClassVar[int]
    category: FailureCategory
    message: str
    usage: Usage
    def __init__(self, category: _Optional[_Union[FailureCategory, str]] = ..., message: _Optional[str] = ..., usage: _Optional[_Union[Usage, _Mapping]] = ...) -> None: ...

class RunEvent(_message.Message):
    __slots__ = ("seq", "created_at", "text_delta", "discard_partial", "tool_started", "tool_finished", "skill_loaded", "subagent_started", "subagent_finished", "approval_requested", "approval_resolved", "view", "run_completed", "run_failed", "memories_recalled", "destinations_suggested", "display_setting_action", "ui_tool_requested", "ui_tool_resolved", "choices_offered")
    SEQ_FIELD_NUMBER: _ClassVar[int]
    CREATED_AT_FIELD_NUMBER: _ClassVar[int]
    TEXT_DELTA_FIELD_NUMBER: _ClassVar[int]
    DISCARD_PARTIAL_FIELD_NUMBER: _ClassVar[int]
    TOOL_STARTED_FIELD_NUMBER: _ClassVar[int]
    TOOL_FINISHED_FIELD_NUMBER: _ClassVar[int]
    SKILL_LOADED_FIELD_NUMBER: _ClassVar[int]
    SUBAGENT_STARTED_FIELD_NUMBER: _ClassVar[int]
    SUBAGENT_FINISHED_FIELD_NUMBER: _ClassVar[int]
    APPROVAL_REQUESTED_FIELD_NUMBER: _ClassVar[int]
    APPROVAL_RESOLVED_FIELD_NUMBER: _ClassVar[int]
    VIEW_FIELD_NUMBER: _ClassVar[int]
    RUN_COMPLETED_FIELD_NUMBER: _ClassVar[int]
    RUN_FAILED_FIELD_NUMBER: _ClassVar[int]
    MEMORIES_RECALLED_FIELD_NUMBER: _ClassVar[int]
    DESTINATIONS_SUGGESTED_FIELD_NUMBER: _ClassVar[int]
    DISPLAY_SETTING_ACTION_FIELD_NUMBER: _ClassVar[int]
    UI_TOOL_REQUESTED_FIELD_NUMBER: _ClassVar[int]
    UI_TOOL_RESOLVED_FIELD_NUMBER: _ClassVar[int]
    CHOICES_OFFERED_FIELD_NUMBER: _ClassVar[int]
    seq: int
    created_at: _timestamp_pb2.Timestamp
    text_delta: TextDelta
    discard_partial: DiscardPartial
    tool_started: ToolStarted
    tool_finished: ToolFinished
    skill_loaded: SkillLoaded
    subagent_started: SubagentStarted
    subagent_finished: SubagentFinished
    approval_requested: ApprovalRequested
    approval_resolved: ApprovalResolved
    view: View
    run_completed: RunCompleted
    run_failed: RunFailed
    memories_recalled: MemoriesRecalled
    destinations_suggested: DestinationsSuggested
    display_setting_action: DisplaySettingAction
    ui_tool_requested: UiToolRequested
    ui_tool_resolved: UiToolResolved
    choices_offered: ChoicesOffered
    def __init__(self, seq: _Optional[int] = ..., created_at: _Optional[_Union[datetime.datetime, _timestamp_pb2.Timestamp, _Mapping]] = ..., text_delta: _Optional[_Union[TextDelta, _Mapping]] = ..., discard_partial: _Optional[_Union[DiscardPartial, _Mapping]] = ..., tool_started: _Optional[_Union[ToolStarted, _Mapping]] = ..., tool_finished: _Optional[_Union[ToolFinished, _Mapping]] = ..., skill_loaded: _Optional[_Union[SkillLoaded, _Mapping]] = ..., subagent_started: _Optional[_Union[SubagentStarted, _Mapping]] = ..., subagent_finished: _Optional[_Union[SubagentFinished, _Mapping]] = ..., approval_requested: _Optional[_Union[ApprovalRequested, _Mapping]] = ..., approval_resolved: _Optional[_Union[ApprovalResolved, _Mapping]] = ..., view: _Optional[_Union[View, _Mapping]] = ..., run_completed: _Optional[_Union[RunCompleted, _Mapping]] = ..., run_failed: _Optional[_Union[RunFailed, _Mapping]] = ..., memories_recalled: _Optional[_Union[MemoriesRecalled, _Mapping]] = ..., destinations_suggested: _Optional[_Union[DestinationsSuggested, _Mapping]] = ..., display_setting_action: _Optional[_Union[DisplaySettingAction, _Mapping]] = ..., ui_tool_requested: _Optional[_Union[UiToolRequested, _Mapping]] = ..., ui_tool_resolved: _Optional[_Union[UiToolResolved, _Mapping]] = ..., choices_offered: _Optional[_Union[ChoicesOffered, _Mapping]] = ...) -> None: ...

class AssistantKey(_message.Message):
    __slots__ = ("subaccount_id", "key_id", "public_key_ed25519", "state", "label")
    SUBACCOUNT_ID_FIELD_NUMBER: _ClassVar[int]
    KEY_ID_FIELD_NUMBER: _ClassVar[int]
    PUBLIC_KEY_ED25519_FIELD_NUMBER: _ClassVar[int]
    STATE_FIELD_NUMBER: _ClassVar[int]
    LABEL_FIELD_NUMBER: _ClassVar[int]
    subaccount_id: int
    key_id: str
    public_key_ed25519: bytes
    state: AssistantKeyState
    label: str
    def __init__(self, subaccount_id: _Optional[int] = ..., key_id: _Optional[str] = ..., public_key_ed25519: _Optional[bytes] = ..., state: _Optional[_Union[AssistantKeyState, str]] = ..., label: _Optional[str] = ...) -> None: ...

class ModelKey(_message.Message):
    __slots__ = ("suffix", "added_at", "last_check", "checked_at")
    SUFFIX_FIELD_NUMBER: _ClassVar[int]
    ADDED_AT_FIELD_NUMBER: _ClassVar[int]
    LAST_CHECK_FIELD_NUMBER: _ClassVar[int]
    CHECKED_AT_FIELD_NUMBER: _ClassVar[int]
    suffix: str
    added_at: _timestamp_pb2.Timestamp
    last_check: ModelKeyCheck
    checked_at: _timestamp_pb2.Timestamp
    def __init__(self, suffix: _Optional[str] = ..., added_at: _Optional[_Union[datetime.datetime, _timestamp_pb2.Timestamp, _Mapping]] = ..., last_check: _Optional[_Union[ModelKeyCheck, str]] = ..., checked_at: _Optional[_Union[datetime.datetime, _timestamp_pb2.Timestamp, _Mapping]] = ...) -> None: ...

class AssistantKeyAccount(_message.Message):
    __slots__ = ("subaccount_id",)
    SUBACCOUNT_ID_FIELD_NUMBER: _ClassVar[int]
    subaccount_id: int
    def __init__(self, subaccount_id: _Optional[int] = ...) -> None: ...

class PreparedAssistantKey(_message.Message):
    __slots__ = ("subaccount_id", "public_key_ed25519", "registration_proof", "registration_deadline")
    SUBACCOUNT_ID_FIELD_NUMBER: _ClassVar[int]
    PUBLIC_KEY_ED25519_FIELD_NUMBER: _ClassVar[int]
    REGISTRATION_PROOF_FIELD_NUMBER: _ClassVar[int]
    REGISTRATION_DEADLINE_FIELD_NUMBER: _ClassVar[int]
    subaccount_id: int
    public_key_ed25519: bytes
    registration_proof: bytes
    registration_deadline: _timestamp_pb2.Timestamp
    def __init__(self, subaccount_id: _Optional[int] = ..., public_key_ed25519: _Optional[bytes] = ..., registration_proof: _Optional[bytes] = ..., registration_deadline: _Optional[_Union[datetime.datetime, _timestamp_pb2.Timestamp, _Mapping]] = ...) -> None: ...

class Destination(_message.Message):
    __slots__ = ("id", "title", "description", "assistant_may_open")
    ID_FIELD_NUMBER: _ClassVar[int]
    TITLE_FIELD_NUMBER: _ClassVar[int]
    DESCRIPTION_FIELD_NUMBER: _ClassVar[int]
    ASSISTANT_MAY_OPEN_FIELD_NUMBER: _ClassVar[int]
    id: str
    title: str
    description: str
    assistant_may_open: bool
    def __init__(self, id: _Optional[str] = ..., title: _Optional[str] = ..., description: _Optional[str] = ..., assistant_may_open: _Optional[bool] = ...) -> None: ...

class CurrentPage(_message.Message):
    __slots__ = ("destination_id", "route", "title")
    DESTINATION_ID_FIELD_NUMBER: _ClassVar[int]
    ROUTE_FIELD_NUMBER: _ClassVar[int]
    TITLE_FIELD_NUMBER: _ClassVar[int]
    destination_id: str
    route: str
    title: str
    def __init__(self, destination_id: _Optional[str] = ..., route: _Optional[str] = ..., title: _Optional[str] = ...) -> None: ...

class Subject(_message.Message):
    __slots__ = ("strategy",)
    STRATEGY_FIELD_NUMBER: _ClassVar[int]
    strategy: StrategySubject
    def __init__(self, strategy: _Optional[_Union[StrategySubject, _Mapping]] = ...) -> None: ...

class StrategySubject(_message.Message):
    __slots__ = ("strategy_id",)
    STRATEGY_ID_FIELD_NUMBER: _ClassVar[int]
    strategy_id: int
    def __init__(self, strategy_id: _Optional[int] = ...) -> None: ...

class SendMessageRequest(_message.Message):
    __slots__ = ("conversation_id", "text", "idempotency_key", "subaccount_id", "destinations", "page", "display_settings", "account_selection", "expected_latest_run_id", "images", "subject", "ui_tools", "client_session_id")
    CONVERSATION_ID_FIELD_NUMBER: _ClassVar[int]
    TEXT_FIELD_NUMBER: _ClassVar[int]
    IDEMPOTENCY_KEY_FIELD_NUMBER: _ClassVar[int]
    SUBACCOUNT_ID_FIELD_NUMBER: _ClassVar[int]
    DESTINATIONS_FIELD_NUMBER: _ClassVar[int]
    PAGE_FIELD_NUMBER: _ClassVar[int]
    DISPLAY_SETTINGS_FIELD_NUMBER: _ClassVar[int]
    ACCOUNT_SELECTION_FIELD_NUMBER: _ClassVar[int]
    EXPECTED_LATEST_RUN_ID_FIELD_NUMBER: _ClassVar[int]
    IMAGES_FIELD_NUMBER: _ClassVar[int]
    SUBJECT_FIELD_NUMBER: _ClassVar[int]
    UI_TOOLS_FIELD_NUMBER: _ClassVar[int]
    CLIENT_SESSION_ID_FIELD_NUMBER: _ClassVar[int]
    conversation_id: int
    text: str
    idempotency_key: str
    subaccount_id: int
    destinations: _containers.RepeatedCompositeFieldContainer[Destination]
    page: CurrentPage
    display_settings: _containers.RepeatedScalarFieldContainer[DisplaySetting]
    account_selection: AccountSelection
    expected_latest_run_id: int
    images: _containers.RepeatedCompositeFieldContainer[ImageAttachment]
    subject: Subject
    ui_tools: _containers.RepeatedScalarFieldContainer[UiTool]
    client_session_id: str
    def __init__(self, conversation_id: _Optional[int] = ..., text: _Optional[str] = ..., idempotency_key: _Optional[str] = ..., subaccount_id: _Optional[int] = ..., destinations: _Optional[_Iterable[_Union[Destination, _Mapping]]] = ..., page: _Optional[_Union[CurrentPage, _Mapping]] = ..., display_settings: _Optional[_Iterable[_Union[DisplaySetting, str]]] = ..., account_selection: _Optional[_Union[AccountSelection, str]] = ..., expected_latest_run_id: _Optional[int] = ..., images: _Optional[_Iterable[_Union[ImageAttachment, _Mapping]]] = ..., subject: _Optional[_Union[Subject, _Mapping]] = ..., ui_tools: _Optional[_Iterable[_Union[UiTool, str]]] = ..., client_session_id: _Optional[str] = ...) -> None: ...

class SendMessageResponse(_message.Message):
    __slots__ = ("run_id", "conversation_id")
    RUN_ID_FIELD_NUMBER: _ClassVar[int]
    CONVERSATION_ID_FIELD_NUMBER: _ClassVar[int]
    run_id: int
    conversation_id: int
    def __init__(self, run_id: _Optional[int] = ..., conversation_id: _Optional[int] = ...) -> None: ...

class WatchRunRequest(_message.Message):
    __slots__ = ("run_id", "after_seq")
    RUN_ID_FIELD_NUMBER: _ClassVar[int]
    AFTER_SEQ_FIELD_NUMBER: _ClassVar[int]
    run_id: int
    after_seq: int
    def __init__(self, run_id: _Optional[int] = ..., after_seq: _Optional[int] = ...) -> None: ...

class WatchRunResponse(_message.Message):
    __slots__ = ("event",)
    EVENT_FIELD_NUMBER: _ClassVar[int]
    event: RunEvent
    def __init__(self, event: _Optional[_Union[RunEvent, _Mapping]] = ...) -> None: ...

class CancelRunRequest(_message.Message):
    __slots__ = ("run_id",)
    RUN_ID_FIELD_NUMBER: _ClassVar[int]
    run_id: int
    def __init__(self, run_id: _Optional[int] = ...) -> None: ...

class CancelRunResponse(_message.Message):
    __slots__ = ()
    def __init__(self) -> None: ...

class DecideApprovalRequest(_message.Message):
    __slots__ = ("approval_id", "decision")
    APPROVAL_ID_FIELD_NUMBER: _ClassVar[int]
    DECISION_FIELD_NUMBER: _ClassVar[int]
    approval_id: int
    decision: ApprovalDecision
    def __init__(self, approval_id: _Optional[int] = ..., decision: _Optional[_Union[ApprovalDecision, str]] = ...) -> None: ...

class DecideApprovalResponse(_message.Message):
    __slots__ = ("status",)
    STATUS_FIELD_NUMBER: _ClassVar[int]
    status: ApprovalStatus
    def __init__(self, status: _Optional[_Union[ApprovalStatus, str]] = ...) -> None: ...

class SubmitUiToolResultRequest(_message.Message):
    __slots__ = ("run_id", "tool_call_id", "client_session_id", "outcome", "result", "error_message", "page")
    RUN_ID_FIELD_NUMBER: _ClassVar[int]
    TOOL_CALL_ID_FIELD_NUMBER: _ClassVar[int]
    CLIENT_SESSION_ID_FIELD_NUMBER: _ClassVar[int]
    OUTCOME_FIELD_NUMBER: _ClassVar[int]
    RESULT_FIELD_NUMBER: _ClassVar[int]
    ERROR_MESSAGE_FIELD_NUMBER: _ClassVar[int]
    PAGE_FIELD_NUMBER: _ClassVar[int]
    run_id: int
    tool_call_id: str
    client_session_id: str
    outcome: UiToolStatus
    result: _struct_pb2.Struct
    error_message: str
    page: CurrentPage
    def __init__(self, run_id: _Optional[int] = ..., tool_call_id: _Optional[str] = ..., client_session_id: _Optional[str] = ..., outcome: _Optional[_Union[UiToolStatus, str]] = ..., result: _Optional[_Union[_struct_pb2.Struct, _Mapping]] = ..., error_message: _Optional[str] = ..., page: _Optional[_Union[CurrentPage, _Mapping]] = ...) -> None: ...

class SubmitUiToolResultResponse(_message.Message):
    __slots__ = ("status",)
    STATUS_FIELD_NUMBER: _ClassVar[int]
    status: UiToolStatus
    def __init__(self, status: _Optional[_Union[UiToolStatus, str]] = ...) -> None: ...

class ListConversationsRequest(_message.Message):
    __slots__ = ("limit", "page_token", "subject")
    LIMIT_FIELD_NUMBER: _ClassVar[int]
    PAGE_TOKEN_FIELD_NUMBER: _ClassVar[int]
    SUBJECT_FIELD_NUMBER: _ClassVar[int]
    limit: int
    page_token: str
    subject: Subject
    def __init__(self, limit: _Optional[int] = ..., page_token: _Optional[str] = ..., subject: _Optional[_Union[Subject, _Mapping]] = ...) -> None: ...

class ListConversationsResponse(_message.Message):
    __slots__ = ("conversations", "next_page_token")
    CONVERSATIONS_FIELD_NUMBER: _ClassVar[int]
    NEXT_PAGE_TOKEN_FIELD_NUMBER: _ClassVar[int]
    conversations: _containers.RepeatedCompositeFieldContainer[Conversation]
    next_page_token: str
    def __init__(self, conversations: _Optional[_Iterable[_Union[Conversation, _Mapping]]] = ..., next_page_token: _Optional[str] = ...) -> None: ...

class ListMessagesRequest(_message.Message):
    __slots__ = ("conversation_id", "limit", "page_token")
    CONVERSATION_ID_FIELD_NUMBER: _ClassVar[int]
    LIMIT_FIELD_NUMBER: _ClassVar[int]
    PAGE_TOKEN_FIELD_NUMBER: _ClassVar[int]
    conversation_id: int
    limit: int
    page_token: str
    def __init__(self, conversation_id: _Optional[int] = ..., limit: _Optional[int] = ..., page_token: _Optional[str] = ...) -> None: ...

class ListMessagesResponse(_message.Message):
    __slots__ = ("messages", "next_page_token", "last_account", "subject")
    MESSAGES_FIELD_NUMBER: _ClassVar[int]
    NEXT_PAGE_TOKEN_FIELD_NUMBER: _ClassVar[int]
    LAST_ACCOUNT_FIELD_NUMBER: _ClassVar[int]
    SUBJECT_FIELD_NUMBER: _ClassVar[int]
    messages: _containers.RepeatedCompositeFieldContainer[Message]
    next_page_token: str
    last_account: ConversationAccount
    subject: Subject
    def __init__(self, messages: _Optional[_Iterable[_Union[Message, _Mapping]]] = ..., next_page_token: _Optional[str] = ..., last_account: _Optional[_Union[ConversationAccount, _Mapping]] = ..., subject: _Optional[_Union[Subject, _Mapping]] = ...) -> None: ...

class GetMessageImageRequest(_message.Message):
    __slots__ = ("image_id",)
    IMAGE_ID_FIELD_NUMBER: _ClassVar[int]
    image_id: int
    def __init__(self, image_id: _Optional[int] = ...) -> None: ...

class GetMessageImageResponse(_message.Message):
    __slots__ = ("data", "mime_type")
    DATA_FIELD_NUMBER: _ClassVar[int]
    MIME_TYPE_FIELD_NUMBER: _ClassVar[int]
    data: bytes
    mime_type: str
    def __init__(self, data: _Optional[bytes] = ..., mime_type: _Optional[str] = ...) -> None: ...

class ListMemoriesRequest(_message.Message):
    __slots__ = ("limit", "page_token")
    LIMIT_FIELD_NUMBER: _ClassVar[int]
    PAGE_TOKEN_FIELD_NUMBER: _ClassVar[int]
    limit: int
    page_token: str
    def __init__(self, limit: _Optional[int] = ..., page_token: _Optional[str] = ...) -> None: ...

class ListMemoriesResponse(_message.Message):
    __slots__ = ("memories", "next_page_token")
    MEMORIES_FIELD_NUMBER: _ClassVar[int]
    NEXT_PAGE_TOKEN_FIELD_NUMBER: _ClassVar[int]
    memories: _containers.RepeatedCompositeFieldContainer[Memory]
    next_page_token: str
    def __init__(self, memories: _Optional[_Iterable[_Union[Memory, _Mapping]]] = ..., next_page_token: _Optional[str] = ...) -> None: ...

class DeleteMemoryRequest(_message.Message):
    __slots__ = ("memory_id",)
    MEMORY_ID_FIELD_NUMBER: _ClassVar[int]
    memory_id: int
    def __init__(self, memory_id: _Optional[int] = ...) -> None: ...

class DeleteMemoryResponse(_message.Message):
    __slots__ = ()
    def __init__(self) -> None: ...

class PrepareAssistantKeysRequest(_message.Message):
    __slots__ = ("accounts",)
    ACCOUNTS_FIELD_NUMBER: _ClassVar[int]
    accounts: _containers.RepeatedCompositeFieldContainer[AssistantKeyAccount]
    def __init__(self, accounts: _Optional[_Iterable[_Union[AssistantKeyAccount, _Mapping]]] = ...) -> None: ...

class PrepareAssistantKeysResponse(_message.Message):
    __slots__ = ("setup_id", "keys", "expires_at")
    SETUP_ID_FIELD_NUMBER: _ClassVar[int]
    KEYS_FIELD_NUMBER: _ClassVar[int]
    EXPIRES_AT_FIELD_NUMBER: _ClassVar[int]
    setup_id: int
    keys: _containers.RepeatedCompositeFieldContainer[PreparedAssistantKey]
    expires_at: _timestamp_pb2.Timestamp
    def __init__(self, setup_id: _Optional[int] = ..., keys: _Optional[_Iterable[_Union[PreparedAssistantKey, _Mapping]]] = ..., expires_at: _Optional[_Union[datetime.datetime, _timestamp_pb2.Timestamp, _Mapping]] = ...) -> None: ...

class CompleteAssistantKeysRequest(_message.Message):
    __slots__ = ("setup_id",)
    SETUP_ID_FIELD_NUMBER: _ClassVar[int]
    setup_id: int
    def __init__(self, setup_id: _Optional[int] = ...) -> None: ...

class CompleteAssistantKeysResponse(_message.Message):
    __slots__ = ("keys",)
    KEYS_FIELD_NUMBER: _ClassVar[int]
    keys: _containers.RepeatedCompositeFieldContainer[AssistantKey]
    def __init__(self, keys: _Optional[_Iterable[_Union[AssistantKey, _Mapping]]] = ...) -> None: ...

class ListAssistantKeysRequest(_message.Message):
    __slots__ = ("view",)
    VIEW_FIELD_NUMBER: _ClassVar[int]
    view: AssistantKeyView
    def __init__(self, view: _Optional[_Union[AssistantKeyView, str]] = ...) -> None: ...

class ListAssistantKeysResponse(_message.Message):
    __slots__ = ("keys",)
    KEYS_FIELD_NUMBER: _ClassVar[int]
    keys: _containers.RepeatedCompositeFieldContainer[AssistantKey]
    def __init__(self, keys: _Optional[_Iterable[_Union[AssistantKey, _Mapping]]] = ...) -> None: ...

class TelegramApprovalLimits(_message.Message):
    __slots__ = ("per_approval_usd", "daily_usd")
    PER_APPROVAL_USD_FIELD_NUMBER: _ClassVar[int]
    DAILY_USD_FIELD_NUMBER: _ClassVar[int]
    per_approval_usd: str
    daily_usd: str
    def __init__(self, per_approval_usd: _Optional[str] = ..., daily_usd: _Optional[str] = ...) -> None: ...

class GetTelegramApprovalLimitsRequest(_message.Message):
    __slots__ = ()
    def __init__(self) -> None: ...

class GetTelegramApprovalLimitsResponse(_message.Message):
    __slots__ = ("limits", "approved_last_24h_usd", "revision")
    LIMITS_FIELD_NUMBER: _ClassVar[int]
    APPROVED_LAST_24H_USD_FIELD_NUMBER: _ClassVar[int]
    REVISION_FIELD_NUMBER: _ClassVar[int]
    limits: TelegramApprovalLimits
    approved_last_24h_usd: str
    revision: int
    def __init__(self, limits: _Optional[_Union[TelegramApprovalLimits, _Mapping]] = ..., approved_last_24h_usd: _Optional[str] = ..., revision: _Optional[int] = ...) -> None: ...

class SetTelegramApprovalLimitsRequest(_message.Message):
    __slots__ = ("limits", "update_mask", "expected_revision")
    LIMITS_FIELD_NUMBER: _ClassVar[int]
    UPDATE_MASK_FIELD_NUMBER: _ClassVar[int]
    EXPECTED_REVISION_FIELD_NUMBER: _ClassVar[int]
    limits: TelegramApprovalLimits
    update_mask: _field_mask_pb2.FieldMask
    expected_revision: int
    def __init__(self, limits: _Optional[_Union[TelegramApprovalLimits, _Mapping]] = ..., update_mask: _Optional[_Union[_field_mask_pb2.FieldMask, _Mapping]] = ..., expected_revision: _Optional[int] = ...) -> None: ...

class SetTelegramApprovalLimitsResponse(_message.Message):
    __slots__ = ("limits", "revision")
    LIMITS_FIELD_NUMBER: _ClassVar[int]
    REVISION_FIELD_NUMBER: _ClassVar[int]
    limits: TelegramApprovalLimits
    revision: int
    def __init__(self, limits: _Optional[_Union[TelegramApprovalLimits, _Mapping]] = ..., revision: _Optional[int] = ...) -> None: ...

class SetModelKeyRequest(_message.Message):
    __slots__ = ("api_key",)
    API_KEY_FIELD_NUMBER: _ClassVar[int]
    api_key: str
    def __init__(self, api_key: _Optional[str] = ...) -> None: ...

class SetModelKeyResponse(_message.Message):
    __slots__ = ("key",)
    KEY_FIELD_NUMBER: _ClassVar[int]
    key: ModelKey
    def __init__(self, key: _Optional[_Union[ModelKey, _Mapping]] = ...) -> None: ...

class GetModelKeyRequest(_message.Message):
    __slots__ = ()
    def __init__(self) -> None: ...

class GetModelKeyResponse(_message.Message):
    __slots__ = ("key",)
    KEY_FIELD_NUMBER: _ClassVar[int]
    key: ModelKey
    def __init__(self, key: _Optional[_Union[ModelKey, _Mapping]] = ...) -> None: ...

class DeleteModelKeyRequest(_message.Message):
    __slots__ = ()
    def __init__(self) -> None: ...

class DeleteModelKeyResponse(_message.Message):
    __slots__ = ()
    def __init__(self) -> None: ...

class GetUsageRequest(_message.Message):
    __slots__ = ()
    def __init__(self) -> None: ...

class TierCredits(_message.Message):
    __slots__ = ("vip_tier", "daily_free_credits")
    VIP_TIER_FIELD_NUMBER: _ClassVar[int]
    DAILY_FREE_CREDITS_FIELD_NUMBER: _ClassVar[int]
    vip_tier: int
    daily_free_credits: int
    def __init__(self, vip_tier: _Optional[int] = ..., daily_free_credits: _Optional[int] = ...) -> None: ...

class GetUsageResponse(_message.Message):
    __slots__ = ("funding_mode", "vip_tier", "free_credits", "free_credits_used", "free_credits_left", "resets_at", "next_tier")
    FUNDING_MODE_FIELD_NUMBER: _ClassVar[int]
    VIP_TIER_FIELD_NUMBER: _ClassVar[int]
    FREE_CREDITS_FIELD_NUMBER: _ClassVar[int]
    FREE_CREDITS_USED_FIELD_NUMBER: _ClassVar[int]
    FREE_CREDITS_LEFT_FIELD_NUMBER: _ClassVar[int]
    RESETS_AT_FIELD_NUMBER: _ClassVar[int]
    NEXT_TIER_FIELD_NUMBER: _ClassVar[int]
    funding_mode: FundingMode
    vip_tier: int
    free_credits: int
    free_credits_used: int
    free_credits_left: int
    resets_at: _timestamp_pb2.Timestamp
    next_tier: TierCredits
    def __init__(self, funding_mode: _Optional[_Union[FundingMode, str]] = ..., vip_tier: _Optional[int] = ..., free_credits: _Optional[int] = ..., free_credits_used: _Optional[int] = ..., free_credits_left: _Optional[int] = ..., resets_at: _Optional[_Union[datetime.datetime, _timestamp_pb2.Timestamp, _Mapping]] = ..., next_tier: _Optional[_Union[TierCredits, _Mapping]] = ...) -> None: ...
