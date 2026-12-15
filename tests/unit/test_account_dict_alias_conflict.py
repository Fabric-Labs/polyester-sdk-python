"""An account dict that names its sub-account under both keys.

``account`` may name the sub-account as ``"subaccountId"`` or as
``"sub_account_id"``. A dict with both is read only when they name the same
sub-account, compared as decoded IDs (a public ID string and its numeric ID are
the same sub-account). When they differ, in either key order, the call is
refused before anything is sent, as a call naming both ``account`` and
``sub_account_id`` is: it used to send the ``"subaccountId"`` one. A key set to
``None`` is no key.
"""

from __future__ import annotations

from unittest.mock import MagicMock, patch

import pytest

from polyester import format_public_id
from polyester.errors import PolyesterValidationError
from polyester.gen.ledger.read.v1 import ledger_read_pb2
from polyester.gen.triggers.v1 import triggers_pb2
from polyester.services.balances import AsyncBalancesService
from polyester.services.transfers import AsyncTransfersService
from polyester.services.triggers import AsyncTriggersService
from tests.unit.support import CaptureUnary

CONFLICT = "account subaccountId and sub_account_id name different sub-accounts; pass one"


def _both(camel: object, snake: object, *, camel_first: bool) -> dict[str, object]:
    if camel_first:
        return {"subaccountId": camel, "sub_account_id": snake}
    return {"sub_account_id": snake, "subaccountId": camel}


ORDERS = pytest.mark.parametrize("camel_first", [True, False], ids=["camel first", "snake first"])

CONFLICTS = [
    pytest.param(
        format_public_id("account", 42), format_public_id("account", 43), id="two strings"
    ),
    pytest.param(42, 43, id="two ints"),
    pytest.param(format_public_id("account", 42), 43, id="string and int"),
    pytest.param(43, format_public_id("account", 42), id="int and string"),
]


async def _list(account: dict[str, object]) -> CaptureUnary:
    capture = CaptureUnary(ledger_read_pb2.GetBalancesResponse())
    service = AsyncBalancesService(MagicMock())
    with patch("polyester.services.balances.unary_auth_decoded_retry_unavailable", capture):
        await service.list(account=account)  # type: ignore[arg-type]
    return capture


@pytest.mark.asyncio
@ORDERS
@pytest.mark.parametrize(("camel", "snake"), CONFLICTS)
async def test_conflicting_aliases_are_refused_before_sending(
    camel: object, snake: object, camel_first: bool
) -> None:
    capture = CaptureUnary(ledger_read_pb2.GetBalancesResponse())
    service = AsyncBalancesService(MagicMock())
    with (
        patch("polyester.services.balances.unary_auth_decoded_retry_unavailable", capture),
        pytest.raises(PolyesterValidationError) as raised,
    ):
        await service.list(account=_both(camel, snake, camel_first=camel_first))  # type: ignore[arg-type]
    assert str(raised.value) == CONFLICT
    assert raised.value.code is None
    assert capture.calls == 0


@pytest.mark.asyncio
@ORDERS
@pytest.mark.parametrize(
    ("camel", "snake"),
    [
        pytest.param(
            format_public_id("account", 42), format_public_id("account", 42), id="same string"
        ),
        pytest.param(42, 42, id="same int"),
        pytest.param(format_public_id("account", 42), 42, id="string and its int"),
        pytest.param(42, format_public_id("account", 42), id="int and its string"),
    ],
)
async def test_equal_aliases_send_their_sub_account(
    camel: object, snake: object, camel_first: bool
) -> None:
    capture = await _list(_both(camel, snake, camel_first=camel_first))
    assert capture.calls == 1
    assert capture.request is not None
    assert capture.request.subaccount_id == 42


@pytest.mark.asyncio
@ORDERS
async def test_a_key_set_to_none_is_no_key(camel_first: bool) -> None:
    capture = await _list(_both(None, format_public_id("account", 42), camel_first=camel_first))
    assert capture.request is not None and capture.request.subaccount_id == 42
    capture = await _list(_both(format_public_id("account", 43), None, camel_first=camel_first))
    assert capture.request is not None and capture.request.subaccount_id == 43


# A trigger batch cancel checks an explicit sub-account of 0 itself, before
# the call's scope: a dict whose aliases conflict is the scope's refusal,
# whichever of them names 0.
@pytest.mark.asyncio
@ORDERS
@pytest.mark.parametrize(
    ("camel", "snake"),
    [
        pytest.param("acc_1", format_public_id("account", 42), id="camel 0"),
        pytest.param(format_public_id("account", 42), 0, id="snake 0"),
    ],
)
async def test_a_batch_cancel_conflict_is_the_conflict_whichever_alias_names_zero(
    camel: object, snake: object, camel_first: bool
) -> None:
    capture = CaptureUnary(triggers_pb2.BatchCancelTriggersResponse())
    service = AsyncTriggersService(MagicMock(), MagicMock(), None)
    with (
        patch("polyester.services.triggers.unary_auth_decoded", capture),
        pytest.raises(PolyesterValidationError) as raised,
    ):
        await service.batch_cancel(
            trigger_ids=[1],
            account=_both(camel, snake, camel_first=camel_first),  # type: ignore[arg-type]
        )
    assert str(raised.value) == CONFLICT
    assert raised.value.code is None
    assert capture.calls == 0


# A transfer listing ranks a sub-account of 0 after request validation and the
# bounds, as its server's handler does. A dict whose aliases conflict is the
# SDK's own refusal, never that sub-account of 0: it comes before a bound above
# the server's maximum and before a page token over 512 characters, whichever
# key names 0.
@pytest.mark.asyncio
@ORDERS
@pytest.mark.parametrize(
    ("camel", "snake"),
    [
        pytest.param(0, format_public_id("account", 42), id="camel 0"),
        pytest.param(format_public_id("account", 42), "acc_1", id="snake 0"),
    ],
)
@pytest.mark.parametrize(
    "extra",
    [
        pytest.param({"since": 9_223_372_036_854_776}, id="since above the maximum"),
        pytest.param({"page_token": "t" * 513}, id="513-character page token"),
    ],
)
async def test_a_transfer_listing_conflict_comes_before_its_bounds_and_page_token(
    camel: object, snake: object, camel_first: bool, extra: dict[str, object]
) -> None:
    capture = CaptureUnary(ledger_read_pb2.ListTransfersResponse())
    service = AsyncTransfersService(MagicMock(), None)
    with (
        patch("polyester.services.transfers.unary_auth_decoded", capture),
        pytest.raises(PolyesterValidationError) as raised,
    ):
        await service.list(
            account=_both(camel, snake, camel_first=camel_first),  # type: ignore[arg-type]
            **extra,  # type: ignore[arg-type]
        )
    assert str(raised.value) == CONFLICT
    assert raised.value.code is None
    assert capture.calls == 0
