from __future__ import annotations

from typing import Any

from polyester.codecs.decode.common import api_data_from_proto, require_id
from polyester.codecs.enums import resolve_proto_enum
from polyester.codecs.scalars import UINT32_MAX, exact_integer
from polyester.errors import PolyesterValidationError
from polyester.gen.chain.analytics.v1 import analytics_read_pb2
from polyester.gen.chain.analytics.v1.analytics_read_connect import ChainAnalyticsServiceClient
from polyester.models import ApiData
from polyester.services._base import BaseService
from polyester.services._generated import unary_public_decoded

_ANALYTICS_RANGE_ALIASES = {
    "1d": analytics_read_pb2.DAY_1,
    "7d": analytics_read_pb2.DAY_7,
    "30d": analytics_read_pb2.DAY_30,
    "90d": analytics_read_pb2.DAY_90,
    "180d": analytics_read_pb2.DAY_180,
    "365d": analytics_read_pb2.DAY_365,
}


def _analytics_range(value: str) -> Any:
    return resolve_proto_enum(
        analytics_read_pb2,
        value,
        aliases=_ANALYTICS_RANGE_ALIASES,
        field_name="range",
    )


def _ts_sec(value: object, name: str) -> int:
    """A window bound: an integer of Unix seconds (0, the default, leaves it to
    ``range``). Any other type is refused before sending, never converted."""
    return exact_integer(value, name, min_value=0, max_value=UINT32_MAX)


def zipped_asset_supply_group_from_proto(
    msg: analytics_read_pb2.GetZippedAssetSupplyGroupResponse,
) -> ApiData:
    require_id("GetZippedAssetSupplyGroup", "group_id", msg.group_id)
    return api_data_from_proto(msg)


class AsyncChainAnalyticsService(BaseService):
    async def get_zipped_asset_supply(
        self,
        *,
        zipped_asset_id: int,
        range: str,
        bucket: str = "",
        start_ts_sec: int = 0,
        end_ts_sec: int = 0,
    ) -> ApiData:
        """A zipped asset's supply over a window. Public.

        Value ``i`` of every column is the bucket that starts at
        ``startTsSec + i * bucket``: the response holds exactly ``points``
        values per column, ``(endTsSec - startTsSec) / bucket + 1``, on a
        UTC-aligned grid that every series shares. Each value is the level at
        the end of its bucket, except the last: it is the level at the
        window's end, the requested ``end_ts_sec`` (or the time of the request
        when it is omitted), which can be earlier than that bucket's end. The
        returned ``endTsSec`` is the last bucket's start, not that time, so two
        reads that return the same ``endTsSec`` can differ in their last value.
        A bucket with no new record repeats the level before it, and one with
        no record at or before it is ``0``.
        """
        request = analytics_read_pb2.GetZippedAssetSupplyRequest(
            zipped_asset_id=exact_integer(
                zipped_asset_id, "zipped_asset_id", min_value=0, max_value=UINT32_MAX
            ),
            range=_analytics_range(range),
            bucket=bucket,
            start_ts_sec=_ts_sec(start_ts_sec, "start_ts_sec"),
            end_ts_sec=_ts_sec(end_ts_sec, "end_ts_sec"),
        )
        return await unary_public_decoded(
            self._transport,
            ChainAnalyticsServiceClient,
            lambda client, req: client.get_zipped_asset_supply(req),
            request,
            api_data_from_proto,
        )

    async def get_zipped_asset_supply_group(
        self,
        *,
        group_id: str,
        range: str,
        bucket: str = "",
        start_ts_sec: int = 0,
        end_ts_sec: int = 0,
    ) -> ApiData:
        """A group of zipped assets' supply over a window. Public.

        Value ``i`` of every column is the bucket that starts at
        ``startTsSec + i * bucket``: the response holds exactly ``points``
        values per column, ``(endTsSec - startTsSec) / bucket + 1``, on a
        UTC-aligned grid that every series shares. Each value is the level at
        the end of its bucket, except the last: it is the level at the
        window's end, the requested ``end_ts_sec`` (or the time of the request
        when it is omitted), which can be earlier than that bucket's end. The
        returned ``endTsSec`` is the last bucket's start, not that time, so two
        reads that return the same ``endTsSec`` can differ in their last value.
        A bucket with no new record repeats the level before it, and one with
        no record at or before it is ``0``.
        """
        request = analytics_read_pb2.GetZippedAssetSupplyGroupRequest(
            group_id=group_id,
            range=_analytics_range(range),
            bucket=bucket,
            start_ts_sec=_ts_sec(start_ts_sec, "start_ts_sec"),
            end_ts_sec=_ts_sec(end_ts_sec, "end_ts_sec"),
        )
        return await unary_public_decoded(
            self._transport,
            ChainAnalyticsServiceClient,
            lambda client, req: client.get_zipped_asset_supply_group(req),
            request,
            zipped_asset_supply_group_from_proto,
        )

    async def get_unified_asset_balances(
        self,
        *,
        asset_id: int,
        range: str,
        bucket: str = "",
        start_ts_sec: int = 0,
        end_ts_sec: int = 0,
    ) -> ApiData:
        """A unified asset's balances over a window. Public.

        Value ``i`` of every column is the bucket that starts at
        ``startTsSec + i * bucket``: the response holds exactly ``points``
        values per column, ``(endTsSec - startTsSec) / bucket + 1``, on a
        UTC-aligned grid that every series shares. Each value is the level at
        the end of its bucket, except the last: it is the level at the
        window's end, the requested ``end_ts_sec`` (or the time of the request
        when it is omitted), which can be earlier than that bucket's end. The
        returned ``endTsSec`` is the last bucket's start, not that time, so two
        reads that return the same ``endTsSec`` can differ in their last value.
        A bucket with no new record repeats the level before it, and one with
        no record at or before it is ``0``.
        """
        if asset_id <= 0:
            raise PolyesterValidationError("asset_id must be positive")
        if asset_id > UINT32_MAX:
            raise PolyesterValidationError("asset_id must be at most 2**32 - 1")
        request = analytics_read_pb2.GetUnifiedAssetBalancesRequest(
            asset_id=asset_id,
            range=_analytics_range(range),
            bucket=bucket,
            start_ts_sec=_ts_sec(start_ts_sec, "start_ts_sec"),
            end_ts_sec=_ts_sec(end_ts_sec, "end_ts_sec"),
        )
        return await unary_public_decoded(
            self._transport,
            ChainAnalyticsServiceClient,
            lambda client, req: client.get_unified_asset_balances(req),
            request,
            api_data_from_proto,
        )
