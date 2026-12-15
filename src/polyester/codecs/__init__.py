from polyester.codecs.public_id import (
    PUBLIC_ID_PREFIXES,
    format_public_id,
    is_public_id,
    parse_public_id,
)
from polyester.codecs.scalars import (
    MAX_PROTOCOL_SCALE,
    TRANSFER_REF_PREFIX,
    align_price_ticks,
    datetime_to_timestamp_dict,
    format_price_ticks,
    format_qty_scaled,
    format_transfer_ref,
    omit_none,
    parse_price_ticks,
    parse_qty_scaled,
    parse_required_uint64_decimal,
    parse_transfer_ref,
    timestamp_dict_to_datetime,
    validate_protocol_scale,
)

__all__ = [
    "MAX_PROTOCOL_SCALE",
    "PUBLIC_ID_PREFIXES",
    "TRANSFER_REF_PREFIX",
    "align_price_ticks",
    "datetime_to_timestamp_dict",
    "format_price_ticks",
    "format_public_id",
    "format_qty_scaled",
    "format_transfer_ref",
    "is_public_id",
    "omit_none",
    "parse_price_ticks",
    "parse_public_id",
    "parse_qty_scaled",
    "parse_required_uint64_decimal",
    "parse_transfer_ref",
    "timestamp_dict_to_datetime",
    "validate_protocol_scale",
]


def __getattr__(name: str):
    if name == "normalize_create_order_request":
        from polyester.codecs.orders import normalize_create_order_request

        return normalize_create_order_request
    raise AttributeError(f"module {__name__!r} has no attribute {name!r}")
