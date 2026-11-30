# Data Architecture & Persistence Layer

The application has a PostgreSQL database with pgvector and 16 schema tables; 13 tables are mapped by Spring Data JPA entities. Spring Boot owns the relational model, while the FastAPI service uses psycopg for a narrow read/write path to dataset embedding columns.

## Database Configuration

| Service/Module | DB Type | Profile | Driver | Connection | Migration Tool |
|---|---|---|---|---|---|
| Spring Boot backend | PostgreSQL with pgvector | Default/local | PostgreSQL JDBC | Required datasource supplied through environment | Flyway |
| Spring Boot backend | PostgreSQL with pgvector | Production | PostgreSQL JDBC | Required datasource supplied through environment | Flyway; Hibernate validates the schema |
| Spring Boot tests | H2 and PostgreSQL | Test/integration | H2 and PostgreSQL JDBC | In-memory H2 for unit tests; disposable PostgreSQL for integration tests | Flyway in PostgreSQL integration tests |
| FastAPI ML service | PostgreSQL with pgvector | Optional RAG/chat | psycopg | Host, port, database, user, and password environment values | Spring Boot owns migrations |

The migrations are `V1` through `V4`. `V1` creates the `vector` extension and
the initial schema; subsequent migrations add deletion lifecycle data,
completed-job redaction, and imputation run/source-snapshot tables. The root
`db/schema.sql` is also used by local Compose initialization; keep it aligned
with the migration history when it is changed. Connection-pool sizing is not
overridden; Spring Boot uses its default HikariCP configuration.

## Data Ownership per Service

| Service | Tables Owned | ORM Framework | Caching | Notes |
|---|---|---|---|---|
| Spring Boot backend | The 13 JPA entity tables; also uses migration-created `workspace_members`, `dashboards`, and `audit_log` tables | Spring Data JPA / Hibernate | No application cache found; Hibernate second-level cache is not enabled | Authoritative owner of users, workspaces, datasets, versions, reports, and lifecycle metadata |
| FastAPI ML service | No ORM-owned tables; accesses `datasets` embedding columns through psycopg | None | None found | RAG reads schema metadata and reads/writes provider-specific vector columns in the shared database |

## Entity Model

The SQL schema includes three tables without a corresponding JPA entity or
repository: `workspace_members`, `dashboards`, and `audit_log`. The deletion
job intentionally has no database foreign key to the dataset or requesting
user; completed jobs are redacted by migration V3.

<!-- mermaid-checked: every attribute is `<type> <name> [<key>] ["<description>"]` with at most one of PK/FK/UK, no \n in descriptions, no {} in descriptions, every relationship label is double-quoted -->
```mermaid
erDiagram
    User ||--o{ RefreshToken : "owns"
    User ||--o{ Workspace : "owns"
    User ||--o{ Dataset : "uploads"
    User ||--o{ WorkspaceMember : "joins"
    Workspace ||--o{ WorkspaceMember : "has member"
    Workspace ||--o{ Dataset : "contains"
    Dataset ||--o{ DatasetHealthScore : "has score"
    Dataset ||--o{ DatasetVersion : "has version"
    Dataset ||--o{ Dashboard : "has dashboard"
    Dataset ||--o{ Forecast : "has forecast"
    Dataset ||--o{ Report : "has report"
    Dataset ||--o{ ChatSession : "has session"
    User ||--o{ DatasetVersion : "creates"
    User ||--o{ Dashboard : "creates"
    User ||--o{ Forecast : "creates"
    User ||--o{ Report : "generates"
    User ||--o{ ChatSession : "owns"
    ChatSession ||--o{ ChatMessage : "has messages"
    User o|--o{ AuditLog : "is actor"
    Dataset ||--o{ ImputationRun : "has runs"
    Dataset ||--o{ ImputationSourceSnapshot : "owns snapshots"
    ImputationRun ||--o| ImputationSourceSnapshot : "captures"
    %% DatasetDeletionJob has no declared foreign keys
    User {
        bigint id PK
        string email UK
        string passwordHash
        string fullName
        string role
    }
    RefreshToken {
        bigint id PK
        bigint userId FK
        string tokenHash UK
        datetime expiresAt
        boolean revoked
    }
    Workspace {
        bigint id PK
        bigint ownerId FK
        string name
    }
    WorkspaceMember {
        bigint workspaceId PK "also FK to Workspace"
        bigint userId PK "also FK to User"
        string role
    }
    Dataset {
        bigint id PK
        bigint workspaceId FK
        bigint uploadedBy FK
        string storagePath
        string deletionStatus
        string originalUploadedFileSha256
        vector schemaEmbeddingOpenai
        vector schemaEmbeddingOllama
    }
    DatasetHealthScore {
        bigint id PK
        bigint datasetId FK
        int score
        string grade
    }
    DatasetVersion {
        bigint id PK
        bigint datasetId FK
        int versionNumber
        string storagePath
        bigint createdBy FK
    }
    Dashboard {
        bigint id PK
        bigint datasetId FK
        bigint createdBy FK
        jsonb layoutJson
    }
    Forecast {
        bigint id PK
        bigint datasetId FK
        bigint createdBy FK
        jsonb forecastJson
    }
    Report {
        bigint id PK
        bigint datasetId FK
        bigint generatedBy FK
        string storagePath
    }
    ChatSession {
        bigint id PK
        bigint datasetId FK
        bigint userId FK
    }
    ChatMessage {
        bigint id PK
        bigint sessionId FK
        string role
    }
    AuditLog {
        bigint id PK
        bigint userId FK
        string action
        jsonb metadata
    }
    DatasetDeletionJob {
        bigint id PK
        bigint datasetId UK
        bigint requestedById
        string status
    }
    ImputationRun {
        uuid runId PK
        bigint datasetId FK
        string state
        string sourceArtifactSha256
        string outputFileSha256
        string outputArtifactPath
    }
    ImputationSourceSnapshot {
        uuid snapshotId PK
        uuid runId FK
        bigint datasetId FK
        string artifactPath UK
        string sourceArtifactSha256
    }
```

JPA entities use scalar foreign-key fields in most relationships; health scores
map a lazy `ManyToOne` to `Dataset`. Transactional service methods provide
multi-row updates. File writes and PostgreSQL commits do not share an atomic
transaction.

## Key Repository Methods

| Service | Repository | Notable Methods | Purpose |
|---|---|---|---|
| Backend | `UserRepository` | `findByEmailIgnoreCase` | Resolve account identity |
| Backend | `WorkspaceRepository` | `findFirstByOwnerIdOrderByIdAsc` | Find a user's initial workspace |
| Backend | `DatasetRepository` | Owner/deletion-state finders; `findAllByUploadedByAndDeletionStatusOrderByCreatedAtDescIdDesc`; pessimistic `findOwnedByIdForUpdate` and `findActiveOwnedByIdForUpdate` | Enforce ownership, active state, listing, and serialized dataset updates |
| Backend | `DatasetVersionRepository` | Find all/by dataset; `findByDatasetIdAndVersionNumber`; `findTopByDatasetIdOrderByVersionNumberDesc` | Read and allocate dataset versions |
| Backend | `DatasetDeletionJobRepository` | `findByDatasetId` | Resume or inspect dataset deletion |
| Backend | `DatasetHealthScoreRepository` | Latest score and `findTop100ByDataset_IdOrderByAssessedAtDescIdDesc` | Retrieve score history |
| Backend | `ImputationRunRepository` | Idempotency-key lookup; run/dataset lookup; `findAllByDatasetId`; pessimistic `findByRunIdAndDatasetIdForUpdate`; database current-time query | Reserve, inspect, recover, and serialize imputation run state |
| Backend | `ImputationSourceSnapshotRepository` | `findByRunId`; `findAllByDatasetId` | Reuse and delete source snapshots |
| Backend | `ReportRepository` | `findAllByDatasetId` | Enumerate reports for deletion |
| Backend | `ForecastRepository` | `findByDatasetIdOrderByCreatedAtDesc` | Retrieve forecasts |
| Backend | `ChatSessionRepository` | `findFirstByDatasetIdAndUserIdOrderByIdAsc` | Resolve an owner's dataset chat session |
| Backend | `ChatMessageRepository` | `findBySessionIdOrderByCreatedAtAsc` | Read ordered chat history |
| Backend | `RefreshTokenRepository` | `findByTokenHash`; `findByUserIdAndRevokedFalse` | Resolve and revoke refresh tokens |

Other read/write operations use inherited Spring Data CRUD methods and
`JdbcTemplate`.

## Caching Strategy

No application-level cache annotations or external cache provider were found.
Hibernate second-level/query caching is not enabled. The FastAPI RAG code reads
and writes embeddings in PostgreSQL rather than maintaining an application
cache.

## Data Ownership Boundaries

Spring Boot is the relational metadata owner. The FastAPI service is otherwise
stateless, but the optional RAG path directly accesses the same PostgreSQL
`datasets` table to read `schema_json` and update vector columns. The services
currently use separate connection configuration and no independently scoped
ML database role is defined. Dataset bytes and generated artifacts live in the
backend filesystem, with database rows storing relative storage paths.

### Data Classification & Sensitivity

| Entity/Data | Sensitive Fields | Classification | Controls in Place |
|---|---|---|---|
| `User` | Email, full name, password hash | PII and authentication data | Password is stored as a hash; no field-level encryption or masking found |
| `RefreshToken` | Token hash | Authentication data | Raw token is not stored; hash is stored |
| `Dataset` and dataset artifacts | User-supplied filename and arbitrary uploaded file contents | Potential PII, PHI, or PCI depending on user file | Ownership checks exist in application flows; no field-level classification or masking; local filesystem implementation only |
| `ChatMessage` | User questions and generated responses | Potential PII or sensitive dataset content | No field-level encryption or masking found |
| `AuditLog` | JSON metadata and entity references | Potential PII depending on metadata | No explicit field-level controls found |

Managed-database or object-store encryption-at-rest and TLS are provider
configuration concerns; they are not established by this application model.
