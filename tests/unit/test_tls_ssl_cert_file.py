"""Every pyqwest transport the SDK builds trusts SSL_CERT_FILE's certificates
as well as the system's.

pyqwest's native root loader reads SSL_CERT_FILE on Linux but not on macOS,
so the SDK reads the file itself and passes it as ``tls_ca_cert``, keeping
``tls_include_system_certs``. A file that can't be read, or holds no
certificate, is refused when the client is built, naming the variable. Linux
already honours the variable, so the end-to-end test here passes either way;
the helper's own tests and the refusals are what fail without it."""

from __future__ import annotations

import asyncio
import socket
import ssl
from collections.abc import Callable, Iterator
from pathlib import Path
from typing import Any

import pytest

from polyester import AsyncPolyester, transport
from polyester.chain import rpc
from polyester.chain.rpc import JsonRpcClient
from polyester.errors import PolyesterError, PolyesterTransportError
from tests.unit.test_jsonrpc_deadline import _answer, _read_head, _Server, certificate

__all__ = ["certificate"]  # the fixture, used by name


def test_unset_keeps_the_system_certificates_only(monkeypatch: pytest.MonkeyPatch) -> None:
    from polyester._tls import tls_transport_settings

    monkeypatch.delenv("SSL_CERT_FILE", raising=False)
    assert tls_transport_settings() == {"tls_include_system_certs": True}


def test_set_passes_the_bundle_and_keeps_the_system_certificates(
    monkeypatch: pytest.MonkeyPatch, certificate: tuple[Path, Path, Path], tmp_path: Path
) -> None:
    from polyester._tls import tls_transport_settings

    ca_path, cert_path, _ = certificate
    bundle = tmp_path / "bundle.pem"
    bundle.write_bytes(ca_path.read_bytes() + cert_path.read_bytes())
    monkeypatch.setenv("SSL_CERT_FILE", str(bundle))
    assert tls_transport_settings() == {
        "tls_include_system_certs": True,
        "tls_ca_cert": bundle.read_bytes(),
    }


@pytest.mark.parametrize(
    "content", [None, b"", b"not a certificate"], ids=["missing", "empty", "no PEM"]
)
def test_a_file_that_cannot_serve_is_refused_when_the_client_is_built(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path, content: bytes | None
) -> None:
    path = tmp_path / "ca.pem"
    if content is not None:
        path.write_bytes(content)
    monkeypatch.setenv("SSL_CERT_FILE", str(path))
    with pytest.raises(PolyesterTransportError, match="SSL_CERT_FILE"):
        JsonRpcClient("https://127.0.0.1:1")
    with pytest.raises(PolyesterTransportError, match="SSL_CERT_FILE"):
        AsyncPolyester(api_url="https://127.0.0.1:1", hydrate_catalogs=False)


class _Marker(Exception):
    pass


def _raise_marker() -> dict[str, Any]:
    raise _Marker


# Every construction site goes through the one helper.
SITES: dict[str, tuple[str, Callable[[], Any]]] = {
    "ConnectRPC unsigned": (
        "polyester.transport",
        lambda: __import__("polyester.transport").transport._shared_transport(
            follow_redirects=True
        ),
    ),
    "ConnectRPC signed": (
        "polyester.transport",
        lambda: transport._signed_transport(),
    ),
    "fresh connection and realtime token": (
        "polyester.transport",
        lambda: transport._new_http_transport(follow_redirects=False),
    ),
    "chain JSON-RPC": ("polyester.chain.rpc", lambda: rpc.JsonRpcClient("https://127.0.0.1:1")),
}


@pytest.mark.parametrize("site", sorted(SITES))
def test_every_transport_the_sdk_builds_uses_the_helper(
    monkeypatch: pytest.MonkeyPatch, site: str
) -> None:
    module, build = SITES[site]
    monkeypatch.setattr(f"{module}.tls_transport_settings", _raise_marker)
    with pytest.raises(_Marker):
        build()


# End to end: a server signed by a throwaway CA that only SSL_CERT_FILE trusts.
@pytest.fixture
def tls_server(
    certificate: tuple[Path, Path, Path], monkeypatch: pytest.MonkeyPatch
) -> Iterator[Callable[[Callable[[socket.socket], None]], _Server]]:
    ca_path, cert_path, key_path = certificate
    server_tls = ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER)
    server_tls.load_cert_chain(cert_path, key_path)
    monkeypatch.setenv("SSL_CERT_FILE", str(ca_path))
    for name in ("HTTPS_PROXY", "https_proxy", "ALL_PROXY", "all_proxy"):
        monkeypatch.delenv(name, raising=False)
    started: list[_Server] = []

    def start(handler: Callable[[socket.socket], None]) -> _Server:
        server = _Server(handler, tls=server_tls)
        started.append(server)
        return server

    yield start
    for server in started:
        server.close()


def test_json_rpc_reaches_a_server_only_ssl_cert_file_trusts(tls_server: Any) -> None:
    server = tls_server(_answer)
    client = JsonRpcClient(f"https://127.0.0.1:{server.port}", timeout=5.0)
    assert client.request("eth_chainId", []) == "0x1"
    assert asyncio.run(client.arequest("eth_chainId", [])) == "0x1"


UNAVAILABLE = b"HTTP/1.1 503 Service Unavailable\r\nContent-Length: 0\r\nConnection: close\r\n\r\n"


def test_a_connect_call_reaches_a_server_only_ssl_cert_file_trusts(tls_server: Any) -> None:
    seen: list[bytes] = []

    def handler(conn: socket.socket) -> None:
        seen.append(_read_head(conn).split(b"\r\n", 1)[0])
        conn.sendall(
            b"HTTP/1.1 503 Service Unavailable\r\nContent-Length: 0\r\nConnection: close\r\n\r\n"
        )

    server = tls_server(handler)

    async def call() -> None:
        async with AsyncPolyester(
            api_url=f"https://127.0.0.1:{server.port}", hydrate_catalogs=False, timeout=5.0
        ) as client:
            with pytest.raises(PolyesterError) as raised:
                await client.get_time()
            assert "certificate" not in str(raised.value).lower(), raised.value

    asyncio.run(call())
    # The TLS handshake succeeded: the request reached the server.
    assert seen and b"/system.v1.SystemService/GetTime" in seen[0], seen
