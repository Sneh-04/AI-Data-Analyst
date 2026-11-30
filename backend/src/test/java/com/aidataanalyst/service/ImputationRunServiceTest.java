package com.aidataanalyst.service;

import com.aidataanalyst.dto.ImputationOptions;
import com.aidataanalyst.entity.ImputationRun;
import com.aidataanalyst.repository.DatasetRepository;
import com.aidataanalyst.repository.ImputationRunRepository;
import com.aidataanalyst.repository.UserRepository;
import com.fasterxml.jackson.databind.ObjectMapper;
import org.junit.jupiter.api.Test;
import org.springframework.http.HttpStatus;
import org.springframework.http.ResponseEntity;
import org.springframework.web.server.ResponseStatusException;

import java.time.Instant;
import java.util.ArrayList;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Map;
import java.util.UUID;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertFalse;
import static org.junit.jupiter.api.Assertions.assertTrue;
import static org.mockito.ArgumentMatchers.any;
import static org.mockito.ArgumentMatchers.anyMap;
import static org.mockito.ArgumentCaptor.forClass;
import static org.mockito.Mockito.doAnswer;
import static org.mockito.Mockito.mock;
import static org.mockito.Mockito.never;
import static org.mockito.Mockito.verify;
import static org.mockito.Mockito.when;

class ImputationRunServiceTest {

    private static final String SOURCE_HASH = "a".repeat(64);
    private static final String OUTPUT_HASH = "f".repeat(64);
    private static final List<String> COLUMNS = List.of("numeric", "category");

    @Test
    void validatesPreservationAndPublishesProvenanceWithoutReturningFullRows() throws Exception {
        Fixture fixture = new Fixture();
        Map<String, Object> output = completedMlOutput(fixture.outputRecords);
        when(fixture.ml.imputeDataset(anyMap())).thenReturn(output);
        fixture.prepareSuccessfulTransactions();

        ResponseEntity<byte[]> response = fixture.service.start(
                17L, "owner@example.test", "client-run-key-001", fixture.request);

        assertEquals(HttpStatus.OK, response.getStatusCode());
        Map<String, Object> body = fixture.mapper.readValue(response.getBody(), Map.class);
        assertEquals("completed", body.get("status"));
        assertEquals("nfcp_point_fill_v1", body.get("configurationVersion"));
        assertEquals(SOURCE_HASH, ((Map<?, ?>) body.get("source")).get("sourceArtifactSha256"));
        assertEquals(OUTPUT_HASH, ((Map<?, ?>) body.get("output")).get("outputFileSha256"));
        assertFalse(body.containsKey("records"));
        var mlRequest = forClass(Map.class);
        verify(fixture.ml).imputeDataset(mlRequest.capture());
        assertEquals(COLUMNS, mlRequest.getValue().get("columns"));
        assertEquals(fixture.sourceRecords, mlRequest.getValue().get("records"));
        assertEquals(SOURCE_HASH, ((Map<?, ?>) mlRequest.getValue().get("source")).get("sourceArtifactSha256"));
        verify(fixture.runTransactions).publish(
                any(), any(), any(), any(), any(), any(), any(), any(), any(), any());
    }

    @Test
    void rejectsChangedObservedValuesAndDoesNotPublishOutput() throws Exception {
        Fixture fixture = new Fixture();
        List<Map<String, Object>> altered = new ArrayList<>();
        altered.add(row("numeric", 1.0, "category", "alpha"));
        altered.add(row("numeric", 99.0, "category", "alpha"));
        when(fixture.ml.imputeDataset(anyMap())).thenReturn(completedMlOutput(altered));
        fixture.prepareSuccessfulTransactions();

        ResponseEntity<byte[]> response = fixture.service.start(
                17L, "owner@example.test", "client-run-key-002", fixture.request);

        assertEquals(HttpStatus.BAD_GATEWAY, response.getStatusCode());
        Map<String, Object> body = fixture.mapper.readValue(response.getBody(), Map.class);
        assertEquals("INVALID_ML_RESPONSE", body.get("code"));
        verify(fixture.runTransactions, never()).publish(
                any(), any(), any(), any(), any(), any(), any(), any(), any(), any());
        verify(fixture.runTransactions).fail(17L, fixture.run.getRunId(), 1L, "INVALID_ML_RESPONSE", false);
    }

    @Test
    void oversizedMlResponseIsSanitizedTerminalFailureWithoutPublicationOrRetry() throws Exception {
        Fixture fixture = new Fixture();
        when(fixture.ml.imputeDataset(anyMap())).thenThrow(
                new ResponseStatusException(HttpStatus.BAD_GATEWAY, "IMPUTATION_RESULT_TOO_LARGE"));
        fixture.prepareSuccessfulTransactions();

        ResponseEntity<byte[]> response = fixture.service.start(
                17L, "owner@example.test", "client-run-key-001", fixture.request);

        assertEquals(HttpStatus.BAD_GATEWAY, response.getStatusCode());
        Map<String, Object> body = fixture.mapper.readValue(response.getBody(), Map.class);
        assertEquals("IMPUTATION_RESULT_TOO_LARGE", body.get("code"));
        assertFalse(body.containsKey("records"));
        verify(fixture.runTransactions, never()).publish(
                any(), any(), any(), any(), any(), any(), any(), any(), any(), any());
        verify(fixture.runTransactions).fail(
                17L, fixture.run.getRunId(), 1L, "IMPUTATION_RESULT_TOO_LARGE", false);
    }

    private static Map<String, Object> completedMlOutput(List<Map<String, Object>> rows) {
        return Map.of(
                "status", "completed",
                "records", rows,
                "summary", Map.of(
                        "rowCount", 2,
                        "columnCount", 2,
                        "imputedCellCount", 2,
                        "unresolvedCellCount", 0),
                "resolvedMethods", Map.of(
                        "numeric", "nfcp_point_fill",
                        "category", "categorical_mode"));
    }

    private static Map<String, Object> row(String firstColumn, Object firstValue, String secondColumn, Object secondValue) {
        Map<String, Object> row = new LinkedHashMap<>();
        row.put(firstColumn, firstValue);
        row.put(secondColumn, secondValue);
        return row;
    }

    private static final class Fixture {
        private final ObjectMapper mapper = new ObjectMapper();
        private final List<Map<String, Object>> sourceRecords = List.of(
                row("numeric", null, "category", null),
                row("numeric", 2.0, "category", "alpha"));
        private final List<Map<String, Object>> outputRecords = List.of(
                row("numeric", 1.0, "category", "alpha"),
                row("numeric", 2.0, "category", "alpha"));
        private final Map<String, Object> request = Map.of(
                "method", "nfcp_point_fill",
                "categoricalPolicy", "mode");
        private final ImputationOptions options = ImputationOptions.parse(request);
        private final UUID runId = UUID.randomUUID();
        private final ImputationRun run = new ImputationRun(
                runId, 17L, "b".repeat(64), "c".repeat(64),
                "CURRENT_BASE", options.effectiveSettings(), "worker", Instant.now());
        private final ImputationReservationTransactionService reservations =
                mock(ImputationReservationTransactionService.class);
        private final ImputationSourceCaptureTransactionService sourceCapture =
                mock(ImputationSourceCaptureTransactionService.class);
        private final ImputationRunTransactionService runTransactions =
                mock(ImputationRunTransactionService.class);
        private final ImputationRunRepository runs = mock(ImputationRunRepository.class);
        private final DatasetRepository datasets = mock(DatasetRepository.class);
        private final UserRepository users = mock(UserRepository.class);
        private final DatasetStorageService storage = mock(DatasetStorageService.class);
        private final MlServiceClient ml = mock(MlServiceClient.class);
        private final ImputationRunService service = new ImputationRunService(
                reservations, sourceCapture, runTransactions, runs,
                datasets, users, storage, ml, mapper);

        private Fixture() throws Exception {
            when(reservations.reserve(17L, "owner@example.test", "client-run-key-001", options))
                    .thenReturn(new ImputationReservationTransactionService.Reservation(run, true, true));
            when(reservations.reserve(17L, "owner@example.test", "client-run-key-002", options))
                    .thenReturn(new ImputationReservationTransactionService.Reservation(run, true, true));
            when(sourceCapture.captureOrReuse(17L, "owner@example.test", runId)).thenAnswer(invocation -> {
                run.bindSource(null, SOURCE_HASH, "d".repeat(64));
                return new ImputationSourceCaptureTransactionService.CaptureResult(
                        "imputations/17/" + runId + "/source.csv",
                        SOURCE_HASH,
                        null,
                        "e".repeat(64),
                        null);
            });
            when(storage.readStoredDatasetForAnalysisFromPath(
                    "imputations/17/" + runId + "/source.csv", null))
                    .thenReturn(new DatasetStorageService.StoredDataset(
                            new TabularFileParser.ParsedTable(COLUMNS, sourceRecords), SOURCE_HASH, null));
            when(storage.serializeRecords(COLUMNS, outputRecords)).thenReturn("csv-output".getBytes());
            when(storage.sha256(any(byte[].class))).thenReturn(OUTPUT_HASH);
            when(runTransactions.find(17L, runId)).thenReturn(run);
        }

        private void prepareSuccessfulTransactions() throws Exception {
            when(runTransactions.startRunning(17L, "owner@example.test", runId, 1L)).thenAnswer(invocation -> {
                run.markRunning();
                return run;
            });
            doAnswer(invocation -> {
                run.markPublishing();
                return null;
            }).when(runTransactions).markPublishing(17L, "owner@example.test", runId, 1L);
            when(runTransactions.publish(
                    any(), any(), any(), any(), any(), any(), any(), any(), anyMap(), anyMap()))
                    .thenAnswer(invocation -> {
                        Map<String, Object> metadata = invocation.getArgument(9);
                        metadata.forEach(run::addEffectiveSetting);
                        run.markCompleted(1, OUTPUT_HASH, "imputations/17/" + runId + "/result-v1.csv");
                        return new ImputationRunTransactionService.PublishedResult(
                                1, run.getOutputArtifactPath(), OUTPUT_HASH);
                    });
        }
    }
}
