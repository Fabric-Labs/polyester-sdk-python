"""``CatalogManager.floor_quantity_for_symbol`` floors a quantity onto a pair's grid.

The grid is the pair's ``base_quantity_scale`` and its ``step_size`` together.
The result is never larger than the input, and every refusal is a local,
uncoded ``PolyesterValidationError`` naming the field it refuses.
"""

from __future__ import annotations

import random
from decimal import Decimal
from typing import Any

import pytest

from polyester import AsyncPolyester, Polyester, Quantity, QuantityDomain
from polyester.catalogs import CatalogManager
from polyester.codecs.orders import create_order_to_proto, normalize_create_order_request
from polyester.errors import PolyesterValidationError


def _pair(
    symbol: str, symbol_id: int, scale: int, step: str | None, **extra: Any
) -> dict[str, Any]:
    pair: dict[str, Any] = {"symbol": symbol, "symbol_id": symbol_id, "base_quantity_scale": scale}
    if step is not None:
        pair["step_size"] = step
    pair.update(extra)
    return pair


def _catalogs(*pairs: dict[str, Any]) -> CatalogManager:
    catalogs = CatalogManager()
    catalogs.hydrate_spot_config({"pairs": list(pairs)})
    return catalogs


DOGE = _pair("DOGE-USDT", 7, 8, "0.000001")


def _refusal(catalogs: CatalogManager, symbol: str, qty: Any) -> PolyesterValidationError:
    with pytest.raises(PolyesterValidationError) as info:
        catalogs.floor_quantity_for_symbol(symbol, qty)
    assert type(info.value) is PolyesterValidationError
    assert info.value.code is None
    assert info.value.violations == []
    return info.value


def test_doge_floors_to_the_step_finer_than_the_scale_allows() -> None:
    result = _catalogs(DOGE).floor_quantity_for_symbol("DOGE-USDT", Decimal("123.45678912"))

    assert result == Quantity(
        scaled=12_345_678_900,
        scale=8,
        domain=QuantityDomain.ORDER_BASE,
        symbol="DOGE-USDT",
        symbol_id=7,
    )
    assert result.as_decimal() == Decimal("123.456789")


def test_a_decimal_string_and_a_quantity_floor_like_a_decimal() -> None:
    catalogs = _catalogs(DOGE)
    filled = Quantity.from_scaled(12_345_678_912, scale=8, symbol="DOGE-USDT", symbol_id=7)

    assert catalogs.floor_quantity_for_symbol("DOGE-USDT", "123.45678912").scaled == 12_345_678_900
    assert catalogs.floor_quantity_for_symbol("DOGE-USDT", filled).scaled == 12_345_678_900
    # A Quantity with no scale is in the pair's units, as orders.create reads it.
    unscaled = Quantity.from_scaled(12_345_678_912)
    assert catalogs.floor_quantity_for_symbol("DOGE-USDT", unscaled).scaled == 12_345_678_900
    # A Quantity at another scale is read at its own scale.
    finer = Quantity.from_scaled(1_234_567_891_299, scale=10)
    assert catalogs.floor_quantity_for_symbol("DOGE-USDT", finer).scaled == 12_345_678_900


def test_more_digits_than_the_scale_are_floored_not_refused() -> None:
    result = _catalogs(DOGE).floor_quantity_for_symbol(
        "DOGE-USDT", Decimal("123.456789129999999999999999999999")
    )
    assert result.as_decimal() == Decimal("123.456789")


def test_scale_zero_is_valid() -> None:
    catalogs = _catalogs(_pair("WHOLE-USDT", 3, 0, "1"))

    assert catalogs.floor_quantity_for_symbol("WHOLE-USDT", Decimal("41.999")).scaled == 41
    result = catalogs.floor_quantity_for_symbol("WHOLE-USDT", "7")
    assert (result.scaled, result.scale) == (7, 0)


def test_a_step_coarser_than_the_scale_unit() -> None:
    catalogs = _catalogs(_pair("BTC-USDT", 1, 8, "0.001"))

    result = catalogs.floor_quantity_for_symbol("BTC-USDT", Decimal("0.12345678"))
    assert result.as_decimal() == Decimal("0.123")
    assert result.scaled == 12_300_000

    whole_steps = _catalogs(_pair("ETH-USDT", 2, 4, "5"))
    assert whole_steps.floor_quantity_for_symbol("ETH-USDT", "14.9999").as_decimal() == 10


def test_a_step_equal_to_the_scale_unit_only_truncates_to_the_scale() -> None:
    catalogs = _catalogs(_pair("BTC-USDT", 1, 8, "0.00000001"))

    result = catalogs.floor_quantity_for_symbol("BTC-USDT", Decimal("0.123456789"))
    assert result.scaled == 12_345_678


def test_a_value_already_on_the_grid_comes_back_unchanged() -> None:
    catalogs = _catalogs(DOGE, _pair("BTC-USDT", 1, 8, "0.001"))

    for symbol, value in (("DOGE-USDT", "123.456789"), ("BTC-USDT", "2.5"), ("BTC-USDT", "0.001")):
        result = catalogs.floor_quantity_for_symbol(symbol, value)
        assert result.as_decimal() == Decimal(value)
    # Trailing zeros past the scale are the same value.
    assert catalogs.floor_quantity_for_symbol("DOGE-USDT", "1.0000000000000").scaled == 100_000_000


def test_a_step_written_with_trailing_zeros_or_camel_case_is_read() -> None:
    catalogs = CatalogManager()
    catalogs.spot_config = {
        "pairs": [
            {"symbol": "DOGE-USDT", "symbolId": 7, "baseQuantityScale": 8, "stepSize": "0.0000010"}
        ]
    }
    assert catalogs.floor_quantity_for_symbol("DOGE-USDT", "1.0000019").scaled == 100_000_100


def _encode(qty: Any, scale: int) -> int:
    request = normalize_create_order_request(
        {"symbol": "DOGE-USDT", "symbol_id": 7, "side": "sell", "order_type": "market", "qty": qty}
    )
    return int(create_order_to_proto(request, quantity_scale=scale).order.base_qty_scaled)


def test_the_floored_quantity_is_accepted_by_the_order_encoder() -> None:
    qty = _catalogs(DOGE).floor_quantity_for_symbol("DOGE-USDT", Decimal("123.45678912"))
    assert _encode(qty, 8) == 12_345_678_900


def test_order_encoding_still_refuses_and_never_rounds() -> None:
    catalogs = _catalogs(DOGE)
    before = catalogs.spot_config

    with pytest.raises(PolyesterValidationError, match="supports at most 6 decimal places"):
        _encode("0.1234567", 6)
    # Off the step but within the scale: sent as given, for the server to refuse.
    assert _encode("123.45678912", 8) == 12_345_678_912
    # Flooring is opt-in and only reads the catalog.
    catalogs.floor_quantity_for_symbol("DOGE-USDT", "123.45678912")
    assert catalogs.spot_config is before


def test_a_quantity_bound_to_another_pair_is_refused() -> None:
    catalogs = _catalogs(DOGE, _pair("BTC-USDT", 1, 8, "0.001"))
    btc = Quantity.from_scaled(100_000_000, scale=8, symbol="BTC-USDT", symbol_id=1)

    with pytest.raises(PolyesterValidationError, match="symbol mismatch"):
        catalogs.floor_quantity_for_symbol("DOGE-USDT", btc)
    other_id = Quantity.from_scaled(100_000_000, scale=8, symbol_id=1)
    with pytest.raises(PolyesterValidationError, match="symbol_id mismatch"):
        catalogs.floor_quantity_for_symbol("DOGE-USDT", other_id)


def test_a_quote_quantity_is_refused() -> None:
    quote = Quantity.from_quote_scaled(1_000_000, 6)
    with pytest.raises(PolyesterValidationError, match="domain mismatch"):
        _catalogs(DOGE).floor_quantity_for_symbol("DOGE-USDT", quote)


@pytest.mark.parametrize(
    ("qty", "message"),
    [
        (Decimal("0.00000099"), "qty 0.00000099 floors to zero on DOGE-USDT's step_size 0.000001"),
        ("0.000000009", "qty 0.000000009 floors to zero on DOGE-USDT's step_size 0.000001"),
        (Decimal(0), "qty 0 floors to zero on DOGE-USDT's step_size 0.000001"),
        (Decimal("-0"), "qty 0 floors to zero on DOGE-USDT's step_size 0.000001"),
        (Decimal("1E-999999999"), "floors to zero on DOGE-USDT's step_size 0.000001"),
        (Quantity.from_scaled(99, scale=8), "qty 0.00000099 floors to zero"),
    ],
)
def test_a_result_of_zero_is_refused(qty: Any, message: str) -> None:
    assert message in str(_refusal(_catalogs(DOGE), "DOGE-USDT", qty))


@pytest.mark.parametrize(
    ("qty", "message"),
    [
        (Decimal("-1"), "qty must be non-negative"),
        (Decimal("-0.000001"), "qty must be non-negative"),
        ("-1", "qty must be non-negative"),
        (Quantity(scaled=-100, scale=8), "qty must be non-negative"),
        (Quantity(scaled="100", scale=8), "qty.scaled must be an int"),  # type: ignore[arg-type]
        (Quantity(scaled=2**63, scale=8), "qty exceeds int64 range"),
        (Decimal("NaN"), "qty must be a finite decimal"),
        (Decimal("Infinity"), "qty must be a finite decimal"),
        ("1e3", "qty must be a valid decimal string"),
        ("1_000", "qty must be a valid decimal string"),
        ("", "qty must be a valid decimal string"),
        ("١", "qty must be a valid decimal string"),
        (1.5, "qty must be a decimal string, Decimal, or Quantity"),
        (100, "qty must be a decimal string, Decimal, or Quantity"),
        (True, "qty must be a decimal string, Decimal, or Quantity"),
        (Decimal("92233720368.54775808"), "qty exceeds int64 range"),
        (Decimal("1E+999999999"), "qty exceeds int64 range"),
        ("9" * 5000, "qty exceeds int64 range"),
    ],
)
def test_an_invalid_input_is_refused(qty: Any, message: str) -> None:
    assert message in str(_refusal(_catalogs(DOGE), "DOGE-USDT", qty))


def test_the_largest_int64_quantity_floors() -> None:
    catalogs = _catalogs(_pair("BIG-USDT", 9, 8, "0.00000001"))
    assert (
        catalogs.floor_quantity_for_symbol("BIG-USDT", "92233720368.54775807").scaled == 2**63 - 1
    )


def test_an_unknown_symbol_is_refused() -> None:
    error = _refusal(_catalogs(DOGE), "SHIB-USDT", "1")
    assert "symbol 'SHIB-USDT' is not in the loaded spot catalog" in str(error)


def test_no_loaded_catalog_is_refused() -> None:
    error = _refusal(CatalogManager(), "DOGE-USDT", "1")
    assert "spot catalog is not loaded" in str(error)
    assert "wait_for_catalogs" in str(error)


def test_an_unusable_catalog_is_refused_with_its_reason() -> None:
    catalogs = _catalogs(DOGE)
    catalogs.mark_spot_unusable("spot catalog response is not an object")

    error = _refusal(catalogs, "DOGE-USDT", "1")
    assert "spot catalog is not loaded" in str(error)
    assert "spot catalog response is not an object" in str(error)


def _raw(*pairs: dict[str, Any]) -> CatalogManager:
    # spot_config is a public field: a caller can set it without hydrating.
    catalogs = CatalogManager()
    catalogs.spot_config = {"pairs": list(pairs)}
    return catalogs


def test_a_missing_step_is_refused() -> None:
    hydrated = _catalogs(_pair("DOGE-USDT", 7, 8, None))
    error = _refusal(hydrated, "DOGE-USDT", "1")
    assert "catalog step_size for 'DOGE-USDT' is missing" in str(error)

    empty = _raw(_pair("DOGE-USDT", 7, 8, ""))
    assert "catalog step_size for 'DOGE-USDT' is missing" in str(_refusal(empty, "DOGE-USDT", "1"))


def test_a_missing_scale_is_refused() -> None:
    catalogs = _raw({"symbol": "DOGE-USDT", "symbol_id": 7, "step_size": "0.000001"})
    error = _refusal(catalogs, "DOGE-USDT", "1")
    assert "catalog base_quantity_scale for 'DOGE-USDT' is missing" in str(error)


@pytest.mark.parametrize("scale", [-1, 37, "eight", 8.5, True])
def test_an_invalid_scale_is_refused(scale: Any) -> None:
    catalogs = _raw(_pair("DOGE-USDT", 7, scale, "0.000001"))
    assert "base_quantity_scale" in str(_refusal(catalogs, "DOGE-USDT", "1"))


@pytest.mark.parametrize("step", ["0", "0.000", "-0.000001", 0, -1])
def test_a_step_of_zero_or_less_is_refused(step: Any) -> None:
    error = _refusal(_raw(_pair("DOGE-USDT", 7, 8, step)), "DOGE-USDT", "1")
    assert "catalog step_size for 'DOGE-USDT' must be positive" in str(error)


@pytest.mark.parametrize("step", ["abc", "NaN", "Infinity", 0.5, True, [1]])
def test_a_step_that_is_not_a_decimal_is_refused(step: Any) -> None:
    error = _refusal(_raw(_pair("DOGE-USDT", 7, 8, step)), "DOGE-USDT", "1")
    assert "catalog step_size for 'DOGE-USDT' must be a positive decimal string" in str(error)


@pytest.mark.parametrize("step", ["0.000000001", "0.0000000015", "1E-999999999"])
def test_a_step_off_the_scale_is_refused(step: Any) -> None:
    error = _refusal(_raw(_pair("DOGE-USDT", 7, 8, step)), "DOGE-USDT", "1")
    assert "is not a whole number of base_quantity_scale 8 units" in str(error)
    assert "catalog step_size" in str(error)


def test_a_step_larger_than_any_quantity_floors_to_zero() -> None:
    catalogs = _raw(_pair("DOGE-USDT", 7, 8, "1E+999999999"))
    assert "floors to zero" in str(_refusal(catalogs, "DOGE-USDT", "92233720368.54775807"))


def test_the_sync_client_floors_through_its_catalogs() -> None:
    with Polyester(api_url="http://127.0.0.1:9", hydrate_catalogs=False) as client:
        client.catalogs.hydrate_spot_config({"pairs": [DOGE]})
        qty = client.catalogs.floor_quantity_for_symbol("DOGE-USDT", "123.45678912")
        assert qty.scaled == 12_345_678_900


@pytest.mark.asyncio
async def test_the_async_client_floors_through_its_catalogs() -> None:
    client = AsyncPolyester(api_url="http://127.0.0.1:9", hydrate_catalogs=False)
    try:
        error = _refusal(client.catalogs, "DOGE-USDT", "1")
        assert "spot catalog is not loaded" in str(error)
        client.catalogs.hydrate_spot_config({"pairs": [DOGE]})
        qty = client.catalogs.floor_quantity_for_symbol("DOGE-USDT", "123.45678912")
        assert qty.scaled == 12_345_678_900
    finally:
        await client.aclose()


def test_property_result_is_on_the_grid_at_most_the_input_and_within_one_step() -> None:
    rng = random.Random(0x5EED)
    for _ in range(3000):
        scale = rng.randint(0, 18)
        step_units = rng.choice([1, 2, 5, 10, 25, 100, 1000, rng.randint(1, 10**6)])
        step = Decimal(step_units).scaleb(-scale)
        catalogs = _raw(_pair("X-Y", 1, scale, format(step, "f")))
        extra_digits = rng.randint(0, 12)
        raw_units = rng.randint(0, 10**15)
        value = Decimal(raw_units).scaleb(-(scale + extra_digits))
        if value * 10**scale < step_units:
            continue
        result = catalogs.floor_quantity_for_symbol("X-Y", value)
        out = result.as_decimal()

        assert result.scale == scale
        assert out <= value
        assert result.scaled % step_units == 0
        assert value - out < step
        assert out > 0
