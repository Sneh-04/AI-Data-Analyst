# Phase 7C Implementation Plan

## Status and scope

This plan records the frozen, approved design baseline in
`PHASE7C_ARCHITECTURE_DECISIONS.md`, implementation mapping, and acceptance
evidence. The user separately authorized Phase 7C implementation; the
application code, migration, and focused tests are now present. This document
does not authorize production release or Phase 7D.

The worktree contains extensive unrelated and Phase 7B changes, including
changes to files listed below. Preserve those existing changes during any
remaining acceptance work; do not assume the checked-in branch is the
implementation baseline.

**Owner dispositions recorded 2026-11-16:** Product Owner and Technical Owner
approvals for the imputation, schema, reservation, retry/recovery, hashes,
timeouts, transfer bounds, privacy, and deletion contracts are recorded in
`PHASE7C_PRODUCT_OWNER_REVIEW_CHECKLIST.md`; do not request those decisions
again. The disposable Linux/ARM64 verification image has been built in an
isolated Colima profile; its exact runtime evidence is recorded in checklist
§5. That image is not production evidence. No production image identity was
supplied, so production verification is **NOT AVAILABLE**. The implementation
authorization was supplied separately and is not release authorization.

**Current acceptance status:** Final local verification on 2026-11-16 passed
99 backend tests, including 9 PostgreSQL integration tests
(0 failures/errors/skips), 161 ML tests plus 15 subtests (113 warnings), and
24 frontend tests plus production build. Fresh PostgreSQL 16.16 applied V1–V4;
the legacy upgrade case migrated V2→V4. The PostgreSQL suite covers both
ordered outcomes for deletion against reservation, source capture, and
publication. Exact 32 MiB request/response component boundaries and the
sanitized terminal oversized-result mapping are tested. A disposable
production-profile Spring/PostgreSQL/FastAPI/nginx browser flow also verified
upload, profile, NFCP-MI, provenance, idempotency, polling, restore, and
fail-closed deletion. The earlier zero-test run was caused by silently falling
back to H2 and aborting the JUnit class; the test now fails fast unless
PostgreSQL or Docker is available. The PostgreSQL advisory lock coordinates
participating Spring writer leases; it does not terminate/reap OS processes or
prove the production writer inventory. Actual production supervisor/reap,
writer-failure cases, independent deletion/privacy review, and production
image/supervisor identity remain open. Phase 7C is not accepted; Phase 7D
remains blocked.

**Latest test evidence and commands (2026-11-16):**

| Scope | Command | Result | Captured evidence |
|---|---|---|---|
| Backend + PostgreSQL | `DELETION_TEST_JDBC_URL=jdbc:postgresql://127.0.0.1:55432/phase7c_test_final DELETION_TEST_DB_USERNAME=<disposable test role> DELETION_TEST_DB_PASSWORD=<disposable test password> mvn -Dspring.security.user.password=<test-only> -f backend/pom.xml clean test` | 99 passed; 0 failures, errors, or skips. Nine PostgreSQL integration tests ran, including fresh V1–V4, V2→V4 upgrade, deletion/retry, both ordered outcomes for deletion/reservation/source-capture/publication, same-JVM second-registry drain, and sanitized privacy/error mapping. | `/Users/pawankumar/.copilot/session-state/9601f1f5-9a15-447b-a44e-69244253cdc7/files/phase7c-once-backend-postgres-final.log` |
| ML service | `cd ml-service && python3 -m pytest -q` | 161 passed, 15 subtests passed; 113 warnings. Full 32 MiB request and result serializer boundaries passed at limit−1, limit, and limit+1. | `/Users/pawankumar/.copilot/session-state/9601f1f5-9a15-447b-a44e-69244253cdc7/files/phase7c-once-ml-tests-final.log` |
| Frontend | `cd frontend && npm test && npm run build` | 24 passed; build succeeded with the existing >500 kB chunk-size warning. | `/Users/pawankumar/.copilot/session-state/9601f1f5-9a15-447b-a44e-69244253cdc7/files/phase7c-once-frontend-tests-build-final.log` |
| Disposable full-stack browser flow | Production-profile Spring + PostgreSQL 16.16 + real FastAPI + nginx frontend: upload, profile, dedicated NFCP-MI, authenticated status/idempotency checks, provenance, and restore. | Run completed: 800 rows × 5 columns, 231 cells filled, 0 unresolved; all observed numeric values equal under decimal comparison and non-numeric observed values matched. Source/output hashes matched stored bytes. Deletion remains fail-closed. | `/Users/pawankumar/.copilot/session-state/9601f1f5-9a15-447b-a44e-69244253cdc7/files/phase7c-once-browser-e2e-report.json` |

The PostgreSQL image used for testing was `pgvector/pgvector:pg16`,
`sha256:484e838076e04939d27d3e176e91c86eea96236126023be8d3059761122e579f`;
this disposable database image is not the production ML image. The test log
records a clean public-schema migration to v4 and the legacy upgrade test to
v4. The inter-registry test uses two registry objects in one test JVM against
the same PostgreSQL database; it is not evidence of actual process
termination/reaping or an independently deployed multi-process test.

The local synthetic-marker test passed: the marker was absent from the
sanitized ML-failure response and captured test output. Captured Spring and ML
runtime logs also passed a bounded scan for known content markers, stored
hashes, storage paths, generated-password output, and test-only credentials.
This is limited local evidence, not independent review of production logs,
traces, analytics, or telemetry. The disposable ML runtime evidence, lock
hash, and frozen ADR hash are recorded in the checklist. Production
verification remains **NOT AVAILABLE** because no production image digest or
target platform was supplied.

### Final closure-readiness cross-check — 2026-11-16

The saved backend, ML, frontend, disposable browser, runtime build, and runtime
inspection evidence was independently re-hashed during this pass. Exact paths,
SHA-256 values, test totals, and the unchanged ADR hash are recorded in
`PHASE7C_PRODUCT_OWNER_REVIEW_CHECKLIST.md` §6. The current repository contains
local Dockerfiles and a development `docker-compose.yml`, but no production
deployment manifest, deployed image identity, target platform, or supervisor
provider. The default supervisor remains unavailable and fail-closed.

The verified deletion tests cover reservation/source-capture/publication race
orderings, same-JVM PostgreSQL writer coordination, missing/invalid/failed
supervisor receipts, local drain timeout, cleanup failure, and retry. They do
not prove process crash/reap, lost acknowledgements, open-handle closure,
post-reap recreation prevention, or real supervisor timeout behavior.
Automated privacy assertions and the bounded disposable runtime-log scan are
not independent approval; the evidence package has no complete captured trace
and public error-response set. No additional application-code defect was
identified in this closure review, and no application code or tests were
changed. Production inputs and independent review actions are listed in
checklist §6. Phase 7C remains blocked and Phase 7D remains prohibited until
all listed gates and Product Owner acceptance pass.

## 1. Pre-implementation repository baseline (historical)

| Area | Verified current behavior | Relevant files |
|---|---|---|
| Upload and parsed data | Spring accepts CSV, XLS, and XLSX. Upload bytes are parsed and stored; the `Dataset` entity does not currently retain an original-upload hash. The parser bounds tables to 200,000 data rows, 500 columns, and 2,000,000 cells. | `backend/src/main/java/com/aidataanalyst/controller/UploadController.java`, `backend/src/main/java/com/aidataanalyst/entity/Dataset.java`, `backend/src/main/java/com/aidataanalyst/service/TabularFileParser.java` |
| Current cleaning trust boundary | `DatasetController.clean` forwards the caller's request body to FastAPI and saves returned rows through `VersioningService`. Current frontend cleaning sends its in-memory `records`; ownership of the dataset does not establish that those rows came from the stored dataset. | `backend/src/main/java/com/aidataanalyst/controller/DatasetController.java`, `backend/src/main/java/com/aidataanalyst/service/VersioningService.java`, `frontend/src/pages/Cleaning.jsx`, `frontend/src/api/client.js` |
| Version and restore | Result files are written as CSV and referenced by `dataset_versions`. `VersioningService` uses a pessimistic dataset-row lock for result version creation and restore. Restore rewrites the mutable base file. The current storage write path is not a staged atomic publish protocol. | `backend/src/main/java/com/aidataanalyst/service/VersioningService.java`, `backend/src/main/java/com/aidataanalyst/repository/DatasetRepository.java`, `backend/src/main/java/com/aidataanalyst/service/DatasetStorageService.java`, `backend/src/main/java/com/aidataanalyst/entity/DatasetVersion.java` |
| Current stored-source profiling | Phase 7B reads owner-authorized stored bytes, accepts an optional owned saved version, applies explicit sentinels, and returns aggregate analysis with the exact selected-file SHA-256. It does not return dataset rows. | `PHASE7B_API_CONTRACT.md`, `backend/src/main/java/com/aidataanalyst/controller/DatasetController.java`, `backend/src/main/java/com/aidataanalyst/dto/DatasetAnalysisOptions.java`, `backend/src/main/java/com/aidataanalyst/service/DatasetStorageService.java`, `ml-service/app/services/profiling_service.py` |
| ML routes and auth | `app/main.py` registers `/api/ml/...` routers and enforces `X-Internal-Key`. The 32 MiB streamed body guard currently applies to profiling endpoints. | `ml-service/app/main.py`, `ml-service/app/routers/cleaning.py`, `ml-service/app/models/schemas.py` |
| Imputation behavior | Shared fill logic has NFCP-MI configuration and a marginal bootstrap path for some ineligible inputs. It also applies categorical mode; current name heuristics can automatically exclude identifier-like columns. The dedicated product route must reject NFCP-ineligible cases and must require identifier confirmation rather than silently using those behaviors. | `ml-service/app/services/cleaning_service.py`, `ml-service/app/services/imputation_config.py`, `ml-service/app/services/imputation_validation.py` |
| Missing values and resource ceilings | Phase 7B semantics treat null/NaN, parser-produced blanks, and whitespace-only strings as missing; literal text is observed unless explicitly configured as a sentinel. Sentinel matching is implemented in profiling. Defaults are 20 MB per file, 25 MB per multipart request, 26 MB Nginx request body, 200,000 rows, 500 columns, 2,000,000 cells, and a 32 MiB Spring-to-FastAPI profiling body. | `PHASE7B_API_CONTRACT.md`, `backend/src/main/java/com/aidataanalyst/service/TabularFileParser.java`, `backend/src/main/java/com/aidataanalyst/service/DatasetStorageService.java`, `frontend/nginx.conf`, `ml-service/app/main.py` |
| ML client timeouts | The shared Spring `RestTemplate` defaults to 5-second connect and 90-second read timeouts. Pooled inference uses a separate 120-second read timeout; do not silently change that unrelated path. | `backend/src/main/java/com/aidataanalyst/Application.java`, `backend/src/main/java/com/aidataanalyst/service/MlServiceClient.java` |
| Dataset deletion | `prepare` marks the dataset deletion-pending and its `DatasetDeletionJob` in progress, then enumerates base/version/report files. The service deletes files before completing database deletion; a failure marks the job failed and a repeated delete request retries. Run/snapshot artifacts and active-run coordination must be added to this lifecycle. | `backend/src/main/java/com/aidataanalyst/service/DatasetDeletionTransactionService.java`, `backend/src/main/java/com/aidataanalyst/service/DatasetDeletionService.java`, `backend/src/main/java/com/aidataanalyst/entity/DatasetDeletionJob.java`, `backend/src/main/java/com/aidataanalyst/repository/DatasetDeletionJobRepository.java` |
| Migrations and tests | Flyway migrations currently end at V3. Production Hibernate configuration validates rather than creates the schema. Existing backend tests include PostgreSQL/Testcontainers deletion coverage; the frontend runner is Node's built-in `node --test` and has no current React component test framework. | `backend/src/main/resources/db/migration/`, `backend/pom.xml`, `backend/src/test/java/com/aidataanalyst/controller/DatasetDeletionPostgresIntegrationTest.java`, `frontend/package.json` |

### Verified dependencies and tooling

- **Backend:** Java 21, Spring Boot 3.3.3, Spring Data JPA/Security/Validation,
  Flyway with PostgreSQL support, Apache POI for Excel, JUnit/Spring test
  support, and Testcontainers. PostgreSQL is the production database.
- **ML service:** The source requirements declare FastAPI 0.115.0, Pydantic
  2.8.2, pandas 2.2.2, NumPy 1.26.4, and scikit-learn 1.5.1. A universal
  Python 3.11 hash lock was independently re-resolved with matching package
  pins/hashes. The Dockerfile pins an immutable base-image index digest and
  installs only hash-verified binary wheels. A disposable Linux/ARM64 image
  built and ran; see checklist §5 for Python patch, dependency/native-library,
  estimator, image-ID, and log evidence. No production image identity exists,
  so production verification is **NOT AVAILABLE** and must not be inferred
  from this local image.
- **Frontend:** React 18, React Router, Axios, and Node's built-in test runner.
- No new dependency is required by this plan. Keep current runtime versions and
  use existing test infrastructure unless a separately justified gap is found.

## 2. Approved decisions mapped to repository changes

The paths below are the approved implementation map. Dedicated API, ML,
persistence, deletion coordination, frontend, and focused-test modules have
been added or updated under separate user authorization. The migration is
present and verified against a fresh PostgreSQL 16.16 database; see the latest
acceptance command/results above. The full writer-failure lifecycle matrix
remains incomplete.
The new PostgreSQL integration tests exercise both ordered outcomes for
deletion against reservation, source capture, and publication. Process-failure
and post-reap races remain untested.
Preserve unrelated worktree changes.

For path shorthand in the matrix, Java `controller/`, `dto/`, `service/`,
`entity/`, and `repository/` paths are under
`backend/src/main/java/com/aidataanalyst/`; ML `routers/`, `models/`, and
`services/` paths are under `ml-service/app/`; frontend `pages/`, `api/`, and
`components/` paths are under `frontend/src/`. Backend test filenames are under
`backend/src/test/java/com/aidataanalyst/` in the matching package; ML test
filenames are under `ml-service/tests/`; frontend test filenames are under
`frontend/tests/`.

| # | Approved decision | Spring/backend targets | ML-service targets | Frontend targets | Database targets | Focused test targets |
|---:|---|---|---|---|---|---|
| 1 | Dedicated `/imputations`; harden `/clean` | New `controller/ImputationController.java`; `controller/DatasetController.java`; new request/response DTOs; `service/MlServiceClient.java`; `service/VersioningService.java` | New `routers/imputations.py`; `main.py`; `models/schemas.py` | `pages/Cleaning.jsx`; `api/client.js`; `api/DatasetContext.jsx` | No schema required for routing alone; run schema is covered by #7 | `DatasetControllerTest.java`; new `ImputationControllerTest.java`; new `test_imputations_api.py`; focused frontend request-helper tests |
| 2 | Reject NFCP-ineligible runs; no marginal fallback | Validate/translate eligibility errors in new imputation service and `MlServiceClient.java` | New adapter plus `services/cleaning_service.py` and `services/imputation_validation.py`; retain shared research configuration | Show an actionable rejected state; never present a substituted method as success | Persist rejection/run state only as defined by the run lifecycle | New API/eligibility tests; `test_cleaning_imputation.py`; `test_imputation_config.py` |
| 3 | Identifier heuristics suggest only; user confirms | New request/response DTOs and validation for confirmed identifiers | `services/imputation_validation.py` exposes suggestions separately from applied identifiers; adapter consumes only confirmed identifiers | `pages/Cleaning.jsx` presents suggestions and requires explicit confirmation | Persist suggestion result and confirmed choice as effective settings, not as row data | New API tests for suggestion versus confirmation; Python tests for no implicit exclusion; frontend helper/interaction acceptance |
| 4 | Phase 7B missing-value semantics; explicit sentinels only | Reuse Phase 7B option limits and exact-version source loading; new DTO validation | New adapter/schema reuses semantics from `services/profiling_service.py`; isolate from legacy `normalize_missing_values` behavior in `cleaning_service.py` | Show/configure only explicit sentinel values | Store effective sentinel values and policy version in run metadata | Extend `test_profiling_service.py` with parity cases; new imputation tests for literal text, nulls, whitespace, zero/false, and sentinels |
| 5 | Whole-run rejection for unsupported cases; categorical mode with deterministic tie-breaking | Map typed validation/eligibility errors to sanitized public responses | Dedicated adapter, `models/schemas.py`, and validation services implement the approved policy | Display supported/rejected columns without partial-success wording | Store resolved per-column methods and failure code, never repair values | Dedicated type-policy tests are present; suite results are summarized above |
| 6 | Seed 42, fixed 20 draws, versioned configuration ID | New orchestration service sends fixed seed, draw count, and configuration identity; `MlServiceClient.java` | `services/imputation_config.py`, `services/cleaning_service.py`, new route/schema | Display the effective configuration identity where appropriate; do not offer seed/draw controls | Persist effective normalized settings, versions, runtime/build provenance | Extend `test_imputation_config.py`, `test_cleaning_imputation.py`; new adapter and persistence provenance tests |
| 7 | Separate durable run record and typed source snapshot | New `entity/ImputationRun.java`, `entity/ImputationSourceSnapshot.java`, repositories, `service/ImputationRunService.java`, transaction service, storage/deletion integration; extend `DatasetDeletionTransactionService.java`, `DatasetDeletionService.java`, and as needed `entity/DatasetDeletionJob.java` / `repository/DatasetDeletionJobRepository.java` | No database or filesystem access; internal adapter remains stateless | Render run state; source snapshots are not selectable results | New Flyway migration; separate run and source-snapshot tables; source snapshot must not be a `DatasetVersion` result | New repository/service tests; PostgreSQL migration and lifecycle integration tests; deletion unit/PostgreSQL tests |
| 8 | `no_changes`; no output version | New orchestration/service response path; do not call result-version creation for a no-op | Adapter returns aggregate no-change outcome, without fabricating a result | Render terminal no-op distinctly from saved output | Persist terminal idempotent run record with null output-version reference | Service/controller tests assert no version/file; PostgreSQL replay test |
| 9 | Retain Phase 7B resource ceilings and current timeout defaults | `DatasetStorageService.java`, `TabularFileParser.java`, `Application.java`, `MlServiceClient.java`; align gateway/proxy handling only as required | `main.py` body limit for new route and matching row/column/cell checks | Preserve bounded request/response handling; inspect `frontend/nginx.conf` and browser deadline behavior | No limit increase migration | Extend storage/parser and API limit tests; verify 413 before ML; timeout mapping tests |
| 10 | No preview by default; authenticated, requested, bounded preview | New DTO/controller response; enforce owner check and response cap | New adapter may return bounded server result for Spring persistence; no preview values in logs | Explicit opt-in; disabled initially; render only bounded response | Do not persist preview cells in run metadata | Controller tests for absent-by-default, authorized opt-in, bounds, and no persistence; frontend opt-in tests |
| 11 | 202 for in-progress duplicate; authenticated polling | New status controller/DTO and owner-scoped query; reservation service returns stable run ID | No polling/auth responsibility in FastAPI | `api/client.js` polling method and `pages/Cleaning.jsx` run-state handling | Approved run state and unique `(dataset_id, idempotency_key_digest)` constraint in §7.1.6 | Controller tests for 202, status ownership, terminal states; PostgreSQL same-key concurrency test |
| 12 | Retain original-upload hash according to dataset lifecycle | `controller/UploadController.java`, `entity/Dataset.java`, `service/DatasetDeletionTransactionService.java`, `service/DatasetDeletionService.java` | No ML change | No direct UI exposure required | Migration adds nullable original-upload SHA-256 column; existing rows remain unknown/null | `UploadControllerTest.java`, `DatasetStorageServiceTest.java`, deletion unit and PostgreSQL integration tests |
| 13 | Defer canonical parsed-data hash in v1 | Ensure public/internal DTOs and response serializers expose no canonical hash | No canonicalization code | No canonical-hash display | Migration contains no canonical-data-hash field | Contract and persistence tests distinguish original-upload, source-artifact, and `outputFileSha256`; assert that canonical parsed-data hash is absent in v1 |

Proposed new implementation/test files, with exact repository-relative paths:

- `backend/src/main/java/com/aidataanalyst/controller/ImputationController.java`
- `backend/src/main/java/com/aidataanalyst/dto/ImputationRequest.java`
- `backend/src/main/java/com/aidataanalyst/dto/ImputationResultResponse.java`
- `backend/src/main/java/com/aidataanalyst/dto/ImputationStatusResponse.java`
- `backend/src/main/java/com/aidataanalyst/entity/ImputationRun.java`
- `backend/src/main/java/com/aidataanalyst/entity/ImputationSourceSnapshot.java`
- `backend/src/main/java/com/aidataanalyst/repository/ImputationRunRepository.java`
- `backend/src/main/java/com/aidataanalyst/repository/ImputationSourceSnapshotRepository.java`
- `backend/src/main/java/com/aidataanalyst/service/ImputationRunService.java`
- `backend/src/main/java/com/aidataanalyst/service/ImputationReservationTransactionService.java`
- `backend/src/main/resources/db/migration/V4__imputation_runs_and_source_snapshots.sql`
- `backend/src/test/java/com/aidataanalyst/controller/ImputationControllerTest.java`
- `backend/src/test/java/com/aidataanalyst/service/ImputationRunServiceTest.java`
- `backend/src/test/java/com/aidataanalyst/service/ImputationReservationPostgresIntegrationTest.java`
- `ml-service/app/routers/imputations.py`
- `ml-service/tests/test_imputations_api.py`
- `frontend/src/api/imputationRequests.js` and
  `frontend/tests/imputationRequests.test.js` if a pure request builder is
  needed to test the settings-only contract with the existing Node runner.

## 3. Approved API contracts and implementation plan

These shapes follow the ADR and the Product Owner/Technical Owner approvals
recorded in the checklist. They are implementation requirements, not
outstanding approval requests. Separate user implementation authorization is
recorded above; these approvals remain distinct from release authorization.

### 3.1 Authenticated Spring imputation request

Approved request:

```http
POST /api/datasets/{id}/imputations
Authorization: Bearer <JWT>
Idempotency-Key: <client-generated stable key>
Content-Type: application/json
```

```json
{
  "versionNumber": 2,
  "method": "nfcp_point_fill",
  "categoricalPolicy": "mode",
  "sentinelValues": [],
  "identifierColumns": ["record_id"],
  "domainConstraints": {
    "age": {"minValue": 0, "maxValue": 120, "integer": true}
  },
  "includePreview": false
}
```

- `versionNumber` is optional and must resolve to a version owned by the
  authenticated dataset owner. If absent, the server selects the current base
  file and captures it under restore coordination.
- The browser sends settings only. Reject `records`, columns/schema supplied as
  authority, dataset IDs in the body, storage paths, output paths, seed/draw
  overrides, experimental MNAR inputs, and unknown fields.
- Apply seed `42`, 20 draws, and the contracted configuration ID on the server.
- `identifierColumns` represents user-confirmed choices only. Heuristic
  suggestions must be separately returned and never silently applied.
- Sentinel validation must retain the Phase 7B limits: no more than 50
  non-blank values, each at most 128 characters. Reuse its exact canonical
  matching semantics.
- Do not call the general `/clean` transformations from this route.

### 3.2 Hardened general `/clean`

Keep `/api/datasets/{id}/clean` for the existing general cleaning capability,
but replace the client-row trust path with a strict settings-only request.
Spring must load the owner-authorized base or selected stored version, construct
the internal FastAPI request from those stored rows, and persist only the result
derived from that source. Reject caller-supplied rows; do not retain a
compatibility fallback that saves browser-computed rows.

The general cleaning path may continue to expose its explicitly selected
duplicate/outlier operations. The dedicated imputation path must not run those
operations. Coordinate client/server rollout so no deployed client silently
depends on the old body shape:

- Activate the settings-only frontend and the enforcing Spring contract
  atomically, or use a gated cutover that prevents cleaning requests until both
  sides are ready. Do not deploy backend enforcement while the current client
  still sends `records`, and do not keep a fallback that persists those rows.
- If coordinated activation is unavailable, disable the cleaning action (or
  place it in a maintenance state) until the compatible frontend/backend pair
  is ready. Any temporary deployment state must still reject browser-supplied
  rows and use owner-authorized stored data only.
- Roll back only to a compatible, source-authorized pair. Never roll back the
  backend to the caller-row persistence behavior. If the frontend must be
  rolled back independently, leave the hardened backend in place and disable
  the incompatible action until a compatible client is restored.

### 3.3 Internal FastAPI adapter

Approved internal route: `POST /api/ml/imputations`, protected by existing
`X-Internal-Key` middleware. Its strict schema should carry the versioned
request schema, exact source-artifact identity, Spring-loaded records, fixed
method/seed/draw/configuration, Phase 7B missing-value policy and sentinels,
confirmed identifiers, and validated domain constraints.

FastAPI must:

1. Reject unknown or malformed fields and enforce defensive body/table limits.
2. Apply the Phase 7B missing-value semantics without the legacy route's
   broader missing-token conversion.
3. Reject an ineligible NFCP-MI run instead of calling the shared marginal
   fallback.
4. Preserve all observed values, row order/count, columns, duplicates, and
   outlier values.
5. Return internal completed rows to Spring for persistence and bounded,
   value-free diagnostics. Do not return/store cell-level repair logs or log
   records. General logs, traces, analytics, and error messages must exclude
   cell values, repair logs, column names, aggregate statistics, per-column
   method resolution, preview data, raw settings, fingerprints, hashes, and
   other sensitive run metadata. Emit only sanitized event/error codes and
   non-sensitive correlation data.
6. Serialize the complete successful result body (all rows and diagnostics)
   under the separate internal-result byte limit in Section 7.1.2.1, measured
   over the complete uncompressed UTF-8 JSON entity bytes. Do not send a
   partial JSON body or truncate rows. The internal result cap is independent
   of the internal request-body cap, profiling request guard, and public
   response/preview caps.

### 3.4 Idempotency and authenticated status polling

Require an idempotency key for each logical run. A same-key retry must first
resolve the durable reservation. If the preliminary source selector or
normalized effective settings differ, return 409. A matching request attaches
to the existing run; if in progress, return 202 with a non-sensitive run
identifier and status URL. Approved polling route:

```http
GET /api/datasets/{id}/imputations/{runId}
Authorization: Bearer <JWT>
```

Implement the approved path and status/recovery contract in §7.1.4, including
the deletion-fenced `CANCELLED` state and sanitized reason.
Check both dataset ownership and run-to-dataset relationship for every poll.
Status responses must not reveal stored paths, rows, cell values, stack traces,
or credentials.

### 3.5 Completion, no-op, preview, and errors

- Successful output: return `completed`, run ID, source identity and
  `sourceArtifactSha256`, result version and `outputFileSha256`,
  method/configuration, effective seed/draws, aggregate counts, and per-column
  method/status.
- No-op: return `no_changes`, zero imputed cells, `output: null`; persist the
  terminal run, but create no result version/file. A replay returns that same
  terminal outcome.
- Preview: omit by default. When explicitly requested by the authenticated
  owner, return only the approved bounded preview in §7.1.2 and never
  store/log it. Enforce the specified row, column, preview-byte, and complete
  response-byte bounds.
- Hash names must remain distinct: original-upload hash is over original upload
  bytes; source-artifact hash is over the exact selected immutable source bytes;
  `outputFileSha256` is over the exact serialized output bytes persisted.
  Canonical parsed-data hash is deferred and absent in v1.
- Keep error mapping consistent with the ADR: 401 authentication, 400 malformed
  options, 404 non-owned/missing dataset or version, 413 request/input resource
  limit only, 422
  unsupported/ineligible input, 409 conflicting key reuse, 202 matching
  in-progress duplicate, 503 unresolved reservation-database outcome, 502 ML
  failure, and 504 ML timeout/uncertain execution. Sanitize all error bodies.
  An oversized internal ML result body is a sanitized public 502, not a 413
  input/request-limit response.
  Optional preview overflows are reduced/omitted, not mapped to 413; an
  oversized required response envelope uses the distinct approved 422
  contract in Section 7.1.2.

## 4. Persistence and source-version design

### 4.1 Approved Flyway migration design (not applied)

Create a new migration after the existing V3 migration, provisionally
`backend/src/main/resources/db/migration/V4__imputation_runs_and_source_snapshots.sql`.
Use the approved run/source/artifact schema and state constraints in §7.1.6;
the migration remains unapplied until separate implementation authorization.

The migration should:

1. Add a nullable SHA-256 column to `datasets` for the exact original-upload
   bytes. New uploads populate it. Existing rows stay null if their original
   upload bytes/hash cannot be verified; do not reconstruct it from current
   parsed or serialized files.
2. Add an `imputation_runs` table with a stable run ID, dataset FK, unique
   `(dataset_id, idempotency_key_digest)` scope, preliminary/final fingerprints,
   source selector, state, attempt/lease/fencing metadata, effective settings
   JSON, source reference, nullable result-version reference, timestamps, and a
   sanitized failure code. Do not store rows, cell values, preview data, or
   service credentials.
3. Add a typed source-snapshot table separate from `dataset_versions`, with a
   run/dataset relationship, server-generated artifact reference, exact
   source-artifact hash, source-selection metadata, and capture/binding
   lifecycle. Snapshots are provenance artifacts and cannot be selected,
   listed, or restored as cleaning results.
4. Use PostgreSQL constraints/indexes for uniqueness and valid state
   transitions where practical. Preserve production `ddl-auto: validate`.
5. Omit a canonical parsed-data hash field and any active-version pointer.

Keep completed imputation results in the existing result-version lifecycle
unless contract review identifies a type/visibility gap. Source snapshots do
not become `DatasetVersion` rows. Filesystem and PostgreSQL are not one atomic
transaction: stage and verify bytes, publish the file, then commit result/run
metadata with compensation and reconciliation so incomplete outputs are never
visible. Do not claim cross-resource atomicity.

### 4.2 Hash and file lifecycle

- At upload, hash the exact `MultipartFile` bytes and persist that as the
  original-upload hash on `Dataset`.
- At run time, snapshot the exact selected base/version artifact bytes under
  restore coordination. Compute and persist its `sourceArtifactSha256` before
  parsing/execution. Do not use a hash of parsed rows or reserialized XLS/XLSX
  as either file hash.
- Serialize output into a unique run/fencing-token staging path, validate it,
  calculate `outputFileSha256`, and atomically publish on the same filesystem
  where supported. Never expose a staging file as a result version.
- Store paths as storage-root-relative, server-generated references; validate
  path containment in storage helpers.
- Extend dataset deletion planning to remove source snapshots, run-owned
  staging/orphan artifacts, existing output versions, and the retained
  original-upload hash according to the existing deletion lifecycle.

Deletion must coordinate with active run leases rather than deleting files
while a worker can still use or recreate them. Under the existing dataset-row
lock, transition the dataset to its deletion-pending state, reject new runs,
terminalize/fence nonterminal runs, and prevent any later result publication.
The deletion job must include every source, staging, and output artifact. Keep
the job retryable and do not complete database deletion until active workers
have been positively stopped/reaped and cleanup has been verified. Lease
expiry alone is not proof of worker termination. A worker that returns after
being fenced must discard its staged output; the final cleanup sweep occurs
after worker quiescence so no late write can recreate artifacts. Same-key
retries after deletion begins must not resume processing. Until a
positive worker-stop and post-stop cleanup guarantee exists, permanent
deletion and release remain blocked.

### 4.3 Transaction and concurrency protocol

1. Authenticate and resolve active dataset ownership, validate request fields,
   source selector, normalized settings, and limits. Compute a preliminary
   fingerprint without rows or cell values.
2. In a short transaction against the authoritative PostgreSQL primary,
   acquire the dataset row lock using the same dataset-level coordination as
   deletion and restore (the current
   `DatasetRepository.findActiveOwnedByIdForUpdate` is a pessimistic write
   lock). While holding it, recheck owner and `ACTIVE` state before creating a
   new durable reservation. A deletion-pending dataset cannot receive a new
   reservation. Resolve an existing same-key reservation under the same lock;
   conflicting preliminary fingerprints return 409. Commit the unique
   reservation before releasing the transaction. Source access/copy and ML are
   forbidden until that commit is acknowledged or a committed matching
   reservation is authoritatively found.
3. On definitive insert/rollback failure, stop before source capture/ML and
   return a sanitized retryable service error. On ambiguous commit, query the
   same key via a fresh primary connection. Reuse a matching committed row;
   return 409 for conflicting fingerprint; retry insertion only after a
   reliable lookup confirms no row. If lookup is unavailable/uncertain, stop
   with retryable 503 and do no processing. Before continuing after an
   authoritative lookup, reacquire the dataset lock and recheck ownership,
   active state, and run fencing state.
4. A uniqueness conflict is resolved by same-key lookup. Concurrent requests
   must converge on one durable reservation. Only the reservation owner may
   establish the initial source binding.
5. Before capture, acquire the same dataset row lock and recheck owner,
   `ACTIVE` state, reservation state, and fencing token. Capture the selected
   exact file into a run-specific staging artifact under this lock. Publish
   the immutable snapshot, persist its typed reference and hash, then
   conditionally bind the final fingerprint/source identity with the
   reservation's fencing token. If deletion has set the dataset pending or
   fenced the run, do not capture or bind. Release the dataset lock before ML.
6. Every replay uses the already-bound immutable artifact, even if the base
   file has changed. If snapshot publication occurred but binding did not,
   recover and verify that same run-specific artifact. Do not silently capture
   a new base under the same key. If the exact artifact cannot be recovered,
   fail safely; the exact recovery state/lease policy must be frozen before
   coding.
7. ML retries, if allowed by the final state contract, use the same bound
   source, effective settings, seed/configuration, and a current lease/fencing
   token. A timeout is uncertain, not success. A stale attempt cannot publish.
8. For output, stage and validate, then acquire the dataset lock to allocate a
   result version and publish the result file and result/run metadata with
   explicit compensation and reconciliation. Recheck active state and
   ownership and the current run fencing token at publication. On an
   ambiguous database commit, query by run/version identity before deleting
   or retrying any file operation. Incomplete versions are never listable or
   restorable.
9. A no-op persists its terminal run but has no output version. A fresh logical
   operation requires a new idempotency key.

**Approved deletion/run coordination:** The application implements the
dataset-row serialization, run fencing, and retryable cleanup portions of this
contract. Deployment-wide supervisor stop/reap and independent verification
remain release gates. The approved contract is to extend the existing
`prepare -> delete files -> complete` lifecycle. `prepare` marks the dataset
deletion-pending and its `DatasetDeletionJob` in progress under the dataset row
lock using `DatasetRepository.findOwnedByIdForUpdate` (verified as a
`PESSIMISTIC_WRITE` query), rejects new reservations, fences and terminalizes every nonterminal
imputation run (`CANCELLED` with a sanitized
dataset-deletion reason), and collects source/staging artifacts. The same row
lock linearizes deletion against result publication. If deletion acquires it
first, later publication fails active-state/run-token checks; if publication
commits first, deletion includes and removes that result.

Reservation uses `findActiveOwnedByIdForUpdate` (also verified as a
`PESSIMISTIC_WRITE` query) and checks `ACTIVE` while holding the dataset row
lock. The same lock is the serialization point for reservation versus deletion:

- **Reservation acquires the lock first:** If active, it commits one durable
  reservation before releasing the lock. Deletion then acquires the lock,
  marks the dataset pending, and fences/terminalizes the run. A capture that
  has not yet acquired the lock must fail its active-state/fencing recheck and
  perform no source capture or ML. If capture acquired the lock and bound the
  snapshot before deletion, deletion fences the run and includes that snapshot
  in cleanup. In either case, the fenced run cannot publish a visible result.
- **Deletion acquires the lock first:** It marks the dataset pending before
  releasing the lock. A later reservation cannot obtain an active-owned row,
  so it creates no durable active run and performs no source capture or ML.
- **Publication ordering:** Result publication must acquire the same dataset
  row lock and recheck `ACTIVE` plus the current fencing token. If deletion
  committed the pending state first, publication is rejected; if publication
  committed first, deletion sees and removes that result. No result may become
  visible after the deletion-pending transition commits.

These are approved coordination requirements, not claims that current deletion
code already coordinates imputation runs. The existing
`DatasetDeletionTransactionService.prepare` locks the dataset row, marks it
deletion-pending, and enumerates current base/version/report files; the
imputation reservation, run fencing, and snapshot cleanup integration remain
future work.

An in-flight ML request may not be cancellable. Do not delete files or complete
the database deletion while any process can still use or recreate an artifact.
Ignore late ML responses and require the worker to discard staged output after
its fencing check. If worker stop cannot be positively verified, leave the
dataset deletion-pending, keep the deletion job incomplete/retryable, and
return the existing incomplete-deletion response; a repeated delete request
reruns the stop/check/cleanup sequence. Only after positive worker quiescence
may the service remove source, staging, and output artifacts, verify a final
empty-namespace sweep, and complete database deletion. Lease expiry is
insufficient evidence of quiescence. A failed cleanup never re-enables
processing. Same-key retries after deletion begins must not resume processing.
This technical guarantee is currently unverified and is a release blocker.

**Required race test:** Pause a run after source binding and while its ML call is
in flight, start deletion, then release the ML response. Assert the run is
terminalized/fenced, no result version becomes visible, late output staging is
removed, the deletion job completes only after cleanup, and a same-key replay
cannot restart the run. Also test publication winning the dataset lock first
and confirm deletion subsequently removes the published result.

`DatasetRepository.findActiveOwnedByIdForUpdate` already supplies the current
dataset-row lock used by result saving and restore. Verify every writer and
restore path shares that coordination, and make base-file replacement atomic
where supported. Avoid holding a database transaction/row lock across the ML
call. Use a separate Spring transactional bean or explicit transaction
template for the reservation commit boundary so self-invocation cannot make
the source capture happen before transaction commit.

### 4.4 Provenance fields

Persist validated structured metadata sufficient to reproduce and audit the
run, without dataset cell values:

- request schema and configuration IDs;
- `nfcp_point_fill`, seed `42`, draw count `20`, BayesianRidge estimator,
  posterior sampling, randomized feature order, and 20 iterations; persist the
  versioned configuration contract and resolved per-draw seed schedule and
  output-affecting settings defined by the reviewed 7.1.3 contract;
- Phase 7B missing-value policy version and explicit sentinels;
- dataset/source selector, selected version identity, `sourceArtifactSha256`,
  `originalUploadedFileSha256` when known, and `outputFileSha256`, each with
  its distinct byte-level meaning;
- categorical policy, approved `first_observed_v1` tie policy, confirmed
  identifier choices and whether user-declared or confirmed from a suggestion;
- domain constraints, per-column resolved method/eligibility status, aggregate
  counts, ordered feature ordinals, application build, full Python version,
  scikit-learn, NumPy, pandas, SciPy, and identified native numerical-runtime
  versions;
- run state, bounded sanitized failure code, and attempt/fencing metadata.

Do not compute or return a canonical parsed-data hash in v1. Keep the point-fill
table distinct from pooled inference and Rubin's Rules.

## 5. Dependency-ordered implementation stages

The sequence below records the implementation order used after the user's
explicit authorization. Application implementation and focused test stages
are complete. The remaining acceptance/release gates are summarized at the
top of this document; stage descriptions remain as contract traceability, not
as claims that work is still pending.

### Stage 7C.1 — Implement frozen contracts and validate schemas

- **Precondition:** Use the approved DTOs, status route/states, categorical tie
  rule, preview row/column/byte bounds, versioned configuration ID, identifier
  confirmation, sentinel serialization, base/saved-source identity,
  transaction/fencing recovery states, sanitized error bodies, and type/error
  matrix specified in §§3–4 and 7.1. Do not reopen or change those contracts.
  The whole-run rejection/no-fallback rule applies to Boolean, binary,
  constant, mixed-type, datetime, all-missing, and missing-identifier cases
  exactly as specified.
- **Authorization:** The user supplied separate explicit implementation
  authorization before work began.
- **Changes:** The frozen public/internal schemas and contract validation are
  implemented; do not use later changes to silently alter approved decisions.
- **Privacy contract:** The approved sanitized application behavior is
  implemented. Independent captured-log/trace/analytics/error verification
  remains an acceptance gate.
- **Deletion contract:** Run-state/fencing, JVM-local admission, PostgreSQL
  transaction-scoped advisory writer locks across Spring registry instances,
  retryable failure state, and final artifact sweep are implemented.
  Production process stop/reap and independent post-stop verification remain
  release gates; database locks do not terminate or reap processes.
- **Inputs:** Approved ADR Sections 4–13 and `PHASE7B_API_CONTRACT.md`.
- **Tests/evidence:** Backend, frontend, and ML full-suite results and captured
  evidence paths are recorded at the top of this plan. The earlier PostgreSQL
  run selected zero tests because the test class silently fell back to H2 and
  aborted; the fallback is removed and the real PostgreSQL suite now passes.
- **Acceptance:** No approved product decision is reopened, and no required
  behavior is left for implementers to guess.
- **Dependency/status:** Approved contracts and implementation authorization
  are recorded; this stage is implemented.

### Stage 7C.2 — Add the strict imputation-only ML adapter

- **Targets:** New `ml-service/app/routers/imputations.py`; `app/main.py`;
  `app/models/schemas.py`; `app/services/cleaning_service.py`;
  `app/services/imputation_validation.py`; reuse `app/services/imputation_config.py`
  and Phase 7B normalization from `app/services/profiling_service.py`.
- **Work:** Add a strict, internal-key-protected route; propagate seed 42 and
  exactly 20 draws; validate resource limits; apply exact Phase 7B missingness;
  require confirmed identifiers; reject unsupported/ineligible cases; return
  point-filled records and bounded value-free diagnostics. Keep the legacy
  FastAPI `/clean` route's unrelated transformations separate from this
  adapter; Spring's public `/clean` persistence path is hardened in Stage
  7C.4.b. Do not change the research algorithm or experiments.
- **Tests:** New `ml-service/tests/test_imputations_api.py`; extend
  `test_cleaning_imputation.py`, `test_cleaning_service.py`, and
  `test_imputation_config.py`. Cover no duplicate/outlier transformation,
  observed-value/row-order preservation, seed/config propagation, fixed
  settings, no fallback, type policy, sentinel parity, size limits, strict
  schema, internal key, and absence of sensitive content in responses/logging.
  Capture logs/traces for success, validation rejection, and ML failure using
  unique synthetic cell values, repair-log tokens, column names, aggregate
  counts, method-resolution strings, sentinels, hashes, and settings; assert
  none appear in general logs, traces, analytics, or error bodies. Assert only
  approved sanitized event/error codes and non-sensitive correlation data are
  emitted. Verify the complete internal result response at the exact approved
  byte boundary, including UTF-8 and JSON-escape expansion, and verify an
  over-limit result returns only the bounded sanitized error envelope. Verify
  the internal HTTP hop uses identity content coding and that Spring counts
  the actual response stream before JSON materialization, even when
  `Content-Length` is absent or inaccurate.
- **Evidence:** Focused pytest output; captured internal request showing
  explicit fixed configuration; unit assertion that rejected eligibility
  never reaches a marginal method; output invariant checks on synthetic data.
- **Acceptance:** The route implements only the approved point-fill operation
  and rejects ineligible NFCP-MI rather than silently substituting a method.

### Stage 7C.3 — Authorized exact-source loading

- **Targets:** `DatasetAccessService.java`, `DatasetRepository.java`,
  `DatasetVersionRepository.java`, `DatasetStorageService.java`, and
  `VersioningService.java`; focused source-selection/storage tests.
- **Work:** Implement and test owner-scoped resolution of the selected base
  file or saved version, exact-byte reads, and coordination with restore and
  base replacement. Build the source-capture primitive, but do not invoke
  capture for an imputation request until Stage 7C.4.b has confirmed the
  durable reservation commit. Do not trust a browser-supplied path, version
  artifact, or row set as an authorization source.
- **Tests:** Owner/non-owner access; missing, inactive, and deletion-pending
  dataset/version; exact saved-version selection; restore/base-replacement
  races; source bytes are unchanged by loading. Assert a rejected request or
  an uncommitted reservation cannot reach source capture or ML.
- **Evidence:** Focused service tests and a source-selection trace proving the
  selected artifact is owner-authorized and protected by the same coordination
  used by restore.
- **Acceptance:** Source resolution is server-authorized and exact-version
  bound. This stage alone cannot launch capture or ML work; the durable
  reservation gate is supplied by Stage 7C.4.b.

### Stage 7C.4.a — Add durable run and snapshot schema foundation

- **Targets:** New Flyway V4 migration; `entity/Dataset.java`;
  `entity/DatasetVersion.java` only if result metadata requires it; new
  `entity/ImputationRun.java` and `entity/ImputationSourceSnapshot.java`;
  `repository/DatasetRepository.java`, `DatasetVersionRepository.java`, and
  new repositories; `DatasetStorageService.java`; deletion services.
- **Work:** Add original-upload hash persistence, durable unique run
  reservations, typed immutable source metadata, state/lease/fencing fields,
  artifact references, and delete lifecycle integration. Do not add a
  canonical parsed-data hash or an active-version pointer.
- **Tests:** New entity/repository tests; update storage and deletion tests;
  update `DatasetDeletionPostgresIntegrationTest` to apply the new migration,
  verify the upload-hash lifecycle and cleanup of run/source files, and verify
  production schema validation. Test clean migration and upgrade from V3.
- **Evidence:** Flyway validation output; PostgreSQL table/index/FK assertions;
  original-upload hash equals the uploaded-byte SHA-256; dataset deletion
  leaves no referenced or orphaned test artifacts.
- **Acceptance:** Durable reservation uniqueness and dataset-owned lifecycle
  are enforced; snapshots cannot appear as restorable `DatasetVersion`s.

### Stage 7C.4.b — Implement reservation, immutable source binding, and ML dispatch

- **Targets:** New `controller/ImputationController.java`,
  `service/ImputationRunService.java`, and a separate transactional reservation
  service; new DTOs; `DatasetAccessService.java`, `DatasetRepository.java`,
  `DatasetStorageService.java`, `VersioningService.java`, and `MlServiceClient.java`.
- **Work:** Validate owner and request, reserve/commit first, recover ambiguous
  commits by authoritative same-key lookup, capture exact bytes under restore
  coordination, hash and publish one immutable source artifact, bind it
  conditionally, then release the lock before ML. Replays use that bound
  artifact. Make `/clean` reject caller-supplied rows and construct its ML
  payload from stored authorized data.
- **Tests:** New controller/service tests for reservation failure before any
  source/ML call; ambiguous commit with row lookup; confirmed missing row safe
  retry; unavailable DB stop; same-key race; conflicting reuse; replay after
  base mutation; selected saved version; source capture versus restore race;
  foreign owner; forged public rows; legacy `/clean` no longer saves them.
  Add an integration/concurrency test for deletion versus reservation/source
  capture: exercise reservation acquiring the dataset lock first, pause before
  source capture, let deletion mark the dataset pending, then resume and assert
  no snapshot/ML/publication; also exercise deletion acquiring the lock first
  and assert no durable active reservation, source capture, or ML call.
- **Evidence:** Mock interaction tests prove call ordering; PostgreSQL
  concurrency tests show one reservation/one snapshot; byte hash of captured
  source matches the exact selected file; ML fixture receives only
  server-loaded rows.
- **Acceptance:** No source capture or ML occurs before durable reservation;
  concurrent/retried same-key processing always uses one immutable source
  identity.

### Stage 7C.4.c — Persist results, no-ops, provenance, and deletion coordination

- **Targets:** `VersioningService.java`, `DatasetStorageService.java`, new run
  services/entities/repositories, `MlServiceClient.java`, migration-derived
  result references, `DatasetDeletionTransactionService.java`,
  `DatasetDeletionService.java`, `DatasetDeletionJob.java`, and
  `DatasetDeletionJobRepository.java`.
- **Work:** Validate returned row/column/value invariants; stage and hash exact
  output bytes; atomically publish where supported; create a selectable result
  version and terminal run state with compensation/reconciliation. Persist
  complete effective provenance without cell values. Return `no_changes`
  without output file/version. Ensure no partial run is visible through
  version-list or restore APIs. Under the existing deletion coordination,
  fence and terminalize active runs when deletion is marked pending; prevent
  new reservations and publication; include snapshots and staging artifacts in
  the deletion plan; drain active leases before completing deletion; and make
  late workers discard output and use retryable cleanup/reconciliation.
- **Deletion release gate:** Do not mark permanent deletion complete, or
  declare release readiness, until a mechanism has been implemented and
  independently verified to positively stop/reap
  every process capable of writing dataset artifacts
  and a final cleanup pass proves the artifact namespace empty with no stale
  writer able to recreate or modify files. Database locks, fencing tokens,
  lease expiry, and cancellation flags alone neither prove worker termination
  nor prevent a process or existing open file handle from writing. If the
  worker-stop guarantee cannot be established, deletion remains
  pending/retryable and release remains blocked.
- **Serialization invariant:** Deletion preparation, reservation creation,
  source capture/binding, and result publication use the same dataset-row lock
  with active-state checks at each relevant boundary. A run fenced by deletion
  cannot publish, even if an ML response arrives later.
- **Tests:** Failure injection at ML, file write/rename, version insert, commit,
  and cleanup; ambiguous output DB commit lookup; timeout replay with same
  snapshot/seed; fencing; output hash; no-op replay; one visible version at
  most; source snapshot exclusion from list/restore; deletion and orphan
  reconciliation. Verify oversized internal ML results create no output
  stage/version, terminalize with the size-limit failure code, and do not
  trigger same-key re-execution. Add deletion-versus-publication race tests: pause an ML
  response, begin deletion, release the response, and prove no output becomes
  visible and all staging/source artifacts are eventually removed; also verify
  that publication winning the shared lock first is subsequently removed by
  deletion. Verify same-key replay cannot restart a deletion-fenced run.
  Keep this deletion-versus-publication race test distinct from the
  deletion-versus-reservation/source-capture integration race test in Stage
  7C.4.b.
  Extend `DatasetDeletionServiceTest`, `DatasetDeletionTransactionServiceTest`,
  and `DatasetDeletionPostgresIntegrationTest` for lease-aware retry and
  cleanup.
- **Evidence:** DB/run transition records, `outputFileSha256` comparison with
  persisted bytes, version-list/restore response, injected failure matrix,
  deletion-race outcomes, and cleanup inventory.
- **Acceptance:** Only verified completed outputs are selectable; no-op is
  idempotent with no output version; DB/filesystem failure behavior matches
  the contracted recovery model; deletion cannot be followed by visible
  publication and remains retryable until worker quiescence and artifact
  cleanup are verified. No permanent-deletion or release acceptance is
  possible while the positive worker-stop/file-cleanup guarantee is unresolved.

### Stage 7C.5 — Integrate React workflow and coordinated cutover

- **Targets:** `frontend/src/pages/Cleaning.jsx`,
  `frontend/src/api/client.js`, `frontend/src/api/DatasetContext.jsx`, and
  focused tests under `frontend/tests/`. Update `frontend/nginx.conf` only if
  verified deadline/body-limit alignment requires it.
- **Work:** Separate general cleaning from imputation-only point-fill action.
  Send no rows from either persistence-capable request. Use selected dataset
  and optional stored version; present identifier suggestions for explicit
  confirmation; keep a stable idempotency key across request retries; handle
  202/polling, completed, failure, deletion-cancelled, no-op, and opt-in
  preview. Never offer source snapshots as result versions.
- **Tests:** Add pure request/polling helper tests using the existing Node
  `node --test` runner. Verify payload excludes records, fixed settings are not
  client-controlled, preview defaults off, key is reused on retry, and 202
  routes to authenticated polling. Use the end-to-end stage for component
  interaction because no React component-testing library is currently
  installed; do not add one without a justified separate dependency decision.
- **Rollout gate:** Deploy the settings-only client before enforcement but keep
  its new action disabled until the backend is ready, then activate the client
  and hardened `/clean` contract atomically. If atomic activation is
  impossible, keep cleaning unavailable until the pair is ready. Never retain
  or restore browser-row persistence as a compatibility path. Rollback may
  target only a compatible, source-authorized release; otherwise keep backend
  enforcement and place the client action in maintenance mode.
- **Evidence:** Node test output plus browser/network inspection showing
  settings-only request, authorized 202 polling, no-op rendering, preview
  opt-in, absence of source snapshots from selectable versions, and a release
  record showing the settings-only client was activated before or atomically
  with backend enforcement.
- **Acceptance:** Existing general cleaning remains usable without the
  arbitrary-row persistence path; imputation UI matches API state and privacy
  rules.

### Stage 7C.6 — End-to-end and release readiness

- **Targets:** `backend/src/test/java/com/aidataanalyst/controller/DatasetDeletionPostgresIntegrationTest.java`
  or a new dedicated `DatasetImputationPostgresIntegrationTest.java`;
  ML API tests; frontend tests/build; test fixture and deployment configuration
  only as necessary.
- **Work:** Exercise upload/select → profile/missingness → imputation →
  persistence/status/preview → explicit restore → deletion on an isolated
  stack. Use synthetic data only. Verify clean V4 migration and upgrade from
  V3. Do not rerun or modify Phase 5/6 experiments or historical results.
- **Tests:** CSV, XLS, XLSX; all approved type/missing semantics; two-user
  isolation; source-version selection; no-op; preview bounds; retry and
  concurrency; restore races; DB/file/ML failures; timeouts; cleanup; deletion
  versus publication race; upload, profiling, general cleaning, restore,
  deletion, and pooled-inference regressions. Add a privacy assertion over
  captured general logs/traces/error bodies containing synthetic sensitive
  markers for cell values, repair logs, column names, aggregate statistics,
  method resolution, settings, hashes, and preview content.
- **Evidence:** Actual HTTP transcripts (without cell values or sensitive run
  metadata), database state, original-upload/source-artifact/output byte hashes
  kept distinct, file cleanup inventory, UI/network evidence, test
  commands/results, and runtime/configuration identity. No success claim should
  be made from mocked tests alone.
- **Acceptance:** Every applicable ADR Section 10 item has recorded evidence;
  positive worker-stop evidence and verified final artifact cleanup are
  mandatory release evidence, not lease-expiry inferences. If either is
  unavailable, release is blocked. Existing unrelated worktree changes remain
  intact; no unapproved dependencies, research changes, or scope expansion.

**Stage crosswalk to the approved ADR:** Contract finalization/readiness
review preceded implementation. The user then explicitly authorized the
work. Stages 7C.1 (contracts), 7C.2 (strict ML adapter), 7C.3 (exact-source
loading), 7C.4.a/.b/.c (reservation and persistence), and 7C.5 (frontend
integration) are implemented. Stage 7C.6 acceptance remains incomplete:
the focused PostgreSQL suite passes, but the approved reservation,
source-capture, publication, idempotency, exact-byte provenance, and full
deletion-race matrix lacks PostgreSQL integration coverage. Production
deployment evidence and independent deletion verification remain outstanding.

## 6. Cross-cutting validation matrix

| Concern | Verification/acceptance status |
|---|---|
| Authorization and trust | Invalid JWT is 401; non-owned/inactive dataset/version/run is indistinguishable as 404; forged rows never reach ML or persistence; FastAPI is internal-key-only. |
| Source integrity | Saved version reads exact selected bytes; base capture is coordinated with restore; `sourceArtifactSha256` matches the immutable artifact; replay after base mutation uses the same artifact. |
| Idempotency | Durable commit precedes source access; same key/same normalized request has one reservation and one snapshot; different request under same key is 409; no ambiguous DB state triggers processing. |
| Research validity | BayesianRidge chained imputation, posterior sampling, randomized order, 20 iterations, 20 independent draws, fixed seed schedule 42..61; stack scaled draws in draw order, inverse-scale the stack, then average across draws; restore observed values before post-aggregation constraint rounding/checks; all observed values, row order, and duplicates are preserved; point-fill is not pooled inference. |
| Missing values/types | Phase 7B semantics and explicit sentinel matching; ordered type precedence; categorical-only mode runs when valid; strict post-exclusion NFCP eligibility; whole-run rejection for unsupported/unresolved or NFCP-ineligible cases; prove the new route never calls marginal bootstrap. |
| Persistence | Result file hash matches persisted bytes; only completed outputs appear in version APIs; no-op has no output version; source snapshots are non-restorable; failure/retry/reconciliation leaves no false completion. |
| Privacy | No cell values, repair logs, column names, aggregate statistics, method resolution, preview data, raw settings, hashes, fingerprints, or other sensitive run metadata in general logs, traces, analytics, or error bodies; verify with captured-log tests using unique synthetic markers. Preview is absent by default and bounded when explicitly requested; status poll is authenticated and owner-scoped. |
| Limits/timeouts | 20 MB file/25 MB multipart defaults, parser 200,000 rows/500 columns/2,000,000 cells, the distinct internal ML request-body limit and uncompressed UTF-8 result-entity cap in §7.1.2.1, the 32 MiB profiling-request guard, public preview/response caps in §7.1.2, and 5s/90s shared-client timeouts remain distinct and effective; no transparent POST retry or silent downgrade. |
| Lifecycle | Original-upload hash is stored for new uploads and removed with dataset lifecycle; historical unknown hashes remain unknown; run/source/staging/output files and rows are removed and reconciled after crashes. Permanent deletion and release remain blocked until worker stop is positively verified and a final cleanup proves no stale writer can recreate artifacts; lease expiry/database fencing alone are insufficient. |

## 7. Implementation and verification risks

The Product Owner and Technical Owner decisions below are approved and
recorded in the checklist; this section does not request repeat approval.
Remaining items are implementation/test evidence or external release gates.

1. **PostgreSQL acceptance:** The earlier zero-test selection is resolved.
   The current 9-test integration class runs on a fresh PostgreSQL database,
   verifies V1–V4 and V2→V4 migrations, exercises idempotency/source capture/
   publication and both ordered outcomes for their deletion races, and checks
   fail-closed deletion. Process-failure, lost-acknowledgment, open-handle,
   post-reap recreation, and ambiguous-commit recovery remain unverified.
2. **Production runtime:** Production verification is **NOT AVAILABLE**
   until the immutable deployed image and target platform are identified.
3. **Privacy evidence:** Independently inspect captured logs, traces, analytics,
   and error responses for the implemented flow.
4. **Deletion/release:** Identify the deployed supervisor and independent
   reviewer; obtain independently reproduced process stop/reap and post-stop
   cleanup evidence. PostgreSQL advisory locks coordinate participating
   Spring writers but do not terminate/reap processes or establish a complete
   deployed writer inventory.
5. **Phase sequencing:** Do not start Phase 7D until Phase 7C acceptance and
   release gates are satisfied.

### 7.1 Approved contracts and implementation evidence

The dated Product Owner and Technical Owner dispositions in the checklist
approve the stated public behavior, internal limits/transport, run/schema,
reservation, retry/recovery, hash, timeout, privacy, and deletion contracts.
Do not request those decisions again. Details below are implementation
requirements and evidence criteria under those approvals; a mismatch is a
blocker, not permission to change the contract. Separate user authorization
was supplied for implementation; these owner dispositions do not authorize
release. Current acceptance evidence is summarized at the top.

#### 7.1.1 Categorical mode tie-breaking

- **Implementation status:** The dedicated adapter implements deterministic
  `first_observed_v1` tie-breaking rather than relying on pandas mode ordering;
  focused ML tests cover the approved policy.
- **Disposition:** Product Owner approval is recorded for the specified
  categorical tie behavior and singleton method labels; the Technical Owner
  approved the categorical/type policy. Implement the deterministic
  `first_observed_v1` rule below and verify it with typed/source-order tests;
  no repeat approval is requested. Apply Phase 7B
  missing-value and explicit-sentinel handling first. Count only observed
  values in the exact captured source-row order. For a categorical, Boolean,
  or supported binary-numeric column, choose the most frequent observed value;
  among values tied at the maximum frequency, choose the value whose first
  occurrence has the lowest zero-based source-row index. Return that original
  parsed scalar without string conversion or normalization. Do not sort values
  or use locale-dependent ordering. Missing values never participate. A
  zero observed values is the all-missing rejection case. Apply the ordered
  method classification in 7.1.5 before assigning the method label:
  categorical columns use `categorical_mode` even when their sole observed
  value is also constant; the approved contract uses `boolean_mode` for Boolean
  columns, including singleton columns; numeric single-valued columns use
  `constant_fill`; and nonconstant binary-numeric columns use binary mode.
  These are method/provenance labels, not different output values when a
  column contains only one distinct observed value: each approved method
  fills with that same typed value. The Product Owner approved the
  type-first method-label mapping on 2026-11-16; it does not change fill
  values or NFCP behavior. Mixed scalar families are rejected before this
  rule is applied. Numeric equality follows the finalized typed classifier;
  booleans remain distinct from numbers.
- **ADR alignment:** Implements the approved categorical-mode behavior and
  deterministic tie requirement in ADR §§4.2–4.3. The first-observed tie
  algorithm is the implementation rule recorded under the approved contract;
  approved method labels add no fallback and do not change numeric NFCP-MI.
- **Affected contract/data/tests:** No public request option is added.
  Persist `categoricalTiePolicy: "first_observed_v1"` and its policy version
  in effective settings/provenance; expose only the resolved method in an
  owner-authorized response. Add ML unit/API tests for string, Boolean and
  binary ties, first occurrence after row reordering, explicit sentinels,
  duplicate values, constant columns, all-missing columns, and preservation
  of the original scalar type.
- **Repository implementation/evidence:** The parser's source-order
  list and `LinkedHashMap` records are in
  `backend/src/main/java/com/aidataanalyst/service/TabularFileParser.java`;
  Phase 7B constructs its frame from ordered records in
  `ml-service/app/services/profiling_service.py`. Verify row/type semantics
  for   all supported formats, especially Excel Boolean versus CSV string
  values. The implementation must follow the approved first-occurrence rule,
  not inherit tie ordering from pandas behavior.

#### 7.1.2 Opt-in preview and public response bounds

- **Implementation status:** Bounded opt-in preview and complete public
  response-byte handling are implemented. Preserve serializer-boundary and
  omission test evidence for acceptance.
- **Owner disposition (2026-11-16):** Product Owner approved the row,
  column, preview-byte, and public-response-byte bounds. Technical Owner
  approved the internal request/result caps and bounded transport. Serializer
  accounting below is the implementation requirement and evidence boundary,
  not an outstanding approval.
  Define
  `maxPreviewRows = 20`, `maxPreviewColumns = 20`,
  `maxPreviewJsonBytes = 65,536` (64 KiB), and
  `maxResponseJsonBytes = 262,144` (256 KiB). Measure
  `maxPreviewJsonBytes` over the compact UTF-8 serialization of the complete
  `preview` field value, including its column labels and row/cell structure,
  but excluding the surrounding response object. Measure
  `maxResponseJsonBytes` over the complete public Spring response body after its
  configured JSON serializer has produced bytes, before HTTP compression and
  excluding HTTP headers. Use the same byte boundary for the success, polling,
  and error-body caps; fixed error envelopes must themselves remain below the
  cap. Do not estimate bytes from cell count or Java object size.
  Select a leading rectangular sample: first 20 output rows in source order
  and first 20 columns in source order. Never reorder or stringify cell
  values. If the preview exceeds its byte budget, deterministically reduce
  columns first and then rows until it fits; if even one cell cannot fit,
  omit the preview and return `preview: null` with a fixed non-sensitive
  omission code. If adding a preview would exceed the total response cap,
  omit it rather than truncate values. A preview-only row, column, or byte
  excess is not a request-size error: reduce or omit the optional preview and
  continue with the valid result. Before ML dispatch, calculate whether the
  required non-preview response envelope can fit the total cap; if it cannot,
  reject before imputation with a small sanitized `422 RESPONSE_ENVELOPE_TOO_LARGE`
  response and do not publish an output. Never use `413` for an oversized
  response envelope or preview. Reserve `413` for request/input resource
  limits such as uploaded bytes, parsed rows/columns/cells, or the internal
  ML request body. Status responses contain no cell values and must fit the
  same complete-body cap.
- **Resource-safety rationale:** At most 400 preview cells are initially
  considered, and the byte cap protects against very long string values,
  escaping expansion, and unexpectedly large metadata. The existing file,
  table, body, and timeout ceilings remain unchanged; preview limits do not
  authorize a larger input or an algorithm downgrade.
- **ADR alignment:** Preview remains absent by default, requested by an
  authenticated owner, bounded by rows, columns, and bytes, and never logged
  or persisted as run metadata.
- **Affected contract/data/tests:** Keep `includePreview` defaulting to false;
  bound the optional `preview` field and include a sanitized omission code.
  No preview cells are persisted. Add serializer-level tests for each exact
  limit, UTF-8 multibyte and JSON-escaped values, reduction order, one-cell
  overflow, metadata-only overflow, and absent-by-default behavior.
- **Repository implementation/evidence:** `DatasetController` returns
  response maps through Spring's JSON conversion; no preview-specific byte
  counter or response serializer was verified in the repository. Verify the
  Spring response serializer and proxy behavior so the measured bytes match
  the bytes emitted by the Spring JSON message converter; do not count
  compressed transfer bytes. Implement and verify the approved
  20/20/64-KiB/256-KiB bounds and `422 RESPONSE_ENVELOPE_TOO_LARGE` policy
  without conflating input-limit `413`, optional preview omission, or
  required-envelope rejection. The approved policy is ADR §4.7. Implement and
  measure the complete emitted
  body exactly as specified; a missing serializer-level counter is an
  implementation/evidence gap, not an approval gap.

#### 7.1.2.1 Internal FastAPI result-transfer bound

- **Implementation status:** The dedicated adapter, separate 32 MiB request
  and result caps, bounded transport handling, and error mapping are
  implemented. Public response/preview bounds remain separate budgets.
- **Approved internal request-body contract (Technical Owner, 2026-11-16):**
  Enforce a separate **32 MiB (`33,554,432` bytes)** cap over the complete
  uncompressed UTF-8 JSON request entity. Spring enforces it while preparing
  the request; FastAPI enforces it while reading, before parsing or
  processing. Use identity content coding and sanitized `413`; do not create
  a run, publish output, or retry an oversized request. Retain stricter
  existing Phase 7B limits.
- **Technical Owner disposition (2026-11-16): APPROVED.** Set
  `MAX_IMPUTATION_RESULT_JSON_BYTES = 33,554,432` (32 MiB). This is a new,
  separately named and enforced budget for the complete successful
  FastAPI-to-Spring result body; the numeric value matching the profiling
  request limit does not reuse or inherit that profiling guard. Measure the
  complete compact UTF-8 JSON entity bytes, including returned rows, column
  labels, and diagnostics, before HTTP content encoding and excluding headers.
  Accept a body at or below the limit and reject one byte over. Keep separate
  constants and boundaries for the public request body, new route's internal
  request body, profiling request body, this internal result body, and public
  preview/response bodies.
- **Approved transport policy:** Disable HTTP compression
  for the FastAPI-to-Spring imputation hop. Spring sends
  `Accept-Encoding: identity`; FastAPI and any intermediary must not apply a
  content encoding to this response; Spring rejects an unexpected
  non-identity `Content-Encoding` as an internal protocol failure. This makes
  the bytes Spring counts identical to FastAPI's pre-content-encoding UTF-8
  JSON entity bytes. Do not silently fall back to counting compressed bytes.
- **Enforcement and error behavior:** FastAPI must perform bounded
  serialization before sending response headers or body, using a bounded
  serializer/buffer that stops once it exceeds the limit rather than building
  an unbounded JSON representation. If the complete result exceeds the cap,
  send no partial result; return a small internal `500` error envelope with
  stable code `IMPUTATION_RESULT_TOO_LARGE`. Spring must independently count
  actual streamed entity bytes and hard-stop at the same limit before
  materializing a complete body or invoking JSON deserialization, including
  for chunked responses. `Content-Length` may reject a declared oversized
  response early but is never sufficient enforcement; always count bytes
  actually read. Map a detected oversized result to public `502` with the
  same sanitized stable code, not input `413`, preview omission, or
  public-envelope `422`.
- **Run outcome and cleanup:** Because the fixed source, settings, and
  serializer make this limit failure deterministic, terminalize the run as
  non-retryable `FAILED` with that code. A same-key replay returns the same
  terminal failure and does not repeat ML execution. This happens before
  result staging, version allocation, or publication; create no output file or
  result version. Discard bounded serialization buffers, close/abort the
  upstream body, and clean request-scoped temporary files. Application
  cleanup/reconciliation is implemented; PostgreSQL-backed and production
  process-level evidence remain separate acceptance gates.
  The bound does not itself limit imputation working memory or guarantee that
  every input under the approved row/cell limits can produce a transferable
  result; do not silently truncate rows or change methods.
- **Required tests:** Test `limit - 1`, exact-limit, and `limit + 1` serialized
  bodies; UTF-8 multibyte and JSON-escaped values; full envelope accounting;
  declared-length, chunked, and unexpected-content-encoding Spring responses;
  no partial JSON/body; bounded
  error body and exact upstream/public mappings; terminal non-retryable run;
  same-key replay without a second ML call; no output stage/version; and
  cleanup after simulated serialization/transport failure. Assert the
  internal result bytes are never confused with the profiling request guard,
  internal request-body limit, or public preview/response caps.
- **Repository implementation/evidence:** The dedicated request and response
  bounds, identity-coding behavior, bounded serialization/stream handling,
  stable error code, and terminal mapping are implemented with focused tests.
  Preserve exact-boundary/transport evidence for final acceptance. The latest
  PostgreSQL integration class passes 9 tests; its evidence path and command
  are listed at the top of this plan.

#### 7.1.3 Stable configuration identity

- **Owner disposition (2026-11-16):** Product Owner and Technical Owner
  approved the immutable `nfcp_point_fill_v1` identity, compatibility policy,
  run/configuration contract, numerical execution order, and fixed
  seed/draw schedule. The manifest below is the implementation requirement
  under that approval; the disposable-image capture is verification evidence,
  not a request to repeat approval.
- **Approved identity contract:** Use the immutable ID
  `nfcp_point_fill_v1` for the complete v1 point-fill behavior. FastAPI accepts
  only this known ID; it maps to server-owned configuration and never
  interprets an arbitrary caller-supplied ID as settings. Spring sends seed
  `42` and draw count `20`; neither is caller-adjustable. The ID covers the
  existing algorithm and explicit type/missing-policy version references; it
  does not authorize an algorithm change. The ID identifies the algorithm and
  its fixed effective settings, not a particular source or execution
  environment. Source-specific identity/parser/build details and the actual
  runtime/library versions are per-run provenance. The approved compatibility
  policy requires review and a new identity when an output-affecting runtime
  change cannot preserve compatibility. Do not treat inherited defaults as
  frozen until the effective settings are verified in the target image. The
  following fixed values define the approved configuration:

  - **Feature selection and order:** Validate the typed source first, then
    exclude user-confirmed identifiers, constants, binary numeric columns,
    Boolean/categorical columns, and unsupported/date-like columns from the
    numeric NFCP matrix. Preserve original source-column order when projecting
    the eligible numeric matrix; preserve source row order. This order policy
    is part of the configuration identity because it determines the matrix
    passed to the imputer. The actual ordered feature ordinals/names, resolved
    type decisions, and source parser/build identity are per-run provenance
    bound to `sourceArtifactSha256`; never log column names. Do not pass
    experimental MNAR deltas or caller-controlled estimator options.
  - **Input and scaling:** Convert the eligible matrix to NumPy float64 with
    missing cells represented as `np.nan`. Compute each feature's mean and
    population standard deviation (`ddof=0`) over observed values; use scale
    `1.0` if the computed scale is zero. Center and scale before fitting.
    Convert configured minimum/maximum bounds using the same centers/scales;
    unbounded bounds remain `-inf`/`+inf`.
  - **BayesianRidge estimator:** The disposable image's
    `scikit-learn==1.5.1` constructor reports these defaults, which the
    current `BayesianRidge()` call inherits:
    `max_iter=300`, `tol=0.001`, `alpha_1=1e-6`, `alpha_2=1e-6`,
    `lambda_1=1e-6`, `lambda_2=1e-6`, `alpha_init=None`,
    `lambda_init=None`, `compute_score=False`, `fit_intercept=True`,
    `copy_X=True`, and `verbose=False`. The approved contract is to pass these
    exact values explicitly to preserve the verified behavior;
    output-affecting fit/prior/convergence parameters belong to the immutable
    configuration identity. Keep non-predictive `copy_X`, `compute_score`,
    and `verbose` explicit as well, so future library defaults cannot silently
    alter input handling, score work, or logging behavior.
  - **IterativeImputer:** For each draw construct the imputer with
    `estimator=BayesianRidge(...)`, `missing_values=np.nan`,
    `sample_posterior=True`, `max_iter=20`, `tol=0.001`,
    `n_nearest_features=None`, `initial_strategy="mean"`,
    `fill_value=None`, `imputation_order="random"`, `skip_complete=True`,
    the scaled per-column bounds, `verbose=0`, that draw's explicit
    `random_state`, `add_indicator=False`, and `keep_empty_features=False`.
    The listed values are the scikit-learn 1.5.1 constructor defaults except
    where the current helper explicitly overrides them (`sample_posterior`,
    `max_iter`, `imputation_order`, `random_state`, `skip_complete`, bounds).
    `n_nearest_features=None` means all eligible features are available;
    `initial_strategy="mean"` affects initialization; `add_indicator=False`
    preserves the output schema. With `sample_posterior=True`, scikit-learn
    1.5.1 does not apply the early-stopping `tol` check; still pin and record
    `tol` to keep the effective constructor identity explicit. `fill_value`
    is inactive with mean initialization; all-empty features are rejected
    before fitting, so `keep_empty_features=False` is not relied on to
    silently drop an input feature. Do not change these values without a
    compatibility review and the required version-policy update.
  - **Draw schedule and aggregation:** For draw indices `0..19`, use
    `random_state=42 + draw`, yielding seeds `42..61`. Fit exactly 20
    independent chained imputers. Stack the completed draws in their scaled
    representation and draw-index order, inverse-transform the stacked
    array, then compute the point estimate as the arithmetic mean across the
    draw axis (`axis=0`). This matches the current shared service's operation
    order; do not inverse-transform each draw before stacking. Compute the
    existing sample standard deviation (`ddof=1`) from that inverse-scaled
    stack as a diagnostic only; it is not pooled inference and is not exposed
    as such. After computing the point estimate, restore every originally
    observed numeric value exactly before constraint post-processing.
  - **Constraints and post-processing:** Validate constraint object shape,
    known numeric column, finite min/max, min <= max, Boolean integer flag,
    and all observed values against those bounds/integer requirements before
    fitting. After aggregation and observed-value restoration, apply
    `numpy.rint` only to originally missing values when `integer=true`
    (preserving NumPy's current rounding semantics), then check bounds and
    integer requirements on those imputed values. Finally, reject if any
    originally missing numeric output is non-finite. This preserves the
    current service order: pre-fit validation of observed values, restoration
    of observed values, post-aggregation rounding and constraint checks, then
    the missing-output finite-value check. The constraint-handling algorithm
    belongs to the configuration identity; actual per-run constraint values
    belong to effective settings and the idempotency fingerprint.
  - **No alternate path:** The dedicated route gates the exact post-exclusion
    matrix and never calls `_multiple_impute_column` or the legacy marginal
    fallback. Categorical/Boolean/binary mode and constant fills use the
    separately versioned type policy and do not count as NFCP draws.

  **Identity versus per-run provenance:** The approved ID freezes the
  estimator and imputer parameter values, numeric feature-selection/order
  rule, scaling, seed schedule, 20-draw count, draw aggregation,
  observed-value restoration, constraint semantics, missingness/type/tie
  policy versions, and other algorithm behavior that can affect output. The
  effective run record repeats the ID and records the actual seed `42`, draw
  count `20`, ordered feature ordinals, source selector/version and exact
  `sourceArtifactSha256`, parser/build identity, policy/schema versions,
  explicit sentinel set, actual domain-constraint values, resolved
  type/method/eligibility decisions, and exact application/runtime/library
  versions. Source and runtime provenance do not become caller overrides or
  silently alter the ID. A change to an output-affecting algorithm setting
  requires a new version ID and compatibility tests; runtime changes that
  affect numerical behavior require the explicitly approved versioning policy
  to determine whether a new ID is required. Per-run values are fingerprinted
  where they affect the result.

- **Repository/runtime evidence:** The universal Python 3.11 lock was
  re-resolved byte-for-byte, and the immutable base index was built and run
  in an isolated Linux/ARM64 Colima profile. Python patch, all installed
  package versions, NumPy/SciPy BLAS/LAPACK/thread-pool linkage, effective
  estimator/imputer parameters, local image ID, lock hash, and build/runtime
  evidence hashes are recorded in checklist §5. The current implementation
  defines `nfcp_point_fill_v1` and the fixed seed schedule; the legacy research
  helper remains distinct. No production image identity exists; production
  verification is **NOT AVAILABLE** and is not inferred from the disposable
  image.
- **Disposable verification:** The rebuilt image and source implementation
  were inspected against this approved manifest and lock.
  **Before production deployment/release:** inspect the exact immutable
  deployed image and target platform, including Python patch, dependency and
  native-library inventory, and effective estimator settings. Do not treat
  a local image as production evidence or silently change an inherited
  default.
- **ADR alignment:** Retains seed 42, exactly 20 draws, versioned effective
  configuration, and provenance in ADR §4.4; it neither changes NFCP-MI nor
  conflates point-fill with pooled inference.
- **Affected contract/data/tests:** Use `configurationVersion` in public
  responses and the strict internal request; persist it with seed, draw
  count, resolved settings, ordered feature ordinals, policy/schema versions,
  and runtime versions. Test exact ID-to-`imputation_config.py` mapping,
  reject unknown IDs and caller overrides, assert each draw uses exactly the
  20 seeds `42..61` and all explicit constructor options, and test matrix
  column order, scaling/inverse scaling, exact stack/inverse-transform/mean
  order, observed-value restoration before constraint rounding/checks,
  constraints, integer rounding, `sample_posterior` stopping behavior, and a
  version bump when any output-affecting setting changes.
- **Runtime verification evidence:** The disposable image build, dependency
  lock reproduction, installed package capture, native linkage capture,
  parameter introspection, and service smoke run are recorded in checklist
  §5. They verify the local Linux/ARM64 image only. No production image
  identity was supplied, so production verification is **NOT AVAILABLE** and
  is not inferred from the disposable image. The approved versioning policy
  requires compatibility review and a new identity when a numerical runtime
  change cannot preserve compatibility.

#### 7.1.4 Authenticated status polling

- **Implementation status:** The dedicated authenticated status route,
  `202 Accepted` in-progress duplicate behavior, and run/status transitions are
  implemented and covered by focused tests.
- **Owner disposition (2026-11-16):** Product and Technical Owners approved
  authenticated polling, `202` in-progress duplicates, run/status schema,
  retry/recovery, and terminal immutability. The route, DTO, and state table
  below specify the implementation of those approved contracts; no repeat
  approval is requested. Implement:
  Use
  `GET /api/datasets/{id}/imputations/{runId}`. Require JWT
  authentication and verify that the run belongs to the specified dataset
  and that the caller owns the dataset. Use a non-enumerating `404` for
  absent, non-owned, or mismatched dataset/run pairs. Permit the owner to poll
  while deletion is pending so the cancellation state is observable; return
  `404` after the dataset and its run records are permanently removed.
  `POST` for an existing run with an active lease returns `202`, a `Location`
  pointing to this route, `Retry-After: 2`, and a body containing only
  `runId`, `statusUrl`, and `retryAfterSeconds`. A same-key explicit replay
  in `RETRYABLE` state atomically claims a new lease/fencing token and resumes
  the same bound run; if another worker already claimed it, return `202`.
  The POST never starts a second capture or an automatic retry merely because
  it is a duplicate.

  Persist uppercase state codes internally, but serialize the public `status`
  field as lowercase snake case.     Use this approved exhaustive state table;
  no transition not listed is permitted:

  | Current state | Permitted next state | Guard and recovery behavior |
  |---|---|---|
  | `RESERVED` | `SOURCE_BOUND`, `FAILED`, `CANCELLED` | `SOURCE_BOUND` only after a complete immutable source artifact is verified and conditionally bound by the current fencing token. A definitively incomplete mutable-base capture terminalizes as `FAILED`; an ambiguous persistence outcome remains `RESERVED` pending authoritative reconciliation and permits no ML dispatch or changed-base recapture. Deletion terminalizes as `CANCELLED`. |
  | `SOURCE_BOUND` | `RUNNING`, `FAILED`, `CANCELLED` | `RUNNING` requires a valid lease/token, active dataset, and the already-bound source/settings. An unrecoverable validation/execution failure is `FAILED`; deletion is `CANCELLED`. |
  | `RUNNING` | `PUBLISHING`, `NO_CHANGES`, `RETRYABLE`, `FAILED`, `CANCELLED` | `PUBLISHING` follows validated changed output staged under the current attempt. `NO_CHANGES` requires valid input and zero imputable missing cells. Retryable ML/transient failure becomes `RETRYABLE` only below the attempt limit; permanent failure or exhausted attempts becomes `FAILED`. Deletion becomes `CANCELLED`. |
  | `PUBLISHING` | `COMPLETED`, `RETRYABLE`, `FAILED`, `CANCELLED` | Reconcile by run/version identity. A committed matching output becomes `COMPLETED`; a verified staged output may be promoted only by a current lease/token while the dataset is active. Ambiguous DB outcome remains `PUBLISHING` while authoritative reconciliation is unavailable; it must not be blindly rerun or exposed as complete. If an authoritative lookup proves no publication committed and no valid staged output remains, transition to `RETRYABLE` only below the attempt limit; otherwise transition to `FAILED`. Conflicting or unverifiable artifacts are quarantined and cannot be published. Deletion becomes `CANCELLED` and blocks publication. |
  | `RETRYABLE` | `RUNNING`, `FAILED`, `CANCELLED` | Only an explicit same-key replay may atomically claim a new lease/token and resume the same bound source/settings/seed/configuration. Exhausted attempts become `FAILED`; deletion becomes `CANCELLED`. |
  | `COMPLETED` | none | Terminal and immutable. |
  | `NO_CHANGES` | none | Terminal and immutable; output remains null. |
  | `FAILED` | none | Terminal and immutable; a new logical operation requires a new key. |
  | `CANCELLED` | none | Terminal and immutable; a deletion-fenced key cannot restart. |

  Every transition is a conditional database update on the expected current
  state and fencing token; lease claims additionally check lease expiry using
  database time. Deletion acquires the dataset lock, verifies the active-state
  boundary, fences all nonterminal runs, and prevents any terminal-state
  resurrection. A recovery lease/token may be claimed without changing the
  state of an expired `RESERVED`, `SOURCE_BOUND`, or `PUBLISHING` run only by
  a conditional update that verifies the old token and expiry; it grants no
  permission to recapture a mutable base or publish without reconciliation.
  An expired `RUNNING` lease may be recovered only after
  reconciliation shows no committed publication; it transitions through
  `RETRYABLE` before a replay claims `RUNNING`. An expired `PUBLISHING` run
  first reconciles the output and remains `PUBLISHING` while the outcome is
  uncertain; it must not be blindly rerun or exposed as complete. Once the
  primary confirms no commit and no valid staged output remains, retry only
  through `RETRYABLE` under the bound source and attempt limit. Expired
  `RESERVED` recovery follows the source-capture rules in 7.1.6.

  Polling returns `200` with `runId`, `status`, `createdAt`, `updatedAt`,
  source identity when bound, output identity only when published, aggregate
  summary when available, and a sanitized failure `{code, retryable}` when
  applicable. Use `Retry-After: 2` for nonterminal responses. Return run-level
  terminal status in the body rather than success-shaped error fallbacks;
  transport errors remain HTTP errors.
  Return `401` for missing/invalid JWT, `400` for malformed identifiers,
  `404` for missing/non-owned resources, `503` for a transient status-store
  failure, and `200` for an authorized run's terminal state. Never return
  lease tokens, raw idempotency keys, fingerprints, paths, records, repair
  logs, or internal exception text.
- **ADR alignment:** Keeps the approved 202 behavior, stable operation
  identifier, owner-authenticated polling, and idempotent terminal outcome
  from ADR §§4.6 and 4.8.
- **Affected contract/data/tests:** Add `statusUrl`/`Retry-After` to the 202
  contract; define the status DTO fields above. Persist run state, sanitized
  failure code/retryable flag, timestamps, source/output references, and
  attempt metadata. Add controller and PostgreSQL tests for every transition,
  owner/non-owner, mismatched IDs, pending deletion, missing/deleted dataset,
  transient DB failure, ambiguous `PUBLISHING` lookup and recovery,
  conditional-update/lease races, terminal-state immutability,
  `Location`/retry headers, and no sensitive fields.
- **Repository/evidence:** Existing dataset routes use Spring JWT ownership
  checks. The route, state names, `Retry-After`, and bounded-retry behavior
  above are approved implementation requirements. Verify controller
  ownership, deletion-state lookup, and error mapping in tests after
  authorization; this is not a pending owner decision.

#### 7.1.5 Type validation and error mapping

- **Approved contract:** The Technical Owner approved the type/eligibility,
  whole-run rejection, no-fallback, and run error contracts; the Product
  Owner approved method labels and visible validation/error behavior on
  2026-11-16. The ordered policy and mappings below are implementation
  requirements under those approvals. Verify them in tests after
  authorization; no repeat approval is requested.
  Apply the existing
  Phase 7B missingness/sentinel policy before classification. Structural
  validation always runs first; reject mixed scalar families, nested values,
  duplicate/invalid column labels, and non-finite numeric values for the
  whole run without coercion. Apply this ordered policy to every column:

  1. Reject all-missing columns; do not fabricate a value.
  2. Preserve complete typed datetime columns; reject typed datetime or
     date-like-string columns with missing cells. Do not parse/rewrite
     date-like strings.
  3. Apply confirmed-identifier policy before fill classification: preserve
     complete identifiers and reject missing confirmed identifiers. An
     unconfirmed heuristic suggestion is not an identifier decision and
     follows the ordinary type policy.
  4. For a Boolean column, use Boolean mode regardless of observed
     cardinality. The Product Owner approved the singleton method label
     `boolean_mode` on 2026-11-16.
  5. For a supported categorical/object/string column, use categorical mode
     regardless of observed cardinality. A one-valued categorical column is
     reported as `categorical_mode`, not `constant_fill`; its unique mode
     returns the same observed value. This is a method/provenance distinction,
     not a different fill value.
  6. For a numeric column with exactly one distinct observed value, fill
     missing cells with it and report `constant_fill`. This takes precedence
     over binary detection, so a numeric column with only observed zeroes or
     only observed ones is constant, not binary. The three approved singleton
     labels (`constant_fill`, `categorical_mode`, `boolean_mode`) are
     provenance labels; when only one distinct observed value exists, each
     method returns that same typed value.
  7. For a nonconstant numeric column whose observed values are exactly both
     `0` and `1`, use deterministic binary-numeric mode. Do not classify
     arbitrary two-valued numeric columns as binary.
     Boolean, binary-numeric, and categorical modes use the first-observed
     tie rule in 7.1.1 when there is a tie.
  8. A remaining nonconstant, nonbinary numeric column with missing cells is
     an NFCP-MI target and must satisfy the strict eligibility gate below.
     No partial result, marginal fallback, alternate method, or silent
     coercion is permitted.

  **Strict NFCP-MI eligibility:** Build the eligible numeric feature set
  only after excluding user-confirmed identifiers, columns classified as
  constants, binary numeric columns, Boolean/categorical columns, and
  unsupported/date-like columns. Each included numeric feature must have at
  least one observed value. If any remaining nonconstant numeric column has
  missing cells, require at least two eligible nonconstant, nonbinary numeric
  features in total, including the target, and enforce the existing
  2,000,000-cell imputation-matrix ceiling. A complete numeric feature may
  inform a missing target. If the target plus usable predictors do not meet
  this rule, reject the entire run with `422 NFCP_INELIGIBLE`; do not run
  marginal bootstrap or return partial categorical/constant fills. The
  preflight must use the exact post-exclusion matrix that will reach the
  chained imputer, not the legacy `observed_cols` count.

  A dataset with no nonconstant numeric NFCP target requiring imputation and
  with only supported categorical, Boolean, binary-numeric, or constant
  missing cells is eligible for a non-NFCP mode/constant-only run,
  subject to complete whole-run validation. This includes categorical-only
  datasets and datasets with complete numeric columns; it does not require an
  NFCP numeric feature because no numeric NFCP target is being imputed. If
  such a run fills at least one cell, return `completed` and create the result
  version. Return `no_changes` only when the entire structurally/type-valid
  source has no imputable missing cells. If any column elsewhere in the table
  is unsupported or an actual nonconstant numeric NFCP target is ineligible,
  reject the whole run and persist no output; do not return a partial
  mode/constant-only result.

  Approved HTTP mapping: malformed JSON or invalid option shape `400`;
  missing/invalid JWT `401`; missing, inactive, or non-owned
  dataset/version/run `404`; request/input byte, row, column, cell, or
  internal ML request-body ceiling exceeded `413`; an oversized internal ML
  result body is a distinct sanitized `502` result-transfer failure under
  7.1.2.1, not `413`; unsupported type, invalid
  sentinel, missing confirmed identifier, or NFCP-MI ineligibility `422`;
  same idempotency key with a different normalized request `409`;
  in-progress duplicate `202`; reservation/status persistence unavailable or
  outcome uncertain `503` with no source capture when reservation is
  uncertain; ML transport failure `502`; approved ML read timeout `504`;
  unexpected internal failure `500` with a generic code. Optional preview
  row/column/byte overflow is handled by deterministic reduction or omission
  under 7.1.2, never `413`. A required response envelope that cannot fit is
  the distinct pre-ML `422 RESPONSE_ENVELOPE_TOO_LARGE` case from 7.1.2,
  never an input `413`.
  Error bodies use stable `code`, safe `message`, and optional sanitized
  `issues` entries containing only a column ordinal and stable issue code;
  never include column names, cell values, raw exception text, paths, or stack
  traces. The frontend may map the ordinal to its locally available column
  display metadata, which is not sent back in the error body.
- **ADR alignment:** Preserves ADR §§4.2–4.3 and Phase 7B missing semantics, explicit
  sentinels, user confirmation, whole-run rejection, deterministic
  categorical mode, no marginal fallback, and no-op behavior for valid
  sources without imputable cells.
- **Affected contract/data/tests:** Public fields remain
  `identifierColumns`, `sentinelValues`, `domainConstraints`, and
  `includePreview`; the internal schema carries the typed values and
  confirmed identifiers. Persist the normalized type-policy version,
  identifier confirmation source, per-column method/status, sanitized failure
  code, and retryability, never cell data. Add policy and route tests for
  every ordered precedence pair, Boolean and `{0,1}` ties, arbitrary
  two-valued numeric, numeric/Boolean/categorical constants, mixed,
  datetime/date-like, all-missing, missing confirmed identifier, unconfirmed
  suggestion, categorical-only and mixed-complete-numeric mode-only success,
  binary/constant-only success, valid no-op, whole-run
  rejection when any column is unsupported, sentinel behavior, and every
  HTTP mapping. Assert method provenance explicitly: singleton categorical
  columns report `categorical_mode`, singleton Boolean columns report
  `boolean_mode`, and singleton numeric columns report `constant_fill`.
  These are method/provenance labels, not different fill values for a
  singleton. The Product Owner approved the complete singleton label mapping
  on 2026-11-16. Add a test that
  replaces/monkeypatches the marginal helper to
  fail if called, proving neither successful nor rejected new-route requests
  invoke it; specifically test a single eligible numeric feature and a
  numeric target whose only apparent second feature is excluded as binary,
  constant, or identifier.
- **Repository implementation/evidence:** Existing
  `imputation_validation.py` rejects mixed scalar families and identifies
  IDs conservatively; `cleaning_service.py` rejects missing datetime and
  all-missing columns, classifies numeric constants before `{0,1}` binary
  columns, and later applies pandas mode to Boolean/object/category columns.
  Current code uses `constant_fill` for numeric constants and applies mode
  filling to Boolean/object/category columns. The approved type-first
  reporting rule for constant categorical/Boolean columns aligns categorical
  fill values and method provenance with ADR §4.2; it does not change fill
  values or NFCP behavior.
  Its mode loop can process categorical/Boolean missingness without a numeric
  NFCP target, which grounds the approved categorical-only mode run; it does
  not define the new route contract or deterministic method reporting. It
  also contains a marginal fallback and pandas mode ordering. Its
  one-usable-numeric-column branch calls the marginal helper, and its outer
  `feature_aware` test counts some columns later excluded from the imputer.
  The approved dedicated route must gate the post-exclusion matrix and must not call
  that fallback. Parser row order/type semantics, Phase 7B sentinel parity,
  date-like classification, and exception translation remain to verify.
  The whole-run rejection, no-fallback, categorical/Boolean/binary/constant
  policy, 2,000,000-cell eligibility ceiling, and error mapping are approved.
  Parser/type edge semantics and parity are implementation evidence to verify
  in the dedicated implementation; no marginal fallback is permitted.

#### 7.1.6 Durable reservation, immutable snapshot, and recovery

- **Implementation constraint:** PostgreSQL and filesystem operations are not one
  transaction. The ADR requires a durable idempotency record and immutable
  source snapshot but does not choose schema, lease/fencing mechanics,
  artifact staging, or ambiguous-failure recovery.
- **Owner disposition (2026-11-16):** The Technical Owner approved the run,
  source-schema, reservation, idempotency, retry, and recovery contracts.
  The concrete schema/protocol below implements those approvals; no repeat
  decision is requested. Keep a separate run
  record and typed source-snapshot record. Approved run fields are
  `run_id`, `dataset_id`, `idempotency_key_digest`, unique
  `(dataset_id, idempotency_key_digest)`, `preliminary_fingerprint`,
  `execution_fingerprint`, `source_selector`, `state`, `attempt_count`,
  monotonically increasing `fencing_token`, `lease_owner`,
  `lease_expires_at`, `failure_code`, `retryable`, `effective_settings`,
  `created_at`, and `updated_at`. The snapshot fields include `run_id`,
  source artifact reference, `sourceArtifactSha256`,   source version
  identity, capture/bind state, and creation time. Store no rows, cell
  values, preview, raw idempotency key, service secrets, or raw exception.

  Canonicalize request fields using a versioned, deterministic serialization
  (sorted object keys, stable number/boolean/null representation, explicit
  schema version); sort set-like fields and reject their duplicates while
  preserving order only where it affects semantics. Fingerprint dataset ID,
  source selector, fixed configuration/policy IDs, confirmed identifiers,
  sentinels, constraints, and all output-affecting options. `includePreview`
  is response-only and excluded from the execution fingerprint; a same-key
  completed replay may return a preview only when that replay explicitly
  requests one, and only from the persisted output artifact. A no-op has no
  output preview. Do not fingerprint rows. Commit the unique reservation on the authoritative
  primary before reading, copying, or parsing a source artifact. On commit
  ambiguity, query the primary using a fresh transaction; reuse a committed
  matching row, return `409` on a fingerprint mismatch, retry insertion only
  after a reliable no-row result, and otherwise return retryable `503` without
  source access or ML. A uniqueness loser resolves the winner by same-key
  lookup.

  Serialize reservation, source capture/bind, deletion, restore, and result
  publication with the existing dataset-row lock and active-state check.
  Reservation must recheck `ACTIVE` while holding the lock before creating
  an active run. After commit, capture the exact selected saved-version bytes
  or current-base bytes into a run-specific staging location under the lock;
  hash the exact bytes, atomically publish an immutable snapshot, persist its
  typed reference, and conditionally bind the final execution fingerprint
  with the current fencing token. Define that fingerprint as a SHA-256 over
  versioned canonical JSON containing the preliminary fingerprint,
  `sourceArtifactSha256`, and fingerprint-schema version; it contains no
  records or cell values. Release the dataset lock before ML.
  The path layout is server-derived and unique per dataset/run/attempt;
  never accept a browser path.

  If a process fails before a snapshot is complete and bound, do not recapture
  a potentially changed mutable base under the same key: terminally fail that
  run as `SOURCE_CAPTURE_INCOMPLETE` and require a new key for a new logical
  run. On replay of an expired `RESERVED` run, first inspect the deterministic
  run artifact under the dataset lock: bind only a complete artifact whose
  manifest and exact-byte hash verify; otherwise fail the mutable-base run
  without rereading it. An immutable saved version may be recaptured only
  from that same selected version after reauthorizing it and verifying its
  identity/hash. If a complete published artifact exists but DB binding outcome is
  ambiguous, query the primary; if unbound, verify the deterministic run
  artifact's manifest, source selector, exact-byte hash, and current token
  before binding that same artifact. If any verification is unavailable or
  uncertain, stop ML dispatch, mark/reconcile safely, and never expose the
  artifact as a result. A saved immutable version may be recovered only by
  verifying and reusing that exact selected artifact.

  A lease owner must heartbeat and hold a monotonically increasing fencing
  token. **Implementation parameters:** 20-second heartbeat, 120-second
  lease, and no more than three total ML attempts (initial attempt plus at
  most two explicit same-key replays). Lease timestamps use database time. A stale
  owner cannot bind a source, change terminal state, or publish an output.
  The existing 90-second ML read timeout remains unchanged; do not add an
  automatic POST retry. An explicit same-key replay can claim a new token
  only after the prior lease is released or expired and only for the already
  bound source, settings, seed, and configuration. After three attempts,
  terminalize as `FAILED`; a new logical run requires a new key.

  For output, write to attempt-specific staging, validate, hash the exact
  bytes, and recheck active dataset plus fencing token under the dataset
  lock before publishing the version and terminal run state. On an ambiguous
  DB commit, query by run/version identity before retrying or deleting the
  file. A `PUBLISHING` run with a committed matching version becomes
  `COMPLETED`; a verified staged output may be republished only under a
  current lease/token; an unverified or conflicting artifact is quarantined
  and the run fails without exposing a version. A no-op persists terminal
  `NO_CHANGES` state and no output version.
  Reconcile deterministic source/output staging artifacts at startup and
  periodically; only complete result records are selectable.
- **ADR alignment:** Enforces the durable-run and source-snapshot directions
  in ADR §§4.5–4.6 and §7: unique reservation before source/ML, immutable
  exact-byte source binding, same-key replay against the same source, bounded
  failure recovery, provenance, no-op run persistence, and no cross-resource
  atomicity claim.
- **Affected contract/data/tests:** Internal fields include schema/config
  versions, source selector/hash, seed, draw count, and server-loaded records;
  public status exposes none of the lease/fingerprint/path internals.
Migration fields are as listed above plus output version/hash and original
upload hash as separately defined elsewhere in this plan. Existing focused
unit tests cover expired-reservation replay/fencing, source-capture repair,
run transitions, and publication cleanup; the latest PostgreSQL suite adds
reservation idempotency and both ordered outcomes for deletion against
reservation, source capture, and publication. The full crash/ambiguous-commit,
unavailable-primary, stale-process, recovery, and state-transition matrix
remains incomplete and must not be inferred from these tests. Include the
strict NFCP eligibility matrix and an explicit assertion that the dedicated
route never calls the marginal helper.
- **Repository/evidence:** The run/source-snapshot store, lease/fencing,
  staging/publication, recovery, and application cleanup code are implemented
  with Flyway V4. Fresh V1–V4 and V2→V4 migrations passed in PostgreSQL, as
did all 9 PostgreSQL integration tests. They exercise reservation
idempotency, source capture, publication, exact-byte hashes in the
disposable full-stack flow, and both ordered outcomes for deletion races.
They do not prove process-crash/reap or ambiguous-commit recovery.
Filesystem durability, deployment-wide process stop/reap, and independent
verification remain acceptance evidence; implementation authorization is
already recorded.

#### 7.1.7 Deletion, cancellation, leases, and reconciliation

- **Implementation status:** Dataset deletion coordinates run fencing,
  JVM-local admission/drain, a PostgreSQL transaction-scoped advisory lock
  shared across participating Spring instances, artifact sweeping, and
  retryable failure state. It now requires a positive
  `DatasetArtifactWorkerSupervisor` receipt before local drain or sweeping.
  The production bean is unavailable by default, so deletion fails closed and
  preserves `DELETING` until a deployment provider exists. Tests inject
  synthetic receipts and do not prove OS process termination, open-handle
  closure, or a complete deployed inventory; permanent deletion and release
  remain blocked.
- **Technical Owner disposition (2026-11-16): APPROVE THE DESIGN PRINCIPLES;
  RELEASE GATE REMAINS BLOCKED.** Reservation and delete
  preparation acquire the same dataset-row lock. If reservation wins, it may
  commit one durable reservation only after rechecking `ACTIVE`; deletion
  then marks pending, stops lease renewal, increments the run fencing token,
  and prevents source capture/publication not already safely completed. If
  deletion wins, the active-owned reservation query returns no row; no run
  reservation, source read, or ML call is allowed. Publication uses the same
  row lock and requires both `ACTIVE` and the current token; if deletion
  commits first, publication fails, while a publication committed first is
  included in deletion cleanup.

  On the deletion-pending transition, mark each nonterminal run terminal
  `CANCELLED` with sanitized reason `DATASET_DELETION`, increment its fencing
  token, and prevent any retry/replay from acquiring a new attempt. A worker
  that sees token/state mismatch stops before any further mutation; after an
  in-flight ML response it discards the response and cannot persist output.
  Keep active lease metadata separate from terminal run status so deletion
  can drain workers after cancellation. Do not remove source/staging files
  while a valid worker lease can use them.

  **Implementation parameters:** use the 20-second heartbeat and 120-second lease from
  7.1.6. Once deletion fences a run, no further renewal is accepted. Lease
  expiry permits lease recovery/ takeover only; it is never evidence that a
  process has stopped or that its file descriptors/writes are quiescent.
  Before final cleanup, a technically verified mechanism must positively stop
  or reap every worker capable of touching the dataset's artifacts, then
  enumerate and remove source, output, and every attempt-specific staging
  artifact, verify the namespace is empty, and ensure no stale writer can
  recreate content afterward. If any worker cannot be positively stopped,
  keep the dataset deletion-pending and the deletion job incomplete/retryable;
  do not mark permanent deletion complete. Repeated DELETE may retry the
  idempotent stop/check/cleanup sequence, but may not substitute a best-effort
  sweep for worker quiescence.

  **Remaining production design:** Use the concrete source-level writer
  inventory and process-registry/quiesce design in
  checklist §5. Every Spring writer obtains dataset-scoped write admission,
  registers its operation and scoped handles, and closes them before releasing
  the dataset lock. Deletion fences the dataset and run generation, rejects
  new writers, waits for all registered Spring instances to quiesce, and
  requires zero active writer operations/handles receipts. If an instance
  does not acknowledge, the platform supervisor must stop its process or
  container and confirm exit/reap. No heartbeat expiry, database lock,
  fencing token, cancellation acknowledgment, timeout, or empty directory is
  sufficient by itself. The application uses PostgreSQL advisory locks for
  participating writers across registry instances, but has no authoritative
  process-instance inventory or production supervisor adapter. Because no
  production orchestrator was supplied, that adapter must fail closed until
  the platform owner identifies the actual supervisor. After positive
  quiescence/reap, sweep the entire canonical
  dataset namespace and all manifest-linked legacy paths, then independently
  verify the namespace and artifact inventory are empty while admission
  remains closed. Any unknown writer, open handle, failed sweep, or failed
  verification preserves the tombstone and retryable deletion-pending state.

  A database fencing token can prevent stale database publication only when
  every state/version transaction conditionally checks the current token and
  active dataset state. It cannot interrupt a stale Java request thread or
  Python computation, revoke an already-open filesystem handle, or make
  `Files.write` conditional on a database token. Attempt-specific staging
  isolates outputs but does not itself prevent a late write after cleanup.
  Final deletion therefore requires both verified writer quiescence/reap and
  a successful post-stop sweep. The repository has an unavailable-by-default
  receipt gate that prevents deletion from reaching cleanup without a claimed
  receipt; it does not have the production supervisor, authoritative process
  inventory, or independent proof that the receipt is true.

  If cleanup cannot be completed, preserve a retryable deletion record and
  the minimum non-content namespace/tombstone reference needed to resume
  cleanup; do not clear that reference or mark the job complete. Design its
  retention and eventual removal before implementation. This is a release
  gate, not a condition that may be waived by lease expiry or a successful
  database-only fence.
- **ADR alignment:** Preserves the approved storage/deletion lifecycle in
  ADR §§4.6, 7, and 10 and the shared-lock race guarantee,
  prevents new reservations after deletion wins, fences late publication,
  retains retryable cleanup, and never weakens dataset isolation or privacy.
  This proposal does not claim that the current service can prove worker
  termination or permanent cleanup; release remains blocked until that
  guarantee is implemented and verified.
- **Affected contract/data/tests:** No browser field changes. Implement the
  approved run cancellation reason, fencing token, lease owner/expiry, and
  terminal state. Implement deletion-job fields/state for retryable cleanup,
  sanitized failure code, attempt/pass timestamps, and a non-content
  artifact-namespace/tombstone reference if reconciliation must outlive
  dataset-row deletion. The current PostgreSQL suite covers both ordered
  outcomes for reservation, source capture, and publication versus deletion,
  and verifies fail-closed deletion when the supervisor is unavailable. Still
  required are concurrent in-flight ML, stale lease expiry, filesystem failure
  during cleanup, late staging writes, worker-stop failure injection,
  open handles, lost acknowledgements, process termination failure, and
  proof of no post-sweep recreation. Tests must prove deletion never reports
  completion while a worker can still write and that final cleanup occurs
  only after worker stop plus a verified final sweep.
- **Repository/evidence:** Current
  `findOwnedByIdForUpdate` and `findActiveOwnedByIdForUpdate` are both
  pessimistic-write queries; `DatasetDeletionTransactionService.prepare`
  marks deletion pending and coordinates imputation runs.
  `DatasetDeletionService` requires a positive supervisor receipt before it
  acquires the local/PostgreSQL writer gate or sweeps known dataset artifacts;
  the default provider is unavailable, and failure preserves retryable
  deletion-pending state. The success tests use synthetic receipts.
  Upload staging remains outside that dataset-ID registry because it
  precedes dataset-row creation. The synchronous Spring-to-FastAPI read
  timeout is not process-stop evidence. Production supervisor control,
  authoritative process inventory, and independent process/cleanup review
  remain external dependencies. Do not claim permanent deletion from a
  database fence, lease expiry, or best-effort sweep.

## 8. Completion and remaining acceptance order

The user supplied separate implementation authorization. The dedicated
imputation application path and local tests are implemented. Production
worker stop/reap is not implemented; deletion fails closed without a provider.
The latest full backend, ML, and frontend suites passed; exact commands,
counts, and evidence paths are listed at the top. The final local acceptance
audit for this pass found Phase 7C still blocked. Do not begin Phase 7D.

1. The local PostgreSQL integration and exact 32 MiB component-boundary tests
   are complete for the scenarios listed above. Remaining failure injection
   and deployed-network verification are not proven by the disposable stack.
2. Obtain the production immutable image identity and verify its target
   platform, Python patch, locked dependencies/native libraries, and effective
   estimator settings. The disposable ARM64 build is not production evidence.
3. Identify the deployed process supervisor and an independent reviewer;
   obtain independent evidence for the complete writer inventory, positive
   process stop/reap, post-stop sweep, and no recreation. The PostgreSQL
   writer gate is not proof of process termination; the reviewer remains
   unassigned.
4. Perform one final end-to-end acceptance review after those corrections.
   Keep permanent deletion and release blocked until independent evidence
   passes. Do not start Phase 7D until Phase 7C is accepted and release gates
   are satisfied.
