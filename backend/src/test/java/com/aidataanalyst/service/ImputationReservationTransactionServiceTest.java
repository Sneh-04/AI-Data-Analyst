package com.aidataanalyst.service;

import com.aidataanalyst.dto.ImputationOptions;
import com.aidataanalyst.entity.Dataset;
import com.aidataanalyst.entity.ImputationRun;
import com.aidataanalyst.entity.User;
import com.aidataanalyst.repository.DatasetRepository;
import com.aidataanalyst.repository.DatasetVersionRepository;
import com.aidataanalyst.repository.ImputationRunRepository;
import com.aidataanalyst.repository.UserRepository;
import com.fasterxml.jackson.databind.ObjectMapper;
import org.junit.jupiter.api.Test;

import java.sql.Timestamp;
import java.time.Instant;
import java.util.Map;
import java.util.Optional;
import java.util.concurrent.atomic.AtomicReference;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertFalse;
import static org.junit.jupiter.api.Assertions.assertTrue;
import static org.mockito.ArgumentMatchers.any;
import static org.mockito.ArgumentMatchers.anyString;
import static org.mockito.ArgumentMatchers.eq;
import static org.mockito.Mockito.mock;
import static org.mockito.Mockito.when;

class ImputationReservationTransactionServiceTest {

    @Test
    void retriesAnExpiredReservationWithANewFencingTokenAndTheSameIdempotencyKey() {
        DatasetRepository datasets = mock(DatasetRepository.class);
        DatasetVersionRepository versions = mock(DatasetVersionRepository.class);
        ImputationRunRepository runs = mock(ImputationRunRepository.class);
        UserRepository users = mock(UserRepository.class);
        User user = mock(User.class);
        when(user.getId()).thenReturn(42L);
        when(users.findByEmailIgnoreCase("owner@example.test")).thenReturn(Optional.of(user));
        when(datasets.findActiveOwnedByIdForUpdate(eq(17L), eq(42L)))
                .thenReturn(Optional.of(new Dataset(1L, 42L, "source.csv", "source.csv", 1, 1)));

        Instant initialDatabaseTime = Instant.parse("2026-01-01T00:00:00Z");
        when(runs.databaseNow()).thenReturn(
                Timestamp.from(initialDatabaseTime),
                Timestamp.from(initialDatabaseTime.plusSeconds(121)));
        AtomicReference<ImputationRun> storedRun = new AtomicReference<>();
        when(runs.findByDatasetIdAndIdempotencyKeyDigest(eq(17L), anyString()))
                .thenAnswer(invocation -> Optional.ofNullable(storedRun.get()));
        when(runs.saveAndFlush(any(ImputationRun.class))).thenAnswer(invocation -> {
            ImputationRun run = invocation.getArgument(0);
            storedRun.set(run);
            return run;
        });

        ImputationReservationTransactionService service = new ImputationReservationTransactionService(
                datasets, versions, runs, users, new ObjectMapper());
        ImputationOptions options = ImputationOptions.parse(Map.of(
                "method", "nfcp_point_fill",
                "categoricalPolicy", "mode"));
        var first = service.reserve(17L, "owner@example.test", "client-run-key-001", options);
        var replay = service.reserve(17L, "owner@example.test", "client-run-key-001", options);

        assertTrue(first.created());
        assertTrue(first.processOwner());
        assertFalse(replay.created());
        assertTrue(replay.processOwner());
        assertEquals(first.run().getRunId(), replay.run().getRunId());
        assertEquals(2L, replay.run().getFencingToken());
        assertEquals(2, replay.run().getAttemptCount());
        assertEquals("RESERVED", replay.run().getState());
    }
}
