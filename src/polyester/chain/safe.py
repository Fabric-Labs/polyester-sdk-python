"""CREATE2 Polyester Safe address prediction (permissionless / TS parity)."""

from __future__ import annotations

from dataclasses import dataclass

from eth_abi import encode
from eth_hash.auto import keccak
from eth_utils import to_canonical_address, to_checksum_address

from polyester.chain.environment import (
    POLYESTER_DEVNET_ENVIRONMENT,
    PolyesterChainEnvironment,
    SafeDeploymentConfig,
)
from polyester.codecs.scalars import exact_integer
from polyester.errors import PolyesterValidationError

# SafeProxy creation bytecode from @safe-global/safe-contracts v1.4.1
# (must match SafeProxyFactory.proxyCreationCode on Polyester).
SAFE_PROXY_CREATION_CODE = bytes.fromhex(
    "608060405234801561001057600080fd5b506040516101e63803806101e68339818101604052602081101561003357600080fd5b"
    "8101908080519060200190929190505050600073ffffffffffffffffffffffffffffffffffffffff168173ffffffffffffffff"
    "ffffffffffffffffffffffff1614156100ca576040517f08c379a0000000000000000000000000000000000000000000000000"
    "0000000081526004018080602001828103825260228152602001806101c46022913960400191505060405180910390fd5b8060"
    "00806101000a81548173ffffffffffffffffffffffffffffffffffffffff021916908373ffffffffffffffffffffffffffffff"
    "ffffffffff1602179055505060ab806101196000396000f3fe608060405273ffffffffffffffffffffffffffffffffffffffff"
    "600054167fa619486e000000000000000000000000000000000000000000000000000000006000351415605057806000526020"
    "6000f35b3660008037600080366000845af43d6000803e60008114156070573d6000fd5b3d6000f3fea2646970667358221220"
    "03d1488ee65e08fa41e58e888a9865554c535f2c77126a82cb4c0f917f31441364736f6c63430007060033496e76616c696420"
    "73696e676c65746f6e20616464726573732070726f7669646564"
)

_SETUP_SELECTOR = bytes.fromhex("b63e800d")
_ENABLE_MODULES_SELECTOR = bytes.fromhex("8d0dc49f")
_MULTISEND_SELECTOR = bytes.fromhex("8d80ff0a")
_CREATE_PROXY_SELECTOR = bytes.fromhex("1688f0b9")


@dataclass(frozen=True, slots=True)
class PredictedSafe:
    address: str
    initializer: bytes
    factory_calldata: bytes


def _addr(value: str) -> bytes:
    return to_canonical_address(value)


def _encode_internal_tx(*, to: str, data: bytes, value: int = 0, operation: int = 0) -> bytes:
    return (
        bytes([operation])
        + _addr(to)
        + int(value).to_bytes(32, "big")
        + len(data).to_bytes(32, "big")
        + data
    )


def _encode_multi_send(txs: list[bytes]) -> bytes:
    packed = b"".join(txs)
    return _MULTISEND_SELECTOR + encode(["bytes"], [packed])


def _get_initializer(
    *,
    owners: list[str],
    threshold: int,
    safe: SafeDeploymentConfig,
) -> bytes:
    enable_modules = _ENABLE_MODULES_SELECTOR + encode(
        ["address[]"],
        [[_addr(safe.safe_4337_module_address)]],
    )
    multi_calls = [
        _encode_internal_tx(
            to=safe.safe_module_setup_address,
            data=enable_modules,
            operation=1,
        )
    ]
    multi_send_calldata = _encode_multi_send(multi_calls)
    return _SETUP_SELECTOR + encode(
        [
            "address[]",
            "uint256",
            "address",
            "bytes",
            "address",
            "address",
            "uint256",
            "address",
        ],
        [
            [_addr(o) for o in owners],
            threshold,
            _addr(safe.multi_send_address),
            multi_send_calldata,
            _addr(safe.safe_4337_module_address),
            bytes(20),
            0,
            bytes(20),
        ],
    )


def _create2_address(*, factory: str, salt: bytes, init_code_hash: bytes) -> str:
    # keccak256(0xff ++ factory ++ salt ++ keccak256(deploymentCode))[12:]
    raw = keccak(b"\xff" + _addr(factory) + salt + init_code_hash)
    return to_checksum_address(raw[-20:])


_ZERO_ADDRESS = "0x" + "0" * 40


def _safe_owner(value: str, field: str) -> str:
    """Checksummed Safe owner, or ``PolyesterValidationError`` naming ``field``.

    An owner is a 20-byte hex address, with or without ``0x``, and not the zero
    address: the Safe contract refuses it as an owner, so a Safe predicted for it
    could never be deployed or controlled.
    """
    try:
        owner = to_checksum_address(value)
    except (TypeError, ValueError) as exc:
        raise PolyesterValidationError(f"{field} must be a 20-byte hex address") from exc
    if owner == _ZERO_ADDRESS:
        raise PolyesterValidationError(
            f"{field} must not be the zero address: a Safe owner must be an address "
            "someone controls"
        )
    return owner


def predict_safe_address_with_data(
    *,
    owners: list[str],
    salt_nonce: int = 0,
    threshold: int | None = None,
    safe: SafeDeploymentConfig | None = None,
    environment: PolyesterChainEnvironment | None = None,
) -> PredictedSafe:
    """Deterministic CREATE2 Safe address + factory deploy data (zero RPC).

    Each owner must be a 20-byte hex address, with or without ``0x``, not the
    zero address and not repeated (two spellings of one address are one owner);
    any other owner raises ``PolyesterValidationError`` naming it, such as
    ``owners[1]``. The Safe contract refuses a repeated owner at setup, so a Safe
    predicted for one could never be deployed.
    """
    if not owners:
        raise ValueError("owners must be non-empty")
    # The salt picks the Safe's address: it is used exactly as given.
    salt_nonce = exact_integer(salt_nonce, "salt_nonce", min_value=0, max_value=2**256 - 1)
    env = environment or POLYESTER_DEVNET_ENVIRONMENT
    cfg = safe or env.account_abstraction.safe
    owners_cs: list[str] = []
    seen: set[bytes] = set()
    for i, o in enumerate(owners):
        owner = _safe_owner(o, f"owners[{i}]")
        if _addr(owner) in seen:
            raise PolyesterValidationError(
                f"owners[{i}] must not repeat an earlier owner: the Safe contract "
                "refuses a repeated owner"
            )
        seen.add(_addr(owner))
        owners_cs.append(owner)
    thresh = threshold if threshold is not None else len(owners_cs)
    initializer = _get_initializer(owners=owners_cs, threshold=thresh, safe=cfg)
    factory_calldata = _CREATE_PROXY_SELECTOR + encode(
        ["address", "bytes", "uint256"],
        [_addr(cfg.safe_singleton_address), initializer, salt_nonce],
    )
    deployment_code = SAFE_PROXY_CREATION_CODE + int.from_bytes(
        _addr(cfg.safe_singleton_address), "big"
    ).to_bytes(32, "big")
    salt = keccak(keccak(initializer) + salt_nonce.to_bytes(32, "big"))
    address = _create2_address(
        factory=cfg.safe_proxy_factory_address,
        salt=salt,
        init_code_hash=keccak(deployment_code),
    )
    return PredictedSafe(
        address=address,
        initializer=initializer,
        factory_calldata=factory_calldata,
    )


def predict_safe_address(
    *,
    owner_address: str,
    salt_nonce: int = 0,
    environment: PolyesterChainEnvironment | None = None,
) -> str:
    """Predict the Polyester Safe for a single owner (main account = salt 0).

    ``owner_address`` must be a 20-byte hex address, with or without ``0x``, and
    not the zero address; any other value raises ``PolyesterValidationError``
    naming ``owner_address``.
    """
    _safe_owner(owner_address, "owner_address")
    return predict_safe_address_with_data(
        owners=[owner_address],
        salt_nonce=salt_nonce,
        environment=environment,
    ).address


def predict_polyester_smart_account_address(
    *,
    owner_address: str,
    salt_nonce: int = 0,
    environment: PolyesterChainEnvironment | None = None,
) -> str:
    """Alias matching the TypeScript ``predictPolyesterSmartAccountAddress`` name."""
    return predict_safe_address(
        owner_address=owner_address,
        salt_nonce=salt_nonce,
        environment=environment,
    )
