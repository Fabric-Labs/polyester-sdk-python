from __future__ import annotations

from polyester.codecs.ledger_amounts import LEDGER_SCALE
from polyester.codecs.public_id import id_text
from polyester.errors import PolyesterResponseContractError
from polyester.gen.transfer.v1 import internal_transfer_pb2
from polyester.models import (
    InternalTransferBatchLegResult,
    InternalTransferBatchResult,
    InternalTransferResult,
    ResolvedDestination,
)
from polyester.types.money import AssetAmount, QuantityDomain


def _u128_scaled(msg) -> int:
    if msg is None:
        return 0
    return (int(getattr(msg, "hi", 0) or 0) << 64) + int(getattr(msg, "lo", 0) or 0)


_INTERNAL_TRANSFER_STATUS_LABELS = {
    internal_transfer_pb2.INTERNAL_TRANSFER_STATUS_UNSPECIFIED: "",
    internal_transfer_pb2.INTERNAL_TRANSFER_STATUS_ACCEPTED: "accepted",
    internal_transfer_pb2.INTERNAL_TRANSFER_STATUS_REJECTED: "rejected",
    internal_transfer_pb2.INTERNAL_TRANSFER_STATUS_FAILED: "failed",
}


def _internal_transfer_status_label(value: int) -> str:
    label = _INTERNAL_TRANSFER_STATUS_LABELS.get(value)  # type: ignore[call-overload]
    return f"UNKNOWN({value})" if label is None else label


def _resolved_destination(
    msg: internal_transfer_pb2.CreateInternalTransferResponse
    | internal_transfer_pb2.InternalTransferBatchLegResult,
) -> ResolvedDestination | None:
    """The destination the server resolved; ``None`` when it sent none."""
    if not msg.HasField("destination"):
        return None
    return ResolvedDestination(
        root_account_id=id_text(msg.destination, "root_account_id"),
        account_id=id_text(msg.destination, "account_id"),
        smart_account_address=msg.destination.smart_account_address,
    )


def internal_transfer_from_proto(
    msg: internal_transfer_pb2.CreateInternalTransferResponse,
) -> InternalTransferResult:
    transfer_id = id_text(msg, "transfer_id")
    if not msg.request_id.strip() or not transfer_id.strip():
        raise PolyesterResponseContractError(
            "CreateInternalTransfer", "missing request_id or transfer_id"
        )
    return InternalTransferResult(
        request_id=msg.request_id,
        transfer_id=transfer_id,
        asset_id=int(msg.asset_id),
        asset_code=msg.asset_code,
        quantity=AssetAmount.from_scaled(
            _u128_scaled(msg.amount_e18) if msg.HasField("amount_e18") else 0,
            scale=LEDGER_SCALE,
            domain=QuantityDomain.LEDGER_E18,
            asset_id=int(msg.asset_id),
        ),
        status=_internal_transfer_status_label(int(msg.status)),
        flow_id=msg.flow_id,
        destination=_resolved_destination(msg),
        accepted_ts_ns=int(msg.accepted_at_ts_ns) or None,
    )


_BATCH_STATUS_LABELS = {
    internal_transfer_pb2.BATCH_REFUSED: "refused",
    internal_transfer_pb2.BATCH_PROCESSING: "processing",
    internal_transfer_pb2.BATCH_ACCEPTED: "accepted",
}

_LEG_STATUS_LABELS = {
    internal_transfer_pb2.LEG_PROCESSING: "processing",
    internal_transfer_pb2.LEG_CREDITED: "credited",
    internal_transfer_pb2.LEG_NOT_MOVED: "not_moved",
}

# The only leg status each batch status admits: a batch moves as one.
_LEG_STATUS_OF_BATCH = {
    "refused": "not_moved",
    "processing": "processing",
    "accepted": "credited",
}


def transfer_error_label(code: int) -> str:
    """A ``transfer.v1.ErrorCode`` as a lowercase label without its prefix
    (``"insufficient_funds"``); "" when unspecified, ``UNKNOWN_ERROR_CODE(n)``
    for a code this SDK does not know."""
    if code == 0:
        return ""
    try:
        name = internal_transfer_pb2.ErrorCode.Name(code)
    except ValueError:
        return f"UNKNOWN_ERROR_CODE({code})"
    return name.removeprefix("ERROR_CODE_").lower()


def _batch_leg_from_proto(
    msg: internal_transfer_pb2.InternalTransferBatchLegResult, *, operation: str
) -> InternalTransferBatchLegResult:
    status = _LEG_STATUS_LABELS.get(msg.status)  # type: ignore[call-overload]
    if status is None:
        raise PolyesterResponseContractError(
            operation, f"leg {msg.leg_index} has no known status ({int(msg.status)})"
        )
    # Checked as shown: "0" names no transfer, as "" does. An unmoved leg of
    # a refused batch may name none.
    transfer_id = id_text(msg, "transfer_id")
    if status in ("processing", "credited") and not transfer_id:
        raise PolyesterResponseContractError(
            operation, f"{status} leg {msg.leg_index} is missing transfer_id"
        )
    # The contract sets a leg's lifecycle flow and credit time once it is
    # credited: a credited leg without them is not a receipt of a credit.
    if status == "credited" and not msg.flow_id:
        raise PolyesterResponseContractError(
            operation, f"credited leg {msg.leg_index} is missing flow_id"
        )
    if status == "credited" and not msg.credited_at_ts_ns:
        raise PolyesterResponseContractError(
            operation, f"credited leg {msg.leg_index} is missing credited_at_ts_ns"
        )
    asset_id = int(msg.asset_id)
    return InternalTransferBatchLegResult(
        leg_index=int(msg.leg_index),
        status=status,
        transfer_id=transfer_id,
        flow_id=msg.flow_id,
        credited_at_ts_ns=int(msg.credited_at_ts_ns) or None,
        asset_id=asset_id,
        asset_code=msg.asset_code,
        quantity=AssetAmount.from_scaled(
            _u128_scaled(msg.amount_e18) if msg.HasField("amount_e18") else 0,
            scale=LEDGER_SCALE,
            domain=QuantityDomain.LEDGER_E18,
            asset_id=asset_id,
        ),
        destination=_resolved_destination(msg),
        error_code=transfer_error_label(int(msg.error_code)),
        error_message=msg.error_message,
    )


def internal_transfer_batch_from_proto(
    msg: internal_transfer_pb2.BatchCreateInternalTransfersResponse
    | internal_transfer_pb2.GetInternalTransferBatchResponse
    | internal_transfer_pb2.AbandonInternalTransferBatchResponse,
    *,
    leg_count: int | None = None,
    request_id: str | None = None,
    operation: str = "BatchCreateInternalTransfers",
) -> InternalTransferBatchResult:
    """Decode a batch answer, from a create of ``leg_count`` legs or a read
    of the batch ``request_id``.

    It must name a known batch status and carry its ``request_id`` unless
    refused (a read must answer the batch it named), answer every requested
    leg once in request order, give a processing or credited leg its
    ``transfer_id`` and a credited leg its ``flow_id`` and
    ``credited_at_ts_ns``, and give every leg the one status its batch
    status admits: ``"credited"`` for an accepted batch, ``"processing"`` for
    a processing one and ``"not_moved"`` for a refused one.
    """
    status = _BATCH_STATUS_LABELS.get(msg.status)  # type: ignore[call-overload]
    if status is None:
        raise PolyesterResponseContractError(
            operation, f"no known batch status ({int(msg.status)})"
        )
    if status != "refused" and not msg.request_id:
        raise PolyesterResponseContractError(operation, f"{status} batch is missing request_id")
    if request_id is not None and msg.request_id != request_id:
        raise PolyesterResponseContractError(
            operation, f"answered batch {msg.request_id!r} for {request_id!r}"
        )
    if leg_count is not None and len(msg.legs) != leg_count:
        raise PolyesterResponseContractError(
            operation, f"answered {len(msg.legs)} legs for {leg_count} requested"
        )
    if not msg.legs:
        raise PolyesterResponseContractError(operation, "batch has no legs")
    for index, leg in enumerate(msg.legs):
        if leg.leg_index != index:
            raise PolyesterResponseContractError(
                operation, f"leg {index} answered as leg_index {leg.leg_index}"
            )
    legs = [_batch_leg_from_proto(leg, operation=operation) for leg in msg.legs]
    expected = _LEG_STATUS_OF_BATCH[status]
    for result in legs:
        if result.status != expected:
            raise PolyesterResponseContractError(
                operation, f"{status} batch has a {result.status} leg {result.leg_index}"
            )
    return InternalTransferBatchResult(request_id=msg.request_id, status=status, legs=legs)


def internal_transfer_batch_from_abandon(
    msg: internal_transfer_pb2.AbandonInternalTransferBatchResponse,
) -> InternalTransferBatchResult:
    """Decode an ``AbandonInternalTransferBatch`` answer.

    ``BATCH_ABANDONED`` is status ``"abandoned"`` with no ``request_id`` and
    no legs: nothing moved under the key and nothing ever will. Any other
    answer is the batch submitted under the key, checked as
    :func:`internal_transfer_batch_from_proto` checks a read. An abandoned
    answer with a ``request_id`` or legs breaks the contract.
    """
    operation = "AbandonInternalTransferBatch"
    if msg.status != internal_transfer_pb2.BATCH_ABANDONED:
        return internal_transfer_batch_from_proto(msg, operation=operation)
    if msg.request_id or msg.legs:
        raise PolyesterResponseContractError(
            operation,
            f"abandoned batch has request_id {msg.request_id!r} and {len(msg.legs)} legs",
        )
    return InternalTransferBatchResult(status="abandoned", legs=[])


def internal_transfer_batch_from_get_by_key(
    msg: internal_transfer_pb2.GetInternalTransferBatchResponse,
) -> InternalTransferBatchResult:
    """Decode a ``GetInternalTransferBatch`` answer to a read by idempotency
    key.

    ``BATCH_ABANDONED`` is status ``"abandoned"`` with no ``request_id``, no
    legs and no fingerprint. Any other answer is the batch stored under the
    key, checked as :func:`internal_transfer_batch_from_proto` checks a read,
    with the stored request's 32-byte ``request_hash``. Anything else breaks
    the contract.
    """
    operation = "GetInternalTransferBatch"
    if msg.status == internal_transfer_pb2.BATCH_ABANDONED:
        if msg.request_id or msg.legs or msg.request_hash:
            raise PolyesterResponseContractError(
                operation,
                f"abandoned batch has request_id {msg.request_id!r}, {len(msg.legs)} legs "
                f"and a {len(msg.request_hash)}-byte request_hash",
            )
        return InternalTransferBatchResult(status="abandoned", legs=[])
    result = internal_transfer_batch_from_proto(msg, operation=operation)
    if len(msg.request_hash) != 32:
        raise PolyesterResponseContractError(
            operation,
            f"batch read by key has a {len(msg.request_hash)}-byte request_hash, not 32",
        )
    result.request_hash = bytes(msg.request_hash)
    return result
