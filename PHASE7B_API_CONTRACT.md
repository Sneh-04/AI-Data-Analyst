# Phase 7B API Contract

## Trust boundary

The React client sends analysis options only. It must not send row data, a schema, a file path, or a storage key.

The authenticated Spring Boot gateway:

1. Uses the JWT principal to resolve the user's active dataset with the existing ownership service.
2. Resolves an optional saved version through the owner-scoped version service.
3. Reads and parses that stored file.
4. Calls the internal FastAPI endpoint with columns, records, and sentinel options.
5. Returns aggregate analysis output plus source metadata; it never includes dataset rows.

FastAPI endpoints are service-to-service only and require `X-Internal-Key`. They are not intended for direct browser use.

## Spring Boot routes

### `POST /api/datasets/{id}/profile`

### `POST /api/datasets/{id}/missingness`

Both require `Authorization: Bearer <JWT>` and accept:

```json
{
  "versionNumber": 2,
  "sentinelValues": ["-999", "Unknown"]
}
```

Both fields are optional. `versionNumber` selects an existing version owned by the authenticated user; omission selects the currently stored dataset file. `sentinelValues` is an explicit analysis-only list of at most 50 non-blank values, each at most 128 characters. An empty object `{}` is valid. The controller does not accept `records`, `columns`, `storagePath`, or a client-supplied dataset identifier in the body.

Validation:

- `versionNumber` must be a positive integer and must resolve to a version of this dataset.
- Sentinel values must be non-blank and fit configured limits.
- Dataset identity comes exclusively from the URL; authorization comes from the JWT principal.
- Dataset and version ownership failures are reported as not found to avoid confirming another user's dataset.

## Saved-version lifecycle

- `POST /api/datasets/{id}/clean` runs cleaning against the request records and persists the returned cleaned table as the next `dataset_versions` entry and its corresponding stored file. It does not replace the base dataset file.
- `GET /api/datasets/{id}/versions` returns the authenticated owner's saved version metadata, including the version number, storage path, operation, summary, and creation time.
- Profiling and statistics routes accept `versionNumber` to read that saved version directly. Omitting it reads the current base dataset file.
- `POST /api/datasets/{id}/versions/{versionNumber}/restore` copies the saved version's table into the base dataset file and returns its version number and records. The version-history record remains available. The restore also updates the dataset row and column counts so `/api/datasets` metadata matches `/records` and profiling.
- The frontend marks the selected/restored version in in-memory `activeVersion` state. On a page reload, that label resets to “Saved data”; the restored contents remain in the base file and are loaded as the current dataset. There is no separate database active-version pointer.
- Profile `source.sha256` is the hash of the exact selected file bytes. Restoring a saved table rewrites the base file, so its byte hash can differ from the saved-version file even when the parsed records and profile statistics are equivalent (for example, `1` versus `1.0`).

### Profile response

```json
{
  "row_count": 3,
  "column_count": 2,
  "cell_count": 6,
  "duplicate_row_count": 0,
  "missing_cell_count": 1,
  "missing_percentage": 16.6666666667,
  "complete_row_count": 2,
  "rows_with_missing_count": 1,
  "estimated_dataframe_memory_bytes": 342,
  "memory_estimate_basis": "pandas deep memory usage of the in-memory table; excludes request and runtime overhead",
  "columns": [
    {
      "name": "age",
      "inferred_type": "numeric",
      "non_null_count": 2,
      "missing_count": 1,
      "missing_percentage": 33.3333333333,
      "sentinel_count": 0,
      "unique_count": 2,
      "constant": false,
      "all_missing": false,
      "numeric_stats": {
        "mean": 31.0,
        "median": 31.0,
        "standard_deviation": 1.4142135624,
        "minimum": 30.0,
        "maximum": 32.0,
        "quartiles": {"q1": 30.5, "q2": 31.0, "q3": 31.5}
      },
      "categorical_stats": null,
      "datetime_stats": null
    },
    {
      "name": "region",
      "inferred_type": "categorical",
      "non_null_count": 3,
      "missing_count": 0,
      "missing_percentage": 0.0,
      "sentinel_count": 0,
      "unique_count": 2,
      "constant": false,
      "all_missing": false,
      "numeric_stats": null,
      "categorical_stats": {
        "top_values": [
          {"value": "North", "count": 2, "percentage": 66.6666666667},
          {"value": "South", "count": 1, "percentage": 33.3333333333}
        ],
        "unique_count": 2
      },
      "datetime_stats": null
    }
  ],
  "numeric_stats": {
    "age": {
      "count": 2,
      "mean": 31.0,
      "std": 1.4142135624,
      "min": 30.0,
      "median": 31.0,
      "max": 32.0,
      "q1": 30.5,
      "q3": 31.5
    }
  },
  "categorical_stats": {
    "region": {
      "unique_count": 2,
      "top_value": "North",
      "distribution": {
        "North": {"count": 2, "percentage": 66.6666666667},
        "South": {"count": 1, "percentage": 33.3333333333}
      }
    }
  },
  "sentinel_cell_count": 0,
  "source": {
    "dataset_id": 41,
    "version_number": 2,
    "sha256": "<sha256-of-stored-file-bytes>"
  }
}
```

`categorical_stats` and `datetime_stats` are null where they do not apply. Numeric columns do not receive category statistics. Category summaries are capped at ten values.

### Missingness response

```json
{
  "row_count": 3,
  "column_count": 2,
  "missing_cell_count": 1,
  "missing_percentage": 16.6666666667,
  "complete_row_count": 2,
  "rows_with_missing_count": 1,
  "columns_without_missing": ["region"],
  "entirely_missing_columns": [],
  "columns": [
    {
      "name": "age",
      "missing_count": 1,
      "missing_percentage": 33.3333333333,
      "non_missing_count": 2,
      "sentinel_count": 0,
      "missingness_indicator": {
        "missing_value": 1,
        "observed_value": 0,
        "missing_count": 1,
        "observed_count": 2
      }
    },
    {
      "name": "region",
      "missing_count": 0,
      "missing_percentage": 0.0,
      "non_missing_count": 3,
      "sentinel_count": 0,
      "missingness_indicator": {
        "missing_value": 1,
        "observed_value": 0,
        "missing_count": 0,
        "observed_count": 3
      }
    }
  ],
  "column_missingness_distribution": [
    {"missing_count_per_column": 0, "column_count": 1},
    {"missing_count_per_column": 1, "column_count": 1}
  ],
  "row_missingness_distribution": [
    {"missing_cells_per_row": 0, "row_count": 2},
    {"missing_cells_per_row": 1, "row_count": 1}
  ],
  "top_missing_patterns": [
    {"columns": ["age"], "row_count": 1}
  ],
  "top_column_cooccurrence": [],
  "cooccurrence_skipped_rows": 0,
  "sentinel_cell_count": 0,
  "missing_value_semantics": {
    "intrinsic_missing": "null, NaN, and whitespace-only strings",
    "sentinels": "only exact configured values after trimming and case-folding",
    "zero_and_false": "observed unless explicitly configured as sentinels",
    "literal_null_or_nan_text": "observed unless parsed as a NaN value or explicitly configured"
  },
  "source": {
    "dataset_id": 41,
    "version_number": 2,
    "sha256": "<sha256-of-stored-file-bytes>"
  }
}
```

The `columns` array includes every column, including zero-missing and entirely-missing columns. Pattern output is capped at 20 patterns; pairwise co-occurrence output is capped at 50 pairs. Co-occurrence may be skipped for high-width/high-cardinality rows and reports the skipped row count.

## Internal FastAPI routes

Spring sends:

```http
POST /api/ml/profiling/profile
X-Internal-Key: <configured service key>
Content-Type: application/json
```

```json
{
  "columns": ["age", "region"],
  "records": [
    {"age": 30, "region": "North"},
    {"age": null, "region": "South"}
  ],
  "sentinel_values": ["-999", "Unknown"]
}
```

The same request body is used at `/api/ml/profiling/missingness`. These endpoints validate column identity and table shape; they reject nested cell values and unsupported non-finite numeric values.

## Definitions and missing-value rules

- Column missing percentage: `100 * missing_count / row_count`; zero for a zero-row input.
- Dataset missing percentage: `100 * missing_cell_count / (row_count * column_count)`; zero when there are no cells.
- Complete rows contain no missing cells; rows-with-missing contain at least one.
- Numeric summaries include mean, median, sample standard deviation (`ddof=1`; null for one observation), min/max, and linear-interpolated quartiles. No numeric summaries are emitted for categorical, Boolean, or mixed columns.
- Unique counts exclude cells treated as missing. Constant is true when at least one non-missing value remains and the column has one unique value. All-missing is true for a non-empty dataset where every cell of that column is missing.
- Duplicate rows are exact duplicates in the parsed stored table.
- Memory is `pandas.DataFrame.memory_usage(index=True, deep=True)`; it excludes request/runtime overhead.
- Null, NaN, and whitespace-only strings are intrinsically missing. Empty CSV fields and Excel blank cells parse as null. CSV `NaN` numeric tokens parse as null. Literal text such as `null` remains observed unless configured.
- Sentinels are opt-in. String values are trimmed and case-folded for comparison; numeric cells use canonical numeric text (so `-999` matches a numeric `-999`). A configured value such as `"01"` does not coerce to numeric `1`. Zero, false, and `Unknown` remain observed by default.
- The service describes observed missingness only; it does not infer or claim MCAR, MAR, or MNAR.

## Bounds and errors

Limits:

- Multipart upload defaults: 20 MB per file and 25 MB per request, configurable through `MAX_UPLOAD_SIZE` and `MAX_UPLOAD_REQUEST_SIZE`.
- The frontend Nginx proxy permits 26 MB request bodies so Spring can enforce its multipart limits and return the documented JSON response. A request exceeding the proxy limit is also rejected as 413 with a generic JSON `message`.
- Stored table analysis: 200,000 data rows, 500 columns, and 2,000,000 cells.
- The stored source file is checked against the configured file-byte limit before profiling reads it into memory.
- Spring-to-FastAPI profiling JSON body: 32 MiB maximum. The FastAPI internal-key check is performed before the body-size check; both declared and streamed body sizes are bounded.
- CSV limits are checked while parsing rows, before the parser builds an unbounded table. Excel worksheet dimensions are checked before row iteration. The multipart limit bounds uploaded bytes before the controller reads them.

An upload that exceeds a multipart byte limit returns 413 with a JSON `message`, for example:

```json
{"message": "Upload exceeds the configured multipart size limit. Maximum file size: 20MB."}
```

The frontend proxy is configured above Spring's default 25 MB request limit so normal over-limit uploads reach Spring's multipart handler. Requests larger than the proxy limit are rejected directly with a generic JSON `message` and do not reach Spring.

A table that exceeds its row, column, or cell limit returns 413 with a JSON `message`, for example:

```json
{"message": "The dataset exceeds the supported profiling size limit."}
```

The file is not stored and a new dataset record/workspace is not created on a rejected upload. Invalid structure is not classified as oversized: unsupported formats, malformed CSV, and invalid Excel uploads remain 400. A malformed or unsupported stored table remains 422.

For either Spring profiling route, a source-table or serialized profiling-payload limit returns 413 with:

```json
{"message": "Dataset exceeds the supported profiling size limit."}
```

FastAPI's internal profiling endpoints return a sanitized 413 `detail` for table or body-size limits, such as `Profiling payload exceeds the 32 MiB request limit.` Invalid internal request schemas remain 422; invalid Spring analysis options remain 400.

HTTP-facing behavior:

| Condition | Spring response |
|---|---:|
| Missing/invalid JWT | 401 |
| Invalid options or request body | 400 |
| Dataset or saved version not owned/found | 404 |
| Stored file missing | 404 |
| Upload file/request or dataset table exceeds its configured limits | 413 |
| Stored table is invalid or unsupported (not oversized) | 422 |
| ML service unavailable/timed out | 502/504 |
| Invalid upload type, header, or tabular structure | 400 |

Error responses do not include cell contents, stored paths, or row values. FastAPI validation errors are sanitized by the Spring ML client before returning them to the browser.
