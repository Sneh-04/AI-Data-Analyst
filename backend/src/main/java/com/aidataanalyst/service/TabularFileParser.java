package com.aidataanalyst.service;

import org.apache.poi.hssf.usermodel.HSSFWorkbook;
import org.apache.poi.ss.usermodel.Cell;
import org.apache.poi.ss.usermodel.CellType;
import org.apache.poi.ss.usermodel.DateUtil;
import org.apache.poi.ss.usermodel.Date1904Support;
import org.apache.poi.ss.usermodel.Row;
import org.apache.poi.ss.usermodel.Sheet;
import org.apache.poi.ss.usermodel.Workbook;
import org.apache.poi.ss.usermodel.WorkbookFactory;
import org.apache.poi.xssf.usermodel.XSSFWorkbook;

import java.io.ByteArrayInputStream;
import java.io.ByteArrayOutputStream;
import java.io.IOException;
import java.nio.ByteBuffer;
import java.nio.charset.CharacterCodingException;
import java.nio.charset.CodingErrorAction;
import java.nio.charset.StandardCharsets;
import java.nio.file.Path;
import java.time.LocalDateTime;
import java.time.ZoneOffset;
import java.time.format.DateTimeFormatter;
import java.util.ArrayList;
import java.util.HashSet;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Locale;
import java.util.Map;
import java.util.Set;
import java.util.TimeZone;

public final class TabularFileParser {

    public static final int MAX_ROWS = 200_000;
    public static final int MAX_COLUMNS = 500;
    public static final long MAX_CELLS = 2_000_000;

    private TabularFileParser() {
    }

    public static ParsedTable parse(String fileName, byte[] content) throws IOException {
        String extension = extension(fileName);
        ParsedTable parsed = switch (extension) {
            case "csv" -> parseCsv(content);
            case "xls", "xlsx" -> parseExcel(content);
            default -> throw new IllegalArgumentException("Supported file formats are CSV, XLS, and XLSX.");
        };
        validateSize(parsed.columns().size(), parsed.records().size());
        return parsed;
    }

    public static byte[] writeExcel(String fileName, List<String> headers,
                                    List<Map<String, Object>> records) throws IOException {
        Workbook workbook = extension(fileName).equals("xls") ? new HSSFWorkbook() : new XSSFWorkbook();
        try (workbook; ByteArrayOutputStream output = new ByteArrayOutputStream()) {
            Sheet sheet = workbook.createSheet("Data");
            Row headerRow = sheet.createRow(0);
            for (int column = 0; column < headers.size(); column++) {
                headerRow.createCell(column, CellType.STRING).setCellValue(headers.get(column));
            }
            for (int rowIndex = 0; rowIndex < records.size(); rowIndex++) {
                Row row = sheet.createRow(rowIndex + 1);
                Map<String, Object> record = records.get(rowIndex);
                for (int column = 0; column < headers.size(); column++) {
                    Object value = record.get(headers.get(column));
                    if (value == null) {
                        continue;
                    }
                    Cell cell = row.createCell(column);
                    if (value instanceof Boolean bool) {
                        cell.setCellValue(bool);
                    } else if (value instanceof Number number && Double.isFinite(number.doubleValue())) {
                        cell.setCellValue(number.doubleValue());
                    } else {
                        cell.setCellValue(String.valueOf(value));
                    }
                }
            }
            workbook.write(output);
            return output.toByteArray();
        }
    }

    private static ParsedTable parseCsv(byte[] content) {
        String text;
        try {
            text = StandardCharsets.UTF_8.newDecoder()
                    .onMalformedInput(CodingErrorAction.REPORT)
                    .onUnmappableCharacter(CodingErrorAction.REPORT)
                    .decode(ByteBuffer.wrap(content))
                    .toString();
        } catch (CharacterCodingException exception) {
            throw new IllegalArgumentException("CSV files must use UTF-8 encoding.", exception);
        }
        List<List<String>> rows = CsvParser.parseRows(text, MAX_ROWS, MAX_COLUMNS, MAX_CELLS);
        if (rows.isEmpty()) {
            throw new IllegalArgumentException("The file must contain a header row.");
        }
        CsvParser.validateRowWidths(rows);
        List<String> headers = normalizeHeaders(rows.get(0));
        List<Map<String, Object>> records = new ArrayList<>();
        for (List<String> row : rows.subList(1, rows.size())) {
            Map<String, Object> record = new LinkedHashMap<>();
            for (int column = 0; column < headers.size(); column++) {
                record.put(headers.get(column), parseCsvValue(row.get(column).trim()));
            }
            records.add(record);
        }
        return new ParsedTable(headers, records);
    }

    private static ParsedTable parseExcel(byte[] content) throws IOException {
        try (Workbook workbook = WorkbookFactory.create(new ByteArrayInputStream(content))) {
            if (workbook.getNumberOfSheets() == 0) {
                throw new IllegalArgumentException("The workbook must contain a worksheet.");
            }
            Sheet sheet = workbook.getSheetAt(0);
            boolean use1904Windowing = workbook instanceof Date1904Support date1904 && date1904.isDate1904();
            Row headerRow = sheet.getRow(sheet.getFirstRowNum());
            if (headerRow == null || headerRow.getLastCellNum() <= 0) {
                throw new IllegalArgumentException("The first worksheet must contain a header row.");
            }
            int width = headerRow.getLastCellNum();
            long worksheetRows = (long) sheet.getLastRowNum() - headerRow.getRowNum();
            if (worksheetRows > MAX_ROWS || worksheetRows * width > MAX_CELLS) {
                throw new DatasetSizeLimitException("The dataset exceeds the supported profiling size limit.");
            }
            if (width > MAX_COLUMNS) {
                throw new DatasetSizeLimitException(
                        "The dataset exceeds the maximum of " + MAX_COLUMNS + " columns.");
            }
            List<String> rawHeaders = new ArrayList<>(width);
            for (int column = 0; column < width; column++) {
                Cell cell = headerRow.getCell(column, Row.MissingCellPolicy.RETURN_BLANK_AS_NULL);
                Object value = readCell(cell, use1904Windowing);
                rawHeaders.add(value == null ? "" : String.valueOf(value));
            }
            List<String> headers = normalizeHeaders(rawHeaders);
            List<Map<String, Object>> records = new ArrayList<>();
            for (int rowIndex = headerRow.getRowNum() + 1; rowIndex <= sheet.getLastRowNum(); rowIndex++) {
                Row row = sheet.getRow(rowIndex);
                if (row == null) {
                    continue;
                }
                short lastCell = row.getLastCellNum();
                if (lastCell > width) {
                    for (int column = width; column < lastCell; column++) {
                        if (readCell(row.getCell(column, Row.MissingCellPolicy.RETURN_BLANK_AS_NULL),
                                use1904Windowing) != null) {
                            throw new IllegalArgumentException("A worksheet row contains data beyond the header columns.");
                        }
                    }
                }
                Map<String, Object> record = new LinkedHashMap<>();
                boolean hasValue = false;
                for (int column = 0; column < width; column++) {
                    Object value = readCell(row.getCell(column, Row.MissingCellPolicy.RETURN_BLANK_AS_NULL),
                            use1904Windowing);
                    hasValue |= value != null;
                    record.put(headers.get(column), value);
                }
                if (hasValue) {
                    records.add(record);
                }
            }
            return new ParsedTable(headers, records);
        } catch (org.apache.poi.EncryptedDocumentException exception) {
            throw new IllegalArgumentException("Encrypted Excel workbooks are not supported.", exception);
        } catch (IOException exception) {
            throw new IllegalArgumentException("The Excel workbook is invalid or unsupported.", exception);
        }
    }

    private static Object readCell(Cell cell, boolean use1904Windowing) {
        if (cell == null) {
            return null;
        }
        CellType type = cell.getCellType() == CellType.FORMULA
                ? cell.getCachedFormulaResultType()
                : cell.getCellType();
        return switch (type) {
            case BLANK, _NONE -> null;
            case STRING -> blankAsNull(cell.getStringCellValue());
            case BOOLEAN -> cell.getBooleanCellValue();
            case NUMERIC -> {
                if (DateUtil.isCellDateFormatted(cell)) {
                    LocalDateTime dateTime = DateUtil.getJavaDate(
                                    cell.getNumericCellValue(), use1904Windowing, TimeZone.getTimeZone("UTC"))
                            .toInstant()
                            .atZone(ZoneOffset.UTC)
                            .toLocalDateTime();
                    yield DateTimeFormatter.ISO_LOCAL_DATE_TIME.format(dateTime);
                }
                double value = cell.getNumericCellValue();
                if (!Double.isFinite(value)) {
                    throw new IllegalArgumentException("The worksheet contains a non-finite numeric value.");
                }
                yield value;
            }
            case ERROR -> throw new IllegalArgumentException("The worksheet contains a formula or cell error.");
            case FORMULA -> throw new IllegalArgumentException("The workbook contains an unsupported formula value.");
        };
    }

    private static Object blankAsNull(String value) {
        return value == null || value.trim().isEmpty() ? null : value.trim();
    }

    private static Object parseCsvValue(String value) {
        if (value.isBlank()) {
            return null;
        }
        try {
            double number = Double.parseDouble(value);
            if (Double.isNaN(number)) {
                return null;
            }
            return Double.isFinite(number) ? number : value;
        } catch (NumberFormatException exception) {
            return value;
        }
    }

    private static List<String> normalizeHeaders(List<String> rawHeaders) {
        List<String> headers = new ArrayList<>(rawHeaders.size());
        Set<String> unique = new HashSet<>();
        for (int index = 0; index < rawHeaders.size(); index++) {
            String header = rawHeaders.get(index);
            if (index == 0) {
                header = header.replaceFirst("^\\uFEFF", "");
            }
            header = header.trim();
            if (header.isEmpty()) {
                throw new IllegalArgumentException("Column names must not be empty.");
            }
            if (!unique.add(header)) {
                throw new IllegalArgumentException("Column names must be unique.");
            }
            headers.add(header);
        }
        return headers;
    }

    private static void validateSize(int columns, int rows) {
        if (columns > MAX_COLUMNS) {
            throw new DatasetSizeLimitException(
                    "The dataset exceeds the maximum of " + MAX_COLUMNS + " columns.");
        }
        if (rows > MAX_ROWS || (long) rows * columns > MAX_CELLS) {
            throw new DatasetSizeLimitException("The dataset exceeds the supported profiling size limit.");
        }
    }

    private static String extension(String fileName) {
        String name = Path.of(fileName).getFileName().toString().toLowerCase(Locale.ROOT);
        int dot = name.lastIndexOf('.');
        return dot < 0 ? "" : name.substring(dot + 1);
    }

    public record ParsedTable(List<String> columns, List<Map<String, Object>> records) {
        public int rowCount() {
            return records.size();
        }

        public int columnCount() {
            return columns.size();
        }
    }
}
