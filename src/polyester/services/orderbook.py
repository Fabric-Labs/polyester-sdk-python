from __future__ import annotations

import asyncio
import contextlib
import operator
import time
from collections import deque
from collections.abc import Callable
from datetime import datetime

from polyester.catalogs import CatalogManager
from polyester.codecs.decode.orderbook import orderbook_from_proto
from polyester.codecs.orderbook import (
    depth_tier_value,
    orderbook_snapshot_depth,
    orderbook_snapshot_tier,
    orderbook_stream_tier,
    require_published_stream_depth,
    require_served_tier,
)
from polyester.codecs.proto_helpers import optional_timestamp
from polyester.codecs.realtime_decode import decode_orderbook_delta_bytes
from polyester.errors import PolyesterValidationError
from polyester.gen.orderbook.v1.orderbook_connect import OrderbookServiceClient
from polyester.gen.orderbook.v1.orderbook_pb2 import GetOrderBookRequest
from polyester.models import OrderbookData
from polyester.models.realtime import OrderBookDeltaUpdate
from polyester.orderbook.local_book import (
    apply_delta,
    build_orderbook_data,
    levels_from_proto_levels,
    parse_bucket_ticks,
)
from polyester.orderbook.subscription import OrderbookSubscription
from polyester.realtime.client import (
    AsyncRealtimeClient,
    AsyncSubscription,
    enqueue_newest,
    enqueue_or_overflow,
)
from polyester.realtime.events import SubscriptionEvent
from polyester.realtime.snapshot_then_stream import AsyncSnapshotThenStreamSubscription
from polyester.services._base import BaseService, CatalogWait
from polyester.services._generated import unary_public_decoded
from polyester.services._realtime_subscribe import require_realtime, subscribe_public_proto
from polyester.services._symbols import resolve_symbol_id

# A snapshot that came back unavailable is requested again after these delays:
# the first delay doubles up to the limit, for as long as the stream runs.
_UNAVAILABLE_SNAPSHOT_INITIAL_DELAY = 1.0
_UNAVAILABLE_SNAPSHOT_MAX_DELAY = 8.0


class AsyncOrderbookService(BaseService):
    def __init__(
        self,
        transport,
        *,
        catalogs: CatalogManager | None = None,
        realtime: AsyncRealtimeClient | None = None,
        wait_for_catalogs: CatalogWait | None = None,
    ) -> None:
        super().__init__(transport)
        self._catalogs = catalogs or CatalogManager()
        self._realtime = realtime
        self._wait_for_catalogs = wait_for_catalogs

    def _require_quantity_scale(self, symbol: str) -> int:
        scale = self._catalogs.base_quantity_scale_for_symbol(symbol)
        if scale is None:
            raise PolyesterValidationError(
                f"orderbook decoding requires a hydrated catalog quantity scale for {symbol!r}; "
                "call wait_for_catalogs or hydrate the spot catalog first"
            )
        return scale

    async def get(self, *, symbol: str, depth: int = 50) -> OrderbookData:
        """Snapshot of ``symbol`` with up to ``depth`` levels per side.

        ``depth`` is a tier's level count: 1, 5, 10, 20, 50, 100, 200, 500,
        1000 or 5000 (``ORDERBOOK_SNAPSHOT_DEPTHS``), sent as that
        ``DepthTier``; 0 selects the default of 50. Any other count, a negative
        one, or a value that is not an integer, is refused before any request.
        The result's ``depth`` is the tier the server served; an answer that
        names none, or another tier, raises
        :class:`~polyester.errors.PolyesterResponseContractError`.
        """
        tier = orderbook_snapshot_tier(depth)
        depth = orderbook_snapshot_depth(depth)
        # Levels are decoded with the pair's catalog quantity scale.
        await self._ensure_catalogs()
        symbol_id = resolve_symbol_id(
            self._catalogs, symbol=symbol, symbol_id=None, label="orderbook.get"
        )
        request = GetOrderBookRequest(symbol_id=symbol_id, depth=tier)
        return await unary_public_decoded(
            self._transport,
            OrderbookServiceClient,
            lambda client, req: client.get_order_book(req),
            request,
            lambda msg: orderbook_from_proto(
                msg,
                symbol=symbol,
                depth=depth,
                quantity_scale=self._require_quantity_scale(symbol),
                symbol_id=symbol_id,
            ),
        )

    async def subscribe_deltas(
        self,
        *,
        symbol_id: int,
        depth: int = 50,
    ) -> AsyncSubscription[SubscriptionEvent[OrderBookDeltaUpdate]]:
        """Raw deltas of one published tier, ``ORDERBOOK_STREAM_DEPTHS``; any other is refused."""
        stream_depth = require_published_stream_depth(depth)
        channel = f"public:spot:orderbook:deltas:depth:{stream_depth}:{symbol_id}:proto"
        return await subscribe_public_proto(
            self._realtime,
            channel=channel,
            decode=decode_orderbook_delta_bytes,
        )

    async def create_subscription(
        self,
        *,
        symbol: str,
        symbol_id: int | None = None,
        depth: int = 50,
        bucket: str | None = None,
        on_event: Callable[[OrderbookData], None] | None = None,
        on_open: Callable[[], None] | None = None,
        on_close: Callable[[], None] | None = None,
        on_error: Callable[[Exception], None] | None = None,
        on_sequence_gap: Callable[[], None] | None = None,
        on_reconnect: Callable[[], None] | None = None,
        on_snapshot_refresh: Callable[[], None] | None = None,
    ) -> OrderbookSubscription:
        """Snapshot + sequence-checked delta stream with optional price bucketing.

        ``depth`` is any level count from 1 to the deepest published stream tier. The book
        rides the smallest tier covering it, snapshot included, and each view is trimmed to
        ``depth``; a depth no tier covers is refused before connecting.

        Each delta applies only to a book at exactly its ``book_seq_start``. After a
        sequence gap or a malformed delta, ``on_sequence_gap`` runs once, the book keeps
        its levels and its next view reads ``available=False``, and it waits for the
        stream's next reset (or a new snapshot from ``refresh_snapshot`` or a reconnect)
        instead of fetching snapshots.

        Each view's ``ts`` is the server time of the latest snapshot or delta applied
        to the book, ``None`` when that one carried none, never the local receipt time;
        a stale or out-of-sequence delta, which is not applied, leaves it unchanged.

        ``bucket`` is ``None`` or ``""`` for no bucketing, or a positive price with at most
        9 decimal places, such as ``"0.01"``; any other bucket raises
        :class:`PolyesterValidationError` before connecting, as ``set_bucket`` does.

        ``on_event`` receives every view. While the iterator has not been read, its
        queue keeps the newest 200 views instead of failing when full, so a
        subscription read only through ``on_event`` keeps going. Once the iterator is
        read, a reader that falls 200 views behind fails the subscription with
        :class:`PolyesterRealtimeOverflowError`, as without ``on_event``.
        """
        stream_depth = orderbook_stream_tier(depth)
        bucket_ticks: int | None = parse_bucket_ticks(bucket)
        # Views report a plain int, also for a NumPy depth.
        depth = operator.index(depth)
        realtime = require_realtime(self._realtime)
        resolved_symbol_id = symbol_id
        if self._wait_for_catalogs is not None:
            # Levels are decoded with the pair's catalog quantity scale.
            await self._ensure_catalogs()
            if resolved_symbol_id is None:
                resolved_symbol_id = resolve_symbol_id(
                    self._catalogs,
                    symbol=symbol,
                    symbol_id=None,
                    label="orderbook.create_subscription",
                )
        elif resolved_symbol_id is None:
            resolved_symbol_id = self._catalogs.symbol_id_for_symbol(symbol)
        if resolved_symbol_id is None or resolved_symbol_id <= 0:
            raise PolyesterValidationError(
                f"symbol_id is required for orderbook subscriptions ({symbol!r})"
            )

        # The name and the ID must name one market, as for every other method.
        resolve_symbol_id(
            self._catalogs,
            symbol=symbol,
            symbol_id=resolved_symbol_id,
            label="orderbook.create_subscription",
        )

        self._require_quantity_scale(symbol)
        channel = f"public:spot:orderbook:deltas:depth:{stream_depth}:{resolved_symbol_id}:proto"

        bids_map: dict[int, int] = {}
        asks_map: dict[int, int] = {}
        current_book_seq = 0
        # ``(book_epoch, book_seq)`` of the book last shown available, None before
        # the first available snapshot. A snapshot of an older epoch, or behind it
        # in the same epoch, is older than what the book already holds; a newer
        # epoch is newer whatever its sequence. Deltas carry no epoch: a reset that
        # restarts the sequence keeps it.
        applied_position: tuple[int, int] | None = None
        # Whether a delta buffered or drained behind the last snapshot has moved the
        # book past it: what follows that delta in the stream is newer than the
        # snapshot, so it takes the live rule.
        past_snapshot = False
        # The last snapshot's wire ``available``; deltas, resets included, never change it.
        book_available = True
        # After a sequence gap the book no longer matches the stream: it waits for the
        # next reset (or a new snapshot), and its views read unavailable meanwhile.
        awaiting_reset = False
        # The server time of the latest snapshot or delta applied to the book, None
        # when that one carried none.
        book_ts: datetime | None = None
        # Pacing for requests of a snapshot that came back unavailable.
        last_view_unavailable = False
        recheck_delay = _UNAVAILABLE_SNAPSHOT_INITIAL_DELAY
        recheck_handle: asyncio.TimerHandle | None = None
        queue: asyncio.Queue[OrderbookData | None] = asyncio.Queue(maxsize=200)
        close = asyncio.Event()
        stream_holder: dict[str, AsyncSnapshotThenStreamSubscription | None] = {"stream": None}
        sub_holder: dict[str, OrderbookSubscription | None] = {"sub": None}

        # Views built while one is being delivered, such as by a set_bucket() from
        # on_event, wait their turn: on_event and the iterator see one order.
        undelivered: deque[OrderbookData] = deque()

        def emit() -> None:
            nonlocal last_view_unavailable
            if close.is_set():
                return
            available = book_available and not awaiting_reset
            last_view_unavailable = not available
            data = build_orderbook_data(
                symbol=symbol,
                depth=depth,
                book_seq=current_book_seq,
                bids=bids_map,
                asks=asks_map,
                bucket_ticks=bucket_ticks,
                quantity_scale=self._require_quantity_scale(symbol),
                available=available,
                ts=book_ts,
                symbol_id=resolved_symbol_id,
            )
            undelivered.append(data)
            if len(undelivered) == 1:
                deliver()

        def deliver() -> None:
            # The view at the head is being delivered; it leaves once both
            # surfaces have it, and the next one, if any, goes after it. When
            # on_event raises, the view it raised on is not queued, as before;
            # the views queued behind it are still delivered, and then the
            # first error is raised to the caller.
            error: BaseException | None = None
            while undelivered:
                try:
                    deliver_one(undelivered[0])
                except BaseException as exc:
                    if error is None:
                        error = exc
                finally:
                    undelivered.popleft()
            if error is not None:
                raise error

        def deliver_one(data: OrderbookData) -> None:
            if close.is_set():
                return
            if on_event is not None:
                on_event(data)
            if close.is_set():
                return
            sub = sub_holder["sub"]
            if on_event is not None and not (sub is not None and sub._read):
                # Only the callback consumes it so far: keep the newest views.
                enqueue_newest(queue, data)
                return
            try:
                enqueue_or_overflow(
                    queue,
                    data,
                    close=close,
                    message="orderbook subscription queue full; consumer too slow",
                )
            except Exception as exc:
                stream = stream_holder["stream"]
                if stream is not None:
                    stream._fail_closed(exc)

        def set_bucket(value: str | None) -> None:
            nonlocal bucket_ticks
            bucket_ticks = parse_bucket_ticks(value)
            stream = stream_holder["stream"]
            # A view being delivered shows the current book, a refreshed
            # snapshot's included: the grouped view follows it.
            if stream is not None and (stream.is_ready() or undelivered):
                emit()

        async def fetch_snapshot():
            # At the tier, not the requested depth: deltas diff the tier's whole view, and a
            # level promoted into a trimmed view must already be known.
            request = GetOrderBookRequest(
                symbol_id=resolved_symbol_id, depth=depth_tier_value(stream_depth)
            )

            def checked(msg):
                # The snapshot must be of the tier the deltas diff.
                require_served_tier("GetOrderBook", int(msg.depth), stream_depth)
                return msg

            return await unary_public_decoded(
                self._transport,
                OrderbookServiceClient,
                lambda client, req: client.get_order_book(req),
                request,
                checked,
            )

        def apply_snapshot(snapshot, buffered_deltas: list[OrderBookDeltaUpdate]) -> None:
            nonlocal bids_map, asks_map, current_book_seq, book_available, awaiting_reset
            nonlocal applied_position, book_ts, past_snapshot
            past_snapshot = False
            epoch = int(snapshot.book_epoch or 0)
            seq = int(snapshot.book_seq or 0)
            if (
                snapshot.available
                and applied_position is not None
                and (epoch, seq) < applied_position
            ):
                # Older than the book already shown, of an older epoch or behind it in
                # the same one, such as a lagging read after a reconnect: keep the book,
                # and continue it from the deltas buffered meanwhile. One that no longer
                # lines up waits for the next reset.
                changed = False
                for delta in buffered_deltas:
                    if close.is_set():
                        return
                    changed = apply_one(delta, buffered=True) or changed
                if changed:
                    emit()
                recheck_unavailable_snapshot()
                return
            bids_map = levels_from_proto_levels(snapshot.bids)
            asks_map = levels_from_proto_levels(snapshot.asks)
            current_book_seq = seq
            book_available = bool(snapshot.available)
            book_ts = optional_timestamp(snapshot, "ts")
            # A new snapshot is a known book state again.
            awaiting_reset = False
            if book_available:
                applied_position = (epoch, seq)
            # The snapshot and the deltas buffered behind it are one book state, so they
            # add one view: a view per delta would queue copies of superseded states. A
            # buffered delta that does not line up with the snapshot leaves the book
            # waiting for a reset, which a later buffered delta may already be.
            for delta in buffered_deltas:
                if close.is_set():
                    return
                apply_one(delta, buffered=True)
            # A repeated unavailable answer adds no view.
            if book_available or not last_view_unavailable or buffered_deltas:
                emit()
            recheck_unavailable_snapshot()

        def recheck_unavailable_snapshot() -> None:
            # An unavailable book's levels are unknown, not empty: ask again later,
            # with a paced delay, until it is available or the stream stops.
            nonlocal recheck_delay, recheck_handle
            if book_available:
                # A pending request for the older unavailable snapshot is obsolete.
                recheck_delay = _UNAVAILABLE_SNAPSHOT_INITIAL_DELAY
                cancel_recheck()
                return
            if recheck_handle is not None or close.is_set():
                return
            delay = recheck_delay
            recheck_delay = min(recheck_delay * 2, _UNAVAILABLE_SNAPSHOT_MAX_DELAY)
            recheck_handle = asyncio.get_running_loop().call_later(delay, request_recheck)

        def request_recheck() -> None:
            nonlocal recheck_handle
            recheck_handle = None
            stream = stream_holder["stream"]
            if (
                stream is not None
                and not book_available
                and not close.is_set()
                and not stream.is_disposed()
            ):
                stream.request_refresh()

        def cancel_recheck() -> None:
            nonlocal recheck_handle
            if recheck_handle is not None:
                recheck_handle.cancel()
                recheck_handle = None

        def apply_live_publications(deltas: list[OrderBookDeltaUpdate]) -> None:
            for delta in deltas:
                if close.is_set():
                    return
                handle_delta(delta)

        def apply_drained_publications(deltas: list[OrderBookDeltaUpdate]) -> None:
            # Received while a snapshot was applied: they may predate it, as the
            # buffered ones may.
            for delta in deltas:
                if close.is_set():
                    return
                handle_delta(delta, buffered=True)

        def apply_one(delta: OrderBookDeltaUpdate, *, buffered: bool = False) -> bool:
            """Apply ``delta`` without a view. Returns whether it changed what a view
            shows: the book, or the start of a wait for a reset.

            On a sequence gap the book stops taking diffs and waits for the next reset
            rather than refetching snapshots: a snapshot need not line up with the
            stream, while a reset always does. A live reset replaces the book and ends
            the wait whatever its sequence; one ``buffered`` behind a snapshot may
            predate it, and is applied only when it advances the sequence, until one
            buffered delta has moved the book past the snapshot.
            """
            nonlocal current_book_seq, applied_position, awaiting_reset, book_ts
            nonlocal past_snapshot
            if awaiting_reset and not delta.reset:
                return False
            # Once one buffered delta moved the book past the snapshot, the rest
            # follow it in the stream: a reset among them replaces the book.
            buffered = buffered and not past_snapshot
            previous_seq = current_book_seq
            current_book_seq, out_of_sync = apply_delta(
                bids=bids_map,
                asks=asks_map,
                current_book_seq=current_book_seq,
                delta=delta,
                buffered=buffered,
            )
            if out_of_sync:
                if awaiting_reset:
                    return False
                awaiting_reset = True
                if on_sequence_gap is not None:
                    on_sequence_gap()
                return True
            applied = current_book_seq != previous_seq or (delta.reset and not buffered)
            if applied and buffered:
                past_snapshot = True
            if applied:
                # Applied: the book is now this delta's state, and has its time.
                book_ts = delta.ts
                if book_available and applied_position is not None:
                    applied_position = (applied_position[0], current_book_seq)
            if delta.reset and applied:
                awaiting_reset = False
            elif awaiting_reset:
                # A buffered reset the book already holds does not end the wait.
                return False
            return True

        def handle_delta(delta: OrderBookDeltaUpdate, *, buffered: bool = False) -> None:
            # A live delta is one book state: one view.
            if apply_one(delta, buffered=buffered):
                emit()

        def terminal_close() -> None:
            close.set()
            cancel_recheck()
            with contextlib.suppress(asyncio.QueueFull):
                queue.put_nowait(None)

        last_publication = time.monotonic()

        def read_publication(delta: OrderBookDeltaUpdate) -> list[OrderBookDeltaUpdate]:
            nonlocal last_publication
            last_publication = time.monotonic()
            return [delta]

        def publication_age() -> float:
            # Read the time before the clock: a sync caller reads this from another
            # thread, and every recorded time is then earlier than the clock reading.
            last = last_publication
            return time.monotonic() - last

        stream = AsyncSnapshotThenStreamSubscription(
            realtime=realtime,
            channel=channel,
            decode=decode_orderbook_delta_bytes,
            fetch_snapshot=fetch_snapshot,
            read_publication=read_publication,
            apply_snapshot=apply_snapshot,
            apply_live_publications=apply_live_publications,
            apply_drained_publications=apply_drained_publications,
            on_open=on_open,
            on_close=on_close,
            on_error=on_error,
            on_terminal=terminal_close,
            on_reconnect=on_reconnect,
            on_snapshot_refresh=on_snapshot_refresh,
        )
        stream_holder["stream"] = stream

        subscription = OrderbookSubscription(
            queue=queue,
            close=close,
            stream=stream,
            set_bucket=set_bucket,
            on_aclose=cancel_recheck,
            publication_age=publication_age,
        )
        sub_holder["sub"] = subscription
        try:
            await stream.start()
        except BaseException:
            await subscription.aclose()
            raise
        return subscription

    async def subscribe(
        self,
        *,
        symbol: str,
        symbol_id: int | None = None,
        depth: int = 50,
        bucket: str | None = None,
        on_event: Callable[[OrderbookData], None] | None = None,
        on_open: Callable[[], None] | None = None,
        on_close: Callable[[], None] | None = None,
        on_error: Callable[[Exception], None] | None = None,
        on_sequence_gap: Callable[[], None] | None = None,
        on_reconnect: Callable[[], None] | None = None,
        on_snapshot_refresh: Callable[[], None] | None = None,
    ) -> OrderbookSubscription:
        """Convenience wrapper around create_subscription."""
        return await self.create_subscription(
            symbol=symbol,
            symbol_id=symbol_id,
            depth=depth,
            bucket=bucket,
            on_event=on_event,
            on_open=on_open,
            on_close=on_close,
            on_error=on_error,
            on_sequence_gap=on_sequence_gap,
            on_reconnect=on_reconnect,
            on_snapshot_refresh=on_snapshot_refresh,
        )
