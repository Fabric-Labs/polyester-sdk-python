"""A supply update the stream patches into the catalogs reaches every view of
the funding config: ``catalogs.zipper``, ``catalogs.deposit_withdraw_config``
and the ``catalogs.zipper_config`` dict built from it all report the patched
``supply``, ``supply_status`` and ``supply_observed_at``. A route the update
does not name keeps its values everywhere."""

from __future__ import annotations

from datetime import UTC, datetime
from typing import Any

import msgspec

from polyester.catalogs import CatalogManager
from polyester.gen.chain.zipper.v1 import zipper_pb2
from polyester.models.zipper import (
    DepositWithdrawConfig,
    ZipperAssetChainVariant,
    ZipperAssetConfig,
    ZipperChainConfig,
)
from polyester.services.zipper import AsyncZipperService

LOADED_AT = datetime(2026, 12, 9, 20, 49, 2, 19609, tzinfo=UTC)
UPDATED_AT = datetime(2026, 12, 9, 20, 49, 54, 929442, tzinfo=UTC)


def _catalogs() -> CatalogManager:
    variant = {"chain_id": 1, "supply_status": "available", "supply_observed_at": LOADED_AT}
    config = DepositWithdrawConfig(
        chains=[ZipperChainConfig(chain_id=1, code="eth", name="Ethereum")],
        assets=[
            ZipperAssetConfig(
                asset="USDT",
                ledger_id=42,
                quantity_scale=6,
                variants=[
                    ZipperAssetChainVariant(zipped_asset_id=3, supply="26731161.624958", **variant),
                    ZipperAssetChainVariant(zipped_asset_id=8, supply="7772628.683075", **variant),
                ],
            )
        ],
        ts_ms=1_796_849_342_000,
    )
    catalogs = CatalogManager()
    catalogs.hydrate_deposit_withdraw_config(config)
    return catalogs


def _views(catalogs: CatalogManager, zipped_asset_id: int) -> dict[str, tuple[Any, Any, Any]]:
    """The route's (supply, supply_status, supply_observed_at) in each view;
    the dict view's time as the datetime its ISO string names."""
    assert catalogs.zipper is not None and catalogs.deposit_withdraw_config is not None
    chain = next(
        c for a in catalogs.zipper.assets for c in a.chains if c.zipped_asset_id == zipped_asset_id
    )
    variant = next(
        v
        for a in catalogs.deposit_withdraw_config.assets
        for v in a.variants
        if v.zipped_asset_id == zipped_asset_id
    )
    raw = next(
        v
        for a in catalogs.zipper_config["assets"]
        for v in a["variants"]
        if v["zipped_asset_id"] == zipped_asset_id
    )
    observed = raw.get("supply_observed_at")
    return {
        "zipper": (chain.supply, chain.supply_status, chain.supply_observed_at),
        "deposit_withdraw_config": (
            variant.supply,
            variant.supply_status,
            variant.supply_observed_at,
        ),
        "zipper_config": (
            raw.get("supply"),
            raw.get("supply_status"),
            msgspec.convert(observed, datetime) if observed is not None else None,
        ),
    }


def _apply(catalogs: CatalogManager, *updates: zipper_pb2.ZippedAssetSupplyUpdate) -> None:
    batch = zipper_pb2.ZippedAssetSupplyBatch(updates=list(updates))
    AsyncZipperService(None, catalogs=catalogs)._decode_supply_batch(batch.SerializeToString())


def _observed(at: datetime) -> dict[str, int]:
    return {"seconds": int(at.timestamp()), "nanos": at.microsecond * 1000}


def test_a_patched_supply_reaches_every_view() -> None:
    catalogs = _catalogs()
    _apply(
        catalogs,
        zipper_pb2.ZippedAssetSupplyUpdate(
            zipped_asset_id=3,
            supply_q=26_731_157_344_958,
            status=zipper_pb2.AVAILABLE,
            observed_at=_observed(UPDATED_AT),
        ),
    )
    patched = ("26731157.344958", "available", UPDATED_AT)
    assert _views(catalogs, 3) == dict.fromkeys(
        ("zipper", "deposit_withdraw_config", "zipper_config"), patched
    )
    untouched = ("7772628.683075", "available", LOADED_AT)
    assert _views(catalogs, 8) == dict.fromkeys(
        ("zipper", "deposit_withdraw_config", "zipper_config"), untouched
    )


def test_a_stale_route_reads_stale_in_every_view() -> None:
    catalogs = _catalogs()
    _apply(
        catalogs,
        zipper_pb2.ZippedAssetSupplyUpdate(
            zipped_asset_id=8,
            supply_q=7_772_628_683_075,
            status=zipper_pb2.STALE,
            observed_at=_observed(LOADED_AT),
        ),
    )
    stale = ("7772628.683075", "stale", LOADED_AT)
    assert _views(catalogs, 8) == dict.fromkeys(
        ("zipper", "deposit_withdraw_config", "zipper_config"), stale
    )


def test_an_update_that_changes_nothing_leaves_every_view_as_it_was() -> None:
    catalogs = _catalogs()
    before = catalogs.deposit_withdraw_config
    _apply(
        catalogs,
        zipper_pb2.ZippedAssetSupplyUpdate(
            zipped_asset_id=3,
            supply_q=26_731_161_624_958,
            status=zipper_pb2.AVAILABLE,
            observed_at=_observed(LOADED_AT),
        ),
    )
    assert catalogs.deposit_withdraw_config is before
    assert _views(catalogs, 3)["zipper_config"] == ("26731161.624958", "available", LOADED_AT)
