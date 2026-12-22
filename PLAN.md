# UTENS implementation plan

## Project scope

Deliver a local-first urban thermal observation system with a validated CSV analysis CLI, authenticated sensor-ingestion API, persistent SQLite/PostgreSQL storage, responsive browser dashboard, time-bounded spatial thermal surface, reproducible reports, and self-hosted Docker Compose deployment. A standalone C++17 heat-index calculator remains available.

## Definition of done

- [x] Document the input CSV schema, supported ranges, assumptions, and limitations.
- [x] Validate CSV headers, strict quoting, timestamps, numeric ranges, site metadata, and duplicate observations.
- [x] Calculate heat-index estimates and label screening bands.
- [x] Compare urban readings with rural/reference observations only at identical timestamps.
- [x] Report reference-site IDs, UHI coverage, and source CSV SHA-256 fingerprint.
- [x] Provide a C++17 command-line calculator with input validation.
- [x] Add authenticated sensor registration, activation/deactivation, single/bulk observation ingestion, and historical queries.
- [x] Persist sensor metadata and observations using SQLite or PostgreSQL.
- [x] Add schema migrations, unique sensor/timestamp constraints, and migration-drift checks.
- [x] Validate API payloads, authorization, timestamps, paging, measurement ranges, and batch atomicity.
- [x] Add a responsive local dashboard for sensor registry, observation entry, coordinate plotting, thermal history, and spatial surfaces.
- [x] Add time-bounded IDW interpolation from active sensors with explicit provenance, source-window filtering, and method limitations.
- [x] Add a self-hosted Docker Compose stack with persistent PostgreSQL, health checks, loopback-only host port, and non-root API container.
- [x] Add CI for SQLite, PostgreSQL 18, C++17, dashboard JavaScript syntax, Docker Compose config/build, and container smoke tests.
- [x] Document installation, migrations, API operations, dashboard, spatial surfaces, Docker operation, configuration, deployment, and security.
- [ ] Verify all CI jobs for the current 2.2.0 source and documentation state.
- [ ] Create the requested backup/release Git tags (the connected GitHub toolset does not expose tag creation).

## Milestones

1. **M1 - Analysis core:** CSV validation, thermal calculations, UHI comparison, reports, and C++ calculator. Complete.
2. **M2 - Operational ingestion:** sensor registry, authenticated REST API, SQLite/PostgreSQL persistence, migrations, bulk ingestion, and history endpoints. Complete.
3. **M3 - Quality and delivery:** Python/API tests, PostgreSQL integration, migration checks, README, configuration, changelog, and progress log. Complete.
4. **M4 - Operator interface and local deployment:** dashboard, coordinate plotting, Docker Compose, persistent PostgreSQL, health checks, and container smoke tests. Complete.
5. **M5 - Spatial analytics:** time-bounded IDW heat surface, source provenance, stale/inactive sensor exclusion, and dashboard rendering. Implemented; current CI verification underway.
6. **M6 - Next platform layer:** basemap-backed geographic maps, spatial cross-validation, per-device credentials, signed telemetry, distributed rate limiting, calibration/drift monitoring, real sensor drivers, forecasts, and optional secured hosted deployment.

## Spatial model and limitations

- The endpoint selects the latest reading per active sensor inside the requested UTC lookback window.
- At least three active sensors with valid observations are required.
- IDW uses a local equirectangular distance approximation suitable for small urban extents.
- The output grid is bounded to 4-40 cells per side and IDW power 1-4.
- An interpolated value is an estimate, not a measurement, forecast, or official alert. Quality depends on sensor density, calibration, timestamp alignment, and site coverage.

## Other design decisions

- Keep the CSV CLI independent and standard-library-only; install the API stack through requirements.txt.
- Use FastAPI, SQLAlchemy, Psycopg 3, and Alembic with pinned versions.
- Default to SQLite for simple local use; support PostgreSQL through UTENS_DATABASE_URL.
- Require a shared API key of at least 32 characters for all data-management endpoints; fail closed when it is not configured.
- Normalize observed timestamps to UTC and prevent duplicate readings per sensor and timestamp.
- Support atomic batches up to 100 readings; reject the full batch on duplicate or database conflict.
- Keep the dashboard same-origin and avoid storing the API key in browser storage.
- Keep the Docker API host binding on loopback by default. Network deployment requires HTTPS, a trusted reverse proxy, managed secrets, backups, least-privilege database permissions, and rate limiting.
- Treat heat-index bands as screening information, not official warnings or occupational/medical guidance.
