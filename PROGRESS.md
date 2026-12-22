# UTENS progress

## Starting state

- Original default branch: main.
- Original baseline commit: 54fad0abbb312443551fb3fdcf8c56236b8951ea.
- Original project was a placeholder CLI/C++ starter with no tests or CI.
- Backup branch backup-before-agent remains pinned to the original commit.

## Completed in version 2.2.0

- [x] Retained the independent CSV analysis CLI and C++17 calculator.
- [x] Added authenticated FastAPI sensor registration, activation/deactivation, single and bulk observation ingestion, and history queries.
- [x] Added SQLAlchemy persistence with SQLite and PostgreSQL 18 support, Alembic migrations, and migration-drift checks.
- [x] Added API-key authentication with constant-time comparison and fail-closed configuration.
- [x] Added strict validation for sensor IDs, coordinates, measurements, timestamps, page limits, request-body size, and batch size.
- [x] Normalized timestamps to UTC and prevented duplicate observations per sensor/timestamp.
- [x] Added atomic bulk ingestion for up to 100 readings, with all-or-nothing transaction behavior.
- [x] Added a responsive browser dashboard at /dashboard with registration, sensor status, observation entry, history filters, coordinate plotting, and heat-index trend.
- [x] Added a time-bounded spatial IDW endpoint that selects the latest reading per active sensor within the requested lookback window.
- [x] Added IDW grid metadata, source readings, geographic bounds, bounded resolution/power, and explicit method limitations.
- [x] Added dashboard controls for as-of time and lookback window plus a heat-surface renderer with source markers.
- [x] Added standalone spatial interpolation tests and API tests for recent/stale/inactive sensors, timezone validation, and future-time rejection.
- [x] Added Dockerfile and Docker Compose stack with PostgreSQL 18, persistent volume, non-root API container, database health dependency, and loopback-only API port.
- [x] Added Docker CI for Compose configuration, API image build, container startup, readiness, dashboard, and authentication smoke tests.
- [x] Updated README, PLAN, CHANGELOG, and PROGRESS documentation for 2.2.0.

## Previous verified CI baseline (2.1.0)

- Workflow run 51094853960 passed all four jobs.
- SQLite: 55 Python tests passed (28 CLI/analysis and 27 API tests).
- PostgreSQL 18: 27 API tests passed; migration and Alembic drift check passed.
- C++17: build and all 5 CTest checks passed.
- Docker: Compose validation and API image build passed; live stack smoke-tested readiness, dashboard, unauthenticated 401, and authenticated sensor listing.

## Current 2.2.0 verification

- [ ] Confirm current CI passes on SQLite and PostgreSQL 18 after the spatial endpoint and tests.
- [ ] Confirm dashboard JavaScript syntax and IDW heat-surface display logic.
- [ ] Confirm Docker Compose and C++ CI remain green.
- [ ] Record exact test totals and final CI run here.

## Spatial analytics implementation

- Added api/spatial.py with bounded inverse-distance-weighted interpolation using a local equirectangular distance approximation for small urban extents.
- Added authenticated GET /api/v1/heatmap with a required timezone-aware as-of time, 1-1440 minute lookback, 4-40 resolution, and IDW power 1-4.
- Selects the latest reading per active sensor in the requested window; rejects fewer than three active sensor samples.
- Returns source sensor readings, grid values, coordinates, bounds, extrema, and method/limitation notes.
- Dashboard adds as-of and lookback controls and plots the estimated grid separately from measured sensor markers.

## Remaining items and boundaries

- [ ] Create backup/release Git tags. The connected GitHub toolset does not expose tag or release creation. The initial commit remains protected by backup-before-agent.
- [ ] A local fresh git clone remains blocked by DNS in this execution environment. GitHub Actions performs fresh repository checkouts and verifies the source.
- Future M6: basemap-backed maps, spatial cross-validation, per-device identity/signatures, distributed rate limiting, real sensor drivers, calibration/drift monitoring, forecasting, and optional secured hosted deployment.

## Operational limits

- No physical sensor has been connected and no field measurement dataset has been supplied. Sample observations remain synthetic.
- The API accepts one or up to 100 readings per request. It currently uses a shared key rather than per-device credentials or signed telemetry.
- The coordinate plot is a relative latitude/longitude plot. The IDW heat surface is an estimate, not a basemap, measured surface, forecast, or official heat warning.
- IDW uses a local equirectangular distance approximation intended for small urban areas and needs at least three active sensors with recent data.
- The API does not calibrate sensors, detect drift, fetch live external weather, or issue official heat alerts.
- Compose binds the API to 127.0.0.1 by default. Public network deployment needs HTTPS, a trusted reverse proxy, managed secrets, least-privilege database permissions, backups, and rate limiting.
