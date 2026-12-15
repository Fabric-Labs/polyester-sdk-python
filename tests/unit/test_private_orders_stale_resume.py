"""A resumed private order subscription keeps its stale orders stale until the
server says otherwise.

The cached view still holds the rows the last ``Unavailable`` named, so its
``Subscribed`` clears nothing. The new server subscription re-sends a
still-current ``Unavailable`` before its ``Ready``; ``Available`` clears the
stale state, and ``Ready`` clears it only when no ``Unavailable`` came first on
that subscription. The same holds for a resubscribe on the same connection, a
consumer that joins while disconnected, and a resume the server answers with a
fresh snapshot. Driven through the public ``orders.subscribe`` against a
local ``/v1/ws/private`` server.
"""

from __future__ import annotations

import asyncio
from collections.abc import AsyncIterator
from typing import Any

import pytest
import pytest_asyncio

from polyester import AsyncPolyester, format_public_id
from polyester.codecs.decode.private_orders import stale_order_ids_from_proto
from polyester.gen.privatews.v1 import private_ws_pb2 as pb
from polyester.models import (
    PrivateOrdersConnected,
    PrivateOrdersDisconnected,
    PrivateOrdersReady,
    PrivateOrdersSnapshot,
    PrivateOrdersStale,
    PrivateOrdersUnit,
)
from polyester.realtime.client import AsyncSubscription
from tests.unit.test_private_orders_stream import (
    ACCOUNT_B58,
    EVENT_TIMEOUT,
    FakeConnection,
    FakePrivateWsServer,
    fast_backoff,  # noqa: F401  (autouse fixture)
    next_event,
    order,
    settle,
)


@pytest_asyncio.fixture(loop_scope="function")
async def server() -> AsyncIterator[FakePrivateWsServer]:
    fake = FakePrivateWsServer()
    await fake.start()
    yield fake
    await fake.aclose()


@pytest_asyncio.fixture(loop_scope="function")
async def client(server: FakePrivateWsServer) -> AsyncIterator[AsyncPolyester]:
    polyester = AsyncPolyester(
        api_key_id="ak_test",
        api_private_key="a1" * 32,
        api_url=server.api_url,
        ws_url="ws://127.0.0.1:1",
        hydrate_catalogs=False,
    )
    yield polyester
    await polyester.aclose()


def unavailable_orders(*order_ids: int) -> pb.Unavailable:
    return pb.Unavailable(reason=pb.ORDER_UNAVAILABLE, order_ids=list(order_ids))


def pending(sub: AsyncSubscription[Any]) -> list[Any]:
    """Events already queued for ``sub``, without waiting for more."""
    events = []
    while not sub._queue.empty():
        events.append(sub._queue.get_nowait())
    return events


async def subscribe(
    client: AsyncPolyester, server: FakePrivateWsServer
) -> tuple[AsyncSubscription[Any], FakeConnection]:
    task = asyncio.create_task(client.orders.subscribe(account_id=ACCOUNT_B58))
    conn = await server.next_connection()
    await conn.expect("auth")
    await conn.confirm("s1")
    sub = await asyncio.wait_for(task, EVENT_TIMEOUT)
    assert isinstance(await next_event(sub), PrivateOrdersConnected)
    return sub, conn


async def stale_and_ready(
    client: AsyncPolyester, server: FakePrivateWsServer, unavailable: pb.Unavailable
) -> tuple[AsyncSubscription[Any], FakeConnection]:
    """One working order on subscription ``s1``, reported stale before ready."""
    sub, conn = await subscribe(client, server)
    await conn.snapshot("s1", "c1", [order(1)])
    await conn.send("s1", 4, unavailable=unavailable)
    await conn.send("s1", 5, ready=pb.Ready())
    assert isinstance(await next_event(sub), PrivateOrdersSnapshot)
    stale = await next_event(sub)
    assert isinstance(stale, PrivateOrdersStale) and stale.stale is True
    assert isinstance(await next_event(sub), PrivateOrdersReady)
    return sub, conn


async def stale_then_resume(
    client: AsyncPolyester, server: FakePrivateWsServer, unavailable: pb.Unavailable
) -> tuple[AsyncSubscription[Any], FakeConnection]:
    """One working order reported stale, then a 1001 close and a confirmed resume."""
    sub, first = await stale_and_ready(client, server, unavailable)

    await first.close(1001)
    assert isinstance(await next_event(sub), PrivateOrdersDisconnected)
    second = await server.next_connection()
    await second.expect("auth")
    assert (await second.confirm("s2")).cursor == "c1"
    assert isinstance(await next_event(sub), PrivateOrdersConnected)
    return sub, second


async def join(client: AsyncPolyester) -> list[Any]:
    """What a consumer attaching to the running stream is told on joining."""
    joiner = await client.orders.subscribe(account_id=ACCOUNT_B58)
    await settle()
    events = pending(joiner)
    await joiner.aclose()
    return events


def stale_reports(events: list[Any]) -> list[tuple[bool, list[str]]]:
    return [(e.stale, e.order_ids) for e in events if isinstance(e, PrivateOrdersStale)]


async def test_a_resume_keeps_the_stale_order_until_available(
    client: AsyncPolyester, server: FakePrivateWsServer
) -> None:
    sub, second = await stale_then_resume(client, server, unavailable_orders(1))

    # The server confirms the resume and pauses: the cached row is still stale.
    await settle()
    assert pending(sub) == []
    assert stale_reports(await join(client)) == [(True, [format_public_id("order", 1)])]

    # The new subscription re-sends the same report: no change, nothing to tell.
    await second.send("s2", 1, unavailable=unavailable_orders(1))
    await second.send("s2", 2, available=pb.Available())
    cleared = await next_event(sub)
    assert isinstance(cleared, PrivateOrdersStale)
    assert cleared.stale is False and cleared.order_ids == []
    await settle()
    assert pending(sub) == []
    assert stale_reports(await join(client)) == []


async def test_a_quiet_resume_is_current_once_ready(
    client: AsyncPolyester, server: FakePrivateWsServer
) -> None:
    sub, second = await stale_then_resume(client, server, pb.Unavailable(reason=pb.FAILOVER))
    await settle()
    assert pending(sub) == []
    assert stale_reports(await join(client)) == [(True, [])]

    await second.send("s2", 1, ready=pb.Ready())
    assert isinstance(await next_event(sub), PrivateOrdersReady)
    cleared = await next_event(sub)
    assert isinstance(cleared, PrivateOrdersStale) and cleared.stale is False
    await settle()
    assert pending(sub) == []


async def test_an_order_reported_before_ready_on_the_resume_stays_stale(
    client: AsyncPolyester, server: FakePrivateWsServer
) -> None:
    sub, second = await stale_then_resume(client, server, unavailable_orders(1))
    await settle()
    assert pending(sub) == []

    await second.send("s2", 1, unavailable=unavailable_orders(2))
    await second.send("s2", 2, ready=pb.Ready())
    await second.send("s2", 3, unit=pb.Unit(prev_cursor="c1", next_cursor="c2"))
    replaced = await next_event(sub)
    assert isinstance(replaced, PrivateOrdersStale)
    assert (replaced.stale, replaced.order_ids) == (True, [format_public_id("order", 2)])
    assert isinstance(await next_event(sub), PrivateOrdersReady)
    assert isinstance(await next_event(sub), PrivateOrdersUnit)
    assert stale_reports(await join(client)) == [(True, [format_public_id("order", 2)])]

    await second.send("s2", 4, available=pb.Available())
    cleared = await next_event(sub)
    assert isinstance(cleared, PrivateOrdersStale) and cleared.stale is False


async def test_ready_after_an_unavailable_without_a_resume_leaves_it_stale(
    client: AsyncPolyester, server: FakePrivateWsServer
) -> None:
    sub, conn = await subscribe(client, server)
    await conn.snapshot("s1", "c1", [order(1)])
    await conn.send("s1", 4, unavailable=unavailable_orders(1))
    await conn.send("s1", 5, ready=pb.Ready())
    await conn.send("s1", 6, available=pb.Available())
    events = [await next_event(sub) for _ in range(4)]
    assert [type(e) for e in events] == [
        PrivateOrdersSnapshot,
        PrivateOrdersStale,
        PrivateOrdersReady,
        PrivateOrdersStale,
    ]
    assert stale_reports(events) == [(True, [format_public_id("order", 1)]), (False, [])]


async def test_an_unavailable_replaces_the_orders_the_last_one_named(
    client: AsyncPolyester, server: FakePrivateWsServer
) -> None:
    sub, conn = await subscribe(client, server)
    await conn.snapshot("s1", "c1", [order(1), order(2)])
    assert isinstance(await next_event(sub), PrivateOrdersSnapshot)
    await conn.send("s1", 4, unavailable=unavailable_orders(1, 2))
    await conn.send("s1", 5, unavailable=unavailable_orders(2))
    events = [await next_event(sub), await next_event(sub)]
    assert stale_reports(events) == [
        (True, [format_public_id("order", 1), format_public_id("order", 2)]),
        (True, [format_public_id("order", 2)]),
    ]
    assert stale_reports(await join(client)) == [(True, [format_public_id("order", 2)])]

    # A whole-view report replaces it too.
    await conn.send("s1", 6, unavailable=pb.Unavailable(reason=pb.VIEW_BEHIND))
    whole = await next_event(sub)
    assert isinstance(whole, PrivateOrdersStale)
    assert (whole.stale, whole.order_ids) == (True, [])


async def test_an_unavailable_before_a_delayed_snapshot_still_holds_at_ready(
    client: AsyncPolyester, server: FakePrivateWsServer
) -> None:
    # A snapshot that waits for server capacity: the Unavailable that applies
    # comes before the snapshot, and Ready does not clear it.
    sub, conn = await subscribe(client, server)
    await conn.send("s1", 1, unavailable=unavailable_orders(1))
    await conn.send("s1", 2, snapshot_begin=pb.SnapshotBegin(epoch=1))
    await conn.send("s1", 3, snapshot_page=pb.SnapshotPage(orders=[order(1)]))
    await conn.send("s1", 4, snapshot_end=pb.SnapshotEnd(cursor="c1", count=1))
    await conn.send("s1", 5, ready=pb.Ready())
    events = [await next_event(sub) for _ in range(3)]
    assert [type(e) for e in events] == [
        PrivateOrdersStale,
        PrivateOrdersSnapshot,
        PrivateOrdersReady,
    ]
    assert stale_reports(events) == [(True, [format_public_id("order", 1)])]
    await settle()
    assert pending(sub) == []


async def test_an_outage_that_ends_before_ready_leaves_the_view_current(
    client: AsyncPolyester, server: FakePrivateWsServer
) -> None:
    # Unavailable, then Available, then Ready: Available ended the outage, so
    # the view is current at Ready.
    sub, conn = await subscribe(client, server)
    await conn.snapshot("s1", "c1", [order(1)])
    await conn.send("s1", 4, unavailable=pb.Unavailable(reason=pb.FAILOVER))
    await conn.send("s1", 5, available=pb.Available())
    await conn.send("s1", 6, ready=pb.Ready())
    events = [await next_event(sub) for _ in range(4)]
    assert [type(e) for e in events] == [
        PrivateOrdersSnapshot,
        PrivateOrdersStale,
        PrivateOrdersStale,
        PrivateOrdersReady,
    ]
    assert stale_reports(events) == [(True, []), (False, [])]
    await settle()
    assert pending(sub) == []


@pytest.mark.parametrize(
    "reason",
    [
        pb.UNAVAILABLE_REASON_UNSPECIFIED,
        pb.VIEW_BEHIND,
        pb.NOT_READY,
        pb.FAILOVER,
        pb.BOUNDARY_UNAVAILABLE,
    ],
    ids=pb.UnavailableReason.Name,
)
def test_only_an_order_unavailable_report_names_orders(reason: int) -> None:
    # The contract lists orders for ORDER_UNAVAILABLE only: any other reason
    # covers the whole view, whatever order IDs the frame carries.
    assert stale_order_ids_from_proto(pb.Unavailable(reason=reason, order_ids=[1, 2])) == []
    assert stale_order_ids_from_proto(unavailable_orders(1, 2)) == [
        format_public_id("order", 1),
        format_public_id("order", 2),
    ]


async def test_a_whole_view_report_names_no_orders(
    client: AsyncPolyester, server: FakePrivateWsServer
) -> None:
    sub, conn = await subscribe(client, server)
    await conn.snapshot("s1", "c1", [order(1)])
    assert isinstance(await next_event(sub), PrivateOrdersSnapshot)
    await conn.send("s1", 4, unavailable=pb.Unavailable(reason=pb.VIEW_BEHIND, order_ids=[1]))
    whole = await next_event(sub)
    assert isinstance(whole, PrivateOrdersStale)
    assert (whole.stale, whole.order_ids) == (True, [])
    assert stale_reports(await join(client)) == [(True, [])]


async def test_a_resubscribe_on_the_same_connection_keeps_the_stale_order(
    client: AsyncPolyester, server: FakePrivateWsServer
) -> None:
    sub, conn = await stale_and_ready(client, server, unavailable_orders(1))

    # The server ends the subscription; the SDK subscribes again on the same socket.
    await conn.send("s1", unsubscribed=pb.Unsubscribed(reason=pb.Unsubscribed.TOKEN_EXPIRED))
    assert isinstance(await next_event(sub), PrivateOrdersDisconnected)
    assert (await conn.confirm("s2")).cursor == "c1"
    assert isinstance(await next_event(sub), PrivateOrdersConnected)
    await settle()
    assert pending(sub) == []
    assert stale_reports(await join(client)) == [(True, [format_public_id("order", 1)])]

    # The Unavailable s1 saw does not carry over: with none on s2, its Ready
    # ends the stale state.
    await conn.send("s2", 1, ready=pb.Ready())
    assert isinstance(await next_event(sub), PrivateOrdersReady)
    cleared = await next_event(sub)
    assert isinstance(cleared, PrivateOrdersStale)
    assert (cleared.stale, cleared.order_ids) == (False, [])
    await settle()
    assert pending(sub) == []
    assert len(server.all) == 1


async def test_a_consumer_joining_during_a_disconnect_gets_the_stale_order(
    client: AsyncPolyester, server: FakePrivateWsServer
) -> None:
    sub, first = await stale_and_ready(client, server, unavailable_orders(1))
    await first.close(1001)
    assert isinstance(await next_event(sub), PrivateOrdersDisconnected)

    joining = asyncio.create_task(client.orders.subscribe(account_id=ACCOUNT_B58))
    second = await server.next_connection()
    await second.expect("auth")
    # Joining a confirmed subscription returns at once; it hears nothing until the resume.
    joiner = await asyncio.wait_for(joining, EVENT_TIMEOUT)
    await settle()
    assert pending(joiner) == []
    assert (await second.confirm("s2")).cursor == "c1"
    assert isinstance(await next_event(sub), PrivateOrdersConnected)
    await settle()
    caught_up = pending(joiner)
    assert [type(e) for e in caught_up] == [
        PrivateOrdersConnected,
        PrivateOrdersSnapshot,
        PrivateOrdersStale,
    ]
    assert stale_reports(caught_up) == [(True, [format_public_id("order", 1)])]
    assert pending(sub) == []

    # The resumed subscription re-sends the report, then the view catches up:
    # each consumer hears the change once.
    await second.send("s2", 1, unavailable=unavailable_orders(1))
    await second.send("s2", 2, ready=pb.Ready())
    await second.send("s2", 3, available=pb.Available())
    for consumer in (sub, joiner):
        assert isinstance(await next_event(consumer), PrivateOrdersReady)
        cleared = await next_event(consumer)
        assert isinstance(cleared, PrivateOrdersStale)
        assert (cleared.stale, cleared.order_ids) == (False, [])
    await settle()
    assert pending(sub) == [] and pending(joiner) == []
    await joiner.aclose()


async def test_a_resync_during_a_resume_keeps_the_stale_order_until_ready(
    client: AsyncPolyester, server: FakePrivateWsServer
) -> None:
    sub, second = await stale_then_resume(client, server, unavailable_orders(1))

    # The resume cursor is too old: a fresh snapshot replaces the rows, which
    # says nothing about whether they are current.
    await second.send(
        "s2", 1, resync_required=pb.ResyncRequired(reason=pb.ResyncRequired.CURSOR_EXPIRED)
    )
    await second.send("s2", 2, snapshot_begin=pb.SnapshotBegin(epoch=2))
    await second.send("s2", 3, snapshot_page=pb.SnapshotPage(orders=[order(1, 2), order(3)]))
    await second.send("s2", 4, snapshot_end=pb.SnapshotEnd(cursor="r1", count=2))
    snapshot = await next_event(sub)
    assert isinstance(snapshot, PrivateOrdersSnapshot)
    assert [o.order_id for o in snapshot.orders] == [
        format_public_id("order", 1),
        format_public_id("order", 3),
    ]
    await settle()
    assert pending(sub) == []
    assert stale_reports(await join(client)) == [(True, [format_public_id("order", 1)])]

    # No Unavailable on the resumed subscription before its Ready: the view is current.
    await second.send("s2", 5, ready=pb.Ready())
    assert isinstance(await next_event(sub), PrivateOrdersReady)
    cleared = await next_event(sub)
    assert isinstance(cleared, PrivateOrdersStale)
    assert (cleared.stale, cleared.order_ids) == (False, [])
    await settle()
    assert pending(sub) == []
