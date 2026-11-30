import numpy as np
import pandas as pd
import pytest

from app.services.imputation_diagnostics import observed_vs_imputed_diagnostics


def test_observed_vs_imputed_diagnostics_use_only_original_missing_positions():
    original = pd.DataFrame({"value": [1.0, 3.0, np.nan, np.nan]})
    original_before = original.copy(deep=True)
    completed = [
        pd.DataFrame({"value": [1.0, 3.0, 2.0, 4.0]}),
        pd.DataFrame({"value": [1.0, 3.0, 4.0, 6.0]}),
    ]

    diagnostic = observed_vs_imputed_diagnostics(original, completed)
    feature = diagnostic["features"][0]

    pd.testing.assert_frame_equal(original, original_before)
    assert diagnostic["diagnostic_scope"] == "real_data_descriptive_only"
    assert "not independent observations" in diagnostic["draw_aggregation"]
    assert feature["status"] == "available"
    assert feature["n_observed_reference_values"] == 2
    assert feature["n_originally_missing_cells"] == 2
    assert feature["n_imputed_values_across_datasets"] == 4
    assert feature["n_completed_datasets_contributing"] == 2
    assert feature["observed_summary"]["mean"] == pytest.approx(2.0)
    assert feature["observed_summary"]["sample_standard_deviation"] == pytest.approx(
        np.sqrt(2.0)
    )
    assert feature["observed_summary"]["median"] == pytest.approx(2.0)
    assert feature["observed_summary"]["q25"] == pytest.approx(1.5)
    assert feature["observed_summary"]["q50"] == pytest.approx(2.0)
    assert feature["observed_summary"]["q75"] == pytest.approx(2.5)
    assert feature["imputed_summary"]["mean"] == pytest.approx(4.0)
    assert feature["imputed_summary"]["sample_standard_deviation"] == pytest.approx(
        np.sqrt(8 / 3)
    )
    assert feature["imputed_summary"]["median"] == pytest.approx(4.0)
    assert feature["imputed_summary"]["q25"] == pytest.approx(3.5)
    assert feature["imputed_summary"]["q50"] == pytest.approx(4.0)
    assert feature["imputed_summary"]["q75"] == pytest.approx(4.5)
    assert feature["wasserstein_distance"] == pytest.approx(2.0)
    assert diagnostic == observed_vs_imputed_diagnostics(original, completed)


def test_constant_feature_has_zero_descriptive_spread_and_distance():
    original = pd.DataFrame({"constant": [5.0, 5.0, np.nan]})
    completed = [
        pd.DataFrame({"constant": [5.0, 5.0, 5.0]}),
        pd.DataFrame({"constant": [5.0, 5.0, 5.0]}),
    ]

    feature = observed_vs_imputed_diagnostics(original, completed)["features"][0]

    assert feature["status"] == "available"
    assert feature["observed_summary"]["sample_standard_deviation"] == 0.0
    assert feature["imputed_summary"]["sample_standard_deviation"] == 0.0
    assert feature["wasserstein_distance"] == 0.0


def test_small_samples_have_explicit_insufficient_data_and_null_sample_sd():
    original = pd.DataFrame({"value": [1.0, np.nan]})
    completed = [
        pd.DataFrame({"value": [1.0, 2.0]}),
        pd.DataFrame({"value": [1.0, 4.0]}),
    ]

    feature = observed_vs_imputed_diagnostics(original, completed)["features"][0]

    assert feature["status"] == "insufficient_data"
    assert feature["observed_summary"]["sample_standard_deviation"] is None
    assert feature["wasserstein_distance"] == pytest.approx(2.0)


def test_all_observed_feature_reports_no_missing_values_without_zero_distance():
    original = pd.DataFrame({"value": [1.0, 3.0]})

    feature = observed_vs_imputed_diagnostics(original, [])["features"][0]

    assert feature["status"] == "no_missing_values"
    assert feature["n_originally_missing_cells"] == 0
    assert feature["n_completed_datasets_contributing"] == 0
    assert feature["imputed_summary"]["mean"] is None
    assert feature["wasserstein_distance"] is None


def test_all_missing_feature_reports_no_observed_reference():
    original = pd.DataFrame({"value": [np.nan, np.nan]})
    completed = [
        pd.DataFrame({"value": [1.0, 2.0]}),
        pd.DataFrame({"value": [3.0, 4.0]}),
    ]

    feature = observed_vs_imputed_diagnostics(original, completed)["features"][0]

    assert feature["status"] == "no_observed_reference"
    assert feature["n_observed_reference_values"] == 0
    assert feature["n_imputed_values_across_datasets"] == 4
    assert feature["n_completed_datasets_contributing"] == 2
    assert feature["observed_summary"]["mean"] is None
    assert feature["wasserstein_distance"] is None


def test_missing_feature_without_completed_datasets_has_unavailable_metrics():
    original = pd.DataFrame({"value": [1.0, np.nan, 3.0]})

    feature = observed_vs_imputed_diagnostics(original, [])["features"][0]

    assert feature["status"] == "insufficient_data"
    assert feature["n_imputed_values_across_datasets"] == 0
    assert feature["n_completed_datasets_contributing"] == 0
    assert feature["imputed_summary"]["mean"] is None
    assert feature["wasserstein_distance"] is None


@pytest.mark.parametrize(
    "values",
    [
        [1.0, np.inf],
        [1.0, -np.inf],
    ],
)
def test_non_finite_observed_values_are_rejected(values):
    with pytest.raises(ValueError, match="infinite values"):
        observed_vs_imputed_diagnostics(pd.DataFrame({"value": values}), [])


def test_non_finite_imputed_values_are_rejected():
    original = pd.DataFrame({"value": [1.0, np.nan]})
    completed = [pd.DataFrame({"value": [1.0, np.inf]})]

    with pytest.raises(ValueError, match="non-finite imputed values"):
        observed_vs_imputed_diagnostics(original, completed)


def test_changed_observed_values_are_rejected():
    original = pd.DataFrame({"value": [1.0, np.nan]})
    completed = [pd.DataFrame({"value": [1.25, 2.0]})]

    with pytest.raises(ValueError, match="changed observed values"):
        observed_vs_imputed_diagnostics(original, completed)
