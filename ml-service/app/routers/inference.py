"""Rubin-pooled inferential endpoints."""

from __future__ import annotations

import math
from typing import Any, Literal

import numpy as np
import pandas as pd
from fastapi import APIRouter, HTTPException
from pydantic import BaseModel, Field, field_validator
from scipy.stats import t

from app.services.imputation_uncertainty import pool_rubins_rules
from app.services.imputation_config import NFCP_DEFAULT_IMPUTATIONS, NFCP_MAX_ITER
from app.services.imputation_diagnostics import observed_vs_imputed_diagnostics
from app.services.imputation_stability import (
    DEFAULT_STABILITY_M_VALUES,
    MAX_STABILITY_IMPUTATIONS,
    calculate_m_stability_diagnostics,
    unavailable_m_stability_diagnostics,
)
from app.services.imputation_validation import (
    normalize_domain_constraints,
    resolve_identifier_columns,
    validate_dataframe_schema,
    validate_record_schema,
)
from app.services.multiple_imputation import (
    ImputationMethod,
    analyze_completed_data,
    apply_mnar_delta,
    impute_m_datasets,
    median_fill_numeric,
    summarize_convergence_diagnostics,
)
from app.models.schemas import NumericDomainConstraint

router = APIRouter()
MAX_ROWS = 20_000


class PooledInferenceRequest(BaseModel):
    records: list[dict[str, Any]]
    target_column: str
    estimand: Literal["mean", "ols_slope"]
    predictor_column: str | None = None
    method: ImputationMethod = "proper"
    m: int = Field(default=NFCP_DEFAULT_IMPUTATIONS, ge=2, le=50, strict=True)
    seed: int = 42
    domain_constraints: dict[str, NumericDomainConstraint] | None = None
    identifier_columns: list[str] | None = None
    include_stability_diagnostics: bool = False
    deltas: list[float] = Field(
        default_factory=lambda: [0.0], min_length=1, max_length=11
    )

    @field_validator("deltas")
    @classmethod
    def deltas_must_be_finite(cls, values: list[float]) -> list[float]:
        if not all(math.isfinite(value) for value in values):
            raise ValueError("deltas must contain only finite numbers")
        return values


def _number_column(frame: pd.DataFrame, column: str) -> pd.Series:
    if column not in frame.columns:
        raise HTTPException(status_code=422, detail=f"Column {column!r} is missing")
    values = frame[column].replace(r"^\s*$", np.nan, regex=True)
    converted = pd.to_numeric(values, errors="coerce")
    invalid = values.notna() & converted.isna()
    if invalid.any() or np.isinf(converted.dropna().to_numpy(dtype=float)).any():
        raise HTTPException(status_code=422, detail=f"Column {column!r} must be numeric")
    return converted.astype(float)


def _complete_interval(
    data: pd.DataFrame,
    target: str,
    estimand: Literal["mean", "ols_slope"],
    predictor: str | None,
) -> dict[str, float]:
    estimate, variance, degrees_of_freedom = analyze_completed_data(
        data, target, estimand, predictor
    )
    standard_error = math.sqrt(variance)
    critical_value = float(t.ppf(0.975, degrees_of_freedom))
    margin = critical_value * standard_error
    return {
        "estimate": estimate,
        "ci_lower": estimate - margin,
        "ci_upper": estimate + margin,
        "standard_error": standard_error,
        "degrees_of_freedom": degrees_of_freedom,
        "within_variance": variance,
        "between_variance": 0.0,
        "total_variance": variance,
        "lambda": 0.0,
    }


@router.post("/pooled")
def pooled_inference(payload: PooledInferenceRequest):
    if payload.estimand == "ols_slope" and not payload.predictor_column:
        raise HTTPException(
            status_code=422,
            detail="predictor_column is required for the ols_slope estimand",
        )
    if not payload.records:
        raise HTTPException(status_code=422, detail="records must not be empty")
    try:
        validate_record_schema(payload.records)
    except ValueError as exception:
        raise HTTPException(status_code=422, detail=str(exception)) from exception

    frame = pd.DataFrame(payload.records)
    if payload.target_column not in frame.columns:
        raise HTTPException(
            status_code=422, detail=f"Column {payload.target_column!r} is missing"
        )
    frame[payload.target_column] = _number_column(frame, payload.target_column)
    if payload.estimand == "ols_slope":
        assert payload.predictor_column is not None
        frame[payload.predictor_column] = _number_column(frame, payload.predictor_column)
    try:
        validate_dataframe_schema(frame)
    except (TypeError, ValueError) as exception:
        raise HTTPException(status_code=422, detail=str(exception)) from exception
    try:
        normalized_constraints = normalize_domain_constraints(
            frame,
            None
            if payload.domain_constraints is None
            else {
                column: constraint.model_dump()
                for column, constraint in payload.domain_constraints.items()
            },
        )
    except ValueError as exception:
        raise HTTPException(status_code=422, detail=str(exception)) from exception
    try:
        id_columns = resolve_identifier_columns(
            list(frame.columns), payload.identifier_columns
        )
    except ValueError as exception:
        raise HTTPException(status_code=422, detail=str(exception)) from exception
    all_missing_columns = frame.columns[frame.isna().all()].tolist()
    if all_missing_columns:
        raise HTTPException(
            status_code=422,
            detail=(
                "all-missing columns cannot be imputed reliably: "
                + ", ".join(all_missing_columns)
            ),
        )
    unsupported_missing = [
        column
        for column in frame.columns
        if column not in id_columns
        and frame[column].isna().any()
        and not pd.api.types.is_numeric_dtype(frame[column].dtype)
    ]
    if unsupported_missing:
        raise HTTPException(
            status_code=422,
            detail=(
                "missing values in non-numeric columns are unsupported by numeric inference: "
                + ", ".join(unsupported_missing)
            ),
        )
    for column in id_columns:
        if frame[column].isna().any():
            raise HTTPException(
                status_code=422,
                detail=f"Identifier column {column!r} contains missing values; repair identifiers before inference",
            )

    subsampled = len(frame) > MAX_ROWS
    if subsampled:
        frame = frame.sample(
            n=MAX_ROWS, random_state=payload.seed % (2**32)
        ).reset_index(drop=True)
    else:
        frame = frame.reset_index(drop=True)

    target = payload.target_column
    observed = frame[target].dropna()
    if len(observed) < 20:
        raise HTTPException(
            status_code=422, detail="At least 20 observed target values are required"
        )
    if payload.estimand == "ols_slope":
        predictor = payload.predictor_column
        assert predictor is not None
        if frame[predictor].nunique(dropna=True) < 2:
            raise HTTPException(
                status_code=422,
                detail="predictor_column must have at least two distinct observed values",
            )
    else:
        predictor = None
    if target in id_columns or (predictor is not None and predictor in id_columns):
        raise HTTPException(
            status_code=422,
            detail="identifier columns cannot be used as inferential variables",
        )

    missing_fraction = float(frame[target].isna().mean())
    analysis_columns = list(dict.fromkeys([target] + ([predictor] if predictor else [])))
    analysis_missing = frame[analysis_columns].isna().to_numpy().any()
    diagnostic_columns = [
        column
        for column in frame.select_dtypes(include=[np.number]).columns
        if column not in id_columns
    ]
    numeric_features_missing = frame[diagnostic_columns].isna().to_numpy().any()
    complete_data: list[pd.DataFrame] = []
    diagnostic_datasets: list[pd.DataFrame] = []
    imputation_diagnostics: list[dict[str, object]] = []
    method_note: str
    if analysis_missing:
        try:
            complete_data = impute_m_datasets(
                frame,
                target=target,
                m=payload.m,
                seed=payload.seed,
                method=payload.method,
                domain_constraints=normalized_constraints,
                identifier_columns=payload.identifier_columns,
                diagnostics=imputation_diagnostics,
            )
            diagnostic_datasets = complete_data
            if predictor and any(predictor not in item.columns for item in complete_data):
                raise ValueError("predictor was removed as a constant column")
        except ValueError as exception:
            raise HTTPException(status_code=422, detail=str(exception)) from exception
        method_note = (
            "Proper imputation bootstrap-resamples rows for each draw, fits the "
            "posterior-sampling iterative imputer, and imputes the original rows."
            if payload.method == "proper"
            else "Improper imputation repeats posterior-sampling iterative imputation "
            "without bootstrap-resampling rows."
        )
    else:
        try:
            complete_data = [median_fill_numeric(frame, analysis_columns)]
        except ValueError as exception:
            raise HTTPException(status_code=422, detail=str(exception)) from exception
        if numeric_features_missing:
            try:
                diagnostic_datasets = impute_m_datasets(
                    frame,
                    target=target,
                    m=payload.m,
                    seed=payload.seed,
                    method=payload.method,
                    domain_constraints=normalized_constraints,
                    identifier_columns=payload.identifier_columns,
                    diagnostics=imputation_diagnostics,
                )
            except ValueError as exception:
                raise HTTPException(status_code=422, detail=str(exception)) from exception
        method_note = (
            "All analysis variables are complete; returned complete-data intervals "
            "without multiple-imputation pooling."
        )
        if numeric_features_missing:
            method_note += (
                " Incomplete non-analysis numeric features were imputed only for "
                "descriptive diagnostics; they were not used for pooled inference."
            )
    convergence_diagnostics = summarize_convergence_diagnostics(
        imputation_diagnostics,
        requested_imputations=payload.m,
        configured_max_iterations=NFCP_MAX_ITER,
    )
    if not analysis_missing:
        convergence_diagnostics["reason"] = (
            "No iterative imputation was required because the analysis variables "
            "were complete."
        )
    method_note += " Delta values are in observed target standard-deviation units."

    naive_data = median_fill_numeric(frame, analysis_columns)
    naive_interval = {
        **_complete_interval(naive_data, target, payload.estimand, predictor),
        "label": (
            "Naive single-imputation interval (median fill; does not account for "
            "imputation uncertainty)"
        ),
    }

    warnings = ["Missingness mechanism (MCAR/MAR/MNAR) cannot be determined from the data alone"]
    if imputation_diagnostics:
        warnings.append(
            "IterativeImputer iteration metadata does not establish statistical "
            "convergence of the multiple-imputation chains."
        )
        if convergence_diagnostics["status"] == "iteration_limit_reached":
            warnings.append(
                "All imputation draws reached the configured iteration limit; "
                "this is not evidence that the imputation chains converged."
            )
        elif convergence_diagnostics["status"] == "convergence_could_not_be_established":
            warnings.append(
                "One or more imputation draws emitted a convergence warning."
            )
    if normalized_constraints:
        warnings.append(
            "Explicit numeric domain constraints were enforced during imputation."
        )
    unsupported_columns = [
        column
        for column in frame.columns
        if column not in id_columns
        and column not in frame.select_dtypes(include=[np.number]).columns
    ]
    if id_columns:
        warnings.append(
            "Identifier columns were preserved but excluded from imputation predictors: "
            + ", ".join(sorted(id_columns))
        )
    if unsupported_columns:
        warnings.append(
            "Non-numeric columns were preserved but excluded from numeric imputation: "
            + ", ".join(unsupported_columns)
        )
    if missing_fraction >= 0.30:
        warnings.append(
            "Interval coverage may be degraded at high missing rates in our simulations"
        )
    if payload.method == "improper":
        warnings.append(
            "Improper imputation underestimates between-imputation variance in our simulations"
        )

    observed_sd = float(observed.std(ddof=1))
    results = []
    descriptive_diagnostic_scenarios = []
    for delta in payload.deltas:
        adjusted_datasets = [
            apply_mnar_delta(item, frame, target, delta, observed_sd)
            for item in complete_data
        ]
        if not analysis_missing:
            result = _complete_interval(
                adjusted_datasets[0], target, payload.estimand, predictor
            )
        else:
            analyses = [
                analyze_completed_data(item, target, payload.estimand, predictor)
                for item in adjusted_datasets
            ]
            pooled = pool_rubins_rules(
                [analysis[0] for analysis in analyses],
                [analysis[1] for analysis in analyses],
                complete_data_df=analyses[0][2],
            )
            interval = pooled.confidence_interval
            result = {
                "estimate": pooled.estimate,
                "ci_lower": interval[0] if interval else None,
                "ci_upper": interval[1] if interval else None,
                "standard_error": pooled.standard_error,
                "degrees_of_freedom": pooled.degrees_of_freedom,
                "within_variance": pooled.within_imputation_variance,
                "between_variance": pooled.between_imputation_variance,
                "total_variance": pooled.total_variance,
                "lambda": pooled.missing_information_fraction,
            }
        results.append({"delta": delta, **result})
        diagnostic_adjusted_datasets = (
            adjusted_datasets
            if diagnostic_datasets is complete_data
            else [
                apply_mnar_delta(item, frame, target, delta, observed_sd)
                for item in diagnostic_datasets
            ]
        )
        descriptive_diagnostic_scenarios.append({
            "delta": delta,
            **observed_vs_imputed_diagnostics(
                frame,
                diagnostic_adjusted_datasets,
                columns=diagnostic_columns,
            ),
        })

    response = {
        "results": results,
        "naive_single_imputation": naive_interval,
        "missing_fraction": missing_fraction,
        "n_rows_used": len(frame),
        "subsampled": subsampled,
        "warnings": warnings,
        "method_note": method_note,
        "convergence_diagnostics": convergence_diagnostics,
        "observed_vs_imputed_descriptive_diagnostics": {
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
            "delta_scenarios": descriptive_diagnostic_scenarios,
        },
    }
    if payload.include_stability_diagnostics:
        if not analysis_missing:
            response["stability_diagnostics"] = {
                "diagnostic_scope": "pooled_estimate_stability_across_m",
                "delta_scenarios": [
                    {
                        "delta": delta,
                        **unavailable_m_stability_diagnostics(
                            "Analysis variables are complete; no multiple-imputation pooled estimate is available to compare across m.",
                            DEFAULT_STABILITY_M_VALUES,
                        ),
                    }
                    for delta in payload.deltas
                ],
            }
        else:
            try:
                stability_datasets = impute_m_datasets(
                    frame,
                    target=target,
                    m=MAX_STABILITY_IMPUTATIONS,
                    seed=payload.seed,
                    method=payload.method,
                    domain_constraints=normalized_constraints,
                    identifier_columns=payload.identifier_columns,
                )
                stability_scenarios = []
                for delta in payload.deltas:
                    adjusted_stability_datasets = [
                        apply_mnar_delta(item, frame, target, delta, observed_sd)
                        for item in stability_datasets
                    ]
                    stability_scenarios.append({
                        "delta": delta,
                        **calculate_m_stability_diagnostics(
                            adjusted_stability_datasets,
                            target,
                            payload.estimand,
                            predictor,
                            DEFAULT_STABILITY_M_VALUES,
                        ),
                    })
                response["stability_diagnostics"] = {
                    "diagnostic_scope": "pooled_estimate_stability_across_m",
                    "draw_strategy": (
                        "One reproducible sequence of 50 posterior imputations is "
                        "pooled using nested prefixes at each requested m."
                    ),
                    "delta_scenarios": stability_scenarios,
                }
            except ValueError as exception:
                response["stability_diagnostics"] = {
                    "diagnostic_scope": "pooled_estimate_stability_across_m",
                    "delta_scenarios": [
                        {
                            "delta": delta,
                            **unavailable_m_stability_diagnostics(
                                f"Stability evaluation was unavailable: {exception}",
                                DEFAULT_STABILITY_M_VALUES,
                                status="unavailable",
                            ),
                        }
                        for delta in payload.deltas
                    ],
                }
    return response
