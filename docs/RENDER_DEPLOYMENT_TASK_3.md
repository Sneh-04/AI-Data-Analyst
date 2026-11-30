# Render deployment preparation — Task 3: database and durable file storage

**Status:** preparation only. No Render or storage resources were created,
no services were deployed, and no credentials were generated. This report
does not claim that production persistence or deletion safety is implemented.

## Recommendation at a glance

- **PostgreSQL:** use a paid Render Postgres database for staging, PostgreSQL
  16, in the same Render region as the backend. The existing PostgreSQL test
  evidence is on 16.16. Render supports `pgvector`, but the repository does not
  pin its extension version; record and validate that version on the selected
  database. Budget **$19.30–$20.50/month** for the Render 1-GB-RAM tier with
  1–5 GB storage. Use a Pro workspace or better and an independently tested
  backup/recovery process before relying on it for production.
- **Object storage:** Cloudflare R2 Standard is the recommended staging
  candidate because its free monthly allowance covers a small workload and
  egress is free. Keep objects private, use a bucket-scoped token, and have
  application deletion/reconciliation own active dataset artifacts. R2 has no
  India-specific data-residency jurisdiction; resolve residency requirements
  before creating a bucket. An R2 API token requires R2 activation/purchase, so
  this is not approval to activate it.
- **Implementation gate:** the application currently writes to local files.
  The Render Blueprint sets `STORAGE_LOCAL_PATH=/tmp/ai-data-analyst/uploads`,
  which is ephemeral. Do not point a production deployment at an object store
  until the storage adapter, retry behavior, ownership checks, and deletion
  verification have been implemented and tested.

## Scope and files

### Inspected

- Task 2 deployment contract: `docs/RENDER_DEPLOYMENT_TASK_2.md`,
  `render.yaml`, `frontend/Dockerfile.render`, and
  `frontend/nginx.render.conf.template`.
- Database schema and migrations: `backend/src/main/resources/db/migration/`,
  `db/schema.sql`, and `backend/src/test/java/com/aidataanalyst/controller/DatasetDeletionPostgresIntegrationTest.java`.
- Upload and persistence lifecycle: `UploadController`,
  `DatasetStorageService`, `VersioningService`, `ReportGenerationService`,
  `ImputationRunTransactionService`, `ImputationSourceCaptureTransactionService`,
  `DatasetDeletionService`, `DatasetDeletionTransactionService`,
  `DatasetArtifactWriterRegistry`, and
  `DatasetArtifactWorkerSupervisorConfiguration`.
- Backend and ML service configuration, including `application-prod.yml` and
  the FastAPI RAG database connection code.
- The frozen Phase 7C architecture decisions and product-owner checklist
  were read as evidence only and were not changed.

### Created

- This report.
- `.github/modernize/assessment/engines/facts/data-architecture.md`, a
  data-layer inventory generated for the Task 3 analysis.

No application code, Render Blueprint, Task 2 report, deployment checklist,
or frozen Phase 7C document was changed. The Task 2 report already describes
the ephemeral local storage and Free PostgreSQL limitations; no checklist
update was justified.

## PostgreSQL and migrations

### Required version and extension

- The migrations require **PostgreSQL** and the **`vector`** extension. V1
  executes `CREATE EXTENSION IF NOT EXISTS vector` and defines vector columns
  with dimensions 1536 and 768. The FastAPI RAG query uses pgvector's cosine
  distance operator (`<=>`).
- The repository's Testcontainers image is `pgvector/pgvector:pg16` (a
  floating tag, not a version pin). Render currently offers PostgreSQL major
  versions 13–18 and lists `pgvector` as a supported extension.
- **Exact pgvector extension version is not established by the repository or
  the reviewed test evidence.** The previous test used image digest
  `sha256:484e838076e04939d27d3e176e91c86eea96236126023be8d3059761122e579f`,
  but that does not make the production extension version an application pin.
  After selecting a database, record:

  ```sql
  SELECT version();
  SELECT extversion FROM pg_extension WHERE extname = 'vector';
  ```

  Pin/document the chosen PostgreSQL major and verify vector dimensions and
  `<=>` behavior against that exact extension before production approval.

### Migration evidence and current validation limits

Flyway migrations are `V1` through `V4`: initial schema and pgvector,
deletion lifecycle, completed-job redaction, and imputation runs/source
snapshots. Spring Boot runs Flyway; production Hibernate validates rather
than creating/updating the schema. `db/schema.sql` also initializes local
Compose PostgreSQL and must remain aligned with the migration history.

The focused PostgreSQL integration suite was attempted for Task 3, but could
not start: Maven reported **9 tests, 9 errors** because the Docker socket was
not listening and no `DELETION_TEST_JDBC_URL`, `DELETION_TEST_DB_USERNAME`,
or `DELETION_TEST_DB_PASSWORD` was supplied. There are no local
`psql`/PostgreSQL tools, so a fresh migration was **not verified in this
execution**. The existing Phase 7C checklist records a checksum-verified
prior test log: 99 tests passed, including nine PostgreSQL integration tests
on PostgreSQL 16.16; fresh V1–V4 and a V2→V4 upgrade path completed. This is
prior evidence, not a Task 3 execution or a Render database test. The test
image digest above is also recorded there.

### Render database options

| Option | Current limits/benefits | Assessment |
|---|---|---|
| Render Free Postgres | $0, 1 GB, expires after 30 days (then a 14-day grace period before deletion), no managed backups/PITR, no managed connection pool; maintenance/restarts may occur | Disposable migration smoke tests only. Not suitable for staging records or production. |
| Render paid Postgres, 1-GB-RAM tier | $19/month compute plus $0.30/GB-month storage; storage can start at 1 GB or a multiple of 5 GB and can only increase. Same-region internal networking; TLS can be required. Hobby workspace provides 3-day PITR; Pro or higher provides 7-day PITR. Paid logical exports are retained for 7 days. | Recommended for staging alongside Render services. For production, select the workspace/recovery plan, capacity, and HA needs deliberately, and keep an independently stored backup. |
| Neon Launch (alternative) | PostgreSQL 16 with published `pgvector` 0.8.0; TLS. Free allowance is 1 GB/project, 100 CU-hours, and a 6-hour history window; paid Launch history is up to 7 days. Launch private networking/IP controls are not documented as available (listed at Scale). | Credible alternative if the backend is not hosted on Render. Usage-based cost is less predictable and free scale-to-zero behavior is not a dependable always-on staging database. |

Render's internal database URL is available only to services in the same
account and region and minimizes latency. Internal TLS uses self-signed
certificates: use `sslmode=require`, not `verify-ca` or `verify-full`. External
connections use Render-managed TLS and reject `sslmode=disable`; restrict
external access to required IPs or disable it when not needed. Render uses
port 5432. The database and application must be in the same region for private
connectivity.

### Connection contract

**Current backend variables** (from the production profile and Task 2
Blueprint):

- `SPRING_DATASOURCE_URL` — Render **internal** PostgreSQL JDBC URL, with
  `sslmode=require` appended as a URL parameter.
- `SPRING_DATASOURCE_USERNAME`
- `SPRING_DATASOURCE_PASSWORD`

Spring currently uses its datasource for both application access and Flyway.
The deployment must provide a role that can run the migrations as well as
support application operations. Separate least-privilege migration/runtime
roles are preferable for production, but the current configuration does not
wire separate Flyway credentials.

**Current optional FastAPI RAG variables** are
`POSTGRES_HOST`, `POSTGRES_PORT`, `POSTGRES_DB`, `POSTGRES_USER`, and
`POSTGRES_PASSWORD`. Task 2 leaves chat/RAG disabled. The RAG code constructs
a psycopg connection string and does not currently set `sslmode`; a
`PGSSLMODE`/`POSTGRES_SSLMODE` contract is not established in the code.
Before enabling RAG against Render, explicitly add and test
`sslmode=require` in its DSN (or a validated equivalent) and use a separate
least-privilege database role. Do not reuse the backend migration owner.

## File storage and deletion lifecycle

### Current write locations

`DatasetStorageService` is a concrete local-filesystem implementation. The
database stores filesystem paths; there is no S3-compatible adapter or
storage-provider interface. Current artifacts include:

| Artifact | Current location/behavior |
|---|---|
| Uploaded datasets | UUID-based filename with preserved extension under `STORAGE_LOCAL_PATH`; upload provenance stores SHA-256 of original bytes |
| Cleaning/version history | `dataset-{datasetId}-version-{n}.csv`; restore rewrites the mutable base dataset file |
| Imputation source snapshot | `imputations/{datasetId}/{runId}/source.{ext}` and `source.manifest.json` |
| Imputation output | `output-{fencingToken}.staging.csv`, then `result-v{n}.csv` under the run's imputation directory |
| Generated reports | `reports/{datasetId}/{uuid}.pdf` or `.xlsx` |
| Atomic-write staging files | Local sibling paths suffixed `.stage-{uuid}` |
| Multipart upload temp data | Servlet/container-managed temporary storage; no dedicated durable multipart path is configured |
| ML intermediate data | FastAPI returns results/bytes; persistent artifact writes are handled by the backend, not an ML object store |

The imputation source and output have stored SHA-256 provenance. The original
upload hash describes the original upload; it must not be reinterpreted as a
hash for a mutable restored base file. Cleaning versions and reports do not
currently have equivalent independent hash columns.

### Deletion and worker coordination

Deletion enumerates referenced base/version/report/snapshot/output artifacts
and sweeps imputation, report, and version prefixes. A remote adapter must
preserve ownership checks, list all pages under each prefix, make retries
idempotent, treat storage errors as failures, verify absence, and leave the
deletion job pending/failed until cleanup is actually confirmed. It must not
apply automatic expiration to active user artifacts.

**Production deletion blocker:** the default artifact worker supervisor is
unavailable. `DatasetDeletionService` fails closed unless it receives positive
stop/reap evidence. Database advisory locks and writer leases coordinate
writers but are not proof that a process stopped. Existing tests inject
synthetic supervisor receipts and do not prove a production process
supervisor. Do not claim deletion safety until a real stop/reap mechanism and
post-reap storage proof are implemented and tested.

## Object storage options and recommendation

### Cost comparison

Illustrative workload: **50 GB stored**, **100,000 writes/month**,
**1,000,000 reads/month**, and less than 10 GB public egress. Figures are
provider-published USD rates and rounded workload estimates, before tax.

| Service | Estimated object storage cost/month | Free allowance, durability/access, and trade-offs |
|---|---:|---|
| Cloudflare R2 Standard | **$0.60** | First 10 GB-month, 1M Class A, and 10M Class B requests are included monthly; egress is free. Standard storage is $0.015/GB-month; Class A is $4.50/million and Class B $0.36/million. R2 states 11-nines annual durability and 99.9% availability SLA; durability is not protection from deletion. Bucket-scoped Object Read & Write tokens and lifecycle rules are available. |
| Backblaze B2 | **about $0.28** | First 10 GB free, then pricing page lists $6.95/TB-month; Class A/B/C calls are free and egress is free up to 3x average monthly storage. Private buckets, S3-compatible access, Object Lock, and lifecycle rules are available. Its transaction-pricing page conflicts on the storage unit price ($0.005/GB-month); the estimate uses its pricing page and needs confirmation before purchase. |
| AWS S3 Standard | **about $2.05** | Estimate uses US-region planning rates of $0.023/GB-month, $0.005/1,000 PUTs, and $0.0004/1,000 GETs, with no free allowance assumed. Private-by-default IAM/bucket policies, versioning, lifecycle policies, Object Lock, and 11-nines durability are available. Region-dependent internet egress is excluded. |

R2 arithmetic: `(50 - 10) GB x $0.015 = $0.60`; request volumes fit within
the stated free allowances. B2 arithmetic: `(50 - 10) GB x $6.95/TB`, about
$0.28; its calls and egress fit the stated allowances. S3 arithmetic:
`50 x $0.023 + 100 x $0.005 + 1,000 x $0.0004 = $2.05`. Real usage can vary
with request counts, multipart uploads, retained versions, regions, tax, and
billing-unit rounding.

### Recommendation and caveats

Use **R2 Standard as the staging candidate**, provided the user approves
activation and data location. Keep the bucket private; give only the backend
a bucket-scoped token with the object operations required by the adapter.
Downloads should pass through the backend's existing authorization/ownership
checks; do not make a bucket public or expose credentials or unrestricted
presigned URLs. Verify that the selected token and SDK support `DeleteObject`
before rollout.

Use application-driven deletion for active datasets. Lifecycle rules should
be limited to explicitly temporary/orphan staging prefixes, incomplete
multipart uploads, and retention-approved cleanup; Cloudflare says lifecycle
deletions may take up to 24 hours. Do not use bucket locks on live user
objects if immediate application deletion is required. R2 bucket location
hints are best-effort; the documented fixed jurisdictions are EU, US, and
FedRAMP, not India. If residency policy requires guaranteed India placement,
R2 is not approved by this assessment; select a provider/region that satisfies
that policy before creating anything.

Backblaze B2 is a lower-cost alternative, subject to resolving its published
pricing discrepancy and validating the SDK behaviors. AWS S3 Standard is the
stronger candidate when AWS IAM, S3 versioning, and recoverable object
deletion are priorities; budget for storage, API requests, and egress. R2 does
not implement all AWS S3 operations (including bucket versioning APIs per its
compatibility page), so do not design around S3 versioning there.

## Application configuration contract

The following distinguishes **current supported settings** from a **proposed
contract that requires application changes**.

| Service | Current variables | Proposed future variables / notes |
|---|---|---|
| Spring Boot backend | `SPRING_PROFILES_ACTIVE=prod`; `SPRING_DATASOURCE_URL`, `SPRING_DATASOURCE_USERNAME`, `SPRING_DATASOURCE_PASSWORD`; `ML_SERVICE_BASE_URL`; `JWT_SECRET`; `INTERNAL_API_KEY`; `STORAGE_LOCAL_PATH` | Add a provider selection such as `STORAGE_PROVIDER=local|s3` and backend-only object-store settings: `STORAGE_S3_ENDPOINT`, `STORAGE_S3_BUCKET`, `STORAGE_S3_REGION`, `STORAGE_S3_ACCESS_KEY_ID`, `STORAGE_S3_SECRET_ACCESS_KEY`, and optional `STORAGE_S3_PREFIX`. These are **proposed names**, not currently implemented. Keep local storage as the local-development default. |
| FastAPI ML service | `INTERNAL_API_KEY`; optional RAG values `POSTGRES_HOST`, `POSTGRES_PORT`, `POSTGRES_DB`, `POSTGRES_USER`, `POSTGRES_PASSWORD`; optional LLM settings documented in Task 2 | Do not give ML object-store credentials. Keep RAG disabled until its PostgreSQL connection explicitly requires TLS and uses a restricted role. If RAG is enabled, add/test an explicit SSL mode rather than assuming the current psycopg DSN enables it. |

Object-store secrets must be set only in the service's secret environment
store and scoped to one bucket. The frontend receives no database or object
storage credentials. `render.yaml` remains unchanged and continues to use
ephemeral local storage until the application supports the proposed provider.

## Minimum application changes before durable storage

1. Extract the current filesystem methods behind a storage interface and
   preserve a local implementation for development/tests. Add an S3-compatible
   adapter with private bucket access and configuration validation.
2. Replace path assumptions at upload, download, version/restore, report,
   imputation snapshot/output, and deletion call sites with opaque storage
   keys/stream APIs. Keep every existing ownership check before retrieving
   bytes. Do not expose raw object-store URLs to the browser.
3. Use immutable, generated object keys. Object stores do not provide
   filesystem atomic rename: upload to a staging key, verify byte count and
   SHA-256, publish a final key, then persist its reference. On a database or
   storage failure, record/clean orphaned staging objects through a bounded,
   retryable reconciliation process. Do not report success until required
   bytes and metadata are committed.
4. Preserve current provenance meanings and extend checksums to versions and
   reports if integrity verification is required. The stored imputation input
   and output hashes must continue to match their exact stored bytes.
5. Implement paginated prefix listing, idempotent delete/retry, and an
   explicit absence check. Preserve deletion job failure states and do not
   complete a deletion job after a partial object-store failure.
6. Provide real worker stop/reap and post-reap proof before deletion, or keep
   deletion fail-closed. Advisory locking alone is not a substitute.
7. Keep lifecycle cleanup separate from active-object deletion. Apply no age
   expiry to active user dataset/version/report/imputation prefixes.
8. Configure FastAPI TLS for PostgreSQL RAG and test it separately; keep
   object storage calls backend-mediated so ML does not bypass ownership
   controls.

## Validation plan

No durable-store test or successful Render database integration test was run
for Task 3. The focused PostgreSQL test attempt was blocked as described above.
Use disposable resources and non-production data only after explicit approval.

| Area | Required test/evidence |
|---|---|
| PostgreSQL fresh install | Run all migrations against an empty disposable PostgreSQL 16 database; verify V1–V4 are successful in `flyway_schema_history`, `vector` is installed, required vector dimensions are accepted, and the `<=>` operator works. Record PostgreSQL and `vector` extension versions. |
| PostgreSQL upgrade | Restore a disposable V2 database and migrate through V4; verify deletion redaction and imputation schema/data compatibility. Never run upgrade tests against production. |
| PostgreSQL connection security | From the same Render region, connect through the internal URL with TLS required; confirm external access restrictions and reject plaintext. Verify the ML psycopg client also uses TLS before enabling RAG. |
| Upload/download | Upload a file, confirm persisted bytes/checksum, deny cross-owner reads, download as owner, restart/redeploy backend, and repeat download with identical bytes. |
| Versions and restore | Create multiple versions, restart/redeploy, retrieve each version, restore one, and verify exact expected bytes and ownership behavior. |
| Imputation | Persist source snapshot, manifest, and output; verify stored SHA-256 values against downloaded bytes before and after restart/redeploy. Exercise retry/idempotency and concurrent writer/deletion ordering. |
| Reports and temporary files | Generate PDF/XLSX and verify after restart. Force interrupted/staging uploads; verify retries and cleanup remove only abandoned temporary objects. |
| Deletion and retry | Delete a dataset with versions, reports, snapshots, and outputs; verify every key is absent before job completion. Inject list/delete/time-out failures and confirm the job remains retryable and never reports success. Repeat deletion to prove idempotency. |
| Worker coordination | Run deletion while a real worker is active; confirm stop/reap receipt, no post-reap writes, and absence verification. Synthetic test receipts are insufficient. |
| Lifecycle cleanup | Confirm active prefixes are excluded. Test only a disposable temporary prefix and verify actual expiration timing, including the provider's possible delay. |
| Restart/redeploy survival | Record all test keys and checksums, restart/redeploy backend and ML separately, then re-list and download every referenced artifact and compare hashes. Repeat after a test migration/rollback rehearsal. |

Commands supported by the repository:

```bash
# Requires a working Docker daemon; runs the focused PostgreSQL integration suite.
mvn -f backend/pom.xml -Dtest=DatasetDeletionPostgresIntegrationTest test

# Or point the focused integration test at a disposable PostgreSQL database.
DELETION_TEST_JDBC_URL='jdbc:postgresql://<host>:5432/<disposable_db>' \
DELETION_TEST_DB_USERNAME='<disposable_test_user>' \
DELETION_TEST_DB_PASSWORD='<disposable_test_password>' \
mvn -f backend/pom.xml -Dtest=DatasetDeletionPostgresIntegrationTest test

# Independently check the backend packaging.
mvn -f backend/pom.xml -DskipTests package
```

The external test URL above is a placeholder and must not be pointed at
production. For Render connectivity use the internal URL and TLS setting
described above. The existing integration test's Testcontainers image is
`pgvector/pgvector:pg16`; pin an immutable image digest in repeatable test
infrastructure rather than relying on a floating tag.

## Staging cost estimate

**Data-layer planning estimate:** Render Postgres 1-GB-RAM tier with 1–5 GB
storage plus R2 Standard with 50 GB, 100,000 writes, 1,000,000 reads, and less
than 10 GB egress:

| Component | USD/month | INR/month |
|---|---:|---:|
| Render Postgres compute | $19.00 | ₹1,682 |
| Render Postgres storage (1–5 GB at $0.30/GB-month) | $0.30–$1.50 | ₹27–₹133 |
| Cloudflare R2 Standard (50-GB workload above) | $0.60 | ₹53 |
| **Estimated data-layer total** | **$19.90–$21.10** | **₹1,761–₹1,867** |

INR uses a planning conversion assumption of **US$1 = ₹88.50** (2026-11-17),
not a quoted market rate. This excludes taxes, Render frontend/backend/ML
compute, usage beyond the workload allowance, data migration, extra backups,
and any paid plan required for application uptime. The Task 2 Free web
services can sleep, share 750 monthly instance hours, and have 512 MB RAM;
they are not an always-on or production-compute budget. Obtain a current
Render quote and explicit budget approval before provisioning.

Free/credit distinctions:

- Render Free Postgres is temporary (30 days plus a grace period) and has no
  managed recovery; it is not a free durable staging database.
- R2's listed Standard storage/operation allowances are recurring monthly
  allowances, not a trial or temporary credit. R2 activation/API-token
  creation still requires purchasing/activating R2.
- Backblaze B2 advertises recurring free storage/egress allowances; resolve the
  published price discrepancy before relying on a paid estimate.
- No AWS or Neon trial credits are included in the estimates.

## Manual setup steps (after approval only)

These are instructions for a later approved provisioning task; **do not perform
them as part of Task 3**.

1. Decide data-residency region, retention/deletion policy, staging budget,
   Render workspace plan, and whether staging requires R2 activation. Confirm
   no legal/policy requirement for a guaranteed India location before choosing
   R2.
2. In Render, create a paid PostgreSQL 16 database in the backend's region.
   The documented 1-GB-RAM tier is $19/month; choose 1 GB or 5 GB initial
   storage knowingly because storage cannot be reduced. For a production
   recovery target, choose the workspace plan that provides the required PITR
   window and arrange an independent backup.
3. Keep the Render database's external access restricted. Obtain its internal
   connection values in the Dashboard. Configure backend JDBC connectivity
   with `sslmode=require`; do not paste connection values into source files,
   tickets, or this report.
4. Run Flyway against a disposable database first. Check
   `SELECT version()` and `SELECT extversion FROM pg_extension WHERE extname =
   'vector'`; verify vector query behavior before configuring application
   services. Do not use production for migration validation.
5. Only after explicit R2 approval, activate R2, create a **private** bucket,
   and choose its location intentionally. A location hint such as APAC is
   best-effort, not a residency guarantee. Create a token scoped to that
   bucket and only the permissions needed by the adapter; keep its values out
   of Git and logs.
6. Do not set expiry rules on active artifacts. If approved, configure cleanup
   only for a dedicated temporary prefix and incomplete multipart uploads;
   verify lifecycle behavior on test objects first.
7. Implement and test the storage adapter and deletion gates before adding the
   proposed object-store variables to Render. Keep `STORAGE_LOCAL_PATH` for
   local development; do not treat it as durable on Render.
8. Before real user data, run the full validation matrix, test deletion retry
   and restart survival, verify actual database backup restoration, and obtain
   explicit sign-off on cost, residency, retention, and deletion semantics.

## Outstanding decisions and blockers

- Choose the production data-residency jurisdiction and whether R2's
  best-effort APAC placement is acceptable.
- Approve or reject R2 activation and the stated monthly budget; no resources
  have been created.
- Confirm selected PostgreSQL 16 `vector` extension version after provisioning
  and record it; it is not pinned in the repository.
- Choose backup/recovery targets and Render workspace plan for production.
- Implement object storage; current code and `render.yaml` remain local and
  ephemeral.
- Implement and prove the real worker stop/reap mechanism and remote deletion
  verification before claiming deletion safety.
- Decide whether FastAPI RAG is needed in deployment; if yes, add TLS and a
  restricted database access design first.
- Confirm storage SDK token permissions, multipart/retry behavior, and
  integrity checks against the selected provider.

## Vendor references

- [Render PostgreSQL versions and connectivity](https://render.com/docs/postgresql-creating-connecting)
- [Render PostgreSQL extensions](https://render.com/docs/postgresql-extensions)
- [Render Free limitations](https://render.com/docs/free)
- [Render PostgreSQL backups and recovery](https://render.com/docs/postgresql-backups)
- [Render current pricing](https://render.com/pricing#postgresql)
- [Neon pricing](https://neon.com/pricing)
- [Neon PostgreSQL extensions](https://neon.com/docs/extensions/pg-extensions)
- [Cloudflare R2 pricing](https://developers.cloudflare.com/r2/pricing/)
- [Cloudflare R2 API tokens and permissions](https://developers.cloudflare.com/r2/api/tokens/)
- [Cloudflare R2 durability](https://developers.cloudflare.com/r2/reference/durability/)
- [Cloudflare R2 lifecycle rules](https://developers.cloudflare.com/r2/buckets/object-lifecycles/)
- [Cloudflare R2 data location and jurisdictions](https://developers.cloudflare.com/r2/reference/data-location/)
- [Cloudflare R2 S3 API compatibility](https://developers.cloudflare.com/r2/api/s3/api/)
- [Backblaze B2 pricing](https://www.backblaze.com/cloud-storage/pricing)
- [Backblaze B2 transaction pricing](https://www.backblaze.com/cloud-storage/transaction-pricing)
- [AWS S3 pricing](https://aws.amazon.com/s3/pricing/)
- [AWS S3 storage classes and durability](https://aws.amazon.com/s3/storage-classes/)
- [AWS S3 versioning](https://docs.aws.amazon.com/AmazonS3/latest/userguide/Versioning.html)
- [USD/INR planning-rate source](https://open.er-api.com/v6/latest/USD)
