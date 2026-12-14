"""A live reset replaces the managed book whatever its sequence, and a reconnect
snapshot older than the book (of an older epoch, or behind it in the same one) is
never published, through public paths against real local sockets."""

from __future__ import annotations

import asyncio

from polyester.models.realtime import OrderBookDeltaUpdate
from polyester.orderbook import apply_delta
from tests.unit.test_orderbook_published_depths import (
    BEST_BID,
    WAIT,
    channel_for,
    harness,
    next_view,
    subscribed_channel,
)


def seen(view) -> tuple[str, bool, int]:
    return view.book_seq, view.available, view.bids[0].qty.scaled if view.bids else 0


async def open_book(h, gaps: list[int]):
    """A book at epoch 7, sequence 100, its best bid 100, then at 101 with 101."""
    h.market.epoch, h.market.seq = 7, 100
    h.market.bids[BEST_BID] = 100
    sub = await h.client.orderbook.create_subscription(
        symbol="BTC-USDT", depth=10, on_sequence_gap=lambda: gaps.append(1)
    )
    assert await subscribed_channel(h.server) == channel_for(20)
    assert seen(await next_view(sub)) == ("100", True, 100)
    await h.market.send(20, start=100, end=101, bids={BEST_BID: 101})
    assert seen(await next_view(sub)) == ("101", True, 101)
    return sub


async def reconnect(h) -> None:
    """Close the socket as a server restart would; the resubscribe recovers nothing."""
    await h.server.conns[channel_for(20)][-1].close(1012)
    assert await subscribed_channel(h.server) == channel_for(20)


# ---------------------------------------------------------------- live resets


async def test_a_live_reset_whose_sequence_restarts_replaces_the_book() -> None:
    async with harness() as h:
        gaps: list[int] = []
        async with await open_book(h, gaps) as sub:
            await h.market.send(20, start=0, end=1, reset=True, bids={BEST_BID: 1})
            assert seen(await next_view(sub, what="view of the reset")) == ("1", True, 1)
            await h.market.send(20, start=1, end=2, bids={BEST_BID: 2})
            assert seen(await next_view(sub)) == ("2", True, 2)
            assert gaps == []


async def test_a_live_reset_whose_sequence_restarts_ends_a_gap() -> None:
    async with harness() as h:
        gaps: list[int] = []
        async with await open_book(h, gaps) as sub:
            await h.market.send(20, start=105, end=106, bids={BEST_BID: 106})
            assert seen(await next_view(sub)) == ("101", False, 101)
            await h.market.send(20, start=0, end=1, reset=True, bids={BEST_BID: 1})
            assert seen(await next_view(sub, what="view of the reset")) == ("1", True, 1)
            await h.market.send(20, start=1, end=2, bids={BEST_BID: 2})
            assert seen(await next_view(sub)) == ("2", True, 2)
            assert gaps == [1]


async def test_a_live_reset_at_the_book_sequence_replaces_the_book() -> None:
    async with harness() as h:
        gaps: list[int] = []
        async with await open_book(h, gaps) as sub:
            await h.market.send(20, start=101, end=101, reset=True, bids={BEST_BID: 7})
            assert seen(await next_view(sub, what="view of the reset")) == ("101", True, 7)


async def test_two_live_resets_in_a_row_each_replace_the_book() -> None:
    async with harness() as h:
        gaps: list[int] = []
        async with await open_book(h, gaps) as sub:
            await h.market.send(20, start=0, end=1, reset=True, bids={BEST_BID: 1})
            assert seen(await next_view(sub, what="view of the first reset")) == ("1", True, 1)
            await h.market.send(20, start=0, end=1, reset=True, bids={BEST_BID: 3})
            assert seen(await next_view(sub, what="view of the second reset")) == ("1", True, 3)
            await h.market.send(20, start=1, end=2, bids={BEST_BID: 2})
            assert seen(await next_view(sub)) == ("2", True, 2)
            assert gaps == []


async def test_control_a_live_reset_to_a_higher_sequence_replaces_the_book() -> None:
    async with harness() as h:
        gaps: list[int] = []
        async with await open_book(h, gaps) as sub:
            await h.market.send(20, start=0, end=200, reset=True, bids={BEST_BID: 200})
            assert seen(await next_view(sub)) == ("200", True, 200)
            await h.market.send(20, start=200, end=201, bids={BEST_BID: 201})
            assert seen(await next_view(sub)) == ("201", True, 201)
            assert gaps == []


# ---------------------------------------------------------------- reconnect snapshots


async def test_a_reconnect_snapshot_behind_the_book_in_its_epoch_is_not_published() -> None:
    async with harness() as h:
        gaps: list[int] = []
        async with await open_book(h, gaps) as sub:
            # The snapshot read after the reconnect still answers the book at 100.
            h.market.bids[BEST_BID] = 100
            await reconnect(h)
            await h.market.send(20, start=101, end=102, bids={BEST_BID: 102})
            assert seen(await next_view(sub, what="view after the reconnect")) == (
                "102",
                True,
                102,
            )
            assert gaps == []
            assert h.market.snapshot_requests == [20, 20]
            assert sub.last_error is None


async def test_a_reconnect_snapshot_of_an_older_epoch_is_not_published() -> None:
    async with harness() as h:
        gaps: list[int] = []
        async with await open_book(h, gaps) as sub:
            # An older epoch is older whatever its sequence.
            h.market.epoch, h.market.seq = 6, 5000
            h.market.bids[BEST_BID] = 5000
            await reconnect(h)
            await h.market.send(20, start=101, end=102, bids={BEST_BID: 102})
            assert seen(await next_view(sub, what="view after the reconnect")) == (
                "102",
                True,
                102,
            )
            assert gaps == []
            assert h.market.snapshot_requests == [20, 20]
            assert sub.last_error is None


async def test_a_book_kept_over_a_stale_snapshot_still_detects_a_gap() -> None:
    async with harness() as h:
        gaps: list[int] = []
        async with await open_book(h, gaps) as sub:
            await reconnect(h)
            # The stream moved on while the socket was down.
            await h.market.send(20, start=104, end=105, bids={BEST_BID: 105})
            assert seen(await next_view(sub)) == ("101", False, 101)
            assert gaps == [1]
            await h.market.send(20, start=0, end=1, reset=True, bids={BEST_BID: 1})
            assert seen(await next_view(sub)) == ("1", True, 1)


async def test_a_manual_refresh_behind_the_book_keeps_the_book() -> None:
    async with harness() as h:
        gaps: list[int] = []
        async with await open_book(h, gaps) as sub:
            assert await sub.refresh_snapshot()
            await h.market.send(20, start=101, end=102, bids={BEST_BID: 102})
            assert seen(await next_view(sub)) == ("102", True, 102)
            assert gaps == []


async def test_control_a_newer_epoch_snapshot_at_a_lower_sequence_replaces_the_book() -> None:
    async with harness() as h:
        gaps: list[int] = []
        async with await open_book(h, gaps) as sub:
            h.market.epoch, h.market.seq = 8, 5
            h.market.bids[BEST_BID] = 5
            await reconnect(h)
            assert seen(await next_view(sub, what="view after the reconnect")) == ("5", True, 5)
            await h.market.send(20, start=5, end=6, bids={BEST_BID: 6})
            assert seen(await next_view(sub)) == ("6", True, 6)
            assert gaps == []


async def test_control_a_newer_snapshot_in_the_same_epoch_replaces_the_book() -> None:
    async with harness() as h:
        gaps: list[int] = []
        async with await open_book(h, gaps) as sub:
            h.market.seq = 150
            h.market.bids[BEST_BID] = 150
            await reconnect(h)
            assert seen(await next_view(sub, what="view after the reconnect")) == (
                "150",
                True,
                150,
            )
            assert gaps == []


async def test_a_stale_snapshot_after_an_unavailable_one_is_not_published() -> None:
    async with harness() as h:
        gaps: list[int] = []
        async with await open_book(h, gaps) as sub:
            h.market.available = False
            assert await sub.refresh_snapshot()
            assert seen(await next_view(sub)) == ("100", False, 0)
            # Available again, but behind the book last shown available.
            h.market.available = True
            h.market.seq = 99
            assert await sub.refresh_snapshot()
            h.market.seq = 120
            h.market.bids[BEST_BID] = 120
            assert await sub.refresh_snapshot()
            async with asyncio.timeout(WAIT):
                assert seen(await next_view(sub)) == ("120", True, 120)


# ---------------------------------------------------------------- the local book helper


def test_apply_delta_live_reset_restarting_the_sequence_replaces_the_book() -> None:
    bids = {100: 101}
    asks = {101: 2}
    seq, out_of_sync = apply_delta(
        bids=bids,
        asks=asks,
        current_book_seq=101,
        delta=OrderBookDeltaUpdate(
            reset=True, book_seq_start="0", book_seq_end="1", bids=[("100", "1")]
        ),
    )
    assert (seq, out_of_sync) == (1, False)
    assert bids == {100: 1}
    assert asks == {}


def test_apply_delta_buffered_reset_behind_the_snapshot_is_dropped() -> None:
    bids = {100: 101}
    asks = {101: 2}
    seq, out_of_sync = apply_delta(
        bids=bids,
        asks=asks,
        current_book_seq=101,
        delta=OrderBookDeltaUpdate(
            reset=True, book_seq_start="0", book_seq_end="1", bids=[("100", "1")]
        ),
        buffered=True,
    )
    assert (seq, out_of_sync) == (101, False)
    assert bids == {100: 101}
    assert asks == {101: 2}
