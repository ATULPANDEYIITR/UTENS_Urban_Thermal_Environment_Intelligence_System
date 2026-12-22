# UTENS implementation plan

## Project scope

Deliver a local-first urban thermal observation system with a validated CSV analysis CLI, authenticated sensor-ingestion API, persistent SQLite/PostgreSQL storage, reproducible reports, and a standalone C++17 heat-index calculator.

## Definition of done

- [x] Document the input CSV schema, supported ranges, assumptions, and limitations.
- [x] Validate CSV headers, strict quoting, timestamps, numeric ranges, site metadata, and duplicate observations.
- [x] Calculate heat-index estimates and label screening bands.
- [x] Compare urban readings with rural/reference observations only at identical timestamps.
- [x] Report reference-site IDs, UHI coverage, and source CSV SHA-256 fingerprint.
- [x] Provide a C++17 heat-index calculator with input validation.
- [x] Add an authenticated API for sensor registration, activation/deactivation, single/bulk observation ingestion, and historical queries.
- [x] Support atomic batch ingestion of up to 100 readings with normalized duplicate detection and all-or-nothing persistence.
- [x] Persist sensor metadata and observations using SQLite or PostgreSQL.
- [x] Add schema migrations and unique sensor/timestamp constraints.
- [x] Validate API payloads, authorization, timestamps, paging, and measurement ranges.
- [x] Add Python CLI/API tests and C++ CTest checks.
- [x] Configure CI for SQLite and PostgreSQL 18 integration testing.
- [x] Document installation, migrations, API operations, configuration, deployment, and security.
- [x] Confirm all CI jobs pass on the latest code and migration checks.
- [ ] Create a backup/release tag (the connected GitHub toolset does not expose tag creation).

## Milestones

1. **M1 - Analysis core:** CSV validation, thermal calculations, UHI comparison, reports, and C++ calculator. Complete.
2. **M2 - Operational ingestion:** sensor registry, authenticated REST API, persistent storage, schema migration, and history endpoints. Complete; verified on SQLite and PostgreSQL 18.
3. **M3 - Quality and delivery:** API/database tests, PostgreSQL integration, SQLite/PostgreSQL migration-drift checks, README, configuration, changelog, and progress log. Complete; final CI passed.
4. **M4 - Next platform layer:** dashboard, geospatial visualization, sensor telemetry integration, calibration/quality monitoring, forecasting, and operational deployment.

## Design decisions

- Keep the CLI independent and standard-library-only; install the API stack through requirements.txt.
- Use FastAPI, SQLAlchemy, Psycopg 3, and Alembic with pinned versions for reproducible API installation.
- Default to SQLite for local use; support PostgreSQL through UTENS_DATABASE_URL.
- Require a shared API key of at least 32 characters for all data-management endpoints; fail closed when it is not configured.
- Normalize observed timestamps to UTC and prevent duplicate readings per sensor and timestamp.
- Store sensor site metadata separately from readings; measurement requests cannot override registered sensor coordinates or site type.
- Require explicit Alembic migrations before API startup; do not mutate schema implicitly during import.
- Keep the documented local API bound to loopback. Network deployment requires HTTPS, a trusted reverse proxy, secret management, backups, and rate limiting.
- Treat heat-index bands as screening information, not official warnings or occupational/medical guidance.
