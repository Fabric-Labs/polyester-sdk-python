from google.protobuf.internal import enum_type_wrapper as _enum_type_wrapper
from google.protobuf import descriptor as _descriptor
from typing import ClassVar as _ClassVar

DESCRIPTOR: _descriptor.FileDescriptor

class SwapPurpose(int, metaclass=_enum_type_wrapper.EnumTypeWrapper):
    __slots__ = ()
    SWAP_PURPOSE_UNSPECIFIED: _ClassVar[SwapPurpose]
    SWAP_PURPOSE_USER: _ClassVar[SwapPurpose]
    SWAP_PURPOSE_YIELD_ROUTING: _ClassVar[SwapPurpose]
    SWAP_PURPOSE_EMERGENCY_FUND_DISPOSAL: _ClassVar[SwapPurpose]
SWAP_PURPOSE_UNSPECIFIED: SwapPurpose
SWAP_PURPOSE_USER: SwapPurpose
SWAP_PURPOSE_YIELD_ROUTING: SwapPurpose
SWAP_PURPOSE_EMERGENCY_FUND_DISPOSAL: SwapPurpose
