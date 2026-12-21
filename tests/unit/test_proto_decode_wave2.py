import pytest
from google.protobuf.timestamp_pb2 import Timestamp

from polyester import format_public_id
from polyester.codecs.decode.api_keys import api_key_from_proto, api_keys_list_from_proto
from polyester.codecs.decode.deposit import (
    create_deposit_address_from_proto,
    deposit_address_from_proto,
)
from polyester.codecs.decode.internal_transfers import internal_transfer_from_proto
from polyester.codecs.decode.market_data import market_trade_from_proto, market_trades_from_proto
from polyester.codecs.decode.market_overview import market_overview_list_from_proto
from polyester.codecs.decode.orderbook import orderbook_from_proto
from polyester.codecs.decode.resolve import resolved_accounts_from_proto
from polyester.codecs.decode.transfers import ledger_transfer_from_proto, transfers_list_from_proto
from polyester.codecs.decode.withdraw import withdraw_intent_from_proto
from polyester.errors import (
    PolyesterResponseContractError,
    PolyesterTransportError,
    PolyesterValidationError,
)
from polyester.gen.auth.v1 import api_keys_pb2, resolve_pb2
from polyester.gen.chain.deposit.v1 import deposit_pb2
from polyester.gen.chain.withdraw.v1 import withdraw_pb2
from polyester.gen.ledger.read.v1 import ledger_read_pb2
from polyester.gen.marketdata.v1 import marketdata_pb2
from polyester.gen.marketoverview.v1 import marketoverview_pb2
from polyester.gen.orderbook.v1 import orderbook_pb2
from polyester.gen.polyester.type.v1 import depth_tier_pb2, u128_pb2
from polyester.gen.transfer.v1 import internal_transfer_pb2


def test_ledger_transfer_from_proto() -> None:
    msg = ledger_read_pb2.TransferRow(
        asset_id=2,
        amount_e18=u128_pb2.U128(hi=0, lo=1000),
        transfer_code=5,
        account_code=1,
        ts_us=999,
        is_debit=True,
        flow_id="flow-abc",
        transfer_id="77001",
    )
    transfer = ledger_transfer_from_proto(msg)
    assert transfer.amount == "1000"
    assert transfer.transfer_type == 5
    assert transfer.tx_id == "flow-abc"
    assert transfer.is_debit is True


def test_transfers_list_from_proto_parses_cursor() -> None:
    msg = ledger_read_pb2.ListTransfersResponse(
        transfers=[ledger_read_pb2.TransferRow(transfer_id="7", asset_id=1)],
        next_page_token="12345",
    )
    result = transfers_list_from_proto(msg)
    assert len(result.transfers) == 1
    assert result.next_page_token == "12345"


def test_deposit_address_from_proto() -> None:
    msg = deposit_pb2.DepositAddress(chain_id=1, deposit_address="0xabc")
    result = deposit_address_from_proto(msg)
    assert result.chain_id == 1
    assert result.deposit_address == "0xabc"


def test_create_deposit_address_missing_entity_fails_closed() -> None:
    with pytest.raises(PolyesterTransportError, match="missing deposit_address"):
        create_deposit_address_from_proto(deposit_pb2.CreateDepositAddressResponse())


# As a create refuses an answer whose address is empty or blank, so does
# each listed address, binary and JSON.
EMPTY_LISTED = "ListDepositAddresses.*empty deposit address"


@pytest.mark.parametrize("address", ["", "   "], ids=["empty", "blank"])
def test_listed_deposit_addresses_refuse_an_empty_address(address: str) -> None:
    from polyester.codecs.decode.deposit import deposit_addresses_list_from_proto
    from polyester.codecs.wire_decode import decode_deposit_addresses_list

    listed = deposit_pb2.ListDepositAddressesResponse(
        deposit_addresses=[
            deposit_pb2.DepositAddress(chain_id=1, deposit_address="0xabc"),
            deposit_pb2.DepositAddress(chain_id=2, deposit_address=address),
        ]
    )
    with pytest.raises(
        PolyesterTransportError, match="ListDepositAddresses.*empty deposit address"
    ):
        deposit_addresses_list_from_proto(listed)
    with pytest.raises(
        PolyesterTransportError, match="ListDepositAddresses.*empty deposit address"
    ):
        deposit_address_from_proto(listed.deposit_addresses[1])
    with pytest.raises(
        PolyesterTransportError, match="ListDepositAddresses.*empty deposit address"
    ):
        decode_deposit_addresses_list(
            {"depositAddresses": [{"chainId": 2, "depositAddress": address}]}
        )


def test_withdraw_intent_from_proto() -> None:
    msg = withdraw_pb2.CreateTradingWithdrawResponse(intent_id="intent-1")
    result = withdraw_intent_from_proto(msg)
    assert result.intent_id == "intent-1"


def test_internal_transfer_from_proto() -> None:
    msg = internal_transfer_pb2.CreateInternalTransferResponse(
        request_id="req-1",
        transfer_id="xfer-1",
        asset_id=3,
        asset_code="USDT",
        amount_e18=u128_pb2.U128(hi=0, lo=500),
    )
    result = internal_transfer_from_proto(msg)
    assert result.request_id == "req-1"
    assert result.quantity is not None
    assert str(result.quantity.scaled) == "500"


def test_api_keys_from_proto() -> None:
    msg = api_keys_pb2.ListApiKeysResponse(
        api_keys=[
            api_keys_pb2.ApiKey(
                key_id="key-1",
                label="bot",
                status=api_keys_pb2.ACTIVE,
                subaccount_id=10,
                created_at=Timestamp(seconds=1),
                last_used_at=Timestamp(seconds=2),
                updated_at=Timestamp(seconds=3, nanos=123_456_000),
            )
        ]
    )
    result = api_keys_list_from_proto(msg)
    assert len(result.api_keys) == 1
    key = api_key_from_proto(msg.api_keys[0])
    assert key.status == "active"
    assert key.subaccount_id == format_public_id("account", 10)
    assert key.created_at is not None and key.created_at.timestamp() == 1
    assert key.last_used_at is not None and key.last_used_at.timestamp() == 2
    assert key.updated_at is not None and key.updated_at.microsecond == 123_456


def test_resolved_accounts_from_proto() -> None:
    msg = resolve_pb2.ResolveAccountResponse(
        matches=[
            resolve_pb2.ResolvedAccount(
                smart_account_address="0x123",
                kind=resolve_pb2.ResolvedAccount.SUB,
                account_id=99,
            )
        ]
    )
    result = resolved_accounts_from_proto(msg)
    assert len(result.matches) == 1
    assert result.matches[0].account_id == format_public_id("account", 99)
    assert result.matches[0].kind == "sub"


def test_market_trades_from_proto() -> None:
    msg = marketdata_pb2.GetTradesResponse(
        trades=[
            marketdata_pb2.MarketTrade(
                symbol_id=1,
                first_trade_id=55,
                last_trade_id=55,
                aggressor_side=marketdata_pb2.MarketTrade.BUY,
                trade_type=marketdata_pb2.MarketTrade.CONTINUOUS,
                price_ticks=100,
                qty_scaled=200,
                ts_ns=300,
            ),
            # A call auction's one print: matches 56 to 60, no aggressor.
            marketdata_pb2.MarketTrade(
                symbol_id=1,
                first_trade_id=56,
                last_trade_id=60,
                aggressor_side=marketdata_pb2.MarketTrade.NONE,
                trade_type=marketdata_pb2.MarketTrade.AUCTION,
                price_ticks=100,
                qty_scaled=900,
                ts_ns=301,
            ),
        ],
        next_page_token="56",
    )
    result = market_trades_from_proto(msg, quantity_scale=8)
    assert len(result.trades) == 2
    trade = market_trade_from_proto(msg.trades[0])
    assert (trade.first_trade_id, trade.last_trade_id) == (55, 55)
    assert (trade.aggressor_side, trade.trade_type) == ("buy", "continuous")
    auction = result.trades[1]
    assert (auction.first_trade_id, auction.last_trade_id) == (56, 60)
    assert (auction.aggressor_side, auction.trade_type) == ("none", "auction")
    assert result.next_page_token == "56"
    assert result.complete_through_trade_id == 0
    assert result.epoch_ends == []


def test_market_overview_list_from_proto() -> None:
    msg = marketoverview_pb2.ListMarketOverviewResponse(
        markets=[
            marketoverview_pb2.MarketOverview(
                symbol_id=1,
                last_price_ticks=50_000,
                index_price_ticks=49_500,
                change_24h_bps=-100,
                volume_24h_quote_scaled=1_000_000,
            )
        ]
    )
    result = market_overview_list_from_proto(msg)
    assert len(result.markets) == 1
    assert result.markets[0].symbol_id == 1
    assert result.markets[0].symbol == ""
    assert result.markets[0].index_price is not None
    assert result.markets[0].index_price.ticks == 49_500
    assert result.markets[0].volume_24h_quote_scaled == "1000000"
    assert result.markets[0].volume_24h_usd_scaled is None


def test_orderbook_from_proto() -> None:
    msg = orderbook_pb2.GetOrderBookResponse(
        depth=depth_tier_pb2.DEPTH_50,
        book_seq=42,
        bids=[orderbook_pb2.PriceLevel(price_ticks=100, qty_scaled=50)],
        asks=[orderbook_pb2.PriceLevel(price_ticks=101, qty_scaled=25)],
    )
    result = orderbook_from_proto(msg, symbol="BTC-USD", depth=50, quantity_scale=8)
    assert result.book_seq == "42"
    assert len(result.bids) == 1
    assert result.bids[0].price is not None and result.bids[0].price.ticks == 100
    assert result.bids[0].qty is not None and result.bids[0].qty.scaled == 50
    assert result.bids[0].qty.format() == "0.0000005"


@pytest.mark.parametrize(
    ("price_ticks", "qty_scaled"),
    [(0, 1), (1, 0), (-1, 1)],
)
def test_orderbook_from_proto_rejects_missing_or_invalid_levels(
    price_ticks: int, qty_scaled: int
) -> None:
    msg = orderbook_pb2.GetOrderBookResponse(
        depth=depth_tier_pb2.DEPTH_1,
        bids=[orderbook_pb2.PriceLevel(price_ticks=price_ticks, qty_scaled=qty_scaled)],
    )
    with pytest.raises(PolyesterValidationError):
        orderbook_from_proto(msg, symbol="BTC-USD", depth=1, quantity_scale=8)


def test_orderbook_from_proto_refuses_a_negative_level_quantity_as_a_contract_violation() -> None:
    msg = orderbook_pb2.GetOrderBookResponse(
        depth=depth_tier_pb2.DEPTH_1,
        bids=[orderbook_pb2.PriceLevel(price_ticks=1, qty_scaled=-1)],
    )
    with pytest.raises(PolyesterResponseContractError, match="PriceLevel.qty_scaled: negative"):
        orderbook_from_proto(msg, symbol="BTC-USD", depth=1, quantity_scale=8)
