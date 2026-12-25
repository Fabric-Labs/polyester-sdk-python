from __future__ import annotations

import re

from polyester.codecs.proto_helpers import has_field, proto_enum_name
from polyester.codecs.proto_helpers import timestamp_to_datetime as _timestamp
from polyester.errors import PolyesterResponseContractError
from polyester.gen.vip.v1 import vip_pb2
from polyester.models.vip import (
    NextVIPTierThresholds,
    VIPMetricQuality,
    VIPStatus,
    VIPTier,
    VIPTiersList,
)

# The contract's AOP threshold: a positive decimal of at most 40 characters.
_AOP_THRESHOLD = re.compile(r"0[.][0-9]{1,18}|[1-9][0-9]{0,20}([.][0-9]{1,18})?")


def _require_text(operation: str, field: str, value: str) -> None:
    # The contract requires these (min_len 1); blank is as absent.
    if not value.strip():
        raise PolyesterResponseContractError(operation, f"missing {field}")


def vip_tier_from_proto(msg: vip_pb2.VIPTier) -> VIPTier:
    """A tier of the catalog. VIP1 to VIP10 carry an AOP threshold, which must
    keep its pattern; volume and fee rates are required."""
    aop = None
    if has_field(msg, "aop_threshold_usd"):
        aop = msg.aop_threshold_usd
        if len(aop) > 40 or not _AOP_THRESHOLD.fullmatch(aop):
            raise PolyesterResponseContractError(
                "ListVIPTiers", f"VIP{msg.tier} aop_threshold_usd {aop!r} is not a positive decimal"
            )
    elif msg.tier >= 1:
        raise PolyesterResponseContractError(
            "ListVIPTiers", f"VIP{msg.tier} has no aop_threshold_usd"
        )
    for field in ("volume_threshold_usd", "maker_fee_rate_percent", "taker_fee_rate_percent"):
        _require_text("ListVIPTiers", f"VIP{msg.tier} {field}", getattr(msg, field))
    return VIPTier(
        tier=int(msg.tier),
        volume_threshold_usd=msg.volume_threshold_usd or "",
        aop_threshold_usd=aop,
        maker_fee_rate_percent=msg.maker_fee_rate_percent or "",
        taker_fee_rate_percent=msg.taker_fee_rate_percent or "",
        subaccount_limit=int(msg.subaccount_limit),
    )


def vip_tiers_list_from_proto(msg: vip_pb2.ListVIPTiersResponse) -> VIPTiersList:
    """The tier catalog. A catalog that breaks its contract (retention outside
    1 to 10000 basis points, no effective_from, or a tier as
    ``vip_tier_from_proto`` refuses it) raises
    :class:`~polyester.errors.PolyesterResponseContractError`."""
    if not 1 <= msg.retention_threshold_bp <= 10_000:
        raise PolyesterResponseContractError(
            "ListVIPTiers",
            f"retention_threshold_bp {msg.retention_threshold_bp} is outside 1..10000",
        )
    if not has_field(msg, "effective_from"):
        raise PolyesterResponseContractError("ListVIPTiers", "missing effective_from")
    return VIPTiersList(
        policy_version=int(msg.policy_version),
        effective_from=_timestamp(msg.effective_from) if has_field(msg, "effective_from") else None,
        retention_threshold_bp=int(msg.retention_threshold_bp),
        tiers=[vip_tier_from_proto(item) for item in msg.tiers],
    )


def next_vip_tier_thresholds_from_proto(
    msg: vip_pb2.NextVIPTierThresholds,
) -> NextVIPTierThresholds:
    if msg.tier < 1:
        raise PolyesterResponseContractError("GetVIPStatus", "next_tier_thresholds.tier is 0")
    for field in ("volume_threshold_usd", "aop_threshold_usd"):
        _require_text("GetVIPStatus", f"next_tier_thresholds.{field}", getattr(msg, field))
    return NextVIPTierThresholds(
        tier=int(msg.tier),
        volume_threshold_usd=msg.volume_threshold_usd or "",
        aop_threshold_usd=msg.aop_threshold_usd or "",
    )


def _metric_quality(msg: vip_pb2.GetVIPStatusResponse, field: str) -> VIPMetricQuality | None:
    if not has_field(msg, field):
        return None
    quality = getattr(msg, field)
    status = proto_enum_name(vip_pb2.VIPMetricStatus, quality.status)
    return VIPMetricQuality(
        status=status.removeprefix("metric_"),
        incomplete_hours=int(quality.incomplete_hours),
    )


def vip_status_from_proto(msg: vip_pb2.GetVIPStatusResponse) -> VIPStatus:
    """The caller's VIP status. A status without policy_effective_from, with a
    blank settled volume or average AOP, or with next-tier thresholds that break
    their contract raises :class:`~polyester.errors.PolyesterResponseContractError`."""
    if not has_field(msg, "policy_effective_from"):
        raise PolyesterResponseContractError("GetVIPStatus", "missing policy_effective_from")
    for field in ("settled_volume_30d_usd", "average_aop_30d_usd"):
        if has_field(msg, field):
            _require_text("GetVIPStatus", field, getattr(msg, field))
    next_thresholds = None
    if has_field(msg, "next_tier_thresholds"):
        next_thresholds = next_vip_tier_thresholds_from_proto(msg.next_tier_thresholds)
    return VIPStatus(
        tier=int(msg.tier),
        volume_tier=int(msg.volume_tier),
        aop_tier=int(msg.aop_tier),
        settled_volume_30d_usd=msg.settled_volume_30d_usd
        if has_field(msg, "settled_volume_30d_usd")
        else None,
        average_aop_30d_usd=msg.average_aop_30d_usd
        if has_field(msg, "average_aop_30d_usd")
        else None,
        policy_version=int(msg.policy_version),
        policy_effective_from=_timestamp(msg.policy_effective_from)
        if has_field(msg, "policy_effective_from")
        else None,
        effective_from=_timestamp(msg.effective_from) if has_field(msg, "effective_from") else None,
        evaluated_at=_timestamp(msg.evaluated_at) if has_field(msg, "evaluated_at") else None,
        metrics_as_of=_timestamp(msg.metrics_as_of) if has_field(msg, "metrics_as_of") else None,
        next_tier_thresholds=next_thresholds,
        settled_volume_quality=_metric_quality(msg, "settled_volume_quality"),
        average_aop_quality=_metric_quality(msg, "average_aop_quality"),
    )
