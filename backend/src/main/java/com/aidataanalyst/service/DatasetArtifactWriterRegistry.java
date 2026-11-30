package com.aidataanalyst.service;

import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.stereotype.Component;

import javax.sql.DataSource;
import java.nio.ByteBuffer;
import java.nio.charset.StandardCharsets;
import java.security.MessageDigest;
import java.security.NoSuchAlgorithmException;
import java.sql.Connection;
import java.sql.PreparedStatement;
import java.sql.ResultSet;
import java.sql.SQLException;
import java.time.Duration;
import java.util.concurrent.ConcurrentHashMap;
import java.util.concurrent.TimeUnit;

@Component
public class DatasetArtifactWriterRegistry {

    private static final Duration WRITER_LOCK_TIMEOUT = Duration.ofSeconds(30);
    private static final long LOCK_POLL_INTERVAL_NANOS = TimeUnit.MILLISECONDS.toNanos(10);

    private final DataSource dataSource;
    private final ConcurrentHashMap<Long, WriterState> states = new ConcurrentHashMap<>();

    public DatasetArtifactWriterRegistry() {
        this.dataSource = null;
    }

    @Autowired
    public DatasetArtifactWriterRegistry(DataSource dataSource) {
        this.dataSource = dataSource;
    }

    public WriterLease begin(Long datasetId) {
        WriterState state = states.computeIfAbsent(datasetId, ignored -> new WriterState());
        synchronized (state) {
            if (state.stopped) {
                throw new WriterFencedException();
            }
            state.activeWriters++;
        }

        try {
            DatabaseLock databaseLock = acquireDatabaseLock(datasetId, true, WRITER_LOCK_TIMEOUT);
            if (dataSource != null && databaseLock == null) {
                throw new WriterCoordinationUnavailableException(
                        "Timed out acquiring the dataset artifact writer lock.");
            }
            return new WriterLease(state, databaseLock);
        } catch (RuntimeException exception) {
            releaseLocalWriter(state);
            throw exception;
        }
    }

    public QuiesceReceipt quiesceAndDrain(Long datasetId, Duration timeout) {
        WriterState state = states.computeIfAbsent(datasetId, ignored -> new WriterState());
        long remaining = timeout.toNanos();
        long deadline = System.nanoTime() + remaining;
        synchronized (state) {
            state.stopped = true;
            while (state.activeWriters > 0 && remaining > 0) {
                try {
                    TimeUnit.NANOSECONDS.timedWait(state, remaining);
                } catch (InterruptedException exception) {
                    Thread.currentThread().interrupt();
                    return new QuiesceReceipt(false, state.activeWriters, null);
                }
                remaining = deadline - System.nanoTime();
            }
            if (state.activeWriters > 0) {
                return new QuiesceReceipt(false, state.activeWriters, null);
            }
        }

        if (dataSource == null) {
            return new QuiesceReceipt(true, 0, null);
        }
        DatabaseLock databaseLock = acquireDatabaseLock(
                datasetId, false, Duration.ofNanos(Math.max(0, deadline - System.nanoTime())));
        return databaseLock == null
                ? new QuiesceReceipt(false, -1, null)
                : new QuiesceReceipt(true, 0, databaseLock);
    }

    private DatabaseLock acquireDatabaseLock(Long datasetId, boolean shared, Duration timeout) {
        if (dataSource == null) {
            return null;
        }

        long lockKey = lockKey(datasetId);
        long deadline = System.nanoTime() + timeout.toNanos();
        Connection connection = null;
        try {
            connection = dataSource.getConnection();
            connection.setAutoCommit(false);
            String sql = shared
                    ? "SELECT pg_try_advisory_xact_lock_shared(?)"
                    : "SELECT pg_try_advisory_xact_lock(?)";
            while (true) {
                try (PreparedStatement statement = connection.prepareStatement(sql)) {
                    statement.setLong(1, lockKey);
                    try (ResultSet result = statement.executeQuery()) {
                        if (result.next() && result.getBoolean(1)) {
                            DatabaseLock acquired = new DatabaseLock(connection);
                            connection = null;
                            return acquired;
                        }
                    }
                }
                long remaining = deadline - System.nanoTime();
                if (remaining <= 0) {
                    rollbackAndClose(connection);
                    connection = null;
                    return null;
                }
                TimeUnit.NANOSECONDS.sleep(Math.min(remaining, LOCK_POLL_INTERVAL_NANOS));
            }
        } catch (SQLException | InterruptedException exception) {
            if (exception instanceof InterruptedException) {
                Thread.currentThread().interrupt();
            }
            closeAfterFailure(connection, exception);
            throw new WriterCoordinationUnavailableException(
                    "Unable to acquire the dataset artifact coordination lock.", exception);
        }
    }

    private long lockKey(Long datasetId) {
        try {
            byte[] digest = MessageDigest.getInstance("SHA-256").digest(
                    ("ai-data-analyst/dataset-artifact-writer/" + datasetId)
                            .getBytes(StandardCharsets.UTF_8));
            return ByteBuffer.wrap(digest).getLong();
        } catch (NoSuchAlgorithmException exception) {
            throw new IllegalStateException("SHA-256 is unavailable", exception);
        }
    }

    private void releaseLocalWriter(WriterState state) {
        synchronized (state) {
            state.activeWriters--;
            state.notifyAll();
        }
    }

    private static void rollbackAndClose(Connection connection) throws SQLException {
        SQLException failure = null;
        try {
            connection.rollback();
        } catch (SQLException exception) {
            failure = exception;
        }
        try {
            connection.close();
        } catch (SQLException exception) {
            if (failure == null) {
                failure = exception;
            } else {
                failure.addSuppressed(exception);
            }
        }
        if (failure != null) {
            throw failure;
        }
    }

    private void closeAfterFailure(Connection connection, Exception cause) {
        if (connection == null) {
            return;
        }
        try {
            rollbackAndClose(connection);
        } catch (SQLException closeException) {
            cause.addSuppressed(closeException);
        }
    }

    public static final class QuiesceReceipt implements AutoCloseable {
        private final boolean quiescedAndDrained;
        private final int remainingWriters;
        private final DatabaseLock databaseLock;

        private QuiesceReceipt(boolean quiescedAndDrained, int remainingWriters, DatabaseLock databaseLock) {
            this.quiescedAndDrained = quiescedAndDrained;
            this.remainingWriters = remainingWriters;
            this.databaseLock = databaseLock;
        }

        public boolean quiescedAndDrained() {
            return quiescedAndDrained;
        }

        public int remainingWriters() {
            return remainingWriters;
        }

        @Override
        public void close() {
            if (databaseLock != null) {
                databaseLock.close();
            }
        }
    }

    public static final class WriterLease implements AutoCloseable {
        private final WriterState state;
        private final DatabaseLock databaseLock;
        private boolean closed;

        private WriterLease(WriterState state, DatabaseLock databaseLock) {
            this.state = state;
            this.databaseLock = databaseLock;
        }

        @Override
        public void close() {
            synchronized (state) {
                if (closed) {
                    return;
                }
                closed = true;
            }
            try {
                if (databaseLock != null) {
                    databaseLock.close();
                }
            } finally {
                synchronized (state) {
                    state.activeWriters--;
                    state.notifyAll();
                }
            }
        }
    }

    public static final class WriterFencedException extends RuntimeException {
    }

    public static final class WriterCoordinationUnavailableException extends RuntimeException {
        public WriterCoordinationUnavailableException(String message) {
            super(message);
        }

        public WriterCoordinationUnavailableException(String message, Throwable cause) {
            super(message, cause);
        }
    }

    private static final class DatabaseLock implements AutoCloseable {
        private final Connection connection;
        private boolean closed;

        private DatabaseLock(Connection connection) {
            this.connection = connection;
        }

        @Override
        public synchronized void close() {
            if (closed) {
                return;
            }
            closed = true;
            try {
                rollbackAndClose(connection);
            } catch (SQLException exception) {
                throw new WriterCoordinationUnavailableException(
                        "Unable to release the dataset artifact coordination lock.", exception);
            }
        }
    }

    private static final class WriterState {
        private int activeWriters;
        private boolean stopped;
    }
}
