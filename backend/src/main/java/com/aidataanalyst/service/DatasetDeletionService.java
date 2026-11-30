package com.aidataanalyst.service;

import org.springframework.http.HttpStatus;
import org.springframework.stereotype.Service;
import org.springframework.web.server.ResponseStatusException;
import org.springframework.beans.factory.annotation.Autowired;

import java.io.IOException;
import java.time.Duration;

@Service
public class DatasetDeletionService {

    private final DatasetDeletionTransactionService transactionService;
    private final DatasetStorageService storageService;
    private final DatasetArtifactWriterRegistry writerRegistry;
    private final DatasetArtifactWorkerSupervisor workerSupervisor;

    public DatasetDeletionService(
            DatasetDeletionTransactionService transactionService,
            DatasetStorageService storageService) {
        this(transactionService, storageService, new DatasetArtifactWriterRegistry(),
                DatasetArtifactWorkerSupervisor.unavailable());
    }

    public DatasetDeletionService(
            DatasetDeletionTransactionService transactionService,
            DatasetStorageService storageService,
            DatasetArtifactWriterRegistry writerRegistry) {
        this(transactionService, storageService, writerRegistry,
                DatasetArtifactWorkerSupervisor.unavailable());
    }

    @Autowired
    public DatasetDeletionService(
            DatasetDeletionTransactionService transactionService,
            DatasetStorageService storageService,
            DatasetArtifactWriterRegistry writerRegistry,
            DatasetArtifactWorkerSupervisor workerSupervisor) {
        this.transactionService = transactionService;
        this.storageService = storageService;
        this.writerRegistry = writerRegistry;
        this.workerSupervisor = workerSupervisor;
    }

    public void delete(Long datasetId, String email) {
        DatasetDeletionTransactionService.DeletionPlan plan = transactionService.prepare(datasetId, email);

        DatasetArtifactWorkerSupervisor.StopReapReceipt stopReapReceipt;
        try {
            stopReapReceipt = workerSupervisor.stopAndReap(datasetId, Duration.ofSeconds(30));
        } catch (DatasetArtifactWorkerSupervisor.StopReapException exception) {
            transactionService.markFailed(plan.jobId());
            throw new ResponseStatusException(
                    HttpStatus.SERVICE_UNAVAILABLE,
                    "Dataset deletion is pending because writer termination could not be verified.");
        }
        if (stopReapReceipt == null || !stopReapReceipt.provesTerminationFor(datasetId)) {
            transactionService.markFailed(plan.jobId());
            throw new ResponseStatusException(
                    HttpStatus.SERVICE_UNAVAILABLE,
                    "Dataset deletion is pending because writer termination could not be verified.");
        }

        IOException deletionFailure = null;
        DatasetArtifactWriterRegistry.QuiesceReceipt quiesceReceipt =
                writerRegistry.quiesceAndDrain(datasetId, Duration.ofSeconds(30));
        if (!quiesceReceipt.quiescedAndDrained()) {
            transactionService.markFailed(plan.jobId());
            throw new ResponseStatusException(
                    HttpStatus.SERVICE_UNAVAILABLE,
                    "Dataset deletion is pending because artifact writers could not be quiesced.");
        }
        try (quiesceReceipt) {
            for (String storagePath : plan.storagePaths()) {
                try {
                    storageService.delete(storagePath);
                } catch (IOException exception) {
                    if (deletionFailure == null) {
                        deletionFailure = new IOException("One or more dataset files could not be deleted");
                    }
                    deletionFailure.addSuppressed(exception);
                }
            }
            try {
                storageService.sweepDatasetArtifacts(datasetId);
            } catch (IOException exception) {
                if (deletionFailure == null) {
                    deletionFailure = new IOException("One or more dataset files could not be deleted");
                }
                deletionFailure.addSuppressed(exception);
            }
            if (deletionFailure != null) {
                transactionService.markFailed(plan.jobId());
                throw new ResponseStatusException(
                        HttpStatus.INTERNAL_SERVER_ERROR,
                        "Dataset deletion is incomplete. Retry the delete request to continue.",
                        deletionFailure);
            }

            transactionService.complete(plan);
        }
    }
}
