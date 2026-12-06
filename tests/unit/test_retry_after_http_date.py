"""``Retry-After`` in either form RFC 9110 allows: delta-seconds or an HTTP-date.

A date in the future asks for the delay until that date, a date now or past for
no delay (retry now, which is not the same as no header), and a missing or
unparsable header for none at all. The wall clock the date is read against is
``polyester._answer._now``, fixed here so every delay is exact.
"""

from __future__ import annotations

import json
from email.utils import formatdate
from typing import TYPE_CHECKING

import httpx
import pytest
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey
from pytest_httpserver import HTTPServer

from polyester import _answer
from polyester._answer import retry_after_from_headers
from polyester.auth import ApiKeyCredentials
from polyester.codecs.scalars import format_id
from polyester.errors import (
    PolyesterRateLimitError,
    PolyesterRealtimeError,
    PolyesterServerError,
)
from polyester.realtime.auth import fetch_rt_token
from polyester.services.market_data import AsyncMarketDataService
from polyester.transport import TransportConfig, TransportFactory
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
    headers = httpx.Headers({} if value is None else {"Retry-After": value})
    assert retry_after_from_headers(headers) == expected


@pytest.mark.parametrize(
    "value",
    ["soon", "Sun, 06 Dec 2026 25:99:99 GMT", "", "-5", "nan", "inf"],
)
def test_unparsable_retry_after_asks_for_no_delay(value: str) -> None:
    assert retry_after_from_headers(httpx.Headers({"Retry-After": value})) is None


def test_current_date_asks_for_no_delay() -> None:
    assert retry_after_from_headers(httpx.Headers({"Retry-After": _date(0)})) == 0.0


def test_unparsable_retry_after_still_falls_back_to_the_millisecond_header() -> None:
    headers = httpx.Headers({"Retry-After": "soon", "Retry-After-Ms": "1500"})
    assert retry_after_from_headers(headers) == 1.5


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
async def test_get_trigger_retries_a_past_date_at_once(
    httpserver: HTTPServer, retry_clock: RetryClock, path: str
) -> None:
    # A past date asks for no delay: the read retries after its own first
    # backoff step, as for ``Retry-After: 0``.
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

    def handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(
            503,
            content=b'{"code":"AUTH_TEMPORARILY_UNAVAILABLE","status":503}',
            headers={} if value is None else {"Retry-After": value},
        )

    creds = ApiKeyCredentials(
        key_id="ak_test", private_key=Ed25519PrivateKey.generate().private_bytes_raw()
    )
    async with httpx.AsyncClient(transport=httpx.MockTransport(handler), timeout=2.0) as http:
        with pytest.raises(PolyesterRealtimeError) as raised:
            await fetch_rt_token(
                http, creds, url="https://api.example.test/v1/rt/token", label="token"
            )
    assert raised.value.status_code == 503
    assert raised.value.retry_after == expected
