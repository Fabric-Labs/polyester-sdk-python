from __future__ import annotations

from typing import Literal, overload

from google.protobuf.message import Message

from polyester.codecs.contract_limits import contract_uint32_range
from polyester.codecs.orderbook import exact_int
from polyester.codecs.scalars import UINT64_MAX, exact_integer
from polyester.errors import PolyesterValidationError
from polyester.models import OrderFieldViolation

# The longest time range one history list reads (order history, user trades,
# transfers and flows), both bounds inclusive: a longer one is refused with
# TIME_RANGE_TOO_LONG. Without a start, order history, user trades and flows
# in started-at order read the 7 days before the end. Transfers, and flows in
# last-activity order, read the whole history up to it.
HISTORY_MAX_RANGE_S = 31 * 24 * 60 * 60
TIME_RANGE_TOO_LONG = "ERROR_CODE_TIME_RANGE_TOO_LONG"


@overload
def validate_limit(
    limit: int,
    request: type[Message],
    *,
    label: str = "limit",
    allow_none: Literal[False] = False,
) -> int: ...


@overload
def validate_limit(
    limit: int | None,
    request: type[Message],
    *,
    label: str = "limit",
    allow_none: Literal[True],
) -> int | None: ...


def validate_limit(
    limit: int | None,
    request: type[Message],
    *,
    label: str = "limit",
    allow_none: bool = False,
) -> int | None:
    """A page limit as ``request`` takes it, refused before sending when the
    contract refuses it.

    Accepts any exact integer (``__index__``, as NumPy integers implement) and
    returns it as a plain ``int``; rejects ``bool`` and non-integers such as
    ``float`` so values cannot silently coerce on the wire. The value must be
    within the range the contract's validation rule on ``request.limit``
    sets, read from the generated descriptor: a limit above its maximum, or
    0 where the contract bounds it from 1, raises
    :class:`PolyesterValidationError`. ``None`` (with ``allow_none``) is
    omitted, so the server default applies.
    """
    if limit is None:
        if allow_none:
            return None
        raise PolyesterValidationError(f"{label} must be an integer")
    value = exact_int(limit)
    if value is None:
        raise PolyesterValidationError(f"{label} must be an integer")
    low, high = contract_uint32_range(request, "limit")
    if not low <= value <= high:
        raise PolyesterValidationError(f"{label} {value} is outside {low}..{high}")
    return value


def validate_time_range(
    label: str,
    start_ts_ns: int | None,
    end_ts_ns: int | None,
) -> tuple[int | None, int | None]:
    """The contract's optional inclusive time range, in Unix nanoseconds.

    Each bound is ``None`` (not sent) or an exact uint64 integer; an explicit
    ``0`` is kept, and an ``end_ts_ns`` of 0 returns an empty page. As the
    contract's ``ordered_time_range`` rule requires, a ``start_ts_ns`` after a
    non-zero ``end_ts_ns`` is refused before sending. Both set (and not 0) and
    more than 31 days apart, the range is refused with
    ``ERROR_CODE_TIME_RANGE_TOO_LONG`` naming ``start_ts_ns``, as the order
    read answers it; a bound alone is the server's to resolve against its
    own clock, and a bound past ``2**63 - 1`` its to refuse first.
    """
    start = (
        None
        if start_ts_ns is None
        else exact_integer(start_ts_ns, f"{label} start_ts_ns", min_value=0, max_value=UINT64_MAX)
    )
    end = (
        None
        if end_ts_ns is None
        else exact_integer(end_ts_ns, f"{label} end_ts_ns", min_value=0, max_value=UINT64_MAX)
    )
    if start is not None and end is not None and end != 0 and start > end:
        raise PolyesterValidationError(
            f"{label} start_ts_ns ({start}) must be <= end_ts_ns ({end}) when both are set"
        )
    # A bound past 2**63 - 1 nanoseconds the server refuses first, with its
    # own code, before it resolves the range.
    if start and end and max(start, end) < 2**63 and end - start > HISTORY_MAX_RANGE_S * 10**9:
        detail = "start_ts_ns is more than 31 days before end_ts_ns"
        raise PolyesterValidationError(
            f"{label} {detail}; ask for at most 31 days per call",
            code=TIME_RANGE_TOO_LONG,
            violations=[
                OrderFieldViolation(
                    field_path="start_ts_ns", rule_id="TIME_RANGE_TOO_LONG", message=detail
                )
            ],
        )
    return start, end
