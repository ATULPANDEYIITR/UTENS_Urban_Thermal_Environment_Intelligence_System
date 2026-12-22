# UTENS progress

## Starting state

- Original default branch: main.
- Original baseline commit: 54fad0abbb312443551fb3fdcf8c56236b8951ea.
- Original project was a placeholder CLI/C++ starter with no tests or CI.
- Backup branch backup-before-agent remains pinned to the original commit.

## Completed in the 2.0.0 implementation

- [x] Extracted shared heat-index calculation into utens_thermal.py; CLI remains independently usable.
- [x] Added FastAPI sensor registry and measurement-ingestion API.
- [x] Added API-key authentication with constant-time comparison and fail-closed behavior when a strong key is not configured.
- [x] Added sensor registration, activation/deactivation, measurement validation, UTC normalization, duplicate protection, and paginated history queries.
- [x] Added SQLAlchemy sensor and reading models, SQLite local persistence, and PostgreSQL via Psycopg 3.
- [x] Added Alembic initial database migration.
- [x] Added 16 API tests for authentication, persistence, validation, duplicate detection, sensor status, and query paging.
- [x] Added GitHub Actions jobs for CLI/API tests on SQLite, PostgreSQL 18 integration tests, and C++ tests.
- [x] Added pinned runtime/test dependencies, environment configuration, and ignored local database files.
- [x] Updated README, PLAN, CHANGELOG, and PROGRESS documentation for version 2.0.0.

## Current commits

- 497ee91 refactor: share thermal calculations across CLI and API
- b66df06 feat: add authenticated sensor ingestion API and database
- 2a40743 ci: test API against SQLite and PostgreSQL
- e02572d docs: add API database and security environment settings
- 987b55c chore: ignore local sensor database files
- d64e443 docs: add sensor API setup and operational documentation
- 69a5915 docs: add 2.0.0 API release notes
- 4984127 docs: update delivery plan for sensor API milestone

## Verification status

- Previous version 1.0.1: 28 Python tests and 5 CTest checks passed in GitHub Actions.
- Version 2.0.0 adds 16 API tests to the existing 28 CLI/thermal tests.
- CI run 51089059232 was triggered by the first API/CI/configuration commits. Its final result must be checked; later documentation commits trigger their own CI runs.
- PostgreSQL 18 integration is configured but must be confirmed green before claiming verified PostgreSQL support.
- API startup requires UTENS_API_KEY with at least 32 characters and alembic upgrade head against the configured database.

## Outstanding work and boundaries

- [ ] Verify current SQLite/API, PostgreSQL 18, and C++ CI jobs for the latest commit.
- [ ] Fix any errors surfaced by CI and rerun all affected jobs.
- [ ] Update this file with confirmed CI results.
- [ ] Create Git backup/release tags. The connected GitHub toolset does not expose create-tag or create-release operations; the original commit remains protected by the backup branch.
- Dashboard, map visualization, device-specific credentials, signed telemetry payloads, rate limiting, field sensor drivers, calibration workflows, forecasting, and hosted deployment are planned next stages, not claimed as implemented.

## Operational limits

- The API accepts one reading per request; batch ingestion is not implemented.
- A single shared API key protects all API v1 operations. It is a first operational control, not a complete untrusted-device identity system.
- The API does not perform sensor calibration, detect sensor drift, fetch live external weather, or issue official heat alerts.
- Use HTTPS, a secret manager, a least-privilege database role, backups, and proxy-level rate controls before network deployment.
