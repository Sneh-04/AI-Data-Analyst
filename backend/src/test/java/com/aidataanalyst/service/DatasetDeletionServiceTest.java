package com.aidataanalyst.service;

import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.io.TempDir;
import org.springframework.http.HttpStatus;
import org.springframework.web.server.ResponseStatusException;

import java.nio.file.Files;
import java.nio.file.Path;
import java.time.Instant;
import java.util.List;

import static org.junit.jupiter.api.Assertions.assertFalse;
import static org.junit.jupiter.api.Assertions.assertThrows;
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertTrue;
import static org.mockito.Mockito.mock;
import static org.mockito.Mockito.verify;
import static org.mockito.Mockito.never;
import static org.mockito.Mockito.times;
import static org.mockito.Mockito.when;

class DatasetDeletionServiceTest {

    @TempDir
    Path storageRoot;

    @Test
    void deletesOriginalVersionAndReportFilesBeforeCompletingDatabaseDeletion() throws Exception {
        DatasetDeletionTransactionService transactionService =
                mock(DatasetDeletionTransactionService.class);
        DatasetDeletionTransactionService.DeletionPlan plan =
                new DatasetDeletionTransactionService.DeletionPlan(
                        91L, 17L, List.of("original.csv", "dataset-17-version-1.csv", "reports/report.pdf"));
        when(transactionService.prepare(17L, "owner@example.test")).thenReturn(plan);
        for (String relativePath : plan.storagePaths()) {
            Path file = storageRoot.resolve(relativePath);
            Files.createDirectories(file.getParent());
            Files.writeString(file, "sensitive data");
        }
        Path orphanImputation = storageRoot.resolve("imputations/17/run/output.stage");
        Path orphanReport = storageRoot.resolve("reports/17/orphan.pdf");
        Path orphanVersion = storageRoot.resolve("dataset-17-version-orphan.csv");
        Path otherDatasetVersion = storageRoot.resolve("dataset-170-version-1.csv");
        Files.createDirectories(orphanImputation.getParent());
        Files.createDirectories(orphanReport.getParent());
        Files.writeString(orphanImputation, "sensitive imputation output");
        Files.writeString(orphanReport, "sensitive report");
        Files.writeString(orphanVersion, "orphan version");
        Files.writeString(otherDatasetVersion, "another dataset");
        DatasetDeletionService service = service(transactionService);

        service.delete(17L, "owner@example.test");

        for (String relativePath : plan.storagePaths()) {
            assertFalse(Files.exists(storageRoot.resolve(relativePath)));
        }
        assertFalse(Files.exists(orphanImputation));
        assertFalse(Files.exists(orphanReport));
        assertFalse(Files.exists(orphanVersion));
        assertTrue(Files.exists(otherDatasetVersion));
        verify(transactionService).complete(plan);
    }

    @Test
    void keepsDeletionRetryableAndReportsFailureWhenAStoragePathIsInvalid() {
        DatasetDeletionTransactionService transactionService =
                mock(DatasetDeletionTransactionService.class);
        DatasetDeletionTransactionService.DeletionPlan plan =
                new DatasetDeletionTransactionService.DeletionPlan(92L, 18L, List.of("../outside.csv"));
        when(transactionService.prepare(18L, "owner@example.test")).thenReturn(plan);
        DatasetDeletionService service = service(transactionService);

        ResponseStatusException exception = assertThrows(
                ResponseStatusException.class,
                () -> service.delete(18L, "owner@example.test"));

        assertEquals(HttpStatus.INTERNAL_SERVER_ERROR, exception.getStatusCode());
        verify(transactionService).markFailed(92L);
    }

    @Test
    void repeatedDeletionOfACompletedDatasetReturnsNotFound() {
        DatasetDeletionTransactionService transactionService =
                mock(DatasetDeletionTransactionService.class);
        when(transactionService.prepare(19L, "owner@example.test"))
                .thenThrow(new ResponseStatusException(HttpStatus.NOT_FOUND, "Dataset not found"));
        DatasetDeletionService service = service(transactionService);

        ResponseStatusException exception = assertThrows(
                ResponseStatusException.class,
                () -> service.delete(19L, "owner@example.test"));

        assertEquals(HttpStatus.NOT_FOUND, exception.getStatusCode());
        verify(transactionService).prepare(19L, "owner@example.test");
    }

    @Test
    void preservesPendingDeletionWhenFinalSweepCannotBeVerifiedAndAllowsRetry() throws Exception {
        DatasetDeletionTransactionService transactionService =
                mock(DatasetDeletionTransactionService.class);
        DatasetDeletionTransactionService.DeletionPlan plan =
                new DatasetDeletionTransactionService.DeletionPlan(93L, 19L, List.of());
        when(transactionService.prepare(19L, "owner@example.test")).thenReturn(plan);
        Path outside = Files.createDirectory(storageRoot.resolve("outside"));
        Path imputationRoot = Files.createDirectories(storageRoot.resolve("imputations"));
        Path datasetArtifacts = imputationRoot.resolve("19");
        Files.createSymbolicLink(datasetArtifacts, outside);
        DatasetDeletionService service = service(transactionService);

        assertThrows(
                ResponseStatusException.class,
                () -> service.delete(19L, "owner@example.test"));
        verify(transactionService).markFailed(93L);
        verify(transactionService, never()).complete(plan);

        Files.delete(datasetArtifacts);
        service.delete(19L, "owner@example.test");

        verify(transactionService, times(1)).complete(plan);
    }

    @Test
    void doesNotDeleteArtifactsWhenNoAuthoritativeSupervisorIsConfigured() throws Exception {
        DatasetDeletionTransactionService transactionService =
                mock(DatasetDeletionTransactionService.class);
        DatasetDeletionTransactionService.DeletionPlan plan =
                new DatasetDeletionTransactionService.DeletionPlan(94L, 20L, List.of("original.csv"));
        when(transactionService.prepare(20L, "owner@example.test")).thenReturn(plan);
        Path sourceFile = storageRoot.resolve("original.csv");
        Files.writeString(sourceFile, "source data");
        DatasetDeletionService service = new DatasetDeletionService(
                transactionService, new DatasetStorageService(storageRoot.toString()));

        ResponseStatusException exception = assertThrows(
                ResponseStatusException.class,
                () -> service.delete(20L, "owner@example.test"));

        assertEquals(HttpStatus.SERVICE_UNAVAILABLE, exception.getStatusCode());
        assertTrue(Files.exists(sourceFile));
        verify(transactionService).markFailed(94L);
        verify(transactionService, never()).complete(plan);
    }

    @Test
    void doesNotDeleteArtifactsWhenSupervisorReceiptDoesNotProveTermination() throws Exception {
        DatasetDeletionTransactionService transactionService =
                mock(DatasetDeletionTransactionService.class);
        DatasetDeletionTransactionService.DeletionPlan plan =
                new DatasetDeletionTransactionService.DeletionPlan(95L, 21L, List.of("original.csv"));
        when(transactionService.prepare(21L, "owner@example.test")).thenReturn(plan);
        Path sourceFile = storageRoot.resolve("original.csv");
        Files.writeString(sourceFile, "source data");
        DatasetDeletionService service = new DatasetDeletionService(
                transactionService,
                new DatasetStorageService(storageRoot.toString()),
                new DatasetArtifactWriterRegistry(),
                (datasetId, timeout) -> new DatasetArtifactWorkerSupervisor.StopReapReceipt(
                        datasetId,
                        "test-inventory",
                        "incomplete-test-evidence",
                        true,
                        true,
                        2,
                        1,
                        1,
                        Instant.now()));

        ResponseStatusException exception = assertThrows(
                ResponseStatusException.class,
                () -> service.delete(21L, "owner@example.test"));

        assertEquals(HttpStatus.SERVICE_UNAVAILABLE, exception.getStatusCode());
        assertTrue(Files.exists(sourceFile));
        verify(transactionService).markFailed(95L);
        verify(transactionService, never()).complete(plan);
    }

    private DatasetDeletionService service(DatasetDeletionTransactionService transactionService) {
        return new DatasetDeletionService(
                transactionService,
                new DatasetStorageService(storageRoot.toString()),
                new DatasetArtifactWriterRegistry(),
                (datasetId, timeout) -> new DatasetArtifactWorkerSupervisor.StopReapReceipt(
                        datasetId,
                        "test-inventory",
                        "synthetic-test-evidence",
                        true,
                        true,
                        0,
                        0,
                        0,
                        Instant.now()));
    }
}
