"""``transfers.list`` refuses a request with several mistakes for the first
the ledger read service meets, in two more cases.

The service validates the request first (its rule, then its fields in
declaration order, ``page_token`` last), then its handler checks the time
bounds (``ts_min_us``, then ``ts_max_us``) before it authorises the
sub-account. So a ``page_token`` over 512 characters is a schema refusal,
before a bound or a sub-account; and a ``since`` or ``until`` above
9223372036854775 is refused before a sub-account of 0, which the SDK refuses
locally. Both refusals carry the server's message and no code; the
``page_token`` one its violation.
"""

from __future__ import annotations

from typing import Any
from unittest.mock import MagicMock, patch

import pytest

from polyester.errors import PolyesterValidationError
from polyester.gen.ledger.read.v1 import ledger_read_pb2
from polyester.services.transfers import AsyncTransfersService
from tests.unit.support import CaptureUnary

MAX_US = 9_223_372_036_854_775
TOKEN_MESSAGE = "validation error: page_token: value length must be at most 512 characters"
RANGE_RULE = "list_transfers.timestamp_range_valid"
SUB_ZERO = [
    {"sub_account_id": 0},
    {"sub_account_id": "1"},
    {"account": "1"},
    {"account": {"subaccountId": 0}},
]


def _bound_message(field: str, value: int) -> str:
    return (
        f"{field}={value} is outside the supported range 0 to {MAX_US} Unix microseconds "
        "(through 2262-04-11T23:47:16.854775Z)"
    )


async def _call(**kwargs: Any) -> tuple[CaptureUnary, PolyesterValidationError | None]:
    capture = CaptureUnary(ledger_read_pb2.ListTransfersResponse())
    service = AsyncTransfersService(MagicMock(), None)
    if not {"sub_account_id", "account"} & kwargs.keys():
        kwargs["account"] = "main"
    with patch("polyester.services.transfers.unary_auth_decoded", capture):
        try:
            await service.list(**kwargs)
        except PolyesterValidationError as exc:
            return capture, exc
    return capture, None


async def _refused(**kwargs: Any) -> PolyesterValidationError:
    capture, refused = await _call(**kwargs)
    assert refused is not None, "sent, not refused"
    assert capture.calls == 0
    return refused


async def _sent(**kwargs: Any) -> ledger_read_pb2.ListTransfersRequest:
    capture, refused = await _call(**kwargs)
    assert refused is None, f"refused: {refused}"
    assert isinstance(capture.request, ledger_read_pb2.ListTransfersRequest)
    return capture.request


# --- a bound above the server's maximum, with a sub-account of 0 ---------------------------------


@pytest.mark.parametrize("sub", SUB_ZERO)
@pytest.mark.parametrize(
    ("bounds", "field", "value"),
    [
        ({"since": MAX_US + 1}, "ts_min_us", MAX_US + 1),
        ({"until": MAX_US + 1}, "ts_max_us", MAX_US + 1),
        ({"until": 2**64 - 1}, "ts_max_us", 2**64 - 1),
        # Both: the handler checks ts_min_us first.
        ({"since": MAX_US + 1, "until": 2**64 - 1}, "ts_min_us", MAX_US + 1),
        # An until of 0 is no bound for the rule, but the handler checks since.
        ({"since": 2**64 - 1, "until": 0}, "ts_min_us", 2**64 - 1),
    ],
)
async def test_a_bound_above_the_maximum_is_refused_before_a_sub_account_of_zero(
    sub: dict[str, Any], bounds: dict[str, int], field: str, value: int
) -> None:
    refused = await _refused(**sub, **bounds)
    assert type(refused) is PolyesterValidationError
    assert (str(refused), refused.code, refused.violations) == (
        _bound_message(field, value),
        None,
        [],
    )


@pytest.mark.parametrize("sub", SUB_ZERO)
async def test_bounds_at_the_maximum_leave_the_sub_account_refusal(sub: dict[str, Any]) -> None:
    alone = await _refused(**sub)
    refused = await _refused(since=MAX_US, until=MAX_US, **sub)
    assert (str(refused), refused.code, refused.violations) == (
        str(alone),
        alone.code,
        alone.violations,
    )


async def test_a_bound_above_the_maximum_is_still_sent_without_a_sub_account_of_zero() -> None:
    request = await _sent(since=MAX_US + 1, until=2**64 - 1)
    assert (request.ts_min_us, request.ts_max_us) == (MAX_US + 1, 2**64 - 1)


@pytest.mark.parametrize(
    ("other", "message"),
    [
        # Request validation comes before the handler's bound check.
        ({"limit": 5000}, "limit 5000 is outside"),
        ({"transfer_code": -1}, "transfer_code must be a ledger.v1.TransferCode value"),
        ({"page_token": "t" * 513}, TOKEN_MESSAGE),
    ],
)
async def test_request_validation_comes_before_the_bound_check(
    other: dict[str, Any], message: str
) -> None:
    refused = await _refused(since=MAX_US + 1, sub_account_id=0, **other)
    assert str(refused).startswith(message)


async def test_the_range_rule_comes_before_the_bound_check() -> None:
    refused = await _refused(since=MAX_US + 2, until=MAX_US + 1, sub_account_id=0)
    assert [(v.field_path, v.rule_id) for v in refused.violations] == [("", RANGE_RULE)]


# --- a page token over 512 characters -------------------------------------------------------------


@pytest.mark.parametrize("token", ["t" * 513, "é" * 513, "t" * 5000])
async def test_a_page_token_over_512_characters_is_refused_for_its_rule(token: str) -> None:
    refused = await _refused(page_token=token)
    assert type(refused) is PolyesterValidationError
    assert (str(refused), refused.code) == (TOKEN_MESSAGE, None)
    assert [(v.field_path, v.rule_id, v.message) for v in refused.violations] == [
        ("page_token", "string.max_len", "value length must be at most 512 characters")
    ]


@pytest.mark.parametrize("token", ["", "t" * 512, "é" * 512])
async def test_a_page_token_of_up_to_512_characters_is_sent(token: str) -> None:
    # Characters, not bytes: 512 two-byte characters are sent.
    request = await _sent(page_token=token)
    assert request.page_token == token


@pytest.mark.parametrize("sub", SUB_ZERO)
async def test_a_long_page_token_comes_before_a_sub_account_of_zero(sub: dict[str, Any]) -> None:
    refused = await _refused(page_token="t" * 513, **sub)
    assert str(refused) == TOKEN_MESSAGE
    assert [(v.field_path, v.rule_id) for v in refused.violations] == [
        ("page_token", "string.max_len")
    ]


@pytest.mark.parametrize(
    ("other", "message"),
    [
        # Fields before page_token (field 9), in declaration order.
        ({"limit": 5000}, "limit 5000 is outside"),
        ({"transfer_code": -1}, "transfer_code must be a ledger.v1.TransferCode value"),
        # What the request cannot carry, first of all.
        ({"limit": "50"}, "limit must be an integer"),
        ({"sub_account_id": "0OIl"}, "sub_account_id must be a base58 public ID"),
    ],
)
async def test_a_long_page_token_comes_after_the_earlier_refusals(
    other: dict[str, Any], message: str
) -> None:
    refused = await _refused(page_token="t" * 513, **other)
    assert str(refused).startswith(message)
    assert refused.violations == []


async def test_the_range_rule_comes_before_a_long_page_token() -> None:
    refused = await _refused(since=2, until=1, page_token="t" * 513)
    assert [(v.field_path, v.rule_id) for v in refused.violations] == [("", RANGE_RULE)]
