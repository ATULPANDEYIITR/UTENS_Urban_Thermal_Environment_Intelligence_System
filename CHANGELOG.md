# Changelog

## [2.0.0] - 2026-12-22

### Added
- Authenticated FastAPI sensor registration, activation/deactivation, single/bulk observation ingestion, and historical query endpoints.
- Atomic batch ingestion of up to 100 observations per request with whole-batch rollback on duplicate or database conflicts.
- SQLite local persistence and PostgreSQL support through SQLAlchemy and Psycopg 3.
- Alembic initial schema migration for sensor registry and timestamped observations.
- Shared thermal-calculation module used by the CLI and API.
- API-key authentication with fail-closed configuration, UTC timestamp normalization, input validation, request-body and pagination limits, and duplicate observation protection.
- Readiness checks against the actual sensor schema and an Alembic migration template for future revisions.
- CI schema-drift checks on SQLite and PostgreSQL 18.
- 25 API integration tests, 53 total Python tests on SQLite, PostgreSQL 18 API integration, and 5 CTest checks.

### Improved
- Unified project version to 2.0.0.
- Extended environment configuration and deployment/security documentation.

## [1.0.1] - 2026-12-22

### Improved
- Strict CSV quoting now produces actionable dataset-validation errors instead of an uncaught parser traceback.
- Explicit UHI reference sites are restricted to rural or reference site types.
- Summary JSON identifies reference sites, reports matched/unmatched urban readings and UHI coverage, and records the input CSV SHA-256 digest and byte size.
- C++ CLI rejects duplicate options.
- Expanded Python edge-case tests and CTest argument-validation checks.
- Clarified synthetic sample-data status and reference-site configuration in documentation.

## [1.0.0] - 2026-12-22

### Added
- Python command-line application to validate thermal observation CSV files and generate reports.
- NOAA-style heat-index screening estimate and labelled heat-risk bands.
- Urban-versus-rural/reference temperature comparisons at matching timestamps.
- Enriched reading CSV, per-site summary CSV, and JSON summary outputs.
- C++17 standalone heat-index calculator with input validation and JSON output.
- Sample dataset, Python tests, CTest checks, and GitHub Actions CI.
- Project plan, progress log, configuration example, and operational documentation.
