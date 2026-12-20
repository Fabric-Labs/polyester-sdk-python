"""A signed ConnectRPC call is signed as POST, so a signed GET is refused before
it is sent.

``create_auth_client`` signs every call over the procedure URL and the encoded
message body, as the POST the SDK sends. A generated client's ``use_get=True``
sends a side-effect-free call as a GET instead, with the message in the URL's
query and no body, which that signature can't verify: the API refused it as
``API key signature is invalid``. The SDK now refuses it before signing or
sending, with ``ERROR_CODE_INVALID_REQUEST``. Unsigned calls still go out as
GET, and signed POSTs are unchanged.
"""

from __future__ import annotations

import pytest
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey

from polyester.auth import ApiKeyCredentials, canonical_signing_string
from polyester.errors import PolyesterValidationError, is_retryable_error, mutation_outcome_unknown
from polyester.gen.marketdata.v1.asset_info_pb2 import (
    ListAssetInfoRequest,
    ListAssetInfoResponse,
)
from polyester.gen.marketdata.v1.marketdata_connect import MarketDataServiceClient
from polyester.gen.strategies.v1.strategies_connect import StrategiesServiceClient
from polyester.gen.strategies.v1.strategies_pb2 import GetStrategyRequest, GetStrategyResponse
from polyester.transport import TransportConfig, TransportFactory

_GET_STRATEGY = "/strategies.v1.StrategiesService/GetStrategy"
_LIST_ASSET_INFO = "/marketdata.v1.MarketDataService/ListAssetInfo"
_PROTO = {"Connect-Protocol-Version": "1"}


def _factory(httpserver, private: Ed25519PrivateKey) -> TransportFactory:
    credentials = ApiKeyCredentials(key_id="ak_test", private_key=private.private_bytes_raw())
    api_url = httpserver.url_for("/").rstrip("/")
    return TransportFactory(TransportConfig(api_url=api_url), credentials=credentials)


@pytest.mark.asyncio
async def test_a_signed_get_is_refused_before_sending(httpserver) -> None:
    httpserver.expect_request(_GET_STRATEGY).respond_with_data(
        GetStrategyResponse().SerializeToString(),
        content_type="application/proto",
        headers=_PROTO,
    )
    factory = _factory(httpserver, Ed25519PrivateKey.generate())
    try:
        client = factory.create_auth_client(StrategiesServiceClient)
        with pytest.raises(PolyesterValidationError) as caught:
            await client.get_strategy(GetStrategyRequest(), use_get=True)
    finally:
        await factory.aclose()
    error = caught.value
    assert error.code == "ERROR_CODE_INVALID_REQUEST"
    assert (
        str(error) == "signed calls are sent as POST: remove use_get=True from authenticated calls"
    )
    assert not is_retryable_error(error)
    assert not mutation_outcome_unknown(error)
    assert httpserver.log == []


@pytest.mark.asyncio
async def test_the_same_call_over_post_is_signed_as_before(httpserver) -> None:
    httpserver.expect_request(_GET_STRATEGY, method="POST").respond_with_data(
        GetStrategyResponse().SerializeToString(),
        content_type="application/proto",
        headers=_PROTO,
    )
    private = Ed25519PrivateKey.generate()
    factory = _factory(httpserver, private)
    try:
        client = factory.create_auth_client(StrategiesServiceClient)
        await client.get_strategy(GetStrategyRequest())
    finally:
        await factory.aclose()
    [(captured, _)] = httpserver.log
    assert captured.method == "POST"
    canonical = canonical_signing_string(
        timestamp_ms=captured.headers["X-API-TIMESTAMP"],
        method="POST",
        url=httpserver.url_for(_GET_STRATEGY),
        body=captured.data,
    )
    private.public_key().verify(
        bytes.fromhex(captured.headers["X-API-SIGNATURE"]), canonical.encode("utf-8")
    )


@pytest.mark.asyncio
async def test_an_unsigned_get_is_sent(httpserver) -> None:
    httpserver.expect_request(_LIST_ASSET_INFO, method="GET").respond_with_data(
        ListAssetInfoResponse().SerializeToString(),
        content_type="application/proto",
        headers=_PROTO,
    )
    factory = _factory(httpserver, Ed25519PrivateKey.generate())
    try:
        client = factory.create_public_client(MarketDataServiceClient)
        await client.list_asset_info(ListAssetInfoRequest(), use_get=True)
    finally:
        await factory.aclose()
    [(captured, _)] = httpserver.log
    assert captured.method == "GET"
    assert "X-API-SIGNATURE" not in captured.headers
