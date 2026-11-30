package com.aidataanalyst.controller;

import com.aidataanalyst.entity.User;
import com.aidataanalyst.entity.Workspace;
import com.aidataanalyst.repository.DatasetRepository;
import com.aidataanalyst.repository.UserRepository;
import com.aidataanalyst.repository.WorkspaceRepository;
import com.aidataanalyst.service.DatasetStorageService;
import com.aidataanalyst.service.TabularFileParser;
import org.apache.poi.hssf.usermodel.HSSFWorkbook;
import org.apache.poi.xssf.usermodel.XSSFWorkbook;
import org.junit.jupiter.api.Test;
import org.springframework.mock.web.MockMultipartFile;
import org.springframework.security.core.Authentication;
import org.springframework.web.server.ResponseStatusException;

import java.io.ByteArrayOutputStream;
import java.util.Optional;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertThrows;
import static org.mockito.ArgumentMatchers.any;
import static org.junit.jupiter.api.Assertions.assertTrue;
import static org.mockito.Mockito.verify;
import static org.mockito.Mockito.mock;
import static org.mockito.Mockito.verifyNoInteractions;
import static org.mockito.Mockito.when;

class UploadControllerTest {

    @Test
    void rejectsNonRectangularCsvWithBadRequestBeforeStoringIt() {
        DatasetStorageService storageService = mock(DatasetStorageService.class);
        UserRepository userRepository = mock(UserRepository.class);
        WorkspaceRepository workspaceRepository = mock(WorkspaceRepository.class);
        User user = mock(User.class);
        when(userRepository.findByEmailIgnoreCase("analyst@example.test")).thenReturn(Optional.of(user));
        when(workspaceRepository.findFirstByOwnerIdOrderByIdAsc(user.getId()))
                .thenReturn(Optional.of(mock(Workspace.class)));
        Authentication authentication = mock(Authentication.class);
        when(authentication.getName()).thenReturn("analyst@example.test");
        UploadController controller = new UploadController(
                mock(DatasetRepository.class), storageService, userRepository, workspaceRepository,
                "20MB");
        MockMultipartFile file = new MockMultipartFile(
                "file", "dataset.csv", "text/csv", "name,value\nitem,1,extra".getBytes());

        ResponseStatusException exception = assertThrows(
                ResponseStatusException.class,
                () -> controller.upload(file, authentication));

        assertEquals(400, exception.getStatusCode().value());
        assertEquals("CSV row 2 has 3 columns; expected 2.", exception.getReason());
        verifyNoInteractions(storageService);
    }

    @Test
    void rejectsOversizedFileBeforeReadingOrCreatingStorageState() {
        DatasetRepository datasetRepository = mock(DatasetRepository.class);
        DatasetStorageService storageService = mock(DatasetStorageService.class);
        UserRepository userRepository = mock(UserRepository.class);
        WorkspaceRepository workspaceRepository = mock(WorkspaceRepository.class);
        UploadController controller = new UploadController(
                datasetRepository, storageService, userRepository, workspaceRepository, "3B");
        MockMultipartFile file = new MockMultipartFile(
                "file", "dataset.csv", "text/csv", "value\n1\n".getBytes());

        ResponseStatusException exception = assertThrows(
                ResponseStatusException.class,
                () -> controller.upload(file, mock(Authentication.class)));

        assertEquals(413, exception.getStatusCode().value());
        assertTrue(exception.getReason().contains("configured multipart size limit"));
        verifyNoInteractions(datasetRepository, storageService, userRepository, workspaceRepository);
    }

    @Test
    void rejectsCsvOverTheColumnLimitWithPayloadTooLargeBeforeCreatingWorkspace() {
        StringBuilder csv = new StringBuilder("column0");
        for (int column = 1; column <= TabularFileParser.MAX_COLUMNS; column++) {
            csv.append(",column").append(column);
        }
        csv.append('\n');

        DatasetRepository datasetRepository = mock(DatasetRepository.class);
        DatasetStorageService storageService = mock(DatasetStorageService.class);
        UserRepository userRepository = mock(UserRepository.class);
        WorkspaceRepository workspaceRepository = mock(WorkspaceRepository.class);
        User user = mock(User.class);
        when(userRepository.findByEmailIgnoreCase("analyst@example.test")).thenReturn(Optional.of(user));
        Authentication authentication = mock(Authentication.class);
        when(authentication.getName()).thenReturn("analyst@example.test");
        UploadController controller = new UploadController(
                datasetRepository, storageService, userRepository, workspaceRepository, "20MB");

        ResponseStatusException exception = assertThrows(
                ResponseStatusException.class,
                () -> controller.upload(
                        new MockMultipartFile("file", "dataset.csv", "text/csv", csv.toString().getBytes()),
                        authentication));

        assertEquals(413, exception.getStatusCode().value());
        verifyNoInteractions(datasetRepository, storageService, workspaceRepository);
    }

    @Test
    void rejectsInvalidExcelAsBadRequestWithoutStoringIt() {
        DatasetStorageService storageService = mock(DatasetStorageService.class);
        UserRepository userRepository = mock(UserRepository.class);
        WorkspaceRepository workspaceRepository = mock(WorkspaceRepository.class);
        User user = mock(User.class);
        when(userRepository.findByEmailIgnoreCase("analyst@example.test")).thenReturn(Optional.of(user));
        Authentication authentication = mock(Authentication.class);
        when(authentication.getName()).thenReturn("analyst@example.test");
        UploadController controller = new UploadController(
                mock(DatasetRepository.class), storageService, userRepository, workspaceRepository,
                "20MB");

        ResponseStatusException exception = assertThrows(
                ResponseStatusException.class,
                () -> controller.upload(
                        new MockMultipartFile("file", "invalid.xlsx", "application/octet-stream", new byte[]{1, 2}),
                        authentication));

        assertEquals(400, exception.getStatusCode().value());
        verifyNoInteractions(storageService, workspaceRepository);
    }

    @Test
    void storesTheOriginalLegacyXlsWorkbookAfterParsingIt() throws Exception {
        byte[] content;
        try (HSSFWorkbook workbook = new HSSFWorkbook(); ByteArrayOutputStream output = new ByteArrayOutputStream()) {
            var sheet = workbook.createSheet("Data");
            sheet.createRow(0).createCell(0).setCellValue("name");
            sheet.getRow(0).createCell(1).setCellValue("age");
            sheet.createRow(1).createCell(0).setCellValue("Ada");
            sheet.getRow(1).createCell(1).setCellValue(36);
            workbook.write(output);
            content = output.toByteArray();
        }

        DatasetStorageService storageService = mock(DatasetStorageService.class);
        DatasetRepository datasetRepository = mock(DatasetRepository.class);
        UserRepository userRepository = mock(UserRepository.class);
        WorkspaceRepository workspaceRepository = mock(WorkspaceRepository.class);
        User user = mock(User.class);
        Workspace workspace = mock(Workspace.class);
        when(user.getId()).thenReturn(42L);
        when(workspace.getId()).thenReturn(7L);
        when(userRepository.findByEmailIgnoreCase("analyst@example.test")).thenReturn(Optional.of(user));
        when(workspaceRepository.findFirstByOwnerIdOrderByIdAsc(42L)).thenReturn(Optional.of(workspace));
        when(datasetRepository.save(any())).thenAnswer(invocation -> {
            com.aidataanalyst.entity.Dataset saved = invocation.getArgument(0);
            com.aidataanalyst.entity.Dataset persisted = mock(com.aidataanalyst.entity.Dataset.class);
            when(persisted.getId()).thenReturn(11L);
            when(persisted.getFileName()).thenReturn(saved.getFileName());
            when(persisted.getRowCount()).thenReturn(saved.getRowCount());
            when(persisted.getColumnCount()).thenReturn(saved.getColumnCount());
            return persisted;
        });
        Authentication authentication = mock(Authentication.class);
        when(authentication.getName()).thenReturn("analyst@example.test");
        UploadController controller = new UploadController(
                datasetRepository, storageService, userRepository, workspaceRepository, "20MB");

        var response = controller.upload(
                new MockMultipartFile("file", "dataset.xls", "application/vnd.ms-excel", content),
                authentication);

        assertEquals(201, response.getStatusCode().value());
        assertEquals("dataset.xls", response.getBody().get("fileName"));
        assertEquals(1, response.getBody().get("rowCount"));
        assertEquals(2, response.getBody().get("columnCount"));
        var storedName = org.mockito.ArgumentCaptor.forClass(String.class);
        var storedBytes = org.mockito.ArgumentCaptor.forClass(byte[].class);
        verify(storageService).store(storedName.capture(), storedBytes.capture());
        assertTrue(storedName.getValue().endsWith(".xls"));
        org.junit.jupiter.api.Assertions.assertArrayEquals(content, storedBytes.getValue());
    }

    @Test
    void rejectsMalformedLegacyXlsAsBadRequestWithoutStoringIt() {
        DatasetStorageService storageService = mock(DatasetStorageService.class);
        UserRepository userRepository = mock(UserRepository.class);
        User user = mock(User.class);
        when(userRepository.findByEmailIgnoreCase("analyst@example.test")).thenReturn(Optional.of(user));
        UploadController controller = new UploadController(
                mock(DatasetRepository.class), storageService, userRepository,
                mock(WorkspaceRepository.class), "20MB");
        Authentication authentication = mock(Authentication.class);
        when(authentication.getName()).thenReturn("analyst@example.test");

        ResponseStatusException exception = assertThrows(
                ResponseStatusException.class,
                () -> controller.upload(
                        new MockMultipartFile("file", "corrupt.xls", "application/vnd.ms-excel", new byte[]{1, 2}),
                        authentication));

        assertEquals(400, exception.getStatusCode().value());
        verifyNoInteractions(storageService);
    }

    @Test
    void rejectsUnsupportedFormatAsBadRequest() {
        UploadController controller = new UploadController(
                mock(DatasetRepository.class), mock(DatasetStorageService.class),
                mock(UserRepository.class), mock(WorkspaceRepository.class), "20MB");

        ResponseStatusException exception = assertThrows(
                ResponseStatusException.class,
                () -> controller.upload(
                        new MockMultipartFile("file", "dataset.txt", "text/plain", "data".getBytes()),
                        mock(Authentication.class)));

        assertEquals(400, exception.getStatusCode().value());
    }

    @Test
    void storesTheOriginalXlsxWorkbookAfterParsingIt() throws Exception {
        byte[] content;
        try (XSSFWorkbook workbook = new XSSFWorkbook(); ByteArrayOutputStream output = new ByteArrayOutputStream()) {
            workbook.createSheet("Data").createRow(0).createCell(0).setCellValue("value");
            workbook.getSheetAt(0).createRow(1).createCell(0).setCellValue(3);
            workbook.write(output);
            content = output.toByteArray();
        }

        DatasetStorageService storageService = mock(DatasetStorageService.class);
        DatasetRepository datasetRepository = mock(DatasetRepository.class);
        UserRepository userRepository = mock(UserRepository.class);
        WorkspaceRepository workspaceRepository = mock(WorkspaceRepository.class);
        User user = mock(User.class);
        Workspace workspace = mock(Workspace.class);
        when(user.getId()).thenReturn(42L);
        when(workspace.getId()).thenReturn(7L);
        when(userRepository.findByEmailIgnoreCase("analyst@example.test")).thenReturn(Optional.of(user));
        when(workspaceRepository.findFirstByOwnerIdOrderByIdAsc(42L)).thenReturn(Optional.of(workspace));
        when(datasetRepository.save(any())).thenAnswer(invocation -> {
            com.aidataanalyst.entity.Dataset saved = invocation.getArgument(0);
            com.aidataanalyst.entity.Dataset persisted = mock(com.aidataanalyst.entity.Dataset.class);
            when(persisted.getId()).thenReturn(11L);
            when(persisted.getFileName()).thenReturn(saved.getFileName());
            when(persisted.getRowCount()).thenReturn(saved.getRowCount());
            when(persisted.getColumnCount()).thenReturn(saved.getColumnCount());
            return persisted;
        });
        Authentication authentication = mock(Authentication.class);
        when(authentication.getName()).thenReturn("analyst@example.test");
        UploadController controller = new UploadController(
                datasetRepository, storageService, userRepository, workspaceRepository, "20MB");
        MockMultipartFile file = new MockMultipartFile(
                "file", "dataset.xlsx", "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet", content);

        var response = controller.upload(file, authentication);

        assertEquals(201, response.getStatusCode().value());
        assertEquals(1, response.getBody().get("rowCount"));
        assertEquals(1, response.getBody().get("columnCount"));
        var storedName = org.mockito.ArgumentCaptor.forClass(String.class);
        var storedBytes = org.mockito.ArgumentCaptor.forClass(byte[].class);
        verify(storageService).store(storedName.capture(), storedBytes.capture());
        assertTrue(storedName.getValue().endsWith(".xlsx"));
        org.junit.jupiter.api.Assertions.assertArrayEquals(content, storedBytes.getValue());
    }
}
