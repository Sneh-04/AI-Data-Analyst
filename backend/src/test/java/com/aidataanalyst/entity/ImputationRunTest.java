package com.aidataanalyst.entity;

import org.junit.jupiter.api.Test;

import java.time.Instant;
import java.util.Map;
import java.util.UUID;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertFalse;
import static org.junit.jupiter.api.Assertions.assertTrue;

class ImputationRunTest {

    @Test
    void recoversExpiredReservationWithANewFencingToken() {
        Instant createdAt = Instant.parse("2026-01-01T00:00:00Z");
        ImputationRun run = run(createdAt);

        assertTrue(run.recoverExpiredLease("worker-2", createdAt.plusSeconds(121)));

        assertEquals("RESERVED", run.getState());
        assertEquals(2L, run.getFencingToken());
        assertEquals(2, run.getAttemptCount());
        assertEquals("worker-2", run.getLeaseOwner());
    }

    @Test
    void returnsExpiredPublicationToRunningForAReplay() {
        Instant createdAt = Instant.parse("2026-01-01T00:00:00Z");
        ImputationRun run = run(createdAt);
        run.bindSource(null, "a".repeat(64), "b".repeat(64));
        run.markRunning();
        run.markPublishing();

        assertTrue(run.recoverExpiredLease("worker-2", createdAt.plusSeconds(121)));

        assertEquals("RUNNING", run.getState());
        assertEquals(2L, run.getFencingToken());
    }

    @Test
    void doesNotRecoverAnUnexpiredLease() {
        Instant createdAt = Instant.parse("2026-01-01T00:00:00Z");
        ImputationRun run = run(createdAt);

        assertFalse(run.recoverExpiredLease("worker-2", createdAt.plusSeconds(119)));
        assertEquals(1L, run.getFencingToken());
    }

    private ImputationRun run(Instant createdAt) {
        return new ImputationRun(
                UUID.randomUUID(),
                17L,
                "c".repeat(64),
                "d".repeat(64),
                "CURRENT_BASE",
                Map.of(),
                "worker-1",
                createdAt);
    }
}
