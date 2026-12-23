"""``ListSubaccountsResponse.subaccount_limit``: how many sub-accounts the main
account may create, and how many count against that, on ``sub_accounts.list``."""

from __future__ import annotations

import pytest

from polyester.codecs.decode.sub_accounts import subaccounts_list_from_proto
from polyester.gen.auth.v1 import subaccounts_pb2
from polyester.models import SubAccountLimit


@pytest.mark.parametrize(
    ("limit", "used"),
    [
        (10, 4),
        (3, 5),  # The limit can fall below used.
        (0, 0),  # A sent message of zeros is still a limit.
    ],
)
def test_list_reads_the_limit_and_used(limit: int, used: int) -> None:
    msg = subaccounts_pb2.ListSubaccountsResponse(
        subaccount_limit=subaccounts_pb2.SubaccountLimit(limit=limit, used=used)
    )
    assert subaccounts_list_from_proto(msg).subaccount_limit == SubAccountLimit(
        limit=limit, used=used
    )


def test_an_absent_limit_reads_as_none() -> None:
    """The server leaves it out for a sub-account-scoped API key and while the
    limit cannot be read: never a limit of 0."""
    msg = subaccounts_pb2.ListSubaccountsResponse(total_created=2)
    assert subaccounts_list_from_proto(msg).subaccount_limit is None
