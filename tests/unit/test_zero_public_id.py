"""A public ID that decodes to 0 names nothing.

``"<prefix>_1"`` and ``"<prefix>_11"`` are base58 forms of 0 and ``0`` the
integer; ``"<prefix>_0"`` and ``"<prefix>_00"`` are no base58 ID at all. Every
call that takes one refuses it with ``PolyesterValidationError`` and sends no
request.
"""

from __future__ import annotations

from collections.abc import Awaitable, Callable
from typing import Any

import pytest
from pytest_httpserver import HTTPServer
from werkzeug import Request, Response

from polyester import PUBLIC_ID_PREFIXES, AsyncPolyester, format_public_id, parse_public_id
from polyester.errors import PolyesterValidationError
from polyester.models import OrderId
from tests.ids import base58

ZERO_DIGITS = ["1", "11"]
NOT_BASE58_DIGITS = ["0", "00"]
TEST_KEY = "0123456789abcdef" * 4

Call = Callable[[AsyncPolyester, Any], Awaitable[object]]

# Each call and the kind of the ID it takes.
CALLS: dict[str, tuple[str, Call]] = {
    "triggers.get": ("trigger", lambda c, i: c.triggers.get(trigger_id=i)),
    "triggers.cancel": ("trigger", lambda c, i: c.triggers.cancel(trigger_id=i)),
    "triggers.pause": ("trigger", lambda c, i: c.triggers.pause(trigger_id=i)),
    "triggers.resume": (
        "trigger",
        lambda c, i: c.triggers.resume(trigger_id=i, symbol_id=1),
    ),
    "triggers.modify": (
        "trigger",
        lambda c, i: c.triggers.modify(trigger_id=i, symbol_id=1, max_slippage_bps=10),
    ),
    "triggers.list_events": ("trigger", lambda c, i: c.triggers.list_events(trigger_id=i)),
    "triggers.cancel_oco": ("order_list", lambda c, i: c.triggers.cancel_oco(order_list_id=i)),
    "orders.get": ("order", lambda c, i: c.orders.get(key=OrderId(i))),
    "orders.cancel": ("order", lambda c, i: c.orders.cancel(key=OrderId(i), symbol_id=1)),
    "orders.get_batch_replace_status": (
        "batch_request",
        lambda c, i: c.orders.get_batch_replace_status(batch_request_id=i),
    ),
    "address_book.delete_entry": (
        "address_book_entry",
        lambda c, i: c.address_book.delete_entry(address_book_entry_id=i),
    ),
    "address_book.delete_tag": (
        "address_book_tag",
        lambda c, i: c.address_book.delete_tag(tag_id=i),
    ),
}


@pytest.mark.parametrize("name", sorted(CALLS))
async def test_call_refuses_a_public_id_that_decodes_to_zero(
    httpserver: HTTPServer, name: str
) -> None:
    requests: list[str] = []

    def record(request: Request) -> Response:
        requests.append(request.path)
        return Response("unexpected request", status=418)

    httpserver.expect_request("", method="POST").respond_with_handler(record)
    kind, call = CALLS[name]
    prefix = PUBLIC_ID_PREFIXES[kind]
    async with AsyncPolyester(
        api_url=httpserver.url_for("").rstrip("/"),
        api_key_id="ak_test",
        api_private_key=TEST_KEY,
        hydrate_catalogs=False,
    ) as client:
        zero: list[str | int] = [f"{prefix}_{digits}" for digits in ZERO_DIGITS]
        for raw in [*zero, 0]:
            with pytest.raises(PolyesterValidationError, match="non-zero"):
                await call(client, raw)
        for digits in NOT_BASE58_DIGITS:
            with pytest.raises(PolyesterValidationError, match="base58"):
                await call(client, f"{prefix}_{digits}")
    assert requests == []


def test_parse_public_id_refuses_zero_and_keeps_other_ids() -> None:
    for raw in ["trg_1", "trg_11"]:
        with pytest.raises(PolyesterValidationError, match="must be a non-zero ID, not 0"):
            parse_public_id("trigger", raw, "trigger_id")
    for raw in ["trg_0", "trg_00", "trg_10"]:
        with pytest.raises(PolyesterValidationError, match="trigger_id must be a public ID"):
            parse_public_id("trigger", raw, "trigger_id")
    assert parse_public_id("trigger", "trg_2", "trigger_id") == 1
    assert parse_public_id("trigger", format_public_id("trigger", 1 << 63)) == 1 << 63
    # The digits of 0 still read "1".
    assert base58(0) == "1"
