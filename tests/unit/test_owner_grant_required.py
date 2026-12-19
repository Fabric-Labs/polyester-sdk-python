"""AUTH_OWNER_GRANT_REQUIRED (83): a policy or key change only the account owner
may make, such as copying a policy's actions to another policy or key as a
caller that is not the owner, or to a key that is not a standard key. It is
final for the request: never retryable, and never an unknown outcome at the
status the contract answers it with (ConnectRPC permission_denied, HTTP 403)."""

from __future__ import annotations

import pytest
from connectrpc.code import Code
from connectrpc.errors import ConnectError

import polyester
from polyester import AUTH_OWNER_GRANT_REQUIRED, auth_error_code
from polyester._wire import map_connect_error
from polyester.errors import (
    PolyesterApiError,
    PolyesterAuthError,
    is_retryable_error,
    mutation_outcome_unknown,
)
from polyester.gen.auth.v1 import auth_pb2
from tests.unit.test_typed_codes_are_definite import _answer


def test_the_code_is_named_and_exported() -> None:
    assert auth_pb2.AuthErrorCode.Name(83) == AUTH_OWNER_GRANT_REQUIRED
    assert polyester.errors.AUTH_OWNER_GRANT_REQUIRED == AUTH_OWNER_GRANT_REQUIRED
    assert "AUTH_OWNER_GRANT_REQUIRED" in polyester.__all__


@pytest.mark.parametrize(
    "code", [Code.PERMISSION_DENIED, Code.FAILED_PRECONDITION, Code.UNAVAILABLE]
)
def test_a_connect_auth_detail_is_a_final_refusal(code: Code) -> None:
    detail = auth_pb2.AuthErrorDetail(
        code=auth_pb2.AUTH_OWNER_GRANT_REQUIRED, message="only the owner may grant it"
    )
    mapped = map_connect_error(ConnectError(code, "owner grant required", details=[detail]))
    assert isinstance(mapped, PolyesterApiError), mapped
    assert mapped.code == AUTH_OWNER_GRANT_REQUIRED
    assert auth_error_code(mapped) == AUTH_OWNER_GRANT_REQUIRED
    assert not is_retryable_error(mapped)
    assert not mutation_outcome_unknown(mapped)


@pytest.mark.parametrize("content_type", ["application/problem+json", "application/json"])
async def test_a_rest_403_is_a_final_refusal(httpserver, content_type: str) -> None:
    mapped = await _answer(
        httpserver,
        "auth.v1.PolicyService/SetApiKeyPolicy",
        403,
        {
            "status": 403,
            "code": AUTH_OWNER_GRANT_REQUIRED,
            "title": "Owner Grant Required",
            "detail": "only the owner may grant it",
        },
        content_type=content_type,
    )
    assert isinstance(mapped, PolyesterAuthError), mapped
    assert mapped.code == AUTH_OWNER_GRANT_REQUIRED
    assert not is_retryable_error(mapped)
    assert not mutation_outcome_unknown(mapped)
