"""No SDK error, traceback or repr prints an endpoint URL's credential.

Hosted RPC providers put their key in the URL's path (``/v2/<key>``), others in
the query (``?apikey=``) or the userinfo, and a fragment may hold one too. An
endpoint URL is printed with its scheme, host and port only: in an error's
message, in the full formatted traceback with every cause, and in the repr of
the client and of the environment that holds it.
"""

from __future__ import annotations

import re
import socket
import traceback
from dataclasses import replace

import pytest
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey
from pytest_httpserver import HTTPServer

from polyester import AsyncPolyester
from polyester._redact import redact_text, register_endpoint, url_for_error
from polyester.chain import (
    POLYESTER_DEVNET_ENVIRONMENT,
    PolyesterChainEnvironment,
    PolyesterSmartAccount,
)
from polyester.chain.rpc import JsonRpcClient
from polyester.errors import PolyesterError
from polyester.transport import TransportConfig

SECRET = "fake-endpoint-secret-marker"
_OWNER_KEY = "0x" + "4f" * 32  # throwaway test key

# Each way an endpoint URL carries a credential, as a function of its origin.
_LEAKY_URLS = {
    "path key": lambda origin: f"{origin}/v2/{SECRET}",
    "query key": lambda origin: f"{origin}/rpc?apikey={SECRET}",
    "userinfo": lambda origin: origin.replace("://", f"://fake-user:{SECRET}@", 1) + "/rpc",
    "fragment": lambda origin: f"{origin}/rpc#{SECRET}",
}


def _environment(url: str) -> PolyesterChainEnvironment:
    """The devnet environment with every endpoint at ``url``, unvalidated, as a
    caller may build one."""
    base = POLYESTER_DEVNET_ENVIRONMENT
    return replace(
        base,
        api_url=url,
        websocket_url=url.replace("http", "ws", 1),
        rpc_url=url,
        account_abstraction=replace(base.account_abstraction, bundler_url=url, paymaster_url=url),
    )


def _closed_port() -> int:
    with socket.socket() as probe:
        probe.bind(("127.0.0.1", 0))
        return int(probe.getsockname()[1])


def _assert_prints_no_secret(error: BaseException) -> None:
    rendered = "".join(traceback.format_exception(error))
    assert SECRET not in rendered, rendered
    current: BaseException | None = error
    while current is not None:
        for text in (str(current), repr(current), repr(getattr(current, "__dict__", {}))):
            assert SECRET not in text, text
        current = current.__cause__ or current.__context__


@pytest.mark.parametrize("kind", sorted(_LEAKY_URLS))
@pytest.mark.parametrize("sync", [True, False], ids=["sync", "async"])
async def test_an_unreachable_rpc_prints_no_credential(kind: str, sync: bool) -> None:
    origin = f"http://127.0.0.1:{_closed_port()}"
    client = JsonRpcClient(_LEAKY_URLS[kind](origin), timeout=5.0)
    with pytest.raises(ConnectionError) as caught:
        if sync:
            client.request("eth_chainId")
        else:
            await client.arequest("eth_chainId")
    _assert_prints_no_secret(caught.value)
    assert origin in str(caught.value)


@pytest.mark.parametrize("kind", sorted(_LEAKY_URLS))
@pytest.mark.parametrize("sync", [True, False], ids=["sync", "async"])
async def test_an_rpc_http_error_prints_no_credential(
    httpserver: HTTPServer, kind: str, sync: bool
) -> None:
    httpserver.expect_request("/v2/" + SECRET).respond_with_data("", status=503)
    httpserver.expect_request("/rpc").respond_with_data("", status=503)
    origin = httpserver.url_for("/").rstrip("/")
    client = JsonRpcClient(_LEAKY_URLS[kind](origin), timeout=5.0)
    with pytest.raises(Exception) as caught:
        if sync:
            client.request("eth_chainId")
        else:
            await client.arequest("eth_chainId")
    _assert_prints_no_secret(caught.value)
    assert str(caught.value) == f"json-rpc answered HTTP 503 ({origin})"


@pytest.mark.parametrize("kind", sorted(_LEAKY_URLS))
def test_a_smart_account_call_on_an_unreachable_rpc_prints_no_credential(kind: str) -> None:
    origin = f"http://127.0.0.1:{_closed_port()}"
    environment = _environment(_LEAKY_URLS[kind](origin))
    account = PolyesterSmartAccount(owner_private_key=_OWNER_KEY, environment=environment)
    with pytest.raises(Exception) as caught:
        account.is_deployed()
    _assert_prints_no_secret(caught.value)


@pytest.mark.parametrize("kind", sorted(_LEAKY_URLS))
def test_client_and_environment_reprs_print_no_credential(kind: str) -> None:
    url = _LEAKY_URLS[kind]("https://rpc.example.test:8443")
    environment = _environment(url)
    account = PolyesterSmartAccount(owner_private_key=_OWNER_KEY, environment=environment)
    for shown in (
        repr(environment),
        repr(environment.account_abstraction),
        repr(account),
        repr(JsonRpcClient(url)),
        repr(TransportConfig(api_url=url)),
    ):
        assert SECRET not in shown, shown
    assert "rpc_url='https://rpc.example.test:8443'" in repr(environment)
    assert "bundler_url='https://rpc.example.test:8443'" in repr(environment)
    assert repr(TransportConfig(api_url=url)).startswith(
        "TransportConfig(api_url='https://rpc.example.test:8443',"
    )
    # The URLs themselves are kept as given.
    assert environment.rpc_url == url
    assert replace(environment, name="copy").rpc_url == url


@pytest.mark.parametrize(
    ("url", "shown"),
    [
        (f"https://rpc.example.test/v2/{SECRET}", "https://rpc.example.test"),
        (f"https://rpc.example.test:8443/rpc?apikey={SECRET}", "https://rpc.example.test:8443"),
        (f"https://fake-user:{SECRET}@rpc.example.test/rpc", "https://rpc.example.test"),
        (f"wss://api.example.test/ws#{SECRET}", "wss://api.example.test"),
        (f"http://[::1]:8545/v2/{SECRET}", "http://[::1]:8545"),
        ("https://api.example.test", "https://api.example.test"),
        (f"rpc.example.test/v2/{SECRET}", "[REDACTED INVALID URL]"),
    ],
)
def test_url_for_error_keeps_only_scheme_host_and_port(url: str, shown: str) -> None:
    assert url_for_error(url) == shown


@pytest.mark.parametrize("kind", sorted(_LEAKY_URLS))
def test_redact_text_keeps_only_an_endpoints_scheme_host_and_port(kind: str) -> None:
    url = _LEAKY_URLS[kind]("https://rpc.example.test:8443")
    text = redact_text(f"error sending request for url ({url}) after 3 tries", endpoints=(url,))
    assert SECRET not in text
    assert "https://rpc.example.test:8443" in text
    assert text.endswith("after 3 tries")


def test_a_registered_endpoint_prints_its_origin_until_released() -> None:
    url = f"https://api.example.test/v2/{SECRET}"
    quoted = f"Post {url}/orders.v1.OrderService/CreateOrder: connection refused"
    release = register_endpoint(url)
    try:
        assert redact_text(quoted) == "Post https://api.example.test: connection refused"
    finally:
        release()
    assert SECRET in redact_text(quoted)


def test_an_answers_url_keeps_its_path() -> None:
    # A problem's type names a document by its path; only its credentials go.
    text = redact_text(
        f"see https://fake-user:{SECRET}@docs.example.test/problems/limit?token={SECRET}",
        endpoints=(f"https://rpc.example.test/v2/{SECRET}",),
    )
    assert text == "see https://docs.example.test/problems/limit"


@pytest.mark.parametrize("reachable", [False, True], ids=["unreachable", "http-503"])
async def test_an_api_url_path_key_is_not_printed_by_a_connect_call(
    httpserver: HTTPServer, reachable: bool
) -> None:
    httpserver.expect_request(re.compile(".*")).respond_with_data("down", status=503)
    origin = (
        httpserver.url_for("/").rstrip("/") if reachable else f"http://127.0.0.1:{_closed_port()}"
    )
    async with AsyncPolyester(
        api_url=f"{origin}/v2/{SECRET}",
        api_key_id="key_endpoint_redaction",
        api_private_key=Ed25519PrivateKey.generate().private_bytes_raw().hex(),
        hydrate_catalogs=False,
        timeout=5.0,
    ) as client:
        with pytest.raises(PolyesterError) as caught:
            await client.api_keys.get(key_id="x")
    _assert_prints_no_secret(caught.value)
