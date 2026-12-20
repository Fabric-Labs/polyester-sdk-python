"""A deposit and withdraw route carries its zipped-asset group ID, the ID
``chain_analytics.get_zipped_asset_supply_group`` reads, from the config into
the catalogs and through a supply update. A route without one keeps it empty.
"""

from __future__ import annotations

from datetime import UTC, datetime

from polyester.catalogs.zipper import build_zipper_catalog_data
from polyester.catalogs.zipper_supply import patch_zipper_catalog_supply
from polyester.codecs.decode.zipper import deposit_withdraw_config_from_proto
from polyester.gen.chain.zipper.v1 import zipper_pb2
from polyester.models.zipper import ZippedAssetSupplyUpdate

GROUP = "usdt-stable-group"


def _config():
    return deposit_withdraw_config_from_proto(
        zipper_pb2.GetDepositWithdrawConfigResponse(
            chains=[zipper_pb2.ChainConfig(chain_id=1, code="eth", name="Ethereum")],
            assets=[
                zipper_pb2.AssetConfig(
                    asset="USDT",
                    ledger_id=42,
                    quantity_scale=6,
                    variants=[
                        zipper_pb2.AssetChainVariant(zipped_asset_id=7, chain_id=1, group_id=GROUP),
                        zipper_pb2.AssetChainVariant(zipped_asset_id=8, chain_id=1),
                    ],
                )
            ],
        )
    )


def test_a_decoded_route_carries_its_group_id() -> None:
    variants = _config().assets[0].variants
    assert [v.group_id for v in variants] == [GROUP, ""]


def test_a_catalog_route_carries_its_group_id_through_a_supply_update() -> None:
    catalog = build_zipper_catalog_data(_config())
    chains = catalog.assets[0].chains
    assert [c.group_id for c in chains] == [GROUP, ""]
    patched = patch_zipper_catalog_supply(
        catalog,
        [
            ZippedAssetSupplyUpdate(
                zipped_asset_id=7,
                supply="1.5",
                status="available",
                observed_at=datetime(2026, 12, 20, tzinfo=UTC),
            )
        ],
    )
    assert [c.group_id for c in patched.assets[0].chains] == [GROUP, ""]
