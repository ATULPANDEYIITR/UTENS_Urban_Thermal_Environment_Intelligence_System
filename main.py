"""UTENS: validate and analyse urban thermal observation CSV files."""
from __future__ import annotations

import argparse
import csv
import hashlib
import json
import math
import os
import sys
import tempfile
from collections import Counter, defaultdict
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path
from statistics import fmean

VERSION = "1.0.1"
REQUIRED = (
    "timestamp",
    "site_id",
    "site_type",
    "latitude",
    "longitude",
    "air_temp_c",
    "relative_humidity_pct",
)
SITE_TYPES = {"urban", "suburban", "rural", "reference"}
REFERENCE_SITE_TYPES = {"rural", "reference"}
RISK_LEVELS = ("normal", "caution", "extreme_caution", "danger", "extreme_danger")
RISK_LIMITS_C = (26.7, 32.2, 39.4, 51.7)


class DatasetError(ValueError):
    """Raised for malformed or inconsistent observation data."""


@dataclass(frozen=True, slots=True)
class Reading:
    timestamp: datetime
    site_id: str
    site_type: str
    latitude: float
    longitude: float
    air_temp_c: float
    relative_humidity_pct: float
    surface_temp_c: float | None = None
    wind_speed_m_s: float | None = None


def _number(value: str | None, name: str, line: int, optional: bool = False) -> float | None:
    if value is None or not value.strip():
        if optional:
            return None
        raise DatasetError(f"row {line}: '{name}' is required")
    try:
        number = float(value.strip())
    except ValueError as exc:
        raise DatasetError(f"row {line}: '{name}' must be numeric") from exc
    if not math.isfinite(number):
        raise DatasetError(f"row {line}: '{name}' must be finite")
    return number


def _bounded(value: float | None, name: str, low: float, high: float, line: int) -> float | None:
    if value is not None and not low <= value <= high:
        raise DatasetError(f"row {line}: '{name}' must be between {low:g} and {high:g}")
    return value


def _parse_time(value: str | None, line: int) -> datetime:
    if not value or not value.strip():
        raise DatasetError(f"row {line}: 'timestamp' is required")
    text = value.strip()
    if text.endswith("Z"):
        text = text[:-1] + "+00:00"
    try:
        result = datetime.fromisoformat(text)
    except ValueError as exc:
        raise DatasetError(f"row {line}: timestamp must be ISO 8601 with a timezone") from exc
    if result.tzinfo is None or result.utcoffset() is None:
        raise DatasetError(f"row {line}: timestamp must include a timezone offset")
    return result.astimezone(timezone.utc)


def read_dataset(path: str | Path) -> list[Reading]:
    """Load a UTF-8 CSV and reject schema, range, duplicate, and site drift errors."""
    source = Path(path).expanduser()
    if not source.is_file():
        raise DatasetError(f"input file does not exist or is not a file: {source}")
    readings: list[Reading] = []
    seen: set[tuple[datetime, str]] = set()
    metadata: dict[str, tuple[str, float, float]] = {}
    try:
        with source.open(encoding="utf-8-sig", newline="") as handle:
            reader = csv.DictReader(handle, strict=True)
            if not reader.fieldnames:
                raise DatasetError("CSV is empty or has no header row")
            headers = [item.strip() if item else "" for item in reader.fieldnames]
            normalized = [item.casefold() for item in headers]
            if any(not item for item in headers) or len(set(normalized)) != len(headers):
                raise DatasetError("CSV header contains an empty or duplicate column name")
            reader.fieldnames = headers
            missing = [name for name in REQUIRED if name not in headers]
            if missing:
                raise DatasetError("missing required columns: " + ", ".join(missing))
            for line, row in enumerate(reader, start=2):
                if row.get(None) is not None:
                    raise DatasetError(f"row {line}: has more values than the header")
                if not any((value or "").strip() for value in row.values()):
                    continue
                stamp = _parse_time(row.get("timestamp"), line)
                site_id = (row.get("site_id") or "").strip()
                site_type = (row.get("site_type") or "").strip().casefold()
                if not site_id:
                    raise DatasetError(f"row {line}: 'site_id' is required")
                if site_type not in SITE_TYPES:
                    raise DatasetError(
                        f"row {line}: site_type must be one of {', '.join(sorted(SITE_TYPES))}"
                    )
                lat = _bounded(
                    _number(row.get("latitude"), "latitude", line), "latitude", -90, 90, line
                )
                lon = _bounded(
                    _number(row.get("longitude"), "longitude", line), "longitude", -180, 180, line
                )
                air = _bounded(
                    _number(row.get("air_temp_c"), "air_temp_c", line), "air_temp_c", -80, 80, line
                )
                humidity = _bounded(
                    _number(row.get("relative_humidity_pct"), "relative_humidity_pct", line),
                    "relative_humidity_pct", 0, 100, line
                )
                surface = _bounded(
                    _number(row.get("surface_temp_c"), "surface_temp_c", line, True),
                    "surface_temp_c", -80, 120, line
                )
                wind = _bounded(
                    _number(row.get("wind_speed_m_s"), "wind_speed_m_s", line, True),
                    "wind_speed_m_s", 0, 100, line
                )
                key = (stamp, site_id)
                if key in seen:
                    raise DatasetError(
                        f"row {line}: duplicate reading for site '{site_id}' at {stamp.isoformat()}"
                    )
                seen.add(key)
                site_metadata = (site_type, float(lat), float(lon))
                if site_id in metadata and metadata[site_id] != site_metadata:
                    raise DatasetError(
                        f"row {line}: site '{site_id}' changes site type or coordinates"
                    )
                metadata[site_id] = site_metadata
                readings.append(
                    Reading(
                        stamp, site_id, site_type, float(lat), float(lon), float(air),
                        float(humidity), surface, wind
                    )
                )
    except csv.Error as exc:
        raise DatasetError(f"malformed CSV input near physical line {reader.line_num}: {exc}") from exc
    except (OSError, UnicodeError) as exc:
        raise DatasetError(f"could not read '{source}': {exc}") from exc
    if not readings:
        raise DatasetError("dataset contains no readings")
    return readings


def heat_index_c(air_temp_c: float, humidity_pct: float) -> float:
    """Return the NOAA-style heat-index screening estimate in degrees Celsius."""
    if not math.isfinite(air_temp_c) or not -80 <= air_temp_c <= 80:
        raise ValueError("air temperature must be finite and between -80 and 80 C")
    if not math.isfinite(humidity_pct) or not 0 <= humidity_pct <= 100:
        raise ValueError("relative humidity must be finite and between 0 and 100 percent")
    temperature_f = air_temp_c * 9 / 5 + 32
    humidity = humidity_pct
    preliminary = 0.5 * (
        temperature_f + 61 + (temperature_f - 68) * 1.2 + humidity * 0.094
    )
    preliminary = 0.5 * (preliminary + temperature_f)
    if preliminary < 80:
        return (preliminary - 32) * 5 / 9
    result_f = (
        -42.379
        + 2.04901523 * temperature_f
        + 10.14333127 * humidity
        - 0.22475541 * temperature_f * humidity
        - 0.00683783 * temperature_f**2
        - 0.05481717 * humidity**2
        + 0.00122874 * temperature_f**2 * humidity
        + 0.00085282 * temperature_f * humidity**2
        - 0.00000199 * temperature_f**2 * humidity**2
    )
    if humidity < 13 and 80 <= temperature_f <= 112:
        result_f -= ((13 - humidity) / 4) * math.sqrt(
            max(0, (17 - abs(temperature_f - 95)) / 17)
        )
    elif humidity > 85 and 80 <= temperature_f <= 87:
        result_f += ((humidity - 85) / 10) * ((87 - temperature_f) / 5)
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


def analyze_readings(
    readings: list[Reading], reference_site_id: str | None = None
) -> dict[str, object]:
    if not readings:
        raise DatasetError("cannot analyse an empty dataset")
    site_ids = {item.site_id for item in readings}
    if reference_site_id is not None:
        reference_site_id = reference_site_id.strip()
        if not reference_site_id:
            raise DatasetError("reference site ID must not be empty")
        if reference_site_id not in site_ids:
            raise DatasetError(f"reference site '{reference_site_id}' does not exist in the dataset")
        selected_reference = next(item for item in readings if item.site_id == reference_site_id)
        if selected_reference.site_type not in REFERENCE_SITE_TYPES:
            raise DatasetError(
                f"reference site '{reference_site_id}' must have site_type 'rural' or 'reference'"
            )
        reference = [item for item in readings if item.site_id == reference_site_id]
    else:
        reference = [item for item in readings if item.site_type in REFERENCE_SITE_TYPES]

    baseline: dict[datetime, list[float]] = defaultdict(list)
    for item in reference:
        baseline[item.timestamp].append(item.air_temp_c)
    baseline_mean = {stamp: fmean(values) for stamp, values in baseline.items()}
    enriched: list[dict[str, object]] = []
    per_site: dict[str, list[dict[str, object]]] = defaultdict(list)
    risk_counts: Counter[str] = Counter()
    uhi_values: list[float] = []
    uhi_timestamps: set[datetime] = set()
    urban_reading_count = sum(item.site_type == "urban" for item in readings)

    for item in sorted(readings, key=lambda value: (value.timestamp, value.site_id)):
        heat = heat_index_c(item.air_temp_c, item.relative_humidity_pct)
        uhi = (
            item.air_temp_c - baseline_mean[item.timestamp]
            if item.site_type == "urban" and item.timestamp in baseline_mean
            else None
        )
        if uhi is not None:
            uhi_values.append(uhi)
            uhi_timestamps.add(item.timestamp)
        row: dict[str, object] = {
            "timestamp": item.timestamp.isoformat().replace("+00:00", "Z"),
            "site_id": item.site_id,
            "site_type": item.site_type,
            "latitude": item.latitude,
            "longitude": item.longitude,
            "air_temp_c": item.air_temp_c,
            "relative_humidity_pct": item.relative_humidity_pct,
            "surface_temp_c": item.surface_temp_c,
            "wind_speed_m_s": item.wind_speed_m_s,
            "heat_index_c": heat,
            "heat_risk": heat_risk(heat),
            "surface_air_delta_c": (
                item.surface_temp_c - item.air_temp_c
                if item.surface_temp_c is not None else None
            ),
            "urban_heat_island_delta_c": uhi,
        }
        enriched.append(row)
        per_site[item.site_id].append(row)
        risk_counts[str(row["heat_risk"])] += 1

    site_summary: list[dict[str, object]] = []
    for site_id, rows in sorted(per_site.items()):
        def values(key: str) -> list[float]:
            return [float(row[key]) for row in rows if row[key] is not None]

        site_summary.append({
            "site_id": site_id,
            "site_type": rows[0]["site_type"],
            "latitude": rows[0]["latitude"],
            "longitude": rows[0]["longitude"],
            "reading_count": len(rows),
            "mean_air_temp_c": round(fmean(values("air_temp_c")), 3),
            "max_air_temp_c": round(max(values("air_temp_c")), 3),
            "mean_heat_index_c": round(fmean(values("heat_index_c")), 3),
            "max_heat_index_c": round(max(values("heat_index_c")), 3),
            "mean_surface_temp_c": (
                round(fmean(values("surface_temp_c")), 3) if values("surface_temp_c") else None
            ),
            "mean_surface_air_delta_c": (
                round(fmean(values("surface_air_delta_c")), 3)
                if values("surface_air_delta_c") else None
            ),
            "mean_urban_heat_island_delta_c": (
                round(fmean(values("urban_heat_island_delta_c")), 3)
                if values("urban_heat_island_delta_c") else None
            ),
            "max_heat_risk": max(
                (str(row["heat_risk"]) for row in rows), key=RISK_LEVELS.index
            ),
        })

    matched_urban_count = len(uhi_values)
    summary: dict[str, object] = {
        "project": "UTENS",
        "analysis_version": VERSION,
        "total_readings": len(readings),
        "site_count": len(site_ids),
        "start_timestamp": enriched[0]["timestamp"],
        "end_timestamp": enriched[-1]["timestamp"],
        "mean_air_temperature_c": round(fmean(item.air_temp_c for item in readings), 3),
        "max_air_temperature_c": round(max(item.air_temp_c for item in readings), 3),
        "mean_heat_index_c": round(fmean(float(row["heat_index_c"]) for row in enriched), 3),
        "max_heat_index_c": round(max(float(row["heat_index_c"]) for row in enriched), 3),
        "heat_risk_counts": {label: risk_counts[label] for label in RISK_LEVELS},
        "reference_mode": "explicit_site" if reference_site_id is not None else "rural_or_reference_sites",
        "reference_site_id": reference_site_id,
        "reference_site_ids": sorted({item.site_id for item in reference}),
        "reference_site_count": len({item.site_id for item in reference}),
        "urban_reading_count": urban_reading_count,
        "uhi_matched_urban_readings": matched_urban_count,
        "uhi_unmatched_urban_readings": urban_reading_count - matched_urban_count,
        "uhi_matching_timestamp_count": len(uhi_timestamps),
        "uhi_matching_coverage_pct": (
            round(matched_urban_count * 100.0 / urban_reading_count, 3)
            if urban_reading_count else None
        ),
        "mean_urban_heat_island_intensity_c": (
            round(fmean(uhi_values), 3) if uhi_values else None
        ),
        "max_urban_heat_island_intensity_c": round(max(uhi_values), 3) if uhi_values else None,
        "uhi_method": (
            "Urban air temperature minus mean rural/reference air temperature at the same "
            "timestamp; no interpolation."
        ),
        "heat_index_note": "NOAA-style screening estimate, not an official local warning.",
    }
    return {
        "summary": summary,
        "enriched_readings": enriched,
        "site_summary": site_summary,
    }


def write_reports(
    result: dict[str, object], output_dir: str | Path
) -> tuple[Path, Path, Path]:
    target = Path(output_dir).expanduser()
    target.mkdir(parents=True, exist_ok=True)
    destinations = (
        target / "enriched_readings.csv",
        target / "site_summary.csv",
        target / "summary.json",
    )

    def atomic_write(destination: Path, writer) -> None:
        temporary_name = None
        try:
            with tempfile.NamedTemporaryFile(
                "w", encoding="utf-8", newline="", dir=target,
                prefix=destination.name + ".", suffix=".tmp", delete=False
            ) as handle:
                temporary_name = handle.name
                writer(handle)
            os.replace(temporary_name, destination)
        finally:
            if temporary_name and os.path.exists(temporary_name):
                os.unlink(temporary_name)

    for destination, key in zip(destinations[:2], ("enriched_readings", "site_summary")):
        rows = result[key]
        if not isinstance(rows, list) or not rows:
            raise DatasetError(f"cannot write empty or invalid report: {key}")

        def write_csv(handle, report_rows=rows):
            writer = csv.DictWriter(handle, fieldnames=list(report_rows[0]))
            writer.writeheader()
            writer.writerows(report_rows)

        atomic_write(destination, write_csv)

    summary = result["summary"]
    if not isinstance(summary, dict):
        raise DatasetError("summary report is missing or invalid")

    def write_json(handle):
        json.dump(summary, handle, indent=2, ensure_ascii=False, allow_nan=False)
        handle.write("\n")

    atomic_write(destinations[2], write_json)
    return destinations


def sha256_file(path: str | Path) -> str:
    """Return the SHA-256 digest of a file without loading it all into memory."""
    digest = hashlib.sha256()
    with Path(path).expanduser().open("rb") as handle:
        for chunk in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description="Validate and analyse urban thermal observation CSV files."
    )
    parser.add_argument("--version", action="version", version=f"UTENS {VERSION}")
    commands = parser.add_subparsers(dest="command", required=True)
    validate = commands.add_parser("validate", help="validate a CSV dataset")
    validate.add_argument("input", type=Path)
    analyse = commands.add_parser("analyze", help="analyse data and export reports")
    analyse.add_argument("input", type=Path)
    analyse.add_argument("--output-dir", default=os.getenv("UTENS_OUTPUT_DIR", "reports"))
    analyse.add_argument(
        "--reference-site-id", default=os.getenv("UTENS_REFERENCE_SITE_ID") or None
    )
    args = parser.parse_args(argv)
    try:
        readings = read_dataset(args.input)
        if args.command == "validate":
            print(
                f"Valid dataset: {len(readings)} readings across "
                f"{len({item.site_id for item in readings})} sites."
            )
            return 0
        result = analyze_readings(readings, args.reference_site_id)
        result["summary"]["input_sha256"] = sha256_file(args.input)
        result["summary"]["input_size_bytes"] = args.input.stat().st_size
        paths = write_reports(result, args.output_dir)
        summary = result["summary"]
        print(f"Analysis complete: {summary['total_readings']} readings, {summary['site_count']} sites.")
        if summary["mean_urban_heat_island_intensity_c"] is None:
            print("UHI comparison unavailable: no matching urban/reference timestamps.")
        else:
            coverage = summary["uhi_matching_coverage_pct"]
            print(
                f"Mean matched UHI intensity: "
                f"{summary['mean_urban_heat_island_intensity_c']:.3f} C "
                f"({coverage:.1f}% of urban readings matched)."
            )
        for path in paths:
            print(f"Wrote: {path}")
        return 0
    except (DatasetError, OSError, ValueError) as exc:
        print(f"Error: {exc}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
