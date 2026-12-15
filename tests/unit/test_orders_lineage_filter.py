"""The contract's ``lineage_id`` filter on ``orders.list_open`` and
``orders.list_history``: a lineage ID is sent as given, none sends none, and an
ID that is not an order ID, or zero, is refused before sending."""

from __future__ import annotations

from collections.abc import Awaitable, Callable
from typing import Any
from unittest.mock import MagicMock, patch

import pytest

from polyester import format_public_id
from polyester.errors import PolyesterValidationError
from polyester.gen.orders.v1 import orders_read_pb2
from polyester.services.orders import AsyncOrdersService
from tests.unit.support import CaptureUnary

LINEAGE = 1_234_567_890_123_456_789


def _open() -> tuple[CaptureUnary, Callable[..., Awaitable[Any]]]:
    capture = CaptureUnary(orders_read_pb2.GetOpenOrdersResponse())
    return capture, AsyncOrdersService(MagicMock(), MagicMock(), None).list_open


def _history() -> tuple[CaptureUnary, Callable[..., Awaitable[Any]]]:
    capture = CaptureUnary(orders_read_pb2.GetOrderHistoryResponse())
    return capture, AsyncOrdersService(MagicMock(), MagicMock(), None).list_history


READS = [pytest.param(_open, id="list_open"), pytest.param(_history, id="list_history")]


@pytest.mark.asyncio
@pytest.mark.parametrize("read", READS)
@pytest.mark.parametrize("lineage", [format_public_id("order", LINEAGE), LINEAGE])
async def test_the_lineage_filter_is_sent_as_given(read, lineage) -> None:
    capture, call = read()
    with patch("polyester.services.orders.unary_auth_decoded", capture):
        await call(lineage_id=lineage)
    assert capture.request.HasField("lineage_id")
    assert capture.request.lineage_id == LINEAGE


@pytest.mark.asyncio
@pytest.mark.parametrize("read", READS)
async def test_no_lineage_filter_sends_none(read) -> None:
    capture, call = read()
    with patch("polyester.services.orders.unary_auth_decoded", capture):
        await call()
    assert not capture.request.HasField("lineage_id")


@pytest.mark.asyncio
@pytest.mark.parametrize("read", READS)
@pytest.mark.parametrize("lineage", ["", "not-an-id!", 0, "ord_1"])
async def test_a_bad_lineage_filter_is_refused_before_sending(read, lineage) -> None:
    capture, call = read()
    with (
        patch("polyester.services.orders.unary_auth_decoded", capture),
        pytest.raises(PolyesterValidationError, match="lineage_id"),
    ):
        await call(lineage_id=lineage)
    assert capture.calls == 0


@pytest.mark.asyncio
@pytest.mark.parametrize("read", READS)
@pytest.mark.parametrize("lineage", [0, "not-an-id!"])
async def test_a_bad_lineage_filter_is_refused_before_the_catalogs_are_awaited(
    read, lineage
) -> None:
    """With a symbol to resolve, a failing catalog load does not mask the
    refusal of a bad lineage filter: it is checked first."""
    from unittest.mock import AsyncMock

    capture, call = read()
    service = call.__self__
    service._ensure_catalogs = AsyncMock(side_effect=RuntimeError("catalog load failed"))
    kwargs = {"symbol": "BTC-USDT"} if call.__name__ == "list_history" else {}
    with (
        patch("polyester.services.orders.unary_auth_decoded", capture),
        pytest.raises(PolyesterValidationError, match="lineage_id"),
    ):
        await call(lineage_id=lineage, **kwargs)
    service._ensure_catalogs.assert_not_awaited()
    assert capture.calls == 0
