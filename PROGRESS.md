# UTENS progress

## Starting state

- Original default branch: main.
- Starting commit: 54fad0abbb312443551fb3fdcf8c56236b8951ea (Initialize project structure).
- Original project contained only a placeholder Python script, placeholder C++ program, minimal CMake file, minimal README, and basic ignore rules.
- Baseline Python execution and CMake/C++ build succeeded; no tests or CI existed.
- Created backup branch backup-before-agent at the starting commit. The connected GitHub operations do not expose tag creation, so the requested same-name Git tag could not be created.

## Completed

- [x] Implemented a standard-library Python CLI for CSV validation, heat-index screening, timestamp-matched urban/reference comparison, and report generation.
- [x] Implemented a C++17 standalone heat-index calculator with range, argument, and duplicate-option validation.
- [x] Added synthetic illustrative sample observations (not field measurements) and automated tests.
- [x] Added strict CSV parsing with readable malformed-quoting errors.
- [x] Prevented urban/suburban sites from being selected as UHI reference sites.
- [x] Added explicit reference-site identities and matched/unmatched UHI coverage metrics to the JSON summary.
- [x] Added raw-input SHA-256 fingerprint and byte size to analysis reports.
- [x] Added GitHub Actions CI for Python tests, sample-data commands, C++ build, and CTest.
- [x] Updated README, PLAN, CHANGELOG, .env.example, and .gitignore.
- [x] Python test suite: 28 tests passed with warnings treated as errors in GitHub Actions runs 51084600158, 51085157199, and 51085362153.
- [x] C++ suite: 5 CTest checks passed in GitHub Actions runs 51084600158, 51085157199, and 51085362153.
- [x] Sample CSV: 6 readings across 3 sites validated and analysed; mean matched UHI delta was 5.000 C (synthetic data only).
- [x] Confirmed backup-before-agent remains at the original starting commit.
- [ ] Create a Git backup/release tag (tag creation is not available through the connected GitHub toolset).

## Latest code commits

- a5441e9 fix: harden CSV parsing and reference-site validation
- c765830 test: cover malformed input and reference safeguards
- 4269de2 fix: reject duplicate calculator options
- ebf3bbc test: cover C++ calculator argument edge cases
- 13b5d02 feat: add source dataset fingerprint to reports
- bb0dd6c test: verify report dataset fingerprint
- 50b1e54 test: make input fingerprint assertion platform independent
- 5da7373 docs: document input fingerprint and final 1.0.1 verification

## Previous delivery commits

- 50f5feb feat: implement urban thermal analysis CLI
- 630603c test: add thermal analysis coverage and sample dataset
- 4d1a1c8 build: add validated C++17 heat-index calculator
- 175dc76 ci: add continuous checks and project documentation
- e97d9a0 docs: record verification results and remaining blockers
- d304b50 docs: record final CI verification status
- d67de65 docs: clarify synthetic data and final verification status

## Remaining environmental limitations

- A local fresh git clone cannot complete in this execution environment because DNS resolution for github.com is unavailable. GitHub Actions performs a fresh runner checkout and executes the current source, build, and test commands successfully.
- The GitHub connection exposes commit, tree, and branch-ref updates but has no create-tag or create-release operation. The backup branch preserves the original commit, but Git tags/releases remain uncreated.
- No deployable service or hosting configuration exists; UTENS is a local/CI CSV analysis CLI. No deployment was appropriate without expanding the project's purpose or creating service costs.

## Decisions

- No third-party runtime dependencies or paid services.
- No live external weather feed is configured; the tool analyses supplied observations only.
- No deployment infrastructure was introduced because that would expand the project's original scope.
