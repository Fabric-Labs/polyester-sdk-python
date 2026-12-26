from datetime import UTC, datetime

import pytest
from google.protobuf.timestamp_pb2 import Timestamp

from polyester.codecs.decode.fees import spot_fee_rates_list_from_proto
from polyester.codecs.decode.trading_rate_limits import (
    rate_limit_config_from_proto,
    trading_rate_limits_from_proto,
)
from polyester.codecs.decode.vip import vip_status_from_proto, vip_tiers_list_from_proto
from polyester.errors import PolyesterResponseContractError
from polyester.gen.fees.v1 import fees_pb2
from polyester.gen.fees.v1.fees_connect import FeeServiceClient
from polyester.gen.ratelimit.v1 import ratelimit_pb2
from polyester.gen.ratelimit.v1.ratelimit_connect import RateLimitServiceClient
from polyester.gen.vip.v1 import vip_pb2
from polyester.gen.vip.v1.vip_connect import VIPServiceClient


def test_generated_connect_clients_import_from_package() -> None:
    assert FeeServiceClient.__name__ == "FeeServiceClient"
    assert VIPServiceClient.__name__ == "VIPServiceClient"
    assert RateLimitServiceClient.__name__ == "RateLimitServiceClient"


def _ts(seconds: int, nanos: int = 0) -> Timestamp:
    return Timestamp(seconds=seconds, nanos=nanos)


def test_vip_tiers_preserve_optional_aop_and_timestamps() -> None:
    msg = vip_pb2.ListVIPTiersResponse(
        policy_version=7,
        effective_from=_ts(1_700_000_000, 250_000_000),
        retention_threshold_bp=9500,
        tiers=[
            vip_pb2.VIPTier(
                tier=0,
                volume_threshold_usd="0",
                maker_fee_rate_percent="0.02",
                taker_fee_rate_percent="0.05",
            ),
            vip_pb2.VIPTier(
                tier=1,
                volume_threshold_usd="100000",
                aop_threshold_usd="50000.5",
                maker_fee_rate_percent="0.01",
                taker_fee_rate_percent="0.04",
                subaccount_limit=5,
            ),
        ],
    )
    result = vip_tiers_list_from_proto(msg)
    assert result.policy_version == 7
    assert result.retention_threshold_bp == 9500
    assert result.effective_from == datetime.fromtimestamp(1_700_000_000.25, tz=UTC)
    assert result.tiers[0].aop_threshold_usd is None
    assert result.tiers[1].aop_threshold_usd == "50000.5"
    assert result.tiers[1].volume_threshold_usd == "100000"
    assert [tier.subaccount_limit for tier in result.tiers] == [0, 5]


def test_vip_status_omits_unset_qualification_fields() -> None:
    msg = vip_pb2.GetVIPStatusResponse(
        tier=0,
        volume_tier=0,
        aop_tier=0,
        policy_version=1,
        policy_effective_from=_ts(1_700_000_100),
    )
    status = vip_status_from_proto(msg)
    assert status.tier == 0
    assert status.settled_volume_30d_usd is None
    assert status.average_aop_30d_usd is None
    assert status.effective_from is None
    assert status.evaluated_at is None
    assert status.metrics_as_of is None
    assert status.next_tier_thresholds is None
    assert status.policy_effective_from == datetime.fromtimestamp(1_700_000_100, tz=UTC)


def test_vip_status_surfaces_next_tier_and_metrics() -> None:
    msg = vip_pb2.GetVIPStatusResponse(
        tier=2,
        volume_tier=2,
        aop_tier=1,
        settled_volume_30d_usd="250000.12",
        average_aop_30d_usd="80000",
        policy_version=3,
        policy_effective_from=_ts(10),
        effective_from=_ts(20),
        evaluated_at=_ts(30),
        metrics_as_of=_ts(40),
        next_tier_thresholds=vip_pb2.NextVIPTierThresholds(
            tier=3,
            volume_threshold_usd="500000",
            aop_threshold_usd="150000",
        ),
    )
    status = vip_status_from_proto(msg)
    assert status.settled_volume_30d_usd == "250000.12"
    assert status.next_tier_thresholds is not None
    assert status.next_tier_thresholds.tier == 3
    assert status.metrics_as_of == datetime.fromtimestamp(40, tz=UTC)


def _catalog(**edits: object) -> vip_pb2.ListVIPTiersResponse:
    """A catalog that keeps the contract: VIP0 without an AOP threshold, VIP1
    to VIP10 with one."""
    msg = vip_pb2.ListVIPTiersResponse(
        policy_version=1,
        effective_from=_ts(1_700_000_000),
        retention_threshold_bp=8000,
        tiers=[
            vip_pb2.VIPTier(
                tier=tier,
                volume_threshold_usd=str(tier * 100_000),
                maker_fee_rate_percent="0.02",
                taker_fee_rate_percent="0.05",
                **({"aop_threshold_usd": f"{tier * 10_000}.5"} if tier else {}),
            )
            for tier in range(11)
        ],
    )
    for path, value in edits.items():
        target: object = msg
        *parents, field = path.split(".")
        for parent in parents:
            target = msg.tiers[int(parent)] if parent.isdigit() else getattr(target, parent)
        if value is None:
            target.ClearField(field)  # type: ignore[attr-defined]
        else:
            setattr(target, field, value)
    return msg


# The contract's rules on the tier catalog that the TypeScript SDK enforces
# too, and the AOP threshold's own pattern: each breach is refused as a
# response contract violation, never returned.
VIP_TIER_BREACHES = {
    "retention 0": ({"retention_threshold_bp": 0}, "retention_threshold_bp"),
    "retention above 10000": ({"retention_threshold_bp": 10_001}, "retention_threshold_bp"),
    "empty AOP": ({"1.aop_threshold_usd": ""}, "aop_threshold_usd"),
    "AOP over 40 characters": (
        {"1.aop_threshold_usd": "1" * 21 + "." + "1" * 19},
        "aop_threshold_usd",
    ),
    "AOP of 0": ({"1.aop_threshold_usd": "0"}, "aop_threshold_usd"),
    "AOP with a sign": ({"1.aop_threshold_usd": "-5"}, "aop_threshold_usd"),
    "VIP1 without AOP": ({"1.aop_threshold_usd": None}, "aop_threshold_usd"),
    "VIP10 without AOP": ({"10.aop_threshold_usd": None}, "aop_threshold_usd"),
    "blank volume": ({"2.volume_threshold_usd": " "}, "volume_threshold_usd"),
    "blank maker rate": ({"2.maker_fee_rate_percent": ""}, "maker_fee_rate_percent"),
    "blank taker rate": ({"2.taker_fee_rate_percent": ""}, "taker_fee_rate_percent"),
    "no effective_from": ({"effective_from": None}, "effective_from"),
}


def test_vip_tier_catalog_control_decodes() -> None:
    result = vip_tiers_list_from_proto(_catalog())
    assert [t.aop_threshold_usd for t in result.tiers][:2] == [None, "10000.5"]
    assert len(result.tiers) == 11


@pytest.mark.parametrize(
    ("edits", "field"), VIP_TIER_BREACHES.values(), ids=VIP_TIER_BREACHES.keys()
)
def test_vip_tier_catalog_breaking_the_contract_is_refused(edits: dict, field: str) -> None:
    with pytest.raises(PolyesterResponseContractError, match=f"ListVIPTiers: .*{field}"):
        vip_tiers_list_from_proto(_catalog(**edits))


def _status(**edits: object) -> vip_pb2.GetVIPStatusResponse:
    msg = vip_pb2.GetVIPStatusResponse(
        tier=1,
        volume_tier=1,
        aop_tier=1,
        settled_volume_30d_usd="100",
        average_aop_30d_usd="50",
        policy_version=1,
        policy_effective_from=_ts(10),
        next_tier_thresholds=vip_pb2.NextVIPTierThresholds(
            tier=2, volume_threshold_usd="500000", aop_threshold_usd="150000"
        ),
    )
    for path, value in edits.items():
        target: object = msg
        *parents, field = path.split(".")
        for parent in parents:
            target = getattr(target, parent)
        if value is None:
            target.ClearField(field)  # type: ignore[attr-defined]
        else:
            setattr(target, field, value)
    return msg


VIP_STATUS_BREACHES = {
    "no policy_effective_from": ({"policy_effective_from": None}, "policy_effective_from"),
    "blank settled volume": ({"settled_volume_30d_usd": " "}, "settled_volume_30d_usd"),
    "blank average AOP": ({"average_aop_30d_usd": ""}, "average_aop_30d_usd"),
    "next tier 0": ({"next_tier_thresholds.tier": 0}, "next_tier_thresholds.tier"),
    "next tier blank volume": (
        {"next_tier_thresholds.volume_threshold_usd": ""},
        "next_tier_thresholds.volume_threshold_usd",
    ),
    "next tier blank AOP": (
        {"next_tier_thresholds.aop_threshold_usd": " "},
        "next_tier_thresholds.aop_threshold_usd",
    ),
}


def test_vip_status_control_decodes() -> None:
    assert vip_status_from_proto(_status()).next_tier_thresholds is not None


@pytest.mark.parametrize(
    ("edits", "field"), VIP_STATUS_BREACHES.values(), ids=VIP_STATUS_BREACHES.keys()
)
def test_vip_status_breaking_the_contract_is_refused(edits: dict, field: str) -> None:
    with pytest.raises(PolyesterResponseContractError, match=f"GetVIPStatus: .*{field}"):
        vip_status_from_proto(_status(**edits))


def test_spot_fee_rates_decode_rows() -> None:
    msg = fees_pb2.GetSpotFeeRatesResponse(
        fee_rates=[
            fees_pb2.SpotFeeRate(
                symbol_id=7,
                maker_fee_rate_percent="0.01",
                taker_fee_rate_percent="0.04",
                reserve_fee_rate_percent="0.1",
                post_only_reserve_fee_rate_percent="0.08",
                vip_tier=2,
            )
        ]
    )
    result = spot_fee_rates_list_from_proto(msg)
    assert len(result.fee_rates) == 1
    row = result.fee_rates[0]
    assert row.symbol_id == 7
    assert row.symbol == ""
    assert row.vip_tier == 2


# Every rate is required (min_len 1 in the contract): a row without one is
# refused, never read as "".
@pytest.mark.parametrize(
    "missing",
    [
        "maker_fee_rate_percent",
        "taker_fee_rate_percent",
        "reserve_fee_rate_percent",
        "post_only_reserve_fee_rate_percent",
    ],
)
def test_spot_fee_rates_refuse_a_row_without_a_rate(missing: str) -> None:
    rates = {
        "maker_fee_rate_percent": "0.01",
        "taker_fee_rate_percent": "0.04",
        "reserve_fee_rate_percent": "0.1",
        "post_only_reserve_fee_rate_percent": "0.08",
    }
    del rates[missing]
    msg = fees_pb2.GetSpotFeeRatesResponse(fee_rates=[fees_pb2.SpotFeeRate(symbol_id=7, **rates)])
    with pytest.raises(PolyesterResponseContractError, match=f"GetSpotFeeRates: .*{missing}"):
        spot_fee_rates_list_from_proto(msg)


def test_rate_limit_config_uses_full_policy_class_names() -> None:
    msg = ratelimit_pb2.GetRateLimitConfigResponse(
        policy_version=9,
        effective_from=_ts(50),
        rules=[
            ratelimit_pb2.TradingRateLimitRule(
                policy_class=ratelimit_pb2.TRADING_RATE_LIMIT_CLASS_PLACE,
                vip_tier=0,
                quota_weight=100,
                period_ms=1000,
                burst_weight=20,
            ),
            ratelimit_pb2.TradingRateLimitRule(
                policy_class=99,
                vip_tier=1,
                quota_weight=50,
                period_ms=1000,
                burst_weight=10,
            ),
        ],
    )
    result = rate_limit_config_from_proto(msg)
    assert result.policy_version == 9
    assert result.rules[0].policy_class == "TRADING_RATE_LIMIT_CLASS_PLACE"
    assert result.rules[1].policy_class == "UNKNOWN_TRADING_RATE_LIMIT_CLASS(99)"


def test_trading_rate_limits_decode_account_and_api_key_rules() -> None:
    rule = ratelimit_pb2.TradingRateLimitRule(
        policy_class=ratelimit_pb2.TRADING_RATE_LIMIT_CLASS_CANCEL,
        vip_tier=3,
        quota_weight=200,
        period_ms=500,
        burst_weight=40,
    )
    msg = ratelimit_pb2.GetTradingRateLimitsResponse(
        policy_version=4,
        rules=[rule],
        api_key_rules=[rule],
    )
    result = trading_rate_limits_from_proto(msg)
    assert result.effective_from is None
    assert result.rules[0].policy_class == "TRADING_RATE_LIMIT_CLASS_CANCEL"
    assert result.api_key_rules[0].vip_tier == 3
