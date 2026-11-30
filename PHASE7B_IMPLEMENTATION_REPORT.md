# Phase 7B Implementation Report

## Result

Implemented authenticated dataset profiling and missingness analysis using the platform's stored dataset files. Spring Boot resolves the caller's ownership and selected version before reading stored rows and forwarding them to the internal FastAPI service. The browser receives aggregate summaries only; it cannot submit replacement rows or column metadata to these endpoints.

No imputation behavior, NFCP-MI methodology, research experiment, or Phase 5/6 result was changed for this work. Uploaded source bytes remain unchanged by analysis. No database schema change was needed.

## Delivered behavior

- Dataset-level row, column and cell counts; exact duplicate-row count; missing cells and percentage; complete/incomplete row counts; and a pandas deep-memory estimate.
- Column-level inferred type, non-null and missing counts, missing percentage, unique count, constant/all-missing indicators, numeric statistics and quartiles, bounded frequent-category summaries, and date/time bounds when detected.
- Missingness indicators and per-column/per-row distributions, columns with no missing values, entirely missing columns, frequent patterns and bounded pairwise co-occurrence.
- Missing-value options treat null/NaN/whitespace-only values as missing. Zero, `false`, and `Unknown` remain observed unless explicitly configured as sentinels. Sentinel configuration affects analysis only.
- Profiling and missingness accept an optional saved `versionNumber`. Responses identify the selected source with dataset ID, version number, and SHA-256 of the stored bytes.
- The Overview page renders summary cards, a bounded column table, missingness percentages and visual bars, row distributions, duplicate and constant indicators, loading/error/empty states, and optional sentinel controls.
- CSV, XLS, and XLSX uploads use the existing authenticated upload/storage flow. Excel reads the first worksheet; XLS/XLSX data cells are read without rewriting the uploaded workbook.

## API endpoints

Spring Boot, JWT protected:

- `POST /api/datasets/{id}/profile`
- `POST /api/datasets/{id}/missingness`

The numeric, categorical, and correlation statistics gateway routes also accept optional version options so the Overview page can keep the selected version consistent.

FastAPI internal-only:

- `POST /api/ml/profiling/profile`
- `POST /api/ml/profiling/missingness`

The internal endpoints require the existing `X-Internal-Key` service credential. Request/response details are in [PHASE7B_API_CONTRACT.md](./PHASE7B_API_CONTRACT.md).

## Storage, security, and limits

- Dataset ownership is checked by the existing `DatasetAccessService`; unknown or non-owned dataset IDs return not found. Saved version lookup is also owner-scoped.
- Rows are read from the stored base file or authorized version file, not from browser input. Data rows are not logged or returned by profiling responses.
- Profiles are bounded to 200,000 rows, 500 columns, and 2,000,000 cells. Excel worksheet extent is checked before row iteration. Category output is capped at ten values; missingness patterns and co-occurrences are bounded.
- CSV blank fields, Excel blank cells, and whitespace-only strings are parsed as null. CSV `NaN` numeric tokens become null. Excel formula cells use cached results; formulas with cell errors are rejected. Entirely blank Excel data rows are omitted. Encrypted workbooks are not supported.
- Version snapshots remain in the existing filesystem/versioning design. Empty snapshots now retain their headers, and restoring an Excel dataset writes tabular data in the dataset's existing Excel format.

## Files changed for Phase 7B

- Backend: `backend/pom.xml`; `backend/src/main/java/com/aidataanalyst/controller/DatasetController.java`; `backend/src/main/java/com/aidataanalyst/controller/UploadController.java`; `backend/src/main/java/com/aidataanalyst/dto/DatasetAnalysisOptions.java`; `backend/src/main/java/com/aidataanalyst/service/DatasetStorageService.java`; `backend/src/main/java/com/aidataanalyst/service/MlServiceClient.java`; `backend/src/main/java/com/aidataanalyst/service/TabularFileParser.java`; `backend/src/main/java/com/aidataanalyst/service/VersioningService.java`.
- Backend tests: `backend/src/test/java/com/aidataanalyst/controller/DatasetControllerTest.java`; `backend/src/test/java/com/aidataanalyst/controller/UploadControllerTest.java`; `backend/src/test/java/com/aidataanalyst/service/DatasetStorageServiceTest.java`; `backend/src/test/java/com/aidataanalyst/service/TabularFileParserTest.java`.
- ML service: `ml-service/app/main.py`; `ml-service/app/models/schemas.py`; `ml-service/app/routers/profiling.py`; `ml-service/app/services/profiling_service.py`; `ml-service/tests/test_profiling_service.py`.
- Frontend: `frontend/src/api/client.js`; `frontend/src/api/uiPreview.js`; `frontend/src/components/MyDatasets.jsx`; `frontend/src/pages/Dashboard.jsx`; `frontend/src/pages/Overview.jsx`; `frontend/src/pages/Upload.jsx`; `frontend/src/styles.css`; `frontend/tests/uiPreview.test.js`.

The repository already contained unrelated worktree changes, including Phase 5/6 research files. They were not part of this Phase 7B implementation and were left intact.

## Database changes

None. Dataset bytes and version files continue to use existing filesystem storage, and existing ownership/version tables are reused.

## Limitations and completion note

- Excel reads only the first worksheet and uses cached formula results; it does not calculate formulas or preserve workbook formatting when a saved tabular version is restored.
- Type inference is conservative and based on values available in the stored table; ambiguous/object data can be classified as mixed or text. Date/time summaries are only emitted when values parse consistently.
- The memory estimate is pandas deep memory usage for the in-memory table, not a process-wide or upload-file-size measurement.
- No live browser → JWT-authenticated Spring Boot → running FastAPI deployment smoke test was performed. Automated controller/service/parser tests cover ownership checks, version selection, internal API validation, file parsing, and frontend preview behavior, but final deployment-level acceptance should include a configured-stack smoke test.
- Profiling does not determine MCAR, MAR, or MNAR; observed patterns are descriptive only.

Phase 7C remains the separate imputation-engine integration phase.
