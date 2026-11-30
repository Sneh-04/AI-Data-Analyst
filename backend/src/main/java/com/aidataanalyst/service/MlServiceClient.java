package com.aidataanalyst.service;

import com.fasterxml.jackson.core.type.TypeReference;
import com.fasterxml.jackson.databind.ObjectMapper;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.beans.factory.annotation.Value;
import org.springframework.http.client.ClientHttpResponse;
import org.springframework.http.HttpEntity;
import org.springframework.http.HttpHeaders;
import org.springframework.http.MediaType;
import org.springframework.http.HttpStatus;
import org.springframework.http.HttpStatusCode;
import org.springframework.http.HttpMethod;
import org.springframework.stereotype.Service;
import org.springframework.http.client.SimpleClientHttpRequestFactory;
import org.springframework.web.client.RestTemplate;
import org.springframework.web.client.HttpStatusCodeException;
import org.springframework.web.client.ResourceAccessException;
import org.springframework.web.server.ResponseStatusException;

import jakarta.annotation.PostConstruct;
import java.io.ByteArrayOutputStream;
import java.io.IOException;
import java.io.InputStream;
import java.nio.charset.StandardCharsets;
import java.net.SocketTimeoutException;
import java.util.Map;
import java.util.regex.Pattern;

/**
 * Thin client for the Python FastAPI ML microservice.
 * Spring Boot never runs pandas/sklearn itself — it authenticates the user,
 * loads an authorized dataset from storage, and forwards analysis requests
 * here as JSON. Inference results are returned to React without persistence;
 * the ML service remains stateless and independently scalable.
 */
@Service
public class MlServiceClient {

    private static final int MAX_IMPUTATION_INTERNAL_REQUEST_BYTES = 33_554_432;
    private static final int MAX_IMPUTATION_INTERNAL_RESULT_BYTES = 33_554_432;
    private static final Pattern SAFE_ERROR_CODE = Pattern.compile("[A-Z0-9_]{1,64}");

    private final RestTemplate restTemplate;
    private final RestTemplate inferenceRestTemplate;
    private final RestTemplate imputationRestTemplate;
    private final ObjectMapper objectMapper;

    @Value("${ml.service.base-url:http://localhost:8000}")
    private String mlServiceBaseUrl;

    @Value("${INTERNAL_API_KEY}")
    private String internalApiKey;

    public MlServiceClient(RestTemplate restTemplate) {
        this(restTemplate, new ObjectMapper(), 5_000, 90_000);
    }

    @Autowired
    public MlServiceClient(
            RestTemplate restTemplate,
            ObjectMapper objectMapper,
            @Value("${ml.service.connect-timeout-ms:5000}") int connectTimeoutMs,
            @Value("${ml.service.read-timeout-ms:90000}") int readTimeoutMs) {
        this.restTemplate = restTemplate;
        this.objectMapper = objectMapper;
        SimpleClientHttpRequestFactory requestFactory = new SimpleClientHttpRequestFactory();
        requestFactory.setConnectTimeout(connectTimeoutMs);
        requestFactory.setReadTimeout(120_000);
        this.inferenceRestTemplate = new RestTemplate(requestFactory);
        SimpleClientHttpRequestFactory imputationRequestFactory = new SimpleClientHttpRequestFactory();
        imputationRequestFactory.setConnectTimeout(connectTimeoutMs);
        imputationRequestFactory.setReadTimeout(readTimeoutMs);
        this.imputationRestTemplate = new RestTemplate(imputationRequestFactory);
        this.imputationRestTemplate.setErrorHandler(new org.springframework.web.client.ResponseErrorHandler() {
            @Override
            public boolean hasError(ClientHttpResponse response) {
                return false;
            }

            @Override
            public void handleError(ClientHttpResponse response) {
            }
        });
    }

    @PostConstruct
    void validateInternalApiKey() {
        requireInternalApiKey();
    }

    public Map<String, Object> post(String path, Map<String, Object> body) {
        return post(restTemplate, path, body);
    }

    private Map<String, Object> post(RestTemplate client, String path, Map<String, Object> body) {
        HttpHeaders headers = new HttpHeaders();
        headers.setContentType(MediaType.APPLICATION_JSON);
        headers.set("X-Internal-Key", requireInternalApiKey());
        HttpEntity<Map<String, Object>> entity = new HttpEntity<>(body, headers);
        try {
            return client.postForObject(mlServiceBaseUrl + path, entity, Map.class);
        } catch (HttpStatusCodeException e) {
            HttpStatusCode status = e.getStatusCode().is4xxClientError()
                    ? e.getStatusCode()
                    : HttpStatus.BAD_GATEWAY;
            throw new ResponseStatusException(status, "ML service rejected the request.", e);
        } catch (ResourceAccessException e) {
            throw new ResponseStatusException(
                    HttpStatus.GATEWAY_TIMEOUT,
                    "ML service did not respond in time.",
                    e);
        }
    }

    public Map<String, Object> cleanDataset(Map<String, Object> body) {
        return post("/api/ml/cleaning/clean", body);
    }

    public Map<String, Object> healthScore(Map<String, Object> body) {
        return post("/api/ml/health/score", body);
    }

    public Map<String, Object> runForecast(Map<String, Object> body) {
        return post("/api/ml/forecasting/run", body);
    }

    public Map<String, Object> generateInsights(Map<String, Object> body) {
        return post("/api/ml/insights/generate", body);
    }

    public Map<String, Object> chat(Map<String, Object> body) {
        return post("/api/ml/chat/ask", body);
    }

    public Map<String, Object> runInference(Map<String, Object> body) {
        return post(inferenceRestTemplate, "/api/ml/inference/pooled", body);
    }

    public Map<String, Object> imputeDataset(Map<String, Object> body) {
        byte[] requestBody;
        try {
            BoundedOutputStream output = new BoundedOutputStream(MAX_IMPUTATION_INTERNAL_REQUEST_BYTES);
            objectMapper.writeValue(output, body);
            requestBody = output.toByteArray();
        } catch (PayloadLimitException exception) {
            throw new ResponseStatusException(
                    HttpStatus.PAYLOAD_TOO_LARGE,
                    "IMPUTATION_REQUEST_TOO_LARGE");
        } catch (IOException exception) {
            throw new ResponseStatusException(
                    HttpStatus.BAD_GATEWAY,
                    "IMPUTATION_REQUEST_SERIALIZATION_FAILED");
        }

        try {
            return imputationRestTemplate.execute(
                    mlServiceBaseUrl + "/api/ml/imputations",
                    HttpMethod.POST,
                    request -> {
                        request.getHeaders().setContentType(MediaType.APPLICATION_JSON);
                        request.getHeaders().setAccept(java.util.List.of(MediaType.APPLICATION_JSON));
                        request.getHeaders().set("Accept-Encoding", "identity");
                        request.getHeaders().set("X-Internal-Key", requireInternalApiKey());
                        request.getHeaders().setContentLength(requestBody.length);
                        request.getBody().write(requestBody);
                    },
                    response -> {
                        String contentEncoding = response.getHeaders().getFirst("Content-Encoding");
                        if (contentEncoding != null && !contentEncoding.equalsIgnoreCase("identity")) {
                            throw new ResponseStatusException(
                                    HttpStatus.BAD_GATEWAY, "IMPUTATION_PROTOCOL_ERROR");
                        }
                        long declaredLength = response.getHeaders().getContentLength();
                        if (declaredLength > MAX_IMPUTATION_INTERNAL_RESULT_BYTES) {
                            throw new ResponseStatusException(
                                    HttpStatus.BAD_GATEWAY, "IMPUTATION_RESULT_TOO_LARGE");
                        }
                        byte[] responseBody = readBounded(response.getBody());
                        Map<String, Object> result = objectMapper.readValue(
                                responseBody, new TypeReference<>() { });
                        int status = response.getStatusCode().value();
                        if (status >= 200 && status < 300) {
                            return result;
                        }
                        String code = safeErrorCode(result.get("code"));
                        if (status == HttpStatus.PAYLOAD_TOO_LARGE.value()) {
                            throw new ResponseStatusException(HttpStatus.PAYLOAD_TOO_LARGE, code);
                        }
                        if (status == HttpStatus.UNPROCESSABLE_ENTITY.value()) {
                            throw new ResponseStatusException(HttpStatus.UNPROCESSABLE_ENTITY, code);
                        }
                        throw new ResponseStatusException(HttpStatus.BAD_GATEWAY, code);
                    });
        } catch (ResponseStatusException exception) {
            throw exception;
        } catch (ResourceAccessException exception) {
            HttpStatus status = hasTimeoutCause(exception)
                    ? HttpStatus.GATEWAY_TIMEOUT
                    : HttpStatus.BAD_GATEWAY;
            throw new ResponseStatusException(
                    status,
                    status == HttpStatus.GATEWAY_TIMEOUT
                            ? "IMPUTATION_TIMEOUT"
                            : "IMPUTATION_TRANSPORT_FAILED");
        } catch (PayloadLimitException exception) {
            throw new ResponseStatusException(
                    HttpStatus.BAD_GATEWAY, "IMPUTATION_RESULT_TOO_LARGE");
        }
    }

    public Map<String, Object> numericStats(Map<String, Object> body) {
        return post("/api/ml/stats/numeric", body);
    }

    public Map<String, Object> categoricalStats(Map<String, Object> body) {
        return post("/api/ml/stats/categorical", body);
    }

    public Map<String, Object> correlationStats(Map<String, Object> body) {
        return post("/api/ml/stats/correlation", body);
    }

    public Map<String, Object> profileDataset(Map<String, Object> body) {
        return postDatasetAnalysis("/api/ml/profiling/profile", body);
    }

    public Map<String, Object> analyzeMissingness(Map<String, Object> body) {
        return postDatasetAnalysis("/api/ml/profiling/missingness", body);
    }

    private Map<String, Object> postDatasetAnalysis(String path, Map<String, Object> body) {
        try {
            return post(path, body);
        } catch (ResponseStatusException exception) {
            if (exception.getStatusCode().value() == 413) {
                throw new ResponseStatusException(
                        HttpStatus.PAYLOAD_TOO_LARGE, "Dataset exceeds the supported profiling size limit.", exception);
            }
            if (exception.getStatusCode().value() == 422) {
                throw new ResponseStatusException(
                        HttpStatus.UNPROCESSABLE_ENTITY,
                        "Stored dataset cannot be profiled; check its table structure and cell values.",
                        exception);
            }
            throw exception;
        }
    }

    private String requireInternalApiKey() {
        if (internalApiKey == null
                || internalApiKey.getBytes(StandardCharsets.UTF_8).length < 32) {
            throw new IllegalStateException("INTERNAL_API_KEY must be configured with at least 32 bytes");
        }
        return internalApiKey;
    }

    private byte[] readBounded(InputStream input) throws IOException {
        ByteArrayOutputStream output = new ByteArrayOutputStream();
        byte[] buffer = new byte[8192];
        while (true) {
            int remaining = MAX_IMPUTATION_INTERNAL_RESULT_BYTES - output.size();
            int read = input.read(buffer, 0, Math.min(buffer.length, remaining + 1));
            if (read < 0) {
                return output.toByteArray();
            }
            if (read > remaining) {
                throw new PayloadLimitException();
            }
            output.write(buffer, 0, read);
        }
    }

    private String safeErrorCode(Object rawCode) {
        if (rawCode instanceof String code && SAFE_ERROR_CODE.matcher(code).matches()) {
            return code;
        }
        return "IMPUTATION_FAILED";
    }

    private boolean hasTimeoutCause(Throwable exception) {
        Throwable current = exception;
        while (current != null) {
            if (current instanceof SocketTimeoutException) {
                return true;
            }
            current = current.getCause();
        }
        return false;
    }

    private static final class BoundedOutputStream extends ByteArrayOutputStream {
        private final int maximum;

        private BoundedOutputStream(int maximum) {
            this.maximum = maximum;
        }

        @Override
        public synchronized void write(int value) {
            requireCapacity(1);
            super.write(value);
        }

        @Override
        public synchronized void write(byte[] buffer, int offset, int length) {
            requireCapacity(length);
            super.write(buffer, offset, length);
        }

        private void requireCapacity(int additional) {
            if (additional > maximum - count) {
                throw new PayloadLimitException();
            }
        }
    }

    private static final class PayloadLimitException extends RuntimeException {
    }
}
