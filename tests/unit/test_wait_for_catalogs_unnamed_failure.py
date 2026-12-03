"""A catalog load that ends with an error the hydration does not name still
fails the wait, never reads as loaded."""

from __future__ import annotations

import asyncio
import time
from dataclasses import replace

import pytest

import polyester.client as client_module
from polyester import AsyncPolyester
from polyester.errors import PolyesterCatalogHydrationError


class Unexpected(Exception):
    """An error a catalog load does not expect."""


@pytest.mark.parametrize(
    ("source", "start", "wait"),
    [
        ("SPOT_CONFIG", "_hydrate_spot", "wait_for_catalogs"),
        ("FUNDING_CONFIG", "_hydrate_funding", "wait_for_funding_catalog"),
    ],
)
async def test_a_load_ended_by_an_unnamed_error_fails_the_wait(
    monkeypatch, source: str, start: str, wait: str
) -> None:
    async def read(_client, _timeout_ms):
        raise Unexpected("boom")

    monkeypatch.setattr(client_module, source, replace(getattr(client_module, source), read=read))
    client = AsyncPolyester(hydrate_catalogs=False)
    task = asyncio.create_task(getattr(client, start)(time.monotonic() + 5))
    if start == "_hydrate_spot":
        client._catalog_task = task
    else:
        client._funding_task = task
    try:
        for _ in range(2):  # every waiter, not only the first
            with pytest.raises(PolyesterCatalogHydrationError) as info:
                await getattr(client, wait)()
            assert isinstance(info.value.__cause__, Unexpected), repr(info.value.__cause__)
    finally:
        await client.aclose()
