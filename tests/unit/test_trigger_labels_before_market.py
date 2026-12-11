"""A trigger create's or an OCO's mistake that the server's request validation
refuses needs no pair: a label no value of its field names (side, order type,
time in force, trigger type, self-trade prevention mode, trigger price
source), a quantity of 0, a malformed client trigger ID. The server refuses
it before it authorises the sub-account and looks the market up, so it is
refused before a market the catalogs do not list, or whose scale they lack,
and before a sub-account of 0. Its code, message and violations are those of
the same mistake on a listed market. Nothing is sent.
"""

from __future__ import annotations

from collections.abc import Callable
from typing import Any
from unittest.mock import MagicMock

import pytest
from pytest_httpserver import HTTPServer
from werkzeug import Request, Response

from polyester import AsyncPolyester, Quantity
from polyester.catalogs import CatalogManager
from polyester.errors import PolyesterCatalogHydrationError, PolyesterValidationError
from polyester.services.triggers import AsyncTriggersService
from tests.unit.test_local_refusal_contract_codes import (
    _CREDS,
    _DOGE_OCO,
    _DOGE_STOP,
    _NO_DOGE_SCALE,
    _UNKNOWN_DOGE,
    SPOT_CONFIG,
)

_STP = (
    "ERROR_CODE_INVALID_STP_MODE",
    "self_trade_prevention_mode must be expire_taker, expire_maker, expire_both, or decrement",
)
_SOURCE = (
    "ERROR_CODE_TRIGGER_PRICE_SOURCE_UNSUPPORTED",
    "trigger_price_source must be last or index",
)
_SIDE = ("ERROR_CODE_INVALID_SIDE", "side must be buy or sell")
_TYPE = ("ERROR_CODE_INVALID_ORDER_TYPE", "order_type must be limit or market")
_TIF = ("ERROR_CODE_INVALID_TIME_IN_FORCE", "tif must be one of 'gtc', 'ioc', or 'fok'")
_TRIGGER_TYPE = (
    "ERROR_CODE_INVALID_TRIGGER_TYPE",
    "trigger_type must be stop_loss, take_profit, trailing_stop, twap, ladder, or pov",
)
_QTY = ("ERROR_CODE_TRIGGER_QTY_INVALID", "qty must be positive")
_TRIGGER_ID = (
    "ERROR_CODE_CLIENT_TRIGGER_ID_INVALID",
    "client_trigger_id must be 1 to 36 bytes of UTF-8",
)
_LEG_SOURCE = (
    "ERROR_CODE_TRIGGER_PRICE_SOURCE_UNSUPPORTED",
    "take_profit.trigger_price_source must be last or index",
)

Send = Callable[[Any], Any]

# (name, call on a triggers service, the refusal it must raise). Each names
# DOGE-USDT, which the catalogs do not list.
_CASES: list[tuple[str, Send, tuple[str, str]]] = [
    ("create STP label", lambda t: t.create(**_DOGE_STOP, self_trade_prevention_mode="nope"), _STP),
    (
        "create price source label",
        lambda t: t.create(**_DOGE_STOP, trigger_price_source="nope"),
        _SOURCE,
    ),
    ("create side label", lambda t: t.create(**{**_DOGE_STOP, "side": "up"}), _SIDE),
    ("create order type label", lambda t: t.create(**_DOGE_STOP, order_type="weird"), _TYPE),
    (
        "create time in force label",
        lambda t: t.create(**_DOGE_STOP, order_type="limit", limit_price="89", tif="zzz"),
        _TIF,
    ),
    (
        "create trigger type label",
        lambda t: t.create(**{**_DOGE_STOP, "trigger_type": "zzz"}),
        _TRIGGER_TYPE,
    ),
    (
        "create STP label and a sub-account of 0",
        lambda t: t.create(**_DOGE_STOP, self_trade_prevention_mode="nope", sub_account_id=0),
        _STP,
    ),
    # The quantity (field 2) and the client trigger ID (field 5) come before
    # the STP mode (field 4 of the intent, after the trigger), as on a listed market.
    (
        "create qty 0 and STP label",
        lambda t: t.create(**{**_DOGE_STOP, "qty": "0"}, self_trade_prevention_mode="nope"),
        _QTY,
    ),
    (
        "create client trigger ID and STP label",
        lambda t: t.create(**_DOGE_STOP, client_trigger_id="", self_trade_prevention_mode="nope"),
        _TRIGGER_ID,
    ),
    ("OCO STP label", lambda t: t.create_oco(**_DOGE_OCO, self_trade_prevention_mode="nope"), _STP),
    ("OCO side label", lambda t: t.create_oco(**{**_DOGE_OCO, "side": "up"}), _SIDE),
    (
        "OCO leg price source label",
        lambda t: t.create_oco(
            **{**_DOGE_OCO, "take_profit": {"trigger_price": "110", "trigger_price_source": "nope"}}
        ),
        _LEG_SOURCE,
    ),
]


def _loading_triggers() -> AsyncTriggersService:
    """A triggers service whose catalogs load BTC-USDT when awaited, so a
    market they do not list is refused as unknown."""
    catalogs = CatalogManager()

    async def load() -> None:
        catalogs.hydrate_spot_config(SPOT_CONFIG)

    return AsyncTriggersService(MagicMock(), catalogs, None, wait_for_catalogs=load)


@pytest.mark.parametrize(("name", "send", "want"), _CASES, ids=[c[0] for c in _CASES])
async def test_a_schema_mistake_comes_before_an_unknown_market(
    name: str, send: Send, want: tuple[str, str]
) -> None:
    with pytest.raises(PolyesterValidationError) as caught:
        await send(_loading_triggers())
    assert (caught.value.code, str(caught.value)) == want


@pytest.mark.parametrize(("name", "send", "want"), _CASES, ids=[c[0] for c in _CASES])
async def test_a_schema_mistake_comes_before_a_market_with_no_scale(
    httpserver: HTTPServer, name: str, send: Send, want: tuple[str, str]
) -> None:
    """With no catalog wait, a market the catalogs do not list has no scale:
    the schema's mistake still comes first, and nothing is sent."""
    seen: list[Request] = []

    def handler(request: Request) -> Response:
        seen.append(request)
        return Response("{}", status=500, content_type="application/json")

    httpserver.expect_request("").respond_with_handler(handler)
    client = AsyncPolyester(
        api_url=httpserver.url_for("").rstrip("/"),
        api_key_id=_CREDS.key_id,
        api_private_key=_CREDS.private_key,
        hydrate_catalogs=False,
    )
    client.catalogs.hydrate_spot_config(SPOT_CONFIG)
    async with client:
        with pytest.raises(PolyesterValidationError) as caught:
            await send(client.triggers)
    assert (caught.value.code, str(caught.value)) == want
    assert seen == []


@pytest.mark.parametrize(
    "send",
    [
        lambda t: t.create(**_DOGE_STOP, self_trade_prevention_mode="expire_taker"),
        lambda t: t.create_oco(**_DOGE_OCO),
    ],
    ids=["create", "OCO"],
)
async def test_with_no_schema_mistake_the_market_is_refused(send: Send) -> None:
    with pytest.raises(PolyesterValidationError) as caught:
        await send(_loading_triggers())
    assert (caught.value.code, str(caught.value)) == ("ERROR_CODE_UNKNOWN_SYMBOL", _UNKNOWN_DOGE)


async def test_with_no_schema_mistake_a_market_with_no_scale_is_refused(
    httpserver: HTTPServer,
) -> None:
    client = AsyncPolyester(
        api_url=httpserver.url_for("").rstrip("/"),
        api_key_id=_CREDS.key_id,
        api_private_key=_CREDS.private_key,
        hydrate_catalogs=False,
    )
    client.catalogs.hydrate_spot_config(SPOT_CONFIG)
    async with client:
        with pytest.raises(PolyesterValidationError) as caught:
            await client.triggers.create(**_DOGE_STOP)
    assert (caught.value.code, str(caught.value)) == (None, _NO_DOGE_SCALE)


async def _hydration_failed() -> None:
    raise PolyesterCatalogHydrationError("catalog hydration failed", catalog="spot_config")


@pytest.mark.parametrize(
    "send",
    [
        lambda t: t.create(**_DOGE_STOP, self_trade_prevention_mode="nope"),
        lambda t: t.create(
            **{**_DOGE_STOP, "symbol": "BTC-USDT"}, self_trade_prevention_mode="nope"
        ),
        lambda t: t.create(**_DOGE_STOP, self_trade_prevention_mode="nope", sub_account_id=0),
        lambda t: t.create_oco(**_DOGE_OCO, self_trade_prevention_mode="nope"),
    ],
    ids=["create on DOGE", "create on BTC", "create with a sub-account of 0", "OCO"],
)
async def test_a_failed_catalog_load_comes_before_a_schema_mistake(send: Send) -> None:
    """A catalog load that fails is raised as it is, before any refusal of the
    request, as the Go and Rust SDKs raise it."""
    triggers = AsyncTriggersService(
        MagicMock(), CatalogManager(), None, wait_for_catalogs=_hydration_failed
    )
    with pytest.raises(PolyesterCatalogHydrationError):
        await send(triggers)


@pytest.mark.parametrize(
    ("qty", "want"),
    [
        # Finer than any pair's scale (18 decimal places): refused without
        # the pair, as the Go SDK refuses it.
        (
            "0.0000000000000000001",
            (
                "ERROR_CODE_QTY_STEP_SIZE",
                "qty supports at most 18 decimal places: 0.0000000000000000001",
            ),
        ),
        # Finer than a pair's scale but not than every pair's: it waits for
        # the pair, so the unknown market is refused.
        ("0.0000000001", ("ERROR_CODE_UNKNOWN_SYMBOL", _UNKNOWN_DOGE)),
    ],
    ids=["19 decimal places", "10 decimal places"],
)
async def test_a_quantity_waits_for_the_pair_unless_finer_than_any(
    qty: str, want: tuple[str, str]
) -> None:
    with pytest.raises(PolyesterValidationError) as caught:
        await _loading_triggers().create(**{**_DOGE_STOP, "qty": qty})
    assert (caught.value.code, str(caught.value)) == want


# A quantity bound to its market, as a typed Quantity is: the pair the
# request is checked with before the market lookup never refuses it as bound
# to another market. Its mistakes and the unknown market are refused as they
# are for a quantity written as a decimal.
_DOGE_QTY = Quantity.from_scaled(1_000_000, scale=8, symbol="DOGE-USDT", symbol_id=9)


@pytest.mark.parametrize(
    ("send", "want"),
    [
        (
            lambda t: t.create(**{**_DOGE_STOP, "qty": _DOGE_QTY}),
            ("ERROR_CODE_UNKNOWN_SYMBOL", _UNKNOWN_DOGE),
        ),
        (
            lambda t: t.create(
                **{**_DOGE_STOP, "qty": _DOGE_QTY}, self_trade_prevention_mode="nope"
            ),
            _STP,
        ),
        (
            lambda t: t.create_oco(**{**_DOGE_OCO, "qty": _DOGE_QTY}),
            ("ERROR_CODE_UNKNOWN_SYMBOL", _UNKNOWN_DOGE),
        ),
        (
            lambda t: t.create_oco(
                **{**_DOGE_OCO, "qty": _DOGE_QTY}, self_trade_prevention_mode="nope"
            ),
            _STP,
        ),
    ],
    ids=["create", "create STP label", "OCO", "OCO STP label"],
)
async def test_a_quantity_bound_to_its_market_is_not_refused_for_its_binding(
    send: Send, want: tuple[str, str]
) -> None:
    with pytest.raises(PolyesterValidationError) as caught:
        await send(_loading_triggers())
    assert (caught.value.code, str(caught.value)) == want
