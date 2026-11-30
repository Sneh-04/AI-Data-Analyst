package com.aidataanalyst.service;

import com.aidataanalyst.entity.Dataset;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.beans.factory.annotation.Value;
import org.springframework.http.HttpStatus;
import org.springframework.stereotype.Service;
import org.springframework.util.unit.DataSize;
import org.springframework.web.server.ResponseStatusException;

import java.io.IOException;
import java.nio.channels.FileChannel;
import java.nio.file.AtomicMoveNotSupportedException;
import java.nio.file.StandardCopyOption;
import java.nio.file.StandardOpenOption;
import java.security.MessageDigest;
import java.security.NoSuchAlgorithmException;
import java.nio.file.Files;
import java.nio.file.Path;
import java.nio.file.LinkOption;
import java.util.HexFormat;
import java.util.List;
import java.util.Map;
import java.util.Locale;
import java.util.UUID;
import java.util.Comparator;
import java.util.stream.Stream;

@Service
public class DatasetStorageService {

    private final Path storageRoot;
    private final long maxAnalysisSourceBytes;

    public DatasetStorageService(@Value("${storage.local-path}") String storagePath) {
        this(storagePath, "20MB");
    }

    @Autowired
    public DatasetStorageService(@Value("${storage.local-path}") String storagePath,
                                 @Value("${spring.servlet.multipart.max-file-size:20MB}") String maxFileSize) {
        this.storageRoot = Path.of(storagePath).toAbsolutePath().normalize();
        this.maxAnalysisSourceBytes = "-1".equals(maxFileSize.trim())
                ? -1
                : DataSize.parse(maxFileSize).toBytes();
    }

    public Path store(String fileName, byte[] content) throws IOException {
        Files.createDirectories(storageRoot);
        Path target = storageRoot.resolve(fileName).normalize();
        if (!target.startsWith(storageRoot)) {
            throw new IOException("Invalid storage path");
        }
        Files.createDirectories(target.getParent());
        Files.write(target, content);
        return target;
    }

    public Path storeAtomically(String fileName, byte[] content) throws IOException {
        Path target = resolveStoragePath(fileName);
        Files.createDirectories(target.getParent());
        Path realRoot = storageRoot.toRealPath();
        Path realParent = target.getParent().toRealPath();
        if (!realParent.startsWith(realRoot)) {
            throw new IOException("Invalid storage path");
        }
        Path temporary = target.resolveSibling(target.getFileName() + ".stage-" + UUID.randomUUID());
        try {
            try (FileChannel channel = FileChannel.open(
                    temporary,
                    StandardOpenOption.CREATE_NEW,
                    StandardOpenOption.WRITE)) {
                java.nio.ByteBuffer buffer = java.nio.ByteBuffer.wrap(content);
                while (buffer.hasRemaining()) {
                    channel.write(buffer);
                }
                channel.force(true);
            }
            if (Files.exists(target, LinkOption.NOFOLLOW_LINKS)) {
                throw new IOException("Artifact already exists");
            }
            try {
                Files.move(temporary, target, StandardCopyOption.ATOMIC_MOVE);
            } catch (AtomicMoveNotSupportedException exception) {
                Files.move(temporary, target);
            }
            return target;
        } finally {
            Files.deleteIfExists(temporary);
        }
    }

    public Path publishStaged(String stagingPath, String artifactPath) throws IOException {
        Path staging = resolveStoragePath(stagingPath);
        Path target = resolveStoragePath(artifactPath);
        Path realRoot = storageRoot.toRealPath();
        Path stagingParent = staging.getParent().toRealPath();
        Path targetParent = target.getParent().toRealPath();
        if (!stagingParent.startsWith(realRoot)
                || !targetParent.startsWith(realRoot)
                || !stagingParent.equals(targetParent)
                || Files.isSymbolicLink(staging)
                || Files.exists(target, LinkOption.NOFOLLOW_LINKS)) {
            throw new IOException("Invalid artifact publication");
        }
        try {
            Files.move(staging, target, StandardCopyOption.ATOMIC_MOVE);
        } catch (AtomicMoveNotSupportedException exception) {
            Files.move(staging, target);
        }
        if (Files.exists(staging, LinkOption.NOFOLLOW_LINKS)
                || !Files.exists(target, LinkOption.NOFOLLOW_LINKS)) {
            throw new IOException("Artifact publication could not be verified");
        }
        return target;
    }

    public byte[] readArtifactBytes(String storagePath) throws IOException {
        Path target = resolveStoragePath(storagePath);
        Path realRoot = storageRoot.toRealPath();
        Path realTarget = target.toRealPath();
        if (!realTarget.startsWith(realRoot) || Files.isSymbolicLink(target)) {
            throw new IOException("Invalid storage path");
        }
        long fileSize = Files.size(target);
        if (maxAnalysisSourceBytes >= 0 && fileSize > maxAnalysisSourceBytes) {
            throw new DatasetSizeLimitException("Dataset exceeds the supported profiling size limit.");
        }
        return Files.readAllBytes(target);
    }

    public boolean exists(String storagePath) throws IOException {
        return Files.exists(resolveStoragePath(storagePath), LinkOption.NOFOLLOW_LINKS);
    }

    public byte[] serializeRecords(List<String> headers, List<Map<String, Object>> records) {
        StringBuilder csv = new StringBuilder();
        csv.append(headers.stream().map(this::escapeCsv).collect(java.util.stream.Collectors.joining(",")))
                .append('\n');
        for (Map<String, Object> record : records) {
            csv.append(headers.stream()
                    .map(header -> escapeCsv(record.get(header)))
                    .collect(java.util.stream.Collectors.joining(",")))
                    .append('\n');
        }
        return csv.toString().getBytes(java.nio.charset.StandardCharsets.UTF_8);
    }

    public void sweepDatasetArtifacts(Long datasetId) throws IOException {
        sweepDirectory("imputations/" + datasetId);
        sweepDirectory("reports/" + datasetId);
        sweepVersionArtifacts(datasetId);
    }

    private void sweepDirectory(String relativeDirectory) throws IOException {
        Path directory = resolveStoragePath(relativeDirectory);
        if (Files.notExists(directory, LinkOption.NOFOLLOW_LINKS)) {
            return;
        }
        Path realRoot = storageRoot.toRealPath();
        Path realParent = directory.getParent().toRealPath();
        if (!realParent.startsWith(realRoot)) {
            throw new IOException("Invalid imputation artifact directory");
        }
        if (Files.isSymbolicLink(directory) || !Files.isDirectory(directory, LinkOption.NOFOLLOW_LINKS)) {
            throw new IOException("Invalid imputation artifact directory");
        }
        try (Stream<Path> paths = Files.walk(directory)) {
            for (Path path : paths.sorted(Comparator.reverseOrder()).toList()) {
                if (Files.isSymbolicLink(path)) {
                    Files.deleteIfExists(path);
                } else {
                    Files.deleteIfExists(path);
                }
            }
        }
        if (Files.exists(directory, LinkOption.NOFOLLOW_LINKS)) {
            throw new IOException("Dataset artifact cleanup could not be verified");
        }
    }

    private void sweepVersionArtifacts(Long datasetId) throws IOException {
        if (Files.notExists(storageRoot, LinkOption.NOFOLLOW_LINKS)) {
            return;
        }
        String prefix = "dataset-" + datasetId + "-version-";
        try (Stream<Path> paths = Files.list(storageRoot)) {
            for (Path path : paths.filter(candidate ->
                    candidate.getFileName().toString().startsWith(prefix)).toList()) {
                delete(storageRoot.relativize(path).toString());
            }
        }
        try (Stream<Path> paths = Files.list(storageRoot)) {
            if (paths.anyMatch(candidate -> candidate.getFileName().toString().startsWith(prefix))) {
                throw new IOException("Dataset version cleanup could not be verified");
            }
        }
    }

    public void delete(String storagePath) throws IOException {
        Path relativePath = Path.of(storagePath);
        Path target = storageRoot.resolve(relativePath).normalize();
        if (relativePath.isAbsolute() || !target.startsWith(storageRoot) || target.equals(storageRoot)) {
            throw new IOException("Invalid storage path");
        }
        if (Files.notExists(target, LinkOption.NOFOLLOW_LINKS)) {
            return;
        }
        Path realRoot = storageRoot.toRealPath();
        Path realParent = target.getParent().toRealPath();
        if (!realParent.startsWith(realRoot)) {
            throw new IOException("Invalid storage path");
        }
        Files.deleteIfExists(target);
        if (Files.exists(target, LinkOption.NOFOLLOW_LINKS)) {
            throw new IOException("Artifact cleanup could not be verified");
        }
    }

    public Path writeRecords(String fileName, List<Map<String, Object>> records) throws IOException {
        List<String> headers = records.isEmpty() ? List.of() : List.copyOf(records.get(0).keySet());
        return writeRecords(fileName, headers, records);
    }

    public Path writeRecords(String fileName, List<String> headers,
                             List<Map<String, Object>> records) throws IOException {
        String extension = Path.of(fileName).getFileName().toString().toLowerCase(Locale.ROOT);
        if (extension.endsWith(".xls") || extension.endsWith(".xlsx")) {
            return store(fileName, TabularFileParser.writeExcel(fileName, headers, records));
        }
        StringBuilder csv = new StringBuilder();
        csv.append(headers.stream().map(this::escapeCsv).collect(java.util.stream.Collectors.joining(","))).append('\n');
        for (Map<String, Object> record : records) {
            csv.append(headers.stream()
                    .map(header -> escapeCsv(record.get(header)))
                    .collect(java.util.stream.Collectors.joining(","))).append('\n');
        }
        return store(fileName, csv.toString().getBytes(java.nio.charset.StandardCharsets.UTF_8));
    }

    public List<Map<String, Object>> readRecords(Dataset dataset) {
        return readRecordsFromPath(dataset.getStoragePath());
    }

    public List<Map<String, Object>> readRecordsFromPath(String storagePath) {
        return readStoredDatasetFromPath(storagePath, null).table().records();
    }

    public StoredDataset readStoredDatasetFromPath(String storagePath, Integer versionNumber) {
        return readStoredDatasetFromPath(storagePath, versionNumber, -1);
    }

    public StoredDataset readStoredDatasetForAnalysisFromPath(String storagePath, Integer versionNumber) {
        return readStoredDatasetFromPath(storagePath, versionNumber, maxAnalysisSourceBytes);
    }

    private StoredDataset readStoredDatasetFromPath(String storagePath, Integer versionNumber, long maxBytes) {
        Path file = storageRoot.resolve(storagePath).normalize();
        if (!file.startsWith(storageRoot)) {
            throw new ResponseStatusException(HttpStatus.INTERNAL_SERVER_ERROR, "Invalid dataset storage path");
        }
        try {
            long fileSize = Files.size(file);
            if (maxBytes >= 0 && fileSize > maxBytes) {
                throw new DatasetSizeLimitException("Dataset exceeds the supported profiling size limit.");
            }
            byte[] content = Files.readAllBytes(file);
            TabularFileParser.ParsedTable table = TabularFileParser.parse(storagePath, content);
            return new StoredDataset(table, sha256(content), versionNumber);
        } catch (IOException exception) {
            throw new ResponseStatusException(HttpStatus.NOT_FOUND, "Dataset file is unavailable", exception);
        } catch (DatasetSizeLimitException exception) {
            throw new ResponseStatusException(
                    HttpStatus.PAYLOAD_TOO_LARGE, "Dataset exceeds the supported profiling size limit.");
        } catch (IllegalArgumentException exception) {
            throw new ResponseStatusException(
                    HttpStatus.UNPROCESSABLE_ENTITY, "Stored dataset is invalid or unsupported.");
        }
    }

    private String escapeCsv(Object value) {
        String text = value == null ? "" : String.valueOf(value);
        return '"' + text.replace("\"", "\"\"") + '"';
    }

    public String sha256(byte[] content) {
        try {
            return HexFormat.of().formatHex(MessageDigest.getInstance("SHA-256").digest(content));
        } catch (NoSuchAlgorithmException exception) {
            throw new IllegalStateException("SHA-256 is unavailable", exception);
        }
    }

    private Path resolveStoragePath(String fileName) throws IOException {
        Path relativePath = Path.of(fileName);
        Path target = storageRoot.resolve(relativePath).normalize();
        if (relativePath.isAbsolute() || !target.startsWith(storageRoot) || target.equals(storageRoot)) {
            throw new IOException("Invalid storage path");
        }
        return target;
    }

    public record StoredDataset(TabularFileParser.ParsedTable table, String sha256, Integer versionNumber) {
    }
}
