"""A call that gets no complete HTTP answer fails with PolyesterTransportError.

PolyesterServerError is for an HTTP error answer only: a connection refused or
reset, or a success answer whose body is cut short, is no answer at all.
"""

from __future__ import annotations

import asyncio
from collections.abc import AsyncIterator, Callable

import pyqwest
import pytest

from polyester import AsyncPolyester
from polyester.errors import (
    PolyesterServerError,
    PolyesterTimeoutError,
    PolyesterTransportError,
    is_retryable_error,
    mutation_outcome_unknown,
)
from polyester.transport import _ConnectHTTPClient
from tests.pyqwest_fake import FakeRequest, fake_client, response


async def _cut_short() -> AsyncIterator[bytes]:
    yield b'{"symbols":'
    await asyncio.sleep(0)
    raise pyqwest.ReadError("connection reset while reading the body")


def _refuse(request: FakeRequest) -> pyqwest.Response:
    raise ConnectionRefusedError(61, "Connection refused")


def _reset(request: FakeRequest) -> pyqwest.Response:
    raise ConnectionResetError(54, "Connection reset by peer")


def _body_cut_short(request: FakeRequest) -> pyqwest.Response:
    return response(200, content=_cut_short(), headers={"content-type": "application/json"})


async def _fail(handler: Callable[[FakeRequest], pyqwest.Response]) -> BaseException:
    client = AsyncPolyester(
        api_url="https://api.example.test", ws_url="ws://127.0.0.1:9/unused", hydrate_catalogs=False
    )
    http = fake_client(handler)
    client._transport._connect_http = _ConnectHTTPClient(http, signed=http)
    try:
        with pytest.raises(PolyesterTransportError) as info:
            await client.market_data.get_spot_config()
        return info.value
    finally:
        await client.aclose()


@pytest.mark.asyncio
@pytest.mark.parametrize(
    "handler",
    [
        pytest.param(_refuse, id="connection-refused"),
        pytest.param(_reset, id="connection-reset"),
        pytest.param(_body_cut_short, id="success-body-cut-short"),
    ],
)
async def test_no_complete_answer_is_a_transport_error(handler) -> None:
    error = await _fail(handler)
    assert type(error) is PolyesterTransportError
    assert error.status_code is None
    assert not is_retryable_error(error)
    assert mutation_outcome_unknown(error)


@pytest.mark.asyncio
async def test_an_http_error_answer_stays_a_server_error() -> None:
    error = await _fail(lambda request: response(503))
    assert type(error) is PolyesterServerError
    assert error.status_code == 503


@pytest.mark.asyncio
async def test_a_connect_timeout_stays_a_timeout() -> None:
    def time_out(request: FakeRequest) -> pyqwest.Response:
        raise pyqwest.ConnectTimeout("connect timed out")

    error = await _fail(time_out)
    assert type(error) is PolyesterTimeoutError
