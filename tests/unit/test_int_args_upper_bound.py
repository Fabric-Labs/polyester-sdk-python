"""A public integer argument above its wire field's range is refused before
sending with :class:`PolyesterValidationError`, naming the argument, as one
below it is; the top of the range is sent as given."""

from __future__ import annotations

from collections.abc import Callable
from typing import Any
from unittest.mock import patch

import pytest

from polyester import AsyncPolyester
from polyester.errors import PolyesterValidationError
from tests.hardening_support import make_test_credentials

UINT64_MAX = 2**64 - 1
UINT32_MAX = 2**32 - 1
INT32_MAX = 2**31 - 1


class _Sent(Exception):
    """Raised in place of sending: the request passed every check."""


async def _capture(_transport: Any, _client: Any, _call: Any, request: Any, *_: Any, **__: Any):
    raise _Sent(request)


# (argument, wire maximum, the module whose send helper is patched, the
# helper, the call, the request field it sets)
Call = Callable[[AsyncPolyester, int], Any]
CASES: list[tuple[str, int, str, str, Call, str]] = [
    (
        "alerts.update expected_revision",
        UINT64_MAX,
        "alerts",
        "unary_auth_decoded",
        lambda c, v: c.alerts.update(alert_id=1, expected_revision=v),
        "expected_revision",
    ),
    (
        "address_book.update_entry expected_revision",
        UINT64_MAX,
        "address_book",
        "unary_auth_decoded",
        lambda c, v: c.address_book.update_entry(
            address_book_entry_id=1, expected_revision=v, label="x"
        ),
        "expected_revision",
    ),
    (
        "address_book.get_view minimum_view_revision",
        UINT64_MAX,
        "address_book",
        "unary_auth_decoded",
        lambda c, v: c.address_book.get_view(sub_account_id=1, minimum_view_revision=v),
        "minimum_view_revision",
    ),
    (
        "balances.get_balance_history ledger",
        UINT32_MAX,
        "balances",
        "unary_auth_decoded",
        lambda c, v: c.balances.get_balance_history(sub_account_id=1, ledger=v),
        "ledger",
    ),
    (
        "balances.get_balance_history account_codes",
        INT32_MAX,
        "balances",
        "unary_auth_decoded",
        lambda c, v: c.balances.get_balance_history(sub_account_id=1, account_codes=[v]),
        "account_codes",
    ),
    (
        "balances.get_equity_history account_codes",
        INT32_MAX,
        "balances",
        "unary_auth_decoded",
        lambda c, v: c.balances.get_equity_history(sub_account_id=1, account_codes=[v]),
        "account_codes",
    ),
    (
        "chain_analytics.get_unified_asset_balances asset_id",
        UINT32_MAX,
        "chain_analytics",
        "unary_public_decoded",
        lambda c, v: c.chain_analytics.get_unified_asset_balances(asset_id=v, range="1d"),
        "asset_id",
    ),
    (
        "chain_analytics.get_zipped_asset_supply zipped_asset_id",
        UINT32_MAX,
        "chain_analytics",
        "unary_public_decoded",
        lambda c, v: c.chain_analytics.get_zipped_asset_supply(zipped_asset_id=v, range="1d"),
        "zipped_asset_id",
    ),
    (
        "deposit.list_addresses chain_id",
        UINT32_MAX,
        "deposit",
        "unary_auth_decoded",
        lambda c, v: c.deposit.list_addresses(chain_id=v, sub_account_id=1),
        "chain_id",
    ),
    (
        "trades.list through_generation",
        UINT32_MAX,
        "trades",
        "unary_auth_decoded",
        lambda c, v: c.trades.list(sub_account_id=1, lineage_id=1, through_generation=v),
        "through_generation",
    ),
]


def _client() -> AsyncPolyester:
    creds = make_test_credentials()
    return AsyncPolyester(
        api_url="http://127.0.0.1:1",
        api_key_id=creds.key_id,
        api_private_key=creds.private_key,
        hydrate_catalogs=False,
    )


@pytest.mark.parametrize(
    ("name", "top", "module", "helper", "call", "field"), CASES, ids=[c[0] for c in CASES]
)
async def test_an_integer_argument_above_its_wire_range_is_refused(
    name: str, top: int, module: str, helper: str, call: Call, field: str
) -> None:
    client = _client()
    target = f"polyester.services.{module}.{helper}"
    try:
        with patch(target, _capture):
            with pytest.raises(_Sent) as sent:
                await call(client, top)
            value = getattr(sent.value.args[0], field)
            assert (list(value) if field == "account_codes" else value) in (top, [top])
            with pytest.raises(PolyesterValidationError) as refused:
                await call(client, top + 1)
        assert field in str(refused.value), str(refused.value)
    finally:
        await client.aclose()
