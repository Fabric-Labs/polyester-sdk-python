"""The ``wire_decode`` JSON decoders read the API's protobuf JSON exactly as
the binary decoders read the message.

Each converted decoder parses its protobuf JSON into the generated message
and returns the binary decoder's result, so the two paths agree by
construction. The repro payloads below are answers as the API sends them over
Connect JSON; the table builds a populated message for every converted
decoder and requires its JSON (``MessageToDict``, camelCase and field names
alike) to decode equal to its binary form.
"""

from __future__ import annotations

from collections.abc import Callable
from datetime import UTC, datetime
from typing import Any

import pytest
from google.protobuf.json_format import MessageToDict
from google.protobuf.message import Message
from google.protobuf.timestamp_pb2 import Timestamp

from polyester import format_public_id
from polyester.catalogs import CatalogManager
from polyester.codecs import wire_decode
from polyester.codecs.decode import api_keys as api_keys_decode
from polyester.codecs.decode import balances as balances_decode
from polyester.codecs.decode import deposit as deposit_decode
from polyester.codecs.decode import internal_transfers as internal_transfers_decode
from polyester.codecs.decode import market_data as market_data_decode
from polyester.codecs.decode import market_overview as market_overview_decode
from polyester.codecs.decode import orders as orders_decode
from polyester.codecs.decode import resolve as resolve_decode
from polyester.codecs.decode import transfers as transfers_decode
from polyester.codecs.decode import triggers as triggers_decode
from polyester.codecs.decode import withdraw as withdraw_decode
from polyester.errors import PolyesterResponseContractError
from polyester.gen.auth.v1 import api_keys_pb2, resolve_pb2
from polyester.gen.chain.deposit.v1 import deposit_pb2
from polyester.gen.chain.withdraw.v1 import withdraw_pb2
from polyester.gen.ledger.read.v1 import ledger_read_pb2
from polyester.gen.marketdata.v1 import marketdata_pb2
from polyester.gen.marketoverview.v1 import marketoverview_pb2
from polyester.gen.orders.v1 import orders_pb2
from polyester.gen.transfer.v1 import internal_transfer_pb2
from polyester.gen.triggers.v1 import triggers_pb2
from tests.ids import base58

SYMBOL = "BTC-USDT"
SYMBOL_ID = 1
BASE_SCALE = 8
QUOTE_SCALE = 6


def _catalogs() -> CatalogManager:
    catalogs = CatalogManager()
    catalogs.hydrate_spot_config(
        {
            "pairs": [
                {
                    "symbol": SYMBOL,
                    "symbol_id": SYMBOL_ID,
                    "base_quantity_scale": BASE_SCALE,
                    "quote_quantity_scale": QUOTE_SCALE,
                }
            ]
        }
    )
    return catalogs


def _symbols(symbol_id: int) -> str:
    return SYMBOL if symbol_id == SYMBOL_ID else ""


def _scales(symbol_id: int) -> tuple[int | None, int | None]:
    return (BASE_SCALE, QUOTE_SCALE) if symbol_id == SYMBOL_ID else (None, None)


def _binary(message: Message) -> Any:
    """``message`` as the binary path receives it: serialized and parsed."""
    return type(message).FromString(message.SerializeToString())


def _stamp(text: str) -> Timestamp:
    stamp = Timestamp()
    stamp.FromJsonString(text)
    return stamp


# --- Repro payloads, as the API sends them -------------------------------

TRIGGERS_PAYLOAD: dict[str, Any] = {
    "triggers": [
        {
            "triggerId": "15847464114704763902",
            "status": "STATUS_CANCELED",
            "symbolId": 1,
            "createdAt": "2026-12-12T18:51:16.835033Z",
            "trailingStop": {"side": "SELL", "trailingDistanceBps": 500},
        }
    ],
    "total": 1,
}

TRIGGER_MESSAGE = triggers_pb2.Trigger(
    trigger_id=15847464114704763902,
    status="STATUS_CANCELED",
    symbol_id=1,
    created_at=_stamp("2026-12-12T18:51:16.835033Z"),
    trailing_stop=triggers_pb2.TrailingStopTrigger(side="SELL", trailing_distance_bps=500),
)


def test_a_trigger_reads_its_side_type_symbol_and_times_from_protobuf_json() -> None:
    page = wire_decode.decode_triggers_list(TRIGGERS_PAYLOAD, scales=_scales, symbols=_symbols)
    binary = triggers_decode.triggers_list_from_proto(
        _binary(triggers_pb2.ListTriggersResponse(triggers=[TRIGGER_MESSAGE])),
        scales=_scales,
        symbols=_symbols,
    )
    assert page == binary
    [trigger] = page.triggers
    assert trigger.trigger_id == format_public_id("trigger", 15847464114704763902)
    assert (trigger.status, trigger.side, trigger.trigger_type) == (
        "canceled",
        "sell",
        "trailing_stop",
    )
    assert trigger.symbol == SYMBOL
    assert trigger.created_at == datetime(2026, 12, 12, 18, 51, 16, 835033, tzinfo=UTC)
    assert page.total == 1

    single = wire_decode.decode_trigger(
        TRIGGERS_PAYLOAD["triggers"][0], quantity_scale=BASE_SCALE, symbol=SYMBOL
    )
    assert single == triggers_decode.trigger_from_proto(
        _binary(TRIGGER_MESSAGE), quantity_scale=BASE_SCALE, symbol=SYMBOL
    )
    assert single == trigger


BALANCE_HISTORY_PAYLOAD: dict[str, Any] = {
    "range": "DAY_7",
    "bucket": "1d",
    "startTsSec": "1765497600",
    "endTsSec": "1766016000",
    "points": 2,
    "series": [
        {
            "assetId": 2,
            "accountCode": "FUNDING",
            "balance": [{"lo": "1500000000000000000"}, {"hi": "1", "lo": "7"}],
        }
    ],
}


def test_a_balance_history_reads_an_account_code_sent_by_name() -> None:
    history = wire_decode.decode_balance_history(BALANCE_HISTORY_PAYLOAD)
    message = ledger_read_pb2.GetBalanceHistoryResponse(
        range="DAY_7",
        bucket="1d",
        start_ts_sec=1765497600,
        end_ts_sec=1766016000,
        points=2,
        series=[
            ledger_read_pb2.BalanceSeries(
                asset_id=2,
                account_code="FUNDING",
                balance=[{"lo": 1500000000000000000}, {"hi": 1, "lo": 7}],
            )
        ],
    )
    assert history == balances_decode.balance_history_from_proto(_binary(message))
    [series] = history.series
    assert series.account_code == ledger_read_pb2.BalanceSeries(account_code="FUNDING").account_code
    assert [amount.scaled for amount in series.balance] == [1500000000000000000, (1 << 64) | 7]
    assert history.range == "7d"


EQUITY_HISTORY_PAYLOAD: dict[str, Any] = {
    "range": "DAY_1",
    "bucket": "1h",
    "startTsSec": "1765497600",
    "endTsSec": "1765501200",
    "quoteAsset": "USDT",
    "points": 2,
    "series": [{"account": {"accountCode": 300, "name": "funding"}, "equityQ": ["10", "11"]}],
    "btcPricesQ": ["90000", "90100"],
}


def test_an_equity_history_reads_its_account_grouping() -> None:
    history = wire_decode.decode_equity_history(EQUITY_HISTORY_PAYLOAD)
    message = ledger_read_pb2.GetEquityHistorySeriesResponse(
        range="DAY_1",
        bucket="1h",
        start_ts_sec=1765497600,
        end_ts_sec=1765501200,
        quote_asset="USDT",
        points=2,
        series=[
            ledger_read_pb2.EquitySeries(
                account=ledger_read_pb2.AccountGrouping(account_code=300, name="funding"),
                equity_q=[10, 11],
            )
        ],
        btc_prices_q=[90000, 90100],
    )
    assert history == balances_decode.equity_history_from_proto(_binary(message))
    [series] = history.series
    assert (series.account_code, series.account_name) == (300, "funding")


MARKET_OVERVIEW_PAYLOAD: dict[str, Any] = {
    "markets": [
        {
            "symbolId": 1,
            "lastPriceTicks": "74900000000000",
            "change24hBps": -125,
            "volume24hBaseScaled": "123456789",
            "volume24hQuoteScaled": "9246913500",
            "priceBand": {
                "symbolId": 1,
                "state": "ACTIVE",
                "referencePriceTicks": "74900000000000",
                "maxBuyPriceTicks": "78645000000000",
                "minSellPriceTicks": "71155000000000",
                "updatedTsNs": "1765564276835033000",
                "epoch": "3",
                "updateId": "41",
            },
        }
    ],
}


def test_a_market_overview_keeps_its_price_band_and_base_volume() -> None:
    catalogs = _catalogs()
    page = wire_decode.decode_market_overview_list(MARKET_OVERVIEW_PAYLOAD, catalogs)
    message = marketoverview_pb2.ListMarketOverviewResponse(
        markets=[
            marketoverview_pb2.MarketOverview(
                symbol_id=1,
                last_price_ticks=74900000000000,
                change_24h_bps=-125,
                volume_24h_base_scaled=123456789,
                volume_24h_quote_scaled=9246913500,
                price_band=marketdata_pb2.LivePriceBand(
                    symbol_id=1,
                    state="ACTIVE",
                    reference_price_ticks=74900000000000,
                    max_buy_price_ticks=78645000000000,
                    min_sell_price_ticks=71155000000000,
                    updated_ts_ns=1765564276835033000,
                    epoch=3,
                    update_id=41,
                ),
            )
        ]
    )
    assert page == market_overview_decode.market_overview_list_from_proto(
        _binary(message), catalogs
    )
    [market] = page.markets
    assert market.price_band is not None
    assert market.volume_24h_base_scaled == "123456789"
    assert market.symbol == SYMBOL


def _transfer_source(account_id: Any) -> Any:
    transfer = wire_decode.decode_ledger_transfer(
        {"transferId": "9", "source": {"kind": "FUNDING_ACCOUNT", "accountId": account_id}}
    )
    return transfer.source


@pytest.mark.parametrize(
    "account_id", [23, format_public_id("account", 23)], ids=["number", "rest"]
)
def test_a_transfer_side_reads_its_account_as_the_public_id(account_id: Any) -> None:
    binary = transfers_decode.transfer_side_from_proto(
        ledger_read_pb2.TransferSide(kind=ledger_read_pb2.FUNDING_ACCOUNT, account_id=23)
    )
    source = _transfer_source(account_id)
    assert source == binary
    assert source is not None and source.account_id == format_public_id("account", 23) == "acc_Q"


def test_a_transfer_side_reads_an_all_digit_account_string_as_base58() -> None:
    # "23" is the bare public ID of account 60, never the account number 23:
    # it gains its prefix, as the binary row's account 60 reads.
    assert base58(60) == "23"
    source = _transfer_source("23")
    assert source is not None and source.account_id == "acc_23"
    assert source == transfers_decode.transfer_side_from_proto(
        ledger_read_pb2.TransferSide(kind=ledger_read_pb2.FUNDING_ACCOUNT, account_id=60)
    )


def test_a_parse_error_is_the_contract_error_naming_the_operation() -> None:
    with pytest.raises(PolyesterResponseContractError, match="GetBalanceHistory"):
        wire_decode.decode_balance_history({"series": [{"accountCode": ["FUNDING"]}]})
    with pytest.raises(PolyesterResponseContractError, match="ListTriggers"):
        wire_decode.decode_triggers_list({"triggers": [{"triggerId": "not a number"}]})
    with pytest.raises(PolyesterResponseContractError, match="ListMarketOverview"):
        wire_decode.decode_market_overview_list({"markets": "not a list"})
    with pytest.raises(PolyesterResponseContractError, match="GetEquityHistorySeries"):
        wire_decode.decode_equity_history([])  # type: ignore[arg-type]


# --- Every converted decoder: JSON decode == binary decode ------------------

_TS = _stamp("2026-12-12T18:51:16.835033Z")
_TS_NS = 1_765_564_276_835_033_000

_TRIGGERS = [
    triggers_pb2.Trigger(
        trigger_id=23,
        subaccount_id=4,
        symbol_id=SYMBOL_ID,
        status="STATUS_ARMED",
        qty_scaled=150_000_000,
        fee_asset="QUOTE",
        stop_loss=triggers_pb2.ConditionalTrigger(
            trigger_price_ticks=50_000_000_000_000,
            side="SELL",
            child=triggers_pb2.ConditionalChildExecution(
                market_ioc=triggers_pb2.TriggerMarketIoc(max_slippage_bps=50)
            ),
        ),
        stop=triggers_pb2.StopDetails(trigger_price_ticks=50_000_000_000_000),
        order_list_id=(1 << 63) + 5,
        client_list_id="list-1",
        client_trigger_id="tp-1",
        created_at=_TS,
        updated_at=_TS,
        armed_at=_TS,
        version=3,
    ),
    TRIGGER_MESSAGE,
    triggers_pb2.Trigger(
        trigger_id=24,
        symbol_id=SYMBOL_ID,
        status="STATUS_RUNNING",
        qty_scaled=1_000_000,
        pov=triggers_pb2.PovTrigger(
            side="BUY",
            limit_price_ticks=75_000_000_000_000,
            participation_rate_bps=1000,
            duration_ms=60_000,
        ),
        pov_state=triggers_pb2.PovDetails(
            executed_qty_scaled=250_000,
            eligible_volume_scaled={"lo": 9_000_000},
            slices_placed=4,
            expires_at=_TS,
        ),
        completed_at=_TS,
    ),
]

_TRIGGER_EVENT = triggers_pb2.TriggerEvent(
    trigger_id=23,
    subaccount_id=4,
    symbol_id=SYMBOL_ID,
    trigger_type="STOP_LOSS",
    event_type="EVENT_FIRE_REFUSED",
    ts_ns=_TS_NS,
    child_seq=2,
    child_order_id=77,
    fire_price_ticks=50_000_000_000_000,
    fire_refusal_reason="TRIGGER_FAILURE_REASON_RATE_LIMIT_EXCEEDED",
)

_MARKET_OVERVIEW = marketoverview_pb2.MarketOverview(
    symbol_id=SYMBOL_ID,
    last_price_ticks=74_900_000_000_000,
    last_trade_ts_ns=_TS_NS,
    change_24h_bps=-125,
    high_24h_ticks=76_000_000_000_000,
    low_24h_ticks=73_000_000_000_000,
    open_24h_ticks=75_800_000_000_000,
    trade_count_24h=812,
    vwap_24h_ticks=74_500_000_000_000,
    open_utc_day_ticks=75_000_000_000_000,
    stats_1h=marketoverview_pb2.RollingWindowStats(
        open_ticks=74_800_000_000_000, high_ticks=74_950_000_000_000, change_bps=13
    ),
    volume_24h_base_scaled=123_456_789,
    volume_24h_quote_scaled=9_246_913_500,
    volume_24h_usd_scaled=9_246_913_500,
    listed_ts_ns=_TS_NS - 1,
    best_bid_ticks=74_883_900_000_000,
    best_bid_qty_scaled=6_166_686,
    best_ask_ticks=74_884_000_000_000,
    best_ask_qty_scaled=5_532_396,
    sparklines=[
        marketoverview_pb2.Sparkline(
            interval="SPARKLINE_1H", close_ticks=[74_800_000_000_000, 74_900_000_000_000]
        )
    ],
    index_price_ticks=74_890_000_000_000,
    price_band=marketdata_pb2.LivePriceBand(
        symbol_id=SYMBOL_ID,
        state="ACTIVE",
        reference_price_ticks=74_900_000_000_000,
        max_buy_price_ticks=78_645_000_000_000,
        min_sell_price_ticks=71_155_000_000_000,
        updated_ts_ns=_TS_NS,
    ),
    version=1_800_000_000_123_456_789,
)

_CANDLE = marketdata_pb2.CandlePoint(
    ts_sec=1_765_564_200,
    open=74_800_000_000_000,
    high=74_950_000_000_000,
    low=74_700_000_000_000,
    close=74_900_000_000_000,
    volume=123_456_789,
    is_closed=True,
    quote_volume="9246.9135",
)

_API_KEY = api_keys_pb2.ApiKey(
    key_id="ak_1",
    label="bot",
    icon="robot",
    color="blue",
    ip_whitelist=["203.0.113.7"],
    status="ACTIVE",
    subaccount_id=4,
    policy_id=9,
    created_at=_TS,
    last_used_at=_TS,
    public_key_ed25519=bytes(range(32)),
    expires_at=_TS,
    created_by_actor="alice",
    updated_at=_TS,
    revision=2,
    strategy_bot_id=11,
)

_RESOLVED = resolve_pb2.ResolvedAccount(
    smart_account_address="0x" + "ab" * 20,
    kind="SUB",
    root_username="alice",
    subaccount_label="bots",
    account_id=12345,
)

_BALANCE_SERIES = ledger_read_pb2.BalanceSeries(
    asset_id=2, account_code="TRADING", balance=[{"lo": 5}, {"hi": 1, "lo": 7}]
)

_EQUITY_SERIES = [
    ledger_read_pb2.EquitySeries(
        account=ledger_read_pb2.AccountGrouping(account_code=300, name="funding"),
        equity_q=[10, 11],
    ),
    ledger_read_pb2.EquitySeries(
        asset=ledger_read_pb2.AssetGrouping(id=2, symbol="BTC"), equity_q=[12, 13]
    ),
    ledger_read_pb2.EquitySeries(
        portfolio_account=ledger_read_pb2.PortfolioAccountGrouping(account_id=12345),
        equity_q=[14, 15],
    ),
    ledger_read_pb2.EquitySeries(
        portfolio_account=ledger_read_pb2.PortfolioAccountGrouping(remaining=True),
        equity_q=[16, 17],
    ),
]

_ASSET_BALANCE = ledger_read_pb2.AssetBalance(
    asset_id=2,
    trading={"lo": 1},
    funding={"hi": 1, "lo": 2},
    reserved={"lo": 3},
    available={"lo": 4},
    funding_revision=6,
)

# (message, JSON decoder, binary decoder), by decoder name.
_Case = tuple[Message, Callable[[dict[str, Any]], Any], Callable[[Any], Any]]

PARITY_CASES: dict[str, _Case] = {
    "decode_market_trade": (
        marketdata_pb2.MarketTrade(
            symbol_id=SYMBOL_ID,
            first_trade_id=97,
            last_trade_id=99,
            aggressor_side=marketdata_pb2.MarketTrade.NONE,
            trade_type=marketdata_pb2.MarketTrade.AUCTION,
            price_ticks=74_900_000_000_000,
            qty_scaled=150_000,
            ts_ns=_TS_NS,
        ),
        lambda d: wire_decode.decode_market_trade(d, quantity_scale=BASE_SCALE, symbol=SYMBOL),
        lambda m: market_data_decode.market_trade_from_proto(
            m, quantity_scale=BASE_SCALE, symbol=SYMBOL
        ),
    ),
    "decode_candle": (
        _CANDLE,
        lambda d: wire_decode.decode_candle(d, volume_scale=BASE_SCALE),
        lambda m: market_data_decode.candle_point_from_proto(m, volume_scale=BASE_SCALE),
    ),
    "decode_candles_list (rows)": (
        marketdata_pb2.GetCandlesResponse(
            symbol_id=SYMBOL_ID,
            timeframe="MIN_1",
            candles=[_CANDLE],
            reference_candles=[_CANDLE],
            next_page_token="next",
        ),
        lambda d: wire_decode.decode_candles_list(
            d, volume_scale=BASE_SCALE, reference_price_scale=QUOTE_SCALE
        ),
        lambda m: market_data_decode.candles_from_proto(
            m, volume_scale=BASE_SCALE, reference_price_scale=QUOTE_SCALE
        ),
    ),
    "decode_candles_list (columns)": (
        marketdata_pb2.GetCandlesColumnsResponse(
            symbol_id=SYMBOL_ID,
            timeframe="MIN_1",
            ts_sec=[1_765_564_200, 1_765_564_260],
            open=[74_800_000_000_000, 74_900_000_000_000],
            high=[74_950_000_000_000, 74_990_000_000_000],
            low=[74_700_000_000_000, 74_850_000_000_000],
            close=[74_900_000_000_000, 74_950_000_000_000],
            volume=[123_456_789, 23_456_789],
            quote_volume=["9246.9135", "1757.9"],
            next_page_token="next",
        ),
        lambda d: wire_decode.decode_candles_list(
            d, volume_scale=BASE_SCALE, include_incomplete=True
        ),
        lambda m: market_data_decode.candles_columns_from_proto(
            m, volume_scale=BASE_SCALE, include_incomplete=True
        ),
    ),
    "decode_market_overview_entry": (
        _MARKET_OVERVIEW,
        lambda d: wire_decode.decode_market_overview_entry(d, _catalogs()),
        lambda m: market_overview_decode.market_overview_entry_from_proto(m, _catalogs()),
    ),
    "decode_market_overview_list": (
        marketoverview_pb2.ListMarketOverviewResponse(
            markets=[_MARKET_OVERVIEW], next_page_token="next"
        ),
        lambda d: wire_decode.decode_market_overview_list(d, _catalogs()),
        lambda m: market_overview_decode.market_overview_list_from_proto(m, _catalogs()),
    ),
    "decode_asset_balance": (
        _ASSET_BALANCE,
        wire_decode.decode_asset_balance,
        balances_decode.asset_balance_from_proto,
    ),
    "decode_balances_list": (
        ledger_read_pb2.GetBalancesResponse(
            balances=[_ASSET_BALANCE],
            trading_epoch=3,
            trading_sequence=(1 << 63) + 1,
            trading_applied_through_ts_ns=_TS_NS,
        ),
        wire_decode.decode_balances_list,
        balances_decode.balances_list_from_proto,
    ),
    "decode_trigger": (
        _TRIGGERS[0],
        lambda d: wire_decode.decode_trigger(d, quantity_scale=BASE_SCALE, symbol=SYMBOL),
        lambda m: triggers_decode.trigger_from_proto(m, quantity_scale=BASE_SCALE, symbol=SYMBOL),
    ),
    "decode_triggers_list": (
        triggers_pb2.ListTriggersResponse(triggers=_TRIGGERS, next_page_token="next"),
        lambda d: wire_decode.decode_triggers_list(d, scales=_scales, symbols=_symbols),
        lambda m: triggers_decode.triggers_list_from_proto(m, scales=_scales, symbols=_symbols),
    ),
    "decode_trigger_mutation (create)": (
        triggers_pb2.CreateTriggerResponse(
            trigger_id=23, client_trigger_id="tp-1", accepted_at=_TS, accepted_at_ts_ns=_TS_NS
        ),
        wire_decode.decode_trigger_mutation,
        triggers_decode.trigger_mutation_from_proto,
    ),
    "decode_trigger_mutation (cancel)": (
        triggers_pb2.CancelTriggerResponse(
            trigger_id=23, status="STATUS_CANCELED", ts=_TS, ts_ns=_TS_NS
        ),
        wire_decode.decode_trigger_mutation,
        triggers_decode.trigger_mutation_from_proto,
    ),
    "decode_trigger_mutation (pause)": (
        triggers_pb2.PauseTriggerResponse(trigger_id=23, status="STATUS_PAUSED", ts=_TS),
        wire_decode.decode_trigger_mutation,
        triggers_decode.trigger_mutation_from_proto,
    ),
    "decode_internal_transfer_result": (
        internal_transfer_pb2.CreateInternalTransferResponse(
            request_id="req-1",
            transfer_id="tr-1",
            accepted_at_ts_ns=_TS_NS,
            asset_id=2,
            asset_code="BTC",
            amount_e18={"lo": 1_500_000_000_000_000_000},
            destination=internal_transfer_pb2.ResolvedDestination(
                root_account_id=42, account_id=7, smart_account_address="0x" + "22" * 20
            ),
            status="INTERNAL_TRANSFER_STATUS_ACCEPTED",
            flow_id="flow-1",
        ),
        wire_decode.decode_internal_transfer_result,
        internal_transfers_decode.internal_transfer_from_proto,
    ),
    "decode_deposit_address": (
        deposit_pb2.DepositAddress(chain_id=8453, deposit_address="0x" + "cd" * 20),
        wire_decode.decode_deposit_address,
        deposit_decode.deposit_address_from_proto,
    ),
    "decode_deposit_addresses_list": (
        deposit_pb2.ListDepositAddressesResponse(
            deposit_addresses=[
                deposit_pb2.DepositAddress(chain_id=8453, deposit_address="0x" + "cd" * 20),
                deposit_pb2.DepositAddress(chain_id=1, deposit_address="0x" + "ef" * 20),
            ]
        ),
        wire_decode.decode_deposit_addresses_list,
        deposit_decode.deposit_addresses_list_from_proto,
    ),
    "decode_trigger_event": (
        _TRIGGER_EVENT,
        lambda d: wire_decode.decode_trigger_event(d, symbols=_symbols),
        lambda m: triggers_decode.trigger_event_from_proto(m, symbols=_symbols),
    ),
    "decode_trigger_events_list": (
        triggers_pb2.ListTriggerEventsResponse(events=[_TRIGGER_EVENT], next_page_token="next"),
        lambda d: wire_decode.decode_trigger_events_list(d, symbols=_symbols),
        lambda m: triggers_decode.trigger_events_list_from_proto(m, symbols=_symbols),
    ),
    "decode_balance_history_series": (
        _BALANCE_SERIES,
        wire_decode.decode_balance_history_series,
        balances_decode.balance_history_series_from_proto,
    ),
    "decode_balance_history": (
        ledger_read_pb2.GetBalanceHistoryResponse(
            range="DAY_30",
            bucket="1d",
            start_ts_sec=1_765_497_600,
            end_ts_sec=1_765_584_000,
            points=2,
            series=[_BALANCE_SERIES],
        ),
        wire_decode.decode_balance_history,
        balances_decode.balance_history_from_proto,
    ),
    "decode_equity_history_series": (
        _EQUITY_SERIES[2],
        wire_decode.decode_equity_history_series,
        balances_decode.equity_history_series_from_proto,
    ),
    "decode_equity_history": (
        ledger_read_pb2.GetEquityHistorySeriesResponse(
            range="DAY_1",
            bucket="1h",
            start_ts_sec=1_765_497_600,
            end_ts_sec=1_765_501_200,
            quote_asset="USDT",
            points=2,
            series=_EQUITY_SERIES,
            btc_prices_q=[90_000, 90_100],
        ),
        wire_decode.decode_equity_history,
        balances_decode.equity_history_from_proto,
    ),
    "decode_api_keys_list": (
        api_keys_pb2.ListApiKeysResponse(api_keys=[_API_KEY]),
        wire_decode.decode_api_keys_list,
        api_keys_decode.api_keys_list_from_proto,
    ),
    "decode_resolved_account": (
        _RESOLVED,
        wire_decode.decode_resolved_account,
        resolve_decode.resolved_account_from_proto,
    ),
    "decode_resolved_accounts": (
        resolve_pb2.ResolveAccountResponse(matches=[_RESOLVED]),
        wire_decode.decode_resolved_accounts,
        resolve_decode.resolved_accounts_from_proto,
    ),
    "decode_withdraw_intent": (
        withdraw_pb2.CreateTradingWithdrawResponse(intent_id="wd-1"),
        wire_decode.decode_withdraw_intent,
        withdraw_decode.withdraw_intent_from_proto,
    ),
}


@pytest.mark.parametrize("names", ["json", "proto"])
@pytest.mark.parametrize("case", sorted(PARITY_CASES))
def test_json_decodes_as_binary(case: str, names: str) -> None:
    message, decode_json, decode_binary = PARITY_CASES[case]
    payload = MessageToDict(message, preserving_proto_field_name=names == "proto")
    expected = decode_binary(_binary(message))
    assert decode_json(payload) == expected
    # The API leaves fields at their default out; a client may print them.
    full = MessageToDict(
        message,
        preserving_proto_field_name=names == "proto",
        always_print_fields_with_no_presence=True,
    )
    assert decode_json(full) == expected


def test_every_converted_decoder_is_in_the_table() -> None:
    converted = {name.split(" ", 1)[0] for name in PARITY_CASES}
    assert converted == {
        "decode_market_trade",
        "decode_candle",
        "decode_candles_list",
        "decode_market_overview_entry",
        "decode_market_overview_list",
        "decode_asset_balance",
        "decode_balances_list",
        "decode_trigger",
        "decode_triggers_list",
        "decode_trigger_mutation",
        "decode_internal_transfer_result",
        "decode_deposit_address",
        "decode_deposit_addresses_list",
        "decode_trigger_event",
        "decode_trigger_events_list",
        "decode_balance_history_series",
        "decode_balance_history",
        "decode_equity_history_series",
        "decode_equity_history",
        "decode_api_keys_list",
        "decode_resolved_account",
        "decode_resolved_accounts",
        "decode_withdraw_intent",
    }


# A dry run's answer leaves its status unspecified, which ProtoJSON omits, and
# a trigger's may carry no time: its JSON must still decode as the dry run
# the binary answer is, never as a create's outcome.
_DRY_RUN = orders_pb2.DryRunResult(
    admissible=True,
    evaluated_at=_TS,
    orders=[
        orders_pb2.DryRunOrderEffect(order_id=123, effect=orders_pb2.DryRunOrderEffect.CANCELED)
    ],
    triggers=[
        orders_pb2.DryRunTriggerEffect(trigger_id=9, effect=orders_pb2.DryRunTriggerEffect.PAUSED),
        orders_pb2.DryRunTriggerEffect(
            trigger_id=10,
            effect=orders_pb2.DryRunTriggerEffect.RESUMED,
            trigger_price_ticks=67_000_000_000_000,
            self_trade_prevention_mode=orders_pb2.EXPIRE_MAKER,
        ),
    ],
)
_REFUSED_DRY_RUN = orders_pb2.DryRunResult(
    rejection=orders_pb2.ErrorDetail(code=orders_pb2.ERROR_CODE_TRIGGER_STATUS_INVALID)
)

DRY_RUN_CASES: dict[str, _Case] = {
    "decode_order_mutation (dry-run cancel)": (
        orders_pb2.CancelOrderResponse(order_id=123, ts_ns=5, dry_run_result=_DRY_RUN),
        lambda d: wire_decode.decode_order_mutation(d, market=None),
        lambda m: orders_decode.order_mutation_from_proto(m, market=None),
    ),
    "decode_order_mutation (refused dry-run cancel)": (
        orders_pb2.CancelOrderResponse(order_id=123, dry_run_result=_REFUSED_DRY_RUN),
        lambda d: wire_decode.decode_order_mutation(d, market=None),
        lambda m: orders_decode.order_mutation_from_proto(m, market=None),
    ),
    "decode_modify_order_result (dry run)": (
        orders_pb2.ModifyOrderResponse(ts_ns=5, dry_run_result=_DRY_RUN),
        wire_decode.decode_modify_order_result,
        orders_decode.modify_order_from_proto,
    ),
    **{
        f"decode_trigger_mutation (dry-run {name}{timed})": (
            response(trigger_id=9, dry_run_result=_DRY_RUN, **times),
            wire_decode.decode_trigger_mutation,
            triggers_decode.trigger_mutation_from_proto,
        )
        for name, response in {
            "cancel": triggers_pb2.CancelTriggerResponse,
            "modify": triggers_pb2.ModifyTriggerResponse,
            "pause": triggers_pb2.PauseTriggerResponse,
            "resume": triggers_pb2.ResumeTriggerResponse,
        }.items()
        for timed, times in {"": {}, ", timed": {"ts": _TS, "ts_ns": _TS_NS}}.items()
    },
}


@pytest.mark.parametrize("names", ["json", "proto"])
@pytest.mark.parametrize("case", sorted(DRY_RUN_CASES))
def test_a_dry_run_answer_decodes_from_json_as_binary(case: str, names: str) -> None:
    message, decode_json, decode_binary = DRY_RUN_CASES[case]
    expected = decode_binary(_binary(message))
    assert expected.dry_run_result is not None
    for full in (False, True):
        payload = MessageToDict(
            message,
            preserving_proto_field_name=names == "proto",
            always_print_fields_with_no_presence=full,
        )
        assert decode_json(payload) == expected, (case, full)
