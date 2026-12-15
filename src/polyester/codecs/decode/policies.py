from __future__ import annotations

from polyester.catalogs import CatalogManager
from polyester.codecs.decode.common import required_id_text
from polyester.codecs.proto_helpers import optional_timestamp, proto_enum_name
from polyester.codecs.public_id import id_text
from polyester.errors import PolyesterResponseContractError
from polyester.gen.auth.v1 import policies_pb2
from polyester.models.policies import (
    ApiPolicy,
    SpotMarketRule,
    SubaccountPolicy,
)


def _spot_market_from_proto(
    msg: policies_pb2.SpotMarketRule,
    catalogs: CatalogManager | None = None,
) -> SpotMarketRule:
    symbol_id = int(msg.symbol_id)
    symbol = catalogs.symbol_for_symbol_id(symbol_id) if catalogs is not None else None
    return SpotMarketRule(
        symbol_id=symbol_id,
        symbol=symbol or "",
    )


def _policy_actions_from_proto(actions: list[int]) -> list[str]:
    return [
        proto_enum_name(policies_pb2.PolicyAction, action)
        for action in actions
        if action != policies_pb2.UNSPECIFIED
    ]


def _lineage(msg) -> dict:
    """A policy's template lineage: a copy names both the template and the
    template revision it was copied from, a policy that is no copy neither."""
    template_id = int(msg.source_template_id)
    revision = int(msg.source_template_revision)
    if bool(template_id) != bool(revision):
        raise PolyesterResponseContractError(
            msg.DESCRIPTOR.name,
            f"policy {id_text(msg, 'id')} names a template lineage without "
            + ("its revision" if template_id else "its template"),
        )
    return {
        "source_template_id": id_text(msg, "source_template_id"),
        "source_template_revision": revision,
    }


def subaccount_policy_from_proto(
    msg: policies_pb2.SubaccountPolicyView,
    catalogs: CatalogManager | None = None,
    operation: str = "SubaccountPolicyView",
) -> SubaccountPolicy:
    """A sub-account policy, read, listed or published; one without its
    ``id`` is refused, naming ``operation``."""
    return SubaccountPolicy(
        id=required_id_text(operation, msg, "id"),
        name=msg.name,
        description=msg.description,
        spot_markets=[_spot_market_from_proto(item, catalogs) for item in msg.spot_markets],
        spot_market_scope=proto_enum_name(policies_pb2.MarketScope.Value, msg.spot_market_scope),
        actions=_policy_actions_from_proto(list(msg.actions)),
        is_template=bool(msg.is_template),
        **_lineage(msg),
        max_order_notional=int(msg.max_order_notional),
        max_open_orders=int(msg.max_open_orders),
        trading_halted=bool(msg.trading_halted),
        locked=bool(msg.locked),
        review_at=optional_timestamp(msg, "review_at"),
        expires_at=optional_timestamp(msg, "expires_at"),
        created_at=optional_timestamp(msg, "created_at"),
        updated_at=optional_timestamp(msg, "updated_at"),
        revision=int(msg.revision),
    )


def api_policy_from_proto(
    msg: policies_pb2.ApiPolicyView,
    catalogs: CatalogManager | None = None,
    operation: str = "ApiPolicyView",
) -> ApiPolicy:
    """An API policy, read, listed or published; one without its ``id`` is
    refused, naming ``operation``."""
    return ApiPolicy(
        id=required_id_text(operation, msg, "id"),
        name=msg.name,
        description=msg.description,
        spot_markets=[_spot_market_from_proto(item, catalogs) for item in msg.spot_markets],
        actions=_policy_actions_from_proto(list(msg.actions)),
        spot_market_scope=proto_enum_name(policies_pb2.MarketScope.Value, msg.spot_market_scope),
        is_template=bool(msg.is_template),
        **_lineage(msg),
        created_at=optional_timestamp(msg, "created_at"),
        updated_at=optional_timestamp(msg, "updated_at"),
        revision=int(msg.revision),
    )
