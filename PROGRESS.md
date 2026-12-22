# UTENS progress

## Starting state

- Original default branch: main.
- Original baseline commit: 54fad0abbb312443551fb3fdcf8c56236b8951ea.
- Original project was a placeholder CLI/C++ starter with no tests or CI.
- Backup branch backup-before-agent remains pinned to the original commit.

## Completed in version 2.1.0

- [x] Retained the independent CSV analysis CLI and C++17 calculator.
- [x] Added authenticated FastAPI sensor registration, activation/deactivation, single and bulk observation ingestion, and history queries.
- [x] Added SQLAlchemy persistence with SQLite and PostgreSQL 18 support, Alembic schema migrations, and migration-drift checks.
- [x] Added API-key authentication with constant-time comparison and fail-closed configuration.
- [x] Added strict validation for sensor IDs, coordinates, measurements, timestamps, page limits, request-body size, and batch size.
- [x] Normalized timestamps to UTC and prevented duplicate observations per sensor/timestamp.
- [x] Added atomic bulk ingestion for up to 100 readings; full-batch rollback on validation or database conflict.
- [x] Added a responsive browser dashboard at /dashboard with registration, sensor status, observation entry, history filters, coordinate plotting, and heat-index trend.
- [x] Dashboard keeps the API key in page memory only; no browser storage or cookie persistence is used.
- [x] Added Dockerfile and Docker Compose stack with PostgreSQL 18, persistent volume, non-root API container, database health dependency, and loopback-only API port.
- [x] Added Docker CI for Compose configuration, API image build, container startup, readiness, dashboard, and authentication smoke tests.
- [x] Added documentation for dashboard and self-hosted container operation.

## Latest verified CI

- GitHub Actions run 51094853960 passed all four jobs on version 2.1.0, including the final Docker Compose startup smoke test.
- SQLite: 55 Python tests passed (28 CLI/analysis and 27 API tests); migration applied, Alembic drift check passed, JavaScript syntax passed, sample validation and analysis passed.
- PostgreSQL 18: 27 API tests passed; migration and Alembic drift check passed.
- C++17: build and all 5 CTest checks passed.
- Docker: Compose configuration passed; API image built; containers started; readiness, dashboard delivery, unauthenticated 401, and authenticated sensor listing smoke checks passed; containers and disposable CI volume were removed.
- GitHub Actions checked out the repository on fresh runners for all CI jobs.

## Key implementation commits

- 9002000 feat: add responsive local operations dashboard assets
- 2119765 ci: validate dashboard JavaScript syntax
- b8c4856 build: add self-hosted Docker Compose deployment
- 38616ee ci: validate Docker Compose and build API image
- 336d3f0 test: correct dashboard heading assertion
- 676f635 fix: correct Compose environment interpolation
- 0595bf9 ci: smoke-test Docker API startup and dashboard
- e7a2937 chore: bump analysis CLI version to 2.1.0
- 70419dd chore: bump thermal module version to 2.1.0
- 0de5066 chore: bump API version to 2.1.0
- cc6e0de test: assert analysis version 2.1.0
- 6464836 test: assert API OpenAPI version
- 50be226 docs: record final UTENS 2.1 verification

## Earlier implementation

- 497ee91 refactor: share thermal calculations across CLI and API
- b66df06 feat: add authenticated sensor ingestion API and database
- 2a40743 ci: test API against SQLite and PostgreSQL
- 5ca2c70 fix: create SQLite parent directory before migrations
- 124e9f5 fix: align PostgreSQL test URL with service database
- 273848b test: use HTTPX ASGI transport without deprecated TestClient
- 3038d22 fix: readiness checks sensor schema
- 9bb4f84 fix: align sensor default with database migration
- ace5e96 build: add Alembic migration template
- 14c5273 ci: detect database schema drift after migrations
- 92e35c3 test: cover API fail-closed readiness and body limits
- bdccea9 test: cover atomic bulk sensor ingestion
- 50f5feb feat: implement urban thermal analysis CLI
- 630603c test: add thermal analysis coverage and sample dataset
- 4d1a1c8 build: add validated C++17 heat-index calculator
- 175dc76 ci: add continuous checks and project documentation

## Remaining items

- [ ] Create backup/release Git tags. The connected GitHub toolset does not expose tag or release creation. The original initial commit remains protected by backup-before-agent.
- [ ] A local fresh git clone remains blocked by DNS in this execution environment. GitHub Actions performed fresh repository checkouts and verified the working tree.
- Future M5: basemap-backed geospatial visualization, spatial interpolation, per-device identity/signatures, rate limiting, real sensor drivers, calibration/drift monitoring, forecasting, and an optional secured hosted deployment.

## Operational limits

- No physical sensor has been connected and no field measurement dataset has been supplied. The sample observations remain synthetic.
- The API accepts one or up to 100 readings per request. The current API uses a shared key rather than per-device credentials or signed telemetry.
- The coordinate plot is a relative latitude/longitude plot, not a basemap or interpolated heat surface.
- The API does not calibrate sensors, detect drift, fetch live external weather, or issue official heat alerts.
- Compose binds the API to 127.0.0.1 by default. Public network deployment needs HTTPS, a trusted reverse proxy, managed secrets, least-privilege database permissions, backups, and rate limiting.
