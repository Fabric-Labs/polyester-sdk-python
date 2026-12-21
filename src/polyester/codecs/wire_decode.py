from __future__ import annotations

import math
import re
from collections.abc import Sequence
from typing import TYPE_CHECKING, Any, TypeVar

import msgspec
from google.protobuf.message import Message

from polyester.codecs.decode.common import require_id
from polyester.codecs.decode.lifecycle import (
    FLOW_ENUM_LABELS,
    flow_detail_from_proto,
    flow_summary_from_proto,
)
from polyester.codecs.public_id import render_id
from polyester.errors import PolyesterResponseContractError
from polyester.gen.chain.lifecycle.v1 import lifecycle_read_pb2
from polyester.gen.ledger.v1 import catalog_pb2
from polyester.models.market import (
    Candle,
    CandlesResult,
    MarketOverviewEntry,
    MarketOverviewList,
    MarketTrade,
)
from polyester.models.trading import (
    ApiKeysList,
    ApiKeySummary,
    AssetBalance,
    BalanceHistory,
    BalanceHistorySeries,
    BalancesList,
    BatchCancelOrdersResult,
    BatchCreateOrdersResult,
    BatchReplaceOrdersResult,
    BatchReplaceStatusResult,
    BucketTransferResult,
    CancelAllAfterResult,
    CancelAllOrdersResult,
    DepositAddress,
    DepositAddressesList,
    EquityHistory,
    EquityHistorySeries,
    GetOrderResult,
    InternalTransferResult,
    LedgerTransfer,
    LifecycleFlowsList,
    LifecycleFlowSummary,
    ModifyOrderResult,
    Order,
    OrderMutationResult,
    OrdersList,
    ResolvedAccount,
    ResolvedAccountsList,
    TransferDestination,
    TransferDestinationsList,
    TransferSide,
    TransfersList,
    Trigger,
    TriggerEvent,
    TriggerEventsList,
    TriggerMutationResult,
    TriggersList,
    UserTrade,
    UserTradesList,
    WithdrawIntentResult,
)

if TYPE_CHECKING:
    from polyester.catalogs import CatalogManager
    from polyester.codecs.decode.orders import OrderMarket, OrderScales, PairSymbols

_M = TypeVar("_M", bound=Message)


def _field(data: dict[str, Any], *keys: str, default: Any = None) -> Any:
    for key in keys:
        if key in data:
            return data[key]
    return default


def _contract_message(data: Any, message: _M, context: str) -> _M:
    """Parse protobuf JSON (camelCase or snake_case names; unknown fields are
    ignored) into ``message``, so the protobuf decoder reads it exactly as it
    reads the binary response. A dict that is not a valid ``context`` raises
    ``PolyesterResponseContractError``."""
    from google.protobuf.json_format import ParseDict, ParseError

    if not isinstance(data, dict):
        raise PolyesterResponseContractError(context, "response is not a JSON object")
    try:
        ParseDict(data, message, ignore_unknown_fields=True)
    except ParseError as exc:
        raise PolyesterResponseContractError(context, f"response is not valid: {exc}") from exc
    return message


_WIRE_ENUM_PREFIXES = (
    "SIDE_",
    "ORDER_TYPE_",
    "ORDER_STATUS_",
    "TIF_",
    "FLOW_STEP_",
    "FLOW_KIND_",
    "KIND_",
    "TIME_IN_FORCE_",
)


def _enum_name(value: Any) -> str:
    if value is None:
        return ""
    if isinstance(value, str):
        name = value.strip()
        if not name:
            return ""
        for prefix in _WIRE_ENUM_PREFIXES:
            if name.startswith(prefix):
                return name[len(prefix) :].lower()
        # Already-normalized snake labels stay as-is; other SCREAMING names lower.
        if name == name.lower():
            return name
        return name.lower()
    return str(value)


def _account_id_str(value: Any) -> str:
    """An account ID as JSON carries it, as its public ID: a number, or REST's
    ``acc_`` and base58 (a bare base58 ID gains its prefix); "" for none."""
    if value is None or isinstance(value, bool):
        return ""
    if isinstance(value, int):
        return render_id("account", value) if 0 <= value < 2**64 else str(value)
    return render_id("account", str(value))


def _require_json_id(operation: str, field: str, value: str) -> None:
    """``require_id`` for an ID read from JSON, where a uint64 ID's absent
    value can also arrive as ``"0"``."""
    require_id(operation, field, "" if value.strip() in ("", "0") else value)


def decode_order(
    data: dict[str, Any],
    *,
    quantity_scale: int | None = None,
    quote_quantity_scale: int | None = None,
    symbol: str | None = None,
) -> Order:
    """Decode an ``orders.v1.Order`` in its protobuf JSON form, exactly as
    ``order_from_proto`` decodes the binary message."""
    from polyester.codecs.decode.orders import order_from_proto
    from polyester.gen.orders.v1 import orders_read_pb2

    return order_from_proto(
        _contract_message(data, orders_read_pb2.Order(), "Order"),
        quantity_scale=quantity_scale,
        quote_quantity_scale=quote_quantity_scale,
        symbol=symbol,
    )


def decode_orders_list(
    data: dict[str, Any],
    *,
    scales: OrderScales | None = None,
    symbols: PairSymbols | None = None,
) -> OrdersList:
    """Decode an open-orders or order-history page in its protobuf JSON form,
    exactly as ``orders_list_from_proto`` decodes the binary response."""
    from polyester.codecs.decode.orders import orders_list_from_proto
    from polyester.gen.orders.v1 import orders_read_pb2

    message = _contract_message(data, orders_read_pb2.GetOpenOrdersResponse(), "ListOrders")
    return orders_list_from_proto(message, scales=scales, symbols=symbols)


def decode_order_mutation(
    data: dict[str, Any], *, market: OrderMarket | None
) -> OrderMutationResult:
    """Decode a create or cancel answer in its protobuf JSON form, exactly as
    ``order_mutation_from_proto`` decodes the binary response. A cancel answer
    carries ``status``, or ``dryRunResult`` for a dry run, whose unspecified
    status the JSON leaves out; a create answer carries neither, and needs
    ``market``, the market the order was sent to."""
    from polyester.codecs.decode.orders import order_mutation_from_proto
    from polyester.gen.orders.v1 import orders_pb2

    message: orders_pb2.CreateOrderResponse | orders_pb2.CancelOrderResponse
    if isinstance(data, dict) and not {"status", "dryRunResult", "dry_run_result"}.isdisjoint(data):
        message = _contract_message(data, orders_pb2.CancelOrderResponse(), "CancelOrder")
    else:
        message = _contract_message(data, orders_pb2.CreateOrderResponse(), "CreateOrder")
    return order_mutation_from_proto(message, market=market)


def decode_get_order(
    data: dict[str, Any],
    *,
    scales: OrderScales | None = None,
    symbols: PairSymbols | None = None,
) -> GetOrderResult:
    """Decode an order read in its protobuf JSON form, exactly as
    ``get_order_from_proto`` decodes the binary response."""
    from polyester.codecs.decode.orders import get_order_from_proto
    from polyester.gen.orders.v1 import orders_read_pb2

    message = _contract_message(data, orders_read_pb2.GetOrderResponse(), "GetOrder")
    return get_order_from_proto(message, scales=scales, symbols=symbols)


def decode_user_trade(
    data: dict[str, Any], *, quantity_scale: int | None = None, symbol: str | None = None
) -> UserTrade:
    """Decode an ``orders.v1.UserTrade`` in its protobuf JSON form, exactly as
    ``user_trade_from_proto`` decodes the binary message."""
    from polyester.codecs.decode.orders import user_trade_from_proto
    from polyester.gen.orders.v1 import orders_read_pb2

    message = _contract_message(data, orders_read_pb2.UserTrade(), "UserTrade")
    return user_trade_from_proto(message, quantity_scale=quantity_scale, symbol=symbol)


def decode_user_trades_list(
    data: dict[str, Any],
    *,
    scales: OrderScales | None = None,
    symbols: PairSymbols | None = None,
) -> UserTradesList:
    """Decode a user trades page in its protobuf JSON form, exactly as
    ``user_trades_list_from_proto`` decodes the binary response."""
    from polyester.codecs.decode.orders import user_trades_list_from_proto
    from polyester.gen.orders.v1 import orders_read_pb2

    message = _contract_message(data, orders_read_pb2.GetUserTradesResponse(), "GetUserTrades")
    return user_trades_list_from_proto(message, scales=scales, symbols=symbols)


def decode_market_trade(
    data: dict[str, Any], *, quantity_scale: int, symbol: str | None = None
) -> MarketTrade:
    """Decode a ``marketdata.v1.MarketTrade`` in its protobuf JSON form,
    exactly as ``market_trade_from_proto`` decodes the binary message; its
    price and quantity are bound to ``symbol``, the pair's name, when given."""
    from polyester.codecs.decode.market_data import market_trade_from_proto
    from polyester.gen.marketdata.v1 import marketdata_pb2

    message = _contract_message(data, marketdata_pb2.MarketTrade(), "MarketTrade")
    return market_trade_from_proto(message, quantity_scale=quantity_scale, symbol=symbol)


def decode_candle(
    data: dict[str, Any], *, volume_scale: int, price_scale: int | None = None
) -> Candle:
    """Decode a ``marketdata.v1.CandlePoint`` in its protobuf JSON form,
    exactly as ``candle_point_from_proto`` decodes the binary message."""
    from polyester.codecs.decode.market_data import candle_point_from_proto
    from polyester.gen.marketdata.v1 import marketdata_pb2

    message = _contract_message(data, marketdata_pb2.CandlePoint(), "CandlePoint")
    return candle_point_from_proto(message, volume_scale=volume_scale, price_scale=price_scale)


def _json_names(descriptor: Any) -> set[str]:
    """Every key protobuf JSON can name a field of ``descriptor`` by."""
    return {key for field in descriptor.fields for key in (field.name, field.json_name)}


def decode_candles_list(
    data: dict[str, Any],
    *,
    volume_scale: int,
    reference_price_scale: int | None = None,
    include_incomplete: bool = False,
    page_token: str = "",
) -> CandlesResult:
    """Decode a candles page in its protobuf JSON form, row-oriented
    (``GetCandlesResponse``) or columnar (``GetCandlesColumnsResponse``),
    exactly as ``candles_from_proto`` or ``candles_columns_from_proto``
    decodes the binary response. A page with a field only the columnar
    response has is columnar; ``include_incomplete`` and ``page_token``, the
    request the page answers, are read as the columnar decoder reads them.
    """
    from polyester.codecs.decode.market_data import (
        candles_columns_from_proto,
        candles_from_proto,
    )
    from polyester.gen.marketdata.v1 import marketdata_pb2

    columnar_keys = _json_names(marketdata_pb2.GetCandlesColumnsResponse.DESCRIPTOR) - _json_names(
        marketdata_pb2.GetCandlesResponse.DESCRIPTOR
    )
    if isinstance(data, dict) and not columnar_keys.isdisjoint(data):
        columns = _contract_message(
            data, marketdata_pb2.GetCandlesColumnsResponse(), "GetCandlesColumns"
        )
        return candles_columns_from_proto(
            columns,
            volume_scale=volume_scale,
            reference_price_scale=reference_price_scale,
            include_incomplete=include_incomplete,
            page_token=page_token,
        )
    rows = _contract_message(data, marketdata_pb2.GetCandlesResponse(), "GetCandles")
    return candles_from_proto(
        rows, volume_scale=volume_scale, reference_price_scale=reference_price_scale
    )


def decode_market_overview_entry(
    data: dict[str, Any], catalogs: CatalogManager | None = None
) -> MarketOverviewEntry:
    """Decode a ``marketoverview.v1.MarketOverview`` in its protobuf JSON
    form, exactly as ``market_overview_entry_from_proto`` decodes the binary
    message; ``catalogs`` name the pair and scale its base quantities."""
    from polyester.codecs.decode.market_overview import market_overview_entry_from_proto
    from polyester.gen.marketoverview.v1 import marketoverview_pb2

    message = _contract_message(data, marketoverview_pb2.MarketOverview(), "MarketOverview")
    return market_overview_entry_from_proto(message, catalogs)


def decode_market_overview_list(
    data: dict[str, Any], catalogs: CatalogManager | None = None
) -> MarketOverviewList:
    """Decode a market overview page in its protobuf JSON form, exactly as
    ``market_overview_list_from_proto`` decodes the binary response."""
    from polyester.codecs.decode.market_overview import market_overview_list_from_proto
    from polyester.gen.marketoverview.v1 import marketoverview_pb2

    message = _contract_message(
        data, marketoverview_pb2.ListMarketOverviewResponse(), "ListMarketOverview"
    )
    return market_overview_list_from_proto(message, catalogs)


def _u128_str(data: dict[str, Any] | None) -> str:
    if not data:
        return "0"
    hi = int(_field(data, "hi", default=0) or 0)
    lo = int(_field(data, "lo", default=0) or 0)
    return str((hi << 64) + lo)


def decode_asset_balance(data: dict[str, Any]) -> AssetBalance:
    """Decode a ``ledger.read.v1.AssetBalance`` in its protobuf JSON form,
    exactly as ``asset_balance_from_proto`` decodes the binary message."""
    from polyester.codecs.decode.balances import asset_balance_from_proto
    from polyester.gen.ledger.read.v1 import ledger_read_pb2

    message = _contract_message(data, ledger_read_pb2.AssetBalance(), "AssetBalance")
    return asset_balance_from_proto(message)


def decode_balances_list(data: dict[str, Any]) -> BalancesList:
    """Decode a balances read in its protobuf JSON form, exactly as
    ``balances_list_from_proto`` decodes the binary response."""
    from polyester.codecs.decode.balances import balances_list_from_proto
    from polyester.gen.ledger.read.v1 import ledger_read_pb2

    message = _contract_message(data, ledger_read_pb2.GetBalancesResponse(), "GetBalances")
    return balances_list_from_proto(message)


_FLOW_SUMMARY = lifecycle_read_pb2.FlowSummaryView.DESCRIPTOR
_FLOW_DETAIL = lifecycle_read_pb2.FlowDetailView.DESCRIPTOR
_F = TypeVar("_F", bound=LifecycleFlowSummary)
# Names earlier answers used for a contract field; the contract name wins.
_LEGACY_FLOW_KEYS = {
    "intentId": "flow_id",
    "intent_id": "flow_id",
    "latestStep": "current_step",
    "latest_step": "current_step",
    "reasonCode": "lifecycle_reason",
    "reason_code": "lifecycle_reason",
}
# The model attribute of each flow view enum field whose name differs.
_FLOW_ENUM_ATTRS = {"current_step": "latest_step"}
# An enum number as text, and the "unknown_<...>_<n>" label a binary decoder
# returns for a number this SDK does not name; both at most int32.
_ENUM_NUMBER = re.compile(r"-?[0-9]+")
_UNKNOWN_LABEL = re.compile(r"unknown_[a-z_]+?_(-?[0-9]{1,10})")
# Text shaped like such a label, whatever its number: never a newer name's label.
_UNKNOWN_LABEL_SHAPE = re.compile(r"unknown_[a-z0-9_]*_-?[0-9]+")
_INT32_MIN, _INT32_MAX = -(2**31), 2**31 - 1
_ENUM_VALUE_NAME = re.compile(r"^[A-Z][A-Z0-9_]*$")

# A path into the summary (field names, and list indexes) to the label of an
# enum value newer than this SDK, which the JSON names but cannot number.
_NewerLabels = dict[tuple[str | int, ...], str]


def _flow_enum_json(
    field: Any, value: Any, path: tuple[str | int, ...], newer: _NewerLabels
) -> Any:
    """A flow enum value as the contract parser takes it: its name or int32
    number as sent, or the number of the ``LifecycleFlowSummary`` label (such
    as ``"withdraw"``, ``"-1"`` or ``"unknown_reason_-1"``) or prefixed name it
    is. A name newer than this SDK parses as 0 and records its label (see
    ``_newer_enum_label``), and that label reads back as itself; any other
    text is refused."""
    if value is None:
        return None
    if not isinstance(value, str):
        return _enum_number_json(field, value)
    text = value.strip()
    enum_type = field.enum_type
    if text in enum_type.values_by_name:
        return text
    if not text:
        return 0
    if _ENUM_NUMBER.fullmatch(text):
        # Any length: digits past int32 are refused, never read as a name.
        # At most 10 significant digits are converted.
        digits = text.lstrip("-").lstrip("0")
        if len(digits) <= 10:
            number = int(digits or "0") * (-1 if text.startswith("-") else 1)
            if _INT32_MIN <= number <= _INT32_MAX:
                return number
        raise _not_an_enum_value(field, value)
    label_of = FLOW_ENUM_LABELS.get(enum_type.full_name)
    if label_of is None:
        # An enum without a summary label (the Zipper reason code): read by
        # its name only, as the contract parser reads it.
        return value
    unknown = _UNKNOWN_LABEL.fullmatch(text)
    if unknown:
        number = int(unknown.group(1))
        if _INT32_MIN <= number <= _INT32_MAX and label_of(number) == text:
            return number
        raise _not_an_enum_value(field, value)
    prefix = _enum_prefix(enum_type)
    labels = {_enum_name(text), text.lower(), text.removeprefix(prefix).lower()}
    for candidate in enum_type.values:
        if label_of(candidate.number) in labels:
            return candidate.number
    if _ENUM_VALUE_NAME.match(text):
        label = _newer_enum_label(enum_type, text)
        if label is None:
            raise _not_an_enum_value(field, value)
        newer[path] = label
        return 0
    # The label of a newer name, read back: the name it was made from, with
    # or without the enum's prefix, labels to exactly this text.
    if any(
        _newer_enum_label(enum_type, name) == text for name in (prefix + text.upper(), text.upper())
    ):
        newer[path] = text
        return 0
    raise _not_an_enum_value(field, value)


def _enum_prefix(enum_type: Any) -> str:
    """The prefix an enum's value names share, from its zero value's name
    (``FLOW_STEP_`` of ``FLOW_STEP_UNSPECIFIED``)."""
    return enum_type.values_by_number[0].name.removesuffix("UNSPECIFIED")


def _newer_enum_label(enum_type: Any, name: str) -> str | None:
    """The label of ``name``, a value name of ``enum_type`` newer than this
    SDK: the name without the enum's prefix, lowercased, or the whole name
    lowercased where that would read back as no label or as a number or a
    fallback label (``unknown_<...>_<n>``). None for text that is not such a
    name."""
    if not _ENUM_VALUE_NAME.match(name) or name in enum_type.values_by_name:
        return None
    for label in (name.removeprefix(_enum_prefix(enum_type)).lower(), name.lower()):
        if (
            label
            and not _ENUM_NUMBER.fullmatch(label)
            and not _UNKNOWN_LABEL_SHAPE.fullmatch(label)
        ):
            return label
    return None


def _enum_number_json(field: Any, value: Any) -> int:
    """A non-text enum value as an int32. The contract parser would read
    ``true`` as 1 and ``2.9`` as 2, so a boolean, a fractional or non-finite
    number, a number out of range or any other type is refused."""
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        raise _not_an_enum_value(field, value)
    if isinstance(value, float):
        if not math.isfinite(value) or not value.is_integer():
            raise _not_an_enum_value(field, value)
        value = int(value)
    if not _INT32_MIN <= value <= _INT32_MAX:
        raise _not_an_enum_value(field, value)
    return value


def _not_an_enum_value(field: Any, value: Any) -> PolyesterResponseContractError:
    return PolyesterResponseContractError(
        "FlowSummaryView",
        f"{field.name} is not a {field.enum_type.name}: {_value_preview(value)}",
    )


def _value_preview(value: Any) -> str:
    """A short description of a refused value that never converts a large
    one: its type, and a bounded preview of text or of a small number."""
    kind = type(value).__name__
    if isinstance(value, str):
        return f"{kind} {value[:32]!r}" + ("..." if len(value) > 32 else "")
    if isinstance(value, bool | float):
        return f"{kind} {value!r}"
    if isinstance(value, int):
        if value.bit_length() <= 64:
            return f"{kind} {value}"
        return f"{kind} of {value.bit_length()} bits"
    return kind


def _flow_json_enums(
    descriptor: Any, data: dict[str, Any], path: tuple[str | int, ...], newer: _NewerLabels
) -> dict[str, Any]:
    """``data`` (a message of ``descriptor`` in protobuf JSON) by field name,
    with every labelled flow enum read back, nested messages included. Keys
    that are not fields of the message are dropped, as the parser ignores
    them."""
    fields = {key: f for f in descriptor.fields for key in (f.name, f.json_name)}
    out: dict[str, Any] = {}
    for key, value in data.items():
        field = fields.get(key)
        if field is None:
            continue
        if field.name in out:
            # Two spellings (field name and JSON name) of one field: refused,
            # never one of them chosen.
            raise PolyesterResponseContractError(
                "FlowSummaryView",
                f"{field.name} is sent twice, as {field.name} and {field.json_name}",
            )
        here = (*path, field.name)
        if field.enum_type is not None:
            value = _flow_enum_json(field, value, here, newer)
        elif field.message_type is not None and isinstance(value, dict):
            value = _flow_json_enums(field.message_type, value, here, newer)
        elif field.message_type is not None and isinstance(value, list):
            value = [
                _flow_json_enums(field.message_type, item, (*here, index), newer)
                if isinstance(item, dict)
                else item
                for index, item in enumerate(value)
            ]
        out[field.name] = value
    return out


def _with_newer_labels(flow: _F, newer: _NewerLabels) -> _F:
    """``flow`` with the labels of enum values newer than this SDK, each at its
    path in the view (a detail's ``summary`` is the flow itself)."""
    for path, label in newer.items():
        flow = _with_label(flow, path[1:] if path[:1] == ("summary",) else path, label)
    return flow


def _with_label(node: Any, path: tuple[str | int, ...], label: str) -> Any:
    """``node`` (a model, or a list of them) with ``label`` at ``path``."""
    head, rest = path[0], path[1:]
    if isinstance(head, int):
        items = list(node)
        items[head] = _with_label(items[head], rest, label) if rest else label
        return items
    name = _FLOW_ENUM_ATTRS.get(head, head)
    value = _with_label(getattr(node, name), rest, label) if rest else label
    return msgspec.structs.replace(node, **{name: value})


def _flow_summary_contract(payload: dict[str, Any]) -> dict[str, Any]:
    """A flow summary's JSON with its earlier names (``intentId``,
    ``latestStep``, ``reasonCode``) as the contract's, and without the server
    provenance the SDK does not model, which is never refused."""
    contract = dict(payload)
    for key, name in _LEGACY_FLOW_KEYS.items():
        field = _FLOW_SUMMARY.fields_by_name[name]
        if key in payload and name not in payload and field.json_name not in payload:
            contract[name] = contract.pop(key)
    for key in ("latest_lifecycle_source", "latestLifecycleSource"):
        contract.pop(key, None)
    return contract


def _decode_flow_summary(payload: dict[str, Any]) -> LifecycleFlowSummary:
    newer: _NewerLabels = {}
    view = _contract_message(
        _flow_json_enums(_FLOW_SUMMARY, _flow_summary_contract(payload), (), newer),
        lifecycle_read_pb2.FlowSummaryView(),
        "FlowSummaryView",
    )
    return _with_newer_labels(flow_summary_from_proto(view), newer)


def decode_lifecycle_flow(data: dict[str, Any]) -> LifecycleFlowSummary:
    """Decode a flow in its protobuf JSON form exactly as the binary decoders
    do: a detail view (``FlowDetailView``, with its ``summary``) as
    ``flow_detail_from_proto`` decodes it, into a
    :class:`~polyester.models.LifecycleFlowDetail` with its observed steps,
    and a summary (a list item) as ``flow_summary_from_proto`` decodes it.
    Earlier names (``intentId``, ``latestStep``, ``reasonCode``) and every
    label this SDK returns (``"withdraw"``, ``"validation"``) are read too.
    An enum name newer than this SDK reads as the name without its prefix,
    lowercased, and that label reads back as itself. A value that breaks the
    contract raises ``PolyesterResponseContractError``."""
    summary = _field(data, "summary")
    if not isinstance(summary, dict):
        return _decode_flow_summary(data)
    detail = {**data, "summary": _flow_summary_contract(summary)}
    newer: _NewerLabels = {}
    view = _contract_message(
        _flow_json_enums(_FLOW_DETAIL, detail, (), newer),
        lifecycle_read_pb2.FlowDetailView(),
        "FlowDetailView",
    )
    return _with_newer_labels(flow_detail_from_proto(view), newer)


def _list_row_summary(item: dict[str, Any]) -> dict[str, Any]:
    summary = _field(item, "summary")
    return summary if isinstance(summary, dict) else item


def decode_lifecycle_flows_list(data: dict[str, Any]) -> LifecycleFlowsList:
    # A list carries summaries: a row in a detail view's shape reads as its
    # summary.
    flows = [
        _decode_flow_summary(_list_row_summary(item))
        for item in _field(data, "flows", default=[]) or []
        if isinstance(item, dict)
    ]
    for flow in flows:
        _require_json_id("ListFlows", "flow_id", flow.intent_id)
    return LifecycleFlowsList(
        flows=flows,
        next_page_token=str(_field(data, "nextPageToken", "next_page_token", default="") or ""),
    )


def decode_modify_order_result(data: dict[str, Any]) -> ModifyOrderResult:
    """Decode a modify answer in its protobuf JSON form, exactly as
    ``modify_order_from_proto`` decodes the binary response."""
    from polyester.codecs.decode.orders import modify_order_from_proto
    from polyester.gen.orders.v1 import orders_pb2

    message = _contract_message(data, orders_pb2.ModifyOrderResponse(), "ModifyOrder")
    return modify_order_from_proto(message)


def decode_cancel_all_orders_result(data: dict[str, Any]) -> CancelAllOrdersResult:
    """Decode a cancel-all answer in its protobuf JSON form, exactly as
    ``cancel_all_from_proto`` decodes the binary response."""
    from polyester.codecs.decode.orders import cancel_all_from_proto
    from polyester.gen.orders.v1 import orders_pb2

    message = _contract_message(data, orders_pb2.CancelAllOrdersResponse(), "CancelAllOrders")
    return cancel_all_from_proto(message)


def decode_cancel_all_after_result(data: dict[str, Any]) -> CancelAllAfterResult:
    """Decode a cancel-all-after answer in its protobuf JSON form, exactly as
    ``cancel_all_after_from_proto`` decodes the binary response."""
    from polyester.codecs.decode.orders import cancel_all_after_from_proto
    from polyester.gen.orders.v1 import orders_pb2

    message = _contract_message(data, orders_pb2.CancelAllAfterResponse(), "CancelAllAfter")
    return cancel_all_after_from_proto(message)


def decode_batch_create_result(
    data: dict[str, Any], *, markets: Sequence[OrderMarket]
) -> BatchCreateOrdersResult:
    """Decode a batch create answer in its protobuf JSON form, exactly as
    ``batch_create_from_proto`` decodes the binary response. ``markets`` are
    the requested items' markets, in request order."""
    from polyester.codecs.decode.orders import batch_create_from_proto
    from polyester.gen.orders.v1 import orders_pb2

    message = _contract_message(data, orders_pb2.BatchCreateOrdersResponse(), "BatchCreateOrders")
    return batch_create_from_proto(message, markets=markets)


def decode_batch_cancel_result(data: dict[str, Any]) -> BatchCancelOrdersResult:
    """Decode a batch cancel answer in its protobuf JSON form, exactly as
    ``batch_cancel_from_proto`` decodes the binary response."""
    from polyester.codecs.decode.orders import batch_cancel_from_proto
    from polyester.gen.orders.v1 import orders_pb2

    message = _contract_message(data, orders_pb2.BatchCancelOrdersResponse(), "BatchCancelOrders")
    return batch_cancel_from_proto(message)


def decode_trigger(
    data: dict[str, Any], *, quantity_scale: int | None = None, symbol: str = ""
) -> Trigger:
    """Decode a ``triggers.v1.Trigger`` in its protobuf JSON form, exactly as
    ``trigger_from_proto`` decodes the binary message: its side, type, order
    type and prices from its configuration (``stopLoss``, ``takeProfit``,
    ``trailingStop``, ``twap``, ``ladder``, ``pov``), and its times from
    ``createdAt``, ``updatedAt``, ``armedAt`` and ``completedAt``."""
    from polyester.codecs.decode.triggers import trigger_from_proto
    from polyester.gen.triggers.v1 import triggers_pb2

    message = _contract_message(data, triggers_pb2.Trigger(), "Trigger")
    return trigger_from_proto(message, quantity_scale=quantity_scale, symbol=symbol)


def decode_triggers_list(
    data: dict[str, Any],
    *,
    scales: OrderScales | None = None,
    symbols: PairSymbols | None = None,
) -> TriggersList:
    """Decode a triggers page in its protobuf JSON form, exactly as
    ``triggers_list_from_proto`` decodes the binary response."""
    from polyester.codecs.decode.triggers import triggers_list_from_proto
    from polyester.gen.triggers.v1 import triggers_pb2

    message = _contract_message(data, triggers_pb2.ListTriggersResponse(), "ListTriggers")
    return triggers_list_from_proto(message, scales=scales, symbols=symbols)


def decode_trigger_mutation(data: dict[str, Any]) -> TriggerMutationResult:
    """Decode a trigger write answer in its protobuf JSON form, exactly as
    ``trigger_mutation_from_proto`` decodes the binary response. A cancel,
    modify, pause or resume answer carries ``status``, ``ts``, ``tsNs`` or,
    for a dry run, ``dryRunResult`` (the four share one shape); a create
    answer carries none of them."""
    from polyester.codecs.decode.triggers import trigger_mutation_from_proto
    from polyester.gen.triggers.v1 import triggers_pb2

    message: triggers_pb2.CreateTriggerResponse | triggers_pb2.CancelTriggerResponse
    keys = {"status", "ts", "tsNs", "ts_ns", "dryRunResult", "dry_run_result"}
    if isinstance(data, dict) and not keys.isdisjoint(data):
        message = _contract_message(data, triggers_pb2.CancelTriggerResponse(), "CancelTrigger")
    else:
        message = _contract_message(data, triggers_pb2.CreateTriggerResponse(), "CreateTrigger")
    return trigger_mutation_from_proto(message)


def _transfer_account_id(value: Any) -> str:
    """A transfer side's account as the binary row's public ID (``acc_`` and
    base58). A JSON number is the account number. Text is the REST view's
    ``acc_<base58>``, kept as it is; a bare base58 ID gains its prefix, and
    an all-digit string such as ``"23"`` is base58 too, never read as a
    number."""
    return _account_id_str(value)


def _decode_transfer_side(data: Any) -> TransferSide | None:
    if not isinstance(data, dict):
        return None
    kind = str(_field(data, "kind", default="") or "").lower()
    if kind in ("unspecified", "transfer_side_kind_unspecified"):
        kind = ""
    account_id = _transfer_account_id(_field(data, "accountId", "account_id"))
    address = str(_field(data, "address", default="") or "")
    raw_chain = _field(data, "chainId", "chain_id")
    chain_id = int(raw_chain) if raw_chain not in (None, "") else None
    if not kind and not account_id and not address and chain_id is None:
        return None
    return TransferSide(kind=kind, account_id=account_id, address=address, chain_id=chain_id)


def _transfer_code(value: Any) -> int:
    """A ``ledger.v1.TransferCode`` number from its number or its name.

    JSON carries the uppercase enum name (``SYSTEM_ADJUSTMENT``), its
    lowercase label (``system_adjustment``) or the number. A name this SDK's
    contract does not define reads 0 (unspecified).
    """
    if value is None or isinstance(value, bool):
        return 0
    if isinstance(value, int):
        return value
    text = str(value).strip().removeprefix("xfer_code:")
    if not text:
        return 0
    if text.isdigit():
        return int(text)
    if text.lower() in _REST_TRANSFER_CODES:
        return _REST_TRANSFER_CODES[text.lower()]
    try:
        return int(catalog_pb2.TransferCode.Value(text.upper()))
    except ValueError:
        return 0


_LEDGER_DECIMAL = re.compile(r"([0-9]+)(?:\.([0-9]{1,18}))?")

# Transfer codes the REST view names from the ledger catalog that
# ledger.v1.TransferCode does not.
_REST_TRANSFER_CODES = {
    "referral_share": 1043,
    "settlement_refusal_fence": 1071,
    "settlement_owner_fence": 1076,
    "internal_batch_fence": 1079,
}


def _ledger_e18(value: Any) -> str | None:
    """An exact amount at the 18-decimal ledger scale, as the binary row's
    U128 reads: from a REST decimal in whole units (``"0.5"``) or a U128
    object. None when absent."""
    if value is None or value == "":
        return None
    if isinstance(value, dict):
        return _u128_str(value)
    # Split, never through a Decimal context, which would round past its
    # precision (28 digits by default).
    match = _LEDGER_DECIMAL.fullmatch(str(value))
    if match is None:
        raise PolyesterResponseContractError(
            "ListTransfers", f"amount {value!r} is not a ledger amount of at most 18 decimals"
        )
    whole, fraction = match.group(1), match.group(2) or ""
    return str(int(whole) * 10**18 + int(fraction.ljust(18, "0")))


def _transfer_id(value: Any) -> str:
    """The transfer ID as the SDK shows it (``xfr_`` and base58), from the
    REST view's ``xfr_<base58>`` or the decimal the binary row carries."""
    return render_id("transfer", str(value or ""))


def _account_code(value: Any) -> int:
    """A ``ledger.v1.AccountCode`` number from its number, its REST name
    (``funding``) or the REST view's ``acct_code:<number>``."""
    if value is None or isinstance(value, bool):
        return 0
    if isinstance(value, int):
        return value
    text = str(value).strip().removeprefix("acct_code:")
    if text.isdigit():
        return int(text)
    try:
        return int(catalog_pb2.AccountCode.Value(text.upper()))
    except ValueError:
        return 0


def decode_ledger_transfer(data: dict[str, Any]) -> LedgerTransfer:
    """Decode a transfer row as ``GET /v1/transfers`` answers it, exactly as
    ``ledger_transfer_from_proto`` decodes the binary row. The REST view
    names the asset by symbol (``asset``), which carries no asset ID, so
    ``asset_id`` is read only from ``assetId``. Earlier names (``txId``,
    ``accountCode``, a U128 ``amount``) are read too. A row without its
    ``transferId`` (``"0"`` and ``"xfr_1"`` included) is refused, as the
    binary row is."""
    link_id = _field(data, "linkId", "link_id")
    transfer_id = _transfer_id(_field(data, "transferId", "transfer_id", default=""))
    require_id("TransferRow", "transfer_id", transfer_id)
    return LedgerTransfer(
        asset_id=int(_field(data, "assetId", "asset_id", default=0) or 0),
        amount=_ledger_e18(_field(data, "amount", "amountE18", "amount_e18")) or "0",
        transfer_type=_transfer_code(_field(data, "transferCode", "transfer_code", "type")),
        account_code=_account_code(_field(data, "account", "accountCode", "account_code")),
        timestamp=int(_field(data, "timestamp", "tsUs", "ts_us", default=0) or 0),
        pending=bool(_field(data, "pending", default=False)),
        tx_id=str(_field(data, "flowId", "flow_id", "txId", "tx_id", default="") or ""),
        is_debit=bool(_field(data, "isDebit", "is_debit", default=False)),
        source=_decode_transfer_side(_field(data, "source")),
        destination=_decode_transfer_side(_field(data, "destination")),
        transfer_id=transfer_id,
        balance_after=_ledger_e18(
            _field(data, "balanceAfter", "balanceAfterE18", "balance_after_e18")
        ),
        link_id=str(link_id) if link_id not in (None, "", 0, "0") else "",
        ts_ns=int(_field(data, "tsNs", "ts_ns", default=0) or 0),
    )


def decode_transfers_list(data: dict[str, Any]) -> TransfersList:
    transfers = [
        decode_ledger_transfer(item)
        for item in _field(data, "transfers", default=[]) or []
        if isinstance(item, dict)
    ]
    return TransfersList(
        transfers=transfers,
        next_page_token=str(_field(data, "nextPageToken", "next_page_token", default="") or ""),
    )


def decode_internal_transfer_result(data: dict[str, Any]) -> InternalTransferResult:
    """Decode an internal transfer answer in its protobuf JSON form, exactly
    as ``internal_transfer_from_proto`` decodes the binary response."""
    from polyester.codecs.decode.internal_transfers import internal_transfer_from_proto
    from polyester.gen.transfer.v1 import internal_transfer_pb2

    message = _contract_message(
        data, internal_transfer_pb2.CreateInternalTransferResponse(), "CreateInternalTransfer"
    )
    return internal_transfer_from_proto(message)


def decode_deposit_address(
    data: dict[str, Any], operation: str = "ListDepositAddresses"
) -> DepositAddress:
    """Decode a ``chain.deposit.v1.DepositAddress`` in its protobuf JSON form,
    exactly as ``deposit_address_from_proto`` decodes the binary message."""
    from polyester.codecs.decode.deposit import deposit_address_from_proto
    from polyester.gen.chain.deposit.v1 import deposit_pb2

    message = _contract_message(data, deposit_pb2.DepositAddress(), operation)
    return deposit_address_from_proto(message, operation)


def decode_deposit_addresses_list(data: dict[str, Any]) -> DepositAddressesList:
    """Decode a deposit address list in its protobuf JSON form, exactly as
    ``deposit_addresses_list_from_proto`` decodes the binary response."""
    from polyester.codecs.decode.deposit import deposit_addresses_list_from_proto
    from polyester.gen.chain.deposit.v1 import deposit_pb2

    message = _contract_message(
        data, deposit_pb2.ListDepositAddressesResponse(), "ListDepositAddresses"
    )
    return deposit_addresses_list_from_proto(message)


def decode_trigger_event(
    data: dict[str, Any], *, symbols: PairSymbols | None = None
) -> TriggerEvent:
    """Decode a ``triggers.v1.TriggerEvent`` in its protobuf JSON form,
    exactly as ``trigger_event_from_proto`` decodes the binary message."""
    from polyester.codecs.decode.triggers import trigger_event_from_proto
    from polyester.gen.triggers.v1 import triggers_pb2

    message = _contract_message(data, triggers_pb2.TriggerEvent(), "TriggerEvent")
    return trigger_event_from_proto(message, symbols=symbols)


def decode_trigger_events_list(
    data: dict[str, Any], *, symbols: PairSymbols | None = None
) -> TriggerEventsList:
    """Decode a trigger events page in its protobuf JSON form, exactly as
    ``trigger_events_list_from_proto`` decodes the binary response."""
    from polyester.codecs.decode.triggers import trigger_events_list_from_proto
    from polyester.gen.triggers.v1 import triggers_pb2

    message = _contract_message(data, triggers_pb2.ListTriggerEventsResponse(), "ListTriggerEvents")
    return trigger_events_list_from_proto(message, symbols=symbols)


def decode_balance_history_series(data: dict[str, Any]) -> BalanceHistorySeries:
    """Decode a ``ledger.read.v1.BalanceSeries`` in its protobuf JSON form,
    exactly as ``balance_history_series_from_proto`` decodes the binary
    message."""
    from polyester.codecs.decode.balances import balance_history_series_from_proto
    from polyester.gen.ledger.read.v1 import ledger_read_pb2

    message = _contract_message(data, ledger_read_pb2.BalanceSeries(), "BalanceSeries")
    return balance_history_series_from_proto(message)


def decode_balance_history(data: dict[str, Any]) -> BalanceHistory:
    """Decode a balance history in its protobuf JSON form, exactly as
    ``balance_history_from_proto`` decodes the binary response."""
    from polyester.codecs.decode.balances import balance_history_from_proto
    from polyester.gen.ledger.read.v1 import ledger_read_pb2

    message = _contract_message(
        data, ledger_read_pb2.GetBalanceHistoryResponse(), "GetBalanceHistory"
    )
    return balance_history_from_proto(message)


def decode_equity_history_series(data: dict[str, Any]) -> EquityHistorySeries:
    """Decode a ``ledger.read.v1.EquitySeries`` in its protobuf JSON form,
    exactly as ``equity_history_series_from_proto`` decodes the binary
    message."""
    from polyester.codecs.decode.balances import equity_history_series_from_proto
    from polyester.gen.ledger.read.v1 import ledger_read_pb2

    message = _contract_message(data, ledger_read_pb2.EquitySeries(), "EquitySeries")
    return equity_history_series_from_proto(message)


def decode_equity_history(data: dict[str, Any]) -> EquityHistory:
    """Decode an equity history in its protobuf JSON form, exactly as
    ``equity_history_from_proto`` decodes the binary response."""
    from polyester.codecs.decode.balances import equity_history_from_proto
    from polyester.gen.ledger.read.v1 import ledger_read_pb2

    message = _contract_message(
        data, ledger_read_pb2.GetEquityHistorySeriesResponse(), "GetEquityHistorySeries"
    )
    return equity_history_from_proto(message)


def decode_bucket_transfer_result(data: dict[str, Any]) -> BucketTransferResult:
    return BucketTransferResult(
        transfer_id=str(_field(data, "transferId", "transfer_id", default="") or ""),
        timestamp_ns=str(_field(data, "timestamp", default="") or ""),
    )


def decode_market_trade_bytes(
    payload: bytes, *, quantity_scale: int, symbol: str | None = None
) -> MarketTrade:
    from polyester.codecs.decode.market_data import market_trade_from_proto
    from polyester.gen.marketdata.v1.marketdata_pb2 import MarketTrade as MarketTradePb

    message = MarketTradePb()
    message.ParseFromString(payload)
    return market_trade_from_proto(message, quantity_scale=quantity_scale, symbol=symbol)


def decode_api_key(data: dict[str, Any]) -> ApiKeySummary:
    """Decode an ``auth.v1.ApiKey`` in its protobuf JSON form.

    It reads exactly as the binary decoder does: the dict is parsed into the
    generated message (camelCase or snake_case names; unknown fields are
    ignored) and decoded by ``api_key_from_proto``.
    """
    from google.protobuf.json_format import ParseDict, ParseError

    from polyester.codecs.decode.api_keys import api_key_from_proto
    from polyester.gen.auth.v1 import api_keys_pb2

    message = api_keys_pb2.ApiKey()
    try:
        ParseDict(data, message, ignore_unknown_fields=True)
    except ParseError as exc:
        raise PolyesterResponseContractError("ApiKey", f"API key is not valid: {exc}") from exc
    return api_key_from_proto(message)


def decode_api_keys_list(data: dict[str, Any]) -> ApiKeysList:
    """Decode an API key list in its protobuf JSON form, exactly as
    ``api_keys_list_from_proto`` decodes the binary response."""
    from polyester.codecs.decode.api_keys import api_keys_list_from_proto
    from polyester.gen.auth.v1 import api_keys_pb2

    message = _contract_message(data, api_keys_pb2.ListApiKeysResponse(), "ListApiKeys")
    return api_keys_list_from_proto(message)


def decode_resolved_account(data: dict[str, Any]) -> ResolvedAccount:
    """Decode an ``auth.v1.ResolvedAccount`` in its protobuf JSON form,
    exactly as ``resolved_account_from_proto`` decodes the binary message."""
    from polyester.codecs.decode.resolve import resolved_account_from_proto
    from polyester.gen.auth.v1 import resolve_pb2

    message = _contract_message(data, resolve_pb2.ResolvedAccount(), "ResolvedAccount")
    return resolved_account_from_proto(message)


def decode_resolved_accounts(data: dict[str, Any]) -> ResolvedAccountsList:
    """Decode an account resolution in its protobuf JSON form, exactly as
    ``resolved_accounts_from_proto`` decodes the binary response."""
    from polyester.codecs.decode.resolve import resolved_accounts_from_proto
    from polyester.gen.auth.v1 import resolve_pb2

    message = _contract_message(data, resolve_pb2.ResolveAccountResponse(), "ResolveAccount")
    return resolved_accounts_from_proto(message)


def decode_transfer_destination(data: dict[str, Any]) -> TransferDestination:
    return TransferDestination(
        account_id=_account_id_str(_field(data, "accountId", "account_id")),
        subaccount_id=_account_id_str(_field(data, "subaccountId", "subaccount_id")),
        label=str(_field(data, "label", default="") or ""),
        smart_account_address=str(
            _field(data, "smartAccountAddress", "smart_account_address", default="") or ""
        ),
    )


def decode_transfer_destinations(data: dict[str, Any]) -> TransferDestinationsList:
    destinations = [
        decode_transfer_destination(item)
        for item in _field(data, "destinations", default=[]) or []
        if isinstance(item, dict)
    ]
    return TransferDestinationsList(destinations=destinations)


def decode_batch_replace_result(data: dict[str, Any]) -> BatchReplaceOrdersResult:
    """Decode a batch replace answer in its protobuf JSON form, exactly as
    ``batch_replace_from_proto`` decodes the binary response."""
    from polyester.codecs.decode.orders import batch_replace_from_proto
    from polyester.gen.orders.v1 import orders_pb2

    message = _contract_message(data, orders_pb2.BatchReplaceOrdersResponse(), "BatchReplaceOrders")
    return batch_replace_from_proto(message)


def decode_batch_replace_status(data: dict[str, Any]) -> BatchReplaceStatusResult:
    """Decode a batch replace status read in its protobuf JSON form, exactly as
    ``batch_replace_status_from_proto`` decodes the binary response."""
    from polyester.codecs.decode.orders import batch_replace_status_from_proto
    from polyester.gen.orders.v1 import orders_read_pb2

    message = _contract_message(
        data, orders_read_pb2.GetBatchReplaceStatusResponse(), "GetBatchReplaceStatus"
    )
    return batch_replace_status_from_proto(message)


def decode_withdraw_intent(data: dict[str, Any]) -> WithdrawIntentResult:
    """Decode a withdrawal answer in its protobuf JSON form, exactly as
    ``withdraw_intent_from_proto`` decodes the binary response."""
    from polyester.codecs.decode.withdraw import withdraw_intent_from_proto
    from polyester.gen.chain.withdraw.v1 import withdraw_pb2

    message = _contract_message(
        data, withdraw_pb2.CreateTradingWithdrawResponse(), "CreateTradingWithdraw"
    )
    return withdraw_intent_from_proto(message)
