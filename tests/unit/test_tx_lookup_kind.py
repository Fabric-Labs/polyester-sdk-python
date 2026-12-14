"""A transaction lookup's ``lookup_kind`` is ``"source"`` or ``"any"``.

``lifecycle.list_flows_by_tx`` and ``lifecycle.get_flow_by_tx`` search every
transaction of a flow when ``lookup_kind`` is omitted (``"any"``), and only
its source transaction with ``"source"``. Any other value, a typo, another
case, a blank, ``""`` or ``"unspecified"`` included, is refused before
anything is sent, never read as the wider ``"any"`` search.
"""

from __future__ import annotations

import asyncio
from collections.abc import AsyncIterator, Awaitable, Callable
from typing import Any

import pytest
import pytest_asyncio

from polyester import AsyncPolyester, Polyester
from polyester.errors import PolyesterValidationError
from polyester.gen.chain.lifecycle.v1 import lifecycle_read_pb2 as lr
from tests.hardening_support import (
    HttpScript,
    MockHttpServer,
    ParsedRequest,
    connect_proto_response,
    make_test_credentials,
)

TX_HASH = "0x" + "ab" * 32
OMITTED = object()
REFUSED_KINDS: list[Any] = [
    "soruce",
    "source ",
    " any",
    "",
    " ",
    "destination",
    "nonsense",
    "unspecified",
    "TX_UNSPECIFIED",
    "TX_SOURCE",
    "TX_ANY",
    "SOURCE",
    "Any",
    None,
]


class Server:
    def __init__(self, base_url: str, seen: list[tuple[str, lr.ListFlowsByTxRequest]]) -> None:
        self.base_url = base_url
        self.seen = seen


@pytest_asyncio.fixture(loop_scope="function")
async def server() -> AsyncIterator[Server]:
    seen: list[tuple[str, lr.ListFlowsByTxRequest]] = []

    async def handler(req: ParsedRequest) -> HttpScript:
        seen.append((req.path, lr.ListFlowsByTxRequest.FromString(req.body)))
        return connect_proto_response(lr.ListFlowsByTxResponse().SerializeToString())

    http = await MockHttpServer.spawn(handler)
    yield Server(http.base_url, seen)
    await http.aclose()


def _kwargs(base_url: str) -> dict[str, Any]:
    creds = make_test_credentials()
    return {
        "api_url": base_url,
        "api_key_id": creds.key_id,
        "api_private_key": creds.private_key,
        "hydrate_catalogs": False,
    }


Lookup = Callable[[Any, Any], Any]


def _with_kind(call: Callable[..., Any]) -> Lookup:
    def lookup(lifecycle: Any, kind: Any) -> Any:
        if kind is OMITTED:
            return call(lifecycle, tx_hash=TX_HASH)
        return call(lifecycle, tx_hash=TX_HASH, lookup_kind=kind)

    return lookup


LOOKUPS: dict[str, Lookup] = {
    "list_flows_by_tx": _with_kind(lambda lifecycle, **kw: lifecycle.list_flows_by_tx(**kw)),
    "get_flow_by_tx": _with_kind(lambda lifecycle, **kw: lifecycle.get_flow_by_tx(**kw)),
}


async def _call_async(server: Server, lookup: Lookup, kind: Any) -> None:
    client = AsyncPolyester(**_kwargs(server.base_url))
    try:
        await lookup(client.lifecycle, kind)
    finally:
        await client.aclose()


async def _call_sync(server: Server, lookup: Lookup, kind: Any) -> None:
    def run() -> None:
        client = Polyester(**_kwargs(server.base_url))
        try:
            lookup(client.lifecycle, kind)
        finally:
            client.close()

    # The facade blocks its caller; the local server keeps serving this loop.
    await asyncio.to_thread(run)


CALLERS: dict[str, Callable[[Server, Lookup, Any], Awaitable[None]]] = {
    "async": _call_async,
    "sync": _call_sync,
}


@pytest.mark.parametrize("caller", CALLERS)
@pytest.mark.parametrize("name", LOOKUPS)
@pytest.mark.parametrize("kind", REFUSED_KINDS, ids=repr)
async def test_a_kind_that_is_not_source_or_any_is_refused_before_sending(
    server: Server, caller: str, name: str, kind: Any
) -> None:
    with pytest.raises(PolyesterValidationError, match="lookup_kind must be 'source' or 'any'"):
        await CALLERS[caller](server, LOOKUPS[name], kind)
    assert server.seen == []


@pytest.mark.parametrize("caller", CALLERS)
@pytest.mark.parametrize("name", LOOKUPS)
@pytest.mark.parametrize(
    ("kind", "wire"),
    [("source", lr.TX_SOURCE), ("any", lr.TX_ANY), (OMITTED, lr.TX_ANY)],
    ids=["source", "any", "omitted"],
)
async def test_source_any_or_omitted_is_sent(
    server: Server, caller: str, name: str, kind: Any, wire: int
) -> None:
    await CALLERS[caller](server, LOOKUPS[name], kind)
    assert [path for path, _ in server.seen] == [
        "/chain.lifecycle.v1.LifecycleReadService/ListFlowsByTx"
    ]
    assert server.seen[0][1].lookup_kind == wire
