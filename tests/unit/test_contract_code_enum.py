"""``code_enum`` and ``detail_code`` read a coded error detail's ``code``: its
enum from the descriptor and its number from the message."""

from __future__ import annotations

import pytest

from polyester._contract_codes import SERVICE_ERROR_DETAILS, code_enum, detail_code
from polyester.gen.auth.v1 import auth_pb2
from polyester.gen.orders.v1 import orders_pb2


@pytest.mark.parametrize("detail", SERVICE_ERROR_DETAILS, ids=lambda d: d.DESCRIPTOR.full_name)
def test_each_service_detail_has_its_code_enum(detail: type) -> None:
    enum = code_enum(detail)
    assert enum is detail.DESCRIPTOR.fields_by_name["code"].enum_type
    # The class and an instance name the same enum.
    assert code_enum(detail()) is enum


def test_the_code_is_the_messages_number() -> None:
    detail = orders_pb2.ErrorDetail(code=orders_pb2.ERROR_CODE_RATE_LIMIT_EXCEEDED)
    assert detail_code(detail) == orders_pb2.ERROR_CODE_RATE_LIMIT_EXCEEDED
    # A number the enum does not define yet is read as sent.
    assert detail_code(auth_pb2.AuthErrorDetail(code=9999)) == 9999


def test_a_code_that_is_not_an_enum_is_refused() -> None:
    # A batch cancel item's code is not a detail's enum.
    with pytest.raises(TypeError, match=r"orders\.v1\.BatchCancelResultItem\.code"):
        code_enum(orders_pb2.BatchCancelResultItem)
