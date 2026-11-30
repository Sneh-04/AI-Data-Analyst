package com.aidataanalyst.service;

import com.aidataanalyst.entity.Dataset;
import com.aidataanalyst.entity.DatasetVersion;
import com.aidataanalyst.entity.ImputationRun;
import com.aidataanalyst.entity.ImputationSourceSnapshot;
import com.aidataanalyst.entity.User;
import com.aidataanalyst.repository.DatasetRepository;
import com.aidataanalyst.repository.DatasetVersionRepository;
import com.aidataanalyst.repository.ImputationRunRepository;
import com.aidataanalyst.repository.ImputationSourceSnapshotRepository;
import com.aidataanalyst.repository.UserRepository;
import com.fasterxml.jackson.databind.ObjectMapper;
import org.springframework.http.HttpStatus;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;
import org.springframework.web.server.ResponseStatusException;

import java.io.IOException;
import java.nio.file.Path;
import java.util.LinkedHashMap;
import java.util.Map;
import java.util.UUID;

@Service
public class ImputationSourceCaptureTransactionService {

    private final DatasetRepository datasetRepository;
    private final DatasetVersionRepository versionRepository;
    private final ImputationRunRepository runRepository;
    private final ImputationSourceSnapshotRepository snapshotRepository;
    private final UserRepository userRepository;
    private final DatasetStorageService storageService;
    private final DatasetArtifactWriterRegistry writerRegistry;
    private final ImputationReservationTransactionService reservationService;
    private final ObjectMapper objectMapper;

    public ImputationSourceCaptureTransactionService(
            DatasetRepository datasetRepository,
            DatasetVersionRepository versionRepository,
            ImputationRunRepository runRepository,
            ImputationSourceSnapshotRepository snapshotRepository,
            UserRepository userRepository,
            DatasetStorageService storageService,
            DatasetArtifactWriterRegistry writerRegistry,
            ImputationReservationTransactionService reservationService,
            ObjectMapper objectMapper) {
        this.datasetRepository = datasetRepository;
        this.versionRepository = versionRepository;
        this.runRepository = runRepository;
        this.snapshotRepository = snapshotRepository;
        this.userRepository = userRepository;
        this.storageService = storageService;
        this.writerRegistry = writerRegistry;
        this.reservationService = reservationService;
        this.objectMapper = objectMapper;
    }

    @Transactional
    public CaptureResult captureOrReuse(Long datasetId, String email, UUID runId) {
        User user = userRepository.findByEmailIgnoreCase(email)
                .orElseThrow(() -> new ResponseStatusException(HttpStatus.UNAUTHORIZED, "User is unavailable"));
        Dataset dataset = datasetRepository.findActiveOwnedByIdForUpdate(datasetId, user.getId())
                .orElseThrow(() -> new ResponseStatusException(HttpStatus.NOT_FOUND, "Dataset not found"));
        ImputationRun run = runRepository.findByRunIdAndDatasetIdForUpdate(runId, datasetId)
                .orElseThrow(() -> new ResponseStatusException(HttpStatus.NOT_FOUND, "Imputation run not found"));

        ImputationSourceSnapshot bound = snapshotRepository.findByRunId(runId).orElse(null);
        if (bound != null) {
            if (!bound.getSourceArtifactSha256().equals(run.getSourceArtifactSha256())
                    || !"SOURCE_BOUND".equals(run.getState()) && !"RUNNING".equals(run.getState())) {
                return fail(run, "SOURCE_SNAPSHOT_INVALID");
            }
            return new CaptureResult(
                    bound.getArtifactPath(),
                    bound.getSourceArtifactSha256(),
                    bound.getSourceVersionNumber(),
                    dataset.getOriginalUploadedFileSha256(),
                    null);
        }
        if (!"RESERVED".equals(run.getState())) {
            return fail(run, "SOURCE_CAPTURE_INCOMPLETE");
        }

        String sourcePath;
        Integer sourceVersionNumber = null;
        if ("CURRENT_BASE".equals(run.getSourceSelector())) {
            sourcePath = dataset.getStoragePath();
        } else if (run.getSourceSelector().startsWith("VERSION:")) {
            try {
                sourceVersionNumber = Integer.parseInt(run.getSourceSelector().substring("VERSION:".length()));
            } catch (NumberFormatException exception) {
                return fail(run, "SOURCE_VERSION_INVALID");
            }
            DatasetVersion version = versionRepository
                    .findByDatasetIdAndVersionNumber(datasetId, sourceVersionNumber)
                    .orElse(null);
            if (version == null) {
                return fail(run, "SOURCE_VERSION_UNAVAILABLE");
            }
            sourcePath = version.getStoragePath();
        } else {
            return fail(run, "SOURCE_SELECTOR_INVALID");
        }

        String extension = Path.of(sourcePath).getFileName().toString();
        int extensionIndex = extension.lastIndexOf('.');
        extension = extensionIndex < 0 ? ".csv" : extension.substring(extensionIndex);
        String artifactPath = "imputations/" + datasetId + "/" + runId + "/source" + extension;
        String manifestPath = "imputations/" + datasetId + "/" + runId + "/source.manifest.json";
        try (DatasetArtifactWriterRegistry.WriterLease ignored = writerRegistry.begin(datasetId)) {
            byte[] sourceBytes;
            boolean artifactExists = storageService.exists(artifactPath);
            boolean manifestExists = storageService.exists(manifestPath);
            if (artifactExists && manifestExists) {
                byte[] existingBytes = storageService.readArtifactBytes(artifactPath);
                Map<String, Object> manifest = readManifest(manifestPath);
                String existingHash = storageService.sha256(existingBytes);
                if (!runId.toString().equals(manifest.get("runId"))
                        || !run.getPreliminaryFingerprint().equals(manifest.get("preliminaryFingerprint"))
                        || !run.getSourceSelector().equals(manifest.get("sourceSelector"))
                        || !existingHash.equals(manifest.get("sourceArtifactSha256"))
                        || !artifactPath.equals(manifest.get("artifactPath"))) {
                    return fail(run, "SOURCE_CAPTURE_INCOMPLETE");
                }
                sourceBytes = existingBytes;
                Object savedVersion = manifest.get("sourceVersionNumber");
                sourceVersionNumber = savedVersion instanceof Number number ? number.intValue() : null;
            } else {
                if (artifactExists || manifestExists) {
                    storageService.delete(artifactPath);
                    storageService.delete(manifestPath);
                }
                sourceBytes = storageService.readArtifactBytes(sourcePath);
                String sourceHash = storageService.sha256(sourceBytes);
                storageService.storeAtomically(artifactPath, sourceBytes);
                byte[] copiedBytes = storageService.readArtifactBytes(artifactPath);
                if (!sourceHash.equals(storageService.sha256(copiedBytes))) {
                    return fail(run, "SOURCE_CAPTURE_INCOMPLETE");
                }
                Map<String, Object> manifest = new LinkedHashMap<>();
                manifest.put("runId", runId.toString());
                manifest.put("preliminaryFingerprint", run.getPreliminaryFingerprint());
                manifest.put("sourceSelector", run.getSourceSelector());
                manifest.put("sourceVersionNumber", sourceVersionNumber);
                manifest.put("artifactPath", artifactPath);
                manifest.put("sourceArtifactSha256", sourceHash);
                storageService.storeAtomically(manifestPath, objectMapper.writeValueAsBytes(manifest));
                sourceBytes = copiedBytes;
            }

            String sourceHash = storageService.sha256(sourceBytes);
            String executionFingerprint =
                    reservationService.executionFingerprint(run.getPreliminaryFingerprint(), sourceHash);
            snapshotRepository.saveAndFlush(new ImputationSourceSnapshot(
                    UUID.randomUUID(),
                    runId,
                    datasetId,
                    artifactPath,
                    sourceHash,
                    sourceVersionNumber));
            run.bindSource(sourceVersionNumber, sourceHash, executionFingerprint);
            run.addEffectiveSetting("sourceArtifactSha256", sourceHash);
            run.addEffectiveSetting("sourceVersionNumber", sourceVersionNumber);
            run.addEffectiveSetting(
                    "originalUploadedFileSha256",
                    dataset.getOriginalUploadedFileSha256());
            runRepository.saveAndFlush(run);
            return new CaptureResult(
                    artifactPath,
                    sourceHash,
                    sourceVersionNumber,
                    dataset.getOriginalUploadedFileSha256(),
                    null);
        } catch (DatasetArtifactWriterRegistry.WriterFencedException exception) {
            return fail(run, "DATASET_DELETION");
        } catch (DatasetSizeLimitException exception) {
            return fail(run, "INPUT_LIMIT_EXCEEDED");
        } catch (IOException exception) {
            return fail(run, "SOURCE_CAPTURE_INCOMPLETE");
        }
    }

    private Map<String, Object> readManifest(String manifestPath) throws IOException {
        if (!storageService.exists(manifestPath)) {
            throw new IOException("Source manifest is unavailable");
        }
        return objectMapper.readValue(
                storageService.readArtifactBytes(manifestPath),
                objectMapper.getTypeFactory().constructMapType(Map.class, String.class, Object.class));
    }

    private CaptureResult fail(ImputationRun run, String code) {
        if (SetStates.NONTERMINAL.contains(run.getState())) {
            run.markFailed(code, false);
            runRepository.saveAndFlush(run);
        }
        return new CaptureResult(null, null, null, null, code);
    }

    public record CaptureResult(
            String artifactPath,
            String sourceArtifactSha256,
            Integer sourceVersionNumber,
            String originalUploadedFileSha256,
            String failureCode) {
        public boolean failed() {
            return failureCode != null;
        }
    }

    private static final class SetStates {
        private static final java.util.Set<String> NONTERMINAL = java.util.Set.of(
                "RESERVED", "SOURCE_BOUND", "RUNNING", "PUBLISHING", "RETRYABLE");
    }
}
