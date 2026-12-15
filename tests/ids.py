"""IDs for tests: the bare base58 digits of a number, as a public ID carries
them after its prefix. The SDK refuses such a bare ID as a parameter; tests
use it to build one and to check the refusal."""

from __future__ import annotations

from polyester.codecs.scalars import _encode_id


def base58(value: int) -> str:
    """The base58 digits of ``value`` without a kind prefix (0 is ``"1"``)."""
    return _encode_id(value)
