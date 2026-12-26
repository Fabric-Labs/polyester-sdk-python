"""A market data refusal the caller can correct carries a
``marketdata.v1.ErrorDetail``: its ``reason`` is the server's text for it,
for display. The error's ``code`` is the detail's ``code``, the one to branch
on; a server that sends none has it as the error's message only."""

from __future__ import annotations

import base64

import pytest
from connectrpc.code import Code
from connectrpc.errors import ConnectError
from google.protobuf.any_pb2 import Any

from polyester._wire import map_connect_error
from polyester.errors import PolyesterApiError, is_retryable_error
from polyester.gen.buf.validate import validate_pb2
from polyester.gen.marketdata.v1 import marketdata_pb2
from polyester.gen.marketdata.v1.marketdata_connect import MarketDataServiceClient
from polyester.gen.orderbook.v1 import orderbook_pb2
from polyester.transport import TransportConfig, TransportFactory

REASON = "page_token does not match request"


def _detail(reason: str) -> marketdata_pb2.ErrorDetail:
    return marketdata_pb2.ErrorDetail(reason=reason)


@pytest.mark.parametrize("packed", [False, True])
@pytest.mark.parametrize(
    ("status", "code"),
    [
        (Code.INVALID_ARGUMENT, "PAGE_TOKEN_INVALID"),
        (Code.INVALID_ARGUMENT, "INVALID_ARGUMENT"),
        (Code.INVALID_ARGUMENT, "BAD_REQUEST"),
        (Code.NOT_FOUND, "UNKNOWN_SYMBOL"),
        (Code.NOT_FOUND, "NOT_FOUND"),
    ],
)
def test_a_market_data_refusal_exposes_its_reason(status, code, packed) -> None:
    detail = _detail(REASON)
    if packed:
        any_detail = Any()
        any_detail.Pack(detail)
        details = [any_detail]
    else:
        details = [detail]
    mapped = map_connect_error(ConnectError(status, code, details=details))
    assert isinstance(mapped, PolyesterApiError)
    assert mapped.reason == REASON
    # The message is the stable code, as before.
    assert str(mapped) == code


def test_a_refusal_without_the_detail_has_no_reason() -> None:
    mapped = map_connect_error(ConnectError(Code.INVALID_ARGUMENT, "PAGE_TOKEN_INVALID"))
    assert isinstance(mapped, PolyesterApiError)
    assert mapped.reason is None


async def test_the_reason_reaches_the_error_over_the_wire(httpserver) -> None:
    # A ConnectRPC answer as the market data service writes it: the stable
    # code as the message, the reason in its typed detail.
    httpserver.expect_request(
        "/marketdata.v1.MarketDataService/GetTrades", method="POST"
    ).respond_with_json(
        {
            "code": "invalid_argument",
            "message": "PAGE_TOKEN_INVALID",
            "details": [
                {
                    "type": "marketdata.v1.ErrorDetail",
                    "value": base64.b64encode(_detail(REASON).SerializeToString()).decode(),
                }
            ],
        },
        status=400,
    )
    transport = TransportFactory(TransportConfig(api_url=httpserver.url_for("").rstrip("/")))
    try:
        client = transport.create_public_client(MarketDataServiceClient)
        with pytest.raises(ConnectError) as caught:
            await client.get_trades(
                marketdata_pb2.GetTradesRequest(symbol_id=1, page_token="stale")
            )
    finally:
        await transport.aclose()
    mapped = map_connect_error(caught.value)
    assert isinstance(mapped, PolyesterApiError)
    assert mapped.reason == REASON
    assert str(mapped) == "PAGE_TOKEN_INVALID"


@pytest.mark.parametrize(
    ("detail", "status", "code"),
    [
        (
            marketdata_pb2.ErrorDetail(code=marketdata_pb2.INVALID_DEPTH),
            Code.INVALID_ARGUMENT,
            "INVALID_DEPTH",
        ),
        (
            marketdata_pb2.ErrorDetail(code=marketdata_pb2.INTERNAL_ERROR),
            Code.INTERNAL,
            "INTERNAL_ERROR",
        ),
        (
            orderbook_pb2.ErrorDetail(code=orderbook_pb2.UNKNOWN_SYMBOL),
            Code.NOT_FOUND,
            "UNKNOWN_SYMBOL",
        ),
    ],
)
def test_the_error_names_the_details_code(detail, status, code) -> None:
    mapped = map_connect_error(ConnectError(status, "text for people", details=[detail]))
    assert getattr(mapped, "code", None) == code
    assert not is_retryable_error(mapped)


def test_a_refused_field_keeps_its_violation_and_the_code() -> None:
    violations = validate_pb2.Violations()
    violation = violations.violations.add(rule_id="enum.not_in", message="depth")
    violation.field.elements.add(field_name="depth")
    mapped = map_connect_error(
        ConnectError(
            Code.INVALID_ARGUMENT,
            "depth",
            details=[violations, marketdata_pb2.ErrorDetail(code=marketdata_pb2.INVALID_DEPTH)],
        )
    )
    assert isinstance(mapped, PolyesterApiError)
    assert mapped.code == "INVALID_DEPTH"
    assert [v.field_path for v in mapped.violations] == ["depth"]
