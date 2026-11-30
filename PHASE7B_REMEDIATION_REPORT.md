# Phase 7B Remediation Report

**Date:** 2026-11-15  
**Scope:** Remediate the Overview profile-failure state and align oversized upload and profiling limits with the documented 413 contract. This work does not implement imputation or begin Phase 7C.

## Changes

- Updated the Overview profile presentation to distinguish loading, success, empty, and failure states. Failed profile requests no longer render zero-valued summary cards as if they were actual results. The retry control reruns analysis; existing successful zero values remain visible.
- Added focused frontend tests for success, legitimate zeros, loading/error/empty states, malformed responses, and retry behavior.
- Added a distinct parser size-limit exception and applied consistent 413 handling to oversized uploads, stored-source profiling, parser table limits, and FastAPI profiling bodies. Malformed or unsupported uploads retain 400 behavior; invalid stored tables retain 422 behavior.
- Delayed workspace creation until parsing and size validation succeed, preventing rejected oversized or over-limit tables from creating new workspaces or dataset records.
- Configured the frontend Nginx proxy to pass requests within the Spring request limit through to Spring and to return a generic JSON 413 if the proxy itself rejects a larger body.
- Updated [PHASE7B_API_CONTRACT.md](./PHASE7B_API_CONTRACT.md) to document the effective proxy and Spring limits and error bodies.

## Files changed for remediation

- Frontend: `frontend/nginx.conf`, `frontend/src/pages/Overview.jsx`, `frontend/src/pages/Upload.jsx`, `frontend/src/components/ProfileFailureNotice.js`, `frontend/src/utils/profilePresentation.js`, `frontend/tests/profilePresentation.test.js`.
- Backend: `backend/src/main/java/com/aidataanalyst/controller/DatasetController.java`, `UploadController.java`, `UploadExceptionHandler.java`, new `UploadStatusExceptionHandler.java`, `backend/src/main/java/com/aidataanalyst/service/CsvParser.java`, `DatasetStorageService.java`, new `DatasetSizeLimitException.java`, new `TabularFileParser.java`.
- Backend tests: controller, parser, storage, upload-error-handler, and ML-client test files under `backend/src/test`.
- ML service: `ml-service/app/main.py`, `ml-service/app/models/schemas.py`, `ml-service/tests/test_profiling_service.py`.
- Documentation: `PHASE7B_API_CONTRACT.md`.

The worktree already contained numerous unrelated and untracked changes, including Phase 5/6 research files. They were preserved; no Phase 5/6 artifact was intentionally changed as part of this remediation. No database migration or dependency was added.

## Independent live acceptance evidence

Using an isolated Compose project and synthetic local fixtures:

- Authenticated CSV upload and profile displayed the expected 3 rows, 5 columns, 15 cells, missingness and type summaries through the frontend, Spring Boot, and FastAPI.
- The stored-source SHA-256 returned in the profile response matched the independently computed hash of the original CSV.
- Configuring `-999` changed missing cells from 2 to 3 (20%); zero and false remained observed. The setting affected analysis only.
- An XLSX workbook uploaded and profiled with the expected two rows, four columns, one missing cell, and numeric, categorical, Boolean, and datetime types.
- An empty, header-only CSV uploaded and rendered as a zero-row dataset with two unknown-type columns and zero cells.
- A request with browser-supplied `records` and `columns` still profiled the stored dataset, returning its actual shape and source dataset identity.
- Unauthenticated gateway access returned 401; a different authenticated account requesting the dataset returned 404. FastAPI's profiling route without its internal key returned 401.
- A 20 MiB + 1 byte upload returned HTTP 413 with JSON from Spring through Nginx; the dataset count remained zero. A 501-column CSV returned HTTP 413 with JSON and did not create a dataset. Requests above Nginx's proxy limit returned a generic JSON 413.
- An intentionally injected browser-side 500 verified that the Overview displays an error and retry action instead of fabricated metrics; retry recovered through the real API.

These initial checks were local acceptance checks, not a production deployment test. Saved-version selection and legacy `.xls` were closed in the follow-up acceptance work below.

## Validation

- `cd backend && mvn -q test`: passed, 68 tests from Surefire reports, no failures or errors.
- `cd ml-service && python -m pytest -q`: 380 passed, 1 skipped, 68 subtests passed; 77 warnings, including existing statsmodels, NumPy, and pandas warnings.
- `cd frontend && npm test`: 22 passed.
- `cd frontend && npm run build`: passed; Vite reported the existing main-chunk size warning (>500 kB).
- `git diff --check`: passed.
- Isolated frontend container rebuilt successfully with the updated Nginx configuration; live 413 JSON behavior verified.

## Limitations and remaining work

- The live saved-version lifecycle and legacy binary `.xls` path were initially unverified; both were subsequently exercised and are recorded below.
- The oversized-file response was verified end-to-end for a file-size overflow and a table-column overflow. The Nginx-only rejection was verified separately with an unauthenticated synthetic request; the response is deliberately generic.
- This remediation does not establish production deployment readiness. See [PHASE7B_FINAL_ACCEPTANCE_AUDIT.md](./PHASE7B_FINAL_ACCEPTANCE_AUDIT.md) and [PHASE7B_FINAL_TEST_MATRIX.md](./PHASE7B_FINAL_TEST_MATRIX.md) for the final scoped verdict and remaining limitations.
- No commit or push was made. Phase 7C was not started.

## Follow-up acceptance work: saved versions and legacy `.xls`

**Date:** 2026-11-15  
**Environment:** isolated Docker Compose project `ai-data-analyst-gap-audit`, with a separate PostgreSQL database and upload volume. No dependencies were installed.

### Changes made

- `backend/src/main/java/com/aidataanalyst/entity/Dataset.java`: added an entity method to update persisted row and column dimensions.
- `backend/src/main/java/com/aidataanalyst/service/VersioningService.java`: after successfully writing restored version records to the base dataset file, update the managed dataset dimensions so list metadata agrees with the file.
- `backend/src/test/java/com/aidataanalyst/service/VersioningServiceTest.java`: added a focused regression test verifying restored records and dimensions.
- `backend/src/test/java/com/aidataanalyst/controller/UploadControllerTest.java`: added valid `.xls` upload/original-byte coverage and malformed `.xls` rejection coverage.
- `PHASE7B_API_CONTRACT.md`: documented version create/list/select/restore behavior, restore dimension updates, frontend active-version state, and byte-level source-hash behavior.
- `PHASE7B_FINAL_ACCEPTANCE_AUDIT.md` and `PHASE7B_FINAL_TEST_MATRIX.md`: replaced the two outstanding NOT VERIFIED outcomes with live evidence and recorded limitations.

The version lifecycle test discovered a real inconsistency before the fix: a successful restore changed stored records and profile results to 3 rows, but `GET /api/datasets` still returned a row count of 4. After the fix and isolated backend rebuild, the database row was `dataset_id=1,row_count=3,column_count=2`; `/api/datasets`, `/records`, and `/profile` all reported 3 rows and 2 columns. Version 1 remained in history.

### Live saved-version commands and results

The isolated stack was started with:

```sh
docker compose -p ai-data-analyst-gap-audit up --build -d
```

Authenticated UI/API flow:

| Request | Result |
|---|---|
| Upload synthetic 4-row, 2-column CSV | Dataset 1 created |
| `POST /api/datasets/1/clean` | **200**; duplicate removal produced 3 rows and `rows_removed: 1` |
| `GET /api/datasets/1/versions` | **200**; version 1 at `dataset-1-version-1.csv`, operation `clean:none` |
| Direct isolated PostgreSQL version query | `1|1|dataset-1-version-1.csv|clean:none` |
| `POST /api/datasets/1/profile` with `{}` | **200**; base profile had 4 rows, source version `null` |
| `POST /api/datasets/1/profile` with `{"versionNumber":1}` | **200**; saved-version profile had 3 rows, source version 1 |
| `GET /api/datasets/1/records` before restore | **200**; base file still had 4 rows |
| Frontend restore / `POST /api/datasets/1/versions/1/restore` | **200**; returned version 1 and 3 records |
| Post-fix `GET /api/datasets`, `/records`, `/profile` | **200**; each reported 3 rows and 2 columns |
| Browser reload | Restored data and 3×2 dataset metadata persisted; session-only “Version 1” label reset to “Saved data” |

Saved-version and restored-base profile hashes differed because they hash exact file bytes: restore rewrites a numeric token such as `1` as `1.0`. Parsed records and profile statistics matched. No active-version pointer is stored in the database.

### Live `.xls` commands and results

An Apache POI BIFF8 fixture was created using the already-cached dependency. No package was installed. Authenticated upload/profile requests returned:

| Case | Result |
|---|---|
| Valid `.xls`, `POST /api/datasets/upload` | **201**; `{"columnCount":4,"datasetId":3,"rowCount":2,"fileName":"phase7b-legacy-valid.xls"}` |
| Profile and records for dataset 3 | **200**; 2 rows, 4 columns, 8 cells, 1 missing; extracted categorical, numeric, Boolean, and datetime columns |
| Valid fixture source hash | Profile SHA-256 `0a5a4cda02a2b7bb7b7f5d48a8e9a911a98019b7b675cab724b1caa2d3cf3afe` matched the local fixture |
| Headerless workbook | **400**; `{"message":"The first worksheet must contain a header row."}` |
| Zero-byte `.xls` | **400**; `{"message":"A CSV or Excel file is required"}` |
| Corrupted `.xls` | **400**; `{"message":"The Excel workbook is invalid or unsupported."}` |
| Unsupported `.ods` | **400**; `{"message":"Supported file formats are CSV, XLS, and XLSX."}` |

Dataset count remained unchanged across all invalid and unsupported uploads.

### Follow-up automated validation

- `cd backend && mvn -q -Dtest=UploadControllerTest,TabularFileParserTest,VersioningServiceTest test`: passed, **13 tests**, 0 failures, 0 errors.
- `cd backend && mvn -q test`: passed, **71 tests**, 0 failures, 0 errors.
- `cd frontend && npm test`: **22 passed**.
- `cd ml-service && python -m pytest -q`: **not rerun in this follow-up**; the preceding acceptance pass reported 380 passed, 1 skipped, 68 subtests passed, and 77 warnings. No ML-service source changed in this follow-up.
- `cd frontend && npm run build`: **not rerun in this follow-up**; the preceding acceptance pass succeeded with the existing >500 kB chunk warning.
- `git diff --check`: passed after final report edits.

The final scoped Phase 7B verdict is **ACCEPTED**, with the non-blocking active-version-label, byte-hash representation, filesystem/database atomicity, and production-environment limitations documented in the final audit.
