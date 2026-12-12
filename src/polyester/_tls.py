"""The TLS settings of every pyqwest transport the SDK builds."""

from __future__ import annotations

import os
from typing import Any

from polyester.errors import PolyesterTransportError


def tls_transport_settings() -> dict[str, Any]:
    """The system's certificates, and SSL_CERT_FILE's when it is set.

    pyqwest's native root loader reads SSL_CERT_FILE on Linux but not on
    macOS, so the file is read here, once per transport, and passed as
    ``tls_ca_cert`` (a PEM bundle of one or more certificates), with the
    system's certificates still trusted. A file that can't be read, or holds
    no certificate, raises :class:`~polyester.errors.PolyesterTransportError`
    naming the variable, when the client is built.
    """
    path = os.environ.get("SSL_CERT_FILE")
    if not path:
        return {"tls_include_system_certs": True}
    try:
        with open(path, "rb") as file:
            pem = file.read()
    except OSError as exc:
        raise PolyesterTransportError(
            f"SSL_CERT_FILE {path!r} can't be read: {exc.strerror or exc}"
        ) from exc
    if b"-----BEGIN CERTIFICATE-----" not in pem:
        raise PolyesterTransportError(f"SSL_CERT_FILE {path!r} holds no PEM certificate")
    return {"tls_include_system_certs": True, "tls_ca_cert": pem}
