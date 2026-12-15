"""Four trigger refusals made before sending read as the exchange answers them.

The Triggers API checks a standalone trailing stop's maximum price
(``limit_price``) by its side, then its distance and activation, then its
slippage cap, and a modify for a field to change:

- a SELL trailing stop given a maximum:
  ``ERROR_CODE_TRAILING_LIMIT_PRICE_BUY_ONLY``,
  ``trigger.trailing_stop.limit_price_ticks`` / ``sell_unset``;
- a BUY trailing stop whose maximum is below its activation price:
  ``ERROR_CODE_BAD_PRICE``, the same path / ``buy_at_least_activation``;
- a ``max_slippage_bps`` of 10000: ``ERROR_CODE_MAX_SLIPPAGE_INVALID``,
  ``trigger.trailing_stop.max_slippage_bps`` / ``sell_below_10000``
  or ``buy_below_10000``, with the exchange's message;
- a modify with no field to change: ``ERROR_CODE_TRIGGER_PATCH_EMPTY``,
  ``""`` / ``patch_empty``.

When two occur, the side rule on the maximum comes before the slippage cap.
``polyester.codecs``, ``polyester.pure`` and both clients refuse alike, and
nothing is sent.
"""

from __future__ import annotations

from typing import Any
from unittest.mock import patch

import pytest

from polyester import AsyncPolyester, Polyester
from polyester.codecs.triggers import create_trigger_to_proto, modify_trigger_to_proto
from polyester.errors import PolyesterValidationError
from polyester.pure import polyester as pure
from tests.hardening_support import make_test_credentials
from tests.unit.pure_equivalence import MARKET
from tests.unit.support import CaptureUnary

LIMIT = "trigger.trailing_stop.limit_price_ticks"
SLIPPAGE = "trigger.trailing_stop.max_slippage_bps"
SELL_UNSET = (
    "trailing_stop with side=sell does not take limit_price; the maximum price applies to buys only"
)
BELOW_ACTIVATION = "trailing_stop with side=buy requires limit_price at least activation_price"
SELL_10000 = "max_slippage_bps must be below 10000 for a SELL trailing stop"
BUY_10000 = "max_slippage_bps must be below 10000 for a BUY trailing stop"
PATCH_EMPTY = (
    "modify requires at least one of trigger_price, trailing_distance_ticks, "
    "trailing_distance_bps, activation_price, max_slippage_ticks, or max_slippage_bps"
)
SPOT = {
    "pairs": [
        {
            "symbol": "BTC-USDT",
            "symbol_id": 1,
            "base_quantity_scale": 8,
            "quote_quantity_scale": 6,
        }
    ]
}

Seen = tuple[str, str | None, list[tuple[str, str, str]]]

# (side, options) of a standalone trailing stop, and what it is refused with.
CREATE: dict[str, tuple[str, dict[str, Any], Seen]] = {
    "sell with a maximum": (
        "sell",
        {"limit_price": "100"},
        (
            SELL_UNSET,
            "ERROR_CODE_TRAILING_LIMIT_PRICE_BUY_ONLY",
            [(LIMIT, "sell_unset", SELL_UNSET)],
        ),
    ),
    "buy with a maximum below its activation price": (
        "buy",
        {"limit_price": "100", "activation_price": "110"},
        (
            BELOW_ACTIVATION,
            "ERROR_CODE_BAD_PRICE",
            [(LIMIT, "buy_at_least_activation", BELOW_ACTIVATION)],
        ),
    ),
    "sell with a slippage cap of 10000": (
        "sell",
        {"max_slippage_bps": 10_000},
        (
            SELL_10000,
            "ERROR_CODE_MAX_SLIPPAGE_INVALID",
            [(SLIPPAGE, "sell_below_10000", SELL_10000)],
        ),
    ),
    "buy with a slippage cap of 10000": (
        "buy",
        {"limit_price": "100", "max_slippage_bps": 10_000},
        (
            BUY_10000,
            "ERROR_CODE_MAX_SLIPPAGE_INVALID",
            [(SLIPPAGE, "buy_below_10000", BUY_10000)],
        ),
    ),
    # The side rule on the maximum comes before the slippage cap.
    "sell with a maximum and a slippage cap of 10000": (
        "sell",
        {"limit_price": "100", "max_slippage_bps": 10_000},
        (
            SELL_UNSET,
            "ERROR_CODE_TRAILING_LIMIT_PRICE_BUY_ONLY",
            [(LIMIT, "sell_unset", SELL_UNSET)],
        ),
    ),
    "buy below its activation price with a slippage cap of 10000": (
        "buy",
        {"limit_price": "100", "activation_price": "110", "max_slippage_bps": 10_000},
        (
            BELOW_ACTIVATION,
            "ERROR_CODE_BAD_PRICE",
            [(LIMIT, "buy_at_least_activation", BELOW_ACTIVATION)],
        ),
    ),
}


def _seen(refusal: PolyesterValidationError) -> Seen:
    return (
        str(refusal),
        refusal.code,
        [(v.field_path, v.rule_id, v.message) for v in refusal.violations],
    )


def _pure_seen(refusal: ValueError) -> Seen:
    violations = getattr(refusal, "violations", None) or []
    return (
        str(refusal),
        getattr(refusal, "code", None),
        [(v["field_path"], v["rule_id"], v["message"]) for v in violations],
    )


def _options(side: str, options: dict[str, Any]) -> dict[str, Any]:
    return {
        "trigger_type": "trailing_stop",
        "side": side,
        "qty": "0.002",
        "trailing_distance_bps": 100,
        **options,
    }


@pytest.mark.parametrize(("side", "options", "seen"), CREATE.values(), ids=CREATE.keys())
def test_the_codec_refuses_a_trailing_stop_as_the_exchange(
    side: str, options: dict[str, Any], seen: Seen
) -> None:
    with pytest.raises(PolyesterValidationError) as refused:
        create_trigger_to_proto(
            symbol="BTC-USDT", symbol_id=1, quantity_scale=8, **_options(side, options)
        )
    assert type(refused.value) is PolyesterValidationError
    assert _seen(refused.value) == seen


@pytest.mark.parametrize(("side", "options", "seen"), CREATE.values(), ids=CREATE.keys())
def test_pure_refuses_a_trailing_stop_as_the_exchange(
    side: str, options: dict[str, Any], seen: Seen
) -> None:
    with pytest.raises(ValueError) as refused:
        pure.triggers.create(MARKET, **_options(side, options))
    assert _pure_seen(refused.value) == seen


@pytest.mark.parametrize(
    ("side", "options"),
    [
        ("sell", {"max_slippage_bps": 9_999}),
        ("buy", {"limit_price": "100", "max_slippage_bps": 9_999}),
    ],
)
def test_a_slippage_cap_below_10000_is_sent(side: str, options: dict[str, Any]) -> None:
    built = create_trigger_to_proto(
        symbol="BTC-USDT", symbol_id=1, quantity_scale=8, **_options(side, options)
    )
    assert built.trigger.trailing_stop.max_slippage_bps == 9_999


@pytest.mark.parametrize("side", ["sell", "buy"])
def test_a_slippage_cap_of_zero_keeps_its_refusal(side: str) -> None:
    options = (
        {"max_slippage_bps": 0} if side == "sell" else {"limit_price": "100", "max_slippage_bps": 0}
    )
    with pytest.raises(PolyesterValidationError) as refused:
        create_trigger_to_proto(
            symbol="BTC-USDT", symbol_id=1, quantity_scale=8, **_options(side, options)
        )
    assert (str(refused.value), refused.value.code) == (
        "max_slippage_bps must be between 1 and 10000",
        "ERROR_CODE_SLIPPAGE_BPS_INVALID",
    )


PATCH_EMPTY_SEEN: Seen = (
    PATCH_EMPTY,
    "ERROR_CODE_TRIGGER_PATCH_EMPTY",
    [("", "patch_empty", PATCH_EMPTY)],
)


def test_the_codec_refuses_a_modify_with_no_field_to_change() -> None:
    with pytest.raises(PolyesterValidationError) as refused:
        modify_trigger_to_proto(trigger_id="trg_2", symbol_id=1)
    assert type(refused.value) is PolyesterValidationError
    assert _seen(refused.value) == PATCH_EMPTY_SEEN


def test_pure_refuses_a_modify_with_no_field_to_change() -> None:
    with pytest.raises(ValueError) as refused:
        pure.triggers.modify(MARKET, trigger_id="trg_2")
    assert _pure_seen(refused.value) == PATCH_EMPTY_SEEN


def _async_client() -> AsyncPolyester:
    creds = make_test_credentials()
    client = AsyncPolyester(
        api_url="http://127.0.0.1:9",
        api_key_id=creds.key_id,
        api_private_key=creds.private_key,
        hydrate_catalogs=False,
    )
    client.catalogs.hydrate_spot_config(SPOT)
    return client


@pytest.mark.asyncio
async def test_the_async_client_refuses_them_and_sends_nothing() -> None:
    capture = CaptureUnary(None)
    with (
        patch("polyester.services.triggers.unary_auth_decoded", capture),
        patch("polyester.services.triggers.unary_auth_decoded_retry_unavailable", capture),
    ):
        async with _async_client() as client:
            for side, options, seen in CREATE.values():
                with pytest.raises(PolyesterValidationError) as refused:
                    await client.triggers.create(symbol="BTC-USDT", **_options(side, options))
                assert _seen(refused.value) == seen
            with pytest.raises(PolyesterValidationError) as refused:
                await client.triggers.modify(trigger_id="trg_2", symbol="BTC-USDT")
            assert _seen(refused.value) == PATCH_EMPTY_SEEN
    assert capture.calls == 0


def test_the_sync_client_refuses_them_and_sends_nothing() -> None:
    capture = CaptureUnary(None)
    with (
        patch("polyester.services.triggers.unary_auth_decoded", capture),
        patch("polyester.services.triggers.unary_auth_decoded_retry_unavailable", capture),
        Polyester(api_url="http://127.0.0.1:9", hydrate_catalogs=False) as client,
    ):
        client.catalogs.hydrate_spot_config(SPOT)
        for side, options, seen in CREATE.values():
            with pytest.raises(PolyesterValidationError) as refused:
                client.triggers.create(symbol="BTC-USDT", **_options(side, options))
            assert _seen(refused.value) == seen
        with pytest.raises(PolyesterValidationError) as refused:
            client.triggers.modify(trigger_id="trg_2", symbol="BTC-USDT")
        assert _seen(refused.value) == PATCH_EMPTY_SEEN
    assert capture.calls == 0
