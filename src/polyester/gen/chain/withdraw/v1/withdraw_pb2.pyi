import datetime

from polyester.gen.buf.validate import validate_pb2 as _validate_pb2
from polyester.gen.gnostic.openapi.v3 import annotations_pb2 as _annotations_pb2
from polyester.gen.google.api import annotations_pb2 as _annotations_pb2_1
from google.protobuf import timestamp_pb2 as _timestamp_pb2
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
    ERROR_CODE_INVALID_ACTION: _ClassVar[ErrorCode]
    ERROR_CODE_UNSUPPORTED_LEDGER: _ClassVar[ErrorCode]
    ERROR_CODE_UNSUPPORTED_ASSET: _ClassVar[ErrorCode]
    ERROR_CODE_INVALID_AMOUNT: _ClassVar[ErrorCode]
    ERROR_CODE_INVALID_DESTINATION_CHAIN: _ClassVar[ErrorCode]
    ERROR_CODE_INVALID_DESTINATION_ADDRESS: _ClassVar[ErrorCode]
    ERROR_CODE_EXTERNAL_DESTINATION_NOT_WHITELISTED: _ClassVar[ErrorCode]
    ERROR_CODE_INTERNAL_RECIPIENT_NOT_WHITELISTED: _ClassVar[ErrorCode]
    ERROR_CODE_AMOUNT_BELOW_MINIMUM: _ClassVar[ErrorCode]
    ERROR_CODE_AMOUNT_EXCEEDS_SUPPLY: _ClassVar[ErrorCode]
    ERROR_CODE_SOURCE_SMART_ACCOUNT_UNAVAILABLE: _ClassVar[ErrorCode]
    ERROR_CODE_SIGNATURE_REQUIRED: _ClassVar[ErrorCode]
    ERROR_CODE_SIGNATURE_SCHEME_UNSUPPORTED: _ClassVar[ErrorCode]
    ERROR_CODE_SIGNER_WALLET_INVALID: _ClassVar[ErrorCode]
    ERROR_CODE_WALLET_BINDING_INVALID: _ClassVar[ErrorCode]
    ERROR_CODE_WALLET_BINDING_SCOPE_MISMATCH: _ClassVar[ErrorCode]
    ERROR_CODE_WALLET_BINDING_SIGNER_MISMATCH: _ClassVar[ErrorCode]
    ERROR_CODE_API_KEY_NOT_FOUND: _ClassVar[ErrorCode]
    ERROR_CODE_API_KEY_BINDING_INVALID: _ClassVar[ErrorCode]
    ERROR_CODE_API_KEY_BINDING_SCOPE_MISMATCH: _ClassVar[ErrorCode]
    ERROR_CODE_API_KEY_BINDING_PUBLIC_KEY_MISMATCH: _ClassVar[ErrorCode]
    ERROR_CODE_IDEMPOTENCY_CONFLICT: _ClassVar[ErrorCode]
    ERROR_CODE_FUNDS_LOCK_CONFLICT: _ClassVar[ErrorCode]
    ERROR_CODE_CAPITAL_VIEW_UNAVAILABLE: _ClassVar[ErrorCode]
    ERROR_CODE_CHAIN_METADATA_UNAVAILABLE: _ClassVar[ErrorCode]
    ERROR_CODE_FEE_UNAVAILABLE: _ClassVar[ErrorCode]
    ERROR_CODE_SUPPLY_UNAVAILABLE: _ClassVar[ErrorCode]
    ERROR_CODE_STEP_UP_UNAVAILABLE: _ClassVar[ErrorCode]
    ERROR_CODE_DESTINATION_VALIDATION_UNAVAILABLE: _ClassVar[ErrorCode]
    ERROR_CODE_ACCOUNT_SHARD_UNAVAILABLE: _ClassVar[ErrorCode]
    ERROR_CODE_FAILED_PRECONDITION: _ClassVar[ErrorCode]
    ERROR_CODE_NOT_FOUND: _ClassVar[ErrorCode]
    ERROR_CODE_CONFLICT: _ClassVar[ErrorCode]
    ERROR_CODE_INVALID_AUTO_WITHDRAW_SCHEDULE: _ClassVar[ErrorCode]
    ERROR_CODE_AMOUNT_EXCEEDS_ROUTE_PRECISION: _ClassVar[ErrorCode]
    ERROR_CODE_DESTINATION_INVALID: _ClassVar[ErrorCode]
    ERROR_CODE_MIN_AMOUNT_BELOW_FLOOR: _ClassVar[ErrorCode]
    ERROR_CODE_ROUTE_UNSUPPORTED: _ClassVar[ErrorCode]
    ERROR_CODE_VERSION_CONFLICT: _ClassVar[ErrorCode]
    ERROR_CODE_EXTERNAL_DESTINATION_COOLING_DOWN: _ClassVar[ErrorCode]
    ERROR_CODE_ROUTE_SUSPENDED: _ClassVar[ErrorCode]
    ERROR_CODE_DESTINATION_SWAP_DEPOSIT_ADDRESS: _ClassVar[ErrorCode]
    ERROR_CODE_SPOT_TRADING_NOT_PERMITTED: _ClassVar[ErrorCode]
    ERROR_CODE_AUTO_WITHDRAW_RULE_ID_INVALID: _ClassVar[ErrorCode]
    ERROR_CODE_AUTO_WITHDRAW_RULE_NOT_FOUND: _ClassVar[ErrorCode]
    ERROR_CODE_AUTO_WITHDRAW_RULE_DELETED: _ClassVar[ErrorCode]
    ERROR_CODE_AUTO_WITHDRAW_RULE_LIMIT_REACHED: _ClassVar[ErrorCode]
    ERROR_CODE_AUTO_WITHDRAW_RULE_NAME_INVALID: _ClassVar[ErrorCode]
    ERROR_CODE_DUPLICATE_DESTINATION_ASSET: _ClassVar[ErrorCode]
    ERROR_CODE_PAYOUT_MODE_REQUIRED: _ClassVar[ErrorCode]
    ERROR_CODE_SWEEP_MAX_BELOW_MIN: _ClassVar[ErrorCode]
    ERROR_CODE_CONVERSION_SOURCES_REQUIRED: _ClassVar[ErrorCode]
    ERROR_CODE_CONVERSION_SOURCE_INVALID: _ClassVar[ErrorCode]
    ERROR_CODE_UNSUPPORTED_OUTCOME_FILTER: _ClassVar[ErrorCode]
    ERROR_CODE_DUPLICATE_OUTCOME_FILTER: _ClassVar[ErrorCode]
    ERROR_CODE_INVALID_TIME_FORMAT: _ClassVar[ErrorCode]
    ERROR_CODE_INVALID_TIME_WINDOW: _ClassVar[ErrorCode]
    ERROR_CODE_LIMIT_INVALID: _ClassVar[ErrorCode]
    ERROR_CODE_LIMIT_OUT_OF_RANGE: _ClassVar[ErrorCode]
    ERROR_CODE_PAGE_TOKEN_INVALID: _ClassVar[ErrorCode]
    ERROR_CODE_PAGE_TOKEN_MISMATCH: _ClassVar[ErrorCode]
    ERROR_CODE_AUTO_WITHDRAW_RUN_NOT_FOUND: _ClassVar[ErrorCode]
    ERROR_CODE_MIXED_PAYOUT_MODES: _ClassVar[ErrorCode]
    ERROR_CODE_FIXED_AMOUNT_NOT_WHOLE_UNIT: _ClassVar[ErrorCode]
    ERROR_CODE_FIXED_AMOUNT_BELOW_MINIMUM: _ClassVar[ErrorCode]
    ERROR_CODE_FIXED_PAYOUT_IN_CONVERSION_RULE: _ClassVar[ErrorCode]
    ERROR_CODE_CONVERSION_ROUTE_UNSUPPORTED: _ClassVar[ErrorCode]
    ERROR_CODE_CONVERSION_PAYOUT_ASSET_MISMATCH: _ClassVar[ErrorCode]
    ERROR_CODE_FIXED_AMOUNT_EXCEEDS_MAX: _ClassVar[ErrorCode]
    ERROR_CODE_SWEEP_MAX_BELOW_FLOOR: _ClassVar[ErrorCode]
    ERROR_CODE_ENABLED_REQUIRED: _ClassVar[ErrorCode]
    ERROR_CODE_CONVERSION_TWAP_DURATION_INVALID: _ClassVar[ErrorCode]
    ERROR_CODE_EXPECTED_VERSION_INVALID: _ClassVar[ErrorCode]
    ERROR_CODE_OUTPUT_ONLY_FIELD: _ClassVar[ErrorCode]
    ERROR_CODE_CONVERSION_SOURCE_AMOUNT_PRECISION: _ClassVar[ErrorCode]
    ERROR_CODE_DESTINATION_MEMO_INVALID: _ClassVar[ErrorCode]
    ERROR_CODE_DESTINATION_COUNT_INVALID: _ClassVar[ErrorCode]
    ERROR_CODE_AUTO_WITHDRAW_FIELD_INVALID: _ClassVar[ErrorCode]
    ERROR_CODE_ACCOUNT_LIQUIDATING: _ClassVar[ErrorCode]

class TradingWithdrawAction(int, metaclass=_enum_type_wrapper.EnumTypeWrapper):
    __slots__ = ()
    ACTION_UNSPECIFIED: _ClassVar[TradingWithdrawAction]
    TO_FUNDING: _ClassVar[TradingWithdrawAction]
    TO_EXTERNAL_CHAIN: _ClassVar[TradingWithdrawAction]

class WithdrawDestinationValidationCode(int, metaclass=_enum_type_wrapper.EnumTypeWrapper):
    __slots__ = ()
    RESULT_UNSPECIFIED: _ClassVar[WithdrawDestinationValidationCode]
    VALID: _ClassVar[WithdrawDestinationValidationCode]
    INVALID_ADDRESS: _ClassVar[WithdrawDestinationValidationCode]
    UNSUPPORTED_CHAIN: _ClassVar[WithdrawDestinationValidationCode]
    POLYESTER_SMART_ACCOUNT: _ClassVar[WithdrawDestinationValidationCode]
    TOKEN_CONTRACT: _ClassVar[WithdrawDestinationValidationCode]
    DENYLISTED_ADDRESS: _ClassVar[WithdrawDestinationValidationCode]
    SWAP_DEPOSIT_ADDRESS: _ClassVar[WithdrawDestinationValidationCode]

class WalletAssetUnavailableReason(int, metaclass=_enum_type_wrapper.EnumTypeWrapper):
    __slots__ = ()
    UNAVAILABLE_UNSPECIFIED: _ClassVar[WalletAssetUnavailableReason]
    NO_CONTRACT: _ClassVar[WalletAssetUnavailableReason]
    READ_FAILED: _ClassVar[WalletAssetUnavailableReason]
    INVALID_BALANCE: _ClassVar[WalletAssetUnavailableReason]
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
ERROR_CODE_INVALID_ACTION: ErrorCode
ERROR_CODE_UNSUPPORTED_LEDGER: ErrorCode
ERROR_CODE_UNSUPPORTED_ASSET: ErrorCode
ERROR_CODE_INVALID_AMOUNT: ErrorCode
ERROR_CODE_INVALID_DESTINATION_CHAIN: ErrorCode
ERROR_CODE_INVALID_DESTINATION_ADDRESS: ErrorCode
ERROR_CODE_EXTERNAL_DESTINATION_NOT_WHITELISTED: ErrorCode
ERROR_CODE_INTERNAL_RECIPIENT_NOT_WHITELISTED: ErrorCode
ERROR_CODE_AMOUNT_BELOW_MINIMUM: ErrorCode
ERROR_CODE_AMOUNT_EXCEEDS_SUPPLY: ErrorCode
ERROR_CODE_SOURCE_SMART_ACCOUNT_UNAVAILABLE: ErrorCode
ERROR_CODE_SIGNATURE_REQUIRED: ErrorCode
ERROR_CODE_SIGNATURE_SCHEME_UNSUPPORTED: ErrorCode
ERROR_CODE_SIGNER_WALLET_INVALID: ErrorCode
ERROR_CODE_WALLET_BINDING_INVALID: ErrorCode
ERROR_CODE_WALLET_BINDING_SCOPE_MISMATCH: ErrorCode
ERROR_CODE_WALLET_BINDING_SIGNER_MISMATCH: ErrorCode
ERROR_CODE_API_KEY_NOT_FOUND: ErrorCode
ERROR_CODE_API_KEY_BINDING_INVALID: ErrorCode
ERROR_CODE_API_KEY_BINDING_SCOPE_MISMATCH: ErrorCode
ERROR_CODE_API_KEY_BINDING_PUBLIC_KEY_MISMATCH: ErrorCode
ERROR_CODE_IDEMPOTENCY_CONFLICT: ErrorCode
ERROR_CODE_FUNDS_LOCK_CONFLICT: ErrorCode
ERROR_CODE_CAPITAL_VIEW_UNAVAILABLE: ErrorCode
ERROR_CODE_CHAIN_METADATA_UNAVAILABLE: ErrorCode
ERROR_CODE_FEE_UNAVAILABLE: ErrorCode
ERROR_CODE_SUPPLY_UNAVAILABLE: ErrorCode
ERROR_CODE_STEP_UP_UNAVAILABLE: ErrorCode
ERROR_CODE_DESTINATION_VALIDATION_UNAVAILABLE: ErrorCode
ERROR_CODE_ACCOUNT_SHARD_UNAVAILABLE: ErrorCode
ERROR_CODE_FAILED_PRECONDITION: ErrorCode
ERROR_CODE_NOT_FOUND: ErrorCode
ERROR_CODE_CONFLICT: ErrorCode
ERROR_CODE_INVALID_AUTO_WITHDRAW_SCHEDULE: ErrorCode
ERROR_CODE_AMOUNT_EXCEEDS_ROUTE_PRECISION: ErrorCode
ERROR_CODE_DESTINATION_INVALID: ErrorCode
ERROR_CODE_MIN_AMOUNT_BELOW_FLOOR: ErrorCode
ERROR_CODE_ROUTE_UNSUPPORTED: ErrorCode
ERROR_CODE_VERSION_CONFLICT: ErrorCode
ERROR_CODE_EXTERNAL_DESTINATION_COOLING_DOWN: ErrorCode
ERROR_CODE_ROUTE_SUSPENDED: ErrorCode
ERROR_CODE_DESTINATION_SWAP_DEPOSIT_ADDRESS: ErrorCode
ERROR_CODE_SPOT_TRADING_NOT_PERMITTED: ErrorCode
ERROR_CODE_AUTO_WITHDRAW_RULE_ID_INVALID: ErrorCode
ERROR_CODE_AUTO_WITHDRAW_RULE_NOT_FOUND: ErrorCode
ERROR_CODE_AUTO_WITHDRAW_RULE_DELETED: ErrorCode
ERROR_CODE_AUTO_WITHDRAW_RULE_LIMIT_REACHED: ErrorCode
ERROR_CODE_AUTO_WITHDRAW_RULE_NAME_INVALID: ErrorCode
ERROR_CODE_DUPLICATE_DESTINATION_ASSET: ErrorCode
ERROR_CODE_PAYOUT_MODE_REQUIRED: ErrorCode
ERROR_CODE_SWEEP_MAX_BELOW_MIN: ErrorCode
ERROR_CODE_CONVERSION_SOURCES_REQUIRED: ErrorCode
ERROR_CODE_CONVERSION_SOURCE_INVALID: ErrorCode
ERROR_CODE_UNSUPPORTED_OUTCOME_FILTER: ErrorCode
ERROR_CODE_DUPLICATE_OUTCOME_FILTER: ErrorCode
ERROR_CODE_INVALID_TIME_FORMAT: ErrorCode
ERROR_CODE_INVALID_TIME_WINDOW: ErrorCode
ERROR_CODE_LIMIT_INVALID: ErrorCode
ERROR_CODE_LIMIT_OUT_OF_RANGE: ErrorCode
ERROR_CODE_PAGE_TOKEN_INVALID: ErrorCode
ERROR_CODE_PAGE_TOKEN_MISMATCH: ErrorCode
ERROR_CODE_AUTO_WITHDRAW_RUN_NOT_FOUND: ErrorCode
ERROR_CODE_MIXED_PAYOUT_MODES: ErrorCode
ERROR_CODE_FIXED_AMOUNT_NOT_WHOLE_UNIT: ErrorCode
ERROR_CODE_FIXED_AMOUNT_BELOW_MINIMUM: ErrorCode
ERROR_CODE_FIXED_PAYOUT_IN_CONVERSION_RULE: ErrorCode
ERROR_CODE_CONVERSION_ROUTE_UNSUPPORTED: ErrorCode
ERROR_CODE_CONVERSION_PAYOUT_ASSET_MISMATCH: ErrorCode
ERROR_CODE_FIXED_AMOUNT_EXCEEDS_MAX: ErrorCode
ERROR_CODE_SWEEP_MAX_BELOW_FLOOR: ErrorCode
ERROR_CODE_ENABLED_REQUIRED: ErrorCode
ERROR_CODE_CONVERSION_TWAP_DURATION_INVALID: ErrorCode
ERROR_CODE_EXPECTED_VERSION_INVALID: ErrorCode
ERROR_CODE_OUTPUT_ONLY_FIELD: ErrorCode
ERROR_CODE_CONVERSION_SOURCE_AMOUNT_PRECISION: ErrorCode
ERROR_CODE_DESTINATION_MEMO_INVALID: ErrorCode
ERROR_CODE_DESTINATION_COUNT_INVALID: ErrorCode
ERROR_CODE_AUTO_WITHDRAW_FIELD_INVALID: ErrorCode
ERROR_CODE_ACCOUNT_LIQUIDATING: ErrorCode
ACTION_UNSPECIFIED: TradingWithdrawAction
TO_FUNDING: TradingWithdrawAction
TO_EXTERNAL_CHAIN: TradingWithdrawAction
RESULT_UNSPECIFIED: WithdrawDestinationValidationCode
VALID: WithdrawDestinationValidationCode
INVALID_ADDRESS: WithdrawDestinationValidationCode
UNSUPPORTED_CHAIN: WithdrawDestinationValidationCode
POLYESTER_SMART_ACCOUNT: WithdrawDestinationValidationCode
TOKEN_CONTRACT: WithdrawDestinationValidationCode
DENYLISTED_ADDRESS: WithdrawDestinationValidationCode
SWAP_DEPOSIT_ADDRESS: WithdrawDestinationValidationCode
UNAVAILABLE_UNSPECIFIED: WalletAssetUnavailableReason
NO_CONTRACT: WalletAssetUnavailableReason
READ_FAILED: WalletAssetUnavailableReason
INVALID_BALANCE: WalletAssetUnavailableReason

class CreateTradingWithdrawResponse(_message.Message):
    __slots__ = ("intent_id",)
    INTENT_ID_FIELD_NUMBER: _ClassVar[int]
    intent_id: str
    def __init__(self, intent_id: _Optional[str] = ...) -> None: ...

class CreateWalletTradingWithdrawResponse(_message.Message):
    __slots__ = ("intent_id",)
    INTENT_ID_FIELD_NUMBER: _ClassVar[int]
    intent_id: str
    def __init__(self, intent_id: _Optional[str] = ...) -> None: ...

class ErrorDetail(_message.Message):
    __slots__ = ("code", "field_path", "min_floor_e18", "payable_from", "max_rules", "max_limit", "unit_e18")
    CODE_FIELD_NUMBER: _ClassVar[int]
    FIELD_PATH_FIELD_NUMBER: _ClassVar[int]
    MIN_FLOOR_E18_FIELD_NUMBER: _ClassVar[int]
    PAYABLE_FROM_FIELD_NUMBER: _ClassVar[int]
    MAX_RULES_FIELD_NUMBER: _ClassVar[int]
    MAX_LIMIT_FIELD_NUMBER: _ClassVar[int]
    UNIT_E18_FIELD_NUMBER: _ClassVar[int]
    code: ErrorCode
    field_path: str
    min_floor_e18: _u128_pb2.U128
    payable_from: _timestamp_pb2.Timestamp
    max_rules: int
    max_limit: int
    unit_e18: _u128_pb2.U128
    def __init__(self, code: _Optional[_Union[ErrorCode, str]] = ..., field_path: _Optional[str] = ..., min_floor_e18: _Optional[_Union[_u128_pb2.U128, _Mapping]] = ..., payable_from: _Optional[_Union[datetime.datetime, _timestamp_pb2.Timestamp, _Mapping]] = ..., max_rules: _Optional[int] = ..., max_limit: _Optional[int] = ..., unit_e18: _Optional[_Union[_u128_pb2.U128, _Mapping]] = ...) -> None: ...

class TradingWithdrawIntentPayload(_message.Message):
    __slots__ = ("action", "asset_id", "destination_chain_id", "amount_e18", "deadline_ts_sec", "nonce", "destination_address", "idempotency_key")
    ACTION_FIELD_NUMBER: _ClassVar[int]
    ASSET_ID_FIELD_NUMBER: _ClassVar[int]
    DESTINATION_CHAIN_ID_FIELD_NUMBER: _ClassVar[int]
    AMOUNT_E18_FIELD_NUMBER: _ClassVar[int]
    DEADLINE_TS_SEC_FIELD_NUMBER: _ClassVar[int]
    NONCE_FIELD_NUMBER: _ClassVar[int]
    DESTINATION_ADDRESS_FIELD_NUMBER: _ClassVar[int]
    IDEMPOTENCY_KEY_FIELD_NUMBER: _ClassVar[int]
    action: TradingWithdrawAction
    asset_id: int
    destination_chain_id: int
    amount_e18: _u128_pb2.U128
    deadline_ts_sec: int
    nonce: _u128_pb2.U128
    destination_address: str
    idempotency_key: str
    def __init__(self, action: _Optional[_Union[TradingWithdrawAction, str]] = ..., asset_id: _Optional[int] = ..., destination_chain_id: _Optional[int] = ..., amount_e18: _Optional[_Union[_u128_pb2.U128, _Mapping]] = ..., deadline_ts_sec: _Optional[int] = ..., nonce: _Optional[_Union[_u128_pb2.U128, _Mapping]] = ..., destination_address: _Optional[str] = ..., idempotency_key: _Optional[str] = ...) -> None: ...

class CreateTradingWithdrawRequest(_message.Message):
    __slots__ = ("payload", "payload_signature")
    PAYLOAD_FIELD_NUMBER: _ClassVar[int]
    PAYLOAD_SIGNATURE_FIELD_NUMBER: _ClassVar[int]
    payload: TradingWithdrawIntentPayload
    payload_signature: bytes
    def __init__(self, payload: _Optional[_Union[TradingWithdrawIntentPayload, _Mapping]] = ..., payload_signature: _Optional[bytes] = ...) -> None: ...

class CreateWalletTradingWithdrawRequest(_message.Message):
    __slots__ = ("payload", "subaccount_id", "signer_wallet", "payload_signature")
    PAYLOAD_FIELD_NUMBER: _ClassVar[int]
    SUBACCOUNT_ID_FIELD_NUMBER: _ClassVar[int]
    SIGNER_WALLET_FIELD_NUMBER: _ClassVar[int]
    PAYLOAD_SIGNATURE_FIELD_NUMBER: _ClassVar[int]
    payload: TradingWithdrawIntentPayload
    subaccount_id: int
    signer_wallet: str
    payload_signature: bytes
    def __init__(self, payload: _Optional[_Union[TradingWithdrawIntentPayload, _Mapping]] = ..., subaccount_id: _Optional[int] = ..., signer_wallet: _Optional[str] = ..., payload_signature: _Optional[bytes] = ...) -> None: ...

class TradingToFundingBatchLeg(_message.Message):
    __slots__ = ("asset_id", "amount_e18", "destination_address")
    ASSET_ID_FIELD_NUMBER: _ClassVar[int]
    AMOUNT_E18_FIELD_NUMBER: _ClassVar[int]
    DESTINATION_ADDRESS_FIELD_NUMBER: _ClassVar[int]
    asset_id: int
    amount_e18: _u128_pb2.U128
    destination_address: str
    def __init__(self, asset_id: _Optional[int] = ..., amount_e18: _Optional[_Union[_u128_pb2.U128, _Mapping]] = ..., destination_address: _Optional[str] = ...) -> None: ...

class CreateWalletTradingToFundingBatchRequest(_message.Message):
    __slots__ = ("legs", "subaccount_id", "deadline_ts_sec", "nonce", "idempotency_key", "signer_wallet", "payload_signature")
    LEGS_FIELD_NUMBER: _ClassVar[int]
    SUBACCOUNT_ID_FIELD_NUMBER: _ClassVar[int]
    DEADLINE_TS_SEC_FIELD_NUMBER: _ClassVar[int]
    NONCE_FIELD_NUMBER: _ClassVar[int]
    IDEMPOTENCY_KEY_FIELD_NUMBER: _ClassVar[int]
    SIGNER_WALLET_FIELD_NUMBER: _ClassVar[int]
    PAYLOAD_SIGNATURE_FIELD_NUMBER: _ClassVar[int]
    legs: _containers.RepeatedCompositeFieldContainer[TradingToFundingBatchLeg]
    subaccount_id: int
    deadline_ts_sec: int
    nonce: _u128_pb2.U128
    idempotency_key: str
    signer_wallet: str
    payload_signature: bytes
    def __init__(self, legs: _Optional[_Iterable[_Union[TradingToFundingBatchLeg, _Mapping]]] = ..., subaccount_id: _Optional[int] = ..., deadline_ts_sec: _Optional[int] = ..., nonce: _Optional[_Union[_u128_pb2.U128, _Mapping]] = ..., idempotency_key: _Optional[str] = ..., signer_wallet: _Optional[str] = ..., payload_signature: _Optional[bytes] = ...) -> None: ...

class TradingToFundingBatchLegResult(_message.Message):
    __slots__ = ("leg_index", "intent_id", "asset_id", "amount_e18", "destination_address")
    LEG_INDEX_FIELD_NUMBER: _ClassVar[int]
    INTENT_ID_FIELD_NUMBER: _ClassVar[int]
    ASSET_ID_FIELD_NUMBER: _ClassVar[int]
    AMOUNT_E18_FIELD_NUMBER: _ClassVar[int]
    DESTINATION_ADDRESS_FIELD_NUMBER: _ClassVar[int]
    leg_index: int
    intent_id: str
    asset_id: int
    amount_e18: _u128_pb2.U128
    destination_address: str
    def __init__(self, leg_index: _Optional[int] = ..., intent_id: _Optional[str] = ..., asset_id: _Optional[int] = ..., amount_e18: _Optional[_Union[_u128_pb2.U128, _Mapping]] = ..., destination_address: _Optional[str] = ...) -> None: ...

class CreateWalletTradingToFundingBatchResponse(_message.Message):
    __slots__ = ("batch_id", "legs")
    BATCH_ID_FIELD_NUMBER: _ClassVar[int]
    LEGS_FIELD_NUMBER: _ClassVar[int]
    batch_id: str
    legs: _containers.RepeatedCompositeFieldContainer[TradingToFundingBatchLegResult]
    def __init__(self, batch_id: _Optional[str] = ..., legs: _Optional[_Iterable[_Union[TradingToFundingBatchLegResult, _Mapping]]] = ...) -> None: ...

class ValidateWithdrawDestinationRequest(_message.Message):
    __slots__ = ("destination_chain_id", "destination_address")
    DESTINATION_CHAIN_ID_FIELD_NUMBER: _ClassVar[int]
    DESTINATION_ADDRESS_FIELD_NUMBER: _ClassVar[int]
    destination_chain_id: int
    destination_address: str
    def __init__(self, destination_chain_id: _Optional[int] = ..., destination_address: _Optional[str] = ...) -> None: ...

class ValidateWithdrawDestinationResponse(_message.Message):
    __slots__ = ("valid", "code", "message", "canonical_destination_address")
    VALID_FIELD_NUMBER: _ClassVar[int]
    CODE_FIELD_NUMBER: _ClassVar[int]
    MESSAGE_FIELD_NUMBER: _ClassVar[int]
    CANONICAL_DESTINATION_ADDRESS_FIELD_NUMBER: _ClassVar[int]
    valid: bool
    code: WithdrawDestinationValidationCode
    message: str
    canonical_destination_address: str
    def __init__(self, valid: _Optional[bool] = ..., code: _Optional[_Union[WithdrawDestinationValidationCode, str]] = ..., message: _Optional[str] = ..., canonical_destination_address: _Optional[str] = ...) -> None: ...

class GetWalletBalancesRequest(_message.Message):
    __slots__ = ("subaccount_id",)
    SUBACCOUNT_ID_FIELD_NUMBER: _ClassVar[int]
    subaccount_id: int
    def __init__(self, subaccount_id: _Optional[int] = ...) -> None: ...

class WalletBalance(_message.Message):
    __slots__ = ("zipped_asset_id", "unified_asset_id", "chain_id", "ztoken_address", "amount_e18")
    ZIPPED_ASSET_ID_FIELD_NUMBER: _ClassVar[int]
    UNIFIED_ASSET_ID_FIELD_NUMBER: _ClassVar[int]
    CHAIN_ID_FIELD_NUMBER: _ClassVar[int]
    ZTOKEN_ADDRESS_FIELD_NUMBER: _ClassVar[int]
    AMOUNT_E18_FIELD_NUMBER: _ClassVar[int]
    zipped_asset_id: int
    unified_asset_id: int
    chain_id: int
    ztoken_address: str
    amount_e18: _u128_pb2.U128
    def __init__(self, zipped_asset_id: _Optional[int] = ..., unified_asset_id: _Optional[int] = ..., chain_id: _Optional[int] = ..., ztoken_address: _Optional[str] = ..., amount_e18: _Optional[_Union[_u128_pb2.U128, _Mapping]] = ...) -> None: ...

class GetWalletBalancesResponse(_message.Message):
    __slots__ = ("smart_account_address", "balances", "unavailable_assets")
    SMART_ACCOUNT_ADDRESS_FIELD_NUMBER: _ClassVar[int]
    BALANCES_FIELD_NUMBER: _ClassVar[int]
    UNAVAILABLE_ASSETS_FIELD_NUMBER: _ClassVar[int]
    smart_account_address: str
    balances: _containers.RepeatedCompositeFieldContainer[WalletBalance]
    unavailable_assets: _containers.RepeatedCompositeFieldContainer[UnavailableWalletAsset]
    def __init__(self, smart_account_address: _Optional[str] = ..., balances: _Optional[_Iterable[_Union[WalletBalance, _Mapping]]] = ..., unavailable_assets: _Optional[_Iterable[_Union[UnavailableWalletAsset, _Mapping]]] = ...) -> None: ...

class UnavailableWalletAsset(_message.Message):
    __slots__ = ("zipped_asset_id", "unified_asset_id", "chain_id", "ztoken_address", "reason")
    ZIPPED_ASSET_ID_FIELD_NUMBER: _ClassVar[int]
    UNIFIED_ASSET_ID_FIELD_NUMBER: _ClassVar[int]
    CHAIN_ID_FIELD_NUMBER: _ClassVar[int]
    ZTOKEN_ADDRESS_FIELD_NUMBER: _ClassVar[int]
    REASON_FIELD_NUMBER: _ClassVar[int]
    zipped_asset_id: int
    unified_asset_id: int
    chain_id: int
    ztoken_address: str
    reason: WalletAssetUnavailableReason
    def __init__(self, zipped_asset_id: _Optional[int] = ..., unified_asset_id: _Optional[int] = ..., chain_id: _Optional[int] = ..., ztoken_address: _Optional[str] = ..., reason: _Optional[_Union[WalletAssetUnavailableReason, str]] = ...) -> None: ...
