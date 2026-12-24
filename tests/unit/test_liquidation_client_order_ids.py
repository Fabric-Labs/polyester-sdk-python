"""A client order ID that starts with ``liq:`` is refused before sending.

The API reserves the prefix for the orders the exchange places to liquidate an
account, and refuses a new order, or a modify's new client order ID, that
starts with it with ``ERROR_CODE_INVALID_CLIENT_ORDER_ID``. The SDK refuses it
before sending with the same code: in a create's and a preview's order intent,
as ``trg:``, and in a modify's ``new_client_order_id``, where ``trg:`` is sent
for the API to decide. A batch create or batch replace item is sent as given,
as its other mistakes are, for the API to answer on that item. The check is
case-sensitive and reads the literal prefix only.
"""

from __future__ import annotations

import pytest
from pytest_httpserver import HTTPServer

from polyester.errors import PolyesterValidationError
from tests.unit.test_client_id_types import _ORDER, _client, _recording
from tests.unit.test_trigger_child_client_order_ids import (
    INVALID_CLIENT_ORDER_ID,
    NEW_ORDER_CALLS,
    RENAME_CALLS,
)

MODIFY = "modify new_client_order_id"
REFUSING_CALLS = {**NEW_ORDER_CALLS, MODIFY: RENAME_CALLS[MODIFY]}
SENDING_CALLS = {name: call for name, call in RENAME_CALLS.items() if name != MODIFY}


@pytest.mark.parametrize("value", ["liq:1", "liq:acc:7", "liq:"])
@pytest.mark.parametrize("call", list(REFUSING_CALLS))
async def test_an_id_named_liq_is_refused_before_sending(
    httpserver: HTTPServer, call: str, value: str
) -> None:
    seen = _recording(httpserver)
    field = "new_client_order_id" if call == MODIFY else "client_order_id"
    async with _client(httpserver) as client:
        with pytest.raises(PolyesterValidationError) as error:
            await REFUSING_CALLS[call](client, value)
    assert seen == []
    assert error.value.code == INVALID_CLIENT_ORDER_ID
    assert str(error.value) == (
        f"{field} must not start with 'liq:': the API reserves it for the orders "
        "the exchange places to liquidate an account"
    )
    # A new order's names its field, as the API's order check does.
    assert [(v.field_path, v.rule_id) for v in error.value.violations] == (
        [] if call == MODIFY else [("order.client_order_id", "reserved_prefix")]
    )


async def test_a_create_trims_the_id_before_the_prefix_is_read(httpserver: HTTPServer) -> None:
    seen = _recording(httpserver)
    async with _client(httpserver) as client:
        with pytest.raises(PolyesterValidationError) as error:
            await client.orders.create(**_ORDER, client_order_id="  liq:1 ")
    assert (seen, error.value.code) == ([], INVALID_CLIENT_ORDER_ID)


@pytest.mark.parametrize("value", ["LIQ:1", "Liq:1", "xliq:1", "liq1", "liq-1"])
@pytest.mark.parametrize("call", list(REFUSING_CALLS))
async def test_only_the_literal_prefix_is_refused(
    httpserver: HTTPServer, call: str, value: str
) -> None:
    seen = _recording(httpserver)
    async with _client(httpserver) as client:
        # The server is down: the request was sent, and its error is not a refusal.
        with pytest.raises(Exception) as error:  # noqa: PT011 - any error once sent
            await REFUSING_CALLS[call](client, value)
    assert not isinstance(error.value, PolyesterValidationError), error.value
    assert len(seen) >= 1


@pytest.mark.parametrize("call", list(SENDING_CALLS))
async def test_a_batch_replace_item_named_liq_is_sent_as_given(
    httpserver: HTTPServer, call: str
) -> None:
    seen = _recording(httpserver)
    async with _client(httpserver) as client:
        with pytest.raises(Exception) as error:  # noqa: PT011 - any error once sent
            await SENDING_CALLS[call](client, "liq:1")
    assert not isinstance(error.value, PolyesterValidationError), error.value
    assert len(seen) >= 1
    assert b"liq:1" in seen[0].get_data()
