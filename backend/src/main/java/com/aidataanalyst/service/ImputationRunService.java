package com.aidataanalyst.service;

import com.aidataanalyst.dto.ImputationOptions;
import com.aidataanalyst.entity.Dataset;
import com.aidataanalyst.entity.ImputationRun;
import com.aidataanalyst.entity.User;
import com.aidataanalyst.repository.DatasetRepository;
import com.aidataanalyst.repository.ImputationRunRepository;
import com.aidataanalyst.repository.UserRepository;
import com.fasterxml.jackson.databind.ObjectMapper;
import org.springframework.dao.DataAccessException;
import org.springframework.http.HttpHeaders;
import org.springframework.http.HttpStatus;
import org.springframework.http.HttpStatusCode;
import org.springframework.http.MediaType;
import org.springframework.http.ResponseEntity;
import org.springframework.stereotype.Service;
import org.springframework.transaction.TransactionException;
import org.springframework.web.server.ResponseStatusException;

import java.io.IOException;
import java.math.BigDecimal;
import java.nio.charset.StandardCharsets;
import java.util.ArrayList;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Map;
import java.util.Objects;
import java.util.UUID;
import java.util.regex.Pattern;

@Service
public class ImputationRunService {

    private static final int MAX_PUBLIC_RESPONSE_JSON_BYTES = 262_144;
    private static final int MAX_PREVIEW_JSON_BYTES = 65_536;
    private static final int MAX_PREVIEW_ROWS = 20;
    private static final int MAX_PREVIEW_COLUMNS = 20;
    private static final Pattern SAFE_CODE = Pattern.compile("[A-Z0-9_]{1,64}");

    private final ImputationReservationTransactionService reservationService;
    private final ImputationSourceCaptureTransactionService sourceCaptureService;
    private final ImputationRunTransactionService runTransactionService;
    private final ImputationRunRepository runRepository;
    private final DatasetRepository datasetRepository;
    private final UserRepository userRepository;
    private final DatasetStorageService storageService;
    private final MlServiceClient mlServiceClient;
    private final ObjectMapper objectMapper;

    public ImputationRunService(
            ImputationReservationTransactionService reservationService,
            ImputationSourceCaptureTransactionService sourceCaptureService,
            ImputationRunTransactionService runTransactionService,
            ImputationRunRepository runRepository,
            DatasetRepository datasetRepository,
            UserRepository userRepository,
            DatasetStorageService storageService,
            MlServiceClient mlServiceClient,
            ObjectMapper objectMapper) {
        this.reservationService = reservationService;
        this.sourceCaptureService = sourceCaptureService;
        this.runTransactionService = runTransactionService;
        this.runRepository = runRepository;
        this.datasetRepository = datasetRepository;
        this.userRepository = userRepository;
        this.storageService = storageService;
        this.mlServiceClient = mlServiceClient;
        this.objectMapper = objectMapper;
    }

    public ResponseEntity<byte[]> start(Long datasetId, String email, String idempotencyKey,
                                        Map<String, Object> rawRequest) {
        ImputationOptions options;
        try {
            options = ImputationOptions.parse(rawRequest);
            validateIdempotencyKey(idempotencyKey);
        } catch (ResponseStatusException exception) {
            return error(exception.getStatusCode(), safeCode(exception.getReason()));
        }

        ImputationReservationTransactionService.Reservation reservation;
        try {
            reservation = reservationService.reserve(datasetId, email, idempotencyKey, options);
        } catch (ResponseStatusException exception) {
            return error(exception.getStatusCode(), safeCode(exception.getReason()));
        } catch (DataAccessException | TransactionException exception) {
            return error(HttpStatus.SERVICE_UNAVAILABLE, "RUN_STORE_UNAVAILABLE");
        }

        ImputationRun run = reservation.run();
        if (!reservation.processOwner()) {
            return existingRunResponse(datasetId, run, options.includePreview());
        }
        Long fencingToken = run.getFencingToken();

        try {
            ImputationSourceCaptureTransactionService.CaptureResult captured =
                    sourceCaptureService.captureOrReuse(datasetId, email, run.getRunId());
            if (captured.failed()) {
                return error(codeStatus(captured.failureCode()), captured.failureCode());
            }
            DatasetStorageService.StoredDataset stored = storageService.readStoredDatasetForAnalysisFromPath(
                    captured.artifactPath(), captured.sourceVersionNumber());
            if (!stored.sha256().equals(captured.sourceArtifactSha256())) {
                runTransactionService.fail(datasetId, run.getRunId(), fencingToken,
                        "SOURCE_SNAPSHOT_INVALID", false);
                return error(HttpStatus.BAD_GATEWAY, "SOURCE_SNAPSHOT_INVALID");
            }
            if (!responseEnvelopeFits(run, stored.table().columns(), captured)) {
                runTransactionService.fail(datasetId, run.getRunId(), fencingToken,
                        "RESPONSE_ENVELOPE_TOO_LARGE", false);
                return error(HttpStatus.UNPROCESSABLE_ENTITY, "RESPONSE_ENVELOPE_TOO_LARGE");
            }

            run = runTransactionService.startRunning(
                    datasetId, email, run.getRunId(), fencingToken);
            Map<String, Object> mlRequest = buildMlRequest(options, captured, stored);
            Map<String, Object> mlResult;
            try {
                mlResult = mlServiceClient.imputeDataset(mlRequest);
            } catch (ResponseStatusException exception) {
                String code = safeCode(exception.getReason());
                boolean retryable = exception.getStatusCode().value() == 502
                        && "IMPUTATION_TRANSPORT_FAILED".equals(code)
                        || exception.getStatusCode().value() == 504;
                runTransactionService.fail(datasetId, run.getRunId(), fencingToken, code, retryable);
                return error(exception.getStatusCode(), code);
            }

            String status = stringField(mlResult, "status");
            Map<String, Object> resultMetadata = resultMetadata(mlResult, stored.table().columns());
            if ("no_changes".equals(status)) {
                runTransactionService.markNoChanges(
                        datasetId, email, run.getRunId(), fencingToken, resultMetadata);
                run = runTransactionService.find(datasetId, run.getRunId());
                return terminalResponse(run, options.includePreview());
            }
            if (!"completed".equals(status)) {
                runTransactionService.fail(datasetId, run.getRunId(), fencingToken,
                        "INVALID_ML_RESPONSE", false);
                return error(HttpStatus.BAD_GATEWAY, "INVALID_ML_RESPONSE");
            }

            List<Map<String, Object>> outputRecords = recordsField(mlResult, stored.table().columns());
            Map<String, Object> summary = mapField(mlResult, "summary");
            if (!validateOutput(
                    stored.table().columns(),
                    stored.table().records(),
                    outputRecords,
                    options.sentinelValues(),
                    options.domainConstraints(),
                    summary)) {
                runTransactionService.fail(datasetId, run.getRunId(), fencingToken,
                        "INVALID_ML_RESPONSE", false);
                return error(HttpStatus.BAD_GATEWAY, "INVALID_ML_RESPONSE");
            }

            runTransactionService.markPublishing(
                    datasetId, email, run.getRunId(), fencingToken);
            byte[] outputBytes = storageService.serializeRecords(stored.table().columns(), outputRecords);
            String outputSha256 = storageService.sha256(outputBytes);
            runTransactionService.publish(
                    datasetId,
                    email,
                    run.getRunId(),
                    fencingToken,
                    stored.table().columns(),
                    outputRecords,
                    outputBytes,
                    outputSha256,
                    safeSummary(summary),
                    resultMetadata);
            run = runTransactionService.find(datasetId, run.getRunId());
            return terminalResponse(run, options.includePreview());
        } catch (ResponseStatusException exception) {
            String code = safeCode(exception.getReason());
            try {
                runTransactionService.fail(datasetId, run.getRunId(), fencingToken, code, false);
            } catch (RuntimeException ignored) {
                return error(HttpStatus.SERVICE_UNAVAILABLE, "RUN_STORE_UNAVAILABLE");
            }
            return error(exception.getStatusCode(), code);
        } catch (DataAccessException | TransactionException exception) {
            return error(HttpStatus.SERVICE_UNAVAILABLE, "RUN_STORE_UNAVAILABLE");
        } catch (DatasetSizeLimitException exception) {
            runTransactionService.fail(datasetId, run.getRunId(), fencingToken,
                    "INPUT_LIMIT_EXCEEDED", false);
            return error(HttpStatus.PAYLOAD_TOO_LARGE, "INPUT_LIMIT_EXCEEDED");
        } catch (IllegalArgumentException exception) {
            runTransactionService.fail(datasetId, run.getRunId(), fencingToken,
                    "UNSUPPORTED_INPUT", false);
            return error(HttpStatus.UNPROCESSABLE_ENTITY, "UNSUPPORTED_INPUT");
        }
    }

    public ResponseEntity<byte[]> status(Long datasetId, UUID runId, String email) {
        User user = userRepository.findByEmailIgnoreCase(email)
                .orElseThrow(() -> new ResponseStatusException(HttpStatus.UNAUTHORIZED, "User is unavailable"));
        datasetRepository.findByIdAndUploadedBy(datasetId, user.getId())
                .orElseThrow(() -> new ResponseStatusException(HttpStatus.NOT_FOUND, "Dataset not found"));
        ImputationRun run = runTransactionService.find(datasetId, runId);
        Map<String, Object> body = new LinkedHashMap<>();
        body.put("runId", run.getRunId().toString());
        body.put("status", publicStatus(run.getState()));
        body.put("createdAt", run.getCreatedAt());
        body.put("updatedAt", run.getUpdatedAt());
        if (run.getSourceArtifactSha256() != null) {
            body.put("source", sourceIdentity(run));
        }
        if ("COMPLETED".equals(run.getState())) {
            body.put("output", Map.of(
                    "versionNumber", run.getOutputVersionNumber(),
                    "outputFileSha256", run.getOutputFileSha256()));
        }
        Object summary = run.getEffectiveSettings().get("summary");
        if (summary != null) {
            body.put("summary", summary);
        }
        if (run.getFailureCode() != null) {
            body.put("failure", Map.of(
                    "code", run.getFailureCode(),
                    "retryable", Boolean.TRUE.equals(run.getRetryable())));
        }
        HttpHeaders headers = new HttpHeaders();
        if (!isTerminal(run.getState())) {
            headers.set("Retry-After", "2");
        }
        return response(HttpStatus.OK, body, headers);
    }

    private ResponseEntity<byte[]> existingRunResponse(Long datasetId, ImputationRun run, boolean includePreview) {
        if ("COMPLETED".equals(run.getState()) || "NO_CHANGES".equals(run.getState())) {
            return terminalResponse(run, includePreview);
        }
        if ("FAILED".equals(run.getState())) {
            return error(codeStatus(run.getFailureCode()), run.getFailureCode());
        }
        if ("CANCELLED".equals(run.getState())) {
            return error(HttpStatus.NOT_FOUND, "DATASET_DELETION");
        }
        return accepted(datasetId, run.getRunId());
    }

    private ResponseEntity<byte[]> terminalResponse(ImputationRun run, boolean includePreview) {
        Map<String, Object> body = new LinkedHashMap<>();
        body.put("status", publicStatus(run.getState()));
        body.put("runId", run.getRunId().toString());
        body.put("source", sourceIdentity(run));
        body.put("output", "COMPLETED".equals(run.getState())
                ? Map.of(
                        "versionNumber", run.getOutputVersionNumber(),
                        "outputFileSha256", run.getOutputFileSha256())
                : null);
        body.put("method", "nfcp_point_fill");
        body.put("configurationVersion", "nfcp_point_fill_v1");
        body.put("schemaVersion", "imputation-request-v1");
        body.put("seed", 42);
        body.put("drawCount", 20);
        body.put("summary", run.getEffectiveSettings().getOrDefault("summary", Map.of()));
        body.put("resolvedMethods", run.getEffectiveSettings().getOrDefault("resolvedMethods", Map.of()));
        body.put("warnings", List.of());
        body.put("preview", null);
        if (includePreview && "COMPLETED".equals(run.getState())) {
            applyPreview(body, run);
        }
        return responseWithEnvelopeLimit(body);
    }

    private void applyPreview(Map<String, Object> body, ImputationRun run) {
        try {
            DatasetStorageService.StoredDataset output =
                    storageService.readStoredDatasetFromPath(run.getOutputArtifactPath(), run.getOutputVersionNumber());
            List<String> columns = output.table().columns().subList(
                    0, Math.min(MAX_PREVIEW_COLUMNS, output.table().columns().size()));
            List<Map<String, Object>> rows = new ArrayList<>();
            for (Map<String, Object> record : output.table().records()
                    .subList(0, Math.min(MAX_PREVIEW_ROWS, output.table().records().size()))) {
                Map<String, Object> row = new LinkedHashMap<>();
                for (String column : columns) {
                    row.put(column, record.get(column));
                }
                rows.add(row);
            }
            Map<String, Object> preview = Map.of("columns", columns, "records", rows);
            while (serializedSize(preview) > MAX_PREVIEW_JSON_BYTES) {
                if (columns.size() > 1) {
                    columns = columns.subList(0, columns.size() - 1);
                } else if (rows.size() > 1) {
                    rows = rows.subList(0, rows.size() - 1);
                } else {
                    body.put("previewOmissionCode", "PREVIEW_OMITTED_TOO_LARGE");
                    return;
                }
                preview = Map.of("columns", columns, "records", rows);
            }
            body.put("preview", preview);
        } catch (ResponseStatusException exception) {
            body.put("previewOmissionCode", "PREVIEW_UNAVAILABLE");
        }
    }

    private ResponseEntity<byte[]> responseWithEnvelopeLimit(Map<String, Object> body) {
        if (serializedSize(body) > MAX_PUBLIC_RESPONSE_JSON_BYTES) {
            return error(HttpStatus.UNPROCESSABLE_ENTITY, "RESPONSE_ENVELOPE_TOO_LARGE");
        }
        return response(HttpStatus.OK, body, new HttpHeaders());
    }

    private boolean responseEnvelopeFits(
            ImputationRun run,
            List<String> columns,
            ImputationSourceCaptureTransactionService.CaptureResult captured) {
        Map<String, Object> methods = new LinkedHashMap<>();
        columns.forEach(column -> methods.put(column, "preserved_identifier_user_confirmed_suggestion"));
        Map<String, Object> envelope = new LinkedHashMap<>();
        envelope.put("status", "completed");
        envelope.put("runId", run.getRunId().toString());
        Map<String, Object> source = new LinkedHashMap<>();
        source.put("versionNumber", captured.sourceVersionNumber());
        source.put("sourceArtifactSha256", captured.sourceArtifactSha256());
        if (captured.originalUploadedFileSha256() != null) {
            source.put("originalUploadedFileSha256", captured.originalUploadedFileSha256());
        }
        envelope.put("source", source);
        envelope.put("output", Map.of(
                "versionNumber", Integer.MAX_VALUE,
                "outputFileSha256", "0".repeat(64)));
        envelope.put("method", "nfcp_point_fill");
        envelope.put("configurationVersion", "nfcp_point_fill_v1");
        envelope.put("schemaVersion", "imputation-request-v1");
        envelope.put("seed", 42);
        envelope.put("drawCount", 20);
        envelope.put("summary", Map.of(
                "rowCount", 200_000,
                "columnCount", 500,
                "imputedCellCount", 2_000_000,
                "unresolvedCellCount", 0));
        envelope.put("resolvedMethods", methods);
        envelope.put("warnings", List.of());
        envelope.put("preview", null);
        envelope.put("previewOmissionCode", "PREVIEW_OMITTED_TOO_LARGE");
        return serializedSize(envelope) <= MAX_PUBLIC_RESPONSE_JSON_BYTES;
    }

    private Map<String, Object> buildMlRequest(
            ImputationOptions options,
            ImputationSourceCaptureTransactionService.CaptureResult captured,
            DatasetStorageService.StoredDataset stored) {
        Map<String, Object> source = new LinkedHashMap<>();
        source.put("versionNumber", captured.sourceVersionNumber());
        source.put("sourceArtifactSha256", captured.sourceArtifactSha256());
        Map<String, Object> request = new LinkedHashMap<>();
        request.put("schemaVersion", "imputation-request-v1");
        request.put("source", source);
        request.put("columns", stored.table().columns());
        request.put("records", stored.table().records());
        request.put("method", "nfcp_point_fill");
        request.put("seed", 42);
        request.put("drawCount", 20);
        request.put("configurationVersion", "nfcp_point_fill_v1");
        request.put("missingValuePolicyVersion", "phase7b-v1");
        request.put("sentinelValues", options.sentinelValues());
        request.put("identifierColumns", options.identifierColumns());
        request.put("domainConstraints", options.domainConstraints());
        return request;
    }

    private Map<String, Object> resultMetadata(Map<String, Object> mlResult, List<String> columns) {
        Map<String, Object> resolved = mapField(mlResult, "resolvedMethods");
        if (resolved.size() != columns.size() || columns.stream().anyMatch(column -> !resolved.containsKey(column))) {
            throw new ResponseStatusException(HttpStatus.BAD_GATEWAY, "INVALID_ML_RESPONSE");
        }
        Map<String, Object> metadata = new LinkedHashMap<>();
        metadata.put("resolvedMethods", resolved);
        metadata.put("summary", safeSummary(mapField(mlResult, "summary")));
        metadata.put("drawSeeds", mlResult.getOrDefault("drawSeeds", List.of()));
        metadata.put("diagnostics", mlResult.getOrDefault("diagnostics", Map.of()));
        metadata.put("runtimeProvenance", mlResult.getOrDefault("provenance", Map.of()));
        metadata.put("sourceParser", "TabularFileParser");
        return metadata;
    }

    private boolean validateOutput(
            List<String> columns,
            List<Map<String, Object>> sourceRecords,
            List<Map<String, Object>> outputRecords,
            List<String> sentinelValues,
            Map<String, Map<String, Object>> constraints,
            Map<String, Object> summary) {
        if (sourceRecords.size() != outputRecords.size()
                || !numberEquals(summary.get("rowCount"), sourceRecords.size())
                || !numberEquals(summary.get("columnCount"), columns.size())
                || !numberEquals(summary.get("unresolvedCellCount"), 0)) {
            return false;
        }
        int missingCellCount = 0;
        for (int row = 0; row < sourceRecords.size(); row++) {
            Map<String, Object> source = sourceRecords.get(row);
            Map<String, Object> output = outputRecords.get(row);
            if (!output.keySet().containsAll(columns) || output.keySet().size() != columns.size()) {
                return false;
            }
            for (String column : columns) {
                Object sourceValue = source.get(column);
                Object outputValue = output.get(column);
                if (isMissing(sourceValue, sentinelValues)) {
                    missingCellCount++;
                    if (isMissing(outputValue, List.of())) {
                        return false;
                    }
                    Map<String, Object> constraint = constraints.get(column);
                    if (constraint != null && outputValue instanceof Number number) {
                        double numeric = number.doubleValue();
                        Object minimum = constraint.get("minValue");
                        Object maximum = constraint.get("maxValue");
                        if (minimum instanceof Number min && numeric < min.doubleValue()
                                || maximum instanceof Number max && numeric > max.doubleValue()
                                || Boolean.TRUE.equals(constraint.get("integer"))
                                        && numeric != Math.rint(numeric)) {
                            return false;
                        }
                    }
                } else if (!sameValue(sourceValue, outputValue)) {
                    return false;
                }
                if (outputValue instanceof Map<?, ?> || outputValue instanceof List<?>) {
                    return false;
                }
            }
        }
        return numberEquals(summary.get("imputedCellCount"), missingCellCount)
                && missingCellCount > 0;
    }

    private boolean isMissing(Object value, List<String> sentinels) {
        if (value == null || value instanceof String text && text.trim().isEmpty()) {
            return true;
        }
        String canonical = canonical(value);
        return sentinels.stream().map(this::canonical).anyMatch(canonical::equals);
    }

    private String canonical(Object value) {
        if (value instanceof Boolean bool) {
            return bool ? "true" : "false";
        }
        if (value instanceof Number number) {
            BigDecimal decimal = new BigDecimal(number.toString()).stripTrailingZeros();
            return decimal.scale() <= 0 ? decimal.toBigInteger().toString() : decimal.toPlainString();
        }
        return String.valueOf(value).trim().toLowerCase(java.util.Locale.ROOT);
    }

    private boolean sameValue(Object left, Object right) {
        if (left instanceof Number leftNumber && right instanceof Number rightNumber) {
            return new BigDecimal(leftNumber.toString()).compareTo(new BigDecimal(rightNumber.toString())) == 0;
        }
        return Objects.equals(left, right);
    }

    private List<Map<String, Object>> recordsField(Map<String, Object> value, List<String> columns) {
        Object raw = value.get("records");
        if (!(raw instanceof List<?> rows)) {
            throw new ResponseStatusException(HttpStatus.BAD_GATEWAY, "INVALID_ML_RESPONSE");
        }
        List<Map<String, Object>> records = new ArrayList<>();
        for (Object row : rows) {
            if (!(row instanceof Map<?, ?> map)) {
                throw new ResponseStatusException(HttpStatus.BAD_GATEWAY, "INVALID_ML_RESPONSE");
            }
            Map<String, Object> record = new LinkedHashMap<>();
            for (String column : columns) {
                if (!map.containsKey(column)) {
                    throw new ResponseStatusException(HttpStatus.BAD_GATEWAY, "INVALID_ML_RESPONSE");
                }
                record.put(column, map.get(column));
            }
            if (map.size() != columns.size()) {
                throw new ResponseStatusException(HttpStatus.BAD_GATEWAY, "INVALID_ML_RESPONSE");
            }
            records.add(record);
        }
        return records;
    }

    private Map<String, Object> mapField(Map<String, Object> value, String key) {
        Object raw = value.get(key);
        if (!(raw instanceof Map<?, ?> map)) {
            throw new ResponseStatusException(HttpStatus.BAD_GATEWAY, "INVALID_ML_RESPONSE");
        }
        Map<String, Object> result = new LinkedHashMap<>();
        map.forEach((name, item) -> {
            if (name instanceof String string) {
                result.put(string, item);
            }
        });
        return result;
    }

    private Map<String, Object> safeSummary(Map<String, Object> summary) {
        Map<String, Object> result = new LinkedHashMap<>();
        for (String key : List.of(
                "rowCount", "columnCount", "imputedCellCount", "unresolvedCellCount")) {
            if (summary.containsKey(key)) {
                result.put(key, summary.get(key));
            }
        }
        return result;
    }

    private boolean numberEquals(Object value, int expected) {
        return value instanceof Number number && number.doubleValue() == expected;
    }

    private String stringField(Map<String, Object> value, String key) {
        return value.get(key) instanceof String string ? string : "";
    }

    private Map<String, Object> sourceIdentity(ImputationRun run) {
        Map<String, Object> source = new LinkedHashMap<>();
        source.put("versionNumber", run.getSourceVersionNumber());
        source.put("sourceArtifactSha256", run.getSourceArtifactSha256());
        if (run.getEffectiveSettings().get("originalUploadedFileSha256") != null) {
            source.put("originalUploadedFileSha256",
                    run.getEffectiveSettings().get("originalUploadedFileSha256"));
        }
        return source;
    }

    private ResponseEntity<byte[]> accepted(Long datasetId, UUID runId) {
        String statusUrl = "/api/datasets/" + datasetId + "/imputations/" + runId;
        HttpHeaders headers = new HttpHeaders();
        headers.setLocation(java.net.URI.create(statusUrl));
        headers.set("Retry-After", "2");
        return response(HttpStatus.ACCEPTED, Map.of(
                "runId", runId.toString(),
                "statusUrl", statusUrl,
                "retryAfterSeconds", 2), headers);
    }

    private ResponseEntity<byte[]> error(HttpStatusCode status, String code) {
        return response(status, Map.of("code", safeCode(code)), new HttpHeaders());
    }

    private ResponseEntity<byte[]> response(HttpStatusCode status, Object body, HttpHeaders headers) {
        byte[] serialized = serialize(body);
        if (serialized.length > MAX_PUBLIC_RESPONSE_JSON_BYTES) {
            serialized = "{\"code\":\"RESPONSE_ENVELOPE_TOO_LARGE\"}".getBytes(StandardCharsets.UTF_8);
            status = HttpStatus.UNPROCESSABLE_ENTITY;
        }
        headers.setContentType(MediaType.APPLICATION_JSON);
        headers.setContentLength(serialized.length);
        return new ResponseEntity<>(serialized, headers, status);
    }

    private int serializedSize(Object value) {
        return serialize(value).length;
    }

    private byte[] serialize(Object value) {
        try {
            return objectMapper.writeValueAsBytes(value);
        } catch (IOException exception) {
            return "{\"code\":\"IMPUTATION_SERIALIZATION_FAILED\"}".getBytes(StandardCharsets.UTF_8);
        }
    }

    private HttpStatus codeStatus(String code) {
        if ("INPUT_LIMIT_EXCEEDED".equals(code)) {
            return HttpStatus.PAYLOAD_TOO_LARGE;
        }
        if ("NFCP_INELIGIBLE".equals(code)
                || "UNSUPPORTED_INPUT".equals(code)
                || "ALL_MISSING_COLUMN".equals(code)
                || "MISSING_IDENTIFIER".equals(code)
                || "MISSING_DATETIME".equals(code)
                || "EMPTY_DATASET".equals(code)
                || "NON_FINITE_NUMERIC_INPUT".equals(code)
                || "INVALID_TABLE_SCHEMA".equals(code)
                || "INVALID_DOMAIN_CONSTRAINT".equals(code)) {
            return HttpStatus.UNPROCESSABLE_ENTITY;
        }
        if ("DATASET_DELETION".equals(code)
                || "SOURCE_VERSION_UNAVAILABLE".equals(code)
                || "SOURCE_VERSION_INVALID".equals(code)) {
            return HttpStatus.NOT_FOUND;
        }
        if ("RESPONSE_ENVELOPE_TOO_LARGE".equals(code)) {
            return HttpStatus.UNPROCESSABLE_ENTITY;
        }
        return HttpStatus.BAD_GATEWAY;
    }

    private String publicStatus(String state) {
        return state.toLowerCase(java.util.Locale.ROOT);
    }

    private boolean isTerminal(String state) {
        return List.of("COMPLETED", "NO_CHANGES", "FAILED", "CANCELLED").contains(state);
    }

    private String safeCode(String value) {
        return value != null && SAFE_CODE.matcher(value).matches()
                ? value
                : "IMPUTATION_FAILED";
    }

    private void validateIdempotencyKey(String key) {
        if (key == null || key.isBlank() || key.length() > 200 || !key.equals(key.trim())) {
            throw new ResponseStatusException(HttpStatus.BAD_REQUEST, "INVALID_IDEMPOTENCY_KEY");
        }
    }
}
