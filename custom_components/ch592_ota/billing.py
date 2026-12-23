"""Progressive tiered gas billing and tariff option resolution."""

from __future__ import annotations

from collections.abc import Mapping

from .const import (
    CONF_TIER1_LIMIT,
    CONF_TIER1_PRICE,
    CONF_TIER2_LIMIT,
    CONF_TIER2_PRICE,
    CONF_TIER3_PRICE,
    DEFAULT_TIER1_LIMIT_M3,
    DEFAULT_TIER1_PRICE,
    DEFAULT_TIER2_LIMIT_M3,
    DEFAULT_TIER2_PRICE,
    DEFAULT_TIER3_PRICE,
)

_DEFAULTS = {
    CONF_TIER1_LIMIT: DEFAULT_TIER1_LIMIT_M3,
    CONF_TIER2_LIMIT: DEFAULT_TIER2_LIMIT_M3,
    CONF_TIER1_PRICE: DEFAULT_TIER1_PRICE,
    CONF_TIER2_PRICE: DEFAULT_TIER2_PRICE,
    CONF_TIER3_PRICE: DEFAULT_TIER3_PRICE,
}


def _positive_float(value, name: str, *, allow_zero: bool = True) -> float:
    number = float(value)
    if number != number or number in (float("inf"), float("-inf")):
        raise ValueError(f"{name} must be a finite number")
    if number < 0 or (number == 0 and not allow_zero):
        raise ValueError(f"{name} is out of range")
    return number


def resolve_tariff_options(options: Mapping[str, object] | None) -> dict[str, float]:
    """Read tariff options, falling back to defaults on invalid values."""
    options = options or {}
    values: dict[str, float] = {}
    for key, default in _DEFAULTS.items():
        try:
            values[key] = _positive_float(options.get(key, default), key)
        except (TypeError, ValueError):
            values[key] = float(default)
    if values[CONF_TIER2_LIMIT] < values[CONF_TIER1_LIMIT]:
        values[CONF_TIER1_LIMIT] = float(DEFAULT_TIER1_LIMIT_M3)
        values[CONF_TIER2_LIMIT] = float(DEFAULT_TIER2_LIMIT_M3)
    return values


def calculate_tiered_cost(
    consumption_units: int,
    tier1_limit_m3: float,
    tier2_limit_m3: float,
    price1: float,
    price2: float,
    price3: float,
) -> dict[str, object]:
    """Calculate progressive tiered cost for a consumption counter.

    ``consumption_units`` is in 0.001 m³. Usage up to ``tier1_limit_m3`` is
    billed at ``price1``, the portion up to ``tier2_limit_m3`` at ``price2``
    and anything above at ``price3``.
    """
    if type(consumption_units) is not int or consumption_units < 0:
        raise ValueError("consumption must be a non-negative integer")
    t1 = _positive_float(tier1_limit_m3, "tier1_limit_m3")
    t2 = _positive_float(tier2_limit_m3, "tier2_limit_m3")
    if t2 < t1:
        raise ValueError("tier2_limit_m3 must be >= tier1_limit_m3")
    p1 = _positive_float(price1, "price1")
    p2 = _positive_float(price2, "price2")
    p3 = _positive_float(price3, "price3")

    consumption_m3 = consumption_units / 1000.0
    u1 = min(consumption_m3, t1)
    u2 = max(0.0, min(consumption_m3, t2) - t1)
    u3 = max(0.0, consumption_m3 - t2)
    c1 = u1 * p1
    c2 = u2 * p2
    c3 = u3 * p3
    tier = 1 if consumption_m3 <= t1 else (2 if consumption_m3 <= t2 else 3)
    return {
        "cost": round(c1 + c2 + c3, 4),
        "tier": tier,
        "consumption_m3": round(consumption_m3, 3),
        "tier1_usage_m3": round(u1, 3),
        "tier2_usage_m3": round(u2, 3),
        "tier3_usage_m3": round(u3, 3),
        "tier1_cost": round(c1, 2),
        "tier2_cost": round(c2, 2),
        "tier3_cost": round(c3, 2),
        "tier1_limit_m3": t1,
        "tier2_limit_m3": t2,
        "price1": p1,
        "price2": p2,
        "price3": p3,
    }


def calculate_cost_for_options(
    consumption_units: int, options: Mapping[str, object] | None
) -> dict[str, object]:
    tariff = resolve_tariff_options(options)
    return calculate_tiered_cost(
        consumption_units,
        tariff[CONF_TIER1_LIMIT],
        tariff[CONF_TIER2_LIMIT],
        tariff[CONF_TIER1_PRICE],
        tariff[CONF_TIER2_PRICE],
        tariff[CONF_TIER3_PRICE],
    )
