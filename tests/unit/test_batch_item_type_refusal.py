"""A batch item that is not an item is refused, named under its index.

``orders.batch_create`` takes a ``CreateOrderRequest`` or a mapping per item,
``orders.batch_replace`` a ``BatchReplaceItem`` or a mapping, and
``orders.batch_cancel`` a mapping. Any other value (``5``, ``None``, a string,
a list, an ``OrderKey``, another batch's item) raises
``PolyesterValidationError`` with no code, named ``items[i]: ``: it never
escapes as ``AttributeError``, and ``None`` is not read as an empty order.

Such a request cannot be built at all, as the server cannot decode it, so the
refusal comes right after a batch too large: before the request ID, the
sub-account, the catalogs, a repeated target and every item's own fields.
Nothing is sent.
"""

from __future__ import annotations

from types import MappingProxyType
from typing import Any
from unittest.mock import MagicMock, patch

import pytest

from polyester import Polyester
from polyester.catalogs import CatalogManager
from polyester.codecs.orders import (
    batch_cancel_item_to_proto,
    batch_cancel_orders_to_proto,
    batch_create_orders_to_proto,
    batch_replace_orders_to_proto,
)
from polyester.errors import PolyesterValidationError
from polyester.models import BatchReplaceItem, ClientOrderId, CreateOrderRequest, OrderId
from polyester.services.orders import AsyncOrdersService
from tests.unit.support import CaptureUnary

CREATE: dict[str, Any] = {
    "symbol": "BTC-USDT",
    "symbol_id": 1,
    "side": "buy",
    "order_type": "limit",
    "qty": "0.01",
    "price": "100",
}
REPLACE: dict[str, Any] = {"key": ClientOrderId("r-0"), "new_price": "101"}
CANCEL: dict[str, Any] = {"key": ClientOrderId("c-0")}

CREATE_TYPES = "a CreateOrderRequest or a dict"
REPLACE_TYPES = "a BatchReplaceItem or a dict"
CANCEL_TYPES = "a dict"

# Values that are no batch item, and the type the refusal names.
NOT_ITEMS: list[tuple[object, str]] = [
    (5, "int"),
    (None, "NoneType"),
    ("x", "str"),
    (True, "bool"),
    ([CANCEL], "list"),
    (("key",), "tuple"),
    (ClientOrderId("c-1"), "ClientOrderId"),
    (OrderId(7), "OrderId"),
]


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


def _refusal(encode: Any) -> PolyesterValidationError:
    with pytest.raises(PolyesterValidationError) as caught:
        encode()
    refusal = caught.value
    assert type(refusal) is PolyesterValidationError
    return refusal


def _uncoded(refusal: PolyesterValidationError) -> str:
    assert refusal.code is None
    assert refusal.violations == []
    return str(refusal)


def _create(items: list[Any], **kwargs: Any) -> Any:
    return lambda: batch_create_orders_to_proto(items=items, quantity_scale=8, **kwargs)


def _replace(items: list[Any], **kwargs: Any) -> Any:
    return lambda: batch_replace_orders_to_proto(
        items=items, symbol="BTC-USDT", symbol_id=1, quantity_scale=8, **kwargs
    )


def _cancel(items: list[Any], **kwargs: Any) -> Any:
    return lambda: batch_cancel_orders_to_proto(items=items, **kwargs)


@pytest.mark.parametrize(("value", "type_name"), NOT_ITEMS)
@pytest.mark.parametrize("index", [0, 1, 10])
def test_a_batch_cancel_item_that_is_not_a_mapping_is_refused(
    value: object, type_name: str, index: int
) -> None:
    items = [CANCEL] * index + [value]
    assert _uncoded(_refusal(_cancel(items))) == (
        f"items[{index}]: each batch cancel item must be {CANCEL_TYPES}, not {type_name}"
    )


@pytest.mark.parametrize(("value", "type_name"), NOT_ITEMS)
@pytest.mark.parametrize("index", [0, 1, 10])
def test_a_batch_replace_item_that_is_not_an_item_is_refused(
    value: object, type_name: str, index: int
) -> None:
    items = [{**REPLACE, "key": ClientOrderId(f"r-{i}")} for i in range(index)] + [value]
    assert _uncoded(_refusal(_replace(items))) == (
        f"items[{index}]: each batch replace item must be {REPLACE_TYPES}, not {type_name}"
    )


@pytest.mark.parametrize(("value", "type_name"), NOT_ITEMS)
@pytest.mark.parametrize("index", [0, 1, 10])
def test_a_batch_create_item_that_is_not_an_item_is_refused(
    value: object, type_name: str, index: int
) -> None:
    items = [CREATE] * index + [value]
    assert _uncoded(_refusal(_create(items))) == (
        f"items[{index}]: each batch create item must be {CREATE_TYPES}, not {type_name}"
    )


def test_another_batch_s_item_is_not_an_item() -> None:
    order = CreateOrderRequest(**CREATE)
    replace = BatchReplaceItem(key=ClientOrderId("r-1"), new_price="101")
    assert _uncoded(_refusal(_cancel([CANCEL, order]))) == (
        f"items[1]: each batch cancel item must be {CANCEL_TYPES}, not CreateOrderRequest"
    )
    assert _uncoded(_refusal(_cancel([CANCEL, replace]))) == (
        f"items[1]: each batch cancel item must be {CANCEL_TYPES}, not BatchReplaceItem"
    )
    assert _uncoded(_refusal(_replace([REPLACE, order]))) == (
        f"items[1]: each batch replace item must be {REPLACE_TYPES}, not CreateOrderRequest"
    )
    assert _uncoded(_refusal(_create([CREATE, replace]))) == (
        f"items[1]: each batch create item must be {CREATE_TYPES}, not BatchReplaceItem"
    )


def test_a_mapping_that_is_not_a_dict_is_an_item() -> None:
    cancel = batch_cancel_orders_to_proto(items=[MappingProxyType(CANCEL)])
    assert cancel.items[0].client_order_id == "c-0"
    replace = batch_replace_orders_to_proto(
        items=[MappingProxyType(REPLACE)], symbol="BTC-USDT", symbol_id=1, quantity_scale=8
    )
    assert replace.items[0].new_price_ticks == 101_000_000_000
    create = batch_create_orders_to_proto(items=[MappingProxyType(CREATE)], quantity_scale=8)
    assert create.items[0].base_qty_scaled == 1_000_000


def test_a_batch_too_large_is_refused_first() -> None:
    assert _refusal(_cancel([5] * 51)).code == "ERROR_CODE_BATCH_TOO_LARGE"
    assert _refusal(_replace([5] * 51)).code == "ERROR_CODE_BATCH_TOO_LARGE"
    assert _refusal(_create([5] * 21)).code == "ERROR_CODE_BATCH_TOO_LARGE"


def test_the_first_item_that_is_not_an_item_comes_before_every_other_refusal() -> None:
    # An earlier item's own field, a bad request_id and a sub-account of 0
    # all wait: the request cannot be built.
    bad_cancel = {"key": OrderId(0)}
    assert _uncoded(
        _refusal(_cancel([bad_cancel, None, 5], request_id=" bad ", sub_account_id=0))
    ) == (f"items[1]: each batch cancel item must be {CANCEL_TYPES}, not NoneType")
    bad_create = {**CREATE, "price": "0"}
    assert _uncoded(
        _refusal(_create([bad_create, None, 5], request_id=" bad ", sub_account_id=0))
    ) == (f"items[1]: each batch create item must be {CREATE_TYPES}, not NoneType")
    # A batch replace's repeated target is a rule of the request it cannot build.
    repeated = [REPLACE, REPLACE, 5]
    assert _uncoded(_refusal(_replace(repeated, request_id=" bad ", sub_account_id=0))) == (
        f"items[2]: each batch replace item must be {REPLACE_TYPES}, not int"
    )


async def _service_refusal(
    call: str, catalogs: CatalogManager, **kwargs: Any
) -> PolyesterValidationError:
    capture = CaptureUnary(None)
    service = AsyncOrdersService(MagicMock(), catalogs, None)
    with (
        patch("polyester.services.orders.unary_auth_decoded", capture),
        pytest.raises(PolyesterValidationError) as refused,
    ):
        await getattr(service, call)(**kwargs)
    assert capture.calls == 0
    assert type(refused.value) is PolyesterValidationError
    return refused.value


@pytest.mark.asyncio
async def test_the_client_refuses_an_item_that_is_not_an_item_and_sends_nothing() -> None:
    refused = await _service_refusal("batch_cancel", _catalogs(), items=[CANCEL, 5])
    assert _uncoded(refused) == f"items[1]: each batch cancel item must be {CANCEL_TYPES}, not int"
    refused = await _service_refusal(
        "batch_replace", _catalogs(), items=[REPLACE, None], symbol="BTC-USDT"
    )
    assert _uncoded(refused) == (
        f"items[1]: each batch replace item must be {REPLACE_TYPES}, not NoneType"
    )
    refused = await _service_refusal("batch_create", _catalogs(), items=[CREATE, None])
    assert _uncoded(refused) == (
        f"items[1]: each batch create item must be {CREATE_TYPES}, not NoneType"
    )


@pytest.mark.asyncio
async def test_the_client_refuses_it_before_the_catalogs_and_the_sub_account() -> None:
    # No market is loaded: the symbol would be refused, but the item comes first.
    empty = CatalogManager()
    refused = await _service_refusal(
        "batch_replace",
        empty,
        items=[REPLACE, "x"],
        symbol="BTC-USDT",
        request_id=" bad ",
        sub_account_id=0,
    )
    assert _uncoded(refused) == (
        f"items[1]: each batch replace item must be {REPLACE_TYPES}, not str"
    )
    refused = await _service_refusal(
        "batch_create", empty, items=[CREATE, "x"], request_id=" bad ", sub_account_id=0
    )
    assert _uncoded(refused) == f"items[1]: each batch create item must be {CREATE_TYPES}, not str"
    refused = await _service_refusal(
        "batch_cancel", empty, items=[CANCEL, "x"], request_id=" bad ", sub_account_id=0
    )
    assert _uncoded(refused) == f"items[1]: each batch cancel item must be {CANCEL_TYPES}, not str"


def test_the_sync_client_refuses_an_item_that_is_not_an_item_and_sends_nothing() -> None:
    capture = CaptureUnary(None)
    with (
        patch("polyester.services.orders.unary_auth_decoded", capture),
        Polyester(api_url="http://127.0.0.1:9", hydrate_catalogs=False) as client,
    ):
        client.catalogs.hydrate_spot_config(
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
        calls: list[tuple[Any, str]] = [
            (
                lambda: client.orders.batch_cancel(items=[CANCEL, 5]),
                f"items[1]: each batch cancel item must be {CANCEL_TYPES}, not int",
            ),
            (
                lambda: client.orders.batch_replace(items=[None, REPLACE], symbol="BTC-USDT"),
                f"items[0]: each batch replace item must be {REPLACE_TYPES}, not NoneType",
            ),
            (
                lambda: client.orders.batch_create(items=[CREATE, CREATE, "x"]),
                f"items[2]: each batch create item must be {CREATE_TYPES}, not str",
            ),
        ]
        for call, message in calls:
            assert _uncoded(_refusal(call)) == message
    assert capture.calls == 0


# The one batch cancel item's codec refuses such an item too, with the batch
# codec's words but named under no item, as its other refusals are: the batch
# names an item, and refuses this one before encoding any.
@pytest.mark.parametrize(("value", "type_name"), NOT_ITEMS)
def test_one_batch_cancel_item_that_is_not_a_mapping_names_no_item_given_a_path(
    value: object, type_name: str
) -> None:
    refused = _refusal(lambda: batch_cancel_item_to_proto(value, path="items[3]"))  # type: ignore[arg-type]
    assert _uncoded(refused) == f"each batch cancel item must be {CANCEL_TYPES}, not {type_name}"


@pytest.mark.parametrize(("value", "type_name"), NOT_ITEMS)
def test_one_batch_cancel_item_that_is_not_a_mapping_alone_names_no_item(
    value: object, type_name: str
) -> None:
    refused = _refusal(lambda: batch_cancel_item_to_proto(value))  # type: ignore[arg-type]
    assert _uncoded(refused) == f"each batch cancel item must be {CANCEL_TYPES}, not {type_name}"


def test_one_batch_cancel_item_that_is_a_mapping_is_encoded_control() -> None:
    item = batch_cancel_item_to_proto(MappingProxyType(CANCEL), path="items[0]")  # type: ignore[arg-type]
    assert item.client_order_id == "c-0"
