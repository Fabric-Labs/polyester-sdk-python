"""A refusal of a whole batch replace request, the SDK's own check before
sending included, names a batch item's field under its index (``items[i]``),
as the contract's ``FieldViolation.field_path`` says and as the Rust SDK names
it. A modify has no items and names the field alone."""

from __future__ import annotations

import pytest

from polyester import AsyncPolyester, Price, Quantity
from polyester.codecs.orders import (
    batch_replace_item_to_proto,
    batch_replace_orders_to_proto,
    modify_order_to_proto,
)
from polyester.errors import PolyesterValidationError
from polyester.models import AttachedRisk, BatchReplaceItem, ClientOrderId
from polyester.models.trading import TrailingStop
from tests.hardening_support import make_test_credentials

_BELOW_ACTIVATION = AttachedRisk(
    trailing_stop=TrailingStop(
        distance_bps=100,
        activation_price=Price.from_ticks(106),
        limit_price=Price.from_ticks(105),
    )
)
_VALID = BatchReplaceItem(key=ClientOrderId("cid-0"), new_price=Price.from_ticks(100))


def _batch(second: BatchReplaceItem) -> None:
    batch_replace_orders_to_proto(
        items=[_VALID, second], symbol_id=1, symbol="BTC-USDT", quantity_scale=8
    )


def test_batch_replace_names_the_refused_items_index() -> None:
    with pytest.raises(PolyesterValidationError) as caught:
        _batch(BatchReplaceItem(key=ClientOrderId("cid-1"), new_attached_risk=_BELOW_ACTIVATION))
    assert caught.value.code == "ERROR_CODE_BAD_PRICE"
    [violation] = caught.value.violations
    assert (violation.field_path, violation.rule_id) == (
        "items[1].new_attached_risk.trailing_stop.limit_price_ticks",
        "buy_at_least_activation",
    )


def test_batch_replace_set_and_clear_names_the_items_index() -> None:
    with pytest.raises(PolyesterValidationError, match=r"^items\[1\]: pass new_attached_risk "):
        _batch(
            BatchReplaceItem(
                key=ClientOrderId("cid-1"),
                new_attached_risk=_BELOW_ACTIVATION,
                clear_attached_risk=True,
            )
        )


def test_modify_still_names_the_field_alone() -> None:
    with pytest.raises(PolyesterValidationError) as caught:
        modify_order_to_proto(
            symbol="BTC-USDT",
            symbol_id=1,
            key=ClientOrderId("cid-1"),
            new_attached_risk=_BELOW_ACTIVATION,
        )
    [violation] = caught.value.violations
    assert violation.field_path == "new_attached_risk.trailing_stop.limit_price_ticks"


@pytest.mark.parametrize("empty", [{}, AttachedRisk()], ids=["dict", "typed"])
def test_batch_replace_empty_risk_names_the_item_and_keeps_the_clear_hint(empty: object) -> None:
    with pytest.raises(PolyesterValidationError) as caught:
        _batch(BatchReplaceItem(key=ClientOrderId("cid-1"), new_attached_risk=empty))  # type: ignore[arg-type]
    assert str(caught.value) == (
        "items[1]: new_attached_risk requires take_profit and/or a stop leg; "
        "to remove the order's attached risk, pass clear_attached_risk=True"
    )


def test_modify_empty_risk_keeps_its_message() -> None:
    with pytest.raises(PolyesterValidationError) as caught:
        modify_order_to_proto(
            symbol="BTC-USDT", symbol_id=1, key=ClientOrderId("cid-1"), new_attached_risk={}
        )
    assert str(caught.value) == (
        "attached_risk requires take_profit and/or a stop leg; "
        "to remove the order's attached risk, pass clear_attached_risk=True"
    )


# Every field refusal of an item follows the same rule: its new price, new
# quantity and new client order ID too, at any index. A tick or step violation
# names the wire field (``new_price_ticks``, ``new_qty_scaled``) under the
# index; the message names the argument alone, as a modify does, and a
# refusal that names no field names the item before it (``items[i]: ``).
_FIELD_REFUSALS = {
    "new_price tick": (
        {"new_price": "0.1234567890123"},
        "ERROR_CODE_PRICE_TICK_SIZE",
        "new_price_ticks",
        "new_price",
    ),
    "new_qty step": (
        {"new_qty": "1.000000001"},
        "ERROR_CODE_QTY_STEP_SIZE",
        "new_qty_scaled",
        "new_qty",
    ),
    "new_price not positive": (
        {"new_price": "0"},
        "ERROR_CODE_VALIDATION_ERROR",
        "new_price_ticks",
        "new_price",
    ),
    "new_qty not positive": (
        {"new_qty": "-1"},
        "ERROR_CODE_VALIDATION_ERROR",
        "new_qty_scaled",
        "new_qty",
    ),
    "new_price not a price": ({"new_price": "abc"}, None, None, "new_price"),
    "new_client_order_id": (
        {"new_price": "2", "new_client_order_id": "bad id"},
        "ERROR_CODE_INVALID_CLIENT_ORDER_ID",
        "new_client_order_id",
        "new_client_order_id",
    ),
}


def _items(index: int, refused: dict[str, object]) -> list[dict[str, object]]:
    items: list[dict[str, object]] = [
        {"key": ClientOrderId(f"cid-{i}"), "new_price": "1"} for i in range(3)
    ]
    items[index] = {"key": ClientOrderId(f"cid-{index}"), **refused}
    return items


@pytest.mark.parametrize("index", [0, 2])
@pytest.mark.parametrize("case", list(_FIELD_REFUSALS))
def test_batch_replace_names_every_refused_field_under_its_items_index(
    case: str, index: int
) -> None:
    refused, code, wire, argument = _FIELD_REFUSALS[case]
    with pytest.raises(PolyesterValidationError) as caught:
        batch_replace_orders_to_proto(
            items=_items(index, refused), symbol_id=1, symbol="BTC-USDT", quantity_scale=8
        )
    start = f"{argument} " if wire is not None else f"items[{index}]: {argument} "
    assert str(caught.value).startswith(start)
    assert caught.value.code == code
    paths = [v.field_path for v in caught.value.violations]
    assert paths == ([] if wire is None else [f"items[{index}].{wire}"])


@pytest.mark.parametrize("case", list(_FIELD_REFUSALS))
def test_an_item_encoded_alone_keeps_the_bare_field_names(case: str) -> None:
    refused, code, wire, argument = _FIELD_REFUSALS[case]
    with pytest.raises(PolyesterValidationError) as caught:
        batch_replace_item_to_proto(
            {"key": ClientOrderId("cid-1"), **refused},
            quantity_scale=8,
            symbol="BTC-USDT",
            symbol_id=1,
        )
    assert str(caught.value).startswith(f"{argument} ")
    assert caught.value.code == code
    assert [v.field_path for v in caught.value.violations] == ([] if wire is None else [wire])


@pytest.mark.parametrize("case", list(_FIELD_REFUSALS))
def test_modify_names_the_same_fields_alone(case: str) -> None:
    refused, code, wire, argument = _FIELD_REFUSALS[case]
    with pytest.raises(PolyesterValidationError) as caught:
        modify_order_to_proto(
            symbol="BTC-USDT", symbol_id=1, key=ClientOrderId("cid-1"), quantity_scale=8, **refused
        )
    assert str(caught.value).startswith(f"{argument} ")
    assert caught.value.code == code
    assert [v.field_path for v in caught.value.violations] == ([] if wire is None else [wire])


def test_an_item_encoded_alone_names_its_risk_alone() -> None:
    with pytest.raises(PolyesterValidationError) as caught:
        batch_replace_item_to_proto(
            BatchReplaceItem(key=ClientOrderId("cid-1"), new_attached_risk=_BELOW_ACTIVATION),
            quantity_scale=8,
            symbol="BTC-USDT",
        )
    [violation] = caught.value.violations
    assert violation.field_path == "new_attached_risk.trailing_stop.limit_price_ticks"


# Every other refusal of an item, wherever its rule lives, is named under the
# item's index too: the item's own refusal, with ``items[i]: `` before its
# message when it names no field and ``items[i].`` before its violations'
# paths when it does, the same class and code, chained from it.
_TP = {"trigger_price": "90000", "child": {"market_ioc": {}}}
_SL = {"trigger_price": "50000", "child": {"market_ioc": {}}}
_ITEM_REFUSALS: dict[str, tuple[dict[str, object], str]] = {
    "price of another symbol": (
        {"new_price": Price.from_ticks(5, symbol="ETH-USDT")},
        "price symbol mismatch",
    ),
    "quantity of another scale": (
        {"new_qty": Quantity.from_scaled(5, scale=3)},
        "quantity scale mismatch",
    ),
    "quote quantity": (
        {"new_qty": Quantity.from_quote_scaled(5, scale=6)},
        "quantity domain mismatch",
    ),
    "risk trigger price not a decimal": (
        {"new_attached_risk": {"take_profit": {**_TP, "trigger_price": "abc"}}},
        "take_profit.trigger_price must be a valid decimal string",
    ),
    "risk unknown field": (
        {"new_attached_risk": {"take_profit": _TP, "foo": 1}},
        "attached_risk has unsupported fields: foo",
    ),
    "risk with two stops": (
        {"new_attached_risk": {"stop_loss": _SL, "trailing_stop": {"trailing_distance_bps": 100}}},
        "attached_risk allows at most one",
    ),
    "key": (
        {"key": ClientOrderId("bad id"), "new_price": "2"},
        "client_order_id contains invalid characters",
    ),
    "clear_attached_risk not a bool": (
        {"new_price": "2", "clear_attached_risk": 1},
        "clear_attached_risk must be a bool",
    ),
}


def _item_alone(fields: dict[str, object]) -> PolyesterValidationError:
    with pytest.raises(PolyesterValidationError) as caught:
        batch_replace_item_to_proto(
            {"key": ClientOrderId("cid-x"), **fields},
            quantity_scale=8,
            symbol="BTC-USDT",
            symbol_id=1,
        )
    return caught.value


@pytest.mark.parametrize("index", [0, 2])
@pytest.mark.parametrize("case", list(_ITEM_REFUSALS))
def test_batch_replace_names_every_item_refusal_under_its_index(case: str, index: int) -> None:
    fields, starts = _ITEM_REFUSALS[case]
    alone = _item_alone(fields)
    # The item alone names the fields alone.
    assert str(alone).startswith(starts), str(alone)
    with pytest.raises(PolyesterValidationError) as caught:
        batch_replace_orders_to_proto(
            items=_items(index, {"key": ClientOrderId(f"cid-{index}"), **fields}),
            symbol_id=1,
            symbol="BTC-USDT",
            quantity_scale=8,
        )
    batch = caught.value
    assert type(batch) is type(alone)
    assert str(batch) == (str(alone) if alone.violations else f"items[{index}]: {alone}")
    assert batch.code == alone.code
    assert [(v.field_path, v.rule_id) for v in batch.violations] == [
        (f"items[{index}].{v.field_path}", v.rule_id) for v in alone.violations
    ]
    assert isinstance(batch.__cause__, PolyesterValidationError)
    assert str(batch.__cause__) == str(alone)


def test_a_refusal_naming_the_replaced_risk_names_the_item_once() -> None:
    with pytest.raises(PolyesterValidationError) as caught:
        _batch(
            BatchReplaceItem(
                key=ClientOrderId("cid-1"),
                new_attached_risk=_BELOW_ACTIVATION,
                clear_attached_risk=True,
            )
        )
    assert str(caught.value) == (
        "items[1]: pass new_attached_risk or clear_attached_risk=True, not both"
    )


# The client resolves each item's quantity scale before encoding: a refusal
# there names the item too, and nothing is sent.
_SPOT_CONFIG = {
    "pairs": [
        {
            "symbol": "BTC-USDT",
            "symbol_id": 1,
            "base_asset": "BTC",
            "base_quantity_scale": 8,
            "quote_quantity_scale": 6,
            "reference_price_scale": 2,
        }
    ],
    "assets": [{"asset": "BTC", "market_data_volume_scale": 8}],
}


# The client checks every quantity's scale before the items are encoded, so
# a quote quantity is refused for its scale there, before its domain.
_CLIENT_REFUSALS = {
    "quantity of another scale": "quantity scale mismatch: value scale is 3, destination is 8",
    "quote quantity": "quantity scale mismatch: value scale is 6, destination is 8",
    "price of another symbol": (
        "price symbol mismatch: value is for ETH-USDT, destination is BTC-USDT"
    ),
}


@pytest.mark.parametrize("index", [0, 2])
@pytest.mark.parametrize("case", list(_CLIENT_REFUSALS))
async def test_the_client_names_the_refused_items_index(case: str, index: int) -> None:
    fields, _ = _ITEM_REFUSALS[case]
    creds = make_test_credentials()
    # Nothing may be sent: a request would fail on this closed port.
    client = AsyncPolyester(
        api_url="http://127.0.0.1:9",
        api_key_id=creds.key_id,
        api_private_key=creds.private_key,
        hydrate_catalogs=False,
    )
    client.catalogs.hydrate_spot_config(_SPOT_CONFIG)
    async with client:
        with pytest.raises(PolyesterValidationError) as caught:
            await client.orders.batch_replace(
                symbol="BTC-USDT",
                items=_items(index, {"key": ClientOrderId(f"cid-{index}"), **fields}),
            )
    assert type(caught.value) is PolyesterValidationError
    assert str(caught.value) == f"items[{index}]: {_CLIENT_REFUSALS[case]}"
    assert caught.value.code is None
    assert isinstance(caught.value.__cause__, PolyesterValidationError)
