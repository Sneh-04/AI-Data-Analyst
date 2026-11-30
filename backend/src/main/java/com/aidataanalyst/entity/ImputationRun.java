package com.aidataanalyst.entity;

import jakarta.persistence.Column;
import jakarta.persistence.Entity;
import jakarta.persistence.Id;
import jakarta.persistence.Table;
import org.hibernate.annotations.JdbcTypeCode;
import org.hibernate.type.SqlTypes;

import java.time.Instant;
import java.util.Map;
import java.util.Set;
import java.util.UUID;

@Entity
@Table(name = "imputation_runs")
public class ImputationRun {

    private static final long LEASE_DURATION_SECONDS = 120;

    @Id
    @Column(name = "run_id", nullable = false)
    private UUID runId;

    @Column(name = "dataset_id", nullable = false)
    private Long datasetId;

    @Column(name = "idempotency_key_digest", nullable = false, length = 64)
    private String idempotencyKeyDigest;

    @Column(name = "preliminary_fingerprint", nullable = false, length = 64)
    private String preliminaryFingerprint;

    @Column(name = "execution_fingerprint", length = 64)
    private String executionFingerprint;

    @Column(name = "source_selector", nullable = false, length = 32)
    private String sourceSelector;

    @Column(nullable = false, length = 16)
    private String state;

    @Column(name = "attempt_count", nullable = false)
    private Integer attemptCount;

    @Column(name = "fencing_token", nullable = false)
    private Long fencingToken;

    @Column(name = "lease_owner", length = 64)
    private String leaseOwner;

    @Column(name = "lease_expires_at")
    private Instant leaseExpiresAt;

    @Column(name = "failure_code", length = 64)
    private String failureCode;

    @Column(nullable = false)
    private Boolean retryable;

    @JdbcTypeCode(SqlTypes.JSON)
    @Column(name = "effective_settings", nullable = false, columnDefinition = "jsonb")
    private Map<String, Object> effectiveSettings;

    @Column(name = "source_version_number")
    private Integer sourceVersionNumber;

    @Column(name = "source_artifact_sha256", length = 64)
    private String sourceArtifactSha256;

    @Column(name = "output_version_number")
    private Integer outputVersionNumber;

    @Column(name = "output_file_sha256", length = 64)
    private String outputFileSha256;

    @Column(name = "output_artifact_path", length = 1000)
    private String outputArtifactPath;

    @Column(name = "created_at", nullable = false)
    private Instant createdAt;

    @Column(name = "updated_at", nullable = false)
    private Instant updatedAt;

    protected ImputationRun() {
    }

    public ImputationRun(
            UUID runId,
            Long datasetId,
            String idempotencyKeyDigest,
            String preliminaryFingerprint,
            String sourceSelector,
            Map<String, Object> effectiveSettings,
            String leaseOwner,
            Instant databaseNow) {
        this.runId = runId;
        this.datasetId = datasetId;
        this.idempotencyKeyDigest = idempotencyKeyDigest;
        this.preliminaryFingerprint = preliminaryFingerprint;
        this.sourceSelector = sourceSelector;
        this.effectiveSettings = effectiveSettings;
        this.state = "RESERVED";
        this.attemptCount = 1;
        this.fencingToken = 1L;
        this.leaseOwner = leaseOwner;
        this.leaseExpiresAt = databaseNow.plusSeconds(LEASE_DURATION_SECONDS);
        this.retryable = false;
        this.createdAt = databaseNow;
        this.updatedAt = this.createdAt;
    }

    public UUID getRunId() { return runId; }
    public Long getDatasetId() { return datasetId; }
    public String getIdempotencyKeyDigest() { return idempotencyKeyDigest; }
    public String getPreliminaryFingerprint() { return preliminaryFingerprint; }
    public String getExecutionFingerprint() { return executionFingerprint; }
    public String getSourceSelector() { return sourceSelector; }
    public String getState() { return state; }
    public Integer getAttemptCount() { return attemptCount; }
    public Long getFencingToken() { return fencingToken; }
    public String getLeaseOwner() { return leaseOwner; }
    public Instant getLeaseExpiresAt() { return leaseExpiresAt; }
    public String getFailureCode() { return failureCode; }
    public Boolean getRetryable() { return retryable; }
    public Map<String, Object> getEffectiveSettings() { return effectiveSettings; }
    public Integer getSourceVersionNumber() { return sourceVersionNumber; }
    public String getSourceArtifactSha256() { return sourceArtifactSha256; }
    public Integer getOutputVersionNumber() { return outputVersionNumber; }
    public String getOutputFileSha256() { return outputFileSha256; }
    public String getOutputArtifactPath() { return outputArtifactPath; }
    public Instant getCreatedAt() { return createdAt; }
    public Instant getUpdatedAt() { return updatedAt; }

    public void addEffectiveSetting(String key, Object value) {
        Map<String, Object> updatedSettings = new java.util.LinkedHashMap<>(effectiveSettings);
        updatedSettings.put(key, value);
        effectiveSettings = updatedSettings;
        updatedAt = Instant.now();
    }

    public void bindSource(Integer versionNumber, String sha256, String fingerprint) {
        this.sourceVersionNumber = versionNumber;
        this.sourceArtifactSha256 = sha256;
        this.executionFingerprint = fingerprint;
        transition("SOURCE_BOUND");
    }

    public void markRunning() { transition("RUNNING"); }
    public void markPublishing() { transition("PUBLISHING"); }
    public void markNoChanges() { transition("NO_CHANGES"); }

    public void markRetryable(String code) {
        this.failureCode = code;
        this.retryable = true;
        transition("RETRYABLE");
    }

    public void claimReplay(String owner, Instant databaseNow) {
        if (!"RETRYABLE".equals(state) || attemptCount >= 3) {
            throw new IllegalStateException("Run is not retryable");
        }
        attemptCount++;
        fencingToken++;
        leaseOwner = owner;
        leaseExpiresAt = databaseNow.plusSeconds(LEASE_DURATION_SECONDS);
        failureCode = null;
        retryable = false;
        transition("RUNNING");
    }

    public boolean recoverExpiredLease(String owner, Instant databaseNow) {
        if (leaseExpiresAt == null
                || leaseExpiresAt.isAfter(databaseNow)
                || Set.of("COMPLETED", "NO_CHANGES", "FAILED", "CANCELLED").contains(state)) {
            return false;
        }
        attemptCount++;
        fencingToken++;
        if ("PUBLISHING".equals(state)) {
            state = "RUNNING";
        }
        leaseOwner = owner;
        leaseExpiresAt = databaseNow.plusSeconds(LEASE_DURATION_SECONDS);
        failureCode = null;
        retryable = false;
        updatedAt = databaseNow;
        return true;
    }

    public void markCompleted(Integer versionNumber, String sha256, String artifactPath) {
        this.outputVersionNumber = versionNumber;
        this.outputFileSha256 = sha256;
        this.outputArtifactPath = artifactPath;
        transition("COMPLETED");
    }

    public void markFailed(String code, boolean isRetryable) {
        this.failureCode = code;
        this.retryable = isRetryable;
        transition("FAILED");
    }

    public void markCancelled() {
        this.failureCode = "DATASET_DELETION";
        this.retryable = false;
        transition("CANCELLED");
    }

    private void transition(String nextState) {
        if (!allowedTransitions().getOrDefault(state, Set.of()).contains(nextState)) {
            throw new IllegalStateException("Invalid imputation run transition");
        }
        this.state = nextState;
        this.updatedAt = Instant.now();
        if (Set.of("RETRYABLE", "COMPLETED", "NO_CHANGES", "FAILED", "CANCELLED").contains(nextState)) {
            this.leaseOwner = null;
            this.leaseExpiresAt = null;
        }
    }

    private static Map<String, Set<String>> allowedTransitions() {
        return Map.of(
                "RESERVED", Set.of("SOURCE_BOUND", "FAILED", "CANCELLED"),
                "SOURCE_BOUND", Set.of("RUNNING", "FAILED", "CANCELLED"),
                "RUNNING", Set.of("PUBLISHING", "NO_CHANGES", "RETRYABLE", "FAILED", "CANCELLED"),
                "PUBLISHING", Set.of("COMPLETED", "RETRYABLE", "FAILED", "CANCELLED"),
                "RETRYABLE", Set.of("RUNNING", "FAILED", "CANCELLED"));
    }
}
