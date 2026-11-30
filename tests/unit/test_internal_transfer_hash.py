"""The request fingerprint of an internal transfer batch create, checked
against the contract's vectors."""

from __future__ import annotations

import pytest

from polyester.codecs.internal_transfer_hash import internal_transfer_batch_request_hash
from polyester.gen.polyester.type.v1 import u128_pb2
from polyester.gen.transfer.v1 import internal_transfer_pb2 as it_pb2


def _leg_a() -> it_pb2.InternalTransferBatchLeg:
    """Source 0, root destination 11, asset 7, amount words 0 and 5."""
    return it_pb2.InternalTransferBatchLeg(
        destination_account_id=11, asset_id=7, amount_e18=u128_pb2.U128(hi=0, lo=5)
    )


def _leg_b() -> it_pb2.InternalTransferBatchLeg:
    """Source 13, subaccount destination 17, asset 9, amount words 1 and 2."""
    return it_pb2.InternalTransferBatchLeg(
        subaccount_id=13,
        destination_subaccount_id=17,
        asset_id=9,
        amount_e18=u128_pb2.U128(hi=1, lo=2),
    )


@pytest.mark.parametrize(
    ("legs", "want"),
    [
        ([_leg_a()], "a267cb0ff036ec695e8d1bb606c98969431486c3608de7fe56732a9017dce79b"),
        (
            [_leg_a(), _leg_b()],
            "dba4f96724d14e5f6e35aaf5e5d8b1e075b0f8321d0f61243326695cc513d9b7",
        ),
        (
            [_leg_b(), _leg_a()],
            "0de1c392103a3806249cdd1c1d412d62c6cfdd990c656015603d02651285f195",
        ),
    ],
)
def test_matches_the_contract_vectors(legs, want) -> None:
    assert internal_transfer_batch_request_hash(legs).hex() == want


def _to_address(address: str) -> bytes:
    return internal_transfer_batch_request_hash(
        [
            it_pb2.InternalTransferBatchLeg(
                destination_smart_account_address=address,
                asset_id=7,
                amount_e18=u128_pb2.U128(lo=5),
            )
        ]
    )


def test_normalizes_the_destination() -> None:
    """An address is hashed trimmed, and lowercased only when it is a
    0x-prefixed 40-hex address; an unset destination is its discriminator 0
    alone, and an unset amount zero words."""
    lower = _to_address("0xabcdef0123456789abcdef0123456789abcdef01")
    assert _to_address("  0xABCDEF0123456789abcdef0123456789ABCDEF01\t") == lower
    assert _to_address("0XABCDEF0123456789abcdef0123456789ABCDEF01") != lower
    assert _to_address("Name.eth") != _to_address("name.eth")
    # The contract trims Unicode whitespace (the White_Space property): U+001C
    # to U+001F, which str.strip() also strips, are kept.
    for kept in ("\x1c", "\x1d", "\x1e", "\x1f"):
        assert _to_address(kept + "0xabcdef0123456789abcdef0123456789abcdef01") != lower, kept
    assert _to_address("\u2028\u3000\x85 0xabcdef0123456789abcdef0123456789abcdef01\u202f") == lower
    unset = internal_transfer_batch_request_hash([it_pb2.InternalTransferBatchLeg(asset_id=7)])
    zero = internal_transfer_batch_request_hash(
        [it_pb2.InternalTransferBatchLeg(asset_id=7, amount_e18=u128_pb2.U128())]
    )
    assert unset == zero
    root_zero = internal_transfer_batch_request_hash(
        [it_pb2.InternalTransferBatchLeg(asset_id=7, destination_account_id=0)]
    )
    assert unset != root_zero
    assert len(unset) == 32
