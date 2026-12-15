"""An input the SDK refuses on its own is refused before the catalogs are awaited.

A ``side`` on ``orders.cancel_all``, ``orders.cancel_all_after`` and
``market_data.get_trades``, or a ``behavior`` on ``orders.modify``, needs no
catalog to check. A failed or pending catalog load must never hide its
validation error behind a catalog error or a wait.
"""

from __future__ import annotations

import asyncio
from collections.abc import AsyncIterator, Awaitable, Callable
from typing import Any

import pytest
import pytest_asyncio

from polyester import AsyncPolyester
from polyester.errors import PolyesterCatalogHydrationError, PolyesterValidationError
from polyester.models import OrderId
from tests.hardening_support import (
    HttpScript,
    MockHttpServer,
    ParsedRequest,
    make_test_credentials,
)


def _catalog_wait(outcome: str, waits: list[str]) -> Callable[[], Awaitable[None]]:
    """A catalog wait that records each call, then fails or never ends."""

    async def wait() -> None:
        waits.append(outcome)
        if outcome == "failed":
            raise PolyesterCatalogHydrationError("spot config unavailable")
        await asyncio.Event().wait()

    return wait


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
    yield out, seen
    await out.aclose()
    await http.aclose()


Call = Callable[[AsyncPolyester, Any], Awaitable[Any]]
CALLS: dict[str, tuple[str, Call, str]] = {
    "orders.cancel_all side": (
        "orders",
        lambda c, v: c.orders.cancel_all(symbol="BTC-USDT", side=v, dry_run=True),
        "side must be buy or sell",
    ),
    "orders.cancel_all_after side": (
        "orders",
        lambda c, v: c.orders.cancel_all_after(timeout_sec=15, symbol="BTC-USDT", side=v),
        "side must be buy or sell",
    ),
    "market_data.get_trades side": (
        "market_data",
        lambda c, v: c.market_data.get_trades(symbol="BTC-USDT", side=v),
        "get_trades side must be 'buy' or 'sell'",
    ),
    "orders.modify behavior": (
        "orders",
        lambda c, v: c.orders.modify(
            key=OrderId("ord_9"), symbol="BTC-USDT", new_price="100", behavior=v
        ),
        "behavior must be amend_or_replace, amend_only, or replace_only",
    ),
}


@pytest.mark.parametrize("catalogs", ["failed", "pending"])
@pytest.mark.parametrize("name", CALLS)
@pytest.mark.parametrize("value", ["", 0, "both"], ids=repr)
async def test_a_refused_input_is_refused_before_the_catalogs_are_awaited(
    client: tuple[AsyncPolyester, list[str]], name: str, value: Any, catalogs: str
) -> None:
    polyester, seen = client
    service, call, message = CALLS[name]
    waits: list[str] = []
    getattr(polyester, service)._wait_for_catalogs = _catalog_wait(catalogs, waits)
    with pytest.raises(PolyesterValidationError, match=message):
        await asyncio.wait_for(call(polyester, value), 1)
    assert waits == []
    assert seen == []
