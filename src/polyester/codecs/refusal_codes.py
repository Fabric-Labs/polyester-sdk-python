"""The contract's codes for a mistake, for the same refusal made locally.

A field the SDK refuses before sending carries the ``orders.v1.ErrorCode`` the
contract names for that mistake (``PolyesterValidationError.code``).
"""

from __future__ import annotations

from collections.abc import Iterator
from contextlib import contextmanager

from polyester.errors import (
    PolyesterCatalogHydrationError,
    PolyesterValidationError,
    _is_handler_check,
)
from polyester.models.trading import OrderFieldViolation

BAD_PRICE = "ERROR_CODE_BAD_PRICE"
BAD_QTY = "ERROR_CODE_BAD_QTY"
BATCH_TOO_LARGE = "ERROR_CODE_BATCH_TOO_LARGE"
CANCEL_ALL_AFTER_TIMEOUT_INVALID = "ERROR_CODE_CANCEL_ALL_AFTER_TIMEOUT_INVALID"
CANCEL_SCOPE_TOO_LARGE = "ERROR_CODE_CANCEL_SCOPE_TOO_LARGE"
INVALID_ARGUMENT = "ERROR_CODE_INVALID_ARGUMENT"
INVALID_MODIFY_BEHAVIOR = "ERROR_CODE_INVALID_MODIFY_BEHAVIOR"
INVALID_SIDE = "ERROR_CODE_INVALID_SIDE"
CLIENT_LIST_ID_INVALID = "ERROR_CODE_CLIENT_LIST_ID_INVALID"
CLIENT_TRIGGER_ID_INVALID = "ERROR_CODE_CLIENT_TRIGGER_ID_INVALID"
FEE_ASSET_NOT_ALLOWED = "ERROR_CODE_FEE_ASSET_NOT_ALLOWED"
INVALID_CLIENT_ORDER_ID = "ERROR_CODE_INVALID_CLIENT_ORDER_ID"
LADDER_LEVELS_INVALID = "ERROR_CODE_LADDER_LEVELS_INVALID"
MAX_SLIPPAGE_INVALID = "ERROR_CODE_MAX_SLIPPAGE_INVALID"
POV_DURATION_INVALID = "ERROR_CODE_POV_DURATION_INVALID"
POV_LIMIT_PRICE_REQUIRED = "ERROR_CODE_POV_LIMIT_PRICE_REQUIRED"
POV_RATE_INVALID = "ERROR_CODE_POV_RATE_INVALID"
SLIPPAGE_BPS_INVALID = "ERROR_CODE_SLIPPAGE_BPS_INVALID"
SLIPPAGE_TICKS_INVALID = "ERROR_CODE_SLIPPAGE_TICKS_INVALID"
TRAILING_DISTANCE_INVALID = "ERROR_CODE_TRAILING_DISTANCE_INVALID"
TRIGGER_PATCH_EMPTY = "ERROR_CODE_TRIGGER_PATCH_EMPTY"
TRIGGER_ACTIVATION_PRICE_INVALID = "ERROR_CODE_TRIGGER_ACTIVATION_PRICE_INVALID"
TRIGGER_PRICE_INVALID = "ERROR_CODE_TRIGGER_PRICE_INVALID"
TRIGGER_QTY_INVALID = "ERROR_CODE_TRIGGER_QTY_INVALID"
TWAP_DURATION_INVALID = "ERROR_CODE_TWAP_DURATION_INVALID"
TWAP_INTERVAL_INVALID = "ERROR_CODE_TWAP_INTERVAL_INVALID"
VALIDATION_ERROR = "ERROR_CODE_VALIDATION_ERROR"


def validation_refusal(message: str, path: str, rule: str) -> PolyesterValidationError:
    """The refusal of a mistake only the contract's request validation names:
    ``ERROR_CODE_VALIDATION_ERROR``, as the server answers it, and one
    violation, ``path``'s ``rule``. ``path`` is the field's path in the
    request, ``""`` for a rule on the request itself."""
    violation = OrderFieldViolation(field_path=path, rule_id=rule, message=message)
    return PolyesterValidationError(message, code=VALIDATION_ERROR, violations=[violation])


@contextmanager
def validation_order(held: PolyesterValidationError | None) -> Iterator[None]:
    """Run the block, which checks the request in the server's order, with
    ``held``: a refusal found first that the server makes before the block's
    handler checks (a refused ``request_id`` found before the catalogs were
    awaited, or the sub-account, which the handler authorises after request
    validation and before its own checks). A refusal of the block's request
    validation is raised as it is; a handler check (see
    :func:`~polyester.errors._is_handler_check`) or a refusal with no code,
    such as a market a catalog not yet loaded cannot check, gives way to
    ``held``. A block with no refusal raises ``held``. With no ``held``, the
    block runs as it is.
    """
    if held is None:
        yield
        return
    try:
        yield
    except PolyesterValidationError as exc:
        if exc.code is None or _is_handler_check(exc):
            raise held from None
        raise
    raise held


@contextmanager
def held_before(held: PolyesterValidationError | None) -> Iterator[None]:
    """With ``held``, a refused sub-account, the block's market lookup gives
    way to it when it fails: the catalogs did not load, or do not list the
    market, or give no scale for it. The server's handler looks the market up
    after it authorises the sub-account. The block's result stands when it
    refuses nothing."""
    if held is None:
        yield
        return
    try:
        yield
    except (PolyesterValidationError, PolyesterCatalogHydrationError):
        raise held from None


@contextmanager
def refusal_code(code: str | None) -> Iterator[None]:
    """A refusal raised in the block without a code of its own carries ``code``.

    A refusal that already names a code, such as ``PRICE_TICK_SIZE`` for a price
    off the tick grid, keeps it. ``None`` leaves refusals as they are.
    """
    try:
        yield
    except PolyesterValidationError as exc:
        if code is not None and exc.code is None:
            exc.code = code
        raise
