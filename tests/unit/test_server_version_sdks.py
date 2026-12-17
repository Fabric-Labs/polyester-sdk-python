"""``get_version()`` reads the SDK list the environment checks: one entry per
language with the oldest version it accepts and the version users should be
on, either of them empty when the environment names none."""

from __future__ import annotations

from pytest_httpserver import HTTPServer
from werkzeug import Request, Response

from polyester import AsyncPolyester
from polyester.gen.system.v1 import system_pb2
from polyester.models import SdkVersion, ServerVersion
from polyester.user_agent import SDK_HEADER_VALUE

VERSION_PATH = "/system.v1.SystemService/GetVersion"

# The shape devnet answers with: python without a minimum, typescript with
# neither version.
_BUILD = system_pb2.GetVersionResponse(
    version="0.94.10-9-ga61d0d5bcede",
    commit="a61d0d5bcedef9934fda84bd0238d823aa136806",
    environment="devnet",
    sdks=[
        system_pb2.SDKVersion(language="go", minimum="v0.36.0", latest="v0.36.1"),
        system_pb2.SDKVersion(language="python", latest="0.35.0"),
        system_pb2.SDKVersion(language="rust", minimum="0.34.0", latest="0.34.1"),
        system_pb2.SDKVersion(language="typescript"),
    ],
)


def _serve(httpserver: HTTPServer, response: system_pb2.GetVersionResponse) -> str:
    def handle(request: Request) -> Response:
        system_pb2.GetVersionRequest.FromString(request.get_data())
        return Response(response.SerializeToString(), status=200, content_type="application/proto")

    httpserver.expect_request(VERSION_PATH, method="POST").respond_with_handler(handle)
    return httpserver.url_for("").rstrip("/")


async def test_get_version_reads_every_sdk_entry_in_server_order(httpserver: HTTPServer) -> None:
    url = _serve(httpserver, _BUILD)
    async with AsyncPolyester(api_url=url, hydrate_catalogs=False) as client:
        version = await client.get_version()
    assert version.sdks == [
        SdkVersion(language="go", minimum="v0.36.0", latest="v0.36.1"),
        SdkVersion(language="python", minimum="", latest="0.35.0"),
        SdkVersion(language="rust", minimum="0.34.0", latest="0.34.1"),
        SdkVersion(language="typescript", minimum="", latest=""),
    ]
    assert version.this_sdk() == SdkVersion(language="python", latest="0.35.0")


async def test_get_version_reads_an_empty_sdk_list(httpserver: HTTPServer) -> None:
    url = _serve(
        httpserver,
        system_pb2.GetVersionResponse(version="1.2.3", commit="a" * 40, environment="local"),
    )
    async with AsyncPolyester(api_url=url, hydrate_catalogs=False) as client:
        version = await client.get_version()
    assert version.sdks == []
    assert version.this_sdk() is None


def test_this_sdk_matches_the_language_the_sdk_header_names() -> None:
    language = SDK_HEADER_VALUE.split("/", 1)[0]
    version = ServerVersion(
        sdks=[SdkVersion(language="go"), SdkVersion(language=language, minimum="0.1.0")]
    )
    assert version.this_sdk() == SdkVersion(language=language, minimum="0.1.0")
