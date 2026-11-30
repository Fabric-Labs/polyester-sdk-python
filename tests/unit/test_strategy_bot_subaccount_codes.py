"""A former trading bot's sub-account takes no API key, and an account's
activity names a bot's stop."""

from __future__ import annotations

import polyester
from polyester.codecs.decode.sub_accounts import subaccount_activity_event_from_proto
from polyester.errors import PolyesterApiError, is_retryable_error
from polyester.gen.auth.v1 import subaccounts_pb2
from polyester.models import ActivityActor


def test_the_key_refusal_code_is_named_and_final() -> None:
    assert polyester.AUTH_STRATEGY_BOT_SUBACCOUNT_KEY_REFUSED == (
        "AUTH_STRATEGY_BOT_SUBACCOUNT_KEY_REFUSED"
    )
    assert "AUTH_STRATEGY_BOT_SUBACCOUNT_KEY_REFUSED" in polyester.__all__
    error = PolyesterApiError(
        "trading bot sub-accounts take no API key",
        code=polyester.AUTH_STRATEGY_BOT_SUBACCOUNT_KEY_REFUSED,
    )
    assert not is_retryable_error(error)


def test_a_bots_stop_reads_as_a_system_activity_reason() -> None:
    event = subaccount_activity_event_from_proto(
        subaccounts_pb2.ActivityEvent(
            actor=subaccounts_pb2.ActivityActor(
                kind=subaccounts_pb2.ACTIVITY_ACTOR_SYSTEM,
                system_reason=subaccounts_pb2.ACTIVITY_SYSTEM_STRATEGY_BOT_STOPPED,
            )
        )
    )
    assert event.actor == ActivityActor(kind="system", system_reason="strategy_bot_stopped")
