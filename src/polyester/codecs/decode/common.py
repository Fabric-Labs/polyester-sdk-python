from __future__ import annotations

from google.protobuf.message import Message

from polyester._wire import protobuf_to_public_dict
from polyester.codecs.public_id import id_text
from polyester.errors import PolyesterResponseContractError
from polyester.models import ApiData


def api_data_from_proto(msg) -> ApiData:
    return ApiData(raw=protobuf_to_public_dict(msg))


def require_id(operation: str, field: str, value: int | str) -> None:
    """Refuse a reply whose required public ID is 0 (or ``""`` for a string ID).

    0 and ``""`` are the proto defaults of an absent field: the reply breaks the
    response contract, and the call may have applied, so the caller must not
    keep ``"0"`` or ``""`` as the ID of what it read or changed.
    """
    if not value:
        raise PolyesterResponseContractError(operation, f"missing {field}")


def require_result_count(operation: str, results: int, items: int) -> None:
    """Refuse a batch reply without exactly one result per requested item: its
    results are matched to the items by position, and the call may have
    applied."""
    if results != items:
        raise PolyesterResponseContractError(
            operation,
            "batch response has a result count that does not match the request: "
            f"results={results} items={items}",
        )


def required_id_text(operation: str, msg: Message, field: str, name: str | None = None) -> str:
    """``msg.<field>``, a required public ID, as its public ID, checked as the
    SDK shows it: one that names none (0, ``""``, or ``"0"`` for a 128-bit ID
    sent as decimal text) is refused as :func:`require_id` refuses it,
    naming ``name`` (``field`` by default)."""
    text = id_text(msg, field)
    require_id(operation, name or field, text)
    return text
