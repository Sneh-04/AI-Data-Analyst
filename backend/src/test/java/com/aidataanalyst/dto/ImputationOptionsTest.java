package com.aidataanalyst.dto;

import org.junit.jupiter.api.Test;
import org.springframework.http.HttpStatus;
import org.springframework.web.server.ResponseStatusException;

import java.util.List;
import java.util.Map;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertThrows;

class ImputationOptionsTest {

    @Test
    void parsesApprovedSettingsIntoCanonicalRunConfiguration() {
        ImputationOptions options = ImputationOptions.parse(Map.of(
                "method", "nfcp_point_fill",
                "categoricalPolicy", "mode",
                "sentinelValues", List.of("NA"),
                "identifierColumns", List.of("record_id"),
                "domainConstraints", Map.of(
                        "age", Map.of("minValue", 0, "maxValue", 120, "integer", true)),
                "includePreview", true));

        assertEquals(List.of("NA"), options.sentinelValues());
        assertEquals(List.of("record_id"), options.identifierColumns());
        assertEquals(true, options.includePreview());
        assertEquals("nfcp_point_fill_v1", options.effectiveSettings().get("configurationVersion"));
        assertEquals(42, options.effectiveSettings().get("seed"));
        assertEquals(20, options.effectiveSettings().get("drawCount"));
    }

    @Test
    void rejectsCallerSuppliedRowsAndInvalidDomainRanges() {
        ResponseStatusException callerRows = assertThrows(
                ResponseStatusException.class,
                () -> ImputationOptions.parse(Map.of(
                        "method", "nfcp_point_fill",
                        "categoricalPolicy", "mode",
                        "records", List.of(Map.of("age", 1)))));
        assertEquals(HttpStatus.BAD_REQUEST, callerRows.getStatusCode());

        ResponseStatusException invalidRange = assertThrows(
                ResponseStatusException.class,
                () -> ImputationOptions.parse(Map.of(
                        "method", "nfcp_point_fill",
                        "categoricalPolicy", "mode",
                        "domainConstraints", Map.of(
                                "age", Map.of("minValue", 10, "maxValue", 1)))));
        assertEquals(HttpStatus.BAD_REQUEST, invalidRange.getStatusCode());
    }
}
