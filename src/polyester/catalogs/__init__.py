from __future__ import annotations

import re
from dataclasses import dataclass, field
from decimal import Decimal, InvalidOperation
from typing import Any

from polyester.catalogs.zipper import build_zipper_catalog_data
from polyester.catalogs.zipper_supply import (
    patch_deposit_withdraw_config_supply,
    patch_zipper_catalog_supply,
)
from polyester.codecs.scalars import MAX_PROTOCOL_SCALE, UINT32_MAX, validate_protocol_scale
from polyester.codecs.spot_config import (
    max_open_orders_total_from_dict,
    pair_order_limits_from_dict,
)
from polyester.errors import PolyesterValidationError
from polyester.models.common import PairOrderLimits
from polyester.models.zipper import (
    DepositWithdrawConfig,
    ZippedAssetSupplyUpdate,
    ZipperCatalogData,
)
from polyester.types.money import Quantity, QuantityDomain


def _parse_u32_field(value: Any, *, field_name: str) -> int | None:
    """Parse a catalog id/scale candidate; reject values that would truncate as u32."""
    if value is None:
        return None
    if isinstance(value, bool) or not isinstance(value, (int, str)):
        raise PolyesterValidationError(f"catalog {field_name} must be an integer")
    try:
        parsed = int(value)
    except (TypeError, ValueError) as exc:
        raise PolyesterValidationError(f"catalog {field_name} must be an integer") from exc
    if parsed < 0:
        raise PolyesterValidationError(f"catalog {field_name} must be non-negative")
    if parsed > UINT32_MAX:
        raise PolyesterValidationError(
            f"catalog {field_name} {parsed} exceeds uint32 range (silent truncation rejected)"
        )
    return parsed


def _parse_protocol_scale(value: Any, *, field_name: str) -> int | None:
    parsed = _parse_u32_field(value, field_name=field_name)
    if parsed is None:
        return None
    validate_protocol_scale(parsed, field_name=f"catalog {field_name}")
    return parsed


def _parse_positive_decimal_field(value: Any, *, field_name: str) -> str | None:
    if value is None or value == "":
        return None
    if isinstance(value, (bool, float)):
        raise PolyesterValidationError(f"catalog {field_name} must be a positive decimal string")
    try:
        parsed = Decimal(str(value))
    except (InvalidOperation, ValueError) as exc:
        raise PolyesterValidationError(
            f"catalog {field_name} must be a positive decimal string"
        ) from exc
    if parsed == 0:
        if field_name in {"min_qty_base", "min_notional_quote"}:
            # Optional protobuf minimums arrive as "0" when disabled.
            return None
        raise PolyesterValidationError(f"catalog {field_name} must be positive")
    if not parsed.is_finite() or parsed < 0:
        raise PolyesterValidationError(f"catalog {field_name} must be positive")
    return format(parsed, "f")


@dataclass(slots=True)
class CatalogManager:
    spot_config: dict[str, Any] = field(default_factory=dict)
    zipper: ZipperCatalogData | None = None
    deposit_withdraw_config: DepositWithdrawConfig | None = None
    _legacy_zipper_raw: dict[str, Any] = field(default_factory=dict)
    # The spot config (trading metadata) and the funding (deposit/withdraw)
    # config fail closed separately: either one can be unusable alone.
    _unusable: bool = False
    _unusable_reason: str | None = None
    _funding_unusable: bool = False
    _funding_unusable_reason: str | None = None

    @property
    def is_unusable(self) -> bool:
        """Whether the spot config or the funding config is unusable."""
        return self._unusable or self._funding_unusable

    @property
    def _has_markets(self) -> bool:
        """Whether a usable spot config with at least one market is loaded."""
        return not self._unusable and bool(self._pairs())

    @property
    def unusable_reason(self) -> str | None:
        return self._unusable_reason or self._funding_unusable_reason

    def mark_unusable(self, reason: str) -> None:
        """Drop both catalogs: every lookup fails closed until each loads again."""
        self.mark_spot_unusable(reason)
        self.mark_funding_unusable(reason)

    def mark_spot_unusable(self, reason: str) -> None:
        """Drop the spot config: symbol and scale lookups fail closed."""
        self._unusable = True
        self._unusable_reason = reason
        self.spot_config = {}

    def mark_funding_unusable(self, reason: str) -> None:
        """Drop the funding config: asset lookups fail closed; spot lookups go on."""
        self._funding_unusable = True
        self._funding_unusable_reason = reason
        self.zipper = None
        self.deposit_withdraw_config = None
        self._legacy_zipper_raw = {}

    def _has_funding_config(self) -> bool:
        return (
            self.zipper is not None
            or self.deposit_withdraw_config is not None
            or bool(self._legacy_zipper_raw)
        )

    def _reject_refresh(self, reason: str) -> None:
        """Keep a previously valid spot snapshot intact when a refresh is invalid."""
        if not self.spot_config:
            self.mark_spot_unusable(reason)

    def _reject_funding_refresh(self, reason: str) -> None:
        """Keep a previously valid funding snapshot intact when a refresh is invalid."""
        if not self._has_funding_config():
            self.mark_funding_unusable(reason)

    @property
    def zipper_config(self) -> dict[str, Any]:
        """Backward-compatible raw dict view of the typed zipper catalog."""
        if self.deposit_withdraw_config is None:
            return {}
        config = self.deposit_withdraw_config
        return {
            "chains": [msgspec_to_dict(chain) for chain in config.chains],
            "assets": [
                {
                    **msgspec_to_dict(asset),
                    "variants": [msgspec_to_dict(variant) for variant in asset.variants],
                }
                for asset in config.assets
            ],
            "contracts": [msgspec_to_dict(item) for item in config.contracts],
            "tsSec": config.ts_ms // 1000 if config.ts_ms else 0,
        }

    def hydrate_spot_config(self, config: dict[str, Any]) -> None:
        """Hydrate spot pairs; reject out-of-range ids/scales (no silent truncation)."""
        if not isinstance(config, dict):
            self._reject_refresh("spot catalog is not an object")
            raise PolyesterValidationError("spot catalog is not an object")
        pairs = config.get("pairs") or config.get("symbols") or []
        if not isinstance(pairs, list) or not pairs:
            self._reject_refresh("spot catalog empty or missing pairs")
            raise PolyesterValidationError("spot catalog empty or missing pairs")
        cleaned_pairs: list[dict[str, Any]] = []
        symbols_seen: set[str] = set()
        symbol_ids_seen: set[int] = set()
        try:
            for pair in pairs:
                if not isinstance(pair, dict):
                    continue
                symbol = pair.get("symbol")
                symbol_id_raw = (
                    pair.get("symbol_id")
                    if pair.get("symbol_id") is not None
                    else pair.get("symbolId")
                )
                symbol_id = _parse_u32_field(
                    symbol_id_raw,
                    field_name="symbol_id",
                )
                scale = _parse_protocol_scale(
                    pair.get("base_quantity_scale")
                    if pair.get("base_quantity_scale") is not None
                    else pair.get("baseQuantityScale")
                    if pair.get("baseQuantityScale") is not None
                    else pair.get("qtyScale"),
                    field_name="base_quantity_scale",
                )
                row = dict(pair)
                if not isinstance(symbol, str) or not symbol.strip():
                    raise PolyesterValidationError("catalog symbol is required")
                if symbol_id is None or symbol_id == 0:
                    raise PolyesterValidationError("catalog symbol_id must be non-zero")
                if scale is None:
                    raise PolyesterValidationError("catalog base_quantity_scale is required")
                quote_scale = _parse_protocol_scale(
                    pair.get("quote_quantity_scale")
                    if pair.get("quote_quantity_scale") is not None
                    else pair.get("quoteQuantityScale"),
                    field_name="quote_quantity_scale",
                )
                for snake, camel in (
                    ("tick_size", "tickSize"),
                    ("step_size", "stepSize"),
                    ("min_qty_base", "minQtyBase"),
                    ("min_notional_quote", "minNotionalQuote"),
                ):
                    parsed_constraint = _parse_positive_decimal_field(
                        pair.get(snake) if pair.get(snake) is not None else pair.get(camel),
                        field_name=snake,
                    )
                    if parsed_constraint is not None:
                        row[snake] = parsed_constraint
                    else:
                        row.pop(snake, None)
                        row.pop(camel, None)
                if symbol in symbols_seen:
                    raise PolyesterValidationError(f"catalog contains duplicate symbol {symbol!r}")
                if symbol_id in symbol_ids_seen:
                    raise PolyesterValidationError(
                        f"catalog contains duplicate symbol_id {symbol_id}"
                    )
                # Fail closed on malformed limits, like the other constraints.
                pair_order_limits_from_dict(row)
                symbols_seen.add(symbol)
                symbol_ids_seen.add(symbol_id)
                row["symbol_id"] = symbol_id
                row["base_quantity_scale"] = scale
                if quote_scale is not None:
                    row["quote_quantity_scale"] = quote_scale
                cleaned_pairs.append(row)
            max_open_orders_total_from_dict(config)
        except PolyesterValidationError as exc:
            self._reject_refresh(str(exc))
            raise
        if not cleaned_pairs:
            self._reject_refresh("spot catalog contained no usable pairs")
            raise PolyesterValidationError("spot catalog contained no usable pairs")
        self._unusable = False
        self._unusable_reason = None
        self.spot_config = {**config, "pairs": cleaned_pairs}

    def hydrate_zipper_config(
        self,
        config: DepositWithdrawConfig | dict[str, Any],
    ) -> None:
        if isinstance(config, DepositWithdrawConfig):
            self.hydrate_zipper_config_typed(config)
            return
        if not isinstance(config, dict):
            self._reject_funding_refresh("zipper catalog is not an object")
            raise PolyesterValidationError("zipper catalog is not an object")
        assets = config.get("assets") or []
        if not isinstance(assets, list):
            self._reject_funding_refresh("zipper catalog assets must be a list")
            raise PolyesterValidationError("zipper catalog assets must be a list")
        assets_seen: set[str] = set()
        ledger_ids_seen: set[int] = set()
        zipped_ids_seen: set[int] = set()
        try:
            for row in assets:
                if not isinstance(row, dict):
                    continue
                ledger_id_raw = (
                    row.get("ledgerId") if row.get("ledgerId") is not None else row.get("ledger_id")
                )
                asset = row.get("asset") or row.get("code")
                if not isinstance(asset, str) or not asset.strip():
                    raise PolyesterValidationError("catalog asset is required")
                ledger_id = _parse_u32_field(
                    ledger_id_raw,
                    field_name="ledger_id",
                )
                if ledger_id is None or ledger_id == 0:
                    raise PolyesterValidationError("catalog ledger_id must be non-zero")
                scale_raw = (
                    row.get("quantityScale")
                    if row.get("quantityScale") is not None
                    else row.get("quantity_scale")
                )
                if scale_raw is None:
                    raise PolyesterValidationError("catalog quantity_scale is required")
                _parse_protocol_scale(scale_raw, field_name="quantity_scale")
                if asset in assets_seen:
                    raise PolyesterValidationError(f"catalog contains duplicate asset {asset!r}")
                if ledger_id in ledger_ids_seen:
                    raise PolyesterValidationError(
                        f"catalog contains duplicate ledger_id {ledger_id}"
                    )
                assets_seen.add(asset)
                ledger_ids_seen.add(ledger_id)
                for variant in row.get("variants") or []:
                    if not isinstance(variant, dict):
                        raise PolyesterValidationError("catalog variant must be an object")
                    zipped_id = _parse_u32_field(
                        variant.get("zippedAssetId")
                        if variant.get("zippedAssetId") is not None
                        else variant.get("zipped_asset_id"),
                        field_name="zipped_asset_id",
                    )
                    if zipped_id is None or zipped_id == 0:
                        raise PolyesterValidationError("catalog zipped_asset_id must be non-zero")
                    if zipped_id in zipped_ids_seen:
                        raise PolyesterValidationError(
                            f"catalog contains duplicate zipped_asset_id {zipped_id}"
                        )
                    zipped_ids_seen.add(zipped_id)
        except PolyesterValidationError as exc:
            self._reject_funding_refresh(str(exc))
            raise
        self.deposit_withdraw_config = None
        self.zipper = None
        self._legacy_zipper_raw = config
        self._funding_unusable = False
        self._funding_unusable_reason = None

    def hydrate_zipper_config_typed(self, config: DepositWithdrawConfig) -> None:
        """Hydrate from the typed deposit/withdraw config (no consumer JSON round-trip)."""
        assets_seen: set[str] = set()
        ledger_ids_seen: set[int] = set()
        zipped_ids_seen: set[int] = set()
        try:
            for asset in config.assets:
                if not asset.asset.strip():
                    raise PolyesterValidationError("catalog asset is required")
                ledger_id = _parse_u32_field(asset.ledger_id, field_name="ledger_id")
                if ledger_id is None or ledger_id == 0:
                    raise PolyesterValidationError("catalog ledger_id must be non-zero")
                validate_protocol_scale(
                    int(asset.quantity_scale),
                    field_name="catalog quantity_scale",
                )
                if asset.asset in assets_seen:
                    raise PolyesterValidationError(
                        f"catalog contains duplicate asset {asset.asset!r}"
                    )
                if ledger_id in ledger_ids_seen:
                    raise PolyesterValidationError(
                        f"catalog contains duplicate ledger_id {ledger_id}"
                    )
                assets_seen.add(asset.asset)
                ledger_ids_seen.add(ledger_id)
                for variant in asset.variants:
                    zipped_id = _parse_u32_field(
                        variant.zipped_asset_id, field_name="zipped_asset_id"
                    )
                    if zipped_id is None or zipped_id == 0:
                        raise PolyesterValidationError("catalog zipped_asset_id must be non-zero")
                    if zipped_id in zipped_ids_seen:
                        raise PolyesterValidationError(
                            f"catalog contains duplicate zipped_asset_id {zipped_id}"
                        )
                    zipped_ids_seen.add(zipped_id)
        except PolyesterValidationError as exc:
            self._reject_funding_refresh(str(exc))
            raise
        self.deposit_withdraw_config = config
        self.zipper = build_zipper_catalog_data(config)
        self._legacy_zipper_raw = {}
        self._funding_unusable = False
        self._funding_unusable_reason = None

    def hydrate_deposit_withdraw_config(self, config: DepositWithdrawConfig) -> None:
        self.hydrate_zipper_config_typed(config)

    def symbol_id_for_symbol(self, symbol: str) -> int | None:
        if self._unusable:
            return None
        for pair in self._pairs():
            if pair.get("symbol") == symbol:
                value = pair.get("symbol_id") or pair.get("symbolId")
                return int(value) if value is not None else None
        return None

    def symbol_for_symbol_id(self, symbol_id: int) -> str | None:
        if self._unusable or not symbol_id:
            return None
        for pair in self._pairs():
            value = pair.get("symbol_id") or pair.get("symbolId")
            if value is not None and int(value) == int(symbol_id):
                symbol = pair.get("symbol")
                return str(symbol) if symbol else None
        return None

    def base_quantity_scale_for_symbol(self, symbol: str) -> int | None:
        """Return the pair base quantity scale, or None when unknown/unhydrated.

        Never invents scale 8 for missing symbols — callers that need a decode
        fallback must choose it explicitly.
        """
        if self._unusable:
            return None
        for pair in self._pairs():
            if pair.get("symbol") == symbol:
                value = pair.get("base_quantity_scale")
                if value is None:
                    value = pair.get("baseQuantityScale")
                if value is None:
                    value = pair.get("qtyScale")
                return int(value) if value is not None else None
        return None

    def quote_quantity_scale_for_symbol(self, symbol: str) -> int | None:
        """Return the pair quote quantity scale, or None when unknown/unhydrated."""
        if self._unusable:
            return None
        for pair in self._pairs():
            if pair.get("symbol") == symbol:
                value = pair.get("quote_quantity_scale")
                if value is None:
                    value = pair.get("quoteQuantityScale")
                return int(value) if value is not None else None
        return None

    def market_data_volume_scale_for_symbol_id(self, symbol_id: int) -> int | None:
        """Return the base asset candle/overview volume scale, or None when missing.

        Zero is valid and is returned as 0.
        """
        if self._unusable:
            return None
        pair = self._pair_for_symbol_id(symbol_id)
        if pair is None:
            return None
        base = pair.get("base_asset")
        if base is None:
            base = pair.get("baseAsset")
        if not isinstance(base, str) or not base:
            return None
        for asset in self._assets():
            code = asset.get("asset")
            if code != base:
                continue
            return _optional_int(asset, "market_data_volume_scale", "marketDataVolumeScale")
        return None

    def order_limits_for_symbol(self, symbol: str) -> PairOrderLimits | None:
        """Return the pair's order-size and open-order limits, or None when unknown."""
        if self._unusable:
            return None
        pair = self._pair_for_symbol(symbol)
        return pair_order_limits_from_dict(pair) if pair is not None else None

    def order_limits_for_symbol_id(self, symbol_id: int) -> PairOrderLimits | None:
        if self._unusable:
            return None
        pair = self._pair_for_symbol_id(symbol_id)
        return pair_order_limits_from_dict(pair) if pair is not None else None

    def floor_quantity_for_symbol(self, symbol: str, qty: str | Decimal | Quantity) -> Quantity:
        """``qty`` rounded down onto the pair's quantity grid, as a base ``Quantity``.

        The grid is the pair's ``base_quantity_scale`` and ``step_size`` from the
        loaded spot config: the result is the largest multiple of ``step_size``,
        in whole units of the scale, that is not larger than ``qty``. Digits
        beyond the scale are dropped, never rounded up. The result is bound to
        the pair (``scale``, ``symbol`` and ``symbol_id``) and can be passed as
        an order's ``qty``.

        ``qty`` is a decimal string, a ``Decimal`` or a base ``Quantity`` (a
        fill's ``cum_qty``, say); a ``Quantity`` without a scale is in the
        pair's units. Flooring is opt-in: ``orders.create`` and the other order
        calls still refuse a quantity off the scale, and send one off the step
        for the server to refuse. It checks neither balance nor minimum order
        size.

        Raises ``PolyesterValidationError``, with no ``code``, when the spot
        config is not loaded, does not list ``symbol``, or lacks a usable
        ``base_quantity_scale`` or ``step_size`` for it; when ``qty`` is
        negative, not a decimal, or above the int64 range; and when the result
        would be zero.
        """
        if self._unusable or not self._pairs():
            reason = f" ({self._unusable_reason})" if self._unusable_reason else ""
            raise PolyesterValidationError(
                f"spot catalog is not loaded{reason}; "
                "await client.wait_for_catalogs() before flooring a quantity"
            )
        pair = self._pair_for_symbol(symbol)
        if pair is None:
            raise PolyesterValidationError(f"symbol {symbol!r} is not in the loaded spot catalog")
        scale_raw = next(
            (
                pair[key]
                for key in ("base_quantity_scale", "baseQuantityScale", "qtyScale")
                if pair.get(key) is not None
            ),
            None,
        )
        scale = _parse_protocol_scale(scale_raw, field_name="base_quantity_scale")
        if scale is None:
            raise PolyesterValidationError(f"catalog base_quantity_scale for {symbol!r} is missing")
        step = _catalog_step_size(pair, symbol)
        step_units = _floor_units(step, scale)
        if step_units is not None and (step_units[0] == 0 or step_units[1]):
            raise PolyesterValidationError(
                f"catalog step_size {_shown_decimal(step)} for {symbol!r} is not a whole "
                f"number of base_quantity_scale {scale} units"
            )
        symbol_id = _optional_int(pair, "symbol_id", "symbolId")
        value = _quantity_input(qty, symbol, symbol_id, scale)
        units = _floor_units(value, scale)
        if units is None or units[0] > _INT64_MAX:
            raise PolyesterValidationError("qty exceeds int64 range")
        # A step of 10**19 units or more is larger than any int64 quantity.
        floored = units[0] - units[0] % step_units[0] if step_units is not None else 0
        if floored == 0:
            raise PolyesterValidationError(
                f"qty {_shown_decimal(value)} floors to zero on {symbol}'s step_size "
                f"{_shown_decimal(step)}"
            )
        return Quantity(
            scaled=floored,
            scale=scale,
            domain=QuantityDomain.ORDER_BASE,
            symbol=symbol,
            symbol_id=symbol_id,
        )

    @property
    def max_open_orders_total(self) -> int:
        """Venue default resting-order limit across all pairs; ``0`` when unpublished."""
        if self._unusable or not self.spot_config:
            return 0
        return max_open_orders_total_from_dict(self.spot_config)

    def reference_price_scale_for_symbol_id(self, symbol_id: int) -> int | None:
        """Return the pair reference-candle price scale, or None when missing."""
        if self._unusable:
            return None
        pair = self._pair_for_symbol_id(symbol_id)
        if pair is None:
            return None
        return _optional_int(pair, "reference_price_scale", "referencePriceScale")

    def base_quantity_scale_for_symbol_id(self, symbol_id: int) -> int | None:
        if self._unusable:
            return None
        for pair in self._pairs():
            value = pair.get("symbol_id") or pair.get("symbolId")
            if value is not None and int(value) == int(symbol_id):
                symbol = pair.get("symbol")
                if symbol:
                    return self.base_quantity_scale_for_symbol(str(symbol))
                break
        return None

    def orderbook_price_buckets_for_symbol(self, symbol: str) -> list[str]:
        pair = self._pair_for_symbol(symbol)
        if pair is None:
            return []
        marketdata = pair.get("marketdata") or pair.get("marketData") or {}
        buckets = marketdata.get("orderbook_price_buckets") or marketdata.get(
            "orderbookPriceBuckets"
        )
        if not isinstance(buckets, list):
            return []
        result: list[str] = []
        for value in buckets:
            if isinstance(value, bool):
                continue
            if isinstance(value, (int, float)):
                result.append(_plain_decimal(value))
            elif value is not None:
                result.append(str(value))
        return result

    def ledger_id_for_asset(self, asset_symbol: str) -> int | None:
        """The asset's ledger ID from the funding config.

        ``None`` means either that the funding config has not loaded (yet, or
        its load failed) or that it does not know the asset. Await
        ``client.wait_for_funding_catalog()`` first to tell the two apart.
        """
        if self._funding_unusable:
            return None
        catalog = self.zipper
        if catalog is not None:
            for asset in catalog.assets:
                if asset.asset == asset_symbol:
                    return asset.ledger_id or None
        raw = self._legacy_zipper_raw or self.zipper_config
        for row in raw.get("assets") or []:
            symbol = row.get("asset") or row.get("code")
            if symbol == asset_symbol:
                value = row.get("ledgerId") or row.get("ledger_id")
                return int(value) if value is not None else None
        return None

    def quantity_scale_for_asset(self, asset_symbol: str) -> int | None:
        """The asset's quantity scale from the funding config.

        ``None`` means either that the funding config has not loaded (yet, or
        its load failed) or that it does not know the asset. Await
        ``client.wait_for_funding_catalog()`` first to tell the two apart.
        """
        if self._funding_unusable:
            return None
        catalog = self.zipper
        if catalog is not None:
            for asset in catalog.assets:
                if asset.asset == asset_symbol:
                    return asset.quantity_scale
        raw = self._legacy_zipper_raw or self.zipper_config
        for row in raw.get("assets") or []:
            symbol = row.get("asset") or row.get("code")
            if symbol == asset_symbol:
                value = row.get("quantityScale")
                if value is None:
                    value = row.get("quantity_scale")
                return int(value) if value is not None else None
        return None

    def quantity_scale_for_zipped_asset_id(self, zipped_asset_id: int) -> int | None:
        catalog = self.zipper
        if catalog is not None:
            for asset in catalog.assets:
                for chain in asset.chains:
                    if chain.zipped_asset_id == zipped_asset_id:
                        return asset.quantity_scale
        return None

    def patch_zipper_supply(self, updates: list[ZippedAssetSupplyUpdate]) -> bool:
        """Apply supply stream updates to every view of the funding config:
        ``zipper``, ``deposit_withdraw_config`` and the ``zipper_config`` dict
        built from it all report each updated route's ``supply``,
        ``supply_status`` and ``supply_observed_at``. True when a route
        changed.

        Each view is patched on its own: a route on a chain the config does
        not list is in ``deposit_withdraw_config`` and ``zipper_config`` but
        not in ``zipper``, and an update naming it still reaches the config."""
        if self.zipper is None or not updates:
            return False
        changed = False
        patched = patch_zipper_catalog_supply(self.zipper, updates)
        if patched is not self.zipper:
            self.zipper, changed = patched, True
        config = self.deposit_withdraw_config
        if config is not None:
            patched_config = patch_deposit_withdraw_config_supply(config, updates)
            if patched_config is not config:
                self.deposit_withdraw_config, changed = patched_config, True
        return changed

    def _pair_for_symbol(self, symbol: str) -> dict[str, Any] | None:
        for pair in self._pairs():
            if pair.get("symbol") == symbol:
                return pair
        return None

    def _pairs(self) -> list[dict[str, Any]]:
        pairs = self.spot_config.get("pairs") or self.spot_config.get("symbols") or []
        return [pair for pair in pairs if isinstance(pair, dict)]

    def _assets(self) -> list[dict[str, Any]]:
        assets = self.spot_config.get("assets") or []
        return [asset for asset in assets if isinstance(asset, dict)]

    def _pair_for_symbol_id(self, symbol_id: int) -> dict[str, Any] | None:
        for pair in self._pairs():
            value = pair.get("symbol_id")
            if value is None:
                value = pair.get("symbolId")
            if value is not None and int(value) == int(symbol_id):
                return pair
        return None


# 2**53 - 1: below it every integer has an exact float.
_MAX_EXACT_FLOAT_INTEGER = 2**53 - 1


def _optional_int(row: dict[str, Any], *keys: str) -> int | None:
    """The first of ``keys`` ``row`` sets, as a non-negative integer.

    A value that is not an exact non-negative integer is reported missing,
    never truncated: ``1.9`` and a float above 2**53 - 1 read as ``None``.
    """
    for key in keys:
        if key not in row or row[key] is None:
            continue
        value = row[key]
        if isinstance(value, float):
            if not value.is_integer() or not 0 <= value <= _MAX_EXACT_FLOAT_INTEGER:
                return None
            return int(value)
        if isinstance(value, bool):
            return None
        try:
            parsed = int(value)
        except (TypeError, ValueError):
            return None
        return parsed if parsed >= 0 else None
    return None


_INT64_MAX = 2**63 - 1
# Digits of 10**19, the first unit count above the int64 range.
_INT64_DIGITS = 19
_UNSIGNED_DECIMAL = re.compile(r"[0-9]+(?:\.[0-9]+)?")
_MAX_SHOWN = 64


def _catalog_step_size(pair: dict[str, Any], symbol: str) -> Decimal:
    """The pair's ``step_size`` as a positive finite ``Decimal``."""
    raw = pair.get("step_size")
    if raw is None:
        raw = pair.get("stepSize")
    if raw is None or raw == "":
        raise PolyesterValidationError(f"catalog step_size for {symbol!r} is missing")
    invalid = f"catalog step_size for {symbol!r} must be a positive decimal string"
    if isinstance(raw, bool) or not isinstance(raw, (str, int, Decimal)):
        raise PolyesterValidationError(invalid)
    try:
        step = Decimal(raw)
    except (InvalidOperation, ValueError) as exc:
        raise PolyesterValidationError(invalid) from exc
    if not step.is_finite():
        raise PolyesterValidationError(invalid)
    if step <= 0:
        raise PolyesterValidationError(
            f"catalog step_size for {symbol!r} must be positive, not {_shown_decimal(step)}"
        )
    return step


def _quantity_input(qty: object, symbol: str, symbol_id: int | None, scale: int) -> Decimal:
    """``qty`` as a non-negative finite ``Decimal``, read exactly."""
    if isinstance(qty, Quantity):
        qty.compatible_with(domain=QuantityDomain.ORDER_BASE, symbol=symbol, symbol_id=symbol_id)
        scaled = qty.scaled
        if isinstance(scaled, bool) or not isinstance(scaled, int):
            raise PolyesterValidationError("qty.scaled must be an int")
        if scaled < 0:
            raise PolyesterValidationError("qty must be non-negative")
        if scaled > _INT64_MAX:
            raise PolyesterValidationError("qty exceeds int64 range")
        own_scale = scale if qty.scale is None else qty.scale
        validate_protocol_scale(own_scale, field_name="qty.scale")
        return Decimal((0, Decimal(scaled).as_tuple().digits, -own_scale))
    if isinstance(qty, Decimal):
        if not qty.is_finite():
            raise PolyesterValidationError("qty must be a finite decimal")
        if qty < 0:
            raise PolyesterValidationError("qty must be non-negative")
        return qty
    if isinstance(qty, str):
        # Checked before trimming: str.strip() also strips non-ASCII spaces.
        text = qty.strip() if qty.isascii() else ""
        unsigned = text.removeprefix("-")
        if _UNSIGNED_DECIMAL.fullmatch(unsigned) is None:
            raise PolyesterValidationError("qty must be a valid decimal string")
        value = Decimal(unsigned)
        if unsigned != text and value:
            raise PolyesterValidationError("qty must be non-negative")
        return value
    raise PolyesterValidationError("qty must be a decimal string, Decimal, or Quantity")


def _floor_units(value: Decimal, scale: int) -> tuple[int, bool] | None:
    """``floor(value * 10**scale)``, and whether a nonzero digit was dropped.

    ``value`` is finite and non-negative. ``None`` when the result has more
    than 19 digits (10**19 or more, past the int64 range), so no integer it
    builds is larger than that, whatever ``value``'s exponent.
    """
    if value.is_zero():
        return 0, False
    position = value.adjusted() + scale
    if position >= _INT64_DIGITS:
        return None
    if position < 0:
        return 0, True
    _, digits, exponent = value.as_tuple()
    assert isinstance(exponent, int)  # finite
    shift = exponent + scale
    if shift >= 0:
        return int("".join(map(str, digits))) * 10**shift, False
    kept = len(digits) + shift
    return int("".join(map(str, digits[:kept]))), any(digits[kept:])


def _shown_decimal(value: Decimal) -> str:
    """``value`` in plain notation for a message, or as ``str`` when that is too long."""
    if value.is_zero():
        return "0"
    _, digits, exponent = value.as_tuple()
    assert isinstance(exponent, int)  # finite
    text = format(value, "f") if len(digits) + abs(exponent) <= _MAX_SHOWN else str(value)
    return text if len(text) <= _MAX_SHOWN else f"{text[:_MAX_SHOWN]}... ({len(text)} characters)"


def msgspec_to_dict(value: object) -> dict[str, Any]:
    import msgspec

    return msgspec.to_builtins(value)


__all__ = [
    "MAX_PROTOCOL_SCALE",
    "CatalogManager",
    "msgspec_to_dict",
]


def _plain_decimal(value: int | float) -> str:
    """``value`` as plain decimal text, with every digit of its shortest round-trip form.

    A float like ``1e-09`` reads as ``"0.000000001"``, not as a fixed number of places.
    """
    text = format(Decimal(repr(value)), "f")
    if "." in text:
        text = text.rstrip("0").rstrip(".")
    return text or "0"
