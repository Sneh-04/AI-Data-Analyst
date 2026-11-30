# Phase 7B Independent Acceptance Audit

**Audit date:** 2026-11-15  
**Disposition:** **NOT ACCEPTED for final Phase 7B sign-off**

The implementation has substantial evidence of correct isolated behavior, but the complete acceptance criteria are not independently established. In particular, there is no live authenticated browser → Spring Boot → FastAPI test, no rendered-UI test, and the Overview has a confirmed profile-error presentation defect.

## Audit scope and preservation

The audit independently inspected the Phase 7B implementation and test files, checked the existing implementation/API/test reports against the code, and reran the backend, ML-service, and frontend suites. It did not edit application source, change the existing reports, or alter any pre-existing worktree change.

The initial `git status --short` showed extensive pre-existing tracked and untracked changes, including Phase 5/6 research artifacts. Those changes were preserved. Only this audit report and [PHASE7B_ACCEPTANCE_TEST_MATRIX.md](./PHASE7B_ACCEPTANCE_TEST_MATRIX.md) are new audit deliverables.

## Independently verified

- The Spring dataset routes require authentication globally, then resolve dataset ownership using `DatasetAccessService`; profile and missingness read the stored base file or an owner-checked version path. Relevant implementation: [SecurityConfig.java](backend/src/main/java/com/aidataanalyst/security/SecurityConfig.java), [DatasetController.java](backend/src/main/java/com/aidataanalyst/controller/DatasetController.java), and [VersioningService.java](backend/src/main/java/com/aidataanalyst/service/VersioningService.java).
- Browser profile/missingness requests contain settings rather than row data. Spring constructs the ML payload from stored columns and records. The FastAPI `/api/ml/` middleware checks the internal key.
- The profiling implementation returns dataset and column summaries, descriptive numeric/categorical/date statistics, missingness counts and distributions, sentinel counts, and source metadata. The service tests contain synthetic expected-value assertions.
- The parser accepts CSV, XLS, and XLSX, applies row/column/cell limits, and stores the original upload bytes after parsing. The XLSX upload test verifies the exact bytes passed to storage; this is not a full database-backed upload/retrieval test.
- Profiling and missingness analysis do not write to the dataset file. The processing path reads stored bytes and constructs results; it does not call storage writes.
- Sentinel settings are optional. Null, numeric NaN, and whitespace-only strings are intrinsically missing; configured values are additionally considered missing. Zero and false are not intrinsically missing. The implementation does not classify missingness as MCAR, MAR, or MNAR.
- The Overview source maps server profile and missingness results into summary cards and bounded views. It limits the displayed column profile to 100 columns, missingness columns to 20, and row-distribution entries to 10.
- No database schema change or imputation implementation was found in the Phase 7B path inspected.

## Findings

### A-01 — Profile failures render zero-valued summary cards

**Severity:** Medium  
**Status:** Verified defect

When the profile request fails, `profile.summary` remains `null`. The Overview summary cards convert missing values to zero using fallbacks such as `Number(profile.summary?.row_count || 0)`. The visible profile-table error does not prevent these cards from displaying `0` rows, `0` columns, `0` cells, and `0` duplicates. In addition, the profile request's `finally` handler stops the numeric/categorical loading states, but does not populate their error fields; those panels can consequently show “No numeric/categorical columns” after a failed profile request. This is inconsistent with the required error states and can present a failed analysis as a valid empty result.

Evidence: [Overview.jsx](frontend/src/pages/Overview.jsx), summary metrics and request error/finalization handling; [NumericStatistics](frontend/src/pages/Overview.jsx) and [CategoricalStatistics](frontend/src/pages/Overview.jsx).

**Acceptance impact:** The UI error-state criterion is not met.

### A-02 — Documented 413 limit response does not match the stored-file gateway path

**Severity:** Low  
**Status:** Verified contract mismatch

The API contract describes an oversized dataset as returning 413. In the actual Spring flow, `DatasetStorageService.readStoredDatasetFromPath` first invokes `TabularFileParser.parse`. Parser size-limit failures are `IllegalArgumentException`s; the storage service maps those to 422 before the request can reach the FastAPI service's 413 handler. New uploads that exceed parser limits are rejected by `UploadController` as 400. Thus the documented 413 behavior is not the behavior for the normal stored-dataset profile/missingness path.

Evidence: [TabularFileParser.java](backend/src/main/java/com/aidataanalyst/service/TabularFileParser.java), [DatasetStorageService.java](backend/src/main/java/com/aidataanalyst/service/DatasetStorageService.java), [UploadController.java](backend/src/main/java/com/aidataanalyst/controller/UploadController.java), [MlServiceClient.java](backend/src/main/java/com/aidataanalyst/service/MlServiceClient.java), and [PHASE7B_API_CONTRACT.md](./PHASE7B_API_CONTRACT.md).

**Acceptance impact:** Processing is bounded, but the documented error contract is not verified and is inaccurate for the gateway's parser rejection path.

### A-03 — Deployment-level authenticated end-to-end flow is not verified

**Severity:** High  
**Status:** NOT VERIFIED

No live test exercised an authenticated upload, dataset selection, ownership check against persistence, stored-file read, internal-key FastAPI call, response rendering, and version selection in one running stack. Existing backend tests call controller methods with mocked collaborators; FastAPI tests call the ML application independently; frontend tests exercise a preview adapter rather than the React Overview component.

**Acceptance impact:** The end-to-end completion criterion cannot be signed off based on the available evidence.

### A-04 — React Overview rendering is not independently verified

**Severity:** Medium  
**Status:** NOT VERIFIED

The frontend tests verify the preview adapter's sample response and the production build compiles. They do not mount the Overview page, exercise its loading/error/empty states, or verify its rendered values and visualizations against an actual backend response. The defect in A-01 is apparent from source inspection, but success-state UI correctness remains unverified.

**Acceptance impact:** “Frontend displays the profiling and missingness results correctly” is not established by a build or preview-adapter test.

### A-05 — Some requested numeric/profile edge cases are not explicitly asserted

**Severity:** Low  
**Status:** Verified test-coverage gap

The profiling service tests cover numeric, categorical, Boolean, datetime, all-missing, constant, duplicate, mixed, empty, sentinel, and selected missingness outputs. They do not include a dedicated fully complete dataset case, and the numeric test does not assert all requested fields (notably min/max and quartile values). The API-route success test checks the mean and missing count, not the complete response shape. These omissions do not prove the implementation is incorrect; they limit the independent acceptance evidence.

**Acceptance impact:** Metrics are only partially verified against independent expected outputs.

## Independent test reruns

The following commands were run during this audit:

| Suite | Result |
|---|---|
| `cd backend && mvn -q test` | 57 tests; passed |
| `cd ml-service && python -m pytest -q` | 143 passed; 15 subtests passed |
| `cd frontend && npm test` | 17 passed |
| `cd frontend && npm run build` | Passed; Vite reported the main chunk is larger than 500 kB |
| `git diff --check` | Passed |

The Python suite emitted 77 warnings, including statsmodels frequency/convergence warnings, a NumPy warning, and a pandas downcasting deprecation warning. The full-stack journey described in A-03 was not part of these runs.

## Final conclusion

The stored-data authorization path, core profile calculations, parser support, and isolated service behavior have credible source and unit-test evidence. **Phase 7B is not accepted for final sign-off** because the Overview's failure state can report false zero metrics and the live authenticated cross-service workflow remains **NOT VERIFIED**. The report's claim of complete acceptance should remain qualified until those criteria are independently demonstrated.
