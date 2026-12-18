"""Every request names this SDK in ``Polyester-SDK``; a response's
``Polyester-SDK-Latest`` warns once per process that a newer SDK is out; and a
version the environment no longer accepts is refused with the server's text."""

from __future__ import annotations

import asyncio
import contextlib
import json
import warnings
from collections.abc import AsyncIterator, Iterator
from typing import Any

import pytest
import websockets
from connectrpc.code import Code
from connectrpc.errors import ConnectError
from pytest_httpserver import HTTPServer
from werkzeug import Request, Response

import polyester._update_warning as update_warning
from polyester import AsyncPolyester, PolyesterApiError, PolyesterOutdatedSDKWarning
from polyester._contract_codes import is_contract_rest_code, is_recognised_rest_code
from polyester._version import __version__
from polyester._wire import map_connect_error
from polyester.chain.rpc import JsonRpcClient
from polyester.errors import is_retryable_error, mutation_outcome_unknown
from polyester.gen.marketdata.v1 import marketdata_pb2
from polyester.realtime.auth import fetch_connection_token
from polyester.realtime.client import AsyncRealtimeClient
from polyester.services.market_data import AsyncMarketDataService
from polyester.transport import TransportConfig, TransportFactory
from tests.hardening_support import make_test_credentials
from tests.unit.test_server_unsubscribe import ACK_CONNECT, ACK_SUBSCRIBE

SPOT_CONFIG_PATH = "/marketdata.v1.MarketDataService/GetSpotConfig"
SDK_VALUE = f"python/{__version__}"
USER_AGENT_VALUE = f"polyester-sdk-python/{__version__}"
LATEST = "99.0.0"
WARNING_TEXT = (
    f"polyester-sdk {__version__} is outdated: {LATEST} is available. "
    "Update with: pip install -U polyester-sdk"
)


@pytest.fixture(autouse=True)
def _fresh_process(monkeypatch: pytest.MonkeyPatch) -> None:
    # Each test is a process that has not warned yet.
    monkeypatch.setattr(update_warning, "_warned", False)
    monkeypatch.delenv("POLYESTER_SDK_NO_UPDATE_WARNING", raising=False)


@contextlib.contextmanager
def _outdated_warnings() -> Iterator[list[warnings.WarningMessage]]:
    with warnings.catch_warnings(record=True) as caught:
        warnings.simplefilter("always")
        found: list[warnings.WarningMessage] = []
        yield found
    found.extend(w for w in caught if issubclass(w.category, PolyesterOutdatedSDKWarning))


SPOT_CONFIG = marketdata_pb2.GetSpotConfigResponse(ts_sec=1_700_000_000, max_open_orders_total=7)


def _serve_spot_config(
    httpserver: HTTPServer, *, latest: str | None = None, seen: list[Request] | None = None
) -> dict[str, str | None]:
    """Answer the spot config read; the returned dict's ``latest`` is the
    ``Polyester-SDK-Latest`` each answer carries, ``None`` for none."""
    state: dict[str, str | None] = {"latest": latest}

    def answer(request: Request) -> Response:
        if seen is not None:
            seen.append(request)
        latest = state["latest"]
        headers = {} if latest is None else {"Polyester-SDK-Latest": latest}
        return Response(
            SPOT_CONFIG.SerializeToString(),
            status=200,
            content_type="application/proto",
            headers=headers,
        )

    httpserver.expect_request(SPOT_CONFIG_PATH, method="POST").respond_with_handler(answer)
    return state


@contextlib.asynccontextmanager
async def _market_data(
    httpserver: HTTPServer, *, update_warning: bool = True
) -> AsyncIterator[AsyncMarketDataService]:
    transport = TransportFactory(
        TransportConfig(api_url=httpserver.url_for("").rstrip("/"), update_warning=update_warning)
    )
    try:
        yield AsyncMarketDataService(transport)
    finally:
        await transport.aclose()


# --------------------------------------------------------------------------- request header


async def test_a_connect_request_names_the_sdk_and_keeps_its_user_agent(
    httpserver: HTTPServer,
) -> None:
    seen: list[Request] = []
    _serve_spot_config(httpserver, seen=seen)
    async with _market_data(httpserver) as market_data:
        await market_data.get_spot_config()
    (request,) = seen
    assert request.headers["Polyester-SDK"] == SDK_VALUE
    assert request.headers["User-Agent"] == USER_AGENT_VALUE


async def test_a_signed_realtime_token_request_names_the_sdk(httpserver: HTTPServer) -> None:
    seen: list[Request] = []

    def answer(request: Request) -> Response:
        seen.append(request)
        return Response(json.dumps({"token": "t"}), content_type="application/json")

    httpserver.expect_request("/v1/rt/token", method="GET").respond_with_handler(answer)
    rt = AsyncRealtimeClient(
        "ws://127.0.0.1:9/connection/websocket",
        api_url=httpserver.url_for("").rstrip("/"),
        credentials=make_test_credentials(),
    )
    try:
        assert (
            await fetch_connection_token(
                rt._require_http(), make_test_credentials(), api_url=httpserver.url_for("")
            )
            == "t"
        )
    finally:
        await rt.aclose()
    (request,) = seen
    assert request.headers["Polyester-SDK"] == SDK_VALUE
    assert request.headers["User-Agent"] == USER_AGENT_VALUE


async def test_a_chain_rpc_request_names_the_sdk(httpserver: HTTPServer) -> None:
    seen: list[Request] = []

    def answer(request: Request) -> Response:
        seen.append(request)
        reply = {"jsonrpc": "2.0", "id": json.loads(request.data)["id"], "result": "0x1"}
        return Response(json.dumps(reply), content_type="application/json")

    httpserver.expect_request("/", method="POST").respond_with_handler(answer)
    assert await JsonRpcClient(httpserver.url_for("/")).arequest("eth_chainId") == "0x1"
    (request,) = seen
    assert request.headers["Polyester-SDK"] == SDK_VALUE
    assert request.headers["User-Agent"] == USER_AGENT_VALUE


class _CentrifugoHandshake:
    """A Centrifugo-shaped server that records each handshake and may answer it
    with ``Polyester-SDK-Latest``."""

    def __init__(self, latest: str | None = None) -> None:
        self.latest = latest
        self.handshakes: list[Any] = []
        self.url = ""
        self._server: Any = None

    async def __aenter__(self) -> _CentrifugoHandshake:
        def process_request(connection: Any, request: Any) -> None:
            self.handshakes.append(request.headers)

        def process_response(connection: Any, request: Any, response: Any) -> Any:
            if self.latest is not None:
                response.headers["Polyester-SDK-Latest"] = self.latest
            return response

        self._server = await websockets.serve(
            self._handle,
            "127.0.0.1",
            0,
            subprotocols=["centrifuge-protobuf"],
            process_request=process_request,
            process_response=process_response,
        )
        self.url = f"ws://127.0.0.1:{self._server.sockets[0].getsockname()[1]}"
        return self

    async def __aexit__(self, *exc_info: object) -> None:
        self._server.close()
        with contextlib.suppress(Exception):
            await asyncio.wait_for(self._server.wait_closed(), timeout=2)

    async def _handle(self, ws: Any) -> None:
        await ws.recv()
        await ws.send(ACK_CONNECT)
        await ws.recv()
        await ws.send(ACK_SUBSCRIBE)
        await ws.wait_closed()


async def _subscribe_once(url: str, *, update_warning: bool = True) -> None:
    rt = AsyncRealtimeClient(url, update_warning=update_warning)
    try:
        sub = await rt.subscribe_proto("public:spot:trades:1:proto", decode=lambda data: data)
        await sub.aclose()
    finally:
        await rt.aclose()


async def test_a_websocket_handshake_names_the_sdk() -> None:
    async with _CentrifugoHandshake() as server:
        await _subscribe_once(server.url)
    assert server.handshakes, "no handshake reached the server"
    assert all(headers["Polyester-SDK"] == SDK_VALUE for headers in server.handshakes)


# --------------------------------------------------------------------------- update warning


async def test_the_warning_fires_once_across_many_answers(httpserver: HTTPServer) -> None:
    _serve_spot_config(httpserver, latest=LATEST)
    with _outdated_warnings() as found:
        async with _market_data(httpserver) as market_data:
            for _ in range(5):
                await market_data.get_spot_config()
        async with _market_data(httpserver) as another:
            await another.get_spot_config()
    assert [str(w.message) for w in found] == [WARNING_TEXT]


async def test_no_warning_without_the_header(httpserver: HTTPServer) -> None:
    _serve_spot_config(httpserver)
    with _outdated_warnings() as found:
        async with _market_data(httpserver) as market_data:
            await market_data.get_spot_config()
    assert found == []


@pytest.mark.parametrize("value", ["1", "true", "TRUE"])
async def test_the_environment_variable_turns_it_off(
    httpserver: HTTPServer, monkeypatch: pytest.MonkeyPatch, value: str
) -> None:
    monkeypatch.setenv("POLYESTER_SDK_NO_UPDATE_WARNING", value)
    _serve_spot_config(httpserver, latest=LATEST)
    with _outdated_warnings() as found:
        async with _market_data(httpserver) as market_data:
            await market_data.get_spot_config()
    assert found == []


async def test_a_client_that_turns_it_off_leaves_the_warning_to_others(
    httpserver: HTTPServer,
) -> None:
    _serve_spot_config(httpserver, latest=LATEST)
    with _outdated_warnings() as found:
        async with _market_data(httpserver, update_warning=False) as quiet:
            await quiet.get_spot_config()
        assert found == []
    with _outdated_warnings() as found:
        async with _market_data(httpserver) as loud:
            await loud.get_spot_config()
    assert [str(w.message) for w in found] == [WARNING_TEXT]


async def test_the_client_option_reaches_every_request_path(httpserver: HTTPServer) -> None:
    _serve_spot_config(httpserver, latest=LATEST)
    with _outdated_warnings() as found:
        client = AsyncPolyester(
            api_url=httpserver.url_for("").rstrip("/"),
            hydrate_catalogs=False,
            update_warning=False,
        )
        try:
            await client.market_data.get_spot_config()
        finally:
            await client.aclose()
    assert found == []


@pytest.mark.parametrize("latest", [None, LATEST, "", " ", "x" * 65, "1.0 beta", __version__])
async def test_the_header_never_changes_the_answer(
    httpserver: HTTPServer, latest: str | None
) -> None:
    state = _serve_spot_config(httpserver)
    with _outdated_warnings() as found:
        async with _market_data(httpserver) as market_data:
            without = await market_data.get_spot_config()
            state["latest"] = latest
            config = await market_data.get_spot_config()
    assert config == without
    assert config.max_open_orders_total == 7
    # Only a well-formed, different version warns.
    assert len(found) == (1 if latest == LATEST else 0)


async def test_a_refusal_carrying_the_header_warns_and_is_raised_unchanged(
    httpserver: HTTPServer,
) -> None:
    problem = {"status": 400, "code": "INVALID_SYMBOL", "detail": "unknown symbol"}
    httpserver.expect_request(SPOT_CONFIG_PATH, method="POST").respond_with_data(
        json.dumps(problem),
        status=400,
        content_type="application/problem+json",
        headers={"Polyester-SDK-Latest": LATEST},
    )
    with _outdated_warnings() as found:
        async with _market_data(httpserver) as market_data:
            with pytest.raises(PolyesterApiError) as raised:
                await market_data.get_spot_config()
    assert raised.value.code == "INVALID_SYMBOL"
    assert str(raised.value) == "unknown symbol"
    assert [str(w.message) for w in found] == [WARNING_TEXT]


async def test_a_websocket_handshake_answer_warns() -> None:
    async with _CentrifugoHandshake(latest=LATEST) as server:
        with _outdated_warnings() as found:
            await _subscribe_once(server.url)
            await _subscribe_once(server.url)
    assert [str(w.message) for w in found] == [WARNING_TEXT]


async def test_a_quiet_realtime_client_does_not_warn() -> None:
    async with _CentrifugoHandshake(latest=LATEST) as server:
        with _outdated_warnings() as found:
            await _subscribe_once(server.url, update_warning=False)
    assert found == []


@pytest.mark.parametrize(
    ("value", "latest"),
    [
        (LATEST, LATEST),
        (f"  {LATEST}\t", LATEST),
        ("v0.36.0-devnet.20261214172225", "v0.36.0-devnet.20261214172225"),
        (None, None),
        ("", None),
        ("x" * 65, None),
        ("1.0 beta", None),
        ("1.0\x01", None),
        ("1.0\u00e9", None),
        (__version__, None),
        (b"99.0.0", None),
    ],
)
def test_only_a_version_like_value_names_a_newer_release(value: object, latest: str | None) -> None:
    assert update_warning.latest_version(value) == latest


def test_warnings_made_errors_never_fail_a_call() -> None:
    # A caller who turns warnings into errors still gets the answer.
    with warnings.catch_warnings():
        warnings.simplefilter("error")
        update_warning.note_response({"polyester-sdk-latest": LATEST})


# --------------------------------------------------------------------------- refusal

UPGRADE = "polyester-sdk 0.30.0 is no longer supported on mainnet: upgrade to 0.34.0 or later"


async def test_an_unsupported_version_problem_keeps_its_code_and_message(
    httpserver: HTTPServer,
) -> None:
    problem = {
        "type": "about:blank",
        "title": "Bad Request",
        "status": 400,
        "code": "SDK_VERSION_UNSUPPORTED",
        "detail": UPGRADE,
    }
    httpserver.expect_request(SPOT_CONFIG_PATH, method="POST").respond_with_data(
        json.dumps(problem), status=400, content_type="application/problem+json"
    )
    async with _market_data(httpserver) as market_data:
        with pytest.raises(PolyesterApiError) as raised:
            await market_data.get_spot_config()
    assert raised.value.code == "SDK_VERSION_UNSUPPORTED"
    assert raised.value.status_code == 400
    assert str(raised.value) == UPGRADE


# The refusal as devnet answers it over ConnectRPC: failed_precondition with a
# RequestErrorDetail whose code is SDK_VERSION_UNSUPPORTED.
DEVNET_UNSUPPORTED = (
    "this SDK version is no longer supported in this environment, "
    "upgrade to 0.34.0-devnet.20261216071307 or later"
)


async def test_an_unsupported_version_over_connect_reads_as_its_code(
    httpserver: HTTPServer,
) -> None:
    body = {
        "code": "failed_precondition",
        "message": DEVNET_UNSUPPORTED,
        "details": [
            {
                "type": "polyester.api.v1.RequestErrorDetail",
                "value": "CAI",
                "debug": {"code": "SDK_VERSION_UNSUPPORTED"},
            }
        ],
    }
    httpserver.expect_request(SPOT_CONFIG_PATH, method="POST").respond_with_data(
        json.dumps(body), status=400, content_type="application/json"
    )
    async with _market_data(httpserver) as market_data:
        with pytest.raises(PolyesterApiError) as raised:
            await market_data.get_spot_config()
    assert type(raised.value) is PolyesterApiError
    assert raised.value.code == "SDK_VERSION_UNSUPPORTED"
    assert str(raised.value) == DEVNET_UNSUPPORTED
    # A refusal that did nothing, and the same SDK is refused again.
    assert not is_retryable_error(raised.value)
    assert not mutation_outcome_unknown(raised.value)


def test_an_unsupported_version_over_connect_keeps_its_message() -> None:
    mapped = map_connect_error(ConnectError(Code.FAILED_PRECONDITION, UPGRADE))
    assert isinstance(mapped, PolyesterApiError)
    assert str(mapped) == UPGRADE


def test_the_unsupported_version_code_is_a_known_rest_code() -> None:
    assert is_recognised_rest_code("SDK_VERSION_UNSUPPORTED")
    assert is_contract_rest_code("SDK_VERSION_UNSUPPORTED")
