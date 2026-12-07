from __future__ import annotations

import uuid

from polyester.codecs.pure_bridge import call, pure
from polyester.codecs.refusal_codes import INVALID_CLIENT_ORDER_ID
from polyester.errors import PolyesterValidationError

CLIENT_ID_MAX_LEN: int = pure._CLIENT_ID_MAX_LEN
REQUEST_ID_MAX_LEN: int = pure._REQUEST_ID_MAX_LEN
# The API names the orders a trigger places "trg:<n>:<child_seq>" and refuses
# the prefix in the client order ID of a new order.
TRIGGER_CHILD_PREFIX = "trg:"


def check_correlation_id(value: str, field: str, max_len: int) -> str:
    """Check ``value`` as given, untrimmed: 1 to ``max_len`` ASCII letters,
    digits, ``.``, ``_``, ``:``, ``/`` or ``-``, the client order ID rule."""
    return call(pure._check_correlation_id, value, field, max_len)


def optional_client_id(value: str | None, field: str = "client_order_id") -> str | None:
    return call(pure._optional_client_id, value, field)


def refuse_trigger_child_prefix(value: str | None, field: str) -> str | None:
    """``value`` unchanged, unless it starts with ``trg:`` (case-sensitive).

    Applies only where a new order is created: the order intent of a create,
    a preview or a batch create. A modify's or batch replace's new client
    order ID is sent as given, since an order a trigger placed may keep its
    own ``trg:`` name and only the API knows whether it is that order's own;
    a lookup by client order ID takes a trigger's child by its ``trg:`` name.
    The refusal carries ``ERROR_CODE_INVALID_CLIENT_ORDER_ID``, the code the
    API answers.
    """
    if value is not None and value.startswith(TRIGGER_CHILD_PREFIX):
        raise PolyesterValidationError(
            f"{field} must not start with '{TRIGGER_CHILD_PREFIX}': the API reserves it for "
            "the orders a trigger places",
            code=INVALID_CLIENT_ORDER_ID,
        )
    return value


def new_order_client_id(value: str | None, field: str = "client_order_id") -> str | None:
    """A client order ID that names a new order: :func:`optional_client_id`'s
    rule, and no ``trg:`` prefix (:func:`refuse_trigger_child_prefix`)."""
    return refuse_trigger_child_prefix(optional_client_id(value, field), field)


def required_client_id(value: str, field: str) -> str:
    return call(pure._required_client_id, value, field)


def exact_request_id(value: object, prefix: str) -> str:
    """A request's idempotency key: ``value`` exactly as given, or, when it
    is ``None``, a generated ``<prefix>-<12 hex digits>``.

    One that is not 1 to 64 of ``[A-Za-z0-9._:/-]`` raises
    :class:`PolyesterValidationError`, an empty, blank or padded one
    included: never trimmed, so a read by the value given finds the request,
    and never replaced, so a retry cannot become a new request.
    """
    checked: str | None = call(pure._request_id, value)
    return f"{prefix}-{uuid.uuid4().hex[:12]}" if checked is None else checked
