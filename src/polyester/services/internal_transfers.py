from __future__ import annotations

import re
from collections.abc import Mapping, Sequence
from decimal import Decimal
from typing import Any

from polyester.catalogs import CatalogManager
from polyester.codecs.contract_limits import (
    contract_repeated_items_min,
    contract_string_length,
    contract_string_pattern,
)
from polyester.codecs.decode.internal_transfers import (
    internal_transfer_batch_from_abandon,
    internal_transfer_batch_from_get_by_key,
    internal_transfer_batch_from_proto,
    internal_transfer_from_proto,
)
from polyester.codecs.internal_transfer_hash import internal_transfer_batch_request_hash
from polyester.codecs.refusal_codes import (
    INVALID_AMOUNT,
    INVALID_DESTINATION,
    INVALID_REQUEST,
    INVALID_SUBACCOUNT_ID,
    at_item,
    attempt,
    first_handler,
    first_refusal,
    first_schema,
    first_unsendable,
    handler_refusal,
    item_message,
    item_path,
    nul_refusal,
    raise_first,
    service_schema_refusal,
    uncoded,
)
from polyester.codecs.scalars import UINT32_MAX, exact_integer
from polyester.codecs.withdraw import _zero_integer, str_to_u128_proto
from polyester.errors import (
    PolyesterError,
    PolyesterResponseContractError,
    PolyesterValidationError,
    _is_not_positive,
)
from polyester.gen.transfer.v1.internal_transfer_connect import InternalTransferServiceClient
from polyester.gen.transfer.v1.internal_transfer_pb2 import (
    AbandonInternalTransferBatchRequest,
    BatchCreateInternalTransfersRequest,
    CreateInternalTransferRequest,
    GetInternalTransferBatchRequest,
    GetInternalTransferBatchResponse,
    InternalTransferBatchLeg,
)
from polyester.models import (
    InternalTransferBatchResult,
    InternalTransferLeg,
    InternalTransferResult,
)
from polyester.services._base import BaseService
from polyester.services._generated import unary_auth_decoded
from polyester.services._poll import poll_until_final
from polyester.services._retry import UnavailableRetry, unary_auth_decoded_retry_unavailable
from polyester.services._scope import AccountScope, ScopedSubAccountMixin, read_held_id
from polyester.types.money import AssetAmount

# The fewest legs one BatchCreateInternalTransfers request takes, the length
# of its idempotency key, and the form of a batch request ID, from the
# contract's validation rules. The contract sets no rule on the most legs: the
# server refuses a batch over its documented limits.
BATCH_MIN_LEGS = contract_repeated_items_min(BatchCreateInternalTransfersRequest, "legs")
BATCH_IDEMPOTENCY_KEY_MIN_LEN, BATCH_IDEMPOTENCY_KEY_MAX_LEN = contract_string_length(
    BatchCreateInternalTransfersRequest, "idempotency_key"
)
ABANDON_IDEMPOTENCY_KEY_MIN_LEN, ABANDON_IDEMPOTENCY_KEY_MAX_LEN = contract_string_length(
    AbandonInternalTransferBatchRequest, "idempotency_key"
)
CREATE_IDEMPOTENCY_KEY_MIN_LEN, CREATE_IDEMPOTENCY_KEY_MAX_LEN = contract_string_length(
    CreateInternalTransferRequest, "idempotency_key"
)
BATCH_READ_IDEMPOTENCY_KEY_MAX_LEN = contract_string_length(
    GetInternalTransferBatchRequest, "idempotency_key"
)[1]
BATCH_REQUEST_ID_MIN_LEN, BATCH_REQUEST_ID_MAX_LEN = contract_string_length(
    GetInternalTransferBatchRequest, "request_id"
)
_BATCH_REQUEST_ID_PATTERN = re.compile(
    contract_string_pattern(GetInternalTransferBatchRequest, "request_id")
)
_BATCH_POLL_INITIAL = 0.25
_BATCH_POLL_MAX = 2.0

# GetInternalTransferBatch answers UNAVAILABLE while it cannot verify a source
# sub-account's owner; the contract says to retry with either selector.
BATCH_READ_RETRY = UnavailableRetry()


class AsyncInternalTransfersService(ScopedSubAccountMixin, BaseService):
    def __init__(
        self,
        transport,
        catalogs: CatalogManager,
        default_sub_account_id: str | None,
    ) -> None:
        super().__init__(transport)
        self._catalogs = catalogs
        self._default_sub_account_id = default_sub_account_id

    async def create(
        self,
        *,
        asset_id: int,
        quantity: str | AssetAmount,
        idempotency_key: str,
        account: AccountScope | None = None,
        sub_account_id: str | int | None = None,
        destination_account_id: str | int | None = None,
        destination_subaccount_id: str | int | None = None,
        destination_smart_account_address: str | None = None,
        quantity_scale: int | None = None,
    ) -> InternalTransferResult:
        """Move funds from a Trading account to another, once per
        ``idempotency_key``: a retry with the same key and values is answered
        by the transfer that key holds.

        While :func:`~polyester.errors.mutation_outcome_unknown` is true of the
        error raised, send the same request again with the same key, never a new
        one. When :func:`~polyester.errors.is_idempotency_key_abandoned` is true
        nothing moved under the key and nothing ever will: send the transfer
        again under a new key.

        If a resend with the same key answers ``ERROR_CODE_INSUFFICIENT_FUNDS``
        while an earlier attempt may still be running, treat the outcome as
        unknown: send the same key again or read the transfer, do not switch to
        a new key.
        """
        request = CreateInternalTransferRequest()
        leg = self._transfer_leg(
            request,
            asset_id=asset_id,
            quantity=quantity,
            quantity_scale=quantity_scale,
            account=account,
            sub_account_id=sub_account_id,
            destination_account_id=destination_account_id,
            destination_subaccount_id=destination_subaccount_id,
            destination_smart_account_address=destination_smart_account_address,
            label="create",
            item="",
        )
        key_refusal, blank_refusal = _key_refusals(
            idempotency_key,
            CREATE_IDEMPOTENCY_KEY_MIN_LEN,
            CREATE_IDEMPOTENCY_KEY_MAX_LEN,
            empty="create requires a non-empty idempotency_key reused across retries",
            length=(
                f"create requires an idempotency_key of {CREATE_IDEMPOTENCY_KEY_MIN_LEN} to "
                f"{CREATE_IDEMPOTENCY_KEY_MAX_LEN} characters reused across retries"
            ),
            blank="create requires a non-empty idempotency_key reused across retries",
            request=CreateInternalTransferRequest,
        )
        raise_first(
            first_unsendable(*leg.unsendable(), key_refusal),
            first_schema(*leg.schema(), key_refusal),
            first_handler(leg.sub_account, blank_refusal, *leg.handler()),
        )
        request.idempotency_key = idempotency_key
        return await unary_auth_decoded(
            self._transport,
            InternalTransferServiceClient,
            lambda client, req: client.create_internal_transfer(req),
            request,
            internal_transfer_from_proto,
        )

    async def batch_create(
        self,
        *,
        legs: Sequence[InternalTransferLeg | Mapping[str, Any]],
        idempotency_key: str,
    ) -> InternalTransferBatchResult:
        """Move Trading to Trading transfers together, authorized by one MFA
        check (``BatchCreateInternalTransfers``): every leg is credited, or
        none moves.

        Each leg (an :class:`~polyester.models.InternalTransferLeg`, or a
        mapping of its fields) is checked as ``create`` checks its arguments.
        The server takes at most 500 legs debiting at most 50 distinct source
        account and asset pairs from at most 10 source accounts, each source,
        destination and asset combination once; it refuses a larger batch
        (``ERROR_CODE_BATCH_TOO_MANY_SOURCES`` for too many source accounts).

        The result's ``status`` is ``"accepted"`` (every leg credited),
        ``"refused"`` (nothing moved, and nothing will under this key; the legs
        that caused it carry ``error_code``) or ``"processing"`` (the outcome
        is not known yet and the batch completes on its own: follow it with
        :meth:`wait_batch` or :meth:`get_batch` by its ``request_id``).

        ``idempotency_key`` (1 to 128 characters, sent exactly as given) covers
        the whole batch. A retry with the same key and the same legs in the
        same order returns the batch's current state; different legs under the
        key are refused with ``ERROR_CODE_IDEMPOTENCY_CONFLICT``. A refused
        batch is final for its key: submit a new batch under a new key. A
        server failure (HTTP 5xx) raises an error whose outcome is unknown
        (:func:`~polyester.errors.mutation_outcome_unknown`), with its status,
        ``retry_after`` and code, ``ERROR_CODE_REQUEST_DEADLINE_EXCEEDED``
        included: the batch may or may not have been admitted.
        Send it again with the same ``idempotency_key`` and the same legs,
        which is safe either way: it returns the batch's state, or admits it
        once. A ``RATE_LIMIT_EXCEEDED`` refusal without a retry delay means the
        batch outweighs the account's burst: split it instead of retrying.

        To give the batch up instead, :meth:`abandon_batch` with the key
        answers the batch if one was submitted, or makes sure none ever will
        be. A key that was abandoned is refused with
        :class:`~polyester.errors.PolyesterApiError` for which
        :func:`~polyester.errors.is_idempotency_key_abandoned` is true
        (``ERROR_CODE_IDEMPOTENCY_KEY_ABANDONED``): nothing moved under it, and
        it is not retryable; submit the batch under a new key.
        """
        length = (
            f"batch_create requires an idempotency_key of {BATCH_IDEMPOTENCY_KEY_MIN_LEN} "
            f"to {BATCH_IDEMPOTENCY_KEY_MAX_LEN} characters reused across retries"
        )
        key_refusal, blank_refusal = _key_refusals(
            idempotency_key,
            BATCH_IDEMPOTENCY_KEY_MIN_LEN,
            BATCH_IDEMPOTENCY_KEY_MAX_LEN,
            empty=length,
            length=length,
            blank="batch_create requires an idempotency_key that is not only whitespace",
            request=BatchCreateInternalTransfersRequest,
        )
        request = BatchCreateInternalTransfersRequest()
        refused = self._batch_legs(request, legs, operation="batch_create")
        # The schema checks the legs (field 1) before the key (field 2); the
        # handler reads the key's blank spelling, then every leg's
        # sub-account, then each leg's other checks.
        raise_first(
            first_unsendable(refused.unsendable, key_refusal),
            refused.schema,
            first_schema(key_refusal),
            blank_refusal,
            refused.sub_account,
            refused.handler,
        )
        request.idempotency_key = idempotency_key
        leg_count = len(request.legs)
        try:
            return await unary_auth_decoded(
                self._transport,
                InternalTransferServiceClient,
                lambda client, req: client.batch_create_internal_transfers(req),
                request,
                lambda msg: internal_transfer_batch_from_proto(msg, leg_count=leg_count),
            )
        except PolyesterError as exc:
            # A server failure of a batch may or may not have been admitted, and
            # no answer proves which. Whatever error it maps to, it is an unknown
            # outcome: send the batch again with the same idempotency key and
            # legs, which the contract makes safe either way. A 4xx keeps its
            # own meaning: a genuine 429 throttle stays retryable.
            if exc.status_code is not None and exc.status_code >= 500:
                exc._outcome_known = False
            raise

    def _batch_legs(
        self,
        request: BatchCreateInternalTransfersRequest,
        legs: Sequence[InternalTransferLeg | Mapping[str, Any]],
        *,
        operation: str,
    ) -> _BatchLegRefusals:
        """Fill ``request.legs`` with ``legs``, checked as :meth:`batch_create`
        checks them, and return their refusals."""
        refused = _BatchLegRefusals()
        if isinstance(legs, str | bytes | Mapping) or not isinstance(legs, Sequence):
            refused.unsendable = PolyesterValidationError(
                "legs must be a sequence of InternalTransferLeg"
            )
            return refused
        if len(legs) < BATCH_MIN_LEGS:
            refused.schema = service_schema_refusal(
                f"{operation} takes at least {BATCH_MIN_LEGS} leg; got {len(legs)}",
                "legs",
                "repeated.min_items",
                request=BatchCreateInternalTransfersRequest,
            )
            return refused
        parts: list[_TransferLeg] = []
        for index, raw in enumerate(legs):
            leg, leg_refusal = attempt(_leg, raw, index)
            if leg is None:
                parts.append(_TransferLeg(selection=leg_refusal))
                continue
            parts.append(
                self._transfer_leg(
                    request.legs.add(),
                    asset_id=leg.asset_id,
                    quantity=leg.quantity,
                    quantity_scale=leg.quantity_scale,
                    account=leg.account,  # type: ignore[arg-type]
                    sub_account_id=leg.sub_account_id,
                    destination_account_id=leg.destination_account_id,
                    destination_subaccount_id=leg.destination_subaccount_id,
                    destination_smart_account_address=leg.destination_smart_account_address,
                    label=f"legs[{index}]",
                    item=f"legs[{index}]",
                )
            )
        refused.unsendable = first_unsendable(*(r for p in parts for r in p.unsendable()))
        refused.schema = first_schema(*(r for p in parts for r in p.schema()))
        refused.sub_account = first_handler(*(p.sub_account for p in parts))
        refused.handler = first_handler(*(r for p in parts for r in p.handler()))
        return refused

    async def get_batch(self, *, request_id: str) -> InternalTransferBatchResult:
        """A batch's current outcome and the state of every leg, by the
        ``request_id`` :meth:`batch_create` returned
        (``GetInternalTransferBatch``), answered as the batch was answered.

        It neither submits nor retries the batch and needs no fresh MFA. An
        API key whose policy does not grant ``READ_INTERNAL_TRANSFERS`` is
        refused for every request ID, whether the batch exists or not, with
        :class:`~polyester.errors.PolyesterAuthError` whose ``code`` is
        ``ERROR_CODE_PERMISSION_DENIED`` (ConnectRPC ``permission_denied``),
        its message naming the action to grant: grant it on the key's policy
        rather than treating the batch as unknown. A caller allowed to read
        transfers must be allowed to read those of every source account of the
        batch; any other batch answers ``ERROR_CODE_NOT_FOUND``, as an unknown
        one does. ``request_id`` is the decimal string the batch carries: 1 to
        39 ASCII digits without a leading zero.

        It reads by request ID only, so the answer must echo that ID: one that
        names another batch, or none, raises
        :class:`~polyester.errors.PolyesterResponseContractError`. A batch
        keeps its request ID once it has one, even when it is later refused,
        so this read retrieves that refusal and its per-leg reasons too. A
        batch refused before it received a request ID, and an abandoned key,
        have none and never answer this read: :meth:`get_batch_by_key` reads
        them (:meth:`abandon_batch` with the key also reads an abandoned key,
        ``"abandoned"`` with no ``request_id`` and no legs). A read that
        answers ``unavailable``, for example while a source sub-account's
        owner cannot be verified, is retried for about 2 seconds, then
        raises; a source the caller cannot read answers not found here.
        """
        checked = _batch_request_id(request_id)
        return await unary_auth_decoded_retry_unavailable(
            self._transport,
            InternalTransferServiceClient,
            lambda client, req: client.get_internal_transfer_batch(req),
            GetInternalTransferBatchRequest(request_id=checked),
            lambda msg: internal_transfer_batch_from_proto(
                msg, request_id=checked, operation="GetInternalTransferBatch"
            ),
            policy=BATCH_READ_RETRY,
        )

    async def get_batch_by_key(
        self,
        *,
        idempotency_key: str,
        legs: Sequence[InternalTransferLeg | Mapping[str, Any]] | None = None,
    ) -> InternalTransferBatchResult:
        """Read the batch stored under the idempotency key :meth:`batch_create`
        sent (``GetInternalTransferBatch`` by key), without changing anything:
        for a create whose answer was lost, it reads the batch's outcome as
        :meth:`batch_create` answered it, and the stored request's fingerprint
        in ``request_hash``.

        Unlike :meth:`abandon_batch` it never abandons the key: a key no batch
        was submitted under raises a not-found error
        (:func:`~polyester.errors.is_not_found`, ``ERROR_CODE_NOT_FOUND``), and
        the key stays free. An abandoned key reads ``"abandoned"``, with no
        ``request_id``, legs or ``request_hash``.

        With ``legs``, the legs given to :meth:`batch_create` in the same order,
        it sends their fingerprint
        (:func:`~polyester.codecs.internal_transfer_hash.internal_transfer_batch_request_hash`
        of the legs :meth:`batch_create` sends for them) as
        ``expected_request_hash``: a batch from another request under the key
        raises :class:`~polyester.errors.PolyesterApiError` for which
        :func:`~polyester.errors.is_batch_request_hash_mismatch` is true. Legs
        are refused before sending as :meth:`batch_create` refuses them.
        ``None`` reads the batch unchecked. A checked read whose answer names
        another fingerprint than the one sent raises
        :class:`~polyester.errors.PolyesterResponseContractError`: it never
        answers another request's batch.

        It needs the read permission on every source account of the batch, not
        the move permission, and no MFA. ``idempotency_key`` is 1 to 128
        characters, sent exactly as given.

        It is the only read of a batch refused before it received a request
        ID: that batch reads ``"refused"`` with an empty ``request_id``, its
        legs ``"not_moved"`` with their reasons. A batch refused later keeps
        its request ID, as :meth:`get_batch` reads it. A source the caller
        cannot read answers ``ERROR_CODE_PERMISSION_DENIED`` here, where
        :meth:`get_batch` answers not found. A read that answers
        ``unavailable``, for example while a source sub-account's owner cannot
        be verified, is retried for about 2 seconds, then raises.
        """
        length = (
            "get_batch_by_key requires an idempotency_key of "
            f"{ABANDON_IDEMPOTENCY_KEY_MIN_LEN} to {BATCH_READ_IDEMPOTENCY_KEY_MAX_LEN} "
            "characters, as batch_create sent it"
        )
        # The request names a batch by request_id or by key: an empty key
        # breaks the request's rule that it names one of them.
        key_refusal, blank_refusal = _key_refusals(
            idempotency_key,
            ABANDON_IDEMPOTENCY_KEY_MIN_LEN,
            BATCH_READ_IDEMPOTENCY_KEY_MAX_LEN,
            empty=length,
            length=length,
            blank="get_batch_by_key requires an idempotency_key that is not only whitespace",
            empty_path=("", "message.oneof"),
            request=GetInternalTransferBatchRequest,
        )
        raise_first(key_refusal, blank_refusal)
        request = GetInternalTransferBatchRequest(idempotency_key=idempotency_key)
        expected: bytes | None = None
        if legs is not None:
            create = BatchCreateInternalTransfersRequest(idempotency_key=idempotency_key)
            self._legs_for_fingerprint(create, legs, operation="get_batch_by_key")
            expected = internal_transfer_batch_request_hash(create.legs)
            request.expected_request_hash = expected

        def decode(msg: GetInternalTransferBatchResponse) -> InternalTransferBatchResult:
            result = internal_transfer_batch_from_get_by_key(msg)
            # A checked read answers only the batch of the request it named: a
            # stored batch with another fingerprint is the server's
            # BATCH_REQUEST_HASH_MISMATCH, never an answer.
            if (
                expected is not None
                and result.status != "abandoned"
                and result.request_hash != expected
            ):
                raise PolyesterResponseContractError(
                    "GetInternalTransferBatch",
                    f"checked read answered request_hash {(result.request_hash or b'').hex()}, "
                    f"not the expected {expected.hex()}",
                )
            return result

        return await unary_auth_decoded_retry_unavailable(
            self._transport,
            InternalTransferServiceClient,
            lambda client, req: client.get_internal_transfer_batch(req),
            request,
            decode,
            policy=BATCH_READ_RETRY,
        )

    async def abandon_batch(self, *, idempotency_key: str) -> InternalTransferBatchResult:
        """Make the absence of a batch under an idempotency key final
        (``AbandonInternalTransferBatch``), for example after a
        :meth:`batch_create` whose answer was lost and that may never have
        reached the server.

        If a batch was submitted under the key, it answers that batch's outcome
        (``"accepted"``, ``"processing"`` or ``"refused"``, as
        :meth:`get_batch` reads it) and changes nothing. If there is none, or
        the batch still waits for an MFA proof it needs, it records
        the key as abandoned and answers status ``"abandoned"``, with no
        ``request_id`` and no legs: no funds moved under the key and none ever
        will. Every later :meth:`batch_create` under the key, a retry included,
        is then refused with :class:`~polyester.errors.PolyesterApiError` for
        which :func:`~polyester.errors.is_idempotency_key_abandoned` is true,
        and every later abandon of it answers ``"abandoned"`` again. A create
        and an abandon that race on one key end in exactly one of the two
        outcomes.

        The key is scoped as :meth:`batch_create` scopes it, to the API key.
        The key's policy must grant ``INTERNAL_TRANSFER``, and to answer an
        existing batch also the read permission on every source account of the
        batch, refused as :meth:`get_batch` refuses it. It needs no MFA, as it
        never moves funds, and counts as one batch create against the rate
        limit. Calling it again with the same key is always safe: an error
        whose outcome is unknown
        (:func:`~polyester.errors.mutation_outcome_unknown`, such as a server
        failure or a timeout) is resolved by calling it again with the same
        key. ``idempotency_key`` is 1 to 128 characters, sent exactly as given.
        """
        _check_abandon_key(idempotency_key, "abandon_batch")
        return await unary_auth_decoded(
            self._transport,
            InternalTransferServiceClient,
            lambda client, req: client.abandon_internal_transfer_batch(req),
            AbandonInternalTransferBatchRequest(idempotency_key=idempotency_key),
            internal_transfer_batch_from_abandon,
        )

    async def abandon_batch_matching(
        self,
        *,
        idempotency_key: str,
        legs: Sequence[InternalTransferLeg | Mapping[str, Any]],
    ) -> InternalTransferBatchResult:
        """:meth:`abandon_batch` that acts only on the batch ``legs`` created:
        pass the idempotency key and the legs given to :meth:`batch_create`, in
        the same order.

        It sends the key and the request's fingerprint
        (:func:`~polyester.codecs.internal_transfer_hash.internal_transfer_batch_request_hash`
        of the legs :meth:`batch_create` sends for them) as
        ``expected_request_hash``. If a batch from another request is stored
        under the key, it raises :class:`~polyester.errors.PolyesterApiError`
        for which :func:`~polyester.errors.is_batch_request_hash_mismatch` is
        true (``ERROR_CODE_BATCH_REQUEST_HASH_MISMATCH``): the key and the
        funds are unchanged, and it is not retryable. Otherwise it answers as
        :meth:`abandon_batch` does; a key that is free or already abandoned
        answers ``"abandoned"``. The legs are refused before sending as
        :meth:`batch_create` refuses them, so convert them with the same
        catalogs and default sub-account the create used.
        """
        _check_abandon_key(idempotency_key, "abandon_batch_matching")
        create = BatchCreateInternalTransfersRequest(idempotency_key=idempotency_key)
        self._legs_for_fingerprint(create, legs, operation="abandon_batch_matching")
        request = AbandonInternalTransferBatchRequest(
            idempotency_key=idempotency_key,
            expected_request_hash=internal_transfer_batch_request_hash(create.legs),
        )
        return await unary_auth_decoded(
            self._transport,
            InternalTransferServiceClient,
            lambda client, req: client.abandon_internal_transfer_batch(req),
            request,
            internal_transfer_batch_from_abandon,
        )

    async def wait_batch(
        self, *, request_id: str, timeout: float | None = None
    ) -> InternalTransferBatchResult:
        """Read the batch with :meth:`get_batch` until it is no longer
        ``"processing"``, and return it: ``"accepted"`` or ``"refused"``.

        Reads start 250 ms apart and back off to 2 s. Errors are raised as
        they come. After ``timeout`` seconds (``None`` waits for as long as
        the batch processes), :class:`~polyester.errors.PolyesterTimeoutError`
        is raised: the batch still completes on its own, so read it again
        later. The timeout bounds each read and wait: a read still in flight
        at the deadline is cancelled, and none is returned after it.
        Cancelling the call cancels the wait.
        """
        checked = _batch_request_id(request_id)
        return await poll_until_final(
            lambda: self.get_batch(request_id=checked),
            lambda batch: batch.status != "processing",
            timeout=timeout,
            initial=_BATCH_POLL_INITIAL,
            maximum=_BATCH_POLL_MAX,
            expired=lambda _last: (
                f"internal transfer batch {checked} is still processing; "
                "it completes on its own, so read it again later"
            ),
        )

    def _legs_for_fingerprint(
        self,
        request: BatchCreateInternalTransfersRequest,
        legs: Sequence[InternalTransferLeg | Mapping[str, Any]],
        *,
        operation: str,
    ) -> None:
        """Fill ``request.legs`` as :meth:`batch_create` sends them, for the
        fingerprint a batch read or a matching abandon sends. The server
        never reads these legs, so their refusals carry no code."""
        refused = self._batch_legs(request, legs, operation=operation)
        refusal = first_refusal(
            refused.unsendable, refused.schema, refused.sub_account, refused.handler
        )
        if refusal is not None:
            raise uncoded(refusal)

    def _transfer_leg(
        self,
        target: CreateInternalTransferRequest | InternalTransferBatchLeg,
        *,
        asset_id: int,
        quantity: str | Decimal | AssetAmount,
        quantity_scale: int | None,
        account: AccountScope | None,
        sub_account_id: str | int | None,
        destination_account_id: str | int | None,
        destination_subaccount_id: str | int | None,
        destination_smart_account_address: str | None,
        label: str,
        item: str,
    ) -> _TransferLeg:
        """Set one transfer's asset, exact amount, source and destination on
        ``target``, and return the refusal of each of its mistakes, made as
        the server makes it. ``item`` names the batch leg (``"legs[0]"``) in
        each refusal, ``""`` for a single transfer."""
        leg = _TransferLeg()
        sub_id, selection, sub_refusal = self._handler_sub_account(
            sub_account_id, account=account, malformed_code=INVALID_SUBACCOUNT_ID
        )
        leg.selection = at_item(item, selection)
        leg.sub_account = at_item(item, sub_refusal)
        if sub_id:
            target.subaccount_id = sub_id
        leg.destination = _destination(
            target,
            item=item,
            label=label,
            account_id=destination_account_id,
            subaccount_id=destination_subaccount_id,
            address=destination_smart_account_address,
        )
        resolved_asset_id, asset_refusal = attempt(
            exact_integer, asset_id, "asset_id", min_value=1, max_value=UINT32_MAX
        )
        if asset_refusal is not None and _zero_integer(asset_id, "asset_id"):
            asset_refusal = service_schema_refusal(
                item_message(item, str(asset_refusal)),
                item_path(item, "asset_id"),
                "uint32.gt",
                request=_transfer_request(item),
            )
        leg.asset = at_item(item, asset_refusal)
        if resolved_asset_id is not None:
            target.asset_id = resolved_asset_id
        amount_e18, amount_refusal = attempt(
            str_to_u128_proto, quantity, scale=quantity_scale, asset_id=resolved_asset_id
        )
        if amount_refusal is not None and _is_not_positive(amount_refusal):
            amount_refusal = handler_refusal(amount_refusal, INVALID_AMOUNT)
        leg.amount = at_item(item, amount_refusal)
        if amount_e18 is not None:
            target.amount_e18.CopyFrom(amount_e18)
        return leg


class _TransferLeg:
    """The refusals of one transfer, or one batch leg, each made as the
    server makes it (``None`` for none)."""

    def __init__(self, *, selection: PolyesterValidationError | None = None) -> None:
        # A source selection that names no sub-account ID: can't be sent.
        self.selection = selection
        # The source sub-account ID, which the handler decodes first.
        self.sub_account: PolyesterValidationError | None = None
        # None (the schema's oneof), several (can't be sent), an ID of 0 or
        # an empty address (the schema), an ID that is no public ID or a
        # blank address (the handler).
        self.destination: PolyesterValidationError | None = None
        # An asset_id of 0 (the schema), or of another type (can't be sent).
        self.asset: PolyesterValidationError | None = None
        # 0 (the handler), or malformed (can't be sent).
        self.amount: PolyesterValidationError | None = None

    def unsendable(self) -> tuple[PolyesterValidationError | None, ...]:
        """Its refusals in field order, for :func:`first_unsendable`."""
        return (self.selection, self.destination, self.asset, self.amount)

    def schema(self) -> tuple[PolyesterValidationError | None, ...]:
        """Its schema's refusals in its order: the destination oneof first."""
        return (self.destination, self.asset)

    def handler(self) -> tuple[PolyesterValidationError | None, ...]:
        """Its handler's refusals after the sub-account, in its order."""
        return (self.amount, self.destination)


class _BatchLegRefusals:
    """The refusals of a batch's legs, each the first the server meets at
    its own stage (``None`` for none)."""

    def __init__(self) -> None:
        # A mistake no leg can carry.
        self.unsendable: PolyesterValidationError | None = None
        # No legs, else a leg's destination or asset, leg by leg.
        self.schema: PolyesterValidationError | None = None
        # A leg's sub-account: the handler reads every leg's first.
        self.sub_account: PolyesterValidationError | None = None
        # A leg's amount or destination, leg by leg.
        self.handler: PolyesterValidationError | None = None


def _destination(
    target: CreateInternalTransferRequest | InternalTransferBatchLeg,
    *,
    item: str,
    label: str,
    account_id: str | int | None,
    subaccount_id: str | int | None,
    address: str | None,
) -> PolyesterValidationError | None:
    """Set the one destination of a transfer, or of the batch leg ``item``, on
    ``target``, or return its refusal as the server makes it: none is the
    schema's oneof rule, an ID of 0 its ``fixed64.gt``, an empty address
    alone its ``string.min_len``; an ID that is no public ID, or a blank
    address alone, is ``ERROR_CODE_INVALID_DESTINATION`` from its handler.
    Several can't be sent. A blank address beside a destination ID is
    dropped."""
    has_address = address is not None and bool(address.strip())
    count = sum((account_id is not None, subaccount_id is not None, has_address))
    one_destination = (
        f"{label} requires exactly one of destination_account_id, "
        "destination_subaccount_id, or destination_smart_account_address"
    )
    if count == 0 and address == "":
        return service_schema_refusal(
            item_message(item, "destination_smart_account_address is required"),
            item_path(item, "destination_smart_account_address"),
            "string.min_len",
            request=_transfer_request(item),
        )
    if count == 0 and address is not None:
        # A blank address passes the schema; the handler trims it to none.
        target.destination_smart_account_address = address
        return handler_refusal(
            item_message(
                item, "destination_smart_account_address is not a valid smart account address"
            ),
            INVALID_DESTINATION,
        )
    if count == 0:
        return service_schema_refusal(
            one_destination,
            item_path(item, "destination"),
            "required",
            request=_transfer_request(item),
        )
    if count > 1:
        return PolyesterValidationError(one_destination)
    if address is not None and has_address:
        target.destination_smart_account_address = address
        return None
    field = "destination_account_id" if account_id is not None else "destination_subaccount_id"
    value = account_id if account_id is not None else subaccount_id
    assert value is not None
    parsed, refusal, fault = read_held_id(value, field)
    if refusal is None:
        setattr(target, field, parsed)
        return None
    if fault == "zero":
        return service_schema_refusal(
            item_message(item, str(refusal)),
            item_path(item, field),
            "fixed64.gt",
            request=_transfer_request(item),
        )
    if fault == "malformed":
        return at_item(item, handler_refusal(refusal, INVALID_DESTINATION))
    return at_item(item, refusal)


def _transfer_request(item: str) -> Any:
    """The request a transfer's field belongs to: a single transfer's, or a
    batch's for the leg ``item`` (``legs[0]``)."""
    return BatchCreateInternalTransfersRequest if item else CreateInternalTransferRequest


def _key_refusals(
    key: object,
    min_len: int,
    max_len: int,
    *,
    empty: str,
    length: str,
    blank: str,
    empty_path: tuple[str, str] = ("idempotency_key", "string.min_len"),
    request: Any,
) -> tuple[PolyesterValidationError | None, PolyesterValidationError | None]:
    """The refusals of a write's ``idempotency_key``: one that is no string
    (can't be sent), breaks the contract's length rules (the schema;
    ``empty_path`` names an empty key's rule) or holds NUL (refused after the
    schema, see :func:`nul_refusal`), and one of spaces only, which
    the handler refuses with ``ERROR_CODE_INVALID_REQUEST``. ``request`` is
    the request whose key it is, for its rules' text."""
    if not isinstance(key, str):
        return PolyesterValidationError("idempotency_key must be a string"), None
    if len(key) < min_len:
        return service_schema_refusal(empty, *empty_path, request=request), None
    if len(key) > max_len:
        return (
            service_schema_refusal(length, "idempotency_key", "string.max_len", request=request),
            None,
        )
    nul = nul_refusal(key, "idempotency_key")
    if nul is not None:
        return nul, None
    if not key.strip():
        return None, handler_refusal(blank, INVALID_REQUEST)
    return None, None


def _check_abandon_key(key: object, operation: str) -> None:
    """Refuse an abandon's ``idempotency_key`` as the server does: its length
    rules, then (in the handler) one of spaces only."""
    length = (
        f"{operation} requires an idempotency_key of {ABANDON_IDEMPOTENCY_KEY_MIN_LEN} "
        f"to {ABANDON_IDEMPOTENCY_KEY_MAX_LEN} characters, as batch_create sent it"
    )
    raise_first(
        *_key_refusals(
            key,
            ABANDON_IDEMPOTENCY_KEY_MIN_LEN,
            ABANDON_IDEMPOTENCY_KEY_MAX_LEN,
            empty=length,
            length=length,
            blank=f"{operation} requires an idempotency_key that is not only whitespace",
            request=AbandonInternalTransferBatchRequest,
        )
    )


def _batch_request_id(value: object) -> str:
    """``value``, a batch's request ID, or its refusal as the server's schema
    makes it: an empty one breaks the request's rule that it names a request
    ID or a key; a longer one ``string.max_len``; any other
    ``string.pattern``."""
    message = (
        f"request_id must be {max(BATCH_REQUEST_ID_MIN_LEN, 1)} to {BATCH_REQUEST_ID_MAX_LEN} "
        "ASCII digits without a leading zero, as batch_create returned it"
    )
    if not isinstance(value, str):
        raise PolyesterValidationError(message)
    if not value:
        raise service_schema_refusal(
            message, "", "message.oneof", request=GetInternalTransferBatchRequest
        )
    if len(value) > BATCH_REQUEST_ID_MAX_LEN:
        raise service_schema_refusal(
            message, "request_id", "string.max_len", request=GetInternalTransferBatchRequest
        )
    if _BATCH_REQUEST_ID_PATTERN.fullmatch(value) is None:
        raise service_schema_refusal(
            message, "request_id", "string.pattern", request=GetInternalTransferBatchRequest
        )
    return value


def _leg(raw: object, index: int) -> InternalTransferLeg:
    if isinstance(raw, InternalTransferLeg):
        return raw
    if isinstance(raw, Mapping):
        try:
            return InternalTransferLeg(**raw)
        except TypeError as exc:
            raise PolyesterValidationError(f"legs[{index}]: {exc}") from exc
    raise PolyesterValidationError(f"legs[{index}] must be an InternalTransferLeg")
