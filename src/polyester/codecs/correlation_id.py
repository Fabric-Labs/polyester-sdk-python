from __future__ import annotations

import uuid
from typing import Any

from polyester.codecs.pure_bridge import call, pure
from polyester.codecs.refusal_codes import INVALID_CLIENT_ORDER_ID, validation_refusal
from polyester.errors import PolyesterValidationError
from polyester.gen.orders.v1 import orders_pb2

CLIENT_ID_MAX_LEN: int = pure._CLIENT_ID_MAX_LEN
REQUEST_ID_MAX_LEN: int = pure._REQUEST_ID_MAX_LEN
# The API names the orders a trigger places "trg:<n>:<child_seq>" and refuses
# the prefix in the client order ID of a new order.
TRIGGER_CHILD_PREFIX = "trg:"
# The API names the orders the exchange places to liquidate an account
# "liq:..." and refuses the prefix in the client order ID of a new order and
# in a modify's new client order ID.
LIQUIDATION_PREFIX = "liq:"


def check_correlation_id(value: str, field: str, max_len: int) -> str:
    """Check ``value`` as given, untrimmed: 1 to ``max_len`` ASCII letters,
    digits, ``.``, ``_``, ``:``, ``/`` or ``-``, the client order ID rule."""
    return call(pure._check_correlation_id, value, field, max_len)


def optional_client_id(value: str | None, field: str = "client_order_id") -> str | None:
    return call(pure._optional_client_id, value, field)


def refuse_trigger_child_prefix(value: str | None, field: str) -> str | None:
    """``value`` unchanged, unless it starts with ``trg:`` or ``liq:``
    (case-sensitive).

    Applies only where a new order is created: the order intent of a create
    or a preview. A modify's or batch replace's new client order ID is sent
    as given, since an order a trigger placed may keep its own ``trg:`` name
    and only the API knows whether it is that order's own; a lookup by client
    order ID takes a trigger's child by its ``trg:`` name. A modify's new
    client order ID is still refused for ``liq:``
    (:func:`refuse_liquidation_prefix`). The refusal carries
    ``ERROR_CODE_INVALID_CLIENT_ORDER_ID``, the code the API answers.
    """
    if value is not None and value.startswith(TRIGGER_CHILD_PREFIX):
        raise PolyesterValidationError(
            f"{field} must not start with '{TRIGGER_CHILD_PREFIX}': the API reserves it for "
            "the orders a trigger places",
            code=INVALID_CLIENT_ORDER_ID,
        )
    return refuse_liquidation_prefix(value, field)


def refuse_liquidation_prefix(value: str | None, field: str) -> str | None:
    """``value`` unchanged, unless it starts with ``liq:`` (case-sensitive),
    the prefix of the orders the exchange places to liquidate an account. The
    refusal carries ``ERROR_CODE_INVALID_CLIENT_ORDER_ID``, the code the API
    answers."""
    if value is not None and value.startswith(LIQUIDATION_PREFIX):
        raise PolyesterValidationError(
            f"{field} must not start with '{LIQUIDATION_PREFIX}': the API reserves it for "
            "the orders the exchange places to liquidate an account",
            code=INVALID_CLIENT_ORDER_ID,
        )
    return value


def new_order_client_id(value: str | None, field: str = "client_order_id") -> str | None:
    """A client order ID that names a new order: :func:`optional_client_id`'s
    rule, and no ``trg:`` or ``liq:`` prefix (:func:`refuse_trigger_child_prefix`)."""
    return refuse_trigger_child_prefix(optional_client_id(value, field), field)


def required_client_id(value: str, field: str) -> str:
    return call(pure._required_client_id, value, field)


def exact_request_id(
    value: object, prefix: str, *, request: Any = None, rule: str | None = None
) -> str:
    """A request's idempotency key: ``value`` exactly as given, or, when it
    is ``None``, a generated ``<prefix>-<12 hex digits>``.

    One that is not 1 to 64 of ``[A-Za-z0-9._:/-]`` raises
    :class:`PolyesterValidationError`, an empty, blank or padded one
    included: never trimmed, so a read by the value given finds the request,
    and never replaced, so a retry cannot become a new request. A string
    refused carries ``ERROR_CODE_VALIDATION_ERROR`` and a ``request_id``
    violation: ``rule`` (a batch create's handler answers ``format``), or by
    default the rule ``request``'s validation answers, ``string.min_len``,
    ``string.max_len`` or ``string.pattern``, with its text as the server
    writes it. ``request`` defaults to a modify's, whose ``request_id`` rules
    every orders and triggers request shares. A value that is not a string
    carries none.
    """
    try:
        checked: str | None = call(pure._request_id, value)
    except PolyesterValidationError as exc:
        if not isinstance(value, str):
            raise
        if rule is not None:
            # A handler's own rule: its violation keeps the SDK's sentence.
            raise validation_refusal(str(exc), "request_id", rule, request=None) from None
        rule = (
            "string.min_len"
            if not value
            else "string.max_len"
            if len(value) > REQUEST_ID_MAX_LEN
            else "string.pattern"
        )
        raise validation_refusal(
            str(exc), "request_id", rule, request=request or orders_pb2.ModifyOrderRequest
        ) from None
    return f"{prefix}-{uuid.uuid4().hex[:12]}" if checked is None else checked


def request_id_refusal(
    value: object, *, request: Any = None, rule: str | None = None
) -> PolyesterValidationError | None:
    """:func:`exact_request_id`'s ``ERROR_CODE_VALIDATION_ERROR`` refusal of
    ``value``, returned to be raised in its place among the request's other
    refusals, or ``None``. A value that is not a string is refused here, with
    no code."""
    try:
        exact_request_id(value, "", request=request, rule=rule)
    except PolyesterValidationError as exc:
        if exc.code is None:
            raise
        return exc
    return None
