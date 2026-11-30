ALTER TABLE datasets
    ADD COLUMN original_uploaded_file_sha256 VARCHAR(64),
    ADD CONSTRAINT chk_datasets_original_upload_sha256
        CHECK (
            original_uploaded_file_sha256 IS NULL
            OR original_uploaded_file_sha256 ~ '^[0-9a-f]{64}$'
        );

CREATE TABLE imputation_runs (
    run_id UUID PRIMARY KEY,
    dataset_id BIGINT NOT NULL REFERENCES datasets(id) ON DELETE CASCADE,
    idempotency_key_digest VARCHAR(64) NOT NULL,
    preliminary_fingerprint VARCHAR(64) NOT NULL,
    execution_fingerprint VARCHAR(64),
    source_selector VARCHAR(32) NOT NULL,
    state VARCHAR(16) NOT NULL CHECK (
        state IN (
            'RESERVED', 'SOURCE_BOUND', 'RUNNING', 'PUBLISHING',
            'RETRYABLE', 'COMPLETED', 'NO_CHANGES', 'FAILED', 'CANCELLED'
        )
    ),
    attempt_count INTEGER NOT NULL CHECK (attempt_count BETWEEN 1 AND 3),
    fencing_token BIGINT NOT NULL CHECK (fencing_token > 0),
    lease_owner VARCHAR(64),
    lease_expires_at TIMESTAMPTZ,
    failure_code VARCHAR(64),
    retryable BOOLEAN NOT NULL DEFAULT FALSE,
    effective_settings JSONB NOT NULL,
    source_version_number INTEGER,
    source_artifact_sha256 VARCHAR(64),
    output_version_number INTEGER,
    output_file_sha256 VARCHAR(64),
    output_artifact_path VARCHAR(1000),
    created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    CONSTRAINT uq_imputation_run_key UNIQUE (dataset_id, idempotency_key_digest),
    CONSTRAINT chk_imputation_run_hashes CHECK (
        (source_artifact_sha256 IS NULL OR source_artifact_sha256 ~ '^[0-9a-f]{64}$')
        AND (output_file_sha256 IS NULL OR output_file_sha256 ~ '^[0-9a-f]{64}$')
        AND preliminary_fingerprint ~ '^[0-9a-f]{64}$'
        AND (execution_fingerprint IS NULL OR execution_fingerprint ~ '^[0-9a-f]{64}$')
    ),
    CONSTRAINT chk_imputation_run_terminal_output CHECK (
        (state = 'COMPLETED' AND output_version_number IS NOT NULL AND output_file_sha256 IS NOT NULL)
        OR (state <> 'COMPLETED' AND output_version_number IS NULL AND output_file_sha256 IS NULL)
    )
);

CREATE INDEX idx_imputation_runs_dataset_state
    ON imputation_runs (dataset_id, state, updated_at);

CREATE TABLE imputation_source_snapshots (
    snapshot_id UUID PRIMARY KEY,
    run_id UUID NOT NULL UNIQUE REFERENCES imputation_runs(run_id) ON DELETE CASCADE,
    dataset_id BIGINT NOT NULL REFERENCES datasets(id) ON DELETE CASCADE,
    artifact_path VARCHAR(1000) NOT NULL UNIQUE,
    source_artifact_sha256 VARCHAR(64) NOT NULL CHECK (
        source_artifact_sha256 ~ '^[0-9a-f]{64}$'
    ),
    source_version_number INTEGER,
    capture_state VARCHAR(16) NOT NULL CHECK (capture_state IN ('STAGED', 'BOUND')),
    created_at TIMESTAMPTZ NOT NULL DEFAULT now()
);

CREATE INDEX idx_imputation_snapshots_dataset
    ON imputation_source_snapshots (dataset_id);
