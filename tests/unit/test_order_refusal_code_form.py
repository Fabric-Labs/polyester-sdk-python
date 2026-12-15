"""Every order path names a refusal as ``PolyesterApiError.code`` does.

The server refuses the same below-minimum BTC-USDT order on each path with
the same ``orders.v1.ErrorDetail``. ``orders.create`` and
``triggers.cancel`` raise it, ``preview`` reports it as ``rejection.code``,
and a ``batch_create``, ``batch_replace``, batch replace status,
``batch_cancel`` and ``triggers.batch_cancel`` item as its ``code``: one field
each, in one form, the full enum name (``ERROR_CODE_MIN_QTY``), or
``UNKNOWN_ERROR_CODE(n)`` for a number this SDK does not know. Each call goes
to a local server; nothing is live.
"""

from __future__ import annotations

import base64
from collections.abc import AsyncIterator
from typing import Any

import msgspec
import pytest
import pytest_asyncio
from google.protobuf.message import Message

from polyester import AsyncPolyester, format_public_id
from polyester.errors import PolyesterApiError
from polyester.gen.orders.v1 import orders_pb2, orders_read_pb2
from polyester.gen.triggers.v1 import triggers_pb2
from polyester.models import OrderId
from tests.hardening_support import (
    HttpScript,
    MockHttpServer,
    ParsedRequest,
    connect_proto_response,
    make_test_credentials,
)

# The same below-minimum order on every path.
ORDER: dict[str, Any] = {
    "symbol": "BTC-USDT",
    "side": "buy",
    "order_type": "limit",
    "qty": "0.000009",
    "price": "600000",
}
QTY_FIELD = "order.base_qty_scaled"
QTY_MESSAGE = "Quantity is below the minimum."
VIOLATIONS = [{"field_path": QTY_FIELD, "rule_id": "minimum", "message": QTY_MESSAGE}]
UNKNOWN_NUMBER = 9999


def _detail(code: int) -> orders_pb2.ErrorDetail:
    return orders_pb2.ErrorDetail(
        code=code,
        violations=[
            orders_pb2.FieldViolation(field_path=QTY_FIELD, rule_id="minimum", message=QTY_MESSAGE)
        ],
    )


def _sent_name(code: int) -> str:
    """The refusal as a batch replace item's ``code`` string carries it."""
    if code == UNKNOWN_NUMBER:
        return "FUTURE_REFUSAL"
    return orders_pb2.ErrorCode.Name(code).removeprefix("ERROR_CODE_")


class Server:
    """Refuses the order with ``code`` on every order path."""

    def __init__(self, code: int) -> None:
        self.code = code

    def answer(self, rpc: str) -> HttpScript:
        detail = _detail(self.code)
        if rpc in ("CreateOrder", "CancelTrigger"):
            value = base64.b64encode(detail.SerializeToString()).decode()
            return HttpScript.json(
                400,
                {
                    "code": "invalid_argument",
                    "message": "refused",
                    "details": [{"type": "orders.v1.ErrorDetail", "value": value}],
                },
            )
        response: Message
        if rpc == "PreviewOrder":
            response = orders_pb2.PreviewOrderResponse(
                admissible=False, rejection=detail, evaluated_at={"seconds": 1}
            )
        elif rpc == "BatchCreateOrders":
            response = orders_pb2.BatchCreateOrdersResponse(
                results=[
                    orders_pb2.BatchCreateResultItem(
                        client_order_id="tiny",
                        rejected=orders_pb2.BatchCreateRejected(error=detail),
                    )
                ],
                rejected_count=1,
            )
        elif rpc == "BatchReplaceOrders":
            response = orders_pb2.BatchReplaceOrdersResponse(
                batch_request_id=9,
                status=orders_pb2.BATCH_REPLACE_ADMISSION_STATUS_REJECTED,
                results=[
                    orders_pb2.BatchReplaceAdmissionItem(
                        item_index=0,
                        status=orders_pb2.BATCH_REPLACE_ITEM_ADMISSION_STATUS_REJECTED,
                        old_order_id=44,
                        code=_sent_name(self.code),
                        error=detail,
                    )
                ],
                rejected_count=1,
            )
        elif rpc == "BatchCancelOrders":
            response = orders_pb2.BatchCancelOrdersResponse(
                results=[
                    orders_pb2.BatchCancelResultItem(
                        status=orders_pb2.BatchCancelResultItem.REJECTED,
                        order_id=44,
                        code=_sent_name(self.code),
                        error=detail,
                    ),
                    # Only the name, with no typed code.
                    orders_pb2.BatchCancelResultItem(
                        status=orders_pb2.BatchCancelResultItem.REJECTED,
                        order_id=45,
                        code="ORDER_UNKNOWN",
                    ),
                ],
                rejected_count=2,
            )
        elif rpc == "BatchCancelTriggers":
            response = triggers_pb2.BatchCancelTriggersResponse(
                results=[
                    triggers_pb2.BatchCancelTriggersResultItem(
                        status=triggers_pb2.BatchCancelTriggersResultItem.REJECTED,
                        trigger_id=46,
                        code=_sent_name(self.code),
                        error=detail,
                    )
                ],
                rejected_count=1,
            )
        elif rpc == "GetBatchReplaceStatus":
            response = orders_read_pb2.GetBatchReplaceStatusResponse(
                batch_request_id=9,
                admission_status=orders_pb2.BATCH_REPLACE_ADMISSION_STATUS_ADMITTED,
                items=[
                    orders_read_pb2.BatchReplaceStatusItem(
                        item_index=0,
                        phase=orders_read_pb2.BATCH_REPLACE_PHASE_REJECTED,
                        old_order_id=44,
                        code=_sent_name(self.code),
                        updated_ts_ns=1,
                    )
                ],
                # Admitted, then refused: it counts as accepted.
                accepted_count=1,
                accepted_ts_ns=1,
                updated_ts_ns=1,
            )
        else:
            raise AssertionError(f"unexpected request: {rpc}")
        return connect_proto_response(response.SerializeToString())

    async def handle(self, req: ParsedRequest) -> HttpScript:
        return self.answer(req.path.rsplit("/", 1)[-1])


@pytest_asyncio.fixture(loop_scope="function")
async def refused() -> AsyncIterator[Any]:
    clients: list[tuple[AsyncPolyester, MockHttpServer]] = []

    async def client_for(code: int) -> AsyncPolyester:
        http = await MockHttpServer.spawn(Server(code).handle)
        creds = make_test_credentials()
        client = AsyncPolyester(
            api_url=http.base_url,
            api_key_id=creds.key_id,
            api_private_key=creds.private_key,
            hydrate_catalogs=False,
        )
        client.catalogs.hydrate_spot_config(
            {
                "pairs": [
                    {
                        "symbol": "BTC-USDT",
                        "symbol_id": 1,
                        "base_quantity_scale": 8,
                        "quote_quantity_scale": 6,
                    }
                ]
            }
        )
        clients.append((client, http))
        return client

    yield client_for
    for client, http in clients:
        await client.aclose()
        await http.aclose()


def _violations(item: Any) -> list[dict[str, str]]:
    return msgspec.to_builtins(item.violations)


async def _codes(client: AsyncPolyester) -> dict[str, str]:
    """The code each order path reports for the same refusal."""
    with pytest.raises(PolyesterApiError) as raised:
        await client.orders.create(**ORDER, client_order_id="tiny")
    preview = await client.orders.preview(**ORDER)
    assert preview.admissible is False
    assert preview.rejection is not None
    assert _violations(preview.rejection) == VIOLATIONS
    batch = await client.orders.batch_create(items=[{**ORDER, "client_order_id": "tiny"}])
    (created,) = batch.results
    assert created.status == "rejected"
    assert _violations(created) == VIOLATIONS
    replace = await client.orders.batch_replace(
        symbol="BTC-USDT",
        items=[{"key": OrderId(format_public_id("order", 44)), "new_qty": "0.000009"}],
    )
    (replaced,) = replace.results
    assert replaced.status == "rejected"
    assert _violations(replaced) == VIOLATIONS
    status = await client.orders.get_batch_replace_status(
        batch_request_id=format_public_id("batch_request", 9)
    )
    (read,) = status.items
    canceled = await client.orders.batch_cancel(
        items=[
            {"key": OrderId(format_public_id("order", 44))},
            {"key": OrderId(format_public_id("order", 45))},
        ]
    )
    cancel_item, name_only = canceled.results
    assert _violations(cancel_item) == VIOLATIONS
    # A refusal sent only by name reads the same form.
    assert name_only.code == "ERROR_CODE_ORDER_UNKNOWN"
    triggers = await client.triggers.batch_cancel(trigger_ids=[format_public_id("trigger", 46)])
    (trigger_item,) = triggers.results
    assert _violations(trigger_item) == VIOLATIONS
    with pytest.raises(PolyesterApiError) as trigger_raised:
        await client.triggers.cancel(trigger_id=format_public_id("trigger", 46))
    return {
        "create": raised.value.code or "",
        "preview": preview.rejection.code,
        "batch_create": created.code,
        "batch_replace": replaced.code,
        "batch_replace_status": read.code,
        "batch_cancel": cancel_item.code,
        "batch_cancel_triggers": trigger_item.code,
        "cancel_trigger": trigger_raised.value.code or "",
    }


@pytest.mark.asyncio
async def test_a_below_minimum_order_is_refused_with_one_code_on_every_path(
    refused: Any,
) -> None:
    codes = await _codes(await refused(orders_pb2.ERROR_CODE_MIN_QTY))
    assert codes == dict.fromkeys(codes, "ERROR_CODE_MIN_QTY")


@pytest.mark.asyncio
async def test_a_code_this_sdk_does_not_know_reads_the_same_on_every_path(refused: Any) -> None:
    codes = await _codes(await refused(UNKNOWN_NUMBER))
    # A status item carries only the refusal's name, which this SDK cannot
    # name otherwise: it keeps the name as sent.
    assert codes.pop("batch_replace_status") == "FUTURE_REFUSAL"
    assert codes == dict.fromkeys(codes, f"UNKNOWN_ERROR_CODE({UNKNOWN_NUMBER})")


@pytest.mark.asyncio
async def test_a_batch_replace_item_names_its_refusal_in_one_field(refused: Any) -> None:
    client = await refused(orders_pb2.ERROR_CODE_MIN_QTY)
    replace = await client.orders.batch_replace(
        symbol="BTC-USDT",
        items=[{"key": OrderId(format_public_id("order", 44)), "new_qty": "0.000009"}],
    )
    status = await client.orders.get_batch_replace_status(
        batch_request_id=format_public_id("batch_request", 9)
    )
    # The server sends the name without its prefix (MIN_QTY); no second field
    # keeps that spelling.
    for item in (replace.results[0], status.items[0]):
        assert item.code == "ERROR_CODE_MIN_QTY"
        assert "error_code" not in msgspec.to_builtins(item)
        assert not hasattr(item, "error_code")
