package com.aidataanalyst.service;

import org.junit.jupiter.api.Test;

import java.time.Duration;
import java.util.concurrent.CountDownLatch;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.Future;
import java.util.concurrent.TimeUnit;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertFalse;
import static org.junit.jupiter.api.Assertions.assertThrows;
import static org.junit.jupiter.api.Assertions.assertTrue;

class DatasetArtifactWriterRegistryTest {

    @Test
    void stopFencesNewWritersAndWaitsForExistingLeaseToClose() throws Exception {
        DatasetArtifactWriterRegistry registry = new DatasetArtifactWriterRegistry();
        DatasetArtifactWriterRegistry.WriterLease lease = registry.begin(17L);
        ExecutorService executor = Executors.newSingleThreadExecutor();
        CountDownLatch stopping = new CountDownLatch(1);
        try {
            Future<DatasetArtifactWriterRegistry.QuiesceReceipt> receipt = executor.submit(() -> {
                stopping.countDown();
                return registry.quiesceAndDrain(17L, Duration.ofSeconds(2));
            });
            assertTrue(stopping.await(1, TimeUnit.SECONDS));

            boolean fenced = false;
            long deadline = System.nanoTime() + TimeUnit.SECONDS.toNanos(1);
            while (!fenced && System.nanoTime() < deadline) {
                try (DatasetArtifactWriterRegistry.WriterLease ignored = registry.begin(17L)) {
                    Thread.yield();
                } catch (DatasetArtifactWriterRegistry.WriterFencedException exception) {
                    fenced = true;
                }
            }
            assertTrue(fenced, "stop must fence new writers while draining");
            lease.close();

            DatasetArtifactWriterRegistry.QuiesceReceipt result = receipt.get(1, TimeUnit.SECONDS);
            assertTrue(result.quiescedAndDrained());
            assertEquals(0, result.remainingWriters());
            assertThrows(
                    DatasetArtifactWriterRegistry.WriterFencedException.class,
                    () -> registry.begin(17L));
        } finally {
            lease.close();
            executor.shutdownNow();
        }
    }

    @Test
    void timeoutKeepsTheDatasetFencedUntilTheOutstandingWriterReleases() {
        DatasetArtifactWriterRegistry registry = new DatasetArtifactWriterRegistry();
        DatasetArtifactWriterRegistry.WriterLease lease = registry.begin(18L);

        DatasetArtifactWriterRegistry.QuiesceReceipt timedOut =
                registry.quiesceAndDrain(18L, Duration.ofMillis(1));

        assertFalse(timedOut.quiescedAndDrained());
        assertEquals(1, timedOut.remainingWriters());
        assertThrows(
                DatasetArtifactWriterRegistry.WriterFencedException.class,
                () -> registry.begin(18L));

        lease.close();
        DatasetArtifactWriterRegistry.QuiesceReceipt drained =
                registry.quiesceAndDrain(18L, Duration.ofMillis(1));
        assertTrue(drained.quiescedAndDrained());
        assertEquals(0, drained.remainingWriters());
    }
}
