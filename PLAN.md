# UTENS implementation plan

## Project scope

Build a reproducible, dependency-free toolkit for validating urban thermal observation CSV files, calculating a NOAA-style heat-index screening estimate, comparing urban air temperatures with rural/reference observations at matching timestamps, and exporting machine-readable summaries. Python is the primary data workflow; the C++17 executable provides a small standalone heat-index calculator.

## Definition of done

- [x] Document the input schema, supported ranges, assumptions, and limitations.
- [x] Validate headers, strict CSV quoting, timestamps, numeric values, site metadata, and duplicate site/time readings.
- [x] Calculate heat-index estimates and label screening bands.
- [x] Compare urban readings with rural/reference measurements only at identical timestamps.
- [x] Reject explicit UHI reference sites that are not classified rural or reference.
- [x] Report reference-site IDs, matched/unmatched urban-reading coverage, and a SHA-256 fingerprint of the input CSV.
- [x] Export enriched readings, per-site summaries, and a JSON analysis summary.
- [x] Provide a C++17 command-line calculator with input validation and duplicate-option rejection.
- [x] Add Python unit/integration/CLI tests and CTest edge-case coverage.
- [x] Add CI for Python checks, sample-data execution, C++ build, and CTest.
- [x] Document setup, commands, configuration, architecture, deployment constraints, and troubleshooting.
- [x] Keep generated reports, local environments, and secrets out of version control.
- [x] Run local clean-directory checks and record environment-only limitations.
- [x] Push verified changes to main and confirm the GitHub Actions workflow passes.
- [ ] Create a backup/release tag (the connected GitHub toolset does not expose tag creation).

## Prioritized milestones

1. **M1 - Core functionality:** strict CSV schema, thermal calculations, timestamp-matched reference comparisons, report generation, and C++ calculator. Complete.
2. **M2 - Quality:** edge-case handling, automated tests, sample data, CLI validation, and reproducible build. Complete; 28 Python tests and 5 CTest checks.
3. **M3 - Delivery:** CI workflow, setup/usage documentation, configuration example, changelog, and progress record. Complete.
4. **M4 - Verification:** clean GitHub Actions checkout, build/test, branch verification, and CI confirmation. Complete. A separate local git clone remains blocked by DNS in the execution environment.

## Design decisions

- Use only Python's standard library at runtime to avoid unnecessary supply-chain dependencies.
- Require timezone-aware ISO 8601 timestamps and normalize them to UTC.
- Parse CSV in strict mode and provide actionable validation errors for malformed quoting.
- Do not interpolate reference values: UHI deltas are calculated only where urban and reference readings share a timestamp.
- Default the reference group to sites labelled rural or reference; an explicit reference site ID must also be one of these types.
- Report UHI matching coverage so incomplete comparisons are visible.
- Treat heat-index bands as screening information, not official warnings or occupational/medical guidance.
- Keep the project as a command-line/data-analysis system; no hosted service, paid API, or external data source is assumed.
