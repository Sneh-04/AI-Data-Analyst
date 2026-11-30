package com.aidataanalyst.dto;

import org.springframework.http.HttpStatus;
import org.springframework.web.server.ResponseStatusException;

import java.util.ArrayList;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Map;
import java.util.Set;

public record ImputationOptions(
        Integer versionNumber,
        List<String> sentinelValues,
        List<String> identifierColumns,
        Map<String, Map<String, Object>> domainConstraints,
        boolean includePreview) {

    private static final Set<String> ALLOWED_FIELDS = Set.of(
            "versionNumber", "method", "categoricalPolicy", "sentinelValues",
            "identifierColumns", "domainConstraints", "includePreview");

    public static ImputationOptions parse(Map<String, Object> request) {
        if (request == null || request.keySet().stream().anyMatch(key -> !ALLOWED_FIELDS.contains(key))) {
            throw invalidRequest();
        }
        if (!"nfcp_point_fill".equals(request.get("method"))
                || !"mode".equals(request.get("categoricalPolicy"))) {
            throw invalidRequest();
        }
        Integer version = null;
        if (request.containsKey("versionNumber") && request.get("versionNumber") != null) {
            Object value = request.get("versionNumber");
            if (!(value instanceof Number number)
                    || number.doubleValue() < 1
                    || number.doubleValue() > Integer.MAX_VALUE
                    || !Double.isFinite(number.doubleValue())
                    || number.doubleValue() != Math.rint(number.doubleValue())) {
                throw invalidRequest();
            }
            version = number.intValue();
        }
        List<String> sentinels = stringList(
                request.getOrDefault("sentinelValues", List.of()), 50, 128);
        List<String> identifiers = stringList(
                request.getOrDefault("identifierColumns", List.of()), 500, 32_767);
        if (identifiers.size() != identifiers.stream().distinct().count()) {
            throw invalidRequest();
        }
        if (sentinels.size() != sentinels.stream().distinct().count()) {
            throw invalidRequest();
        }
        Map<String, Map<String, Object>> constraints = parseConstraints(
                request.getOrDefault("domainConstraints", Map.of()));
        Object preview = request.getOrDefault("includePreview", Boolean.FALSE);
        if (!(preview instanceof Boolean includePreview)) {
            throw invalidRequest();
        }
        return new ImputationOptions(
                version,
                List.copyOf(sentinels),
                identifiers.stream().sorted().toList(),
                constraints,
                includePreview);
    }

    public Map<String, Object> effectiveSettings() {
        Map<String, Object> settings = new LinkedHashMap<>();
        settings.put("schemaVersion", "imputation-request-v1");
        settings.put("method", "nfcp_point_fill");
        settings.put("configurationVersion", "nfcp_point_fill_v1");
        settings.put("seed", 42);
        settings.put("drawCount", 20);
        settings.put("categoricalPolicy", "mode");
        settings.put("categoricalTiePolicy", "first_observed_v1");
        settings.put("missingValuePolicyVersion", "phase7b-v1");
        settings.put("typePolicyVersion", "imputation-type-policy-v1");
        settings.put("sentinelValues", sentinelValues.stream().sorted().toList());
        settings.put("identifierColumns", identifierColumns);
        settings.put("domainConstraints", constraintsAsCamelCase());
        return settings;
    }

    private Map<String, Object> constraintsAsCamelCase() {
        Map<String, Object> normalized = new LinkedHashMap<>();
        domainConstraints.entrySet().stream().sorted(Map.Entry.comparingByKey()).forEach(entry -> {
            Map<String, Object> constraint = new LinkedHashMap<>();
            constraint.put("minValue", entry.getValue().get("minValue"));
            constraint.put("maxValue", entry.getValue().get("maxValue"));
            constraint.put("integer", entry.getValue().get("integer"));
            normalized.put(entry.getKey(), constraint);
        });
        return normalized;
    }

    private static List<String> stringList(Object value, int maxCount, int maxLength) {
        if (!(value instanceof List<?> list) || list.size() > maxCount) {
            throw invalidRequest();
        }
        List<String> result = new ArrayList<>();
        for (Object item : list) {
            if (!(item instanceof String text)
                    || text.isBlank()
                    || text.length() > maxLength
                    || !text.equals(text.trim())) {
                throw invalidRequest();
            }
            result.add(text);
        }
        return result;
    }

    private static Map<String, Map<String, Object>> parseConstraints(Object value) {
        if (!(value instanceof Map<?, ?> rawConstraints)) {
            throw invalidRequest();
        }
        Map<String, Map<String, Object>> normalized = new LinkedHashMap<>();
        for (Map.Entry<?, ?> entry : rawConstraints.entrySet()) {
            if (!(entry.getKey() instanceof String column)
                    || column.isBlank()
                    || !(entry.getValue() instanceof Map<?, ?> raw)) {
                throw invalidRequest();
            }
            if (raw.keySet().stream().anyMatch(key ->
                    !(key instanceof String field)
                            || !Set.of("minValue", "maxValue", "integer").contains(field))) {
                throw invalidRequest();
            }
            Object min = raw.get("minValue");
            Object max = raw.get("maxValue");
            Object integer = raw.containsKey("integer") ? raw.get("integer") : Boolean.FALSE;
            if (!(integer instanceof Boolean)
                    || !finiteNumberOrNull(min)
                    || !finiteNumberOrNull(max)) {
                throw invalidRequest();
            }
            Double minValue = min == null ? null : ((Number) min).doubleValue();
            Double maxValue = max == null ? null : ((Number) max).doubleValue();
            if (minValue != null && maxValue != null && minValue > maxValue) {
                throw invalidRequest();
            }
            Map<String, Object> constraint = new LinkedHashMap<>();
            constraint.put("minValue", minValue);
            constraint.put("maxValue", maxValue);
            constraint.put("integer", integer);
            normalized.put(column, constraint);
        }
        return normalized;
    }

    private static boolean finiteNumberOrNull(Object value) {
        return value == null || (value instanceof Number number && Double.isFinite(number.doubleValue()));
    }

    private static ResponseStatusException invalidRequest() {
        return new ResponseStatusException(HttpStatus.BAD_REQUEST, "INVALID_IMPUTATION_REQUEST");
    }
}
