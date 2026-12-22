# Changelog

## [1.0.1] - 2026-12-22

### Improved
- Strict CSV quoting now produces actionable dataset-validation errors instead of an uncaught parser traceback.
- Explicit UHI reference sites are restricted to rural or reference site types.
- Summary JSON now identifies reference sites, reports matched/unmatched urban readings and UHI coverage, and records the input CSV SHA-256 digest and byte size.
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
