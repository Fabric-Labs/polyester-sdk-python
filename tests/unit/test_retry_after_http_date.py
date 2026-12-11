"""``Retry-After`` in either form RFC 9110 allows: delta-seconds or an HTTP-date.

A date in the future asks for the delay until that date, a date now or past for
no delay (retry now, which is not the same as no header), and a missing or
unparsable header for none: ``Retry-After-Ms`` and ``Grpc-Retry-Pushback-Ms``
answer then, and without them there is no delay at all. A date is read after
those headers, since it depends on the client's clock. The wall clock the date
is read against is ``polyester._answer._now``, fixed here so every delay is
exact.
"""

from __future__ import annotations

import base64
import json
from email.utils import formatdate
from typing import TYPE_CHECKING

import pyqwest
import pytest
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey
from pytest_httpserver import HTTPServer
from websockets.datastructures import Headers as WsHeaders
from websockets.exceptions import InvalidStatus
from websockets.http11 import Response

from polyester import _answer
from polyester._answer import refused_upgrade, retry_after_from_headers
from polyester.auth import ApiKeyCredentials
from polyester.chain.rpc import JsonRpcClient, JsonRpcHttpError
from polyester.codecs.scalars import format_id
from polyester.errors import (
    PolyesterRateLimitError,
    PolyesterRealtimeError,
    PolyesterServerError,
)
from polyester.gen.polyester.ratelimit.v1 import types_pb2
from polyester.realtime.auth import fetch_rt_token
from polyester.services.market_data import AsyncMarketDataService
from polyester.transport import TransportConfig, TransportFactory
from tests.hardening_support import HttpScript, MockHttpServer, ParsedRequest
from tests.pyqwest_fake import FakeRequest, fake_http
from tests.pyqwest_fake import response as fake_response
from tests.unit.test_trigger_read_retry import (
    GET_PATH,
    TRIGGER_ID,
    _service,
    _trigger_response,
)

if TYPE_CHECKING:
    from tests.conftest import RetryClock

# Sun, 06 Dec 2026 15:10:20 GMT
NOW = 1796569820.0
SPOT_CONFIG_PATH = "/marketdata.v1.MarketDataService/GetSpotConfig"


def _date(offset: float) -> str:
    return formatdate(NOW + offset, usegmt=True)


@pytest.fixture(autouse=True)
def _fixed_now(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(_answer, "_now", lambda: NOW)


def test_fixed_now_is_the_documented_date() -> None:
    assert _date(0) == "Sun, 06 Dec 2026 15:10:20 GMT"


# header value (None: no header) -> retry_after
FORMS = {
    "delta": ("30", 30.0),
    "future-date": (_date(30), 30.0),
    "past-date": (_date(-30), 0.0),
    "none": (None, None),
}


@pytest.mark.parametrize("form", list(FORMS))
def test_retry_after_from_headers_reads_both_forms(form: str) -> None:
    value, expected = FORMS[form]
    headers = pyqwest.Headers({} if value is None else {"Retry-After": value})
    assert retry_after_from_headers(headers) == expected


@pytest.mark.parametrize(
    "value",
    ["soon", "Sun, 06 Dec 2026 25:99:99 GMT", "", "-5", "nan", "inf"],
)
def test_unparsable_retry_after_asks_for_no_delay(value: str) -> None:
    assert retry_after_from_headers(pyqwest.Headers({"Retry-After": value})) is None


def test_current_date_asks_for_no_delay() -> None:
    assert retry_after_from_headers(pyqwest.Headers({"Retry-After": _date(0)})) == 0.0


def test_a_date_with_an_unknown_zone_reads_as_gmt() -> None:
    # ``-0000`` (RFC 5322: the zone is unknown) parses to a date without a
    # zone; an HTTP-date is always GMT, so it reads as one.
    value = _date(30).replace("GMT", "-0000")
    assert value == "Sun, 06 Dec 2026 15:10:50 -0000"
    assert retry_after_from_headers(pyqwest.Headers({"Retry-After": value})) == 30.0


def test_unparsable_retry_after_still_falls_back_to_the_millisecond_header() -> None:
    headers = pyqwest.Headers({"Retry-After": "soon", "Retry-After-Ms": "1500"})
    assert retry_after_from_headers(headers) == 1.5


# A date depends on this machine's clock agreeing with the server's, so it is
# read last, after every header that does not: here the client runs a second
# ahead, and a date one second "in the past" must not override 1000 ms.
@pytest.mark.parametrize(
    ("headers", "expected"),
    [
        ({"Retry-After": _date(-1), "Retry-After-Ms": "1000"}, 1.0),
        ({"Retry-After": _date(30), "Retry-After-Ms": "1000"}, 1.0),
        ({"Retry-After": _date(30), "Grpc-Retry-Pushback-Ms": "1500"}, 1.5),
        ({"Retry-After": _date(30)}, 30.0),
        ({"Retry-After": "2", "Retry-After-Ms": "1000"}, 2.0),
        ({"Retry-After-Ms": "1000", "Grpc-Retry-Pushback-Ms": "1500"}, 1.0),
        ({"Retry-After": "-5", "Retry-After-Ms": "1000"}, 1.0),
    ],
    ids=[
        "past-date-then-ms",
        "future-date-then-ms",
        "date-then-pushback",
        "date-alone",
        "numeric-before-ms",
        "ms-before-pushback",
        "invalid-numeric-then-ms",
    ],
)
def test_a_date_comes_after_every_clock_independent_header(
    headers: dict[str, str], expected: float
) -> None:
    assert retry_after_from_headers(pyqwest.Headers(headers)) == expected


@pytest.mark.parametrize("path", ["http", "connect"])
async def test_an_answer_with_a_date_and_milliseconds_asks_for_the_milliseconds(
    httpserver: HTTPServer, path: str
) -> None:
    body, content_type, _ = ANSWERS[(503, path)]
    httpserver.expect_request(SPOT_CONFIG_PATH, method="POST").respond_with_data(
        json.dumps(body),
        status=503,
        content_type=content_type,
        headers={"Retry-After": _date(-1), "Retry-After-Ms": "1000"},
    )
    transport = TransportFactory(TransportConfig(api_url=httpserver.url_for("").rstrip("/")))
    try:
        with pytest.raises(PolyesterServerError) as raised:
            await AsyncMarketDataService(transport).get_spot_config()
    finally:
        await transport.aclose()
    assert raised.value.retry_after == 1.0


async def test_a_rate_limit_detail_still_comes_before_a_date(httpserver: HTTPServer) -> None:
    detail = types_pb2.RateLimitDetail(reason=types_pb2.QUOTA_EXCEEDED, retry_after_ms=1409)
    httpserver.expect_request(SPOT_CONFIG_PATH, method="POST").respond_with_data(
        json.dumps(
            {
                "code": "resource_exhausted",
                "message": "rate limit exceeded",
                "details": [
                    {
                        "type": "polyester.ratelimit.v1.RateLimitDetail",
                        "value": base64.b64encode(detail.SerializeToString()).decode(),
                    }
                ],
            }
        ),
        status=429,
        content_type="application/json",
        headers={"Retry-After": _date(30)},
    )
    transport = TransportFactory(TransportConfig(api_url=httpserver.url_for("").rstrip("/")))
    try:
        with pytest.raises(PolyesterRateLimitError) as raised:
            await AsyncMarketDataService(transport).get_spot_config()
    finally:
        await transport.aclose()
    assert raised.value.retry_after == 1.409


# --- 429 and 503 through the HTTP and the Connect answer paths ---------------------------------

# (status, path) -> (body, content type, error class)
ANSWERS = {
    # A REST problem the gateway answers instead of a Connect error.
    (429, "http"): (
        {"status": 429, "code": "RATE_LIMIT_EXCEEDED", "detail": "slow down"},
        "application/problem+json",
        PolyesterRateLimitError,
    ),
    (503, "http"): (
        {"status": 503, "code": "UNAVAILABLE", "detail": "try again later"},
        "application/problem+json",
        PolyesterServerError,
    ),
    # A Connect error, its delay in the answer's metadata.
    (429, "connect"): (
        {"code": "resource_exhausted", "message": "RATE_LIMIT_EXCEEDED"},
        "application/json",
        PolyesterRateLimitError,
    ),
    (503, "connect"): (
        {"code": "unavailable", "message": "try again later"},
        "application/json",
        PolyesterServerError,
    ),
}


@pytest.mark.parametrize("form", list(FORMS))
@pytest.mark.parametrize("path", ["http", "connect"])
@pytest.mark.parametrize("status", [429, 503])
async def test_error_carries_the_retry_after_in_either_form(
    httpserver: HTTPServer, status: int, path: str, form: str
) -> None:
    body, content_type, kind = ANSWERS[(status, path)]
    value, expected = FORMS[form]
    httpserver.expect_request(SPOT_CONFIG_PATH, method="POST").respond_with_data(
        json.dumps(body),
        status=status,
        content_type=content_type,
        headers=None if value is None else {"Retry-After": value},
    )
    transport = TransportFactory(TransportConfig(api_url=httpserver.url_for("").rstrip("/")))
    try:
        with pytest.raises(kind) as raised:
            await AsyncMarketDataService(transport).get_spot_config()
    finally:
        await transport.aclose()
    assert raised.value.status_code == status
    assert raised.value.retry_after == expected


# --- a safe read's retry: GetTrigger answering unavailable -------------------------------------


def _unavailable(httpserver: HTTPServer, path: str, retry_after: str) -> None:
    if path == "http":
        httpserver.expect_oneshot_request(GET_PATH, method="POST").respond_with_json(
            {"status": 503, "code": "UNAVAILABLE", "detail": "catching up"},
            status=503,
            content_type="application/problem+json",
            headers={"Retry-After": retry_after},
        )
    else:
        httpserver.expect_oneshot_request(GET_PATH, method="POST").respond_with_json(
            {"code": "unavailable", "message": "catching up"},
            status=503,
            headers={"Retry-After": retry_after},
        )


async def _get_trigger(httpserver: HTTPServer) -> None:
    triggers, transport = _service(httpserver)
    try:
        await triggers.get(trigger_id=format_id(TRIGGER_ID))
    finally:
        await transport.aclose()


@pytest.mark.parametrize("path", ["http", "connect"])
@pytest.mark.parametrize("value", ["10", _date(10)], ids=["delta", "date"])
async def test_get_trigger_returns_the_503_when_its_delay_is_past_the_budget(
    httpserver: HTTPServer, retry_clock: RetryClock, path: str, value: str
) -> None:
    _unavailable(httpserver, path, value)
    httpserver.expect_oneshot_request(GET_PATH, method="POST").respond_with_data(
        _trigger_response(), content_type="application/proto"
    )
    with pytest.raises(PolyesterServerError) as raised:
        await _get_trigger(httpserver)
    assert raised.value.retry_after == 10.0
    assert retry_clock.waits == []
    assert len(httpserver.log) == 1


@pytest.mark.parametrize("path", ["http", "connect"])
@pytest.mark.parametrize("value", ["1", _date(1)], ids=["delta", "date"])
async def test_get_trigger_waits_a_delay_within_the_budget(
    httpserver: HTTPServer, retry_clock: RetryClock, path: str, value: str
) -> None:
    _unavailable(httpserver, path, value)
    httpserver.expect_oneshot_request(GET_PATH, method="POST").respond_with_data(
        _trigger_response(), content_type="application/proto"
    )
    await _get_trigger(httpserver)
    assert retry_clock.waits == [1.0]
    assert len(httpserver.log) == 2


@pytest.mark.parametrize("path", ["http", "connect"])
async def test_get_trigger_retries_a_past_date_after_its_first_backoff(
    httpserver: HTTPServer, retry_clock: RetryClock, path: str
) -> None:
    # A past date asks for a zero minimum wait: the read retries after its own
    # first backoff step, as for ``Retry-After: 0``.
    _unavailable(httpserver, path, _date(-30))
    httpserver.expect_oneshot_request(GET_PATH, method="POST").respond_with_data(
        _trigger_response(), content_type="application/proto"
    )
    await _get_trigger(httpserver)
    assert retry_clock.waits == [0.025]
    assert len(httpserver.log) == 2


# --- the realtime token answer, read by its own HTTP client -------------------------------------


@pytest.mark.parametrize("form", list(FORMS))
async def test_realtime_token_refusal_carries_the_retry_after_in_either_form(form: str) -> None:
    value, expected = FORMS[form]

    def handler(request: FakeRequest) -> pyqwest.Response:
        return fake_response(
            503,
            content=b'{"code":"AUTH_TEMPORARILY_UNAVAILABLE","status":503}',
            headers={} if value is None else {"Retry-After": value},
        )

    creds = ApiKeyCredentials(
        key_id="ak_test", private_key=Ed25519PrivateKey.generate().private_bytes_raw()
    )
    async with fake_http(handler, timeout=2.0) as http:
        with pytest.raises(PolyesterRealtimeError) as raised:
            await fetch_rt_token(
                http, creds, url="https://api.example.test/v1/rt/token", label="token"
            )
    assert raised.value.status_code == 503
    assert raised.value.retry_after == expected


# --- a refused WebSocket upgrade and a JSON-RPC endpoint's failed answer ------------------------


def test_refused_upgrade_reads_a_date() -> None:
    refused = InvalidStatus(
        Response(503, "Service Unavailable", WsHeaders({"Retry-After": _date(30)}), b"")
    )
    error = refused_upgrade(refused, "private WebSocket connection failed")
    assert isinstance(error, PolyesterRealtimeError)
    assert (error.status_code, error.retry_after) == (503, 30.0)


async def test_jsonrpc_failed_answer_reads_a_date() -> None:
    async def handler(req: ParsedRequest) -> HttpScript:
        return HttpScript.raw(
            503, headers=[("Retry-After", _date(30)), ("Content-Length", "4")], body=b"busy"
        )

    http = await MockHttpServer.spawn(handler)
    try:
        with pytest.raises(JsonRpcHttpError) as raised:
            await JsonRpcClient(http.base_url, timeout=2.0).arequest("eth_chainId")
    finally:
        await http.aclose()
    assert (raised.value.status_code, raised.value.retry_after) == (503, 30.0)
