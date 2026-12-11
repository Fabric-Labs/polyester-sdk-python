from google.protobuf.internal import enum_type_wrapper as _enum_type_wrapper
from google.protobuf import descriptor as _descriptor
from typing import ClassVar as _ClassVar

DESCRIPTOR: _descriptor.FileDescriptor

class AccountCode(int, metaclass=_enum_type_wrapper.EnumTypeWrapper):
    __slots__ = ()
    ACCOUNT_CODE_UNSPECIFIED: _ClassVar[AccountCode]
    FUNDING: _ClassVar[AccountCode]
    TRADING: _ClassVar[AccountCode]

class TransferCode(int, metaclass=_enum_type_wrapper.EnumTypeWrapper):
    __slots__ = ()
    TRANSFER_CODE_UNSPECIFIED: _ClassVar[TransferCode]
    DEPOSIT: _ClassVar[TransferCode]
    WITHDRAW: _ClassVar[TransferCode]
    MAKER_FEE: _ClassVar[TransferCode]
    TAKER_FEE: _ClassVar[TransferCode]
    INTERNAL_TRANSFER: _ClassVar[TransferCode]
    TRADE_BASE: _ClassVar[TransferCode]
    TRADE_QUOTE: _ClassVar[TransferCode]
    REBATE: _ClassVar[TransferCode]
    FUNDING_TO_TRADING: _ClassVar[TransferCode]
    TRADING_TO_FUNDING: _ClassVar[TransferCode]
    TRADING_WITHDRAW_RESERVE: _ClassVar[TransferCode]
    FUNDING_USER_TRANSFER: _ClassVar[TransferCode]
    FUNDING_OPENING_BALANCE: _ClassVar[TransferCode]
    TRADING_WITHDRAW_REQUEST_FEE: _ClassVar[TransferCode]
    TRADING_WITHDRAW_FEE_LEG: _ClassVar[TransferCode]
    QUICKSWAP_POLYESTER_FEE: _ClassVar[TransferCode]
    QUICKSWAP_BROKER_FEE: _ClassVar[TransferCode]
    QUICKSWAP_AFFILIATE_FEE: _ClassVar[TransferCode]
    FEE_SWEEP: _ClassVar[TransferCode]
    FEE_REFILL: _ClassVar[TransferCode]
    SYSTEM_ADJUSTMENT: _ClassVar[TransferCode]
    WITHDRAW_FAILED: _ClassVar[TransferCode]
    DUST_CONVERT: _ClassVar[TransferCode]
    INTERNAL_BATCH: _ClassVar[TransferCode]
    LENDING_BORROW: _ClassVar[TransferCode]
    LENDING_SUPPLY: _ClassVar[TransferCode]
    LENDING_WITHDRAW: _ClassVar[TransferCode]
    LENDING_REPAY: _ClassVar[TransferCode]
    LENDING_LIQUIDATION_PURCHASE: _ClassVar[TransferCode]
    LENDING_LIQUIDATION_PENALTY: _ClassVar[TransferCode]
    LENDING_BACKSTOP_RELEASE: _ClassVar[TransferCode]
    LENDING_TREASURY_RESERVE_CREDIT: _ClassVar[TransferCode]
    LENDING_REVENUE_SWEEP: _ClassVar[TransferCode]
    LENDING_EMERGENCY_FUND_CREDIT: _ClassVar[TransferCode]
    LENDING_CREDIT_LINE_DRAW: _ClassVar[TransferCode]
    LENDING_YIELD_RESERVE_CREDIT: _ClassVar[TransferCode]
    LENDING_CREDIT_LINE_RECOVERY: _ClassVar[TransferCode]
    LENDING_YIELD_RESERVE_RETURN: _ClassVar[TransferCode]
    LENDING_TAKEOVER_COLLATERAL: _ClassVar[TransferCode]
    INTEGRATOR_FEE: _ClassVar[TransferCode]
ACCOUNT_CODE_UNSPECIFIED: AccountCode
FUNDING: AccountCode
TRADING: AccountCode
TRANSFER_CODE_UNSPECIFIED: TransferCode
DEPOSIT: TransferCode
WITHDRAW: TransferCode
MAKER_FEE: TransferCode
TAKER_FEE: TransferCode
INTERNAL_TRANSFER: TransferCode
TRADE_BASE: TransferCode
TRADE_QUOTE: TransferCode
REBATE: TransferCode
FUNDING_TO_TRADING: TransferCode
TRADING_TO_FUNDING: TransferCode
TRADING_WITHDRAW_RESERVE: TransferCode
FUNDING_USER_TRANSFER: TransferCode
FUNDING_OPENING_BALANCE: TransferCode
TRADING_WITHDRAW_REQUEST_FEE: TransferCode
TRADING_WITHDRAW_FEE_LEG: TransferCode
QUICKSWAP_POLYESTER_FEE: TransferCode
QUICKSWAP_BROKER_FEE: TransferCode
QUICKSWAP_AFFILIATE_FEE: TransferCode
FEE_SWEEP: TransferCode
FEE_REFILL: TransferCode
SYSTEM_ADJUSTMENT: TransferCode
WITHDRAW_FAILED: TransferCode
DUST_CONVERT: TransferCode
INTERNAL_BATCH: TransferCode
LENDING_BORROW: TransferCode
LENDING_SUPPLY: TransferCode
LENDING_WITHDRAW: TransferCode
LENDING_REPAY: TransferCode
LENDING_LIQUIDATION_PURCHASE: TransferCode
LENDING_LIQUIDATION_PENALTY: TransferCode
LENDING_BACKSTOP_RELEASE: TransferCode
LENDING_TREASURY_RESERVE_CREDIT: TransferCode
LENDING_REVENUE_SWEEP: TransferCode
LENDING_EMERGENCY_FUND_CREDIT: TransferCode
LENDING_CREDIT_LINE_DRAW: TransferCode
LENDING_YIELD_RESERVE_CREDIT: TransferCode
LENDING_CREDIT_LINE_RECOVERY: TransferCode
LENDING_YIELD_RESERVE_RETURN: TransferCode
LENDING_TAKEOVER_COLLATERAL: TransferCode
INTEGRATOR_FEE: TransferCode
