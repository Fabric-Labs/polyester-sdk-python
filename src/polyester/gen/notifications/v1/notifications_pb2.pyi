import datetime

from polyester.gen.alerts.v1 import price_alerts_pb2 as _price_alerts_pb2
from polyester.gen.auth.v1 import subaccounts_pb2 as _subaccounts_pb2
from polyester.gen.buf.validate import validate_pb2 as _validate_pb2
from google.protobuf import timestamp_pb2 as _timestamp_pb2
from polyester.gen.lending.v1 import lending_pb2 as _lending_pb2
from polyester.gen.lending.v1 import lending_explorer_pb2 as _lending_explorer_pb2
from polyester.gen.orders.v1 import orders_pb2 as _orders_pb2
from polyester.gen.polyester.api import options_pb2 as _options_pb2
from polyester.gen.polyester.type.v1 import auto_withdraw_funds_location_pb2 as _auto_withdraw_funds_location_pb2
from polyester.gen.polyester.type.v1 import u128_pb2 as _u128_pb2
from polyester.gen.strategies.v1 import strategies_pb2 as _strategies_pb2
from polyester.gen.swap.quickswap.v1 import quickswap_broker_pb2 as _quickswap_broker_pb2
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
    NOTIFICATION_NOT_FOUND: _ClassVar[ErrorCode]
    SERVICE_UNAVAILABLE: _ClassVar[ErrorCode]

class NotificationType(int, metaclass=_enum_type_wrapper.EnumTypeWrapper):
    __slots__ = ()
    TYPE_UNSPECIFIED: _ClassVar[NotificationType]
    PRICE_ALERT: _ClassVar[NotificationType]
    TELEGRAM_APPROVAL: _ClassVar[NotificationType]
    BROKER_ALLOWLIST_CHANGE: _ClassVar[NotificationType]
    TELEGRAM_LINKED: _ClassVar[NotificationType]
    ADMIN_KEY_ACTION: _ClassVar[NotificationType]
    AUTO_WITHDRAW_PAYOUT_SENT: _ClassVar[NotificationType]
    AUTO_WITHDRAW_PAYOUT_FAILED: _ClassVar[NotificationType]
    AUTO_WITHDRAW_RULE_PAUSED: _ClassVar[NotificationType]
    AUTO_WITHDRAW_PAYOUT_SKIPPED_INSUFFICIENT_BALANCE: _ClassVar[NotificationType]
    BOT_ORDERS_REFUSED: _ClassVar[NotificationType]
    BOT_ORDERS_RESUMED: _ClassVar[NotificationType]
    BOT_PAUSED: _ClassVar[NotificationType]
    MARGIN_RESTRICTED: _ClassVar[NotificationType]
    LIQUIDATION_STARTED: _ClassVar[NotificationType]
    LIQUIDATION_ENDED: _ClassVar[NotificationType]
    LENDING_POOL_COVERING: _ClassVar[NotificationType]
    BOT_CALLS_FAILING: _ClassVar[NotificationType]
    BOT_CALLS_RECOVERED: _ClassVar[NotificationType]
    BOT_MESSAGE: _ClassVar[NotificationType]

class NotificationCategory(int, metaclass=_enum_type_wrapper.EnumTypeWrapper):
    __slots__ = ()
    CATEGORY_UNSPECIFIED: _ClassVar[NotificationCategory]
    ALERTS: _ClassVar[NotificationCategory]
    SECURITY: _ClassVar[NotificationCategory]
    AUTO_WITHDRAW: _ClassVar[NotificationCategory]
    BOTS: _ClassVar[NotificationCategory]
    LENDING: _ClassVar[NotificationCategory]

class ReadState(int, metaclass=_enum_type_wrapper.EnumTypeWrapper):
    __slots__ = ()
    READ_STATE_UNSPECIFIED: _ClassVar[ReadState]
    UNREAD: _ClassVar[ReadState]
    READ: _ClassVar[ReadState]

class TelegramApprovalAction(int, metaclass=_enum_type_wrapper.EnumTypeWrapper):
    __slots__ = ()
    ACTION_UNSPECIFIED: _ClassVar[TelegramApprovalAction]
    PLACE_ORDER: _ClassVar[TelegramApprovalAction]
    PLACE_ORDERS: _ClassVar[TelegramApprovalAction]
    MODIFY_ORDERS: _ClassVar[TelegramApprovalAction]
    CANCEL_ORDER: _ClassVar[TelegramApprovalAction]
    CANCEL_ALL_ORDERS: _ClassVar[TelegramApprovalAction]
    MODIFY_TRIGGER: _ClassVar[TelegramApprovalAction]
    PAUSE_TRIGGER: _ClassVar[TelegramApprovalAction]
    RESUME_TRIGGER: _ClassVar[TelegramApprovalAction]
    SWAP: _ClassVar[TelegramApprovalAction]
    CONVERT_DUST: _ClassVar[TelegramApprovalAction]
    CANCEL_SWAP: _ClassVar[TelegramApprovalAction]
    STOP_BOT: _ClassVar[TelegramApprovalAction]
    RESUME_BOT: _ClassVar[TelegramApprovalAction]
    RETURN_BOT_FUNDS: _ClassVar[TelegramApprovalAction]
    CLAIM_DAILY_REWARD: _ClassVar[TelegramApprovalAction]

class TelegramApprovalResult(int, metaclass=_enum_type_wrapper.EnumTypeWrapper):
    __slots__ = ()
    RESULT_UNSPECIFIED: _ClassVar[TelegramApprovalResult]
    ACCEPTED: _ClassVar[TelegramApprovalResult]
    PARTLY_ACCEPTED: _ClassVar[TelegramApprovalResult]
    REFUSED: _ClassVar[TelegramApprovalResult]
    NOT_SENT: _ClassVar[TelegramApprovalResult]
    UNCONFIRMED: _ClassVar[TelegramApprovalResult]

class TelegramApprovalNotSentReason(int, metaclass=_enum_type_wrapper.EnumTypeWrapper):
    __slots__ = ()
    REASON_UNSPECIFIED: _ClassVar[TelegramApprovalNotSentReason]
    EXPIRED_BEFORE_SEND: _ClassVar[TelegramApprovalNotSentReason]
    SEND_NOT_STARTED: _ClassVar[TelegramApprovalNotSentReason]
    TRIGGER_CHANGED_BEFORE_SEND: _ClassVar[TelegramApprovalNotSentReason]

class BrokerAllowlistEvent(int, metaclass=_enum_type_wrapper.EnumTypeWrapper):
    __slots__ = ()
    BROKER_ALLOWLIST_EVENT_UNSPECIFIED: _ClassVar[BrokerAllowlistEvent]
    CHANGE_REQUESTED: _ClassVar[BrokerAllowlistEvent]
    CHANGE_APPLIED: _ClassVar[BrokerAllowlistEvent]
    CHANGE_NOT_APPLIED: _ClassVar[BrokerAllowlistEvent]

class BrokerAllowlistAction(int, metaclass=_enum_type_wrapper.EnumTypeWrapper):
    __slots__ = ()
    BROKER_ALLOWLIST_ACTION_UNSPECIFIED: _ClassVar[BrokerAllowlistAction]
    ADD_DESTINATION: _ClassVar[BrokerAllowlistAction]
    REMOVE_DESTINATION: _ClassVar[BrokerAllowlistAction]

class AdminKeyAction(int, metaclass=_enum_type_wrapper.EnumTypeWrapper):
    __slots__ = ()
    ADMIN_KEY_ACTION_UNSPECIFIED: _ClassVar[AdminKeyAction]
    CREATE_API_KEY: _ClassVar[AdminKeyAction]
    UPDATE_API_KEY: _ClassVar[AdminKeyAction]
    DELETE_API_KEY: _ClassVar[AdminKeyAction]
    SET_API_KEY_POLICY: _ClassVar[AdminKeyAction]
    SET_SUBACCOUNT_POLICY: _ClassVar[AdminKeyAction]
    UPDATE_SUBACCOUNT_POLICY: _ClassVar[AdminKeyAction]
ERROR_UNSPECIFIED: ErrorCode
NOTIFICATION_NOT_FOUND: ErrorCode
SERVICE_UNAVAILABLE: ErrorCode
TYPE_UNSPECIFIED: NotificationType
PRICE_ALERT: NotificationType
TELEGRAM_APPROVAL: NotificationType
BROKER_ALLOWLIST_CHANGE: NotificationType
TELEGRAM_LINKED: NotificationType
ADMIN_KEY_ACTION: NotificationType
AUTO_WITHDRAW_PAYOUT_SENT: NotificationType
AUTO_WITHDRAW_PAYOUT_FAILED: NotificationType
AUTO_WITHDRAW_RULE_PAUSED: NotificationType
AUTO_WITHDRAW_PAYOUT_SKIPPED_INSUFFICIENT_BALANCE: NotificationType
BOT_ORDERS_REFUSED: NotificationType
BOT_ORDERS_RESUMED: NotificationType
BOT_PAUSED: NotificationType
MARGIN_RESTRICTED: NotificationType
LIQUIDATION_STARTED: NotificationType
LIQUIDATION_ENDED: NotificationType
LENDING_POOL_COVERING: NotificationType
BOT_CALLS_FAILING: NotificationType
BOT_CALLS_RECOVERED: NotificationType
BOT_MESSAGE: NotificationType
CATEGORY_UNSPECIFIED: NotificationCategory
ALERTS: NotificationCategory
SECURITY: NotificationCategory
AUTO_WITHDRAW: NotificationCategory
BOTS: NotificationCategory
LENDING: NotificationCategory
READ_STATE_UNSPECIFIED: ReadState
UNREAD: ReadState
READ: ReadState
ACTION_UNSPECIFIED: TelegramApprovalAction
PLACE_ORDER: TelegramApprovalAction
PLACE_ORDERS: TelegramApprovalAction
MODIFY_ORDERS: TelegramApprovalAction
CANCEL_ORDER: TelegramApprovalAction
CANCEL_ALL_ORDERS: TelegramApprovalAction
MODIFY_TRIGGER: TelegramApprovalAction
PAUSE_TRIGGER: TelegramApprovalAction
RESUME_TRIGGER: TelegramApprovalAction
SWAP: TelegramApprovalAction
CONVERT_DUST: TelegramApprovalAction
CANCEL_SWAP: TelegramApprovalAction
STOP_BOT: TelegramApprovalAction
RESUME_BOT: TelegramApprovalAction
RETURN_BOT_FUNDS: TelegramApprovalAction
CLAIM_DAILY_REWARD: TelegramApprovalAction
RESULT_UNSPECIFIED: TelegramApprovalResult
ACCEPTED: TelegramApprovalResult
PARTLY_ACCEPTED: TelegramApprovalResult
REFUSED: TelegramApprovalResult
NOT_SENT: TelegramApprovalResult
UNCONFIRMED: TelegramApprovalResult
REASON_UNSPECIFIED: TelegramApprovalNotSentReason
EXPIRED_BEFORE_SEND: TelegramApprovalNotSentReason
SEND_NOT_STARTED: TelegramApprovalNotSentReason
TRIGGER_CHANGED_BEFORE_SEND: TelegramApprovalNotSentReason
BROKER_ALLOWLIST_EVENT_UNSPECIFIED: BrokerAllowlistEvent
CHANGE_REQUESTED: BrokerAllowlistEvent
CHANGE_APPLIED: BrokerAllowlistEvent
CHANGE_NOT_APPLIED: BrokerAllowlistEvent
BROKER_ALLOWLIST_ACTION_UNSPECIFIED: BrokerAllowlistAction
ADD_DESTINATION: BrokerAllowlistAction
REMOVE_DESTINATION: BrokerAllowlistAction
ADMIN_KEY_ACTION_UNSPECIFIED: AdminKeyAction
CREATE_API_KEY: AdminKeyAction
UPDATE_API_KEY: AdminKeyAction
DELETE_API_KEY: AdminKeyAction
SET_API_KEY_POLICY: AdminKeyAction
SET_SUBACCOUNT_POLICY: AdminKeyAction
UPDATE_SUBACCOUNT_POLICY: AdminKeyAction

class ErrorDetail(_message.Message):
    __slots__ = ("code",)
    CODE_FIELD_NUMBER: _ClassVar[int]
    code: ErrorCode
    def __init__(self, code: _Optional[_Union[ErrorCode, str]] = ...) -> None: ...

class Notification(_message.Message):
    __slots__ = ("notification_id", "type", "category", "title", "text", "created_at", "read_at", "price_alert", "telegram_approval", "broker_allowlist", "telegram_link", "admin_key_action", "auto_withdraw", "bot", "margin_restricted", "liquidation_started", "liquidation_ended", "lending_pool_covering")
    NOTIFICATION_ID_FIELD_NUMBER: _ClassVar[int]
    TYPE_FIELD_NUMBER: _ClassVar[int]
    CATEGORY_FIELD_NUMBER: _ClassVar[int]
    TITLE_FIELD_NUMBER: _ClassVar[int]
    TEXT_FIELD_NUMBER: _ClassVar[int]
    CREATED_AT_FIELD_NUMBER: _ClassVar[int]
    READ_AT_FIELD_NUMBER: _ClassVar[int]
    PRICE_ALERT_FIELD_NUMBER: _ClassVar[int]
    TELEGRAM_APPROVAL_FIELD_NUMBER: _ClassVar[int]
    BROKER_ALLOWLIST_FIELD_NUMBER: _ClassVar[int]
    TELEGRAM_LINK_FIELD_NUMBER: _ClassVar[int]
    ADMIN_KEY_ACTION_FIELD_NUMBER: _ClassVar[int]
    AUTO_WITHDRAW_FIELD_NUMBER: _ClassVar[int]
    BOT_FIELD_NUMBER: _ClassVar[int]
    MARGIN_RESTRICTED_FIELD_NUMBER: _ClassVar[int]
    LIQUIDATION_STARTED_FIELD_NUMBER: _ClassVar[int]
    LIQUIDATION_ENDED_FIELD_NUMBER: _ClassVar[int]
    LENDING_POOL_COVERING_FIELD_NUMBER: _ClassVar[int]
    notification_id: int
    type: NotificationType
    category: NotificationCategory
    title: str
    text: str
    created_at: _timestamp_pb2.Timestamp
    read_at: _timestamp_pb2.Timestamp
    price_alert: PriceAlertNotice
    telegram_approval: TelegramApprovalNotice
    broker_allowlist: BrokerAllowlistNotice
    telegram_link: TelegramLinkNotice
    admin_key_action: AdminKeyActionNotice
    auto_withdraw: AutoWithdrawNotice
    bot: BotNotice
    margin_restricted: MarginRestrictedNotice
    liquidation_started: LiquidationStartedNotice
    liquidation_ended: LiquidationEndedNotice
    lending_pool_covering: LendingPoolCoveringNotice
    def __init__(self, notification_id: _Optional[int] = ..., type: _Optional[_Union[NotificationType, str]] = ..., category: _Optional[_Union[NotificationCategory, str]] = ..., title: _Optional[str] = ..., text: _Optional[str] = ..., created_at: _Optional[_Union[datetime.datetime, _timestamp_pb2.Timestamp, _Mapping]] = ..., read_at: _Optional[_Union[datetime.datetime, _timestamp_pb2.Timestamp, _Mapping]] = ..., price_alert: _Optional[_Union[PriceAlertNotice, _Mapping]] = ..., telegram_approval: _Optional[_Union[TelegramApprovalNotice, _Mapping]] = ..., broker_allowlist: _Optional[_Union[BrokerAllowlistNotice, _Mapping]] = ..., telegram_link: _Optional[_Union[TelegramLinkNotice, _Mapping]] = ..., admin_key_action: _Optional[_Union[AdminKeyActionNotice, _Mapping]] = ..., auto_withdraw: _Optional[_Union[AutoWithdrawNotice, _Mapping]] = ..., bot: _Optional[_Union[BotNotice, _Mapping]] = ..., margin_restricted: _Optional[_Union[MarginRestrictedNotice, _Mapping]] = ..., liquidation_started: _Optional[_Union[LiquidationStartedNotice, _Mapping]] = ..., liquidation_ended: _Optional[_Union[LiquidationEndedNotice, _Mapping]] = ..., lending_pool_covering: _Optional[_Union[LendingPoolCoveringNotice, _Mapping]] = ...) -> None: ...

class MarginRestrictedNotice(_message.Message):
    __slots__ = ("trading_account_id", "restricted_at", "worst_case_health_factor")
    TRADING_ACCOUNT_ID_FIELD_NUMBER: _ClassVar[int]
    RESTRICTED_AT_FIELD_NUMBER: _ClassVar[int]
    WORST_CASE_HEALTH_FACTOR_FIELD_NUMBER: _ClassVar[int]
    trading_account_id: int
    restricted_at: _timestamp_pb2.Timestamp
    worst_case_health_factor: str
    def __init__(self, trading_account_id: _Optional[int] = ..., restricted_at: _Optional[_Union[datetime.datetime, _timestamp_pb2.Timestamp, _Mapping]] = ..., worst_case_health_factor: _Optional[str] = ...) -> None: ...

class LiquidationStartedNotice(_message.Message):
    __slots__ = ("trading_account_id", "receipt_id", "started_at", "health_factor")
    TRADING_ACCOUNT_ID_FIELD_NUMBER: _ClassVar[int]
    RECEIPT_ID_FIELD_NUMBER: _ClassVar[int]
    STARTED_AT_FIELD_NUMBER: _ClassVar[int]
    HEALTH_FACTOR_FIELD_NUMBER: _ClassVar[int]
    trading_account_id: int
    receipt_id: int
    started_at: _timestamp_pb2.Timestamp
    health_factor: str
    def __init__(self, trading_account_id: _Optional[int] = ..., receipt_id: _Optional[int] = ..., started_at: _Optional[_Union[datetime.datetime, _timestamp_pb2.Timestamp, _Mapping]] = ..., health_factor: _Optional[str] = ...) -> None: ...

class LiquidationEndedNotice(_message.Message):
    __slots__ = ("trading_account_id", "receipt_id", "ended_at", "end_reason")
    TRADING_ACCOUNT_ID_FIELD_NUMBER: _ClassVar[int]
    RECEIPT_ID_FIELD_NUMBER: _ClassVar[int]
    ENDED_AT_FIELD_NUMBER: _ClassVar[int]
    END_REASON_FIELD_NUMBER: _ClassVar[int]
    trading_account_id: int
    receipt_id: int
    ended_at: _timestamp_pb2.Timestamp
    end_reason: _lending_explorer_pb2.LiquidationEndReason
    def __init__(self, trading_account_id: _Optional[int] = ..., receipt_id: _Optional[int] = ..., ended_at: _Optional[_Union[datetime.datetime, _timestamp_pb2.Timestamp, _Mapping]] = ..., end_reason: _Optional[_Union[_lending_explorer_pb2.LiquidationEndReason, str]] = ...) -> None: ...

class LendingPoolCoveringNotice(_message.Message):
    __slots__ = ("asset_id", "pool_kind", "started_at", "pending_loss_e18")
    ASSET_ID_FIELD_NUMBER: _ClassVar[int]
    POOL_KIND_FIELD_NUMBER: _ClassVar[int]
    STARTED_AT_FIELD_NUMBER: _ClassVar[int]
    PENDING_LOSS_E18_FIELD_NUMBER: _ClassVar[int]
    asset_id: int
    pool_kind: _lending_pb2.PoolKind
    started_at: _timestamp_pb2.Timestamp
    pending_loss_e18: _u128_pb2.U128
    def __init__(self, asset_id: _Optional[int] = ..., pool_kind: _Optional[_Union[_lending_pb2.PoolKind, str]] = ..., started_at: _Optional[_Union[datetime.datetime, _timestamp_pb2.Timestamp, _Mapping]] = ..., pending_loss_e18: _Optional[_Union[_u128_pb2.U128, _Mapping]] = ...) -> None: ...

class PriceAlertNotice(_message.Message):
    __slots__ = ("alert_id", "symbol_id", "direction", "price_source", "price_ticks", "triggered_price_ticks", "triggered_at")
    ALERT_ID_FIELD_NUMBER: _ClassVar[int]
    SYMBOL_ID_FIELD_NUMBER: _ClassVar[int]
    DIRECTION_FIELD_NUMBER: _ClassVar[int]
    PRICE_SOURCE_FIELD_NUMBER: _ClassVar[int]
    PRICE_TICKS_FIELD_NUMBER: _ClassVar[int]
    TRIGGERED_PRICE_TICKS_FIELD_NUMBER: _ClassVar[int]
    TRIGGERED_AT_FIELD_NUMBER: _ClassVar[int]
    alert_id: int
    symbol_id: int
    direction: _price_alerts_pb2.AlertDirection
    price_source: _price_alerts_pb2.AlertPriceSource
    price_ticks: int
    triggered_price_ticks: int
    triggered_at: _timestamp_pb2.Timestamp
    def __init__(self, alert_id: _Optional[int] = ..., symbol_id: _Optional[int] = ..., direction: _Optional[_Union[_price_alerts_pb2.AlertDirection, str]] = ..., price_source: _Optional[_Union[_price_alerts_pb2.AlertPriceSource, str]] = ..., price_ticks: _Optional[int] = ..., triggered_price_ticks: _Optional[int] = ..., triggered_at: _Optional[_Union[datetime.datetime, _timestamp_pb2.Timestamp, _Mapping]] = ...) -> None: ...

class NoticeField(_message.Message):
    __slots__ = ("label", "value", "amount")
    LABEL_FIELD_NUMBER: _ClassVar[int]
    VALUE_FIELD_NUMBER: _ClassVar[int]
    AMOUNT_FIELD_NUMBER: _ClassVar[int]
    label: str
    value: str
    amount: AssetAmount
    def __init__(self, label: _Optional[str] = ..., value: _Optional[str] = ..., amount: _Optional[_Union[AssetAmount, _Mapping]] = ...) -> None: ...

class AssetAmount(_message.Message):
    __slots__ = ("value", "asset")
    VALUE_FIELD_NUMBER: _ClassVar[int]
    ASSET_FIELD_NUMBER: _ClassVar[int]
    value: str
    asset: str
    def __init__(self, value: _Optional[str] = ..., asset: _Optional[str] = ...) -> None: ...

class TelegramApprovalNotice(_message.Message):
    __slots__ = ("approval_id", "action", "account_id", "summary", "parameters", "approved_at", "account_label", "symbol_id", "symbol", "outcome")
    APPROVAL_ID_FIELD_NUMBER: _ClassVar[int]
    ACTION_FIELD_NUMBER: _ClassVar[int]
    ACCOUNT_ID_FIELD_NUMBER: _ClassVar[int]
    SUMMARY_FIELD_NUMBER: _ClassVar[int]
    PARAMETERS_FIELD_NUMBER: _ClassVar[int]
    APPROVED_AT_FIELD_NUMBER: _ClassVar[int]
    ACCOUNT_LABEL_FIELD_NUMBER: _ClassVar[int]
    SYMBOL_ID_FIELD_NUMBER: _ClassVar[int]
    SYMBOL_FIELD_NUMBER: _ClassVar[int]
    OUTCOME_FIELD_NUMBER: _ClassVar[int]
    approval_id: int
    action: TelegramApprovalAction
    account_id: int
    summary: str
    parameters: _containers.RepeatedCompositeFieldContainer[NoticeField]
    approved_at: _timestamp_pb2.Timestamp
    account_label: str
    symbol_id: int
    symbol: str
    outcome: TelegramApprovalOutcome
    def __init__(self, approval_id: _Optional[int] = ..., action: _Optional[_Union[TelegramApprovalAction, str]] = ..., account_id: _Optional[int] = ..., summary: _Optional[str] = ..., parameters: _Optional[_Iterable[_Union[NoticeField, _Mapping]]] = ..., approved_at: _Optional[_Union[datetime.datetime, _timestamp_pb2.Timestamp, _Mapping]] = ..., account_label: _Optional[str] = ..., symbol_id: _Optional[int] = ..., symbol: _Optional[str] = ..., outcome: _Optional[_Union[TelegramApprovalOutcome, _Mapping]] = ...) -> None: ...

class TelegramApprovalOutcomeItem(_message.Message):
    __slots__ = ("client_order_id", "order_id", "reject_reason")
    CLIENT_ORDER_ID_FIELD_NUMBER: _ClassVar[int]
    ORDER_ID_FIELD_NUMBER: _ClassVar[int]
    REJECT_REASON_FIELD_NUMBER: _ClassVar[int]
    client_order_id: str
    order_id: int
    reject_reason: str
    def __init__(self, client_order_id: _Optional[str] = ..., order_id: _Optional[int] = ..., reject_reason: _Optional[str] = ...) -> None: ...

class TelegramApprovalOutcome(_message.Message):
    __slots__ = ("result", "not_sent_reason", "items", "recorded_at")
    RESULT_FIELD_NUMBER: _ClassVar[int]
    NOT_SENT_REASON_FIELD_NUMBER: _ClassVar[int]
    ITEMS_FIELD_NUMBER: _ClassVar[int]
    RECORDED_AT_FIELD_NUMBER: _ClassVar[int]
    result: TelegramApprovalResult
    not_sent_reason: TelegramApprovalNotSentReason
    items: _containers.RepeatedCompositeFieldContainer[TelegramApprovalOutcomeItem]
    recorded_at: _timestamp_pb2.Timestamp
    def __init__(self, result: _Optional[_Union[TelegramApprovalResult, str]] = ..., not_sent_reason: _Optional[_Union[TelegramApprovalNotSentReason, str]] = ..., items: _Optional[_Iterable[_Union[TelegramApprovalOutcomeItem, _Mapping]]] = ..., recorded_at: _Optional[_Union[datetime.datetime, _timestamp_pb2.Timestamp, _Mapping]] = ...) -> None: ...

class BrokerAllowlistNotice(_message.Message):
    __slots__ = ("broker", "vault_account_id", "change_id", "event", "action", "destination_chain_id", "destination_address", "label", "requested_by_account_id", "vault_label", "requested_by_username", "current_state")
    BROKER_FIELD_NUMBER: _ClassVar[int]
    VAULT_ACCOUNT_ID_FIELD_NUMBER: _ClassVar[int]
    CHANGE_ID_FIELD_NUMBER: _ClassVar[int]
    EVENT_FIELD_NUMBER: _ClassVar[int]
    ACTION_FIELD_NUMBER: _ClassVar[int]
    DESTINATION_CHAIN_ID_FIELD_NUMBER: _ClassVar[int]
    DESTINATION_ADDRESS_FIELD_NUMBER: _ClassVar[int]
    LABEL_FIELD_NUMBER: _ClassVar[int]
    REQUESTED_BY_ACCOUNT_ID_FIELD_NUMBER: _ClassVar[int]
    VAULT_LABEL_FIELD_NUMBER: _ClassVar[int]
    REQUESTED_BY_USERNAME_FIELD_NUMBER: _ClassVar[int]
    CURRENT_STATE_FIELD_NUMBER: _ClassVar[int]
    broker: str
    vault_account_id: int
    change_id: int
    event: BrokerAllowlistEvent
    action: BrokerAllowlistAction
    destination_chain_id: int
    destination_address: str
    label: str
    requested_by_account_id: int
    vault_label: str
    requested_by_username: str
    current_state: BrokerAllowlistChangeState
    def __init__(self, broker: _Optional[str] = ..., vault_account_id: _Optional[int] = ..., change_id: _Optional[int] = ..., event: _Optional[_Union[BrokerAllowlistEvent, str]] = ..., action: _Optional[_Union[BrokerAllowlistAction, str]] = ..., destination_chain_id: _Optional[int] = ..., destination_address: _Optional[str] = ..., label: _Optional[str] = ..., requested_by_account_id: _Optional[int] = ..., vault_label: _Optional[str] = ..., requested_by_username: _Optional[str] = ..., current_state: _Optional[_Union[BrokerAllowlistChangeState, _Mapping]] = ...) -> None: ...

class BrokerAllowlistChangeState(_message.Message):
    __slots__ = ("status", "failure", "closed_at", "payable_from")
    STATUS_FIELD_NUMBER: _ClassVar[int]
    FAILURE_FIELD_NUMBER: _ClassVar[int]
    CLOSED_AT_FIELD_NUMBER: _ClassVar[int]
    PAYABLE_FROM_FIELD_NUMBER: _ClassVar[int]
    status: _quickswap_broker_pb2.AllowlistChangeStatus
    failure: _quickswap_broker_pb2.AllowlistChangeFailure
    closed_at: _timestamp_pb2.Timestamp
    payable_from: _timestamp_pb2.Timestamp
    def __init__(self, status: _Optional[_Union[_quickswap_broker_pb2.AllowlistChangeStatus, str]] = ..., failure: _Optional[_Union[_quickswap_broker_pb2.AllowlistChangeFailure, str]] = ..., closed_at: _Optional[_Union[datetime.datetime, _timestamp_pb2.Timestamp, _Mapping]] = ..., payable_from: _Optional[_Union[datetime.datetime, _timestamp_pb2.Timestamp, _Mapping]] = ...) -> None: ...

class AdminKeyActionNotice(_message.Message):
    __slots__ = ("admin_key_id", "action", "key_id", "subaccount_id", "policy_id", "source_ip", "changed_at", "admin_key_label", "key_label", "subaccount_label", "policy_name", "previous_policy_name", "api_key_changes", "policy_changes", "ip_allowlist_added_not_shown", "ip_allowlist_removed_not_shown")
    ADMIN_KEY_ID_FIELD_NUMBER: _ClassVar[int]
    ACTION_FIELD_NUMBER: _ClassVar[int]
    KEY_ID_FIELD_NUMBER: _ClassVar[int]
    SUBACCOUNT_ID_FIELD_NUMBER: _ClassVar[int]
    POLICY_ID_FIELD_NUMBER: _ClassVar[int]
    SOURCE_IP_FIELD_NUMBER: _ClassVar[int]
    CHANGED_AT_FIELD_NUMBER: _ClassVar[int]
    ADMIN_KEY_LABEL_FIELD_NUMBER: _ClassVar[int]
    KEY_LABEL_FIELD_NUMBER: _ClassVar[int]
    SUBACCOUNT_LABEL_FIELD_NUMBER: _ClassVar[int]
    POLICY_NAME_FIELD_NUMBER: _ClassVar[int]
    PREVIOUS_POLICY_NAME_FIELD_NUMBER: _ClassVar[int]
    API_KEY_CHANGES_FIELD_NUMBER: _ClassVar[int]
    POLICY_CHANGES_FIELD_NUMBER: _ClassVar[int]
    IP_ALLOWLIST_ADDED_NOT_SHOWN_FIELD_NUMBER: _ClassVar[int]
    IP_ALLOWLIST_REMOVED_NOT_SHOWN_FIELD_NUMBER: _ClassVar[int]
    admin_key_id: str
    action: AdminKeyAction
    key_id: str
    subaccount_id: int
    policy_id: int
    source_ip: str
    changed_at: _timestamp_pb2.Timestamp
    admin_key_label: str
    key_label: str
    subaccount_label: str
    policy_name: str
    previous_policy_name: str
    api_key_changes: _subaccounts_pb2.ActivityApiKeyDetails
    policy_changes: _subaccounts_pb2.ActivityPolicyDetails
    ip_allowlist_added_not_shown: int
    ip_allowlist_removed_not_shown: int
    def __init__(self, admin_key_id: _Optional[str] = ..., action: _Optional[_Union[AdminKeyAction, str]] = ..., key_id: _Optional[str] = ..., subaccount_id: _Optional[int] = ..., policy_id: _Optional[int] = ..., source_ip: _Optional[str] = ..., changed_at: _Optional[_Union[datetime.datetime, _timestamp_pb2.Timestamp, _Mapping]] = ..., admin_key_label: _Optional[str] = ..., key_label: _Optional[str] = ..., subaccount_label: _Optional[str] = ..., policy_name: _Optional[str] = ..., previous_policy_name: _Optional[str] = ..., api_key_changes: _Optional[_Union[_subaccounts_pb2.ActivityApiKeyDetails, _Mapping]] = ..., policy_changes: _Optional[_Union[_subaccounts_pb2.ActivityPolicyDetails, _Mapping]] = ..., ip_allowlist_added_not_shown: _Optional[int] = ..., ip_allowlist_removed_not_shown: _Optional[int] = ...) -> None: ...

class BotNotice(_message.Message):
    __slots__ = ("bot_id", "bot_name", "subaccount_id", "refusals", "continuing", "resumed_at", "pause_reason", "paused_at", "call_failures", "message", "held_back_messages", "sent_at")
    BOT_ID_FIELD_NUMBER: _ClassVar[int]
    BOT_NAME_FIELD_NUMBER: _ClassVar[int]
    SUBACCOUNT_ID_FIELD_NUMBER: _ClassVar[int]
    REFUSALS_FIELD_NUMBER: _ClassVar[int]
    CONTINUING_FIELD_NUMBER: _ClassVar[int]
    RESUMED_AT_FIELD_NUMBER: _ClassVar[int]
    PAUSE_REASON_FIELD_NUMBER: _ClassVar[int]
    PAUSED_AT_FIELD_NUMBER: _ClassVar[int]
    CALL_FAILURES_FIELD_NUMBER: _ClassVar[int]
    MESSAGE_FIELD_NUMBER: _ClassVar[int]
    HELD_BACK_MESSAGES_FIELD_NUMBER: _ClassVar[int]
    SENT_AT_FIELD_NUMBER: _ClassVar[int]
    bot_id: int
    bot_name: str
    subaccount_id: int
    refusals: BotNoticeRefusals
    continuing: bool
    resumed_at: _timestamp_pb2.Timestamp
    pause_reason: _strategies_pb2.Bot.PauseReason
    paused_at: _timestamp_pb2.Timestamp
    call_failures: BotNoticeCallFailures
    message: str
    held_back_messages: int
    sent_at: _timestamp_pb2.Timestamp
    def __init__(self, bot_id: _Optional[int] = ..., bot_name: _Optional[str] = ..., subaccount_id: _Optional[int] = ..., refusals: _Optional[_Union[BotNoticeRefusals, _Mapping]] = ..., continuing: _Optional[bool] = ..., resumed_at: _Optional[_Union[datetime.datetime, _timestamp_pb2.Timestamp, _Mapping]] = ..., pause_reason: _Optional[_Union[_strategies_pb2.Bot.PauseReason, str]] = ..., paused_at: _Optional[_Union[datetime.datetime, _timestamp_pb2.Timestamp, _Mapping]] = ..., call_failures: _Optional[_Union[BotNoticeCallFailures, _Mapping]] = ..., message: _Optional[str] = ..., held_back_messages: _Optional[int] = ..., sent_at: _Optional[_Union[datetime.datetime, _timestamp_pb2.Timestamp, _Mapping]] = ...) -> None: ...

class BotNoticeCallFailures(_message.Message):
    __slots__ = ("failed_calls", "since", "first_handler", "recovered_at", "latest_error")
    FAILED_CALLS_FIELD_NUMBER: _ClassVar[int]
    SINCE_FIELD_NUMBER: _ClassVar[int]
    FIRST_HANDLER_FIELD_NUMBER: _ClassVar[int]
    RECOVERED_AT_FIELD_NUMBER: _ClassVar[int]
    LATEST_ERROR_FIELD_NUMBER: _ClassVar[int]
    failed_calls: int
    since: _timestamp_pb2.Timestamp
    first_handler: str
    recovered_at: _timestamp_pb2.Timestamp
    latest_error: str
    def __init__(self, failed_calls: _Optional[int] = ..., since: _Optional[_Union[datetime.datetime, _timestamp_pb2.Timestamp, _Mapping]] = ..., first_handler: _Optional[str] = ..., recovered_at: _Optional[_Union[datetime.datetime, _timestamp_pb2.Timestamp, _Mapping]] = ..., latest_error: _Optional[str] = ...) -> None: ...

class BotNoticeRefusals(_message.Message):
    __slots__ = ("refused_orders", "since", "latest_code", "latest_exchange_code", "latest_symbol_id", "latest_symbol", "latest_at")
    REFUSED_ORDERS_FIELD_NUMBER: _ClassVar[int]
    SINCE_FIELD_NUMBER: _ClassVar[int]
    LATEST_CODE_FIELD_NUMBER: _ClassVar[int]
    LATEST_EXCHANGE_CODE_FIELD_NUMBER: _ClassVar[int]
    LATEST_SYMBOL_ID_FIELD_NUMBER: _ClassVar[int]
    LATEST_SYMBOL_FIELD_NUMBER: _ClassVar[int]
    LATEST_AT_FIELD_NUMBER: _ClassVar[int]
    refused_orders: int
    since: _timestamp_pb2.Timestamp
    latest_code: _strategies_pb2.BotRefusalCode
    latest_exchange_code: _orders_pb2.ErrorCode
    latest_symbol_id: int
    latest_symbol: str
    latest_at: _timestamp_pb2.Timestamp
    def __init__(self, refused_orders: _Optional[int] = ..., since: _Optional[_Union[datetime.datetime, _timestamp_pb2.Timestamp, _Mapping]] = ..., latest_code: _Optional[_Union[_strategies_pb2.BotRefusalCode, str]] = ..., latest_exchange_code: _Optional[_Union[_orders_pb2.ErrorCode, str]] = ..., latest_symbol_id: _Optional[int] = ..., latest_symbol: _Optional[str] = ..., latest_at: _Optional[_Union[datetime.datetime, _timestamp_pb2.Timestamp, _Mapping]] = ...) -> None: ...

class ListNotificationsRequest(_message.Message):
    __slots__ = ("categories", "read_state", "start_time", "end_time", "limit", "page_token")
    CATEGORIES_FIELD_NUMBER: _ClassVar[int]
    READ_STATE_FIELD_NUMBER: _ClassVar[int]
    START_TIME_FIELD_NUMBER: _ClassVar[int]
    END_TIME_FIELD_NUMBER: _ClassVar[int]
    LIMIT_FIELD_NUMBER: _ClassVar[int]
    PAGE_TOKEN_FIELD_NUMBER: _ClassVar[int]
    categories: _containers.RepeatedScalarFieldContainer[NotificationCategory]
    read_state: ReadState
    start_time: _timestamp_pb2.Timestamp
    end_time: _timestamp_pb2.Timestamp
    limit: int
    page_token: str
    def __init__(self, categories: _Optional[_Iterable[_Union[NotificationCategory, str]]] = ..., read_state: _Optional[_Union[ReadState, str]] = ..., start_time: _Optional[_Union[datetime.datetime, _timestamp_pb2.Timestamp, _Mapping]] = ..., end_time: _Optional[_Union[datetime.datetime, _timestamp_pb2.Timestamp, _Mapping]] = ..., limit: _Optional[int] = ..., page_token: _Optional[str] = ...) -> None: ...

class ListNotificationsResponse(_message.Message):
    __slots__ = ("notifications", "next_page_token")
    NOTIFICATIONS_FIELD_NUMBER: _ClassVar[int]
    NEXT_PAGE_TOKEN_FIELD_NUMBER: _ClassVar[int]
    notifications: _containers.RepeatedCompositeFieldContainer[Notification]
    next_page_token: str
    def __init__(self, notifications: _Optional[_Iterable[_Union[Notification, _Mapping]]] = ..., next_page_token: _Optional[str] = ...) -> None: ...

class GetNotificationRequest(_message.Message):
    __slots__ = ("notification_id",)
    NOTIFICATION_ID_FIELD_NUMBER: _ClassVar[int]
    notification_id: int
    def __init__(self, notification_id: _Optional[int] = ...) -> None: ...

class GetNotificationResponse(_message.Message):
    __slots__ = ("notification",)
    NOTIFICATION_FIELD_NUMBER: _ClassVar[int]
    notification: Notification
    def __init__(self, notification: _Optional[_Union[Notification, _Mapping]] = ...) -> None: ...

class GetNotificationCountsRequest(_message.Message):
    __slots__ = ()
    def __init__(self) -> None: ...

class TypeCount(_message.Message):
    __slots__ = ("type", "category", "total", "unread")
    TYPE_FIELD_NUMBER: _ClassVar[int]
    CATEGORY_FIELD_NUMBER: _ClassVar[int]
    TOTAL_FIELD_NUMBER: _ClassVar[int]
    UNREAD_FIELD_NUMBER: _ClassVar[int]
    type: NotificationType
    category: NotificationCategory
    total: int
    unread: int
    def __init__(self, type: _Optional[_Union[NotificationType, str]] = ..., category: _Optional[_Union[NotificationCategory, str]] = ..., total: _Optional[int] = ..., unread: _Optional[int] = ...) -> None: ...

class GetNotificationCountsResponse(_message.Message):
    __slots__ = ("total", "unread", "types")
    TOTAL_FIELD_NUMBER: _ClassVar[int]
    UNREAD_FIELD_NUMBER: _ClassVar[int]
    TYPES_FIELD_NUMBER: _ClassVar[int]
    total: int
    unread: int
    types: _containers.RepeatedCompositeFieldContainer[TypeCount]
    def __init__(self, total: _Optional[int] = ..., unread: _Optional[int] = ..., types: _Optional[_Iterable[_Union[TypeCount, _Mapping]]] = ...) -> None: ...

class MarkNotificationsReadRequest(_message.Message):
    __slots__ = ("notification_ids",)
    NOTIFICATION_IDS_FIELD_NUMBER: _ClassVar[int]
    notification_ids: _containers.RepeatedScalarFieldContainer[int]
    def __init__(self, notification_ids: _Optional[_Iterable[int]] = ...) -> None: ...

class MarkNotificationsReadResponse(_message.Message):
    __slots__ = ("changed",)
    CHANGED_FIELD_NUMBER: _ClassVar[int]
    changed: int
    def __init__(self, changed: _Optional[int] = ...) -> None: ...

class MarkNotificationsUnreadRequest(_message.Message):
    __slots__ = ("notification_ids",)
    NOTIFICATION_IDS_FIELD_NUMBER: _ClassVar[int]
    notification_ids: _containers.RepeatedScalarFieldContainer[int]
    def __init__(self, notification_ids: _Optional[_Iterable[int]] = ...) -> None: ...

class MarkNotificationsUnreadResponse(_message.Message):
    __slots__ = ("changed",)
    CHANGED_FIELD_NUMBER: _ClassVar[int]
    changed: int
    def __init__(self, changed: _Optional[int] = ...) -> None: ...

class MarkAllNotificationsReadRequest(_message.Message):
    __slots__ = ("categories", "through_notification_id")
    CATEGORIES_FIELD_NUMBER: _ClassVar[int]
    THROUGH_NOTIFICATION_ID_FIELD_NUMBER: _ClassVar[int]
    categories: _containers.RepeatedScalarFieldContainer[NotificationCategory]
    through_notification_id: int
    def __init__(self, categories: _Optional[_Iterable[_Union[NotificationCategory, str]]] = ..., through_notification_id: _Optional[int] = ...) -> None: ...

class MarkAllNotificationsReadResponse(_message.Message):
    __slots__ = ("changed",)
    CHANGED_FIELD_NUMBER: _ClassVar[int]
    changed: int
    def __init__(self, changed: _Optional[int] = ...) -> None: ...

class AutoWithdrawNotice(_message.Message):
    __slots__ = ("account_id", "subaccount_id", "broker", "rule_id", "rule_version", "run_id", "asset_id", "amount_e18", "destination_chain_id", "destination_address", "tx_hash", "funds_location", "reason", "occurred_at", "rule_name")
    ACCOUNT_ID_FIELD_NUMBER: _ClassVar[int]
    SUBACCOUNT_ID_FIELD_NUMBER: _ClassVar[int]
    BROKER_FIELD_NUMBER: _ClassVar[int]
    RULE_ID_FIELD_NUMBER: _ClassVar[int]
    RULE_VERSION_FIELD_NUMBER: _ClassVar[int]
    RUN_ID_FIELD_NUMBER: _ClassVar[int]
    ASSET_ID_FIELD_NUMBER: _ClassVar[int]
    AMOUNT_E18_FIELD_NUMBER: _ClassVar[int]
    DESTINATION_CHAIN_ID_FIELD_NUMBER: _ClassVar[int]
    DESTINATION_ADDRESS_FIELD_NUMBER: _ClassVar[int]
    TX_HASH_FIELD_NUMBER: _ClassVar[int]
    FUNDS_LOCATION_FIELD_NUMBER: _ClassVar[int]
    REASON_FIELD_NUMBER: _ClassVar[int]
    OCCURRED_AT_FIELD_NUMBER: _ClassVar[int]
    RULE_NAME_FIELD_NUMBER: _ClassVar[int]
    account_id: int
    subaccount_id: int
    broker: str
    rule_id: int
    rule_version: int
    run_id: int
    asset_id: int
    amount_e18: _u128_pb2.U128
    destination_chain_id: int
    destination_address: str
    tx_hash: str
    funds_location: _auto_withdraw_funds_location_pb2.AutoWithdrawFundsLocation
    reason: str
    occurred_at: _timestamp_pb2.Timestamp
    rule_name: str
    def __init__(self, account_id: _Optional[int] = ..., subaccount_id: _Optional[int] = ..., broker: _Optional[str] = ..., rule_id: _Optional[int] = ..., rule_version: _Optional[int] = ..., run_id: _Optional[int] = ..., asset_id: _Optional[int] = ..., amount_e18: _Optional[_Union[_u128_pb2.U128, _Mapping]] = ..., destination_chain_id: _Optional[int] = ..., destination_address: _Optional[str] = ..., tx_hash: _Optional[str] = ..., funds_location: _Optional[_Union[_auto_withdraw_funds_location_pb2.AutoWithdrawFundsLocation, str]] = ..., reason: _Optional[str] = ..., occurred_at: _Optional[_Union[datetime.datetime, _timestamp_pb2.Timestamp, _Mapping]] = ..., rule_name: _Optional[str] = ...) -> None: ...

class TelegramLinkNotice(_message.Message):
    __slots__ = ("linked_at", "telegram_user_id", "telegram_username", "telegram_display_name", "source_ip", "user_agent")
    LINKED_AT_FIELD_NUMBER: _ClassVar[int]
    TELEGRAM_USER_ID_FIELD_NUMBER: _ClassVar[int]
    TELEGRAM_USERNAME_FIELD_NUMBER: _ClassVar[int]
    TELEGRAM_DISPLAY_NAME_FIELD_NUMBER: _ClassVar[int]
    SOURCE_IP_FIELD_NUMBER: _ClassVar[int]
    USER_AGENT_FIELD_NUMBER: _ClassVar[int]
    linked_at: _timestamp_pb2.Timestamp
    telegram_user_id: str
    telegram_username: str
    telegram_display_name: str
    source_ip: str
    user_agent: str
    def __init__(self, linked_at: _Optional[_Union[datetime.datetime, _timestamp_pb2.Timestamp, _Mapping]] = ..., telegram_user_id: _Optional[str] = ..., telegram_username: _Optional[str] = ..., telegram_display_name: _Optional[str] = ..., source_ip: _Optional[str] = ..., user_agent: _Optional[str] = ...) -> None: ...
