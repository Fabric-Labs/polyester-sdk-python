"""A refusal of a whole batch replace request, the SDK's own check before
sending included, names a batch item's field under its index (``items[i]``),
as the contract's ``FieldViolation.field_path`` says and as the Rust SDK names
it. A modify has no items and names the field alone."""

from __future__ import annotations

import pytest

from polyester import Price
from polyester.codecs.orders import (
    batch_replace_item_to_proto,
    batch_replace_orders_to_proto,
    modify_order_to_proto,
)
from polyester.errors import PolyesterValidationError
from polyester.models import AttachedRisk, BatchReplaceItem, ClientOrderId
from polyester.models.trading import TrailingStop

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
    with pytest.raises(PolyesterValidationError, match=r"items\[1\]\.new_attached_risk"):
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
        "items[1].new_attached_risk requires take_profit and/or a stop leg; "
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
# index; the message names the argument under it.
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
    "new_price not positive": ({"new_price": "0"}, None, None, "new_price"),
    "new_qty not positive": ({"new_qty": "-1"}, None, None, "new_qty"),
    "new_price not a price": ({"new_price": "abc"}, None, None, "new_price"),
    "new_client_order_id": (
        {"new_price": "2", "new_client_order_id": "bad id"},
        None,
        None,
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
    assert str(caught.value).startswith(f"items[{index}].{argument} ")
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
