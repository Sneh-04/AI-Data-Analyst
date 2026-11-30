"""Dedicated, versioned Phase 7C point-fill integration."""

from __future__ import annotations

from collections import Counter
from datetime import date, datetime
from numbers import Real
from typing import Any, Mapping, Sequence

import numpy as np
import pandas as pd

from app.models.schemas import ImputationRequest
from app.services.imputation_config import make_nfcp_point_fill_v1_imputer
from app.services.imputation_validation import (
    id_like_columns,
    is_date_like_string_column,
    normalize_domain_constraints,
    validate_dataframe_schema,
    validate_imputed_values,
    validate_record_schema,
)
from app.services.profiling_service import (
    MAX_PROFILE_CELLS,
    MAX_PROFILE_COLUMNS,
    MAX_PROFILE_ROWS,
    _canonical,
    _is_missing,
    _typed_unique_key,
)

MAX_IMPUTATION_MATRIX_CELLS = 2_000_000
NFCP_DRAW_SEEDS = tuple(range(42, 62))


class ImputationInputError(ValueError):
    def __init__(self, code: str, *, issue_ordinal: int | None = None):
        super().__init__(code)
        self.code = code
        self.issue_ordinal = issue_ordinal


def _python_scalar(value: Any) -> Any:
    if isinstance(value, np.generic):
        return value.item()
    if isinstance(value, pd.Timestamp):
        return value.isoformat()
    return value


def _mode_first_observed(values: Sequence[Any]) -> Any:
    counts: Counter[tuple[str, str]] = Counter()
    originals: dict[tuple[str, str], Any] = {}
    first_positions: dict[tuple[str, str], int] = {}
    for position, raw_value in enumerate(values):
        value = _python_scalar(raw_value)
        key = _typed_unique_key(value)
        counts[key] += 1
        originals.setdefault(key, value)
        first_positions.setdefault(key, position)
    if not counts:
        raise ValueError("mode requires at least one observed value")
    maximum = max(counts.values())
    winner = min(
        (key for key, count in counts.items() if count == maximum),
        key=first_positions.__getitem__,
    )
    return originals[winner]


def _is_datetime_column(series: pd.Series) -> bool:
    values = series.dropna().tolist()
    return bool(values) and all(isinstance(value, (date, datetime, pd.Timestamp)) for value in values)


def _check_domain_constraints(
    constraints: Mapping[str, Mapping[str, Any]],
    frame: pd.DataFrame,
) -> dict[str, dict[str, float | bool | None]]:
    try:
        return normalize_domain_constraints(frame, constraints)
    except (TypeError, ValueError) as error:
        raise ImputationInputError("INVALID_DOMAIN_CONSTRAINT") from error


def impute_nfcp_point_fill_v1(request: ImputationRequest) -> dict[str, Any]:
    records = request.records
    columns = request.columns
    if not records or not columns:
        raise ImputationInputError("EMPTY_DATASET")
    if len(columns) > MAX_PROFILE_COLUMNS or len(records) > MAX_PROFILE_ROWS:
        raise ImputationInputError("INPUT_LIMIT_EXCEEDED")
    if len(records) * len(columns) > MAX_PROFILE_CELLS:
        raise ImputationInputError("INPUT_LIMIT_EXCEEDED")

    try:
        validate_record_schema(records)
        if len(set(columns)) != len(columns) or any(
            not isinstance(column, str) or not column.strip() or column != column.strip()
            for column in columns
        ):
            raise ValueError("invalid columns")
        expected = set(columns)
        if any(set(record) != expected for record in records):
            raise ValueError("record columns do not match")
        if len(request.identifier_columns) != len(set(request.identifier_columns)):
            raise ValueError("duplicate identifiers")
        if set(request.identifier_columns) - expected:
            raise ValueError("unknown identifier")
    except (TypeError, ValueError) as error:
        raise ImputationInputError("INVALID_TABLE_SCHEMA") from error

    sentinel_keys = {_canonical(value) for value in request.sentinel_values}
    original_rows = [{column: record[column] for column in columns} for record in records]
    normalized_rows: list[dict[str, Any]] = []
    missing_by_column: dict[str, list[bool]] = {column: [] for column in columns}
    for record in original_rows:
        normalized_record = {}
        for column in columns:
            missing, _ = _is_missing(record[column], sentinel_keys)
            missing_by_column[column].append(missing)
            normalized_record[column] = np.nan if missing else record[column]
        normalized_rows.append(normalized_record)
    frame = pd.DataFrame.from_records(normalized_rows, columns=columns)
    try:
        validate_dataframe_schema(frame)
    except (TypeError, ValueError) as error:
        raise ImputationInputError("UNSUPPORTED_INPUT") from error

    all_missing_columns = [
        index for index, column in enumerate(columns)
        if all(missing_by_column[column])
    ]
    if all_missing_columns:
        raise ImputationInputError(
            "ALL_MISSING_COLUMN",
            issue_ordinal=all_missing_columns[0],
        )

    confirmed_identifiers = set(request.identifier_columns)
    suggestions = id_like_columns(columns)
    for index, column in enumerate(columns):
        series = frame[column]
        missing_mask = np.asarray(missing_by_column[column], dtype=bool)
        if column in confirmed_identifiers and missing_mask.any():
            raise ImputationInputError("MISSING_IDENTIFIER", issue_ordinal=index)
        present = series.dropna().tolist()
        if _is_datetime_column(series) or is_date_like_string_column(series):
            if missing_mask.any():
                raise ImputationInputError("MISSING_DATETIME", issue_ordinal=index)

    constraints = _check_domain_constraints(request.domain_constraints, frame)
    numeric_columns = [
        column for column in columns
        if pd.api.types.is_numeric_dtype(frame[column].dtype)
        and not pd.api.types.is_bool_dtype(frame[column].dtype)
    ]
    numeric_values = (
        frame[numeric_columns].to_numpy(dtype=np.float64, na_value=np.nan)
        if numeric_columns else np.empty((len(frame), 0), dtype=np.float64)
    )
    if numeric_values.size and np.isinf(numeric_values).any():
        raise ImputationInputError("NON_FINITE_NUMERIC_INPUT")
    numeric_positions = {column: position for position, column in enumerate(numeric_columns)}

    resolved_methods: dict[str, str] = {}
    numeric_features: list[str] = []
    numeric_targets: list[str] = []
    mode_fills: dict[str, Any] = {}
    constant_fills: dict[str, Any] = {}
    total_missing = 0

    for column_index, column in enumerate(columns):
        missing_mask = np.asarray(missing_by_column[column], dtype=bool)
        missing_count = int(missing_mask.sum())
        total_missing += missing_count
        series = frame[column]
        present = series.dropna().tolist()
        if column in confirmed_identifiers:
            resolved_methods[column] = (
                "preserved_identifier_user_confirmed_suggestion"
                if column in suggestions
                else "preserved_identifier_user_declared"
            )
        elif not missing_count:
            resolved_methods[column] = "no_missing_preserved"
        elif all(isinstance(value, (bool, np.bool_)) for value in present):
            resolved_methods[column] = "boolean_mode"
            mode_fills[column] = _mode_first_observed(present)
        elif pd.api.types.is_numeric_dtype(series.dtype) and not pd.api.types.is_bool_dtype(series.dtype):
            unique_values = set(present)
            if len(unique_values) == 1:
                resolved_methods[column] = "constant_fill"
                constant_fills[column] = _python_scalar(present[0])
            elif unique_values == {0, 1}:
                resolved_methods[column] = "binary_numeric_mode"
                mode_fills[column] = _mode_first_observed(present)
            else:
                resolved_methods[column] = "nfcp_point_fill"
                numeric_targets.append(column)
        elif all(isinstance(value, str) for value in present):
            resolved_methods[column] = "categorical_mode"
            mode_fills[column] = _mode_first_observed(present)
        else:
            raise ImputationInputError("UNSUPPORTED_INPUT", issue_ordinal=column_index)

        if column in numeric_positions:
            numeric_values_in_column = frame[column].dropna().to_numpy(dtype=np.float64)
            if len(np.unique(numeric_values_in_column)) > 1 and set(np.unique(numeric_values_in_column)) != {0.0, 1.0}:
                if column not in confirmed_identifiers:
                    numeric_features.append(column)

    for column in request.domain_constraints:
        if column not in numeric_positions:
            raise ImputationInputError(
                "INVALID_DOMAIN_CONSTRAINT",
                issue_ordinal=columns.index(column) if column in columns else None,
            )

    if numeric_targets and (
        len(numeric_features) < 2
        or len(frame) * len(numeric_features) > MAX_IMPUTATION_MATRIX_CELLS
    ):
        raise ImputationInputError("NFCP_INELIGIBLE")

    if not total_missing:
        return {
            "status": "no_changes",
            "records": original_rows,
            "summary": {
                "rowCount": len(original_rows),
                "columnCount": len(columns),
                "imputedCellCount": 0,
                "unresolvedCellCount": 0,
            },
            "resolvedMethods": resolved_methods,
            "identifierSuggestions": [
                {"columnOrdinal": columns.index(column)}
                for column in columns if column in suggestions
            ],
            "drawSeeds": list(NFCP_DRAW_SEEDS),
            "diagnostics": {"numericDrawCount": 0},
        }

    output = [dict(record) for record in original_rows]
    for column, value in {**constant_fills, **mode_fills}.items():
        for row_index, is_missing in enumerate(missing_by_column[column]):
            if is_missing:
                output[row_index][column] = value

    numeric_missing_columns = [column for column in numeric_columns if any(missing_by_column[column])]
    if numeric_targets:
        ordered_features = [column for column in numeric_columns if column in numeric_features]
        feature_values = frame[ordered_features].to_numpy(dtype=np.float64, na_value=np.nan)
        feature_missing = np.isnan(feature_values)
        centers = np.nanmean(feature_values, axis=0)
        scales = np.nanstd(feature_values, axis=0, ddof=0)
        scales = np.where(np.isfinite(scales) & (scales > 0), scales, 1.0)
        scaled_values = (feature_values - centers) / scales
        feature_positions = {column: position for position, column in enumerate(ordered_features)}
        lower_bounds = np.full(len(ordered_features), -np.inf)
        upper_bounds = np.full(len(ordered_features), np.inf)
        for column, constraint in constraints.items():
            if column not in feature_positions:
                continue
            position = feature_positions[column]
            if constraint["min_value"] is not None:
                lower_bounds[position] = (constraint["min_value"] - centers[position]) / scales[position]
            if constraint["max_value"] is not None:
                upper_bounds[position] = (constraint["max_value"] - centers[position]) / scales[position]

        completed_draws = []
        for seed in NFCP_DRAW_SEEDS:
            imputer = make_nfcp_point_fill_v1_imputer(seed, lower_bounds, upper_bounds)
            completed_draws.append(imputer.fit_transform(scaled_values))
        completed_scaled = np.stack(completed_draws, axis=0)
        completed_values = completed_scaled * scales + centers
        point_estimates = completed_values.mean(axis=0)
        np.std(completed_values, axis=0, ddof=1)
        observed_values = feature_values.copy()
        point_estimates[~feature_missing] = observed_values[~feature_missing]
        feature_constraints = {
            column: constraints[column]
            for column in ordered_features
            if column in constraints
        }
        point_estimates = validate_imputed_values(
            point_estimates,
            feature_values,
            ordered_features,
            feature_constraints,
        )
        for column, position in feature_positions.items():
            for row_index in np.flatnonzero(feature_missing[:, position]):
                output[row_index][column] = float(point_estimates[row_index, position])

    if numeric_missing_columns:
        all_numeric_missing = np.column_stack(
            [np.asarray(missing_by_column[column], dtype=bool) for column in numeric_columns]
        )
        numeric_original = frame[numeric_columns].to_numpy(dtype=np.float64, na_value=np.nan)
        numeric_completed = numeric_original.copy()
        for column in numeric_missing_columns:
            position = numeric_positions[column]
            values = [output[row][column] for row in range(len(output))]
            numeric_completed[:, position] = np.asarray(values, dtype=np.float64)
        validated_numeric = validate_imputed_values(
            numeric_completed,
            numeric_original,
            numeric_columns,
            constraints,
        )
        for column in numeric_missing_columns:
            position = numeric_positions[column]
            for row_index in np.flatnonzero(all_numeric_missing[:, position]):
                output[row_index][column] = float(validated_numeric[row_index, position])

    return {
        "status": "completed",
        "records": output,
        "summary": {
            "rowCount": len(output),
            "columnCount": len(columns),
            "imputedCellCount": total_missing,
            "unresolvedCellCount": 0,
        },
        "resolvedMethods": resolved_methods,
        "identifierSuggestions": [
            {"columnOrdinal": columns.index(column)}
            for column in columns if column in suggestions
        ],
        "drawSeeds": list(NFCP_DRAW_SEEDS),
        "diagnostics": {
            "numericDrawCount": len(NFCP_DRAW_SEEDS) if numeric_targets else 0,
            "featureOrdinals": [
                columns.index(column)
                for column in columns if column in numeric_features
            ],
            "categoricalTiePolicy": "first_observed_v1",
        },
    }
