"""A signed realtime GET answered with a redirect that names nothing to follow.

The realtime token request and the sub-account list a resubscribe reads are
signed GETs that never follow a redirect. One with a ``Location`` is refused
with :class:`PolyesterRedirectError`; so is every other 3xx, as the Go and
Rust SDKs read it: one with no ``Location``, a 300, a 304 or a 305. Nothing in its
body is read or quoted, it keeps the answer's status and ``Retry-After``, its
outcome is unknown, it is not retryable, and it ends the subscription.
"""

from __future__ import annotations

from collections.abc import AsyncIterator, Awaitable, Callable

import pyqwest
import pytest
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey

from polyester import PolyesterRedirectError
from polyester.auth import ApiKeyCredentials
from polyester.errors import is_retryable_error, mutation_outcome_unknown
from polyester.realtime.auth import TokenHTTP, fetch_connection_token, signed_get
from polyester.realtime.private_orders import _is_terminal_token_error
from polyester.realtime.resubscribe import (
    _MAX_SUBACCOUNT_LIST_BYTES,
    _SUBACCOUNTS_LIST_LABEL,
    _SUBACCOUNTS_LIST_PATH,
)
from tests.pyqwest_fake import FakeHTTP, FakeRequest, fake_http
from tests.pyqwest_fake import response as fake_response

API = "https://api.example.invalid"
SECRET = "secret-redirect-body"
BODY = b'{"code":"failed_precondition","message":"' + SECRET.encode() + b'"}'

# Each redirect answer that names nothing the client follows: no Location,
# or a status no client follows whatever its Location says.
ANSWERS = [
    pytest.param(300, None, id="300 without Location"),
    # No client follows a 300: as in the Go SDK, its Location names nothing.
    pytest.param(300, f"{API}/elsewhere", id="300 with Location"),
    pytest.param(304, None, id="304"),
    pytest.param(304, f"{API}/elsewhere", id="304 with Location"),
    pytest.param(305, f"{API}/proxy", id="305 with Location"),
    pytest.param(302, None, id="302 without Location"),
    pytest.param(307, None, id="307 without Location"),
]


def _creds() -> ApiKeyCredentials:
    return ApiKeyCredentials(
        key_id="ak_test", private_key=Ed25519PrivateKey.generate().private_bytes_raw()
    )


async def _cut_short() -> AsyncIterator[bytes]:
    """A body that breaks after its first bytes."""
    yield BODY[:8]
    raise pyqwest.ReadError("connection reset")


def _client(status: int, location: str | None, *, cut_short: bool) -> FakeHTTP:
    def answer(request: FakeRequest) -> pyqwest.Response:
        headers = {"content-type": "application/json", "retry-after": "5"}
        if location is not None:
            headers["location"] = location
        if cut_short:
            return fake_response(status, headers=headers, content=_cut_short())
        return fake_response(status, headers=headers, content=BODY)

    return fake_http(answer, timeout=5)


async def _token(http: TokenHTTP) -> object:
    return await fetch_connection_token(http, _creds(), api_url=API)


async def _subaccount_list(http: TokenHTTP) -> object:
    return await signed_get(
        http,
        _creds(),
        url=f"{API}{_SUBACCOUNTS_LIST_PATH}",
        label=_SUBACCOUNTS_LIST_LABEL,
        max_bytes=_MAX_SUBACCOUNT_LIST_BYTES,
    )


REQUESTS = [
    pytest.param(_token, id="token"),
    pytest.param(_subaccount_list, id="sub-account list"),
]


@pytest.mark.parametrize("cut_short", [False, True], ids=["whole body", "body cut short"])
@pytest.mark.parametrize("request_", REQUESTS)
@pytest.mark.parametrize(("status", "location"), ANSWERS)
async def test_a_redirect_with_nothing_to_follow_is_a_refused_redirect(
    status: int,
    location: str | None,
    request_: Callable[[TokenHTTP], Awaitable[object]],
    cut_short: bool,
) -> None:
    async with _client(status, location, cut_short=cut_short) as http:
        with pytest.raises(PolyesterRedirectError) as raised:
            await request_(http)
    error = raised.value
    assert error.status_code == status
    assert error.retry_after == 5
    assert error.origin == ""
    assert not error.malformed
    message = str(error)
    assert SECRET not in message and "elsewhere" not in message and "proxy" not in message
    assert f"HTTP {status}" in message
    assert "origin, ;" not in message
    assert mutation_outcome_unknown(error)
    assert not is_retryable_error(error)
    assert _is_terminal_token_error(error)


# Control: a redirect with a Location to follow is still refused naming its
# origin, as before, on both requests and before its body is read.
@pytest.mark.parametrize("cut_short", [False, True], ids=["whole body", "body cut short"])
@pytest.mark.parametrize("request_", REQUESTS)
async def test_a_redirect_with_a_location_still_names_its_origin(
    request_: Callable[[httpx.AsyncClient], Awaitable[object]], cut_short: bool
) -> None:
    async with _client(307, "https://other.example.invalid/x", cut_short=cut_short) as http:
        with pytest.raises(PolyesterRedirectError) as raised:
            await request_(http)
    error = raised.value
    assert error.origin == "https://other.example.invalid"
    assert error.status_code == 307
    assert error.retry_after == 5
    assert SECRET not in str(error)
