from __future__ import annotations

import re
from collections.abc import AsyncIterator, Sequence
from datetime import UTC, datetime, timedelta
from typing import cast

from polyester.codecs.contract_limits import (
    contract_repeated_items,
    contract_string_length,
    contract_string_pattern,
    contract_uint32_max,
)
from polyester.codecs.decode.lifecycle import (
    account_flows_list_from_proto,
    flow_from_get_account_flow_response,
    flow_from_get_response,
    flows_by_tx_list_from_proto,
    flows_list_from_proto,
)
from polyester.codecs.orders import parse_optional_subaccount_id
from polyester.codecs.realtime_decode import decode_flow_detail_bytes, decode_flow_summary_bytes
from polyester.codecs.scalars import aware_datetime, exact_integer
from polyester.codecs.schema_text import schema_violation
from polyester.errors import PolyesterResponseContractError, PolyesterValidationError
from polyester.gen.chain.lifecycle.v1 import lifecycle_read_pb2, types_pb2
from polyester.gen.chain.lifecycle.v1.lifecycle_read_connect import LifecycleReadServiceClient
from polyester.gen.chain.lifecycle.v1.lifecycle_read_pb2 import (
    GetAccountFlowRequest,
    GetFlowByIdRequest,
    ListAccountFlowsRequest,
    ListFlowsByTxRequest,
    ListFlowsRequest,
)
from polyester.models import LifecycleFlowDetail, LifecycleFlowsList, LifecycleFlowSummary
from polyester.realtime.client import AsyncRealtimeClient, AsyncSubscription
from polyester.realtime.events import SubscriptionEvent
from polyester.services._base import BaseService
from polyester.services._echo import echoed
from polyester.services._generated import unary_auth_decoded, unary_public_decoded
from polyester.services._realtime_subscribe import subscribe_account_proto, subscribe_public_proto
from polyester.services._scope import AccountScope, ScopedSubAccountMixin
from polyester.services._validation import validate_limit

# The most flows one ListAccountFlows page returns, from the contract.
ACCOUNT_FLOWS_MAX_LIMIT = contract_uint32_max(lifecycle_read_pb2.ListAccountFlowsRequest, "limit")
# The most IDs one ListAccountFlows ID filter takes, from the contract.
ACCOUNT_FLOWS_MAX_FILTER_IDS = contract_repeated_items(
    lifecycle_read_pb2.ListAccountFlowsRequest, "unified_asset_ids"
)[1]
# The most entries one flow list's kind or state selection takes, repeated
# entries included, from the contract (the same on ListFlows).
FLOW_FILTER_MAX_VALUES = contract_repeated_items(
    lifecycle_read_pb2.ListAccountFlowsRequest, "flow_kinds"
)[1]

# The longest time range one flow list reads when it has a start, from the
# contract: a longer one is refused with ERROR_CODE_TIME_RANGE_TOO_LONG.
# Without a start, a list in last-activity order covers the whole flow history
# up to the end, and one in started-at order the 7 days before the end.
FLOWS_MAX_RANGE = timedelta(days=31)
_TIME_RANGE_TOO_LONG = "ERROR_CODE_TIME_RANGE_TOO_LONG"
_EPOCH = datetime(1970, 1, 1, tzinfo=UTC)
_ONE_MS = timedelta(milliseconds=1)

# A lifecycle flow ID, as the contract's rule on GetFlowByIdRequest.flow_id
# takes it (``flow_`` and base58, 6 to 64 characters).
_FLOW_ID_MIN_LEN, _FLOW_ID_MAX_LEN = contract_string_length(
    lifecycle_read_pb2.GetFlowByIdRequest, "flow_id"
)
_FLOW_ID_PATTERN = re.compile(
    contract_string_pattern(lifecycle_read_pb2.GetFlowByIdRequest, "flow_id")
)


# The contract's evm_address rule on ListFlowsRequest.smart_account_address.
_EVM_ADDRESS = re.compile(r"0x[0-9a-fA-F]{40}")


def _flow_id(value: object, label: str) -> str:
    """A supplied flow ID as the contract takes it, refused before sending
    otherwise: ``""``, whitespace and any other character included."""
    if (
        not isinstance(value, str)
        or not _FLOW_ID_MIN_LEN <= len(value) <= _FLOW_ID_MAX_LEN
        or _FLOW_ID_PATTERN.fullmatch(value) is None
    ):
        raise PolyesterValidationError(
            f"{label} must be a lifecycle flow ID (flow_ and base58, "
            f"{_FLOW_ID_MIN_LEN} to {_FLOW_ID_MAX_LEN} characters)"
        )
    return value


_FLOW_KIND_LABELS = "'deposit', 'withdraw' or 'transfer'"
_FLOW_STATE_LABELS = (
    "'pending_source', 'pending_polyester_chain', 'pending_ledger', 'completed', "
    "'failed' or 'dropped'"
)
_ORDER_BY_LABELS = "'last_activity' or 'started_at'"
# A transaction lookup's kinds, exactly as documented: never another spelling.
_TX_LOOKUP_KINDS = {"source": lifecycle_read_pb2.TX_SOURCE, "any": lifecycle_read_pb2.TX_ANY}


def _enum_label(label: str | None, enum: object, prefix: str, field: str, allowed: str) -> int:
    """A lowercase label such as ``"deposit"``, in any case and with or
    without its prefix; ``None`` or ``""`` is the zero value."""
    if label is None:
        return 0
    if not isinstance(label, str):
        raise PolyesterValidationError(f"{field} must be one of {allowed}")
    text = label.strip().upper()
    if not text:
        return 0
    name = prefix + text.removeprefix(prefix)
    try:
        value = int(enum.Value(name))  # type: ignore[attr-defined]
    except ValueError:
        value = 0
    if value == 0:
        raise PolyesterValidationError(f"{field} must be one of {allowed}")
    return value


def _enum_labels(
    labels: Sequence[str] | None, enum: object, prefix: str, field: str, allowed: str
) -> list[int]:
    """A kind or state selection as the contract takes it: a list of at most
    ``FLOW_FILTER_MAX_VALUES`` labels, each one of ``allowed``, sent in the
    order given, repeats included. ``None`` or an empty list selects every
    value."""
    if labels is None:
        return []
    if isinstance(labels, (str, bytes)) or not isinstance(labels, Sequence):
        raise PolyesterValidationError(f"{field} must be a list of {allowed}")
    if len(labels) > FLOW_FILTER_MAX_VALUES:
        raise PolyesterValidationError(
            f"{field} holds at most {FLOW_FILTER_MAX_VALUES} values, not {len(labels)}"
        )
    out = []
    for label in labels:
        if not isinstance(label, str) or not label.strip():
            raise PolyesterValidationError(f"{field} entries must be one of {allowed}")
        out.append(_enum_label(label, enum, prefix, field, allowed))
    return out


def _filter_ids(field: str, ids: Sequence[int] | None) -> list[int]:
    """An ID filter as the contract takes it: at most
    ``ACCOUNT_FLOWS_MAX_FILTER_IDS`` unique positive IDs."""
    if ids is None:
        return []
    if isinstance(ids, (str, bytes)):
        raise PolyesterValidationError(f"{field} must be a list of IDs")
    out = [exact_integer(v, field, min_value=1, max_value=2**32 - 1) for v in ids]
    if len(out) > ACCOUNT_FLOWS_MAX_FILTER_IDS:
        raise PolyesterValidationError(
            f"{field} holds at most {ACCOUNT_FLOWS_MAX_FILTER_IDS} IDs, not {len(out)}"
        )
    seen: set[int] = set()
    for v in out:
        if v in seen:
            raise PolyesterValidationError(f"{field} repeats {v}")
        seen.add(v)
    return out


def _flow_list_filters(
    request: lifecycle_read_pb2.ListFlowsRequest | lifecycle_read_pb2.ListAccountFlowsRequest,
    *,
    page_token: str | None,
    scope: str | None,
    reversed: bool,
    participation: str | None,
    flow_kinds: Sequence[str] | None,
    flow_states: Sequence[str] | None,
    tx_ref: str | None,
    polyester_chain_ids: Sequence[int] | None,
    zipped_asset_ids: Sequence[int] | None,
    unified_asset_ids: Sequence[int] | None,
    order_by: str | None,
) -> None:
    """Set the filters ``list_flows`` and ``list_account_flows`` share."""
    # _enum_labels reads each label with the enum's own Value(): its numbers.
    kinds = _enum_labels(flow_kinds, types_pb2.FlowKind, "KIND_", "flow_kinds", _FLOW_KIND_LABELS)
    request.flow_kinds.extend(cast("list[types_pb2.FlowKind]", kinds))
    states = _enum_labels(
        flow_states, types_pb2.FlowState, "STATE_", "flow_states", _FLOW_STATE_LABELS
    )
    request.flow_states.extend(cast("list[types_pb2.FlowState]", states))
    if participation and participation.strip():
        name = participation.strip().upper().removeprefix("PARTICIPATION_")
        if name not in ("OWNER", "RECIPIENT"):
            raise PolyesterValidationError("participation must be one of 'owner' or 'recipient'")
        request.participation = getattr(lifecycle_read_pb2, f"PARTICIPATION_{name}")
    if reversed:
        request.sort = lifecycle_read_pb2.SORT_OLDEST
    else:
        request.sort = lifecycle_read_pb2.SORT_NEWEST
    if page_token:
        request.page_token = page_token
    if scope:
        scope_name = scope.upper()
        if not scope_name.startswith("LIST_"):
            scope_name = f"LIST_{scope_name}"
        scope_enum = getattr(lifecycle_read_pb2, scope_name, None)
        if scope_enum is None:
            raise PolyesterValidationError(
                "scope must be one of 'all', 'open_only', or 'terminal_only'"
            )
        request.scope = scope_enum
    request.order_by = _enum_label(  # type: ignore[assignment]
        order_by, lifecycle_read_pb2.ListOrderBy, "ORDER_BY_", "order_by", _ORDER_BY_LABELS
    )
    if tx_ref is not None:
        if not isinstance(tx_ref, str):
            raise PolyesterValidationError("tx_ref must be a string")
        request.tx_ref = tx_ref
    request.polyester_chain_ids.extend(_filter_ids("polyester_chain_ids", polyester_chain_ids))
    request.zipped_asset_ids.extend(_filter_ids("zipped_asset_ids", zipped_asset_ids))
    request.unified_asset_ids.extend(_filter_ids("unified_asset_ids", unified_asset_ids))


# Each flow list's own rule refusing a start after its end.
_ORDERED_RANGE_RULES: dict[type, str] = {
    ListFlowsRequest: "chain_lifecycle.list_flows_ordered_time_range",
    ListAccountFlowsRequest: "chain_lifecycle.list_account_flows_ordered_time_range",
}


def _epoch_ms(value: object, name: str, *, round_up: bool) -> int:
    """``value``, an aware datetime, in whole milliseconds since the epoch,
    rounded up or down. 0 would read as no bound, so the epoch and earlier
    are refused."""
    elapsed = aware_datetime(value, name) - _EPOCH
    ms = elapsed // _ONE_MS + (1 if round_up and elapsed % _ONE_MS else 0)
    if ms < 1:
        raise PolyesterValidationError(f"{name} must be after 1970-01-01T00:00:00Z")
    return ms


def _flow_time_range(
    request: lifecycle_read_pb2.ListFlowsRequest | lifecycle_read_pb2.ListAccountFlowsRequest,
    start: datetime | None,
    end: datetime | None,
) -> int | None:
    """Set ``start`` and ``end`` on a flow list, both inclusive: ``start``
    rounded up and ``end`` down to the whole milliseconds the contract
    counts, so the list reads nothing outside them. A start after its end is
    refused with the request's own rule. Returns the range's length in
    milliseconds when both are set, for :func:`_refuse_too_long_range`."""
    start_ms = None if start is None else _epoch_ms(start, "start", round_up=True)
    end_ms = None if end is None else _epoch_ms(end, "end", round_up=False)
    if start_ms is not None and end_ms is not None and start_ms > end_ms:
        violation = schema_violation(type(request), "", _ORDERED_RANGE_RULES[type(request)])
        raise PolyesterValidationError(
            "start must not be after end (in whole milliseconds, start rounded up and end down)",
            violations=[violation],
        )
    if start_ms is not None:
        request.start_ms = start_ms
    if end_ms is not None:
        request.end_ms = end_ms
    return None if start_ms is None or end_ms is None else end_ms - start_ms


def _refuse_too_long_range(length_ms: int | None) -> None:
    """The server's refusal of a range longer than ``FLOWS_MAX_RANGE``, which
    it checks after request validation."""
    if length_ms is not None and length_ms > FLOWS_MAX_RANGE // _ONE_MS:
        raise PolyesterValidationError(
            "the range from start to end is longer than 31 days: ask for at most 31 days "
            "per call, and step the range back to read older flows",
            code=_TIME_RANGE_TOO_LONG,
        )


class AsyncLifecycleService(ScopedSubAccountMixin, BaseService):
    def __init__(
        self,
        transport,
        *,
        realtime: AsyncRealtimeClient | None = None,
        default_sub_account_id: str | None = None,
    ) -> None:
        super().__init__(transport)
        self._realtime = realtime
        self._default_sub_account_id = default_sub_account_id

    async def list_flows(
        self,
        *,
        limit: int = 50,
        page_token: str | None = None,
        scope: str | None = None,
        smart_account_address: str | None = None,
        reversed: bool = False,
        participation: str | None = None,
        flow_kinds: Sequence[str] | None = None,
        flow_states: Sequence[str] | None = None,
        tx_ref: str | None = None,
        polyester_chain_ids: Sequence[int] | None = None,
        zipped_asset_ids: Sequence[int] | None = None,
        unified_asset_ids: Sequence[int] | None = None,
        order_by: str | None = None,
        start: datetime | None = None,
        end: datetime | None = None,
    ) -> LifecycleFlowsList:
        """List the flows a chain transaction started, newest first unless
        ``reversed``. Public and unsigned.

        Flows settled without a chain transaction, such as a transfer between
        Trading accounts or a Trading withdrawal not yet sent to a chain, are
        not listed: an account reads all of its own flows with
        :meth:`list_account_flows`. A list that selects an account by
        ``smart_account_address`` returns the flows it owns and the transfers
        other accounts sent to it; each row's ``participation`` says which.
        ``participation`` (``"owner"`` or ``"recipient"``) narrows it to one
        side; ``None`` or ``""`` returns both, and the server refuses it
        without an account. ``flow_kinds``, ``flow_states``, ``tx_ref``,
        ``polyester_chain_ids``, ``zipped_asset_ids``, ``unified_asset_ids``
        and ``order_by`` filter and order the list as for
        :meth:`list_account_flows`, and are checked the same way before
        sending. A ``page_token`` is bound to the request it was returned
        for: keep the same account, participation, filters, scope and order;
        only ``limit`` may change.
        ``start`` and ``end`` bound the time range as for
        :meth:`list_account_flows`.
        """
        request = ListFlowsRequest(limit=validate_limit(limit, ListFlowsRequest))
        range_ms = _flow_time_range(request, start, end)
        _flow_list_filters(
            request,
            page_token=page_token,
            scope=scope,
            reversed=reversed,
            participation=participation,
            flow_kinds=flow_kinds,
            flow_states=flow_states,
            tx_ref=tx_ref,
            polyester_chain_ids=polyester_chain_ids,
            zipped_asset_ids=zipped_asset_ids,
            unified_asset_ids=unified_asset_ids,
            order_by=order_by,
        )
        if smart_account_address is not None:
            # Only None lists every flow: a supplied address that is not one,
            # "" or whitespace included, is refused, never read as no filter.
            if not isinstance(smart_account_address, str) or (
                _EVM_ADDRESS.fullmatch(smart_account_address) is None
            ):
                raise PolyesterValidationError(
                    "smart_account_address must be a 0x-prefixed 20-byte hex address"
                )
            request.smart_account_address = smart_account_address
        _refuse_too_long_range(range_ms)

        return await unary_public_decoded(
            self._transport,
            LifecycleReadServiceClient,
            lambda client, req: client.list_flows(req),
            request,
            flows_list_from_proto,
        )

    async def list_account_flows(
        self,
        *,
        limit: int = 50,
        page_token: str | None = None,
        scope: str | None = None,
        reversed: bool = False,
        participation: str | None = None,
        flow_kinds: Sequence[str] | None = None,
        flow_states: Sequence[str] | None = None,
        tx_ref: str | None = None,
        polyester_chain_ids: Sequence[int] | None = None,
        zipped_asset_ids: Sequence[int] | None = None,
        unified_asset_ids: Sequence[int] | None = None,
        order_by: str | None = None,
        account: AccountScope | None = None,
        sub_account_id: str | int | None = None,
        start: datetime | None = None,
        end: datetime | None = None,
    ) -> LifecycleFlowsList:
        """List the signed-in account's own flows, newest first unless
        ``reversed``: the flows it owns and the transfers it receives,
        including those no chain transaction started (transfers between
        Trading accounts, Trading withdrawals not yet on chain).

        Signed. An API key needs ``READ_FUNDING_FLOWS`` on its policy. The list
        covers one account, resolved as ``transfers.list`` resolves it: with
        neither ``account`` nor ``sub_account_id``, the client's default
        sub-account, else the account the key is scoped to. ``limit`` is 0 to
        ``ACCOUNT_FLOWS_MAX_LIMIT`` (500; 0 means the server's 100). ``scope``,
        ``participation``, ``reversed`` and ``page_token`` work as for
        :meth:`list_flows`; a page token is bound to the account and the
        request it came from, and only ``limit`` may change. Each row's
        ``participation`` is ``"owner"`` or ``"recipient"``.

        Every filter of the contract's request is available. ``flow_kinds``
        (each ``"deposit"``, ``"withdraw"`` or ``"transfer"``) and
        ``flow_states`` (each ``"pending_source"``,
        ``"pending_polyester_chain"``, ``"pending_ledger"``, ``"completed"``,
        ``"failed"`` or ``"dropped"``) are lists of at most
        ``FLOW_FILTER_MAX_VALUES`` (100) labels, repeats allowed: a flow is
        listed when its kind is one of ``flow_kinds`` and its state one of
        ``flow_states``, within ``scope`` (an open-only list of failed flows is
        empty); ``None`` or ``[]`` selects every value. ``tx_ref`` (a source
        or latest activity transaction identifier), ``polyester_chain_ids``,
        ``zipped_asset_ids`` and ``unified_asset_ids`` (each at most
        ``ACCOUNT_FLOWS_MAX_FILTER_IDS``, 100, unique positive IDs) and
        ``order_by`` (``"last_activity"``, the default, or
        ``"started_at"``). ``None`` or empty leaves a filter out.

        ``start`` and ``end``, timezone-aware datetimes, bound the time range
        the list reads, both inclusive, on the ``order_by`` time; every other
        filter reads within it. Without ``end`` the range ends now. Without
        ``start`` a list in ``"last_activity"`` order, the default, covers the
        whole flow history up to the end, and ``next_page_token`` leads
        through all of it. In ``"started_at"`` order the server then reads
        only the 7 days before the end. A set ``start`` limits the range to
        at most ``FLOWS_MAX_RANGE`` (31 days) in either order: a longer one
        raises :class:`PolyesterValidationError` with code
        ``ERROR_CODE_TIME_RANGE_TOO_LONG`` before sending, and ``start``
        alone more than 31 days ago is refused by the server with the same
        code. Step such a range back to read older history. Both are sent in
        whole milliseconds, ``start`` rounded up and ``end`` down; a
        ``start`` after ``end``, a naive datetime, any other type, or a time
        not after 1970 is refused before sending.
        """
        request = ListAccountFlowsRequest(
            limit=exact_integer(limit, "limit", min_value=0, max_value=ACCOUNT_FLOWS_MAX_LIMIT)
        )
        range_ms = _flow_time_range(request, start, end)
        _flow_list_filters(
            request,
            page_token=page_token,
            scope=scope,
            reversed=reversed,
            participation=participation,
            flow_kinds=flow_kinds,
            flow_states=flow_states,
            tx_ref=tx_ref,
            polyester_chain_ids=polyester_chain_ids,
            zipped_asset_ids=zipped_asset_ids,
            unified_asset_ids=unified_asset_ids,
            order_by=order_by,
        )
        parsed_sub = parse_optional_subaccount_id(
            self._resolve_sub_account_id(sub_account_id, account=account)
        )
        if parsed_sub is not None:
            request.subaccount_id = parsed_sub
        _refuse_too_long_range(range_ms)
        return await unary_auth_decoded(
            self._transport,
            LifecycleReadServiceClient,
            lambda client, req: client.list_account_flows(req),
            request,
            account_flows_list_from_proto,
        )

    async def iter_account_flows(
        self,
        *,
        limit: int = 50,
        page_token: str | None = None,
        scope: str | None = None,
        reversed: bool = False,
        participation: str | None = None,
        flow_kinds: Sequence[str] | None = None,
        flow_states: Sequence[str] | None = None,
        tx_ref: str | None = None,
        polyester_chain_ids: Sequence[int] | None = None,
        zipped_asset_ids: Sequence[int] | None = None,
        unified_asset_ids: Sequence[int] | None = None,
        order_by: str | None = None,
        account: AccountScope | None = None,
        sub_account_id: str | int | None = None,
        start: datetime | None = None,
        end: datetime | None = None,
    ) -> AsyncIterator[LifecycleFlowSummary]:
        """Every flow :meth:`list_account_flows` lists, fetching pages as
        needed with the same arguments."""
        requested: set[str] = set()
        token = page_token
        while True:
            if token:
                requested.add(token)
            page = await self.list_account_flows(
                limit=limit,
                page_token=token,
                scope=scope,
                reversed=reversed,
                participation=participation,
                flow_kinds=flow_kinds,
                flow_states=flow_states,
                tx_ref=tx_ref,
                polyester_chain_ids=polyester_chain_ids,
                zipped_asset_ids=zipped_asset_ids,
                unified_asset_ids=unified_asset_ids,
                order_by=order_by,
                account=account,
                sub_account_id=sub_account_id,
                start=start,
                end=end,
            )
            for flow in page.flows:
                yield flow
            if not page.next_page_token:
                return
            if page.next_page_token in requested:
                raise PolyesterResponseContractError(
                    "ListAccountFlows", "next_page_token repeats an earlier page token"
                )
            token = page.next_page_token

    async def get_account_flow(
        self,
        *,
        flow_id: str,
        account: AccountScope | None = None,
        sub_account_id: str | int | None = None,
    ) -> LifecycleFlowDetail:
        """One flow the signed-in account owns or receives, including one no
        chain transaction started; its ``participation`` says which. A flow
        the account takes no part in is not found. Signed; an API key needs
        ``READ_FUNDING_FLOWS``. The account resolves as for
        :meth:`list_account_flows`. Returns the flow's summary and its
        observed steps (:class:`~polyester.models.LifecycleFlowDetail`)."""
        request = GetAccountFlowRequest(flow_id=_flow_id(flow_id, "flow_id"))
        parsed_sub = parse_optional_subaccount_id(
            self._resolve_sub_account_id(sub_account_id, account=account)
        )
        if parsed_sub is not None:
            request.subaccount_id = parsed_sub
        return await unary_auth_decoded(
            self._transport,
            LifecycleReadServiceClient,
            lambda client, req: client.get_account_flow(req),
            request,
            echoed(
                "GetAccountFlow",
                "flow_id",
                request.flow_id,
                lambda msg: msg.flow.summary.flow_id if msg.flow.HasField("summary") else None,
                flow_from_get_account_flow_response,
            ),
        )

    async def get_flow(
        self,
        *,
        intent_id: str | None = None,
        flow_id: str | None = None,
    ) -> LifecycleFlowDetail:
        """One flow by its ID: its summary and its observed steps
        (:class:`~polyester.models.LifecycleFlowDetail`). Public and unsigned.

        It finds the flows that carry a chain transaction
        (``source_tx_hash``), and the flows the ledger settled without one:
        each transfer of an atomic batch between Trading accounts, or a single
        transfer whose Polyester Chain transaction is not observed yet. Any
        other flow without a chain transaction, such as a Trading withdrawal
        not yet sent to a chain, is not found: its account reads it with
        :meth:`get_account_flow`."""
        # A supplied flow_id is used or refused, never replaced by intent_id.
        if flow_id is not None:
            resolved_flow_id = _flow_id(flow_id, "flow_id")
        elif intent_id is not None:
            resolved_flow_id = _flow_id(intent_id, "intent_id")
        else:
            raise PolyesterValidationError("flow_id or intent_id is required")
        return await unary_public_decoded(
            self._transport,
            LifecycleReadServiceClient,
            lambda client, req: client.get_flow_by_id(req),
            GetFlowByIdRequest(flow_id=resolved_flow_id),
            echoed(
                "GetFlowById",
                "flow_id",
                resolved_flow_id,
                lambda msg: msg.flow.summary.flow_id if msg.flow.HasField("summary") else None,
                flow_from_get_response,
            ),
        )

    async def get_flow_by_tx(
        self,
        *,
        tx_hash: str,
        lookup_kind: str = "any",
        limit: int = 50,
    ) -> LifecycleFlowsList:
        """Return all matches in the first page for a transaction lookup.

        A chain transaction can contain multiple bundled lifecycle flows.
        Use ``list_flows_by_tx`` directly when following pagination tokens.
        ``lookup_kind`` is ``"any"`` or ``"source"``, as there.
        """
        return await self.list_flows_by_tx(
            tx_hash=tx_hash,
            lookup_kind=lookup_kind,
            limit=limit,
        )

    async def list_flows_by_tx(
        self,
        *,
        tx_hash: str,
        lookup_kind: str = "any",
        limit: int = 50,
        page_token: str | None = None,
    ) -> LifecycleFlowsList:
        """Flows a chain transaction references, one page at a time.

        ``lookup_kind`` is ``"any"`` (the default: any transaction of a flow)
        or ``"source"`` (only the transaction that started it). Any other
        value raises :class:`~polyester.errors.PolyesterValidationError`
        before anything is sent."""
        if not isinstance(lookup_kind, str) or lookup_kind not in _TX_LOOKUP_KINDS:
            raise PolyesterValidationError("lookup_kind must be 'source' or 'any'")
        request = ListFlowsByTxRequest(
            tx_hash=tx_hash,
            lookup_kind=_TX_LOOKUP_KINDS[lookup_kind],
            limit=validate_limit(limit, ListFlowsByTxRequest),
        )
        if page_token:
            request.page_token = page_token
        return await unary_public_decoded(
            self._transport,
            LifecycleReadServiceClient,
            lambda client, req: client.list_flows_by_tx(req),
            request,
            flows_by_tx_list_from_proto,
        )

    async def subscribe_open_flows(
        self,
        *,
        account_id: str | int | None = None,
    ) -> AsyncSubscription[SubscriptionEvent[LifecycleFlowSummary]]:
        # Only None is the public feed: a supplied account ID that is not one,
        # "" or whitespace included, is refused, never read as no account.
        if account_id is not None:
            return await subscribe_account_proto(
                self._realtime,
                channel_template="private:chain:lifecycle:flows:{account_id}:proto",
                account_id=account_id,
                default_account_id=None,
                decode=decode_flow_summary_bytes,
            )
        return await subscribe_public_proto(
            self._realtime,
            channel="public:chain:lifecycle:flows:proto",
            decode=decode_flow_summary_bytes,
        )

    async def subscribe_flow_detail(
        self,
        *,
        flow_id: str,
    ) -> AsyncSubscription[SubscriptionEvent[LifecycleFlowDetail]]:
        """Updates of one flow, each its summary and its observed steps
        (:class:`~polyester.models.LifecycleFlowDetail`)."""
        channel = f"public:chain:lifecycle:flow:{_flow_id(flow_id, 'flow_id')}:proto"
        return await subscribe_public_proto(
            self._realtime,
            channel=channel,
            decode=decode_flow_detail_bytes,
        )
