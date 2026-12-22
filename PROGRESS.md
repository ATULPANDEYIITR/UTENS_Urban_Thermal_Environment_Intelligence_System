# UTENS progress

## Starting state

- Original default branch: main.
- Original baseline commit: 54fad0abbb312443551fb3fdcf8c56236b8951ea.
- Original project was a placeholder CLI/C++ starter with no tests or CI.
- Backup branch backup-before-agent remains pinned to the original commit.

## Completed in the 2.0.0 implementation

- [x] Extracted shared heat-index calculation into utens_thermal.py; the CSV CLI remains independently usable.
- [x] Added authenticated FastAPI sensor registration, activation/deactivation, observation ingestion, and historical query endpoints.
- [x] Added API-key authentication with constant-time comparison and fail-closed behavior when a strong key is not configured.
- [x] Added sensor ID, coordinate, site type, measurement, timestamp, and payload-size validation.
- [x] Normalized observed timestamps to UTC and prevented duplicate readings per sensor/timestamp.
- [x] Added SQLAlchemy sensor/reading models, SQLite local persistence, and PostgreSQL support via Psycopg 3.
- [x] Added Alembic initial schema migration, revision template, and automatic creation of the SQLite database parent directory.
- [x] Made readiness verify the sensor schema, not merely database connectivity.
- [x] Added 25 API tests covering authentication, persistence, validation, duplicates, status changes, paging, missing schema, missing API key, oversized requests, and atomic bulk ingestion.
- [x] Added atomic bulk ingestion for up to 100 observations per request, with all-or-nothing transaction behavior.
- [x] Added CI jobs for SQLite CLI/API tests, PostgreSQL 18 API integration, and C++17 build/tests.
- [x] Added Alembic migration-drift checks on SQLite and PostgreSQL.
- [x] Added pinned API dependencies, environment configuration, and ignored local database files.
- [x] Updated README, PLAN, CHANGELOG, and PROGRESS for 2.0.0.

## Latest verification

- GitHub Actions run 51090807462 passed all three jobs.
- GitHub Actions run 51091523399 passed all three jobs after bulk ingestion was added.
- SQLite job: 53 Python tests passed (28 CLI/analysis and 25 API tests), database migration applied, Alembic drift check passed, sample CSV validated and analysed.
- PostgreSQL 18 job: 25 API integration tests passed, migration applied, Alembic drift check passed.
- C++17 job: build and all 5 CTest checks passed.
- GitHub Actions performed fresh runner checkouts of the repository and tested the committed source.

## Key 2.0 commits

- 497ee91 refactor: share thermal calculations across CLI and API
- b66df06 feat: add authenticated sensor ingestion API and database
- 2a40743 ci: test API against SQLite and PostgreSQL
- 5ca2c70 fix: create SQLite parent directory before migrations
- 124e9f5 fix: align PostgreSQL test URL with service database
- 273848b test: use HTTPX ASGI transport without deprecated TestClient
- 0efa521 fix: align PostgreSQL integration test database URL
- 3038d22 fix: readiness checks sensor schema
- 9bb4f84 fix: align sensor default with database migration
- ace5e96 build: add Alembic migration template
- 14c5273 ci: detect database schema drift after migrations
- 92e35c3 test: cover API fail-closed readiness and body limits
- fdd0086 feat: define bounded bulk reading schemas
- 0db0e7b feat: add atomic bulk sensor observation ingestion
- bdccea9 test: cover atomic bulk sensor ingestion

## Earlier 1.0 commits

- 50f5feb feat: implement urban thermal analysis CLI
- 630603c test: add thermal analysis coverage and sample dataset
- 4d1a1c8 build: add validated C++17 heat-index calculator
- 175dc76 ci: add continuous checks and project documentation
- e97d9a0 docs: record verification results and remaining blockers
- d304b50 docs: record final CI verification status
- d67de65 docs: clarify sample data and final verification status

## Remaining items

- [ ] Create the requested backup/release Git tags. The connected GitHub toolset has no tag or release creation operation. The original state is still protected by the backup-before-agent branch.
- [ ] A local fresh git clone is still blocked by DNS in this execution environment. GitHub Actions independently performed fresh repository checkouts.
- Dashboard, geospatial thermal maps, per-device credentials, signed telemetry payloads, rate limiting, real sensor drivers, calibration/drift monitoring, forecasting, and hosted deployment remain later milestones.

## Operational limits

- The API currently accepts one reading per request; bulk ingestion is not implemented.
- A shared API key protects all API v1 endpoints. It is a first operational control, not a complete untrusted-device identity system.
- The API does not calibrate sensors, detect drift, fetch live external weather, or issue official heat alerts.
- Bind to loopback for local use. Network deployment requires HTTPS, a trusted reverse proxy, managed secrets, a least-privilege database role, backups, and rate limiting.
- The bundled sample dataset is synthetic and must not be interpreted as actual local field measurements.
