"""A ladder create's whole-lot split, previewed before sending.

The contract's ``LadderTrigger`` states the rule: the total quantity is split
in whole ``step_size`` lots by weight, each share floored, then the lots left
go one each to the largest fractional remainders, the higher price first on
ties. The total must be on step, and a level that misses the market's
``min_qty_base`` or ``min_notional_quote`` fails the whole create with
``ERROR_CODE_LADDER_LEVEL_REJECTED``. Every figure is an exact integer.
"""

from __future__ import annotations

from collections.abc import Sequence
from decimal import Decimal, InvalidOperation
from typing import Any

from polyester.errors import LadderLevelRefusal, PolyesterValidationError, _mark_handler_check
from polyester.gen.triggers.v1 import triggers_pb2

QTY_STEP_SIZE = "ERROR_CODE_QTY_STEP_SIZE"
MIN_QTY = "ERROR_CODE_MIN_QTY"
MIN_NOTIONAL = "ERROR_CODE_MIN_NOTIONAL"
_BPS = 10000
_PRICE_SCALE = 9


def ladder_weights(
    distribution: str, levels: int, ratio_bps: int = 0, weights_bps: Sequence[int] = ()
) -> list[int]:
    """Each level's weight, in ascending price order, for a ``LadderDistribution``
    name. ``EXPONENTIAL`` weighs level ``i`` ``ratio_bps**i * 10000**(levels-1-i)``,
    in Python's arbitrary-precision integers."""
    if distribution == "EVEN":
        return [1] * levels
    if distribution == "LINEAR_INCREASING":
        return [i + 1 for i in range(levels)]
    if distribution == "LINEAR_DECREASING":
        return [levels - i for i in range(levels)]
    if distribution == "EXPONENTIAL":
        return [ratio_bps**i * _BPS ** (levels - 1 - i) for i in range(levels)]
    if distribution == "CUSTOM":
        return [int(weight) for weight in weights_bps]
    raise ValueError(f"unknown ladder distribution {distribution!r}")


def ladder_lots(total_lots: int, weights: Sequence[int]) -> list[int]:
    """``total_lots`` split by ``weights``: each share floored, then one more lot
    to each of the largest remainders, the higher price (later level) first on
    ties. Eight lots over three even levels are ``[2, 3, 3]``."""
    total = sum(weights)
    shares = [divmod(total_lots * weight, total) for weight in weights]
    lots = [whole for whole, _ in shares]
    left = total_lots - sum(lots)
    by_remainder = sorted(range(len(weights)), key=lambda i: (shares[i][1], i), reverse=True)
    for i in by_remainder[:left]:
        lots[i] += 1
    return lots


def _units(pair: dict[str, Any], key: str, scale: int) -> int | None:
    """A pair constraint in whole units of ``10**-scale``; ``None`` when the
    catalog gives none or it is not a whole number of units."""
    raw = pair.get(key)
    if raw is None:
        return None
    try:
        value = Decimal(str(raw)).scaleb(scale)
    except (InvalidOperation, ValueError):
        return None
    if not value.is_finite() or value != value.to_integral_value():
        return None
    return int(value)


def _level_prices(ladder: triggers_pb2.LadderTrigger, tick: int | None) -> list[int] | None:
    """Each level's price in ticks, ascending; ``None`` without a tick size, or
    for prices off it or a range too narrow, which the server refuses before
    it splits the quantity."""
    if not tick:
        return None
    if ladder.HasField("custom_prices"):
        prices = [int(price) for price in ladder.custom_prices.price_ticks]
    else:
        low, high, levels = (
            ladder.range.price_min_ticks,
            ladder.range.price_max_ticks,
            ladder.range.levels,
        )
        if low % tick or high % tick:
            return None
        span = (high - low) // tick
        if span < levels - 1:
            return None
        prices = [low + span * i // (levels - 1) * tick for i in range(levels)]
    return None if any(price % tick for price in prices) else prices


def check_ladder_lots(request: Any, pair: dict[str, Any] | None) -> None:
    """Refuse a ladder create whose whole-lot split the server would refuse.

    ``pair`` is the market's spot catalog entry. A check its figures do not
    allow (no step size, tick size or minimum), and a price the server refuses
    before it splits the quantity, is left to the server. Raises
    ``PolyesterValidationError`` with ``ERROR_CODE_QTY_STEP_SIZE`` for a total
    off the step, and :class:`~polyester.errors.LadderLevelRefusal` for the
    first level, in ascending price order, under the market's minimum size or
    notional.
    """
    trigger = request.trigger
    if pair is None or not trigger.HasField("ladder"):
        return
    ladder = trigger.ladder
    scale = pair.get("base_quantity_scale")
    if not isinstance(scale, int) or isinstance(scale, bool):
        return
    step = _units(pair, "step_size", scale)
    prices = _level_prices(ladder, _units(pair, "tick_size", _PRICE_SCALE))
    if not step or prices is None:
        return
    qty = int(trigger.qty_scaled)
    if qty % step:
        raise _mark_handler_check(
            PolyesterValidationError(
                "a ladder's qty must be a whole number of the pair's step_size lots",
                code=QTY_STEP_SIZE,
            )
        )
    min_qty = _units(pair, "min_qty_base", scale)
    raw_notional = pair.get("min_notional_quote")
    if min_qty is None and raw_notional is None:
        return
    weights = ladder_weights(
        triggers_pb2.LadderDistribution.Name(ladder.size_distribution),
        len(prices),
        ladder.ratio_bps,
        ladder.weights_bps,
    )
    # notional = qty * price / 10**(scale + 9), compared without rounding.
    numerator, denominator = (
        Decimal(str(raw_notional)).as_integer_ratio() if raw_notional is not None else (0, 1)
    )
    for index, lots in enumerate(ladder_lots(qty // step, weights)):
        level_qty = lots * step
        if min_qty is not None and level_qty < min_qty:
            cause = MIN_QTY
        elif level_qty * prices[index] * denominator < numerator * 10 ** (scale + _PRICE_SCALE):
            cause = MIN_NOTIONAL
        else:
            continue
        raise _mark_handler_check(
            LadderLevelRefusal(
                f"ladder level {index} gets {lots} of {qty // step} lots, under the market's "
                f"{'minimum size' if cause == MIN_QTY else 'minimum notional'}",
                cause_code=cause,
                level_index=index,
            )
        )
