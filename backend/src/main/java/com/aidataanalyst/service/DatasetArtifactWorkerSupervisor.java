package com.aidataanalyst.service;

import java.time.Duration;
import java.time.Instant;

public interface DatasetArtifactWorkerSupervisor {

    StopReapReceipt stopAndReap(Long datasetId, Duration timeout) throws StopReapException;

    static DatasetArtifactWorkerSupervisor unavailable() {
        return (datasetId, timeout) -> {
            throw new StopReapException("Authoritative artifact-worker supervisor is unavailable.");
        };
    }

    record StopReapReceipt(
            Long datasetId,
            String inventoryRevision,
            String evidenceId,
            boolean inventoryComplete,
            boolean writeAdmissionFenced,
            int writerProcessCount,
            int reapedProcessCount,
            int openWriterHandleCount,
            Instant completedAt) {

        public boolean provesTerminationFor(Long expectedDatasetId) {
            return expectedDatasetId != null
                    && expectedDatasetId.equals(datasetId)
                    && inventoryRevision != null
                    && !inventoryRevision.isBlank()
                    && evidenceId != null
                    && !evidenceId.isBlank()
                    && inventoryComplete
                    && writeAdmissionFenced
                    && writerProcessCount >= 0
                    && reapedProcessCount == writerProcessCount
                    && openWriterHandleCount == 0
                    && completedAt != null;
        }
    }

    final class StopReapException extends Exception {
        public StopReapException(String message) {
            super(message);
        }

        public StopReapException(String message, Throwable cause) {
            super(message, cause);
        }
    }
}
