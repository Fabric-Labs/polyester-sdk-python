"""Withdraw and internal transfer refusals made before sending carry the code
their API answers, and the server's request validation violations stay on a
refusal its service detail codes.

A mistake that only a request's schema names is refused with
``ERROR_CODE_INVALID_REQUEST`` and the violation (field path and rule ID) the
server's request validation reports. A handler check keeps its own code
(``INVALID_AMOUNT``, ``INVALID_DESTINATION_CHAIN``, ...) and names no field.
A request with several mistakes is refused for the first one the API meets:
a mistake the request cannot carry first, then the schema (message rules,
oneofs, fields in field order), then the handler's checks in its order.
"""

from __future__ import annotations

from collections.abc import Callable
from typing import Any

import pytest
from connectrpc.code import Code
from connectrpc.errors import ConnectError
from pytest_httpserver import HTTPServer
from werkzeug import Request, Response

from polyester import AsyncPolyester, format_public_id
from polyester._wire import map_connect_error
from polyester.codecs.withdraw import trading_withdraw_payload_to_proto
from polyester.errors import (
    PolyesterApiError,
    PolyesterError,
    PolyesterValidationError,
    PolyesterWithdrawError,
)
from polyester.gen.buf.validate import validate_pb2
from polyester.gen.chain.withdraw.v1 import withdraw_pb2
from polyester.gen.orders.v1 import orders_pb2
from polyester.gen.transfer.v1 import internal_transfer_pb2 as transfer_pb2
from polyester.models import InternalTransferLeg
from polyester.services.withdraw import PreparedTradingWithdraw
from tests.hardening_support import make_test_credentials, without_api_key_signing

INVALID_REQUEST = "ERROR_CODE_INVALID_REQUEST"
INVALID_AMOUNT = "ERROR_CODE_INVALID_AMOUNT"
INVALID_SUBACCOUNT_ID = "ERROR_CODE_INVALID_SUBACCOUNT_ID"
INVALID_DESTINATION = "ERROR_CODE_INVALID_DESTINATION"
INVALID_DESTINATION_CHAIN = "ERROR_CODE_INVALID_DESTINATION_CHAIN"
INVALID_DESTINATION_ADDRESS = "ERROR_CODE_INVALID_DESTINATION_ADDRESS"

SIGNATURE = b"signature"
DEADLINE = 4_000_000_000
WALLET = "0x0000000000000000000000000000000000000001"
ACCOUNT = format_public_id("account", 8)
# An account ID with its prefix whose digits are no base58.
MALFORMED = "acc_0OIl"
LONG_KEY = "k" * 129

SIG_MSG = "payload_signature is required for trading withdraw"
WITHDRAW_KEY_MSG = "idempotency_key is required"
DEADLINE_REQUIRED = "deadline_ts_sec is required when payload_signature is precomputed"
AMOUNT_MSG = "amount must be positive"
EXTERNAL_ADDRESS_MSG = "destination_address is required for external-chain withdraw"
CHAIN_MSG = "destination_chain_id is required for external-chain withdraw"
ASSET_0 = "asset_id 0 is outside 1..4294967295"
DEADLINE_0 = "deadline_ts_sec 0 is outside 1..18446744073709551615"
NONCE_0 = "nonce 0 is outside 1..340282366920938463463374607431768211455"
NONCE_X1 = "nonce must be an integer or a decimal-integer string, not 'x1'"


def _malformed_id(label: str) -> str:
    return f"{label} must be a public ID, acc_ and base58: '0' is not base58"


def _zero_id(label: str, text: bool = True) -> str:
    # text: the ID was the string acc_1, which the refusal names.
    return f"{label} must be a non-zero ID, not 0" + (" (acc_1)" if text else "")


DEST_BOOL = "destination_account_id must be a public ID, acc_ and base58, or an int"
SUB_MALFORMED = _malformed_id("sub_account_id")
SUB_ZERO = _zero_id("sub_account_id")
SUB_INT_ZERO = _zero_id("sub_account_id", text=False)

ONE_DESTINATION = (
    "requires exactly one of destination_account_id, destination_subaccount_id, "
    "or destination_smart_account_address"
)
CREATE_KEY_MSG = "create requires a non-empty idempotency_key reused across retries"
CREATE_KEY_LENGTH = (
    "create requires an idempotency_key of 1 to 128 characters reused across retries"
)
BATCH_KEY_MSG = (
    "batch_create requires an idempotency_key of 1 to 128 characters reused across retries"
)
BATCH_BLANK_KEY = "batch_create requires an idempotency_key that is not only whitespace"
EMPTY_ADDRESS = "destination_smart_account_address is required"
BLANK_ADDRESS = "destination_smart_account_address is not a valid smart account address"
REQUEST_ID_MSG = (
    "request_id must be 1 to 39 ASCII digits without a leading zero, as batch_create returned it"
)
BY_KEY_MSG = (
    "get_batch_by_key requires an idempotency_key of 1 to 128 characters, as batch_create sent it"
)
BY_KEY_BLANK = "get_batch_by_key requires an idempotency_key that is not only whitespace"
ABANDON_KEY_MSG = (
    "abandon_batch requires an idempotency_key of 1 to 128 characters, as batch_create sent it"
)
ABANDON_BLANK = "abandon_batch requires an idempotency_key that is not only whitespace"
MATCHING_KEY_MSG = (
    "abandon_batch_matching requires an idempotency_key of 1 to 128 characters, "
    "as batch_create sent it"
)
MATCHING_BLANK = "abandon_batch_matching requires an idempotency_key that is not only whitespace"

_CREDS = make_test_credentials()

# One refused call: the call, then its code (None for none), message and
# violation ((path, rule), or None for none).
Row = tuple[Callable[[AsyncPolyester], Any], str | None, str, tuple[str, str] | None]


def _funding(signature: bytes = SIGNATURE, quantity: str = "1", key: str = "k", **kw: Any):
    return lambda c: c.withdraw.create_to_funding(
        asset_id=kw.pop("asset_id", 7),
        quantity=quantity,
        payload_signature=signature,
        idempotency_key=key,
        nonce=kw.pop("nonce", "42"),
        deadline_ts_sec=kw.pop("deadline_ts_sec", DEADLINE),
        **kw,
    )


def _external(signature: bytes = SIGNATURE, quantity: str = "1", address: str = "0xabc", **kw: Any):
    return lambda c: c.withdraw.create_to_external_chain(
        asset_id=kw.pop("asset_id", 7),
        quantity=quantity,
        payload_signature=signature,
        destination_chain_id=kw.pop("destination_chain_id", 3),
        destination_address=address,
        idempotency_key=kw.pop("idempotency_key", "k"),
        nonce="42",
        deadline_ts_sec=kw.pop("deadline_ts_sec", DEADLINE),
    )


def _wallet(signature: bytes = SIGNATURE, quantity: str = "1", sub: Any = None, **kw: Any):
    return lambda c: c.withdraw.create_wallet_trading_withdraw(
        action=kw.pop("action", "to_funding"),
        asset_id=7,
        amount=quantity,
        idempotency_key=kw.pop("idempotency_key", "k"),
        payload_signature=signature,
        signer_wallet=kw.pop("wallet", WALLET),
        sub_account_id=sub,
        destination_chain_id=kw.pop("destination_chain_id", 0),
        deadline_ts_sec=DEADLINE,
        nonce=kw.pop("nonce", "42"),
        destination_address=kw.pop("destination_address", ""),
    )


WITHDRAW_ROWS: list[tuple[str, Row]] = [
    (
        "funding without a signature",
        (_funding(b""), INVALID_REQUEST, SIG_MSG, ("payload_signature", "bytes.min_len")),
    ),
    (
        "funding without a signature, idempotency_key empty",
        (
            _funding(b"", key=""),
            INVALID_REQUEST,
            WITHDRAW_KEY_MSG,
            ("payload.idempotency_key", "string.min_len"),
        ),
    ),
    (
        "funding without a signature, amount 0",
        (_funding(b"", "0"), INVALID_REQUEST, SIG_MSG, ("payload_signature", "bytes.min_len")),
    ),
    ("funding amount 0", (_funding(quantity="0"), INVALID_AMOUNT, AMOUNT_MSG, None)),
    (
        "funding asset 0",
        (_funding(asset_id=0), INVALID_REQUEST, ASSET_0, ("payload.asset_id", "uint32.gt")),
    ),
    (
        "funding deadline missing",
        (
            _funding(deadline_ts_sec=None),
            INVALID_REQUEST,
            DEADLINE_REQUIRED,
            ("payload.deadline_ts_sec", "uint64.gt"),
        ),
    ),
    (
        "funding deadline 0",
        (
            _funding(deadline_ts_sec=0),
            INVALID_REQUEST,
            DEADLINE_0,
            ("payload.deadline_ts_sec", "uint64.gt"),
        ),
    ),
    ("funding nonce 0", (_funding(nonce="0"), INVALID_REQUEST, NONCE_0, None)),
    ("funding nonce not decimal digits", (_funding(nonce="x1"), None, NONCE_X1, None)),
    (
        "funding nonce not decimal digits, idempotency_key empty",
        (_funding(key="", nonce="x1"), None, NONCE_X1, None),
    ),
    (
        "funding without a signature, deadline missing, idempotency_key empty",
        (
            _funding(b"", key="", deadline_ts_sec=None),
            INVALID_REQUEST,
            DEADLINE_REQUIRED,
            ("payload.deadline_ts_sec", "uint64.gt"),
        ),
    ),
    (
        "funding amount 0, nonce 0",
        (_funding(quantity="0", nonce="0"), INVALID_AMOUNT, AMOUNT_MSG, None),
    ),
    (
        "funding amount 0, idempotency_key empty",
        (
            _funding(quantity="0", key=""),
            INVALID_REQUEST,
            WITHDRAW_KEY_MSG,
            ("payload.idempotency_key", "string.min_len"),
        ),
    ),
    (
        "external without an address",
        (_external(address=""), INVALID_DESTINATION_ADDRESS, EXTERNAL_ADDRESS_MSG, None),
    ),
    (
        "external without an address, amount 0",
        (_external(quantity="0", address=""), INVALID_AMOUNT, AMOUNT_MSG, None),
    ),
    (
        "external without an address or a signature",
        (
            _external(b"", address=""),
            INVALID_REQUEST,
            SIG_MSG,
            ("payload_signature", "bytes.min_len"),
        ),
    ),
    (
        "external chain 0 without an address",
        (_external(address="", destination_chain_id=0), INVALID_DESTINATION_CHAIN, CHAIN_MSG, None),
    ),
    (
        "external chain 0, amount 0",
        (
            _external(quantity="0", destination_chain_id=0),
            INVALID_DESTINATION_CHAIN,
            CHAIN_MSG,
            None,
        ),
    ),
    (
        "external chain 0, asset 0",
        (
            _external(asset_id=0, destination_chain_id=0),
            INVALID_REQUEST,
            ASSET_0,
            ("payload.asset_id", "uint32.gt"),
        ),
    ),
    (
        "external without an address, deadline missing",
        (
            _external(address="", deadline_ts_sec=None),
            INVALID_REQUEST,
            DEADLINE_REQUIRED,
            ("payload.deadline_ts_sec", "uint64.gt"),
        ),
    ),
    (
        "wallet sub-account malformed",
        (_wallet(sub=MALFORMED), INVALID_SUBACCOUNT_ID, SUB_MALFORMED, None),
    ),
    ("wallet sub-account 0", (_wallet(sub="acc_1"), None, SUB_ZERO, None)),
    ("wallet sub-account int 0", (_wallet(sub=0), None, SUB_INT_ZERO, None)),
    (
        "wallet sub-account malformed, no signature",
        (
            _wallet(b"", sub=MALFORMED),
            INVALID_REQUEST,
            SIG_MSG,
            ("payload_signature", "bytes.min_len"),
        ),
    ),
    (
        "wallet sub-account malformed, amount 0",
        (_wallet(quantity="0", sub=MALFORMED), INVALID_SUBACCOUNT_ID, SUB_MALFORMED, None),
    ),
    (
        "wallet sub-account 0, amount 0",
        (_wallet(quantity="0", sub="acc_1"), None, SUB_ZERO, None),
    ),
    (
        "wallet sub-account 0, idempotency_key empty",
        (
            _wallet(sub="acc_1", idempotency_key=""),
            INVALID_REQUEST,
            WITHDRAW_KEY_MSG,
            ("payload.idempotency_key", "string.min_len"),
        ),
    ),
    (
        "wallet external chain 0",
        (
            _wallet(action="to_external_chain", destination_address="0xabc"),
            INVALID_DESTINATION_CHAIN,
            CHAIN_MSG,
            None,
        ),
    ),
    (
        "wallet both account and sub_account_id",
        (
            lambda c: c.withdraw.create_wallet_trading_withdraw(
                action="to_funding",
                asset_id=0,
                amount="1",
                idempotency_key="k",
                payload_signature=SIGNATURE,
                signer_wallet=WALLET,
                account="main",
                sub_account_id=MALFORMED,
                deadline_ts_sec=DEADLINE,
                nonce="42",
            ),
            None,
            "Pass account or sub_account_id, not both",
            None,
        ),
    ),
    (
        "destination check chain 0",
        (
            lambda c: c.withdraw.validate_destination(
                destination_chain_id=0, destination_address="0xabc"
            ),
            INVALID_REQUEST,
            "destination_chain_id 0 is outside 1..18446744073709551615",
            ("destination_chain_id", "uint64.gt"),
        ),
    ),
    (
        "destination check address empty",
        (
            lambda c: c.withdraw.validate_destination(
                destination_chain_id=3, destination_address=""
            ),
            INVALID_REQUEST,
            "destination_address is required",
            ("destination_address", "string.min_len"),
        ),
    ),
    (
        "destination check chain 0, address empty",
        (
            lambda c: c.withdraw.validate_destination(
                destination_chain_id=0, destination_address=""
            ),
            INVALID_REQUEST,
            "destination_chain_id 0 is outside 1..18446744073709551615",
            ("destination_chain_id", "uint64.gt"),
        ),
    ),
    (
        "prepare asset 0",
        (
            lambda c: c.withdraw.prepare_api_key_to_funding(
                asset_id=0, quantity="1", idempotency_key="k", deadline_ts_sec=DEADLINE, nonce="42"
            ),
            INVALID_REQUEST,
            ASSET_0,
            ("payload.asset_id", "uint32.gt"),
        ),
    ),
    (
        "prepare idempotency_key empty",
        (
            lambda c: c.withdraw.prepare_api_key_to_funding(
                asset_id=7, quantity="1", idempotency_key="", deadline_ts_sec=DEADLINE, nonce="42"
            ),
            INVALID_REQUEST,
            WITHDRAW_KEY_MSG,
            ("payload.idempotency_key", "string.min_len"),
        ),
    ),
    (
        "prepare external chain 0",
        (
            lambda c: c.withdraw.prepare_api_key_to_external_chain(
                asset_id=7,
                quantity="1",
                destination_chain_id=0,
                destination_address="0xabc",
                idempotency_key="k",
                deadline_ts_sec=DEADLINE,
                nonce="42",
            ),
            INVALID_DESTINATION_CHAIN,
            CHAIN_MSG,
            None,
        ),
    ),
    (
        "prepare external address empty",
        (
            lambda c: c.withdraw.prepare_api_key_to_external_chain(
                asset_id=7,
                quantity="1",
                destination_chain_id=3,
                destination_address="",
                idempotency_key="k",
                deadline_ts_sec=DEADLINE,
                nonce="42",
            ),
            INVALID_DESTINATION_ADDRESS,
            EXTERNAL_ADDRESS_MSG,
            None,
        ),
    ),
    (
        "prepare external address empty, asset 0",
        (
            lambda c: c.withdraw.prepare_api_key_to_external_chain(
                asset_id=0,
                quantity="1",
                destination_chain_id=3,
                destination_address="",
                idempotency_key="k",
                deadline_ts_sec=DEADLINE,
                nonce="42",
            ),
            INVALID_REQUEST,
            ASSET_0,
            ("payload.asset_id", "uint32.gt"),
        ),
    ),
    (
        "prepare external address empty, amount 0",
        (
            lambda c: c.withdraw.prepare_api_key_to_external_chain(
                asset_id=7,
                quantity="0",
                destination_chain_id=3,
                destination_address="",
                idempotency_key="k",
                deadline_ts_sec=DEADLINE,
                nonce="42",
            ),
            INVALID_AMOUNT,
            AMOUNT_MSG,
            None,
        ),
    ),
]


def _create(quantity: str = "1", key: Any = "k", **kw: Any):
    kw.setdefault("asset_id", 7)
    if not {
        "destination_account_id",
        "destination_subaccount_id",
        "destination_smart_account_address",
    } & set(kw):
        kw["destination_account_id"] = ACCOUNT
    return lambda c: c.internal_transfers.create(quantity=quantity, idempotency_key=key, **kw)


def _leg(**changes: Any) -> InternalTransferLeg:
    fields: dict[str, Any] = {"asset_id": 7, "quantity": "1", "destination_account_id": ACCOUNT}
    fields.update(changes)
    return InternalTransferLeg(**fields)


def _batch(key: Any = "k", *legs: InternalTransferLeg):
    return lambda c: c.internal_transfers.batch_create(legs=list(legs), idempotency_key=key)


TRANSFER_ROWS: list[tuple[str, Row]] = [
    (
        "create without a destination",
        (
            lambda c: c.internal_transfers.create(asset_id=7, quantity="1", idempotency_key="k"),
            INVALID_REQUEST,
            f"create {ONE_DESTINATION}",
            ("destination", "required"),
        ),
    ),
    (
        "create with two destinations",
        (
            _create(destination_account_id=ACCOUNT, destination_subaccount_id=ACCOUNT),
            None,
            f"create {ONE_DESTINATION}",
            None,
        ),
    ),
    (
        "create destination account 0",
        (
            _create(destination_account_id="acc_1"),
            INVALID_REQUEST,
            _zero_id("destination_account_id"),
            ("destination_account_id", "fixed64.gt"),
        ),
    ),
    (
        "create destination account int 0",
        (
            _create(destination_account_id=0),
            INVALID_REQUEST,
            _zero_id("destination_account_id", text=False),
            ("destination_account_id", "fixed64.gt"),
        ),
    ),
    (
        "create destination sub-account 0",
        (
            _create(destination_subaccount_id="acc_1"),
            INVALID_REQUEST,
            _zero_id("destination_subaccount_id"),
            ("destination_subaccount_id", "fixed64.gt"),
        ),
    ),
    (
        "create destination account malformed",
        (
            _create(destination_account_id=MALFORMED),
            INVALID_DESTINATION,
            _malformed_id("destination_account_id"),
            None,
        ),
    ),
    (
        "create idempotency_key empty",
        (_create(key=""), INVALID_REQUEST, CREATE_KEY_MSG, ("idempotency_key", "string.min_len")),
    ),
    ("create idempotency_key blank", (_create(key="  "), INVALID_REQUEST, CREATE_KEY_MSG, None)),
    (
        "create idempotency_key too long",
        (
            _create(key=LONG_KEY),
            INVALID_REQUEST,
            CREATE_KEY_LENGTH,
            ("idempotency_key", "string.max_len"),
        ),
    ),
    ("create amount 0", (_create("0"), INVALID_AMOUNT, AMOUNT_MSG, None)),
    (
        "create sub-account malformed",
        (_create(sub_account_id=MALFORMED), INVALID_SUBACCOUNT_ID, SUB_MALFORMED, None),
    ),
    (
        "create sub-account 0",
        (_create(sub_account_id="acc_1"), None, SUB_ZERO, None),
    ),
    ("create asset 0", (_create(asset_id=0), INVALID_REQUEST, ASSET_0, ("asset_id", "uint32.gt"))),
    (
        "create idempotency_key empty, amount 0",
        (
            _create("0", key=""),
            INVALID_REQUEST,
            CREATE_KEY_MSG,
            ("idempotency_key", "string.min_len"),
        ),
    ),
    (
        "create destination account 0, idempotency_key blank",
        (
            _create(key="  ", destination_account_id="acc_1"),
            INVALID_REQUEST,
            _zero_id("destination_account_id"),
            ("destination_account_id", "fixed64.gt"),
        ),
    ),
    (
        "create asset 0, idempotency_key empty",
        (_create(key="", asset_id=0), INVALID_REQUEST, ASSET_0, ("asset_id", "uint32.gt")),
    ),
    (
        "create with two destinations, idempotency_key empty",
        (
            _create(key="", destination_account_id=ACCOUNT, destination_subaccount_id=ACCOUNT),
            None,
            f"create {ONE_DESTINATION}",
            None,
        ),
    ),
    (
        "create sub-account malformed, idempotency_key blank",
        (_create(key="  ", sub_account_id=MALFORMED), INVALID_SUBACCOUNT_ID, SUB_MALFORMED, None),
    ),
    (
        "create sub-account 0, idempotency_key empty",
        (
            _create(key="", sub_account_id="acc_1"),
            INVALID_REQUEST,
            CREATE_KEY_MSG,
            ("idempotency_key", "string.min_len"),
        ),
    ),
    (
        "create idempotency_key blank, amount 0",
        (_create("0", key="  "), INVALID_REQUEST, CREATE_KEY_MSG, None),
    ),
    (
        "create amount 0, destination account malformed",
        (_create("0", destination_account_id=MALFORMED), INVALID_AMOUNT, AMOUNT_MSG, None),
    ),
    (
        "create address empty",
        (
            _create(destination_smart_account_address=""),
            INVALID_REQUEST,
            EMPTY_ADDRESS,
            ("destination_smart_account_address", "string.min_len"),
        ),
    ),
    (
        "create address empty, idempotency_key empty",
        (
            _create(key="", destination_smart_account_address=""),
            INVALID_REQUEST,
            EMPTY_ADDRESS,
            ("destination_smart_account_address", "string.min_len"),
        ),
    ),
    (
        "create address blank",
        (_create(destination_smart_account_address="  "), INVALID_DESTINATION, BLANK_ADDRESS, None),
    ),
    (
        "create address blank, amount 0",
        (_create("0", destination_smart_account_address="  "), INVALID_AMOUNT, AMOUNT_MSG, None),
    ),
    (
        "create address blank, idempotency_key empty",
        (
            _create(key="", destination_smart_account_address=" "),
            INVALID_REQUEST,
            CREATE_KEY_MSG,
            ("idempotency_key", "string.min_len"),
        ),
    ),
    (
        "create destination account a bool",
        (
            _create(destination_account_id=True),
            None,
            DEST_BOOL,
            None,
        ),
    ),
    (
        "create destination account above uint64, idempotency_key empty",
        (
            _create(key="", destination_account_id=2**64),
            None,
            "destination_account_id exceeds uint64 range",
            None,
        ),
    ),
    (
        "batch of no legs",
        (
            _batch("k"),
            INVALID_REQUEST,
            "batch_create takes at least 1 leg; got 0",
            ("legs", "repeated.min_items"),
        ),
    ),
    (
        "batch leg asset 0",
        (
            _batch("k", _leg(asset_id=0)),
            INVALID_REQUEST,
            f"legs[0]: {ASSET_0}",
            ("legs[0].asset_id", "uint32.gt"),
        ),
    ),
    (
        "batch leg without a destination",
        (
            _batch("k", _leg(destination_account_id=None)),
            INVALID_REQUEST,
            f"legs[0] {ONE_DESTINATION}",
            ("legs[0].destination", "required"),
        ),
    ),
    (
        "batch leg amount 0",
        (_batch("k", _leg(quantity="0")), INVALID_AMOUNT, f"legs[0]: {AMOUNT_MSG}", None),
    ),
    (
        "batch idempotency_key empty",
        (_batch("", _leg()), INVALID_REQUEST, BATCH_KEY_MSG, ("idempotency_key", "string.min_len")),
    ),
    (
        "batch idempotency_key too long",
        (
            _batch(LONG_KEY, _leg()),
            INVALID_REQUEST,
            BATCH_KEY_MSG,
            ("idempotency_key", "string.max_len"),
        ),
    ),
    ("batch idempotency_key blank", (_batch("  ", _leg()), INVALID_REQUEST, BATCH_BLANK_KEY, None)),
    (
        "batch idempotency_key empty, leg asset 0",
        (
            _batch("", _leg(asset_id=0)),
            INVALID_REQUEST,
            f"legs[0]: {ASSET_0}",
            ("legs[0].asset_id", "uint32.gt"),
        ),
    ),
    (
        "batch leg asset 0 and without a destination",
        (
            _batch("k", _leg(asset_id=0, destination_account_id=None)),
            INVALID_REQUEST,
            f"legs[0] {ONE_DESTINATION}",
            ("legs[0].destination", "required"),
        ),
    ),
    (
        "batch leg amount 0, later leg asset 0",
        (
            _batch("k", _leg(quantity="0"), _leg(asset_id=0)),
            INVALID_REQUEST,
            f"legs[1]: {ASSET_0}",
            ("legs[1].asset_id", "uint32.gt"),
        ),
    ),
    (
        "batch idempotency_key empty, leg amount 0",
        (
            _batch("", _leg(quantity="0")),
            INVALID_REQUEST,
            BATCH_KEY_MSG,
            ("idempotency_key", "string.min_len"),
        ),
    ),
    (
        "batch idempotency_key blank, leg amount 0",
        (_batch("  ", _leg(quantity="0")), INVALID_REQUEST, BATCH_BLANK_KEY, None),
    ),
    (
        "batch leg sub-account malformed",
        (
            _batch("k", _leg(sub_account_id=MALFORMED)),
            INVALID_SUBACCOUNT_ID,
            f"legs[0]: {SUB_MALFORMED}",
            None,
        ),
    ),
    (
        "batch leg destination account 0",
        (
            _batch("k", _leg(destination_account_id="acc_1")),
            INVALID_REQUEST,
            f"legs[0]: {_zero_id('destination_account_id')}",
            ("legs[0].destination_account_id", "fixed64.gt"),
        ),
    ),
    (
        "batch leg destination account malformed",
        (
            _batch("k", _leg(destination_account_id=MALFORMED)),
            INVALID_DESTINATION,
            f"legs[0]: {_malformed_id('destination_account_id')}",
            None,
        ),
    ),
    (
        "batch leg amount 0, later leg sub-account malformed",
        (
            _batch("k", _leg(quantity="0"), _leg(sub_account_id=MALFORMED)),
            INVALID_SUBACCOUNT_ID,
            f"legs[1]: {SUB_MALFORMED}",
            None,
        ),
    ),
    (
        "batch leg address empty",
        (
            _batch("k", _leg(destination_account_id=None, destination_smart_account_address="")),
            INVALID_REQUEST,
            f"legs[0]: {EMPTY_ADDRESS}",
            ("legs[0].destination_smart_account_address", "string.min_len"),
        ),
    ),
    (
        "batch leg address empty, asset 0",
        (
            _batch(
                "k",
                _leg(asset_id=0, destination_account_id=None, destination_smart_account_address=""),
            ),
            INVALID_REQUEST,
            f"legs[0]: {EMPTY_ADDRESS}",
            ("legs[0].destination_smart_account_address", "string.min_len"),
        ),
    ),
    (
        "batch leg address blank",
        (
            _batch("k", _leg(destination_account_id=None, destination_smart_account_address="\t")),
            INVALID_DESTINATION,
            f"legs[0]: {BLANK_ADDRESS}",
            None,
        ),
    ),
    (
        "batch read by key, leg asset 0",
        (
            lambda c: c.internal_transfers.get_batch_by_key(
                idempotency_key="k", legs=[_leg(asset_id=0)]
            ),
            None,
            f"legs[0]: {ASSET_0}",
            None,
        ),
    ),
    (
        "batch abandon matching, leg amount 0",
        (
            lambda c: c.internal_transfers.abandon_batch_matching(
                idempotency_key="k", legs=[_leg(quantity="0")]
            ),
            None,
            f"legs[0]: {AMOUNT_MSG}",
            None,
        ),
    ),
    (
        "batch read request_id empty",
        (
            lambda c: c.internal_transfers.get_batch(request_id=""),
            INVALID_REQUEST,
            REQUEST_ID_MSG,
            ("", "message.oneof"),
        ),
    ),
    (
        "batch read request_id malformed",
        (
            lambda c: c.internal_transfers.get_batch(request_id="abc"),
            INVALID_REQUEST,
            REQUEST_ID_MSG,
            ("request_id", "string.pattern"),
        ),
    ),
    (
        "batch read request_id too long",
        (
            lambda c: c.internal_transfers.get_batch(request_id="1" * 40),
            INVALID_REQUEST,
            REQUEST_ID_MSG,
            ("request_id", "string.max_len"),
        ),
    ),
    (
        "batch read by key empty",
        (
            lambda c: c.internal_transfers.get_batch_by_key(idempotency_key=""),
            INVALID_REQUEST,
            BY_KEY_MSG,
            ("", "message.oneof"),
        ),
    ),
    (
        "batch read by key blank",
        (
            lambda c: c.internal_transfers.get_batch_by_key(idempotency_key="  "),
            INVALID_REQUEST,
            BY_KEY_BLANK,
            None,
        ),
    ),
    (
        "batch read by key too long",
        (
            lambda c: c.internal_transfers.get_batch_by_key(idempotency_key=LONG_KEY),
            INVALID_REQUEST,
            BY_KEY_MSG,
            ("idempotency_key", "string.max_len"),
        ),
    ),
    (
        "batch read by key blank, leg asset 0",
        (
            lambda c: c.internal_transfers.get_batch_by_key(
                idempotency_key=" ", legs=[_leg(asset_id=0)]
            ),
            INVALID_REQUEST,
            BY_KEY_BLANK,
            None,
        ),
    ),
    (
        "batch abandon key empty",
        (
            lambda c: c.internal_transfers.abandon_batch(idempotency_key=""),
            INVALID_REQUEST,
            ABANDON_KEY_MSG,
            ("idempotency_key", "string.min_len"),
        ),
    ),
    (
        "batch abandon key too long",
        (
            lambda c: c.internal_transfers.abandon_batch(idempotency_key=LONG_KEY),
            INVALID_REQUEST,
            ABANDON_KEY_MSG,
            ("idempotency_key", "string.max_len"),
        ),
    ),
    (
        "batch abandon key blank",
        (
            lambda c: c.internal_transfers.abandon_batch(idempotency_key="   "),
            INVALID_REQUEST,
            ABANDON_BLANK,
            None,
        ),
    ),
    (
        "batch abandon matching key blank",
        (
            lambda c: c.internal_transfers.abandon_batch_matching(
                idempotency_key=" \t ", legs=[_leg()]
            ),
            INVALID_REQUEST,
            MATCHING_BLANK,
            None,
        ),
    ),
    (
        "batch abandon matching key blank, leg amount 0",
        (
            lambda c: c.internal_transfers.abandon_batch_matching(
                idempotency_key="  ", legs=[_leg(quantity="0")]
            ),
            INVALID_REQUEST,
            MATCHING_BLANK,
            None,
        ),
    ),
    (
        "batch abandon matching key empty",
        (
            lambda c: c.internal_transfers.abandon_batch_matching(
                idempotency_key="", legs=[_leg()]
            ),
            INVALID_REQUEST,
            MATCHING_KEY_MSG,
            ("idempotency_key", "string.min_len"),
        ),
    ),
]


# The text the server's request validation answers for each violation: the
# message protovalidate writes for a standard rule, or the contract's own for
# a custom one. The exception keeps the SDK's sentence.
SERVER_TEXT: dict[tuple[str, str], str] = {
    ("", "message.oneof"): "one of request_id, idempotency_key must be set",
    ("destination", "required"): "exactly one field is required in oneof",
    ("legs[0].destination", "required"): "exactly one field is required in oneof",
    ("destination_address", "string.min_len"): "must be at least 1 characters",
    ("destination_smart_account_address", "string.min_len"): "must be at least 1 characters",
    ("legs[0].destination_smart_account_address", "string.min_len"): (
        "must be at least 1 characters"
    ),
    ("destination_chain_id", "uint64.gt"): "must be greater than 0",
    ("asset_id", "uint32.gt"): "must be greater than 0",
    ("legs[0].asset_id", "uint32.gt"): "must be greater than 0",
    ("legs[1].asset_id", "uint32.gt"): "must be greater than 0",
    ("destination_account_id", "fixed64.gt"): "must be greater than 0",
    ("destination_subaccount_id", "fixed64.gt"): "must be greater than 0",
    ("legs[0].destination_account_id", "fixed64.gt"): "must be greater than 0",
    ("idempotency_key", "string.min_len"): "must be at least 1 characters",
    ("idempotency_key", "string.max_len"): "must be at most 128 characters",
    ("legs", "repeated.min_items"): "must contain at least 1 item(s)",
    ("payload", "required"): "value is required",
    ("payload.action", "required"): "value is required",
    ("payload.action", "enum.defined_only"): "value must be one of the defined enum values",
    ("payload.asset_id", "uint32.gt"): "must be greater than 0",
    ("payload.amount_e18", "required"): "value is required",
    ("payload.deadline_ts_sec", "uint64.gt"): "must be greater than 0",
    ("payload.nonce", "required"): "value is required",
    ("payload.idempotency_key", "string.min_len"): "must be at least 1 characters",
    ("payload_signature", "bytes.min_len"): "must be at least 1 bytes",
    ("request_id", "string.max_len"): "must be at most 39 characters",
    ("request_id", "string.pattern"): "does not match regex pattern `^[1-9][0-9]*$`",
}


def _assert_refusal(
    refusal: PolyesterValidationError,
    code: str | None,
    message: str,
    violation: tuple[str, str] | None,
) -> None:
    got = [(v.field_path, v.rule_id, v.message) for v in refusal.violations]
    want = [] if violation is None else [(*violation, SERVER_TEXT[violation])]
    assert (refusal.code, str(refusal), got) == (code, message, want)


@pytest.mark.parametrize(
    ("send", "code", "message", "violation"),
    [row for _, row in WITHDRAW_ROWS + TRANSFER_ROWS],
    ids=[name for name, _ in WITHDRAW_ROWS + TRANSFER_ROWS],
)
async def test_a_withdraw_or_transfer_refusal_carries_the_apis_code_and_sends_nothing(
    httpserver: HTTPServer,
    send: Callable[[AsyncPolyester], Any],
    code: str | None,
    message: str,
    violation: tuple[str, str] | None,
) -> None:
    seen: list[Request] = []

    def handler(request: Request) -> Response:
        seen.append(request)
        return Response("{}", status=500, content_type="application/json")

    httpserver.expect_request("").respond_with_handler(handler)
    client = AsyncPolyester(
        api_url=httpserver.url_for("").rstrip("/"),
        api_key_id=_CREDS.key_id,
        api_private_key=_CREDS.private_key,
        hydrate_catalogs=False,
    )
    async with client:
        with pytest.raises(PolyesterValidationError) as caught:
            result = send(client)
            if hasattr(result, "__await__"):
                await result

    _assert_refusal(caught.value, code, message, violation)
    assert seen == []


def _payload(**changes: Any) -> withdraw_pb2.TradingWithdrawIntentPayload:
    fields: dict[str, Any] = {
        "action": "to_funding",
        "asset_id": 7,
        "amount": "1",
        "idempotency_key": "k",
        "deadline_ts_sec": DEADLINE,
        "nonce": "42",
    }
    fields.update(changes)
    return trading_withdraw_payload_to_proto(**fields)


@pytest.mark.parametrize(
    ("changes", "code", "message", "violation"),
    [
        (
            {"idempotency_key": ""},
            INVALID_REQUEST,
            WITHDRAW_KEY_MSG,
            ("payload.idempotency_key", "string.min_len"),
        ),
        (
            {"deadline_ts_sec": 0},
            INVALID_REQUEST,
            DEADLINE_0,
            ("payload.deadline_ts_sec", "uint64.gt"),
        ),
        (
            {"deadline_ts_sec": "0"},
            INVALID_REQUEST,
            DEADLINE_0,
            ("payload.deadline_ts_sec", "uint64.gt"),
        ),
        ({"nonce": "0"}, INVALID_REQUEST, NONCE_0, None),
        ({"nonce": 0}, INVALID_REQUEST, NONCE_0, None),
        ({"nonce": "x1"}, None, NONCE_X1, None),
        ({"amount": "0"}, INVALID_AMOUNT, AMOUNT_MSG, None),
        ({"amount": "abc"}, None, "amount must be a valid decimal string", None),
        ({"action": "sideways"}, None, "unknown trading withdraw action: sideways", None),
        ({"asset_id": 0}, INVALID_REQUEST, ASSET_0, ("payload.asset_id", "uint32.gt")),
        (
            {"action": "to_external_chain", "destination_address": "0xabc"},
            INVALID_DESTINATION_CHAIN,
            CHAIN_MSG,
            None,
        ),
        (
            {"idempotency_key": "", "deadline_ts_sec": 0},
            INVALID_REQUEST,
            DEADLINE_0,
            ("payload.deadline_ts_sec", "uint64.gt"),
        ),
        (
            {"nonce": "0", "deadline_ts_sec": 0},
            INVALID_REQUEST,
            DEADLINE_0,
            ("payload.deadline_ts_sec", "uint64.gt"),
        ),
        (
            {"amount": "0", "deadline_ts_sec": 0},
            INVALID_REQUEST,
            DEADLINE_0,
            ("payload.deadline_ts_sec", "uint64.gt"),
        ),
        ({"amount": "0", "nonce": "0"}, INVALID_AMOUNT, AMOUNT_MSG, None),
        (
            {"amount": "0", "idempotency_key": ""},
            INVALID_REQUEST,
            WITHDRAW_KEY_MSG,
            ("payload.idempotency_key", "string.min_len"),
        ),
        (
            {"asset_id": 0, "deadline_ts_sec": 0},
            INVALID_REQUEST,
            ASSET_0,
            ("payload.asset_id", "uint32.gt"),
        ),
        (
            {"action": "to_external_chain", "amount": "0"},
            INVALID_DESTINATION_CHAIN,
            CHAIN_MSG,
            None,
        ),
        (
            {"action": "to_external_chain", "asset_id": 0},
            INVALID_REQUEST,
            ASSET_0,
            ("payload.asset_id", "uint32.gt"),
        ),
        ({"nonce": "x1", "idempotency_key": ""}, None, NONCE_X1, None),
        (
            {"action": "sideways", "amount": "0", "idempotency_key": "", "deadline_ts_sec": 0},
            None,
            "unknown trading withdraw action: sideways",
            None,
        ),
    ],
    ids=[
        "idempotency_key empty",
        "deadline_ts_sec 0",
        "deadline_ts_sec '0'",
        "nonce '0'",
        "nonce 0",
        "nonce not decimal digits",
        "amount 0",
        "amount malformed",
        "action label",
        "asset_id 0",
        "external destination_chain_id 0",
        "idempotency_key empty and deadline_ts_sec 0",
        "nonce 0 and deadline_ts_sec 0",
        "amount 0 and deadline_ts_sec 0",
        "amount 0 and nonce 0",
        "amount 0 and idempotency_key empty",
        "asset_id 0 and deadline_ts_sec 0",
        "external destination_chain_id 0 and amount 0",
        "external destination_chain_id 0 and asset_id 0",
        "nonce not decimal digits and idempotency_key empty",
        "action label, amount 0, idempotency_key empty and deadline_ts_sec 0",
    ],
)
def test_a_withdraw_payload_refusal_carries_the_apis_code(
    changes: dict[str, Any], code: str | None, message: str, violation: tuple[str, str] | None
) -> None:
    with pytest.raises(PolyesterValidationError) as caught:
        _payload(**changes)
    _assert_refusal(caught.value, code, message, violation)


def _prepared(edit: Callable[[withdraw_pb2.CreateTradingWithdrawRequest], None]) -> None:
    request = withdraw_pb2.CreateTradingWithdrawRequest(
        payload=_payload(), payload_signature=bytes(64)
    )
    edit(request)
    PreparedTradingWithdraw.from_request_bytes(request.SerializeToString())


def _set(**fields: Any) -> Callable[[withdraw_pb2.CreateTradingWithdrawRequest], None]:
    def edit(request: withdraw_pb2.CreateTradingWithdrawRequest) -> None:
        for name, value in fields.items():
            if name == "payload_signature":
                request.payload_signature = value
            elif name in ("amount_e18", "nonce") and value is None:
                request.payload.ClearField(name)
            elif name in ("amount_e18", "nonce"):
                getattr(request.payload, name).hi, getattr(request.payload, name).lo = 0, value
            elif name == "payload":
                request.ClearField("payload")
            else:
                setattr(request.payload, name, value)

    return edit


PREPARED_ASSET = "prepared withdraw request has invalid asset_id"
PREPARED_AMOUNT = "prepared withdraw request has invalid amount_e18"
PREPARED_DEADLINE = "prepared withdraw request has invalid deadline_ts_sec"
PREPARED_NONCE = "prepared withdraw request has invalid nonce"
PREPARED_KEY = "prepared withdraw request is missing idempotency_key"
PREPARED_ACTION = "prepared withdraw request has unknown action"
PREPARED_SIG = "prepared withdraw request is missing payload_signature"
PREPARED_EXTERNAL_CHAIN = "prepared external withdraw has invalid destination_chain_id"
PREPARED_EXTERNAL_ADDRESS = "prepared external withdraw is missing destination_address"


@pytest.mark.parametrize(
    ("edit", "code", "message", "violation"),
    [
        (
            _set(payload=None),
            INVALID_REQUEST,
            "prepared withdraw request is missing payload",
            ("payload", "required"),
        ),
        (
            _set(payload_signature=b""),
            INVALID_REQUEST,
            PREPARED_SIG,
            ("payload_signature", "bytes.min_len"),
        ),
        (_set(action=0), INVALID_REQUEST, PREPARED_ACTION, ("payload.action", "required")),
        (_set(action=9), INVALID_REQUEST, PREPARED_ACTION, ("payload.action", "enum.defined_only")),
        (_set(asset_id=0), INVALID_REQUEST, PREPARED_ASSET, ("payload.asset_id", "uint32.gt")),
        (
            _set(amount_e18=None),
            INVALID_REQUEST,
            PREPARED_AMOUNT,
            ("payload.amount_e18", "required"),
        ),
        (
            _set(deadline_ts_sec=0),
            INVALID_REQUEST,
            PREPARED_DEADLINE,
            ("payload.deadline_ts_sec", "uint64.gt"),
        ),
        (_set(nonce=None), INVALID_REQUEST, PREPARED_NONCE, ("payload.nonce", "required")),
        (
            _set(idempotency_key=""),
            INVALID_REQUEST,
            PREPARED_KEY,
            ("payload.idempotency_key", "string.min_len"),
        ),
        (_set(amount_e18=0), INVALID_AMOUNT, PREPARED_AMOUNT, None),
        (_set(nonce=0), INVALID_REQUEST, PREPARED_NONCE, None),
        (
            _set(destination_chain_id=5),
            INVALID_DESTINATION_CHAIN,
            "prepared funding withdraw must have destination_chain_id=0",
            None,
        ),
        (
            _set(action=withdraw_pb2.TO_EXTERNAL_CHAIN),
            INVALID_DESTINATION_CHAIN,
            PREPARED_EXTERNAL_CHAIN,
            None,
        ),
        (
            _set(action=withdraw_pb2.TO_EXTERNAL_CHAIN, destination_chain_id=3),
            INVALID_DESTINATION_ADDRESS,
            PREPARED_EXTERNAL_ADDRESS,
            None,
        ),
        (
            _set(action=withdraw_pb2.TO_EXTERNAL_CHAIN, destination_chain_id=3, amount_e18=0),
            INVALID_AMOUNT,
            PREPARED_AMOUNT,
            None,
        ),
        (
            _set(payload_signature=b"", asset_id=0),
            INVALID_REQUEST,
            PREPARED_ASSET,
            ("payload.asset_id", "uint32.gt"),
        ),
        (
            _set(nonce=0, deadline_ts_sec=0),
            INVALID_REQUEST,
            PREPARED_DEADLINE,
            ("payload.deadline_ts_sec", "uint64.gt"),
        ),
        (
            _set(amount_e18=0, idempotency_key=""),
            INVALID_REQUEST,
            PREPARED_KEY,
            ("payload.idempotency_key", "string.min_len"),
        ),
        (_set(amount_e18=0, nonce=0), INVALID_AMOUNT, PREPARED_AMOUNT, None),
    ],
    ids=[
        "without a payload",
        "without a signature",
        "action unspecified",
        "action undefined",
        "asset 0",
        "amount missing",
        "deadline 0",
        "nonce missing",
        "idempotency_key empty",
        "amount 0",
        "nonce 0",
        "funding with a chain",
        "external chain 0",
        "external without an address",
        "external without an address, amount 0",
        "without a signature, asset 0",
        "nonce 0, deadline 0",
        "amount 0, idempotency_key empty",
        "amount 0, nonce 0",
    ],
)
def test_a_restored_withdraw_refusal_carries_the_apis_code(
    edit: Callable[[withdraw_pb2.CreateTradingWithdrawRequest], None],
    code: str | None,
    message: str,
    violation: tuple[str, str] | None,
) -> None:
    with pytest.raises(PolyesterValidationError) as caught:
        _prepared(edit)
    _assert_refusal(caught.value, code, message, violation)


# The server's answer to a schema refusal: its request validation's
# buf.validate.Violations first, then whatever the service's error
# interceptor added.


def _buf_violation(rule: str, message: str, *path: str | tuple[str, int]) -> validate_pb2.Violation:
    elements = []
    for element in path:
        if isinstance(element, tuple):
            elements.append(validate_pb2.FieldPathElement(field_name=element[0], index=element[1]))
        else:
            elements.append(validate_pb2.FieldPathElement(field_name=element))
    violation = validate_pb2.Violation(rule_id=rule, message=message)
    if elements:
        violation.field.CopyFrom(validate_pb2.FieldPath(elements=elements))
    return violation


def _answer(*details: Any, code: Code = Code.INVALID_ARGUMENT) -> Any:
    return map_connect_error(ConnectError(code, "validation error", details=list(details)))


KEY_VIOLATION = _buf_violation(
    "string.min_len", "must be at least 1 characters", "payload", "idempotency_key"
)
LEG_VIOLATION = _buf_violation("uint32.gt", "must be greater than 0", ("legs", 0), "asset_id")
TIMEOUT_VIOLATION = _buf_violation(
    "cancel_all_after.timeout_range", "timeout_sec must be 0 or between 10 and 120"
)
TRIGGER_ID_VIOLATION = _buf_violation(
    "string.min_len", "must be at least 1 characters", "client_trigger_id"
)


def _violations(error: Any) -> list[tuple[str, str, str]]:
    return [(v.field_path, v.rule_id, v.message) for v in error.violations]


def test_a_withdraw_schema_answer_reads_the_service_code_with_the_request_violations() -> None:
    error = _answer(
        validate_pb2.Violations(violations=[KEY_VIOLATION]),
        withdraw_pb2.ErrorDetail(code=withdraw_pb2.ERROR_CODE_INVALID_REQUEST),
    )
    assert type(error) is PolyesterWithdrawError
    assert error.code == INVALID_REQUEST
    assert _violations(error) == [
        ("payload.idempotency_key", "string.min_len", "must be at least 1 characters")
    ]


def test_a_transfer_schema_answer_reads_the_service_code_with_the_request_violations() -> None:
    error = _answer(
        validate_pb2.Violations(violations=[LEG_VIOLATION]),
        transfer_pb2.ErrorDetail(code=transfer_pb2.ERROR_CODE_INVALID_REQUEST),
    )
    assert type(error) is PolyesterApiError
    assert error.code == INVALID_REQUEST
    assert _violations(error) == [("legs[0].asset_id", "uint32.gt", "must be greater than 0")]


def test_an_orders_detail_keeps_its_own_violations() -> None:
    detail = orders_pb2.ErrorDetail(
        code=orders_pb2.ERROR_CODE_VALIDATION_ERROR,
        violations=[
            orders_pb2.FieldViolation(
                field_path="timeout_sec",
                rule_id="cancel_all_after.timeout_range",
                message="timeout_sec must be 0 or between 10 and 120",
            )
        ],
    )
    error = _answer(validate_pb2.Violations(violations=[TIMEOUT_VIOLATION]), detail)
    assert error.code == "ERROR_CODE_VALIDATION_ERROR"
    assert _violations(error) == [
        (
            "timeout_sec",
            "cancel_all_after.timeout_range",
            "timeout_sec must be 0 or between 10 and 120",
        )
    ]


def test_an_orders_detail_without_violations_takes_the_request_violations() -> None:
    error = _answer(
        validate_pb2.Violations(violations=[TRIGGER_ID_VIOLATION]),
        orders_pb2.ErrorDetail(code=orders_pb2.ERROR_CODE_CLIENT_TRIGGER_ID_INVALID),
    )
    assert error.code == "ERROR_CODE_CLIENT_TRIGGER_ID_INVALID"
    assert _violations(error) == [
        ("client_trigger_id", "string.min_len", "must be at least 1 characters")
    ]


def test_request_violations_alone_read_invalid_argument_with_them() -> None:
    error = _answer(validate_pb2.Violations(violations=[LEG_VIOLATION]))
    assert type(error) is PolyesterApiError
    assert error.code == "invalid_argument"
    assert _violations(error) == [("legs[0].asset_id", "uint32.gt", "must be greater than 0")]


def test_request_violations_with_a_code_0_detail_read_invalid_argument_with_them() -> None:
    error = _answer(
        validate_pb2.Violations(violations=[LEG_VIOLATION]),
        transfer_pb2.ErrorDetail(code=transfer_pb2.ERROR_CODE_UNSPECIFIED),
    )
    assert type(error) is PolyesterApiError
    assert error.code == "invalid_argument"
    assert _violations(error) == [("legs[0].asset_id", "uint32.gt", "must be greater than 0")]


def test_a_service_detail_alone_reads_as_before() -> None:
    error = _answer(withdraw_pb2.ErrorDetail(code=withdraw_pb2.ERROR_CODE_INVALID_AMOUNT))
    assert type(error) is PolyesterWithdrawError
    assert (error.code, error.violations) == (INVALID_AMOUNT, [])
    error = _answer(transfer_pb2.ErrorDetail(code=transfer_pb2.ERROR_CODE_INVALID_DESTINATION))
    assert type(error) is PolyesterApiError
    assert (error.code, error.violations) == (INVALID_DESTINATION, [])


def test_a_map_key_subscript_is_named_as_protovalidate_names_it() -> None:
    violation = validate_pb2.Violation(
        rule_id="string.min_len",
        message="m",
        field=validate_pb2.FieldPath(
            elements=[validate_pb2.FieldPathElement(field_name="labels", string_key="a b")]
        ),
    )
    error = _answer(validate_pb2.Violations(violations=[violation]))
    assert _violations(error) == [('labels["a b"]', "string.min_len", "m")]


def test_an_unavailable_answer_keeps_its_class_behind_request_violations() -> None:
    error = _answer(
        validate_pb2.Violations(violations=[LEG_VIOLATION]),
        transfer_pb2.ErrorDetail(code=transfer_pb2.ERROR_CODE_INVALID_REQUEST),
        code=Code.UNAVAILABLE,
    )
    assert not isinstance(error, PolyesterValidationError)
    assert error.code == INVALID_REQUEST


def test_the_sync_client_refuses_with_the_same_code(httpserver: HTTPServer) -> None:
    from polyester import Polyester

    seen: list[Request] = []

    def handler(request: Request) -> Response:
        seen.append(request)
        return Response("{}", status=500, content_type="application/json")

    httpserver.expect_request("").respond_with_handler(handler)
    with Polyester(
        api_url=httpserver.url_for("").rstrip("/"),
        api_key_id=_CREDS.key_id,
        api_private_key=_CREDS.private_key,
        hydrate_catalogs=False,
    ) as client:
        with pytest.raises(PolyesterValidationError) as transfer:
            client.internal_transfers.create(
                asset_id=7, quantity="1", idempotency_key="", destination_account_id=ACCOUNT
            )
        with pytest.raises(PolyesterValidationError) as withdraw:
            client.withdraw.create_to_funding(
                asset_id=7,
                quantity="0",
                payload_signature=SIGNATURE,
                idempotency_key="k",
                nonce="42",
                deadline_ts_sec=DEADLINE,
            )
    _assert_refusal(
        transfer.value, INVALID_REQUEST, CREATE_KEY_MSG, ("idempotency_key", "string.min_len")
    )
    _assert_refusal(withdraw.value, INVALID_AMOUNT, AMOUNT_MSG, None)
    assert seen == []


@pytest.mark.parametrize(
    ("sub", "wire"),
    [
        (None, 0),
        (42, 42),
        (format_public_id("account", 42), 42),
        ({"subaccountId": format_public_id("account", 42)}, 42),
        ("main", 0),
    ],
    ids=["none", "int", "public ID", "account dict", "main"],
)
async def test_a_held_sub_account_is_sent_as_given(
    httpserver: HTTPServer, sub: Any, wire: int
) -> None:
    bodies: list[bytes] = []

    def handler(request: Request) -> Response:
        bodies.append(request.get_data())
        return Response("{}", status=500, content_type="application/json")

    httpserver.expect_request("").respond_with_handler(handler)
    client = AsyncPolyester(
        api_url=httpserver.url_for("").rstrip("/"),
        api_key_id=_CREDS.key_id,
        api_private_key=_CREDS.private_key,
        hydrate_catalogs=False,
    )
    # The wallet withdraw is session-only, refused before sending when signed
    # with an API key: both requests are captured from a client that is not.
    without_api_key_signing(client._transport)
    scope: dict[str, Any] = (
        {"account": sub} if isinstance(sub, (dict, str)) else {"sub_account_id": sub}
    )
    async with client:
        with pytest.raises(PolyesterError):  # the test server answers 500
            await client.internal_transfers.create(
                asset_id=7,
                quantity="1",
                idempotency_key="k",
                destination_account_id=ACCOUNT,
                **scope,
            )
        with pytest.raises(PolyesterError):
            await client.withdraw.create_wallet_trading_withdraw(
                action="to_funding",
                asset_id=7,
                amount="1",
                idempotency_key="k",
                payload_signature=SIGNATURE,
                signer_wallet=WALLET,
                deadline_ts_sec=DEADLINE,
                nonce="42",
                **scope,
            )
    transfer = transfer_pb2.CreateInternalTransferRequest.FromString(bodies[0])
    wallet = withdraw_pb2.CreateWalletTradingWithdrawRequest.FromString(bodies[-1])
    assert (transfer.subaccount_id, wallet.subaccount_id) == (wire, wire)


FUNDING_CHAIN = "destination_chain_id must be omitted for trading to funding withdrawals"


@pytest.mark.parametrize(
    ("changes", "code", "message", "violation"),
    [
        ({"destination_chain_id": 5}, INVALID_DESTINATION_CHAIN, FUNDING_CHAIN, None),
        (
            {"destination_chain_id": 5, "amount": "0"},
            INVALID_DESTINATION_CHAIN,
            FUNDING_CHAIN,
            None,
        ),
        ({"destination_chain_id": 5, "nonce": "0"}, INVALID_DESTINATION_CHAIN, FUNDING_CHAIN, None),
        (
            {"destination_chain_id": 5, "asset_id": 0},
            INVALID_REQUEST,
            ASSET_0,
            ("payload.asset_id", "uint32.gt"),
        ),
        (
            {"destination_chain_id": 5, "idempotency_key": ""},
            INVALID_REQUEST,
            WITHDRAW_KEY_MSG,
            ("payload.idempotency_key", "string.min_len"),
        ),
    ],
    ids=[
        "funding with a chain",
        "funding with a chain, amount 0",
        "funding with a chain, nonce 0",
        "funding with a chain, asset_id 0",
        "funding with a chain, idempotency_key empty",
    ],
)
def test_a_funding_payload_naming_a_chain_is_refused_first_in_the_handler(
    changes: dict[str, Any], code: str | None, message: str, violation: tuple[str, str] | None
) -> None:
    with pytest.raises(PolyesterValidationError) as caught:
        _payload(**changes)
    _assert_refusal(caught.value, code, message, violation)


@pytest.mark.parametrize(
    ("send", "code", "message"),
    [
        (_wallet(destination_chain_id=5), INVALID_DESTINATION_CHAIN, FUNDING_CHAIN),
        (_wallet(quantity="0", destination_chain_id=5), INVALID_DESTINATION_CHAIN, FUNDING_CHAIN),
        (_wallet(sub=MALFORMED, destination_chain_id=5), INVALID_SUBACCOUNT_ID, SUB_MALFORMED),
    ],
    ids=[
        "wallet funding with a chain",
        "wallet funding with a chain, amount 0",
        "wallet funding with a chain, sub-account malformed",
    ],
)
async def test_a_wallet_funding_withdraw_naming_a_chain_is_not_sent(
    httpserver: HTTPServer, send: Callable[[AsyncPolyester], Any], code: str, message: str
) -> None:
    await test_a_withdraw_or_transfer_refusal_carries_the_apis_code_and_sends_nothing(
        httpserver, send, code, message, None
    )


def test_a_code_0_orders_detail_keeps_its_own_violations_over_the_request_violations() -> None:
    detail = orders_pb2.ErrorDetail(
        violations=[
            orders_pb2.FieldViolation(
                field_path="order.base_qty_scaled", rule_id="int64.gt", message="qty"
            )
        ],
    )
    error = _answer(validate_pb2.Violations(violations=[TRIGGER_ID_VIOLATION]), detail)
    assert error.code == "invalid_argument"
    assert _violations(error) == [("order.base_qty_scaled", "int64.gt", "qty")]


@pytest.mark.parametrize(
    "code", [Code.FAILED_PRECONDITION, Code.NOT_FOUND, Code.ALREADY_EXISTS], ids=lambda c: c.value
)
def test_request_violations_stay_off_an_answer_other_than_invalid_argument(code: Code) -> None:
    alone = _answer(validate_pb2.Violations(violations=[LEG_VIOLATION]), code=code)
    assert alone.violations == []
    coded = _answer(
        validate_pb2.Violations(violations=[LEG_VIOLATION]),
        transfer_pb2.ErrorDetail(code=transfer_pb2.ERROR_CODE_INVALID_REQUEST),
        code=code,
    )
    assert coded.violations == []


SIGNER_WALLET_PATTERN = "^0x[0-9a-fA-F]{40}$"
SIGNER_WALLET_MSG = f"signer_wallet must match {SIGNER_WALLET_PATTERN}"
# protovalidate's own text for the rule, as the API answers it.
SIGNER_WALLET_VIOLATION = f"does not match regex pattern `{SIGNER_WALLET_PATTERN}`"


@pytest.mark.parametrize(
    ("send", "code", "message", "violation"),
    [
        (
            _wallet(wallet="0x1"),
            INVALID_REQUEST,
            SIGNER_WALLET_MSG,
            ("signer_wallet", "string.pattern"),
        ),
        (
            _wallet(wallet="0X" + "ab" * 20),
            INVALID_REQUEST,
            SIGNER_WALLET_MSG,
            ("signer_wallet", "string.pattern"),
        ),
        (
            _wallet(wallet=""),
            INVALID_REQUEST,
            SIGNER_WALLET_MSG,
            ("signer_wallet", "string.pattern"),
        ),
        (
            _wallet(wallet="0x" + "ab" * 20 + "\n"),
            INVALID_REQUEST,
            SIGNER_WALLET_MSG,
            ("signer_wallet", "string.pattern"),
        ),
        (
            _wallet(quantity="0", wallet="0x1"),
            INVALID_REQUEST,
            SIGNER_WALLET_MSG,
            ("signer_wallet", "string.pattern"),
        ),
        (
            _wallet(b"", wallet="0x1"),
            INVALID_REQUEST,
            SIGNER_WALLET_MSG,
            ("signer_wallet", "string.pattern"),
        ),
        (
            _wallet(destination_chain_id=5, wallet="0x1"),
            INVALID_REQUEST,
            SIGNER_WALLET_MSG,
            ("signer_wallet", "string.pattern"),
        ),
        (
            _wallet(sub="acc_1", wallet="0x1"),
            INVALID_REQUEST,
            SIGNER_WALLET_MSG,
            ("signer_wallet", "string.pattern"),
        ),
        (
            _wallet(sub=MALFORMED, wallet="0x1"),
            INVALID_REQUEST,
            SIGNER_WALLET_MSG,
            ("signer_wallet", "string.pattern"),
        ),
        (
            _wallet(idempotency_key="", wallet="0x1"),
            INVALID_REQUEST,
            WITHDRAW_KEY_MSG,
            ("payload.idempotency_key", "string.min_len"),
        ),
        (_wallet(nonce="x1", wallet="0x1"), None, NONCE_X1, None),
        (_wallet(wallet=None), None, "signer_wallet must be a string", None),
        (
            _wallet(idempotency_key="", wallet=None),
            None,
            "signer_wallet must be a string",
            None,
        ),
    ],
    ids=[
        "signer_wallet 0x1",
        "signer_wallet 0X prefix",
        "signer_wallet empty",
        "signer_wallet with a trailing newline",
        "signer_wallet 0x1, amount 0",
        "signer_wallet 0x1, signature empty",
        "signer_wallet 0x1, funding naming a chain",
        "signer_wallet 0x1, sub-account 0",
        "signer_wallet 0x1, sub-account malformed",
        "signer_wallet 0x1, idempotency_key empty",
        "signer_wallet 0x1, nonce not decimal digits",
        "signer_wallet None",
        "signer_wallet None, idempotency_key empty",
    ],
)
async def test_a_malformed_signer_wallet_is_refused_at_its_schema_rank(
    httpserver: HTTPServer,
    send: Callable[[AsyncPolyester], Any],
    code: str | None,
    message: str,
    violation: tuple[str, str] | None,
) -> None:
    seen: list[Request] = []

    def handler(request: Request) -> Response:
        seen.append(request)
        return Response("{}", status=500, content_type="application/json")

    httpserver.expect_request("").respond_with_handler(handler)
    client = AsyncPolyester(
        api_url=httpserver.url_for("").rstrip("/"),
        api_key_id=_CREDS.key_id,
        api_private_key=_CREDS.private_key,
        hydrate_catalogs=False,
    )
    async with client:
        with pytest.raises(PolyesterValidationError) as caught:
            await send(client)
    refusal = caught.value
    got = [(v.field_path, v.rule_id, v.message) for v in refusal.violations]
    if violation == ("signer_wallet", "string.pattern"):
        # The violation carries the API's text; the error, the SDK's sentence.
        want = [(*violation, SIGNER_WALLET_VIOLATION)]
    else:
        want = [] if violation is None else [(*violation, SERVER_TEXT[violation])]
    assert (refusal.code, str(refusal), got) == (code, message, want)
    assert seen == []


@pytest.mark.parametrize("wallet", ["0x" + "ab" * 20, "0x" + "AB" * 20, "0x" + "0F" * 20])
async def test_a_well_formed_signer_wallet_is_sent_as_given(
    httpserver: HTTPServer, wallet: str
) -> None:
    bodies: list[bytes] = []

    def handler(request: Request) -> Response:
        bodies.append(request.get_data())
        return Response("{}", status=500, content_type="application/json")

    httpserver.expect_request("").respond_with_handler(handler)
    client = AsyncPolyester(
        api_url=httpserver.url_for("").rstrip("/"),
        api_key_id=_CREDS.key_id,
        api_private_key=_CREDS.private_key,
        hydrate_catalogs=False,
    )
    # Session-only: captured from a client that does not sign it with an API key.
    without_api_key_signing(client._transport)
    async with client:
        with pytest.raises(PolyesterError):  # the test server answers 500
            await _wallet(wallet=wallet)(client)
    sent = withdraw_pb2.CreateWalletTradingWithdrawRequest.FromString(bodies[0])
    assert sent.signer_wallet == wallet
