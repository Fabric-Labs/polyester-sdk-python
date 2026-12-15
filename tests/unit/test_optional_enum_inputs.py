"""An optional enum input is left out only when it is omitted (``None``).

``market_data.get_trades(side=...)``, ``address_book.list_entries(kind=...)``,
``address_book.list_transfer_counterparties(direction=..., kind=...)``,
``orders.modify(behavior=...)``, ``triggers.list_events(event_type=...)`` and
``social_verification.start(method=...)`` read ``None`` as "no filter" or "the
default".
Any other value must name a member: an empty, blank, falsy or unknown value is
refused before anything is sent, never read as if it were omitted.
"""

from __future__ import annotations

from collections.abc import AsyncIterator, Awaitable, Callable
from typing import Any

import pytest
import pytest_asyncio

from polyester import AsyncPolyester
from polyester.errors import PolyesterValidationError
from polyester.models import OrderId
from tests.hardening_support import (
    HttpScript,
    MockHttpServer,
    ParsedRequest,
    make_test_credentials,
)

REFUSED: list[Any] = ["", 0, False, " ", "both"]


@pytest_asyncio.fixture(loop_scope="function")
async def client() -> AsyncIterator[tuple[AsyncPolyester, list[str]]]:
    seen: list[str] = []

    async def handler(req: ParsedRequest) -> HttpScript:
        seen.append(req.path)
        return HttpScript.not_found()

    http = await MockHttpServer.spawn(handler)
    creds = make_test_credentials()
    out = AsyncPolyester(
        api_url=http.base_url,
        api_key_id=creds.key_id,
        api_private_key=creds.private_key,
        hydrate_catalogs=False,
    )
    out.catalogs.hydrate_spot_config(
        {
            "pairs": [
                {
                    "symbol": "BTC-USDT",
                    "symbol_id": 1,
                    "base_quantity_scale": 8,
                    "quote_quantity_scale": 6,
                }
            ]
        }
    )
    yield out, seen
    await out.aclose()
    await http.aclose()


Call = Callable[[AsyncPolyester, Any], Awaitable[Any]]
CALLS: dict[str, tuple[Call, str]] = {
    "market_data.get_trades side": (
        lambda c, v: c.market_data.get_trades(symbol="BTC-USDT", side=v),
        "get_trades side must be 'buy' or 'sell'",
    ),
    "address_book.list_entries kind": (
        lambda c, v: c.address_book.list_entries(kind=v),
        "kind must be one of",
    ),
    "address_book.list_transfer_counterparties direction": (
        lambda c, v: c.address_book.list_transfer_counterparties(direction=v),
        "direction must be one of",
    ),
    "address_book.list_transfer_counterparties kind": (
        lambda c, v: c.address_book.list_transfer_counterparties(kind=v),
        "kind must be one of",
    ),
    "orders.modify behavior": (
        lambda c, v: c.orders.modify(
            key=OrderId("ord_9"), symbol="BTC-USDT", new_price="100", behavior=v
        ),
        "behavior must be amend_or_replace, amend_only, or replace_only",
    ),
    "triggers.list_events event_type": (
        lambda c, v: c.triggers.list_events(trigger_id="trg_9", event_type=v),
        "invalid trigger event type",
    ),
    "social_verification.start method": (
        lambda c, v: c.social_verification.start(provider="twitter", method=v),
        "unknown method",
    ),
}


@pytest.mark.parametrize("name", CALLS)
@pytest.mark.parametrize("value", REFUSED, ids=repr)
async def test_a_value_that_names_no_member_is_refused_before_sending(
    client: tuple[AsyncPolyester, list[str]], name: str, value: Any
) -> None:
    polyester, seen = client
    call, message = CALLS[name]
    with pytest.raises(PolyesterValidationError, match=message):
        await call(polyester, value)
    assert seen == []
