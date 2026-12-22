# UTENS: Urban Thermal Environment Intelligence System

UTENS 2.2.0 is a local-first urban thermal observation toolkit with a validated CSV analysis CLI and an authenticated sensor-ingestion API. It calculates a NOAA-style heat-index screening estimate, compares urban air temperatures with rural/reference observations at matching timestamps, stores incoming sensor readings, and exports reproducible CSV/JSON reports.

The project provides two workflows:

- **Analysis CLI:** standard-library Python for CSV validation, thermal calculations, UHI comparisons, and reports.
- **Sensor API:** FastAPI service for registering sensors, receiving measurements, and querying stored observations. SQLite is the local default; PostgreSQL is supported.

UTENS analyses supplied measurements. It is not a live weather forecast, official heat-warning service, or medical/occupational exposure assessment.

## Features

- Strict CSV validation for timestamps, coordinates, measurement ranges, duplicates, and stable site metadata.
- Heat-index screening estimates and five broad screening bands.
- Urban heat-island deltas against rural/reference readings at identical timestamps. No interpolation.
- Enriched readings CSV, per-site summary CSV, and dataset summary JSON.
- Source CSV SHA-256 fingerprint and input byte size in the summary.
- Authenticated sensor registration and activation/deactivation.
- Validated sensor measurement ingestion, UTC timestamp normalization, duplicate protection, and derived heat-index fields.
- Paginated sensor and reading queries with time filters.
- Time-bounded inverse-distance-weighted (IDW) heat surfaces from active sensor readings, including source provenance, bounds, and method limitations.
- Responsive local operations dashboard for device registration/status, observation entry, coordinate plotting, time-bounded IDW thermal surfaces, and heat-index history.
- Self-hosted Docker Compose deployment with PostgreSQL 18, persistent storage, health checks, non-root API container, and loopback-only host port.
- SQLite local persistence and PostgreSQL support through SQLAlchemy and Psycopg.
- Alembic database schema migrations.
- CLI, API, SQLite, PostgreSQL 18, and C++17 CI checks.

## Requirements

- Python 3.11 or newer.
- CMake 3.20+ and a C++17 compiler for the optional standalone calculator.
- SQLite is included with supported Python builds.
- PostgreSQL 10+ when using the PostgreSQL backend. CI integration tests use PostgreSQL 18.

## Setup

### Windows PowerShell

From the repository root:

~~~powershell
py -3.11 -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install --upgrade pip
pip install -r requirements.txt
~~~

Generate an API key for the current shell. Do not commit this value:

~~~powershell
$env:UTENS_API_KEY = (python -c "import secrets; print(secrets.token_urlsafe(48))")
~~~

The default database is SQLite at ./var/utens.db. Apply the database migration, then start the API:

~~~powershell
alembic upgrade head
python -m uvicorn api.main:app --host 127.0.0.1 --port 8080
~~~

Open http://127.0.0.1:8080/docs for interactive API documentation.

### Linux and macOS

~~~bash
python3.11 -m venv .venv
source .venv/bin/activate
python -m pip install --upgrade pip
pip install -r requirements.txt
export UTENS_API_KEY="$(python -c 'import secrets; print(secrets.token_urlsafe(48))')"
alembic upgrade head
python -m uvicorn api.main:app --host 127.0.0.1 --port 8080
~~~

The application does not load .env files automatically. Export variables in the process environment or configure them through your deployment secret manager.

## Configuration

| Variable | Default | Purpose |
|---|---|---|
| UTENS_DATABASE_URL | sqlite:///./var/utens.db | SQLAlchemy database URL |
| UTENS_API_KEY | Not set | Shared API key. Required for all /api/v1 endpoints; minimum 32 characters |
| UTENS_MAX_PAGE_SIZE | 100 | Maximum page size, from 1 to 1000 |
| UTENS_MAX_BODY_BYTES | 65536 | Maximum request body length, from 1024 to 1048576 bytes |
| UTENS_OUTPUT_DIR | reports | Default CLI report directory |
| UTENS_REFERENCE_SITE_ID | Not set | Optional exact rural/reference site for CSV UHI comparisons |

.env.example lists all supported variables. It contains no usable credentials.

### PostgreSQL

Create the database and a least-privilege application role in PostgreSQL, then set the database URL in the application environment. Example format:

~~~text
postgresql+psycopg://utens_user:YOUR_PASSWORD@db-host:5432/utens
~~~

URL-encode reserved characters in credentials. Store passwords in a secret manager or protected process environment, not in source control. Apply schema changes before starting an application version that requires them:

~~~bash
alembic upgrade head
~~~

The default SQLite database is stored in var/utens.db. Back it up using a consistent database backup method. Do not copy a live SQLite database while it is being written.

## Sensor API

All /api/v1 endpoints require the X-API-Key header. The health and readiness endpoints are intentionally public.

| Method | Endpoint | Purpose |
|---|---|---|
| GET | /dashboard | Browser dashboard (HTML) |
| GET | /static/* | Dashboard CSS and JavaScript assets |
| GET | /healthz | Process liveness |
| GET | /readyz | Database readiness |
| POST | /api/v1/sensors | Register a sensor |
| GET | /api/v1/sensors | List registered sensors |
| PATCH | /api/v1/sensors/{sensor_id} | Activate or deactivate a sensor |
| POST | /api/v1/readings | Ingest one observation |
| POST | /api/v1/readings/bulk | Atomically ingest 1-100 observations |
| GET | /api/v1/readings | Query stored observations |
| GET | /api/v1/heatmap | Interpolate a time-bounded thermal surface from active sensors |

### Register a sensor

~~~http
POST /api/v1/sensors
X-API-Key: YOUR_API_KEY
Content-Type: application/json
~~~

~~~json
{
  "sensor_id": "lucknow-roof-01",
  "display_name": "Roof station 01",
  "site_type": "urban",
  "latitude": 26.8500,
  "longitude": 80.9500
}
~~~

Sensor IDs are 1-64 characters and may contain letters, digits, dot, underscore, colon, and hyphen. Site type must be urban, suburban, rural, or reference. Coordinates are validated. Sensor IDs are unique; attempting to register an existing ID returns HTTP 409.

### Ingest a reading

~~~http
POST /api/v1/readings
X-API-Key: YOUR_API_KEY
Content-Type: application/json
~~~

~~~json
{
  "sensor_id": "lucknow-roof-01",
  "observed_at": "2026-06-01T14:00:00+05:30",
  "air_temp_c": 38.0,
  "relative_humidity_pct": 60.0,
  "surface_temp_c": 54.0,
  "wind_speed_m_s": 1.5
}
~~~

The sensor must already be registered and active. The server normalizes timestamps to UTC, calculates heat index and screening band, and stores the result. A sensor can submit only one reading at a given normalized timestamp. Duplicate readings return HTTP 409. Measurements outside supported ranges or timestamps without an offset return HTTP 422.

The single-reading endpoint remains available for individual device messages. For batch uploads, POST to /api/v1/readings/bulk with a JSON object containing a readings array. A batch may contain 1-100 readings. All referenced sensors must exist and be active. Timestamps are normalized to UTC before duplicate checks. If a sensor is unknown/inactive, if the request repeats a sensor/timestamp pair, or if a row conflicts with an existing reading, the complete batch is rejected and no partial rows are stored. The batch is one database transaction. The overall request body is also subject to UTENS_MAX_BODY_BYTES. Device authentication currently uses a shared API key; per-device credentials and signed payloads remain future hardening work.



### Spatial heat surface

~~~text
GET /api/v1/heatmap?at=2026-06-01T14:30:00+05:30&window_minutes=60&resolution=16&power=2
~~~

Add the X-API-Key header. The request requires a timezone-aware as-of timestamp. UTENS selects the latest observation for each active sensor inside the lookback window; at least three contributing sensors are required. The resolution is bounded from 4 to 40 grid cells per side, and the IDW power is bounded from 1 to 4. The response includes source sensor readings, the output grid, geographic bounds, interpolated minimum/maximum, and the method/limitation notes.

The dashboard requests this endpoint using the latest loaded reading as its default as-of time. Operators can change the as-of time and 15-minute to 6-hour lookback window. The plotted grid is a local coordinate surface, not a basemap or a forecast. IDW values are estimates between source points; they are not additional sensor readings, official heat alerts, or evidence of conditions where no sensor coverage exists.

### Bulk ingestion

~~~http
POST /api/v1/readings/bulk
X-API-Key: YOUR_API_KEY
Content-Type: application/json
~~~

~~~json
{
  "readings": [
    {
      "sensor_id": "lucknow-roof-01",
      "observed_at": "2026-06-01T14:00:00+05:30",
      "air_temp_c": 38.0,
      "relative_humidity_pct": 60.0,
      "surface_temp_c": 54.0,
      "wind_speed_m_s": 1.5
    },
    {
      "sensor_id": "lucknow-roof-01",
      "observed_at": "2026-06-01T14:05:00+05:30",
      "air_temp_c": 38.4,
      "relative_humidity_pct": 61.0
    }
  ]
}
~~~

The response contains accepted_count and an items array with the stored readings and calculated heat-index results. The batch limit is 100 readings, subject to the configured overall request-body size limit. Batch validation and persistence are atomic: all sensor IDs must be registered and active, timestamps must be offset-aware, and duplicate sensor/timestamp pairs are rejected before insert. A uniqueness conflict against existing data rolls back the whole transaction and returns HTTP 409.

### Query readings

~~~text
GET /api/v1/readings?sensor_id=lucknow-roof-01&since=2026-06-01T00:00:00Z&until=2026-06-02T00:00:00Z&limit=100&offset=0
~~~

Add X-API-Key to the request. Results are ordered newest first. Limit is bounded by UTENS_MAX_PAGE_SIZE; offset must be non-negative. Time filters must include a timezone offset. The response includes total and the requested page.

### Sensor activation

Send PATCH /api/v1/sensors/lucknow-roof-01 with JSON body {"is_active": false} to stop further ingestion without deleting its history. Reactivate it with {"is_active": true}.


### Browser dashboard

Start the API, then open http://127.0.0.1:8080/dashboard. The page connects to the same-origin API after you enter UTENS_API_KEY. It supports sensor registration and activation, manual observation submission, sensor-coordinate plotting, heat-index trend viewing, and filtered reading history. The key is held in page memory only and is not written to browser storage. The coordinate plot uses registered latitude/longitude and does not load third-party map tiles. All data operations still use the authenticated API.

## CSV analysis CLI

The CSV workflow remains independently usable.

Required columns:

| Column | Meaning | Accepted values |
|---|---|---|
| timestamp | Observation time | ISO 8601 with timezone, e.g. 2026-06-01T14:00:00+05:30 |
| site_id | Stable sensor/site identifier | Non-empty text |
| site_type | Site classification | urban, suburban, rural, or reference |
| latitude | Latitude in decimal degrees | -90 to 90 |
| longitude | Longitude in decimal degrees | -180 to 180 |
| air_temp_c | Air temperature in Celsius | -80 to 80 |
| relative_humidity_pct | Relative humidity percentage | 0 to 100 |

Optional columns are surface_temp_c (-80 to 120 C) and wind_speed_m_s (0 to 100 m/s). Empty optional values are allowed. A site's type and coordinates must remain stable between readings. A site may have at most one reading per normalized timestamp. CSV parsing is strict; unknown extra columns are ignored.

A sample file is available at data/sample_readings.csv. Its values are synthetic demonstration data, not field measurements.

Validate an input file:

~~~bash
python main.py validate data/sample_readings.csv
~~~

Analyse the sample data:

~~~bash
python main.py analyze data/sample_readings.csv --output-dir reports
~~~

Use one exact rural/reference site as the UHI baseline:

~~~bash
python main.py analyze data/sample_readings.csv --output-dir reports --reference-site-id rural-reference
~~~

The analysis command writes:
- enriched_readings.csv: each observation with heat index, screening band, surface-minus-air difference, and matched UHI delta.
- site_summary.csv: reading counts and mean/maximum temperature metrics per site.
- summary.json: dataset metrics, screening counts, reference-site IDs, UHI coverage, source CSV SHA-256, input byte size, and method notes.

Existing report files are atomically replaced by a new run.

## C++ calculator

~~~bash
cmake -S . -B build -DCMAKE_BUILD_TYPE=Release
cmake --build build --parallel
./build/utens-heat-index --air-temp-c 38 --humidity-pct 60
~~~

On Windows, run build/utens-heat-index.exe after building. Use --help for command syntax. Invalid, non-finite, duplicate, or out-of-range inputs return a non-zero exit code. Successful output is one JSON object.

## Architecture

~~~text
main.py
  └── CSV validation, analysis orchestration, and report generation
utens_thermal.py
  └── Shared heat-index and heat-risk calculations
api/
  ├── config.py       Runtime settings
  ├── database.py     SQLAlchemy engine and sessions
  ├── models.py       Sensor and observation tables
  ├── schemas.py      API input/output validation
  └── main.py         Authenticated FastAPI routes
migrations/
  └── versions/       Alembic schema history
main.cpp
  └── C++17 standalone heat-index calculator
tests/
  ├── test_utens.py   CSV, thermal, and CLI tests
  └── test_api.py     API, persistence, auth, and validation tests
~~~

## Tests and CI

Install dependencies first, then run:

~~~bash
python -W error -m unittest discover -s tests -v
~~~

Run schema migrations and sample CLI commands:

~~~bash
alembic upgrade head
python main.py validate data/sample_readings.csv
python main.py analyze data/sample_readings.csv --output-dir build/reports
~~~

Run the C++ build and test suite:

~~~bash
cmake -S . -B build
cmake --build build --parallel
ctest --test-dir build --output-on-failure
~~~

GitHub Actions checks the CLI/API tests on SQLite, applies migrations, checks for migration drift on SQLite and PostgreSQL 18, repeats the API tests against PostgreSQL 18, validates dashboard JavaScript syntax, builds and starts the Docker Compose stack, smoke-tests readiness/dashboard/authentication, and builds/tests the C++ calculator. The verified suite runs 55 Python tests on SQLite (28 CLI/analysis and 27 API tests), repeats all 27 API tests on PostgreSQL 18, and passes 5 CTest checks.

## Deployment and security

UTENS is self-hosted. No cloud service or hosted URL is configured by this repository.

- Keep the API bound to loopback unless it is placed behind a trusted reverse proxy.
- Use HTTPS for network access. Do not send the shared API key over public plain HTTP.
- Use a secret manager for UTENS_API_KEY and database credentials. Never commit real keys or passwords.
- Use a dedicated database role with only the required table permissions.
- Back up PostgreSQL or SQLite consistently and test restore procedures.
- Run alembic upgrade head before starting a version that requires a new schema.
- Configure request rate limiting and network allowlists at the reverse proxy/firewall. The application limits request-body size and page size but does not implement IP/device rate limiting.
- The shared API key is a first operational control, not a complete device identity system. Use per-device credentials or signed payloads before connecting devices on an untrusted network.


## Docker Compose deployment

The repository includes a local self-hosted Compose stack with PostgreSQL 18 and the API. PostgreSQL data is stored in a named Docker volume. The API runs as a non-root user, applies Alembic migrations before starting, and binds to 127.0.0.1 on the host. The database port is not published to the host.

### Windows PowerShell

~~~powershell
Copy-Item .env.example .env
$apiKey = python -c "import secrets; print(secrets.token_urlsafe(48))"
$dbPassword = python -c "import secrets; print(secrets.token_hex(24))"
$envLines = Get-Content .env
$envLines = $envLines | ForEach-Object {
    if ($_ -match '^UTENS_API_KEY=') { "UTENS_API_KEY=$apiKey" }
    elseif ($_ -match '^POSTGRES_PASSWORD=') { "POSTGRES_PASSWORD=$dbPassword" }
    else { $_ }
}
$envLines | Set-Content .env
docker compose config --quiet
docker compose up --build -d
~~~

Open http://127.0.0.1:8080/dashboard and enter the generated API key.

### Linux and macOS

~~~bash
cp .env.example .env
export API_KEY="$(python3 -c 'import secrets; print(secrets.token_urlsafe(48))')"
export DB_PASSWORD="$(python3 -c 'import secrets; print(secrets.token_hex(24))')"
python3 -c 'from pathlib import Path; import os; p=Path(".env"); s=p.read_text(); s=s.replace("UTENS_API_KEY=", "UTENS_API_KEY="+os.environ["API_KEY"]).replace("POSTGRES_PASSWORD=", "POSTGRES_PASSWORD="+os.environ["DB_PASSWORD"]); p.write_text(s)'
docker compose config --quiet
docker compose up --build -d
~~~

Open http://127.0.0.1:8080/dashboard and enter the API key stored in the ignored local .env file.

Useful lifecycle commands:

~~~bash
docker compose ps
docker compose logs -f api
docker compose logs -f postgres
docker compose down
~~~

The down command stops containers but preserves the named database volume. Do not use the volume-removal option unless you intentionally want to delete the sensor registry and observation history. Back up the database volume before upgrades or migrations. This is a self-hosted local stack, not a managed public deployment. Keep the API on loopback unless a properly configured HTTPS reverse proxy, network access control, and rate limiting are in place.

## Method and limitations

- Heat index is an estimate derived from air temperature and relative humidity. It does not account for direct solar load, clothing, workload, acclimatization, individual health, or every local microclimate factor.
- Risk labels are broad screening bands, not government-issued heat alerts, occupational safety determinations, or medical advice.
- UHI delta is urban air temperature minus mean rural/reference air temperature at exactly the same timestamp. No interpolation is performed.
- Surface temperature is kept separate from air temperature and is not substituted in the heat-index calculation.
- Sensor readings are assumed to have correct units and timestamps. Field calibration, sensor drift detection, firmware/device identity, and live external weather integrations are not implemented yet.
- Synthetic sample data must not be interpreted as actual local heat conditions.

## Troubleshooting

- **API returns 503 for API-key configuration:** set UTENS_API_KEY to a random secret with at least 32 characters.
- **API returns 401:** pass the correct X-API-Key header.
- **API returns 503 for readiness:** confirm the database is reachable and the connection URL is correct.
- **API reports missing tables:** run alembic upgrade head against the same UTENS_DATABASE_URL used by the API.
- **Duplicate reading returns 409:** a reading for the same sensor and normalized timestamp already exists.
- **Inactive sensor returns 409:** activate the sensor with the PATCH endpoint before ingesting readings.
- **CSV timestamp timezone error:** add Z or an explicit UTC offset such as +05:30.
- **No UHI values:** include rural/reference readings at the same timestamps as urban readings. UTENS does not interpolate.
- **CMake/compiler error:** confirm CMake 3.20+ and a working C++17 compiler are installed.
- **Python command not found:** install Python 3.11+ and ensure it is available on PATH.

## Project records

See PLAN.md, PROGRESS.md, and CHANGELOG.md for scope, milestones, and release notes.
