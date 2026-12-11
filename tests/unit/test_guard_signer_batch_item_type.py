"""A guard signer batch action that is not a mapping is refused, named under its index.

``guard_signer.batch_sign_protected_actions`` takes one mapping per action.
Any other value (``5``, ``None``, a string, a list) raises
``PolyesterValidationError`` with no code, named ``actions[i]: ``, as a batch
order item that is no item is refused. It never escapes as ``AttributeError``.
The first such action is refused before any action's own fields and before
the sub-account, and nothing is sent.
"""

from __future__ import annotations

from types import MappingProxyType
from typing import Any
from unittest.mock import MagicMock, patch

import pytest

from polyester import Polyester
from polyester.errors import PolyesterValidationError
from polyester.models import ClientOrderId
from polyester.services.guard_signer import AsyncGuardSignerService

ACTION: dict[str, Any] = {
    "action": "funding_add_external_whitelist",
    "external_polychain_chain_id": 137,
    "external_addresses": ["0x" + "ab" * 20],
}
TYPES = "a dict"
NOT_ITEMS: list[tuple[object, str]] = [
    (5, "int"),
    (None, "NoneType"),
    ("x", "str"),
    (True, "bool"),
    ([ACTION], "list"),
    (("action",), "tuple"),
    (ClientOrderId("c-1"), "ClientOrderId"),
]


class _Capture:
    """Stands in for the unary call: records each request and answers nothing."""

    def __init__(self) -> None:
        self.requests: list[Any] = []

    async def __call__(self, _transport, _client, _call, request, _decoder, **_kw) -> None:
        self.requests.append(request)


async def _refusal(**kwargs: Any) -> PolyesterValidationError:
    capture = _Capture()
    service = AsyncGuardSignerService(MagicMock(), None)
    with (
        patch("polyester.services.guard_signer.unary_auth_decoded", capture),
        pytest.raises(PolyesterValidationError) as refused,
    ):
        await service.batch_sign_protected_actions(**kwargs)
    assert capture.requests == []
    assert type(refused.value) is PolyesterValidationError
    assert refused.value.code is None
    assert refused.value.violations == []
    return refused.value


def _message(index: int, type_name: str) -> str:
    return (
        f"actions[{index}]: each batch sign protected actions item must be {TYPES}, not {type_name}"
    )


@pytest.mark.asyncio
@pytest.mark.parametrize(("value", "type_name"), NOT_ITEMS)
@pytest.mark.parametrize("index", [0, 1, 3])
async def test_an_action_that_is_not_a_mapping_is_refused_under_its_index(
    value: object, type_name: str, index: int
) -> None:
    refused = await _refusal(actions=[ACTION] * index + [value])
    assert str(refused) == _message(index, type_name)


@pytest.mark.asyncio
async def test_the_first_such_action_comes_before_any_action_s_fields_and_the_sub_account() -> None:
    # An earlier action's unknown label and own scope, and a sub-account of 0,
    # all wait: the request cannot be built.
    refused = await _refusal(
        actions=[{"action": "no_such_action"}, {**ACTION, "sub_account_id": "x"}, None, 5],
        sub_account_id=0,
    )
    assert str(refused) == _message(2, "NoneType")


@pytest.mark.asyncio
async def test_a_mapping_that_is_not_a_dict_is_an_action_control() -> None:
    capture = _Capture()
    service = AsyncGuardSignerService(MagicMock(), None)
    with patch("polyester.services.guard_signer.unary_auth_decoded", capture):
        await service.batch_sign_protected_actions(actions=[MappingProxyType(ACTION)])  # type: ignore[list-item]
    [request] = capture.requests
    assert request.actions[0].args.HasField("external_whitelist")


def test_the_sync_client_refuses_it_and_sends_nothing() -> None:
    capture = _Capture()
    with (
        patch("polyester.services.guard_signer.unary_auth_decoded", capture),
        Polyester(api_url="http://127.0.0.1:9", hydrate_catalogs=False) as client,
        pytest.raises(PolyesterValidationError) as refused,
    ):
        client.guard_signer.batch_sign_protected_actions(actions=[ACTION, 5])  # type: ignore[list-item]
    assert (str(refused.value), refused.value.code) == (_message(1, "int"), None)
    assert capture.requests == []
