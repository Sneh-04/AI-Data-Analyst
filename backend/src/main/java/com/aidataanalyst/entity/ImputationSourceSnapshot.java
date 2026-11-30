package com.aidataanalyst.entity;

import jakarta.persistence.Column;
import jakarta.persistence.Entity;
import jakarta.persistence.Id;
import jakarta.persistence.Table;

import java.time.Instant;
import java.util.UUID;

@Entity
@Table(name = "imputation_source_snapshots")
public class ImputationSourceSnapshot {

    @Id
    @Column(name = "snapshot_id", nullable = false)
    private UUID snapshotId;

    @Column(name = "run_id", nullable = false, unique = true)
    private UUID runId;

    @Column(name = "dataset_id", nullable = false)
    private Long datasetId;

    @Column(name = "artifact_path", nullable = false, length = 1000)
    private String artifactPath;

    @Column(name = "source_artifact_sha256", nullable = false, length = 64)
    private String sourceArtifactSha256;

    @Column(name = "source_version_number")
    private Integer sourceVersionNumber;

    @Column(name = "capture_state", nullable = false, length = 16)
    private String captureState;

    @Column(name = "created_at", nullable = false)
    private Instant createdAt;

    protected ImputationSourceSnapshot() {
    }

    public ImputationSourceSnapshot(
            UUID snapshotId,
            UUID runId,
            Long datasetId,
            String artifactPath,
            String sourceArtifactSha256,
            Integer sourceVersionNumber) {
        this.snapshotId = snapshotId;
        this.runId = runId;
        this.datasetId = datasetId;
        this.artifactPath = artifactPath;
        this.sourceArtifactSha256 = sourceArtifactSha256;
        this.sourceVersionNumber = sourceVersionNumber;
        this.captureState = "BOUND";
        this.createdAt = Instant.now();
    }

    public UUID getSnapshotId() { return snapshotId; }
    public UUID getRunId() { return runId; }
    public Long getDatasetId() { return datasetId; }
    public String getArtifactPath() { return artifactPath; }
    public String getSourceArtifactSha256() { return sourceArtifactSha256; }
    public Integer getSourceVersionNumber() { return sourceVersionNumber; }
}
