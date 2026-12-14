from google.protobuf.internal import enum_type_wrapper as _enum_type_wrapper
from google.protobuf import descriptor as _descriptor
from typing import ClassVar as _ClassVar

DESCRIPTOR: _descriptor.FileDescriptor

class AutoWithdrawFundsLocation(int, metaclass=_enum_type_wrapper.EnumTypeWrapper):
    __slots__ = ()
    FUNDS_LOCATION_UNSPECIFIED: _ClassVar[AutoWithdrawFundsLocation]
    FUNDS_ON_ACCOUNT: _ClassVar[AutoWithdrawFundsLocation]
    FUNDS_REFUNDED_TO_SMART_ACCOUNT_WALLET: _ClassVar[AutoWithdrawFundsLocation]
    FUNDS_SETTLED_OUTSIDE_POLYESTER_CHAIN: _ClassVar[AutoWithdrawFundsLocation]
    FUNDS_LOCATION_UNCONFIRMED: _ClassVar[AutoWithdrawFundsLocation]
FUNDS_LOCATION_UNSPECIFIED: AutoWithdrawFundsLocation
FUNDS_ON_ACCOUNT: AutoWithdrawFundsLocation
FUNDS_REFUNDED_TO_SMART_ACCOUNT_WALLET: AutoWithdrawFundsLocation
FUNDS_SETTLED_OUTSIDE_POLYESTER_CHAIN: AutoWithdrawFundsLocation
FUNDS_LOCATION_UNCONFIRMED: AutoWithdrawFundsLocation
