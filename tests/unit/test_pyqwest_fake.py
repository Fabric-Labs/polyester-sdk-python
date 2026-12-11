"""The pyqwest fake transport the tests answer HTTP requests with."""

from __future__ import annotations

import asyncio
from collections.abc import AsyncIterator

import pyqwest
import pytest

from tests.pyqwest_fake import FakeRequest, FakeTransport, fake_client, response


async def test_the_handler_sees_the_request_and_its_answer_is_returned() -> None:
    transport = FakeTransport(lambda request: response(200, json={"token": "t"}))
    client = pyqwest.Client(transport)
    async with client.stream(
        "POST", "https://api.example.test/v1/rt/token?x=1", headers={"a": "b"}, content=b"{}"
    ) as answer:
        body = b"".join([bytes(chunk) async for chunk in answer.content])
    assert (answer.status, body) == (200, b'{"token": "t"}')
    assert answer.headers["content-type"] == "application/json"
    assert answer.headers["content-length"] == str(len(body))
    [seen] = transport.requests
    assert (seen.method, seen.host, seen.target, seen.content) == (
        "POST",
        "api.example.test",
        "/v1/rt/token?x=1",
        b"{}",
    )
    assert seen.headers["a"] == "b"


async def test_an_async_handler_may_stream_a_body_and_cut_it_short() -> None:
    async def body() -> AsyncIterator[bytes]:
        yield b"partial"
        await asyncio.sleep(0)
        raise pyqwest.ReadError("cut short")

    async def handler(request: FakeRequest) -> pyqwest.Response:
        return response(503, content=body(), headers={"Retry-After": "3"})

    async with fake_client(handler).stream("GET", "https://api.example.test/") as answer:
        assert (answer.status, answer.headers["retry-after"]) == (503, "3")
        assert "content-length" not in answer.headers
        with pytest.raises(pyqwest.ReadError):
            async for _ in answer.content:
                pass


async def test_a_handler_may_refuse_the_connection() -> None:
    def refuse(request: FakeRequest) -> pyqwest.Response:
        raise ConnectionError("connection refused")

    with pytest.raises(ConnectionError, match="connection refused"):
        await fake_client(refuse).get("https://api.example.test/")
