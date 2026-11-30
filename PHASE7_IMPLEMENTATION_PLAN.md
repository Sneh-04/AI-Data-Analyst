# Phase 7 Implementation Plan

**Status:** Phase 7A audit complete, Phase 7B accepted, and Phase 7C application implementation is present under separate user authorization. Phase 7C migrations and ordered lifecycle tests run against PostgreSQL; process-failure cleanup coverage, production image/supervisor identity, and independent deletion/privacy verification keep 7C blocked. Phase 7D has not started.
**Sequence:** 7B → 7C → 7D → 7E → 7F → 7G. Each phase should preserve the platform's general-purpose data-analysis role and keep raw records out of logs.

## Current consolidated status matrix

This matrix reflects the repository and verification documents inspected on
2026-11-16. It supersedes earlier forward-looking status statements below
where implementation has since been completed. “Existing” identifies
verified behavior, not a claim that every deployment has it enabled or that
Phase 7C release acceptance is complete.

| Workstream | Requirement | Existing and verified | Incomplete | Missing / disposition |
|---|---|---|---|---|
| 7A — Architecture & integration audit | Audit frontend, Spring, FastAPI, persistence, security, and research/application boundaries. | Read-only audit and supporting integration map, risk register, and plan exist in `PHASE7_ARCHITECTURE_AUDIT.md`, `PHASE7_RESEARCH_INTEGRATION_MAP.md`, and `PHASE7_RISK_REGISTER.md`. | The original audit predates the accepted 7B implementation; current-state differences are captured here and in the 7B reports. | Audit deliverables are complete; no application changes are part of 7A. |
| 7B — Dataset profiling & missingness | Dataset shape, columns/types, descriptive statistics, missing counts/rates/patterns, duplicates, and constant columns. | Implemented through owner-scoped Spring profile/missingness endpoints, internal FastAPI profiling, selected-version source hashes, and the Overview UI. Limits and sentinel semantics are documented in `PHASE7B_API_CONTRACT.md`. | Production deployment readiness is not established; the final acceptance report records remaining operational limitations. | Accepted for scoped 7B criteria in `PHASE7B_FINAL_ACCEPTANCE_AUDIT.md`; automated and isolated live-flow evidence is recorded in `PHASE7B_FINAL_TEST_MATRIX.md` and `PHASE7B_TEST_REPORT.md`. Do not repeat completed experiments or duplicate profiling. |
| 7C — Imputation engine integration | Numeric NFCP-MI point fill, categorical/Boolean policy, strict eligibility, deterministic method/provenance, and observed-value preservation. | Dedicated settings-only API and `nfcp_point_fill_v1` path implement the approved seed schedule, scaling, bounds, aggregation, validation, and observed-value restoration; focused ML tests passed. Current disposable ARM64 image was rebuilt and inspected. | Production image/runtime evidence is **NOT AVAILABLE** because no deployment identity was supplied. | Production compatibility evidence remains a release gate; do not treat the disposable image as production verification. |
| 7C — Source, persistence, and run lifecycle | Owner-authorized immutable source binding, idempotency, polling, durable provenance, output version publication, and hash lifecycle. | Imputation-run/source-snapshot schema, reservation, retry/recovery, publication, and hash/provenance lifecycle are implemented. Fresh PostgreSQL V1–V4 and V2→V4 migrations passed; all 9 PostgreSQL integration tests pass, including both ordered outcomes for deletion against reservation/source capture/publication. | Process-crash/reap, lost-acknowledgment, open-handle, and failed-writer cleanup cases are not verified; the PG success stub supplies a synthetic supervisor receipt. | Release requires deployed stop/reap evidence, production identity, and independent deletion review. |
| 7C — Frontend/backend integration | Settings-only request, authorized status polling, reviewable outcome, and compatible cleaning cutover. | Dedicated API/UI and authenticated polling are implemented; 24 frontend tests and the production build pass. A browser workflow against disposable Spring + PostgreSQL + actual FastAPI + nginx completed upload, profile, NFCP-MI, provenance, idempotent replay, polling, and restore. | Browser E2E is disposable, not production evidence; full-stack 32 MiB network-boundary testing and independent privacy review remain absent. | Do not start 7D before 7C acceptance and its release gates. |
| 7C — Safety and release gates | Bounded internal ML request/result transfer, privacy-safe telemetry, deletion quiescence, and independently verified cleanup. | Spring/FastAPI request and result components pass exact 32 MiB minus-one/limit/plus-one tests. Spring rejects oversized streamed responses; oversized ML results map to sanitized terminal failure with no publication/retry. Dataset deletion has an unavailable-by-default supervisor receipt gate and fails closed; 9 PostgreSQL integration tests pass. | No production supervisor provider or authoritative deployed writer inventory exists. Same-JVM/synthetic-receipt tests do not prove process termination/reap; independent deletion and privacy reviewers are outstanding. | Permanent deletion and release remain blocked until production writer inventory, positive process stop/reap, post-stop cleanup, and independent deletion/privacy sign-offs pass. |

**Phase 7C gate:** The 13 frozen ADR choices and supplied Product Owner and
Technical Owner approvals remain unchanged; explicit user implementation
authorization was supplied separately. Latest test results: backend
`mvn clean test` 99 passed (including 9 PostgreSQL integration tests);
frontend `npm test` 24 passed and `npm run build` succeeded; ML
`python3 -m pytest -q` 161 passed plus 15 subtests (113 warnings). Exact
commands and evidence paths are in `PHASE7C_IMPLEMENTATION_PLAN.md` and
`PHASE7C_PRODUCT_OWNER_REVIEW_CHECKLIST.md`. Disposable runtime verification
passed, but no production image digest/target was supplied; production
verification is **NOT AVAILABLE**. Process-failure/lost-acknowledgment
deletion cases, production supervisor-based stop/reap, and independent
deletion/privacy review remain open. Phase 7C is not accepted, and Phase 7D
remains blocked until those dependencies and release gates are satisfied.

## Shared design constraints

- New dataset operations accept a dataset id and validated settings, not browser-supplied row records. Spring must verify ownership and load the authorized source snapshot.
- Keep CSV as the supported upload format through this sequence unless Excel is approved as separate scope. Enforce existing file limits and add bounded row/column/cell/processing limits for downstream JSON work.
- Distinguish point-filled cleaning from pooled numeric inference in API names, UI, reports, and metadata.
- Keep all API calls routed through Spring and FastAPI's existing internal-key middleware. Do not expose the internal key or direct ML-service URLs to the browser.
- Record reproducibility settings and hashes, not raw dataset values. Sanitize logging and error payloads.
- Reuse the existing filesystem, JSONB metadata and report infrastructure where sufficient; avoid unnecessary new dependencies.

## Phase 7B — Dataset profiling and missingness analysis

### Likely files

- Modify: `backend/src/main/java/com/aidataanalyst/controller/DatasetController.java`, `service/MlServiceClient.java`, existing dataset access/storage services; add typed DTOs under `backend/src/main/java/com/aidataanalyst/dto/` if contracts are introduced.
- Modify: `ml-service/app/main.py`, `app/routers/` (new profiling route or a focused existing route), `app/models/schemas.py`, and reuse `app/services/stats_service.py` / `health_service.py` where semantics match.
- Tests: `backend/src/test/java/com/aidataanalyst/controller/DatasetControllerTest.java`, relevant ML client tests; add focused Python router/service tests under `ml-service/tests/`.
- Frontend API integration can be wired during 7E; keep the API contract stable now.

### APIs required

- Recommended Spring operations: `POST /api/datasets/{id}/profile` and `POST /api/datasets/{id}/missingness`, with no records in the request body (optional profile settings only).
- Recommended internal ML operations: `/api/ml/profiling/profile` and `/api/ml/profiling/missingness`, taking validated record payloads populated only by Spring.
- Return schema-versioned profile columns (name, resolved type, count, missing count/rate, distinct summary, relevant descriptive stats) and a missingness summary (null/blank and explicitly handled sentinels kept distinct, per-column rates, pattern summaries, warnings).
- Do not label a result MCAR/MAR/MNAR. Treat any signal as descriptive with limitations.

### Database changes

- None recommended for the initial 7B implementation. Profiles can be computed on demand from the selected source.
- Add caching/persistence only after defining source version/hash invalidation and retention.

### Dependencies

- Existing Spring REST client, FastAPI, Pydantic, pandas/numpy, and frontend Recharts are sufficient.
- No dependency addition expected.

### Testing strategy

- Unit tests for type inference, empty/all-null columns, mixed/inconsistent types, duplicate headers, null versus configured sentinel policy, all-missing patterns, and row/column/cell limits.
- Spring tests prove owner checks run before file reads or ML calls; no client-supplied records are forwarded.
- FastAPI contract tests cover valid and invalid payloads and ensure no raw cell values appear in validation errors.
- Validate a representative CSV through upload → profile → missingness using existing integration test patterns.

### Acceptance criteria

- Authenticated user can profile only their own active dataset.
- The same stored source produces stable, documented column/missingness summaries.
- Missingness semantics (blank/null and any sentinel policy) are explicit and separately visible.
- Oversized/malformed input fails with a bounded actionable error; errors/logs contain no raw row values.
- Existing Overview statistics/health workflows remain unchanged until the frontend migration in 7E.

### Risks and unresolved decisions

- Agree on canonical type inference and missingness denominator before implementing a combined profile.
- Decide whether sentinel handling is opt-in/configured or restricted to explicit null/blank values for v1.
- Bound total cells and compute cost; current 20 MB upload cap alone does not bound JSON expansion or profiling work.
- Profiles based on a mutable base file need source hash/version metadata even if not persisted.

## Phase 7C — Approved imputation integration

The canonical 7C scope, APIs, schemas, UI behavior, test requirements, runtime
evidence, worker-stop design, and release gates are maintained in
`PHASE7C_IMPLEMENTATION_PLAN.md` and
`PHASE7C_PRODUCT_OWNER_REVIEW_CHECKLIST.md`. Those documents reflect the
supplied 2026-11-16 Product Owner and Technical Owner dispositions; no repeat
approval is requested. The frozen
`PHASE7C_ARCHITECTURE_DECISIONS.md` remains unchanged.

The disposable ARM64 runtime build and hashed lock were verified. This is not
production evidence: no production image identity or target was supplied.
PostgreSQL writer leases coordinate participating Spring instances, but do
not implement supervisor process termination/reap or verify all deployed
writers. The deployment supervisor is unidentified and the independent
reviewer is unassigned. Permanent deletion and release remain blocked. The
dedicated settings-only path is the Phase 7C contract; do not substitute
legacy `/clean` caller-supplied rows.

The final closure-readiness pass rechecked saved evidence hashes and test
totals; the exact file paths, hashes, deletion test boundary, privacy evidence
limitations, and owner/reviewer actions are in
`PHASE7C_PRODUCT_OWNER_REVIEW_CHECKLIST.md` §6. The 99 backend tests (9
PostgreSQL), 161 ML tests plus 15 subtests, 24 frontend tests/build, and
disposable browser workflow are local evidence only. No production service
digest/target or supervisor is present in repository configuration. Actual
process failure/reap and post-reap recreation tests, deployed-network limit
verification, and independent deletion/privacy sign-offs are still required.
Phase 7D remains blocked until these gates and Product Owner acceptance pass.

## Phase 7C-to-7D handoff

The current Phase 7C implementation plan includes its dedicated settings-only
API, persistence and provenance, React workflow, focused tests, and integrated
acceptance. Phase 7D must consume those accepted outputs rather than recreate
imputation, run storage, or the 7C UI.

Phase 7D is ready to start only after Phase 7C acceptance exposes a stable
source/output version pair, immutable source identity, run/configuration
provenance, per-column method/status metadata, and deletion-managed artifacts.
The comparison/report contract must use those exact identities and never infer
the source from the current mutable base file. Its acceptance criteria are the
7D criteria below; prerequisites not yet verified remain Phase 7C blockers.

Phase 7E should add only the comparison/report experience built on 7D's
accepted API and the 7C workflow. It must not duplicate the settings-only
imputation UI or 7C's focused contract/E2E tests. Phase 7F exercises the
integrated 7B–7E flow without repeating phase-specific test suites. Phase 7G
retains the independent deletion, exact-runtime, security/privacy, migration,
and release gates.

## Phase 7D — Quality reports and comparisons

### Likely files

- Modify: `backend/.../controller/DatasetController.java`, `service/VersioningService.java`, `service/ReportGenerationService.java`, and possibly report/version entities.
- Modify: `ml-service/app/routers/reports.py`, `app/services/report_service.py`, and report schemas.
- Tests: backend `ReportGenerationServiceTest`, `DatasetControllerTest`, `DatasetDeletionServiceTest`; ML report tests; add comparison tests.

### APIs required

- Add an owned-dataset before/after comparison endpoint keyed by source/output version (or stable hash) returning changes in rows/cells, missingness, profile summaries and available quality facets.
- Extend the existing report generation request with explicit report scope/version ids. Return a downloadable PDF/XLSX via existing report API or add a separately versioned JSON result if needed.
- Report should include source/output identities, method and resolved configuration, run timestamp/build identifier, diagnostics scope, warnings, and limitations.
- Do not describe distribution similarity as truth or infer missingness mechanism.

### Database changes

- Reuse `dataset_versions.operation_params` / `diff_summary` and existing `reports` storage/repository initially.
- Add columns/table only if reports must be queryable by run id, report reproducibility needs a richer stable schema, or output versions cannot identify source and run unambiguously.
- Ensure new report files are included in dataset deletion cleanup.

### Dependencies

- Existing PDF/XLSX libraries are already in the ML requirements (`reportlab`, `openpyxl`). No dependency expected.

### Testing strategy

- Deterministic before/after comparisons, unchanged data, row-count changes, no-missing input, missing output and incompatible schema.
- Validate report fields and caveats, escaped/untrusted column names, and that no full record/cell values leak into diagnostics or logs.
- Verify stored report downloads and deletion retry remove the artifact and associated metadata.

### Acceptance criteria

- Comparison is against the exact saved source/output pair, never whichever file happens to be current.
- Reports are reproducible from recorded metadata, bounded, and distinguish quality indicators from proof of correctness.
- Existing PDF/XLSX report generation remains compatible.
- Deletion removes generated report artifacts and run-related version metadata according to the agreed retention policy.

### Risks and unresolved decisions

- Define which metrics are product quality signals vs method diagnostics and their interpretation.
- Decide whether a downloadable PDF/XLSX alone suffices or structured comparison JSON also needs persistence.
- Version restore and source changes can make comparisons misleading if they rely on current base file.

## Phase 7E — Frontend integration and visualizations

### Likely files

- Modify: `frontend/src/api/client.js`, `api/DatasetContext.jsx`, `pages/Overview.jsx`, `pages/Cleaning.jsx`, `pages/Reports.jsx`, and possibly `pages/Dashboard.jsx` and `App.jsx`.
- Reuse: `components/PageHeading.jsx`, `EmptyState.jsx`, `MyDatasets.jsx`, `utils/dataProfile.js`; existing Recharts charts and table patterns.
- Add a focused reusable missingness/comparison component only if it avoids duplication. No new route is required if Overview and Cleaning can present the flow clearly.
- Tests: `frontend/tests/dataProfile.test.js`, API/client tests if present, and targeted UI utility tests.

### APIs required

- Consume the 7B profile/missingness endpoints and 7C imputation-run endpoint, plus the 7D comparison/report endpoint.
- Preserve selected dataset/version identifiers; requests should contain settings and ids, not `records`.

### Database changes

- None; frontend only consumes backend persistence and report artifacts.

### Dependencies

- Existing React, Axios, router, Recharts; no new dependency expected.

### Testing strategy

- Component/utility tests for zero-missing, all-missing, category-heavy, long-column-name and warning states.
- Verify loading, validation failure, retry, cancellation/unmount, no selected dataset, saved preview, explicit activation, and report-download states.
- Browser smoke flow across upload/select → profile → missingness → impute → compare → report.
- Verify no records are serialized into profile/imputation request bodies.

### Acceptance criteria

- The UI labels point-fill and pooled inference correctly, shows selected source/output version, and exposes unresolved cells and warnings.
- Users can review results before activation and can compare the saved source and output.
- No chart silently truncates or changes data without an explicit note; accessibility/status patterns match existing UI.
- Preview mode remains clearly separate from real persisted behavior.

### Risks and unresolved decisions

- Agree where the workflow lives (Overview/Cleaning/Reports versus a new route) before adding navigation.
- Avoid duplicating current client-side profile computation while transitioning to canonical server profile results.
- Large dataset response sizes may require pagination or summary-first UI, but this should follow measured needs.

## Phase 7F — End-to-end testing

### Likely files

- Add/modify focused tests in `backend/src/test/java/`, `ml-service/tests/`, `frontend/tests/`, and possibly `scripts/smoke_test.sh` or existing integration harnesses.
- Modify application code only for defects discovered by the new workflow tests.

### APIs and database changes

- No new product API or schema planned; exercise contracts and migrations introduced in 7B–7D.

### Dependencies

- Existing test frameworks and local Docker Compose services. Add test tooling only if a real gap is confirmed.

### Testing strategy

- Full owner-isolation flow with two users/datasets; request tampering; source version changed/restored between runs.
- CSV edge cases, max upload/analysis limits, nulls/sentinels/categories, failed ML request, timeout, storage write failure, duplicate request and deletion retry.
- UI smoke/E2E from upload through downloadable comparison report.
- Verify no direct frontend-to-ML request, raw-data logging, or secret in client bundle/output.

### Acceptance criteria

- Correct behavior is covered at unit, contract, integration and UI levels for core success and failure cases.
- Authentication/authorization and source version are enforced in every stage.
- No regression in existing CSV upload, cleaning, version restore, inference, PDF/XLSX export or dataset deletion.

### Risks and unresolved decisions

- No E2E framework is evident from the inspected frontend package scripts; first use existing node tests and available smoke tooling, then decide if browser automation is warranted.
- Avoid running or modifying Phase 5/6 experiments as part of application testing.

## Phase 7G — Final validation and release readiness

### Likely files

- Expected code touchpoints: all 7B–7E implementation files, Flyway migrations only if needed, relevant tests and deployment configuration.
- Update user-facing/API docs that describe supported formats, method behavior, retention and limitations; do not rewrite research claims.

### APIs and database changes

- No new APIs beyond accepted 7B–7D contracts. Apply/verify any reviewed migration in a production-like PostgreSQL environment.

### Dependencies

- Existing build/test/deploy toolchain. Pin any justified dependency change and review license, supply-chain and deployment implications.

### Testing strategy

- Run targeted frontend tests/build, backend tests, ML tests, migrations against clean and upgraded database snapshots, container build, and documented smoke workflow.
- Security/privacy review of auth, ownership, internal API key, request limits, filesystem/report cleanup, log/error redaction and backup behavior.
- Validate restore/rollback and operational observability without putting user row values in metrics/logs.

### Acceptance criteria

- All phase gates pass; API contracts and migrations are documented; operational limits/timeouts/cleanup are configured.
- Release notes accurately describe supported numeric and categorical policies, point-fill/inference distinction and diagnostic caveats.
- No Phase 5/6 results or research artifacts were changed or rerun.
- Product and operations owners have signed off on unresolved policy/retention decisions.

### Risks and unresolved decisions

- Production storage/backup topology and deletion SLA are not specified by the repository alone.
- Production configuration uses Flyway and `ddl-auto: validate`, while development `application.yml` uses `ddl-auto: update`; verify migration parity in deployment.
- Agree operational resource budgets for large files and repeated imputation before launch.

## Recommended implementation order

1. **7B**: define profile/missingness semantics and server-owned API contracts.
2. **7C**: integrate an authorized-source imputation run and immutable output version; preserve existing inference semantics.
3. **7D**: compare exact source/output snapshots and generate quality report with metadata.
4. **7E**: wire the end-to-end review/activation/report UX.
5. **7F**: exercise success, failure, isolation, deletion and compatibility end-to-end.
6. **7G**: final production migration, security/privacy, resource and release validation.

7B can begin without waiting for architectural replacement or research experiments. Its blocking decisions are limited to data/profile semantics, sentinel policy, source identity and request limits.
