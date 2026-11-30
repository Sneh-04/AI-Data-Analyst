"""Descriptive diagnostics for observed and multiply imputed numeric values."""

from __future__ import annotations

import math
from collections.abc import Sequence
from typing import Any

import numpy as np
import pandas as pd
from scipy.stats import wasserstein_distance


def _finite_float(value: Any) -> float | None:
    try:
        converted = float(value)
    except (OverflowError, TypeError, ValueError):
        return None
    return converted if math.isfinite(converted) else None


def _numeric_summary(values: np.ndarray) -> dict[str, Any]:
    count = int(values.size)
    if count == 0:
        return {
            "n_values": 0,
            "mean": None,
            "sample_standard_deviation": None,
            "median": None,
            "q25": None,
            "q50": None,
            "q75": None,
        }

    with np.errstate(over="ignore", invalid="ignore"):
        mean = _finite_float(np.mean(values, dtype=np.longdouble))
        standard_deviation = (
            _finite_float(np.std(values, ddof=1, dtype=np.longdouble))
            if count >= 2
            else None
        )
        quantiles = np.quantile(values, [0.25, 0.5, 0.75])
    return {
        "n_values": count,
        "mean": mean,
        "sample_standard_deviation": standard_deviation,
        "median": _finite_float(np.median(values)),
        "q25": _finite_float(quantiles[0]),
        "q50": _finite_float(quantiles[1]),
        "q75": _finite_float(quantiles[2]),
    }


def observed_vs_imputed_diagnostics(
    original: pd.DataFrame,
    completed_datasets: Sequence[pd.DataFrame],
    columns: Sequence[str] | None = None,
) -> dict[str, Any]:
    """Compare observed values with fills at the original missing positions.

    Imputed values are concatenated across completed datasets solely to describe
    their pooled empirical distribution. They are repeated draws, not
    independent observations for inferential statistics.
    """
    selected_columns = (
        list(original.select_dtypes(include=[np.number]).columns)
        if columns is None
        else list(columns)
    )
    for column in selected_columns:
        if column not in original.columns:
            raise ValueError(f"diagnostic column {column!r} is missing")
        if not pd.api.types.is_numeric_dtype(original[column].dtype):
            raise ValueError(f"diagnostic column {column!r} must be numeric")

    feature_diagnostics = []
    for column in selected_columns:
        source = original[column].to_numpy(dtype=float, na_value=np.nan)
        if np.isinf(source).any():
            raise ValueError(f"diagnostic column {column!r} contains infinite values")

        missing_mask = original[column].isna().to_numpy()
        observed_mask = ~missing_mask
        observed_values = source[observed_mask]
        imputed_by_dataset = []

        for dataset in completed_datasets:
            if not dataset.index.equals(original.index) or not dataset.columns.equals(
                original.columns
            ):
                raise ValueError(
                    "completed datasets must preserve the original index and columns"
                )
            values = dataset[column].to_numpy(dtype=float, na_value=np.nan)
            if not np.array_equal(values[observed_mask], observed_values):
                raise ValueError(
                    f"completed dataset changed observed values in {column!r}"
                )
            if not missing_mask.any():
                continue
            imputed_values = values[missing_mask]
            if not np.isfinite(imputed_values).all():
                raise ValueError(
                    f"completed dataset has non-finite imputed values in {column!r}"
                )
            imputed_by_dataset.append(imputed_values)

        imputed_values = (
            np.concatenate(imputed_by_dataset)
            if imputed_by_dataset
            else np.empty(0, dtype=float)
        )
        if not missing_mask.any():
            status = "no_missing_values"
        elif observed_values.size == 0:
            status = "no_observed_reference"
        elif observed_values.size < 2 or imputed_values.size < 2:
            status = "insufficient_data"
        else:
            status = "available"

        distance = None
        if observed_values.size and imputed_values.size:
            with np.errstate(over="ignore", invalid="ignore"):
                distance = _finite_float(
                    wasserstein_distance(observed_values, imputed_values)
                )

        feature_diagnostics.append({
            "feature": column,
            "status": status,
            "n_observed_reference_values": int(observed_values.size),
            "n_originally_missing_cells": int(missing_mask.sum()),
            "n_imputed_values_across_datasets": int(imputed_values.size),
            "n_completed_datasets_contributing": len(imputed_by_dataset),
            "observed_summary": _numeric_summary(observed_values),
            "imputed_summary": _numeric_summary(imputed_values),
            "wasserstein_distance": distance,
        })

    return {
        "diagnostic_scope": "real_data_descriptive_only",
        "draw_aggregation": (
            "Imputed values at originally missing positions are concatenated "
            "descriptively across completed datasets. These repeated draws are "
            "not independent observations for inferential statistics."
        ),
        "interpretation": (
            "Similarity between observed and imputed distributions is descriptive "
            "and does not prove imputation accuracy or correctness."
        ),
        "features": feature_diagnostics,
    }
