from __future__ import annotations

import asyncio
from collections.abc import Awaitable, Callable
from typing import Any, TypeVar

from google.protobuf.message import Message

from polyester.codecs.decode.orders import OrderMarket, batch_create_from_proto
from polyester.realtime import Publication

T = TypeVar("T")


class CaptureUnary:
    """Capture the protobuf request passed to unary_*_decoded helpers."""

    def __init__(self, response: Message) -> None:
        self.request: Message | None = None
        self.response = response
        self.calls = 0

    async def __call__(
        self,
        transport: Any,
        client_cls: type,
        call: Callable[..., Awaitable[Message]],
        request: Message,
        decoder: Callable[[Message], T],
        **_options: Any,
    ) -> T:
        self.request = request
        self.calls += 1
        return decoder(self.response)


def btc_market(quantity_scale: int | None = 8) -> OrderMarket:
    """The market an order write's decoder binds its resolved quantity to."""
    return OrderMarket("BTC-USDT", 1, quantity_scale)


def decode_btc_batch(msg: Any) -> Any:
    """Decode a batch create answer to a batch of BTC-USDT items, one per result."""
    return batch_create_from_proto(msg, markets=[btc_market()] * len(msg.results))


def batch_create_answer(request: Any) -> Any:
    """A batch create answer as the contract shapes it: one accepted result
    per requested item, in request order."""
    from polyester.gen.orders.v1 import orders_pb2

    return orders_pb2.BatchCreateOrdersResponse(
        results=[
            orders_pb2.BatchCreateResultItem(
                client_order_id=item.client_order_id,
                accepted=orders_pb2.BatchCreateAccepted(order_id=index + 1),
            )
            for index, item in enumerate(request.items)
        ],
        accepted_count=len(request.items),
    )


def one_order_canceled() -> Any:
    """A batch cancel answer to one item: its order is canceled."""
    from polyester.gen.orders.v1 import orders_pb2

    accepted = orders_pb2.BatchCancelResultItem(
        status=orders_pb2.BatchCancelResultItem.ACCEPTED, order_id=7
    )
    return orders_pb2.BatchCancelOrdersResponse(results=[accepted], accepted_count=1)


def one_order_replace_admitted() -> Any:
    """A batch replace answer to one item: it is admitted, to amend its order."""
    from polyester.gen.orders.v1 import orders_pb2

    admitted = orders_pb2.BatchReplaceAdmissionItem(
        status=orders_pb2.BATCH_REPLACE_ITEM_ADMISSION_STATUS_ADMITTED,
        action_taken=orders_pb2.AMENDED,
        old_order_id=42,
    )
    return orders_pb2.BatchReplaceOrdersResponse(
        batch_request_id=42,
        status=orders_pb2.BATCH_REPLACE_ADMISSION_STATUS_ADMITTED,
        results=[admitted],
        accepted_count=1,
    )


class PublicationQueue(asyncio.Queue[Any]):
    """The queue of a fake realtime subscription: each item a test puts is a
    publication of the stream, as ``Publication(item)``. ``None`` stays the end
    marker. ``put`` goes through ``put_nowait``."""

    def put_nowait(self, item: Any) -> None:
        super().put_nowait(item if item is None else Publication(item))


async def next_publication(sub: Any) -> Any:
    """The next item of a realtime subscription, which must be a publication."""
    event = await anext(sub)
    assert isinstance(event, Publication), event
    return event.value
