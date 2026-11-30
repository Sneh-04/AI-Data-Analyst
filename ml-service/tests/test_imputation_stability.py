import json

import numpy as np
import pandas as pd
import pytest

from app.services.imputation_stability import (
    DEFAULT_STABILITY_M_VALUES,
    calculate_m_stability_diagnostics,
    unavailable_m_stability_diagnostics,
)
from app.services.imputation_uncertainty import pool_rubins_rules
from app.services.multiple_imputation import impute_m_datasets


def _completed_datasets(count=50, offset=0.0):
    observed = np.linspace(-2.0, 3.0, 30)
    return [
        pd.DataFrame({"target": observed + offset + index * 0.01})
        for index in range(count)
    ]


def test_stability_pools_each_requested_prefix_with_rubins_rules():
    datasets = _completed_datasets()

    diagnostics = calculate_m_stability_diagnostics(
        datasets, "target", "mean"
    )

    assert diagnostics["status"] == "available"
    assert [item["m"] for item in diagnostics["results"]] == [10, 20, 30, 50]
    for result in diagnostics["results"]:
        analyses = [
            np.mean(dataset["target"].to_numpy())
            for dataset in datasets[: result["m"]]
        ]
        within_variances = [
            np.var(dataset["target"].to_numpy(), ddof=1) / len(dataset)
            for dataset in datasets[: result["m"]]
        ]
        expected = pool_rubins_rules(
            analyses, within_variances, complete_data_df=29
        )
        assert result["pooled_estimate"] == pytest.approx(expected.estimate)
        assert result["within_imputation_variance"] == pytest.approx(
            expected.within_imputation_variance
        )
        assert result["between_imputation_variance"] == pytest.approx(
            expected.between_imputation_variance
        )
        assert result["total_variance"] == pytest.approx(expected.total_variance)
        assert result["standard_error"] == pytest.approx(expected.standard_error)
        assert result["degrees_of_freedom"] == pytest.approx(
            expected.degrees_of_freedom
        )
        assert result["fraction_of_missing_information"] == pytest.approx(
            expected.missing_information_fraction
        )
        assert result["lambda_fraction"] == pytest.approx(expected.lambda_fraction)
        assert result["finite_df_adjusted_fmi"] == pytest.approx(
            expected.finite_df_adjusted_fmi
        )
        assert result["monte_carlo_error_of_estimate"] == pytest.approx(
            np.sqrt(expected.between_imputation_variance / result["m"])
        )
        assert result["monte_carlo_error_to_pooled_standard_error"] == pytest.approx(
            result["monte_carlo_error_of_estimate"] / expected.standard_error
        )
        assert result["confidence_interval"] == pytest.approx(
            expected.confidence_interval
        )

    assert len(diagnostics["successive_changes"]) == 3
    for previous, current, change in zip(
        diagnostics["results"],
        diagnostics["results"][1:],
        diagnostics["successive_changes"],
    ):
        assert change["absolute_pooled_estimate_change"] == pytest.approx(
            abs(current["pooled_estimate"] - previous["pooled_estimate"])
        )
        assert change["standard_error_change"] == pytest.approx(
            current["standard_error"] - previous["standard_error"]
        )
        assert change["confidence_interval_width_change"] == pytest.approx(
            current["confidence_interval_width"] - previous["confidence_interval_width"]
        )
    assert diagnostics["assessment"] == "diagnostics_only_no_automatic_stability_claim"
    first_result = diagnostics["results"][0]
    assert first_result["fraction_of_missing_information"] == pytest.approx(
        first_result["lambda_fraction"]
    )
    assert first_result["finite_df_adjusted_fmi"] != pytest.approx(
        first_result["lambda_fraction"]
    )
    assert diagnostics["uncertainty_fraction_definitions"][
        "fraction_of_missing_information"
    ] == "Backward-compatible alias for lambda_fraction."
    assert "not the pooled statistical standard error" in diagnostics[
        "monte_carlo_error_definition"
    ]
    json.dumps(diagnostics, allow_nan=False)


def test_same_seed_generates_nested_prefixes_for_proper_imputation():
    rng = np.random.RandomState(91)
    predictor = rng.normal(size=80)
    frame = pd.DataFrame({
        "target": 2.0 + 1.4 * predictor + rng.normal(size=80),
        "predictor": predictor,
    })
    frame.loc[[1, 8, 15, 22, 39], "target"] = np.nan
    frame.loc[[4, 17, 33], "predictor"] = np.nan

    ten_draws = impute_m_datasets(frame, "target", 10, 2025, "proper")
    twenty_draws = impute_m_datasets(frame, "target", 20, 2025, "proper")

    for smaller, larger in zip(ten_draws, twenty_draws[:10]):
        pd.testing.assert_frame_equal(smaller, larger)


def test_stability_validates_m_limit_and_reports_insufficient_draws():
    assert DEFAULT_STABILITY_M_VALUES == (10, 20, 30, 50)
    insufficient = calculate_m_stability_diagnostics(
        _completed_datasets(count=20), "target", "mean"
    )
    assert insufficient["status"] == "insufficient_data"
    assert insufficient["results"] == []

    for m_values in ((10, 20, 30, 51), (10, 10), (20, 10), (1, 10)):
        with pytest.raises(ValueError):
            calculate_m_stability_diagnostics(
                _completed_datasets(), "target", "mean", m_values=m_values
            )

    unavailable = unavailable_m_stability_diagnostics("not applicable")
    assert unavailable["status"] == "not_applicable"
    assert unavailable["reason"] == "not applicable"
    json.dumps(unavailable, allow_nan=False)
    failed = unavailable_m_stability_diagnostics(
        "estimation failed", status="unavailable"
    )
    assert failed["status"] == "unavailable"


def test_near_zero_estimates_do_not_produce_unbounded_relative_changes():
    near_zero = pd.DataFrame({"target": np.linspace(-1.0, 1.0, 30) + 1e-18})
    datasets = [near_zero.copy(deep=True) for _ in range(50)]
    diagnostics = calculate_m_stability_diagnostics(
        datasets, "target", "mean"
    )
    assert all(
        change["relative_pooled_estimate_change"] is None
        for change in diagnostics["successive_changes"]
    )


def test_zero_variance_marks_unsupported_ratios_and_intervals_unavailable():
    datasets = [pd.DataFrame({"target": np.zeros(30)}) for _ in range(50)]
    diagnostics = calculate_m_stability_diagnostics(
        datasets, "target", "mean"
    )
    assert all(item["standard_error"] == 0.0 for item in diagnostics["results"])
    assert all(item["confidence_interval"] is None for item in diagnostics["results"])
    assert all(
        item["monte_carlo_error_to_pooled_standard_error"] is None
        for item in diagnostics["results"]
    )
    assert all(
        change["relative_pooled_estimate_change"] is None
        for change in diagnostics["successive_changes"]
    )
    json.dumps(diagnostics, allow_nan=False)
