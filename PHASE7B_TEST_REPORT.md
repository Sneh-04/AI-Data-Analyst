# Phase 7B Test Report

## Result

All automated suites executed for this change passed. No regression was reported by the complete backend, ML-service, or frontend test suites.

| Area | Command | Result |
|---|---|---|
| Spring Boot backend | `cd backend && mvn -q test` | 57 tests, 0 failures, 0 errors, 0 skipped |
| FastAPI / ML service | `cd ml-service && python -m pytest -q` | 143 passed, 15 subtests passed |
| Focused profiling service | `cd ml-service && python -m pytest -q tests/test_profiling_service.py` | 7 passed |
| Frontend | `cd frontend && npm test` | 17 passed |
| Frontend production build | `cd frontend && npm run build` | Passed |
| Patch whitespace check | `git diff --check` | Passed |

## Coverage added

### Profiling and missingness service

- Numeric summaries and quartiles; bounded frequent-category values; Boolean/date/mixed type handling.
- Missing numeric and categorical cells, all-missing and constant columns, duplicate rows, and empty datasets.
- Dataset and row missingness distributions, complete rows, no-missing columns, all-missing columns, and co-occurrence.
- Opt-in sentinel values, with zero and false remaining observed by default.
- Schema mismatch and size-limit validation.
- FastAPI internal-key enforcement, structured success responses, and safe 422 validation responses.

### Spring Boot and file parsing

- Profile results are generated from stored rows after ownership validation; unauthorized dataset access stops before file reads or ML calls.
- Requested saved versions resolve through owner-scoped version lookup and are used for missingness analysis.
- Existing numeric/categorical/correlation routes read stored records; selected version options are forwarded to the corresponding stored version.
- CSV parsing handles numeric, empty, whitespace, and `NaN` values.
- XLS and XLSX parsing handles typed cells, Boolean/date values, blank rows, and Excel round-trip serialization.
- Excel upload stores the original workbook bytes after parsing; invalid CSV structure is rejected before storing.
- Empty version tables retain their column headers when written and read.

### Existing behavior regression checks

- The complete backend suite passed, including existing authentication/security, upload, storage, cleaning-related client, reporting, and persistence tests.
- The complete ML-service suite passed, including existing cleaning, forecasting, health, and inference tests.
- All frontend tests passed and the production bundle completed successfully.

## Warnings observed

- Python emitted 77 warnings during the full suite, primarily existing statsmodels frequency/convergence warnings, a NumPy constant-series warning, and a pandas downcasting deprecation warning in inference. They did not fail tests and were not changed as part of this profiling-only work.
- Vite reported that the main minified JavaScript chunk exceeds 500 kB. The production build still completed; code-splitting is outside this phase.
- Maven emitted standard Java-agent, H2/Spring, and POI metadata warnings; all tests passed.

## Not verified by these commands

- No live browser-to-Spring-to-FastAPI smoke test was run against a fully configured running stack. The automated tests verify each layer and controller ownership/version behavior, but deployment-level JWT, filesystem, and cross-process wiring still needs a configured-stack smoke test before release.
- Maximum-size throughput and memory behavior were not benchmarked; configured limits are validation bounds, not performance guarantees.

## Phase 7C

Imputation remains out of scope. Phase 7C should consume the authorized stored-data/version boundary established here, define method selection and validation, and preserve the original uploaded source and Phase 5/6 research artifacts.
