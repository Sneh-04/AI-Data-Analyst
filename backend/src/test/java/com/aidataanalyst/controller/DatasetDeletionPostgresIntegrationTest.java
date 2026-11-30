package com.aidataanalyst.controller;

import com.aidataanalyst.entity.User;
import com.aidataanalyst.repository.UserRepository;
import com.aidataanalyst.security.JwtService;
import com.aidataanalyst.dto.ImputationOptions;
import com.aidataanalyst.service.DatasetArtifactWriterRegistry;
import com.aidataanalyst.service.DatasetArtifactWorkerSupervisor;
import com.aidataanalyst.service.DatasetDeletionService;
import com.aidataanalyst.service.DatasetStorageService;
import com.aidataanalyst.service.ImputationReservationTransactionService;
import com.aidataanalyst.service.ImputationRunTransactionService;
import com.aidataanalyst.service.ImputationSourceCaptureTransactionService;
import com.fasterxml.jackson.databind.JsonNode;
import com.fasterxml.jackson.databind.ObjectMapper;
import com.aidataanalyst.Application;
import com.sun.net.httpserver.HttpServer;
import org.flywaydb.core.Flyway;
import org.flywaydb.core.api.MigrationVersion;
import org.junit.jupiter.api.AfterAll;
import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;

import org.springframework.boot.test.system.CapturedOutput;
import org.springframework.boot.test.system.OutputCaptureExtension;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.WebApplicationType;
import org.springframework.boot.builder.SpringApplicationBuilder;
import org.springframework.boot.test.autoconfigure.web.servlet.AutoConfigureMockMvc;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.boot.test.mock.mockito.MockBean;
import org.springframework.context.ConfigurableApplicationContext;
import org.springframework.http.MediaType;
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.mock.web.MockMultipartFile;
import org.springframework.test.context.DynamicPropertyRegistry;
import org.springframework.test.context.DynamicPropertySource;
import org.springframework.test.web.servlet.MockMvc;
import org.springframework.test.web.servlet.MvcResult;
import org.testcontainers.containers.PostgreSQLContainer;
import org.testcontainers.utility.DockerImageName;
import org.junit.jupiter.api.extension.ExtendWith;

import javax.sql.DataSource;
import java.io.IOException;
import java.net.InetSocketAddress;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;
import java.time.Duration;
import java.util.Comparator;
import java.util.List;
import java.util.Map;
import java.util.UUID;
import java.util.concurrent.CountDownLatch;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.Future;
import java.util.concurrent.TimeUnit;
import java.util.concurrent.TimeoutException;
import java.util.concurrent.atomic.AtomicBoolean;
import java.util.concurrent.atomic.AtomicReference;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertFalse;
import static org.junit.jupiter.api.Assertions.assertThrows;
import static org.junit.jupiter.api.Assertions.assertTrue;
import static org.mockito.ArgumentMatchers.any;
import static org.mockito.ArgumentMatchers.anyLong;
import static org.mockito.Mockito.doAnswer;
import static org.mockito.Mockito.when;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.delete;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.get;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.multipart;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.post;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.status;

@ExtendWith(OutputCaptureExtension.class)
@SpringBootTest
@AutoConfigureMockMvc
class DatasetDeletionPostgresIntegrationTest {

    private static final String JWT_SECRET = "integration-jwt-secret-0123456789abcdef";
    private static final String INTERNAL_API_KEY = "integration-ml-key-0123456789abcdef";
    private static final Path STORAGE_ROOT = Path.of(
            System.getProperty("java.io.tmpdir"), "dataset-deletion-it-" + UUID.randomUUID());

    private static final AtomicBoolean mlServiceAuthenticated = new AtomicBoolean();
    private static final AtomicReference<String> chatRequestBody = new AtomicReference<>();
    private static final AtomicReference<String> healthScoreFailureMarker = new AtomicReference<>();
    private static PostgreSQLContainer<?> postgresContainer;
    private static HttpServer mlService;
    private static String datasourceUrl;
    private static String datasourceUsername;
    private static String datasourcePassword;

    @DynamicPropertySource
    static void configureProperties(DynamicPropertyRegistry registry) {
        String jdbcUrl = System.getenv("DELETION_TEST_JDBC_URL");
        String username = System.getenv("DELETION_TEST_DB_USERNAME");
        String password = System.getenv("DELETION_TEST_DB_PASSWORD");
        boolean dockerProvidedDatabase = jdbcUrl != null && username != null && password != null;
        if (!dockerProvidedDatabase) {
            try {
                postgresContainer = new PostgreSQLContainer<>(
                        DockerImageName.parse("pgvector/pgvector:pg16").asCompatibleSubstituteFor("postgres"));
                postgresContainer.start();
                jdbcUrl = postgresContainer.getJdbcUrl();
                username = postgresContainer.getUsername();
                password = postgresContainer.getPassword();
            } catch (Exception exception) {
                throw new IllegalStateException(
                        "PostgreSQL integration tests require Docker or DELETION_TEST_JDBC_URL, "
                                + "DELETION_TEST_DB_USERNAME, and DELETION_TEST_DB_PASSWORD",
                        exception);
            }
        }
        datasourceUrl = jdbcUrl;
        datasourceUsername = username;
        datasourcePassword = password;
        try {
            mlService = HttpServer.create(new InetSocketAddress("127.0.0.1", 0), 0);
            mlService.createContext("/api/ml/", exchange -> {
                if (!INTERNAL_API_KEY.equals(exchange.getRequestHeaders().getFirst("X-Internal-Key"))) {
                    exchange.sendResponseHeaders(401, -1);
                    exchange.close();
                    return;
                }
                mlServiceAuthenticated.set(true);
                String path = exchange.getRequestURI().getPath();
                byte[] requestBody = exchange.getRequestBody().readAllBytes();
                if ("/api/ml/chat/ask".equals(path)) {
                    chatRequestBody.set(new String(requestBody, StandardCharsets.UTF_8));
                }
                byte[] response = switch (path) {
                    case "/api/ml/cleaning/clean" -> """
                            {"cleaned_records":[{"amount":10,"region":"west"}],"summary":{"rows":1}}
                            """.getBytes(StandardCharsets.UTF_8);
                    case "/api/ml/health/score" -> """
                            {"score":95,"grade":"A"}
                            """.getBytes(StandardCharsets.UTF_8);
                    case "/api/ml/forecasting/run" -> """
                            {"forecast":[{"month":"2026-01","amount":12}],"model_used":"test"}
                            """.getBytes(StandardCharsets.UTF_8);
                    case "/api/ml/chat/ask" -> """
                            {"answer":"Synthetic integration-test summary"}
                            """.getBytes(StandardCharsets.UTF_8);
                    case "/api/ml/reports/generate" ->
                            "%PDF-1.4 integration fixture".getBytes(StandardCharsets.UTF_8);
                    default -> new byte[0];
                };
                if ("/api/ml/health/score".equals(path) && healthScoreFailureMarker.get() != null) {
                    response = ("{\"detail\":\"" + healthScoreFailureMarker.get() + "\"}")
                            .getBytes(StandardCharsets.UTF_8);
                }
                exchange.getResponseHeaders().set(
                        "Content-Type", path.endsWith("/reports/generate") ? "application/pdf" : "application/json");
                int statusCode = "/api/ml/health/score".equals(path)
                        && healthScoreFailureMarker.get() != null ? 500 : 200;
                exchange.sendResponseHeaders(statusCode, response.length);
                try (var output = exchange.getResponseBody()) {
                    output.write(response);
                }
            });
            mlService.start();
        } catch (IOException exception) {
            throw new IllegalStateException("Unable to start local ML-service test fixture", exception);
        }
        String mlServiceUrl = "http://127.0.0.1:" + mlService.getAddress().getPort();
        registry.add("spring.datasource.url", () -> datasourceUrl);
        registry.add("spring.datasource.username", () -> datasourceUsername);
        registry.add("spring.datasource.password", () -> datasourcePassword);
        registry.add("spring.jpa.hibernate.ddl-auto", () -> "validate");
        registry.add("spring.flyway.enabled", () -> "true");
        registry.add("spring.flyway.baseline-on-migrate", () -> "false");
        registry.add("jwt.secret", () -> JWT_SECRET);
        registry.add("spring.security.user.password", () -> "phase7c-test-only-password");
        registry.add("INTERNAL_API_KEY", () -> INTERNAL_API_KEY);
        registry.add("chat.enabled", () -> "true");
        registry.add("ml.service.base-url", () -> mlServiceUrl);
        registry.add("storage.local-path", () -> STORAGE_ROOT.toString());
    }

    @Autowired
    private MockMvc mockMvc;

    @Autowired
    private JdbcTemplate jdbcTemplate;

    @Autowired
    private UserRepository userRepository;

    @Autowired
    private JwtService jwtService;

    @Autowired
    private ObjectMapper objectMapper;

    @Autowired
    private DataSource dataSource;

    @Autowired
    private DatasetArtifactWriterRegistry artifactWriterRegistry;

    @Autowired
    private DatasetDeletionService deletionService;

    @Autowired
    private ImputationReservationTransactionService reservationService;

    @Autowired
    private ImputationSourceCaptureTransactionService sourceCaptureService;

    @Autowired
    private ImputationRunTransactionService runTransactionService;

    @Autowired
    private DatasetStorageService storageService;

    @MockBean
    private DatasetArtifactWorkerSupervisor workerSupervisor;

    private User owner;
    private User otherUser;

    @BeforeEach
    void createUsers() throws Exception {
        when(workerSupervisor.stopAndReap(anyLong(), any(Duration.class)))
                .thenAnswer(invocation -> new DatasetArtifactWorkerSupervisor.StopReapReceipt(
                        invocation.getArgument(0),
                        "synthetic-test-inventory",
                        "synthetic-test-evidence",
                        true,
                        true,
                        0,
                        0,
                        0,
                        java.time.Instant.now()));
        owner = userRepository.save(new User("owner-" + UUID.randomUUID() + "@test.invalid", "hash", "Owner"));
        otherUser = userRepository.save(
                new User("other-" + UUID.randomUUID() + "@test.invalid", "hash", "Other"));
    }

    @AfterAll
    static void removeTemporaryStorage() throws IOException {
        if (mlService != null) {
            mlService.stop(0);
        }
        if (postgresContainer != null) {
            postgresContainer.stop();
        }
        if (Files.exists(STORAGE_ROOT)) {
            try (var paths = Files.walk(STORAGE_ROOT)) {
                for (Path path : paths.sorted(Comparator.reverseOrder()).toList()) {
                    Files.deleteIfExists(path);
                }
            }
        }
    }

    @Test
    void appliesMigrationsThenDeletesAllDatasetRowsAndFilesAndBlocksOtherUsers() throws Exception {
        UploadedDataset uploaded = generateRelatedArtifacts(uploadDataset(owner), owner.getId());

        assertEquals(1, count("dataset_health_scores", uploaded.datasetId()));
        assertEquals(1, count("dataset_versions", uploaded.datasetId()));
        assertEquals(1, count("dashboards", uploaded.datasetId()));
        assertEquals(1, count("forecasts", uploaded.datasetId()));
        assertEquals(1, count("reports", uploaded.datasetId()));
        assertEquals(1, count("chat_sessions", uploaded.datasetId()));
        assertEquals(2, jdbcTemplate.queryForObject(
                "select count(*) from chat_messages where session_id = ?", Integer.class, uploaded.chatSessionId()));
        assertEquals(1, jdbcTemplate.queryForObject(
                "select count(*) from datasets where id = ? and schema_embedding_openai is not null",
                Integer.class, uploaded.datasetId()));
        assertEquals(1, jdbcTemplate.queryForObject(
                "select count(*) from datasets where id = ? and schema_embedding_ollama is not null",
                Integer.class, uploaded.datasetId()));
        assertTrue(mlServiceAuthenticated.get());
        assertEquals(uploaded.datasetId(),
                objectMapper.readTree(chatRequestBody.get()).get("dataset_id").asLong());

        mockMvc.perform(get("/api/datasets/{id}/records", uploaded.datasetId())
                        .header("Authorization", bearer(owner)))
                .andExpect(status().isOk());

        mockMvc.perform(get("/api/datasets/{id}/records", uploaded.datasetId())
                        .header("Authorization", bearer(otherUser)))
                .andExpect(status().isNotFound());
        mockMvc.perform(get("/api/datasets/{id}/versions", uploaded.datasetId())
                        .header("Authorization", bearer(owner)))
                .andExpect(status().isOk());
        mockMvc.perform(delete("/api/datasets/{id}", uploaded.datasetId())
                        .header("Authorization", bearer(otherUser)))
                .andExpect(status().isNotFound());
        mockMvc.perform(get("/api/datasets/{id}/versions", uploaded.datasetId())
                        .header("Authorization", bearer(otherUser)))
                .andExpect(status().isNotFound());
        mockMvc.perform(get("/api/datasets/{id}/health-score/history", uploaded.datasetId())
                        .header("Authorization", bearer(otherUser)))
                .andExpect(status().isNotFound());
        mockMvc.perform(post("/api/datasets/{id}/clean", uploaded.datasetId())
                        .header("Authorization", bearer(otherUser))
                        .contentType(MediaType.APPLICATION_JSON)
                        .content("{}"))
                .andExpect(status().isNotFound());
        mockMvc.perform(post("/api/datasets/{id}/health-score", uploaded.datasetId())
                        .header("Authorization", bearer(otherUser))
                        .contentType(MediaType.APPLICATION_JSON)
                        .content("{}"))
                .andExpect(status().isNotFound());
        mockMvc.perform(post("/api/datasets/{id}/forecast", uploaded.datasetId())
                        .header("Authorization", bearer(otherUser))
                        .contentType(MediaType.APPLICATION_JSON)
                        .content("{}"))
                .andExpect(status().isNotFound());
        mockMvc.perform(post("/api/datasets/{id}/chat", uploaded.datasetId())
                        .header("Authorization", bearer(otherUser))
                        .contentType(MediaType.APPLICATION_JSON)
                        .content("{\"dataset_id\":999,\"question\":\"read\"}"))
                .andExpect(status().isNotFound());
        mockMvc.perform(post("/api/datasets/{id}/reports", uploaded.datasetId())
                        .header("Authorization", bearer(otherUser))
                        .contentType(MediaType.APPLICATION_JSON)
                        .content("{\"format\":\"PDF\"}"))
                .andExpect(status().isNotFound());
        assertEquals(1, count("datasets", uploaded.datasetId()));
        assertTrue(Files.exists(uploaded.sourceFile()));
        long previousDeletionJobId = latestDeletionJobId();

        mockMvc.perform(delete("/api/datasets/{id}", uploaded.datasetId())
                        .header("Authorization", bearer(owner)))
                .andExpect(status().isNoContent());

        assertEquals(0, count("datasets", uploaded.datasetId()));
        assertEquals(0, count("dataset_health_scores", uploaded.datasetId()));
        assertEquals(0, count("dataset_versions", uploaded.datasetId()));
        assertEquals(0, count("dashboards", uploaded.datasetId()));
        assertEquals(0, count("forecasts", uploaded.datasetId()));
        assertEquals(0, count("reports", uploaded.datasetId()));
        assertEquals(0, count("chat_sessions", uploaded.datasetId()));
        assertEquals(0, jdbcTemplate.queryForObject(
                "select count(*) from chat_messages where session_id = ?", Integer.class, uploaded.chatSessionId()));
        assertFalse(Files.exists(uploaded.sourceFile()));
        assertFalse(Files.exists(uploaded.versionFile()));
        assertFalse(Files.exists(uploaded.reportFile()));
        long deletionJobId = jdbcTemplate.queryForObject(
                "select max(id) from dataset_deletion_jobs where id > ?", Long.class, previousDeletionJobId);
        assertEquals("COMPLETED", jdbcTemplate.queryForObject(
                "select status from dataset_deletion_jobs where id = ?", String.class, deletionJobId));
        assertEquals(1, jdbcTemplate.queryForObject("""
                select count(*) from dataset_deletion_jobs
                where id = ? and dataset_id is null and requested_by_id is null and completed_at is not null
                """, Integer.class, deletionJobId));

        mockMvc.perform(get("/api/datasets/{id}/records", uploaded.datasetId())
                        .header("Authorization", bearer(owner)))
                .andExpect(status().isNotFound());
        mockMvc.perform(get("/api/datasets/{id}/versions", uploaded.datasetId())
                        .header("Authorization", bearer(owner)))
                .andExpect(status().isNotFound());
        mockMvc.perform(get("/api/datasets/{id}/health-score/history", uploaded.datasetId())
                        .header("Authorization", bearer(owner)))
                .andExpect(status().isNotFound());
        mockMvc.perform(post("/api/datasets/{id}/clean", uploaded.datasetId())
                        .header("Authorization", bearer(owner))
                        .contentType(MediaType.APPLICATION_JSON)
                        .content("{}"))
                .andExpect(status().isNotFound());
        mockMvc.perform(post("/api/datasets/{id}/health-score", uploaded.datasetId())
                        .header("Authorization", bearer(owner))
                        .contentType(MediaType.APPLICATION_JSON)
                        .content("{}"))
                .andExpect(status().isNotFound());
        mockMvc.perform(post("/api/datasets/{id}/forecast", uploaded.datasetId())
                        .header("Authorization", bearer(owner))
                        .contentType(MediaType.APPLICATION_JSON)
                        .content("{\"date_column\":\"month\",\"value_column\":\"amount\"}"))
                .andExpect(status().isNotFound());
        mockMvc.perform(post("/api/datasets/{id}/chat", uploaded.datasetId())
                        .header("Authorization", bearer(owner))
                        .contentType(MediaType.APPLICATION_JSON)
                        .content("{\"dataset_id\":999,\"question\":\"read\"}"))
                .andExpect(status().isNotFound());
        mockMvc.perform(post("/api/datasets/{id}/reports", uploaded.datasetId())
                        .header("Authorization", bearer(owner))
                        .contentType(MediaType.APPLICATION_JSON)
                        .content("{\"format\":\"PDF\"}"))
                .andExpect(status().isNotFound());
        mockMvc.perform(delete("/api/datasets/{id}", uploaded.datasetId())
                        .header("Authorization", bearer(owner)))
                .andExpect(status().isNotFound());
    }

    @Test
    void v3RedactsCompletedJobsFromPopulatedV2WithoutChangingRetryableJobs() {
        String schema = "deletion_upgrade_" + UUID.randomUUID().toString().replace("-", "");
        jdbcTemplate.execute("create schema " + schema);
        try {
            Flyway.configure()
                    .dataSource(datasourceUrl, datasourceUsername, datasourcePassword)
                    .schemas(schema)
                    .defaultSchema(schema)
                    .locations("classpath:db/migration")
                    .target(MigrationVersion.fromVersion("2"))
                    .load()
                    .migrate();

            String users = schema + ".users";
            String workspaces = schema + ".workspaces";
            String datasets = schema + ".datasets";
            String jobs = schema + ".dataset_deletion_jobs";
            Long userId = jdbcTemplate.queryForObject(
                    "insert into " + users + " (email, password_hash) values (?, ?) returning id",
                    Long.class, "migration-owner-" + UUID.randomUUID() + "@test.invalid", "hash");
            Long workspaceId = jdbcTemplate.queryForObject(
                    "insert into " + workspaces + " (name, owner_id) values (?, ?) returning id",
                    Long.class, "migration-workspace", userId);
            Long pendingDatasetId = jdbcTemplate.queryForObject(
                    "insert into " + datasets
                            + " (workspace_id, uploaded_by, file_name, storage_path, deletion_status)"
                            + " values (?, ?, ?, ?, 'DELETING') returning id",
                    Long.class, workspaceId, userId, "pending.csv", "pending.csv");
            Long completedJobId = jdbcTemplate.queryForObject(
                    "insert into " + jobs
                            + " (dataset_id, requested_by_id, status, completed_at)"
                            + " values (?, ?, 'COMPLETED', now()) returning id",
                    Long.class, 900001L, 910001L);
            Long pendingJobId = jdbcTemplate.queryForObject(
                    "insert into " + jobs
                            + " (dataset_id, requested_by_id, status)"
                            + " values (?, ?, 'FAILED') returning id",
                    Long.class, pendingDatasetId, userId);

            Flyway.configure()
                    .dataSource(datasourceUrl, datasourceUsername, datasourcePassword)
                    .schemas(schema)
                    .defaultSchema(schema)
                    .locations("classpath:db/migration")
                    .load()
                    .migrate();

            assertEquals(1, jdbcTemplate.queryForObject("""
                    select count(*) from %s
                    where id = ? and status = 'COMPLETED' and dataset_id is null
                        and requested_by_id is null and completed_at is not null
                    """.formatted(jobs), Integer.class, completedJobId));
            assertEquals(1, jdbcTemplate.queryForObject("""
                    select count(*) from %s
                    where id = ? and status = 'FAILED' and dataset_id = ?
                        and requested_by_id = ? and completed_at is null
                    """.formatted(jobs), Integer.class, pendingJobId, pendingDatasetId, userId));
            assertEquals(1, jdbcTemplate.queryForObject(
                    "select count(*) from " + datasets + " where id = ? and deletion_status = 'DELETING'",
                    Integer.class, pendingDatasetId));
        } finally {
            jdbcTemplate.execute("drop schema if exists " + schema + " cascade");
        }
    }

    @Test
    void persistedDeletionFailureCanBeRetriedAfterTheStorageErrorIsResolved() throws Exception {
        UploadedDataset uploaded = uploadDataset(owner);
        Files.delete(uploaded.sourceFile());
        Files.createDirectory(uploaded.sourceFile());
        Path obstruction = uploaded.sourceFile().resolve("not-empty");
        Files.writeString(obstruction, "retry fixture");

        mockMvc.perform(delete("/api/datasets/{id}", uploaded.datasetId())
                        .header("Authorization", bearer(owner)))
                .andExpect(status().isInternalServerError());

        assertEquals("DELETING", jdbcTemplate.queryForObject(
                "select deletion_status from datasets where id = ?", String.class, uploaded.datasetId()));
        assertEquals("FAILED", jdbcTemplate.queryForObject(
                "select status from dataset_deletion_jobs where dataset_id = ?", String.class, uploaded.datasetId()));
        assertEquals(1, jdbcTemplate.queryForObject("""
                select count(*) from dataset_deletion_jobs
                where dataset_id = ? and requested_by_id = ? and completed_at is null
                """, Integer.class, uploaded.datasetId(), owner.getId()));
        Long deletionJobId = jdbcTemplate.queryForObject(
                "select id from dataset_deletion_jobs where dataset_id = ?", Long.class, uploaded.datasetId());
        mockMvc.perform(get("/api/datasets/{id}/records", uploaded.datasetId())
                        .header("Authorization", bearer(owner)))
                .andExpect(status().isNotFound());

        Files.delete(obstruction);
        try (ConfigurableApplicationContext restartedApplication = new SpringApplicationBuilder(Application.class)
                .web(WebApplicationType.NONE)
                .run(
                        "--spring.datasource.url=" + datasourceUrl,
                        "--spring.datasource.username=" + datasourceUsername,
                        "--spring.datasource.password=" + datasourcePassword,
                        "--spring.jpa.hibernate.ddl-auto=validate",
                        "--spring.flyway.baseline-on-migrate=false",
                        "--jwt.secret=" + JWT_SECRET,
                        "--spring.security.user.password=phase7c-test-only-password",
                        "--INTERNAL_API_KEY=" + INTERNAL_API_KEY,
                        "--ml.service.base-url=http://127.0.0.1:" + mlService.getAddress().getPort(),
                        "--storage.local-path=" + STORAGE_ROOT)) {
            new com.aidataanalyst.service.DatasetDeletionService(
                    restartedApplication.getBean(
                            com.aidataanalyst.service.DatasetDeletionTransactionService.class),
                    restartedApplication.getBean(com.aidataanalyst.service.DatasetStorageService.class),
                    restartedApplication.getBean(DatasetArtifactWriterRegistry.class),
                    (datasetId, timeout) -> new DatasetArtifactWorkerSupervisor.StopReapReceipt(
                            datasetId,
                            "synthetic-restart-test-inventory",
                            "synthetic-restart-test-evidence",
                            true,
                            true,
                            0,
                            0,
                            0,
                            java.time.Instant.now()))
                    .delete(uploaded.datasetId(), owner.getEmail());
        }

        assertEquals(0, count("datasets", uploaded.datasetId()));
        assertEquals("COMPLETED", jdbcTemplate.queryForObject(
                "select status from dataset_deletion_jobs where id = ?", String.class, deletionJobId));
        assertEquals(1, jdbcTemplate.queryForObject("""
                select count(*) from dataset_deletion_jobs
                where id = ? and dataset_id is null and requested_by_id is null and completed_at is not null
                """, Integer.class, deletionJobId));
    }

    @Test
    void postgresqlWriterGateDrainsWritersFromAnotherApplicationInstance() throws Exception {
        UploadedDataset uploaded = uploadDataset(owner);
        var otherInstanceRegistry = new DatasetArtifactWriterRegistry(dataSource);
        var lease = otherInstanceRegistry.begin(uploaded.datasetId());
        ExecutorService executor = Executors.newSingleThreadExecutor();
        try {
            Future<DatasetArtifactWriterRegistry.QuiesceReceipt> quiesce =
                    executor.submit(() -> artifactWriterRegistry.quiesceAndDrain(
                            uploaded.datasetId(), Duration.ofSeconds(3)));
            assertThrows(TimeoutException.class, () -> quiesce.get(200, TimeUnit.MILLISECONDS));
            lease.close();

            try (var receipt = quiesce.get(2, TimeUnit.SECONDS)) {
                assertTrue(receipt.quiescedAndDrained());
                assertEquals(0, receipt.remainingWriters());
            }

        } finally {
            lease.close();
            executor.shutdownNow();
        }
    }

    @Test
    void deletionRemainsPendingWhenSupervisorCannotProveWriterTermination() throws Exception {
        UploadedDataset uploaded = uploadDataset(owner);
        when(workerSupervisor.stopAndReap(anyLong(), any(Duration.class)))
                .thenThrow(new DatasetArtifactWorkerSupervisor.StopReapException(
                        "Synthetic test stop/reap failure."));

        mockMvc.perform(delete("/api/datasets/{id}", uploaded.datasetId())
                        .header("Authorization", bearer(owner)))
                .andExpect(status().isServiceUnavailable());

        assertEquals("DELETING", jdbcTemplate.queryForObject(
                "select deletion_status from datasets where id = ?", String.class, uploaded.datasetId()));
        assertEquals("FAILED", jdbcTemplate.queryForObject(
                "select status from dataset_deletion_jobs where dataset_id = ?",
                String.class, uploaded.datasetId()));
        assertTrue(Files.exists(uploaded.sourceFile()));
    }

    @Test
    void postgresqlDeletionAndReservationBothOrderingsAreFailClosed() throws Exception {
        UploadedDataset deletionFirst = uploadDataset(owner);
        DeletionAttempt deletion = pauseDeletionAfterPending(deletionFirst);
        try {
            assertThrows(org.springframework.web.server.ResponseStatusException.class,
                    () -> reserve(deletionFirst.datasetId(), "delete-wins-key"));
        } finally {
            releaseDeletion(deletion);
        }

        UploadedDataset reservationFirst = uploadDataset(owner);
        var first = reserve(reservationFirst.datasetId(), "reservation-wins-key");
        var replay = reserve(reservationFirst.datasetId(), "reservation-wins-key");
        assertTrue(first.created());
        assertFalse(replay.created());
        assertFalse(replay.processOwner());
        assertEquals(first.run().getRunId(), replay.run().getRunId());

        deletion = pauseDeletionAfterPending(reservationFirst);
        try {
            assertEquals("CANCELLED", jdbcTemplate.queryForObject(
                    "select state from imputation_runs where run_id = ?",
                    String.class, first.run().getRunId()));
            assertThrows(org.springframework.web.server.ResponseStatusException.class,
                    () -> reserve(reservationFirst.datasetId(), "after-delete-key"));
        } finally {
            releaseDeletion(deletion);
        }
    }

    @Test
    void postgresqlDeletionAndSourceCaptureBothOrderingsAreFailClosed() throws Exception {
        UploadedDataset deletionFirst = uploadDataset(owner);
        var blockedCapture = reserve(deletionFirst.datasetId(), "delete-before-capture");
        DeletionAttempt deletion = pauseDeletionAfterPending(deletionFirst);
        try {
            assertThrows(org.springframework.web.server.ResponseStatusException.class,
                    () -> sourceCaptureService.captureOrReuse(
                            deletionFirst.datasetId(), owner.getEmail(), blockedCapture.run().getRunId()));
            assertEquals(0, jdbcTemplate.queryForObject(
                    "select count(*) from imputation_source_snapshots where run_id = ?",
                    Integer.class, blockedCapture.run().getRunId()));
        } finally {
            releaseDeletion(deletion);
        }

        UploadedDataset captureFirst = uploadDataset(owner);
        var reserved = reserve(captureFirst.datasetId(), "capture-before-delete");
        var captured = sourceCaptureService.captureOrReuse(
                captureFirst.datasetId(), owner.getEmail(), reserved.run().getRunId());
        assertFalse(captured.failed());
        Path snapshot = STORAGE_ROOT.resolve(captured.artifactPath());
        assertTrue(Files.exists(snapshot));

        deletion = pauseDeletionAfterPending(captureFirst);
        try {
            assertTrue(Files.exists(snapshot));
        } finally {
            releaseDeletion(deletion);
        }
        assertFalse(Files.exists(snapshot));
    }

    @Test
    void postgresqlDeletionAndPublicationBothOrderingsAreFailClosed() throws Exception {
        UploadedDataset deletionFirst = uploadDataset(owner);
        var blocked = preparePublishingRun(deletionFirst.datasetId(), "delete-before-publish");
        DeletionAttempt deletion = pauseDeletionAfterPending(deletionFirst);
        try {
            assertThrows(org.springframework.web.server.ResponseStatusException.class,
                    () -> publish(deletionFirst.datasetId(), blocked));
            assertEquals(0, count("dataset_versions", deletionFirst.datasetId()));
            assertFalse(Files.exists(STORAGE_ROOT.resolve(
                    "imputations/" + deletionFirst.datasetId() + "/" + blocked.runId() + "/result-v1.csv")));
        } finally {
            releaseDeletion(deletion);
        }

        UploadedDataset publicationFirst = uploadDataset(owner);
        var publishing = preparePublishingRun(publicationFirst.datasetId(), "publish-before-delete");
        var published = publish(publicationFirst.datasetId(), publishing);
        Path result = STORAGE_ROOT.resolve(published.artifactPath());
        assertTrue(Files.exists(result));
        assertEquals(1, count("dataset_versions", publicationFirst.datasetId()));

        deletion = pauseDeletionAfterPending(publicationFirst);
        try {
            assertTrue(Files.exists(result));
        } finally {
            releaseDeletion(deletion);
        }
        assertFalse(Files.exists(result));
    }

    @Test
    void mlFailureDoesNotExposeDatasetContentInResponseOrLogs(CapturedOutput output) throws Exception {
        String marker = "PHASE7C_PRIVATE_DATA_MARKER";
        UploadedDataset uploaded = uploadDataset(owner, "amount,region\n10," + marker + "\n");
        healthScoreFailureMarker.set(marker);
        try {
            MvcResult result = mockMvc.perform(post("/api/datasets/{id}/health-score", uploaded.datasetId())
                            .header("Authorization", bearer(owner))
                            .contentType(MediaType.APPLICATION_JSON)
                            .content("{}"))
                    .andExpect(status().isBadGateway())
                    .andReturn();

            assertFalse(result.getResponse().getContentAsString().contains(marker));
            assertFalse(output.getAll().contains(marker));
        } finally {
            healthScoreFailureMarker.set(null);
        }
    }

    private UploadedDataset uploadDataset(User user) throws Exception {
        return uploadDataset(user, "amount,region\n10,west\n");
    }

    private ImputationReservationTransactionService.Reservation reserve(long datasetId, String key) {
        return reservationService.reserve(
                datasetId,
                owner.getEmail(),
                key,
                ImputationOptions.parse(Map.of(
                        "method", "nfcp_point_fill",
                        "categoricalPolicy", "mode")));
    }

    private PublishingRun preparePublishingRun(long datasetId, String key) {
        var reservation = reserve(datasetId, key);
        var captured = sourceCaptureService.captureOrReuse(
                datasetId, owner.getEmail(), reservation.run().getRunId());
        assertFalse(captured.failed());
        runTransactionService.startRunning(
                datasetId, owner.getEmail(), reservation.run().getRunId(),
                reservation.run().getFencingToken());
        runTransactionService.markPublishing(
                datasetId, owner.getEmail(), reservation.run().getRunId(),
                reservation.run().getFencingToken());
        return new PublishingRun(reservation.run().getRunId(), reservation.run().getFencingToken());
    }

    private ImputationRunTransactionService.PublishedResult publish(
            long datasetId, PublishingRun run) {
        List<String> columns = List.of("amount", "region");
        List<Map<String, Object>> records = List.of(Map.of("amount", 10, "region", "west"));
        byte[] output = storageService.serializeRecords(columns, records);
        return runTransactionService.publish(
                datasetId,
                owner.getEmail(),
                run.runId(),
                run.fencingToken(),
                columns,
                records,
                output,
                storageService.sha256(output),
                Map.of("rowCount", 1, "columnCount", 2),
                Map.of("configurationVersion", "nfcp_point_fill_v1"));
    }

    private DeletionAttempt pauseDeletionAfterPending(UploadedDataset uploaded) throws Exception {
        CountDownLatch supervisorEntered = new CountDownLatch(1);
        CountDownLatch allowSupervisor = new CountDownLatch(1);
        doAnswer(invocation -> {
            supervisorEntered.countDown();
            if (!allowSupervisor.await(5, TimeUnit.SECONDS)) {
                throw new DatasetArtifactWorkerSupervisor.StopReapException(
                        "Timed out waiting for integration-test release.");
            }
            return new DatasetArtifactWorkerSupervisor.StopReapReceipt(
                    uploaded.datasetId(),
                    "synthetic-concurrency-test-inventory",
                    "synthetic-concurrency-test-evidence",
                    true,
                    true,
                    0,
                    0,
                    0,
                    java.time.Instant.now());
        }).when(workerSupervisor).stopAndReap(anyLong(), any(Duration.class));
        ExecutorService executor = Executors.newSingleThreadExecutor();
        Future<?> future = executor.submit(() -> deletionService.delete(
                uploaded.datasetId(), owner.getEmail()));
        if (!supervisorEntered.await(5, TimeUnit.SECONDS)) {
            allowSupervisor.countDown();
            executor.shutdownNow();
            throw new IllegalStateException("Deletion did not reach the stop/reap barrier.");
        }
        assertEquals("DELETING", jdbcTemplate.queryForObject(
                "select deletion_status from datasets where id = ?",
                String.class, uploaded.datasetId()));
        return new DeletionAttempt(allowSupervisor, executor, future);
    }

    private void releaseDeletion(DeletionAttempt attempt) throws Exception {
        attempt.allowSupervisor().countDown();
        try {
            attempt.future().get(5, TimeUnit.SECONDS);
        } finally {
            attempt.executor().shutdownNow();
        }
    }

    private UploadedDataset uploadDataset(User user, String csv) throws Exception {
        MockMultipartFile file = new MockMultipartFile(
                "file", "sales.csv", "text/csv", csv.getBytes(StandardCharsets.UTF_8));
        MvcResult result = mockMvc.perform(multipart("/api/datasets/upload")
                        .file(file)
                        .header("Authorization", bearer(user)))
                .andExpect(status().isCreated())
                .andReturn();
        JsonNode response = objectMapper.readTree(result.getResponse().getContentAsByteArray());
        long datasetId = response.get("datasetId").asLong();
        String storagePath = jdbcTemplate.queryForObject(
                "select storage_path from datasets where id = ?", String.class, datasetId);
        Path sourceFile = STORAGE_ROOT.resolve(storagePath);
        return new UploadedDataset(datasetId, sourceFile, null, null, null);
    }

    private UploadedDataset generateRelatedArtifacts(UploadedDataset uploaded, long userId) throws Exception {
        long datasetId = uploaded.datasetId();
        mockMvc.perform(post("/api/datasets/{id}/clean", datasetId)
                        .header("Authorization", bearer(owner))
                        .contentType(MediaType.APPLICATION_JSON)
                        .content("{}"))
                .andExpect(status().isOk());
        mockMvc.perform(post("/api/datasets/{id}/health-score", datasetId)
                        .header("Authorization", bearer(owner))
                        .contentType(MediaType.APPLICATION_JSON)
                        .content("{}"))
                .andExpect(status().isOk());
        mockMvc.perform(post("/api/datasets/{id}/forecast", datasetId)
                        .header("Authorization", bearer(owner))
                        .contentType(MediaType.APPLICATION_JSON)
                        .content("{\"date_column\":\"month\",\"value_column\":\"amount\"}"))
                .andExpect(status().isOk());
        mockMvc.perform(post("/api/datasets/{id}/chat", datasetId)
                        .header("Authorization", bearer(owner))
                        .contentType(MediaType.APPLICATION_JSON)
                        .content("{\"question\":\"Summarize\",\"dataset_id\":999}"))
                .andExpect(status().isOk());
        mockMvc.perform(post("/api/datasets/{id}/reports", datasetId)
                        .header("Authorization", bearer(owner))
                        .contentType(MediaType.APPLICATION_JSON)
                        .content("{\"format\":\"PDF\"}"))
                .andExpect(status().isOk());

        jdbcTemplate.update("""
                insert into dashboards (dataset_id, created_by, title, layout_json)
                values (?, ?, 'Overview', '{}'::jsonb)
                """, datasetId, userId);

        String versionPath = jdbcTemplate.queryForObject(
                "select storage_path from dataset_versions where dataset_id = ?", String.class, datasetId);
        String reportPath = jdbcTemplate.queryForObject(
                "select storage_path from reports where dataset_id = ?", String.class, datasetId);
        long chatSessionId = jdbcTemplate.queryForObject(
                "select id from chat_sessions where dataset_id = ? order by id desc limit 1", Long.class, datasetId);
        String embedding = "[" + "0,".repeat(1535) + "0]";
        jdbcTemplate.update(
                "update datasets set schema_embedding_openai = ?::vector where id = ?", embedding, datasetId);
        String ollamaEmbedding = "[" + "0,".repeat(767) + "0]";
        jdbcTemplate.update(
                "update datasets set schema_embedding_ollama = ?::vector where id = ?", ollamaEmbedding, datasetId);

        return new UploadedDataset(
                datasetId,
                uploaded.sourceFile(),
                STORAGE_ROOT.resolve(versionPath),
                STORAGE_ROOT.resolve(reportPath),
                chatSessionId);
    }

    private int count(String table, long datasetId) {
        String idColumn = "datasets".equals(table) ? "id" : "dataset_id";
        return jdbcTemplate.queryForObject(
                "select count(*) from " + table + " where " + idColumn + " = ?", Integer.class, datasetId);
    }

    private long latestDeletionJobId() {
        return jdbcTemplate.queryForObject(
                "select coalesce(max(id), 0) from dataset_deletion_jobs", Long.class);
    }

    private String bearer(User user) {
        return "Bearer " + jwtService.generateToken(user.getEmail());
    }

    private record UploadedDataset(
            long datasetId, Path sourceFile, Path versionFile, Path reportFile, Long chatSessionId) {
    }

    private record PublishingRun(UUID runId, Long fencingToken) {
    }

    private record DeletionAttempt(
            CountDownLatch allowSupervisor,
            ExecutorService executor,
            Future<?> future) {
    }
}
