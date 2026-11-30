"""Dataset profiling and missingness summaries for stored tabular inputs."""

from __future__ import annotations

from collections import Counter
from collections.abc import Mapping, Sequence
from datetime import date, datetime
import math
from numbers import Real
import re
from typing import Any

import numpy as np
import pandas as pd

MAX_PROFILE_ROWS = 200_000
MAX_PROFILE_COLUMNS = 500
MAX_PROFILE_CELLS = 2_000_000
MAX_CATEGORICAL_VALUES = 10
MAX_MISSING_PATTERNS = 20
MAX_COOCCURRENCE_COLUMNS_PER_ROW = 16
MAX_COOCCURRENCE_COLUMNS = 64

_NUMERIC_TEXT = re.compile(r"^[+-]?(?:\d+(?:\.\d*)?|\.\d+)(?:[eE][+-]?\d+)?$")
_DATE_TEXT = re.compile(
    r"^\s*(?:\d{4}-\d{1,2}-\d{1,2}(?:[Tt\s].*)?|\d{1,2}[/-]\d{1,2}[/-]\d{2,4}(?:\s.*)?)\s*$"
)


class ProfileLimitError(ValueError):
    """Raised when a table exceeds the bounded analysis limits."""


def _python_scalar(value: Any) -> Any:
    if isinstance(value, np.generic):
        return value.item()
    if isinstance(value, pd.Timestamp):
        return value.isoformat()
    return value


def _canonical(value: Any) -> str:
    value = _python_scalar(value)
    if isinstance(value, bool):
        return "true" if value else "false"
    if isinstance(value, Real):
        number = float(value)
        if number.is_integer():
            return str(int(number))
        return format(number, ".15g")
    return str(value).strip().casefold()


def _is_missing(value: Any, sentinel_keys: set[str]) -> tuple[bool, bool]:
    value = _python_scalar(value)
    if value is None:
        return True, False
    if isinstance(value, Real) and not isinstance(value, bool) and math.isnan(float(value)):
        return True, False
    if isinstance(value, str) and not value.strip():
        return True, False
    is_sentinel = bool(sentinel_keys) and _canonical(value) in sentinel_keys
    return is_sentinel, is_sentinel


def _validate_table(
    columns: Sequence[str],
    records: Sequence[Mapping[str, Any]],
    sentinel_values: Sequence[str],
) -> tuple[pd.DataFrame, pd.DataFrame, pd.DataFrame]:
    normalized_columns = list(columns)
    if any(not isinstance(name, str) or not name.strip() or name != name.strip() for name in normalized_columns):
        raise ValueError("Column names must be non-empty strings without surrounding whitespace.")
    if len(set(normalized_columns)) != len(normalized_columns):
        raise ValueError("Column names must be unique.")
    if len(normalized_columns) > MAX_PROFILE_COLUMNS:
        raise ProfileLimitError(f"Dataset exceeds the {MAX_PROFILE_COLUMNS}-column profiling limit.")
    if len(records) > MAX_PROFILE_ROWS or len(records) * len(normalized_columns) > MAX_PROFILE_CELLS:
        raise ProfileLimitError("Dataset exceeds the supported profiling size limit.")
    if not normalized_columns and records:
        raise ValueError("Records must include at least one column.")
    if any(not isinstance(value, str) or not value.strip() for value in sentinel_values):
        raise ValueError("Sentinel values must be non-empty strings.")

    expected = set(normalized_columns)
    for record in records:
        if not isinstance(record, Mapping) or set(record) != expected:
            raise ValueError("Records must have the same columns as the stored dataset schema.")
        for value in record.values():
            if isinstance(value, (dict, list, tuple, set)):
                raise ValueError("Nested cell values are not supported for profiling.")
            if isinstance(value, Real) and not isinstance(value, bool) and math.isinf(float(value)):
                raise ValueError("Non-finite numeric values are not supported for profiling.")

    sentinel_keys = {_canonical(value) for value in sentinel_values}
    frame = pd.DataFrame.from_records(records, columns=normalized_columns)
    missing = pd.DataFrame(False, index=frame.index, columns=frame.columns)
    sentinels = pd.DataFrame(False, index=frame.index, columns=frame.columns)
    for column in normalized_columns:
        results = [_is_missing(value, sentinel_keys) for value in frame[column].tolist()]
        missing[column] = [result[0] for result in results]
        sentinels[column] = [result[1] for result in results]
    return frame, missing, sentinels


def _typed_unique_key(value: Any) -> tuple[str, str]:
    scalar = _python_scalar(value)
    if isinstance(scalar, bool):
        return "boolean", str(scalar)
    if isinstance(scalar, Real):
        return "numeric", _canonical(scalar)
    if isinstance(scalar, (date, datetime)):
        return "datetime", scalar.isoformat()
    return type(scalar).__name__, str(scalar)


def _date_values(values: list[Any]) -> list[pd.Timestamp] | None:
    if not values:
        return None
    if not all(
        isinstance(value, (date, datetime))
        or (isinstance(value, str) and _DATE_TEXT.match(value))
        for value in values
    ):
        return None
    parsed = pd.to_datetime(values, errors="coerce", utc=True, format="mixed")
    if parsed.isna().any():
        return None
    return list(parsed)


def _numeric_values(values: list[Any]) -> list[float] | None:
    if not values:
        return None
    if all(isinstance(value, Real) and not isinstance(value, bool) for value in values):
        return [float(value) for value in values]
    if all(isinstance(value, str) and _NUMERIC_TEXT.fullmatch(value.strip()) for value in values):
        parsed = [float(value) for value in values]
        return parsed if all(math.isfinite(value) for value in parsed) else None
    return None


def _number_or_none(value: float | np.floating[Any]) -> float | None:
    number = float(value)
    return number if math.isfinite(number) else None


def _categorical_stats(values: list[Any]) -> dict[str, Any]:
    counts: Counter[tuple[str, str]] = Counter()
    originals: dict[tuple[str, str], Any] = {}
    for value in values:
        key = _typed_unique_key(value)
        counts[key] += 1
        originals[key] = _python_scalar(value)
    ordered = sorted(counts, key=lambda key: (-counts[key], str(originals[key]).casefold(), key[0]))
    top = ordered[:MAX_CATEGORICAL_VALUES]
    return {
        "top_values": [
            {
                "value": originals[key],
                "count": int(counts[key]),
                "percentage": 100.0 * counts[key] / len(values),
            }
            for key in top
        ],
        "unique_count": len(counts),
    }


def _column_profile(
    name: str,
    values: list[Any],
    missing_count: int,
    sentinel_count: int,
    row_count: int,
    sentinel_keys: set[str],
) -> dict[str, Any]:
    present = [value for value in values if not _is_missing(value, sentinel_keys)[0]]
    unique_count = len({_typed_unique_key(value) for value in present})
    families = {
        "boolean" if isinstance(value, bool)
        else "numeric" if isinstance(value, Real)
        else "datetime" if isinstance(value, (date, datetime))
        else "string" if isinstance(value, str)
        else type(value).__name__
        for value in present
    }
    numeric = _numeric_values(present)
    dates = _date_values(present)
    if not present:
        inferred_type = "unknown"
    elif families == {"boolean"} or (
        families == {"string"}
        and all(value.strip().casefold() in {"true", "false"} for value in present)
    ):
        inferred_type = "boolean"
    elif numeric is not None:
        inferred_type = "numeric"
    elif dates is not None:
        inferred_type = "datetime"
    elif len(families) > 1:
        inferred_type = "mixed"
    else:
        inferred_type = (
            "categorical"
            if unique_count <= max(20, math.ceil(len(present) * 0.05))
            else "text"
        )
    if numeric is not None:
        unique_count = len({_canonical(value) for value in numeric})

    result: dict[str, Any] = {
        "name": name,
        "inferred_type": inferred_type,
        "non_null_count": row_count - missing_count,
        "missing_count": missing_count,
        "missing_percentage": 100.0 * missing_count / row_count if row_count else 0.0,
        "sentinel_count": sentinel_count,
        "unique_count": unique_count,
        "constant": bool(present) and unique_count == 1,
        "all_missing": row_count > 0 and missing_count == row_count,
        "numeric_stats": None,
        "categorical_stats": None,
        "datetime_stats": None,
    }
    if inferred_type == "numeric" and numeric is not None:
        numeric_array = np.asarray(numeric, dtype=float)
        result["numeric_stats"] = {
            "mean": _number_or_none(np.mean(numeric_array, dtype=np.longdouble)),
            "median": _number_or_none(np.median(numeric_array)),
            "standard_deviation": (
                _number_or_none(np.std(numeric_array, ddof=1))
                if len(numeric) > 1
                else None
            ),
            "minimum": _number_or_none(np.min(numeric_array)),
            "maximum": _number_or_none(np.max(numeric_array)),
            "quartiles": {
                "q1": _number_or_none(np.quantile(numeric_array, 0.25)),
                "q2": _number_or_none(np.quantile(numeric_array, 0.50)),
                "q3": _number_or_none(np.quantile(numeric_array, 0.75)),
            },
        }
    elif inferred_type in {"categorical", "text", "boolean"} and present:
        category_values = present
        if families == {"string"} and inferred_type == "boolean":
            category_values = [value.strip().casefold() == "true" for value in present]
        result["categorical_stats"] = _categorical_stats(category_values)
    elif inferred_type == "datetime" and dates is not None:
        result["datetime_stats"] = {
            "minimum": min(dates).isoformat(),
            "maximum": max(dates).isoformat(),
            "unique_count": unique_count,
        }
    return result


def _summarize(
    columns: Sequence[str],
    records: Sequence[Mapping[str, Any]],
    sentinel_values: Sequence[str],
) -> tuple[pd.DataFrame, pd.DataFrame, pd.DataFrame, list[dict[str, Any]]]:
    frame, missing, sentinels = _validate_table(columns, records, sentinel_values)
    row_count, column_count = frame.shape
    sentinel_keys = {_canonical(value) for value in sentinel_values}
    column_profiles = [
        _column_profile(
            name,
            frame[name].tolist(),
            int(missing[name].sum()),
            int(sentinels[name].sum()),
            row_count,
            sentinel_keys,
        )
        for name in columns
    ]
    return frame, missing, sentinels, column_profiles


def profile_dataset(
    columns: Sequence[str],
    records: Sequence[Mapping[str, Any]],
    sentinel_values: Sequence[str] = (),
) -> dict[str, Any]:
    frame, missing, sentinels, column_profiles = _summarize(columns, records, sentinel_values)
    row_count, column_count = frame.shape
    cell_count = row_count * column_count
    missing_cell_count = int(missing.to_numpy().sum())
    numeric_stats = {
        profile["name"]: {
            "count": profile["non_null_count"],
            "mean": profile["numeric_stats"]["mean"],
            "std": profile["numeric_stats"]["standard_deviation"],
            "min": profile["numeric_stats"]["minimum"],
            "median": profile["numeric_stats"]["median"],
            "max": profile["numeric_stats"]["maximum"],
            "q1": profile["numeric_stats"]["quartiles"]["q1"],
            "q3": profile["numeric_stats"]["quartiles"]["q3"],
        }
        for profile in column_profiles
        if profile["numeric_stats"] is not None
    }
    categorical_stats = {
        profile["name"]: {
            "unique_count": profile["categorical_stats"]["unique_count"],
            "top_value": profile["categorical_stats"]["top_values"][0]["value"],
            "distribution": {
                str(item["value"]): {
                    "count": item["count"],
                    "percentage": item["percentage"],
                }
                for item in profile["categorical_stats"]["top_values"]
            },
        }
        for profile in column_profiles
        if profile["categorical_stats"] is not None
    }
    return {
        "row_count": row_count,
        "column_count": column_count,
        "cell_count": cell_count,
        "duplicate_row_count": int(frame.duplicated().sum()) if row_count else 0,
        "missing_cell_count": missing_cell_count,
        "missing_percentage": 100.0 * missing_cell_count / cell_count if cell_count else 0.0,
        "complete_row_count": int((~missing.any(axis=1)).sum()),
        "rows_with_missing_count": int(missing.any(axis=1).sum()),
        "estimated_dataframe_memory_bytes": int(frame.memory_usage(index=True, deep=True).sum()),
        "memory_estimate_basis": "pandas deep memory usage of the in-memory table; excludes request and runtime overhead",
        "columns": column_profiles,
        "numeric_stats": numeric_stats,
        "categorical_stats": categorical_stats,
        "sentinel_cell_count": int(sentinels.to_numpy().sum()),
    }


def analyze_missingness(
    columns: Sequence[str],
    records: Sequence[Mapping[str, Any]],
    sentinel_values: Sequence[str] = (),
) -> dict[str, Any]:
    frame, missing, sentinels, _ = _summarize(columns, records, sentinel_values)
    row_count, column_count = frame.shape
    cell_count = row_count * column_count
    row_missing_counts = missing.sum(axis=1).to_numpy(dtype=int)
    column_missing_counts = missing.sum(axis=0).to_numpy(dtype=int)

    column_summaries = []
    for index, name in enumerate(columns):
        count = int(column_missing_counts[index])
        sentinel_count = int(sentinels[name].sum())
        column_summaries.append({
            "name": name,
            "missing_count": count,
            "missing_percentage": 100.0 * count / row_count if row_count else 0.0,
            "non_missing_count": row_count - count,
            "sentinel_count": sentinel_count,
            "missingness_indicator": {
                "missing_value": 1,
                "observed_value": 0,
                "missing_count": count,
                "observed_count": row_count - count,
            },
        })

    column_distribution = Counter(column_missing_counts.tolist())
    row_distribution = Counter(row_missing_counts.tolist())
    pattern_counts: Counter[tuple[int, ...]] = Counter()
    cooccurrence: Counter[tuple[int, int]] = Counter()
    cooccurrence_skipped_rows = 0
    for row_index, count in enumerate(row_missing_counts):
        indexes = tuple(np.flatnonzero(missing.iloc[row_index].to_numpy(dtype=bool)).tolist())
        if indexes:
            pattern_counts[indexes] += 1
        if indexes and (
            len(indexes) > MAX_COOCCURRENCE_COLUMNS_PER_ROW
            or column_count > MAX_COOCCURRENCE_COLUMNS
        ):
            cooccurrence_skipped_rows += 1
        elif indexes:
            for left_index, left in enumerate(indexes):
                for right in indexes[left_index + 1:]:
                    cooccurrence[(left, right)] += 1

    top_patterns = sorted(pattern_counts.items(), key=lambda item: (-item[1], item[0]))[:MAX_MISSING_PATTERNS]
    top_cooccurrence = sorted(cooccurrence.items(), key=lambda item: (-item[1], item[0]))[:50]
    missing_cell_count = int(missing.to_numpy().sum())
    return {
        "row_count": row_count,
        "column_count": column_count,
        "missing_cell_count": missing_cell_count,
        "missing_percentage": 100.0 * missing_cell_count / cell_count if cell_count else 0.0,
        "complete_row_count": int((row_missing_counts == 0).sum()),
        "rows_with_missing_count": int((row_missing_counts > 0).sum()),
        "columns_without_missing": [name for name, count in zip(columns, column_missing_counts) if count == 0],
        "entirely_missing_columns": [
            name for name, count in zip(columns, column_missing_counts)
            if row_count > 0 and count == row_count
        ],
        "columns": column_summaries,
        "column_missingness_distribution": [
            {"missing_count_per_column": int(count), "column_count": int(number)}
            for count, number in sorted(column_distribution.items())
        ],
        "row_missingness_distribution": [
            {"missing_cells_per_row": int(count), "row_count": int(number)}
            for count, number in sorted(row_distribution.items())
        ],
        "top_missing_patterns": [
            {"columns": [columns[index] for index in indexes], "row_count": int(count)}
            for indexes, count in top_patterns
        ],
        "top_column_cooccurrence": [
            {
                "columns": [columns[left], columns[right]],
                "co_missing_row_count": int(count),
            }
            for (left, right), count in top_cooccurrence
        ],
        "cooccurrence_skipped_rows": cooccurrence_skipped_rows,
        "sentinel_cell_count": int(sentinels.to_numpy().sum()),
        "missing_value_semantics": {
            "intrinsic_missing": "null, NaN, and whitespace-only strings",
            "sentinels": "only exact configured values after trimming and case-folding",
            "zero_and_false": "observed unless explicitly configured as sentinels",
            "literal_null_or_nan_text": "observed unless parsed as a NaN value or explicitly configured",
        },
    }
