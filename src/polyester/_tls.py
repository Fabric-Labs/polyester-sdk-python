"""The TLS settings of every pyqwest transport the SDK builds."""

from __future__ import annotations

import os
import re
import ssl
from typing import Any

from polyester.errors import PolyesterTransportError

_PEM_BEGIN = re.compile(rb"-----BEGIN ([^\r\n]*?)-----")


def tls_transport_settings() -> dict[str, Any]:
    """The system's certificates, or SSL_CERT_FILE's in their place.

    When SSL_CERT_FILE is set, its certificates replace the system's, as in
    OpenSSL, Python's ``ssl`` and curl: the file is passed as ``tls_ca_cert``
    (a PEM bundle of one or more certificates) and the system's are not
    trusted. pyqwest's native root loader reads the variable on Linux but not
    on macOS, so the file is read here, at each transport build, and a bundle
    replaced at the same path takes effect on the next one. A file that can't
    be read, holds a PEM block labelled other than ``CERTIFICATE``, or holds
    no certificate that parses, raises
    :class:`~polyester.errors.PolyesterTransportError` naming the variable.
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
    # OpenSSL reads "X509 CERTIFICATE" and "TRUSTED CERTIFICATE" blocks, but
    # pyqwest refuses the first and drops the second, so only CERTIFICATE
    # passes: a file is trusted whole or refused, never in part.
    for match in _PEM_BEGIN.finditer(pem):
        if match.group(1) != b"CERTIFICATE":
            label = match.group(1).decode("ascii", errors="replace")
            raise PolyesterTransportError(
                f"SSL_CERT_FILE {path!r} holds a PEM block labelled {label!r}; "
                'it must hold plain "CERTIFICATE" PEM blocks'
            )
    try:
        # OpenSSL parses it, as it reads the file elsewhere. cadata takes
        # ASCII only, so a byte outside it, in the text around the PEM blocks
        # OpenSSL ignores, is read as "?"; inside a block it breaks the
        # block, as it does there.
        ssl.SSLContext(ssl.PROTOCOL_TLS_CLIENT).load_verify_locations(
            cadata=pem.decode("ascii", errors="replace").replace("\ufffd", "?")
        )
    except (ssl.SSLError, ValueError) as exc:
        raise PolyesterTransportError(
            f"SSL_CERT_FILE {path!r} holds no PEM certificate that parses"
        ) from exc
    return {"tls_include_system_certs": False, "tls_ca_cert": pem}
