package com.aidataanalyst.repository;

import com.aidataanalyst.entity.ImputationRun;
import jakarta.persistence.LockModeType;
import org.springframework.data.jpa.repository.JpaRepository;
import org.springframework.data.jpa.repository.Lock;
import org.springframework.data.jpa.repository.Query;
import org.springframework.data.repository.query.Param;

import java.util.List;
import java.util.Optional;
import java.util.UUID;
import java.sql.Timestamp;

public interface ImputationRunRepository extends JpaRepository<ImputationRun, UUID> {
    @Query(value = "SELECT CURRENT_TIMESTAMP", nativeQuery = true)
    Timestamp databaseNow();

    Optional<ImputationRun> findByDatasetIdAndIdempotencyKeyDigest(Long datasetId, String digest);
    Optional<ImputationRun> findByRunIdAndDatasetId(UUID runId, Long datasetId);
    List<ImputationRun> findAllByDatasetId(Long datasetId);

    @Lock(LockModeType.PESSIMISTIC_WRITE)
    @Query("select r from ImputationRun r where r.runId = :runId and r.datasetId = :datasetId")
    Optional<ImputationRun> findByRunIdAndDatasetIdForUpdate(
            @Param("runId") UUID runId,
            @Param("datasetId") Long datasetId);
}
