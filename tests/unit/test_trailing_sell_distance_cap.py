"""A standalone SELL trailing stop takes ``trailing_distance_bps`` 1 to 9999.

At 10000 (100%) a sell's trigger price would be zero, and the API answers
``ERROR_CODE_TRAILING_DISTANCE_INVALID``; a create is refused before sending
with that code. A BUY keeps 1 to 10000. A modify's patch carries no side and
the SDK does not read the trigger first, so it keeps sending 1 to 10000 and
leaves a SELL's 10000 to the API.
"""

from __future__ import annotations

from typing import Any

import pytest

from polyester.codecs.refusal_codes import TRAILING_DISTANCE_INVALID
from polyester.errors import PolyesterValidationError
from polyester.gen.triggers.v1 import triggers_pb2
from polyester.pure import polyester as pure
from tests.unit.test_request_builder_regressions import capture_transport, triggers


def _trailing(side: str, bps: Any) -> dict[str, Any]:
    kwargs: dict[str, Any] = dict(
        symbol="BTC-USDT",
        trigger_type="trailing_stop",
        side=side,
        qty="0.01",
        trailing_distance_bps=bps,
    )
    if side == "buy":
        kwargs["limit_price"] = "100"
    return kwargs


@pytest.mark.parametrize("bps", [10_000, "10000"])
async def test_a_sell_trailing_stop_of_100_percent_is_refused_before_sending(bps: Any) -> None:
    async with capture_transport() as (transport, requests):
        with pytest.raises(PolyesterValidationError) as error:
            await triggers(transport).create(**_trailing("sell", bps))
    assert requests == []
    assert str(error.value) == "trailing_distance_bps must be between 1 and 9999"
    assert error.value.code == TRAILING_DISTANCE_INVALID


@pytest.mark.parametrize(("side", "bps"), [("sell", 9_999), ("sell", 1), ("buy", 10_000)])
async def test_the_side_s_largest_distance_is_sent(side: str, bps: int) -> None:
    async with capture_transport() as (transport, requests):
        await triggers(transport).create(**_trailing(side, bps))
    intent = triggers_pb2.CreateTriggerRequest.FromString(requests[0].body).trigger
    assert intent.trailing_stop.trailing_distance_bps == bps


@pytest.mark.parametrize("side", ["sell", "buy"])
async def test_past_10000_is_refused_as_before(side: str) -> None:
    async with capture_transport() as (transport, requests):
        with pytest.raises(PolyesterValidationError) as error:
            await triggers(transport).create(**_trailing(side, 10_001))
    assert requests == []
    assert str(error.value) == "trailing_distance_bps must be between 1 and 10000"
    assert error.value.code == TRAILING_DISTANCE_INVALID


async def test_a_modify_sends_10000_for_the_api_to_judge_by_side() -> None:
    async with capture_transport() as (transport, requests):
        await triggers(transport).modify(trigger_id="5", trailing_distance_bps=10_000)
    request = triggers_pb2.ModifyTriggerRequest.FromString(requests[0].body)
    assert request.trailing_distance_bps == 10_000


def test_pure_py_leaves_the_sell_cap_to_the_api() -> None:
    """pure.py, at its size budget, predates the cap: it builds a SELL's
    10000, which the API refuses with TRAILING_DISTANCE_INVALID."""
    pair = {"symbol": "BTC-USDT", "symbolId": 1, "baseQuantityScale": 8}
    args = _trailing("sell", 10_000)
    del args["symbol"]
    request = pure.triggers.create(pair, **args)
    assert request["trigger"]["trailingStop"]["trailingDistanceBps"] == 10_000
