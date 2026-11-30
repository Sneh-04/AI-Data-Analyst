"""Opt-in stability diagnostics across nested multiple-imputation prefixes."""

from __future__ import annotations

import math
from collections.abc import Sequence
from typing import Any, Literal

import numpy as np
import pandas as pd

from app.services.imputation_uncertainty import pool_rubins_rules
from app.services.multiple_imputation import analyze_completed_data

DEFAULT_STABILITY_M_VALUES = (10, 20, 30, 50)
MAX_STABILITY_IMPUTATIONS = 50
_RELATIVE_CHANGE_EPSILON = np.finfo(float).eps


def _finite_or_none(value: float | None) -> float | None:
    if value is None:
        return None
    converted = float(value)
    return converted if math.isfinite(converted) else None


def calculate_m_stability_diagnostics(
    completed_datasets: Sequence[pd.DataFrame],
    target: str,
    estimand: Literal["mean", "ols_slope"],
    predictor: str | None = None,
    m_values: Sequence[int] = DEFAULT_STABILITY_M_VALUES,
) -> dict[str, Any]:
    """Pool nested completed-dataset prefixes without declaring automatic stability.

    The Monte Carlo error estimate is ``sqrt(B / m)``, where ``B`` is the
    between-imputation variance of the analyzed estimate. It describes
    simulation error in the finite-imputation pooled point estimate and is
    distinct from Rubin's pooled statistical standard error.
    """
    raw_m_values = tuple(m_values)
    if not raw_m_values or any(
        isinstance(m, bool) or not isinstance(m, (int, np.integer))
        or m < 2 or m > MAX_STABILITY_IMPUTATIONS
        for m in raw_m_values
    ):
        raise ValueError("m_values must contain integers between 2 and 50")
    requested_m = tuple(int(m) for m in raw_m_values)
    if tuple(sorted(set(requested_m))) != requested_m:
        raise ValueError("m_values must be unique and strictly increasing")

    if len(completed_datasets) < max(requested_m):
        return {
            "status": "insufficient_data",
            "requested_m_values": list(requested_m),
            "available_completed_datasets": len(completed_datasets),
            "results": [],
            "successive_changes": [],
            "assessment": "diagnostics_only_no_automatic_stability_claim",
            "reason": "Not enough completed datasets were generated for every requested m.",
        }

    results: list[dict[str, Any]] = []
    for m in requested_m:
        analyses = [
            analyze_completed_data(dataset, target, estimand, predictor)
            for dataset in completed_datasets[:m]
        ]
        pooled = pool_rubins_rules(
            [analysis[0] for analysis in analyses],
            [analysis[1] for analysis in analyses],
            complete_data_df=analyses[0][2],
        )
        confidence_interval = pooled.confidence_interval
        interval_width = (
            confidence_interval[1] - confidence_interval[0]
            if confidence_interval is not None
            else None
        )
        monte_carlo_error = _finite_or_none(
            math.sqrt(pooled.between_imputation_variance / m)
        )
        mc_error_to_standard_error = (
            _finite_or_none(monte_carlo_error / pooled.standard_error)
            if monte_carlo_error is not None and pooled.standard_error > 0
            else None
        )
        results.append({
            "m": m,
            "pooled_estimate": _finite_or_none(pooled.estimate),
            "within_imputation_variance": _finite_or_none(
                pooled.within_imputation_variance
            ),
            "between_imputation_variance": _finite_or_none(
                pooled.between_imputation_variance
            ),
            "total_variance": _finite_or_none(pooled.total_variance),
            "standard_error": _finite_or_none(pooled.standard_error),
            "confidence_interval": (
                None
                if confidence_interval is None
                else [
                    _finite_or_none(confidence_interval[0]),
                    _finite_or_none(confidence_interval[1]),
                ]
            ),
            "confidence_interval_width": _finite_or_none(interval_width),
            "degrees_of_freedom": _finite_or_none(pooled.degrees_of_freedom),
            # Keep the existing field as a compatibility alias; it has always
            # represented Rubin's lambda, not finite-df-adjusted FMI.
            "fraction_of_missing_information": _finite_or_none(
                pooled.missing_information_fraction
            ),
            "lambda_fraction": _finite_or_none(pooled.lambda_fraction),
            "finite_df_adjusted_fmi": _finite_or_none(
                pooled.finite_df_adjusted_fmi
            ),
            "monte_carlo_error_of_estimate": monte_carlo_error,
            "monte_carlo_error_to_pooled_standard_error": mc_error_to_standard_error,
        })

    changes = []
    for previous, current in zip(results, results[1:]):
        previous_estimate = previous["pooled_estimate"]
        current_estimate = current["pooled_estimate"]
        absolute_estimate_change = (
            abs(current_estimate - previous_estimate)
            if previous_estimate is not None and current_estimate is not None
            else None
        )
        relative_change = None
        if absolute_estimate_change is not None:
            relative_denominator_floor = _RELATIVE_CHANGE_EPSILON * max(
                1.0, abs(previous_estimate), abs(current_estimate)
            )
            if abs(previous_estimate) > relative_denominator_floor:
                relative_change = absolute_estimate_change / abs(previous_estimate)

        previous_width = previous["confidence_interval_width"]
        current_width = current["confidence_interval_width"]
        previous_se = previous["standard_error"]
        current_se = current["standard_error"]
        changes.append({
            "from_m": previous["m"],
            "to_m": current["m"],
            "absolute_pooled_estimate_change": _finite_or_none(
                absolute_estimate_change
            ),
            "relative_pooled_estimate_change": _finite_or_none(relative_change),
            "standard_error_change": _finite_or_none(
                current_se - previous_se
                if current_se is not None and previous_se is not None
                else None
            ),
            "confidence_interval_width_change": _finite_or_none(
                current_width - previous_width
                if current_width is not None and previous_width is not None
                else None
            ),
        })

    return {
        "status": "available",
        "requested_m_values": list(requested_m),
        "available_completed_datasets": len(completed_datasets),
        "results": results,
        "successive_changes": changes,
        "monte_carlo_error_definition": (
            "sqrt(between_imputation_variance / m); an estimated Monte Carlo "
            "error of the pooled point estimate, not the pooled statistical "
            "standard error."
        ),
        "uncertainty_fraction_definitions": {
            "fraction_of_missing_information": (
                "Backward-compatible alias for lambda_fraction."
            ),
            "lambda_fraction": (
                "(1 + 1/m) * between_imputation_variance / total_variance."
            ),
            "finite_df_adjusted_fmi": (
                "Barnard-Rubin finite-df-adjusted FMI gamma; may be unavailable "
                "for degenerate variance components."
            ),
        },
        "relative_change_rule": (
            "Reported only when the absolute prior estimate exceeds machine "
            "epsilon times max(1, absolute prior estimate, absolute current estimate)."
        ),
        "assessment": "diagnostics_only_no_automatic_stability_claim",
        "interpretation": (
            "No universal threshold is applied. These nested-prefix diagnostics "
            "do not establish statistical chain convergence or guarantee stability."
        ),
    }


def unavailable_m_stability_diagnostics(
    reason: str,
    m_values: Sequence[int] = DEFAULT_STABILITY_M_VALUES,
    status: Literal["unavailable", "not_applicable"] = "not_applicable",
) -> dict[str, Any]:
    """Return an explicit unavailable/not-applicable status without fake metrics."""
    return {
        "status": status,
        "requested_m_values": [int(m) for m in m_values],
        "available_completed_datasets": 0,
        "results": [],
        "successive_changes": [],
        "assessment": "diagnostics_only_no_automatic_stability_claim",
        "reason": reason,
    }
