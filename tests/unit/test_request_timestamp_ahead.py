"""``ERROR_CODE_REQUEST_TIMESTAMP_AHEAD`` (330) refuses one attempt of a write,
which executed nothing, like ``ERROR_CODE_REQUEST_DEADLINE_EXCEEDED``: typed
over ConnectRPC and REST alike, with the deadline horizon that decided it. The
SDK never sends a write again on its own, after that refusal or after an
unknown outcome."""

from __future__ import annotations

import base64
from collections.abc import Callable
from contextlib import asynccontextmanager
from typing import Any

import pytest
from pytest_httpserver import HTTPServer

from polyester import (
    REQUEST_TIMESTAMP_AHEAD,
    AsyncPolyester,
    PolyesterApiError,
    PolyesterError,
    format_public_id,
    is_request_deadline_exceeded,
    is_request_timestamp_ahead,
    is_retryable_error,
    mutation_outcome_unknown,
)
from polyester.gen.orders.v1 import orders_pb2
from polyester.models import DeadlineHorizon
from polyester.models.order_key import OrderId
from tests.hardening_support import (
    HttpScript,
    MockHttpServer,
    ParsedRequest,
    make_test_credentials,
)
from tests.unit.test_typed_codes_are_definite import _answer

SERVER_MS = 1_765_090_000_000
HORIZON = DeadlineHorizon(
    server_time_ms=SERVER_MS, deadline_ms=SERVER_MS + 61_011, max_deadline_ahead_ms=61_001
)
MESSAGE = "The request's deadline is more than 61001 ms ahead of the exchange clock."


def test_the_code_is_the_contracts_330() -> None:
    assert orders_pb2.ErrorCode.Value(REQUEST_TIMESTAMP_AHEAD) == 330


def _detail(code: str, *, horizon: bool) -> orders_pb2.ErrorDetail:
    detail = orders_pb2.ErrorDetail(code=orders_pb2.ErrorCode.Value(code))
    if horizon:
        detail.deadline_horizon.CopyFrom(
            orders_pb2.DeadlineHorizon(
                server_time_ms=HORIZON.server_time_ms,
                deadline_ms=HORIZON.deadline_ms,
                max_deadline_ahead_ms=HORIZON.max_deadline_ahead_ms,
            )
        )
    return detail


def _connect_body(connect_code: str, detail: orders_pb2.ErrorDetail) -> dict[str, Any]:
    value = base64.b64encode(detail.SerializeToString()).decode()
    return {
        "code": connect_code,
        "message": MESSAGE,
        "details": [{"type": "orders.v1.ErrorDetail", "value": value}],
    }


REST_PROBLEM = {
    "type": "https://polyester.dev/problems/request-timestamp-ahead",
    "title": "Request Timestamp Ahead",
    "status": 400,
    "code": "REQUEST_TIMESTAMP_AHEAD",
    "detail": MESSAGE,
    "deadlineHorizon": {
        "serverTimeMs": str(HORIZON.server_time_ms),
        "deadlineMs": str(HORIZON.deadline_ms),
        "maxDeadlineAheadMs": HORIZON.max_deadline_ahead_ms,
    },
}


@pytest.mark.parametrize(
    "procedure",
    ["orders.v1.OrdersService/CreateOrder", "triggers.v1.TriggersService/CreateTrigger"],
)
@pytest.mark.parametrize("protocol", ["connect", "rest"])
async def test_it_is_a_known_refusal_with_its_deadline_horizon(
    httpserver: HTTPServer, protocol: str, procedure: str
) -> None:
    if protocol == "connect":
        body = _connect_body("failed_precondition", _detail(REQUEST_TIMESTAMP_AHEAD, horizon=True))
        content_type = "application/json"
    else:
        body = REST_PROBLEM
        content_type = "application/problem+json"
    error = await _answer(httpserver, procedure, 400, body, content_type=content_type)
    assert type(error) is PolyesterApiError, repr(error)
    assert error.code == REQUEST_TIMESTAMP_AHEAD
    assert error.deadline_horizon == HORIZON
    assert is_request_timestamp_ahead(error)
    assert not is_request_deadline_exceeded(error)
    # This attempt executed nothing: a refusal, never an unknown outcome.
    assert is_retryable_error(error)
    assert not mutation_outcome_unknown(error)


@pytest.mark.parametrize("protocol", ["connect", "rest"])
async def test_a_horizon_that_is_absent_or_unreadable_reads_as_none(
    httpserver: HTTPServer, protocol: str
) -> None:
    if protocol == "connect":
        body = _connect_body("failed_precondition", _detail(REQUEST_TIMESTAMP_AHEAD, horizon=False))
        content_type = "application/json"
    else:
        body = {**REST_PROBLEM, "deadlineHorizon": {"serverTimeMs": "soon", "deadlineMs": -1}}
        content_type = "application/problem+json"
    error = await _answer(
        httpserver, "orders.v1.OrdersService/CreateOrder", 400, body, content_type=content_type
    )
    assert isinstance(error, PolyesterApiError) and error.code == REQUEST_TIMESTAMP_AHEAD
    assert error.deadline_horizon is None


# Every write, without the client ID or request ID that would let a repeat be
# recognised, and what each answer is.
def _order() -> dict[str, Any]:
    return {
        "symbol": "BTC-USDT",
        "side": "buy",
        "order_type": "limit",
        "price": "100",
        "qty": "0.01",
    }


WRITES: dict[str, Callable[[AsyncPolyester], Any]] = {
    "orders.create": lambda c: c.orders.create(**_order()),
    "orders.batch_create": lambda c: c.orders.batch_create(items=[_order()]),
    "orders.modify": lambda c: c.orders.modify(
        key=OrderId(format_public_id("order", 9)), symbol="BTC-USDT", new_price="100"
    ),
    "orders.batch_replace": lambda c: c.orders.batch_replace(
        items=[{"key": OrderId(format_public_id("order", 9)), "new_price": "100"}],
        symbol="BTC-USDT",
    ),
    "triggers.create": lambda c: c.triggers.create(
        symbol="BTC-USDT", trigger_type="stop_loss", side="sell", qty="0.01", trigger_price="90"
    ),
}
ANSWERS = {
    "timestamp-ahead": (
        400,
        _connect_body("failed_precondition", _detail(REQUEST_TIMESTAMP_AHEAD, horizon=True)),
    ),
    "outcome-unknown": (
        503,
        _connect_body("unavailable", _detail("ERROR_CODE_UNAVAILABLE", horizon=False)),
    ),
}


@asynccontextmanager
async def _client(status: int, body: dict[str, Any]):
    sent: list[ParsedRequest] = []

    async def handler(req: ParsedRequest) -> HttpScript:
        sent.append(req)
        return HttpScript.json(status, body)

    http = await MockHttpServer.spawn(handler)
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
    try:
        yield client, sent
    finally:
        await client.aclose()
        await http.aclose()


@pytest.mark.parametrize("answer", ANSWERS.keys())
@pytest.mark.parametrize("write", WRITES.keys())
async def test_a_write_is_sent_once_whatever_it_is_answered(write: str, answer: str) -> None:
    status, body = ANSWERS[answer]
    async with _client(status, body) as (client, sent):
        with pytest.raises(PolyesterError) as raised:
            await WRITES[write](client)
    assert len(sent) == 1, [r.path for r in sent]
    assert sent[0].headers.get("x-api-signature")
    if answer == "timestamp-ahead":
        assert is_request_timestamp_ahead(raised.value)
        assert not mutation_outcome_unknown(raised.value)
    else:
        assert mutation_outcome_unknown(raised.value)
