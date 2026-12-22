# UTENS progress

## Starting state

- Original default branch: `main`.
- Starting commit: `54fad0abbb312443551fb3fdcf8c56236b8951ea` (`Initialize project structure`).
- Original project contained only a placeholder Python script, placeholder C++ program, minimal CMake file, minimal README, and basic ignore rules.
- Baseline Python execution and CMake/C++ build succeeded; no tests or CI existed.
- Created backup branch `backup-before-agent` at the starting commit. The connected GitHub operations do not expose tag creation, so the requested same-name Git tag could not be created.

## Completed in working tree

- [x] Defined project scope and milestones in `PLAN.md`.
- [x] Implemented a standard-library Python CLI for CSV validation, heat-index screening, timestamp-matched urban/reference comparison, and report generation.
- [x] Implemented a C++17 standalone heat-index calculator with range and argument validation.
- [x] Added representative sample observations and automated tests.
- [x] Added GitHub Actions CI for Python tests, sample-data commands, C++ build, and CTest.
- [x] Documented setup, schema, usage, configuration, architecture, deployment constraints, and troubleshooting.
- [x] Python tests: 16 passed with warnings treated as errors.
- [x] Sample CSV: 6 readings across 3 sites validated and analysed; mean matched UHI delta was 5.000 C.
- [x] Generated all three reports and parsed the JSON summary.
- [x] C++ build with compiler warnings enabled and 3 CTest checks passed in a clean build directory.
- [ ] Push implementation commits to `main` and confirm GitHub Actions results.
- [ ] Fresh remote clone verification (local clone is blocked by execution-environment DNS).

## Environment limitations

- A fresh `git clone` from this execution environment failed because DNS resolution for `github.com` is unavailable. Repository reads and writes are performed through the authenticated GitHub connection; local builds and tests run against the staged working tree.
- The available GitHub connection supports commit/tree/ref operations but does not expose a tag-creation operation.
- No deployment target was present in the starter repository; there is no web app or hosted endpoint to deploy.

## Decisions

- No third-party runtime dependencies or paid services.
- No live external weather feed is configured; the tool analyses supplied observations only.
- No deployment infrastructure was introduced because that would expand the project's original scope.
