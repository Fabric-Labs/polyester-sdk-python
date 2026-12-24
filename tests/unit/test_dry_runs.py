"""A modify, cancel, pause or resume sent with ``dry_run=True`` asks what it
would do, and its result carries the answer as ``dry_run_result``.

``orders.modify``, ``orders.cancel``, ``orders.cancel_order_list``,
``triggers.modify``, ``triggers.pause``, ``triggers.resume``,
``triggers.cancel`` and ``triggers.cancel_oco`` send ``dry_run`` only when
asked, and decode the answer's ``orders.v1.DryRunResult``: holds per asset,
the orders and triggers it would affect, the legs it would never place, the
market checks and the refusal a submit would get. The answer's other fields
are then empty, and a missing status is no contract breach.
"""

from __future__ import annotations

from collections.abc import AsyncIterator, Awaitable, Callable
from typing import Any

import msgspec
import pytest
import pytest_asyncio
from google.protobuf.message import Message
from google.protobuf.timestamp_pb2 import Timestamp

from polyester import AsyncPolyester, format_public_id
from polyester.codecs.decode.orders import dry_run_result_from_proto
from polyester.errors import PolyesterValidationError
from polyester.gen.orders.v1 import orders_pb2 as orders
from polyester.gen.triggers.v1 import triggers_pb2 as triggers
from polyester.models import (
    DryRunHold,
    DryRunOrderEffect,
    DryRunResult,
    DryRunTriggerEffect,
    DryRunUnplacedLeg,
    MarketCheck,
    OrderId,
)
from tests.hardening_support import (
    HttpScript,
    MockHttpServer,
    ParsedRequest,
    connect_response,
    make_test_credentials,
    read_connect_request,
)

EVALUATED = Timestamp(seconds=1_700_000_000, nanos=5_000_000)
OBSERVED = Timestamp(seconds=1_699_999_999, nanos=250_000_000)

ADMISSIBLE = orders.DryRunResult(
    admissible=True,
    evaluated_at=EVALUATED,
    holds=[
        orders.DryRunHold(asset_id=2, reserve="12.5", fee_reserve="0.01", release="0.5"),
    ],
    orders=[orders.DryRunOrderEffect(order_id=42, effect=orders.DryRunOrderEffect.REPLACED)],
    triggers=[
        orders.DryRunTriggerEffect(
            trigger_id=7,
            effect=orders.DryRunTriggerEffect.REPLACED,
            leg=orders.DryRunTriggerEffect.STOP_LOSS,
            if_unfilled=True,
        ),
        orders.DryRunTriggerEffect(
            effect=orders.DryRunTriggerEffect.INSTALLED,
            leg=orders.DryRunTriggerEffect.STOP_LOSS,
            replaces_trigger_id=7,
        ),
        orders.DryRunTriggerEffect(
            trigger_id=8, effect=orders.DryRunTriggerEffect.PAUSED, pause_kept=True
        ),
    ],
    ended_order_list_ids=[9],
    unplaced_legs=[
        orders.DryRunUnplacedLeg(
            leg=orders.DryRunTriggerEffect.TAKE_PROFIT, code=orders.ERROR_CODE_BAD_PRICE
        )
    ],
    market_checks=[
        orders.MarketCheck(
            kind=orders.MarketCheck.PRICE_BAND,
            result=orders.MarketCheck.PASSED,
            price_ticks=100_000_000_000,
            observed_at=OBSERVED,
        ),
        orders.MarketCheck(
            kind=orders.MarketCheck.TRIGGER_STATE, result=orders.MarketCheck.NOT_CHECKED
        ),
    ],
    modify_action=orders.REPLACED,
)

EXPECTED = DryRunResult(
    admissible=True,
    evaluated_at_ms=1_700_000_000_005,
    holds=[DryRunHold(asset_id=2, reserve="12.5", fee_reserve="0.01", release="0.5")],
    orders=[DryRunOrderEffect(order_id=format_public_id("order", 42), effect="replaced")],
    triggers=[
        DryRunTriggerEffect(
            trigger_id=format_public_id("trigger", 7),
            effect="replaced",
            leg="stop_loss",
            if_unfilled=True,
        ),
        DryRunTriggerEffect(
            effect="installed",
            leg="stop_loss",
            replaces_trigger_id=format_public_id("trigger", 7),
        ),
        DryRunTriggerEffect(
            trigger_id=format_public_id("trigger", 8), effect="paused", pause_kept=True
        ),
    ],
    ended_order_list_ids=[format_public_id("order_list", 9)],
    unplaced_legs=[DryRunUnplacedLeg(leg="take_profit", code="ERROR_CODE_BAD_PRICE")],
    market_checks=[
        MarketCheck(kind="price_band", result="passed", observed_at_ms=1_699_999_999_250),
        MarketCheck(kind="trigger_state", result="not_checked"),
    ],
    modify_action="replaced",
)

# Each RPC: its request type, the answer to a dry run, the answer otherwise.
ANSWERS: dict[str, tuple[type[Message], Callable[[orders.DryRunResult | None], Message]]] = {
    "ModifyOrder": (
        orders.ModifyOrderRequest,
        lambda dry: (
            orders.ModifyOrderResponse(dry_run_result=dry)
            if dry
            else orders.ModifyOrderResponse(old_order_id=42, final_order_id=42, action_taken=1)
        ),
    ),
    "CancelOrder": (
        orders.CancelOrderRequest,
        lambda dry: (
            orders.CancelOrderResponse(order_id=42, dry_run_result=dry)
            if dry
            else orders.CancelOrderResponse(order_id=42, status=orders.CancelOrderResponse.ACCEPTED)
        ),
    ),
    "CancelOrderList": (
        orders.CancelOrderListRequest,
        lambda dry: (
            orders.CancelOrderListResponse(order_list_id=9, dry_run_result=dry)
            if dry
            else orders.CancelOrderListResponse(order_list_id=9, revision=2)
        ),
    ),
    "ModifyTrigger": (
        triggers.ModifyTriggerRequest,
        lambda dry: (
            triggers.ModifyTriggerResponse(trigger_id=7, dry_run_result=dry)
            if dry
            else triggers.ModifyTriggerResponse(trigger_id=7, status=triggers.STATUS_ARMED)
        ),
    ),
    "PauseTrigger": (
        triggers.PauseTriggerRequest,
        lambda dry: (
            triggers.PauseTriggerResponse(trigger_id=7, dry_run_result=dry)
            if dry
            else triggers.PauseTriggerResponse(trigger_id=7, status=triggers.STATUS_PAUSED)
        ),
    ),
    "ResumeTrigger": (
        triggers.ResumeTriggerRequest,
        lambda dry: (
            triggers.ResumeTriggerResponse(trigger_id=7, dry_run_result=dry)
            if dry
            else triggers.ResumeTriggerResponse(trigger_id=7, status=triggers.STATUS_ARMED)
        ),
    ),
    "CancelTrigger": (
        triggers.CancelTriggerRequest,
        lambda dry: (
            triggers.CancelTriggerResponse(trigger_id=7, dry_run_result=dry)
            if dry
            else triggers.CancelTriggerResponse(trigger_id=7, status=triggers.STATUS_CANCELED)
        ),
    ),
    "CancelOco": (
        triggers.CancelOcoRequest,
        lambda dry: (
            triggers.CancelOcoResponse(order_list_id=9, dry_run_result=dry)
            if dry
            else triggers.CancelOcoResponse(order_list_id=9, status=triggers.STATUS_CANCELED)
        ),
    ),
}

CALLS: dict[str, Callable[[AsyncPolyester, dict[str, Any]], Awaitable[Any]]] = {
    "ModifyOrder": lambda c, kw: c.orders.modify(
        key=OrderId(42), symbol="BTC-USDT", new_price="100", **kw
    ),
    "CancelOrder": lambda c, kw: c.orders.cancel(key=OrderId(42), **kw),
    "CancelOrderList": lambda c, kw: c.orders.cancel_order_list(order_list_id=9, **kw),
    "ModifyTrigger": lambda c, kw: c.triggers.modify(
        trigger_id=7, symbol="BTC-USDT", trigger_price="100", **kw
    ),
    "PauseTrigger": lambda c, kw: c.triggers.pause(trigger_id=7, **kw),
    "ResumeTrigger": lambda c, kw: c.triggers.resume(trigger_id=7, **kw),
    "CancelTrigger": lambda c, kw: c.triggers.cancel(trigger_id=7, **kw),
    "CancelOco": lambda c, kw: c.triggers.cancel_oco(order_list_id=9, **kw),
}


class _Answers:
    def __init__(self) -> None:
        self.dry: orders.DryRunResult | None = None
        self.seen: list[Message] = []


@pytest_asyncio.fixture(loop_scope="function")
async def client() -> AsyncIterator[tuple[AsyncPolyester, _Answers]]:
    answers = _Answers()

    async def handler(req: ParsedRequest) -> HttpScript:
        rpc = req.path.rsplit("/", 1)[-1]
        request_type, answer = ANSWERS[rpc]
        answers.seen.append(read_connect_request(req, request_type))
        return connect_response(req, answer(answers.dry))

    http = await MockHttpServer.spawn(handler)
    creds = make_test_credentials()
    polyester = AsyncPolyester(
        api_url=http.base_url,
        api_key_id=creds.key_id,
        api_private_key=creds.private_key,
        hydrate_catalogs=False,
    )
    polyester.catalogs.hydrate_spot_config(
        {
            "pairs": [
                {
                    "symbol": "BTC-USDT",
                    "symbol_id": 1,
                    "base_quantity_scale": 8,
                    "quote_quantity_scale": 6,
                }
            ]
        }
    )
    try:
        yield polyester, answers
    finally:
        await polyester.aclose()
        await http.aclose()


@pytest.mark.parametrize("rpc", list(CALLS))
async def test_a_dry_run_sends_dry_run_and_reads_its_result(
    client: tuple[AsyncPolyester, _Answers], rpc: str
) -> None:
    polyester, answers = client
    answers.dry = ADMISSIBLE
    result = await CALLS[rpc](polyester, {"dry_run": True})
    assert answers.seen[-1].dry_run is True  # type: ignore[attr-defined]
    dry = result.dry_run_result
    assert dry is not None
    # Prices of a modify name its market; the other answers name none.
    assert [c.price.ticks if c.price else None for c in dry.market_checks] == [
        100_000_000_000,
        None,
    ]
    unbound = [msgspec.structs.replace(c, price=None) for c in dry.market_checks]
    assert msgspec.structs.replace(dry, market_checks=unbound) == EXPECTED


@pytest.mark.parametrize("rpc", list(CALLS))
async def test_a_refused_dry_run_reads_the_refusal(
    client: tuple[AsyncPolyester, _Answers], rpc: str
) -> None:
    polyester, answers = client
    answers.dry = orders.DryRunResult(
        admissible=False,
        evaluated_at=EVALUATED,
        rejection=orders.ErrorDetail(code=orders.ERROR_CODE_INSUFFICIENT_FUNDS),
    )
    result = await CALLS[rpc](polyester, {"dry_run": True})
    dry = result.dry_run_result
    assert dry is not None and not dry.admissible
    assert dry.rejection is not None
    assert dry.rejection.code == "ERROR_CODE_INSUFFICIENT_FUNDS"
    assert dry.holds == []


@pytest.mark.parametrize("rpc", list(CALLS))
async def test_without_dry_run_nothing_changes(
    client: tuple[AsyncPolyester, _Answers], rpc: str
) -> None:
    polyester, answers = client
    result = await CALLS[rpc](polyester, {})
    assert answers.seen[-1].dry_run is False  # type: ignore[attr-defined]
    assert result.dry_run_result is None


@pytest.mark.parametrize("rpc", list(CALLS))
async def test_a_dry_run_that_is_not_a_bool_is_refused_before_sending(
    client: tuple[AsyncPolyester, _Answers], rpc: str
) -> None:
    polyester, answers = client
    with pytest.raises(PolyesterValidationError, match="dry_run must be a bool"):
        await CALLS[rpc](polyester, {"dry_run": "yes"})
    assert answers.seen == []


def test_a_dry_run_names_a_resumes_terms_and_an_exit_too_small() -> None:
    """A resumed trigger names its price, which a trailing stop has none of,
    and its order's self-trade prevention mode. An exit too small to place an
    order is named, and an effect this SDK does not know never reads as none."""
    effect = orders.DryRunTriggerEffect
    unknown = effect(trigger_id=12)
    unknown.MergeFromString(b"\x10\x63")  # effect = 99
    result = dry_run_result_from_proto(
        orders.DryRunResult(
            triggers=[
                effect(
                    trigger_id=9,
                    effect=effect.RESUMED,
                    trigger_price_ticks=67_000_000_000_000,
                    self_trade_prevention_mode=orders.EXPIRE_MAKER,
                ),
                effect(
                    trigger_id=10,
                    effect=effect.RESUMED,
                    self_trade_prevention_mode=orders.EXPIRE_TAKER,
                ),
                effect(trigger_id=11, effect=effect.ENDS_BELOW_MINIMUM, leg=effect.STOP_LOSS),
                unknown,
            ]
        ),
        symbol="BTC-USDT",
    )
    stop, trailing, small, newer = result.triggers
    assert stop.effect == "resumed"
    assert stop.trigger_price is not None
    assert (stop.trigger_price.ticks, stop.trigger_price.symbol) == (67_000_000_000_000, "BTC-USDT")
    assert stop.self_trade_prevention_mode == "expire_maker"
    assert trailing.trigger_price is None
    assert trailing.self_trade_prevention_mode == "expire_taker"
    assert (small.effect, small.leg) == ("ends_below_minimum", "stop_loss")
    assert (small.trigger_price, small.self_trade_prevention_mode) == (None, "")
    assert newer.effect
