"""Local inverse-distance-weighted interpolation for thermal observations."""
from __future__ import annotations

import math
from collections.abc import Sequence


def interpolate_heat_surface(
    samples: Sequence[dict[str, float | str]],
    *,
    resolution: int = 16,
    power: float = 2.0,
) -> dict[str, object]:
    """Interpolate heat-index values on a bounded local lat/lon grid.

    Distances use an equirectangular local projection, suitable for small urban
    extents. This produces an estimated surface, not new sensor measurements.
    """
    if not 4 <= resolution <= 40:
        raise ValueError("resolution must be between 4 and 40")
    if not math.isfinite(power) or not 1.0 <= power <= 4.0:
        raise ValueError("IDW power must be finite and between 1 and 4")
    if len(samples) < 3:
        raise ValueError("at least three sensor samples are required for a heat surface")

    normalized: list[dict[str, float | str]] = []
    for sample in samples:
        latitude = float(sample["latitude"])
        longitude = float(sample["longitude"])
        heat_index = float(sample["heat_index_c"])
        if (
            not math.isfinite(latitude)
            or not -90 <= latitude <= 90
            or not math.isfinite(longitude)
            or not -180 <= longitude <= 180
            or not math.isfinite(heat_index)
        ):
            raise ValueError("sensor samples must contain finite coordinates and heat-index values")
        normalized.append({
            "sensor_id": str(sample["sensor_id"]),
            "latitude": latitude,
            "longitude": longitude,
            "heat_index_c": heat_index,
        })

    latitudes = [float(sample["latitude"]) for sample in normalized]
    longitudes = [float(sample["longitude"]) for sample in normalized]
    min_lat, max_lat = min(latitudes), max(latitudes)
    min_lon, max_lon = min(longitudes), max(longitudes)

    if max_lat - min_lat < 0.0001:
        min_lat -= 0.0005
        max_lat += 0.0005
    if max_lon - min_lon < 0.0001:
        min_lon -= 0.0005
        max_lon += 0.0005

    lat_pad = (max_lat - min_lat) * 0.08
    lon_pad = (max_lon - min_lon) * 0.08
    min_lat -= lat_pad
    max_lat += lat_pad
    min_lon -= lon_pad
    max_lon += lon_pad

    latitude_step = (max_lat - min_lat) / (resolution - 1)
    longitude_step = (max_lon - min_lon) / (resolution - 1)
    center_latitude = (min_lat + max_lat) / 2
    longitude_scale = 111.32 * max(1e-6, math.cos(math.radians(center_latitude)))
    latitude_scale = 110.574

    grid: list[list[float]] = []
    grid_latitudes: list[float] = []
    grid_longitudes = [
        min_lon + column * longitude_step for column in range(resolution)
    ]

    for row in range(resolution):
        latitude = max_lat - row * latitude_step
        grid_latitudes.append(latitude)
        values: list[float] = []
        for longitude in grid_longitudes:
            weighted_sum = 0.0
            weight_total = 0.0
            exact_value: float | None = None
            for sample in normalized:
                d_lat = (latitude - float(sample["latitude"])) * latitude_scale
                d_lon = (longitude - float(sample["longitude"])) * longitude_scale
                distance_km = math.hypot(d_lat, d_lon)
                sample_value = float(sample["heat_index_c"])
                if distance_km < 1e-8:
                    exact_value = sample_value
                    break
                weight = 1.0 / (distance_km**power)
                weighted_sum += weight * sample_value
                weight_total += weight
            if exact_value is not None:
                values.append(exact_value)
            else:
                values.append(weighted_sum / weight_total)
        grid.append(values)

    grid_values = [value for row in grid for value in row]
    return {
        "resolution": resolution,
        "power": power,
        "bounds": {
            "min_latitude": min_lat,
            "max_latitude": max_lat,
            "min_longitude": min_lon,
            "max_longitude": max_lon,
        },
        "latitudes": grid_latitudes,
        "longitudes": grid_longitudes,
        "grid_heat_index_c": grid,
        "min_heat_index_c": min(grid_values),
        "max_heat_index_c": max(grid_values),
        "method": "Inverse-distance weighting using a local equirectangular distance approximation.",
        "limitation": (
            "Interpolated estimates are not measurements, forecasts, or official heat warnings. "
            "Accuracy depends on sensor density, calibration, timestamp alignment, and site coverage."
        ),
    }
