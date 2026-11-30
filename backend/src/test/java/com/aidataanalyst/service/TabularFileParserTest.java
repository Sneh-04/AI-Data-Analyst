package com.aidataanalyst.service;

import org.apache.poi.ss.usermodel.CellStyle;
import org.apache.poi.ss.usermodel.DataFormat;
import org.apache.poi.ss.usermodel.Row;
import org.apache.poi.hssf.usermodel.HSSFWorkbook;
import org.apache.poi.xssf.usermodel.XSSFWorkbook;
import org.junit.jupiter.api.Test;

import java.io.ByteArrayOutputStream;
import java.nio.charset.StandardCharsets;
import java.time.LocalDate;
import java.util.List;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertNull;
import static org.junit.jupiter.api.Assertions.assertThrows;

class TabularFileParserTest {

    @Test
    void parsesCsvBlanksNanAndTypedNumericValues() throws Exception {
        var parsed = TabularFileParser.parse(
                "sample.csv",
                "number,label,flag\n1,,true\nNaN,Unknown,false\n".getBytes(StandardCharsets.UTF_8));

        assertEquals(List.of("number", "label", "flag"), parsed.columns());
        assertEquals(2, parsed.rowCount());
        assertEquals(1.0, parsed.records().get(0).get("number"));
        assertNull(parsed.records().get(0).get("label"));
        assertNull(parsed.records().get(1).get("number"));
        assertEquals("Unknown", parsed.records().get(1).get("label"));
        assertEquals("true", parsed.records().get(0).get("flag"));
    }

    @Test
    void parsesExcelBlanksBooleansAndDatesAndRestoresExcelBytes() throws Exception {
        byte[] source;
        try (XSSFWorkbook workbook = new XSSFWorkbook(); ByteArrayOutputStream output = new ByteArrayOutputStream()) {
            var sheet = workbook.createSheet("Data");
            Row header = sheet.createRow(0);
            header.createCell(0).setCellValue("date");
            header.createCell(1).setCellValue("flag");
            header.createCell(2).setCellValue("value");
            Row row = sheet.createRow(1);
            row.createCell(0).setCellValue(java.sql.Date.valueOf(LocalDate.of(2024, 2, 3)));
            DataFormat dataFormat = workbook.createDataFormat();
            CellStyle dateStyle = workbook.createCellStyle();
            dateStyle.setDataFormat(dataFormat.getFormat("yyyy-mm-dd"));
            row.getCell(0).setCellStyle(dateStyle);
            row.createCell(1).setCellValue(false);
            row.createCell(2).setCellValue(4.5);
            Row blank = sheet.createRow(2);
            blank.createCell(0);
            workbook.write(output);
            source = output.toByteArray();
        }

        var parsed = TabularFileParser.parse("source.xlsx", source);
        assertEquals("2024-02-03T00:00:00", parsed.records().get(0).get("date"));
        assertEquals(false, parsed.records().get(0).get("flag"));
        assertEquals(4.5, parsed.records().get(0).get("value"));
        assertEquals(1, parsed.rowCount());

        byte[] restored = TabularFileParser.writeExcel(
                "source.xlsx", parsed.columns(), parsed.records());
        var reparsed = TabularFileParser.parse("source.xlsx", restored);
        assertEquals(parsed.columns(), reparsed.columns());
        assertEquals(parsed.records(), reparsed.records());
    }

    @Test
    void parsesLegacyXlsWorkbooks() throws Exception {
        byte[] source;
        try (HSSFWorkbook workbook = new HSSFWorkbook(); ByteArrayOutputStream output = new ByteArrayOutputStream()) {
            var sheet = workbook.createSheet("Data");
            sheet.createRow(0).createCell(0).setCellValue("value");
            sheet.createRow(1).createCell(0).setCellValue(7);
            workbook.write(output);
            source = output.toByteArray();
        }

        var parsed = TabularFileParser.parse("source.xls", source);

        assertEquals(List.of("value"), parsed.columns());
        assertEquals(7.0, parsed.records().get(0).get("value"));
    }

    @Test
    void rejectsDuplicateHeadersAndUnsupportedExtensions() {
        assertThrows(IllegalArgumentException.class,
                () -> TabularFileParser.parse("sample.csv", "x,x\n1,2\n".getBytes(StandardCharsets.UTF_8)));
        assertThrows(IllegalArgumentException.class,
                () -> TabularFileParser.parse("sample.txt", new byte[0]));
        assertThrows(IllegalArgumentException.class,
                () -> TabularFileParser.parse("sample.csv", new byte[]{(byte) 0xC3, 0x28}));
    }
}
