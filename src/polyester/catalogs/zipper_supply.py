from __future__ import annotations

import time

import msgspec

from polyester.models.zipper import (
    DepositWithdrawConfig,
    ZippedAssetSupplyUpdate,
    ZipperAssetChainVariant,
    ZipperCatalogData,
    ZipperEnrichedAssetChain,
    ZipperEnrichedAssetConfig,
)


def patch_zipper_catalog_supply(
    catalog: ZipperCatalogData,
    updates: list[ZippedAssetSupplyUpdate],
) -> ZipperCatalogData:
    if not updates:
        return catalog

    update_by_id = {item.zipped_asset_id: item for item in updates}
    changed = False
    next_assets: list[ZipperEnrichedAssetConfig] = []

    for asset in catalog.assets:
        asset_changed = False
        next_chains: list[ZipperEnrichedAssetChain] = []
        for chain in asset.chains:
            update = update_by_id.get(chain.zipped_asset_id)
            if update is None or (
                update.supply == chain.supply
                and update.status == chain.supply_status
                and update.observed_at == chain.supply_observed_at
            ):
                next_chains.append(chain)
                continue
            asset_changed = True
            changed = True
            next_chains.append(
                ZipperEnrichedAssetChain(
                    chain_id=chain.chain_id,
                    code=chain.code,
                    name=chain.name,
                    native_chain_id=chain.native_chain_id,
                    native_currency_symbol=chain.native_currency_symbol,
                    explorer_url=chain.explorer_url,
                    icon=chain.icon,
                    required_confirmations=chain.required_confirmations,
                    confirmation_time_seconds=chain.confirmation_time_seconds,
                    is_case_sensitive=chain.is_case_sensitive,
                    min_address_length=chain.min_address_length,
                    max_address_length=chain.max_address_length,
                    memo_requirement=chain.memo_requirement,
                    memo_label=chain.memo_label,
                    memo_format_hint=chain.memo_format_hint,
                    zipped_asset_id=chain.zipped_asset_id,
                    is_native_asset=chain.is_native_asset,
                    network_fee=chain.network_fee,
                    network_fee_ts_sec=chain.network_fee_ts_sec,
                    deposit_min_amount=chain.deposit_min_amount,
                    withdraw_min_amount=chain.withdraw_min_amount,
                    group_id=chain.group_id,
                    supply=update.supply,
                    supply_status=update.status,
                    supply_observed_at=update.observed_at,
                    source_token=chain.source_token,
                    z_token=chain.z_token,
                    deposit_status=chain.deposit_status,
                    withdrawal_status=chain.withdrawal_status,
                )
            )
        if asset_changed:
            next_assets.append(
                ZipperEnrichedAssetConfig(
                    asset=asset.asset,
                    ledger_id=asset.ledger_id,
                    name=asset.name,
                    icon=asset.icon,
                    quantity_scale=asset.quantity_scale,
                    quantity_display_decimals=asset.quantity_display_decimals,
                    u_asset_id=asset.u_asset_id,
                    chains=next_chains,
                )
            )
        else:
            next_assets.append(asset)

    if not changed:
        return catalog

    ts_ms = int(time.time() * 1000)
    return ZipperCatalogData(
        chains=list(catalog.chains),
        assets=next_assets,
        contracts=list(catalog.contracts),
        ts_ms=ts_ms,
    )


def patch_deposit_withdraw_config_supply(
    config: DepositWithdrawConfig,
    updates: list[ZippedAssetSupplyUpdate],
) -> DepositWithdrawConfig:
    """``config`` with each updated route's ``supply``, ``supply_status`` and
    ``supply_observed_at``, as :func:`patch_zipper_catalog_supply` patches the
    typed catalog built from it; ``config`` itself when nothing changes. The
    config's ``ts_ms`` stays the server's: only the supply fields move."""
    if not updates:
        return config
    update_by_id = {item.zipped_asset_id: item for item in updates}

    def patched(variant: ZipperAssetChainVariant) -> ZipperAssetChainVariant:
        update = update_by_id.get(variant.zipped_asset_id)
        if update is None or (
            update.supply == variant.supply
            and update.status == variant.supply_status
            and update.observed_at == variant.supply_observed_at
        ):
            return variant
        return msgspec.structs.replace(
            variant,
            supply=update.supply,
            supply_status=update.status,
            supply_observed_at=update.observed_at,
        )

    changed = False
    assets = []
    for asset in config.assets:
        variants = [patched(variant) for variant in asset.variants]
        if any(new is not old for new, old in zip(variants, asset.variants, strict=True)):
            changed = True
            asset = msgspec.structs.replace(asset, variants=variants)
        assets.append(asset)
    if not changed:
        return config
    return msgspec.structs.replace(config, assets=assets)
