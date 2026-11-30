package com.aidataanalyst.service;

import com.aidataanalyst.entity.Dataset;
import com.aidataanalyst.entity.ImputationRun;
import com.aidataanalyst.entity.User;
import com.aidataanalyst.repository.DatasetRepository;
import com.aidataanalyst.repository.DatasetVersionRepository;
import com.aidataanalyst.repository.ImputationRunRepository;
import com.aidataanalyst.repository.UserRepository;
import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.io.TempDir;
import org.springframework.http.HttpStatus;
import org.springframework.web.server.ResponseStatusException;

import java.nio.file.Files;
import java.nio.file.Path;
import java.time.Instant;
import java.util.List;
import java.util.Map;
import java.util.Optional;
import java.util.UUID;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertFalse;
import static org.junit.jupiter.api.Assertions.assertThrows;
import static org.junit.jupiter.api.Assertions.assertTrue;
import static org.mockito.ArgumentMatchers.any;
import static org.mockito.Mockito.mock;
import static org.mockito.Mockito.when;

class ImputationRunTransactionServiceTest {

    @TempDir
    Path storageRoot;

    @Test
    void removesOrphanStagingAndUncommittedOutputBeforeReplayingPublication() throws Exception {
        Fixture fixture = new Fixture(storageRoot);
        String base = "imputations/17/" + fixture.run.getRunId() + "/";
        String staging = base + "output-1.staging.csv";
        String output = base + "result-v1.csv";
        Files.createDirectories(storageRoot.resolve(base));
        Files.writeString(storageRoot.resolve(staging), "old staging");
        Files.writeString(storageRoot.resolve(output), "orphan output");
        byte[] content = fixture.storage.serializeRecords(List.of("value"), List.of(Map.of("value", 8)));
        String sha256 = fixture.storage.sha256(content);

        fixture.service.publish(
                17L, "owner@example.test", fixture.run.getRunId(), 1L,
                List.of("value"), List.of(Map.of("value", 8)), content, sha256,
                Map.of("rowCount", 1), Map.of("resolvedMethods", Map.of("value", "nfcp_point_fill")));

        assertFalse(Files.exists(storageRoot.resolve(staging)));
        assertTrue(Files.exists(storageRoot.resolve(output)));
        assertEquals(new String(content, java.nio.charset.StandardCharsets.UTF_8),
                Files.readString(storageRoot.resolve(output)));
        assertEquals("COMPLETED", fixture.run.getState());
    }

    @Test
    void refusesPublicationAfterDatasetWriterFenceIsRaised() throws Exception {
        Fixture fixture = new Fixture(storageRoot);
        fixture.registry.quiesceAndDrain(17L, java.time.Duration.ofSeconds(1));
        byte[] content = fixture.storage.serializeRecords(List.of("value"), List.of(Map.of("value", 8)));

        ResponseStatusException exception = assertThrows(
                ResponseStatusException.class,
                () -> fixture.service.publish(
                        17L, "owner@example.test", fixture.run.getRunId(), 1L,
                        List.of("value"), List.of(Map.of("value", 8)), content,
                        fixture.storage.sha256(content), Map.of("rowCount", 1), Map.of()));

        assertEquals(HttpStatus.NOT_FOUND, exception.getStatusCode());
        assertFalse(Files.exists(storageRoot.resolve("imputations/17")));
        assertEquals("PUBLISHING", fixture.run.getState());
    }

    private static final class Fixture {
        private final DatasetArtifactWriterRegistry registry = new DatasetArtifactWriterRegistry();
        private final DatasetStorageService storage;
        private final ImputationRun run = createPublishingRun();
        private final ImputationRunTransactionService service;

        private Fixture(Path storageRoot) {
            storage = new DatasetStorageService(storageRoot.toString());
            DatasetRepository datasets = mock(DatasetRepository.class);
            DatasetVersionRepository versions = mock(DatasetVersionRepository.class);
            ImputationRunRepository runs = mock(ImputationRunRepository.class);
            UserRepository users = mock(UserRepository.class);
            User user = mock(User.class);
            when(user.getId()).thenReturn(42L);
            when(users.findByEmailIgnoreCase("owner@example.test")).thenReturn(Optional.of(user));
            when(datasets.findActiveOwnedByIdForUpdate(17L, 42L))
                    .thenReturn(Optional.of(new Dataset(1L, 42L, "source.csv", "source.csv", 1, 1)));
            when(runs.findByRunIdAndDatasetIdForUpdate(run.getRunId(), 17L))
                    .thenReturn(Optional.of(run));
            when(versions.findTopByDatasetIdOrderByVersionNumberDesc(17L))
                    .thenReturn(Optional.empty());
            when(runs.saveAndFlush(any(ImputationRun.class)))
                    .thenAnswer(invocation -> invocation.getArgument(0));
            when(versions.saveAndFlush(any()))
                    .thenAnswer(invocation -> invocation.getArgument(0));
            service = new ImputationRunTransactionService(
                    datasets, versions, runs, users, storage, registry);
        }

        private static ImputationRun createPublishingRun() {
            ImputationRun run = new ImputationRun(
                    UUID.randomUUID(), 17L, "a".repeat(64), "b".repeat(64),
                    "CURRENT_BASE", Map.of(), "worker", Instant.now());
            run.bindSource(null, "c".repeat(64), "d".repeat(64));
            run.markRunning();
            run.markPublishing();
            return run;
        }
    }
}
