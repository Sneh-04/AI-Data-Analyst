"""Shared feature classification for numeric-only imputation experiments."""

from __future__ import annotations

from collections.abc import Sequence
from typing import Any

import numpy as np
import pandas as pd


NFCP_SUPPORTED_TYPES = ("continuous_numeric", "integer_numeric")


def classify_experiment_features(
    frame: pd.DataFrame,
    target_column: str | None = None,
    identifier_columns: Sequence[str] = (),
) -> dict[str, Any]:
    """Classify columns without inferring identifiers from integer values.

    Numeric binary features are deliberately separate from continuous and
    integer-valued numeric features because posterior Gaussian draws are not
    inherently appropriate for binary domains.
    """
    identifiers = list(identifier_columns)
    if len(set(identifiers)) != len(identifiers):
        raise ValueError("identifier_columns must be unique")
    missing_identifiers = [column for column in identifiers if column not in frame]
    if missing_identifiers:
        raise ValueError(
            f"identifier columns are missing from the feature frame: {missing_identifiers}"
        )
    if target_column in identifiers:
        raise ValueError("target_column cannot also be an identifier")

    feature_types: dict[str, str] = {}
    for column in frame.columns:
        if column in identifiers or column == target_column:
            continue
        series = frame[column]
        if (
            pd.api.types.is_bool_dtype(series.dtype)
            or pd.api.types.is_object_dtype(series.dtype)
            or pd.api.types.is_string_dtype(series.dtype)
            or isinstance(series.dtype, pd.CategoricalDtype)
        ):
            feature_types[column] = (
                "binary_numeric"
                if pd.api.types.is_bool_dtype(series.dtype)
                else "categorical"
            )
            continue
        if pd.api.types.is_numeric_dtype(series.dtype):
            values = series.dropna().to_numpy(dtype=float)
            unique_values = np.unique(values)
            if (
                unique_values.size > 0
                and np.isin(unique_values, [0.0, 1.0]).all()
            ):
                feature_types[column] = "binary_numeric"
            elif values.size and np.equal(values, np.floor(values)).all():
                feature_types[column] = "integer_numeric"
            else:
                feature_types[column] = "continuous_numeric"
        else:
            feature_types[column] = "categorical"

    columns_by_type = {
        feature_type: [
            column for column, classified_type in feature_types.items()
            if classified_type == feature_type
        ]
        for feature_type in (
            "continuous_numeric",
            "integer_numeric",
            "binary_numeric",
            "categorical",
        )
    }
    nfcp_supported = [
        column
        for column, feature_type in feature_types.items()
        if feature_type in NFCP_SUPPORTED_TYPES
    ]
    return {
        "target_column": target_column,
        "identifier_columns": identifiers,
        "feature_type_by_column": feature_types,
        "columns_by_type": columns_by_type,
        "nfcp_supported_columns": nfcp_supported,
        "nfcp_excluded_binary_columns": columns_by_type["binary_numeric"],
        "nfcp_excluded_categorical_columns": columns_by_type["categorical"],
        "nfcp_supported_feature_types": list(NFCP_SUPPORTED_TYPES),
    }


def nfcp_numeric_mask(
    columns: Sequence[str], classification: dict[str, Any]
) -> np.ndarray:
    """Return a positional mask for NFCP-supported columns in frame order."""
    feature_types = classification["feature_type_by_column"]
    missing = [column for column in columns if column not in feature_types]
    if missing:
        raise ValueError(
            "NFCP feature selection received target or identifier columns: "
            + ", ".join(missing)
        )
    return np.asarray(
        [feature_types[column] in NFCP_SUPPORTED_TYPES for column in columns],
        dtype=bool,
    )


def extract_nfcp_numeric_subset(
    frame: pd.DataFrame, classification: dict[str, Any]
) -> pd.DataFrame:
    """Select only continuous/integer numeric features, never target or IDs."""
    feature_types = classification["feature_type_by_column"]
    selected = [
        column
        for column in frame.columns
        if feature_types.get(column) in NFCP_SUPPORTED_TYPES
    ]
    return frame.loc[:, selected].copy()
