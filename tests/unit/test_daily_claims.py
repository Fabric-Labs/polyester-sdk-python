"""Daily rewards (``claims.v1.ClaimsService``) through the public clients,
against a local ConnectRPC server."""

from __future__ import annotations

import base64
import json
from datetime import UTC, datetime
from decimal import Decimal

import pytest
from pytest_httpserver import HTTPServer
from werkzeug import Request, Response

from polyester import (
    AsyncPolyester,
    Polyester,
    PolyesterApiError,
    PolyesterResponseContractError,
    PolyesterServerError,
    PolyesterValidationError,
    auth_error_code,
    format_public_id,
    is_retryable_error,
    mutation_outcome_unknown,
)
from polyester.gen.auth.v1 import auth_pb2
from polyester.gen.claims.v1 import claims_pb2
from polyester.gen.polyester.type.v1 import u128_pb2

STATUS_PATH = "/claims.v1.ClaimsService/GetDailyClaimStatus"
CLAIM_PATH = "/claims.v1.ClaimsService/ClaimDailyReward"
KEY_ID = "ak_daily_claims"
PRIVATE_KEY = "22" * 32
SUB_ACCOUNT = 7_000_000_001
RESET = datetime(2026, 12, 2, tzinfo=UTC)
CLAIMED_AT = datetime(2026, 12, 1, 9, 30, tzinfo=UTC)
# 2**64 + 5 units: an amount above 64 bits, exact to the last digit.
BIG_E18 = u128_pb2.U128(hi=1, lo=5)


def _campaign() -> claims_pb2.ClaimCampaign:
    return claims_pb2.ClaimCampaign(
        campaign_id="daily-usdt",
        name="Daily USDT",
        description="A daily reward",
        claim_policy=claims_pb2.UTC_DAILY,
    )


def _rewards() -> list[claims_pb2.DailyClaimReward]:
    return [
        claims_pb2.DailyClaimReward(
            asset_id=2, asset_code="USDT", amount_e18=u128_pb2.U128(lo=1_500_000_000_000_000_000)
        ),
        claims_pb2.DailyClaimReward(asset_id=9, asset_code="PLY", amount_e18=BIG_E18),
    ]


def _claimed() -> claims_pb2.ClaimDailyRewardResponse:
    response = claims_pb2.ClaimDailyRewardResponse(
        claim_id="clm_1",
        state=claims_pb2.CLAIM_CLAIMED,
        rewards=_rewards(),
        transfers=[
            claims_pb2.DailyClaimTransfer(asset_id=2, transfer_id="xfr_a"),
            claims_pb2.DailyClaimTransfer(asset_id=9, transfer_id="xfr_b"),
        ],
        campaign=_campaign(),
        subaccount_id=SUB_ACCOUNT,
    )
    response.claimed_at.FromDatetime(CLAIMED_AT)
    response.reset_at.FromDatetime(RESET)
    return response


def _proto(message) -> Response:
    return Response(message.SerializeToString(), content_type="application/proto")


def _connect_error(code: str, message: str, detail) -> Response:
    status = {"unavailable": 503, "permission_denied": 403, "failed_precondition": 400}[code]
    body = {
        "code": code,
        "message": message,
        "details": [
            {
                "type": detail.DESCRIPTOR.full_name,
                "value": base64.b64encode(detail.SerializeToString()).decode(),
            }
        ],
    }
    return Response(json.dumps(body), status=status, content_type="application/json")


class _Recorder:
    """Answers each request with the next response, recording what was sent."""

    def __init__(self, request_type, *responses: Response) -> None:
        self.request_type = request_type
        self.responses = list(responses)
        self.requests: list = []
        self.signed: list[bool] = []

    def __call__(self, request: Request) -> Response:
        self.requests.append(self.request_type.FromString(request.get_data()))
        self.signed.append(bool(request.headers.get("X-API-KEY-ID")))
        return self.responses.pop(0)


def _client(httpserver: HTTPServer) -> AsyncPolyester:
    return AsyncPolyester(
        api_url=httpserver.url_for("").rstrip("/"),
        api_key_id=KEY_ID,
        api_private_key=PRIVATE_KEY,
        hydrate_catalogs=False,
    )


@pytest.mark.asyncio
async def test_status_decodes_every_field(httpserver: HTTPServer) -> None:
    status = claims_pb2.GetDailyClaimStatusResponse(
        state=claims_pb2.CLAIM_PAYOUT_DELAYED,
        rewards=_rewards(),
        claim_id="clm_1",
        campaign=_campaign(),
        subaccount_id=SUB_ACCOUNT,
        payout_delay_reason=claims_pb2.ERROR_CODE_CLAIM_PAYOUT_UNAVAILABLE,
    )
    status.reset_at.FromDatetime(RESET)
    recorder = _Recorder(claims_pb2.GetDailyClaimStatusRequest, _proto(status))
    httpserver.expect_request(STATUS_PATH, method="POST").respond_with_handler(recorder)

    async with _client(httpserver) as client:
        result = await client.daily_claims.get_status()

    assert recorder.signed == [True]
    assert result.state == "payout_delayed"
    assert result.reset_at == RESET
    assert result.claim_id == "clm_1"
    assert result.sub_account_id == format_public_id("account", SUB_ACCOUNT)
    assert result.payout_delay_reason == "ERROR_CODE_CLAIM_PAYOUT_UNAVAILABLE"
    assert result.campaign is not None
    assert result.campaign.campaign_id == "daily-usdt"
    assert result.campaign.claim_policy == "utc_daily"
    usdt, ply = result.rewards
    assert (usdt.asset_id, usdt.asset_code) == (2, "USDT")
    assert usdt.amount is not None and usdt.amount.as_decimal() == Decimal("1.5")
    assert ply.amount is not None and ply.amount.scaled == (1 << 64) + 5


@pytest.mark.asyncio
async def test_status_before_any_claim_has_no_claim_or_destination(httpserver: HTTPServer) -> None:
    status = claims_pb2.GetDailyClaimStatusResponse(
        state=claims_pb2.CLAIM_AVAILABLE, rewards=_rewards()[:1]
    )
    status.reset_at.FromDatetime(RESET)
    httpserver.expect_request(STATUS_PATH, method="POST").respond_with_handler(
        _Recorder(claims_pb2.GetDailyClaimStatusRequest, _proto(status))
    )

    async with _client(httpserver) as client:
        result = await client.daily_claims.get_status()

    assert result.state == "available"
    assert result.claim_id == ""
    assert result.sub_account_id is None
    assert result.campaign is None
    assert result.payout_delay_reason is None


@pytest.mark.asyncio
async def test_claim_sends_the_destination_and_decodes_the_claim(httpserver: HTTPServer) -> None:
    recorder = _Recorder(claims_pb2.ClaimDailyRewardRequest, _proto(_claimed()))
    httpserver.expect_request(CLAIM_PATH, method="POST").respond_with_handler(recorder)

    async with _client(httpserver) as client:
        claim = await client.daily_claims.claim(
            sub_account_id=format_public_id("account", SUB_ACCOUNT)
        )

    assert [r.subaccount_id for r in recorder.requests] == [SUB_ACCOUNT]
    assert recorder.signed == [True]
    assert claim.claim_id == "clm_1"
    assert claim.state == "claimed"
    assert claim.claimed_at == CLAIMED_AT
    assert claim.reset_at == RESET
    assert claim.sub_account_id == format_public_id("account", SUB_ACCOUNT)
    assert [(t.asset_id, t.transfer_id) for t in claim.transfers] == [(2, "xfr_a"), (9, "xfr_b")]
    assert [r.asset_code for r in claim.rewards] == ["USDT", "PLY"]


@pytest.mark.asyncio
async def test_claim_without_destination_pays_the_main_account(httpserver: HTTPServer) -> None:
    processing = claims_pb2.ClaimDailyRewardResponse(
        claim_id="clm_2", state=claims_pb2.CLAIM_PROCESSING, rewards=_rewards()
    )
    recorder = _Recorder(claims_pb2.ClaimDailyRewardRequest, _proto(processing))
    httpserver.expect_request(CLAIM_PATH, method="POST").respond_with_handler(recorder)

    async with _client(httpserver) as client:
        claim = await client.daily_claims.claim()

    assert recorder.requests[0].subaccount_id == 0
    assert claim.state == "processing"
    assert claim.claimed_at is None
    assert claim.transfers == []
    assert claim.sub_account_id is None


@pytest.mark.asyncio
async def test_repeated_claim_returns_the_same_claim(httpserver: HTTPServer) -> None:
    # The second claim of the day names no destination; the contract keeps
    # the first claim's, and pays nothing more.
    recorder = _Recorder(claims_pb2.ClaimDailyRewardRequest, _proto(_claimed()), _proto(_claimed()))
    httpserver.expect_request(CLAIM_PATH, method="POST").respond_with_handler(recorder)

    async with _client(httpserver) as client:
        first = await client.daily_claims.claim(sub_account_id=SUB_ACCOUNT)
        again = await client.daily_claims.claim()

    assert len(recorder.requests) == 2
    assert again == first
    assert again.claim_id == "clm_1"
    assert again.sub_account_id == format_public_id("account", SUB_ACCOUNT)
    assert [t.transfer_id for t in again.transfers] == ["xfr_a", "xfr_b"]


@pytest.mark.asyncio
@pytest.mark.parametrize(
    ("path", "permission"),
    [(STATUS_PATH, "READ_DAILY_CLAIMS"), (CLAIM_PATH, "CLAIM_DAILY_REWARD")],
)
async def test_missing_permission_is_an_auth_error(
    httpserver: HTTPServer, path: str, permission: str
) -> None:
    message = f"api key policy does not allow {permission}"
    detail = auth_pb2.AuthErrorDetail(code=auth_pb2.AUTH_API_KEY_ACCESS_DENIED, message=message)
    httpserver.expect_request(path, method="POST").respond_with_response(
        _connect_error("permission_denied", message, detail)
    )

    async with _client(httpserver) as client:
        with pytest.raises(PolyesterApiError) as caught:
            if path == STATUS_PATH:
                await client.daily_claims.get_status()
            else:
                await client.daily_claims.claim()

    assert auth_error_code(caught.value) == "AUTH_API_KEY_ACCESS_DENIED"
    assert caught.value.status_code == 403
    assert permission in str(caught.value)
    assert not is_retryable_error(caught.value)


@pytest.mark.asyncio
async def test_outcome_unknown_is_not_retried_and_names_the_claim(httpserver: HTTPServer) -> None:
    detail = claims_pb2.ErrorDetail(
        code=claims_pb2.ERROR_CODE_CLAIM_OUTCOME_UNKNOWN, claim_id="clm_1"
    )
    recorder = _Recorder(
        claims_pb2.ClaimDailyRewardRequest,
        _connect_error("unavailable", "claim payout result is not confirmed yet", detail),
        _proto(_claimed()),
    )
    httpserver.expect_request(CLAIM_PATH, method="POST").respond_with_handler(recorder)

    async with _client(httpserver) as client:
        with pytest.raises(PolyesterApiError) as caught:
            await client.daily_claims.claim()
        assert len(recorder.requests) == 1
        # Claiming again is the caller's call, and returns the claim.
        again = await client.daily_claims.claim()

    assert caught.value.code == "ERROR_CODE_CLAIM_OUTCOME_UNKNOWN"
    assert caught.value.claim_id == "clm_1"
    assert mutation_outcome_unknown(caught.value)
    assert not is_retryable_error(caught.value)
    assert again.claim_id == "clm_1"


@pytest.mark.asyncio
async def test_unavailable_claim_is_sent_once(httpserver: HTTPServer) -> None:
    detail = claims_pb2.ErrorDetail(code=claims_pb2.ERROR_CODE_SERVICE_UNAVAILABLE)
    recorder = _Recorder(
        claims_pb2.ClaimDailyRewardRequest,
        _connect_error("unavailable", "claims service is temporarily unavailable", detail),
    )
    httpserver.expect_request(CLAIM_PATH, method="POST").respond_with_handler(recorder)

    async with _client(httpserver) as client:
        with pytest.raises(PolyesterServerError) as caught:
            await client.daily_claims.claim()

    assert len(recorder.requests) == 1
    assert caught.value.code == "ERROR_CODE_SERVICE_UNAVAILABLE"


PAYOUT_DELAY_CODES = [
    claims_pb2.ERROR_CODE_CLAIM_TEMPORARILY_UNAVAILABLE,
    claims_pb2.ERROR_CODE_CLAIM_PAYOUT_UNAVAILABLE,
]


@pytest.mark.asyncio
@pytest.mark.parametrize("code", PAYOUT_DELAY_CODES)
async def test_payout_delay_refusal_has_a_known_outcome(httpserver: HTTPServer, code: int) -> None:
    # Answered unavailable, but the contract states the outcome: nothing is
    # paid now. A refusal, not a server error, sent once. "Please try again
    # later" is retryable; a paused payout keeps the claim, so it is not.
    detail = claims_pb2.ErrorDetail(code=code)  # type: ignore[arg-type]
    recorder = _Recorder(
        claims_pb2.ClaimDailyRewardRequest, _connect_error("unavailable", "refused", detail)
    )
    httpserver.expect_request(CLAIM_PATH, method="POST").respond_with_handler(recorder)

    async with _client(httpserver) as client:
        with pytest.raises(PolyesterApiError) as caught:
            await client.daily_claims.claim()

    assert len(recorder.requests) == 1
    assert not isinstance(caught.value, PolyesterServerError)
    assert caught.value.code == claims_pb2.ErrorCode.Name(code)
    assert caught.value.claim_id is None
    assert not mutation_outcome_unknown(caught.value)
    assert is_retryable_error(caught.value) is (
        code == claims_pb2.ERROR_CODE_CLAIM_TEMPORARILY_UNAVAILABLE
    )


@pytest.mark.asyncio
@pytest.mark.parametrize("code", PAYOUT_DELAY_CODES)
async def test_rest_payout_delay_refusal_has_a_known_outcome(
    httpserver: HTTPServer, code: int
) -> None:
    name = claims_pb2.ErrorCode.Name(code)
    httpserver.expect_request(CLAIM_PATH, method="POST").respond_with_data(
        json.dumps({"status": 503, "detail": "refused", "code": name.removeprefix("ERROR_CODE_")}),
        status=503,
        content_type="application/problem+json",
    )

    async with _client(httpserver) as client:
        with pytest.raises(PolyesterApiError) as caught:
            await client.daily_claims.claim()

    assert not isinstance(caught.value, PolyesterServerError)
    assert caught.value.code == name
    assert not mutation_outcome_unknown(caught.value)
    assert is_retryable_error(caught.value) is (
        code == claims_pb2.ERROR_CODE_CLAIM_TEMPORARILY_UNAVAILABLE
    )


@pytest.mark.asyncio
async def test_claim_refusal_keeps_its_service_code(httpserver: HTTPServer) -> None:
    detail = claims_pb2.ErrorDetail(code=claims_pb2.ERROR_CODE_SOCIAL_VERIFICATION_REQUIRED)
    httpserver.expect_request(CLAIM_PATH, method="POST").respond_with_response(
        _connect_error("failed_precondition", "verify your X or Discord account", detail)
    )

    async with _client(httpserver) as client:
        with pytest.raises(PolyesterApiError) as caught:
            await client.daily_claims.claim()

    assert caught.value.code == "ERROR_CODE_SOCIAL_VERIFICATION_REQUIRED"
    assert caught.value.claim_id is None
    assert not mutation_outcome_unknown(caught.value)
    assert not is_retryable_error(caught.value)


@pytest.mark.asyncio
async def test_rest_outcome_unknown_names_the_claim(httpserver: HTTPServer) -> None:
    httpserver.expect_request(CLAIM_PATH, method="POST").respond_with_data(
        json.dumps(
            {
                "status": 503,
                "detail": "claim payout result is not confirmed yet; check the claim status",
                "code": "CLAIM_OUTCOME_UNKNOWN",
                "claim_id": "clm_1",
            }
        ),
        status=503,
        content_type="application/problem+json",
    )

    async with _client(httpserver) as client:
        with pytest.raises(PolyesterApiError) as caught:
            await client.daily_claims.claim()

    assert caught.value.code == "ERROR_CODE_CLAIM_OUTCOME_UNKNOWN"
    assert caught.value.claim_id == "clm_1"
    assert mutation_outcome_unknown(caught.value)


@pytest.mark.asyncio
async def test_claim_reply_without_claim_id_breaks_the_contract(httpserver: HTTPServer) -> None:
    httpserver.expect_request(CLAIM_PATH, method="POST").respond_with_response(
        _proto(claims_pb2.ClaimDailyRewardResponse(state=claims_pb2.CLAIM_CLAIMED))
    )

    async with _client(httpserver) as client:
        with pytest.raises(PolyesterResponseContractError):
            await client.daily_claims.claim()


@pytest.mark.asyncio
@pytest.mark.parametrize("bad", ["", 0, "not base58!"])
async def test_bad_destination_is_refused_before_sending(httpserver: HTTPServer, bad) -> None:
    async with _client(httpserver) as client:
        with pytest.raises(PolyesterValidationError):
            await client.daily_claims.claim(sub_account_id=bad)
    assert httpserver.log == []


def test_sync_client_reads_and_claims(httpserver: HTTPServer) -> None:
    status = claims_pb2.GetDailyClaimStatusResponse(state=claims_pb2.CLAIM_AVAILABLE)
    httpserver.expect_request(STATUS_PATH, method="POST").respond_with_response(_proto(status))
    httpserver.expect_request(CLAIM_PATH, method="POST").respond_with_response(_proto(_claimed()))

    with Polyester(
        api_url=httpserver.url_for("").rstrip("/"),
        api_key_id=KEY_ID,
        api_private_key=PRIVATE_KEY,
        hydrate_catalogs=False,
    ) as client:
        assert client.daily_claims.get_status().state == "available"
        assert client.daily_claims.claim().claim_id == "clm_1"


@pytest.mark.asyncio
@pytest.mark.parametrize("message", ["ERROR_CODE_CLAIM_OUTCOME_UNKNOWN", "CLAIM_OUTCOME_UNKNOWN"])
async def test_code_only_message_keeps_the_typed_claim(
    httpserver: HTTPServer, message: str
) -> None:
    detail = claims_pb2.ErrorDetail(
        code=claims_pb2.ERROR_CODE_CLAIM_OUTCOME_UNKNOWN, claim_id="clm_1"
    )
    httpserver.expect_request(CLAIM_PATH, method="POST").respond_with_response(
        _connect_error("unavailable", message, detail)
    )

    async with _client(httpserver) as client:
        with pytest.raises(PolyesterApiError) as caught:
            await client.daily_claims.claim()

    assert caught.value.code == "ERROR_CODE_CLAIM_OUTCOME_UNKNOWN"
    assert caught.value.claim_id == "clm_1"
    assert mutation_outcome_unknown(caught.value)
    assert not is_retryable_error(caught.value)


@pytest.mark.asyncio
async def test_rest_outcome_unknown_at_504_names_the_claim(httpserver: HTTPServer) -> None:
    httpserver.expect_request(CLAIM_PATH, method="POST").respond_with_data(
        json.dumps(
            {
                "status": 503,
                "detail": "claim payout result is not confirmed yet",
                "code": "CLAIM_OUTCOME_UNKNOWN",
                "claim_id": "clm_1",
            }
        ),
        status=504,
        content_type="application/problem+json",
    )

    async with _client(httpserver) as client:
        with pytest.raises(PolyesterApiError) as caught:
            await client.daily_claims.claim()

    assert caught.value.code == "ERROR_CODE_CLAIM_OUTCOME_UNKNOWN"
    assert caught.value.claim_id == "clm_1"
    assert mutation_outcome_unknown(caught.value)


@pytest.mark.asyncio
@pytest.mark.parametrize(
    "message", ["claim payout result is not confirmed yet", "ERROR_CODE_CLAIM_OUTCOME_UNKNOWN"]
)
async def test_typed_outcome_unknown_at_504_keeps_its_claim(
    httpserver: HTTPServer, message: str
) -> None:
    detail = claims_pb2.ErrorDetail(
        code=claims_pb2.ERROR_CODE_CLAIM_OUTCOME_UNKNOWN, claim_id="clm_1"
    )
    response = _connect_error("unavailable", message, detail)
    response.status_code = 504
    httpserver.expect_request(CLAIM_PATH, method="POST").respond_with_response(response)

    async with _client(httpserver) as client:
        with pytest.raises(PolyesterApiError) as caught:
            await client.daily_claims.claim()

    assert caught.value.code == "ERROR_CODE_CLAIM_OUTCOME_UNKNOWN"
    assert caught.value.claim_id == "clm_1"
    assert mutation_outcome_unknown(caught.value)
    assert not is_retryable_error(caught.value)
