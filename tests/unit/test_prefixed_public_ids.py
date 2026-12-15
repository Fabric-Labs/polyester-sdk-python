"""Every public ID the SDK shows or takes as text carries its kind prefix.

An order is ``ord_`` and its base58 public ID, an account ``acc_``, a trigger
``trg_``, a statement export ``exp_``, a transfer ``xfr_``, and so on: REST, the
app and every other SDK spell them so, and an ID copied from any of them works
here. The prefix of each field comes from the contract's ``id_kind`` field
option and the ``id_prefix`` of its ``polyester.api.IdKind``. A bare base58 ID,
another kind's prefix, a leading ``1``, zero and a value out of range are
refused before anything is sent, naming the parameter and the prefix it takes.
An integer ID still names the ID it is.
"""

from __future__ import annotations

from collections.abc import AsyncIterator
from contextlib import asynccontextmanager

import pytest
from google.protobuf.message import Message

from polyester import AsyncPolyester
from polyester.errors import PolyesterValidationError
from polyester.gen.auth.v1 import subaccounts_pb2
from polyester.gen.ledger.read.v1 import statement_export_pb2
from polyester.gen.orders.v1 import orders_read_pb2
from polyester.gen.polyester.api import options_pb2
from polyester.gen.transfer.v1 import dust_conversion_pb2
from polyester.gen.triggers.v1 import triggers_pb2
from polyester.models import OrderId
from tests.hardening_support import (
    HttpScript,
    MockHttpServer,
    ParsedRequest,
    connect_proto_response,
    make_test_credentials,
)

_CREDS = make_test_credentials()

# IDs as REST and the app show them, and the integers they name.
ORDER = ("ord_RAi47sggXAD", 10411407366224533270)
EXPORT = ("exp_BhF699ubTFx", 4606952652040319771)
TRIGGER = ("trg_LcyS6x5DzfH", 8452474945647567088)
ACCOUNT = ("acc_GirjJWxGoSZ", 6772965604983359082)
# 77001 as a 128-bit dust conversion ID: decimal on the ConnectRPC wire.
CONVERSION = ("cnv_Ptc", "77001")


@asynccontextmanager
async def _client(*replies: Message) -> AsyncIterator[tuple[AsyncPolyester, list[bytes]]]:
    """A client whose server answers each call with the next of ``replies``
    and records each request body."""
    queue = list(replies)
    bodies: list[bytes] = []

    async def handler(req: ParsedRequest) -> HttpScript:
        bodies.append(req.body)
        if not queue:
            return HttpScript.json(404, {"code": "not_found", "message": "no reply"})
        return connect_proto_response(queue.pop(0).SerializeToString())

    http = await MockHttpServer.spawn(handler)
    client = AsyncPolyester(
        api_url=http.base_url,
        api_key_id=_CREDS.key_id,
        api_private_key=_CREDS.private_key,
        hydrate_catalogs=False,
    )
    try:
        yield client, bodies
    finally:
        await client.aclose()
        await http.aclose()


# --- IDs copied from REST are taken, and reads show them prefixed ----------


async def test_an_order_id_copied_from_rest_reads_the_order_and_shows_it_prefixed() -> None:
    text, value = ORDER
    reply = orders_read_pb2.GetOrderResponse(order={"order_id": value, "client_order_id": "c-1"})
    async with _client(reply) as (client, bodies):
        result = await client.orders.get(key=OrderId(text))
    sent = orders_read_pb2.GetOrderRequest.FromString(bodies[0])
    assert sent.order_id == value
    assert result.order.order_id == text


async def test_a_trigger_id_copied_from_rest_reads_the_trigger_and_shows_it_prefixed() -> None:
    text, value = TRIGGER
    reply = triggers_pb2.GetTriggerResponse(trigger={"trigger_id": value})
    async with _client(reply) as (client, bodies):
        trigger = await client.triggers.get(trigger_id=text)
    assert triggers_pb2.GetTriggerRequest.FromString(bodies[0]).trigger_id == value
    assert trigger.trigger_id == text


async def test_an_export_id_copied_from_rest_reads_the_export_and_shows_it_prefixed() -> None:
    text, value = EXPORT
    reply = statement_export_pb2.GetStatementExportResponse(
        export={
            "export_id": value,
            "status": statement_export_pb2.STATEMENT_EXPORT_STATUS_QUEUED,
        }
    )
    async with _client(reply) as (client, bodies):
        export = await client.statements.get_export(export_id=text)
    sent = statement_export_pb2.GetStatementExportRequest.FromString(bodies[0])
    assert sent.export_id == value
    assert export.export_id == text


async def test_an_account_id_copied_from_rest_reads_the_sub_account_and_shows_it_prefixed() -> None:
    text, value = ACCOUNT
    reply = subaccounts_pb2.GetSubaccountResponse(subaccount={"id": value})
    async with _client(reply) as (client, bodies):
        sub_account = await client.sub_accounts.get(sub_account_id=text)
    assert subaccounts_pb2.GetSubaccountRequest.FromString(bodies[0]).subaccount_id == value
    assert sub_account.subaccount is not None
    assert sub_account.subaccount.id == text


async def test_a_128_bit_conversion_id_is_taken_prefixed_and_shown_prefixed() -> None:
    text, decimal = CONVERSION
    reply = dust_conversion_pb2.GetDustConversionResponse(conversion={"conversion_id": decimal})
    async with _client(reply) as (client, bodies):
        conversion = await client.dust_conversions.get(conversion_id=text)
    sent = dust_conversion_pb2.GetDustConversionRequest.FromString(bodies[0])
    assert sent.conversion_id == decimal
    assert conversion.conversion_id == text


async def test_an_integer_id_still_names_the_id_it_is() -> None:
    text, value = TRIGGER
    reply = triggers_pb2.GetTriggerResponse(trigger={"trigger_id": value})
    async with _client(reply) as (client, bodies):
        trigger = await client.triggers.get(trigger_id=value)  # type: ignore[arg-type]
    assert triggers_pb2.GetTriggerRequest.FromString(bodies[0]).trigger_id == value
    assert trigger.trigger_id == text


# --- Anything but the canonical prefixed ID of the kind is refused locally --

_TRIGGER_REFUSED = [
    pytest.param(ORDER[0], id="another kind's ID"),
    pytest.param("ord_LcyS6x5DzfH", id="another kind's prefix"),
    pytest.param("LcyS6x5DzfH", id="bare base58"),
    pytest.param("TRG_LcyS6x5DzfH", id="upper-case prefix"),
    pytest.param("trg_trg_LcyS6x5DzfH", id="doubled prefix"),
    pytest.param("trg_", id="prefix alone"),
    pytest.param("trg_1", id="zero"),
    pytest.param("trg_1LcyS6x5DzfH", id="leading 1"),
    pytest.param("trg_jpXCZedGfVR", id="above uint64"),
    pytest.param(" trg_LcyS6x5DzfH", id="leading space"),
    pytest.param("trg_LcyS6x5DzfH ", id="trailing space"),
    pytest.param("trg_LcyS6x5Dz0H", id="not base58"),
    pytest.param("", id="empty"),
]


@pytest.mark.parametrize("value", _TRIGGER_REFUSED)
async def test_a_trigger_id_that_is_not_a_canonical_trg_id_is_refused_before_sending(
    value: str,
) -> None:
    async with _client() as (client, bodies):
        with pytest.raises(PolyesterValidationError, match=r"trigger_id.*trg_"):
            await client.triggers.get(trigger_id=value)
    assert bodies == []


@pytest.mark.parametrize("value", [TRIGGER[0], "GirjJWxGoSZ", "acc_1"])
async def test_a_sub_account_id_that_is_not_a_canonical_acc_id_is_refused(value: str) -> None:
    async with _client() as (client, bodies):
        with pytest.raises(PolyesterValidationError, match=r"sub_account_id.*acc_"):
            await client.sub_accounts.get(sub_account_id=value)
    assert bodies == []


@pytest.mark.parametrize("value", [ORDER[0], "BhF699ubTFx"])
async def test_an_export_id_that_is_not_an_exp_id_is_refused(value: str) -> None:
    async with _client() as (client, bodies):
        with pytest.raises(PolyesterValidationError, match=r"export_id.*exp_"):
            await client.statements.get_export(export_id=value)
    assert bodies == []


@pytest.mark.parametrize("value", [TRIGGER[0], "LcyS6x5DzfH"])
async def test_an_order_id_that_is_not_an_ord_id_is_refused(value: str) -> None:
    async with _client() as (client, bodies):
        with pytest.raises(PolyesterValidationError, match=r"order_id.*ord_"):
            await client.orders.get(key=OrderId(value))
    assert bodies == []


@pytest.mark.parametrize("value", ["77001", "xfr_Ptc", "cnv_1"])
async def test_a_conversion_id_that_is_not_a_cnv_id_is_refused(value: str) -> None:
    async with _client() as (client, bodies):
        with pytest.raises(PolyesterValidationError, match=r"conversion_id.*cnv_"):
            await client.dust_conversions.get(conversion_id=value)
    assert bodies == []


# --- The helpers, and the registry the contract drives ---------------------


def test_format_and_parse_round_trip_every_kind_at_its_bounds() -> None:
    from polyester import PUBLIC_ID_PREFIXES, format_public_id, parse_public_id

    for kind, prefix in PUBLIC_ID_PREFIXES.items():
        wide = kind in ("transfer", "dust_conversion")
        for value in (1, 57, 58, 2**64 - 1, *((2**64, 2**128 - 1) if wide else ())):
            text = format_public_id(kind, value)
            assert text.startswith(f"{prefix}_")
            assert parse_public_id(kind, text) == value


def test_the_helpers_spell_the_ids_rest_shows() -> None:
    from polyester import format_public_id, parse_public_id

    for kind, (text, value) in {
        "order": ORDER,
        "statement_export": EXPORT,
        "trigger": TRIGGER,
        "account": ACCOUNT,
    }.items():
        assert format_public_id(kind, value) == text
        assert parse_public_id(kind, text) == value
    assert format_public_id("transfer", 77001) == "xfr_Ptc"


@pytest.mark.parametrize(
    ("kind", "text"),
    [
        ("trigger", ORDER[0]),
        ("trigger", "LcyS6x5DzfH"),
        ("trigger", "trg_1"),
        ("trigger", "trg_12"),
        ("account", "acc_jpXCZedGfVR"),
        ("account", "acc_ GirjJWxGoSZ"),
    ],
)
def test_parse_refuses_what_is_no_public_id_of_the_kind(kind: str, text: str) -> None:
    from polyester import parse_public_id

    with pytest.raises(PolyesterValidationError, match=r"_"):
        parse_public_id(kind, text)


def test_out_of_range_values_are_refused_when_formatting() -> None:
    from polyester import format_public_id

    for kind, value in [("order", 0), ("order", -1), ("order", 2**64), ("transfer", 2**128)]:
        with pytest.raises(PolyesterValidationError):
            format_public_id(kind, value)


def test_the_registry_is_the_contracts_id_prefix_of_every_numeric_kind() -> None:
    from polyester import PUBLIC_ID_PREFIXES

    expected = {}
    for value in options_pb2.IdKind.DESCRIPTOR.values:
        prefix = value.GetOptions().Extensions[options_pb2.id_prefix]
        if prefix and prefix not in ("flow", "ak", "dq", "twb", "dcl"):
            expected[value.name.removeprefix("ID_KIND_").lower()] = prefix
    assert dict(PUBLIC_ID_PREFIXES) == expected


# --- The restricted-runtime builders read IDs the same way ------------------


def test_the_restricted_runtime_builders_take_prefixed_ids() -> None:
    from polyester import pure

    built = pure.polyester.triggers.cancel(trigger_id=TRIGGER[0])
    assert built == {"triggerId": str(TRIGGER[1])}
    built = pure.polyester.orders.cancel(key=pure.polyester.OrderId(ORDER[0]))
    assert built == {"orderId": str(ORDER[1])}


@pytest.mark.parametrize("value", ["LcyS6x5DzfH", ORDER[0], "trg_1"])
def test_the_restricted_runtime_builders_refuse_what_is_no_trg_id(value: str) -> None:
    from polyester import pure

    with pytest.raises(ValueError, match=r"trigger_id.*trg_"):
        pure.polyester.triggers.cancel(trigger_id=value)


# --- Realtime payloads show prefixed IDs too --------------------------------


def test_a_realtime_trigger_payload_shows_its_ids_prefixed() -> None:
    from polyester.codecs.realtime_decode import decode_trigger_bytes

    payload = triggers_pb2.Trigger(
        trigger_id=TRIGGER[1], subaccount_id=ACCOUNT[1], parent_order_id=ORDER[1]
    ).SerializeToString()
    trigger = decode_trigger_bytes(payload)
    assert trigger.trigger_id == TRIGGER[0]
    assert trigger.subaccount_id == ACCOUNT[0]
    assert trigger.parent_order_id == ORDER[0]
