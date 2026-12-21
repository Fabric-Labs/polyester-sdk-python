"""A GTD order's ``expires_at`` is sent to the nanosecond the caller wrote.

The 1-second to 30-day window is checked on the time as a ``datetime``
(microseconds), but the ``Timestamp`` sent keeps the caller's own fraction,
up to the 9 digits it holds, as the API stores it and as order reads return
it. An offset other than ``Z`` is converted to UTC, and the fraction kept. A
fraction of more than 9 digits names no ``Timestamp`` and is refused before
sending. Every path that sends an order's ``expires_at`` does so: create,
preview and batch create, async and sync, the ``polyester.pure`` builder and
:func:`~polyester.codecs.orders.parse_gtd_expire_at`.
"""

from __future__ import annotations

from collections.abc import Callable
from datetime import UTC, datetime, timedelta, timezone
from typing import Any

import pytest
from google.protobuf.timestamp_pb2 import Timestamp
from pytest_httpserver import HTTPServer
from werkzeug import Request

from polyester import Polyester
from polyester.codecs.orders import parse_gtd_expire_at
from polyester.errors import PolyesterServerError, PolyesterValidationError
from polyester.gen.orders.v1 import orders_pb2
from polyester.models import CreateOrderRequest
from polyester.pure import polyester as pure
from tests.unit.test_time_parameter_types import (
    _CREDS,
    _ORDER,
    _ORDER_CALLS,
    _SPOT_CONFIG,
    _async_orders_client,
    _recording,
)

PLUS_TWO = timezone(timedelta(hours=2))

ASYNC_CALLS: dict[str, Callable[[Any, Any], Any]] = {
    **_ORDER_CALLS,
    "preview keywords": lambda c, v: c.orders.preview(**_ORDER, expires_at=v),
    "preview CreateOrderRequest": lambda c, v: c.orders.preview(
        CreateOrderRequest(**_ORDER, expires_at=v)
    ),
}
SYNC_CALLS: dict[str, Callable[[Any, Any], Any]] = {
    "create": lambda c, v: c.orders.create(**_ORDER, expires_at=v),
    "preview": lambda c, v: c.orders.preview(**_ORDER, expires_at=v),
    "batch_create": lambda c, v: c.orders.batch_create(
        items=[{**_ORDER, "expires_at": v}], request_id="batch-1"
    ),
}


def _expiry() -> datetime:
    """A whole second a day from now, in UTC."""
    return (datetime.now(UTC) + timedelta(days=1)).replace(microsecond=0)


# (fraction written, nanos sent)
FRACTIONS = [
    ("123456789", 123_456_789),
    ("1234567", 123_456_700),
    ("000000001", 1),
    ("12", 120_000_000),
    ("", 0),
]


def _text(expiry: datetime, fraction: str, zone: timezone = UTC) -> str:
    local = expiry.astimezone(zone).replace(tzinfo=None).isoformat()
    suffix = "Z" if zone is UTC else expiry.astimezone(zone).isoformat()[-6:]
    return local + (f".{fraction}" if fraction else "") + suffix


def _intent(request: Request) -> orders_pb2.OrderIntent:
    body = request.get_data()
    if request.path.endswith("/BatchCreateOrders"):
        return orders_pb2.BatchCreateOrdersRequest.FromString(body).items[0]
    if request.path.endswith("/PreviewOrder"):
        return orders_pb2.PreviewOrderRequest.FromString(body).order
    return orders_pb2.CreateOrderRequest.FromString(body).order


def _sent(seen: list[Request]) -> Timestamp:
    assert len(seen) == 1
    return _intent(seen[0]).limit_gtd.expire_at


@pytest.mark.parametrize("zone", [UTC, PLUS_TWO], ids=["Z", "+02:00"])
@pytest.mark.parametrize(("fraction", "nanos"), FRACTIONS)
@pytest.mark.parametrize("call", list(ASYNC_CALLS))
async def test_async_paths_send_every_digit(
    httpserver: HTTPServer, call: str, fraction: str, nanos: int, zone: timezone
) -> None:
    seen = _recording(httpserver)
    expiry = _expiry()
    async with _async_orders_client(httpserver) as client:
        with pytest.raises(PolyesterServerError):
            await ASYNC_CALLS[call](client, _text(expiry, fraction, zone))
    sent = _sent(seen)
    assert (sent.seconds, sent.nanos) == (int(expiry.timestamp()), nanos)


@pytest.mark.parametrize(("fraction", "nanos"), FRACTIONS)
@pytest.mark.parametrize("call", list(SYNC_CALLS))
def test_sync_paths_send_every_digit(
    httpserver: HTTPServer, call: str, fraction: str, nanos: int
) -> None:
    seen = _recording(httpserver)
    expiry = _expiry()
    with Polyester(
        api_url=httpserver.url_for("").rstrip("/"),
        api_key_id=_CREDS.key_id,
        api_private_key=_CREDS.private_key,
        hydrate_catalogs=False,
    ) as client:
        client.catalogs.hydrate_spot_config(_SPOT_CONFIG)
        with pytest.raises(PolyesterServerError):
            SYNC_CALLS[call](client, _text(expiry, fraction))
    sent = _sent(seen)
    assert (sent.seconds, sent.nanos) == (int(expiry.timestamp()), nanos)


@pytest.mark.parametrize("zone", [UTC, PLUS_TWO], ids=["Z", "+02:00"])
@pytest.mark.parametrize(("fraction", "nanos"), FRACTIONS)
def test_the_pure_builder_and_the_codec_keep_every_digit(
    fraction: str, nanos: int, zone: timezone
) -> None:
    expiry = _expiry()
    text = _text(expiry, fraction, zone)
    pair = {"symbol": "BTC-USDT", "symbolId": 1, "baseQuantityScale": 8, "quoteQuantityScale": 6}
    built = pure.orders.create(
        pure.market(pair),
        side="buy",
        order_type="limit",
        tif="gtd",
        qty="0.01",
        price="60000",
        expires_at=text,
        now=datetime.now(UTC),
    )
    sent = Timestamp()
    sent.FromJsonString(built["order"]["limitGtd"]["expireAt"])
    assert (sent.seconds, sent.nanos) == (int(expiry.timestamp()), nanos)
    parsed = parse_gtd_expire_at(text)
    assert (parsed.seconds, parsed.nanos) == (int(expiry.timestamp()), nanos)


@pytest.mark.parametrize("call", list(ASYNC_CALLS))
async def test_more_than_nine_digits_are_refused_before_sending(
    httpserver: HTTPServer, call: str
) -> None:
    seen = _recording(httpserver)
    refusal = r"^expires_at must be an RFC3339 UTC timestamp$"
    if call.startswith("batch_create"):
        refusal = refusal.replace("^", r"^items\[0\]: ", 1)
    async with _async_orders_client(httpserver) as client:
        with pytest.raises(PolyesterValidationError, match=refusal):
            await ASYNC_CALLS[call](client, _text(_expiry(), "1234567891"))
    assert seen == []
