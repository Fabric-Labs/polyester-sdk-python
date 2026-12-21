"""``polyester.codecs.schema_text`` writes the server's text for a rule from
the contract's own ``buf.validate`` rules, as protovalidate v1.3.0 writes it.

The text each local refusal pins (``test_schema_violation_text``) is the
text the contract's rule gives, and a rule the contract does not carry is
refused rather than guessed.
"""

from __future__ import annotations

from typing import Any

import pytest

from polyester.codecs.pure_bridge import pure as pure_rules
from polyester.codecs.schema_text import schema_message, schema_violation
from polyester.gen.chain.withdraw.v1 import withdraw_pb2
from polyester.gen.ledger.read.v1 import ledger_read_pb2
from polyester.gen.orders.v1 import orders_pb2
from polyester.gen.transfer.v1 import internal_transfer_pb2
from polyester.gen.triggers.v1 import triggers_pb2
from polyester.models.trading import OrderFieldViolation
from tests.unit.test_schema_violation_text import PURE_ROWS, ROWS

# The request each row's violation belongs to.
_ROW_REQUESTS: dict[str, Any] = {
    "modify": orders_pb2.ModifyOrderRequest,
    "batch_cancel": orders_pb2.BatchCancelOrdersRequest,
    "batch_cancel_item": orders_pb2.BatchCancelItem,
    "batch_replace": orders_pb2.BatchReplaceOrdersRequest,
    "cancel_all_after": orders_pb2.CancelAllAfterRequest,
    "cancel_all": orders_pb2.CancelAllOrdersRequest,
    "cancel": orders_pb2.CancelOrderRequest,
    "triggers batch_cancel": triggers_pb2.BatchCancelTriggersRequest,
    "triggers cancel_all": triggers_pb2.CancelAllTriggersRequest,
    "triggers modify": triggers_pb2.ModifyTriggerRequest,
    "triggers cancel": triggers_pb2.CancelTriggerRequest,
    "triggers create_oco": triggers_pb2.CreateOcoRequest,
    "triggers create": triggers_pb2.CreateTriggerRequest,
}


def _request(name: str) -> Any:
    # The longest prefix names the request: "cancel_all_after" before "cancel".
    for prefix in sorted(_ROW_REQUESTS, key=len, reverse=True):
        if name.startswith(prefix + " "):
            return _ROW_REQUESTS[prefix]
    raise LookupError(name)


# The server reports cancel_all_after's message rule on timeout_sec.
_RULE_PATHS = {"cancel_all_after.timeout_range": ""}


@pytest.mark.parametrize(
    "name", [f"sdk: {name}" for name in ROWS] + [f"pure: {name}" for name in PURE_ROWS]
)
def test_each_pinned_text_is_the_contracts(name: str) -> None:
    source, _, row = name.partition(": ")
    _, _, (path, rule, text) = (ROWS if source == "sdk" else PURE_ROWS)[row]
    assert schema_message(_request(row), _RULE_PATHS.get(rule, path), rule) == text


@pytest.mark.parametrize(
    ("request_type", "path", "rule", "text"),
    [
        # A range with both bounds: one rule ID for both.
        (
            triggers_pb2.ModifyTriggerRequest,
            "trailing_distance_bps",
            "int32.gte_lte",
            "must be greater than or equal to 1 and less than or equal to 10000",
        ),
        (orders_pb2.CancelAllOrdersRequest, "symbol_ids[3]", "uint32.gt", "must be greater than 0"),
        # bytes count bytes, and a field's own required rule.
        (
            withdraw_pb2.CreateTradingWithdrawRequest,
            "payload_signature",
            "bytes.min_len",
            "must be at least 1 bytes",
        ),
        (withdraw_pb2.CreateTradingWithdrawRequest, "payload", "required", "value is required"),
        (
            withdraw_pb2.CreateTradingWithdrawRequest,
            "payload.action",
            "enum.defined_only",
            "value must be one of the defined enum values",
        ),
        (
            withdraw_pb2.CreateTradingWithdrawRequest,
            "payload.deadline_ts_sec",
            "uint64.gt",
            "must be greater than 0",
        ),
        # A oneof the contract requires, and a custom rule's own message.
        (
            internal_transfer_pb2.CreateInternalTransferRequest,
            "destination",
            "required",
            "exactly one field is required in oneof",
        ),
        (
            internal_transfer_pb2.BatchCreateInternalTransfersRequest,
            "legs[2].destination",
            "required",
            "exactly one field is required in oneof",
        ),
        (
            internal_transfer_pb2.GetInternalTransferBatchRequest,
            "",
            "batch.expected_request_hash_requires_key",
            "expected_request_hash requires an idempotency_key",
        ),
        (
            internal_transfer_pb2.GetInternalTransferBatchRequest,
            "expected_request_hash",
            "batch.fingerprint_size",
            "expected_request_hash must be exactly 32 bytes",
        ),
        (
            internal_transfer_pb2.GetInternalTransferBatchRequest,
            "request_id",
            "string.pattern",
            "does not match regex pattern `^[1-9][0-9]*$`",
        ),
        (
            ledger_read_pb2.ListTransfersRequest,
            "",
            "list_transfers.timestamp_range_valid",
            "ts_max_us must be >= ts_min_us when both are set",
        ),
    ],
)
def test_the_text_is_read_from_the_contracts_rule(
    request_type: Any, path: str, rule: str, text: str
) -> None:
    assert schema_violation(request_type, path, rule) == OrderFieldViolation(
        field_path=path, rule_id=rule, message=text
    )


def test_a_message_oneof_names_its_fields_for_either_mistake() -> None:
    request = internal_transfer_pb2.GetInternalTransferBatchRequest
    assert (
        schema_message(request, "", "message.oneof")
        == "one of request_id, idempotency_key must be set"
    )
    assert (
        schema_message(request, "", "message.oneof", oneof="several")
        == "only one of request_id, idempotency_key can be set"
    )


@pytest.mark.parametrize(
    ("path", "rule"),
    [
        # A rule the field does not carry.
        ("new_price_ticks", "int64.gte"),
        ("new_price_ticks", "string.max_len"),
        ("symbol_id", "required"),
        # One bound of a range is not the range's rule.
        ("", "no_such.rule"),
        # A field or path the request does not have.
        ("no_such_field", "required"),
        ("symbol_id.inner", "uint32.gt"),
        ("items[x]", "required"),
    ],
)
def test_a_rule_the_contract_does_not_carry_is_refused(path: str, rule: str) -> None:
    with pytest.raises(LookupError):
        schema_message(orders_pb2.ModifyOrderRequest, path, rule)


def test_one_bound_of_a_range_is_not_the_ranges_rule() -> None:
    with pytest.raises(LookupError):
        schema_message(triggers_pb2.ModifyTriggerRequest, "trailing_distance_bps", "int32.gte")


# Every field polyester.pure refuses for each rule in its _SCHEMA_TEXT table:
# the table's text must be each one's rule text, as the contract gives it.
_PURE_RULE_FIELDS: dict[str, list[tuple[Any, str]]] = {
    "fixed64.gt": [
        (triggers_pb2.ModifyTriggerRequest, "trigger_id"),
        (triggers_pb2.CancelTriggerRequest, "trigger_id"),
        (triggers_pb2.PauseTriggerRequest, "trigger_id"),
        (triggers_pb2.ResumeTriggerRequest, "trigger_id"),
        (triggers_pb2.BatchCancelTriggersRequest, "trigger_ids[0]"),
    ],
    "int64.gt": [
        (orders_pb2.ModifyOrderRequest, "new_price_ticks"),
        (orders_pb2.ModifyOrderRequest, "new_qty_scaled"),
        (orders_pb2.ModifyOrderRequest, "new_attached_risk.trailing_stop.limit_price_ticks"),
        (orders_pb2.BatchReplaceOrdersRequest, "items[0].new_price_ticks"),
        (orders_pb2.BatchReplaceOrdersRequest, "items[0].new_qty_scaled"),
        (triggers_pb2.ModifyTriggerRequest, "trigger_price_ticks"),
        (triggers_pb2.ModifyTriggerRequest, "trailing_distance_ticks"),
        (triggers_pb2.CreateOcoRequest, "oco.qty_scaled"),
        (triggers_pb2.CreateOcoRequest, "oco.stop_loss.trigger_price_ticks"),
        (triggers_pb2.CreateOcoRequest, "oco.take_profit.trigger_price_ticks"),
        (triggers_pb2.CreateOcoRequest, "oco.take_profit.child.limit_gtc.price_ticks"),
    ],
    "enum.defined_only": [
        (triggers_pb2.CreateTriggerRequest, "trigger.fee_asset"),
        (triggers_pb2.CreateTriggerRequest, "trigger.self_trade_prevention_mode"),
        (triggers_pb2.CreateTriggerRequest, "trigger.ladder.size_distribution"),
        *[
            (triggers_pb2.CreateTriggerRequest, f"trigger.{kind}.side")
            for kind in ("stop_loss", "take_profit", "trailing_stop", "twap", "ladder", "pov")
        ],
    ],
    "uint32.gt": [
        (orders_pb2.ModifyOrderRequest, "symbol_id"),
        (triggers_pb2.CreateTriggerRequest, "trigger.symbol_id"),
        (triggers_pb2.CreateOcoRequest, "oco.symbol_id"),
    ],
    "string.min_len": [
        (triggers_pb2.CreateOcoRequest, "oco.client_list_id"),
        (orders_pb2.ModifyOrderRequest, "client_order_id"),
        (orders_pb2.CancelOrderRequest, "client_order_id"),
        (orders_pb2.BatchReplaceOrdersRequest, "items[0].client_order_id"),
    ],
    "string.max_len": [
        (orders_pb2.ModifyOrderRequest, "client_order_id"),
        (orders_pb2.ModifyOrderRequest, "new_client_order_id"),
        (orders_pb2.CancelOrderRequest, "client_order_id"),
        (orders_pb2.BatchReplaceOrdersRequest, "items[0].client_order_id"),
        (orders_pb2.BatchReplaceOrdersRequest, "items[0].new_client_order_id"),
        (orders_pb2.BatchCancelItem, "client_order_id"),
    ],
    "string.pattern": [
        (triggers_pb2.CreateOcoRequest, "oco.client_list_id"),
        (orders_pb2.ModifyOrderRequest, "client_order_id"),
        (orders_pb2.ModifyOrderRequest, "new_client_order_id"),
        (orders_pb2.CancelOrderRequest, "client_order_id"),
        (orders_pb2.BatchReplaceOrdersRequest, "items[0].client_order_id"),
        (orders_pb2.BatchReplaceOrdersRequest, "items[0].new_client_order_id"),
    ],
    "int64.gte": [
        (triggers_pb2.ModifyTriggerRequest, "max_slippage_ticks"),
    ],
    "int32.gte": [(triggers_pb2.ModifyTriggerRequest, "max_slippage_bps")],
    "int32.gte_lte": [(triggers_pb2.ModifyTriggerRequest, "trailing_distance_bps")],
    "uint32.gt_lte": [(triggers_pb2.CreateTriggerRequest, "trigger.ladder.weights_bps[0]")],
    "uint32.gte_lte": [(triggers_pb2.CreateTriggerRequest, "trigger.ladder.ratio_bps")],
    "uint32.not_in": [(triggers_pb2.CreateTriggerRequest, "trigger.ladder.ratio_bps")],
    "repeated.min_items": [
        (triggers_pb2.CreateTriggerRequest, "trigger.ladder.custom_prices.price_ticks")
    ],
    "repeated.max_items": [
        (triggers_pb2.CreateTriggerRequest, "trigger.ladder.custom_prices.price_ticks"),
        (triggers_pb2.CreateTriggerRequest, "trigger.ladder.weights_bps"),
    ],
    "modify_order.patch_required": [(orders_pb2.ModifyOrderRequest, "")],
    "cancel_order.key_required": [(orders_pb2.CancelOrderRequest, "")],
    "batch_cancel_item.key_required": [
        (orders_pb2.BatchCancelOrdersRequest, "items[0]"),
        (orders_pb2.BatchCancelItem, ""),
    ],
}


def test_every_pure_schema_text_names_the_rule_of_each_field_it_serves() -> None:
    table = pure_rules._SCHEMA_TEXT
    # Each entry has its fields here, and each field here has an entry.
    assert set(table) == set(_PURE_RULE_FIELDS)
    for rule, fields in _PURE_RULE_FIELDS.items():
        for request, path in fields:
            assert schema_message(request, path, rule) == table[rule], (rule, path)
