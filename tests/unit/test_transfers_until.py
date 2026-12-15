"""``transfers.list(until=...)``: an inclusive upper bound in UTC epoch
microseconds, sent as ``ListTransfersRequest.ts_max_us`` exactly as given.

``None`` sends no bound. ``0`` is a bound: the contract answers an empty page
for it, so it is sent, never dropped. A value that is not an integer from 0 to
2**64 - 1 is refused before sending, as ``since`` is. An ``until`` before
``since`` breaks the request's own rule,
``list_transfers.timestamp_range_valid``, which the server checks before its
fields: it is refused before sending with that rule as its violation and no
code, as the ledger read service answers it.
"""

from __future__ import annotations

from typing import Any
from unittest.mock import MagicMock, patch

import pytest

from polyester.errors import PolyesterValidationError
from polyester.gen.ledger.read.v1 import ledger_read_pb2
from polyester.services.transfers import AsyncTransfersService
from tests.unit.support import CaptureUnary

RANGE_RULE = "list_transfers.timestamp_range_valid"
RANGE_MESSAGE = "until must not be before since (UTC epoch microseconds); 0 lists nothing"
BOUNDS_MESSAGE = "until must be an integer between 0 and 2**64 - 1 (UTC epoch microseconds)"
NOW_US = 1_765_290_000_123_457


async def _sent(**kwargs: Any) -> ledger_read_pb2.ListTransfersRequest:
    capture = CaptureUnary(ledger_read_pb2.ListTransfersResponse())
    service = AsyncTransfersService(MagicMock(), None)
    with patch("polyester.services.transfers.unary_auth_decoded", capture):
        await service.list(account="main", **kwargs)
    assert isinstance(capture.request, ledger_read_pb2.ListTransfersRequest)
    return capture.request


async def _refused(**kwargs: Any) -> PolyesterValidationError:
    capture = CaptureUnary(ledger_read_pb2.ListTransfersResponse())
    service = AsyncTransfersService(MagicMock(), None)
    with (
        patch("polyester.services.transfers.unary_auth_decoded", capture),
        pytest.raises(PolyesterValidationError) as refused,
    ):
        scope = {} if {"sub_account_id", "account"} & kwargs.keys() else {"account": "main"}
        await service.list(**scope, **kwargs)
    assert capture.calls == 0
    return refused.value


@pytest.mark.parametrize("until", [0, 1, NOW_US, 2**63, 2**64 - 1])
async def test_until_is_sent_as_ts_max_us_unchanged(until: int) -> None:
    request = await _sent(until=until)
    assert request.HasField("ts_max_us")
    assert request.ts_max_us == until
    assert request.ts_min_us == 0


async def test_no_until_sends_no_upper_bound() -> None:
    request = await _sent()
    assert not request.HasField("ts_max_us")
    request = await _sent(until=None, since=NOW_US)
    assert not request.HasField("ts_max_us")
    assert request.ts_min_us == NOW_US


@pytest.mark.parametrize(
    ("since", "until"),
    [
        (NOW_US, NOW_US),  # both bounds are inclusive: one microsecond
        (NOW_US, NOW_US + 1),
        (0, NOW_US),
        (NOW_US, 0),  # 0 is an empty range, which the rule lets through
    ],
)
async def test_since_and_until_are_both_sent(since: int, until: int) -> None:
    request = await _sent(since=since, until=until)
    assert (request.ts_min_us, request.ts_max_us) == (since, until)
    assert request.HasField("ts_max_us")


@pytest.mark.parametrize("until", [-1, -(2**63), 2**64, True, False, 1.0, "1", NOW_US * 1.0])
async def test_an_until_out_of_bounds_or_of_another_type_is_refused(until: object) -> None:
    refused = await _refused(until=until)
    assert type(refused) is PolyesterValidationError
    assert (str(refused), refused.code, refused.violations) == (BOUNDS_MESSAGE, None, [])


@pytest.mark.parametrize(("since", "until"), [(NOW_US, NOW_US - 1), (2, 1), (2**64 - 1, 1)])
async def test_an_until_before_since_breaks_the_requests_range_rule(since: int, until: int) -> None:
    refused = await _refused(since=since, until=until)
    assert (str(refused), refused.code) == (RANGE_MESSAGE, None)
    assert [(v.field_path, v.rule_id) for v in refused.violations] == [("", RANGE_RULE)]


@pytest.mark.parametrize(
    "other",
    [
        {"limit": 5000},  # a field rule: after the request's own rule
        {"transfer_code": -1},  # defined_only on a sendable int32
        {"sub_account_id": 0},  # the handler's: after request validation
        {"sub_account_id": "acc_1"},
        {"sub_account_id": "acc_11"},
        {"account": "acc_1"},
        {"account": {"subaccountId": 0}},
    ],
)
async def test_the_range_rule_comes_before_the_other_refusals(other: dict[str, Any]) -> None:
    capture = CaptureUnary(ledger_read_pb2.ListTransfersResponse())
    service = AsyncTransfersService(MagicMock(), None)
    with patch("polyester.services.transfers.unary_auth_decoded", capture):
        # Each is refused on its own...
        with pytest.raises(PolyesterValidationError) as alone:
            await service.list(**other)
        assert alone.value.violations == []
        # ...and after the range rule.
        with pytest.raises(PolyesterValidationError) as refused:
            await service.list(since=2, until=1, **other)
    assert capture.calls == 0
    assert [(v.field_path, v.rule_id) for v in refused.value.violations] == [("", RANGE_RULE)]


@pytest.mark.parametrize(
    ("other", "message"),
    [
        ({"transfer_code": 2**31}, "transfer_code must be a ledger.v1.TransferCode value"),
        ({"transfer_code": "1000"}, "transfer_code must be a ledger.v1.TransferCode value"),
        ({"limit": "50"}, "limit must be an integer"),
        ({"limit": None}, "limit must be an integer"),
        ({"sub_account_id": "0OIl"}, "sub_account_id must be a public ID"),
        ({"sub_account_id": -1}, "sub_account_id must be a uint64"),
        ({"sub_account_id": 0, "account": "main"}, "Pass account or sub_account_id, not both"),
    ],
)
async def test_what_the_request_cannot_carry_comes_before_the_range_rule(
    other: dict[str, Any], message: str
) -> None:
    refused = await _refused(since=2, until=1, **other)
    assert str(refused).startswith(message)
    assert refused.violations == []


@pytest.mark.parametrize(
    ("first", "then", "message"),
    [
        # limit (field 2) before transfer_code (field 6), both before the handler.
        ({"limit": 5000}, {"transfer_code": -1}, "limit 5000 is outside"),
        ({"limit": 5000}, {"sub_account_id": 0}, "limit 5000 is outside"),
        ({"transfer_code": -1}, {"sub_account_id": "acc_1"}, "transfer_code must be"),
    ],
)
async def test_field_rules_come_in_order_before_the_handlers_sub_account(
    first: dict[str, Any], then: dict[str, Any], message: str
) -> None:
    capture = CaptureUnary(ledger_read_pb2.ListTransfersResponse())
    service = AsyncTransfersService(MagicMock(), None)
    with (
        patch("polyester.services.transfers.unary_auth_decoded", capture),
        pytest.raises(PolyesterValidationError) as refused,
    ):
        await service.list(**first, **then)
    assert capture.calls == 0
    assert str(refused.value).startswith(message)


async def test_the_range_violation_carries_the_contracts_message() -> None:
    refused = await _refused(since=2, until=1)
    [violation] = refused.violations
    assert violation.message == "ts_max_us must be >= ts_min_us when both are set"


@pytest.mark.parametrize("bound", [9_223_372_036_854_775, 9_223_372_036_854_776, 2**64 - 1])
async def test_a_bound_past_the_servers_maximum_is_sent_as_given(bound: int) -> None:
    request = await _sent(since=bound, until=bound)
    assert (request.ts_min_us, request.ts_max_us) == (bound, bound)


DAYS_31_US = 31 * 24 * 60 * 60 * 1_000_000


@pytest.mark.parametrize("since", [NOW_US - DAYS_31_US - 1, 1])
async def test_a_range_over_31_days_is_refused_before_sending(since: int) -> None:
    # One microsecond over 31 days, or far more: the ledger's
    # ERROR_CODE_TIME_RANGE_TOO_LONG, as the server answers it.
    refused = await _refused(since=since, until=NOW_US)
    assert refused.code == "ERROR_CODE_TIME_RANGE_TOO_LONG"
    assert not refused.violations


@pytest.mark.parametrize(
    ("since", "until"),
    [
        # Exactly 31 days, both bounds inclusive.
        (NOW_US - DAYS_31_US, NOW_US),
        # A since alone: the server ends its window at its own clock.
        (1, None),
        # The empty page.
        (1, 0),
        # A bound past the largest the server reads: its to refuse first.
        (1, 2**63),
    ],
)
async def test_a_range_the_server_resolves_is_sent(since: int, until: int | None) -> None:
    request = await _sent(since=since, until=until)
    assert request.ts_min_us == since
