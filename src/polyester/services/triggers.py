from __future__ import annotations

import functools
from collections.abc import Iterable, Mapping, Sequence
from decimal import Decimal, InvalidOperation
from typing import Any

from polyester.catalogs import CatalogManager
from polyester.codecs.correlation_id import request_id_refusal
from polyester.codecs.decode.triggers import (
    batch_cancel_triggers_from_proto,
    cancel_all_triggers_from_proto,
    cancel_oco_from_proto,
    create_oco_from_proto,
    get_trigger_from_proto,
    trigger_events_list_from_proto,
    trigger_mutation_from_proto,
    trigger_status_from_label,
    triggers_list_from_proto,
)
from polyester.codecs.ladders import check_ladder_lots
from polyester.codecs.oco import create_oco_to_proto, validate_client_list_id
from polyester.codecs.orders import (
    catalog_order_scales,
    check_dry_run,
    parse_optional_subaccount_id,
    resolve_quantity_scale,
)
from polyester.codecs.public_id import id_text, id_value
from polyester.codecs.pure_bridge import call, message, pure
from polyester.codecs.realtime_decode import decode_trigger_bytes, decode_trigger_event_batch_bytes
from polyester.codecs.refusal_codes import held_before, schema_before_market, validation_order
from polyester.codecs.triggers import (
    batch_cancel_subaccount_id,
    batch_cancel_triggers_to_proto,
    cancel_all_trigger_symbol_ids,
    cancel_all_triggers_to_proto,
    create_trigger_to_proto,
    modify_trigger_to_proto,
    trigger_id_to_int,
    trigger_type_to_proto,
    validate_client_trigger_id,
)
from polyester.errors import PolyesterValidationError
from polyester.gen.triggers.v1.triggers_connect import TriggersServiceClient
from polyester.gen.triggers.v1.triggers_pb2 import (
    CancelAllTriggersRequest,
    CancelOcoRequest,
    CancelTriggerRequest,
    GetTriggerRequest,
    ListTriggerEventsRequest,
    ListTriggersRequest,
    ModifyTriggerRequest,
    PauseTriggerRequest,
    ResumeTriggerRequest,
    TriggerEventType,
)
from polyester.models import (
    BatchCancelTriggersResult,
    CancelAllTriggersResult,
    CancelOcoResult,
    CreateOcoResult,
    RiskLeg,
    Trigger,
    TriggerEvent,
    TriggerEventsList,
    TriggerMutationResult,
    TriggersList,
)
from polyester.realtime.client import AsyncRealtimeClient, AsyncSubscription
from polyester.realtime.events import SubscriptionEvent
from polyester.services._base import BaseService, CatalogWait
from polyester.services._echo import echoed
from polyester.services._generated import unary_auth_decoded
from polyester.services._realtime_subscribe import (
    subscribe_account_proto,
    subscribe_account_proto_batch,
)
from polyester.services._retry import (
    TRIGGER_READ_RETRY,
    unary_auth_decoded_retry_unavailable,
)
from polyester.services._scope import AccountScope, ScopedSubAccountMixin, account_dict_selector
from polyester.services._symbols import (
    catalog_lookup,
    check_optional_symbol,
    display_symbol_for_id,
    resolve_cancel_all_symbol_ids,
    resolve_optional_symbol_id,
    resolve_symbol_id,
)
from polyester.services._validation import validate_limit
from polyester.types.money import Price


def _cancel_all_symbols(symbols: object) -> list[str] | None:
    """``triggers.cancel_all``'s ``symbols`` as a list of pair names, or refused."""
    if symbols is None:
        return None
    if isinstance(symbols, str | bytes | bytearray | memoryview | Mapping) or not isinstance(
        symbols, Iterable
    ):
        raise PolyesterValidationError(
            "triggers.cancel_all symbols must be a list of pair names, "
            f"not {type(symbols).__name__}"
        )
    names = list(symbols)
    for index, item in enumerate(names):
        if not isinstance(item, str) or not item.strip():
            raise PolyesterValidationError(
                f"triggers.cancel_all symbols[{index}] must not be blank; "
                "leave symbols out to match every pair"
            )
    return names


def _refuse_zero_batch_cancel_subaccount(sub_account_id: object, account: object) -> None:
    """Refuse a batch cancel's explicit sub-account that decodes to 0 with the
    batch cancel's own code, ``ERROR_CODE_INVALID_ARGUMENT``, before the call's
    scope reads it. Any other refusal of the ID, and passing both, is left to
    the scope."""
    if sub_account_id is not None and account is not None:
        return
    explicit = sub_account_id
    if isinstance(account, dict):
        # A dict whose two keys disagree is left to the scope, which refuses it.
        explicit, conflict = account_dict_selector(account)
        if conflict:
            return
    elif isinstance(account, str) and account not in ("main", "active"):
        explicit = account
    if isinstance(explicit, bool) or not isinstance(explicit, (str, int)):
        return
    try:
        batch_cancel_subaccount_id(explicit)
    except PolyesterValidationError as exc:
        if exc.code is not None:
            raise


# The pair a trigger's request is built with to find the mistakes its request
# validation refuses when the market lookup fails: the quantity's own market
# ID when it is bound to one, else any listed ID, and a scale at which the
# quantity given is exact, so the stand-in refuses nothing of its own.
_STAND_IN_SYMBOL_ID = 1
_MAX_STAND_IN_SCALE = 18


def _stand_in_symbol_id(qty: object) -> int:
    """The market ID ``qty`` is bound to, when it is, so the stand-in pair
    never refuses it as bound to another market."""
    own = getattr(qty, "symbol_id", None)
    return own if isinstance(own, int) and not isinstance(own, bool) else _STAND_IN_SYMBOL_ID


def _stand_in_scale(qty: object) -> int:
    """A quantity scale at which ``qty`` is exact: its own when it carries one,
    else the decimal places it is written with (0 when it is no decimal)."""
    own = getattr(qty, "scale", None)
    if isinstance(own, int):
        return own
    try:
        exponent = Decimal(str(qty)).as_tuple().exponent
    except (InvalidOperation, ValueError):
        return 0
    if not isinstance(exponent, int):
        return 0
    return min(max(-exponent, 0), _MAX_STAND_IN_SCALE)


class AsyncTriggersService(ScopedSubAccountMixin, BaseService):
    def __init__(
        self,
        transport,
        catalogs: CatalogManager,
        default_sub_account_id: str | None,
        *,
        default_account_id: str | int | None = None,
        realtime: AsyncRealtimeClient | None = None,
        wait_for_catalogs: CatalogWait | None = None,
    ) -> None:
        super().__init__(transport)
        self._catalogs = catalogs
        self._default_sub_account_id = default_sub_account_id
        self._default_account_id = default_account_id
        self._realtime = realtime
        self._wait_for_catalogs = wait_for_catalogs

    def _order_scales(self, symbol_id: int) -> tuple[int | None, int | None]:
        """The pair's (base, quote) quantity scales the loaded catalogs know.

        Trigger reads and the trigger stream decode ``qty`` and the TWAP and
        ladder ``executed_qty`` with the base scale; ``None`` before the
        catalogs load. Reads wait for a spot config load in progress, never for
        the funding config.
        """
        return catalog_order_scales(self._catalogs, symbol_id)

    def _symbol(self, symbol_id: int) -> str:
        """The pair's name the loaded catalogs know; ``""`` before they load
        or for a pair they do not list."""
        return display_symbol_for_id(self._catalogs, symbol_id)

    def _decode_trigger(self, payload: bytes) -> Trigger:
        """Decode a trigger stream update with the pair's catalog scales and name."""
        return decode_trigger_bytes(payload, scales=self._order_scales, symbols=self._symbol)

    async def _optional_control_symbol_id(
        self, *, symbol: str | None, symbol_id: int | None, label: str
    ) -> int:
        """Symbol ID for modify/resume; ``0`` targets the trigger's own market.

        A blank ``symbol`` is refused before the catalogs are awaited."""
        if check_optional_symbol(symbol, label=f"{label} symbol") is not None:
            await self._ensure_catalogs()
        return (
            resolve_optional_symbol_id(
                self._catalogs, symbol=symbol, symbol_id=symbol_id, label=label
            )
            or 0
        )

    async def list(
        self,
        *,
        account: AccountScope | None = None,
        sub_account_id: str | int | None = None,
        symbol: str | None = None,
        status: str | Sequence[str] | None = None,
        limit: int = 50,
        page_token: str | None = None,
        trigger_type: str | None = None,
        parent_order_id: str | int | None = None,
        order_list_id: str | int | None = None,
        client_list_id: str | None = None,
        client_trigger_id: str | None = None,
        symbol_id: int | None = None,
    ) -> TriggersList:
        """List triggers.

        ``symbol`` keeps one market by its name, resolved through the
        catalogs, and ``symbol_id`` by its numeric ID, sent as given. Give one
        or neither: both together, or a ``symbol_id`` of 0, raise
        ``PolyesterValidationError`` before sending.

        ``status`` accepts one or more of: created, armed, running, completed,
        canceled, failed, paused. Unknown values, ``cancelled`` included, raise
        ``PolyesterValidationError`` before sending.

        ``trigger_type`` keeps one strategy: ``stop_loss``, ``take_profit``,
        ``trailing_stop``, ``twap``, ``ladder`` or ``pov``, the labels
        :meth:`create` takes. ``parent_order_id`` keeps the attached-risk
        triggers of one order (its public ID, ``ord_`` and base58, or the ID as an int).
        Either one that is not valid raises ``PolyesterValidationError``
        before sending; left out, the list is not filtered by it.

        ``order_list_id`` keeps the take-profit and the stop-loss of one OCO
        (the ID :meth:`create_oco` returned), and ``client_list_id`` those of
        the OCO created with that client list ID: use it to find an OCO whose
        create raised an error for which ``mutation_outcome_unknown`` is true.
        ``client_list_id`` follows the client order ID rule, 1 to 36 ASCII
        letters, digits, ``.``, ``_``, ``:``, ``/`` or ``-``, and is sent
        unchanged. An ``order_list_id`` of 0, or a ``client_list_id`` outside
        that rule (empty, longer, with spaces or other characters), raises
        ``PolyesterValidationError`` before sending.
        Each trigger reads back its ``order_list_id`` and ``client_list_id``.

        ``client_trigger_id`` keeps the triggers created with that client
        trigger ID, running or ended, newest first: use it to find the trigger
        of a create whose outcome is unknown
        (``ERROR_CODE_TRIGGER_CREATE_OUTCOME_UNKNOWN``). It follows the
        create's rule, 1 to 36 bytes of UTF-8 without NUL, and is sent
        unchanged; another value raises ``PolyesterValidationError`` with
        ``ERROR_CODE_CLIENT_TRIGGER_ID_INVALID`` before sending. OCO legs have
        no client trigger ID.

        With the catalogs loaded, each trigger's ``symbol`` names its pair.

        Like :meth:`get`, this read resends the same request while the server
        answers ``unavailable`` (HTTP 503), for about 2 seconds.
        """
        validated_limit = validate_limit(limit, ListTriggersRequest)
        request = ListTriggersRequest(limit=validated_limit)
        if page_token:
            request.page_token = page_token
        parsed_sub = parse_optional_subaccount_id(
            self._resolve_sub_account_id(sub_account_id, account=account)
        )
        if parsed_sub is not None:
            request.subaccount_id = parsed_sub
        # A blank symbol would list every market: refused, never dropped.
        named = check_optional_symbol(symbol, label="triggers.list symbol")
        if symbol_id is not None:
            # As the Rust SDK: an ID of 0 is refused, then an ID with a name.
            resolved_id = resolve_optional_symbol_id(
                self._catalogs, symbol=None, symbol_id=symbol_id, label="triggers.list"
            )
            if named is not None:
                raise PolyesterValidationError(
                    "triggers.list accepts symbol or symbol_id, not both"
                )
            request.symbol_id = resolved_id or 0
        elif named is not None:
            await self._ensure_catalogs()
            request.symbol_id = (
                resolve_optional_symbol_id(
                    self._catalogs, symbol=symbol, label="triggers.list symbol"
                )
                or 0
            )
        if status is not None:
            labels = [status] if isinstance(status, str) else list(status)
            request.status.extend(trigger_status_from_label(label) for label in labels)
        if trigger_type is not None:
            request.trigger_type = trigger_type_to_proto(trigger_type)
        if parent_order_id is not None:
            request.parent_order_id = id_value(request, "parent_order_id", parent_order_id)
        if order_list_id is not None:
            request.order_list_id = id_value(request, "order_list_id", order_list_id)
        if client_list_id is not None:
            request.client_list_id = validate_client_list_id(client_list_id)
        if client_trigger_id is not None:
            request.client_trigger_id = validate_client_trigger_id(client_trigger_id)
        # Decoded with the pair's catalog scales: a load in progress is
        # awaited, and a failed one leaves the quantities unscaled.
        await self._ensure_catalogs(required=False)
        return await unary_auth_decoded_retry_unavailable(
            self._transport,
            TriggersServiceClient,
            lambda client, req: client.list_triggers(req),
            request,
            functools.partial(
                triggers_list_from_proto, scales=self._order_scales, symbols=self._symbol
            ),
            policy=TRIGGER_READ_RETRY,
        )

    async def get(
        self,
        *,
        account: AccountScope | None = None,
        trigger_id: str | int,
        sub_account_id: str | int | None = None,
    ) -> Trigger | None:
        """Read one trigger.

        After an answered :meth:`modify`, :meth:`pause` or :meth:`resume`, the
        read shows the change or answers ``unavailable`` (HTTP 503) until it
        can. This method resends the same request on ``unavailable``: after
        25 ms, doubling up to 500 ms, for about 2 seconds, then raises
        ``PolyesterServerError``.

        With the catalogs loaded, the trigger's ``symbol`` names its pair. A
        trigger that has ended stays readable with no expiry.
        """
        request = GetTriggerRequest(
            trigger_id=id_value(GetTriggerRequest, "trigger_id", trigger_id)
        )
        parsed_sub = parse_optional_subaccount_id(
            self._resolve_sub_account_id(sub_account_id, account=account)
        )
        if parsed_sub is not None:
            request.subaccount_id = parsed_sub
        # Decoded with the pair's catalog scales: a load in progress is
        # awaited, and a failed one leaves the quantities unscaled.
        await self._ensure_catalogs(required=False)
        return await unary_auth_decoded_retry_unavailable(
            self._transport,
            TriggersServiceClient,
            lambda client, req: client.get_trigger(req),
            request,
            echoed(
                "GetTrigger",
                "trigger_id",
                id_text(request, "trigger_id"),
                lambda msg: id_text(msg.trigger, "trigger_id") if msg.HasField("trigger") else None,
                functools.partial(
                    get_trigger_from_proto, scales=self._order_scales, symbols=self._symbol
                ),
            ),
            policy=TRIGGER_READ_RETRY,
        )

    async def create(
        self,
        *,
        account: AccountScope | None = None,
        symbol: str,
        trigger_type: str,
        side: str,
        qty: str,
        trigger_price: str | None = None,
        order_type: str | None = None,
        limit_price: str | Decimal | Price | None = None,
        trigger_price_source: str | None = None,
        tif: str | None = None,
        sub_account_id: str | int | None = None,
        client_trigger_id: str | None = None,
        post_only: bool = False,
        fee_asset: str | None = None,
        self_trade_prevention_mode: str | None = None,
        trailing_distance_ticks: int | None = None,
        trailing_distance_bps: int | None = None,
        activation_price: str | None = None,
        max_slippage_ticks: int | None = None,
        max_slippage_bps: int | None = None,
        twap_duration_ms: int | None = None,
        twap_slice_interval_ms: int | None = None,
        jitter_enabled: bool | None = None,
        slice_size_variance_bps: int | None = None,
        ladder_price_min: str | None = None,
        ladder_price_max: str | None = None,
        ladder_levels: int | None = None,
        ladder_distribution: str | None = None,
        ladder_prices: Sequence[str | Decimal | Price] | None = None,
        ladder_ratio_bps: int | None = None,
        ladder_weights_bps: Sequence[int] | None = None,
        pov_participation_rate_bps: int | None = None,
        pov_duration_ms: int | None = None,
    ) -> TriggerMutationResult:
        """Create a standalone trigger.

        Options for another strategy or child execution raise
        ``PolyesterValidationError`` before sending. Trailing distances and
        ``activation_price`` apply only to ``trailing_stop``; TWAP, ladder and
        POV settings apply only to their respective strategies.

        A TWAP requires ``twap_duration_ms`` (at least 1000) and
        ``twap_slice_interval_ms`` (at least 100, and no longer than the
        duration). Each is an ``int``: a value outside the contract's range, a
        ``float`` or a ``bool`` raises ``PolyesterValidationError`` before
        sending. ``jitter_enabled=True`` starts each slice at a random time
        within its own interval; slices still run in order, one per interval.
        ``slice_size_variance_bps`` (0 to 2000, 20% of the even slice) varies
        each slice's size around the even slice, in whole lots of the step
        size, with the total unchanged; 0 places even slices. Both default to
        off, and a variance outside 0 to 2000 raises
        ``PolyesterValidationError`` with
        ``ERROR_CODE_TWAP_SIZE_VARIANCE_INVALID`` before sending, after the
        duration and interval checks.

        A ladder (``trigger_type="ladder"``) places 2 to 100 limit GTC orders
        together, at either a range or prices of your own. A range is
        ``ladder_price_min``, ``ladder_price_max`` and ``ladder_levels`` (2 to
        100): it includes both ends, and each level between them is floored to
        the tick. ``ladder_prices`` instead sets every level's price, 2 to 100
        of them, strictly increasing. ``ladder_distribution`` is required and
        splits ``qty`` over the levels in ascending price order: ``even``,
        ``linear_increasing`` (weights 1 to N), ``linear_decreasing`` (N to 1),
        ``exponential`` (each weight the previous one times
        ``ladder_ratio_bps / 10000``, which it requires: 1000 to 100000, not
        10000) or ``custom`` (``ladder_weights_bps``, one positive weight per
        price, totaling 10000). Only ``exponential`` takes a ratio and only
        ``custom`` takes weights. ``qty`` is split in whole ``step_size`` lots,
        each share floored, and the lots left go one each to the largest
        remainders, the higher price first on ties: 8 lots over 3 even levels
        are 2, 3 and 3. With the market's spot config loaded, a total off the
        step raises ``PolyesterValidationError`` with
        ``ERROR_CODE_QTY_STEP_SIZE`` before sending, and a level under the
        market's minimum size or notional raises
        :class:`~polyester.errors.LadderLevelRefusal`
        (``ERROR_CODE_LADDER_LEVEL_REJECTED`` with its ``cause_code`` and
        zero-based ``level_index``), as the server would refuse the whole
        create.

        A percent-of-volume order (``trigger_type="pov"``) buys or sells
        ``qty`` by trading ``pov_participation_rate_bps`` (100 to 5000, 1% to
        50%) of the market's traded volume, never at a price worse than its
        ``limit_price``, until it is filled, canceled or ``pov_duration_ms``
        (60000 to 86400000, one minute to a day) ends. All three are required.
        Its slices are limit IOC orders at the limit price: it takes ``limit``
        or no ``order_type``, ``ioc`` or no ``tif``, and no trigger price,
        trigger price source, ``post_only`` or slippage cap. Refused before
        sending, in this order: the side; an option a POV does not take
        (those, or another strategy's); then, after the quantity and fee
        asset checks every trigger makes, a limit price left out, zero or
        negative (``ERROR_CODE_POV_LIMIT_PRICE_REQUIRED``; one that does not
        parse is ``ERROR_CODE_BAD_PRICE``), the rate
        (``ERROR_CODE_POV_RATE_INVALID``) and the duration
        (``ERROR_CODE_POV_DURATION_INVALID``). A POV supports only cancel:
        modify, pause and resume answer ``ERROR_CODE_TRIGGER_NOT_MODIFIABLE``,
        as for a TWAP. A slice that would leave less than the market's smallest
        order requests the whole remainder when it fits in one limit order, so
        a POV can fill more than its share by less than one smallest order; a
        POV left with less than the smallest order completes with it unfilled.

        ``trailing_distance_ticks`` is a price delta in 1e-9 quote-unit ticks, the
        scale of every price tick: on BTC-USDT, 50 USDT is ``50_000_000_000`` and
        0.5 USDT is ``500_000_000`` (``int(Decimal("0.5").scaleb(9))``). It is not a
        count of the pair's tick size. ``trailing_distance_bps`` is 1 to 10000
        for a buy and 1 to 9999 for a sell (at 100% a sell's trigger price
        would be zero): a sell's 10000 raises ``PolyesterValidationError`` with
        code ``ERROR_CODE_TRAILING_DISTANCE_INVALID`` before sending.

        ``order_type`` is ``market`` or ``limit``; left out, it is ``market``
        for a stop-loss, take-profit, trailing stop or TWAP. A ladder places
        limit GTC orders only, and a POV limit IOC orders only: each takes
        ``limit`` or no ``order_type``, and any other value raises
        ``PolyesterValidationError`` before sending.

        ``limit_price`` is the child's limit price for a limit stop-loss or
        take-profit, and a POV's required limit price. For
        ``trigger_type="trailing_stop"`` with ``side="buy"`` it is the required
        maximum price, the most the child pays per unit (a 9-decimal string or
        ``Decimal``, or ``Price.from_ticks`` for ticks); a sell trailing stop
        takes none. The maximum price is fixed at create.

        ``tif`` is the child's time in force. A limit stop-loss or take-profit
        child takes ``gtc`` (the default when unset), ``ioc`` or ``fok``; ladder
        and TWAP limit slices take ``gtc``. A market child, a trailing stop and
        a POV's slices always execute IOC: they take ``ioc`` or no ``tif``, and
        ``gtc`` or ``fok`` raises ``PolyesterValidationError`` before sending.

        ``trigger_price_source`` (``last``, ``index`` or ``mark``) sets the
        price a stop-loss, take-profit or trailing stop watches; unset means
        the last trade price.

        A stop-loss or take-profit with a market child whose protection price
        at its trigger price is not positive (its slippage cap leaves none) is
        refused at creation with ``ERROR_CODE_MAX_SLIPPAGE_INVALID``, for a
        sell as for a buy, rather than failing when it fires.

        ``self_trade_prevention_mode`` is ``expire_taker``, ``expire_maker``
        (the server's default when unset), ``expire_both`` or ``decrement``,
        and applies to the orders the trigger places.

        ``client_trigger_id`` identifies this create. Left out (``None``), the SDK
        generates one, which reads back on the trigger. An ID you choose and
        keep is what lets you find the trigger after an unknown outcome, so set
        one when you may need to. It is sent unchanged: 1 to 36 bytes of UTF-8
        without NUL (U+0000), as the contract takes it; an empty or longer one, or
        one with a NUL, raises
        ``PolyesterValidationError`` with code
        ``ERROR_CODE_CLIENT_TRIGGER_ID_INVALID`` before sending.
        """
        # The handler authorises the sub-account first, then looks the market
        # up: a market the catalogs do not list gives way to a refused
        # sub-account, and request validation's refusals of a known market
        # still come before it. A catalog load that fails is raised as it is.
        scope, held_scope = self._held_sub_account_id(sub_account_id, account=account)

        def build(pair_id: int, pair_scale: int) -> Any:
            return create_trigger_to_proto(
                symbol=symbol,
                symbol_id=pair_id,
                trigger_type=trigger_type,
                trigger_price=trigger_price,
                side=side,
                qty=qty,
                order_type=order_type,
                limit_price=limit_price,
                trigger_price_source=trigger_price_source,
                tif=tif,
                sub_account_id=scope,
                client_trigger_id=client_trigger_id,
                post_only=post_only,
                fee_asset=fee_asset,
                self_trade_prevention_mode=self_trade_prevention_mode,
                trailing_distance_ticks=trailing_distance_ticks,
                trailing_distance_bps=trailing_distance_bps,
                activation_price=activation_price,
                max_slippage_ticks=max_slippage_ticks,
                max_slippage_bps=max_slippage_bps,
                twap_duration_ms=twap_duration_ms,
                twap_slice_interval_ms=twap_slice_interval_ms,
                jitter_enabled=jitter_enabled,
                slice_size_variance_bps=slice_size_variance_bps,
                ladder_price_min=ladder_price_min,
                ladder_price_max=ladder_price_max,
                ladder_levels=ladder_levels,
                ladder_distribution=ladder_distribution,
                ladder_prices=ladder_prices,
                ladder_ratio_bps=ladder_ratio_bps,
                ladder_weights_bps=ladder_weights_bps,
                pov_participation_rate_bps=pov_participation_rate_bps,
                pov_duration_ms=pov_duration_ms,
                quantity_scale=pair_scale,
            )

        # A mistake request validation refuses needs no pair: it comes before
        # the sub-account and the market lookup.
        with (
            schema_before_market(lambda: build(_stand_in_symbol_id(qty), _stand_in_scale(qty))),
            held_before(held_scope),
        ):
            await self._ensure_catalogs()
            symbol_id: int | None = None
            if self._wait_for_catalogs is not None:
                # The catalogs are loaded: an unknown symbol is refused as unknown,
                # not for its scale. Without hydration the scale is checked first.
                symbol_id = resolve_symbol_id(
                    self._catalogs, symbol=symbol, symbol_id=None, label="triggers.create"
                )
            scale = resolve_quantity_scale(self._catalogs, symbol, qty)
            if symbol_id is None:
                symbol_id = resolve_symbol_id(
                    self._catalogs, symbol=symbol, symbol_id=None, label="triggers.create"
                )
        with validation_order(held_scope):
            request = build(symbol_id, scale)
            # The account cell's whole-lot split, after the handler's checks.
            if self._catalogs is not None and not self._catalogs.is_unusable:
                check_ladder_lots(request, self._catalogs._pair_for_symbol(symbol))
        return await unary_auth_decoded(
            self._transport,
            TriggersServiceClient,
            lambda client, req: client.create_trigger(req),
            request,
            trigger_mutation_from_proto,
        )

    async def cancel(
        self,
        *,
        account: AccountScope | None = None,
        trigger_id: str | int,
        sub_account_id: str | int | None = None,
        dry_run: bool = False,
    ) -> TriggerMutationResult:
        """Cancel a trigger (a TWAP's, ladder's or POV's open child orders with it).

        A trigger that has ended (completed, canceled or failed) is refused
        ``ERROR_CODE_TRIGGER_STATUS_INVALID`` (HTTP 400) for at least 90
        seconds after it ends; after that the server may answer
        ``ERROR_CODE_TRIGGER_NOT_FOUND`` instead. That includes a repeat of
        a cancel that succeeded: it no longer returns the canceled trigger.
        For a trigger you know you created, both mean "already ended": read
        it with :meth:`get` for how it ended.
        :func:`~polyester.errors.is_trigger_already_ended` tells the first
        apart; ``TRIGGER_NOT_FOUND`` also names an ID that is none of the
        account's triggers, so the helper leaves it out.

        ``dry_run=True`` sends the cancel as a preview only: the result's
        ``dry_run_result`` (a :class:`~polyester.models.DryRunResult`) says
        what it would do now, and nothing is changed, reserved or claimed.
        A refusal the cancel itself would get is reported in
        ``dry_run_result.rejection`` with the same code; the exchange decides
        again when it is sent for real. A dry run counts against the
        account's trading read budget. ``dry_run`` that is not a ``bool``
        raises :class:`PolyesterValidationError`. A dry run is sent as JSON
        whatever the client's ``wire_format`` is, so a server that does not
        know this ``dry_run`` refuses it (:class:`PolyesterApiError`,
        ``invalid_argument``) and applies nothing.
        """
        # The ID is checked before the account scope, as before.
        built = call(pure._cancel_trigger, trigger_id)
        scope = self._resolve_sub_account_id(sub_account_id, account=account)
        request = message(call(pure._account, built, scope), CancelTriggerRequest())
        request.dry_run = check_dry_run(dry_run)
        return await unary_auth_decoded(
            self._transport,
            TriggersServiceClient,
            lambda client, req: client.cancel_trigger(req),
            request,
            trigger_mutation_from_proto,
        )

    async def create_oco(
        self,
        *,
        account: AccountScope | None = None,
        symbol: str,
        side: str,
        qty: str,
        take_profit: RiskLeg | dict[str, Any],
        stop_loss: RiskLeg | dict[str, Any],
        client_list_id: str | None = None,
        self_trade_prevention_mode: str | None = None,
        sub_account_id: str | int | None = None,
    ) -> CreateOcoResult:
        """Create an OCO (one-cancels-the-other): a take-profit and a stop-loss
        over a quantity the account already holds.

        Both legs trade ``side`` for ``qty``. The quantity is reserved once,
        when the OCO is created, and both legs share it, so it can be sold or
        bought only once. A ``sell`` OCO protects a held base position: its
        take-profit is above the last price and its stop-loss below it. A
        ``buy`` OCO spends held quote: its take-profit is below the last price
        and its stop-loss above it.

        ``take_profit`` and ``stop_loss`` each take a ``RiskLeg`` or a dict, as
        an order's attached take-profit and stop-loss do: ``trigger_price``,
        ``order_type`` (``market``, the default, places a market order (IOC);
        ``limit`` places a resting limit order (GTC) at ``limit_price``) and
        ``trigger_price_source`` (``last``, the default, or ``index``).
        A dict may spell a field in snake_case or camelCase (``trigger_price`` or
        ``triggerPrice``). A key set to ``None`` counts as absent. When a field or an
        object is given in both spellings, each is checked as it would be alone, and
        one that is refused raises its own error; two that pass must encode alike
        (``"90"`` and ``"90.0"``, ``last`` and ``last_price``), or
        :class:`PolyesterValidationError` names both keys. The one encoding is sent.

        The first leg to reach its trigger price places its order for the
        OCO's remaining quantity. If that order fills only partly, the other
        leg keeps protecting the rest. Cancelling either leg with
        :meth:`cancel`, or the OCO with :meth:`cancel_oco`, cancels both.
        Cancelling all orders and the cancel-all-after timer leave an OCO with
        no working order alone; a leg's working order they cancel cancels the
        OCO. An OCO whose trigger price the last price has already reached is
        accepted, then both legs are rejected with
        ``TRIGGER_WOULD_TRIGGER_IMMEDIATELY``: read the legs for their status.

        ``self_trade_prevention_mode`` is ``expire_taker``, ``expire_maker``
        (the server's default when unset) or ``expire_both``. ``decrement`` is
        not supported on an OCO and raises :class:`PolyesterValidationError`
        before sending, as a leg's ``trigger_price_source`` ``mark`` does.

        ``client_list_id`` identifies this create: 1 to 36 ASCII letters,
        digits, ``.``, ``_``, ``:``, ``/`` or ``-``, the client order ID rule,
        sent exactly as given. Left out, the SDK generates one,
        which the result echoes. Both legs read the OCO back on
        ``Trigger.order_list_id`` and ``Trigger.client_list_id``. Sending the
        same create again with the same ``client_list_id`` returns the same
        OCO while it is active and for 90 seconds after both legs end; a
        different create with the same ID is refused
        ``CONFLICT_DUPLICATE_CLIENT_TRIGGER_ID``. A create not confirmed in
        time raises an error for which ``mutation_outcome_unknown`` is true
        (``TRIGGER_CREATE_OUTCOME_UNKNOWN``): the OCO may exist, so look for
        its legs with ``list(client_list_id=...)`` before retrying. An ID you
        choose and keep is what lets you do that, so set one when you may need
        to. One outside that rule (empty, over 36 characters, with spaces or
        other characters) raises ``PolyesterValidationError`` before sending.
        """
        # The handler authorises the sub-account first, then looks the market
        # up: a market the catalogs do not list gives way to a refused
        # sub-account, and request validation's refusals of a known market
        # still come before it. A catalog load that fails is raised as it is.
        scope, held_scope = self._held_sub_account_id(sub_account_id, account=account)

        def build(pair_id: int, pair_scale: int) -> Any:
            return create_oco_to_proto(
                symbol=symbol,
                symbol_id=pair_id,
                side=side,
                qty=qty,
                take_profit=take_profit,
                stop_loss=stop_loss,
                quantity_scale=pair_scale,
                client_list_id=client_list_id,
                self_trade_prevention_mode=self_trade_prevention_mode,
                sub_account_id=scope,
            )

        # A mistake request validation refuses needs no pair: it comes before
        # the sub-account and the market lookup.
        with (
            schema_before_market(lambda: build(_stand_in_symbol_id(qty), _stand_in_scale(qty))),
            held_before(held_scope),
        ):
            await self._ensure_catalogs()
            symbol_id: int | None = None
            if self._wait_for_catalogs is not None:
                # The catalogs are loaded: an unknown symbol is refused as unknown,
                # not for its scale. Without hydration the scale is checked first.
                symbol_id = resolve_symbol_id(
                    self._catalogs, symbol=symbol, symbol_id=None, label="triggers.create_oco"
                )
            scale = resolve_quantity_scale(self._catalogs, symbol, qty)
            if symbol_id is None:
                symbol_id = resolve_symbol_id(
                    self._catalogs, symbol=symbol, symbol_id=None, label="triggers.create_oco"
                )
        with validation_order(held_scope):
            request = build(symbol_id, scale)
        return await unary_auth_decoded(
            self._transport,
            TriggersServiceClient,
            lambda client, req: client.create_oco(req),
            request,
            create_oco_from_proto,
        )

    async def cancel_oco(
        self,
        *,
        account: AccountScope | None = None,
        order_list_id: str | int,
        sub_account_id: str | int | None = None,
        dry_run: bool = False,
    ) -> CancelOcoResult:
        """Cancel an OCO by the ``order_list_id`` :meth:`create_oco` returned.

        Both legs end canceled and the OCO's reserved quantity is released.

        An OCO ID :meth:`create_oco` returned for the same account is refused
        ``ERROR_CODE_TRIGGER_STATUS_INVALID`` or
        ``ERROR_CODE_TRIGGER_NOT_FOUND`` once the OCO has ended: treat either
        as already done. An ID that is not an OCO of the account, such as a
        trigger, leg or order ID or another account's OCO ID, is refused with
        either code too, and nothing is canceled. Neither code alone shows
        that the ID named an OCO: read the legs (:meth:`list` with
        ``order_list_id``, or :meth:`get` by each leg's trigger ID) to tell an
        ended OCO from an ID that names none.

        ``dry_run=True`` sends the cancel as a preview only: the result's
        ``dry_run_result`` (a :class:`~polyester.models.DryRunResult`) says
        what it would do now, and nothing is changed, reserved or claimed.
        A refusal the cancel itself would get is reported in
        ``dry_run_result.rejection`` with the same code; the exchange decides
        again when it is sent for real. A dry run counts against the
        account's trading read budget. ``dry_run`` that is not a ``bool``
        raises :class:`PolyesterValidationError`. A dry run is sent as JSON
        whatever the client's ``wire_format`` is, so a server that does not
        know this ``dry_run`` refuses it (:class:`PolyesterApiError`,
        ``invalid_argument``) and applies nothing.
        """
        request = CancelOcoRequest(
            order_list_id=id_value(CancelOcoRequest, "order_list_id", order_list_id)
        )
        parsed_sub = parse_optional_subaccount_id(
            self._resolve_sub_account_id(sub_account_id, account=account)
        )
        if parsed_sub is not None:
            request.subaccount_id = parsed_sub
        request.dry_run = check_dry_run(dry_run)
        return await unary_auth_decoded(
            self._transport,
            TriggersServiceClient,
            lambda client, req: client.cancel_oco(req),
            request,
            cancel_oco_from_proto,
        )

    async def batch_cancel(
        self,
        *,
        account: AccountScope | None = None,
        trigger_ids: Sequence[str | int],
        sub_account_id: str | int | None = None,
        request_id: str | None = None,
    ) -> BatchCancelTriggersResult:
        """Cancel up to 50 triggers in one request.

        Each trigger is canceled as :meth:`cancel` cancels it (a TWAP's or
        ladder's open child orders with it) and answered on its own in
        ``results``, in the order of ``trigger_ids``: ``accepted``, and the
        trigger's events report when it is canceled, or ``rejected`` with a
        ``code``. One item's rejection does not stop the others.
        ``TRIGGER_NOT_FOUND`` names an ID that is none of the account's
        triggers, and ``TRIGGER_STATUS_INVALID`` a trigger that has already
        ended: treat it as done. Retry an item rejected
        ``RATE_LIMIT_EXCEEDED``, ``PAIR_BACKLOGGED`` or
        ``TRIGGER_CONTROL_IN_PROGRESS`` in a new request with a new
        ``request_id``. Each trigger counts one against the account's cancel
        rate limit, as a :meth:`cancel` does.

        ``trigger_ids`` takes 1 to 50 distinct trigger IDs; cancel more with
        further requests. An empty, longer or repeating list, or an ID of 0,
        raises ``PolyesterValidationError`` before sending.

        ``request_id`` identifies the request for 90 seconds from the first
        attempt: sending the same ``trigger_ids`` again with it returns the
        original results and cancels nothing again, so retry a request that
        timed out unchanged. After that a repeat is a new request. The same
        ``request_id`` with other ``trigger_ids`` rejects every item with
        ``CONFLICT_IDEMPOTENCY_KEY_REUSE``. It is sent exactly as given: one
        that is not 1 to 64 of ``[A-Za-z0-9._:/-]``, an empty, blank or padded
        one included, raises ``PolyesterValidationError`` before sending,
        never trimmed or replaced. Left out (``None``), the SDK generates one;
        set one you keep when you may need to retry.
        """
        # Request validation's refusals (the request_id, trigger_ids) come before
        # the handler's refusal of a sub-account of 0.
        batch_cancel_triggers_to_proto(trigger_ids=trigger_ids, request_id=request_id)
        _refuse_zero_batch_cancel_subaccount(sub_account_id, account)
        scoped = self._resolve_sub_account_id(sub_account_id, account=account)
        request = batch_cancel_triggers_to_proto(
            trigger_ids=trigger_ids, sub_account_id=scoped, request_id=request_id
        )
        return await unary_auth_decoded(
            self._transport,
            TriggersServiceClient,
            lambda client, req: client.batch_cancel_triggers(req),
            request,
            lambda response: batch_cancel_triggers_from_proto(
                response, items=len(request.trigger_ids)
            ),
        )

    async def cancel_all(
        self,
        *,
        account: AccountScope | None = None,
        sub_account_id: str | int | None = None,
        symbol: str | None = None,
        symbols: Sequence[str] | None = None,
        symbol_ids: Sequence[int] | None = None,
        side: str | None = None,
        trigger_types: Sequence[str] | None = None,
        dry_run: bool = False,
        request_id: str | None = None,
    ) -> CancelAllTriggersResult:
        """Cancel every trigger of the account that matches, in one request.

        It cancels triggers only, never an order: a TWAP's working slice, a
        ladder's open levels and an attached leg's working exit end with their
        trigger, but an order a stop already placed stays open. Each matching
        trigger ends canceled (reason ``cancel_all``), releases its reserved
        funds and places no order after the answer. An order's attached
        take-profit, stop-loss and trailing legs end together, and so do an
        OCO's two legs: when one matches, all are canceled and counted in
        ``matched_triggers``. A ``dry_run`` counts the matches and cancels
        nothing. The answer lists no trigger IDs: read the triggers again.

        ``symbol``, ``symbols`` or ``symbol_ids`` select up to 100 pairs (none
        matches every pair). A supplied symbol must name a pair: a blank
        ``symbol``, or a blank entry in ``symbols``, raises
        ``PolyesterValidationError`` instead of matching every pair; leave them
        out to cancel on every pair. ``side`` is ``buy`` or ``sell`` (none matches
        both: a trigger matches the side its orders trade on);
        ``trigger_types`` takes up to 5 of ``stop_loss``, ``take_profit``,
        ``trailing_stop``, ``twap``, ``ladder`` and ``pov``, as :meth:`list`
        reports them (none matches every type).

        What it cancels is fixed when its ``request_id`` is first accepted:
        triggers created later keep running. A retry with the same
        ``request_id`` and criteria within two minutes returns the original
        count and cancels nothing again, so retry a request that timed out or
        answered ``ORDER_CANCEL_OUTCOME_UNKNOWN`` unchanged; the same
        ``request_id`` with other criteria is refused
        ``CONFLICT_IDEMPOTENCY_KEY_REUSE``. Generate it once per user action
        and keep it: a retry needs the same key and criteria. It is sent
        exactly as given: one that is empty, padded or otherwise malformed is
        refused, never replaced. Left out (``None``), the SDK generates one but
        does not return it, so such a request cannot be retried safely; supply
        your own whenever a retry may follow.
        Every
        request, a dry run or a retry included, counts 10 against the
        account's cancel rate limit. While it is ending an order's attached
        legs, a modify of that order that adds or changes an attached leg is
        refused with the retryable ``ORDER_MODIFY_IN_PROGRESS``: retry the
        modify once the legs have ended.
        """
        # A malformed filter must never read as "every pair": a blank name, or
        # a str, raw bytes or mapping where a list belongs, is refused before
        # anything is sent. An empty list is a deliberate "every pair".
        if symbol is not None and not isinstance(symbol, str):
            raise PolyesterValidationError(
                f"triggers.cancel_all symbol must be a pair name, not {type(symbol).__name__}"
            )
        if symbol is not None and not symbol.strip():
            raise PolyesterValidationError(
                "triggers.cancel_all symbol must not be blank; leave it out to match every pair"
            )
        symbol_list = _cancel_all_symbols(symbols)
        id_list = None if symbol_ids is None else cancel_all_trigger_symbol_ids(symbol_ids)
        # A refused request_id is held and the catalogs are read as they stand,
        # not awaited; the request is then refused in the server's order.
        held = request_id_refusal(request_id, request=CancelAllTriggersRequest)
        if (symbol or symbol_list) and held is None:
            await self._ensure_catalogs()
        with validation_order(held):
            # The handler authorises the sub-account after request validation.
            scope, held_scope = self._held_sub_account_id(sub_account_id, account=account)
            with validation_order(held_scope):
                request = cancel_all_triggers_to_proto(
                    sub_account_id=scope,
                    symbol_ids=resolve_cancel_all_symbol_ids(
                        self._catalogs,
                        symbol=symbol,
                        symbols=symbol_list,
                        symbol_ids=id_list,
                        label="triggers.cancel_all",
                        request=CancelAllTriggersRequest,
                    ),
                    side=side,
                    trigger_types=trigger_types,
                    dry_run=dry_run,
                    request_id=request_id,
                )
        return await unary_auth_decoded(
            self._transport,
            TriggersServiceClient,
            lambda client, req: client.cancel_all_triggers(req),
            request,
            cancel_all_triggers_from_proto,
        )

    async def modify(
        self,
        *,
        account: AccountScope | None = None,
        trigger_id: str | int,
        symbol: str | None = None,
        symbol_id: int | None = None,
        sub_account_id: str | int | None = None,
        trigger_price: str | Decimal | Price | None = None,
        trailing_distance_ticks: int | None = None,
        trailing_distance_bps: int | None = None,
        activation_price: str | Decimal | Price | None = None,
        max_slippage_ticks: int | None = None,
        max_slippage_bps: int | None = None,
        dry_run: bool = False,
    ) -> TriggerMutationResult:
        """Patch a live trigger; omitted fields stay unchanged.

        Without ``symbol``/``symbol_id`` the trigger's own market is used; when
        given, it must be that market, and an API key limited to specific
        markets must give it. A ``Price`` bound to another market is refused
        when ``symbol`` or ``symbol_id`` is given. A child's limit price is
        fixed at creation: cancel the trigger and create a new one to change
        it. ``max_slippage_bps`` is any int32 from 0, as the contract takes
        it: the patch names only the trigger, so the server decides by side
        and type. A buy stop-loss or take-profit with a market child accepts
        up to 10000; above that a stop-loss or take-profit answers
        ``ERROR_CODE_SLIPPAGE_BPS_INVALID`` and a trailing stop
        ``ERROR_CODE_MAX_SLIPPAGE_INVALID``, as does a sell's or a trailing
        stop's 10000. A negative value raises ``PolyesterValidationError``
        before sending. ``0`` clears a cap (ticks or bps) and a market child
        falls back to the pair's default slippage.
        ``trailing_distance_ticks`` is a price delta in 1e-9 quote-unit ticks, as on
        ``create`` (``500_000_000`` is 0.5 quote units). ``trailing_distance_bps``
        is 1 to 10000: the patch carries no side, so it is sent, but a SELL
        trailing stop takes at most 9999 and the server answers
        ``ERROR_CODE_TRAILING_DISTANCE_INVALID`` for its 10000.

        A trigger that has ended (completed, canceled or failed) is refused
        ``ERROR_CODE_TRIGGER_STATUS_INVALID`` (HTTP 400) for at least 90
        seconds after it ends; after that the server may answer
        ``ERROR_CODE_TRIGGER_NOT_FOUND`` instead.
        For a trigger you know you created, both mean "already ended": read
        it with :meth:`get` for how it ended.
        :func:`~polyester.errors.is_trigger_already_ended` tells the first
        apart; ``TRIGGER_NOT_FOUND`` also names an ID that is none of the
        account's triggers, so the helper leaves it out.
        An ended ladder, TWAP or POV answers the same; a running one still
        answers ``ERROR_CODE_TRIGGER_NOT_MODIFIABLE``, since it supports only
        cancel.

        ``dry_run=True`` sends the modification as a preview only: the result's
        ``dry_run_result`` (a :class:`~polyester.models.DryRunResult`) says
        what it would do now, and nothing is changed, reserved or claimed.
        A refusal the modification itself would get is reported in
        ``dry_run_result.rejection`` with the same code; the exchange decides
        again when it is sent for real. A dry run counts against the
        account's trading read budget. ``dry_run`` that is not a ``bool``
        raises :class:`PolyesterValidationError`. A dry run is sent as JSON
        whatever the client's ``wire_format`` is, so a server that does not
        know this ``dry_run`` refuses it (:class:`PolyesterApiError`,
        ``invalid_argument``) and applies nothing.
        """
        # Request validation's trigger_id comes first, before the catalogs are
        # awaited and before the market is checked. It lists the patch's fields
        # with a trigger ID of 0 and answers the first precise code among them,
        # so such a field's refusal answers instead.
        try:
            trigger_id_to_int(trigger_id, ModifyTriggerRequest)
        except PolyesterValidationError as exc:
            if not exc.violations:
                raise
            modify_trigger_to_proto(
                trigger_id=trigger_id,
                trigger_price=trigger_price,
                trailing_distance_ticks=trailing_distance_ticks,
                trailing_distance_bps=trailing_distance_bps,
                activation_price=activation_price,
                max_slippage_ticks=max_slippage_ticks,
                max_slippage_bps=max_slippage_bps,
            )
            raise
        # The handler authorises the sub-account first, then looks the market
        # up: a market the catalogs do not list gives way to a refused
        # sub-account, and request validation's refusals of a known market
        # still come before it. A catalog load that fails is raised as it is.
        scope, held_scope = self._held_sub_account_id(sub_account_id, account=account)
        with held_before(held_scope):
            resolved_symbol_id = await self._optional_control_symbol_id(
                symbol=symbol, symbol_id=symbol_id, label="triggers.modify"
            )
            prices = (trigger_price, activation_price)
            if resolved_symbol_id and any(
                isinstance(price, Price) and price.symbol is not None for price in prices
            ):
                await self._ensure_catalogs()
            # A bound price is checked against the named market; one that can't
            # be named can't be checked, so the price is refused.
            market = call(
                pure._bound_market,
                resolved_symbol_id,
                prices,
                catalog_lookup(self._catalogs),
                "triggers.modify",
            )
        with validation_order(held_scope):
            request = modify_trigger_to_proto(
                trigger_id=trigger_id,
                symbol_id=resolved_symbol_id,
                symbol=market,
                sub_account_id=scope,
                trigger_price=trigger_price,
                trailing_distance_ticks=trailing_distance_ticks,
                trailing_distance_bps=trailing_distance_bps,
                activation_price=activation_price,
                max_slippage_ticks=max_slippage_ticks,
                max_slippage_bps=max_slippage_bps,
            )
        request.dry_run = check_dry_run(dry_run)
        return await unary_auth_decoded(
            self._transport,
            TriggersServiceClient,
            lambda client, req: client.modify_trigger(req),
            request,
            trigger_mutation_from_proto,
        )

    async def pause(
        self,
        *,
        account: AccountScope | None = None,
        trigger_id: str | int,
        sub_account_id: str | int | None = None,
        dry_run: bool = False,
    ) -> TriggerMutationResult:
        """Pause a live trigger.

        A trigger that has ended (completed, canceled or failed) is refused
        ``ERROR_CODE_TRIGGER_STATUS_INVALID`` (HTTP 400) for at least 90
        seconds after it ends; after that the server may answer
        ``ERROR_CODE_TRIGGER_NOT_FOUND`` instead.
        For a trigger you know you created, both mean "already ended": read
        it with :meth:`get` for how it ended.
        :func:`~polyester.errors.is_trigger_already_ended` tells the first
        apart; ``TRIGGER_NOT_FOUND`` also names an ID that is none of the
        account's triggers, so the helper leaves it out.

        ``dry_run=True`` sends the pause as a preview only: the result's
        ``dry_run_result`` (a :class:`~polyester.models.DryRunResult`) says
        what it would do now, and nothing is changed, reserved or claimed.
        A refusal the pause itself would get is reported in
        ``dry_run_result.rejection`` with the same code; the exchange decides
        again when it is sent for real. A dry run counts against the
        account's trading read budget. ``dry_run`` that is not a ``bool``
        raises :class:`PolyesterValidationError`. A dry run is sent as JSON
        whatever the client's ``wire_format`` is, so a server that does not
        know this ``dry_run`` refuses it (:class:`PolyesterApiError`,
        ``invalid_argument``) and applies nothing.
        """
        request = PauseTriggerRequest(trigger_id=trigger_id_to_int(trigger_id, PauseTriggerRequest))
        parsed_sub = parse_optional_subaccount_id(
            self._resolve_sub_account_id(sub_account_id, account=account)
        )
        if parsed_sub is not None:
            request.subaccount_id = parsed_sub
        request.dry_run = check_dry_run(dry_run)
        return await unary_auth_decoded(
            self._transport,
            TriggersServiceClient,
            lambda client, req: client.pause_trigger(req),
            request,
            trigger_mutation_from_proto,
        )

    async def resume(
        self,
        *,
        account: AccountScope | None = None,
        trigger_id: str | int,
        symbol: str | None = None,
        symbol_id: int | None = None,
        sub_account_id: str | int | None = None,
        dry_run: bool = False,
    ) -> TriggerMutationResult:
        """Resume a paused trigger; ``symbol`` is optional as for :meth:`modify`.

        A trigger that has ended (completed, canceled or failed) is refused
        ``ERROR_CODE_TRIGGER_STATUS_INVALID`` (HTTP 400) for at least 90
        seconds after it ends; after that the server may answer
        ``ERROR_CODE_TRIGGER_NOT_FOUND`` instead.
        For a trigger you know you created, both mean "already ended": read
        it with :meth:`get` for how it ended.
        :func:`~polyester.errors.is_trigger_already_ended` tells the first
        apart; ``TRIGGER_NOT_FOUND`` also names an ID that is none of the
        account's triggers, so the helper leaves it out.

        Read the status a resume leaves from the result rather than assume
        ``"armed"``: a standalone stop-loss or take-profit resumes ``"armed"``;
        a trailing stop ``"armed"``, or ``"created"`` while its activation
        price has not activated it; an attached leg ``"running"`` once its
        parent order has a settled fill, else ``"created"``; an OCO leg
        ``"running"``. A TWAP, ladder or POV cannot be paused or resumed.

        The trigger is checked at once: when the latest price has already
        passed its trigger price, it places its order immediately. A standalone
        stop-loss, take-profit or trailing stop is refused on a market that
        would refuse creating it now, with the code a create gets there, such
        as ``ERROR_CODE_MARKET_HALTED``, and stays paused. When the answer to a
        resume is lost and it is sent again,
        ``ERROR_CODE_TRIGGER_STATUS_INVALID`` can mean the trigger has already
        placed its order: read the trigger before acting on it.

        ``dry_run=True`` sends the resume as a preview only: the result's
        ``dry_run_result`` (a :class:`~polyester.models.DryRunResult`) says
        what it would do now, and nothing is changed, reserved or claimed.
        A refusal the resume itself would get is reported in
        ``dry_run_result.rejection`` with the same code; the exchange decides
        again when it is sent for real. A dry run counts against the
        account's trading read budget. ``dry_run`` that is not a ``bool``
        raises :class:`PolyesterValidationError`. A dry run is sent as JSON
        whatever the client's ``wire_format`` is, so a server that does not
        know this ``dry_run`` refuses it (:class:`PolyesterApiError`,
        ``invalid_argument``) and applies nothing.
        """
        request = ResumeTriggerRequest(
            trigger_id=trigger_id_to_int(trigger_id, ResumeTriggerRequest)
        )
        # The handler authorises the sub-account before it looks the market up.
        scope, held_scope = self._held_sub_account_id(sub_account_id, account=account)
        with held_before(held_scope):
            request.symbol_id = await self._optional_control_symbol_id(
                symbol=symbol, symbol_id=symbol_id, label="triggers.resume"
            )
        if held_scope is not None:
            raise held_scope
        parsed_sub = parse_optional_subaccount_id(scope)
        if parsed_sub is not None:
            request.subaccount_id = parsed_sub
        request.dry_run = check_dry_run(dry_run)
        return await unary_auth_decoded(
            self._transport,
            TriggersServiceClient,
            lambda client, req: client.resume_trigger(req),
            request,
            trigger_mutation_from_proto,
        )

    async def list_events(
        self,
        *,
        account: AccountScope | None = None,
        trigger_id: str | int,
        sub_account_id: str | int | None = None,
        limit: int = 50,
        event_type: str | None = None,
        page_token: str | None = None,
    ) -> TriggerEventsList:
        from typing import cast

        from polyester.codecs.decode.triggers import trigger_event_type_from_label

        validated_limit = validate_limit(limit, ListTriggerEventsRequest)
        request = ListTriggerEventsRequest(
            trigger_id=id_value(ListTriggerEventsRequest, "trigger_id", trigger_id),
            limit=validated_limit,
        )
        parsed_sub = parse_optional_subaccount_id(
            self._resolve_sub_account_id(sub_account_id, account=account)
        )
        if parsed_sub is not None:
            request.subaccount_id = parsed_sub
        if event_type is not None:
            request.event_type = cast(TriggerEventType, trigger_event_type_from_label(event_type))
        if page_token:
            request.page_token = page_token
        return await unary_auth_decoded_retry_unavailable(
            self._transport,
            TriggersServiceClient,
            lambda client, req: client.list_trigger_events(req),
            request,
            functools.partial(trigger_events_list_from_proto, symbols=self._symbol),
            policy=TRIGGER_READ_RETRY,
        )

    async def subscribe(
        self,
        *,
        account_id: str | int | None = None,
    ) -> AsyncSubscription[SubscriptionEvent[Trigger]]:
        return await subscribe_account_proto(
            self._realtime,
            channel_template="private:spot:triggers:{account_id}:proto",
            account_id=account_id,
            default_account_id=self._default_account_id,
            decode=self._decode_trigger,
        )

    async def subscribe_events(
        self,
        *,
        account_id: str | int | None = None,
    ) -> AsyncSubscription[SubscriptionEvent[TriggerEvent]]:
        return await subscribe_account_proto_batch(
            self._realtime,
            channel_template="private:spot:triggers:events:{account_id}:proto",
            account_id=account_id,
            default_account_id=self._default_account_id,
            decode_batch=functools.partial(decode_trigger_event_batch_bytes, symbols=self._symbol),
        )
