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
import com.fasterxml.jackson.databind.SerializationFeature;
import org.springframework.http.HttpStatus;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;
import org.springframework.web.server.ResponseStatusException;

import java.io.IOException;
import java.nio.charset.StandardCharsets;
import java.security.MessageDigest;
import java.security.NoSuchAlgorithmException;
import java.sql.Timestamp;
import java.time.Instant;
import java.util.LinkedHashMap;
import java.util.Map;
import java.util.TreeMap;
import java.util.UUID;

@Service
public class ImputationReservationTransactionService {

    private final DatasetRepository datasetRepository;
    private final DatasetVersionRepository versionRepository;
    private final ImputationRunRepository runRepository;
    private final UserRepository userRepository;
    private final ObjectMapper objectMapper;

    public ImputationReservationTransactionService(
            DatasetRepository datasetRepository,
            DatasetVersionRepository versionRepository,
            ImputationRunRepository runRepository,
            UserRepository userRepository,
            ObjectMapper objectMapper) {
        this.datasetRepository = datasetRepository;
        this.versionRepository = versionRepository;
        this.runRepository = runRepository;
        this.userRepository = userRepository;
        this.objectMapper = objectMapper.copy()
                .enable(SerializationFeature.ORDER_MAP_ENTRIES_BY_KEYS);
    }

    @Transactional
    public Reservation reserve(
            Long datasetId,
            String email,
            String idempotencyKey,
            ImputationOptions options) {
        User user = userRepository.findByEmailIgnoreCase(email)
                .orElseThrow(() -> new ResponseStatusException(HttpStatus.UNAUTHORIZED, "User is unavailable"));
        Dataset dataset = datasetRepository.findActiveOwnedByIdForUpdate(datasetId, user.getId())
                .orElseThrow(() -> new ResponseStatusException(HttpStatus.NOT_FOUND, "Dataset not found"));
        String sourceSelector = options.versionNumber() == null
                ? "CURRENT_BASE"
                : "VERSION:" + options.versionNumber();
        if (options.versionNumber() != null
                && versionRepository.findByDatasetIdAndVersionNumber(datasetId, options.versionNumber()).isEmpty()) {
            throw new ResponseStatusException(HttpStatus.NOT_FOUND, "Dataset version not found");
        }

        String idempotencyDigest = sha256(idempotencyKey);
        String preliminaryFingerprint = preliminaryFingerprint(datasetId, sourceSelector, options);
        ImputationRun existing = runRepository
                .findByDatasetIdAndIdempotencyKeyDigest(datasetId, idempotencyDigest)
                .orElse(null);
        Instant databaseNow = databaseNow();
        if (existing != null) {
            if (!existing.getPreliminaryFingerprint().equals(preliminaryFingerprint)) {
                throw new ResponseStatusException(HttpStatus.CONFLICT, "IDEMPOTENCY_KEY_CONFLICT");
            }
            if ("RETRYABLE".equals(existing.getState())) {
                if (existing.getAttemptCount() >= 3) {
                    existing.markFailed("ATTEMPT_LIMIT_REACHED", false);
                    return new Reservation(existing, false, false);
                }
                existing.claimReplay(UUID.randomUUID().toString(), databaseNow);
                runRepository.saveAndFlush(existing);
                return new Reservation(existing, false, true);
            }
            if (existing.getLeaseExpiresAt() != null
                    && !existing.getLeaseExpiresAt().isAfter(databaseNow)
                    && existing.getAttemptCount() >= 3) {
                existing.markFailed("LEASE_EXPIRED", false);
                runRepository.saveAndFlush(existing);
                return new Reservation(existing, false, false);
            }
            if (existing.recoverExpiredLease(UUID.randomUUID().toString(), databaseNow)) {
                runRepository.saveAndFlush(existing);
                return new Reservation(existing, false, true);
            }
            return new Reservation(existing, false, false);
        }

        Map<String, Object> effectiveSettings = new LinkedHashMap<>(options.effectiveSettings());
        effectiveSettings.put("sourceSelector", sourceSelector);
        effectiveSettings.put("fingerprintSchemaVersion", "imputation-fingerprint-v1");
        ImputationRun run = new ImputationRun(
                UUID.randomUUID(),
                datasetId,
                idempotencyDigest,
                preliminaryFingerprint,
                sourceSelector,
                effectiveSettings,
                UUID.randomUUID().toString(),
                databaseNow);
        runRepository.saveAndFlush(run);
        return new Reservation(run, true, true);
    }

    public String executionFingerprint(String preliminaryFingerprint, String sourceSha256) {
        return sha256(canonicalJson(Map.of(
                "schemaVersion", "imputation-execution-fingerprint-v1",
                "preliminaryFingerprint", preliminaryFingerprint,
                "sourceArtifactSha256", sourceSha256)));
    }

    private String preliminaryFingerprint(Long datasetId, String selector, ImputationOptions options) {
        Map<String, Object> values = new TreeMap<>();
        values.put("fingerprintSchemaVersion", "imputation-fingerprint-v1");
        values.put("datasetId", datasetId);
        values.put("sourceSelector", selector);
        values.put("effectiveSettings", options.effectiveSettings());
        return sha256(canonicalJson(values));
    }

    private byte[] canonicalJson(Object value) {
        try {
            return objectMapper.writeValueAsBytes(value);
        } catch (IOException exception) {
            throw new IllegalStateException("Unable to serialize imputation fingerprint", exception);
        }
    }

    private Instant databaseNow() {
        Timestamp timestamp = runRepository.databaseNow();
        if (timestamp == null) {
            throw new ResponseStatusException(HttpStatus.SERVICE_UNAVAILABLE, "RUN_STORE_UNAVAILABLE");
        }
        return timestamp.toInstant();
    }

    private String sha256(String value) {
        return sha256(value.getBytes(StandardCharsets.UTF_8));
    }

    private String sha256(byte[] value) {
        try {
            return java.util.HexFormat.of().formatHex(MessageDigest.getInstance("SHA-256").digest(value));
        } catch (NoSuchAlgorithmException exception) {
            throw new IllegalStateException("SHA-256 is unavailable", exception);
        }
    }

    public record Reservation(ImputationRun run, boolean created, boolean processOwner) {
    }
}
