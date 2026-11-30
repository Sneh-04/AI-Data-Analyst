package com.aidataanalyst.controller;

import com.aidataanalyst.service.ImputationRunService;
import org.springframework.http.HttpHeaders;
import org.springframework.http.HttpStatus;
import org.springframework.http.HttpStatusCode;
import org.springframework.http.MediaType;
import org.springframework.http.ResponseEntity;
import org.springframework.security.core.Authentication;
import org.springframework.web.bind.annotation.ExceptionHandler;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.PathVariable;
import org.springframework.web.bind.annotation.PostMapping;
import org.springframework.web.bind.annotation.RequestBody;
import org.springframework.web.bind.annotation.RequestHeader;
import org.springframework.web.bind.annotation.RequestMapping;
import org.springframework.web.bind.annotation.RestController;
import org.springframework.http.converter.HttpMessageNotReadableException;
import org.springframework.web.server.ResponseStatusException;

import java.nio.charset.StandardCharsets;
import java.util.Map;
import java.util.UUID;
import java.util.regex.Pattern;

@RestController
@RequestMapping("/api/datasets/{datasetId}/imputations")
public class ImputationController {

    private static final Pattern SAFE_CODE = Pattern.compile("[A-Z0-9_]{1,64}");
    private final ImputationRunService imputationRunService;

    public ImputationController(ImputationRunService imputationRunService) {
        this.imputationRunService = imputationRunService;
    }

    @PostMapping
    public ResponseEntity<byte[]> start(
            @PathVariable Long datasetId,
            @RequestHeader(value = "Idempotency-Key", required = false) String idempotencyKey,
            @RequestBody(required = false) Map<String, Object> request,
            Authentication authentication) {
        return imputationRunService.start(
                datasetId,
                authentication.getName(),
                idempotencyKey,
                request);
    }

    @GetMapping("/{runId}")
    public ResponseEntity<byte[]> status(
            @PathVariable Long datasetId,
            @PathVariable String runId,
            Authentication authentication) {
        UUID parsedRunId;
        try {
            parsedRunId = UUID.fromString(runId);
        } catch (IllegalArgumentException exception) {
            return error(HttpStatus.BAD_REQUEST, "INVALID_RUN_ID");
        }
        try {
            return imputationRunService.status(datasetId, parsedRunId, authentication.getName());
        } catch (ResponseStatusException exception) {
            return error(exception.getStatusCode(), safeCode(exception.getReason()));
        }
    }

    @ExceptionHandler(HttpMessageNotReadableException.class)
    public ResponseEntity<byte[]> malformedRequest(HttpMessageNotReadableException exception) {
        return error(HttpStatus.BAD_REQUEST, "INVALID_IMPUTATION_REQUEST");
    }

    private ResponseEntity<byte[]> error(HttpStatusCode status, String code) {
        byte[] body = ("{\"code\":\"" + safeCode(code) + "\"}").getBytes(StandardCharsets.UTF_8);
        HttpHeaders headers = new HttpHeaders();
        headers.setContentType(MediaType.APPLICATION_JSON);
        headers.setContentLength(body.length);
        return new ResponseEntity<>(body, headers, status);
    }

    private String safeCode(String value) {
        return value != null && SAFE_CODE.matcher(value).matches()
                ? value
                : "IMPUTATION_FAILED";
    }
}
