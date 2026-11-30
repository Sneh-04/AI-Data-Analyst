# Phase 7C Architecture Decision Record and Implementation Specification

**Status:** Product-owner decisions approved; implementation not authorized
**Date:** 2026-11-15
**Scope:** Design only. This document does not authorize Phase 7C implementation.

> The 13 product choices in Section 12 are **PRODUCT-OWNER APPROVED**. Other implementation recommendations remain **PROPOSED** until specified and approved. These approvals do not mean that any behavior is implemented or tested, and do not authorize Phase 7C implementation.

## 1. Purpose and scope

Phase 7C integrates the existing imputation implementation with authorized, server-stored datasets. It does not create a new statistical method, alter Phase 5/6 experiments, or implement Phase 7D reports/comparisons. The accepted [Phase 7B API contract](./PHASE7B_API_CONTRACT.md) governs profiling and missing-value semantics.

The roadmap places Phase 7C after Phase 7B and before quality reports/comparisons and broader frontend integration. Existing research experiments are not production APIs and must not be copied into a second implementation.

## 2. Settled technical constraints and verified current state

These are constraints for design and implementation, not product choices:

1. **Authorization belongs at the Spring gateway.** `DatasetAccessService.requireOwnedDataset` verifies authenticated ownership and active status. The current `DatasetController.clean` checks ownership but forwards the browser request—including its `records`—to ML and persists the result. Ownership of a dataset ID does not establish that caller-supplied rows came from it.
2. **The existing React cleaning flow sends records.** `Cleaning.jsx` currently sends `records` to `/api/datasets/{id}/clean`; migration must avoid a release state where a settings-only server breaks the old client or where browser rows remain authoritative.
3. **FastAPI is an internal service.** `/api/ml/*` routes require the internal API key. The key must remain server-to-server and must not be sent to React.
4. **The existing general cleaning route is not imputation-only.** `CleaningRequest` defaults `remove_duplicates` to `true` and `outlier_method` to `"iqr"`. The route performs those transformations. A request using that route without explicitly disabling them can change row counts and observed values.
5. **Current imputation configuration:** `imputation_config.py` configures BayesianRidge chained imputation, posterior sampling, randomized feature order, and 20 iterations. The cleaning service defaults to 20 draws and seed 42, then produces one point-filled result. The request/router does not currently guarantee seed propagation.
6. **Current method eligibility:** the numeric path can use a marginal fallback when feature-aware chained imputation is ineligible. Categorical, Boolean, and binary numeric columns use mode handling. Current service logic rejects all-missing columns and columns with missing datetimes. Identifier resolution includes name-based heuristics. These behaviors must be surfaced, not silently misrepresented.
7. **Point fill is not pooled inference.** The current cleaning output is a single point-filled table. The separate inference path performs multiple-imputation inference and Rubin pooling; Phase 7C must not combine these meanings or change the inference implementation.
8. **Versioning and files are separate resources.** Dataset versions are stored as files and database rows; restore writes a version over the mutable base file under a dataset lock. File writes and database commits are not one atomic transaction. `DatasetVersion.operation_params` and `diff_summary` are JSONB. Current version listing/activation does not inherently distinguish source snapshots from result versions.
9. **Timeout baseline:** the shared Spring `RestTemplate` defaults to 5 seconds connect and 90 seconds read, configurable via properties. The existing inference client has a separate timeout. Do not assume a longer timeout or transparent retry is already configured for cleaning.
10. **Missing-value semantic conflict:** the accepted Phase 7B contract treats literal null-like text as observed unless parsing or an explicit sentinel rule makes it missing. The existing cleaning normalizer maps some literal strings (`"NA"`, `"N/A"`, `"NULL"`, `"null"`) to missing. New imputation behavior must not inherit that conflict silently.

Relevant implementation evidence is in:

- `backend/src/main/java/com/aidataanalyst/controller/DatasetController.java`
- `backend/src/main/java/com/aidataanalyst/service/DatasetAccessService.java`
- `backend/src/main/java/com/aidataanalyst/service/MlServiceClient.java`
- `backend/src/main/java/com/aidataanalyst/service/DatasetStorageService.java`
- `backend/src/main/java/com/aidataanalyst/service/VersioningService.java`
- `backend/src/main/java/com/aidataanalyst/entity/DatasetVersion.java`
- `backend/src/main/java/com/aidataanalyst/Application.java`
- `frontend/src/pages/Cleaning.jsx`
- `ml-service/app/main.py`
- `ml-service/app/models/schemas.py`
- `ml-service/app/routers/cleaning.py`
- `ml-service/app/services/cleaning_service.py`
- `ml-service/app/services/imputation_config.py`
- `ml-service/app/routers/inference.py`
- `ml-service/app/services/multiple_imputation.py`

## 3. Product-owner decision summary

The selections below are **PRODUCT-OWNER APPROVED**. Remaining specifications identify implementation-contract details; they do not reopen the approved product choices.

| # | Decision | PRODUCT-OWNER APPROVED selection | Alternatives considered | Consequence and remaining specification |
|---|---|---|---|---|
| 1 | API and imputation-only execution | Dedicated settings-only `/imputations` route; harden `/clean`. | Repurpose `/clean`; retain its current caller-row behavior. | Clearer boundary; specify compatible rollout and any deprecation behavior. |
| 2 | NFCP eligibility | Reject runs when NFCP-MI is ineligible; no marginal fallback. | Expose marginal fallback as a separately named method. | Avoids silent method substitution; return actionable eligibility errors. |
| 3 | Identifier heuristics | Heuristics may suggest identifiers but require user confirmation. | Automatically apply heuristics; explicit identifiers only. | Confirmation prevents silently excluding features; specify confirmation UX and persistence. |
| 4 | Missing values | Follow Phase 7B semantics; only explicitly configured sentinels add missing values. | Legacy string normalization; inferred sentinels. | Keep profiling/imputation consistent; persist effective policy and sentinel settings. |
| 5 | Types and categorical handling | Reject the whole run for unsupported cases; use categorical mode with deterministic tie-breaking. | Partial success; other categorical methods. | No misleading partial result. The exact deterministic tie rule remains an implementation-contract detail. |
| 6 | Reproducibility | Seed 42, fixed 20 draws, and a versioned configuration identifier. | Per-run random default; client-selectable draw count. | Preserves current method defaults; specify the exact identifier and provenance fields. |
| 7 | Source and run lifecycle | Separate durable run record and typed source snapshot. | JSONB-only completed-version metadata; expose snapshots as results. | Supports reservation/retry and source integrity; specify schema and lifecycle without making snapshots selectable results. |
| 8 | No-op runs | Return `no_changes`; create no output version. | Create unchanged version; return an error. | Avoids duplicate result history; persist terminal idempotent run state. |
| 9 | Limits and timeouts | Retain Phase 7B resource ceilings and current timeout defaults. | Raise limits/timeouts; async jobs. | Keep bounded behavior; benchmark before proposing changes. |
| 10 | Preview and diagnostics | No preview by default; authenticated, explicitly requested, bounded preview. | Always include preview; full records/repair logs; no preview. | Preview is a sensitive-data exception. Specify row/column and response-byte bounds in the implementation contract. |
| 11 | In-progress duplicate requests | Return `202 Accepted` and provide authenticated status polling. | Bounded synchronous wait. | Responsive retries; specify polling route and response contract. |
| 12 | Original-upload hash | Retain it according to the dataset lifecycle. | Do not retain it. | Capture the exact upload-byte hash and delete it with the associated dataset under the lifecycle contract. |
| 13 | Canonical parsed-data hash | Defer in v1. | Compute it in v1. | Avoid unspecified canonicalization; source-artifact hash remains the run's byte identity. |

## 4. Proposed detailed decisions

### 4.1 API, trust boundary, and imputation-only execution

**PRODUCT-OWNER APPROVED direction:** Add a dedicated `POST /api/datasets/{id}/imputations` Spring route and a dedicated internal FastAPI imputation adapter (for example, `POST /api/ml/imputations`) that reuses the existing fill logic. Spring authenticates the user, resolves ownership and active state, loads the selected stored source, and supplies those rows to FastAPI. The adapter does not run duplicate removal or outlier handling. Harden the legacy gateway `/clean` path so it loads records from authorized storage or rejects the legacy behavior; no route may save an output computed from browser-supplied rows. Do not copy or independently implement the imputation algorithm.

**PROPOSED contract and rollout details:** Specify exact request/response schemas, validation and error mapping, and React compatibility/deprecation mechanics. Public requests must not accept `records`, arbitrary columns, paths, or output storage locations. Coordinate client migration so no deployed client/server pair silently breaks or retains the arbitrary-record persistence path.

**Acceptance criteria:**

- Tests send forged rows for an owned dataset and prove those rows are never sent to FastAPI or persisted.
- Imputation tests prove row count and row order remain unchanged.
- Tests compare every originally observed value before/after and prove it is unchanged.
- Tests prove duplicates and statistical outliers are not removed, capped, or otherwise modified by imputation.
- Both the new route and legacy `/clean` are covered; neither can persist caller-controlled rows.

### 4.2 Method and column policies

**PROPOSED:** The initial numeric method name is `nfcp_point_fill`, backed by the existing configured numeric implementation. **PRODUCT-OWNER APPROVED:** Categorical missing values use mode fill, reported separately from NFCP-MI. The per-column response mapping and the Boolean/binary numeric type-handling details remain PROPOSED technical contract details.

**PRODUCT-OWNER APPROVED:** Reject the whole run when NFCP-MI is ineligible; do not use a marginal fallback or silently substitute another numeric method. Reject resource-limit excess before ML execution.

**PROPOSED:** Return one `resolvedMethods` entry per input column, distinguishing numeric NFCP-configured fill, categorical mode, Boolean mode, binary-numeric mode, constant fill, preserved identifier, no-missing/preserved, and unresolved. If any column remains unresolved, the run must not claim complete imputation.

### 4.3 Missing-value semantics and type policies

**PRODUCT-OWNER APPROVED missing-value policy:** The new route follows the accepted Phase 7B contract, with explicitly configured sentinels as the only additional missing-value rule:

- Parser-produced null/NaN, empty CSV fields, Excel blank cells, and whitespace-only strings are missing as established by the parser/profile pipeline.
- Literal `"NA"`, `"N/A"`, `"NULL"`, `"null"`, and `"Unknown"` are observed text by default. They are missing only if the parser has already converted them or the user explicitly configures a sentinel.
- Sentinel matching and canonicalization must reuse Phase 7B behavior exactly; do not invent a second matching rule. Persist the effective configured sentinel set and policy version, never cell data.
- Zero and `false` remain observed unless an explicit supported sentinel configuration says otherwise. Do not mutate the source file.

**PROPOSED type-validation details:** The following matrix records the intended behavior; exact type detection, validation boundaries, and error mapping must be specified in the implementation contract. The categorical-mode and whole-run-rejection directions called out below are **PRODUCT-OWNER APPROVED**.

| Input case | Proposed behavior |
|---|---|
| Empty dataset / zero rows | Reject with actionable 422; no output version. |
| Heterogeneous mixed scalar families within a column | Reject with 422 unless the Phase 7B parser has a documented stable categorical representation; do not silently coerce numeric values to strings or vice versa. |
| Numeric, non-binary, with missing values | Use feature-aware BayesianRidge chained imputation when eligible; if ineligible, reject the whole run without fallback. |
| Categorical/object/string with missing values | **PRODUCT-OWNER APPROVED:** Mode fill, reported as categorical mode. The deterministic tie rule must be specified in the implementation contract and pinned in tests. |
| Boolean with missing values | Mode fill, reported as Boolean mode. |
| Binary numeric with missing values | Mode fill, reported as binary-numeric mode; do not send through continuous numeric chained imputation. |
| Constant column with missing values | Fill from the observed constant value and report constant fill. |
| All-missing column | Reject with 422; no fabricated value and no output version. |
| Datetime column with no missing values | Preserve unchanged. |
| Datetime/date-like column with missing values | Reject with actionable 422 in v1. |
| Identifier-like column | Preserve and report the resolution source; missing identifiers are unresolved/rejected, not silently synthesized. |
| Unsupported or unresolved type | **PRODUCT-OWNER APPROVED direction:** Reject the whole run and create no result version; do not return a partial result as completed. The exact status code and type-classification rules remain implementation-contract details. |

**PRODUCT-OWNER APPROVED identifier policy:** Name-based heuristics may suggest candidate identifiers, but must not exclude columns until the user confirms the suggestion. Persist the confirmed choice and its source (`user_confirmed_suggestion` or `user_declared`) in effective settings and resolved methods. The implementation contract must specify how suggestions and confirmations are represented.

**Acceptance criteria:** Tests cover empty input, mixed types, each supported type, all-missing, missing and complete datetime, constant columns, identifier declarations/heuristics, sentinels, and Phase 7B semantic parity. Invalid cases produce no visible result version.

### 4.4 Research integrity and reproducibility

**Settled research constraint:** Preserve the existing NFCP-MI configuration and behavior: BayesianRidge-based chained imputation, posterior sampling, randomized feature order, 20 iterations, and 20 independent draws by default. Preserve all observed values. Do not modify the research algorithm, historical results, or research scripts.

The product output is one point-filled cleaning table. It is not a set of completed datasets for Rubin pooling. Averaging stochastic fills is not Rubin's Rules pooled inference. Keep `/inference/pooled` and its inferential semantics separate and unchanged. Do not claim novelty or research validation from this integration.

**PRODUCT-OWNER APPROVED seed and draw policy; implementation contract remains PROPOSED:**

- Use seed `42` and exactly 20 independent draws; neither is caller-adjustable in v1.
- Spring sends seed `42` explicitly to FastAPI; FastAPI's strict schema accepts it and passes it to the shared service. Unknown fields must not be silently relied upon for seed behavior.
- Use a versioned configuration identifier. The concrete identifier and its versioning/compatibility policy must be frozen in the implementation contract before coding.
- Persist/return the effective normalized configuration, including method, resolved seed, draw count, estimator/configuration ID, iterations, order/sampling settings, missing-value-policy version, source version/hash identities, categorical policy, identifier inputs and confirmed heuristic results, sentinel configuration, domain constraints, resolved per-column methods, eligibility decisions, request schema version, application build, and relevant Python/scikit-learn/NumPy versions.
- Persist effective settings as validated structured metadata; do not store rows or cell-level repair values.
- A configuration or schema behavior change requires a new version identifier and compatibility tests.

**PRODUCT-OWNER APPROVED timeout/retry policy:** Retain the Phase 7B resource ceilings and current shared-client timeout defaults (5-second connect, 90-second read). Do not add a transparent retry for the imputation POST. On timeout, return a sanitized 504 and require a replay with the same idempotency key; the gateway resolves the existing run state rather than starting an independent logical operation. Align other timeout layers to these defaults. Any proposed increase or async execution change would require new evidence and approval.

**Acceptance criteria:** Under a pinned runtime, same exact source bytes, normalized effective settings, seed, and configuration produce the same result. Tests verify the seed reaches the engine, observed values remain unchanged, and the run is labeled point-fill only. No test equates draw spread with pooled uncertainty.

### 4.5 Source identity and exact version reads

Two hashes have different meanings and must never be conflated:

1. **Original uploaded-file hash (`originalUploadedFileSha256`):** SHA-256 over the exact bytes originally uploaded. **PRODUCT-OWNER APPROVED:** retain this hash according to the dataset lifecycle. Capture it from upload bytes and remove it when the associated dataset is permanently deleted. If the original bytes were not retained or the hash was not recorded, do not reconstruct or claim it from parsed/re-serialized data.
2. **Source artifact hash (`sourceArtifactSha256`):** SHA-256 over the exact bytes of the precise base snapshot or saved version selected for this run. This version-scoped byte identity is authoritative for source-version provenance and reproducibility. A parsed or re-serialized XLS/XLSX/CSV file must not be described as having the original uploaded file's byte hash.
3. **Canonical parsed-data hash (`canonicalDataSha256`):** **PRODUCT-OWNER APPROVED:** deferred in v1. Do not include or compute it in v1 API/provenance. If considered in a later version, it requires a separately approved, versioned deterministic canonicalization definition covering column order/names, scalar types, nulls, dates, numeric representation, and row order.

For a selected immutable saved version, read that exact version file, not the current base file. For a mutable base-file selection, **PROPOSED:** under the same per-dataset coordination used by restore, read/copy the exact bytes into a temporary immutable source snapshot, compute its `sourceArtifactSha256`, atomically publish the snapshot, then parse and execute from that snapshot. Release the dataset lock after the immutable snapshot is established; do not hold it during ML computation.

For an output, compute `outputFileSha256` over the exact serialized output bytes actually persisted. A canonical output-data hash is not part of v1; if introduced later, label it separately and version its canonicalization.

**PROPOSED restore coordination:** Restore and base-source snapshot creation acquire the same dataset lock. Restore publishes a replacement base file atomically (temporary file plus same-filesystem atomic move where supported). A run reads only its captured immutable snapshot after releasing the lock. Output-version allocation and restore eligibility are checked under the dataset lock. A restore cannot observe an incomplete output as selectable.

**PROPOSED version terminology:** Use `versionNumber` in the public request, consistent with Phase 7B. In responses, make direction explicit with `source.versionNumber` and `output.versionNumber`; do not introduce a competing `sourceVersionNumber` field. If no version is supplied, the gateway selects the current base and creates a source snapshot with its own version identity under the same lock.

**PROPOSED lifecycle classification:** Distinguish `source_snapshot` from `imputation_result` explicitly. Source snapshots are provenance artifacts, not cleaning results; they must not appear as selectable/restorable cleaning results. Version list and restore APIs must expose an artifact type or filter them. If existing `DatasetVersion` cannot safely represent that distinction, select a separate artifact/run model rather than overloading the UI behavior.

### 4.6 Persistence, idempotency, failures, and no-op behavior

File storage and PostgreSQL cannot share an ordinary atomic transaction. Do not claim they are atomic. **PRODUCT-OWNER APPROVED direction:** use a durable run record separate from the typed immutable source snapshot, with a unique idempotency scope such as `(datasetId, idempotencyKey)` and the two-step fingerprint/source-binding protocol below. A run record is required because JSONB on completed versions cannot reserve in-flight or no-op operations. **PROPOSED technical details:** specify the concrete database schema, migration, transaction implementation, and storage representation while preserving the approved reservation and immutable-snapshot guarantees.

**PROPOSED reservation and source-binding protocol:**

1. Validate the authenticated owner, requested source selector, request schema, normalized settings, and limits before ML. Build a preliminary request fingerprint from the dataset ID, source selector (a specific version or the `current_base` selector), and canonical effective settings. Do not include rows or cell values.
2. In a short transaction against the authoritative PostgreSQL primary, insert a unique `(datasetId, idempotencyKey)` reservation containing the preliminary fingerprint, run ID, fencing/attempt token, and `RESERVED` state, then commit. **Reservation success is confirmed only after the commit is acknowledged or a committed matching reservation is found by authoritative lookup.** A successful insert before commit, an uncommitted transaction, or a method return before commit is not reservation success. No source-file access/copy, snapshot publication, or ML request may begin before this gate.
3. If the database definitively rejects or rolls back the insert/transaction, do not capture a source or call ML; return a sanitized retryable service error (proposed 503) where retry is appropriate. A uniqueness conflict is not treated as an insert failure: query the existing reservation. If the connection fails during commit and the outcome is ambiguous, use a fresh transaction/connection to query the same key on the authoritative primary, not a cache or potentially lagging replica. If the committed row exists, compare its preliminary fingerprint and attach to/reuse it; a mismatch returns 409. If a reliable lookup confirms no row, retry the same unique reservation safely. The unique constraint resolves simultaneous retries; a losing insert must look up and reuse the winner. If the database is unavailable or the result remains uncertain, stop with a sanitized retryable 503 and do not capture a source or call ML. Only the request that establishes the durable reservation owns source capture.
4. The reservation owner captures the selected exact source under restore coordination into a run-specific staging artifact, computes `sourceArtifactSha256`, and atomically publishes the immutable snapshot. Bind that snapshot reference, source version identity/hash, and final execution fingerprint (preliminary fingerprint plus source-artifact hash) to the reserved run using a conditional state/token update. Only a successfully bound run may enter `SOURCE_BOUND` and proceed to ML. Do not hold the dataset lock during ML.
5. A same-key replay always looks up the reservation first. If a source snapshot is bound, it reuses that exact immutable artifact and final fingerprint—even if the mutable base file has since changed. If capture completed and the artifact was published but the DB binding failed, recovery must verify and bind that same run-specific artifact; it must not recapture the base. If capture did not produce a complete immutable artifact, mark the run terminally failed (or recover only the exact persisted staging artifact); do not silently select a new source under the same key. A new logical run requires a new key.
6. After source binding, run ML using the bound snapshot, effective settings, and resolved seed. Do not transparently retry with a new key. A timeout is an uncertain attempt, not a completed run. A same-key replay may retry only against the bound snapshot/settings/seed and under a lease plus fencing-token check so a stale ML attempt cannot publish after a newer attempt.
7. Write output to a unique staging file; validate row/column/value invariants and calculate output hash. Do not expose staging files or incomplete versions.
8. Atomically rename the staged output on the same filesystem where supported, then in one DB transaction publish the result version and mark the run completed. If DB commit fails, remove the unpublished output. If the process crashes between file publication and DB commit, startup/periodic reconciliation removes or quarantines unreferenced files. Snapshot publication/binding failures are similarly reconciled by run ID; no unbound snapshot is exposed as a version.
9. A terminal failed run is not a completed result. Error responses and version lists must not present it as one. Retry behavior and stale-reservation recovery must be explicit, bounded, and tested.

**PROPOSED concurrent restore behavior:** Restore and source snapshot creation share dataset locking; result publication allocates version metadata under the same lock. Restore can target only completed `imputation_result` versions, never a source snapshot or an in-progress run. No lock is held for the duration of ML.

**PRODUCT-OWNER APPROVED no-op behavior:** If the selected source has no imputable missing cells, return `status: "no_changes"`, `imputedCellCount: 0`, and no output version. Persist the idempotent terminal run result, but do not create a duplicate result file/version. A source snapshot may still be retained when required to establish the run's source identity; it is a non-restorable provenance artifact, not an output version. The response has `output: null`. This requires run-state persistence independent of result versions.

**PROPOSED acceptance tests:** Inject failure at reservation insert and transaction commit, after reservation, during/after snapshot capture, during fingerprint binding, during ML, during output write/rename, at result DB insert/commit, during cleanup, and at process-crash-equivalent points. Verify that reservation insert failure causes neither source capture nor ML; ambiguous commit followed by a committed-row lookup reuses the reservation; a reliable no-row lookup permits a safe unique-key retry; and an unavailable/uncertain database stops processing with a retryable service error. Test concurrent same-key/same-preliminary-fingerprint requests and replay resolving to one reservation/snapshot, same-key conflicting requests, different-key concurrent runs, a base-file change before same-key replay, restore racing with source capture, restore racing with result publication, stale leases/fencing tokens, and retry after timeout. Assert concurrent same-key requests use one bound source snapshot, at most one visible completed output, exact source stability, no incomplete version exposure, and eventual orphan cleanup/quarantine.

### 4.7 Resource limits, diagnostics, and privacy

**PRODUCT-OWNER APPROVED limits policy; enforcement details remain PROPOSED:** Retain the accepted Phase 7B byte, row, column, cell, and serialized ML-body ceilings. Enforce limits in Spring before sending records to FastAPI and enforce a defensive equivalent in FastAPI. These ceilings are not evidence that the imputation engine can process the maximum within memory/deadline. Benchmark representative workloads before proposing any increase. Exceeding a limit rejects the run; it never silently changes method.

**PRODUCT-OWNER APPROVED API timeout policy:** Retain the shared Spring client's current 5s connect / 90s read defaults. No transparent POST retry. Any frontend/proxy/request timeout must be aligned so it does not cause untracked processing; document the effective deadline. A 504 is an uncertain execution outcome resolved by the idempotency key.

**PROPOSED diagnostic fields safe for an authenticated owner response:** aggregate row/column/imputed/unresolved counts; missingness counts and percentages; per-column method/status; bounded warnings; convergence/eligibility status without row-level values; source/output version and hashes; configuration/runtime identities. Column names and aggregate statistics remain sensitive metadata: return only to the authorized owner, cap response size, and never write them to general logs.

**PRODUCT-OWNER APPROVED preview policy:** Do not include a preview by default. Only return one when explicitly requested by the authenticated owner. It must be bounded and is the sole explicit cell-value response exception. Never log preview values. Never return full `records`, `original_value`, `imputed_value`, or cell-level repair logs; do not persist repair logs by default. Specify row, column, and response-byte bounds in the implementation contract; no response-byte limit is set by this ADR. This applies to the new imputation API. Legacy cleaning privacy behavior requires a separate migration decision and must not be copied to the new route.

### 4.8 No-op and idempotency response contract

**PRODUCT-OWNER APPROVED response policy:** A completed run returns either `status: "completed"` with a result version, or `status: "no_changes"` with `output: null`. A same-key retry first resolves the existing reservation and reuses its bound immutable source snapshot; it never re-reads a changed base file. If an authoritative lookup confirms that no reservation committed, the request may safely retry the unique reservation; if lookup is unavailable or uncertain, return a retryable service error without source capture or ML. It returns the same terminal result or resumes the same bound run under the fencing protocol in Section 4.6. A same-key request with different preliminary source selector/effective settings returns 409. An in-progress duplicate returns `202 Accepted` with a non-sensitive operation identifier; the owner can poll an authenticated status endpoint. It must not start a second source capture or publication. The status route and exact response schema remain implementation-contract details.

## 5. Proposed API contract

These examples are design proposals, not implemented endpoints.

### 5.1 React to Spring

```http
POST /api/datasets/41/imputations
Authorization: Bearer <JWT>
Idempotency-Key: 6a5a07ea-4015-46e5-9a9f-8ff74a3ca2de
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

`versionNumber` is optional; when omitted, Spring snapshots the current base bytes under restore coordination and assigns the snapshot its own version identity. The server applies seed `42` and exactly 20 draws; the public caller cannot override them. The public request never accepts rows, column metadata, storage paths, arbitrary output paths, or experimental MNAR parameters.

### 5.2 Spring to FastAPI

**PROPOSED:** Use a dedicated internal route, protected by the existing internal-key middleware:

```http
POST /api/ml/imputations
X-Internal-Key: <service credential>
Content-Type: application/json
```

```json
{
  "schemaVersion": "imputation-request-v1",
  "source": {
    "versionNumber": 2,
    "sourceArtifactSha256": "<source-artifact-sha256>"
  },
  "records": [
    {"record_id": "r1", "age": 31, "region": "North"},
    {"record_id": "r2", "age": null, "region": "South"}
  ],
  "method": "nfcp_point_fill",
  "seed": 42,
  "drawCount": 20,
  "configurationVersion": "<versioned-configuration-id>",
  "missingValuePolicyVersion": "phase7b-v1",
  "sentinelValues": [],
  "identifierColumns": ["record_id"],
  "domainConstraints": {
    "age": {"min_value": 0, "max_value": 120, "integer": true}
  }
}
```

Spring constructs `records` only from the authorized immutable source snapshot. FastAPI validates the strict schema, passes the seed to the existing shared service, enforces resource bounds, and returns completed rows internally for persistence plus bounded, value-free diagnostics. The internal endpoint must not call duplicate removal or outlier handling.

### 5.3 Spring response

**PROPOSED successful response:**

```json
{
  "status": "completed",
  "runId": "4c1df293-b22b-4b24-8fd5-d3d18ceac812",
  "source": {
    "versionNumber": 2,
    "sourceArtifactSha256": "<source-artifact-sha256>"
  },
  "output": {
    "versionNumber": 3,
    "outputFileSha256": "<output-file-sha256>"
  },
  "method": "nfcp_point_fill",
  "configurationVersion": "<versioned-configuration-id>",
  "schemaVersion": "imputation-request-v1",
  "seed": 42,
  "drawCount": 20,
  "summary": {
    "rowCount": 100,
    "columnCount": 8,
    "imputedCellCount": 12,
    "unresolvedCellCount": 0
  },
  "resolvedMethods": {
    "age": "nfcp_point_fill",
    "region": "categorical_mode",
    "record_id": "preserved_identifier_user_declared"
  },
  "warnings": [],
  "preview": null
}
```

**PROPOSED no-op response:**

```json
{
  "status": "no_changes",
  "runId": "4c1df293-b22b-4b24-8fd5-d3d18ceac812",
  "source": {
    "versionNumber": 2,
    "sourceArtifactSha256": "<source-artifact-sha256>"
  },
  "output": null,
  "summary": {"rowCount": 100, "columnCount": 8, "imputedCellCount": 0},
  "warnings": [],
  "preview": null
}
```

If `includePreview=true`, the response contains only a bounded preview. The exact row, column, and byte bounds must be specified in the implementation contract; this ADR does not set a response-byte limit. Do not return complete records or repair logs.

### 5.4 Proposed error mapping

| Condition | Proposed status |
|---|---:|
| Missing/invalid JWT | 401 |
| Invalid options or malformed request | 400 |
| Dataset/version missing, inactive, or not owned | 404 |
| Input exceeds a configured byte/row/column/cell limit | 413 |
| Unsupported schema, mixed-type input, or ineligible missing datetime/all-missing column | 422 |
| Same idempotency key with different source/settings | 409 |
| Same-key duplicate while the run is in progress | 202 with operation identifier; authenticated status polling |
| Reservation database unavailable or commit outcome cannot be resolved | 503; retryable, with no source capture or ML execution |
| ML unavailable or internal service failure | 502 |
| ML deadline exceeded / uncertain execution | 504 |

Error mapping must match existing exception conventions after inspection. Responses must not reveal stored paths, rows, cell values, internal URLs, stack traces, or service credentials.

## 6. Service responsibilities

```text
React Cleaning page
  | settings + dataset/version + Idempotency-Key; never rows
  v
Spring Boot gateway
  | JWT, typed validation, ownership, active state, source selection/limits
  | DatasetStorageService: snapshot exact bytes + source-artifact hash
  | run reservation/idempotency and restore coordination
  | MlServiceClient + internal key
  v
FastAPI dedicated imputation adapter
  | strict internal schema and compute bounds
  | existing cleaning_service fill logic + imputation_config
  | no duplicate removal, outlier handling, persistence, or user authorization
  v
Spring Boot persistence
  | staged output file + exact-byte hash
  | completed result version + provenance/run state
  v
PostgreSQL run/version metadata + dataset storage artifacts
  |
  +--> explicit restore of completed result only; source snapshots are not selectable

Separate existing inference path:
React -> Spring authorized stored-data load -> FastAPI pooled inference
      -> Rubin-pooling result; unchanged by Phase 7C
```

- **React:** Send only settings, selected dataset/version, preview opt-in, and idempotency key. Display run state, source/output version, method resolution, counts, and warnings. For an in-progress duplicate, poll the authenticated status endpoint from the `202` response.
- **Spring:** Own auth, source selection, immutable snapshot, limits, seed resolution, two-step idempotency reservation/source binding, confirmation of durable reservation before any source/ML work, coordination with restore, persistence, cleanup/reconciliation, and sanitized responses. Same-key concurrent requests attach to one reservation and cannot capture different source snapshots; unresolved DB outcomes stop processing.
- **FastAPI:** Validate internal payload, execute shared imputation code, preserve observed values and row shape, return internal completed rows plus diagnostics. Do not log row values.
- **PostgreSQL:** Persist run reservation/status and completed version provenance in a durable run record separate from the typed source snapshot. A dedicated run table or equivalent rigorously tested store is required by the approved persistence direction.
- **Storage:** Keep base data, source snapshots, staging files, and output versions distinct. Hash exact stored bytes; never infer original-upload identity from re-serialization.
- **VersioningService:** Publish only completed result versions; source snapshots are non-restorable artifacts; restore and source capture coordinate through the dataset lock.
- **Inference pipeline:** Keep existing pooling and Rubin's Rules behavior separate and unchanged.

## 7. Storage and database proposal

**PRODUCT-OWNER APPROVED persistence direction; schema remains PROPOSED:** Use a durable run record separate from the typed immutable source snapshot. A compact `imputation_runs` table (or equivalent rigorously tested reservation store) is needed because completed `DatasetVersion.operation_params` alone cannot safely represent reservation, in-progress state, retry leases, no-op terminal results, and conflicting-key detection. Candidate fields: run ID, dataset ID, unique idempotency scope `(datasetId, idempotencyKey)`, preliminary request fingerprint, bound final execution fingerprint, source selector, source version and `sourceArtifactSha256`, immutable source-artifact reference, source-capture/binding state, effective settings JSON, run state, attempt/lease/fencing metadata, result version if any, timestamps, and sanitized failure code. Reservation insertion and state changes must be durably committed before dependent source capture/ML work; ambiguous commit recovery queries the authoritative primary by the same unique key. Store no rows, cell values, service secrets, or preview data in run metadata. Retain the original-upload hash with dataset metadata for the dataset lifecycle, not as a substitute for the source-artifact hash.

**PRODUCT-OWNER APPROVED lifecycle constraint; representation remains PROPOSED:** Version/artifact metadata must distinguish `source_snapshot` from `imputation_result`. Source snapshots must not appear as selectable/restorable cleaning results. The implementation contract must choose a representation that enforces this separation, whether by typed metadata or a separate artifact representation.

Any schema change requires a migration and tests against both a clean database and an upgraded database; production configuration uses `ddl-auto: validate`. An active-version pointer is outside this Phase 7C design and must not be added as part of this work. Dataset deletion must include run rows, source snapshots, staging artifacts, output versions, and retryable cleanup.

## 8. Traceable implementation sequence

All changes in this sequence are **PROPOSED** and require implementation approval after this ADR is approved.

### Stage 7C.1 — Contract and validation

- **Objective:** Freeze routes, policies, errors, state transitions, and result shape before implementation.
- **Likely files:** New Java DTOs under `backend/.../dto/`; `DatasetController.java`; `MlServiceClient.java`; `ml-service/app/models/schemas.py`; API contract documentation.
- **Approach:** Freeze the approved endpoint, `versionNumber`, seed/draw defaults, strict unknown-field rejection, missing/type behavior, preview, no-op, idempotency, and limits. Specify remaining tie-breaking, preview bounds, polling schema, and configuration identifier details without reopening approved choices.
- **Dependencies:** Phase 7B API contract; product-owner choices recorded in Section 12.
- **Tests:** Java/Python schema tests for valid request, defaults, unknown fields, records rejection at public API, fixed-seed enforcement, invalid constraints/sentinels, no-op response shape, and error mapping.
- **Acceptance:** Java/Python/documented schemas agree; no required behavior remains to implementation guesswork, and unresolved contract details are specified before implementation.
- **Risk:** Contract drift or breaking the existing Cleaning client.

### Stage 7C.2 — Imputation-only ML adapter

- **Objective:** Invoke the existing fill logic with explicit seed and policy, without unrelated clean transformations.
- **Likely files:** `ml-service/app/models/schemas.py`, a dedicated adapter in `ml-service/app/routers/`, `cleaning_service.py`, `imputation_config.py`, existing cleaning/imputation tests.
- **Approach:** Reuse the shared fill function; add strict internal schema; propagate seed `42`; resolve columns under the approved policies; reject NFCP-ineligible runs; do not run duplicate removal or outlier handling.
- **Dependencies:** Approved Stage 7C.1 contract.
- **Tests:** Row count/order, observed-value preservation, duplicates/outliers unchanged, fixed-seed reproducibility, 20 draws/config settings, categorical tie cases under the specified deterministic rule, Boolean/binary/constant/identifier confirmation, missing date/all-missing/empty/mixed, sentinel behavior, resource rejection, no repair values in response/logs.
- **Acceptance:** Existing methodology is unchanged; imputation-only invariants hold; ineligible cases reject without method substitution; unsupported inputs fail safely.
- **Risk:** Changing shared normalizer can regress legacy cleaning; isolate/version the Phase 7B policy.

### Stage 7C.3 — Authorized exact-source loading

- **Objective:** Ensure only an exact owner-authorized stored source reaches ML.
- **Likely files:** `DatasetController.java`, `DatasetAccessService.java`, `DatasetStorageService.java`, `VersioningService.java`, `MlServiceClient.java`, new orchestration service, tests.
- **Approach:** Resolve owner/active dataset and requested `versionNumber`; coordinate base-byte snapshot with restore; hash bytes before parsing; parse from immutable snapshot; enforce all limits before ML; harden legacy `/clean`.
- **Dependencies:** Stages 7C.1 and 7C.2; parser/version lifecycle.
- **Tests:** Foreign user/dataset/version, browser-forged rows, base mutation, exact saved-version selection, XLS/XLSX source-artifact versus original-upload hash distinction (never equate re-serialized bytes with original bytes), missing file, concurrent restore/snapshot, pre-ML limit checks.
- **Acceptance:** FastAPI sees only Spring-loaded authorized records; source identity is exact and immutable; rejects call no ML and publish no version.
- **Risk:** Existing base file is mutable; lock and atomic replacement semantics must be verified.

### Stage 7C.4 — Run reservation, persistence, provenance

- **Objective:** Ensure retries/failures/concurrency cannot create misleading completed versions.
- **Likely files:** `VersioningService.java`, `DatasetVersion.java`, repositories, new run entity/repository/migration or equivalent reservation-store implementation, storage/deletion services, tests.
- **Approach:** Durably commit the unique key and preliminary fingerprint before any source or ML work; resolve insert/ambiguous-commit outcomes by authoritative lookup. Then capture one immutable source artifact, bind its exact source-artifact hash into the final execution fingerprint, and run/persist using that bound identity. Stage/hash output; publish file and DB metadata with compensation and reconciliation; persist effective settings; separate source snapshot from result; no-op terminal run without result version.
- **Dependencies:** Exact source model and result contract.
- **Tests:** Reservation insert failure with no snapshot/ML call; ambiguous commit with row lookup/reuse; reliable no-row lookup with safe reservation retry; unavailable DB with no processing; failures at capture/binding/ML/persistence; file/DB commit failure; orphan reconciliation; concurrent duplicates/conflicting reuse; replay after the base changes; timeout replay against the same snapshot; stale lease/fencing; concurrent different runs; restore races, deletion of all artifacts, and no-op idempotency.
- **Acceptance:** At most one visible completed result per logical run; failed/in-progress runs are not selectable; source/output hashes verify; no untracked artifacts remain after recovery.
- **Risk:** Filesystem and database do not provide one transaction; failure protocol must be validated rather than described as atomic.

### Stage 7C.5 — Frontend compatibility

- **Objective:** Migrate the current workflow to settings-only requests and explicit run state.
- **Likely files:** `frontend/src/pages/Cleaning.jsx`, `frontend/src/api/client.js`, dataset/version context and focused tests.
- **Approach:** Send no rows; retain one idempotency key across retry; render source/result versions, method/status, warnings, aggregate counts, and opt-in bounded preview. Keep point-fill distinct from pooled inference. Filter source snapshots from cleaning result choices.
- **Dependencies:** Stable Spring contract and version behavior.
- **Tests:** Request payload has no records; retry idempotency; loading/error/no-op/in-progress; 202 response and authenticated status polling; specified preview bounds; source snapshot not selectable/restorable; warnings and unsupported columns.
- **Acceptance:** Existing cleaning flow is usable without a client/server compatibility gap or full-table response.
- **Risk:** Existing UI keeps parsed records in state; ensure they are not submitted or exposed inadvertently.

### Stage 7C.6 — End-to-end acceptance

- **Objective:** Verify upload/select → authorized run → persistence → preview/retry → explicit restore on an isolated stack.
- **Likely files:** Existing backend/ML/frontend integration harnesses and focused tests; reports updated only with actual evidence.
- **Approach:** Use isolated database/storage and synthetic data; record actual HTTP, DB, file hashes, run-state transitions, and UI evidence.
- **Dependencies:** Stages 7C.1–7C.5.
- **Tests:** CSV and supported Excel formats; all type/missing policies; two-user isolation; selected source version; failure/concurrency matrix; no-op; restore; deletion; regressions for cleaning, inference, upload/profile and other affected flows.
- **Acceptance:** Every checklist item in Section 10 passes with actual commands and evidence. Do not infer end-to-end correctness from unit tests or earlier reports.
- **Risk:** Phase 7B acceptance does not prove unrelated application workflows or new Phase 7C lifecycle behavior.

## 9. Research integrity checklist

- [ ] Reuse the existing `imputation_config.py` and shared cleaning-service implementation; do not copy research scripts into production.
- [ ] Preserve BayesianRidge chained imputation, posterior sampling, randomized order, 20 iterations, and 20 independent draws by default.
- [ ] Propagate and persist seed `42`; do not silently ignore or override it.
- [ ] Preserve all observed values, row count, row order, and columns during imputation.
- [ ] Label the result as one point-filled table, never as pooled inference.
- [ ] Never describe averaged stochastic fills as Rubin's Rules pooled inference.
- [ ] Keep the existing pooled inference path and its semantics separate and unchanged.
- [ ] Report categorical/Boolean/binary mode separately from numeric chained imputation.
- [ ] NFCP-ineligible runs are rejected; no marginal or other silent fallback is performed.
- [ ] Reject resource-limit excess; never silently downgrade methods to satisfy limits.
- [ ] Do not claim novelty, causal conclusions, or MCAR/MAR/MNAR identification.
- [ ] Do not modify, rerun, regenerate, or overwrite Phase 5/6 experiments or historical results.

## 10. Complete proposed acceptance checklist

### Contract and authorization

- [ ] Public request is typed, strict, and settings-only; it rejects rows, arbitrary columns, paths, and storage keys.
- [ ] JWT ownership and active-state checks precede source reads, run reservation, or ML calls.
- [ ] Requested saved version is owner-scoped; base source capture and restore are coordinated.
- [ ] FastAPI remains internal-key protected; React never receives internal key or direct ML URL.
- [ ] Legacy `/clean` cannot persist output computed from caller-supplied rows.

### Imputation semantics

- [ ] Dedicated ML adapter does not remove duplicates or handle/cap outliers.
- [ ] Row count/order and all observed cell values are unchanged.
- [ ] Numeric, categorical, Boolean, binary numeric, constant, identifier, datetime, empty, mixed, and all-missing policies match the approved contract.
- [ ] `"NA"`, `"N/A"`, `"NULL"`, `"null"`, `"Unknown"`, zero, and false follow Phase 7B semantics unless explicitly configured as sentinels.
- [ ] Every column has a resolved method/status; NFCP-ineligible runs reject without fallback.
- [ ] Over-limit runs reject before ML; no size-triggered method changes.
- [ ] Output is point-fill only; pooled inference/Rubin's Rules remains separate.

### Provenance, persistence, concurrency

- [ ] The source-artifact hash is computed over exact selected-version bytes and remains authoritative for run provenance. The original-upload hash is retained separately under the dataset lifecycle; the canonical parsed-data hash is absent in v1.
- [ ] Base-file source snapshot is immutable and created under coordination with restore; processing uses the captured snapshot.
- [ ] Output hash matches exact persisted output bytes.
- [ ] Source snapshots are not selectable/restorable cleaning results.
- [ ] No-op returns `no_changes` and creates no result version, while retaining idempotent run state.
- [ ] Effective settings, schema/config/policy/build/runtime versions, resolved methods, identifier suggestions and user confirmations, sentinels, constraints, seed `42`, and 20 draws are persisted without cell values.
- [ ] Concurrent duplicate key/fingerprint requests share one reservation and one immutable source snapshot; conflicting reuse returns 409.
- [ ] Timeout replay uses the same key/bound source artifact/effective settings/seed and cannot publish twice, even if the mutable base changes.
- [ ] Reservation, snapshot capture, fingerprint binding, ML, and persistence failures have tested terminal/recovery behavior; no retry silently binds a different source under the same key.
- [ ] Reservation insert failure prevents source capture and ML; an ambiguous commit is resolved by authoritative same-key lookup; a confirmed missing row permits safe reservation retry; unresolved database availability prevents processing.
- [ ] Restore racing with capture/publication cannot yield torn input or expose incomplete output.
- [ ] Injected ML/file/rename/DB/commit failures do not appear completed; orphan cleanup/reconciliation is tested.
- [ ] Dataset deletion removes run records and all source/staging/output artifacts through verified cleanup.
- [ ] Dataset deletion also removes the retained original-upload hash according to the dataset lifecycle.

### Privacy, resources, and integration

- [ ] No cell-level repair log, original value, imputed value, full table, or preview value is returned/persisted/logged by default.
- [ ] Preview is opt-in and owner-authorized, bounded by row/column/response-byte limits specified in the implementation contract, and never logged.
- [ ] Diagnostics are aggregate/per-column metadata, bounded, and returned only to the authorized owner.
- [ ] Byte/row/column/cell/body limits run before ML serialization; FastAPI also enforces defensive bounds.
- [ ] Spring connect/read timeout defaults and all proxy/client deadlines are aligned; no transparent POST retry occurs.
- [ ] Frontend sends settings only, retains the idempotency key across retry, and uses authenticated status polling after a 202 in-progress response.
- [ ] Existing upload/profile, general cleaning, restore, deletion, and pooled inference regressions are tested.
- [ ] Isolated E2E evidence includes actual HTTP responses, database/run state, exact stored hashes, and UI behavior.
- [ ] `git diff --check` passes and unrelated worktree changes are preserved.

## 11. Security and privacy assessment

The current browser-record trust issue is a data-integrity and authorization-boundary defect: dataset ownership does not authenticate the rows in a request body. Spring must be the sole authority for selecting and loading records from the owner-authorized stored source. This applies to every route that persists a version, not only the new endpoint.

Dataset IDs, versions, previews, restore targets, and run status require owner checks. File paths remain server-derived. The internal API key stays service-to-service. Validate request schemas and limits at both service boundaries and sanitize exceptions.

Imputed output and source snapshots are sensitive data. General logs, traces, analytics, DB metadata, idempotency fingerprints, and errors must not contain rows or cell-level values. A preview is an explicit opt-in exception for the authenticated owner, with a hard response cap. Column names, aggregate counts, and method resolution can themselves be sensitive metadata and must not enter general logs.

Filesystem and database writes cannot be described as one atomic commit. Staging, compensation, and orphan reconciliation are required; failure and crash-equivalent tests establish the actual guarantee. Do not claim stronger deletion or atomicity than evidence supports.

## 12. Product-owner decisions and remaining specifications

The product owner selected all 13 decisions below. They are **PRODUCT-OWNER APPROVED**; this records approval of the product choices only and is not implementation authorization.

1. **PRODUCT-OWNER APPROVED:** Use the dedicated `/imputations` route and harden `/clean`.
2. **PRODUCT-OWNER APPROVED:** Reject runs when NFCP-MI is ineligible; do not use marginal fallback.
3. **PRODUCT-OWNER APPROVED:** Identifier-name heuristics may suggest candidate columns, but require user confirmation before applying the identifier policy.
4. **PRODUCT-OWNER APPROVED:** Follow Phase 7B missing-value semantics; support explicitly configured sentinels only.
5. **PRODUCT-OWNER APPROVED:** Reject the whole run for unsupported cases; use categorical mode with deterministic tie-breaking.
6. **PRODUCT-OWNER APPROVED:** Use seed `42`, fixed 20 draws, and a versioned configuration identifier.
7. **PRODUCT-OWNER APPROVED:** Keep a separate durable run record and typed source snapshot.
8. **PRODUCT-OWNER APPROVED:** Return `no_changes` and do not create an output version when there is nothing to impute.
9. **PRODUCT-OWNER APPROVED:** Retain Phase 7B resource ceilings and current timeout defaults.
10. **PRODUCT-OWNER APPROVED:** No preview by default; allow an authenticated, explicitly requested, bounded preview.
11. **PRODUCT-OWNER APPROVED:** Return `202 Accepted` for in-progress duplicate requests and provide authenticated status polling.
12. **PRODUCT-OWNER APPROVED:** Retain the original-upload hash according to the dataset lifecycle.
13. **PRODUCT-OWNER APPROVED:** Defer the canonical parsed-data hash in v1.

### Remaining implementation-contract details (not product choices reopened)

- Specify deterministic categorical-mode tie-breaking. Do not select or imply a rule until it is explicitly written into the implementation contract.
- Specify preview row, column, and response-byte bounds. In particular, this ADR does not prescribe a response-byte limit.
- Specify the versioned configuration identifier and its compatibility/versioning policy.
- Specify the authenticated run-status route and exact response schema for 202 polling.
- Specify the identifier-suggestion and user-confirmation UX and serialized representation.
- Specify the concrete durable run-record schema, typed source-snapshot representation, and original-upload hash storage/deletion linkage consistent with the approved dataset lifecycle.
- Specify how Phase 7B sentinel configuration is represented on the new endpoint without changing its established missing-value semantics.

## 13. Authorization boundary

**This is a design document only. The Section 12 product decisions are approved, but they do not authorize Phase 7C implementation, application-code or test changes, dependency installation, experiment execution, or historical-result modification. No Phase 7C stage may begin until the user separately gives explicit implementation authorization and the remaining implementation-contract details are specified and approved.**
