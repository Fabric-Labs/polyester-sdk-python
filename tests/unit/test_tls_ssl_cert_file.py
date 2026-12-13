"""Every pyqwest transport the SDK builds trusts SSL_CERT_FILE's certificates
in place of the system's, as OpenSSL, Python's ssl and curl do.

pyqwest's native root loader reads SSL_CERT_FILE on Linux but not on macOS,
so the SDK reads the file itself and passes it as ``tls_ca_cert``, without
``tls_include_system_certs``. A file that can't be read, or holds no
certificate that parses, is refused when the client is built, naming the
variable. A JSON-RPC call reads the file at each call, so a bundle replaced
at the same path takes effect. Linux already honours the variable, so the
end-to-end tests that a trusted server is reached pass either way; the
helper's own tests and the refusals are what fail without it."""

from __future__ import annotations

import asyncio
import datetime
import ipaddress
import socket
import ssl
from collections.abc import Callable, Iterator
from pathlib import Path
from typing import Any

import pytest
from cryptography import x509
from cryptography.hazmat.primitives import hashes, serialization
from cryptography.hazmat.primitives.asymmetric import ec
from cryptography.x509.oid import NameOID

from polyester import AsyncPolyester, Polyester, transport
from polyester.chain import rpc
from polyester.chain.rpc import JsonRpcClient
from polyester.errors import PolyesterError, PolyesterTransportError
from tests.unit.test_jsonrpc_deadline import _answer, _read_head, _Server, certificate

__all__ = ["certificate"]  # the fixture, used by name


def test_unset_keeps_the_system_certificates_only(monkeypatch: pytest.MonkeyPatch) -> None:
    from polyester._tls import tls_transport_settings

    monkeypatch.delenv("SSL_CERT_FILE", raising=False)
    assert tls_transport_settings() == {"tls_include_system_certs": True}


def test_set_passes_the_bundle_in_place_of_the_system_certificates(
    monkeypatch: pytest.MonkeyPatch, certificate: tuple[Path, Path, Path], tmp_path: Path
) -> None:
    from polyester._tls import tls_transport_settings

    ca_path, cert_path, _ = certificate
    bundle = tmp_path / "bundle.pem"
    bundle.write_bytes(ca_path.read_bytes() + cert_path.read_bytes())
    monkeypatch.setenv("SSL_CERT_FILE", str(bundle))
    assert tls_transport_settings() == {
        "tls_include_system_certs": False,
        "tls_ca_cert": bundle.read_bytes(),
    }


def test_text_around_the_certificates_is_read_as_openssl_reads_it(
    monkeypatch: pytest.MonkeyPatch, certificate: tuple[Path, Path, Path], tmp_path: Path
) -> None:
    from polyester._tls import tls_transport_settings

    bundle = tmp_path / "bundle.pem"
    bundle.write_bytes("# Émetteur: test\n".encode() + certificate[0].read_bytes())
    monkeypatch.setenv("SSL_CERT_FILE", str(bundle))
    assert tls_transport_settings()["tls_ca_cert"] == bundle.read_bytes()


HEADER_ONLY = b"-----BEGIN CERTIFICATE-----\n"
BAD_BLOCK = b"-----BEGIN CERTIFICATE-----\nAAAA\n-----END CERTIFICATE-----\n"


@pytest.mark.parametrize(
    "content",
    [None, b"", b"not a certificate", HEADER_ONLY, BAD_BLOCK],
    ids=["missing", "empty", "no PEM", "header only", "unparsable block"],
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
    with pytest.raises(PolyesterTransportError, match="SSL_CERT_FILE"):
        Polyester(api_url="https://127.0.0.1:1", hydrate_catalogs=False)


def _labelled(pem: bytes, label: bytes) -> bytes:
    return pem.replace(b"CERTIFICATE-----", label + b"-----")


# OpenSSL reads both legacy labels; pyqwest refuses the first and drops the
# second, so the SDK refuses any label but CERTIFICATE.
@pytest.mark.parametrize("label", [b"X509 CERTIFICATE", b"TRUSTED CERTIFICATE"])
@pytest.mark.parametrize("bundled", [False, True], ids=["alone", "in a bundle"])
def test_a_block_labelled_other_than_certificate_is_refused_when_the_client_is_built(
    monkeypatch: pytest.MonkeyPatch,
    certificate: tuple[Path, Path, Path],
    tmp_path: Path,
    label: bytes,
    bundled: bool,
) -> None:
    legacy = _labelled(_another_ca(tmp_path / "other.pem").read_bytes(), label)
    path = tmp_path / "bundle.pem"
    path.write_bytes(certificate[0].read_bytes() + legacy if bundled else legacy)
    monkeypatch.setenv("SSL_CERT_FILE", str(path))
    pattern = f"SSL_CERT_FILE .*'{label.decode()}'.*plain \"CERTIFICATE\" PEM blocks"
    with pytest.raises(PolyesterTransportError, match=pattern):
        JsonRpcClient("https://127.0.0.1:1")
    with pytest.raises(PolyesterTransportError, match=pattern):
        AsyncPolyester(api_url="https://127.0.0.1:1", hydrate_catalogs=False)
    with pytest.raises(PolyesterTransportError, match=pattern):
        Polyester(api_url="https://127.0.0.1:1", hydrate_catalogs=False)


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


def _another_ca(path: Path) -> Path:
    """A CA that signs nothing the test servers present."""
    now = datetime.datetime.now(datetime.UTC)
    key = ec.generate_private_key(ec.SECP256R1())
    name = x509.Name([x509.NameAttribute(NameOID.COMMON_NAME, "polyester sdk other CA")])
    ca = (
        x509.CertificateBuilder()
        .subject_name(name)
        .issuer_name(name)
        .public_key(key.public_key())
        .serial_number(x509.random_serial_number())
        .not_valid_before(now - datetime.timedelta(minutes=5))
        .not_valid_after(now + datetime.timedelta(days=1))
        .add_extension(x509.BasicConstraints(ca=True, path_length=None), critical=True)
        .sign(key, hashes.SHA256())
    )
    path.write_bytes(ca.public_bytes(serialization.Encoding.PEM))
    return path


def test_a_pinned_self_signed_server_certificate_connects(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """A self-signed leaf (CA=false) named alone by SSL_CERT_FILE is trusted,
    as curl and OpenSSL trust it: nothing filters it out."""
    now = datetime.datetime.now(datetime.UTC)
    key = ec.generate_private_key(ec.SECP256R1())
    name = x509.Name([x509.NameAttribute(NameOID.COMMON_NAME, "localhost")])
    leaf = (
        x509.CertificateBuilder()
        .subject_name(name)
        .issuer_name(name)
        .public_key(key.public_key())
        .serial_number(x509.random_serial_number())
        .not_valid_before(now - datetime.timedelta(minutes=5))
        .not_valid_after(now + datetime.timedelta(days=1))
        .add_extension(x509.BasicConstraints(ca=False, path_length=None), critical=True)
        .add_extension(
            x509.SubjectAlternativeName([x509.IPAddress(ipaddress.ip_address("127.0.0.1"))]),
            critical=False,
        )
        .sign(key, hashes.SHA256())
    )
    cert_path, key_path = tmp_path / "leaf.pem", tmp_path / "leaf.key"
    cert_path.write_bytes(leaf.public_bytes(serialization.Encoding.PEM))
    key_path.write_bytes(
        key.private_bytes(
            serialization.Encoding.PEM,
            serialization.PrivateFormat.PKCS8,
            serialization.NoEncryption(),
        )
    )
    server_tls = ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER)
    server_tls.load_cert_chain(cert_path, key_path)
    monkeypatch.setenv("SSL_CERT_FILE", str(cert_path))
    for name_ in ("HTTPS_PROXY", "https_proxy", "ALL_PROXY", "all_proxy"):
        monkeypatch.delenv(name_, raising=False)
    server = _Server(_answer, tls=server_tls)
    try:
        client = JsonRpcClient(f"https://127.0.0.1:{server.port}", timeout=5.0)
        assert client.request("eth_chainId", []) == "0x1"
    finally:
        server.close()


def _refused_for_its_certificate(call: Callable[[], Any]) -> None:
    with pytest.raises(Exception) as raised:
        call()
    assert "certificate" in str(raised.value).lower() or "issuer" in str(raised.value).lower(), (
        repr(raised.value)
    )


def test_a_bundle_replaced_at_the_same_path_takes_effect_on_the_next_call(
    tls_server: Any,
    certificate: tuple[Path, Path, Path],
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    bundle = tmp_path / "bundle.pem"
    bundle.write_bytes(certificate[0].read_bytes())
    monkeypatch.setenv("SSL_CERT_FILE", str(bundle))
    server = tls_server(_answer)
    client = JsonRpcClient(f"https://127.0.0.1:{server.port}", timeout=5.0)
    assert client.request("eth_chainId", []) == "0x1"
    # Only the file's certificates are trusted: another CA's file refuses
    # the server, on the next call of the same client.
    _another_ca(bundle)
    _refused_for_its_certificate(lambda: client.request("eth_chainId", []))
    _refused_for_its_certificate(lambda: asyncio.run(client.arequest("eth_chainId", [])))
    bundle.write_bytes(certificate[0].read_bytes())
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
