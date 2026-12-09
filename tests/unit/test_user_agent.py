import pyqwest
from connectrpc.code import Code
from connectrpc.errors import ConnectError

from polyester._wire import map_connect_error
from polyester.errors import PolyesterAuthError, PolyesterTransportError
from polyester.realtime.auth import fetch_rt_token
from polyester.user_agent import USER_AGENT, is_cloudflare_browser_ban
from tests.hardening_support import make_test_credentials
from tests.pyqwest_fake import FakeRequest, fake_http
from tests.pyqwest_fake import response as fake_response


def test_user_agent_is_polyester_sdk_identity() -> None:
    assert USER_AGENT.startswith("polyester-sdk-python/")
    assert "python-requests" not in USER_AGENT
    assert "python-httpx" not in USER_AGENT


async def test_realtime_token_requests_send_the_sdk_user_agent() -> None:
    seen: list[FakeRequest] = []

    def handler(request: FakeRequest) -> pyqwest.Response:
        seen.append(request)
        return fake_response(200, json={"token": "t"})

    await fetch_rt_token(
        fake_http(handler),
        make_test_credentials(),
        url="https://example.test/v1/rt/token",
        label="realtime connection token",
    )
    [request] = seen
    assert request.headers["user-agent"] == USER_AGENT


def test_cloudflare_1010_is_transport_not_auth() -> None:
    body = (
        "<!DOCTYPE html><html><title>Attention Required! | Cloudflare</title>"
        "<body>error code: 1010</body></html>"
    )
    assert is_cloudflare_browser_ban(body)
    mapped = map_connect_error(ConnectError(Code.PERMISSION_DENIED, body))
    assert isinstance(mapped, PolyesterTransportError)
    assert "1010" in str(mapped)
    assert "authentication" in str(mapped).lower()


def test_real_auth_403_still_auth_error() -> None:
    mapped = map_connect_error(ConnectError(Code.PERMISSION_DENIED, "nope"))
    assert isinstance(mapped, PolyesterAuthError)
