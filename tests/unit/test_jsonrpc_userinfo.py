"""A JSON-RPC URL's userinfo is sent as Basic auth, and never printed.

pyqwest neither turns a URL's userinfo into Basic auth nor keeps it out of
its errors, which name the URL they requested. The client requests the URL
without its userinfo, sends the userinfo as ``Authorization: Basic``, and
redacts pyqwest's errors as every SDK error's URL is.
"""

from __future__ import annotations

import base64
import json
import socket

import pytest
from pytest_httpserver import HTTPServer
from werkzeug import Request, Response

from polyester.chain.rpc import JsonRpcClient

FAKE_PASSWORD = "fake-rpc-password-marker"


def _closed_port() -> int:
    with socket.socket() as probe:
        probe.bind(("127.0.0.1", 0))
        return int(probe.getsockname()[1])


def _assert_chain_names_no_userinfo(error: BaseException | None) -> None:
    while error is not None:
        for rendered in (str(error), repr(error), repr(getattr(error, "__dict__", {}))):
            assert FAKE_PASSWORD not in rendered, rendered
            assert "fake-user" not in rendered, rendered
        error = error.__cause__ or error.__context__


def test_a_refused_connection_names_no_userinfo() -> None:
    client = JsonRpcClient(f"http://fake-user:{FAKE_PASSWORD}@127.0.0.1:{_closed_port()}/")
    with pytest.raises(ConnectionError) as caught:
        client.request("eth_chainId")
    _assert_chain_names_no_userinfo(caught.value)


async def test_an_async_refused_connection_names_no_userinfo() -> None:
    client = JsonRpcClient(f"http://fake-user:{FAKE_PASSWORD}@127.0.0.1:{_closed_port()}/")
    with pytest.raises(ConnectionError) as caught:
        await client.arequest("eth_chainId")
    _assert_chain_names_no_userinfo(caught.value)


@pytest.mark.parametrize("sync", [True, False], ids=["sync", "async"])
async def test_userinfo_is_sent_as_basic_auth(httpserver: HTTPServer, sync: bool) -> None:
    seen: list[Request] = []

    def handler(request: Request) -> Response:
        seen.append(request)
        body = json.dumps({"jsonrpc": "2.0", "id": request.get_json()["id"], "result": "0x1"})
        return Response(body, content_type="application/json")

    httpserver.expect_request("/rpc", method="POST").respond_with_handler(handler)
    url = httpserver.url_for("/rpc").replace("://", f"://fake%3Auser:{FAKE_PASSWORD}@", 1)
    client = JsonRpcClient(url, timeout=5.0)
    result = client.request("eth_chainId") if sync else await client.arequest("eth_chainId")
    assert result == "0x1"
    [request] = seen
    pair = f"fake:user:{FAKE_PASSWORD}".encode()
    assert request.headers["Authorization"] == "Basic " + base64.b64encode(pair).decode()
    assert request.headers["Content-Type"] == "application/json"
