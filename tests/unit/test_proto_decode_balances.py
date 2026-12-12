import pytest

from polyester.codecs.decode.balances import (
    asset_balance_from_proto,
    balance_history_from_proto,
    equity_history_from_proto,
)
from polyester.codecs.proto_helpers import format_uint64_id
from polyester.codecs.scalars import format_id
from polyester.codecs.wire_decode import (
    decode_balance_history,
    decode_equity_history,
    decode_equity_history_series,
)
from polyester.errors import PolyesterResponseContractError
from polyester.gen.ledger.read.v1 import ledger_read_pb2
from polyester.gen.polyester.type.v1 import u128_pb2


def test_asset_balance_from_proto_preserves_uint64_revisions() -> None:
    msg = ledger_read_pb2.AssetBalance(asset_id=1, funding_revision=2**63 + 2)
    result = asset_balance_from_proto(msg)
    assert result.funding_revision == 2**63 + 2
    assert not hasattr(result, "trading_revision")


def test_balance_history_from_proto() -> None:
    msg = ledger_read_pb2.GetBalanceHistoryResponse(
        range=ledger_read_pb2.DAY_7,
        bucket="1h",
        start_ts_sec=100,
        end_ts_sec=200,
        points=2,
        series=[
            ledger_read_pb2.BalanceSeries(
                asset_id=1,
                account_code=10,
                balance=[u128_pb2.U128(lo=100), u128_pb2.U128(hi=1, lo=200)],
            )
        ],
    )
    result = balance_history_from_proto(msg)
    assert result.range == "7d"
    assert result.bucket == "1h"
    assert len(result.series) == 1
    assert [b.scaled for b in result.series[0].balance] == [100, (1 << 64) + 200]
    assert all(b.scale == 18 and b.asset_id == 1 for b in result.series[0].balance)


def test_equity_history_from_proto() -> None:
    msg = ledger_read_pb2.GetEquityHistorySeriesResponse(
        range=ledger_read_pb2.DAY_30,
        bucket="1d",
        start_ts_sec=1,
        end_ts_sec=2,
        quote_asset="USD",
        points=1,
        series=[
            ledger_read_pb2.EquitySeries(
                account=ledger_read_pb2.AccountGrouping(account_code=5, name="Trading"),
                equity_q=[999],
            )
        ],
        btc_prices_q=[1],
    )
    result = equity_history_from_proto(msg)
    assert result.range == "30d"
    assert result.quote_asset == "USD"
    assert result.series[0].account_code == 5
    assert result.series[0].account_name == "Trading"
    assert result.series[0].portfolio_account_id == ""
    assert result.series[0].portfolio_remaining is False


def _equity(**fields: object) -> ledger_read_pb2.GetEquityHistorySeriesResponse:
    base: dict[str, object] = {
        "start_ts_sec": 100,
        "end_ts_sec": 200,
        "points": 2,
        "series": [ledger_read_pb2.EquitySeries(equity_q=[1, 2])],
        "btc_prices_q": [10, 20],
    }
    return ledger_read_pb2.GetEquityHistorySeriesResponse(**{**base, **fields})


def _json(msg: object) -> dict:
    from google.protobuf.json_format import MessageToDict

    return MessageToDict(msg)  # type: ignore[arg-type]


# As a balance history refuses a series without one balance per point, an
# equity history refuses an equity or BTC price series without one value per
# point; both refuse a window that ends before it starts. Proto and JSON alike.
@pytest.mark.parametrize(
    ("case", "msg", "match"),
    [
        (
            "short equity series",
            _equity(series=[ledger_read_pb2.EquitySeries(equity_q=[1])]),
            "has 1 values for 2 points",
        ),
        ("short btc prices", _equity(btc_prices_q=[10]), "btc_prices_q has 1 values for 2 points"),
        ("start after end", _equity(start_ts_sec=300), "start_ts_sec 300 is after end_ts_sec 200"),
    ],
    ids=lambda v: v if isinstance(v, str) else "",
)
def test_equity_history_refuses_a_malformed_answer(case: str, msg: object, match: str) -> None:
    with pytest.raises(PolyesterResponseContractError, match=f"GetEquityHistorySeries: .*{match}"):
        equity_history_from_proto(msg)  # type: ignore[arg-type]
    with pytest.raises(PolyesterResponseContractError, match=f"GetEquityHistorySeries: .*{match}"):
        decode_equity_history(_json(msg))
    assert equity_history_from_proto(_equity()).points == 2


def test_balance_history_refuses_a_window_that_ends_before_it_starts() -> None:
    msg = ledger_read_pb2.GetBalanceHistoryResponse(start_ts_sec=300, end_ts_sec=200)
    with pytest.raises(
        PolyesterResponseContractError, match="GetBalanceHistory: .*after end_ts_sec"
    ):
        balance_history_from_proto(msg)
    with pytest.raises(
        PolyesterResponseContractError, match="GetBalanceHistory: .*after end_ts_sec"
    ):
        decode_balance_history(_json(msg))


def test_equity_history_from_proto_portfolio_account() -> None:
    named = ledger_read_pb2.EquitySeries(equity_q=[100, 200])
    named.portfolio_account.account_id = 42
    remaining = ledger_read_pb2.EquitySeries(equity_q=[10, 20])
    remaining.portfolio_account.remaining = True
    msg = ledger_read_pb2.GetEquityHistorySeriesResponse(
        range=ledger_read_pb2.DAY_7,
        quote_asset="USDT",
        points=2,
        series=[named, remaining],
        btc_prices_q=[1, 2],
    )
    result = equity_history_from_proto(msg)
    assert result.series[0].portfolio_account_id == format_uint64_id(42)
    assert result.series[0].portfolio_remaining is False
    assert result.series[0].account_code == 0
    assert result.series[1].portfolio_account_id == ""
    assert result.series[1].portfolio_remaining is True
    assert result.series[0].equity_q == [100, 200]
    assert result.series[1].equity_q == [10, 20]


def test_decode_equity_history_series_portfolio_account_wire() -> None:
    named = decode_equity_history_series(
        {
            "portfolioAccount": {"accountId": 42},
            "equityQ": [100],
        }
    )
    remaining = decode_equity_history_series(
        {
            "portfolio_account": {"remaining": True},
            "equity_q": [10],
        }
    )
    assert named.portfolio_account_id == format_id(42)
    assert named.portfolio_remaining is False
    assert remaining.portfolio_account_id == ""
    assert remaining.portfolio_remaining is True
