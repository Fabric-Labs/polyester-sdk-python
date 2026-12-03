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
            assert info.value.failure == "error"
            assert info.value.attempts == 1
        # The catalog's state says so too: it is unusable, with the reason,
        # and the spot config's failure is the client's last catalog error.
        name = "spot config" if source == "SPOT_CONFIG" else "funding config"
        assert client.catalogs.is_unusable
        assert name in (client.catalogs.unusable_reason or ""), client.catalogs.unusable_reason
        last = client.catalogs_last_error
        if source == "SPOT_CONFIG":
            assert isinstance(last, Unexpected), repr(last)
        else:
            assert last is None, repr(last)
    finally:
        await client.aclose()
