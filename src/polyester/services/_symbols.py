from __future__ import annotations

from typing import Any

from polyester.catalogs import CatalogManager
from polyester.codecs.orders import cancel_scope_too_large
from polyester.codecs.pure_bridge import call, exact_index, pure
from polyester.codecs.refusal_codes import validation_refusal
from polyester.codecs.scalars import market_ids
from polyester.errors import PolyesterValidationError
from polyester.gen.orders.v1.orders_pb2 import CancelAllOrdersRequest


def resolve_symbol_id(
    catalogs: CatalogManager | None,
    *,
    symbol: str | None,
    symbol_id: int | None,
    label: str = "request",
    path: str | None = None,
) -> int:
    """Resolve a market from its name, its numeric ID, or both.

    Given both, they must name one market: a name that is not the catalog's
    name for the ID, or that the catalog maps to another ID, is refused, and
    so is any pair while no market is loaded, since nothing can check it.
    ``path`` is where a create carries the market (``order.symbol_id``): an
    ID of 0, or neither a name nor an ID, is refused there with
    ``ERROR_CODE_VALIDATION_ERROR``, as the create handler refuses it.
    """
    lookup = catalog_lookup(catalogs)
    if lookup is None and symbol and symbol_id is not None:
        # The ID is checked on its own first, so a bad ID is refused as such.
        checked = call(pure._resolve_symbol_id, None, exact_index(symbol_id), label, None, path)
        raise PolyesterValidationError(
            f"{label} cannot check {symbol!r} against symbol_id {checked} without catalogs; "
            "hydrate the spot catalog to pass both, or pass one of them"
        )
    return call(pure._resolve_symbol_id, symbol, exact_index(symbol_id), label, lookup, path)


def catalog_lookup(catalogs: CatalogManager | None) -> tuple[Any, Any] | None:
    """The catalogs as the shared resolver reads them: (ID of a name, name of an ID).

    ``None`` while no market is loaded, so the resolver refuses a name and an ID
    it cannot check against each other.
    """
    if catalogs is None or not catalogs._has_markets:
        return None
    # Read at use, as before: a lookup a call needs is the only one it makes.
    return (
        lambda symbol: catalogs.symbol_id_for_symbol(symbol),
        lambda symbol_id: catalogs.symbol_for_symbol_id(symbol_id),
    )


def resolve_order_identity(
    catalogs: CatalogManager | None,
    *,
    symbol: str | None,
    symbol_id: int | None,
    label: str,
    require_catalog: bool = True,
) -> tuple[str | None, int]:
    """Resolve a create's wire pair and validate an explicitly supplied display symbol."""
    resolved_id = resolve_symbol_id(
        catalogs, symbol=symbol, symbol_id=symbol_id, label=label, path="order.symbol_id"
    )
    canonical = catalogs.symbol_for_symbol_id(resolved_id) if catalogs is not None else None
    if canonical is None and require_catalog:
        raise PolyesterValidationError(
            f"{label} quantity scale is unavailable for symbol_id {resolved_id}; hydrate catalogs"
        )
    if canonical is not None and symbol is not None and symbol != canonical:
        raise PolyesterValidationError(
            f"{label} symbol mismatch: {symbol!r} does not match "
            f"symbol_id {resolved_id} ({canonical})"
        )
    return canonical or symbol, resolved_id


def resolve_optional_symbol_id(
    catalogs: CatalogManager | None,
    *,
    symbol: str | None,
    symbol_id: int | None = None,
    label: str = "symbol filter",
) -> int | None:
    """Resolve an optional Connect symbol filter.

    An omitted (``None``) filter stays omitted (the server treats zero as all
    symbols). A supplied display symbol is resolved through the catalog and
    fails closed; a blank one is refused (see :func:`check_optional_symbol`),
    never read as every market.
    """
    normalized = check_optional_symbol(symbol, label=label)
    if symbol_id is None and normalized is None:
        return None
    return resolve_symbol_id(
        catalogs,
        symbol=normalized,
        symbol_id=symbol_id,
        label=label,
    )


def check_optional_symbol(symbol: object, *, label: str = "symbol filter") -> str | None:
    """An optional market filter's name, trimmed, or ``None`` when left out.

    A supplied name that is blank (empty or whitespace-only) or not a ``str``
    raises ``PolyesterValidationError``: it would resolve to no market and so
    match every market. It needs no catalogs, so a call checks it before
    awaiting them.
    """
    return call(pure._optional_symbol, symbol, label)


def resolve_symbol_ids(
    catalogs: CatalogManager | None,
    symbols: list[str] | None,
    *,
    label: str = "symbol filters",
) -> list[int]:
    resolved: list[int] = []
    for symbol in normalize_raw_symbol_filters(symbols, label=label):
        resolved.append(resolve_symbol_id(catalogs, symbol=symbol, symbol_id=None, label=label))
    return resolved


def display_symbol_for_id(catalogs: CatalogManager | None, symbol_id: int) -> str:
    if catalogs is None or not symbol_id:
        return ""
    return catalogs.symbol_for_symbol_id(int(symbol_id)) or ""


def normalize_raw_symbol_filter(
    symbol: str | None,
    *,
    label: str = "symbol filter",
) -> str | None:
    """Trim a display-symbol argument; empty/whitespace values are omitted."""
    if symbol is None:
        return None
    if not isinstance(symbol, str):
        raise PolyesterValidationError(f"{label} must be a symbol string")
    normalized = symbol.strip()
    return normalized or None


def normalize_raw_symbol_filters(
    symbols: list[str] | None,
    *,
    label: str = "symbol filters",
) -> list[str]:
    if not symbols:
        return []
    resolved: list[str] = []
    for symbol in symbols:
        item = normalize_raw_symbol_filter(symbol, label=label)
        if item is not None:
            resolved.append(item)
    return resolved


MAX_CANCEL_ALL_SYMBOL_IDS = 100


def resolve_cancel_all_symbol_ids(
    catalogs: CatalogManager | None,
    *,
    symbol: str | None = None,
    symbols: list[str] | None = None,
    symbol_ids: list[int] | None = None,
    label: str = "orders.cancel_all",
    request: Any = None,
) -> list[int]:
    """Resolve cancel-all Connect ``symbol_ids``.

    Empty means all symbols. Duplicates are ignored. At most 100 positive IDs
    are accepted. ``symbol``, ``symbols``, and ``symbol_ids`` are mutually
    exclusive once any of them selects at least one pair.
    """
    normalized_symbol = normalize_raw_symbol_filter(symbol, label=f"{label} symbol")
    normalized_symbols = normalize_raw_symbol_filters(symbols, label=f"{label} symbols")
    raw_ids = market_ids(symbol_ids, f"{label} symbol_ids") if symbol_ids is not None else []
    selected = sum(1 for group in (normalized_symbol, normalized_symbols, raw_ids) if group)
    if selected > 1:
        raise PolyesterValidationError(
            f"{label} accepts only one of symbol, symbols, or symbol_ids"
        )

    resolved: list[int] = []
    if raw_ids:
        resolved.extend(raw_ids)
    elif normalized_symbol is not None:
        resolved.append(
            resolve_symbol_id(
                catalogs,
                symbol=normalized_symbol,
                symbol_id=None,
                label=f"{label} symbol",
            )
        )
    elif normalized_symbols:
        resolved.extend(resolve_symbol_ids(catalogs, normalized_symbols, label=f"{label} symbols"))

    unique: list[int] = []
    seen: set[int] = set()
    for value in resolved:
        if value in seen:
            continue
        seen.add(value)
        unique.append(value)
    # Request validation's order: the list's count, then each pair ID.
    if len(unique) > MAX_CANCEL_ALL_SYMBOL_IDS:
        raise cancel_scope_too_large(
            f"{label} accepts at most {MAX_CANCEL_ALL_SYMBOL_IDS} symbol_ids",
            request=request or CancelAllOrdersRequest,
        )
    if 0 in unique:
        # Named where the request would carry it, after the IDs before it.
        raise validation_refusal(
            f"{label} symbol_ids must be positive",
            f"symbol_ids[{unique.index(0)}]",
            "uint32.gt",
            request=request or CancelAllOrdersRequest,
        )
    return unique
