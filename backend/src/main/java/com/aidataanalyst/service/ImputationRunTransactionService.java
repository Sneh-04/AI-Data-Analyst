package com.aidataanalyst.service;

import com.aidataanalyst.entity.Dataset;
import com.aidataanalyst.entity.DatasetVersion;
import com.aidataanalyst.entity.ImputationRun;
import com.aidataanalyst.entity.User;
import com.aidataanalyst.repository.DatasetRepository;
import com.aidataanalyst.repository.DatasetVersionRepository;
import com.aidataanalyst.repository.ImputationRunRepository;
import com.aidataanalyst.repository.UserRepository;
import org.springframework.http.HttpStatus;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;
import org.springframework.web.server.ResponseStatusException;

import java.io.IOException;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Map;
import java.util.UUID;

@Service
public class ImputationRunTransactionService {

    private final DatasetRepository datasetRepository;
    private final DatasetVersionRepository versionRepository;
    private final ImputationRunRepository runRepository;
    private final UserRepository userRepository;
    private final DatasetStorageService storageService;
    private final DatasetArtifactWriterRegistry writerRegistry;

    public ImputationRunTransactionService(
            DatasetRepository datasetRepository,
            DatasetVersionRepository versionRepository,
            ImputationRunRepository runRepository,
            UserRepository userRepository,
            DatasetStorageService storageService,
            DatasetArtifactWriterRegistry writerRegistry) {
        this.datasetRepository = datasetRepository;
        this.versionRepository = versionRepository;
        this.runRepository = runRepository;
        this.userRepository = userRepository;
        this.storageService = storageService;
        this.writerRegistry = writerRegistry;
    }

    @Transactional
    public ImputationRun startRunning(Long datasetId, String email, UUID runId, Long fencingToken) {
        Dataset dataset = requireActiveDataset(datasetId, email);
        ImputationRun run = requireRunForUpdate(runId, datasetId);
        verifyToken(run, fencingToken);
        if ("SOURCE_BOUND".equals(run.getState())) {
            run.markRunning();
            return runRepository.saveAndFlush(run);
        }
        if ("RUNNING".equals(run.getState())) {
            return run;
        }
        throw new ResponseStatusException(HttpStatus.CONFLICT, "IMPUTATION_RUN_NOT_RUNNABLE");
    }

    @Transactional
    public ImputationRun markNoChanges(
            Long datasetId,
            String email,
            UUID runId,
            Long fencingToken,
            Map<String, Object> resultMetadata) {
        requireActiveDataset(datasetId, email);
        ImputationRun run = requireRunForUpdate(runId, datasetId);
        verifyToken(run, fencingToken);
        addResultMetadata(run, resultMetadata);
        run.markNoChanges();
        return runRepository.saveAndFlush(run);
    }

    @Transactional
    public ImputationRun markPublishing(Long datasetId, String email, UUID runId, Long fencingToken) {
        requireActiveDataset(datasetId, email);
        ImputationRun run = requireRunForUpdate(runId, datasetId);
        verifyToken(run, fencingToken);
        run.markPublishing();
        return runRepository.saveAndFlush(run);
    }

    @Transactional
    public PublishedResult publish(
            Long datasetId,
            String email,
            UUID runId,
            Long fencingToken,
            List<String> columns,
            List<Map<String, Object>> records,
            byte[] outputBytes,
            String outputSha256,
            Map<String, Object> summary,
            Map<String, Object> resultMetadata) {
        User user = userRepository.findByEmailIgnoreCase(email)
                .orElseThrow(() -> new ResponseStatusException(HttpStatus.UNAUTHORIZED, "User is unavailable"));
        Dataset dataset = datasetRepository.findActiveOwnedByIdForUpdate(datasetId, user.getId())
                .orElseThrow(() -> new ResponseStatusException(HttpStatus.NOT_FOUND, "Dataset not found"));
        ImputationRun run = requireRunForUpdate(runId, datasetId);
        verifyToken(run, fencingToken);
        if (!"PUBLISHING".equals(run.getState())) {
            throw new ResponseStatusException(HttpStatus.CONFLICT, "IMPUTATION_RUN_NOT_PUBLISHING");
        }
        if (!storageService.sha256(outputBytes).equals(outputSha256)) {
            throw new ResponseStatusException(HttpStatus.BAD_GATEWAY, "IMPUTATION_OUTPUT_HASH_MISMATCH");
        }

        try (DatasetArtifactWriterRegistry.WriterLease ignored = writerRegistry.begin(datasetId)) {
            int nextVersion = versionRepository.findTopByDatasetIdOrderByVersionNumberDesc(datasetId)
                    .map(version -> version.getVersionNumber() + 1)
                    .orElse(1);
            String base = "imputations/" + datasetId + "/" + runId + "/";
            String stagingPath = base + "output-" + fencingToken + ".staging.csv";
            String artifactPath = base + "result-v" + nextVersion + ".csv";
            storageService.delete(stagingPath);
            storageService.delete(artifactPath);
            storageService.storeAtomically(stagingPath, outputBytes);
            storageService.publishStaged(stagingPath, artifactPath);
            addResultMetadata(run, resultMetadata);
            Map<String, Object> operationParams = new LinkedHashMap<>(run.getEffectiveSettings());
            operationParams.put("sourceArtifactSha256", run.getSourceArtifactSha256());
            Map<String, Object> diffSummary = new LinkedHashMap<>(summary);
            DatasetVersion version = versionRepository.saveAndFlush(new DatasetVersion(
                    datasetId,
                    nextVersion,
                    artifactPath,
                    "imputation:nfcp_point_fill_v1",
                    operationParams,
                    diffSummary,
                    user.getId()));
            run.markCompleted(nextVersion, outputSha256, artifactPath);
            runRepository.saveAndFlush(run);
            return new PublishedResult(version.getVersionNumber(), artifactPath, outputSha256);
        } catch (DatasetArtifactWriterRegistry.WriterFencedException exception) {
            throw new ResponseStatusException(HttpStatus.NOT_FOUND, "Dataset not found", exception);
        } catch (IOException exception) {
            throw new ResponseStatusException(HttpStatus.INTERNAL_SERVER_ERROR, "IMPUTATION_OUTPUT_PUBLICATION_FAILED");
        }
    }

    @Transactional
    public void fail(Long datasetId, UUID runId, Long fencingToken, String code, boolean retryable) {
        ImputationRun run = requireRunForUpdate(runId, datasetId);
        if (!run.getFencingToken().equals(fencingToken)
                || List.of("COMPLETED", "NO_CHANGES", "FAILED", "CANCELLED").contains(run.getState())) {
            return;
        }
        if (retryable && run.getAttemptCount() < 3) {
            run.markRetryable(code);
        } else {
            run.markFailed(code, false);
        }
        runRepository.saveAndFlush(run);
    }

    @Transactional(readOnly = true)
    public ImputationRun find(Long datasetId, UUID runId) {
        return runRepository.findByRunIdAndDatasetId(runId, datasetId)
                .orElseThrow(() -> new ResponseStatusException(HttpStatus.NOT_FOUND, "Imputation run not found"));
    }

    private Dataset requireActiveDataset(Long datasetId, String email) {
        User user = userRepository.findByEmailIgnoreCase(email)
                .orElseThrow(() -> new ResponseStatusException(HttpStatus.UNAUTHORIZED, "User is unavailable"));
        return datasetRepository.findActiveOwnedByIdForUpdate(datasetId, user.getId())
                .orElseThrow(() -> new ResponseStatusException(HttpStatus.NOT_FOUND, "Dataset not found"));
    }

    private ImputationRun requireRunForUpdate(UUID runId, Long datasetId) {
        return runRepository.findByRunIdAndDatasetIdForUpdate(runId, datasetId)
                .orElseThrow(() -> new ResponseStatusException(HttpStatus.NOT_FOUND, "Imputation run not found"));
    }

    private void verifyToken(ImputationRun run, Long fencingToken) {
        if (!run.getFencingToken().equals(fencingToken)) {
            throw new ResponseStatusException(HttpStatus.CONFLICT, "IMPUTATION_RUN_FENCED");
        }
    }

    private void addResultMetadata(ImputationRun run, Map<String, Object> resultMetadata) {
        resultMetadata.forEach(run::addEffectiveSetting);
    }

    public record PublishedResult(Integer versionNumber, String artifactPath, String outputSha256) {
    }
}
