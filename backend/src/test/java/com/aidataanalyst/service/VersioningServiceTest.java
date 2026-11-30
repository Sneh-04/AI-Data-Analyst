package com.aidataanalyst.service;

import com.aidataanalyst.entity.Dataset;
import com.aidataanalyst.entity.DatasetVersion;
import com.aidataanalyst.entity.User;
import com.aidataanalyst.repository.DatasetRepository;
import com.aidataanalyst.repository.DatasetVersionRepository;
import com.aidataanalyst.repository.UserRepository;
import org.junit.jupiter.api.Test;

import java.util.LinkedHashMap;
import java.util.List;
import java.util.Map;
import java.util.Optional;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.mockito.Mockito.mock;
import static org.mockito.Mockito.verify;
import static org.mockito.Mockito.when;

class VersioningServiceTest {

    @Test
    void restoreUpdatesPersistedDatasetDimensionsToMatchRestoredVersion() throws Exception {
        DatasetRepository datasetRepository = mock(DatasetRepository.class);
        DatasetVersionRepository versionRepository = mock(DatasetVersionRepository.class);
        DatasetStorageService storageService = mock(DatasetStorageService.class);
        UserRepository userRepository = mock(UserRepository.class);
        User user = mock(User.class);
        Dataset dataset = new Dataset(2L, 3L, "source.csv", "source.csv", 4, 2);
        DatasetVersion version = new DatasetVersion(
                7L, 1, "dataset-7-version-1.csv", "clean:none", Map.of(), Map.of(), 3L);
        List<String> columns = List.of("value", "group");
        Map<String, Object> restoredRecord = new LinkedHashMap<>();
        restoredRecord.put("value", 1.0);
        restoredRecord.put("group", "A");
        List<Map<String, Object>> records = List.of(restoredRecord);
        var table = new TabularFileParser.ParsedTable(columns, records);

        when(userRepository.findByEmailIgnoreCase("analyst@example.test")).thenReturn(Optional.of(user));
        when(user.getId()).thenReturn(3L);
        when(datasetRepository.findActiveOwnedByIdForUpdate(7L, 3L)).thenReturn(Optional.of(dataset));
        when(versionRepository.findByDatasetIdAndVersionNumber(7L, 1)).thenReturn(Optional.of(version));
        when(storageService.readStoredDatasetFromPath("dataset-7-version-1.csv", 1))
                .thenReturn(new DatasetStorageService.StoredDataset(table, "version-hash", 1));

        VersioningService service = new VersioningService(
                datasetRepository, versionRepository, storageService, userRepository);

        Map<String, Object> result = service.restore(7L, 1, "analyst@example.test");

        assertEquals(1, result.get("versionNumber"));
        assertEquals(records, result.get("records"));
        assertEquals(1, dataset.getRowCount());
        assertEquals(2, dataset.getColumnCount());
        verify(storageService).writeRecords("source.csv", columns, records);
    }
}
