from polyester.codecs.scalars import (
    MAX_PROTOCOL_SCALE,
    TRANSFER_REF_PREFIX,
    align_price_ticks,
    datetime_to_timestamp_dict,
    format_id,
    format_price_ticks,
    format_qty_scaled,
    format_transfer_ref,
    id_to_int,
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
    "TRANSFER_REF_PREFIX",
    "align_price_ticks",
    "datetime_to_timestamp_dict",
    "format_id",
    "format_price_ticks",
    "format_qty_scaled",
    "format_transfer_ref",
    "id_to_int",
    "omit_none",
    "parse_price_ticks",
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
