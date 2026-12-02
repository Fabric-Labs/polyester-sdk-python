"""A retried ``orders.stop_all_trading`` stops everything a fresh call would.

``CancelAllOrders`` replays a ``request_id`` it has seen: the retry returns
the first outcome and covers no order admitted since. A kill switch must not
replay, so every call sends its order cancel-all fresh, and the helper takes
no ``request_id`` that could make it replay.
"""

from __future__ import annotations

import inspect

import pytest
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey
from pytest_httpserver import HTTPServer
from werkzeug import Request, Response

from polyester import Polyester
from polyester.auth import ApiKeyCredentials
from polyester.gen.orders.v1 import orders_pb2
from polyester.gen.triggers.v1 import triggers_pb2
from polyester.services.orders import AsyncOrdersService
from polyester.services.triggers import AsyncTriggersService
from polyester.transport import TransportConfig, TransportFactory

LIST_PATH = "/triggers.v1.TriggersService/ListTriggers"
CANCEL_TRIGGER_PATH = "/triggers.v1.TriggersService/CancelTrigger"
CANCEL_ALL_PATH = "/orders.v1.OrdersService/CancelAllOrders"


def _proto(message) -> Response:
    return Response(message.SerializeToString(), content_type="application/proto")


class _ReplayingExchange:
    """Open orders and live triggers, with the cancel-all replay the API has."""

    def __init__(self) -> None:
        self.open_orders: set[int] = set()
        self.live_triggers: set[int] = set()
        self.cancel_all_request_ids: list[str] = []
        self._replies: dict[str, orders_pb2.CancelAllOrdersResponse] = {}

    def __call__(self, request: Request) -> Response:
        if request.path == LIST_PATH:
            return _proto(
                triggers_pb2.ListTriggersResponse(
                    triggers=[
                        triggers_pb2.Trigger(trigger_id=t, status=triggers_pb2.STATUS_ARMED)
                        for t in sorted(self.live_triggers)
                    ]
                )
            )
        if request.path == CANCEL_TRIGGER_PATH:
            req = triggers_pb2.CancelTriggerRequest.FromString(request.get_data())
            self.live_triggers.discard(req.trigger_id)
            return _proto(
                triggers_pb2.CancelTriggerResponse(
                    trigger_id=req.trigger_id, status=triggers_pb2.STATUS_CANCELED
                )
            )
        if request.path == CANCEL_ALL_PATH:
            req = orders_pb2.CancelAllOrdersRequest.FromString(request.get_data())
            self.cancel_all_request_ids.append(req.request_id)
            if req.request_id not in self._replies:
                # A first request covers every order admitted before it; a
                # replay returns this answer and covers nothing new.
                canceled = len(self.open_orders)
                self.open_orders.clear()
                self._replies[req.request_id] = orders_pb2.CancelAllOrdersResponse(
                    status=orders_pb2.CancelAllOrdersResponse.SUBMITTED,
                    matched_orders=canceled,
                    submitted_cancels=canceled,
                    total_cancelled=canceled,
                    ts_ns=1_700_000_000_000_000_000,
                )
            return _proto(self._replies[req.request_id])
        return Response("unexpected", status=500)


def _credentials() -> ApiKeyCredentials:
    private = Ed25519PrivateKey.generate()
    return ApiKeyCredentials(key_id="ak_test", private_key=private.private_bytes_raw())


async def test_a_retry_cancels_orders_and_triggers_placed_since_the_first_call(
    httpserver: HTTPServer,
) -> None:
    exchange = _ReplayingExchange()
    for path in (LIST_PATH, CANCEL_TRIGGER_PATH, CANCEL_ALL_PATH):
        httpserver.expect_request(path, method="POST").respond_with_handler(exchange)
    transport = TransportFactory(
        TransportConfig(api_url=httpserver.url_for("").rstrip("/")), credentials=_credentials()
    )
    triggers = AsyncTriggersService(transport, None, None)  # type: ignore[arg-type]
    orders = AsyncOrdersService(transport, None, None, triggers=triggers)  # type: ignore[arg-type]
    try:
        exchange.open_orders = {1, 2}
        exchange.live_triggers = {11}
        first = await orders.stop_all_trading()
        assert (exchange.open_orders, exchange.live_triggers) == (set(), set())
        assert first.cancel_all is not None and first.cancel_all.total_cancelled == 2

        # The caller retries, say after a timeout, while an order and a
        # trigger were placed in between.
        exchange.open_orders = {3}
        exchange.live_triggers = {12}
        retry = await orders.stop_all_trading()
    finally:
        await transport.aclose()

    assert exchange.open_orders == set(), "the retry left an order working"
    assert exchange.live_triggers == set()
    assert len(retry.canceled_trigger_ids) == 1
    assert retry.cancel_all is not None and retry.cancel_all.total_cancelled == 1
    first_id, retry_id = exchange.cancel_all_request_ids
    assert first_id and retry_id and first_id != retry_id


def test_stop_all_trading_takes_no_request_id_that_could_replay() -> None:
    # A request_id passed to the order cancel-all made a retry replay it: the
    # orders placed since the first call stayed working.
    assert "request_id" not in inspect.signature(AsyncOrdersService.stop_all_trading).parameters


def test_the_sync_stop_all_trading_refuses_a_request_id() -> None:
    credentials = _credentials()
    client = Polyester(
        api_url="http://127.0.0.1:9",
        ws_url="ws://127.0.0.1:9/unused",
        api_key_id=credentials.key_id,
        api_private_key=credentials.private_key,
        hydrate_catalogs=False,
    )
    try:
        with pytest.raises(TypeError, match="request_id"):
            client.orders.stop_all_trading(request_id="stop-1")
    finally:
        client.close()
