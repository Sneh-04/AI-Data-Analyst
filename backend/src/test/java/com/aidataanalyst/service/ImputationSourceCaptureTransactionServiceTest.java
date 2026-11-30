package com.aidataanalyst.service;

import com.aidataanalyst.entity.Dataset;
import com.aidataanalyst.entity.ImputationRun;
import com.aidataanalyst.entity.User;
import com.aidataanalyst.repository.DatasetRepository;
import com.aidataanalyst.repository.DatasetVersionRepository;
import com.aidataanalyst.repository.ImputationRunRepository;
import com.aidataanalyst.repository.ImputationSourceSnapshotRepository;
import com.aidataanalyst.repository.UserRepository;
import com.fasterxml.jackson.databind.ObjectMapper;
import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.io.TempDir;

import java.nio.file.Files;
import java.nio.file.Path;
import java.time.Instant;
import java.util.Map;
import java.util.Optional;
import java.util.UUID;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertFalse;
import static org.junit.jupiter.api.Assertions.assertTrue;
import static org.mockito.ArgumentMatchers.any;
import static org.mockito.Mockito.mock;
import static org.mockito.Mockito.when;

class ImputationSourceCaptureTransactionServiceTest {

    @TempDir
    Path storageRoot;

    @Test
    void repairsIncompleteSourceCaptureAndVerifiesTheCopiedArtifact() throws Exception {
        Long datasetId = 17L;
        UUID runId = UUID.randomUUID();
        DatasetRepository datasets = mock(DatasetRepository.class);
        DatasetVersionRepository versions = mock(DatasetVersionRepository.class);
        ImputationRunRepository runs = mock(ImputationRunRepository.class);
        ImputationSourceSnapshotRepository snapshots = mock(ImputationSourceSnapshotRepository.class);
        UserRepository users = mock(UserRepository.class);
        ImputationReservationTransactionService reservation = mock(ImputationReservationTransactionService.class);
        DatasetStorageService storage = new DatasetStorageService(storageRoot.toString());
        User user = mock(User.class);
        Dataset dataset = new Dataset(1L, 42L, "source.csv", "source.csv", 1, 1);
        ImputationRun run = new ImputationRun(
                runId, datasetId, "a".repeat(64), "b".repeat(64),
                "CURRENT_BASE", Map.of(), "worker", Instant.now());
        when(user.getId()).thenReturn(42L);
        when(users.findByEmailIgnoreCase("owner@example.test")).thenReturn(Optional.of(user));
        when(datasets.findActiveOwnedByIdForUpdate(datasetId, 42L)).thenReturn(Optional.of(dataset));
        when(runs.findByRunIdAndDatasetIdForUpdate(runId, datasetId)).thenReturn(Optional.of(run));
        when(snapshots.findByRunId(runId)).thenReturn(Optional.empty());
        when(snapshots.saveAndFlush(any())).thenAnswer(invocation -> invocation.getArgument(0));
        when(runs.saveAndFlush(any(ImputationRun.class))).thenAnswer(invocation -> invocation.getArgument(0));
        when(reservation.executionFingerprint("b".repeat(64), storage.sha256("fresh source".getBytes())))
                .thenReturn("c".repeat(64));
        Files.writeString(storageRoot.resolve("source.csv"), "fresh source");
        String artifactPath = "imputations/17/" + runId + "/source.csv";
        storage.storeAtomically(artifactPath, "partial capture".getBytes());

        ImputationSourceCaptureTransactionService service = new ImputationSourceCaptureTransactionService(
                datasets, versions, runs, snapshots, users, storage,
                new DatasetArtifactWriterRegistry(), reservation, new ObjectMapper());

        ImputationSourceCaptureTransactionService.CaptureResult result =
                service.captureOrReuse(datasetId, "owner@example.test", runId);

        assertFalse(result.failed());
        assertEquals(storage.sha256("fresh source".getBytes()), result.sourceArtifactSha256());
        assertEquals("SOURCE_BOUND", run.getState());
        assertEquals("fresh source", Files.readString(storageRoot.resolve(artifactPath)));
        assertTrue(storage.exists("imputations/17/" + runId + "/source.manifest.json"));
    }
}
