# Phase 7B Final Test Matrix

**Status definitions:** **VERIFIED** means directly exercised by a test or live request; **PARTIALLY VERIFIED** means some but not all of the criterion was checked; **NOT VERIFIED** means no direct evidence is available.

## End-to-end acceptance criteria

| Criterion | Evidence | Status |
|---|---|---|
| Authenticated user can select and profile a stored dataset | Browser upload/selection/profile path exercised for CSV and XLSX through frontend, Spring, and FastAPI. | VERIFIED |
| Backend profiling results are accurate | Live synthetic CSV/XLS/XLSX outputs matched expected dimensions, missingness, type, and selected statistic values; full backend and ML suites passed. | VERIFIED for the exercised fixtures |
| Missingness metrics match expected values | CSV and XLSX count/percentage/complete-row results checked; sentinel changed the CSV missing count from 2 to 3 as expected. | VERIFIED for exercised fixtures |
| Numeric and categorical handling | Live numeric and categorical summaries observed for CSV, XLS, and XLSX; Boolean and datetime type summaries also observed. | VERIFIED for the exercised fixtures |
| CSV and Excel support | Authenticated upload/profile succeeded for CSV, XLS, and XLSX. | VERIFIED |
| Unauthorized dataset access rejected | Unauthenticated profile request returned 401; a second authenticated account received 404 for another user's dataset. | VERIFIED |
| Dataset-version consistency | Live base profile (4 rows), saved-version profile (3 rows), DB version row, restore, post-restore records/profile, dataset metadata, frontend active state, and reload were verified. Restore-time dimensions were fixed and retested. | VERIFIED |
| Original upload is unchanged | Profile reads returned the uploaded file's SHA-256 for the valid XLS fixture; version creation left the base CSV at 4 rows until explicit restore. | VERIFIED for exercised flows |
| Frontend displays success/error/empty behavior | Live CSV/XLS/XLSX success, empty and upload-error flows, saved-version activation, post-restore dashboard state, and injected profile 500/retry/recovery were verified. | VERIFIED for exercised flows |
| Tests pass | Backend, ML-service, frontend tests, frontend build, and diff check passed. | VERIFIED |
| Existing unrelated workflows remain functional | Complete suites passed, but no live smoke tests of cleaning, inference, forecasting, reporting, chat, or visualization were performed. | PARTIALLY VERIFIED |

## Saved-version lifecycle evidence

The test ran against the separate `ai-data-analyst-gap-audit` Compose project and its isolated PostgreSQL/upload volumes.

| Step | Evidence | Status |
|---|---|---|
| Upload base dataset | `phase7b-version-lifecycle.csv` uploaded as dataset 1, 4 rows × 2 columns. | VERIFIED |
| Create version | UI cleaning request `POST /api/datasets/1/clean` returned 200; removed one duplicate and produced 3 rows. | VERIFIED |
| Persist version | `GET /api/datasets/1/versions` returned 200 with V1, path `dataset-1-version-1.csv`, operation `clean:none`, and duplicate-removal summary. PostgreSQL query returned `1|1|dataset-1-version-1.csv|clean:none`. | VERIFIED |
| Select version for profiling | `POST /api/datasets/1/profile` with `{}` returned 4 rows and source version null; body `{"versionNumber":1}` returned 3 rows and source version 1. Both returned 200. | VERIFIED |
| Preserve original before restore | Before activation, `GET /api/datasets/1/records` still returned 4 rows. | VERIFIED |
| Restore through UI | `POST /api/datasets/1/versions/1/restore` returned 200, `versionNumber: 1`, and 3 records; frontend header showed Version 1 and Overview showed 3 rows. | VERIFIED |
| Database/API/UI consistency | A defect was found: the original restore kept database `row_count=4` while records/profile were 3. Restore now updates entity dimensions. Post-fix PostgreSQL returned dataset `1|3|2`; `GET /datasets`, `/records`, and `/profile` all reported 3 rows and 2 columns. | VERIFIED after fix |
| Reload behavior | Reloaded Dashboard displayed 3 loaded rows and the dataset list showed 3 rows × 2 columns. Header label resets to “Saved data”; there is no persisted active-version pointer. | VERIFIED with documented state behavior |
| Source hash | Saved-version and restored-base hashes differed (`e8e5de…` vs `f08507…`) because the restore rewrites numeric cells as `1.0` instead of `1`; returned records/profile values were equivalent. | VERIFIED; expected byte-hash distinction |

## Legacy `.xls` evidence

| Scenario | HTTP/result | Evidence | Status |
|---|---|---|---|
| Valid BIFF8 `.xls` upload | `POST /api/datasets/upload` → 201 | `{"columnCount":4,"datasetId":3,"rowCount":2,"fileName":"phase7b-legacy-valid.xls"}` | VERIFIED |
| `.xls` profiling and metadata | `GET /api/datasets/3/profile` → 200; `GET /api/datasets` and `/records` → 200 | 2 rows, 4 columns, 8 cells, 1 missing; `name` categorical, `age` numeric, `active` Boolean, `date` datetime; source hash matched generated file. | VERIFIED |
| Headerless workbook | Upload → 400 JSON | `{"message":"The first worksheet must contain a header row."}`; dataset count unchanged. | VERIFIED |
| Zero-byte `.xls` | Upload → 400 JSON | `{"message":"A CSV or Excel file is required"}`; dataset count unchanged. | VERIFIED |
| Corrupted `.xls` | Upload → 400 JSON | `{"message":"The Excel workbook is invalid or unsupported."}`; dataset count unchanged. | VERIFIED |
| Unsupported `.ods` | Upload → 400 JSON | `{"message":"Supported file formats are CSV, XLS, and XLSX."}`; dataset count unchanged. | VERIFIED |

The valid `.xls` fixture was generated using the already-cached Apache POI dependency. No dependency was installed.

## Other focused live checks

| Scenario | Expected | Observed | Status |
|---|---|---|---|
| CSV profile (3 rows, 5 columns; includes numeric, categorical, Boolean, datetime, and `-999`) | Correct stored dimensions and missingness summaries | 3 rows, 5 columns, 15 cells; expected type summaries; source SHA matched local fixture hash | VERIFIED |
| Sentinel `-999` enabled | Only configured sentinel adds missingness | Missing cells increased from 2 to 3 (20%); original upload remained the analysis source | VERIFIED |
| XLSX profile | Parse first sheet and summarize blank cell | 2 rows, 4 columns, 1 missing cell (12.5%); numeric/categorical/Boolean/datetime types | VERIFIED |
| Header-only CSV | Safe zero-row profile | 0 rows, 2 columns, 0 cells, 0 missing; columns shown as unknown type | VERIFIED |
| Browser supplies forged records/columns | Server uses authorized stored data | Profile returned the actual stored 3-by-5 dataset and its source dataset ID | VERIFIED |
| Unauthenticated gateway profiling | Reject unauthenticated access | HTTP 401 | VERIFIED |
| Cross-owner gateway profiling | Do not reveal another user's dataset | HTTP 404 | VERIFIED |
| FastAPI profiling without internal key | Reject service call | HTTP 401 | VERIFIED |
| 20 MiB + 1 byte file upload | JSON HTTP 413; no dataset created | Spring response JSON 413; dataset count stayed 0 | VERIFIED |
| CSV exceeding 500-column limit | JSON HTTP 413; no dataset created | JSON 413; dataset count stayed 0 | VERIFIED |
| Body larger than Nginx proxy limit | Generic JSON HTTP 413 | JSON response with generic message | VERIFIED |
| Profile API failure and retry | No false zero metrics; recover on retry | Browser-injected 500 showed error/retry, then live profile succeeded | VERIFIED |

## Automated validation

| Command | Result |
|---|---|
| `cd backend && mvn -q -Dtest=UploadControllerTest,TabularFileParserTest,VersioningServiceTest test` | Passed; 13 tests, no failures/errors |
| `cd backend && mvn -q test` | Passed; 71 tests, no failures/errors |
| `cd ml-service && python -m pytest -q` | 380 passed, 1 skipped, 68 subtests passed; 77 warnings |
| `cd frontend && npm test` | 22 passed |
| `cd frontend && npm run build` | Passed; existing >500 kB main-chunk warning |
| Isolated frontend Docker rebuild | Passed; Nginx upload behavior verified live |
| `git diff --check` | Passed |

Warnings in the ML-service suite included existing statsmodels frequency/convergence warnings, a NumPy runtime warning, and a pandas downcasting deprecation warning. The frontend build emitted Vite's large-chunk warning.

The focused and full backend suites were rerun after the restore-dimension change. ML-service tests and the frontend build passed in the preceding acceptance pass; the frontend test suite was rerun in this follow-up.
