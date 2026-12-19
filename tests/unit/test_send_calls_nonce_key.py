"""send_calls gives every UserOperation from one account its own nonce.

An in-memory EntryPoint answers ``getNonce(sender, key)`` with the next
sequence of that key, and a bundler stores every operation it is sent. The
clock is frozen, so every send happens in the same millisecond. A barrier in
``getNonce`` holds each read until all eight sends have read their nonce, as
parallel sends that race each other do. No chain is contacted; the owner key
is a throwaway test value.
"""

from __future__ import annotations

import threading
from collections.abc import Iterator
from concurrent.futures import ThreadPoolExecutor
from typing import Any

import pytest

from polyester.chain import POLYESTER_DEVNET_ENVIRONMENT, ChainCall, PolyesterSmartAccount
from polyester.chain import userop as userop_module
from polyester.errors import PolyesterValidationError
from tests.unit.test_send_calls_outcome_unknown import _mock_user_operation_hash

_OWNER_KEY = "0x" + "4f" * 32  # throwaway test key
_CALL = ChainCall(
    to="0x1111111111111111111111111111111111111111",
    data=bytes.fromhex("deadbeef"),
    value=0,
)
_NOW_S = 1_800_000_000.123
_NOW_MS = 1_800_000_000_123
_PARALLEL = 8
_SEQUENCE_MASK = (1 << 64) - 1


class _Chain:
    """Chain RPC, paymaster and bundler in one, keyed like EntryPoint v0.7."""

    def __init__(self, *, barrier_parties: int = 1) -> None:
        environment = POLYESTER_DEVNET_ENVIRONMENT
        self.entry_point = environment.account_abstraction.entry_point.address
        self.chain_id = environment.chain_id
        self._lock = threading.Lock()
        self._barrier = threading.Barrier(barrier_parties, timeout=10)
        # Next sequence of each nonce key, as EntryPoint.getNonce answers it.
        self.sequences: dict[int, int] = {}
        # Nonce keys read, in order.
        self.keys_read: list[int] = []
        # (key, sequence) of each operation sent, in arrival order.
        self.sent: list[tuple[int, int]] = []

    def request(self, method: str, params: Any = None) -> Any:
        if method == "eth_getCode":
            return "0x6080"  # deployed
        if method == "eth_call":
            data = bytes.fromhex(params[0]["data"][2:])
            assert data[:4] == bytes.fromhex("35567e1a")
            key = int.from_bytes(data[36:68], "big")
            with self._lock:
                self.keys_read.append(key)
                sequence = self.sequences.get(key, 0)
            self._barrier.wait()
            return hex((key << 64) | sequence)
        if method == "pimlico_getUserOperationGasPrice":
            return {"fast": {"maxFeePerGas": "0x3b9aca00", "maxPriorityFeePerGas": "0x3b9aca00"}}
        if method == "pm_sponsorUserOperation":
            return {
                "callGasLimit": "0x10000",
                "verificationGasLimit": "0x10000",
                "preVerificationGas": "0x10000",
                "paymasterVerificationGasLimit": "0x10000",
                "paymasterPostOpGasLimit": "0x1",
                "paymaster": "0x2222222222222222222222222222222222222222",
                "paymasterData": "0x",
            }
        if method == "eth_sendUserOperation":
            op, entry_point = params
            nonce = int(op["nonce"], 16)
            key, sequence = nonce >> 64, nonce & _SEQUENCE_MASK
            with self._lock:
                self.sent.append((key, sequence))
                if self.sequences.get(key, 0) == sequence:
                    self.sequences[key] = sequence + 1
            # The bundler names every operation it receives, whether or not
            # the EntryPoint will run it.
            return _mock_user_operation_hash(op, entry_point, self.chain_id)
        raise AssertionError(f"unexpected JSON-RPC method {method}")


def _account(chain: _Chain) -> PolyesterSmartAccount:
    account = PolyesterSmartAccount(owner_private_key=_OWNER_KEY)
    account._rpc = chain  # type: ignore[assignment]
    account._bundler = chain  # type: ignore[assignment]
    account._paymaster = chain  # type: ignore[assignment]
    return account


@pytest.fixture(autouse=True)
def _frozen_clock(monkeypatch: pytest.MonkeyPatch) -> Iterator[None]:
    monkeypatch.setattr(userop_module.time, "time", lambda: _NOW_S)
    yield


def test_parallel_sends_from_one_account_get_distinct_nonces() -> None:
    chain = _Chain(barrier_parties=_PARALLEL)
    account = _account(chain)

    with ThreadPoolExecutor(max_workers=_PARALLEL) as pool:
        hashes = list(pool.map(lambda _: account.send_calls([_CALL], wait=False), range(_PARALLEL)))

    assert len(set(hashes)) == _PARALLEL
    assert len(chain.sent) == _PARALLEL
    # Distinct (key, sequence) pairs: the EntryPoint runs every one of them.
    assert len(set(chain.sent)) == _PARALLEL, chain.sent
    assert all(sequence == 0 for _, sequence in chain.sent)


def test_two_keys_in_the_same_millisecond_differ() -> None:
    chain = _Chain()
    account = _account(chain)

    account.send_calls([_CALL], wait=False)
    account.send_calls([_CALL], wait=False)

    assert chain.keys_read == [_NOW_MS, _NOW_MS + 1]
    assert chain.sent == [(_NOW_MS, 0), (_NOW_MS + 1, 0)]


def test_get_nonce_without_a_key_takes_the_next_key() -> None:
    chain = _Chain()
    account = _account(chain)

    first = account.get_nonce()
    second = account.get_nonce()

    assert (first >> 64, second >> 64) == (_NOW_MS, _NOW_MS + 1)


def test_nonce_key_is_used_as_given() -> None:
    chain = _Chain()
    account = _account(chain)
    key = (1 << 192) - 1

    account.send_calls([_CALL], wait=False, nonce_key=key)
    account.send_calls([_CALL], wait=False, nonce_key=key)
    account.send_calls([_CALL], wait=False)

    assert chain.keys_read == [key, key, _NOW_MS]
    # The second send with the same key takes that key's next sequence.
    assert chain.sent == [(key, 0), (key, 1), (_NOW_MS, 0)]


@pytest.mark.parametrize("key", [1 << 192, -1, 1.0, True, "0x10"])
def test_nonce_key_outside_uint192_is_refused_before_anything_is_sent(key: Any) -> None:
    chain = _Chain()
    account = _account(chain)

    with pytest.raises(PolyesterValidationError, match="nonce key"):
        account.send_calls([_CALL], wait=False, nonce_key=key)

    assert chain.keys_read == []
    assert chain.sent == []
