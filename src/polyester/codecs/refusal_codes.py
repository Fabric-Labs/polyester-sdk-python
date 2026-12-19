"""The contract's codes for a mistake, for the same refusal made locally.

A field the SDK refuses before sending carries the code the contract names for
that mistake (``PolyesterValidationError.code``): an ``orders.v1.ErrorCode``,
or a withdraw or internal transfer ``ErrorCode``.
"""

from __future__ import annotations

from collections.abc import Callable, Iterator
from contextlib import contextmanager
from typing import Any, TypeVar

from polyester.codecs.schema_text import schema_violation
from polyester.errors import (
    PolyesterValidationError,
    _is_handler_check,
    _is_not_positive,
    _mark_handler_check,
    _mark_not_positive,
)
from polyester.models.trading import OrderFieldViolation

R = TypeVar("R")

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

# Withdraw (chain.withdraw.v1) and internal transfer (transfer.v1) codes.
INVALID_REQUEST = "ERROR_CODE_INVALID_REQUEST"
INVALID_AMOUNT = "ERROR_CODE_INVALID_AMOUNT"
INVALID_DESTINATION = "ERROR_CODE_INVALID_DESTINATION"
INVALID_DESTINATION_ADDRESS = "ERROR_CODE_INVALID_DESTINATION_ADDRESS"
INVALID_DESTINATION_CHAIN = "ERROR_CODE_INVALID_DESTINATION_CHAIN"
INVALID_SUBACCOUNT_ID = "ERROR_CODE_INVALID_SUBACCOUNT_ID"


def validation_refusal(
    message: str, path: str, rule: str, *, request: Any | None
) -> PolyesterValidationError:
    """The refusal of a mistake only the contract's request validation names:
    ``ERROR_CODE_VALIDATION_ERROR``, as the server answers it, and one
    violation, ``path``'s ``rule`` in ``request`` (a generated message class),
    with the rule's text as the server writes it (see
    :func:`~polyester.codecs.schema_text.schema_violation`). ``path`` is the
    field's path in the request, ``""`` for a rule on the request itself.
    ``message``, the SDK's own sentence, is the exception's. With ``request``
    ``None`` the rule is a handler's own (a batch create's ``format`` or
    ``min_items``), not the contract's: its violation keeps ``message``."""
    violation = (
        OrderFieldViolation(field_path=path, rule_id=rule, message=message)
        if request is None
        else schema_violation(request, path, rule)
    )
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
    way to it when it refuses the market: the catalogs do not list it, or give
    no scale for it. The server's handler looks the market up after it
    authorises the sub-account. A catalog load that failed is raised as it
    is, as the Go and Rust SDKs raise it before any refusal of the request.
    The block's result stands when it refuses nothing."""
    if held is None:
        yield
        return
    try:
        yield
    except PolyesterValidationError:
        raise held from None


@contextmanager
def schema_before_market(check: Callable[[], object]) -> Iterator[None]:
    """When the block's market lookup refuses the market (the catalogs do not
    list it, or give no scale for it), ``check`` builds the request with a
    stand-in pair. Its refusal of a mistake the server's
    request validation makes, which needs no pair, is raised instead: the
    server validates the request before it authorises the sub-account and
    looks the market up. A refusal with no code, which may come from the
    stand-in itself, and a handler check (see
    :func:`~polyester.errors._is_handler_check`) give way to the block's
    refusal, as does a request ``check`` builds with no refusal. The block's
    result stands when it refuses nothing, and a catalog load that failed is
    raised as it is, as the Go and Rust SDKs raise it before any refusal of
    the request."""
    try:
        yield
    except PolyesterValidationError as market:
        try:
            check()
        except PolyesterValidationError as exc:
            if exc.code is not None and not _is_handler_check(exc):
                raise exc from None
        raise market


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


def service_schema_refusal(
    message: str, path: str, rule: str, *, request: Any
) -> PolyesterValidationError:
    """The refusal of a mistake a withdraw or internal transfer request's
    schema names: ``ERROR_CODE_INVALID_REQUEST``, as those services answer
    their request validation's refusals, and one violation, ``path``'s
    ``rule`` in ``request``, with the rule's text as the server writes it (see
    :func:`~polyester.codecs.schema_text.schema_violation`). ``path`` is
    ``""`` for a rule on the request itself. ``message``, the SDK's own
    sentence, is the exception's."""
    violation = schema_violation(request, path, rule)
    return PolyesterValidationError(message, code=INVALID_REQUEST, violations=[violation])


NUL_TEXT = "must not contain NUL (U+0000)"


def nul_refusal(value: object, path: str) -> PolyesterValidationError | None:
    """The refusal of a request string that holds NUL (U+0000), or ``None``.

    The API refuses NUL in every string a request carries, after the field's
    own schema rules and before its handler, with ``ERROR_CODE_INVALID_REQUEST``
    and the message ``<path>: must not contain NUL (U+0000)``. Such a string
    could never be stored, so the request could never succeed. List it after
    the request's :func:`first_schema` refusals and before its
    :func:`first_handler` ones."""
    if isinstance(value, str) and "\0" in value:
        return PolyesterValidationError(f"{path}: {NUL_TEXT}", code=INVALID_REQUEST)
    return None


def handler_refusal(
    refusal: PolyesterValidationError | str, code: str | None
) -> PolyesterValidationError:
    """``refusal`` (or a refusal with that message) as one the service's
    handler makes, after its request validation, with ``code``: it names no
    field. ``code`` ``None`` keeps a refusal the service answers with no code
    of its own, such as a sub-account ID of 0, which the wire cannot carry."""
    if isinstance(refusal, str):
        refusal = PolyesterValidationError(refusal)
    if code is not None:
        refusal.code = code
    return _mark_handler_check(refusal)


def attempt(
    fn: Callable[..., R], *args: object, **kwargs: object
) -> tuple[R | None, PolyesterValidationError | None]:
    """``fn``'s result and no refusal, or ``None`` and the refusal it raised,
    held so a request's refusals can be ranked (see :func:`first_refusal`)."""
    try:
        return fn(*args, **kwargs), None
    except PolyesterValidationError as exc:
        return None, exc


def _unsendable(refusal: PolyesterValidationError | None) -> bool:
    return refusal is not None and refusal.code is None and not _is_handler_check(refusal)


def _schema(refusal: PolyesterValidationError | None) -> bool:
    return refusal is not None and refusal.code is not None and not _is_handler_check(refusal)


def _handler(refusal: PolyesterValidationError | None) -> bool:
    return refusal is not None and _is_handler_check(refusal)


def first_unsendable(*refusals: PolyesterValidationError | None) -> PolyesterValidationError | None:
    """The first of ``refusals`` the request cannot carry at all: one with no
    code that is not a handler check (an unknown label, a malformed number,
    a value of the wrong type). The server never sees such a mistake, so it
    comes before any the server would answer."""
    return next((r for r in refusals if _unsendable(r)), None)


def first_schema(*refusals: PolyesterValidationError | None) -> PolyesterValidationError | None:
    """The first of ``refusals`` the request's schema refuses: coded, and not
    a handler check. List them in the schema's order: message rules, oneofs,
    then fields in field order."""
    return next((r for r in refusals if _schema(r)), None)


def first_handler(*refusals: PolyesterValidationError | None) -> PolyesterValidationError | None:
    """The first of ``refusals`` the service's handler makes (see
    :func:`handler_refusal`), listed in the handler's order."""
    return next((r for r in refusals if _handler(r)), None)


def first_refusal(*refusals: PolyesterValidationError | None) -> PolyesterValidationError | None:
    """The first of ``refusals`` that is one: pass
    ``first_unsendable(...)``, ``first_schema(...)`` and
    ``first_handler(...)`` in that order for the mistake the server meets
    first."""
    return next((r for r in refusals if r is not None), None)


def raise_first(*refusals: PolyesterValidationError | None) -> None:
    """Raise :func:`first_refusal` of ``refusals``, if any."""
    refusal = first_refusal(*refusals)
    if refusal is not None:
        raise refusal


def item_message(item: str, message: str) -> str:
    """``message`` about the batch item ``item`` (``"legs[0]"``), or about a
    single request when ``item`` is ``""``."""
    return f"{item}: {message}" if item else message


def item_path(item: str, field: str) -> str:
    """``field`` of the batch item ``item``, or of a single request when
    ``item`` is ``""``."""
    return f"{item}.{field}" if item else field


def at_item(item: str, refusal: PolyesterValidationError | None) -> PolyesterValidationError | None:
    """``refusal``, of the batch item ``item``, with the item named in its
    message when it names no field (one that does names the item in its path).
    Its code and handler mark are kept. ``""`` returns ``refusal`` as it is."""
    if not item or refusal is None or refusal.violations:
        return refusal
    named = type(refusal)(item_message(item, str(refusal)), code=refusal.code)
    if _is_handler_check(refusal):
        _mark_handler_check(named)
    if _is_not_positive(refusal):
        _mark_not_positive(named)
    return named


def uncoded(refusal: PolyesterValidationError) -> PolyesterValidationError:
    """``refusal`` with no code and no violation, for a value the call only
    uses locally (the legs of a batch read, which make only the fingerprint it
    sends): the server never answers it."""
    return PolyesterValidationError(str(refusal))
