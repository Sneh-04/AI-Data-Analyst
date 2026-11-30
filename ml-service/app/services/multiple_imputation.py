"""Multiple imputation and complete-data analyses for pooled inference."""

from __future__ import annotations

import warnings
from numbers import Integral
from typing import Literal

import numpy as np
import pandas as pd
import statsmodels.api as sm
from sklearn.exceptions import ConvergenceWarning

from app.services.imputation_config import NFCP_MAX_ITER, make_nfcp_imputer
from app.services.imputation_validation import (
    normalize_domain_constraints,
    resolve_identifier_columns,
    validate_dataframe_schema,
    validate_imputed_values,
)

ImputationMethod = Literal["proper", "improper"]
Estimand = Literal["mean", "ols_slope"]

_CONVERGENCE_STATUSES = (
    "iteration_completed_before_limit",
    "iteration_limit_reached",
    "convergence_could_not_be_established",
    "diagnostic_unavailable",
)


def _imputation_convergence_diagnostic(
    imputation: int,
    imputer: object,
    warning_messages: list[str],
) -> dict[str, object]:
    """Describe public IterativeImputer iteration metadata, not chain convergence."""
    maximum = getattr(imputer, "max_iter", None)
    iterations = getattr(imputer, "n_iter_", None)
    valid_maximum = (
        isinstance(maximum, Integral)
        and not isinstance(maximum, bool)
        and maximum > 0
    )
    valid_iterations = (
        isinstance(iterations, Integral)
        and not isinstance(iterations, bool)
        and iterations >= 0
    )
    configured_maximum = int(maximum) if valid_maximum else NFCP_MAX_ITER
    iterations_performed = int(iterations) if valid_iterations else None
    iteration_limit_reached = (
        iterations_performed >= configured_maximum
        if iterations_performed is not None and valid_maximum
        else None
    )

    if warning_messages:
        status = "convergence_could_not_be_established"
    elif iterations_performed is None or not valid_maximum:
        status = "diagnostic_unavailable"
    elif iteration_limit_reached:
        status = "iteration_limit_reached"
    else:
        status = "iteration_completed_before_limit"

    return {
        "imputation": imputation,
        "iterations_performed": iterations_performed,
        "configured_max_iterations": configured_maximum,
        "iteration_limit_reached": iteration_limit_reached,
        "convergence_warning_count": len(warning_messages),
        "convergence_warning_messages": warning_messages,
        "status": status,
        "statistical_chain_convergence": "not_established",
        "interpretation": (
            "IterativeImputer iteration metadata and warnings do not establish "
            "statistical convergence of the multiple-imputation chain."
        ),
    }


def summarize_convergence_diagnostics(
    diagnostics: list[dict[str, object]],
    requested_imputations: int,
    configured_max_iterations: int = NFCP_MAX_ITER,
) -> dict[str, object]:
    """Aggregate per-imputation iteration statuses without claiming convergence."""
    status_counts = {status: 0 for status in _CONVERGENCE_STATUSES}
    for diagnostic in diagnostics:
        status = diagnostic.get("status")
        if status not in status_counts:
            status = "diagnostic_unavailable"
        status_counts[status] += 1

    if not diagnostics:
        status = "diagnostic_unavailable"
    elif status_counts["convergence_could_not_be_established"]:
        status = "convergence_could_not_be_established"
    elif status_counts["iteration_limit_reached"] == len(diagnostics):
        status = "iteration_limit_reached"
    elif status_counts["iteration_completed_before_limit"] == len(diagnostics):
        status = "iteration_completed_before_limit"
    elif status_counts["diagnostic_unavailable"] == len(diagnostics):
        status = "diagnostic_unavailable"
    else:
        status = "mixed"

    return {
        "status": status,
        "requested_imputations": requested_imputations,
        "diagnosed_imputations": len(diagnostics),
        "configured_max_iterations": configured_max_iterations,
        "status_counts": status_counts,
        "per_imputation": diagnostics,
        "statistical_chain_convergence": "not_established",
        "interpretation": (
            "With sample_posterior=True, IterativeImputer's early-stopping "
            "criterion is disabled. Reaching max_iter is not evidence of "
            "statistical convergence of the multiple-imputation chains."
        ),
    }


def impute_m_datasets(
    df: pd.DataFrame,
    target: str,
    m: int,
    seed: int,
    method: ImputationMethod,
    domain_constraints: dict | None = None,
    identifier_columns: list[str] | None = None,
    diagnostics: list[dict[str, object]] | None = None,
) -> list[pd.DataFrame]:
    """Create ``m`` numeric imputations and optionally capture iteration metadata.

    IterativeImputer's stopping criterion is disabled when posterior sampling is
    enabled, so its iteration count and warnings do not establish statistical
    convergence of the multiple-imputation chains.
    """
    validate_dataframe_schema(df)
    if method not in ("proper", "improper"):
        raise ValueError("method must be 'proper' or 'improper'")
    if m < 2:
        raise ValueError("m must be at least 2")
    if target not in df.columns:
        raise ValueError(f"target column {target!r} is missing")

    id_columns = resolve_identifier_columns(list(df.columns), identifier_columns)
    for column in id_columns:
        if df[column].isna().any():
            raise ValueError(
                f"identifier column {column!r} contains missing values; repair identifiers before inference"
            )
    all_missing = df.columns[df.isna().all()].tolist()
    if all_missing:
        raise ValueError(
            "all-missing columns cannot be imputed reliably: "
            + ", ".join(all_missing)
        )
    unsupported_missing = [
        column
        for column in df.columns
        if column not in id_columns
        and df[column].isna().any()
        and not pd.api.types.is_numeric_dtype(df[column].dtype)
    ]
    if unsupported_missing:
        raise ValueError(
            "missing values in non-numeric columns are unsupported by numeric inference: "
            + ", ".join(unsupported_missing)
        )
    constraints = normalize_domain_constraints(df, domain_constraints)

    numeric = df.select_dtypes(include=[np.number]).copy()
    numeric = numeric.drop(columns=list(id_columns.intersection(numeric.columns)))
    if target not in numeric.columns:
        raise ValueError("target must be numeric")
    if np.isinf(numeric.to_numpy(dtype=float)).any():
        raise ValueError("numeric columns must not contain infinite values")

    if numeric[target].notna().sum() == 0:
        raise ValueError("target must have at least one observed value")

    numeric_constraints = {
        column: constraint
        for column, constraint in constraints.items()
        if column in numeric.columns
    }
    values = numeric.to_numpy(dtype=float)
    incomplete_columns = np.isnan(values).any(axis=0)
    constant_columns = {
        column: numeric[column].dropna().iloc[0]
        for column in numeric.columns
        if numeric[column].nunique(dropna=True) <= 1
    }
    variable_columns = [
        column for column in numeric.columns if column not in constant_columns
    ]
    if (
        target in constant_columns
        and incomplete_columns[list(numeric.columns).index(target)]
    ):
        raise ValueError(
            f"target column {target!r} is constant but contains missing values; "
            "a pooled inferential estimate is not identifiable"
        )
    model_numeric = numeric.loc[:, variable_columns]
    model_values = model_numeric.to_numpy(dtype=float)
    model_observed = ~np.isnan(model_values)
    model_incomplete_columns = np.isnan(model_values).any(axis=0)
    centers = np.nanmean(model_values, axis=0) if variable_columns else np.array([])
    scales = np.nanstd(model_values, axis=0) if variable_columns else np.array([])
    scales = np.where(np.isfinite(scales) & (scales > 0), scales, 1.0)
    scaled_values = (
        (model_values - centers) / scales if variable_columns else model_values.copy()
    )
    positions = {column: index for index, column in enumerate(variable_columns)}
    lower_bounds = np.full(len(variable_columns), -np.inf)
    upper_bounds = np.full(len(variable_columns), np.inf)
    for column, constraint in numeric_constraints.items():
        if column not in positions:
            continue
        position = positions[column]
        if constraint["min_value"] is not None:
            lower_bounds[position] = (
                constraint["min_value"] - centers[position]
            ) / scales[position]
        if constraint["max_value"] is not None:
            upper_bounds[position] = (
                constraint["max_value"] - centers[position]
            ) / scales[position]

    rng = np.random.RandomState(seed % (2**32))
    completed_datasets: list[pd.DataFrame] = []

    for draw in range(m):
        draw_seed = int(rng.randint(0, np.iinfo(np.int32).max))
        imputer = make_nfcp_imputer(
            draw_seed,
            sample_posterior=True,
            min_value=lower_bounds,
            max_value=upper_bounds,
            skip_complete=True,
        )
        caught_warnings: list[warnings.WarningMessage] = []
        with warnings.catch_warnings(record=True) as caught_warnings:
            warnings.simplefilter("always", ConvergenceWarning)
            if not variable_columns:
                completed_model = scaled_values.copy()
            elif method == "proper":
                bootstrap = None
                for _ in range(100):
                    candidate = rng.randint(0, len(numeric), size=len(numeric))
                    bootstrap_values = scaled_values[candidate]
                    has_observed = ~np.isnan(bootstrap_values).all(axis=0)
                    has_missing = np.isnan(bootstrap_values).any(axis=0)
                    if has_observed.all() and has_missing[model_incomplete_columns].all():
                        bootstrap = candidate
                        break
                if bootstrap is None:
                    raise ValueError(
                        "could not draw a bootstrap sample with observed values"
                    )
                imputer.fit(scaled_values[bootstrap])
                completed_model = imputer.transform(scaled_values)
            else:
                completed_model = imputer.fit_transform(scaled_values)

        warning_messages = [str(item.message) for item in caught_warnings]
        for item in caught_warnings:
            warnings.warn(
                item.message,
                category=item.category,
                stacklevel=2,
            )
        if diagnostics is not None:
            diagnostics.append(
                _imputation_convergence_diagnostic(
                    draw + 1,
                    imputer,
                    warning_messages,
                )
            )

        if variable_columns:
            completed_model = completed_model * scales + centers
            completed_model[model_observed] = model_values[model_observed]
            completed_model = validate_imputed_values(
                completed_model,
                model_values,
                variable_columns,
                {
                    column: numeric_constraints[column]
                    for column in variable_columns
                    if column in numeric_constraints
                },
            )

        completed_frame = df.copy(deep=True)
        for column, value in constant_columns.items():
            if df[column].isna().any():
                completed_frame.loc[df[column].isna(), column] = value
        for position, column in enumerate(variable_columns):
            completed_frame[column] = completed_model[:, position]
        completed_datasets.append(completed_frame)
    return completed_datasets


def analyze_completed_data(
    complete_data: pd.DataFrame,
    target: str,
    estimand: Estimand,
    predictor: str | None = None,
) -> tuple[float, float, float]:
    """Return estimate, its sampling variance, and complete-data degrees of freedom."""
    values = complete_data[target].to_numpy(dtype=float)
    n = len(values)
    if estimand == "mean":
        if n < 2:
            raise ValueError("at least two complete rows are required")
        return float(np.mean(values)), float(np.var(values, ddof=1) / n), float(n - 1)

    if estimand != "ols_slope":
        raise ValueError("estimand must be 'mean' or 'ols_slope'")
    if predictor is None or predictor not in complete_data.columns:
        raise ValueError("predictor is required for an OLS slope")
    if n < 3:
        raise ValueError("at least three complete rows are required")

    model = sm.OLS(
        values,
        sm.add_constant(complete_data[predictor].to_numpy(dtype=float), has_constant="add"),
    ).fit(cov_type="HC3")
    return (
        float(model.params[1]),
        float(model.cov_params()[1, 1]),
        float(n - 2),
    )


def apply_mnar_delta(
    complete_data: pd.DataFrame,
    original_data: pd.DataFrame,
    target: str,
    delta: float,
    observed_sd: float,
) -> pd.DataFrame:
    """Shift only imputed target cells by ``delta`` observed standard deviations."""
    adjusted = complete_data.copy()
    missing = original_data[target].isna()
    adjusted.loc[missing, target] += delta * observed_sd
    adjusted.loc[~missing, target] = original_data.loc[~missing, target]
    return adjusted


def median_fill_numeric(df: pd.DataFrame, columns: list[str]) -> pd.DataFrame:
    """Median-fill selected numeric columns for the explicitly naive comparator."""
    result = df.loc[:, columns].copy()
    for column in columns:
        if result[column].isna().any():
            median = result[column].median()
            if pd.isna(median):
                raise ValueError(f"column {column!r} has no observed values")
            result[column] = result[column].fillna(median)
    return result
