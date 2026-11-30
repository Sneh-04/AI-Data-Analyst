# Phase 7C Product-Owner Review Checklist

**Status:** Owner decisions dated 2026-11-16, separate user implementation
authorization, implementation evidence, and disposable runtime verification
are recorded below. Phase 7C implementation is present. PostgreSQL migrations
and 9 integration tests now execute successfully, including both ordered
outcomes for deletion against reservation, source capture, and publication.
Production identity/supervisor evidence, process-failure cleanup cases, and
independent deletion/privacy verification remain open; Phase 7C is not
accepted.

**Sources:** [PHASE7C_ARCHITECTURE_DECISIONS.md](./PHASE7C_ARCHITECTURE_DECISIONS.md)
and [PHASE7C_IMPLEMENTATION_PLAN.md](./PHASE7C_IMPLEMENTATION_PLAN.md).

## How to use this checklist

- **Approved ADR decision:** A fixed product choice. Confirm the plan preserves
  it; do not reopen it in this review.
- **Implementation specification:** Details that translate approved policy
  into code and evidence requirements. They are not a request to repeat
  recorded approvals; release remains separately gated.
- **Not implemented/verified:** Repository evidence does not establish that
  the capability exists. A plan or test requirement is not implementation
  evidence.
- **Release blocker:** Release or permanent deletion must remain blocked until
  the stated implementation and independent evidence exist.
- Roles below are suggested accountable roles, not named assignments. Assign
  named reviewers during the review.

## 1. Preserve all 13 approved ADR decisions

These are **Approved in ADR — preserve unchanged**. Their inclusion records the
fixed baseline; reviewers are not being asked to approve them again.

- **1 — Dedicated API and trust boundary** *(Approved in ADR; preserve unchanged):*
  Use a dedicated settings-only `/imputations` route and harden `/clean`; no
  persisted output may be based on browser-supplied rows.
- **2 — NFCP eligibility** *(Approved in ADR; preserve unchanged):* Reject
  ineligible NFCP-MI runs; never invoke marginal bootstrap or another silent
  numeric fallback.
- **3 — Identifier heuristics** *(Approved in ADR; preserve unchanged):*
  Suggestions require explicit user confirmation before a column is treated
  as an identifier.
- **4 — Missing values** *(Approved in ADR; preserve unchanged):* Preserve
  Phase 7B semantics; only explicitly configured sentinels add missing values.
- **5 — Types and categorical handling** *(Approved in ADR; preserve unchanged):*
  Reject the whole run for unsupported cases; categorical missing values use
  mode with deterministic tie-breaking.
- **6 — Reproducibility** *(Approved in ADR; preserve unchanged):* Seed `42`,
  exactly 20 draws, and a versioned configuration identity; neither seed nor
  draw count is client-adjustable.
- **7 — Persistence** *(Approved in ADR; preserve unchanged):* Keep a durable
  run record separate from the typed, immutable source snapshot; snapshots
  are not selectable results.
- **8 — No-op** *(Approved in ADR; preserve unchanged):* Return `no_changes`
  and create no output version when there is nothing to impute.
- **9 — Limits/timeouts** *(Approved in ADR; preserve unchanged):* Retain
  Phase 7B resource ceilings and current shared-client timeout defaults; no
  transparent imputation POST retry.
- **10 — Preview** *(Approved in ADR; preserve unchanged):* No preview by
  default; only an authenticated owner's explicit request may return a
  bounded preview.
- **11 — In-progress duplicates** *(Approved in ADR; preserve unchanged):*
  Return `202 Accepted` and provide authenticated status polling.
- **12 — Original-upload hash** *(Approved in ADR; preserve unchanged):*
  Retain the exact upload-byte hash for the dataset lifecycle and remove it
  with permanent dataset deletion.
- **13 — Canonical parsed-data hash** *(Approved in ADR; preserve unchanged):*
  Defer it in v1; do not compute or expose it.

### Separate implementation-authorization gate

- [x] Owner approvals alone were not implementation authorization.
- [x] A separate, explicit user authorization was subsequently supplied;
  implementation and tests proceeded only after that gate.
- [x] Implementation authorization is not release approval or independent
  deletion verification.

## 2. Priority contract reviews

### 2.1 Internal FastAPI-to-Spring result limit

**Status:** Technical Owner approved the request/result limits and transport
policy on 2026-11-16. Dedicated request/response bounds and transport handling
are implemented. Full 32 MiB request boundaries (`limit-1`, limit,
`limit+1`) pass in Spring's client tests and FastAPI's request guard tests;
the bounded response serializer passes the same exact byte boundaries, and
Spring rejects an over-limit streaming response without a declared length.
Release evidence still requires deployed-network-path verification and
independent review.

- [x] Approve the **32 MiB (`33,554,432` bytes)** cap over the
  complete successful UTF-8 JSON entity bytes, including the full result
  envelope, before HTTP content encoding and excluding headers.
- [x] Approve the identity-content-coding policy for this hop:
  Spring sends `Accept-Encoding: identity`; FastAPI and intermediaries do not
  compress; Spring rejects unexpected non-identity `Content-Encoding`.
- [x] Require FastAPI bounded serialization to stop before sending a partial
  response and Spring actual-byte streaming enforcement before full response
  materialization or JSON deserialization. `Content-Length` is only an early
  rejection hint, never the sole enforcement.
- [x] Confirm the distinct failure mapping: an oversized result is a sanitized
  internal `500` with stable code `IMPUTATION_RESULT_TOO_LARGE` and public
  `502` with that sanitized code, not request/input `413`.
- [x] Confirm internal result overflow is distinct from the separate internal
  ML request-body limit, profiling request guard, and public preview/response
  limits; request/input limit excess alone maps to `413`.
- [x] Confirm an over-limit result is terminal and non-retryable; it is
  detected before output staging, version allocation, or publication, creates
  no output file or result version, and same-key replay does not repeat ML.
- [x] Require bounded buffers to be discarded, the upstream response closed or
  aborted, and request-scoped temporary artifacts cleaned. Application
  cleanup/retry handling is implemented; cross-process writer quiescence
  remains a separate release blocker.
- [x] Confirm cleanup/reconciliation handling is implemented at the
  application level. This does not verify a production worker supervisor.
- [x] Approve the separate internal **request-body** limit of **32 MiB
  (`33,554,432` bytes)**, measured over the complete uncompressed UTF-8 JSON
  entity. Spring and FastAPI both enforce it; FastAPI rejects while reading,
  before parsing/processing; excess maps to sanitized `413` without run,
  publication, or retry. Existing stricter Phase 7B ceilings still apply.

**Evidence still required before acceptance:** Independently verify the
deployed network path, identity content coding, chunked and inaccurate length
behavior, no full deserialization before the streaming limit, sanitized
internal/public mappings including `IMPUTATION_RESULT_TOO_LARGE`, no output
publication or retry, and temporary-artifact cleanup/reconciliation. The
exact component boundary tests are recorded below; do not treat them as
production-network evidence.

**Suggested accountable roles:** Product Owner for acceptance of the proposed
budget and visible failure behavior; Spring/API and ML-service owners for the
contract; platform/network owner for content-coding behavior; QA for independent
boundary evidence.

### 2.2 Deletion, worker stop/reap, and verified cleanup

**Status:** Technical Owner approved the deletion, stop/reap, and post-sweep
contract on 2026-11-16. Application-level writer registration, dataset
coordination, retryable deletion-pending behavior, and final artifact sweeping
are implemented. Deletion now requires a positive receipt from
`DatasetArtifactWorkerSupervisor`; the default provider is unavailable and
fails closed before cleanup. No production supervisor provider or
authoritative cross-process/container stop/reap mechanism has been supplied.
PostgreSQL success tests inject a synthetic receipt and do not prove process
termination. The independent verifier remains unassigned. Permanent deletion
and release remain blocked until those external and independent evidence gates
pass.

- [x] Accept that permanent deletion and release remain blocked until the
  worker-stop/reap and post-stop cleanup mechanism is implemented and
  independently verified.
- [x] Record an authoritative **source-level** inventory of every current
  process/service execution able to create, write, rename, or publish dataset
  artifacts. Deployed-process inventory and receipts remain independent
  verification evidence.
- [x] Specify positive stop/reap of every writer (including open handles),
  followed by a complete artifact sweep and proof no writer can recreate or
  modify artifacts. The application receipt gate and fail-closed behavior are
  implemented; the production stop/reap provider and proof remain absent.
- [x] Confirm failure to stop or verify cleanup leaves the dataset
  deletion-pending and the deletion job incomplete/retryable; it must not
  report permanent deletion complete.
- [x] Record that the production stop/reap design in §5 is not a current
  repository capability. The unavailable-by-default supervisor gate is
  present; lease expiry or database fencing must never substitute for
  stop/reap evidence.
- [x] Approve cancellation preventing new reservation/publication, preserving
  deletion-pending state on failed stop/cleanup, and safe retry without
  bypassing ownership or deletion safeguards.
- [x] Record the approved cancellation, tombstone-retention, and retryable
  deletion-state contract. Deployment-specific process supervision and
  independent verification remain evidence/implementation work, not a
  request to repeat the approved contract.

**Evidence required before release:** Independently verified process/writer
inventory and stop/reap receipts; tests for delayed/stale writers, open handles,
lease expiry, attempted writes after cleanup, cleanup retry/failure, both
deletion/reservation/publication lock orders, and proof the deletion job cannot
complete before stop plus verified final sweep.

**Accountable owner:** Snehalatha Reddy Kunduru (Technical Owner). An
independent reviewer remains unassigned and must not be the design or
implementation owner.

### 2.3 NFCP identity, exact execution order, and runtime

**Status:** Product Owner and Technical Owner approved the dedicated run,
configuration identity, fixed seed schedule, type/eligibility, schema,
reservation, retry/recovery, and provenance contracts on 2026-11-16. The
dedicated path is implemented, and the current application image was rebuilt
and inspected. No production image identity was supplied; production
verification is therefore **NOT AVAILABLE**, not inferred from the local
image.

- [x] Approve the `nfcp_point_fill_v1` identity and its
  versioning policy. The ID must map only to server-owned fixed settings and
  must not change the approved NFCP-MI algorithm.
- [x] Record approval of the fixed configuration/run contract in plan
  §7.1.3. Capture the effective estimator/imputer settings and actual
  seed/scaling/bounds/aggregation/observed-value behavior from the disposable
  image; any mismatch with the approved contract is a blocker, not an assumed
  default or an implicit change.
- [x] Confirm seed `42` and exactly 20 draws, with draw seeds `42..61`, are
  server-fixed and not client-adjustable.
- [x] Record the approved feature-selection and ordering policy: validate
  typed input, exclude confirmed identifiers, constants, binary numeric,
  Boolean/categorical, and unsupported/date-like columns from the NFCP
  matrix, and preserve source-column and source-row order. Per-run ordered
  feature ordinals and source/parser identity remain provenance, not ID inputs.
- [x] Record the approved input/scaling behavior: convert the eligible matrix
  to NumPy `float64`, represent missing cells as `np.nan`, and compute each
  feature's mean and population standard deviation (`ddof=0`) over observed
  values. Use scale `1.0` if the computed scale is zero. Transform the
  per-column `min_value` and `max_value` bounds using the same centers/scales;
  unbounded values remain `-inf` and `+inf`.
- [x] Record the fixed `BayesianRidge` parameter contract:
  `max_iter=300`, `tol=0.001`, `alpha_1=1e-6`, `alpha_2=1e-6`,
  `lambda_1=1e-6`, `lambda_2=1e-6`, `alpha_init=None`,
  `lambda_init=None`, `compute_score=False`, `fit_intercept=True`,
  `copy_X=True`, and `verbose=False`.
- [x] Record the fixed `IterativeImputer` parameter contract:
  `estimator=BayesianRidge(...)`, `missing_values=np.nan`,
  `sample_posterior=True`, `max_iter=20`, `tol=0.001`,
  `n_nearest_features=None`, `initial_strategy="mean"`, `fill_value=None`,
  `imputation_order="random"`, `skip_complete=True`,
  `min_value=<scaled per-column minimum bounds>`,
  `max_value=<scaled per-column maximum bounds>`, `verbose=0`,
  each draw's explicit `random_state`,
  `add_indicator=False`, and `keep_empty_features=False`.
- [x] Record the approved output sequence: 20 draws with seeds `42..61`; stack
  completed draws in scaled representation and draw order; inverse-transform
  the stacked array; compute the point estimate by mean over the draw axis;
  compute the approved sample standard deviation (`ddof=1`) from the
  inverse-scaled stack as a diagnostic only, not pooled inference; restore
  observed numeric values; then apply `numpy.rint` only to originally missing
  values when `integer=true`; check bounds and integer requirements on those
  imputed values; finally reject non-finite originally missing numeric output.
- [x] Record the approved full pre-fit constraint validation: correct constraint
  object shape; each constraint references a known numeric column; supplied
  bounds are finite; `min_value <= max_value`; `integer` is Boolean; and all
  observed values satisfy the declared bounds/integer requirements. Preserve
  the post-aggregation order above. Pass all output-affecting values
  explicitly; the disposable image's constructor inspection does not establish
  that the approved dedicated path exists or runs.
- [x] Confirm the identity/provenance boundary: the immutable algorithm ID
  covers output-affecting fixed settings and policy versions, while selected
  source/hash/parser/build and actual runtime/library versions are recorded
  per run. Record actual per-run constraint values in effective settings and
  the idempotency fingerprint. Per-run constraint values and source details
  do not become caller overrides or silently alter the algorithm ID.
- [x] Approve that an output-affecting numerical-runtime change requires
  compatibility review and a new configuration ID when compatibility cannot
  be preserved. Keep source-specific and runtime-specific provenance distinct
  from algorithm/configuration identity.
- [x] Require an immutable base, complete hash-verified Python dependency
  lock, and disposable isolated runtime verification before implementation
  authorization. This evidence is captured below; it does not identify a
  deployed production image.
- [x] Require exact production image and target-platform inspection before
  production release. The production image identity was not supplied, so this
  remains **NOT AVAILABLE**, not a substitute for disposable evidence.

**Runtime evidence:** Reproducible disposable image/build identity, complete
resolved dependency/native-runtime inventory, exact Python patch version, and
current dedicated estimator/imputer parameter capture are documented below.
The source implementation and focused tests cover the approved dedicated
behavior; the disposable image is not production evidence. Production
verification is **NOT AVAILABLE** without a production image identity.
Configuration-ID/version approval is already recorded above.
**Evidence required before production release:** Repeat runtime verification
against the exact immutable deployed image and its target platform.
**Implementation test evidence:** The latest full ML-service suite passed 159
tests plus 15 subtests (113 warnings); the test suite exercises the dedicated
path. Production runtime compatibility remains unavailable until an immutable
deployed image is identified.

**Suggested accountable roles:** Product Owner for the configuration-ID
compatibility policy; ML/research owner for method-preserving configuration;
platform/release owner for production pinning and runtime verification.

### 2.4 Singleton method-label precedence

**Status:** Product Owner approved these singleton method labels on
2026-11-16. They are method/provenance labels only; implementation and
dedicated ML tests are present.

- [x] Numeric singleton with missing cells → `constant_fill`.
- [x] Categorical singleton → `categorical_mode`.
- [x] Boolean singleton → `boolean_mode`.
- [x] Confirm these are method/provenance labels only: when a column has one
  distinct observed value, each approved method fills with that same typed
  value.
- [x] Record the approved type-first labels for this v1 contract; they resolve
  the apparent overlap between categorical/Boolean mode reporting and generic
  constant-fill reporting without changing fill values or NFCP behavior.
- [x] Typed ML tests cover singleton handling and provenance assertions.

**Suggested accountable role:** Product Owner, with ML owner confirming that
the label choice does not change fill values or NFCP behavior.

### 2.5 Hash identity and lifecycle

**Status:** Original-upload hash retention, canonical-hash deferral, and exact
source/output hash roles are approved. Implement their byte-level meanings and
artifact lifecycle as specified; no hash may be inferred from parsed or
reserialized data.

- [x] Confirm `originalUploadedFileSha256` is SHA-256 of the exact original
  upload bytes, captured at upload and retained according to the dataset
  lifecycle. Delete it with permanent dataset deletion. Existing unverifiable
  historical hashes remain unknown/null; never reconstruct them from a current
  base or reserialized file.
- [x] Confirm `sourceArtifactSha256` is SHA-256 of the exact selected immutable
  base snapshot or saved-version artifact bytes for that run. Preserve it as
  source provenance with the run/snapshot lifecycle and remove its associated
  artifacts/records during dataset deletion.
- [x] Confirm `outputFileSha256` is SHA-256 of the exact generated output
  artifact bytes actually persisted. Keep it with the output/run provenance
  and remove its associated file/metadata during dataset deletion.
- [x] Keep all three names and byte meanings distinct. `canonicalDataSha256`
  remains deferred in v1: do not compute, persist, or expose it.

**Supporting references:** ADR §4.5 and §12 decisions 12–13; plan §§3.5,
4.2, 4.4–4.5, and risk 12.

**Suggested accountable roles:** Backend/data owner for capture, storage,
unknown historical values, and deletion; Product Owner to confirm the already
approved lifecycle remains unchanged.

### 2.6 Privacy and sanitized logging

**Status:** Security/Privacy Owner approved the sanitized logging and
telemetry contract on 2026-11-16. Captured-output verification remains pending.

- [x] Review and approve the allowed sanitized logging/telemetry contract.
  General logs, traces, analytics, and error responses must exclude cell
  values, original/imputed values, repair logs, column names, aggregate
  statistics, method resolution, preview data, raw settings, hashes,
  fingerprints, paths, credentials, and other sensitive run metadata.
- [x] Limit emitted events to approved sanitized codes and non-sensitive
  correlation data. Owner-authorized responses may contain only fields
  allowed by the reviewed response contract and bounds; that does not permit
  sensitive metadata in logs, traces, analytics, or error responses.
- [ ] Require captured-log, trace, analytics, and error-response evidence
  covering success, validation rejection, and ML failure after implementation
  authorization. Use unique synthetic markers and assert prohibited values
  and metadata are absent.

**Supporting references:** ADR §§4.7 and 11; plan §§3.3, 6, Stage 7C.1,
Stage 7C.2, and §7.1.5.

**Suggested accountable roles:** Security/privacy owner for the allowlist and
review; backend and ML owners for implementation evidence; QA for independent
captured-output checks.

## 3. Reconciled owner decisions and remaining evidence

The dispositions below were supplied by the Product Owner and Technical Owner
on 2026-11-16 and are recorded in detail in §5. They are approvals of the
contracts stated there, not a request for repeated approval. Implementation
authorization was supplied separately. Remaining work is acceptance evidence
and external/independent release evidence.

| Contract | Recorded disposition | Remaining evidence (not a re-approval request) |
|---|---|---|
| Categorical/mode tie behavior and singleton labels | Product Owner approved the specified product behavior and singleton labels; Technical Owner approved the type/mode policy. | Dedicated implementation and ML tests cover deterministic mode behavior and method labels. |
| Preview/public response bounds | Product Owner approved opt-in behavior and the specified row, column, preview-byte, and complete-response limits. | Enforce exact Spring serializer bytes and verify preview reduction/omission and `422 RESPONSE_ENVELOPE_TOO_LARGE`. |
| `nfcp_point_fill_v1`, seed, and numerical method | Product Owner and Technical Owner approved the run/configuration identity, compatibility policy, fixed seed/draw contract, and type/eligibility contract. | Current image inspection confirms estimator parameters; implementation fixes seeds 42..61, scaling, bounds, aggregation, and observed-value restoration. Dedicated ML tests passed; the disposable image is not production evidence. |
| Status polling, identifiers, and validation UX | Product Owner approved the specified polling/status, identifier-confirmation, and user-visible validation/error behaviors. | Dedicated DTOs, owner checks, schema parity, and settings-only frontend workflow are implemented; focused tests passed. |
| Run/source schema, reservation, idempotency, retries, and recovery | Technical Owner approved the stated run/schema/reservation/retry/recovery contracts. | PostgreSQL V1–V4 and V2→V4 migrations ran; focused PostgreSQL deletion/retry and cross-instance writer-gate tests pass. Reservation/source-capture/publication races, idempotency and exact-byte provenance still need PostgreSQL integration coverage. |
| Source version and three hashes | Product Owner and Technical Owner approved the selected source-version semantics and distinct original-upload, source-artifact, and output-file hash roles; canonical parsed-data hash remains deferred. | Implementation is present; PostgreSQL-backed lifecycle verification and external deletion evidence remain outstanding. |
| Timeouts and bounded internal transfer | Technical Owner approved the 32 MiB request and result caps, transport/error behavior, and existing timeout values. | Bounds and timeout behavior are implemented; exact-boundary, deployment, and PostgreSQL lifecycle evidence remain acceptance requirements. |
| Security/privacy telemetry | Security/privacy disposition approved, with Snehalatha Reddy Kunduru as owner. | Independently inspect real captured logs/traces/errors after implementation; do not use synthetic checks as production evidence. |
| Deletion and worker stop/reap | Technical Owner approved the deletion/stop/reap design contract; permanent deletion and release require independent verification. | JVM-local admission plus a PostgreSQL transaction-scoped advisory gate across Spring instances, deletion-pending retry, and final sweeping are implemented. This does not terminate/reap processes or establish the deployed writer inventory. Identify the production supervisor and obtain independent process/cleanup evidence; the reviewer remains unassigned. |
| File durability and reconciliation | Recovery and cleanup behavior is covered by the approved contract. | Verify staging, durability, and reconciliation mechanics; preserve deletion-pending on uncertainty or failure. |
| Frontend and QA approach | Product workflow and QA ownership were accepted. | Frontend implementation and focused tests passed. PostgreSQL concurrency integration and independent end-to-end deletion evidence remain open. |
| Existing dirty worktree | Preserve existing user work and review affected files before implementation. | No resets, staging, commits, pushes, or unrelated edits. |

No separate product-owner or technical-owner approval is being requested for
the decisions explicitly listed in §5. If runtime evidence contradicts an
approved numerical or lifecycle contract, stop and report that discrepancy
rather than changing the approved contract or treating defaults as approval.

### 3.1 Approved type precedence and eligibility

**Status:** The Product Owner and Technical Owner approved the type,
eligibility, categorical-only, whole-run-rejection, and no-fallback
requirements on 2026-11-16. The ordered implementation contract below is
recorded in plan §7.1.5; its test cases are verification requirements, not
outstanding owner approvals.

- Structural/type validation precedes classification. Reject mixed scalar
  families, nested values, duplicate/invalid labels, non-finite numbers, and
  all-missing columns. Preserve complete typed datetimes; reject missing
  datetime/date-like columns. Preserve complete confirmed identifiers and
  reject missing confirmed identifiers.
- Classify Boolean and supported categorical columns as mode; numeric
  singletons as `constant_fill` before binary detection; exact nonconstant
  numeric `{0,1}` as binary mode; remaining nonconstant nonbinary numeric
  columns with missing cells as NFCP-MI candidates.
- Build NFCP eligibility only after excluding confirmed identifiers,
  constants, binary numeric, Boolean/categorical, and unsupported/date-like
  columns. Require at least two eligible nonconstant, nonbinary numeric
  features total, including the target, each with an observed value, and
  enforce the existing 2,000,000-cell matrix ceiling. Complete numeric
  features may be predictors.
- Reject the whole run for unsupported input or an ineligible numeric target;
  never return partial mode/constant output or invoke marginal/alternate
  fallback. A fully valid categorical/Boolean/binary/constant-only run may
  complete without an NFCP target. `no_changes` is only for a valid source
  with no imputable cells.
- Preserve the approved public status distinction: unsupported/ineligible is
  `422`, input/resource excess including internal request body is `413`,
  internal result overflow is the distinct sanitized `502`, and an
  in-progress duplicate is `202`.
- Dedicated ML implementation tests cover type precedence, tie handling,
  categorical-only/no-op paths, whole-run rejection, resource limits, status
  mappings, and separation from marginal imputation. PostgreSQL integration
  evidence remains outstanding.

## 4. Review disposition and readiness record

- [x] Product Owner confirms the 13 ADR decisions remain fixed and unchanged.
- [x] Supplied Product Owner and Technical Owner dispositions are recorded in
  §5 with owner and date; do not request these approvals again.
- [x] Named Technical Owner and evidence ownership are recorded below.
- Due dates were not supplied; this is tracking information, not an approval
  blocker.
- [x] Security/privacy owner approves the sanitized logging contract.
- [ ] Captured logs, traces, analytics, and error responses are independently
  checked for the implemented flow.
- A local PostgreSQL integration test injects a synthetic marker into an ML
  failure response and verifies the marker is absent from the public error
  body and captured test output. This is limited application-test evidence;
  it does not satisfy the independent production log/trace/analytics review.
- [x] The configuration-ID/versioning policy is approved.
- [x] Disposable runtime build and exact-image evidence are recorded under the
  granted narrow authorization.
- Production verification: **NOT AVAILABLE** because no production image
  identity was supplied. This is not satisfied by the disposable image and
  remains a production release/deployment evidence gate.
- [x] The approved deletion contract and application-level safeguards are
  implemented, including a PostgreSQL-backed inter-instance writer gate;
  supervisor process stop/reap and independent verification remain mandatory
  before permanent deletion/release.
- [x] Separate explicit user implementation authorization was supplied.

**Readiness outcome:** Implementation authorization was supplied. The actual
PostgreSQL integration now passes, but Phase 7C is not accepted: broader
reservation/source-capture/publication and exact-byte/idempotency race tests
remain; the production image/supervisor are unidentified; and independent
deletion and privacy review remain outstanding. Do not treat implementation
authorization as release or permanent-deletion authorization.

**Implementation authorization:** ☒ Granted separately by the user.
**Release authorization:** ☐ Not granted / acceptance gates remain open.

## 5. Recorded owner dispositions and evidence status

The following approval/ownership statements were supplied by the user on
2026-11-16. They record review dispositions, not independent identity
verification. A separate user instruction subsequently authorized Phase 7C
implementation; no separate authorization timestamp is recorded here.

### Product-owner dispositions

**Product Owner:** Snehalatha Reddy Kunduru
**Date:** 2026-11-16

- The 13 frozen ADR decisions remain unchanged.
- Approve the specified singleton method labels, limits/preview behavior,
  configuration identity/versioning policy, polling/status behavior,
  identifier confirmation UX, and user-visible validation/error behavior.
- Approve the specified product-facing contract behaviors subject to the
  technical constraints and evidence gates in the implementation plan.
- These approvals alone did not authorize implementation; the separate
  explicit user authorization is recorded in §4.

The internal request-body limit is approved at 32 MiB as recorded below.
No separate rationale accompanied these Product Owner dispositions; this
record does not infer a rationale beyond the stated behaviors and unchanged
ADR decisions.

### Technical contract dispositions

**Technical Owner:** Snehalatha Reddy Kunduru
**Disposition date:** 2026-11-16

| Contract | Disposition and recorded rationale | Conditions/evidence still required |
|---|---|---|
| Internal request body | **APPROVE, 32 MiB.** Complete uncompressed UTF-8 JSON bytes; identity coding; Spring enforces before send; FastAPI enforces while reading before parse/process; sanitized `413`; no run, publish, or retry. Rationale: prevent unbounded memory and reject before expensive work. | Both enforcement points are implemented; retain exact-boundary and PostgreSQL lifecycle evidence for acceptance. |
| Internal result body | **APPROVE, 32 MiB.** Identity coding; bounded FastAPI serialization and Spring streaming before deserialization; `IMPUTATION_RESULT_TOO_LARGE`, public `502`, terminal non-retryable `FAILED`, no output/version, cleanup and reconciliation. Rationale: both sides need enforceable bounds; unbounded deserialization is unacceptable. | Implementation and focused tests are present; exact boundary/transport evidence and PostgreSQL lifecycle integration remain acceptance evidence. |
| Run/configuration/type and run schema | **APPROVE** the dedicated run model, server-owned `nfcp_point_fill_v1`, fixed seed/draw contract, provenance separation, server-side ownership/source validation, whole-run rejection/no fallback, approved type/eligibility rules, durable run/source schema, and valid `no_changes` without an output version. Rationale: reproducibility and auditability. | V1–V4 migrations and the focused PostgreSQL deletion suite pass. PostgreSQL reservation/source-capture/publication/idempotency/exact-byte race evidence and exact production-runtime evidence remain open. No repeat approval is requested. |
| Reservation/concurrency/publication | **APPROVE.** Use the dataset-row lock shared with deletion, recheck `ACTIVE`, prevent duplicate active keys, reserve before source capture, and prevent publication after deletion wins. Rationale: deterministic races among deletion, capture, and publication. | Implementation and focused backend tests are present; PostgreSQL-backed lock-order and migration evidence remains outstanding. |
| Retry/failure/recovery | **APPROVE.** Preserve idempotency; prohibit automatic retry for validation/size/terminal failures; avoid duplicate versions/re-execution of completed runs; clean temporary artifacts; reconcile without bypassing ownership/deletion. Rationale: recovery must remain safe and idempotent. | Bounded retry/recovery implementation and focused tests are present. PostgreSQL integration and production deployment evidence remain outstanding. |
| Source version/hash | **APPROVE.** Preserve the selected source-version identity and distinct exact-byte original-upload, immutable source-artifact, and persisted output-file hashes; do not reconstruct historical hashes; canonical parsed-data hash remains deferred. Rationale: separate lifecycle/provenance boundaries. | Implementation is present; exact persisted-byte and deletion lifecycle need PostgreSQL/production acceptance evidence. |
| Timeouts | **APPROVE existing values only.** Enforce bounded behavior at both services; no undocumented extensions; propose changes for review first. Rationale: consistency and traceability. | Existing values are retained; runtime/deployment alignment remains an operational acceptance check. |
| Security/privacy logging | **APPROVE.** Exclude data, names, statistics, method details, settings, previews, secrets, paths, hashes, fingerprints, and stack/dependency details from general telemetry/public errors; use sanitized codes. Rationale: protect data and derived metadata. | Independently inspect captured logs, traces, analytics, and errors for the implemented flow; production evidence remains outstanding. |
| Deletion/worker stop and cleanup | **APPROVE the design contract.** Prevent new reservations/publication; positively stop/reap writers and open handles; final sweep after stop; keep deletion pending/retryable on uncertainty. Rationale: never claim deletion while a writer can recreate data. | A PostgreSQL transaction-scoped advisory gate coordinates participating Spring writer leases across registry instances; retryable cleanup is tested. This is not process termination/reap evidence. Production supervisor evidence and independent review remain outstanding; reviewer is unassigned. |
| Runtime evidence | **APPROVE disposable verification; production verification NOT AVAILABLE.** No production deployment identity has been supplied; a local build is not production evidence. | Disposable image evidence is recorded. Production digest/target, exact deployed Python, dependencies/native libraries, attestation, and in-image settings cannot be asserted without the production image. |

These dispositions record the supplied owner approvals; no repeat approval
request is outstanding. Any implementation that would change an approved
contract requires review. The separate user authorization to implement Phase
7C is recorded in §4; these dispositions are not release approval.

### Technical-owner assignments and dispositions

**Project/Technical Owner:** Snehalatha Reddy Kunduru
**Date:** 2026-11-16

| Area | Named owner | Recorded disposition | Evidence still required |
|---|---|---|---|
| Spring/API | Snehalatha Reddy Kunduru | Request/result bounds and run/schema/state contracts approved | Backend full suite 90/90 passes; PostgreSQL suite 5/5 passes. Additional lifecycle race coverage remains. |
| ML service | Snehalatha Reddy Kunduru | Configuration, seed schedule, type/eligibility, and no-fallback contracts approved | Dedicated implementation/tests and current disposable-image inspection present |
| Backend/database/storage | Snehalatha Reddy Kunduru | Reservation/deletion principles and hash meanings approved | Application safeguards implemented; PostgreSQL concurrency and external stop/reap evidence remain |
| Platform/runtime | Snehalatha Reddy Kunduru | Disposable runtime-build evidence ownership accepted | Disposable image evidence captured; production image identity/evidence absent |
| Frontend | Snehalatha Reddy Kunduru | Product workflow dispositions accepted | API state/schema alignment implemented; focused tests/build passed |
| Security/privacy | Snehalatha Reddy Kunduru | Sanitized logging contract approved | Independent captured-output verification |
| QA | Snehalatha Reddy Kunduru | Test ownership accepted | Focused, concurrency, and end-to-end verification |
| Independent deletion verifier | **Unassigned** | Pending | Must be independent of the design and implementation owner |

Due dates for the assigned evidence owners were not supplied.

Application-level writer coordination and final sweeping are implemented.
Cross-process/container stop/reap and post-stop cleanup are **not independently
verified**. Permanent deletion and release stay blocked until an independent
reviewer verifies the complete deployed writer inventory, positive stop/reap,
post-stop artifact sweep, and no-recreation guarantee.

### Disposable runtime verification evidence

**Owner:** Snehalatha Reddy Kunduru
**Verification date:** 2026-11-16
**Status:** **DISPOSABLE IMAGE VERIFIED; NOT PRODUCTION EVIDENCE**

- **Builder:** Created a separate Colima profile `phase7c-runtime` (Linux
  ARM64, Docker Engine 29.5.2, 2 vCPU, 4 GiB RAM, 20 GiB disk). The default
  Docker profile/context was not activated or changed.
- **Build:** `docker --context colima-phase7c-runtime build --platform
  linux/arm64 --pull --tag phase7c-runtime:verify --file
  ml-service/Dockerfile ml-service` completed successfully. It pulled the
  pinned base index `sha256:07d4824036af339fa1b6ef769cc99d9c10a141769538b52b3b597c84f7a7b535`;
  the ARM64 child is
  `sha256:31afb5c02f25b87e006154aaa615a394ab6b955b0f9d48c02612e6c7357b3b52`
  (`3.11.18-slim-trixie`). All 49 resolved distributions installed with
  `--require-hashes --only-binary=:all:`; no source-build fallback occurred.
- **Lock reproducibility:** `uv 0.11.11` regenerated the universal Python
  3.11 lock from `requirements.txt`; the complete lock body matched
  byte-for-byte after excluding only the generated output-path comment.
  Resolver result: 49 packages. Lock SHA-256:
  `2899fb0f2c85aa070c46a982536f893d639ce5d6cd3634c11de2b1198696d7e3`.
  Normalized lock-body SHA-256:
  `595738c4ece4d3a5274eb51e2d8d9033f512bf6d4fecfa0569ed660ce1f21184`.
  In-image `pip check`: **No broken requirements found.**
- **Exact runtime:** Python `3.11.18`; Debian GNU/Linux `13.7 (trixie)`;
  Linux `arm64` / `aarch64`; glibc `2.41`; Colima guest kernel
  `6.8.0-117-generic`.
- **Locked package inventory:** The in-image inventory is captured in the
  session evidence file. Output-affecting packages include NumPy `1.26.4`,
  SciPy `1.15.3`, pandas `2.2.2`, scikit-learn `1.5.1`, joblib `1.6.0`,
  threadpoolctl `3.8.0`, and statsmodels `0.14.2`; the lock pins/hashes all
  49 distributions. The image additionally supplies pip `24.0`,
  setuptools `79.0.1`, and wheel `0.46.3`.
- **Native numerical linkage:** `threadpoolctl` reported scikit-learn
  `libgomp` with 2 threads; NumPy's wheel uses bundled OpenBLAS `0.3.23.dev`
  (64-bit integer BLAS, pthreads, ARMv8); SciPy's wheel uses bundled OpenBLAS
  `0.3.28` (BLAS and LAPACK, pthreads, Neoverse N1). These are distinct
  hashed-wheel libraries, not one shared system BLAS.
- **Effective parameters in this image:** `BayesianRidge`: `max_iter=300`,
  `tol=0.001`, `alpha_1=alpha_2=lambda_1=lambda_2=1e-6`,
  `alpha_init=lambda_init=None`, `compute_score=False`,
  `fit_intercept=True`, `copy_X=True`, `verbose=False`.
  `make_nfcp_imputer(seed=42, sample_posterior=True, skip_complete=True)`
  produced `missing_values=NaN`, `max_iter=20`, `tol=0.001`,
  `n_nearest_features=None`, `initial_strategy="mean"`, `fill_value=None`,
  `imputation_order="random"`, sample bounds `[-inf,-inf]` / `[inf,inf]`,
  `add_indicator=False`, and `keep_empty_features=False`. Actual per-feature
  bounds are supplied by the existing caller after scaling.
- **Pre-implementation behavior (historical):** The original readiness image
  predates the dedicated integration. At that time the existing
  `impute_m_datasets` helper generated
  20 seeds from `RandomState(42)` as
  `[1608637542, 1273642419, 1935803228, 787846414, 996406378, 1201263687,
  423734972, 415968276, 670094950, 1914837113, 669991378, 429389014,
  249467210, 1972458954, 1572714583, 1433267572, 434285667, 613608295,
  893664919, 648061058]`, not the approved dedicated-path seeds `42..61`.
  The existing helper computes observed-value means and population SD
  (`ddof=0`), uses scale `1.0` for degenerate scales, scales bounds using the
  same center/scale, inverse-scales each draw, restores observed values, and
  validates constraints. It returns individual completed datasets; it does
  not implement the approved point-estimate stack/mean aggregation. This is
  legacy/research behavior, not Phase 7C implementation. This historical
  observation does not describe the current dedicated path.
- **Image identity and smoke run (pre-implementation):** Local image ID:
  `sha256:15d1d0a346fa930c2a920ff60b9aba933d909a200679007935cd4659740a1613`
  (`linux/arm64`). Python imports/parameter inspection succeeded, and the
  container's default Uvicorn command returned the root health response
  `{"service":"ai-data-analyst-ml-service","status":"up"}`. This is a local
  image content ID, not a deployed registry digest.
- **Build/provenance evidence:** Build-log SHA-256:
  `44824fb3c6041b76ad0ecbbd4dee67344587758d308d66fd90483fae52504c10`.
  Runtime-inspection SHA-256:
  `fde227152d6bcba4bea29e8181078f960aa05b3e231e005681edabe859ab0193`.
  Both are retained in the session evidence directory. The available Docker
  CLI used the legacy builder; buildx/BuildKit provenance attestations were
  unavailable and none was produced. The image was not pushed.
- **Production verification:** **NOT AVAILABLE.** No production image
  identity, registry reference, deployed digest, or target platform was
  supplied. Do not describe the disposable ARM64 build as production evidence.
  Production identity/runtime inspection remains a deployment/release gate.

### Post-implementation disposable image evidence

- Rebuilt the current `ml-service` source in the separate `phase7c-runtime`
  Colima profile using the pinned Python base image and hash-verified lock.
  Build log SHA-256:
  `051b4e9ff56ff83567d9429801e64f5fc3c58bb8cd4a274468d3e414566595bf`.
- Current local image ID:
  `sha256:4c5d364f5cbab60767b351930e4eb62d68facf3d949c9282dd8b5e2204f9a081`
  (`linux/arm64`). The pinned base index remains
  `sha256:07d4824036af339fa1b6ef769cc99d9c10a141769538b52b3b597c84f7a7b535`.
- Runtime: CPython `3.11.18`; Debian GNU/Linux `13.7 (trixie)`; Linux
  `aarch64`; glibc `2.41`. `pip check` reported no broken requirements.
  Locked versions include NumPy `1.26.4`, SciPy `1.15.3`, pandas `2.2.2`,
  scikit-learn `1.5.1`, joblib `1.6.0`, threadpoolctl `3.8.0`, and
  statsmodels `0.14.2`.
- In-image `BayesianRidge` parameters match the approved fixed values:
  `max_iter=300`, `tol=0.001`, four `1e-6` priors, null initial values,
  `compute_score=False`, `fit_intercept=True`, `copy_X=True`,
  `verbose=False`. The dedicated factory returns `IterativeImputer` with
  `sample_posterior=True`, `max_iter=20`, `tol=0.001`,
  `imputation_order="random"`, `skip_complete=True`, mean initialization,
  `missing_values=np.nan`, no indicators, and supplied per-feature bounds.
  The factory was inspected with seed `42`; source defines fixed seeds `42..61`
  and the approved scaling, stack/inverse-scale/mean, and observed-value
  restoration order.
- Native linkage: NumPy OpenBLAS `0.3.23.dev` (64-bit integer BLAS,
  pthreads, ARMv8), SciPy OpenBLAS `0.3.28` (BLAS/LAPACK, pthreads,
  Neoverse N1), and scikit-learn `libgomp`; each reports two threads.
- Uvicorn smoke test returned
  `{"service":"ai-data-analyst-ml-service","status":"up"}`.
  Inspection evidence SHA-256:
  `5bcf204d91288e0711314497002e59a8e929840e4d8b1925c09d7f354c385093`.
  The lock SHA-256 remains
  `2899fb0f2c85aa070c46a982536f893d639ce5d6cd3634c11de2b1198696d7e3`.
  The legacy Docker builder was used; no BuildKit provenance attestation was
  produced. This disposable local image is not a deployed image/digest.

### Latest local acceptance execution — 2026-11-16

| Scope and command | Exact result | Captured evidence |
|---|---|---|
| `DELETION_TEST_JDBC_URL=jdbc:postgresql://127.0.0.1:55432/phase7c_test_final DELETION_TEST_DB_USERNAME=<disposable test role> DELETION_TEST_DB_PASSWORD=<disposable test password> mvn -Dspring.security.user.password=<test-only> -f backend/pom.xml clean test` | 99 passed; 0 failures, errors, or skips. Nine PostgreSQL integration tests ran. Fresh V1–V4 migrations and the V2→V4 upgrade path completed; deletion/reservation, deletion/source-capture, and deletion/publication tests exercised both orderings. Spring 32 MiB request/streaming-response and terminal oversized-result mapping tests passed. | `/Users/pawankumar/.copilot/session-state/9601f1f5-9a15-447b-a44e-69244253cdc7/files/phase7c-once-backend-postgres-final.log` |
| `cd ml-service && python3 -m pytest -q` | 161 passed, 15 subtests passed; 113 warnings. Includes exact FastAPI request and bounded serializer tests at 32 MiB minus one byte, the limit, and plus one byte. | `/Users/pawankumar/.copilot/session-state/9601f1f5-9a15-447b-a44e-69244253cdc7/files/phase7c-once-ml-tests-final.log` |
| `cd frontend && npm test && npm run build` | 24 passed; production build succeeded with the existing chunk-size warning. | `/Users/pawankumar/.copilot/session-state/9601f1f5-9a15-447b-a44e-69244253cdc7/files/phase7c-once-frontend-tests-build-final.log` |
| Browser workflow against disposable production-profile Spring + PostgreSQL 16.16 + real FastAPI + nginx frontend | Upload, profile, NFCP-MI run, provenance display, and restore succeeded. Run completed with 231 missing cells filled and 0 unresolved; all observed values were preserved semantically (209 numeric strings were normalized in decimal formatting only). Exact uploaded/source/output hashes matched their stored bytes. | `/Users/pawankumar/.copilot/session-state/9601f1f5-9a15-447b-a44e-69244253cdc7/files/phase7c-once-browser-e2e-report.json` |

The PostgreSQL test image was `pgvector/pgvector:pg16`,
`sha256:484e838076e04939d27d3e176e91c86eea96236126023be8d3059761122e579f`;
this disposable database image is not the production ML image. The test
class's second registry is a second Java object in the same test JVM, not an
independently launched process. The earlier zero-test run was caused by the
H2 fallback and JUnit assumption; the test now fails fast if neither
Testcontainers nor explicit PostgreSQL connection settings are available.

The nine PostgreSQL tests cover migrations, deletion cleanup/retry, a same-JVM
second-registry advisory-lock drain, supervisor fail-closed pending state,
synthetic-marker ML failure, and both ordered outcomes for deletion against
reservation, source capture, and publication. The supervisor-success test
injects a synthetic receipt; no process reap is proven. The disposable
full-stack browser/API workflow separately verified reservation, idempotent
replay, source binding, publication, exact-byte hashes, authenticated
polling, version restoration, and fail-closed deletion. Remaining deletion
evidence includes actual multi-process stop/reap, crashes, open handles,
lost acknowledgements, process-termination failures, and retry while writers
are failing. No independent production logs, traces, analytics, or telemetry
review has occurred.
Runtime evidence is disposable only. Its latest build log SHA-256 is
`051b4e9ff56ff83567d9429801e64f5fc3c58bb8cd4a274468d3e414566595bf`;
inspection SHA-256 is
`5bcf204d91288e0711314497002e59a8e929840e4d8b1925c09d7f354c385093`;
lock SHA-256 is
`2899fb0f2c85aa070c46a982536f893d639ce5d6cd3634c11de2b1198696d7e3`.
The frozen ADR SHA-256 remains
`9d530354682156e389d687ff2973bc42f5eb1cd069a31025ed7ff7731234d691`.
No production image identity or target platform was supplied.

### Current readiness disposition

The separate implementation authorization was supplied. The current backend,
frontend, ML, and targeted PostgreSQL tests pass as stated above. Phase 7C
remains unaccepted: production image/target and supervisor identity,
independent process stop/reap and cleanup sign-off, deployed-network limit
verification, complete writer-failure injection, and independent privacy
verification are outstanding. The deletion reviewer remains unassigned.
Permanent deletion, production release, and Phase 7D remain blocked.

### Source-level writer inventory and deletion design

**Reviewed:** 2026-11-16 by Snehalatha Reddy Kunduru. This is repository
source evidence, not deployed-process evidence or independent verification.
The inventory below describes the current implementation.

**Current processes and write paths:**

| Process/path | Artifact operation | Current coordination/evidence |
|---|---|---|
| Spring Boot backend, `UploadController.upload` | Stores uploaded bytes at a random UUID path before saving the dataset row. | Not registered in the dataset-ID writer gate because the dataset ID does not yet exist; failed DB save can leave an unassociated upload orphan. |
| Spring Boot backend, `VersioningService.saveVersion` | Writes a new dataset version. | Acquires the active dataset row lock and a writer lease backed by a PostgreSQL transaction-scoped advisory lock shared across backend instances. |
| Spring Boot backend, `VersioningService.restore` | Rewrites the mutable base artifact. | Acquires the active dataset row lock and the same PostgreSQL-backed writer lease. |
| Spring Boot backend, `ReportGenerationService.generate` | Stores returned PDF/XLSX at `reports/{datasetId}/{uuid}.*` and inserts a report row. | Holds the PostgreSQL-backed writer lease across the ML request and storage write. |
| Spring Boot backend, imputation source capture/publication | Writes source snapshots/manifests and attempt-specific output/staging files under `imputations/{datasetId}/...`. | Uses database fencing/row locks plus the PostgreSQL-backed writer lease; an integration test proves an exclusive drain waits for a lease acquired through a second registry instance. This is not process termination/reap evidence. |
| FastAPI ML service | Returns report/imputation response bytes/records to Spring; the scoped `ml-service/app` search found no dataset-file write, rename, publish, or temp-file API. | No current artifact-writer process or dataset-storage access was found. A computation that only returns a response cannot recreate a stored artifact. |
| Background/scheduled/process workers | No `@Async`, scheduled task, executor, subprocess/process builder, Python background task, or Uvicorn multi-worker launch was found in the scoped backend/ML sources. | Source search only; verify the deployed process/container inventory independently. |

`DatasetDeletionTransactionService.prepare` locks the dataset row, marks it
deletion-pending, creates/updates a deletion job, and enumerates known
artifacts. `DatasetDeletionService` then requires a valid positive receipt
from `DatasetArtifactWorkerSupervisor` before draining local leases or
sweeping. Its production bean is unavailable by default, so it marks the job
failed/retryable and returns sanitized 503 while leaving the dataset
deletion-pending. Only a supplied valid receipt permits the PostgreSQL
advisory writer gate, local drain, known-path deletion, dataset-scoped sweep,
and database completion. The PostgreSQL success tests use an injected
synthetic receipt; they prove ordering/fail-closed behavior, not supervisor
reap or open-handle evidence. No production provider exists, and the gate
cannot enumerate or terminate arbitrary processes or prove an unregistered
writer cannot recreate content.

**Remaining production stop/reap and independent-verification design:**

1. **Canonical artifact namespace and inventory.** Route every dataset-owned
   base, version, report, imputation source/output, and attempt-staging file
   through a server-derived `datasets/{datasetId}/...` namespace. Add a
   durable artifact manifest row before creating a path, recording dataset,
   operation, relative path, writer instance/boot ID, and state. No browser
   path is accepted. Keep upload-intent/staging artifacts attributable until
   the dataset row is committed or the failed upload is swept. During rollout,
   resolve legacy base/version/report references from existing tables and
   separately reconcile unreferenced legacy files; global `reports/{uuid}`
   paths cannot provide a per-dataset directory sweep by themselves.
2. **Writer admission and complete inventory.** Register every Spring
   application instance (stable instance ID, boot UUID, PID/container ID,
   host, storage namespace, heartbeat) in an authoritative control table.
   Wrap each artifact operation in a `DatasetArtifactWriter` gate that
   acquires the dataset row `FOR UPDATE`, verifies `ACTIVE` and the current
   deletion generation, records an active writer handle, uses
   try-with-resources, closes all handles, records completion, then releases
   the lock. Apply it to upload intent, version, restore, report, and all 7C
   source/output/staging writes. ML remains outside the artifact-writer
   inventory unless a future version gains storage access.
3. **Delete/quiesce/reap state machine.** In one transaction, lock the
   dataset row, change `ACTIVE` to deletion-pending, increment its deletion
   generation, create/retain the tombstone/job, cancel nonterminal runs,
   increment their fencing tokens, and deny all new writer admissions,
   reservations, captures, retries, and publications. Wait for in-flight
   row-locked writer transactions to finish. Then send a generation-specific
   QUIESCE to every registered Spring instance; each instance closes its
   gate, cancels or drains its registered operations, closes handles, joins
   their completion futures, and returns an auditable zero-writer
   receipt with instance/boot ID and generation. A missing/stale heartbeat,
   lease expiry, token change, empty directory, or cancellation flag alone is
   never a stop receipt. If an instance does not acknowledge, use the actual
   deployment supervisor to terminate its process/container and wait for
   confirmed process exit/reap. The repository has no production
   orchestrator identity; its stop adapter must fail closed until the
   platform owner identifies that supervisor. No database-only fallback.
4. **Open handles and positive stop proof.** All writes must be synchronous
   within a registered operation and use scoped/closed streams; do not retain
   descriptors after writer completion. Receipts include zero active handles
   and operations for the fenced generation. For a terminated instance,
   record the supervisor's process/container ID and confirmed exit time.
   Re-query the authoritative instance/handle inventory after all receipts;
   any unknown process, unclosed handle, or unresponsive instance keeps the
   job pending. Do not equate transaction locks or a timed-out HTTP request
   with stopping an ML computation; the ML service has no artifact write
   access, and any returned response is discarded if the deletion generation
   changed.
5. **Final sweep and retry.** Only after every writer receipt or confirmed
   process reap, sweep the entire canonical dataset namespace (including
   hidden/staging entries), plus all legacy paths from the manifest and
   dataset/version/report/run rows. Reject symlinks/path escape; delete
   files/directories and fsync the parent where supported. Re-enumerate the
   namespace and manifest from storage/DB and require empty/no references.
   Perform a second verification after writer admission remains closed. Any
   stop, deletion, fsync, listing, or verification error leaves dataset
   deletion-pending, preserves the tombstone and job as retryable, and returns
   failure; retry reuses the tombstone and repeats stop/reap plus full sweep.
   Only a verified empty namespace and zero writer inventory permit the final
   transaction to remove dataset/run/artifact metadata and mark deletion
   complete. Tombstone retention/removal is tied to successful sweep evidence,
   never lease expiry.
6. **Race controls.** Reservation, source capture/bind, restore, result
   publication, and deletion use the same dataset-row lock and recheck
   `ACTIVE` plus deletion generation. Reservation commits before source read;
   deletion winning first prevents reservation/capture/ML. A reservation
   winning first is cancelled/fenced by deletion. Publication winning first
   is included in the manifest/sweep; deletion winning first makes publication
   fail before the result becomes selectable. Staging is attempt-specific,
   but never considered cleanup proof until its writer is stopped and the
   final namespace sweep passes.

**Independent reviewer package/handoff (reviewer unassigned):** The reviewer
must be independent of design/implementation and receive this inventory,
approved contract, implementation diff, process-instance inventory format,
redacted quiesce/reap receipts, storage namespace manifest, and reproducible
test commands/results. They must independently reproduce: delayed write with
an open handle; delete versus reservation, source capture, restore, report,
and publication in both lock orders; timeout/unresponsive writer; explicit
process termination/reap; attempted stale write after reap; partial sweep
failure/retry; empty-namespace and zero-writer verification; and proof the
deletion job cannot report complete on any missing receipt or cleanup error.
Use synthetic markers only, capture before/after path listings and process
identities, check no sensitive values enter telemetry, and sign a dated
pass/fail record with exact image/build and test evidence. A failed or
inconclusive case keeps permanent deletion and release blocked. The package
and handoff instructions are prepared. Local tests cover only application
fail-closed behavior and synthetic-receipt orchestration; no production
reaper, independent pass, or production deletion safety is claimed.

## 6. Final closure-readiness verification — 2026-11-16

**Disposition: BLOCKED.** The evidence below was checked against the files in
the session evidence directory and repository configuration. No application
code, migrations, or tests were changed in this closure pass. The worktree
contains other user changes; they were preserved. `git diff --check` passes.
The frozen ADR remains byte-for-byte unchanged at SHA-256
`9d530354682156e389d687ff2973bc42f5eb1cd069a31025ed7ff7731234d691`.

| Evidence | File | SHA-256 | Verified scope and limitation |
|---|---|---|---|
| Backend/PostgreSQL suite | `/Users/pawankumar/.copilot/session-state/9601f1f5-9a15-447b-a44e-69244253cdc7/files/phase7c-once-backend-postgres-final.log` | `9af1ef27caf88280d65c888a588cdf262506f849961019b35c8184701c4f669f` | 99 passed; 0 failures/errors/skips; 9 PostgreSQL integration tests. |
| ML suite | `/Users/pawankumar/.copilot/session-state/9601f1f5-9a15-447b-a44e-69244253cdc7/files/phase7c-once-ml-tests-final.log` | `ef26720c1b8e9f28dd36ca8b938186aaba1ad87fb1212295b4cea2f36c28e482` | 161 passed, 15 subtests passed, 113 warnings. |
| Frontend tests/build | `/Users/pawankumar/.copilot/session-state/9601f1f5-9a15-447b-a44e-69244253cdc7/files/phase7c-once-frontend-tests-build-final.log` | `b4621f781b9f12f2ce0cf9c99fc9f5ad324d98e37de1aee2155a6ef6446c85d9` | 24 passed, 0 failures/skips; production build succeeded. |
| Disposable-stack browser flow | `/Users/pawankumar/.copilot/session-state/9601f1f5-9a15-447b-a44e-69244253cdc7/files/phase7c-once-browser-e2e-report.json` | `45fd138ea34d876e77ca3b110832a6251e5cd4ce9c98adc10827000974554771` | Upload, profile, imputation, provenance, idempotency, polling, restore, and deletion fail-closed behavior. Disposable local stack only. |
| Disposable runtime build | `/Users/pawankumar/.copilot/session-state/9601f1f5-9a15-447b-a44e-69244253cdc7/files/phase7c-runtime-final-build.log` | `051b4e9ff56ff83567d9429801e64f5fc3c58bb8cd4a274468d3e414566595bf` | Local Linux/ARM64 verification image; not a deployed image identity. |
| Runtime inspection | `/Users/pawankumar/.copilot/session-state/9601f1f5-9a15-447b-a44e-69244253cdc7/files/phase7c-runtime-final-inspection.txt` | `5bcf204d91288e0711314497002e59a8e929840e4d8b1925c09d7f354c385093` | Disposable Python/dependency/numerical runtime inspection only. |
| Spring runtime log | `/Users/pawankumar/.copilot/session-state/9601f1f5-9a15-447b-a44e-69244253cdc7/files/phase7c-once-backend-runtime-final.log` | `8a698bafa6886ac3ce19226fd53cc2187a837e8d633095e48a5eade578328233` | Captured disposable startup/request log; not a trace or production log corpus. |
| FastAPI runtime log | `/Users/pawankumar/.copilot/session-state/9601f1f5-9a15-447b-a44e-69244253cdc7/files/phase7c-once-ml-runtime-final.log` | `f684faf36baa0512fbebfbf06ff822245a346d6f82bef20f5fd9a0dc054f08fe` | Captured disposable Uvicorn/access log; not a trace or production log corpus. |
| Dependency lock | `ml-service/requirements.lock` | `2899fb0f2c85aa070c46a982536f893d639ce5d6cd3634c11de2b1198696d7e3` | Hash-locked disposable Python runtime dependencies. |

### Deletion verification boundary

The local suite verifies ordered PostgreSQL races for deletion versus
reservation, source capture, and publication; same-JVM registry/advisory-lock
drain; supervisor-unavailable, thrown-stop-error, and invalid-receipt
fail-closed paths; local drain timeout; failed sweep and retry. The PostgreSQL
success path injects a synthetic receipt. It does **not** test actual process
termination/reaping, a crashed worker, lost acknowledgement, open OS file
handles, post-reap artifact recreation, or a real supervisor timeout. Those
cases remain unverified, not passed.

Repository configuration contains local Dockerfiles and `docker-compose.yml`,
not a production deployment manifest. The ML Dockerfile pins a base-image
digest, but this is not the deployed service digest. No production service
digest/target OS-architecture, production supervisor identity/provider, or
authoritative deployed writer inventory was found. The Spring
`DatasetArtifactWorkerSupervisorConfiguration` supplies an unavailable
provider by default; it does not terminate or reap a process. Database
advisory locks and JVM-local writer leases coordinate participating writers
but are not process-termination evidence. Deletion remains pending and
fail-closed without a valid receipt.

### Privacy evidence boundary

Automated tests assert sanitized responses for covered validation, ML-failure,
and oversized-result paths; the disposable browser report records a bounded
marker/hash/path/credential scan of captured Spring and FastAPI logs. The
captured runtime logs above contain startup/access records. The package does
not include a complete set of captured traces or public error-response bodies
for success, validation failure, oversized request/response, and ML failure.
Therefore this is limited automated/local evidence, not complete privacy
verification or independent sign-off. The privacy reviewer must inspect the
captured production-equivalent logs, traces, and response bodies for all
required paths and sign a dated disposition.

### Owners, handoff actions, and completion gate

- **User / production platform owner:** Supply the immutable deployed image
  digests and target OS/architecture for the actual services, exact deployed
  Python/runtime identity, production supervisor/orchestrator identity and
  control evidence, storage mount/namespace details, and authoritative
  process/writer inventory. Provide an environment where the deployed 32 MiB
  network boundaries and stop/reap failure cases can be reproduced. These
  facts are absent from this repository and cannot be inferred from Colima.
- **User:** Assign independent deletion and privacy reviewers who are not the
  implementation/design owners. The reviewers remain unassigned; no
  independent sign-off is claimed.
- **Independent deletion reviewer:** Reproduce the §5 handoff matrix against
  the identified supervisor and storage, including crash, timeout, lost
  acknowledgement, open-handle, stale-writer recreation, retry, and final
  empty-namespace/zero-writer proof; provide dated pass/fail evidence.
- **Independent privacy reviewer:** Review real captured logs, traces, and
  public error bodies across success, validation failure, oversized request,
  oversized response, and ML failure; verify no prohibited content,
  credentials, paths, hashes, fingerprints, or raw settings; provide dated
  pass/fail evidence.
- **Technical Owner:** Preserve the approved contract and provide the
  implementation/source-level inventory and local test commands; this role
  cannot substitute for either independent reviewer.

Phase 7C can change to **COMPLETE** only after production identities/runtime
are verified, a real supervisor integration positively inventories/fences
and stops/reaps all writers and handles before a final verified sweep, the
missing process-failure and post-reap tests pass, deployed-network limit and
privacy evidence pass, both independent reviewers sign off, and the Product
Owner accepts the evidence. Until then, permanent deletion/release remain
blocked and Phase 7D must not start.
