"""A guard signer batch's actions are refused locally as the API refuses them.

``guard_signer.batch_sign_protected_actions`` refuses, before sending:

- ``actions`` that is no list of actions (a string, bytes, one mapping, a
  number or ``None``): refused whole, with no code, never one character or
  key at a time;
- fewer than 1 or more than 20 actions: the contract's
  ``repeated.min_items`` / ``repeated.max_items`` on ``actions``, code
  ``invalid_argument`` as the API answers it, the violation carrying
  protovalidate's own text;
- an action without an ``action`` (missing, ``None`` or the unspecified
  value): the contract's ``required`` on ``actions[i].action``, code
  ``invalid_argument``, named ``actions[i]: ``, never a ``KeyError``.

A mistake the request cannot carry comes first, then the list's own rules,
then each action's in order, all before the sub-account.
"""

from __future__ import annotations

from typing import Any
from unittest.mock import MagicMock, patch

import pytest

from polyester import Polyester
from polyester.errors import PolyesterValidationError
from polyester.services.guard_signer import AsyncGuardSignerService

ACTION: dict[str, Any] = {
    "action": "funding_add_external_whitelist",
    "external_polychain_chain_id": 137,
    "external_addresses": ["0x" + "ab" * 20],
}
# protovalidate v1.3.0's native texts (native_repeated.go), as the API sends
# them: no "value " prefix, unlike the rules' CEL expressions.
MIN_ITEMS = "must contain at least 1 item(s)"
MAX_ITEMS = "must contain no more than 20 item(s)"
REQUIRED = "value is required"


class _Capture:
    """Stands in for the unary call: records each request and answers nothing."""

    def __init__(self) -> None:
        self.requests: list[Any] = []

    async def __call__(self, _transport, _client, _call, request, _decoder, **_kw) -> None:
        self.requests.append(request)


async def _call(**kwargs: Any) -> tuple[PolyesterValidationError | None, list[Any]]:
    capture = _Capture()
    service = AsyncGuardSignerService(MagicMock(), None)
    with patch("polyester.services.guard_signer.unary_auth_decoded", capture):
        try:
            await service.batch_sign_protected_actions(**kwargs)
        except PolyesterValidationError as exc:
            return exc, capture.requests
    return None, capture.requests


def _reading(refused: PolyesterValidationError | None) -> tuple[object, ...]:
    assert refused is not None
    assert type(refused) is PolyesterValidationError
    return (
        str(refused),
        refused.code,
        [(v.field_path, v.rule_id, v.message) for v in refused.violations],
    )


@pytest.mark.asyncio
@pytest.mark.parametrize(
    "actions",
    ["funding_add_external_whitelist", "", b"ab", ACTION, None, 5],
    ids=["str", "empty-str", "bytes", "one-mapping", "None", "int"],
)
async def test_actions_that_are_no_list_are_refused_whole(actions: object) -> None:
    refused, sent = await _call(actions=actions)
    assert _reading(refused) == (
        f"actions must be a list of action mappings, not {type(actions).__name__}",
        None,
        [],
    )
    assert sent == []


@pytest.mark.asyncio
async def test_no_action_is_refused_by_the_contract_min_items() -> None:
    refused, sent = await _call(actions=[])
    assert _reading(refused) == (
        "batch_sign_protected_actions requires at least one action",
        "invalid_argument",
        [("actions", "repeated.min_items", MIN_ITEMS)],
    )
    assert sent == []


@pytest.mark.asyncio
async def test_more_than_twenty_actions_are_refused_by_the_contract_max_items() -> None:
    refused, sent = await _call(actions=[ACTION] * 21)
    assert _reading(refused) == (
        "batch_sign_protected_actions accepts at most 20 actions; received 21",
        "invalid_argument",
        [("actions", "repeated.max_items", MAX_ITEMS)],
    )
    assert sent == []


@pytest.mark.asyncio
@pytest.mark.parametrize("count", [1, 20])
async def test_one_to_twenty_actions_are_sent_control(count: int) -> None:
    refused, sent = await _call(actions=tuple([ACTION] * count))
    assert refused is None
    [request] = sent
    assert len(request.actions) == count


@pytest.mark.asyncio
@pytest.mark.parametrize(
    "action",
    [
        {k: v for k, v in ACTION.items() if k != "action"},
        {**ACTION, "action": None},
        {**ACTION, "action": "unspecified"},
        {**ACTION, "action": "PROTECTED_ACTION_UNSPECIFIED"},
        {**ACTION, "action": ""},
        {**ACTION, "action": "  "},
    ],
    ids=["missing", "None", "unspecified", "enum-name-unspecified", "empty", "blank"],
)
@pytest.mark.parametrize("index", [0, 1])
async def test_an_action_without_an_action_is_refused_by_the_contract_required(
    action: dict[str, Any], index: int
) -> None:
    refused, sent = await _call(actions=[ACTION] * index + [action])
    assert _reading(refused) == (
        f"actions[{index}]: action is required",
        "invalid_argument",
        [(f"actions[{index}].action", "required", REQUIRED)],
    )
    assert sent == []


@pytest.mark.asyncio
async def test_a_mistake_the_request_cannot_carry_comes_first() -> None:
    # An unknown label can't be sent at all: before the list's rules and a
    # missing action.
    unknown = {**ACTION, "action": "no_such_action"}
    missing = {k: v for k, v in ACTION.items() if k != "action"}
    refused, _ = await _call(actions=[missing, *([ACTION] * 19), unknown])
    assert _reading(refused) == ("Unknown protected action: no_such_action", None, [])


@pytest.mark.asyncio
async def test_the_list_s_rules_come_before_each_action_s() -> None:
    # One refusal lists every violation in the server's order: the list's
    # bounds, then each action's; its message names the first.
    missing = {k: v for k, v in ACTION.items() if k != "action"}
    refused, _ = await _call(actions=[missing, *([ACTION] * 20)])
    assert _reading(refused) == (
        "batch_sign_protected_actions accepts at most 20 actions; received 21",
        "invalid_argument",
        [
            ("actions", "repeated.max_items", MAX_ITEMS),
            ("actions[0].action", "required", REQUIRED),
        ],
    )


@pytest.mark.asyncio
async def test_every_action_without_an_action_is_listed_by_index() -> None:
    missing = {k: v for k, v in ACTION.items() if k != "action"}
    refused, sent = await _call(actions=[missing, ACTION, {**ACTION, "action": ""}])
    assert _reading(refused) == (
        "actions[0]: action is required",
        "invalid_argument",
        [
            ("actions[0].action", "required", REQUIRED),
            ("actions[2].action", "required", REQUIRED),
        ],
    )
    assert sent == []


@pytest.mark.asyncio
async def test_the_first_action_without_an_action_comes_before_the_sub_account() -> None:
    missing = {k: v for k, v in ACTION.items() if k != "action"}
    refused, sent = await _call(actions=[ACTION, missing, missing], sub_account_id=0)
    assert _reading(refused) == (
        "actions[1]: action is required",
        "invalid_argument",
        [
            ("actions[1].action", "required", REQUIRED),
            ("actions[2].action", "required", REQUIRED),
        ],
    )
    assert sent == []


def test_the_sync_client_refuses_them_alike_and_sends_nothing() -> None:
    capture = _Capture()
    with (
        patch("polyester.services.guard_signer.unary_auth_decoded", capture),
        Polyester(api_url="http://127.0.0.1:9", hydrate_catalogs=False) as client,
    ):
        for actions, violations in (
            ("abc", []),
            ([], [("actions", "repeated.min_items", MIN_ITEMS)]),
            ([{"external_addresses": []}], [("actions[0].action", "required", REQUIRED)]),
        ):
            with pytest.raises(PolyesterValidationError) as refused:
                client.guard_signer.batch_sign_protected_actions(actions=actions)  # type: ignore[arg-type]
            assert [
                (v.field_path, v.rule_id, v.message) for v in refused.value.violations
            ] == violations
    assert capture.requests == []
