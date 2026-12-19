"""Order lists: ``orders.create_order_list``, ``cancel_order_list``,
``get_order_list``, ``list_order_lists`` and ``iter_order_lists``.

Requests are captured at the service's unary helper, and the refusal the API
answers until order lists open is served over HTTP as a ConnectRPC error.
"""

from __future__ import annotations

import base64
from datetime import UTC, datetime
from typing import Any
from unittest.mock import MagicMock, patch

import pytest
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey
from google.protobuf.message import Message
from pytest_httpserver import HTTPServer

from polyester import format_public_id
from polyester.auth import ApiKeyCredentials
from polyester.catalogs import CatalogManager
from polyester.codecs.orders import risk_policy_from_dict
from polyester.errors import (
    PolyesterApiError,
    PolyesterResponseContractError,
    PolyesterValidationError,
)
from polyester.gen.orders.v1 import orders_pb2, orders_read_pb2
from polyester.models import (
    OrderFieldViolation,
    OrderList,
    OrderListLimit,
    OrderListOco,
    RiskLeg,
)
from polyester.services.orders import AsyncOrdersService
from polyester.transport import TransportConfig, TransportFactory
from polyester.types.money import Price, Quantity
from tests.unit.support import CaptureUnary

WRITE = "polyester.services.orders.unary_auth_decoded"
READ = "polyester.services.orders.unary_auth_decoded_retry_unavailable"
E9 = 1_000_000_000
LIST_ID = 7_000_001
ORDER_ID = 8_000_001
PENDING_ID = 8_000_002
TP_ID = 9_000_001
SL_ID = 9_000_002
SUB = 4242


def _v(path: str, rule: str, message: str) -> OrderFieldViolation:
    return OrderFieldViolation(field_path=path, rule_id=rule, message=message)


def _catalogs() -> CatalogManager:
    catalogs = CatalogManager()
    catalogs.hydrate_spot_config(
        {"pairs": [{"symbol": "BTC-USDT", "symbol_id": 1, "base_quantity_scale": 8}]}
    )
    return catalogs


def _service(catalogs: CatalogManager | None = None) -> AsyncOrdersService:
    return AsyncOrdersService(MagicMock(), catalogs or _catalogs(), None)


def _created() -> orders_pb2.CreateOrderListResponse:
    return orders_pb2.CreateOrderListResponse(
        order_list_id=LIST_ID,
        client_list_id="my-list.1",
        symbol_id=1,
        working_order_id=ORDER_ID,
        accepted_at_ts_ns=1_700_000_000_123_456_789,
    )


async def _create(capture: CaptureUnary, **kwargs: Any) -> Any:
    args: dict[str, Any] = {
        "symbol": "BTC-USDT",
        "client_list_id": "my-list.1",
        "working": {"side": "buy", "qty": "0.5", "price": "60000"},
    }
    args.update(kwargs)
    with patch(WRITE, capture):
        return await _service().create_order_list(**args)


# --- create -----------------------------------------------------------------


async def test_create_oto_sends_both_limits_at_the_pair_scales() -> None:
    capture = CaptureUnary(_created())
    result = await _create(
        capture,
        working={"side": "BUY", "qty": "0.5", "price": "60000", "post_only": True},
        pending_order=OrderListLimit(
            side="sell",
            qty=Quantity.from_scaled(50_000_000, scale=8),
            price=Price.from_ticks(70_000 * E9),
            fee_asset="quote",
        ),
        self_trade_prevention_mode="expire_taker",
    )

    assert capture.request == orders_pb2.CreateOrderListRequest(
        symbol_id=1,
        client_list_id="my-list.1",
        working=orders_pb2.OrderListLimit(
            side=orders_pb2.BUY,
            base_qty_scaled=50_000_000,
            price_ticks=60_000 * E9,
            post_only=True,
        ),
        pending_order=orders_pb2.OrderListLimit(
            side=orders_pb2.SELL,
            base_qty_scaled=50_000_000,
            price_ticks=70_000 * E9,
            fee_asset=orders_pb2.QUOTE,
        ),
        stp_mode=orders_pb2.EXPIRE_TAKER,
    )
    assert not capture.request.HasField("subaccount_id")
    assert result.order_list_id == format_public_id("order_list", LIST_ID)
    assert result.order_list_id.startswith("ol_")
    assert result.client_list_id == "my-list.1"
    assert result.symbol_id == 1
    assert result.symbol == "BTC-USDT"
    assert result.working_order_id == format_public_id("order", ORDER_ID)
    assert result.accepted_ts_ns == 1_700_000_000_123_456_789


async def test_create_otoco_builds_its_legs_as_attached_risk_legs() -> None:
    take_profit = {"trigger_price": "70000", "order_type": "limit", "limit_price": "69900"}
    stop_loss = {"trigger_price": "55000", "trigger_price_source": "index"}
    capture = CaptureUnary(_created())
    await _create(
        capture,
        pending_oco={
            "side": "sell",
            "qty": "0.25",
            "take_profit": take_profit,
            "stop_loss": stop_loss,
        },
    )

    attached = risk_policy_from_dict({"take_profit": take_profit, "stop_loss": stop_loss})
    assert attached is not None
    request = capture.request
    assert isinstance(request, orders_pb2.CreateOrderListRequest)
    assert request.WhichOneof("pending") == "pending_oco"
    assert request.pending_oco == orders_pb2.OrderListOco(
        side=orders_pb2.SELL,
        base_qty_scaled=25_000_000,
        take_profit=attached.take_profit,
        stop_loss=attached.stop_loss,
    )
    assert request.pending_oco.take_profit == orders_pb2.TakeProfitPolicy(
        trigger_price_ticks=70_000 * E9,
        child=orders_pb2.RiskExecution(limit_gtc=orders_pb2.RiskLimitGtc(price_ticks=69_900 * E9)),
    )
    assert request.pending_oco.stop_loss == orders_pb2.StopLossPolicy(
        trigger_price_ticks=55_000 * E9,
        child=orders_pb2.RiskExecution(market_ioc=orders_pb2.RiskMarketIoc()),
        trigger_price_source=orders_pb2.INDEX_PRICE,
    )


async def test_create_otoco_takes_the_models() -> None:
    capture = CaptureUnary(_created())
    await _create(
        capture,
        working=OrderListLimit(
            side="buy", qty=Quantity.from_scaled(1, scale=8), price=Price.from_ticks(E9)
        ),
        pending_oco=OrderListOco(
            side="sell",
            qty=Quantity.from_scaled(1, scale=8),
            take_profit=RiskLeg(trigger_price=Price.from_ticks(2 * E9)),
            stop_loss=RiskLeg(trigger_price=Price.from_ticks(E9 // 2)),
        ),
    )
    request = capture.request
    assert isinstance(request, orders_pb2.CreateOrderListRequest)
    assert request.working.base_qty_scaled == 1
    assert request.pending_oco.take_profit.trigger_price_ticks == 2 * E9
    assert request.pending_oco.stop_loss.trigger_price_ticks == E9 // 2
    assert request.pending_oco.stop_loss.child.HasField("market_ioc")


async def test_create_generates_a_client_list_id_and_sends_the_sub_account() -> None:
    capture = CaptureUnary(_created())
    await _create(
        capture,
        client_list_id=None,
        symbol=None,
        symbol_id=1,
        pending_order={"side": "sell", "qty": "0.5", "price": "70000"},
        sub_account_id=SUB,
    )
    request = capture.request
    assert isinstance(request, orders_pb2.CreateOrderListRequest)
    assert request.client_list_id.startswith("ol-")
    assert 1 <= len(request.client_list_id) <= 36
    assert request.symbol_id == 1
    assert request.subaccount_id == SUB


def _refusal(exc: pytest.ExceptionInfo[PolyesterValidationError]) -> tuple[Any, ...]:
    return exc.value.code, exc.value.violations


@pytest.mark.parametrize(
    ("kwargs", "code", "violations"),
    [
        (
            {},
            "ERROR_CODE_VALIDATION_ERROR",
            [_v("pending", "required", "exactly one field is required in oneof")],
        ),
        (
            {
                "pending_order": {"side": "sell", "qty": "0.5", "price": "70000"},
                "pending_oco": {"side": "sell", "qty": "0.5"},
            },
            "ERROR_CODE_VALIDATION_ERROR",
            [_v("pending", "required", "exactly one field is required in oneof")],
        ),
        (
            {
                "pending_order": {"side": "sell", "qty": "0.5", "price": "70000"},
                "self_trade_prevention_mode": "decrement",
            },
            # As the API answers: a mode the contract names but an order list
            # does not allow, apart from one it does not name.
            "ERROR_CODE_STP_MODE_NOT_ALLOWED",
            [],
        ),
        (
            {
                "pending_order": {"side": "sell", "qty": "0.5", "price": "70000"},
                "self_trade_prevention_mode": "cancel_both",
            },
            "ERROR_CODE_INVALID_STP_MODE",
            [],
        ),
        (
            {
                "pending_order": {"side": "sell", "qty": "0.5", "price": "70000"},
                "client_list_id": "has space",
            },
            "ERROR_CODE_CLIENT_LIST_ID_INVALID",
            [],
        ),
        (
            {"pending_order": {"side": "sell", "qty": "0.5"}},
            "ERROR_CODE_BAD_PRICE",
            [_v("pending_order.price_ticks", "positive", "pending_order.price is required")],
        ),
        (
            {"pending_order": {"side": "sell", "qty": "-1", "price": "70000"}},
            "ERROR_CODE_BAD_QTY",
            [
                _v(
                    "pending_order.base_qty_scaled",
                    "positive",
                    "pending_order.qty must be positive",
                )
            ],
        ),
        (
            {"pending_order": {"side": "hold", "qty": "0.5", "price": "70000"}},
            "ERROR_CODE_INVALID_SIDE",
            [],
        ),
        (
            {"pending_oco": {"side": "sell", "qty": "0.5", "stop_loss": {"trigger_price": "1"}}},
            "ERROR_CODE_VALIDATION_ERROR",
            [_v("pending_oco.take_profit", "required", "value is required")],
        ),
        (
            {
                "pending_oco": {
                    "side": "sell",
                    "qty": "0.5",
                    "take_profit": {"trigger_price": "0"},
                    "stop_loss": {"trigger_price": "1"},
                }
            },
            "ERROR_CODE_TRIGGER_PRICE_INVALID",
            None,
        ),
    ],
    ids=[
        "no-pending",
        "both-pending",
        "decrement",
        "unknown-stp-mode",
        "client-list-id",
        "no-price",
        "negative-qty",
        "side",
        "oco-no-take-profit",
        "oco-leg-trigger-price",
    ],
)
async def test_create_refuses_locally_before_sending(
    kwargs: dict[str, Any], code: str, violations: list[OrderFieldViolation] | None
) -> None:
    capture = CaptureUnary(_created())
    with pytest.raises(PolyesterValidationError) as exc:
        await _create(capture, **kwargs)
    assert exc.value.code == code
    if violations is not None:
        assert exc.value.violations == violations
    assert capture.calls == 0


async def test_create_refuses_an_unknown_limit_key() -> None:
    capture = CaptureUnary(_created())
    with pytest.raises(PolyesterValidationError, match="unsupported fields: postOnly"):
        await _create(
            capture, pending_order={"side": "sell", "qty": "1", "price": "2", "postOnly": True}
        )
    assert capture.calls == 0


# --- cancel -----------------------------------------------------------------


async def test_cancel_sends_the_list_id_and_maps_every_field() -> None:
    capture = CaptureUnary(
        orders_pb2.CancelOrderListResponse(
            order_list_id=LIST_ID,
            revision=3,
            phase=orders_pb2.LIST_CANCELED,
            drained=True,
            working_order_id=ORDER_ID,
            symbol_id=1,
            updated_at_ts_ns=1_700_000_001_000_000_001,
            client_list_id="my-list.1",
        )
    )
    with patch(WRITE, capture):
        result = await _service().cancel_order_list(
            order_list_id=format_public_id("order_list", LIST_ID), sub_account_id=SUB
        )

    assert capture.request == orders_pb2.CancelOrderListRequest(
        order_list_id=LIST_ID, subaccount_id=SUB
    )
    assert result.order_list_id == format_public_id("order_list", LIST_ID)
    assert result.revision == 3
    assert result.phase == "canceled"
    assert result.drained is True
    assert result.working_order_id == format_public_id("order", ORDER_ID)
    assert result.symbol_id == 1
    assert result.symbol == "BTC-USDT"
    assert result.updated_ts_ns == 1_700_000_001_000_000_001
    assert result.client_list_id == "my-list.1"


@pytest.mark.parametrize(
    ("order_list_id", "code"),
    [
        (0, "ERROR_CODE_VALIDATION_ERROR"),
        ("ol_1", "ERROR_CODE_VALIDATION_ERROR"),
        (format_public_id("order", ORDER_ID), None),
        ("ol_0OIl", None),
    ],
    ids=["zero", "zero-text", "other-kind", "not-base58"],
)
async def test_cancel_refuses_a_bad_list_id(order_list_id: object, code: str | None) -> None:
    capture = CaptureUnary(orders_pb2.CancelOrderListResponse(order_list_id=LIST_ID))
    with patch(WRITE, capture), pytest.raises(PolyesterValidationError) as exc:
        await _service().cancel_order_list(order_list_id=order_list_id)  # type: ignore[arg-type]
    assert exc.value.code == code
    assert "order_list_id" in str(exc.value)
    assert capture.calls == 0


# --- get --------------------------------------------------------------------


def _full_list(**overrides: Any) -> orders_read_pb2.OrderList:
    fields: dict[str, Any] = {
        "order_list_id": LIST_ID,
        "client_list_id": "my-list.1",
        "symbol_id": 1,
        "created_at_ts_ns": 1_700_000_000_000_000_001,
        "updated_at_ts_ns": 1_700_000_002_000_000_002,
        "revision": 4,
        "phase": orders_pb2.PENDING_SUBMITTED,
        "drained": False,
        "working": orders_pb2.OrderListLimit(
            side=orders_pb2.BUY,
            base_qty_scaled=50_000_000,
            price_ticks=60_000 * E9,
            post_only=True,
            fee_asset=orders_pb2.QUOTE,
        ),
        "pending_oco": orders_pb2.OrderListOco(
            side=orders_pb2.SELL,
            base_qty_scaled=25_000_000,
            take_profit=orders_pb2.TakeProfitPolicy(
                trigger_price_ticks=70_000 * E9,
                child=orders_pb2.RiskExecution(
                    limit_gtc=orders_pb2.RiskLimitGtc(price_ticks=69_900 * E9)
                ),
                trigger_price_source=orders_pb2.LAST_PRICE,
            ),
            stop_loss=orders_pb2.StopLossPolicy(
                trigger_price_ticks=55_000 * E9,
                child=orders_pb2.RiskExecution(market_ioc=orders_pb2.RiskMarketIoc()),
                trigger_price_source=orders_pb2.INDEX_PRICE,
            ),
        ),
        "working_order_id": ORDER_ID,
        "take_profit_trigger_id": TP_ID,
        "stop_loss_trigger_id": SL_ID,
        "stp_mode": orders_pb2.EXPIRE_MAKER,
        "failure": orders_pb2.ERROR_CODE_INSUFFICIENT_FUNDS,
        "canceled_by_cancel_all": True,
        "funding_policy": orders_read_pb2.ON_ACTIVATION,
        "failure_stage": orders_read_pb2.LIST_ACTIVATION_REFUSED,
    }
    fields.update(overrides)
    return orders_read_pb2.OrderList(**fields)


async def _get(response: Message, catalogs: CatalogManager | None = None, **kwargs: Any) -> Any:
    capture = CaptureUnary(response)
    with patch(READ, capture):
        result = await _service(catalogs).get_order_list(**kwargs)
    return capture, result


async def test_get_by_id_maps_every_field() -> None:
    capture, got = await _get(
        orders_read_pb2.GetOrderListResponse(order_list=_full_list()),
        order_list_id=LIST_ID,
        account={"sub_account_id": SUB},
    )

    assert capture.request == orders_read_pb2.GetOrderListRequest(
        order_list_id=LIST_ID, subaccount_id=SUB
    )
    assert isinstance(got, OrderList)
    assert got.order_list_id == format_public_id("order_list", LIST_ID)
    assert got.client_list_id == "my-list.1"
    assert got.symbol_id == 1
    assert got.symbol == "BTC-USDT"
    assert got.created_ts_ns == 1_700_000_000_000_000_001
    assert got.updated_ts_ns == 1_700_000_002_000_000_002
    assert got.revision == 4
    assert got.phase == "pending_submitted"
    assert got.drained is False
    assert got.working == OrderListLimit(
        side="buy",
        qty=Quantity.from_scaled(50_000_000, scale=8, symbol="BTC-USDT", symbol_id=1),
        price=Price.from_ticks(60_000 * E9, symbol="BTC-USDT"),
        post_only=True,
        fee_asset="quote",
    )
    assert got.working.qty.as_decimal() == Quantity.from_scaled(50_000_000, scale=8).as_decimal()
    assert got.pending_order is None
    assert got.pending_oco == OrderListOco(
        side="sell",
        qty=Quantity.from_scaled(25_000_000, scale=8, symbol="BTC-USDT", symbol_id=1),
        take_profit=RiskLeg(
            trigger_price=Price.from_ticks(70_000 * E9, symbol="BTC-USDT"),
            trigger_price_source="last",
            order_type="limit",
            limit_price=Price.from_ticks(69_900 * E9, symbol="BTC-USDT"),
        ),
        stop_loss=RiskLeg(
            trigger_price=Price.from_ticks(55_000 * E9, symbol="BTC-USDT"),
            trigger_price_source="index",
            order_type="market",
        ),
    )
    assert got.working_order_id == format_public_id("order", ORDER_ID)
    assert got.pending_order_id == ""
    assert got.take_profit_trigger_id == format_public_id("trigger", TP_ID)
    assert got.stop_loss_trigger_id == format_public_id("trigger", SL_ID)
    assert got.take_profit_trigger_id.startswith("trg_")
    assert got.self_trade_prevention_mode == "expire_maker"
    assert got.failure == "insufficient_funds"
    assert got.failure_stage == "activation_refused"
    assert got.canceled_by_cancel_all is True
    assert got.funding_policy == "on_activation"


async def test_get_by_client_key_reads_an_oto_without_its_optional_fields() -> None:
    listed = orders_read_pb2.OrderList(
        order_list_id=LIST_ID,
        client_list_id="my-list.1",
        symbol_id=1,
        phase=orders_pb2.WAITING_WORKING,
        working=orders_pb2.OrderListLimit(side=orders_pb2.BUY, base_qty_scaled=1, price_ticks=E9),
        pending_order=orders_pb2.OrderListLimit(
            side=orders_pb2.SELL, base_qty_scaled=1, price_ticks=2 * E9
        ),
        working_order_id=ORDER_ID,
        pending_order_id=PENDING_ID,
    )
    capture, got = await _get(
        orders_read_pb2.GetOrderListResponse(order_list=listed), client_list_id="my-list.1"
    )

    assert capture.request == orders_read_pb2.GetOrderListRequest(client_list_id="my-list.1")
    assert got.phase == "waiting_working"
    assert got.pending_order is not None
    assert got.pending_order.side == "sell"
    assert got.pending_order.price == Price.from_ticks(2 * E9, symbol="BTC-USDT")
    assert got.pending_order.fee_asset == ""
    assert got.pending_oco is None
    assert got.pending_order_id == format_public_id("order", PENDING_ID)
    assert got.take_profit_trigger_id == ""
    assert got.stop_loss_trigger_id == ""
    assert got.self_trade_prevention_mode is None
    assert got.failure is None
    assert got.failure_stage is None
    assert got.funding_policy == ""
    assert got.created_ts_ns is None


async def test_get_reads_unknown_labels_as_numbers_and_unscaled_without_catalogs() -> None:
    listed = _full_list(symbol_id=2)
    listed.phase = 42  # type: ignore[assignment]
    listed.funding_policy = 9  # type: ignore[assignment]
    listed.failure_stage = 8  # type: ignore[assignment]
    _, got = await _get(
        orders_read_pb2.GetOrderListResponse(order_list=listed), order_list_id=LIST_ID
    )
    assert (got.phase, got.funding_policy, got.failure_stage) == ("42", "9", "8")
    # The catalogs do not list pair 2: its quantities keep their raw scaled value.
    assert got.symbol == ""
    assert got.working.qty.scaled == 50_000_000
    assert got.working.qty.scale is None


@pytest.mark.parametrize(
    "kwargs",
    [{}, {"order_list_id": LIST_ID, "client_list_id": "my-list.1"}],
    ids=["neither", "both"],
)
async def test_get_refuses_a_selector_that_is_not_exactly_one(kwargs: dict[str, Any]) -> None:
    with pytest.raises(PolyesterValidationError) as exc:
        await _get(orders_read_pb2.GetOrderListResponse(order_list=_full_list()), **kwargs)
    assert exc.value.code == "ERROR_CODE_VALIDATION_ERROR"
    assert exc.value.violations == [
        _v("selector", "required", "exactly one field is required in oneof")
    ]


@pytest.mark.parametrize(
    ("kwargs", "code"),
    [
        ({"order_list_id": 0}, "ERROR_CODE_VALIDATION_ERROR"),
        ({"order_list_id": format_public_id("trigger", TP_ID)}, None),
        ({"client_list_id": ""}, "ERROR_CODE_CLIENT_LIST_ID_INVALID"),
        ({"client_list_id": "x" * 37}, "ERROR_CODE_CLIENT_LIST_ID_INVALID"),
    ],
    ids=["zero", "trigger-id", "empty-key", "long-key"],
)
async def test_get_refuses_a_bad_selector(kwargs: dict[str, Any], code: str | None) -> None:
    capture = CaptureUnary(orders_read_pb2.GetOrderListResponse(order_list=_full_list()))
    with patch(READ, capture), pytest.raises(PolyesterValidationError) as exc:
        await _service().get_order_list(**kwargs)
    assert exc.value.code == code
    assert capture.calls == 0


async def test_get_refuses_a_reply_without_a_list_or_naming_another() -> None:
    with pytest.raises(PolyesterResponseContractError, match="missing order_list"):
        await _get(orders_read_pb2.GetOrderListResponse(), order_list_id=LIST_ID)
    with pytest.raises(PolyesterResponseContractError, match="order_list_id"):
        await _get(
            orders_read_pb2.GetOrderListResponse(order_list=_full_list()),
            order_list_id=LIST_ID + 1,
        )
    with pytest.raises(PolyesterResponseContractError, match="client_list_id"):
        await _get(
            orders_read_pb2.GetOrderListResponse(order_list=_full_list()),
            client_list_id="another",
        )


# --- list and iterate -------------------------------------------------------


async def test_list_sends_its_filters_and_returns_the_page() -> None:
    capture = CaptureUnary(
        orders_read_pb2.ListOrderListsResponse(order_lists=[_full_list()], next_page_token="next")
    )
    start = datetime(2026, 12, 1, tzinfo=UTC)
    end = datetime(2026, 12, 15, 12, 30, tzinfo=UTC)
    with patch(READ, capture):
        page = await _service().list_order_lists(
            symbol="BTC-USDT",
            phase="Failed",
            open_only=True,
            start_time=start,
            end_time=end,
            limit=500,
            page_token="tok",
            sub_account_id=SUB,
        )

    expected = orders_read_pb2.ListOrderListsRequest(
        subaccount_id=SUB,
        symbol_id=1,
        phase=orders_pb2.LIST_FAILED,
        limit=500,
        page_token="tok",
        open_only=True,
    )
    expected.start_time.FromDatetime(start)
    expected.end_time.FromDatetime(end)
    assert capture.request == expected
    assert [item.order_list_id for item in page.order_lists] == [
        format_public_id("order_list", LIST_ID)
    ]
    assert page.next_page_token == "next"


async def test_list_without_filters_sends_none() -> None:
    capture = CaptureUnary(orders_read_pb2.ListOrderListsResponse())
    with patch(READ, capture):
        page = await _service().list_order_lists(symbol_id=1)
    assert capture.request == orders_read_pb2.ListOrderListsRequest(symbol_id=1)
    assert page.order_lists == []
    assert page.next_page_token == ""


@pytest.mark.parametrize(
    ("kwargs", "match"),
    [
        ({"limit": 501}, "limit 501 is outside 0..500"),
        ({"phase": "open"}, "phase must be"),
        ({"symbol": "BTC-USDT", "symbol_id": 1}, "not both"),
        ({"symbol": " "}, "symbol"),
        ({"symbol_id": 0}, "symbol_id"),
        ({"start_time": datetime(2026, 12, 1)}, "start_time"),  # noqa: DTZ001
    ],
    ids=["limit", "phase", "symbol-and-id", "blank-symbol", "zero-symbol-id", "naive-start"],
)
async def test_list_refuses_locally_before_sending(kwargs: dict[str, Any], match: str) -> None:
    capture = CaptureUnary(orders_read_pb2.ListOrderListsResponse())
    with patch(READ, capture), pytest.raises(PolyesterValidationError, match=match):
        await _service().list_order_lists(**kwargs)
    assert capture.calls == 0


class _Pages:
    """Answers each list call with the next page, recording its request."""

    def __init__(self, *pages: orders_read_pb2.ListOrderListsResponse) -> None:
        self.pages = list(pages)
        self.requests: list[Message] = []

    async def __call__(
        self, transport: Any, client_cls: type, call: Any, request: Message, decoder: Any, **_: Any
    ) -> Any:
        clone = type(request)()
        clone.CopyFrom(request)
        self.requests.append(clone)
        return decoder(self.pages.pop(0))


async def test_iter_follows_next_page_token_with_unchanged_filters() -> None:
    pages = _Pages(
        orders_read_pb2.ListOrderListsResponse(
            order_lists=[_full_list(order_list_id=1), _full_list(order_list_id=2)],
            next_page_token="p2",
        ),
        # A page may be empty and still lead on.
        orders_read_pb2.ListOrderListsResponse(next_page_token="p3"),
        orders_read_pb2.ListOrderListsResponse(order_lists=[_full_list(order_list_id=3)]),
    )
    with patch(READ, pages):
        seen = [
            item.order_list_id
            async for item in _service().iter_order_lists(
                phase="ended", open_only=True, limit=2, symbol_id=1
            )
        ]

    assert seen == [format_public_id("order_list", n) for n in (1, 2, 3)]
    assert [request.page_token for request in pages.requests] == ["", "p2", "p3"]  # type: ignore[attr-defined]
    for request in pages.requests:
        assert isinstance(request, orders_read_pb2.ListOrderListsRequest)
        request.ClearField("page_token")
        assert request == orders_read_pb2.ListOrderListsRequest(
            symbol_id=1, phase=orders_pb2.LIST_ENDED, open_only=True, limit=2
        )
    assert pages.pages == []


async def test_iter_refuses_a_repeated_page_token() -> None:
    pages = _Pages(
        orders_read_pb2.ListOrderListsResponse(next_page_token="p2"),
        orders_read_pb2.ListOrderListsResponse(next_page_token="p2"),
    )
    with patch(READ, pages), pytest.raises(PolyesterResponseContractError, match="repeats"):
        async for _ in _service().iter_order_lists():
            pass


# --- the refusal the API answers until order lists open ---------------------


def _not_supported(status: int, connect_code: str) -> tuple[dict[str, Any], int]:
    detail = orders_pb2.ErrorDetail(code=orders_pb2.ERROR_CODE_ORDER_LIST_NOT_SUPPORTED)
    body = {
        "code": connect_code,
        "message": "order lists are not supported yet",
        "details": [
            {
                "type": "orders.v1.ErrorDetail",
                "value": base64.b64encode(detail.SerializeToString()).decode(),
            }
        ],
    }
    return body, status


@pytest.mark.parametrize(
    ("status", "connect_code"),
    [(400, "failed_precondition"), (501, "unimplemented")],
)
@pytest.mark.parametrize("op", ["create", "cancel"])
async def test_order_list_not_supported_surfaces_as_an_api_error(
    httpserver: HTTPServer, op: str, status: int, connect_code: str
) -> None:
    path = (
        "/orders.v1.OrdersService/CreateOrderList"
        if op == "create"
        else "/orders.v1.OrdersService/CancelOrderList"
    )
    body, status = _not_supported(status, connect_code)
    httpserver.expect_request(path, method="POST").respond_with_json(body, status=status)
    transport = TransportFactory(
        TransportConfig(api_url=httpserver.url_for("").rstrip("/")),
        credentials=ApiKeyCredentials(
            key_id="ak_test", private_key=Ed25519PrivateKey.generate().private_bytes_raw()
        ),
    )
    orders = AsyncOrdersService(transport, _catalogs(), None)
    try:
        with pytest.raises(PolyesterApiError) as exc:
            if op == "create":
                await orders.create_order_list(
                    symbol="BTC-USDT",
                    working={"side": "buy", "qty": "0.5", "price": "60000"},
                    pending_order={"side": "sell", "qty": "0.5", "price": "70000"},
                )
            else:
                await orders.cancel_order_list(order_list_id=LIST_ID)
    finally:
        await transport.aclose()

    assert exc.value.code == "ERROR_CODE_ORDER_LIST_NOT_SUPPORTED"
    assert len(httpserver.log) == 1


@pytest.mark.usefixtures("retry_clock")
async def test_get_resends_the_same_request_while_history_catches_up(
    httpserver: HTTPServer,
) -> None:
    path = "/orders.v1.OrdersReadService/GetOrderList"
    for _ in range(2):
        httpserver.expect_oneshot_request(path, method="POST").respond_with_json(
            {"code": "unavailable", "message": "history is catching up"}, status=503
        )
    httpserver.expect_oneshot_request(path, method="POST").respond_with_data(
        orders_read_pb2.GetOrderListResponse(order_list=_full_list()).SerializeToString(),
        content_type="application/proto",
    )
    transport = TransportFactory(
        TransportConfig(api_url=httpserver.url_for("").rstrip("/")),
        credentials=ApiKeyCredentials(
            key_id="ak_test", private_key=Ed25519PrivateKey.generate().private_bytes_raw()
        ),
    )
    try:
        got = await AsyncOrdersService(transport, _catalogs(), None).get_order_list(
            order_list_id=LIST_ID
        )
    finally:
        await transport.aclose()

    assert got.order_list_id == format_public_id("order_list", LIST_ID)
    assert len(httpserver.log) == 3
    assert {request.data for request, _ in httpserver.log} == {
        orders_read_pb2.GetOrderListRequest(order_list_id=LIST_ID).SerializeToString()
    }
