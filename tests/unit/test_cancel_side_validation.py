"""An order cancel's ``side`` narrows it to one side only when it names one.

``orders.cancel_all`` and ``orders.cancel_all_after`` cancel both sides when
``side`` is omitted (``None``). Any other value must be ``"buy"`` or
``"sell"``, in any case: an empty, blank, falsy or unknown side is refused
before anything is sent, never read as "both sides".
"""

from __future__ import annotations

import asyncio
from collections.abc import AsyncIterator, Awaitable, Callable
from typing import Any

import pytest
import pytest_asyncio
from google.protobuf.message import Message

from polyester import AsyncPolyester, Polyester
from polyester.errors import PolyesterValidationError
from polyester.gen.orders.v1 import orders_pb2
from tests.hardening_support import (
    HttpScript,
    MockHttpServer,
    ParsedRequest,
    connect_response,
    make_test_credentials,
    read_connect_request,
)

SERVICE = "/orders.v1.OrdersService/"
ANSWERS: dict[str, tuple[type[Message], Message]] = {
    "CancelAllOrders": (
        orders_pb2.CancelAllOrdersRequest,
        orders_pb2.CancelAllOrdersResponse(
            status=orders_pb2.CancelAllOrdersResponse.Status.DRY_RUN, ts_ns=1
        ),
    ),
    "CancelAllAfter": (
        orders_pb2.CancelAllAfterRequest,
        orders_pb2.CancelAllAfterResponse(
            status=orders_pb2.CancelAllAfterResponse.Status.ARMED,
            effective_timeout_sec=15,
            expires_at_ts_ns=2,
            ts_ns=1,
        ),
    ),
}
REFUSED_SIDES: list[Any] = ["", 0, False, " ", "both"]


class Server:
    def __init__(self, base_url: str) -> None:
        self.base_url = base_url
        self.seen: list[tuple[str, Any]] = []


@pytest_asyncio.fixture(loop_scope="function")
async def server() -> AsyncIterator[Server]:
    seen: list[tuple[str, Any]] = []

    async def handler(req: ParsedRequest) -> HttpScript:
        method = req.path.removeprefix(SERVICE)
        if method not in ANSWERS:
            seen.append((req.path, None))
            return HttpScript.not_found()
        request_type, response = ANSWERS[method]
        seen.append((method, read_connect_request(req, request_type)))
        return connect_response(req, response)

    http = await MockHttpServer.spawn(handler)
    out = Server(http.base_url)
    out.seen = seen
    yield out
    await http.aclose()


def _kwargs(base_url: str) -> dict[str, Any]:
    creds = make_test_credentials()
    return {
        "api_url": base_url,
        "api_key_id": creds.key_id,
        "api_private_key": creds.private_key,
        "hydrate_catalogs": False,
    }


Cancel = Callable[[Any, Any], Any]
# Each cancel, called with a side, on the async client and on the sync facade.
CANCELS: dict[str, tuple[str, Cancel]] = {
    "cancel_all": (
        "CancelAllOrders",
        lambda orders, side: orders.cancel_all(side=side, dry_run=True),
    ),
    "cancel_all_after": (
        "CancelAllAfter",
        lambda orders, side: orders.cancel_all_after(timeout_sec=15, side=side),
    ),
}


async def _call_async(server: Server, cancel: Cancel, side: Any) -> None:
    client = AsyncPolyester(**_kwargs(server.base_url))
    try:
        await cancel(client.orders, side)
    finally:
        await client.aclose()


async def _call_sync(server: Server, cancel: Cancel, side: Any) -> None:
    def run() -> None:
        client = Polyester(**_kwargs(server.base_url))
        try:
            cancel(client.orders, side)
        finally:
            client.close()

    # The facade blocks its caller; the local server keeps serving this loop.
    await asyncio.to_thread(run)


CALLERS: dict[str, Callable[[Server, Cancel, Any], Awaitable[None]]] = {
    "async": _call_async,
    "sync": _call_sync,
}


@pytest.mark.parametrize("caller", CALLERS)
@pytest.mark.parametrize("name", CANCELS)
@pytest.mark.parametrize("side", REFUSED_SIDES, ids=repr)
async def test_a_side_that_names_no_side_is_refused_before_sending(
    server: Server, caller: str, name: str, side: Any
) -> None:
    _, cancel = CANCELS[name]
    with pytest.raises(PolyesterValidationError, match="side must be buy or sell"):
        await CALLERS[caller](server, cancel, side)
    assert server.seen == []


@pytest.mark.parametrize("caller", CALLERS)
@pytest.mark.parametrize("name", CANCELS)
@pytest.mark.parametrize(
    ("side", "wire"),
    [
        ("buy", orders_pb2.BUY),
        ("sell", orders_pb2.SELL),
        ("SELL", orders_pb2.SELL),
        (None, orders_pb2.SIDE_UNSPECIFIED),
    ],
    ids=repr,
)
async def test_a_named_or_omitted_side_is_sent(
    server: Server, caller: str, name: str, side: Any, wire: int
) -> None:
    method, cancel = CANCELS[name]
    await CALLERS[caller](server, cancel, side)
    assert [seen_method for seen_method, _ in server.seen] == [method]
    # Omitted, the side is left unset on the wire: the cancel covers both sides.
    assert server.seen[0][1].side == wire
