"""A trigger ID of 0 on a trigger modify, and a symbol ID of 0 on a create-OCO,
never hide a later field's own code.

The API's request validation lists every field a request breaks and answers
the first precise code among them: a zero ID's rule answers
ERROR_CODE_VALIDATION_ERROR, so a field refused with a code of its own, such
as a zero trigger price, answers that code, with the field's violation. The
ID's refusal still answers when nothing else is refused, before the handler's
checks (an empty patch, an OCO's decrement mode) and before a mistake the
request cannot carry (an unknown label, a price finer than its tick).
"""

from __future__ import annotations

from typing import Any

import pytest

from polyester.codecs.pure_bridge import pure as impl
from polyester.pure import polyester as pure
from tests.unit.pure_equivalence import (
    MARKET,
    SYMBOL,
    assert_same,
    pure_outcome,
    sdk_client,
    sdk_outcome,
)

ZERO_TRIGGER = "trg_1"
VALIDATION_ERROR = "ERROR_CODE_VALIDATION_ERROR"

# A modify field refused with a code of its own, and the violation the API
# lists for it.
MODIFY_FIELDS = [
    ({"trigger_price": "0"}, "ERROR_CODE_TRIGGER_PRICE_INVALID", "trigger_price_ticks", "int64.gt"),
    (
        {"trailing_distance_ticks": 0},
        "ERROR_CODE_TRAILING_DISTANCE_INVALID",
        "trailing_distance_ticks",
        "int64.gt",
    ),
    (
        {"trailing_distance_bps": 0},
        "ERROR_CODE_TRAILING_DISTANCE_INVALID",
        "trailing_distance_bps",
        "int32.gte_lte",
    ),
    (
        {"max_slippage_ticks": -1},
        "ERROR_CODE_SLIPPAGE_TICKS_INVALID",
        "max_slippage_ticks",
        "int64.gte",
    ),
    ({"max_slippage_bps": -1}, "ERROR_CODE_SLIPPAGE_BPS_INVALID", "max_slippage_bps", "int32.gte"),
]
MODIFY_IDS = [next(iter(fields)) for fields, *_ in MODIFY_FIELDS]


def _refusal(call: Any) -> ValueError:
    with pytest.raises(ValueError) as refused:
        call()
    return refused.value


def _first_violation(exc: BaseException) -> tuple[str, str]:
    violations = getattr(exc, "violations", None) or []
    assert violations, f"{exc!r} carries no violation"
    first = violations[0]
    return first["field_path"], first["rule_id"]


@pytest.mark.parametrize("trigger_id", ["trg_2", ZERO_TRIGGER])
@pytest.mark.parametrize(("fields", "code", "path", "rule"), MODIFY_FIELDS, ids=MODIFY_IDS)
def test_a_modify_fields_own_code_answers(
    trigger_id: str, fields: dict[str, Any], code: str, path: str, rule: str
) -> None:
    exc = _refusal(lambda: pure.triggers.modify(MARKET, trigger_id=trigger_id, **fields))
    assert exc.code == code  # type: ignore[attr-defined]
    assert _first_violation(exc) == (path, rule)


@pytest.mark.parametrize(
    "fields",
    [{"trigger_price": "100"}, {}, {"trigger_price": "1.001"}],
    ids=["valid patch", "empty patch", "price finer than its tick"],
)
def test_a_zero_trigger_id_answers_when_nothing_precise_follows(fields: dict[str, Any]) -> None:
    exc = _refusal(lambda: pure.triggers.modify(MARKET, trigger_id=ZERO_TRIGGER, **fields))
    assert exc.code == VALIDATION_ERROR  # type: ignore[attr-defined]
    assert _first_violation(exc) == ("trigger_id", "fixed64.gt")


VALID_OCO: dict[str, Any] = {
    "side": "sell",
    "qty": "0.001",
    "take_profit": {"trigger_price": "70000", "order_type": "limit", "limit_price": "71000"},
    "stop_loss": {"trigger_price": "60000"},
}
OCO_FIELDS = [
    ({"qty": "0"}, "ERROR_CODE_TRIGGER_QTY_INVALID", "oco.qty_scaled", "int64.gt"),
    (
        {"stop_loss": {"trigger_price": "0"}},
        "ERROR_CODE_TRIGGER_PRICE_INVALID",
        "oco.stop_loss.trigger_price_ticks",
        "int64.gt",
    ),
    (
        {"take_profit": {"trigger_price": "70000", "order_type": "limit", "limit_price": "0"}},
        "ERROR_CODE_BAD_PRICE",
        "oco.take_profit.child.limit_gtc.price_ticks",
        "int64.gt",
    ),
]
OCO_FIELDS += [
    (
        {"client_list_id": ""},
        "ERROR_CODE_CLIENT_LIST_ID_INVALID",
        "oco.client_list_id",
        "string.min_len",
    ),
    (
        {"client_list_id": "bad id"},
        "ERROR_CODE_CLIENT_LIST_ID_INVALID",
        "oco.client_list_id",
        "string.pattern",
    ),
]
OCO_IDS = [
    "qty",
    "stop-loss trigger price",
    "take-profit limit price",
    "empty client list ID",
    "bad client list ID",
]


def _oco(symbol_id: int, **changes: Any) -> Any:
    market = {**MARKET, "symbolId": symbol_id} if symbol_id != MARKET["symbolId"] else MARKET
    return impl._oco_request(
        SYMBOL,
        symbol_id,
        changes.get("side", VALID_OCO["side"]),
        changes.get("qty", VALID_OCO["qty"]),
        changes.get("take_profit", VALID_OCO["take_profit"]),
        changes.get("stop_loss", VALID_OCO["stop_loss"]),
        market["baseQuantityScale"],
        **{
            k: v
            for k, v in changes.items()
            if k in ("client_list_id", "self_trade_prevention_mode")
        },
    )


@pytest.mark.parametrize("symbol_id", [MARKET["symbolId"], 0])
@pytest.mark.parametrize(("fields", "code", "path", "rule"), OCO_FIELDS, ids=OCO_IDS)
def test_an_oco_fields_own_code_answers(
    symbol_id: int, fields: dict[str, Any], code: str, path: str, rule: str
) -> None:
    exc = _refusal(lambda: _oco(symbol_id, **fields))
    assert exc.code == code  # type: ignore[attr-defined]
    assert _first_violation(exc) == (path, rule)


@pytest.mark.parametrize(
    "fields",
    [{}, {"side": "hold"}, {"self_trade_prevention_mode": "decrement"}],
    ids=["valid", "side label", "decrement"],
)
def test_a_zero_oco_symbol_id_answers_when_nothing_precise_follows(fields: dict[str, Any]) -> None:
    exc = _refusal(lambda: _oco(0, **fields))
    assert exc.code == VALIDATION_ERROR  # type: ignore[attr-defined]
    assert _first_violation(exc) == ("oco.symbol_id", "uint32.gt")


@pytest.mark.parametrize(("fields", "code", "path", "rule"), MODIFY_FIELDS, ids=MODIFY_IDS)
async def test_the_sdk_refuses_a_modify_as_pure_does(
    fields: dict[str, Any], code: str, path: str, rule: str
) -> None:
    async with sdk_client() as client:
        sdk = await sdk_outcome(
            lambda: client.triggers.modify(trigger_id=ZERO_TRIGGER, symbol=SYMBOL, **fields)
        )
    built = pure_outcome(lambda: pure.triggers.modify(MARKET, trigger_id=ZERO_TRIGGER, **fields))
    assert getattr(sdk.error, "code", None) == code
    assert_same(sdk, built)
