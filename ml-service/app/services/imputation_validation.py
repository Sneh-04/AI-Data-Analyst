"""Input and explicit numeric-domain validation for imputation workflows."""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from numbers import Real
import math
import re
from typing import Any

import numpy as np
import pandas as pd


_COLUMN_NAME_SPLIT = re.compile(r"(?<=[a-z0-9])(?=[A-Z])|[^A-Za-z0-9]+")
_DATE_PREFIX = re.compile(r"^\s*\d{4}-\d{1,2}-\d{1,2}(?:[Tt\s].*)?$")
_DATE_SLASH = re.compile(r"^\s*\d{1,2}/\d{1,2}/\d{4}(?:\s.*)?$")


def validate_record_schema(records: Sequence[Mapping[str, Any]]) -> None:
    """Reject malformed or inconsistent JSON-record tables before DataFrame conversion."""
    if not records:
        raise ValueError("records must contain at least one row")
    if not all(isinstance(record, Mapping) for record in records):
        raise ValueError("each record must be a JSON object")

    columns = list(records[0])
    if not columns:
        raise ValueError("records must contain at least one column")
    if any(
        not isinstance(column, str)
        or not column.strip()
        or column != column.strip()
        for column in columns
    ):
        raise ValueError("column names must be non-empty strings")
    expected = set(columns)
    for row_number, record in enumerate(records, start=1):
        if set(record) != expected:
            missing = sorted(expected - set(record))
            extra = sorted(set(record) - expected)
            details = []
            if missing:
                details.append(f"missing keys {missing}")
            if extra:
                details.append(f"unexpected keys {extra}")
            raise ValueError(
                f"record {row_number} has inconsistent columns: {', '.join(details)}"
            )
        for column, value in record.items():
            if isinstance(value, (dict, list, tuple, set)):
                raise ValueError(
                    f"column {column!r} contains a nested value; flatten it before imputation"
                )


def validate_dataframe_schema(frame: pd.DataFrame) -> None:
    """Validate tabular structure without coercing, renaming, or dropping user columns."""
    if not isinstance(frame, pd.DataFrame):
        raise TypeError("imputation input must be a pandas DataFrame")
    if frame.empty or frame.shape[1] == 0:
        raise ValueError("imputation input must contain at least one row and one column")
    if not all(
        isinstance(column, str)
        and column.strip()
        and column == column.strip()
        for column in frame.columns
    ):
        raise ValueError("column names must be non-empty strings")
    if not frame.columns.is_unique:
        raise ValueError("column names must be unique")
    numeric = frame.select_dtypes(include=[np.number])
    if numeric.size:
        numeric_values = numeric.to_numpy(dtype=float, na_value=np.nan)
        if np.isinf(numeric_values).any():
            raise ValueError("numeric columns must not contain infinite values")
    for column in frame.columns:
        values = frame[column].dropna()
        if frame[column].map(
            lambda value: isinstance(value, (dict, list, tuple, set))
        ).any():
            raise ValueError(
                f"column {column!r} contains a nested value; flatten it before imputation"
            )
        families = set()
        for value in values:
            if isinstance(value, (bool, np.bool_)):
                families.add("boolean")
            elif isinstance(value, (Real, np.number)):
                families.add("numeric")
            elif isinstance(value, (str, np.str_)):
                families.add("string")
            elif isinstance(value, (pd.Timestamp, np.datetime64)):
                families.add("datetime")
            else:
                families.add(type(value).__name__)
        if len(families) > 1:
            raise ValueError(
                f"column {column!r} contains inconsistent value types: "
                + ", ".join(sorted(families))
            )


def id_like_columns(columns: Sequence[str]) -> set[str]:
    """Identify IDs only from explicit identifier naming, never integer shape alone."""
    identified = set()
    id_tokens = {"id", "uuid", "guid", "identifier"}
    for column in columns:
        tokens = [token.lower() for token in _COLUMN_NAME_SPLIT.split(column) if token]
        compact = "".join(tokens)
        if (
            id_tokens.intersection(tokens)
            or compact in {"recordid", "rowid", "objectid", "customerid"}
        ):
            identified.add(column)
    return identified


def resolve_identifier_columns(
    columns: Sequence[str],
    explicit_columns: Sequence[str] | None = None,
) -> set[str]:
    """Combine conservative name-based detection with caller-declared identifiers."""
    if explicit_columns and len(explicit_columns) != len(set(explicit_columns)):
        raise ValueError("identifier_columns must not contain duplicates")
    explicit = set(explicit_columns or ())
    unknown = explicit - set(columns)
    if unknown:
        raise ValueError(f"identifier columns are unknown: {sorted(unknown)}")
    return id_like_columns(columns) | explicit


def is_date_like_string_column(series: pd.Series) -> bool:
    values = series.dropna()
    if values.empty or not (
        pd.api.types.is_object_dtype(series.dtype)
        or pd.api.types.is_string_dtype(series.dtype)
    ):
        return False
    strings = values.astype(str)
    candidates = strings.map(
        lambda value: bool(_DATE_PREFIX.match(value) or _DATE_SLASH.match(value))
    )
    return bool(candidates.all())


def normalize_domain_constraints(
    frame: pd.DataFrame,
    constraints: Mapping[str, Any] | None,
) -> dict[str, dict[str, float | bool | None]]:
    """Validate explicit minimum, maximum, and integer constraints."""
    normalized: dict[str, dict[str, float | bool | None]] = {}
    for column, raw_constraint in (constraints or {}).items():
        if column not in frame.columns:
            raise ValueError(f"domain constraint refers to unknown column {column!r}")
        if not isinstance(raw_constraint, Mapping):
            if hasattr(raw_constraint, "model_dump"):
                raw_constraint = raw_constraint.model_dump()
            else:
                raise ValueError(f"domain constraint for {column!r} must be an object")
        unknown = set(raw_constraint) - {"min_value", "max_value", "integer"}
        if unknown:
            raise ValueError(
                f"unsupported domain constraint(s) for {column!r}: {sorted(unknown)}"
            )
        minimum = raw_constraint.get("min_value")
        maximum = raw_constraint.get("max_value")
        integer = raw_constraint.get("integer", False)
        if not isinstance(integer, bool):
            raise ValueError(f"integer constraint for {column!r} must be boolean")
        for label, value in (("min_value", minimum), ("max_value", maximum)):
            if value is not None and (
                isinstance(value, bool)
                or not isinstance(value, Real)
                or not math.isfinite(float(value))
            ):
                raise ValueError(f"{label} constraint for {column!r} must be finite")
        minimum = None if minimum is None else float(minimum)
        maximum = None if maximum is None else float(maximum)
        if minimum is not None and maximum is not None and minimum > maximum:
            raise ValueError(f"minimum exceeds maximum for domain constraint {column!r}")
        if not pd.api.types.is_numeric_dtype(frame[column].dtype):
            raise ValueError(f"domain constraints require numeric column {column!r}")
        observed = frame[column].dropna().to_numpy(dtype=float)
        if observed.size and (
            (minimum is not None and np.any(observed < minimum))
            or (maximum is not None and np.any(observed > maximum))
        ):
            raise ValueError(f"observed values in {column!r} violate its domain constraints")
        if integer and observed.size and not np.equal(observed, np.rint(observed)).all():
            raise ValueError(f"observed values in {column!r} violate its integer constraint")
        normalized[column] = {
            "min_value": minimum,
            "max_value": maximum,
            "integer": integer,
        }
    return normalized


def validate_imputed_values(
    completed: np.ndarray,
    original: np.ndarray,
    columns: Sequence[str],
    constraints: Mapping[str, Mapping[str, float | bool | None]],
) -> np.ndarray:
    """Apply integer constraints to missing cells and fail on any remaining violation."""
    result = np.array(completed, dtype=float, copy=True)
    original_values = np.asarray(original, dtype=float)
    missing = np.isnan(original_values)
    column_positions = {column: index for index, column in enumerate(columns)}
    for column, constraint in constraints.items():
        position = column_positions[column]
        imputed = missing[:, position]
        if constraint["integer"]:
            result[imputed, position] = np.rint(result[imputed, position])
        values = result[:, position]
        minimum, maximum = constraint["min_value"], constraint["max_value"]
        if (
            np.any(~np.isfinite(values[imputed]))
            or (minimum is not None and np.any(values[imputed] < minimum))
            or (maximum is not None and np.any(values[imputed] > maximum))
            or (
                constraint["integer"]
                and not np.equal(values[imputed], np.rint(values[imputed])).all()
            )
        ):
            raise ValueError(f"imputed values in {column!r} violate its domain constraints")
    result[~missing] = original_values[~missing]
    return result
