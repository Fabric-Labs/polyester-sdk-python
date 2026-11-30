"""The request fingerprint of an internal transfer batch create."""

from __future__ import annotations

import hashlib
import re
from collections.abc import Iterable

from polyester.gen.transfer.v1 import internal_transfer_pb2

_DOMAIN = b"internal-transfer-atomic-batch:v1"
_HEX_ADDRESS = re.compile(r"0x[0-9a-fA-F]{40}")
# The characters with the Unicode White_Space property, which the contract
# trims. str.strip() also strips U+001C to U+001F, which are not whitespace.
_WHITE_SPACE = (
    "\t\n\x0b\x0c\r \x85\xa0\u1680"
    "\u2000\u2001\u2002\u2003\u2004\u2005\u2006\u2007\u2008\u2009\u200a"
    "\u2028\u2029\u202f\u205f\u3000"
)


def internal_transfer_batch_request_hash(
    legs: Iterable[internal_transfer_pb2.InternalTransferBatchLeg],
) -> bytes:
    """The 32-byte SHA-256 fingerprint of a batch create request's ordered
    legs, as the server stores it with the batch.

    It hashes the bytes of ``internal-transfer-atomic-batch:v1``, then per leg,
    in request order and every integer as an unsigned 64-bit big-endian value:
    the source sub-account ID (0 when omitted); the destination (1 and the
    root account ID, 2 and the sub-account ID, or 3, the byte length and the
    UTF-8 bytes of the smart-account address, trimmed of surrounding Unicode
    whitespace and lowercased when it is a ``0x``-prefixed 40-hex address; an
    unset destination is 0 alone); the asset ID; and the amount's high and
    low 18-decimal words (0 when unset). Neither the idempotency key nor any
    serialized form is part of it.
    """
    digest = hashlib.sha256(_DOMAIN)

    def word(value: int) -> None:
        digest.update(int(value).to_bytes(8, "big"))

    for leg in legs:
        word(leg.subaccount_id)
        destination = leg.WhichOneof("destination")
        if destination == "destination_account_id":
            word(1)
            word(leg.destination_account_id)
        elif destination == "destination_subaccount_id":
            word(2)
            word(leg.destination_subaccount_id)
        elif destination == "destination_smart_account_address":
            address = leg.destination_smart_account_address.strip(_WHITE_SPACE)
            if _HEX_ADDRESS.fullmatch(address):
                address = address.lower()
            encoded = address.encode("utf-8")
            word(3)
            word(len(encoded))
            digest.update(encoded)
        else:
            word(0)
        word(leg.asset_id)
        word(leg.amount_e18.hi)
        word(leg.amount_e18.lo)
    return digest.digest()
