# Render reviewer-demo readiness audit

**Status: BLOCKED — do not create a Render Blueprint or service yet.**

This audit prepares a temporary, Free-plan reviewer demo only. No Render
resources were created, no deployment was attempted, and no credentials were
generated. The worktree already contained extensive unrelated, uncommitted
changes; those changes were preserved.

## Required database check

Spring Boot **cannot safely start the existing production application without
PostgreSQL**:

- The `prod` profile requires `SPRING_DATASOURCE_URL`,
  `SPRING_DATASOURCE_USERNAME`, and `SPRING_DATASOURCE_PASSWORD`.
- Production Flyway runs migrations that create/use PostgreSQL `jsonb`,
  `timestamptz`, regular-expression constraints, and the `vector` extension.
  Hibernate is configured with `ddl-auto: validate`; it does not create a
  substitute schema.
- `/health` performs `SELECT 1` against that datasource.
- Registration, authentication, workspace creation, dataset metadata,
  ownership checks, version history, and Phase 7C imputation run records use
  JPA repositories and database transactions. A filesystem-only upload cannot
  replace these functions.
- Phase 7C's approved behavior depends on PostgreSQL transaction/advisory
  locks and durable run/source-snapshot records. H2 or an in-memory store
  would change those guarantees. H2 is test-scoped only; there is no
  application demo profile or migration path for the PostgreSQL-specific
  schema.

Consequently, a backend service without PostgreSQL is not a viable fallback.
Disabling chat does not disable Flyway or dataset/auth persistence. Do not
replace those dependencies with mocked authentication, success-shaped
responses, or weakened ownership/deletion checks. The current deletion
supervisor is also deliberately fail-closed when no production worker
supervisor is registered; Phase 7C marks release/permanent deletion as blocked
pending independent evidence.

**No safe, minimal database-free backend alternative is available without
changing Phase 7C's approved architecture or safeguards.** The current
`render.yaml` remains preparation-only and has a warning comment. It still
defines three Free web services but its backend configuration expects a
PostgreSQL database; the Blueprint must not be instantiated under this scope.

## Sample data, authentication, and actual processing

- The existing sample-data adapter is restricted to an explicitly enabled
  development build. The Render frontend image now sets
  `VITE_UI_PREVIEW=false`, and the existing production guard also prevents
  preview mode from enabling in a production build.
- The Render frontend build enables a reviewer-demo notice explaining that
  uploaded files and generated results may disappear after service restarts or
  redeployments.
- The normal React upload path calls the authenticated Spring API. Spring
  validates and parses CSV/XLS/XLSX, checks the authenticated user, stores the
  file, and persists dataset metadata. Analysis uses the configured FastAPI
  service through the backend's internal-key-authenticated client. These real
  paths require the blocked database-backed Spring service; they cannot be
  demonstrated by deploying only the frontend and ML service.
- No seeded backend dataset loader or automatic sample-data runner was found.
  The local preview dataset remains in development-only UI code and is not
  enabled by the Render production build.

## Service configuration prepared

`render.yaml` defines:

| Service | Runtime | Plan | Health route | Current status |
|---|---|---|---|---|
| React frontend | Docker | Free | `/health` | Build prepared; not deployed |
| Spring Boot backend | Docker | Free | `/health` | **Blocked: PostgreSQL/pgvector required** |
| FastAPI ML service | Docker | Free | `/` | Build prepared; not deployed |

If a separately authorized backend data-store solution later becomes
available, the existing service variables and paths are:

- Frontend: `BACKEND_URL` set to the backend's public HTTPS URL.
- Backend: `SPRING_PROFILES_ACTIVE=prod`, database URL/user/password,
  `ML_SERVICE_BASE_URL` set to the ML service's public HTTPS URL, `JWT_SECRET`,
  `INTERNAL_API_KEY`, `STORAGE_LOCAL_PATH=/tmp/ai-data-analyst/uploads`, and
  `CHAT_ENABLED=false`.
- ML: `INTERNAL_API_KEY`, identical to the backend's value.
- Keep all three services on the Free plan. No Postgres, pgvector, R2,
  persistent disk, paid service, or paid-service credential is part of this
  preparation.
- Do not generate or enter secrets until service creation is explicitly
  authorized. Use independently generated values for `JWT_SECRET` and
  `INTERNAL_API_KEY`; the latter must be shared only between backend and ML.

## Limits if the database blocker is separately resolved

- Backend dataset files and generated results are configured under `/tmp`;
  there is no persistent disk or object-storage adapter. Files and results may
  be lost after restarts or redeployments. Do not claim persistence.
- Render Free services can sleep, restart, and cold-start. The ML workload
  (including pandas, SciPy, scikit-learn, and statsmodels) may exceed the
  Free instance's memory/CPU limits for larger inputs.
- FastAPI's `/api/ml/*` routes require the shared internal API key. Keep it
  server-to-server; never expose it to React. Use public HTTPS service URLs
  for cross-service calls on Free services.
- The actual Spring `/health` check is database-backed; a passing frontend or
  ML health check alone does not establish a working application.

## Exact next steps and current gate

1. **Do not click “Create Blueprint Instance” now.** Doing so would create
   services whose Spring backend cannot start under the no-PostgreSQL
   constraint.
2. Resolve the backend data-store blocker through a separately approved
   architecture decision that preserves Phase 7C's PostgreSQL locking,
   persistence, ownership, authentication, and deletion safeguards. Do not
   substitute H2 or a mock as part of this demo preparation.
3. Before any service is created, verify the approved implementation against
   the real manual-upload and real FastAPI analysis path, including auth,
   ownership isolation, deletion behavior, upload validation, and restart
   behavior. Re-run the applicable tests and build.
4. Only after that gate passes and deployment is explicitly authorized:
   connect the repository in Render, select **New → Blueprint Instance**, and
   review the branch, region, and Free plans. Set the approved secret values
   in the dashboard (never in source); after Render assigns service URLs, set
   the backend ML URL and frontend backend URL. Verify all three health
   endpoints and perform a real authenticated CSV and XLSX upload followed by
   a real analysis request.
5. Tell reviewers that files/results are temporary and may disappear; do not
   promise retention or production readiness.

## Validation evidence

This audit is a configuration/code-readiness review, not a live Render
deployment:

- Frontend tests: `cd frontend && npm test` — **25 passed**.
- Frontend production build: `cd frontend && npm run build` — **passed**;
  Vite reports an existing minified-chunk size warning (>500 kB).
- Reviewer-build check:
  `VITE_UI_PREVIEW=false VITE_RENDER_REVIEWER_DEMO=true npm run build` —
  **passed**; verified that the production bundle contains the temporary
  storage notice.
- Backend: `mvn -q -f backend/pom.xml
  -Dtest='!DatasetDeletionPostgresIntegrationTest' test` and
  `mvn -q -f backend/pom.xml -DskipTests package` — **passed**. The
  PostgreSQL/Testcontainers integration suite was excluded because no Docker
  daemon is available.
- Backend startup probe: started the built `prod` JAR with dummy local-only
  auth/internal-key values and all three datasource variables absent —
  **failed as expected** with `URL must start with 'jdbc'` during datasource
  creation, before serving requests.
- ML service: `python3 -m pytest -q` — **394 passed, 1 skipped, 68 subtests
  passed** (113 warnings).
- Blueprint: Ruby YAML parsing confirmed **three Free web services** and no
  database resource.
- Docker: CLI is installed, but the daemon socket is unavailable. **No
  Docker image build is claimed as successful.**
- No Render resources, services, health checks, or deployments were created
  or attempted.
