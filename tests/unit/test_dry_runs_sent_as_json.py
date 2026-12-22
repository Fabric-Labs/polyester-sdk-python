"""A request with ``dry_run`` set is sent as JSON, whatever ``wire_format`` says.

A server that does not know a request's ``dry_run`` field drops it from a
binary body and applies the request for real; it refuses the same field in a
JSON body with HTTP 400. So every unary request whose message has a
``dry_run`` that is true goes out as JSON, signed over its JSON body, and that
refusal is final and says that nothing was applied.
"""

from __future__ import annotations

import asyncio
import base64
import json
from collections.abc import Callable
from typing import Any

import pytest
from connectrpc.client import ConnectClient
from connectrpc.method import IdempotencyLevel, MethodInfo
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey
from google.protobuf import descriptor_pb2, descriptor_pool, message_factory
from google.protobuf.json_format import MessageToJson, Parse
from google.protobuf.message import Message
from pytest_httpserver import HTTPServer
from werkzeug import Request, Response

from polyester import AsyncPolyester, Polyester, is_retryable_error, mutation_outcome_unknown
from polyester.auth import ApiKeyCredentials, canonical_signing_string
from polyester.errors import PolyesterApiError
from polyester.gen.orders.v1 import orders_pb2 as orders
from polyester.gen.triggers.v1 import triggers_pb2 as triggers
from polyester.models import OrderId
from polyester.transport import TransportConfig, TransportFactory

PRIVATE_KEY = Ed25519PrivateKey.generate()
CANCEL_ORDER = "/orders.v1.OrdersService/CancelOrder"
DRY_RUN = orders.DryRunResult(admissible=True)
UNKNOWN_FIELD = 'unmarshal message: unknown field "dryRun"'

# Each call, the request it sends and the answer to it as a dry run and for real.
CALLS: dict[str, tuple[Callable[..., Any], type[Message], Message, Message]] = {
    CANCEL_ORDER: (
        lambda c, **kw: c.orders.cancel(key=OrderId(42), **kw),
        orders.CancelOrderRequest,
        orders.CancelOrderResponse(order_id=42, dry_run_result=DRY_RUN),
        orders.CancelOrderResponse(order_id=42, status=orders.CancelOrderResponse.ACCEPTED),
    ),
    "/orders.v1.OrdersService/CancelOrderList": (
        lambda c, **kw: c.orders.cancel_order_list(order_list_id=9, **kw),
        orders.CancelOrderListRequest,
        orders.CancelOrderListResponse(order_list_id=9, dry_run_result=DRY_RUN),
        orders.CancelOrderListResponse(order_list_id=9, revision=2),
    ),
    "/triggers.v1.TriggersService/CancelTrigger": (
        lambda c, **kw: c.triggers.cancel(trigger_id=7, **kw),
        triggers.CancelTriggerRequest,
        triggers.CancelTriggerResponse(trigger_id=7, dry_run_result=DRY_RUN),
        triggers.CancelTriggerResponse(trigger_id=7, status=triggers.STATUS_CANCELED),
    ),
}


def _run(kind: str, api_url: str, call: Callable[..., Any], wire_format: Any, **kwargs: Any) -> Any:
    """Make ``call`` on a new client of ``kind``."""
    options: dict[str, Any] = {
        "api_url": api_url,
        "api_key_id": "ak_test",
        "api_private_key": PRIVATE_KEY.private_bytes_raw(),
        "wire_format": wire_format,
        "hydrate_catalogs": False,
    }
    if kind == "sync":
        with Polyester(**options) as client:
            return call(client, **kwargs)

    async def run() -> Any:
        async with AsyncPolyester(**options) as client:
            return await call(client, **kwargs)

    return asyncio.run(run())


def _verify_signature(request: Request, api_url: str) -> None:
    signed = canonical_signing_string(
        timestamp_ms=request.headers["X-API-TIMESTAMP"],
        method="POST",
        url=f"{api_url}{request.path}",
        body=request.data,
    )
    PRIVATE_KEY.public_key().verify(
        bytes.fromhex(request.headers["X-API-SIGNATURE"]), signed.encode()
    )


def _refuse(httpserver: HTTPServer, message: str) -> None:
    httpserver.expect_request(CANCEL_ORDER).respond_with_data(
        json.dumps({"code": "invalid_argument", "message": message}),
        status=400,
        content_type="application/json",
    )


@pytest.mark.parametrize("path", list(CALLS))
@pytest.mark.parametrize("wire_format", ["binary", "json"])
@pytest.mark.parametrize("kind", ["async", "sync"])
def test_a_dry_run_is_sent_and_read_as_json(
    httpserver: HTTPServer, kind: str, wire_format: str, path: str
) -> None:
    call, request_type, dry_answer, _ = CALLS[path]
    httpserver.expect_request(path).respond_with_data(
        MessageToJson(dry_answer), content_type="application/json"
    )
    api_url = httpserver.url_for("").rstrip("/")
    result = _run(kind, api_url, call, wire_format, dry_run=True)
    assert result.dry_run_result.admissible is True
    ((request, _),) = httpserver.log
    assert request.headers["Content-Type"] == "application/json"
    assert json.loads(request.data)["dryRun"] is True
    assert Parse(request.data, request_type()).dry_run is True  # type: ignore[attr-defined]
    _verify_signature(request, api_url)


@pytest.mark.parametrize("path", list(CALLS))
@pytest.mark.parametrize("kwargs", [{}, {"dry_run": False}], ids=["unset", "false"])
@pytest.mark.parametrize("kind", ["async", "sync"])
def test_any_other_request_keeps_the_configured_format(
    httpserver: HTTPServer, kind: str, kwargs: dict[str, bool], path: str
) -> None:
    call, request_type, _, answer = CALLS[path]
    httpserver.expect_request(path).respond_with_data(
        answer.SerializeToString(), content_type="application/proto"
    )
    api_url = httpserver.url_for("").rstrip("/")
    assert _run(kind, api_url, call, "binary", **kwargs).dry_run_result is None
    ((request, _),) = httpserver.log
    assert request.headers["Content-Type"] == "application/proto"
    assert request_type.FromString(request.data).dry_run is False  # type: ignore[attr-defined]
    _verify_signature(request, api_url)


@pytest.mark.parametrize("wire_format", ["binary", "json"])
@pytest.mark.parametrize("kind", ["async", "sync"])
def test_a_server_that_does_not_know_dry_run_is_a_final_refusal(
    httpserver: HTTPServer, kind: str, wire_format: str
) -> None:
    _refuse(httpserver, UNKNOWN_FIELD)
    with pytest.raises(PolyesterApiError) as caught:
        _run(
            kind,
            httpserver.url_for("").rstrip("/"),
            CALLS[CANCEL_ORDER][0],
            wire_format,
            dry_run=True,
        )
    err = caught.value
    assert len(httpserver.log) == 1
    assert httpserver.log[0][0].headers["Content-Type"] == "application/json"
    assert "did not accept the dry run" in str(err)
    assert "nothing was applied" in str(err)
    assert UNKNOWN_FIELD in str(err)
    assert (err.code, err.status_code) == ("invalid_argument", 400)
    assert not is_retryable_error(err)
    assert not mutation_outcome_unknown(err)


@pytest.mark.parametrize(
    ("dry_run", "message"),
    [
        (True, "order_id: must be greater than 0"),
        (True, "The trigger modification names an unknown field."),
        (False, 'unmarshal message: unknown field "x"'),
    ],
    ids=[
        "another refusal of a dry run",
        "a refusal that only mentions an unknown field",
        "an unknown field in a real request",
    ],
)
def test_another_refusal_keeps_the_servers_words(
    httpserver: HTTPServer, dry_run: bool, message: str
) -> None:
    _refuse(httpserver, message)
    with pytest.raises(PolyesterApiError) as caught:
        _run(
            "async",
            httpserver.url_for("").rstrip("/"),
            CALLS[CANCEL_ORDER][0],
            "json",
            dry_run=dry_run,
        )
    assert "dry run" not in str(caught.value)
    assert message in str(caught.value)


@pytest.mark.parametrize("kind", ["async", "sync"])
def test_a_trigger_refusal_that_names_an_unknown_field_keeps_its_code(
    httpserver: HTTPServer, kind: str
) -> None:
    """A server that knows the dry run refused the change itself."""
    path = "/triggers.v1.TriggersService/CancelTrigger"
    message = "The trigger modification names an unknown field."
    code = "ERROR_CODE_TRIGGER_PATCH_FIELD_UNKNOWN"
    detail = orders.ErrorDetail(code=code)  # type: ignore[arg-type]
    httpserver.expect_request(path).respond_with_json(
        {
            "code": "invalid_argument",
            "message": message,
            "details": [
                {
                    "type": "orders.v1.ErrorDetail",
                    "value": base64.b64encode(detail.SerializeToString()).decode(),
                }
            ],
        },
        status=400,
    )
    api_url = httpserver.url_for("").rstrip("/")
    with pytest.raises(PolyesterApiError) as caught:
        _run(kind, api_url, CALLS[path][0], "binary", dry_run=True)
    assert len(httpserver.log) == 1
    assert caught.value.code == code
    assert message in str(caught.value)
    assert "dry run" not in str(caught.value)


def _future_method(name: str) -> MethodInfo[Any, Any]:
    """A method this SDK has never heard of, whose request has a ``dry_run``."""
    field = descriptor_pb2.FieldDescriptorProto
    file = descriptor_pb2.FileDescriptorProto(
        name=f"{name.lower()}.proto", package="future.v1", syntax="proto3"
    )
    file.message_type.add(name=name).field.add(
        name="dry_run",
        number=1,
        type=field.TYPE_BOOL,
        label=field.LABEL_OPTIONAL,
    )
    pool = descriptor_pool.DescriptorPool()
    pool.Add(file)
    message = message_factory.GetMessageClass(pool.FindMessageTypeByName(f"future.v1.{name}"))
    return MethodInfo(
        name="Do",
        service_name="future.v1.FutureService",
        input=message,
        output=message,
        idempotency_level=IdempotencyLevel.UNKNOWN,
    )


@pytest.mark.parametrize("signed", [True, False], ids=["signed", "public"])
async def test_a_new_dry_run_request_is_covered_without_naming_it(
    httpserver: HTTPServer, signed: bool
) -> None:
    def answer(request: Request) -> Response:
        is_json = request.headers["Content-Type"] == "application/json"
        return Response(b"{}" if is_json else b"", content_type=request.headers["Content-Type"])

    httpserver.expect_request("/future.v1.FutureService/Do").respond_with_handler(answer)
    api_url = httpserver.url_for("").rstrip("/")
    factory = TransportFactory(
        TransportConfig(api_url=api_url),
        credentials=ApiKeyCredentials(
            key_id="ak_test", private_key=PRIVATE_KEY.private_bytes_raw()
        ),
    )
    method = _future_method("DoRequest")
    try:
        create = factory.create_auth_client if signed else factory.create_public_client
        client = create(ConnectClient)
        for dry_run in (True, False):
            await client.execute_unary(
                request=method.input(dry_run=dry_run), method=method, headers={"x-mine": "kept"}
            )
    finally:
        await factory.aclose()
    dry, real = (request for request, _ in httpserver.log)
    assert dry.headers["Content-Type"] == "application/json"
    assert real.headers["Content-Type"] == "application/proto"
    for request in (dry, real):
        assert request.headers["x-mine"] == "kept"
        assert ("X-API-SIGNATURE" in request.headers) is signed
        if signed:
            _verify_signature(request, api_url)
