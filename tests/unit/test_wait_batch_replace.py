"""Batch replace items refused after admission, and ``wait_batch_replace``."""

from __future__ import annotations

import asyncio
import threading
import time
from typing import Any

import pytest
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey
from pytest_httpserver import HTTPServer
from werkzeug import Request, Response

from polyester import PolyesterAuthError, PolyesterBatchReplaceTimeoutError, format_public_id
from polyester.auth import ApiKeyCredentials
from polyester.codecs.decode.orders import batch_replace_status_from_proto
from polyester.codecs.proto_helpers import order_error_code_from_name
from polyester.errors import (
    PolyesterError,
    PolyesterRateLimitError,
    PolyesterResponseContractError,
)
from polyester.gen.orders.v1 import orders_pb2, orders_read_pb2
from polyester.services import orders as orders_module
from polyester.services.orders import AsyncOrdersService
from polyester.transport import TransportConfig, TransportFactory

STATUS_PATH = "/orders.v1.OrdersReadService/GetBatchReplaceStatus"
BATCH_ID = 1234567890123456789
# Bounds only a broken wait, which would otherwise hang: a passing test never
# comes near it, however loaded the runner.
HANG = 10.0


def _status(
    *items: orders_read_pb2.BatchReplaceStatusItem,
    accepted: int,
    rejected: int = 0,
    accepted_ts_ns: int | None = None,
) -> orders_read_pb2.GetBatchReplaceStatusResponse:
    return orders_read_pb2.GetBatchReplaceStatusResponse(
        batch_request_id=BATCH_ID,
        admission_status=orders_pb2.BATCH_REPLACE_ADMISSION_STATUS_ADMITTED,
        items=list(items),
        accepted_count=accepted,
        rejected_count=rejected,
        accepted_ts_ns=time.time_ns() if accepted_ts_ns is None else accepted_ts_ns,
    )


def _admitted(index: int = 0) -> orders_read_pb2.BatchReplaceStatusItem:
    return orders_read_pb2.BatchReplaceStatusItem(
        item_index=index,
        phase=orders_read_pb2.BATCH_REPLACE_PHASE_ADMITTED,
        old_order_id=1234567890123450001,
    )


def _refused(
    index: int = 0, code: str = "POST_ONLY_CROSS"
) -> orders_read_pb2.BatchReplaceStatusItem:
    return orders_read_pb2.BatchReplaceStatusItem(
        item_index=index,
        phase=orders_read_pb2.BATCH_REPLACE_PHASE_REJECTED,
        old_order_id=1234567890123450001,
        code=code,
        updated_ts_ns=1793594333241957468,
    )


def _working(index: int = 0) -> orders_read_pb2.BatchReplaceStatusItem:
    return orders_read_pb2.BatchReplaceStatusItem(
        item_index=index,
        phase=orders_read_pb2.BATCH_REPLACE_PHASE_WORKING,
        old_order_id=1234567890123450002,
        replacement_order_id=1234567890123450003,
        order_status=orders_read_pb2.WORKING,
        action_taken=orders_pb2.REPLACED,
    )


def test_item_refused_after_admission_decodes_while_counted_as_accepted() -> None:
    # Admission counted the item as accepted; applying it refused it.
    status = batch_replace_status_from_proto(_status(_refused(), accepted=1))

    item = status.items[0]
    assert item.phase == "rejected"
    # One field, named as a single modify raises it.
    assert item.code == "ERROR_CODE_POST_ONLY_CROSS"
    assert not hasattr(item, "error_code")
    assert item.old_order_id == format_public_id("order", 1234567890123450001)
    assert item.replacement_order_id == ""
    assert (status.accepted_count, status.rejected_count) == (1, 0)


def test_rejected_item_never_exposes_a_replacement_order_id() -> None:
    refused = _refused()
    refused.replacement_order_id = 1234567890123450009
    status = batch_replace_status_from_proto(_status(refused, accepted=1))

    assert status.items[0].replacement_order_id == ""


@pytest.mark.parametrize(
    ("items", "accepted", "rejected"),
    [
        # More items rejected at admission than read rejected.
        ((_working(),), 0, 1),
        # Counts that do not cover every item.
        ((_working(0), _refused(1)), 1, 0),
    ],
)
def test_status_counts_that_cannot_describe_admission_are_contract_errors(
    items: tuple[orders_read_pb2.BatchReplaceStatusItem, ...], accepted: int, rejected: int
) -> None:
    with pytest.raises(PolyesterResponseContractError, match="counts do not match"):
        batch_replace_status_from_proto(_status(*items, accepted=accepted, rejected=rejected))


@pytest.mark.parametrize(
    ("code", "want"),
    [
        ("POST_ONLY_CROSS", "ERROR_CODE_POST_ONLY_CROSS"),
        ("PRICE_LEVELS_EXHAUSTED", "ERROR_CODE_PRICE_LEVELS_EXHAUSTED"),
        ("ERROR_CODE_POST_ONLY_CROSS", "ERROR_CODE_POST_ONLY_CROSS"),
        ("SOME_FUTURE_REFUSAL", "SOME_FUTURE_REFUSAL"),
        ("", ""),
    ],
)
def test_item_code_maps_to_the_error_code_a_modify_raises(code: str, want: str) -> None:
    assert order_error_code_from_name(code) == want


class _ReadDeadline:
    """A status read's deadline on the poll clock: a read takes no time on it,
    so the deadline expires only once the clock is moved past it."""

    def __init__(self, clock: PollClock, expiry: float) -> None:
        self._clock = clock
        self._expiry = expiry
        self._timeout = asyncio.timeout(None)

    async def __aenter__(self) -> _ReadDeadline:
        await self._timeout.__aenter__()
        self._clock.open_deadlines.append(self)
        self.fire_if_due()
        return self

    async def __aexit__(self, *exc: Any) -> bool | None:
        self._clock.open_deadlines.remove(self)
        return await self._timeout.__aexit__(*exc)

    def fire_if_due(self) -> None:
        if self._clock.now >= self._expiry:
            self._timeout.reschedule(asyncio.get_running_loop().time())

    def expired(self) -> bool:
        return self._timeout.expired()


class PollClock:
    """The clocks ``wait_batch_replace`` polls by, moved by its own waits.

    ``now`` is the monotonic time in seconds: each poll wait advances it at
    once, reads take no time on it, and ``advance`` moves it from the test.
    The wall clock moves with it from the real time the clock was made."""

    def __init__(self) -> None:
        self.now = 0.0
        self.wall_start = time.time()
        self.waits: list[float] = []
        self.open_deadlines: list[_ReadDeadline] = []

    def wall(self) -> float:
        return self.wall_start + self.now

    def accepted_ago(self, seconds: float) -> int:
        """An ``accepted_ts_ns`` ``seconds`` before now on the wall clock."""
        return int((self.wall() - seconds) * 1e9)

    def advance(self, seconds: float) -> None:
        self.now += seconds
        for deadline in list(self.open_deadlines):
            deadline.fire_if_due()

    async def sleep(self, delay: float) -> None:
        self.waits.append(delay)
        self.advance(delay)
        await asyncio.sleep(0)

    def read_deadline(self, delay: float) -> _ReadDeadline:
        return _ReadDeadline(self, self.now + delay)


@pytest.fixture
def poll_clock(monkeypatch: pytest.MonkeyPatch) -> PollClock:
    """Run ``wait_batch_replace`` on a :class:`PollClock`, so its deadlines
    and waits do not depend on how fast the runner answers."""
    clock = PollClock()
    monkeypatch.setattr(orders_module, "_monotonic", lambda: clock.now)
    monkeypatch.setattr(orders_module, "_wall_clock", clock.wall)
    monkeypatch.setattr(orders_module, "_sleep", clock.sleep)
    monkeypatch.setattr(orders_module, "_read_deadline", clock.read_deadline)
    return clock


def _orders_service(httpserver: HTTPServer) -> tuple[AsyncOrdersService, TransportFactory]:
    private = Ed25519PrivateKey.generate()
    transport = TransportFactory(
        TransportConfig(api_url=httpserver.url_for("").rstrip("/")),
        credentials=ApiKeyCredentials(key_id="ak_test", private_key=private.private_bytes_raw()),
    )
    return AsyncOrdersService(transport, None, None), transport  # type: ignore[arg-type]


def _respond(
    httpserver: HTTPServer, message: orders_read_pb2.GetBatchReplaceStatusResponse
) -> None:
    httpserver.expect_oneshot_request(STATUS_PATH, method="POST").respond_with_data(
        message.SerializeToString(), content_type="application/proto"
    )


def _respond_unavailable(httpserver: HTTPServer) -> None:
    httpserver.expect_oneshot_request(STATUS_PATH, method="POST").respond_with_json(
        {"code": "unavailable", "message": "catching up"}, status=503
    )


@pytest.mark.asyncio
@pytest.mark.parametrize("gateway", [False, True])
async def test_wait_batch_replace_polls_until_no_item_is_admitted(
    httpserver: HTTPServer, gateway: bool, poll_clock: PollClock
) -> None:
    _respond(httpserver, _status(_admitted(0), _admitted(1), accepted=2))
    if gateway:
        httpserver.expect_oneshot_request(STATUS_PATH, method="POST").respond_with_data(
            "<html>Gateway Timeout</html>", status=504, content_type="text/html"
        )
    else:
        _respond_unavailable(httpserver)
    _respond(httpserver, _status(_working(0), _admitted(1), accepted=2))
    _respond(httpserver, _status(_working(0), _refused(1), accepted=2))
    orders, transport = _orders_service(httpserver)
    try:
        status = await orders.wait_batch_replace(
            batch_request_id=format_public_id("batch_request", BATCH_ID)
        )
    finally:
        await transport.aclose()

    assert len(httpserver.log) == 4
    assert {request.data for request, _ in httpserver.log} == {
        orders_read_pb2.GetBatchReplaceStatusRequest(batch_request_id=BATCH_ID).SerializeToString()
    }
    assert [item.phase for item in status.items] == ["working", "rejected"]
    assert status.items[0].replacement_order_id == format_public_id("order", 1234567890123450003)
    assert status.items[1].code == "ERROR_CODE_POST_ONLY_CROSS"
    assert status.items[1].replacement_order_id == ""


@pytest.mark.asyncio
async def test_wait_batch_replace_stops_at_the_status_window(
    httpserver: HTTPServer, poll_clock: PollClock
) -> None:
    # Accepted 89.7 s ago: the 90 s status window ends in 0.3 s.
    accepted_ts_ns = poll_clock.accepted_ago(89.7)
    httpserver.expect_request(STATUS_PATH, method="POST").respond_with_data(
        _status(_admitted(), accepted=1, accepted_ts_ns=accepted_ts_ns).SerializeToString(),
        content_type="application/proto",
    )
    orders, transport = _orders_service(httpserver)
    try:
        with pytest.raises(PolyesterBatchReplaceTimeoutError, match="reconcile") as caught:
            await orders.wait_batch_replace(
                batch_request_id=format_public_id("batch_request", BATCH_ID)
            )
    finally:
        await transport.aclose()

    assert poll_clock.now == pytest.approx(0.3, abs=1e-6)
    assert caught.value.batch_request_id == format_public_id("batch_request", BATCH_ID)
    assert caught.value.last_status is not None
    assert caught.value.last_status.items[0].phase == "admitted"


@pytest.mark.asyncio
async def test_wait_batch_replace_honours_a_shorter_timeout(
    httpserver: HTTPServer, poll_clock: PollClock
) -> None:
    accepted_ts_ns = poll_clock.accepted_ago(0)
    httpserver.expect_request(STATUS_PATH, method="POST").respond_with_data(
        _status(_admitted(), accepted=1, accepted_ts_ns=accepted_ts_ns).SerializeToString(),
        content_type="application/proto",
    )
    orders, transport = _orders_service(httpserver)
    try:
        with pytest.raises(PolyesterBatchReplaceTimeoutError):
            await orders.wait_batch_replace(
                batch_request_id=format_public_id("batch_request", BATCH_ID), timeout=0.3
            )
    finally:
        await transport.aclose()

    assert poll_clock.now == pytest.approx(0.3, abs=1e-6)


def _respond_not_found(httpserver: HTTPServer) -> None:
    httpserver.expect_oneshot_request(STATUS_PATH, method="POST").respond_with_json(
        {"code": "not_found", "message": "batch replace status not found"}, status=404
    )


@pytest.mark.asyncio
async def test_wait_batch_replace_polls_through_not_found_until_the_status_appears(
    httpserver: HTTPServer, poll_clock: PollClock
) -> None:
    # Right after admission the status read answers not_found for a few seconds.
    _respond_not_found(httpserver)
    _respond_not_found(httpserver)
    _respond(httpserver, _status(_working(), accepted=1))
    orders, transport = _orders_service(httpserver)
    try:
        status = await orders.wait_batch_replace(
            batch_request_id=format_public_id("batch_request", BATCH_ID)
        )
    finally:
        await transport.aclose()

    assert len(httpserver.log) == 3
    assert status.items[0].phase == "working"


@pytest.mark.asyncio
async def test_wait_batch_replace_not_found_until_the_end_is_a_timeout(
    httpserver: HTTPServer, poll_clock: PollClock
) -> None:
    httpserver.expect_request(STATUS_PATH, method="POST").respond_with_json(
        {"code": "not_found", "message": "batch replace status not found"}, status=404
    )
    orders, transport = _orders_service(httpserver)
    try:
        with pytest.raises(PolyesterBatchReplaceTimeoutError, match="reconcile") as caught:
            await orders.wait_batch_replace(
                batch_request_id=format_public_id("batch_request", BATCH_ID), timeout=0.3
            )
    finally:
        await transport.aclose()

    assert caught.value.last_status is None
    assert len(httpserver.log) >= 2
    assert poll_clock.now == pytest.approx(0.3, abs=1e-6)


@pytest.mark.asyncio
async def test_wait_batch_replace_raises_other_errors(httpserver: HTTPServer) -> None:
    httpserver.expect_request(STATUS_PATH, method="POST").respond_with_json(
        {"code": "permission_denied", "message": "denied"}, status=403
    )
    orders, transport = _orders_service(httpserver)
    try:
        with pytest.raises(PolyesterAuthError):
            await orders.wait_batch_replace(
                batch_request_id=format_public_id("batch_request", BATCH_ID)
            )
    finally:
        await transport.aclose()

    assert len(httpserver.log) == 1


class _Held:
    """A handler that answers only once the test releases it.

    ``arrived`` is set when the read reaches the server and ``answered`` once
    the handler returned. The server is shared across tests: release it and
    wait for ``answered`` before a test ends, so the late answer is not logged
    in the next test."""

    def __init__(self, message: orders_read_pb2.GetBatchReplaceStatusResponse) -> None:
        self.message = message
        self.arrived = threading.Event()
        self.release = threading.Event()
        self.answered = threading.Event()

    def __call__(self, _request: Request) -> Response:
        try:
            self.arrived.set()
            self.release.wait(HANG)
            return Response(self.message.SerializeToString(), content_type="application/proto")
        finally:
            self.answered.set()

    async def wait_arrived(self) -> None:
        assert await asyncio.to_thread(self.arrived.wait, HANG), "the read never arrived"

    async def finish(self, httpserver: HTTPServer, requests: int) -> None:
        """Release the handler, then wait for the server to log its answer."""
        self.release.set()
        assert await asyncio.to_thread(self.answered.wait, HANG), "held handler never finished"
        async with asyncio.timeout(HANG):
            while len(httpserver.log) < requests:
                await asyncio.sleep(0.01)


@pytest.mark.asyncio
async def test_wait_batch_replace_deadline_bounds_an_in_flight_read(
    httpserver: HTTPServer, poll_clock: PollClock
) -> None:
    _respond(httpserver, _status(_admitted(), accepted=1))
    # The next read answers only after the caller's timeout has passed.
    held = _Held(_status(_working(), accepted=1))
    httpserver.expect_oneshot_request(STATUS_PATH, method="POST").respond_with_handler(held)
    orders, transport = _orders_service(httpserver)
    try:
        task = asyncio.create_task(
            orders.wait_batch_replace(
                batch_request_id=format_public_id("batch_request", BATCH_ID), timeout=0.4
            )
        )
        await held.wait_arrived()
        # One poll wait in, the 0.4 s timeout passes while the read is in flight.
        assert poll_clock.waits == [0.05]
        poll_clock.advance(0.4)
        with pytest.raises(PolyesterBatchReplaceTimeoutError, match="reconcile") as caught:
            await asyncio.wait_for(task, HANG)
        # The wait ended without the answer.
        assert not held.answered.is_set()
    finally:
        await transport.aclose()
        await held.finish(httpserver, requests=2)

    assert len(httpserver.log) == 2
    assert caught.value.last_status is not None
    assert caught.value.last_status.items[0].phase == "admitted"


@pytest.mark.asyncio
@pytest.mark.parametrize(
    ("processing", "timeout"),
    [(0.4, 0.4), (1.2, 0.4), (90.0, None)],
    ids=["at_the_timeout", "past_the_timeout", "at_the_window_end"],
)
async def test_wait_batch_replace_never_returns_a_status_read_after_the_deadline(
    httpserver: HTTPServer,
    poll_clock: PollClock,
    monkeypatch: pytest.MonkeyPatch,
    processing: float,
    timeout: float | None,
) -> None:
    # The answer is settled and arrives in time, but the event loop is busy
    # with it until the deadline has passed, so no timeout can cut it short.
    _respond(httpserver, _status(_working(), accepted=1))
    decode = orders_module.batch_replace_status_from_proto

    def slow_decode(msg: orders_read_pb2.GetBatchReplaceStatusResponse) -> Any:
        poll_clock.now += processing
        return decode(msg)

    monkeypatch.setattr(orders_module, "batch_replace_status_from_proto", slow_decode)
    orders, transport = _orders_service(httpserver)
    try:
        with pytest.raises(PolyesterBatchReplaceTimeoutError, match="reconcile") as caught:
            await orders.wait_batch_replace(
                batch_request_id=format_public_id("batch_request", BATCH_ID), timeout=timeout
            )
    finally:
        await transport.aclose()

    assert len(httpserver.log) == 1
    # The error still carries the late status.
    assert caught.value.last_status is not None
    assert caught.value.last_status.items[0].phase == "working"


@pytest.mark.asyncio
async def test_wait_batch_replace_persistent_unavailable_ends_in_the_timeout_error(
    httpserver: HTTPServer, poll_clock: PollClock
) -> None:
    # Accepted 89.7 s ago, then every read answers unavailable until the window ends.
    accepted_ts_ns = poll_clock.accepted_ago(89.7)
    _respond(httpserver, _status(_admitted(), accepted=1, accepted_ts_ns=accepted_ts_ns))
    httpserver.expect_request(STATUS_PATH, method="POST").respond_with_json(
        {"code": "unavailable", "message": "catching up"}, status=503
    )
    orders, transport = _orders_service(httpserver)
    try:
        with pytest.raises(PolyesterBatchReplaceTimeoutError, match="reconcile") as caught:
            await orders.wait_batch_replace(
                batch_request_id=format_public_id("batch_request", BATCH_ID)
            )
    finally:
        await transport.aclose()

    assert poll_clock.now == pytest.approx(0.3, abs=1e-6)
    assert len(httpserver.log) >= 2
    assert caught.value.last_status is not None
    assert caught.value.last_status.items[0].phase == "admitted"


@pytest.mark.asyncio
async def test_wait_batch_replace_caller_cancellation_still_cancels(
    httpserver: HTTPServer, poll_clock: PollClock
) -> None:
    held = _Held(_status(_working(), accepted=1))
    httpserver.expect_request(STATUS_PATH, method="POST").respond_with_handler(held)
    orders, transport = _orders_service(httpserver)
    try:
        task = asyncio.create_task(
            orders.wait_batch_replace(
                batch_request_id=format_public_id("batch_request", BATCH_ID), timeout=5.0
            )
        )
        await held.wait_arrived()
        task.cancel()
        with pytest.raises(asyncio.CancelledError):
            await asyncio.wait_for(task, HANG)
        # Cancelled during the read, without waiting for its answer.
        assert not held.answered.is_set()
    finally:
        await transport.aclose()
        await held.finish(httpserver, requests=1)

    assert len(httpserver.log) == 1


@pytest.mark.asyncio
@pytest.mark.parametrize(
    ("code", "status", "error"),
    [
        ("unauthenticated", 401, PolyesterAuthError),
        ("resource_exhausted", 429, PolyesterRateLimitError),
    ],
)
async def test_wait_batch_replace_in_a_cancelled_tasks_cleanup_raises_the_servers_error(
    httpserver: HTTPServer, code: str, status: int, error: type[PolyesterError]
) -> None:
    httpserver.expect_request(STATUS_PATH, method="POST").respond_with_json(
        {"code": code, "message": "refused"}, status=status
    )
    orders, transport = _orders_service(httpserver)
    raised: list[BaseException] = []
    started = asyncio.Event()

    async def work() -> None:
        try:
            started.set()
            await asyncio.Event().wait()
        finally:
            try:
                await orders.wait_batch_replace(
                    batch_request_id=format_public_id("batch_request", BATCH_ID)
                )
            except BaseException as exc:
                raised.append(exc)

    task = asyncio.create_task(work())
    try:
        await started.wait()
        task.cancel()
        # The task's own cancellation still ends it once its cleanup is done.
        with pytest.raises(asyncio.CancelledError):
            await asyncio.wait_for(task, HANG)
    finally:
        await transport.aclose()

    assert [type(exc) for exc in raised] == [error]


@pytest.mark.asyncio
async def test_wait_batch_replace_in_cleanup_is_cancelled_by_a_new_cancel(
    httpserver: HTTPServer, poll_clock: PollClock
) -> None:
    held = _Held(_status(_working(), accepted=1))
    httpserver.expect_request(STATUS_PATH, method="POST").respond_with_handler(held)
    orders, transport = _orders_service(httpserver)
    raised: list[BaseException] = []
    started = asyncio.Event()

    async def work() -> None:
        try:
            started.set()
            await asyncio.Event().wait()
        finally:
            try:
                await orders.wait_batch_replace(
                    batch_request_id=format_public_id("batch_request", BATCH_ID)
                )
            except BaseException as exc:
                raised.append(exc)

    task = asyncio.create_task(work())
    try:
        await started.wait()
        task.cancel()
        await held.wait_arrived()
        task.cancel()
        with pytest.raises(asyncio.CancelledError):
            await asyncio.wait_for(task, HANG)
        assert not held.answered.is_set()
    finally:
        await transport.aclose()
        await held.finish(httpserver, requests=1)

    assert [type(exc) for exc in raised] == [asyncio.CancelledError]


async def test_snapshot_refresh_retries_gateway_504_even_when_flag_is_false(httpserver):
    from polyester.realtime import AsyncRealtimeClient
    from polyester.realtime.snapshot_then_stream import AsyncSnapshotThenStreamSubscription

    httpserver.expect_oneshot_request(STATUS_PATH, method="POST").respond_with_data(
        "Gateway Timeout", status=504, content_type="text/html"
    )
    _respond(httpserver, _status(_working(), accepted=1))
    orders, transport = _orders_service(httpserver)
    realtime = AsyncRealtimeClient("ws://example.invalid")
    # Set once the refresh applied a snapshot, or once the stream gave up.
    settled = asyncio.Event()
    sub = AsyncSnapshotThenStreamSubscription(
        realtime=realtime,
        channel="public:test",
        decode=lambda b: b,
        fetch_snapshot=lambda: orders.get_batch_replace_status(
            batch_request_id=format_public_id("batch_request", BATCH_ID)
        ),
        read_publication=lambda p: [p],
        apply_snapshot=lambda _s, _p: None,
        apply_live_publications=lambda _p: None,
        on_snapshot_refresh=settled.set,
        on_terminal=settled.set,
    )
    try:
        sub.request_refresh()
        await asyncio.wait_for(settled.wait(), HANG)
        assert sub.is_ready()
        assert len(httpserver.log) == 2
        assert sub.last_error is None
    finally:
        await sub.aclose()
        await realtime.aclose()
        await transport.aclose()
