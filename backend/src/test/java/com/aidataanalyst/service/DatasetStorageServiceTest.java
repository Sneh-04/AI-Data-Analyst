package com.aidataanalyst.service;

import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.io.TempDir;
import org.springframework.http.HttpStatus;
import org.springframework.web.server.ResponseStatusException;

import java.nio.file.Files;
import java.nio.file.Path;
import java.nio.charset.StandardCharsets;
import java.util.List;

import static org.junit.jupiter.api.Assertions.assertArrayEquals;
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertThrows;
import static org.junit.jupiter.api.Assertions.assertTrue;

class DatasetStorageServiceTest {

    @TempDir
    Path storageRoot;

    @Test
    void storesFilesInNestedDirectories() throws Exception {
        DatasetStorageService service = new DatasetStorageService(storageRoot.toString());
        byte[] content = "report".getBytes(java.nio.charset.StandardCharsets.UTF_8);

        Path stored = service.store("reports/report.pdf", content);

        assertTrue(Files.isRegularFile(stored));
        assertArrayEquals(content, Files.readAllBytes(stored));
    }

    @Test
    void deletesFilesIdempotentlyAndRejectsPathsOutsideStorageRoot() throws Exception {
        DatasetStorageService service = new DatasetStorageService(storageRoot.toString());
        Path stored = service.store("reports/report.pdf", "report".getBytes(java.nio.charset.StandardCharsets.UTF_8));

        service.delete("reports/report.pdf");
        service.delete("reports/report.pdf");

        assertTrue(Files.notExists(stored));
        assertThrows(java.io.IOException.class, () -> service.delete("../outside.csv"));
    }

    @Test
    void writesEmptyTablesWithTheirHeaders() throws Exception {
        DatasetStorageService service = new DatasetStorageService(storageRoot.toString());

        service.writeRecords("empty.csv", List.of("id", "value"), List.of());

        var stored = service.readStoredDatasetFromPath("empty.csv", null);
        assertEquals(List.of("id", "value"), stored.table().columns());
        assertTrue(stored.table().records().isEmpty());
    }

    @Test
    void mapsStoredDatasetSizeLimitToPayloadTooLarge() throws Exception {
        DatasetStorageService service = new DatasetStorageService(storageRoot.toString());
        StringBuilder csv = new StringBuilder("column0");
        for (int column = 1; column <= TabularFileParser.MAX_COLUMNS; column++) {
            csv.append(",column").append(column);
        }
        csv.append('\n');
        service.store("oversized.csv", csv.toString().getBytes(StandardCharsets.UTF_8));

        ResponseStatusException exception = assertThrows(
                ResponseStatusException.class,
                () -> service.readStoredDatasetFromPath("oversized.csv", null));

        assertEquals(HttpStatus.PAYLOAD_TOO_LARGE, exception.getStatusCode());
    }

    @Test
    void checksStoredSourceByteLimitBeforeReadingForProfiling() throws Exception {
        DatasetStorageService service = new DatasetStorageService(storageRoot.toString(), "3B");
        service.store("oversized-source.csv", "a,b\n".getBytes(StandardCharsets.UTF_8));

        ResponseStatusException exception = assertThrows(
                ResponseStatusException.class,
                () -> service.readStoredDatasetForAnalysisFromPath("oversized-source.csv", null));

        assertEquals(HttpStatus.PAYLOAD_TOO_LARGE, exception.getStatusCode());
    }

    @Test
    void keepsMalformedStoredTableAtUnprocessableEntity() throws Exception {
        DatasetStorageService service = new DatasetStorageService(storageRoot.toString());
        service.store("malformed.csv", "name,value\nitem,1,extra\n".getBytes(StandardCharsets.UTF_8));

        ResponseStatusException exception = assertThrows(
                ResponseStatusException.class,
                () -> service.readStoredDatasetFromPath("malformed.csv", null));

        assertEquals(HttpStatus.UNPROCESSABLE_ENTITY, exception.getStatusCode());
    }
}
