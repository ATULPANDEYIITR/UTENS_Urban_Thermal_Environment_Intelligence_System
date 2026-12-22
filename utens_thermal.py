"""Shared heat-index calculation and non-regulatory screening bands."""
from __future__ import annotations

import math

VERSION = "2.2.0"
RISK_LEVELS = ("normal", "caution", "extreme_caution", "danger", "extreme_danger")
RISK_LIMITS_C = (26.7, 32.2, 39.4, 51.7)


def heat_index_c(air_temp_c: float, humidity_pct: float) -> float:
    """Return the NOAA-style heat-index screening estimate in degrees Celsius."""
    if not math.isfinite(air_temp_c) or not -80 <= air_temp_c <= 80:
        raise ValueError("air temperature must be finite and between -80 and 80 C")
    if not math.isfinite(humidity_pct) or not 0 <= humidity_pct <= 100:
        raise ValueError("relative humidity must be finite and between 0 and 100 percent")
    temperature_f = air_temp_c * 9 / 5 + 32
    preliminary = 0.5 * (
        temperature_f + 61 + (temperature_f - 68) * 1.2 + humidity_pct * 0.094
    )
    preliminary = 0.5 * (preliminary + temperature_f)
    if preliminary < 80:
        return (preliminary - 32) * 5 / 9
    result_f = (
        -42.379
        + 2.04901523 * temperature_f
        + 10.14333127 * humidity_pct
        - 0.22475541 * temperature_f * humidity_pct
        - 0.00683783 * temperature_f**2
        - 0.05481717 * humidity_pct**2
        + 0.00122874 * temperature_f**2 * humidity_pct
        + 0.00085282 * temperature_f * humidity_pct**2
        - 0.00000199 * temperature_f**2 * humidity_pct**2
    )
    if humidity_pct < 13 and 80 <= temperature_f <= 112:
        result_f -= ((13 - humidity_pct) / 4) * math.sqrt(
            max(0, (17 - abs(temperature_f - 95)) / 17)
        )
    elif humidity_pct > 85 and 80 <= temperature_f <= 87:
        result_f += ((humidity_pct - 85) / 10) * ((87 - temperature_f) / 5)
    if not math.isfinite(result_f):
        raise ValueError("heat-index calculation produced a non-finite result")
    return (result_f - 32) * 5 / 9


def heat_risk(index_c: float) -> str:
    """Map a finite heat-index estimate to broad, non-regulatory screening bands."""
    if not math.isfinite(index_c):
        raise ValueError("heat-index value must be finite")
    for limit, label in zip(RISK_LIMITS_C, RISK_LEVELS):
        if index_c < limit:
            return label
    return RISK_LEVELS[-1]
