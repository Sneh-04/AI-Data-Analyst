package com.aidataanalyst.service;

import java.util.ArrayList;
import java.util.List;

public final class CsvParser {

    private CsvParser() {
    }

    public static List<List<String>> parseRows(String csv) {
        return parseRows(csv, Integer.MAX_VALUE, Integer.MAX_VALUE, Long.MAX_VALUE);
    }

    static List<List<String>> parseRows(String csv, int maxRows, int maxColumns, long maxCells) {
        List<List<String>> rows = new ArrayList<>();
        List<String> row = new ArrayList<>();
        StringBuilder value = new StringBuilder();
        boolean quoted = false;

        for (int index = 0; index < csv.length(); index++) {
            char character = csv.charAt(index);
            if (quoted) {
                if (character == '"' && index + 1 < csv.length() && csv.charAt(index + 1) == '"') {
                    value.append('"');
                    index++;
                } else if (character == '"') {
                    quoted = false;
                } else {
                    value.append(character);
                }
            } else if (character == '"' && value.isEmpty()) {
                quoted = true;
            } else if (character == ',') {
                row.add(value.toString());
                value.setLength(0);
            } else if (character == '\n' || character == '\r') {
                addRow(rows, row, value, maxRows, maxColumns, maxCells);
                if (character == '\r' && index + 1 < csv.length() && csv.charAt(index + 1) == '\n') {
                    index++;
                }
            } else {
                value.append(character);
            }
        }

        if (quoted) {
            throw new IllegalArgumentException("CSV contains an unterminated quoted field.");
        }
        if (!row.isEmpty() || !value.isEmpty()) {
            addRow(rows, row, value, maxRows, maxColumns, maxCells);
        }
        if (!rows.isEmpty() && !rows.get(0).isEmpty()) {
            rows.get(0).set(0, rows.get(0).get(0).replaceFirst("^\\uFEFF", ""));
        }
        return rows;
    }

    public static void validateRowWidths(List<List<String>> rows) {
        if (rows.isEmpty()) {
            return;
        }
        int expectedWidth = rows.get(0).size();
        for (int index = 1; index < rows.size(); index++) {
            int actualWidth = rows.get(index).size();
            if (actualWidth != expectedWidth) {
                throw new IllegalArgumentException(
                        "CSV row " + (index + 1) + " has " + actualWidth
                                + " columns; expected " + expectedWidth + ".");
            }
        }
    }

    private static void addRow(List<List<String>> rows, List<String> row, StringBuilder value,
                               int maxRows, int maxColumns, long maxCells) {
        row.add(value.toString());
        if (row.size() == 1 && row.get(0).isBlank()) {
            row.clear();
            value.setLength(0);
            return;
        }
        if (!rows.isEmpty() && row.size() != rows.get(0).size()) {
            throw new IllegalArgumentException(
                    "CSV row " + (rows.size() + 1) + " has " + row.size()
                            + " columns; expected " + rows.get(0).size() + ".");
        }
        if (row.size() > maxColumns) {
            throw new DatasetSizeLimitException(
                    "The dataset exceeds the maximum of " + maxColumns + " columns.");
        }
        if (!rows.isEmpty()) {
            long nextDataRows = rows.size();
            if (nextDataRows > maxRows || nextDataRows * row.size() > maxCells) {
                throw new DatasetSizeLimitException("The dataset exceeds the supported profiling size limit.");
            }
        }
        rows.add(new ArrayList<>(row));
        row.clear();
        value.setLength(0);
    }
}
