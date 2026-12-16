"""The public ``lifecycle.list_flows`` takes every filter of its request that
``list_account_flows`` takes: ``tx_ref``, ``polyester_chain_ids``,
``zipped_asset_ids``, ``unified_asset_ids`` and ``order_by``. Each reaches the
wire, is absent when not given, and is checked before sending as on
``list_account_flows``, through the same code."""

from __future__ import annotations

from contextlib import asynccontextmanager
from typing import Any

import pytest

from polyester import AsyncPolyester
from polyester.errors import PolyesterValidationError
from polyester.gen.chain.lifecycle.v1 import lifecycle_read_pb2 as lr
from polyester.services.lifecycle import ACCOUNT_FLOWS_MAX_FILTER_IDS
from tests.hardening_support import (
    HttpScript,
    MockHttpServer,
    ParsedRequest,
    connect_proto_response,
    make_test_credentials,
)

_CREDS = make_test_credentials()
_TX = "0x" + "ab" * 32
_NEW_FILTERS = (
    "tx_ref",
    "polyester_chain_ids",
    "zipped_asset_ids",
    "unified_asset_ids",
    "order_by",
)


@asynccontextmanager
async def _client():
    requests: list[ParsedRequest] = []

    async def handler(req: ParsedRequest) -> HttpScript:
        requests.append(req)
        if req.path.endswith("/ListAccountFlows"):
            return connect_proto_response(lr.ListAccountFlowsResponse().SerializeToString())
        return connect_proto_response(lr.ListFlowsResponse().SerializeToString())

    http = await MockHttpServer.spawn(handler)
    client = AsyncPolyester(
        api_url=http.base_url,
        api_key_id=_CREDS.key_id,
        api_private_key=_CREDS.private_key,
        hydrate_catalogs=False,
    )
    try:
        yield client, requests
    finally:
        await client.aclose()
        await http.aclose()


async def _sent(**kwargs: Any) -> lr.ListFlowsRequest:
    async with _client() as (client, requests):
        await client.lifecycle.list_flows(**kwargs)
    assert len(requests) == 1
    assert requests[0].path.endswith("/chain.lifecycle.v1.LifecycleReadService/ListFlows")
    return lr.ListFlowsRequest.FromString(requests[0].body)


def _set_fields(message: Any) -> set[str]:
    return {field.name for field, _ in message.ListFields()}


def test_the_public_request_has_each_filter() -> None:
    fields = lr.ListFlowsRequest.DESCRIPTOR.fields_by_name
    assert set(_NEW_FILTERS) <= set(fields.keys())


async def test_tx_ref_reaches_the_wire() -> None:
    sent = await _sent(tx_ref=_TX)
    assert sent.tx_ref == _TX


async def test_polyester_chain_ids_reach_the_wire_in_order() -> None:
    sent = await _sent(polyester_chain_ids=[7, 3])
    assert list(sent.polyester_chain_ids) == [7, 3]


async def test_zipped_asset_ids_reach_the_wire_in_order() -> None:
    sent = await _sent(zipped_asset_ids=[12, 2**32 - 1])
    assert list(sent.zipped_asset_ids) == [12, 2**32 - 1]


async def test_unified_asset_ids_reach_the_wire_in_order() -> None:
    sent = await _sent(unified_asset_ids=[1, 5])
    assert list(sent.unified_asset_ids) == [1, 5]


@pytest.mark.parametrize(
    ("order_by", "value"),
    [
        ("started_at", lr.ORDER_BY_STARTED_AT),
        ("ORDER_BY_LAST_ACTIVITY", lr.ORDER_BY_LAST_ACTIVITY),
    ],
)
async def test_order_by_reaches_the_wire(order_by: str, value: int) -> None:
    sent = await _sent(order_by=order_by)
    assert sent.order_by == value


async def test_every_filter_together_with_an_account() -> None:
    address = "0x" + "11" * 20
    sent = await _sent(
        smart_account_address=address,
        tx_ref=_TX,
        polyester_chain_ids=[7],
        zipped_asset_ids=[12],
        unified_asset_ids=[1],
        order_by="started_at",
    )
    assert sent.smart_account_address == address
    assert set(_NEW_FILTERS) <= _set_fields(sent)


async def test_each_filter_is_absent_when_not_given() -> None:
    sent = await _sent()
    assert not set(_NEW_FILTERS) & _set_fields(sent)


async def test_empty_filters_are_left_out() -> None:
    sent = await _sent(
        tx_ref=None, polyester_chain_ids=[], zipped_asset_ids=[], unified_asset_ids=[], order_by=""
    )
    assert not set(_NEW_FILTERS) & _set_fields(sent)


@pytest.mark.parametrize(
    ("kwargs", "message"),
    [
        ({"tx_ref": 7}, "tx_ref must be a string"),
        ({"polyester_chain_ids": [0]}, "polyester_chain_ids"),
        ({"polyester_chain_ids": "7"}, "polyester_chain_ids must be a list of IDs"),
        ({"zipped_asset_ids": [3, 3]}, "zipped_asset_ids repeats 3"),
        ({"zipped_asset_ids": [2**32]}, "zipped_asset_ids"),
        (
            {"unified_asset_ids": list(range(1, ACCOUNT_FLOWS_MAX_FILTER_IDS + 2))},
            f"unified_asset_ids holds at most {ACCOUNT_FLOWS_MAX_FILTER_IDS} IDs",
        ),
        ({"order_by": "newest"}, "order_by must be one of 'last_activity' or 'started_at'"),
    ],
)
async def test_an_invalid_filter_is_refused_before_sending_as_on_account_flows(
    kwargs: dict[str, Any], message: str
) -> None:
    async with _client() as (client, requests):
        with pytest.raises(PolyesterValidationError, match=message) as public:
            await client.lifecycle.list_flows(**kwargs)
        with pytest.raises(PolyesterValidationError) as account:
            await client.lifecycle.list_account_flows(**kwargs)
    assert requests == []
    assert str(public.value) == str(account.value)


async def test_list_account_flows_still_sends_each_filter() -> None:
    async with _client() as (client, requests):
        await client.lifecycle.list_account_flows(
            tx_ref=_TX,
            polyester_chain_ids=[7],
            zipped_asset_ids=[12],
            unified_asset_ids=[1],
            order_by="started_at",
        )
    sent = lr.ListAccountFlowsRequest.FromString(requests[0].body)
    assert sent.tx_ref == _TX
    assert list(sent.polyester_chain_ids) == [7]
    assert list(sent.zipped_asset_ids) == [12]
    assert list(sent.unified_asset_ids) == [1]
    assert sent.order_by == lr.ORDER_BY_STARTED_AT
