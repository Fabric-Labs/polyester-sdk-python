"""``orders.stop_all_trading`` is a kill switch: whatever happens to a trigger
listing, the open orders are canceled, and a trigger created while it runs is
stopped too.

``CancelAllOrders`` with ``include_triggers`` stops every matching trigger
created before the request was accepted, cancels the orders triggers placed
with the others, and lets none place an order after the response.
"""

from __future__ import annotations

import json

import pytest
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey
from pytest_httpserver import HTTPServer
from werkzeug import Request, Response

from polyester import Polyester, format_public_id
from polyester.auth import ApiKeyCredentials
from polyester.catalogs import CatalogManager
from polyester.errors import (
    PolyesterAuthError,
    PolyesterError,
    PolyesterStopAllTradingIncompleteError,
    mutation_outcome_unknown,
)
from polyester.gen.orders.v1 import orders_pb2
from polyester.gen.triggers.v1 import triggers_pb2
from polyester.services.orders import AsyncOrdersService
from polyester.transport import TransportConfig, TransportFactory

LIST_PATH = "/triggers.v1.TriggersService/ListTriggers"
CANCEL_TRIGGER_PATH = "/triggers.v1.TriggersService/CancelTrigger"
CANCEL_ALL_PATH = "/orders.v1.OrdersService/CancelAllOrders"


def _proto(message) -> Response:
    return Response(message.SerializeToString(), content_type="application/proto")


class _Exchange:
    """Open orders and live triggers. ``CancelAllOrders`` cancels the orders,
    and with ``include_triggers`` the triggers too, as the API does."""

    def __init__(
        self,
        *,
        list_refused: bool = False,
        created_after_listing: int = 0,
        cancel_all_refused: bool = False,
        answer: orders_pb2.CancelAllOrdersResponse | None = None,
    ) -> None:
        self.open_orders = {1, 2}
        self.live = {11}
        self.list_refused = list_refused
        # A trigger the account creates once a listing has answered.
        self.created_after_listing = created_after_listing
        self.cancel_all_refused = cancel_all_refused
        # When set, the CancelAllOrders answer, whatever was matched.
        self.answer = answer
        self.paths: list[str] = []
        self.cancel_alls: list[orders_pb2.CancelAllOrdersRequest] = []

    def __call__(self, request: Request) -> Response:
        self.paths.append(request.path)
        if request.path == LIST_PATH:
            if self.list_refused:
                return Response(
                    json.dumps({"code": "unavailable", "message": "listing unavailable"}),
                    status=503,
                    content_type="application/json",
                )
            page = triggers_pb2.ListTriggersResponse(
                triggers=[
                    triggers_pb2.Trigger(trigger_id=t, status=triggers_pb2.STATUS_ARMED)
                    for t in sorted(self.live)
                ]
            )
            if self.created_after_listing:
                self.live.add(self.created_after_listing)
            return _proto(page)
        if request.path == CANCEL_TRIGGER_PATH:
            req = triggers_pb2.CancelTriggerRequest.FromString(request.get_data())
            self.live.discard(req.trigger_id)
            return _proto(
                triggers_pb2.CancelTriggerResponse(
                    trigger_id=req.trigger_id, status=triggers_pb2.STATUS_CANCELED
                )
            )
        if request.path == CANCEL_ALL_PATH:
            req = orders_pb2.CancelAllOrdersRequest.FromString(request.get_data())
            self.cancel_alls.append(req)
            if self.answer is not None:
                return _proto(self.answer)
            if self.cancel_all_refused:
                return Response(
                    json.dumps({"code": "permission_denied", "message": "refused"}),
                    status=403,
                    content_type="application/json",
                )
            canceled, stopped = len(self.open_orders), len(self.live)
            self.open_orders.clear()
            if req.include_triggers:
                self.live.clear()
            return _proto(
                orders_pb2.CancelAllOrdersResponse(
                    status=orders_pb2.CancelAllOrdersResponse.SUBMITTED,
                    matched_orders=canceled,
                    submitted_cancels=canceled,
                    matched_triggers=stopped if req.include_triggers else 0,
                    ts_ns=1_700_000_000_000_000_000,
                )
            )
        return Response("unexpected", status=500)


async def _stop_all(httpserver: HTTPServer, exchange: _Exchange, **kwargs):
    for path in (LIST_PATH, CANCEL_TRIGGER_PATH, CANCEL_ALL_PATH):
        httpserver.expect_request(path, method="POST").respond_with_handler(exchange)
    private = Ed25519PrivateKey.generate()
    transport = TransportFactory(
        TransportConfig(api_url=httpserver.url_for("").rstrip("/")),
        credentials=ApiKeyCredentials(key_id="ak_test", private_key=private.private_bytes_raw()),
    )
    catalogs = CatalogManager()
    catalogs.hydrate_spot_config(
        {"pairs": [{"symbol": "BTC-USDT", "symbol_id": 5, "base_quantity_scale": 8}]}
    )
    orders = AsyncOrdersService(transport, catalogs, None)
    try:
        return await orders.stop_all_trading(**kwargs)
    finally:
        await transport.aclose()


async def test_the_orders_are_canceled_when_the_triggers_cannot_be_listed(
    httpserver: HTTPServer,
) -> None:
    exchange = _Exchange(list_refused=True)
    result = await _stop_all(httpserver, exchange)

    assert exchange.open_orders == set(), "a refused listing left the orders working"
    assert exchange.live == set()
    assert result.cancel_all is not None and result.cancel_all.matched_orders == 2


async def test_a_trigger_created_while_it_runs_is_stopped(httpserver: HTTPServer) -> None:
    exchange = _Exchange(created_after_listing=99)
    result = await _stop_all(httpserver, exchange)

    assert exchange.live == set(), f"triggers {exchange.live} were left live"
    assert exchange.open_orders == set()
    [cancel_all] = exchange.cancel_alls
    assert cancel_all.include_triggers, "the cancel-all must stop the triggers too"
    assert result.cancel_all is not None and result.cancel_all.matched_triggers >= 1


async def test_one_cancel_all_stops_triggers_and_orders_in_scope(httpserver: HTTPServer) -> None:
    exchange = _Exchange()
    await _stop_all(
        httpserver, exchange, sub_account_id=format_public_id("account", 2), symbol="BTC-USDT"
    )

    assert exchange.paths == [CANCEL_ALL_PATH], "one request, with no listing first"
    [cancel_all] = exchange.cancel_alls
    assert cancel_all.include_triggers
    assert list(cancel_all.symbol_ids) == [5]
    assert cancel_all.subaccount_id == 2
    assert cancel_all.request_id, "a request ID generated for this call"
    assert not cancel_all.dry_run


async def test_a_cancel_all_error_is_raised(httpserver: HTTPServer) -> None:
    exchange = _Exchange(cancel_all_refused=True)
    with pytest.raises(PolyesterAuthError):
        await _stop_all(httpserver, exchange)


# A cancel-all that could not submit every matched order for cancellation, or
# that was not submitted at all, is not a successful stop: it is raised with
# what was left, saying to call it again.
@pytest.mark.parametrize(
    ("answer", "named"),
    [
        (
            orders_pb2.CancelAllOrdersResponse(
                status=orders_pb2.CancelAllOrdersResponse.SUBMITTED,
                matched_orders=3,
                submitted_cancels=1,
                failed_cancels=2,
                matched_triggers=4,
            ),
            "2",
        ),
        (
            orders_pb2.CancelAllOrdersResponse(
                status=orders_pb2.CancelAllOrdersResponse.DRY_RUN, matched_orders=3
            ),
            "dry_run",
        ),
    ],
    ids=["failed-cancels", "dry-run"],
)
async def test_an_incomplete_cancel_all_is_raised(
    httpserver: HTTPServer, answer: orders_pb2.CancelAllOrdersResponse, named: str
) -> None:
    exchange = _Exchange(answer=answer)
    with pytest.raises(PolyesterError, match="call it again") as info:
        await _stop_all(httpserver, exchange)
    assert named in str(info.value)
    error = info.value
    assert isinstance(error, PolyesterStopAllTradingIncompleteError)
    assert error.result.cancel_all is not None
    assert error.result.cancel_all.matched_orders == 3
    assert error.failed_cancels == answer.failed_cancels
    assert not mutation_outcome_unknown(error), "the outcome is known"


def test_the_sync_client_raises_an_incomplete_cancel_all_too(httpserver: HTTPServer) -> None:
    answer = orders_pb2.CancelAllOrdersResponse(
        status=orders_pb2.CancelAllOrdersResponse.SUBMITTED,
        matched_orders=3,
        submitted_cancels=1,
        failed_cancels=2,
    )
    exchange = _Exchange(answer=answer)
    httpserver.expect_request(CANCEL_ALL_PATH, method="POST").respond_with_handler(exchange)
    private = Ed25519PrivateKey.generate()
    client = Polyester(
        api_url=httpserver.url_for("").rstrip("/"),
        ws_url="ws://127.0.0.1:9/unused",
        api_key_id="ak_test",
        api_private_key=private.private_bytes_raw(),
        hydrate_catalogs=False,
    )
    try:
        with pytest.raises(PolyesterStopAllTradingIncompleteError, match="call it again") as info:
            client.orders.stop_all_trading()
    finally:
        client.close()
    assert info.value.failed_cancels == 2
    [cancel_all] = exchange.cancel_alls
    assert cancel_all.include_triggers
