# Phase 7B Acceptance Test Matrix

Status definitions:

- **VERIFIED** — independently rerun test or direct implementation evidence establishes the stated check.
- **PARTIALLY VERIFIED** — some relevant evidence exists, but it does not establish the full criterion.
- **NOT VERIFIED** — no independent evidence establishes the criterion.

Prior implementation-report claims are not treated as independent evidence. Source inspection and unit tests do not substitute for a live end-to-end test.

## Completion criteria

| ID | Acceptance criterion | Independent evidence | Status |
|---|---|---|---|
| C1 | Authenticated user can select and profile an existing stored dataset | Spring security and owner checks inspected; controller tests use mocked collaborators. No live authenticated upload/select/profile flow was run. | PARTIALLY VERIFIED |
| C2 | Backend generates accurate profiling results | Profiling service and synthetic tests inspected; numeric, categorical, Boolean, date, all-missing, constant, duplicate, and mixed cases have coverage. No dedicated fully complete dataset case; several numeric statistics lack expected-value assertions. | PARTIALLY VERIFIED |
| C3 | Missingness metrics match independently calculated expected values | Synthetic tests assert selected missing counts, percentages, and row summaries. They do not independently assert every required metric across all cases or the end-to-end API result. | PARTIALLY VERIFIED |
| C4 | Numeric and categorical columns are handled correctly | Source and isolated service tests cover distinct handling and selected statistics. Complete response and all requested statistic assertions are not covered. | PARTIALLY VERIFIED |
| C5 | CSV and Excel inputs are supported by the existing upload pipeline | Parser source supports CSV/XLS/XLSX; parser/upload tests provide evidence, including unchanged XLSX bytes passed to storage. No full authenticated persistence-to-profile round trip was run for each format. | PARTIALLY VERIFIED |
| C6 | Unauthorized dataset access is rejected | Global authentication and owner-scoped access code inspected; controller tests cover mocked ownership behavior. No real JWT/HTTP cross-user request was run. | PARTIALLY VERIFIED |
| C7 | Original dataset contents remain unchanged | Analysis source path reads stored bytes and does not write them; upload test checks exact XLSX bytes passed to storage. No before/after hash comparison through the complete profile workflow was run. | PARTIALLY VERIFIED |
| C8 | Frontend displays profiling and missingness results correctly | Frontend tests cover the preview adapter; production build succeeds. Overview React rendering has no independent component/browser acceptance test. Source review found profile errors can render zero-valued summary cards. | NOT VERIFIED |
| C9 | Relevant tests pass | Independently reran Maven, pytest, frontend tests, frontend build, and `git diff --check`; all passed. See test results below. | VERIFIED |
| C10 | Existing application workflows remain functional | Existing unit suites passed, but no integrated regression or deployed smoke test of cleaning, inference, forecasting, reporting, chat, or visualization was run. | PARTIALLY VERIFIED |

## Requested behavior and edge-case matrix

| Area / test case | Independent evidence | Status |
|---|---|---|
| Fully complete dataset | No dedicated complete-only profile fixture/assertion found in the profiling service tests. | NOT VERIFIED |
| Missing numeric values | Synthetic tests exercise numeric missingness and selected count/percentage outputs. | PARTIALLY VERIFIED |
| Missing categorical values | Synthetic missingness tests include categorical values and nulls. | PARTIALLY VERIFIED |
| Boolean columns | Synthetic profile fixture includes Boolean data; no full end-to-end assertion. | PARTIALLY VERIFIED |
| Datetime columns | Synthetic profile fixture includes dates; only selected date summary outputs are asserted. | PARTIALLY VERIFIED |
| Entirely missing column | Synthetic profile fixture includes an all-missing column and tests relevant profile behavior. | PARTIALLY VERIFIED |
| Constant column | Synthetic profile fixture includes a constant column. | PARTIALLY VERIFIED |
| Duplicate rows | Synthetic test exercises duplicate-row counting. | PARTIALLY VERIFIED |
| Empty dataset | Service test exercises empty input handling. | PARTIALLY VERIFIED |
| Mixed/object data | Synthetic fixture exercises mixed/object values and type handling. | PARTIALLY VERIFIED |
| Numeric mean, median, standard deviation, min, max, quartiles | Numeric test covers selected statistics; it does not assert every requested statistic, including min/max and quartiles. | PARTIALLY VERIFIED |
| CSV, XLS, and XLSX parsing | Parser source/tests cover these formats. XLSX upload test verifies raw bytes passed to storage. No full profile round trip for every format. | PARTIALLY VERIFIED |
| Empty CSV fields and Excel blank cells | Parser source maps blank cells/fields into missing values; parser tests offer partial coverage. | PARTIALLY VERIFIED |
| NaN/null and whitespace-only strings | Profiling source explicitly handles null/NaN and whitespace-only values. | PARTIALLY VERIFIED |
| Sentinel configuration; preserve legitimate zero/false/“Unknown” unless configured | Service tests exercise sentinel configuration; source semantics preserve ordinary zero/false and do not specially treat “Unknown” as missing. | PARTIALLY VERIFIED |
| Dataset ownership and unauthorized access | Owner-resolution source and mocked controller tests inspected; no real JWT/HTTP cross-owner test. | PARTIALLY VERIFIED |
| Dataset-version consistency | Owner-scoped version resolution is present and source inspected; no live profile request against base and saved versions. | PARTIALLY VERIFIED |
| FastAPI internal-key gate and API error handling | Middleware and isolated API tests cover missing key/validation paths. Gateway-to-service propagation was not tested live. | PARTIALLY VERIFIED |
| Processing limits and oversized-data response contract | Limits exist. Gateway parser rejection maps to 422 before FastAPI's 413 path, while upload rejection maps to 400; this differs from the documented 413 contract. | PARTIALLY VERIFIED |
| UI loading, empty, success, and error states | Source has loading/empty/error handling, but no rendered Overview test; profile failure can display zero summary values. | NOT VERIFIED |
| Large dataset rendering bounds | Source bounds displayed profile/missingness data; no browser performance test was run. | PARTIALLY VERIFIED |
| No row-level data in profiling response/logs | API response construction inspected and does not return full rows; no live response/log inspection was performed. | PARTIALLY VERIFIED |
| Original data is not overwritten by analysis | Analysis path is read-only by source inspection. No end-to-end file hash comparison was run. | PARTIALLY VERIFIED |
| Missingness does not assert MCAR/MAR/MNAR | Source/report semantics do not make a causal mechanism claim. | VERIFIED |

## Independent test execution

| Command | Result |
|---|---|
| `cd backend && mvn -q test` | Passed: 57 tests |
| `cd ml-service && python -m pytest -q` | Passed: 143 tests and 15 subtests; 77 warnings |
| `cd frontend && npm test` | Passed: 17 tests |
| `cd frontend && npm run build` | Passed; Vite emitted a main-chunk size warning (>500 kB) |
| `git diff --check` | Passed |

These are isolated suite/build results. They do not establish the browser → Spring Boot → FastAPI → storage end-to-end path or rendered Overview acceptance.
