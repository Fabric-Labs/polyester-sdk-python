"""Cancelling ``aclose`` cancels its caller, as cancelling any await does, and
the client is still closed."""

from __future__ import annotations

import asyncio
import gc
import time
from dataclasses import replace

import pytest

import polyester.client as client_module
from polyester import AsyncPolyester
from polyester.errors import PolyesterError


async def test_a_cancelled_aclose_raises_cancelled_error_and_still_closes(monkeypatch) -> None:
    reading = asyncio.Event()

    async def slow_to_stop(_client, _timeout_ms):
        # A spot read that takes a moment to stop once cancelled, so aclose is
        # still waiting for it when its own caller is cancelled.
        reading.set()
        try:
            await asyncio.sleep(30)
        except asyncio.CancelledError:
            await asyncio.sleep(0.2)
            raise

    monkeypatch.setattr(
        client_module, "SPOT_CONFIG", replace(client_module.SPOT_CONFIG, read=slow_to_stop)
    )
    client = AsyncPolyester(hydrate_catalogs=False)
    client._catalog_task = asyncio.create_task(client._hydrate_spot(time.monotonic() + 30))
    await reading.wait()

    closing = asyncio.create_task(client.aclose())
    await asyncio.sleep(0.05)
    closing.cancel()
    with pytest.raises(asyncio.CancelledError):
        await closing
    assert closing.cancelled()

    # The close went through all the same: calls are refused, and the
    # startup load ends.
    with pytest.raises(PolyesterError, match="client is closed"):
        await client.market_data.get_spot_config()
    await asyncio.wait((client._catalog_task,), timeout=1)
    assert client._catalog_task.done()


def test_a_load_failing_after_a_cancelled_aclose_leaves_no_unretrieved_exception(
    monkeypatch,
) -> None:
    async def fails_once_cancelled(*_args, **_kwargs):
        # A catalog load that, once cancelled, takes a moment and then fails
        # with an error of its own, which the client's load does not catch:
        # its task ends with it after the cancelled close stopped waiting.
        try:
            await asyncio.sleep(30)
        except asyncio.CancelledError:
            await asyncio.sleep(0.1)
            raise RuntimeError("stopped badly") from None

    monkeypatch.setattr(client_module, "load_catalog", fails_once_cancelled)

    async def body() -> None:
        client = AsyncPolyester(hydrate_catalogs=False)
        client._catalog_task = asyncio.create_task(client._hydrate_spot(time.monotonic() + 30))
        await asyncio.sleep(0.01)
        closing = asyncio.create_task(client.aclose())
        await asyncio.sleep(0.02)
        closing.cancel()
        with pytest.raises(asyncio.CancelledError):
            await closing
        await asyncio.wait((client._catalog_task,), timeout=1)
        assert client._catalog_task.done() and not client._catalog_task.cancelled()
        # The load ended with its error, which only the done callback retrieves.
        assert client._spot_failure is None

    seen: list[dict] = []
    loop = asyncio.new_event_loop()
    loop.set_exception_handler(lambda _loop, context: seen.append(context))
    try:
        loop.run_until_complete(body())
    finally:
        loop.close()
    gc.collect()
    assert seen == [], [context.get("message") for context in seen]
