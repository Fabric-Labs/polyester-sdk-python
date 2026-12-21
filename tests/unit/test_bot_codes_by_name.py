"""A bot refusal's ``DRY_RUN_UNAVAILABLE`` (48) and a bot's ``MARKET_CLOSED``
pause (9) decode by name and number from the published contract.

This SDK keeps no table of its own for either enum: it reads the generated
``strategies.v1`` bindings, in the binary and the JSON encodings alike.
"""

from __future__ import annotations

from google.protobuf.json_format import MessageToDict, ParseDict

from polyester.gen.strategies.v1 import strategies_pb2


def test_a_dry_run_refusal_decodes_by_name() -> None:
    assert strategies_pb2.BotRefusalCode.Value("DRY_RUN_UNAVAILABLE") == 48
    refusal = ParseDict({"code": "DRY_RUN_UNAVAILABLE"}, strategies_pb2.BotRefusal())
    assert refusal.code == 48
    again = strategies_pb2.BotRefusal.FromString(refusal.SerializeToString())
    assert MessageToDict(again) == {"code": "DRY_RUN_UNAVAILABLE"}


def test_a_market_closed_pause_decodes_by_name() -> None:
    assert strategies_pb2.Bot.PauseReason.Value("MARKET_CLOSED") == 9
    bot = ParseDict({"pauseReason": "MARKET_CLOSED"}, strategies_pb2.Bot())
    assert bot.pause_reason == 9
    again = strategies_pb2.Bot.FromString(bot.SerializeToString())
    assert MessageToDict(again) == {"pauseReason": "MARKET_CLOSED"}


def test_the_removed_strategies_codes_are_gone() -> None:
    names = strategies_pb2.ErrorCode.keys()
    assert "BACKTEST_MISSING" not in names
    assert "INDICATOR_SETTINGS_LIMIT_REACHED" not in names
