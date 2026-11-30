package com.aidataanalyst.dto;

import jakarta.validation.constraints.Min;
import jakarta.validation.constraints.NotBlank;
import jakarta.validation.constraints.Size;

import java.util.List;

public record DatasetAnalysisOptions(
        @Min(1) Integer versionNumber,
        @Size(max = 50) List<@NotBlank @Size(max = 128) String> sentinelValues) {
}
