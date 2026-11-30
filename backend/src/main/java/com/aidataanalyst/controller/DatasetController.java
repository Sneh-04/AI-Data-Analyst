package com.aidataanalyst.controller;

import com.aidataanalyst.dto.DatasetAnalysisOptions;
import com.aidataanalyst.service.MlServiceClient;
import com.aidataanalyst.entity.Dataset;
import com.aidataanalyst.entity.DatasetHealthScore;
import com.aidataanalyst.repository.DatasetHealthScoreRepository;
import com.aidataanalyst.service.DatasetAccessService;
import com.aidataanalyst.service.DatasetDeletionService;
import com.aidataanalyst.service.DatasetHealthScorePersistenceService;
import com.aidataanalyst.service.DatasetStorageService;
import com.aidataanalyst.service.VersioningService;
import com.aidataanalyst.service.ReportGenerationService;
import com.aidataanalyst.service.ForecastPersistenceService;
import com.aidataanalyst.service.ChatPersistenceService;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.beans.factory.annotation.Value;
import org.springframework.core.io.ByteArrayResource;
import org.springframework.http.HttpStatus;
import org.springframework.http.ResponseEntity;
import org.springframework.security.core.Authentication;
import org.springframework.web.bind.annotation.*;
import org.springframework.web.server.ResponseStatusException;

import jakarta.validation.Valid;
import java.util.HashMap;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Map;
import java.util.Set;

/**
 * Authenticated gateway endpoints consumed by the React frontend.
 */
@RestController
@RequestMapping("/api/datasets")
public class DatasetController {

    private static final Set<String> INFERENCE_SETTINGS = Set.of(
            "target_column", "estimand", "predictor_column", "method", "m", "seed", "deltas");
    private static final Set<String> CLEANING_SETTINGS = Set.of(
            "versionNumber", "strategy", "custom_strategies", "remove_duplicates",
            "outlier_method", "outlier_columns");

    private final MlServiceClient mlServiceClient;
    private final DatasetHealthScoreRepository healthScoreRepository;
    private final DatasetAccessService datasetAccessService;
    private final DatasetDeletionService datasetDeletionService;
    private final DatasetHealthScorePersistenceService healthScorePersistenceService;
    private final DatasetStorageService datasetStorageService;
    private final VersioningService versioningService;
    private final ReportGenerationService reportGenerationService;
    private final ForecastPersistenceService forecastPersistenceService;
    private final ChatPersistenceService chatPersistenceService;
    private final boolean chatEnabled;

    public DatasetController(MlServiceClient mlServiceClient, DatasetHealthScoreRepository healthScoreRepository,
                             DatasetAccessService datasetAccessService,
                             DatasetDeletionService datasetDeletionService,
                             DatasetHealthScorePersistenceService healthScorePersistenceService,
                             DatasetStorageService datasetStorageService, VersioningService versioningService,
                             ReportGenerationService reportGenerationService,
                             ForecastPersistenceService forecastPersistenceService,
                             ChatPersistenceService chatPersistenceService) {
        this(mlServiceClient, healthScoreRepository, datasetAccessService, datasetDeletionService,
                healthScorePersistenceService, datasetStorageService, versioningService, reportGenerationService,
                forecastPersistenceService, chatPersistenceService, true);
    }

    @Autowired
    public DatasetController(MlServiceClient mlServiceClient, DatasetHealthScoreRepository healthScoreRepository,
                             DatasetAccessService datasetAccessService,
                             DatasetDeletionService datasetDeletionService,
                             DatasetHealthScorePersistenceService healthScorePersistenceService,
                             DatasetStorageService datasetStorageService, VersioningService versioningService,
                             ReportGenerationService reportGenerationService,
                             ForecastPersistenceService forecastPersistenceService,
                             ChatPersistenceService chatPersistenceService,
                             @Value("${chat.enabled:false}") boolean chatEnabled) {
        this.mlServiceClient = mlServiceClient;
        this.healthScoreRepository = healthScoreRepository;
        this.datasetAccessService = datasetAccessService;
        this.datasetDeletionService = datasetDeletionService;
        this.healthScorePersistenceService = healthScorePersistenceService;
        this.datasetStorageService = datasetStorageService;
        this.versioningService = versioningService;
        this.reportGenerationService = reportGenerationService;
        this.forecastPersistenceService = forecastPersistenceService;
        this.chatPersistenceService = chatPersistenceService;
        this.chatEnabled = chatEnabled;
    }

    @GetMapping
    public List<DatasetSummary> listDatasets(Authentication authentication) {
        return datasetAccessService.listOwnedDatasets(authentication.getName()).stream()
                .map(dataset -> new DatasetSummary(
                        dataset.getId(),
                        dataset.getFileName(),
                        dataset.getRowCount(),
                        dataset.getColumnCount(),
                        dataset.getDeletionStatus()))
                .toList();
    }

    @DeleteMapping("/{id}")
    public ResponseEntity<Void> deleteDataset(@PathVariable Long id, Authentication authentication) {
        datasetDeletionService.delete(id, authentication.getName());
        return ResponseEntity.noContent().build();
    }

    @PostMapping("/{id}/clean")
    public Map<String, Object> clean(@PathVariable Long id, @RequestBody Map<String, Object> request,
                                     Authentication authentication) {
        Dataset dataset = datasetAccessService.requireOwnedDataset(id, authentication.getName());
        if (request == null || request.keySet().stream().anyMatch(key -> !CLEANING_SETTINGS.contains(key))) {
            throw new ResponseStatusException(
                    HttpStatus.BAD_REQUEST, "Cleaning accepts settings only; records are loaded from storage.");
        }
        Object rawStrategy = request.getOrDefault("strategy", "auto");
        if (!(rawStrategy instanceof String strategy)
                || !Set.of("auto", "knn", "custom").contains(strategy)) {
            throw new ResponseStatusException(
                    HttpStatus.BAD_REQUEST, "Use the dedicated imputation route for NFCP-MI.");
        }
        if (request.containsKey("remove_duplicates")
                && !(request.get("remove_duplicates") instanceof Boolean)
                || request.containsKey("outlier_method")
                        && !(request.get("outlier_method") instanceof String)
                || request.containsKey("outlier_columns")
                        && (!(request.get("outlier_columns") instanceof List<?> columns)
                                || columns.stream().anyMatch(column -> !(column instanceof String)))
                || request.containsKey("custom_strategies")
                        && !(request.get("custom_strategies") instanceof Map<?, ?>)) {
            throw new ResponseStatusException(HttpStatus.BAD_REQUEST, "Invalid cleaning settings.");
        }
        Integer versionNumber = null;
        Object rawVersion = request.get("versionNumber");
        if (rawVersion != null) {
            if (!(rawVersion instanceof Number number)
                    || number.doubleValue() < 1
                    || number.doubleValue() > Integer.MAX_VALUE
                    || number.doubleValue() != Math.rint(number.doubleValue())) {
                throw new ResponseStatusException(HttpStatus.BAD_REQUEST, "Invalid source version.");
            }
            versionNumber = number.intValue();
        }
        String sourcePath = versionNumber == null
                ? dataset.getStoragePath()
                : versioningService.requireOwnedVersionStoragePath(id, versionNumber, authentication.getName());
        Map<String, Object> payload = new LinkedHashMap<>();
        payload.put("records", datasetStorageService.readRecordsFromPath(sourcePath));
        request.forEach((key, value) -> {
            if (!"versionNumber".equals(key)) {
                payload.put(key, value);
            }
        });
        Map<String, Object> result = mlServiceClient.cleanDataset(payload);
        Map<String, Object> effectiveSettings = new LinkedHashMap<>(request);
        versioningService.saveVersion(id, effectiveSettings, result, authentication.getName());
        return result;
    }

    @PostMapping("/{id}/health-score")
    public Map<String, Object> healthScore(@PathVariable Long id, @RequestBody Map<String, Object> request,
                                          Authentication authentication) {
        Dataset dataset = datasetAccessService.requireOwnedDataset(id, authentication.getName());
        if (request.keySet().stream().anyMatch(key -> !key.equals("weights"))) {
            throw new ResponseStatusException(HttpStatus.BAD_REQUEST, "Only quality-score weights may be provided.");
        }
        Integer previousScore = healthScoreRepository.findTopByDataset_IdOrderByAssessedAtDescIdDesc(id)
                .map(DatasetHealthScore::getScore)
                .orElse(dataset.getHealthScore());
        Map<String, Object> payload = new HashMap<>();
        payload.put("records", datasetStorageService.readRecords(dataset));
        if (request.containsKey("weights")) {
            payload.put("weights", request.get("weights"));
        }
        if (previousScore != null) {
            payload.put("previous_score", previousScore);
        }
        Map<String, Object> result = mlServiceClient.healthScore(payload);
        if (!(result.get("score") instanceof Number score) || !(result.get("grade") instanceof String grade)
                || score.intValue() < 0 || score.intValue() > 100) {
            throw new org.springframework.web.server.ResponseStatusException(
                    org.springframework.http.HttpStatus.BAD_GATEWAY, "ML service returned an invalid health score");
        }
        healthScorePersistenceService.recordAssessment(id, score.intValue(), grade);
        return result;
    }

    @GetMapping("/{id}/health-score/history")
    public List<DatasetHealthScore> healthScoreHistory(@PathVariable Long id, Authentication authentication) {
        datasetAccessService.requireOwnedDataset(id, authentication.getName());
        return healthScoreRepository.findTop100ByDataset_IdOrderByAssessedAtDescIdDesc(id);
    }

    @PostMapping("/{id}/forecast")
    public Map<String, Object> forecast(@PathVariable Long id, @RequestBody Map<String, Object> request,
                                        Authentication authentication) {
        Dataset dataset = datasetAccessService.requireOwnedDataset(id, authentication.getName());
        if (request.containsKey("records")) {
            throw new ResponseStatusException(
                    HttpStatus.BAD_REQUEST, "records must be loaded from the authorized dataset");
        }
        Map<String, Object> payload = new LinkedHashMap<>();
        payload.put("records", datasetStorageService.readRecords(dataset));
        payload.putAll(request);
        Map<String, Object> result = mlServiceClient.runForecast(payload);
        forecastPersistenceService.saveForecast(id, (String) request.get("date_column"),
                (String) request.get("value_column"), result, authentication.getName());
        return result;
    }

    @PostMapping("/{id}/insights")
    public Map<String, Object> insights(@PathVariable Long id, @RequestBody Map<String, Object> request,
                                        Authentication authentication) {
        datasetAccessService.requireOwnedDataset(id, authentication.getName());
        return mlServiceClient.generateInsights(request);
    }

    @PostMapping("/{id}/inference")
    public Map<String, Object> inference(@PathVariable Long id, @RequestBody Map<String, Object> request,
                                         Authentication authentication) {
        Dataset dataset = datasetAccessService.requireOwnedDataset(id, authentication.getName());
        if (request.containsKey("records")) {
            throw new ResponseStatusException(
                    HttpStatus.BAD_REQUEST, "records must be loaded from the authorized dataset");
        }
        Object targetColumn = request.get("target_column");
        if (!(targetColumn instanceof String column) || column.isBlank()) {
            throw new ResponseStatusException(HttpStatus.BAD_REQUEST, "target_column must not be blank");
        }
        for (String field : request.keySet()) {
            if (!INFERENCE_SETTINGS.contains(field)) {
                throw new ResponseStatusException(HttpStatus.BAD_REQUEST, "Unsupported inference setting");
            }
        }
        Map<String, Object> payload = new LinkedHashMap<>();
        payload.put("records", datasetStorageService.readRecords(dataset));
        payload.putAll(request);
        return mlServiceClient.runInference(payload);
    }

    @PostMapping("/{id}/stats/numeric")
    public Map<String, Object> numericStats(@PathVariable Long id,
                                           @Valid @RequestBody(required = false) DatasetAnalysisOptions options,
                                           Authentication authentication) {
        Dataset dataset = datasetAccessService.requireOwnedDataset(id, authentication.getName());
        return mlServiceClient.numericStats(storedRecordsPayload(dataset, options, authentication.getName()));
    }

    @PostMapping("/{id}/stats/categorical")
    public Map<String, Object> categoricalStats(@PathVariable Long id,
                                                @Valid @RequestBody(required = false) DatasetAnalysisOptions options,
                                                Authentication authentication) {
        Dataset dataset = datasetAccessService.requireOwnedDataset(id, authentication.getName());
        return mlServiceClient.categoricalStats(storedRecordsPayload(dataset, options, authentication.getName()));
    }

    @PostMapping("/{id}/stats/correlation")
    public Map<String, Object> correlationStats(@PathVariable Long id,
                                               @Valid @RequestBody(required = false) DatasetAnalysisOptions options,
                                               Authentication authentication) {
        Dataset dataset = datasetAccessService.requireOwnedDataset(id, authentication.getName());
        return mlServiceClient.correlationStats(storedRecordsPayload(dataset, options, authentication.getName()));
    }

    @PostMapping("/{id}/profile")
    public ResponseEntity<Map<String, Object>> profile(
            @PathVariable Long id,
            @Valid @RequestBody(required = false) DatasetAnalysisOptions options,
            Authentication authentication) {
        return runDatasetAnalysisResponse(id, options, authentication, true);
    }

    @PostMapping("/{id}/missingness")
    public ResponseEntity<Map<String, Object>> missingness(
            @PathVariable Long id,
            @Valid @RequestBody(required = false) DatasetAnalysisOptions options,
            Authentication authentication) {
        return runDatasetAnalysisResponse(id, options, authentication, false);
    }

    @PostMapping("/{id}/chat")
    public Map<String, Object> chat(@PathVariable Long id, @RequestBody Map<String, Object> request,
                                    Authentication authentication) {
        if (!chatEnabled) {
            throw new ResponseStatusException(HttpStatus.SERVICE_UNAVAILABLE,
                    "Chat is disabled because no valid AI provider is configured.");
        }
        datasetAccessService.requireOwnedDataset(id, authentication.getName());
        Map<String, Object> chatRequest = new HashMap<>(request);
        chatRequest.put("dataset_id", id);
        Map<String, Object> result = mlServiceClient.chat(chatRequest);
        chatPersistenceService.recordExchange(id, (String) request.get("question"),
                (String) result.get("answer"), authentication.getName());
        return result;
    }

    @GetMapping("/{id}/records")
    public java.util.List<Map<String, Object>> records(@PathVariable Long id, Authentication authentication) {
        Dataset dataset = datasetAccessService.requireOwnedDataset(id, authentication.getName());
        return datasetStorageService.readRecords(dataset);
    }

    private Map<String, Object> runDatasetAnalysis(
            Long id, DatasetAnalysisOptions options, Authentication authentication, boolean profile) {
        Dataset dataset = datasetAccessService.requireOwnedDataset(id, authentication.getName());
        DatasetAnalysisOptions resolvedOptions = options == null
                ? new DatasetAnalysisOptions(null, List.of())
                : options;
        Integer versionNumber = resolvedOptions.versionNumber();
        String storagePath = versionNumber == null
                ? dataset.getStoragePath()
                : versioningService.requireOwnedVersionStoragePath(id, versionNumber, authentication.getName());
        DatasetStorageService.StoredDataset stored =
                datasetStorageService.readStoredDatasetForAnalysisFromPath(storagePath, versionNumber);
        Map<String, Object> payload = new LinkedHashMap<>();
        payload.put("columns", stored.table().columns());
        payload.put("records", stored.table().records());
        payload.put("sentinel_values", resolvedOptions.sentinelValues() == null
                ? List.of()
                : resolvedOptions.sentinelValues());
        Map<String, Object> response = new LinkedHashMap<>(profile
                ? mlServiceClient.profileDataset(payload)
                : mlServiceClient.analyzeMissingness(payload));
        Map<String, Object> source = new LinkedHashMap<>();
        source.put("dataset_id", id);
        source.put("version_number", stored.versionNumber());
        source.put("sha256", stored.sha256());
        response.put("source", source);
        return response;
    }

    private ResponseEntity<Map<String, Object>> runDatasetAnalysisResponse(
            Long id, DatasetAnalysisOptions options, Authentication authentication, boolean profile) {
        try {
            return ResponseEntity.ok(runDatasetAnalysis(id, options, authentication, profile));
        } catch (ResponseStatusException exception) {
            if (exception.getStatusCode().value() != HttpStatus.PAYLOAD_TOO_LARGE.value()) {
                throw exception;
            }
            return ResponseEntity.status(HttpStatus.PAYLOAD_TOO_LARGE)
                    .body(Map.of("message", "Dataset exceeds the supported profiling size limit."));
        }
    }

    private Map<String, Object> storedRecordsPayload(
            Dataset dataset, DatasetAnalysisOptions options, String email) {
        Integer versionNumber = options == null ? null : options.versionNumber();
        String storagePath = versionNumber == null
                ? dataset.getStoragePath()
                : versioningService.requireOwnedVersionStoragePath(dataset.getId(), versionNumber, email);
        return Map.of("records", datasetStorageService.readRecordsFromPath(storagePath));
    }

    @GetMapping("/{id}/versions")
    public List<com.aidataanalyst.entity.DatasetVersion> versions(@PathVariable Long id,
                                                                  Authentication authentication) {
        datasetAccessService.requireOwnedDataset(id, authentication.getName());
        return versioningService.listVersions(id, authentication.getName());
    }

    @PostMapping("/{id}/versions/{versionNumber}/restore")
    public Map<String, Object> restore(@PathVariable Long id, @PathVariable Integer versionNumber,
                                       Authentication authentication) {
        datasetAccessService.requireOwnedDataset(id, authentication.getName());
        return versioningService.restore(id, versionNumber, authentication.getName());
    }

    @PostMapping("/{id}/reports")
    public ResponseEntity<ByteArrayResource> generateReport(@PathVariable Long id,
                                                            @RequestBody Map<String, Object> request,
                                                            Authentication authentication) {
        datasetAccessService.requireOwnedDataset(id, authentication.getName());
        return reportGenerationService.generate(id, (String) request.get("format"), authentication.getName());
    }

    public record DatasetSummary(
            Long datasetId, String fileName, Integer rowCount, Integer columnCount, String deletionStatus) {
    }
}
