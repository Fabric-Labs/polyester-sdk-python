"""send_calls keeps the UserOperation hash once the send may have been accepted.

A local mock plays the chain RPC, the bundler and the paymaster on 127.0.0.1
and stores every UserOperation it accepts. It computes each operation's hash
itself, from the JSON the SDK sent, so the hash the SDK reports is checked
against what the bundler holds. No chain is contacted; the owner key is a
throwaway test value.

An answer is late, or a read stalls, by the mock holding it until the client
hangs up: only the call under test gets a short budget, every other call the
account's generous one, so whether a deadline passes never depends on how
fast the runner is. A held answer the client never hangs up on fails the test
after ``_HANG_UP_WITHIN_S``, a hang guard far below the client's own timeout.
"""

from __future__ import annotations

import json
import queue
import threading
import time
from collections.abc import Iterator
from dataclasses import dataclass, field, replace
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from typing import Any

import pytest
from eth_abi import encode
from eth_hash.auto import keccak

from polyester.chain import (
    POLYESTER_DEVNET_ENVIRONMENT,
    ChainCall,
    EntryPointConfig,
    PolyesterSmartAccount,
    UserOperationReceipt,
)
from polyester.chain import rpc as rpc_module
from polyester.chain.rpc import JsonRpcClient, JsonRpcError
from polyester.chain.userop import (
    _is_jsonrpc_refusal,
    _user_operation_hash,
    pack_paymaster_and_data,
)
from polyester.errors import is_retryable_error, mutation_outcome_unknown

_OWNER_KEY = "0x" + "4f" * 32  # throwaway test key
_WITHDRAW = ChainCall(
    to="0x1111111111111111111111111111111111111111",
    data=bytes.fromhex("deadbeef"),
    value=0,
)


def _b(value: str) -> bytes:
    return bytes.fromhex(value[2:])


def _i(value: str) -> int:
    return int(value, 16)


def _mock_user_operation_hash(op: dict[str, Any], entry_point: str, chain_id: int) -> str:
    """EntryPoint v0.7 getUserOpHash of a JSON UserOperation, as a bundler computes it."""
    init_code = _b(op["factory"]) + _b(op["factoryData"]) if "factory" in op else b""
    paymaster_and_data = b""
    if "paymaster" in op:
        paymaster_and_data = (
            _b(op["paymaster"])
            + _i(op["paymasterVerificationGasLimit"]).to_bytes(16, "big")
            + _i(op["paymasterPostOpGasLimit"]).to_bytes(16, "big")
            + _b(op["paymasterData"])
        )
    packed = encode(
        ["address", "uint256", "bytes32", "bytes32", "bytes32", "uint256", "bytes32", "bytes32"],
        [
            op["sender"],
            _i(op["nonce"]),
            keccak(init_code),
            keccak(_b(op["callData"])),
            _i(op["verificationGasLimit"]).to_bytes(16, "big")
            + _i(op["callGasLimit"]).to_bytes(16, "big"),
            _i(op["preVerificationGas"]),
            _i(op["maxPriorityFeePerGas"]).to_bytes(16, "big")
            + _i(op["maxFeePerGas"]).to_bytes(16, "big"),
            keccak(paymaster_and_data),
        ],
    )
    return (
        "0x"
        + keccak(
            encode(["bytes32", "address", "uint256"], [keccak(packed), entry_point, chain_id])
        ).hex()
    )


_NO_REPLY = object()

# Real seconds the mock waits for the client to hang up on a held answer. The
# client hangs up once its deadline cuts the read; without that, it would wait
# for its 60 s timeout.
_HANG_UP_WITHIN_S = 10.0
# The budget of the one call a test makes late: short, and far longer than
# the mock takes to store what it receives.
_SHORT_S = 2.0


@dataclass
class _Bundler:
    """Mock chain RPC + bundler + paymaster state and failure switches."""

    entry_point: str
    chain_id: int
    # Operations accepted by eth_sendUserOperation, by hash, in arrival order.
    operations: dict[str, dict[str, Any]] = field(default_factory=dict)
    # (A) receipt polls answer HTTP 503 this many times.
    receipt_503s: int = 0
    # (B) the send is stored, then held until the client hangs up, then answered.
    send_held: bool = False
    # (C) the send is stored, then answered with this HTTP status.
    send_status: int | None = None
    # A definite refusal: the send is answered with this JSON-RPC error, not stored.
    send_error: dict[str, Any] | None = None
    # The send is stored, then answered with this JSON-RPC error (HTTP 200).
    stored_send_error: dict[str, Any] | None = None
    # The send is stored, then answered with this result instead of its hash.
    send_reply: Any = _NO_REPLY
    # Receipt reads answer null while False.
    receipt_available: bool = True
    # Receipt reads are held until the client hangs up, then answered.
    receipt_held: bool = False
    # Status reads are held until the client hangs up, never answered.
    status_held: bool = False
    # Receipt reads send their headers, then are held until the client hangs
    # up, with no body.
    receipt_headers_then_stall: bool = False
    # ...and without the blank line that ends the headers, when True.
    receipt_headers_unterminated: bool = False
    # Set when the client has read a receipt answer's headers.
    headers_read: threading.Event = field(default_factory=threading.Event)
    # For each complete set of stalled headers, whether the client read them
    # before the mock held the rest.
    headers_first: list[bool] = field(default_factory=list)
    # For each held answer, whether the client hung up on it, once the mock
    # knows: read it with _hung_up_on.
    hang_ups: queue.Queue[bool] = field(default_factory=queue.Queue)
    # Receipt reads answer these JSON-RPC errors (HTTP 200), one per read.
    receipt_errors: list[dict[str, Any]] = field(default_factory=list)
    lock: threading.Lock = field(default_factory=threading.Lock)

    def handle(self, method: str, params: list[Any]) -> tuple[int, Any, bool]:
        """Return (HTTP status, JSON-RPC result or error, whether the answer is held)."""
        if method == "eth_getCode":
            return 200, {"result": "0x"}, False
        if method == "eth_call":
            # getNonce(sender, key): sequence 0 under the requested key.
            key = int.from_bytes(_b(params[0]["data"])[36:68], "big")
            return 200, {"result": "0x" + (key << 64).to_bytes(32, "big").hex()}, False
        if method == "pimlico_getUserOperationGasPrice":
            tier = {"maxFeePerGas": "0x3b9aca00", "maxPriorityFeePerGas": "0x3b9aca00"}
            return 200, {"result": {"slow": tier, "standard": tier, "fast": tier}}, False
        if method == "pm_sponsorUserOperation":
            return (
                200,
                {
                    "result": {
                        "callGasLimit": "0x186a0",
                        "verificationGasLimit": "0x30d40",
                        "preVerificationGas": "0xc350",
                        "paymasterVerificationGasLimit": "0xea60",
                        "paymasterPostOpGasLimit": "0x1",
                        "paymaster": "0x3333333333333333333333333333333333333333",
                        "paymasterData": "0x1234",
                    }
                },
                0.0,
            )
        if method == "eth_sendUserOperation":
            if self.send_error is not None:
                return 200, {"error": self.send_error}, False
            op, entry_point = params
            user_op_hash = _mock_user_operation_hash(op, entry_point, self.chain_id)
            with self.lock:
                self.operations[user_op_hash] = op
            if self.send_status is not None:
                return self.send_status, None, False
            if self.stored_send_error is not None:
                return 200, {"error": self.stored_send_error}, False
            if self.send_reply is not _NO_REPLY:
                return 200, {"result": self.send_reply}, False
            return 200, {"result": user_op_hash}, self.send_held
        if method == "eth_getUserOperationReceipt":
            with self.lock:
                if self.receipt_503s > 0:
                    self.receipt_503s -= 1
                    return 503, None, False
                if self.receipt_errors:
                    return 200, {"error": self.receipt_errors.pop(0)}, False
                known = self.receipt_available and params[0] in self.operations
            if not known:
                return 200, {"result": None}, self.receipt_held
            receipt = {
                "userOpHash": params[0],
                "success": True,
                "receipt": {"transactionHash": "0x" + "ab" * 32, "status": "0x1"},
            }
            return 200, {"result": receipt}, self.receipt_held
        if method == "pimlico_getUserOperationStatus":
            status = {"status": "not_found", "transactionHash": None}
            return 200, {"result": status}, False
        return 200, {"error": {"code": -32601, "message": f"method {method} not found"}}, False


def _hung_up(handler: BaseHTTPRequestHandler) -> bool:
    """Whether the client hangs up on the answer ``handler`` holds."""
    handler.connection.settimeout(_HANG_UP_WITHIN_S)
    try:
        return handler.rfile.read(1) == b""
    except TimeoutError:
        return False
    except OSError:
        return True


def _hung_up_on(state: _Bundler) -> bool:
    """Whether the client hung up on the next held answer.

    The client returns as soon as it hangs up, before the mock has seen it:
    this waits for the mock's verdict.
    """
    return state.hang_ups.get(timeout=2 * _HANG_UP_WITHIN_S)


@pytest.fixture
def bundler(monkeypatch: pytest.MonkeyPatch) -> Iterator[tuple[_Bundler, str]]:
    environment = POLYESTER_DEVNET_ENVIRONMENT
    state = _Bundler(
        entry_point=environment.account_abstraction.entry_point.address,
        chain_id=environment.chain_id,
    )
    check_status = rpc_module._check_status

    def headers_read(response: Any, url: str) -> None:
        state.headers_read.set()
        check_status(response, url)

    # The SDK checks an answer's status once the client has read its headers.
    monkeypatch.setattr(rpc_module, "_check_status", headers_read)

    class Handler(BaseHTTPRequestHandler):
        def do_POST(self) -> None:  # noqa: N802
            body = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
            if body["method"] == "eth_getUserOperationReceipt" and state.receipt_headers_then_stall:
                head = b"HTTP/1.1 200 OK\r\nContent-Type: application/json\r\n"
                head += b"Content-Length: 100\r\n"
                if not state.receipt_headers_unterminated:
                    head += b"\r\n"
                state.headers_read.clear()
                try:
                    self.wfile.write(head)
                    self.wfile.flush()
                except OSError:
                    return
                if not state.receipt_headers_unterminated:
                    state.headers_first.append(state.headers_read.wait(_HANG_UP_WITHIN_S))
                state.hang_ups.put(_hung_up(self))  # the body never comes
                return
            if body["method"] == "pimlico_getUserOperationStatus" and state.status_held:
                state.hang_ups.put(_hung_up(self))
                return
            status, answer, held = state.handle(body["method"], body["params"])
            if held:
                # The answer is late: it comes once the client gave up on it.
                state.hang_ups.put(_hung_up(self))
            payload = b"upstream unavailable"
            if answer is not None:
                payload = json.dumps({"jsonrpc": "2.0", "id": body["id"], **answer}).encode()
            try:
                self.send_response(status)
                self.send_header("Content-Type", "application/json")
                self.send_header("Content-Length", str(len(payload)))
                self.end_headers()
                self.wfile.write(payload)
            except OSError:
                pass  # the client gave up waiting

        def log_message(self, format: str, *args: Any) -> None:
            pass

    server = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
    server.daemon_threads = True
    thread = threading.Thread(
        target=server.serve_forever, kwargs={"poll_interval": 0.05}, daemon=True
    )
    thread.start()
    try:
        yield state, f"http://127.0.0.1:{server.server_address[1]}"
    finally:
        server.shutdown()
        server.server_close()


def _account(url: str, *, timeout: float = 10.0) -> PolyesterSmartAccount:
    # A generous per-request timeout: only the tests that pass one test timeouts.
    environment = POLYESTER_DEVNET_ENVIRONMENT
    environment = replace(
        environment,
        rpc_url=url,
        account_abstraction=replace(
            environment.account_abstraction, bundler_url=url, paymaster_url=url
        ),
    )
    return PolyesterSmartAccount(
        owner_private_key=_OWNER_KEY, environment=environment, timeout=timeout
    )


def _send(account: PolyesterSmartAccount) -> UserOperationReceipt:
    result = account.send_calls([_WITHDRAW], receipt_timeout_s=10.0)
    assert isinstance(result, UserOperationReceipt)
    return result


def _assert_unknown_with_hash(error: BaseException, state: _Bundler) -> str:
    """The error names the one stored operation's hash and reads as outcome unknown."""
    assert len(state.operations) == 1
    (stored_hash,) = state.operations
    assert mutation_outcome_unknown(error)
    assert not is_retryable_error(error)
    assert getattr(error, "user_operation_hash", None) == stored_hash
    assert stored_hash in str(error)
    return stored_hash


def _recover(account: PolyesterSmartAccount, state: _Bundler, user_op_hash: str) -> None:
    """The documented recovery: wait on the hash; never sign a second operation."""
    receipt = account.wait_for_receipt(user_op_hash, timeout_s=3.0, poll_interval_s=0.05)
    assert receipt.user_operation_hash == user_op_hash
    assert receipt.success
    assert list(state.operations) == [user_op_hash]


def test_mode_a_receipt_poll_503_is_retried_and_returns_the_receipt(
    bundler: tuple[_Bundler, str],
) -> None:
    state, url = bundler
    state.receipt_503s = 1
    receipt = _send(_account(url))
    assert list(state.operations) == [receipt.user_operation_hash]
    assert receipt.success
    assert state.receipt_503s == 0


def test_mode_a_receipt_polls_failing_past_the_deadline_keep_the_hash(
    bundler: tuple[_Bundler, str],
) -> None:
    state, url = bundler
    state.receipt_503s = 10**9
    account = _account(url)
    started = time.monotonic()
    with pytest.raises(Exception) as raised:
        account.send_calls([_WITHDRAW], receipt_timeout_s=1.5)
    assert time.monotonic() - started < 10
    user_op_hash = _assert_unknown_with_hash(raised.value, state)
    state.receipt_503s = 0
    _recover(account, state, user_op_hash)


def _short_send(monkeypatch: pytest.MonkeyPatch) -> None:
    """Give the send, and no other call, a budget of ``_SHORT_S``."""
    request = JsonRpcClient.request

    def short(
        self: JsonRpcClient,
        method: str,
        params: list[Any] | None = None,
        *,
        timeout: float | None = None,
    ) -> Any:
        if method == "eth_sendUserOperation":
            timeout = _SHORT_S if timeout is None else min(timeout, _SHORT_S)
        return request(self, method, params, timeout=timeout)

    monkeypatch.setattr(JsonRpcClient, "request", short)


def test_mode_b_send_answer_after_client_timeout_keeps_the_hash(
    bundler: tuple[_Bundler, str], monkeypatch: pytest.MonkeyPatch
) -> None:
    # The send is stored, then answered once the client gave up on it. Only
    # the send has a short budget: the calls before it keep the account's 10 s.
    state, url = bundler
    state.send_held = True
    _short_send(monkeypatch)
    account = _account(url)
    with pytest.raises(Exception) as raised:
        account.send_calls([_WITHDRAW], receipt_timeout_s=3.0)
    # The client's own timeout ended the send, before its answer.
    assert _hung_up_on(state)
    user_op_hash = _assert_unknown_with_hash(raised.value, state)
    state.send_held = False
    _recover(account, state, user_op_hash)


def test_mode_c_send_answered_504_keeps_the_hash(bundler: tuple[_Bundler, str]) -> None:
    state, url = bundler
    state.send_status = 504
    account = _account(url)
    with pytest.raises(Exception) as raised:
        account.send_calls([_WITHDRAW], receipt_timeout_s=3.0)
    user_op_hash = _assert_unknown_with_hash(raised.value, state)
    assert getattr(raised.value, "status_code", None) == 504
    _recover(account, state, user_op_hash)


def test_without_wait_returns_the_hash_the_bundler_holds(bundler: tuple[_Bundler, str]) -> None:
    state, url = bundler
    user_op_hash = _account(url).send_calls([_WITHDRAW], wait=False)
    assert list(state.operations) == [user_op_hash]


@pytest.mark.parametrize(
    "error",
    [
        {"code": -32602, "message": "invalid UserOperation"},
        {"code": -32500, "message": "AA23 reverted"},
        {"code": -32507, "message": "invalid signature"},
        {"code": -32601, "message": "method not found"},
    ],
)
def test_definite_refusal_of_the_send_is_not_outcome_unknown(
    bundler: tuple[_Bundler, str], error: dict[str, Any]
) -> None:
    state, url = bundler
    state.send_error = error
    with pytest.raises(JsonRpcError) as raised:
        _account(url).send_calls([_WITHDRAW], receipt_timeout_s=3.0)
    assert raised.value.code == error["code"]
    assert not mutation_outcome_unknown(raised.value)
    assert getattr(raised.value, "user_operation_hash", None) is None
    assert state.operations == {}


def test_internal_error_answer_to_the_send_keeps_the_hash(bundler: tuple[_Bundler, str]) -> None:
    state, url = bundler
    state.send_error = {"code": -32603, "message": "internal error"}
    with pytest.raises(Exception) as raised:
        _account(url).send_calls([_WITHDRAW], receipt_timeout_s=3.0)
    assert mutation_outcome_unknown(raised.value)
    assert isinstance(raised.value.__cause__, JsonRpcError)
    assert getattr(raised.value, "user_operation_hash", "").startswith("0x")


@pytest.mark.parametrize("code", [504, 1, -32000, -32099, -32506, -32603])
def test_unrecognized_error_code_after_storing_keeps_the_hash(
    bundler: tuple[_Bundler, str], code: int
) -> None:
    # An HTTP 200 JSON-RPC error whose code is not a defined refusal proves
    # nothing: here the bundler stored the operation before answering it.
    state, url = bundler
    state.stored_send_error = {"code": code, "message": "gateway timeout"}
    account = _account(url)
    with pytest.raises(Exception) as raised:
        account.send_calls([_WITHDRAW], receipt_timeout_s=3.0)
    user_op_hash = _assert_unknown_with_hash(raised.value, state)
    assert isinstance(raised.value.__cause__, JsonRpcError)
    assert raised.value.__cause__.code == code
    _recover(account, state, user_op_hash)


@pytest.mark.parametrize(
    "error",
    [
        {"code": -32602},
        {"code": -32602, "message": None},
        {"code": -32500, "message": 7},
        {"code": "-32602", "message": "invalid UserOperation"},
        {"code": -32602.0, "message": "invalid UserOperation"},
        {"code": True, "message": "invalid UserOperation"},
    ],
)
def test_malformed_error_object_with_a_refusal_code_keeps_the_hash(
    bundler: tuple[_Bundler, str], error: dict[str, Any]
) -> None:
    # A refusal code proves a refusal only in a well-formed error object: an
    # integer code and a string message. Here the bundler stored the operation.
    state, url = bundler
    state.stored_send_error = error
    account = _account(url)
    with pytest.raises(Exception) as raised:
        account.send_calls([_WITHDRAW], receipt_timeout_s=3.0)
    user_op_hash = _assert_unknown_with_hash(raised.value, state)
    assert isinstance(raised.value.__cause__, JsonRpcError)
    assert raised.value.__cause__.code is None
    _recover(account, state, user_op_hash)


def test_an_erc_7769_code_on_a_receipt_read_is_retried(bundler: tuple[_Bundler, str]) -> None:
    # The ERC-7769 codes are eth_sendUserOperation's: answered to a receipt
    # read they prove nothing, so the read is retried and the receipt returned.
    state, url = bundler
    state.receipt_errors = [{"code": -32500, "message": "rejected"}]
    receipt = _send(_account(url))
    assert list(state.operations) == [receipt.user_operation_hash]
    assert state.receipt_errors == []


def test_a_request_refusal_of_a_receipt_read_keeps_the_hash(
    bundler: tuple[_Bundler, str],
) -> None:
    # A JSON-RPC request error refuses the read itself, for any method: the wait
    # ends, and send_calls still names the operation it sent.
    state, url = bundler
    state.receipt_errors = [{"code": -32602, "message": "invalid params"}]
    account = _account(url)
    with pytest.raises(Exception) as raised:
        account.send_calls([_WITHDRAW], receipt_timeout_s=3.0)
    user_op_hash = _assert_unknown_with_hash(raised.value, state)
    assert isinstance(raised.value.__cause__, JsonRpcError)
    assert raised.value.__cause__.code == -32602
    _recover(account, state, user_op_hash)


def test_erc_7769_refusal_codes_prove_a_refusal_of_the_send_only() -> None:
    for code in (-32500, -32501, -32505, -32507, -32508):
        answer = JsonRpcError("rejected", code=code)
        assert _is_jsonrpc_refusal(answer, "eth_sendUserOperation")
        assert not _is_jsonrpc_refusal(answer, "eth_sendRawTransaction")
        assert not _is_jsonrpc_refusal(answer, "eth_getUserOperationReceipt")
    for code in (-32700, -32600, -32601, -32602):
        answer = JsonRpcError("refused", code=code)
        assert _is_jsonrpc_refusal(answer, "eth_sendUserOperation")
        assert _is_jsonrpc_refusal(answer, "eth_sendRawTransaction")
    for code in (504, -32506, -32603, -32000):
        assert not _is_jsonrpc_refusal(JsonRpcError("x", code=code), "eth_sendUserOperation")


@pytest.mark.parametrize("wait", [True, False])
@pytest.mark.parametrize("reply", ["0x" + "cd" * 32, "", 7, None])
def test_send_answer_naming_another_hash_keeps_the_computed_hash(
    bundler: tuple[_Bundler, str], wait: bool, reply: Any
) -> None:
    state, url = bundler
    state.send_reply = reply  # None is a JSON null result
    account = _account(url)
    with pytest.raises(Exception) as raised:
        account.send_calls([_WITHDRAW], wait=wait, receipt_timeout_s=3.0)
    user_op_hash = _assert_unknown_with_hash(raised.value, state)
    assert user_op_hash != reply
    _recover(account, state, user_op_hash)


def test_a_receipt_answered_after_the_deadline_is_not_returned(
    bundler: tuple[_Bundler, str],
) -> None:
    # The receipt is answered once the client gave up on it: the wait's
    # deadline, far short of the 50 s client timeout, ends the read without it.
    state, url = bundler
    state.receipt_held = True
    account = _account(url, timeout=50.0)
    with pytest.raises(Exception) as raised:
        account.send_calls([_WITHDRAW], receipt_timeout_s=_SHORT_S)
    assert _hung_up_on(state)
    user_op_hash = _assert_unknown_with_hash(raised.value, state)
    assert isinstance(raised.value.__cause__, TimeoutError)
    state.receipt_held = False
    _recover(account, state, user_op_hash)


@pytest.mark.parametrize("unterminated", [False, True], ids=["complete", "partial"])
def test_a_receipt_answer_stalled_after_its_headers_ends_with_the_wait(
    bundler: tuple[_Bundler, str], unterminated: bool
) -> None:
    # The receipt read's headers arrive, complete or without the blank line
    # that ends them, and nothing more comes: the read still ends at the
    # wait's deadline, not at the 60 s client timeout.
    state, url = bundler
    state.receipt_headers_then_stall = True
    state.receipt_headers_unterminated = unterminated
    account = _account(url, timeout=60.0)
    with pytest.raises(Exception) as raised:
        account.send_calls([_WITHDRAW], receipt_timeout_s=_SHORT_S)
    assert _hung_up_on(state)
    user_op_hash = _assert_unknown_with_hash(raised.value, state)

    with pytest.raises(TimeoutError):
        account.wait_for_receipt(user_op_hash, timeout_s=_SHORT_S, poll_interval_s=0.05)
    assert _hung_up_on(state)
    assert state.headers_first == ([] if unterminated else [True, True])

    state.receipt_headers_then_stall = False
    _recover(account, state, user_op_hash)


def test_a_stalled_status_read_ends_with_the_wait(bundler: tuple[_Bundler, str]) -> None:
    # The status read is never answered: it ends at the wait's deadline, not
    # at the 60 s client timeout.
    state, url = bundler
    user_op_hash = _account(url).send_calls([_WITHDRAW], wait=False)
    state.receipt_available = False
    state.status_held = True
    account = _account(url, timeout=60.0)
    with pytest.raises(TimeoutError):
        account.wait_for_receipt(user_op_hash, timeout_s=_SHORT_S, poll_interval_s=0.05)
    assert _hung_up_on(state)
    state.status_held = False
    state.receipt_available = True
    _recover(account, state, user_op_hash)


@pytest.mark.parametrize(
    ("with_factory_and_paymaster", "expected"),
    [
        (True, "0xec0c13a94cb1a6c84a85cf970fe0ce14164dbb8c24db022e46315ed4631aa9cd"),
        (False, "0x3a04aade54da78403e340bc7112c76296af9658ec85525ceb7ad9f18021e6c85"),
    ],
)
def test_user_operation_hash_matches_entry_point_v07(
    with_factory_and_paymaster: bool, expected: str
) -> None:
    # Reference values: viem getUserOperationHash, entryPointVersion "0.7".
    environment = replace(
        POLYESTER_DEVNET_ENVIRONMENT,
        chain_id=31337,
        account_abstraction=replace(
            POLYESTER_DEVNET_ENVIRONMENT.account_abstraction,
            entry_point=EntryPointConfig(
                address="0x0000000071727De22E5E9d8BAf0edAc6f37da032", version="0.7"
            ),
        ),
    )
    init_code = b""
    paymaster_and_data = b""
    if with_factory_and_paymaster:
        init_code = bytes.fromhex("22" * 20 + "deadbeef")
        paymaster_and_data = pack_paymaster_and_data(
            paymaster="0x" + "33" * 20,
            paymaster_verification_gas_limit=60_000,
            paymaster_post_op_gas_limit=100_000,
            paymaster_data=bytes.fromhex("1234"),
        )
    assert (
        _user_operation_hash(
            environment=environment,
            sender="0x" + "11" * 20,
            nonce=(123456789 << 64) | 7,
            init_code=init_code,
            call_data=bytes.fromhex("abcdef01"),
            call_gas_limit=100_000,
            verification_gas_limit=200_000,
            pre_verification_gas=50_000,
            max_fee_per_gas=3_000_000_000,
            max_priority_fee_per_gas=1_000_000_000,
            paymaster_and_data=paymaster_and_data,
        )
        == expected
    )
