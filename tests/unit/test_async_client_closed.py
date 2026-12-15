"""A closed AsyncPolyester refuses every call before anything reaches the wire."""

from contextlib import asynccontextmanager

import pytest

from polyester import AsyncPolyester, format_public_id
from polyester.errors import PolyesterError
from polyester.gen.orders.v1 import orders_connect, orders_pb2
from polyester.models.order_key import OrderId
from tests.hardening_support import (
    MockHttpServer,
    ParsedRequest,
    connect_proto_response,
    make_test_credentials,
)


@asynccontextmanager
async def open_client():
    seen: list[str] = []

    async def handler(req: ParsedRequest):
        seen.append(req.path)
        answer = orders_pb2.CreateOrderResponse(order_id=9)
        return connect_proto_response(answer.SerializeToString())

    http = await MockHttpServer.spawn(handler)
    creds = make_test_credentials()
    client = AsyncPolyester(
        api_url=http.base_url,
        api_key_id=creds.key_id,
        api_private_key=creds.private_key,
        default_sub_account_id=format_public_id("account", 42),
        hydrate_catalogs=False,
    )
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
    try:
        yield client, seen
    finally:
        await client.aclose()
        await http.aclose()


CALLS = {
    "orders.create": lambda c: c.orders.create(
        symbol="BTC-USDT", side="buy", order_type="limit", price="100", qty="0.01"
    ),
    "orders.cancel": lambda c: c.orders.cancel(key=OrderId(format_public_id("order", 9))),
    "orders.cancel_all": lambda c: c.orders.cancel_all(dry_run=True),
    "orders.stop_all_trading": lambda c: c.orders.stop_all_trading(),
    "triggers.cancel": lambda c: c.triggers.cancel(trigger_id=format_public_id("trigger", 9)),
    "balances.list": lambda c: c.balances.list(),
    "market_data.get_spot_config": lambda c: c.market_data.get_spot_config(),
}


@pytest.mark.parametrize("call", sorted(CALLS))
async def test_every_call_after_aclose_raises_and_sends_nothing(call):
    async with open_client() as (client, seen):
        await client.aclose()
        with pytest.raises(PolyesterError, match="client is closed"):
            await CALLS[call](client)
        assert seen == []


async def test_a_connect_client_made_before_aclose_refuses_after_it():
    # Retrying helpers hold one Connect client across attempts: the guard is at
    # the transport, not where a client is made.
    async with open_client() as (client, seen):
        signed = client._transport.create_auth_client(orders_connect.OrdersServiceClient)
        public = client._transport.create_public_client(orders_connect.OrdersServiceClient)
        await client.aclose()
        with pytest.raises(PolyesterError, match="client is closed"):
            await signed.create_order(orders_pb2.CreateOrderRequest())
        with pytest.raises(PolyesterError, match="client is closed"):
            await public.create_order(orders_pb2.CreateOrderRequest())
        assert seen == []


async def test_aclose_is_idempotent():
    async with open_client() as (client, seen):
        await client.aclose()
        await client.aclose()
        with pytest.raises(PolyesterError, match="client is closed"):
            await CALLS["orders.create"](client)
        assert seen == []
