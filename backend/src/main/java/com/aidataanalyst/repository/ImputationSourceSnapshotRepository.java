package com.aidataanalyst.repository;

import com.aidataanalyst.entity.ImputationSourceSnapshot;
import org.springframework.data.jpa.repository.JpaRepository;

import java.util.List;
import java.util.Optional;
import java.util.UUID;

public interface ImputationSourceSnapshotRepository extends JpaRepository<ImputationSourceSnapshot, UUID> {
    Optional<ImputationSourceSnapshot> findByRunId(UUID runId);
    List<ImputationSourceSnapshot> findAllByDatasetId(Long datasetId);
}
