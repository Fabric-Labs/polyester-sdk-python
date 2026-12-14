"""A dust quote converts only the balances it selects (``source_asset_ids``),
and a refused selection names each balance that does not convert."""

from __future__ import annotations

import base64
import json
from collections.abc import Callable
from contextlib import asynccontextmanager

import pytest
from google.protobuf.message import Message

from polyester import AsyncPolyester
from polyester.errors import PolyesterApiError, PolyesterValidationError
from polyester.gen.transfer.v1 import dust_conversion_pb2 as dust_pb2
from polyester.gen.transfer.v1 import internal_transfer_pb2 as transfer_pb2
from tests.hardening_support import (
    HttpScript,
    MockHttpServer,
    ParsedRequest,
    connect_proto_response,
    make_test_credentials,
)

_CREDS = make_test_credentials()

Answer = Callable[[ParsedRequest], HttpScript]


@asynccontextmanager
async def _client(answer: Answer):
    requests: list[ParsedRequest] = []

    async def handler(req: ParsedRequest) -> HttpScript:
        requests.append(req)
        return answer(req)

    http = await MockHttpServer.spawn(handler)
    client = AsyncPolyester(
        api_url=http.base_url,
        api_key_id=_CREDS.key_id,
        api_private_key=_CREDS.private_key,
        hydrate_catalogs=False,
    )
    try:
        yield client, requests
    finally:
        await client.aclose()
        await http.aclose()


def _ok(message: Message) -> Answer:
    return lambda _req: connect_proto_response(message.SerializeToString())


def _sent(request: ParsedRequest) -> dust_pb2.QuoteDustConversionRequest:
    return dust_pb2.QuoteDustConversionRequest.FromString(request.body)


async def test_quote_sends_the_selected_balances_in_the_order_given() -> None:
    async with _client(_ok(dust_pb2.QuoteDustConversionResponse())) as (client, requests):
        await client.dust_conversions.quote(target_asset_id=1, source_asset_ids=[11, 10])
    assert list(_sent(requests[0]).source_asset_ids) == [11, 10]
    assert _sent(requests[0]).target_asset_id == 1


async def test_quote_takes_up_to_twenty_balances() -> None:
    ids = list(range(1, 21))
    async with _client(_ok(dust_pb2.QuoteDustConversionResponse())) as (client, requests):
        await client.dust_conversions.quote(target_asset_id=1, source_asset_ids=tuple(ids))
    assert list(_sent(requests[0]).source_asset_ids) == ids


@pytest.mark.parametrize("empty", [None, [], ()])
async def test_no_selection_quotes_every_eligible_balance(empty) -> None:
    async with _client(_ok(dust_pb2.QuoteDustConversionResponse())) as (client, requests):
        await client.dust_conversions.quote(target_asset_id=1, source_asset_ids=empty)
    assert list(_sent(requests[0]).source_asset_ids) == []


@pytest.mark.parametrize(
    "ids",
    [
        [0],
        [11, 11],
        list(range(1, 22)),
        [-1],
        [2**32],
        [True],
        [1.0],
        ["11"],
        "11",
        11,
    ],
)
async def test_an_out_of_contract_selection_is_refused_before_sending(ids) -> None:
    async with _client(_ok(dust_pb2.QuoteDustConversionResponse())) as (client, requests):
        with pytest.raises(PolyesterValidationError):
            await client.dust_conversions.quote(target_asset_id=1, source_asset_ids=ids)
    assert requests == []


async def test_a_refused_selection_reads_its_reasons_and_no_balance() -> None:
    # A selection's quote lists only the selected balances; a balance the
    # account does not hold reads "no_balance".
    reply = dust_pb2.QuoteDustConversionResponse(
        target_asset_id=1,
        balances=[
            dust_pb2.DustBalance(
                asset_id=12, eligibility=dust_pb2.DUST_ASSET_ELIGIBILITY_NO_BALANCE
            ),
            dust_pb2.DustBalance(
                asset_id=13, eligibility=dust_pb2.DUST_ASSET_ELIGIBILITY_SOURCE_LIMIT
            ),
        ],
    )
    async with _client(_ok(reply)) as (client, _requests):
        quote = await client.dust_conversions.quote(target_asset_id=1, source_asset_ids=[12, 13])
    assert [(b.asset_id, b.eligibility) for b in quote.balances] == [
        (12, "no_balance"),
        (13, "source_limit"),
    ]


async def test_a_dust_not_eligible_refusal_with_its_new_detail_keeps_its_code() -> None:
    # The refusal carries transfer.v1.DustNotEligibleDetail beside its
    # ErrorDetail; the error still reads as DUST_NOT_ELIGIBLE, and its message
    # names the refused balances.
    message = "selected balances do not convert as dust: asset ids 1, 12"
    error = transfer_pb2.ErrorDetail(code=transfer_pb2.ERROR_CODE_DUST_NOT_ELIGIBLE)
    detail = dust_pb2.DustNotEligibleDetail(
        sources=[
            dust_pb2.DustIneligibleSource(
                asset_id=1, eligibility=dust_pb2.DUST_ASSET_ELIGIBILITY_TARGET_ASSET
            ),
            dust_pb2.DustIneligibleSource(
                asset_id=12, eligibility=dust_pb2.DUST_ASSET_ELIGIBILITY_NO_BALANCE
            ),
        ]
    )
    body = {
        "code": "failed_precondition",
        "message": message,
        "details": [
            {
                "type": "transfer.v1.ErrorDetail",
                "value": base64.b64encode(error.SerializeToString()).decode(),
            },
            {
                "type": "transfer.v1.DustNotEligibleDetail",
                "value": base64.b64encode(detail.SerializeToString()).decode(),
            },
        ],
    }

    def answer(_req: ParsedRequest) -> HttpScript:
        return HttpScript.json(400, body)

    async with _client(answer) as (client, _requests):
        with pytest.raises(PolyesterApiError) as raised:
            await client.dust_conversions.quote(target_asset_id=1, source_asset_ids=[1, 12])
    assert raised.value.code == "ERROR_CODE_DUST_NOT_ELIGIBLE"
    assert message in str(raised.value)


def _refusal(*details: Message, code: str = "failed_precondition") -> Answer:
    """A ConnectRPC refusal carrying ``details``, as the API answers one."""
    body = {
        "code": code,
        "message": "selected balances do not convert as dust: asset ids 1, 12",
        "details": [
            {
                "type": detail.DESCRIPTOR.full_name,
                "value": base64.b64encode(detail.SerializeToString()).decode(),
            }
            for detail in details
        ],
    }
    return lambda _req: HttpScript.json(400, body)


def _not_eligible(*sources: tuple[int, int]) -> dust_pb2.DustNotEligibleDetail:
    return dust_pb2.DustNotEligibleDetail(
        sources=[
            dust_pb2.DustIneligibleSource(asset_id=asset_id, eligibility=eligibility)
            for asset_id, eligibility in sources
        ]
    )


_DUST_NOT_ELIGIBLE = transfer_pb2.ErrorDetail(code=transfer_pb2.ERROR_CODE_DUST_NOT_ELIGIBLE)


async def _quote_refusal(answer: Answer) -> PolyesterApiError:
    async with _client(answer) as (client, _requests):
        with pytest.raises(PolyesterApiError) as raised:
            await client.dust_conversions.quote(target_asset_id=1, source_asset_ids=[1, 12])
    return raised.value


async def test_a_dust_not_eligible_refusal_names_each_refused_balance_and_why() -> None:
    from polyester.models import DustIneligibleSource

    err = await _quote_refusal(
        _refusal(
            _DUST_NOT_ELIGIBLE,
            _not_eligible(
                (1, dust_pb2.DUST_ASSET_ELIGIBILITY_TARGET_ASSET),
                (12, dust_pb2.DUST_ASSET_ELIGIBILITY_TRADABLE),
            ),
        )
    )
    assert err.code == "ERROR_CODE_DUST_NOT_ELIGIBLE"
    assert err.dust_not_eligible == [
        DustIneligibleSource(asset_id=1, eligibility="target_asset"),
        DustIneligibleSource(asset_id=12, eligibility="tradable"),
    ]


async def test_a_refused_balance_with_an_eligibility_this_sdk_does_not_know_still_reads() -> None:
    err = await _quote_refusal(
        _refusal(
            _DUST_NOT_ELIGIBLE,
            _not_eligible((1, dust_pb2.DUST_ASSET_ELIGIBILITY_TRADABLE), (12, 99)),
        )
    )
    assert err.code == "ERROR_CODE_DUST_NOT_ELIGIBLE"
    assert [(s.asset_id, s.eligibility) for s in err.dust_not_eligible or []] == [
        (1, "tradable"),
        (12, "UNKNOWN(99)"),
    ]


async def test_a_dust_not_eligible_refusal_without_its_detail_names_no_balance() -> None:
    err = await _quote_refusal(_refusal(_DUST_NOT_ELIGIBLE))
    assert err.code == "ERROR_CODE_DUST_NOT_ELIGIBLE"
    assert err.dust_not_eligible is None


async def test_another_refusal_names_no_refused_balance() -> None:
    err = await _quote_refusal(
        _refusal(transfer_pb2.ErrorDetail(code=transfer_pb2.ERROR_CODE_DUST_QUOTE_EXPIRED))
    )
    assert err.code == "ERROR_CODE_DUST_QUOTE_EXPIRED"
    assert err.dust_not_eligible is None


async def test_a_rest_problem_carries_no_refused_balance() -> None:
    # The REST problem carries no DustNotEligibleDetail: the message names
    # the refused IDs.
    message = "selected balances do not convert as dust: asset ids 1, 12"
    problem = json.dumps({"status": 400, "code": "DUST_NOT_ELIGIBLE", "detail": message}).encode()
    err = await _quote_refusal(
        lambda _req: HttpScript.raw(
            400, headers=[("Content-Type", "application/problem+json")], body=problem
        )
    )
    assert err.code == "ERROR_CODE_DUST_NOT_ELIGIBLE"
    assert message in str(err)
    assert err.dust_not_eligible is None


async def test_a_payout_that_rounds_to_zero_reads_as_such_with_no_balance() -> None:
    err = await _quote_refusal(
        _refusal(_DUST_NOT_ELIGIBLE, dust_pb2.DustNotEligibleDetail(payout_rounds_to_zero=True))
    )
    assert err.code == "ERROR_CODE_DUST_NOT_ELIGIBLE"
    assert err.dust_payout_rounds_to_zero is True
    assert err.dust_not_eligible == []


async def test_refused_balances_do_not_read_as_a_payout_rounding_to_zero() -> None:
    err = await _quote_refusal(
        _refusal(_DUST_NOT_ELIGIBLE, _not_eligible((12, dust_pb2.DUST_ASSET_ELIGIBILITY_TRADABLE)))
    )
    assert err.dust_payout_rounds_to_zero is False
    assert [s.asset_id for s in err.dust_not_eligible or []] == [12]


@pytest.mark.parametrize(
    "answer",
    [
        _refusal(_DUST_NOT_ELIGIBLE),
        _refusal(transfer_pb2.ErrorDetail(code=transfer_pb2.ERROR_CODE_DUST_QUOTE_EXPIRED)),
    ],
    ids=["dust-not-eligible-without-detail", "another-refusal"],
)
async def test_no_detail_names_no_payout_rounding_to_zero(answer: Answer) -> None:
    err = await _quote_refusal(answer)
    assert err.dust_payout_rounds_to_zero is None
