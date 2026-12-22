# UTENS: Urban Thermal Environment Intelligence System

UTENS is a reproducible command-line toolkit for analysing urban thermal observations. It validates timestamped site readings, calculates a NOAA-style heat-index screening estimate, compares urban air temperatures with rural/reference observations recorded at the same time, and writes CSV and JSON reports.

The main data workflow uses only the Python standard library. A separate C++17 executable provides a standalone heat-index calculator. UTENS analyses supplied observations; it does not claim to be a live sensor network, forecast, or official heat-warning service.

## Features

- Strict CSV validation for timezone-aware timestamps, coordinate and measurement ranges, duplicate observations, and stable site metadata.
- Heat-index estimates from air temperature and relative humidity, with five clearly named screening bands.
- Urban heat-island (UHI) deltas against rural/reference observations at identical timestamps. Missing timestamps are not interpolated.
- Three machine-readable outputs: enriched readings, per-site summary, and dataset summary.
- Standalone C++17 heat-index calculator with input validation and JSON output.
- Automated Python unit/integration/CLI tests, CTest checks, and GitHub Actions CI.
- No runtime Python packages, external API credentials, paid services, or hosted backend.

## Requirements

- Python 3.10 or newer.
- CMake 3.20 or newer and a C++17 compiler for the optional C++ calculator.
- GitHub Actions is optional and runs checks on pushes and pull requests to `main`.

## Input CSV schema

Required columns:

| Column | Meaning | Accepted values |
|---|---|---|
| `timestamp` | Observation time | ISO 8601 with timezone, such as `2026-06-01T14:00:00+05:30` |
| `site_id` | Stable sensor/site identifier | Non-empty text |
| `site_type` | Site classification | `urban`, `suburban`, `rural`, or `reference` |
| `latitude` | Latitude in decimal degrees | -90 to 90 |
| `longitude` | Longitude in decimal degrees | -180 to 180 |
| `air_temp_c` | Air temperature in Celsius | -80 to 80 |
| `relative_humidity_pct` | Relative humidity percentage | 0 to 100 |

Optional columns are `surface_temp_c` (-80 to 120 C) and `wind_speed_m_s` (0 to 100 m/s). Empty optional values are allowed. A site's type and coordinates must remain stable between readings. A site may have at most one reading per normalized timestamp. The timestamp must include an offset; accepted timestamps are normalized to UTC during analysis. Unknown extra columns are ignored. CSV quoting is parsed in strict mode so malformed quoted records return a validation error.

A sample file is available at `data/sample_readings.csv`. The bundled values are synthetic demonstration data, not field measurements, and must not be treated as evidence of actual local heat conditions.

## Setup

No package installation is required. From the repository root:

```bash
python --version
python main.py --version
```

## Usage

Validate an input file without generating reports:

```bash
python main.py validate data/sample_readings.csv
```

Analyse the sample data:

```bash
python main.py analyze data/sample_readings.csv --output-dir reports
```

Use one exact rural/reference site as the reference baseline:

```bash
python main.py analyze data/sample_readings.csv --output-dir reports --reference-site-id rural-reference
```

The analysis command writes:

- `enriched_readings.csv`: each input reading with heat index, screening band, surface-minus-air difference, and matched UHI delta.
- `site_summary.csv`: reading counts and mean/maximum temperature metrics per site.
- `summary.json`: dataset-wide metrics, screening counts, reference-site IDs, matched/unmatched urban-reading counts, matched timestamp count, UHI coverage percentage, the input file SHA-256 fingerprint, input byte size, and method notes.

The output directory is created when needed. Existing files with these three report names are atomically replaced by a new run; copy any reports you need before rerunning. The SHA-256 value is calculated from the raw input bytes, so the report can be tied to the exact CSV content without storing its local path.

## C++ calculator

Build and run the standalone calculator:

```bash
cmake -S . -B build -DCMAKE_BUILD_TYPE=Release
cmake --build build --parallel
./build/utens-heat-index --air-temp-c 38 --humidity-pct 60
```

On Windows, run `build/utens-heat-index.exe` after building. Use `--help` for command syntax. Invalid, non-finite, or out-of-range inputs return a non-zero exit code. Successful output is one JSON object on standard output.

## Configuration

The following optional process environment variables set defaults for the Python CLI:

- `UTENS_OUTPUT_DIR`: default report directory; defaults to `reports`.
- `UTENS_REFERENCE_SITE_ID`: exact site ID used as the UHI reference. The selected site must have site_type rural or reference. When omitted, all observations with either type form the baseline.

`.env.example` lists these variables for reference. UTENS does not parse `.env` files automatically; export variables in your shell or CI environment. Explicit command-line options take precedence.

## Architecture

```text
main.py
  ├── CSV schema and input validation
  ├── heat-index calculation and screening bands
  ├── timestamp-matched urban/reference comparison
  └── atomic CSV and JSON report writers

main.cpp
  └── C++17 standalone heat-index calculator

tests/test_utens.py
  └── Python unit, integration, and CLI tests
```

The Python application is intentionally a single-file standard-library CLI to keep installation and maintenance simple. `main.cpp` is an independent calculator rather than a native extension or dependency of the Python workflow.

## Tests and CI

Run the Python unit, integration, and command-line tests:

```bash
python -m unittest discover -s tests -v
```

Run the sample validation and analysis:

```bash
python main.py validate data/sample_readings.csv
python main.py analyze data/sample_readings.csv --output-dir build/reports
```

Run the C++ build and CTest suite:

```bash
cmake -S . -B build
cmake --build build --parallel
ctest --test-dir build --output-on-failure
```

The GitHub Actions workflow runs the Python tests, validates and analyses sample data, and builds/tests the C++ calculator on pushes and pull requests to main. The current suite includes 28 Python tests and 5 CTest checks.

## Deployment

UTENS is a local/CI data-processing application. The repository contains no web server, cloud infrastructure, container configuration, or production hosting target, and the tool does not fetch live weather data. Run it on a controlled workstation or scheduled compute host with access to the observation CSV files. Store generated reports in an access-controlled location appropriate for the data. No credentials are required by the application. No hosted URL is applicable to this CLI project.

## Method and limitations

- Heat index is an estimate derived from air temperature and relative humidity. It does not account for direct solar load, clothing, workload, acclimatization, individual health, or every local microclimate factor.
- Risk labels are broad screening bands, not government-issued heat alerts, occupational safety determinations, or medical advice. The thresholds approximate commonly used heat-index bands. Consult responsible meteorological and public-health authorities for operational decisions.
- UHI delta is calculated as urban air temperature minus the mean rural/reference air temperature at exactly the same timestamp. If no reference reading exists at that timestamp, the delta is left blank rather than interpolated.
- Surface temperature is kept separate from air temperature. It is not used as a substitute for air temperature in the heat-index calculation.
- Results depend on sensor calibration, siting, timestamp quality, units, and representative reference locations. Validate source measurements before relying on outputs.

## Troubleshooting

- **Missing column:** check the required column names in the schema table. Column names are case-sensitive.
- **Timestamp timezone error:** add `Z` or an explicit UTC offset such as `+05:30`.
- **Duplicate observation:** remove or reconcile duplicate rows for the same site and timestamp.
- **Site metadata changes:** use a consistent site ID, site type, and coordinate pair for each physical site.
- **No UHI values:** include rural or reference readings at the same timestamps as urban readings, or pass --reference-site-id for one rural/reference site. UTENS does not interpolate between timestamps.
- **CMake/compiler error:** confirm CMake 3.20+ and a working C++17 compiler are installed.
- **Python command not found:** install Python 3.10+ and ensure it is available on your shell PATH.

## Project records

See [PLAN.md](PLAN.md), [PROGRESS.md](PROGRESS.md), and [CHANGELOG.md](CHANGELOG.md) for scope, verification status, and release notes.
