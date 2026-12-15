"""A negative order quantity or price is refused as a zero one is.

The contract's rule for ``base_qty_scaled``, ``max_quote_debit_scaled``,
``quote_proceeds_scaled`` and a limit's ``price_ticks`` is ``positive``, coded
``ERROR_CODE_BAD_QTY`` or ``ERROR_CODE_BAD_PRICE``. A negative ``Decimal``, or
a string that, once trimmed, is ``-`` followed by a decimal in the strict
grammar, is refused before sending with that code, the field's violation and
the zero's message, on ``orders.create``, ``orders.preview`` and
``orders.batch_create`` and in ``polyester.pure``'s ``orders.create``. A value
that is not a number, whitespace after the sign included, keeps the uncoded
decimal refusal.
"""

from __future__ import annotations

from datetime import UTC, datetime, timedelta
from decimal import Decimal
from typing import Any
from unittest.mock import MagicMock, patch

import pytest
from google.protobuf.message import Message
from google.protobuf.timestamp_pb2 import Timestamp

from polyester.catalogs import CatalogManager
from polyester.errors import PolyesterValidationError
from polyester.gen.orders.v1 import orders_pb2
from polyester.pure import polyester as pure
from polyester.services.orders import AsyncOrdersService
from tests.unit.pure_equivalence import MARKET
from tests.unit.support import CaptureUnary

RESPONSES: dict[str, Message] = {
    "create": orders_pb2.CreateOrderResponse(order_id=42),
    "preview": orders_pb2.PreviewOrderResponse(
        admissible=True, evaluated_at=Timestamp(seconds=1_700_000_000)
    ),
    "batch_create": orders_pb2.BatchCreateOrdersResponse(),
}
LIMIT: dict[str, Any] = {
    "symbol": "BTC-USDT",
    "side": "buy",
    "order_type": "limit",
    "tif": "gtc",
    "qty": "0.01",
    "price": "100",
}
NEGATIVE: list[object] = [
    "-1",
    " -1 ",
    "-0",
    "-0.00",
    "-0.000000001",
    "-0.0000000001",
    "-99999999999999999999",
    Decimal("-1"),
    Decimal("-0.5"),
    Decimal("-1E-10"),
    Decimal("-1E+30"),
]
NOT_A_DECIMAL: list[object] = ["- 1", "-.5", "-1.", "+1", "--1", "-1e5"]


def _gtd() -> dict[str, Any]:
    expires = datetime.now(UTC) + timedelta(hours=1)
    return {"tif": "gtd", "expires_at": expires.strftime("%Y-%m-%dT%H:%M:%SZ")}


# (field, the order's other keywords, code, field path after "order.")
FIELDS: dict[str, tuple[str, dict[str, Any], str, str]] = {
    "qty": ("qty", {}, "ERROR_CODE_BAD_QTY", "base_qty_scaled"),
    "gtc price": ("price", {}, "ERROR_CODE_BAD_PRICE", "limit_gtc.price_ticks"),
    "ioc price": ("price", {"tif": "ioc"}, "ERROR_CODE_BAD_PRICE", "limit_ioc.price_ticks"),
    "fok price": ("price", {"tif": "fok"}, "ERROR_CODE_BAD_PRICE", "limit_fok.price_ticks"),
    "gtd price": ("price", {}, "ERROR_CODE_BAD_PRICE", "limit_gtd.price_ticks"),
    "max_quote_debit": (
        "max_quote_debit",
        {"order_type": "market", "tif": None, "price": None, "qty": None},
        "ERROR_CODE_BAD_QTY",
        "max_quote_debit_scaled",
    ),
    "quote_proceeds": (
        "quote_proceeds",
        {"order_type": "market", "side": "sell", "tif": None, "price": None, "qty": None},
        "ERROR_CODE_BAD_QTY",
        "quote_proceeds_scaled",
    ),
}


def _catalogs() -> CatalogManager:
    catalogs = CatalogManager()
    catalogs.hydrate_spot_config(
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
    return catalogs


def _order(name: str, value: object) -> dict[str, Any]:
    field, changes, _, _ = FIELDS[name]
    order = {**LIMIT, **changes, **(_gtd() if name == "gtd price" else {}), field: value}
    return {key: item for key, item in order.items() if item is not None}


async def _refused(method: str, order: dict[str, Any]) -> PolyesterValidationError:
    capture = CaptureUnary(RESPONSES[method])
    service = AsyncOrdersService(MagicMock(), _catalogs(), None)
    with (
        patch("polyester.services.orders.unary_auth_decoded", capture),
        pytest.raises(PolyesterValidationError) as refused,
    ):
        if method == "batch_create":
            await service.batch_create(items=[LIMIT, order])
        else:
            await getattr(service, method)(**order)
    assert capture.calls == 0
    return refused.value


@pytest.mark.asyncio
@pytest.mark.parametrize("method", ["create", "preview", "batch_create"])
@pytest.mark.parametrize("name", list(FIELDS))
@pytest.mark.parametrize("value", NEGATIVE)
async def test_a_negative_amount_is_refused_with_the_fields_code(
    method: str, name: str, value: object
) -> None:
    field, _, code, path = FIELDS[name]
    refused = await _refused(method, _order(name, value))
    # A batch item's refusal names the field under the item's index.
    prefix = "items[1]." if method == "batch_create" else "order."
    assert str(refused) == f"{field} must be positive"
    assert refused.code == code
    assert [(v.field_path, v.rule_id, v.message) for v in refused.violations] == [
        (prefix + path, "positive", f"{field} must be positive")
    ]


@pytest.mark.asyncio
@pytest.mark.parametrize("method", ["create", "preview"])
@pytest.mark.parametrize("name", list(FIELDS))
async def test_a_negative_amount_reads_as_the_zero_one(method: str, name: str) -> None:
    zero = await _refused(method, _order(name, "0"))
    negative = await _refused(method, _order(name, Decimal("-1")))
    assert (str(negative), negative.code, negative.violations) == (
        str(zero),
        zero.code,
        zero.violations,
    )


@pytest.mark.asyncio
@pytest.mark.parametrize("method", ["create", "preview", "batch_create"])
@pytest.mark.parametrize("name", list(FIELDS))
@pytest.mark.parametrize("value", [*NOT_A_DECIMAL, Decimal("-Infinity")])
async def test_a_value_that_is_not_a_number_stays_uncoded(
    method: str, name: str, value: object
) -> None:
    field = FIELDS[name][0]
    refused = await _refused(method, _order(name, value))
    item = "items[1]: " if method == "batch_create" else ""
    reason = "a finite decimal" if isinstance(value, Decimal) else "a valid decimal string"
    assert str(refused) == f"{item}{field} must be {reason}"
    assert refused.code is None
    assert refused.violations == []


@pytest.mark.parametrize(
    ("changes", "code", "path"),
    [
        ({"qty": Decimal("-1")}, "ERROR_CODE_BAD_QTY", "order.base_qty_scaled"),
        ({"qty": "-1"}, "ERROR_CODE_BAD_QTY", "order.base_qty_scaled"),
        ({"price": Decimal("-1")}, "ERROR_CODE_BAD_PRICE", "order.limit_gtc.price_ticks"),
        ({"price": "-1"}, "ERROR_CODE_BAD_PRICE", "order.limit_gtc.price_ticks"),
    ],
)
def test_pure_refuses_a_negative_amount_with_the_fields_code(
    changes: dict[str, Any], code: str, path: str
) -> None:
    [field] = changes
    args = {"side": "buy", "order_type": "limit", "qty": "0.01", "price": "100", **changes}
    with pytest.raises(ValueError, match=f"^{field} must be positive$") as refused:
        pure.orders.create(MARKET, **args)
    assert refused.value.code == code  # type: ignore[attr-defined]
    found = refused.value.violations  # type: ignore[attr-defined]
    assert [(v["field_path"], v["rule_id"]) for v in found] == [(path, "positive")]
