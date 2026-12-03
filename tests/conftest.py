from __future__ import annotations

import asyncio
import os
from collections.abc import Awaitable, Callable
from dataclasses import dataclass, field

import pytest

from polyester import AsyncPolyester
from polyester.errors import PolyesterApiError, PolyesterRouteNotFoundError
from tests.hardening_support import ProbeFreeHTTPServer
from tests.helpers import (
    live_client_kwargs_from_env,
    min_trading_quote_required,
    pick_smoke_symbol,
    pick_trade_symbol,
    quote_asset_id_for_symbol,
    skip_funding_check,
    trading_balance_decimal,
)

try:
    from dotenv import load_dotenv
except ImportError:
    load_dotenv = None  # type: ignore[assignment,misc]

if load_dotenv is not None:
    load_dotenv()


@dataclass
class RetryClock:
    """The read-retry clock of ``retry_clock``: ``now`` in seconds, every
    backoff wait so far, in order, and the SDK's own ``_retry._sleep``."""

    real_sleep: Callable[[float], Awaitable[None]]
    now: float = 0.0
    waits: list[float] = field(default_factory=list)


@pytest.fixture
def retry_clock(monkeypatch: pytest.MonkeyPatch) -> RetryClock:
    """Time the SDK's read-retry budget by its own backoff waits alone.

    A read retries ``unavailable`` for about 2 seconds after its first
    attempt, on the real clock. A test that checks *whether* a read retries
    must not depend on how fast the runner answers: on a busy runner the real
    attempts alone can spend the budget, and the read then gives up as
    designed. With this fixture each backoff wait advances a fake clock
    instantly, and the attempts take no time on it.
    """
    from polyester.services import _retry

    clock = RetryClock(real_sleep=_retry._sleep)

    async def sleep(delay: float) -> None:
        clock.waits.append(delay)
        clock.now += delay
        await asyncio.sleep(0)

    monkeypatch.setattr(_retry, "_sleep", sleep)
    monkeypatch.setattr(_retry, "_monotonic", lambda: clock.now)
    return clock


@pytest.fixture
def retry_clock_real_waits(retry_clock: RetryClock, monkeypatch: pytest.MonkeyPatch) -> RetryClock:
    """``retry_clock``, with each backoff wait also slept by the SDK's own
    ``_retry._sleep``, for a test that races a cancellation or a timeout
    against the waits, or that checks a wait is really slept. The budget
    still counts the waits alone."""
    from polyester.services import _retry

    async def sleep(delay: float) -> None:
        retry_clock.waits.append(delay)
        retry_clock.now += delay
        await retry_clock.real_sleep(delay)

    monkeypatch.setattr(_retry, "_sleep", sleep)
    return retry_clock


@pytest.fixture(scope="session")
def make_httpserver(httpserver_listen_address, httpserver_ssl_context):
    """The plugin's session server, without counting port probes in its log."""
    host, port = httpserver_listen_address
    server = ProbeFreeHTTPServer(
        host=host or ProbeFreeHTTPServer.DEFAULT_LISTEN_HOST,
        port=port or ProbeFreeHTTPServer.DEFAULT_LISTEN_PORT,
        ssl_context=httpserver_ssl_context,
    )
    server.start()
    yield server
    server.clear()
    if server.is_running():
        server.stop()


def pytest_configure(config: pytest.Config) -> None:
    config.addinivalue_line("markers", "integration: live devnet (requires POLYESTER_* env)")
    config.addinivalue_line(
        "markers",
        "mutation: writes state on devnet (POLYESTER_TEST_MUTATION=1)",
    )
    config.addinivalue_line(
        "markers",
        "funded: balance-changing devnet tests (POLYESTER_TEST_FUNDED=1)",
    )
    config.addinivalue_line(
        "markers",
        "account_wide_cleanup: calls non-dry-run cancel_all and requires a dedicated test account",
    )
    config.addinivalue_line("markers", "treasury: withdraw/guard ops (POLYESTER_TEST_TREASURY=1)")
    config.addinivalue_line("markers", "realtime: Centrifugo subscriptions")
    config.addinivalue_line("markers", "optional: may skip when route unavailable on devnet")
    config.addinivalue_line(
        "markers",
        "jwt_session: JWT/session or app-user route; not part of API-key SDK acceptance",
    )
    config.addinivalue_line(
        "markers",
        "smoke: shallow live RPC check (shape only; empty results OK)",
    )
    config.addinivalue_line(
        "markers",
        "credentialed: live tests that require API-key credentials",
    )
    config.addinivalue_line(
        "markers",
        "public_smoke: public/read-only smoke selection (no mutation/funded)",
    )


@pytest.hookimpl(hookwrapper=True)
def pytest_runtest_makereport(item: pytest.Item, call: pytest.CallInfo):
    outcome = yield
    report = outcome.get_result()
    if _env_truthy("POLYESTER_TEST_STRICT_LIVE") and report.skipped:
        report.outcome = "failed"
        report.longrepr = (
            f"{item.nodeid}: strict live mode forbids skipped tests; "
            "unset POLYESTER_TEST_STRICT_LIVE for capability discovery"
        )


def _is_live_item(item: pytest.Item) -> bool:
    return item.get_closest_marker("integration") is not None


def pytest_collection_modifyitems(config: pytest.Config, items: list[pytest.Item]) -> None:
    """Tag live integration tests as credentialed; smoke subset as public_smoke."""
    del config
    for item in items:
        if item.get_closest_marker("jwt_session") is not None and not _env_truthy(
            "POLYESTER_TEST_JWT_SESSION"
        ):
            item.add_marker(
                pytest.mark.skip(
                    reason=(
                        "JWT/session route is outside API-key SDK acceptance; "
                        "set POLYESTER_TEST_JWT_SESSION=1 with session credentials"
                    )
                )
            )
        # The marker is the gate: a test that writes runs only with the opt-in,
        # whether or not it also requests the mutation_enabled fixture.
        if item.get_closest_marker("mutation") is not None and not _env_truthy(
            "POLYESTER_TEST_MUTATION"
        ):
            item.add_marker(
                pytest.mark.skip(reason="Set POLYESTER_TEST_MUTATION=1 to run mutation tests")
            )
        if item.get_closest_marker("integration") is None:
            continue
        if item.get_closest_marker("credentialed") is None:
            item.add_marker(pytest.mark.credentialed)
        if (
            item.get_closest_marker("smoke") is not None
            and item.get_closest_marker("mutation") is None
            and item.get_closest_marker("funded") is None
            and item.get_closest_marker("public_smoke") is None
        ):
            item.add_marker(pytest.mark.public_smoke)


def pytest_sessionfinish(session: pytest.Session, exitstatus: int) -> None:
    """A7: emit live-only executed/skipped/failed counts; min floor under STRICT_LIVE."""
    del exitstatus
    tr = session.config.pluginmanager.get_plugin("terminalreporter")
    if tr is None:
        return
    live_nodeids = {item.nodeid for item in session.items if _is_live_item(item)}
    if not live_nodeids:
        return
    stats = getattr(tr, "stats", {})

    def _count(key: str) -> int:
        return sum(
            1 for report in stats.get(key, []) if getattr(report, "nodeid", None) in live_nodeids
        )

    passed = _count("passed")
    failed = _count("failed")
    skipped = _count("skipped")
    executed = passed + failed
    print(
        f"\nA7 live harness counts: executed={executed} skipped={skipped} failed={failed}",
        flush=True,
    )
    min_floor = int(os.getenv("POLYESTER_TEST_MIN_EXECUTED", "5"))
    if not _env_truthy("POLYESTER_TEST_STRICT_LIVE"):
        return
    try:
        has_creds = live_client_kwargs_from_env() is not None
    except Exception:
        # Malformed credentials must not crash the session printer; treat as absent.
        has_creds = False
    if has_creds and executed < min_floor:
        raise AssertionError(
            f"STRICT_LIVE requires at least {min_floor} executed live tests; got {executed}"
        )


def _env_truthy(name: str) -> bool:
    return os.getenv(name, "").lower() in ("1", "true", "yes")


def _optional_route_unavailable(exc: Exception) -> bool:
    if isinstance(exc, PolyesterRouteNotFoundError):
        return True
    if isinstance(exc, PolyesterApiError):
        return str(exc.code or "").lower() in {"route_not_found", "unimplemented", "not_found"}
    return False


@pytest.fixture(scope="session")
def live_credentials() -> None:
    from polyester.auth import API_KEY_ID_ENV, API_PRIVATE_KEY_ENV

    if live_client_kwargs_from_env() is None:
        pytest.skip(f"Set {API_KEY_ID_ENV} and {API_PRIVATE_KEY_ENV} in .env for live tests")


@pytest.fixture(scope="session")
def mutation_enabled() -> None:
    if not _env_truthy("POLYESTER_TEST_MUTATION"):
        pytest.skip("Set POLYESTER_TEST_MUTATION=1 to run mutation tests")


@pytest.fixture(scope="session")
def funded_enabled() -> None:
    if not _env_truthy("POLYESTER_TEST_FUNDED"):
        pytest.skip("Set POLYESTER_TEST_FUNDED=1 to run funded tests")


@pytest.fixture(scope="session")
def account_wide_cleanup_enabled() -> None:
    if not _env_truthy("POLYESTER_TEST_ACCOUNT_WIDE_CLEANUP"):
        pytest.skip("Set POLYESTER_TEST_ACCOUNT_WIDE_CLEANUP=1 only for a dedicated test account")


@pytest.fixture(scope="session")
def treasury_enabled() -> None:
    if not _env_truthy("POLYESTER_TEST_TREASURY"):
        pytest.skip("Set POLYESTER_TEST_TREASURY=1 to run treasury tests")


@pytest.fixture(scope="session")
async def live_client(live_credentials):
    kwargs = live_client_kwargs_from_env(hydrate_catalogs=True)
    assert kwargs is not None
    client = AsyncPolyester(**kwargs)
    try:
        yield client
    finally:
        await client.aclose()


async def _ensure_zipper_catalog(live_client) -> None:
    if live_client.catalogs.zipper is not None:
        return
    zipper = await live_client.zipper.get_deposit_withdraw_config()
    live_client.catalogs.hydrate_zipper_config(zipper)


@pytest.fixture(scope="session")
async def smoke_symbol(live_client) -> str:
    spot = await live_client.market_data.get_spot_config()
    live_client.catalogs.hydrate_spot_config(spot.raw)
    await _ensure_zipper_catalog(live_client)
    return pick_smoke_symbol(spot.raw)


@pytest.fixture(scope="session")
async def trade_symbol(live_client) -> str:
    spot = await live_client.market_data.get_spot_config()
    live_client.catalogs.hydrate_spot_config(spot.raw)
    await _ensure_zipper_catalog(live_client)
    symbol = pick_trade_symbol(spot.raw)
    print(f"trade_symbol={symbol}", flush=True)
    return symbol


@pytest.fixture(scope="session")
async def account_balances(live_client):
    return await live_client.balances.list()


@pytest.fixture(scope="session")
async def capabilities(live_client, smoke_symbol):
    caps = {"orderbook": True, "get_current_candle": True}
    try:
        await live_client.orderbook.get(symbol=smoke_symbol, depth=5)
    except Exception as exc:
        if not _optional_route_unavailable(exc):
            raise
        caps["orderbook"] = False
    try:
        await live_client.market_data.get_current_candle(symbol=smoke_symbol)
    except Exception as exc:
        if not _optional_route_unavailable(exc):
            raise
        caps["get_current_candle"] = False
    return caps


async def _require_trading_balance_for_symbol(live_client, symbol: str) -> None:
    if skip_funding_check():
        return
    await _ensure_zipper_catalog(live_client)
    spot = await live_client.market_data.get_spot_config()
    quote_asset_id = quote_asset_id_for_symbol(
        spot.raw,
        symbol,
        zipper_raw=live_client.catalogs.zipper_config,
    )
    if quote_asset_id is None:
        pytest.skip(f"Cannot resolve quote asset for {symbol}")
    account_balances = await live_client.balances.list()
    balance = trading_balance_decimal(account_balances, quote_asset_id)
    minimum = min_trading_quote_required()
    if balance < minimum:
        pytest.skip(
            f"Trading balance {balance} below minimum {minimum} for asset {quote_asset_id}; "
            "fund trading ledger on devnet or set POLYESTER_TEST_SKIP_FUNDING_CHECK=1"
        )


@pytest.fixture
async def require_trading_balance(live_client, smoke_symbol):
    await _require_trading_balance_for_symbol(live_client, smoke_symbol)


@pytest.fixture
async def require_trade_trading_balance(live_client, trade_symbol):
    await _require_trading_balance_for_symbol(live_client, trade_symbol)
