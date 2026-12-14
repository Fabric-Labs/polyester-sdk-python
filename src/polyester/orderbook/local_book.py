from __future__ import annotations

from datetime import datetime

from polyester.codecs.scalars import parse_price_ticks
from polyester.errors import PolyesterValidationError
from polyester.models import OrderbookData, OrderbookLevel
from polyester.models.realtime import OrderBookDeltaUpdate

BookSide = dict[int, int]


def levels_to_map(levels: list[tuple[str, str]] | None) -> BookSide:
    book: BookSide = {}
    for price_ticks, qty_scaled in levels or []:
        price = int(price_ticks)
        qty = int(qty_scaled)
        if price <= 0:
            raise PolyesterValidationError("orderbook level has invalid or missing price")
        if qty <= 0:
            raise PolyesterValidationError("orderbook level has invalid or missing quantity")
        book[price] = qty
    return book


def levels_from_proto_levels(
    levels: list[object] | None,
    *,
    price_attr: str = "price_ticks",
    qty_attr: str = "qty_scaled",
) -> BookSide:
    from polyester.codecs.decode.invariants import qty_scaled_from_response

    book: BookSide = {}
    for level in levels or []:
        # A negative quantity is corrupt, not a missing one.
        qty = qty_scaled_from_response(getattr(level, qty_attr), field=f"PriceLevel.{qty_attr}")
        price = int(getattr(level, price_attr))
        if price <= 0:
            raise PolyesterValidationError("orderbook level has invalid or missing price")
        if qty <= 0:
            raise PolyesterValidationError("orderbook level has invalid or missing quantity")
        book[price] = qty
    return book


def apply_side_delta(book: BookSide, levels: list[tuple[str, str]] | None) -> None:
    for price_ticks, qty_scaled in levels or []:
        price = int(price_ticks)
        qty = int(qty_scaled)
        # Negative price/qty is wire corruption; never materialize it into the book.
        if price < 0 or qty < 0:
            continue
        if qty == 0:
            book.pop(price, None)
        else:
            book[price] = qty


def bucket_side(book: BookSide, bucket_ticks: int | None, *, asks: bool = False) -> BookSide:
    if not bucket_ticks or bucket_ticks <= 0:
        for price_ticks, qty_scaled in book.items():
            if price_ticks < 0:
                raise PolyesterValidationError("orderbook price ticks must be non-negative")
            if qty_scaled < 0:
                raise PolyesterValidationError("orderbook quantity must be non-negative")
            if price_ticks == 0 and qty_scaled > 0:
                raise PolyesterValidationError("orderbook level has invalid or missing price")
        return book
    aggregated: BookSide = {}
    for price_ticks, qty_scaled in book.items():
        if price_ticks < 0:
            raise PolyesterValidationError("orderbook price ticks must be non-negative")
        if qty_scaled <= 0:
            continue
        if price_ticks == 0:
            raise PolyesterValidationError("orderbook level has invalid or missing price")
        floor = (price_ticks // bucket_ticks) * bucket_ticks
        bucket_price = floor
        if asks and price_ticks % bucket_ticks != 0:
            bucket_price = floor + bucket_ticks
        aggregated[bucket_price] = aggregated.get(bucket_price, 0) + qty_scaled
    return aggregated


def format_orderbook_level(
    *,
    price_ticks: int,
    qty_scaled: int,
    quantity_scale: int,
    symbol: str | None = None,
    symbol_id: int | None = None,
    allow_zero_price: bool = False,
) -> OrderbookLevel:
    """One book level; its price is bound to ``symbol`` and its quantity to
    ``symbol`` and ``symbol_id``, the book's market, when given."""
    from polyester.types.money import Price, Quantity

    if price_ticks < 0 or (price_ticks == 0 and not allow_zero_price):
        raise PolyesterValidationError("orderbook level has invalid or missing price")
    if qty_scaled <= 0:
        raise PolyesterValidationError("orderbook level has invalid or missing quantity")
    return OrderbookLevel(
        price=Price.from_ticks(price_ticks, symbol=symbol),
        qty=Quantity.from_scaled(
            qty_scaled, scale=quantity_scale, symbol=symbol, symbol_id=symbol_id or None
        ),
    )


def side_to_levels(
    book: BookSide,
    *,
    side: str,
    limit: int,
    quantity_scale: int,
    bucket_ticks: int | None = None,
    symbol: str | None = None,
    symbol_id: int | None = None,
) -> list[OrderbookLevel]:
    view = bucket_side(book, bucket_ticks, asks=side == "asks")
    entries = list(view.items())
    entries.sort(
        key=lambda item: item[0],
        reverse=side == "bids",
    )
    return [
        format_orderbook_level(
            price_ticks=price,
            qty_scaled=qty,
            # A floor-rounded display boundary may be zero even for positive raw bids.
            allow_zero_price=side == "bids" and bucket_ticks is not None and bucket_ticks > 0,
            quantity_scale=quantity_scale,
            symbol=symbol,
            symbol_id=symbol_id,
        )
        for price, qty in entries[:limit]
    ]


def build_orderbook_data(
    *,
    symbol: str,
    depth: int,
    book_seq: int,
    bids: BookSide,
    asks: BookSide,
    quantity_scale: int,
    bucket_ticks: int | None = None,
    available: bool = True,
    ts: datetime | None = None,
    symbol_id: int | None = None,
) -> OrderbookData:
    """Render the book with up to ``depth`` levels per side; 0 renders none.
    ``ts`` is the server time of the book's state, ``None`` for none. Level
    quantities carry ``symbol_id``, the book's market ID, when given."""
    if depth < 0:
        raise PolyesterValidationError(f"orderbook depth must not be negative, got {depth}")
    return OrderbookData(
        symbol=symbol,
        depth=depth,
        book_seq=str(book_seq),
        available=available,
        ts=ts,
        bids=side_to_levels(
            bids,
            side="bids",
            limit=depth,
            bucket_ticks=bucket_ticks,
            quantity_scale=quantity_scale,
            symbol=symbol,
            symbol_id=symbol_id,
        ),
        asks=side_to_levels(
            asks,
            side="asks",
            limit=depth,
            bucket_ticks=bucket_ticks,
            quantity_scale=quantity_scale,
            symbol=symbol,
            symbol_id=symbol_id,
        ),
    )


_UINT64_MAX = 2**64 - 1


def _snapshot_position(snapshot: OrderbookData, field: str) -> int:
    text = getattr(snapshot, field)
    if not isinstance(text, str) or not text.isascii() or not text.isdigit():
        raise PolyesterValidationError(
            f"orderbook snapshot {field} must be a decimal uint64 from orderbook.get, got {text!r}"
        )
    value = int(text)
    if value > _UINT64_MAX:
        raise PolyesterValidationError(
            f"orderbook snapshot {field} must be a decimal uint64 from orderbook.get, got {text!r}"
        )
    return value


def compare_snapshots(a: OrderbookData, b: OrderbookData) -> int:
    """Order two ``orderbook.get`` snapshots of one pair by ``(book_epoch, book_seq)``.

    Returns -1 when ``a`` is older than ``b``, 0 when both are at the same position and 1
    when ``a`` is newer. A higher epoch is newer whatever its ``book_seq``, since a new
    epoch may restart ``book_seq``; sequences are compared only within one epoch. Keep the
    newest snapshot and drop one whose epoch is older.

    Both must be snapshots from ``orderbook.get``: a managed subscription's view carries no
    epoch (``book_epoch`` ``""``), and an epoch or sequence that is not a decimal uint64 is
    refused with :class:`PolyesterValidationError`.
    """
    left = (_snapshot_position(a, "book_epoch"), _snapshot_position(a, "book_seq"))
    right = (_snapshot_position(b, "book_epoch"), _snapshot_position(b, "book_seq"))
    return (left > right) - (left < right)


def parse_bucket_ticks(bucket: str | None) -> int | None:
    """Price ticks of an order book bucket; ``None`` or ``""`` is no bucketing.

    Any other bucket must be a positive price with at most 9 decimal places, such as
    ``"0.01"``; anything else raises :class:`PolyesterValidationError`.
    """
    if bucket is None or bucket == "":
        return None
    try:
        ticks = parse_price_ticks(bucket, "bucket")
    except (PolyesterValidationError, TypeError, ValueError, ArithmeticError):
        ticks = 0
    if ticks <= 0:
        raise PolyesterValidationError(
            f"invalid orderbook bucket {bucket!r}: a bucket is a positive price with at "
            'most 9 decimal places, such as "0.01", or empty for no bucketing'
        )
    return ticks


def apply_delta(
    *,
    bids: BookSide,
    asks: BookSide,
    current_book_seq: int,
    delta: OrderBookDeltaUpdate,
    buffered: bool = False,
) -> tuple[int, bool]:
    """Apply one delta. Returns ``(new_book_seq, out_of_sync)``.

    Each update is the difference between two published views of the tier's
    top levels: ``book_seq_start`` is the sequence of the view it applies to
    (the previous update's ``book_seq_end``) and ``book_seq_end`` that of the
    view after it. An update whose ``book_seq_end`` is at most
    ``current_book_seq`` is already in the book and is dropped. Any other
    update applies only to a book at exactly ``book_seq_start``; one that
    starts anywhere else, before or after, cannot be applied and leaves the
    book out of sync (``out_of_sync`` true, the book unchanged) until a
    ``reset`` replaces it. A malformed update is out of sync too.

    A ``reset`` replaces the book whatever its sequence, which may restart
    lower or stay unchanged, and the book continues from its
    ``book_seq_end``. Pass ``buffered=True`` for an update received while the
    book's snapshot was read: it may predate that snapshot, so a reset that
    ends at or before ``current_book_seq`` is dropped like any other update
    the book already holds.
    """
    # Reject the whole update atomically. Skipping corrupt rows while advancing
    # the sequence permanently leaves stale quantity in the local book. A
    # positive quantity at price zero is a level bucket_side refuses to render,
    # so it is as malformed as a negative row.
    pairs = [(int(price), int(qty)) for price, qty in [*delta.bids, *delta.asks]]
    if any(price < 0 or qty < 0 or (price == 0 and qty > 0) for price, qty in pairs):
        return current_book_seq, True

    try:
        seq_start = int(delta.book_seq_start)
        seq_end = int(delta.book_seq_end)
    except (TypeError, ValueError):
        return current_book_seq, True
    if seq_start < 0 or seq_end < seq_start:
        return current_book_seq, True

    # A live reset is a complete replacement, whatever its sequence. Any other
    # update that ends at or before the book's sequence is already in it, and so
    # is a reset buffered behind a snapshot it may predate: one that does not
    # advance the sequence must not clear or rewind that newer snapshot.
    if delta.reset and not buffered:
        bids.clear()
        asks.clear()
        apply_side_delta(bids, list(delta.bids))
        apply_side_delta(asks, list(delta.asks))
        return seq_end, False
    if seq_end <= current_book_seq:
        return current_book_seq, False

    # A diff applies only to the exact view it was computed from: one that
    # starts after the book skipped a view, and one that starts before it
    # overlaps views the book already holds.
    if not delta.reset and seq_start != current_book_seq:
        return current_book_seq, True

    if delta.reset:
        bids.clear()
        asks.clear()
        current_book_seq = 0

    apply_side_delta(bids, list(delta.bids))
    apply_side_delta(asks, list(delta.asks))
    if seq_end > current_book_seq:
        current_book_seq = seq_end
    return current_book_seq, False
