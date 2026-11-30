package com.aidataanalyst.controller;

import com.aidataanalyst.entity.Dataset;
import com.aidataanalyst.entity.User;
import com.aidataanalyst.entity.Workspace;
import com.aidataanalyst.repository.DatasetRepository;
import com.aidataanalyst.repository.UserRepository;
import com.aidataanalyst.repository.WorkspaceRepository;
import com.aidataanalyst.service.DatasetStorageService;
import com.aidataanalyst.service.DatasetSizeLimitException;
import com.aidataanalyst.service.TabularFileParser;
import jakarta.validation.constraints.NotNull;
import org.springframework.beans.factory.annotation.Value;
import org.springframework.http.HttpStatus;
import org.springframework.http.ResponseEntity;
import org.springframework.security.core.Authentication;
import org.springframework.util.unit.DataSize;
import org.springframework.web.bind.annotation.PostMapping;
import org.springframework.web.bind.annotation.RequestMapping;
import org.springframework.web.bind.annotation.RequestPart;
import org.springframework.web.bind.annotation.RestController;
import org.springframework.web.multipart.MultipartFile;
import org.springframework.web.server.ResponseStatusException;

import java.io.IOException;
import java.util.Map;
import java.util.Locale;
import java.util.UUID;

@RestController
@RequestMapping("/api/datasets")
public class UploadController {

    private final DatasetRepository datasetRepository;
    private final DatasetStorageService storageService;
    private final UserRepository userRepository;
    private final WorkspaceRepository workspaceRepository;
    private final String maxUploadSize;
    private final long maxUploadSizeBytes;

    public UploadController(DatasetRepository datasetRepository, DatasetStorageService storageService,
                            UserRepository userRepository, WorkspaceRepository workspaceRepository,
                            @Value("${spring.servlet.multipart.max-file-size:20MB}") String maxUploadSize) {
        this.datasetRepository = datasetRepository;
        this.storageService = storageService;
        this.userRepository = userRepository;
        this.workspaceRepository = workspaceRepository;
        this.maxUploadSize = maxUploadSize;
        this.maxUploadSizeBytes = "-1".equals(maxUploadSize.trim()) ? -1 : DataSize.parse(maxUploadSize).toBytes();
    }

    @PostMapping("/upload")
    public ResponseEntity<Map<String, Object>> upload(
            @RequestPart("file") @NotNull MultipartFile file,
            Authentication authentication) {
        if (file.isEmpty() || file.getOriginalFilename() == null) {
            throw new ResponseStatusException(HttpStatus.BAD_REQUEST, "A CSV or Excel file is required");
        }
        String originalFileName = file.getOriginalFilename();
        String normalizedFileName = originalFileName.toLowerCase(Locale.ROOT);
        String extension;
        if (normalizedFileName.endsWith(".csv")) {
            extension = ".csv";
        } else if (normalizedFileName.endsWith(".xls")) {
            extension = ".xls";
        } else if (normalizedFileName.endsWith(".xlsx")) {
            extension = ".xlsx";
        } else {
            throw new ResponseStatusException(HttpStatus.BAD_REQUEST, "Supported file formats are CSV, XLS, and XLSX.");
        }
        if (maxUploadSizeBytes >= 0 && file.getSize() > maxUploadSizeBytes) {
            throw new ResponseStatusException(HttpStatus.PAYLOAD_TOO_LARGE,
                    "Upload exceeds the configured multipart size limit. Maximum file size: "
                            + maxUploadSize + ".");
        }

        User user = userRepository.findByEmailIgnoreCase(authentication.getName())
                .orElseThrow(() -> new ResponseStatusException(HttpStatus.UNAUTHORIZED, "User is unavailable"));
        String storageName = UUID.randomUUID() + extension;
        try {
            byte[] content = file.getBytes();
            TabularFileParser.ParsedTable table;
            try {
                table = TabularFileParser.parse(storageName, content);
            } catch (DatasetSizeLimitException exception) {
                throw new ResponseStatusException(HttpStatus.PAYLOAD_TOO_LARGE, exception.getMessage(), exception);
            } catch (IllegalArgumentException exception) {
                throw new ResponseStatusException(HttpStatus.BAD_REQUEST, exception.getMessage(), exception);
            }
            Workspace workspace = workspaceRepository.findFirstByOwnerIdOrderByIdAsc(user.getId())
                    .orElseGet(() -> workspaceRepository.save(new Workspace("My Workspace", user.getId())));
            storageService.store(storageName, content);
            Dataset dataset = datasetRepository.save(new Dataset(
                    workspace.getId(), user.getId(), originalFileName, storageName,
                    table.rowCount(), table.columnCount(), storageService.sha256(content)));
            return ResponseEntity.status(HttpStatus.CREATED).body(Map.of(
                    "datasetId", dataset.getId(),
                    "fileName", dataset.getFileName(),
                    "rowCount", dataset.getRowCount(),
                    "columnCount", dataset.getColumnCount()));
        } catch (IOException exception) {
            throw new ResponseStatusException(HttpStatus.INTERNAL_SERVER_ERROR, "Unable to store dataset", exception);
        }
    }

}
