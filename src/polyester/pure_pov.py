"""Percent-of-volume (POV) trigger rules, written as ``polyester.pure``'s are.

``polyester/pure.py`` is at its size budget, so the POV rules the SDK checks
before sending live here, built from pure.py's own helpers: they refuse with
the same tagged ``ValueError`` (message, server ``code``) and build the same
proto-JSON, and the SDK calls them through
:func:`polyester.codecs.pure_bridge.call`. :func:`trigger_request` is
``pure._trigger_request`` with POV added; every other type is pure.py's.

This file is not one of the restricted-runtime files: it imports the SDK. A
runtime that loads ``pure.py`` alone refuses ``trigger_type="pov"`` as a type
it does not know.
"""

from __future__ import annotations

from decimal import Decimal
from typing import Any

from polyester.codecs.pure_bridge import pure
from polyester.codecs.refusal_codes import (
    POV_DURATION_INVALID,
    POV_LIMIT_PRICE_REQUIRED,
    POV_RATE_INVALID,
)

# The contract's buf.validate limits on PovTrigger; a test holds them to the contract.
POV_PARTICIPATION_RATE_BPS = (100, 5000)
POV_DURATION_MS = (60_000, 86_400_000)

# The trigger type labels triggers.create takes: pure.py's, and "pov".
TRIGGER_TYPES: dict[str, str] = {**pure._TRIGGER_TYPES, "pov": "POV"}


def trigger_type_key(trigger_type: object) -> str:
    """``pure._trigger_type_key``, with ``pov``."""
    key = trigger_type.lower().replace("-", "_") if isinstance(trigger_type, str) else ""
    if key not in TRIGGER_TYPES:
        raise pure._err(
            "trigger_type must be stop_loss, take_profit, trailing_stop, twap, ladder, or pov"
        )
    return key


def trigger_request(
    symbol: str | None,
    symbol_id: int,
    trigger_type: object,
    side: Any,
    qty: object,
    quantity_scale: int,
    *,
    pov_participation_rate_bps: object = None,
    pov_duration_ms: object = None,
    **options: Any,
) -> dict[str, Any]:
    """``pure._trigger_request``: a CreateTriggerRequest's proto-JSON, a POV's included.

    ``options`` are ``pure._trigger_request``'s keyword arguments. A POV option
    given for another type is refused, as another strategy's option is.
    """
    if symbol_id <= 0:
        raise pure._err("create trigger requires a resolved symbol_id")
    kind = trigger_type_key(trigger_type)
    if kind == "pov":
        return _pov_request(
            symbol,
            symbol_id,
            side,
            qty,
            quantity_scale,
            pov_participation_rate_bps,
            pov_duration_ms,
            **options,
        )
    for option, value in (
        ("pov_participation_rate_bps", pov_participation_rate_bps),
        ("pov_duration_ms", pov_duration_ms),
    ):
        if value is not None:
            raise pure._err(f"{option} applies only to pov")
    request: dict[str, Any] = pure._trigger_request(
        symbol, symbol_id, trigger_type, side, qty, quantity_scale, **options
    )
    return request


def _pov_request(
    symbol: str | None,
    symbol_id: int,
    side: Any,
    qty: object,
    quantity_scale: int,
    rate: object,
    duration: object,
    *,
    trigger_price: object = None,
    order_type: object = None,
    limit_price: object = None,
    trigger_price_source: object = None,
    tif: object = None,
    sub_account_id: object = None,
    client_trigger_id: object = None,
    post_only: object = False,
    fee_asset: Any = None,
    self_trade_prevention_mode: object = None,
    trailing_distance_ticks: object = None,
    trailing_distance_bps: object = None,
    activation_price: object = None,
    max_slippage_ticks: object = None,
    max_slippage_bps: object = None,
    twap_duration_ms: object = None,
    twap_slice_interval_ms: object = None,
    ladder_price_min: object = None,
    ladder_price_max: object = None,
    ladder_levels: object = None,
    ladder_distribution: object = None,
) -> dict[str, Any]:
    # The checks and their order are pure._trigger_request's for a TWAP or a
    # ladder; a POV's slices are limit IOC orders at its limit price.
    side = side.lower()
    if side not in ("buy", "sell"):
        raise pure._err("side must be buy or sell")
    if order_type is not None and not isinstance(order_type, str):
        raise pure._err("order_type must be limit or market")
    if order_type is not None and order_type.lower() != "limit":
        raise pure._err(
            f"order_type={order_type!r} does not apply to a pov: a pov places limit IOC "
            "orders only; pass order_type='limit' or leave it out"
        )
    # Another strategy's option never disappears silently, a 0 included.
    for option, value, supported in (
        ("trailing_distance_ticks", trailing_distance_ticks, "trailing_stop"),
        ("trailing_distance_bps", trailing_distance_bps, "trailing_stop"),
        ("activation_price", activation_price, "trailing_stop"),
        ("twap_duration_ms", twap_duration_ms, "twap"),
        ("twap_slice_interval_ms", twap_slice_interval_ms, "twap"),
        ("ladder_price_min", ladder_price_min, "ladder"),
        ("ladder_price_max", ladder_price_max, "ladder"),
        ("ladder_levels", ladder_levels, "ladder"),
        ("ladder_distribution", ladder_distribution, "ladder"),
        ("trigger_price", trigger_price, "stop_loss or take_profit"),
    ):
        if value is not None:
            raise pure._err(f"{option} applies only to {supported}")
    if post_only:
        raise pure._err("post_only applies only to limit GTC stops or ladder")
    if max_slippage_ticks is not None or max_slippage_bps is not None:
        raise pure._err(
            "max_slippage_ticks and max_slippage_bps apply only to market children or trailing_stop"
        )
    if tif is not None and (not isinstance(tif, str) or tif.lower() not in ("gtc", "ioc", "fok")):
        raise pure._err("tif must be one of 'gtc', 'ioc', or 'fok'")
    if tif is not None and tif.lower() != "ioc":
        raise pure._err("tif must be ioc for pov slices")
    qty_scaled = pure._coded(
        pure._TRIGGER_QTY_INVALID,
        pure._resolve_qty_scaled,
        qty,
        quantity_scale,
        "qty",
        symbol,
        symbol_id,
    )
    intent: dict[str, Any] = {"symbolId": symbol_id, "qtyScaled": str(qty_scaled)}
    if client_trigger_id is not None:
        intent["clientTriggerId"] = pure._client_trigger_id(client_trigger_id)
    if fee_asset is not None:
        fee = fee_asset.lower()
        if fee not in pure._FEE_ASSETS:
            raise pure._err("fee_asset must be quote or base")
        if side == "sell" and fee != "quote":
            raise pure._err("a sell trigger must use fee_asset=quote", pure._FEE_ASSET_NOT_ALLOWED)
        intent["feeAsset"] = pure._FEE_ASSETS[fee]
    if self_trade_prevention_mode is not None:
        intent["selfTradePreventionMode"] = pure._stp_mode(self_trade_prevention_mode)
    if pure._price_source(trigger_price_source):
        raise pure._err(
            "trigger_price_source applies to stop_loss, take_profit and trailing_stop only"
        )
    intent["pov"] = {
        "side": pure._SIDES[side],
        "limitPriceTicks": str(_limit_price_ticks(limit_price, symbol)),
        "participationRateBps": _bounded(
            rate, "pov_participation_rate_bps", POV_RATE_INVALID, POV_PARTICIPATION_RATE_BPS
        ),
        "durationMs": str(
            _bounded(duration, "pov_duration_ms", POV_DURATION_INVALID, POV_DURATION_MS)
        ),
    }
    request = {"trigger": intent}
    pure._account(request, sub_account_id)
    return request


def _limit_price_ticks(limit_price: object, symbol: str | None) -> int:
    """A POV's required limit price, in ticks: left out, zero or negative is
    ``POV_LIMIT_PRICE_REQUIRED``; a value that does not parse as a price
    (beyond its sign) is ``BAD_PRICE``, as for any limit price."""
    if limit_price is None:
        raise pure._err("limit_price is required for a pov", POV_LIMIT_PRICE_REQUIRED)
    negative = False
    if isinstance(limit_price, Decimal) and limit_price.is_finite() and limit_price < 0:
        limit_price, negative = -limit_price, True
    elif isinstance(limit_price, str) and limit_price.isascii():
        text = limit_price.strip()
        if text.startswith("-"):
            limit_price, negative = text[1:], True
    ticks: int = pure._coded(
        pure._BAD_PRICE, pure._resolve_price_ticks, limit_price, "limit_price", symbol
    )
    if negative or ticks <= 0:
        raise pure._err("limit_price must be positive for a pov", POV_LIMIT_PRICE_REQUIRED)
    return ticks


def _bounded(value: object, field: str, code: str, bounds: tuple[int, int]) -> int:
    # Left out, it is 0 on the wire, which the contract refuses.
    if value is None:
        raise pure._err(f"{field} is required for a pov", code)
    parsed: int = pure._coded(code, pure._exact_integer, value, field, *bounds)
    return parsed
