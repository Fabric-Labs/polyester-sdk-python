"""Realtime token 403 maps to structured auth/permission error."""

from __future__ import annotations

import pyqwest
import pytest
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey

from polyester.auth import ApiKeyCredentials
from polyester.errors import PolyesterAuthError, PolyesterRealtimeError
from polyester.realtime.auth import fetch_rt_token
from tests.pyqwest_fake import FakeRequest, FakeTransport, fake_http
from tests.pyqwest_fake import response as fake_response


def _creds() -> ApiKeyCredentials:
    private = Ed25519PrivateKey.generate().private_bytes_raw()
    return ApiKeyCredentials(key_id="ak_test", private_key=private)


@pytest.mark.asyncio
async def test_fetch_rt_token_403_is_auth_error_with_fields() -> None:
    body = b'{"code":"permission_denied","message":"missing rt:subscribe"}'

    def handler(request: FakeRequest) -> pyqwest.Response:
        return fake_response(403, content=body)

    transport = FakeTransport(handler)
    async with fake_http(transport, timeout=2.0) as http:
        with pytest.raises(PolyesterAuthError) as exc_info:
            await fetch_rt_token(
                http,
                _creds(),
                url="https://api.example.test/v1/rt/token",
                label="realtime connection token",
            )
    err = exc_info.value
    assert err.status_code == 403
    assert err.label == "realtime connection token"
    assert err.body is not None
    assert "permission_denied" in err.body
    assert err.code == "permission_denied"
    assert err.context == "realtime connection token"
    assert err.endpoint == "https://api.example.test/v1/rt/token"
    assert "HTTP 403" in str(err)
    assert not isinstance(err, PolyesterRealtimeError)


@pytest.mark.asyncio
async def test_fetch_rt_token_401_remains_auth() -> None:
    def handler(request: FakeRequest) -> pyqwest.Response:
        return fake_response(401, content=b"unauthorized")

    transport = FakeTransport(handler)
    async with fake_http(transport, timeout=2.0) as http:
        with pytest.raises(PolyesterAuthError) as exc_info:
            await fetch_rt_token(
                http,
                _creds(),
                url="https://api.example.test/v1/rt/token",
                label="realtime connection token",
            )
    assert exc_info.value.status_code == 401
    assert exc_info.value.code == "unauthenticated"
