# Phase 7B Final Acceptance Audit

**Audit date:** 2026-11-15  
**Verdict:** **ACCEPTED for Phase 7B, with the documented version-state and environment limitations below.**

## Scope and preservation

This final audit evaluates the Phase 7B implementation after the scoped remediation. It does not implement imputation or start Phase 7C. The repository was already dirty with unrelated work, including research files and Phase 5/6 results; those changes were preserved. No commit or push was made.

## Saved-version lifecycle — live end-to-end verification

The test ran against the isolated project `ai-data-analyst-gap-audit`, with its own PostgreSQL and upload volumes.

1. Uploaded `phase7b-version-lifecycle.csv` through the authenticated UI. The base dataset was 4 rows by 2 columns and contained one duplicate row.
2. Ran cleaning with duplicate removal and outlier handling disabled. `POST /api/datasets/1/clean` returned **200** with 3 cleaned rows and `rows_removed: 1`.
3. `GET /api/datasets/1/versions` returned **200** and persisted version 1 (`dataset-1-version-1.csv`, operation `clean:none`, `rows_removed: 1`). A direct query of the isolated database returned `1|1|dataset-1-version-1.csv|clean:none`.
4. Before restore, `POST /api/datasets/1/profile` with `{}` returned **200**, 4 rows, source version `null`, and the original source hash. The same endpoint with `{"versionNumber":1}` returned **200**, 3 rows, source version 1, and the saved-version hash. `GET /api/datasets/1/records` still returned the 4-row base dataset, confirming version creation had not replaced it.
5. The frontend’s “Activate version 1” action called `POST /api/datasets/1/versions/1/restore`, which returned **200** and 3 records. The UI showed “Version 1” and the Overview profiled 3 rows.
6. This exposed a defect: before the fix, `/records` and profile returned 3 rows while `GET /api/datasets` still reported `rowCount: 4`. Restore now updates the persisted dataset dimensions in the same service transaction as the restore operation. After rebuilding the isolated backend and restoring again, `GET /api/datasets` reported 3 rows and 2 columns; `/records` returned 3 rows; profile returned 3 rows; and the version-history row remained present in PostgreSQL.
7. After a browser reload, the frontend displayed the restored 3-row data and dashboard metadata. Its “Version 1” label reset to “Saved data”: the active-version label is in-memory only, while the restored content is persisted in the base file. There is no separate active-version pointer in the database.

The saved-version and restored-base SHA-256 values differ because hashes cover exact file bytes: the saved CSV stores `1`, whereas restore parses it as a numeric and writes `1.0`. The returned records and profile statistics are equivalent. This behavior matches the API contract’s byte-hash definition.

## Legacy `.xls` — live end-to-end verification

A valid BIFF8 `.xls` fixture was generated using the already-cached Apache POI dependency; no dependency was installed. Authenticated `POST /api/datasets/upload` returned **201**:

```json
{"columnCount":4,"datasetId":3,"rowCount":2,"fileName":"phase7b-legacy-valid.xls"}
```

`GET /api/datasets/3/profile` returned **200** with 2 rows, 4 columns, 8 cells, and 1 missing cell. It extracted categorical `name`, numeric `age`, Boolean `active`, and datetime `date` columns and returned the expected statistics. The response SHA-256 (`0a5a4cda02a2b7bb7b7f5d48a8e9a911a98019b7b675cab724b1caa2d3cf3afe`) matched the generated source file; `GET /api/datasets/3/records` returned the two expected rows.

Negative cases used the authenticated HTTP upload route and returned JSON without creating datasets:

| Input | HTTP | Response |
|---|---:|---|
| Valid `.xls` workbook with a worksheet but no header row | 400 | `{"message":"The first worksheet must contain a header row."}` |
| Zero-byte `empty.xls` | 400 | `{"message":"A CSV or Excel file is required"}` |
| Corrupted `corrupted.xls` bytes | 400 | `{"message":"The Excel workbook is invalid or unsupported."}` |
| Unsupported `.ods` extension | 400 | `{"message":"Supported file formats are CSV, XLS, and XLSX."}` |

The dataset count remained 3 before and after these negative requests.

## Other independently verified behavior

- The authenticated browser → Spring Boot → FastAPI profiling path worked against an existing uploaded CSV. The UI showed expected dataset and missingness summaries, numeric/categorical/Boolean/datetime details, and row missingness summaries.
- XLSX upload and profiling worked through the authenticated application flow (verified in the preceding acceptance run).
- An empty header-only CSV produced a usable zero-row profile with no missing cells.
- The `-999` sentinel setting changed the computed missing count and percentage without altering the stored data; zero and false remained observed.
- A profile request containing forged browser `records` and `columns` still used the stored dataset's actual 3-by-5 shape, demonstrating that the client payload did not replace stored rows or schema.
- Unauthenticated gateway profile access returned 401. A different authenticated account's request for the dataset returned 404. FastAPI's internal profiling route without its service key returned 401.
- The profile response's stored-source SHA-256 matched the independently calculated original CSV hash.
- A file just above the 20 MiB file limit returned HTTP 413 with the documented JSON `message` through the frontend proxy and Spring; no dataset record was created. A 501-column file also returned JSON 413 without creating a record. The Nginx-only over-body-limit response was separately checked and was generic JSON.
- Browser-injected profile failure produced an explicit retryable error state rather than false zero metrics; retry recovered using the live API.
- Backend, ML-service, and frontend test suites passed, and the frontend production build succeeded.

## Limitations

- **Active-version label:** it resets after reload because it is client-only state. Restored data, dataset dimensions, version history, and reloaded dashboard state remain consistent.
- **Filesystem/database atomicity:** the service writes the restored file and updates the managed database entity in one request, but filesystem and PostgreSQL writes are not a single atomic transaction; no injected storage/commit failure test was performed.
- **Profile hash representation:** restore may rewrite numeric lexemes (for example `1` as `1.0`), changing the byte-level hash without changing the parsed data or statistics.
- **Complete UI/error matrix:** the real success, empty, retry, version-restore, and `.xls` flows were exercised; every loading, network, schema-error, and large-dataset rendering case was not.
- **Production behavior:** tests used an isolated local Compose project, not the deployed production environment.

See the detailed case-by-case status in [PHASE7B_FINAL_TEST_MATRIX.md](./PHASE7B_FINAL_TEST_MATRIX.md).

## Findings and disposition

The prior false-zero and 413 defects remain remediated. Both previously open gaps—live saved-version consistency and legacy `.xls` upload/profile/error behavior—are now independently verified. A restore-time stale-dimension defect was found, covered by a regression test, and fixed; the live check confirmed dataset metadata, records, version history, profile response, and frontend display agree after restore. **Phase 7B is accepted for its scoped acceptance criteria.** This is not a production deployment certification.

## Test results

| Check | Result |
|---|---|
| `cd backend && mvn -q -Dtest=UploadControllerTest,TabularFileParserTest,VersioningServiceTest test` | Passed; 13 tests, 0 failures, 0 errors |
| `cd backend && mvn -q test` | Passed; 71 tests, 0 failures, 0 errors |
| `cd frontend && npm test` | 22 passed |
| `cd ml-service && python -m pytest -q` | 380 passed, 1 skipped, 68 subtests passed; 77 warnings (run in the preceding acceptance pass; no ML-service source changed in this follow-up) |
| `cd frontend && npm run build` | Passed in the preceding acceptance pass; main chunk size warning (>500 kB) |
| `git diff --check` | Passed |
| Isolated live browser/API flows | CSV, XLSX, XLS, version lifecycle/restore, empty/malformed/unsupported upload responses, sentinel, 401/404 access, retry, and JSON 413 paths verified as detailed above |

