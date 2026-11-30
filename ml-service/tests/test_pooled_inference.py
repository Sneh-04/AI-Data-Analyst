import json
import numpy as np
import pandas as pd
import pytest
import warnings
from types import SimpleNamespace
from fastapi.testclient import TestClient
from sklearn.exceptions import ConvergenceWarning

from app.main import app
from app.routers import inference as inference_router
from app.services.imputation_uncertainty import pool_rubins_rules
from app.services.multiple_imputation import (
    _imputation_convergence_diagnostic,
    apply_mnar_delta,
    impute_m_datasets,
    summarize_convergence_diagnostics,
)
from app.services import multiple_imputation as multiple_imputation_service

test_internal_api_key = "test-shared-key-0123456789abcdef"
client = TestClient(app, headers={"X-Internal-Key": test_internal_api_key})


@pytest.fixture(autouse=True)
def configure_internal_api_key(monkeypatch):
    monkeypatch.setenv("INTERNAL_API_KEY", test_internal_api_key)


def _incomplete_frame():
    rng = np.random.RandomState(12)
    predictor = rng.normal(size=120)
    target = 1.5 + 2.25 * predictor + rng.normal(scale=0.8, size=120)
    frame = pd.DataFrame({"target": target, "predictor": predictor, "constant": 4.0})
    frame.loc[[1, 8, 15, 22, 39, 51, 74, 91, 108], "target"] = np.nan
    frame.loc[[4, 17, 33, 60, 83], "predictor"] = np.nan
    return frame


def test_rubin_pooling_matches_hard_coded_reference_values():
    pooled = pool_rubins_rules(
        estimates=[2.0, 4.0, 6.0],
        within_variances=[1.0, 1.0, 1.0],
        complete_data_df=20,
    )
    assert pooled.estimate == pytest.approx(4.0)
    assert pooled.within_imputation_variance == pytest.approx(1.0)
    assert pooled.between_imputation_variance == pytest.approx(4.0)
    assert pooled.total_variance == pytest.approx(19 / 3)
    assert pooled.degrees_of_freedom == pytest.approx(1.425728050351527)
    assert pooled.confidence_interval == pytest.approx(
        (-12.297192921016105, 20.297192921016105)
    )


def test_same_seed_produces_identical_imputations():
    frame = _incomplete_frame()
    first = impute_m_datasets(frame, "target", 4, 21, "proper")
    second = impute_m_datasets(frame, "target", 4, 21, "proper")
    for left, right in zip(first, second):
        pd.testing.assert_frame_equal(left, right)


def test_imputations_are_separate_seeded_posterior_draws(monkeypatch):
    frame = _incomplete_frame()
    factory = multiple_imputation_service.make_nfcp_imputer
    configurations = []
    first_diagnostics = []
    second_diagnostics = []

    def recording_factory(random_state, **options):
        configurations.append((random_state, options.get("sample_posterior")))
        return factory(random_state, **options)

    monkeypatch.setattr(
        multiple_imputation_service, "make_nfcp_imputer", recording_factory
    )
    completed = impute_m_datasets(
        frame, "target", 4, 37, "improper", diagnostics=first_diagnostics
    )
    impute_m_datasets(
        frame, "target", 4, 37, "improper", diagnostics=second_diagnostics
    )

    assert len(completed) == 4
    assert len({id(dataset) for dataset in completed}) == 4
    assert len({seed for seed, _ in configurations}) == 4
    assert all(sample_posterior is True for _, sample_posterior in configurations)
    target_draws = np.stack(
        [dataset.loc[frame["target"].isna(), "target"].to_numpy() for dataset in completed]
    )
    assert np.any(np.ptp(target_draws, axis=0) > 0)
    assert len(first_diagnostics) == 4
    assert first_diagnostics == second_diagnostics
    assert all(item["iterations_performed"] == 20 for item in first_diagnostics)
    assert all(item["configured_max_iterations"] == 20 for item in first_diagnostics)
    assert all(item["iteration_limit_reached"] is True for item in first_diagnostics)
    assert all(item["status"] == "iteration_limit_reached" for item in first_diagnostics)
    assert all(item["statistical_chain_convergence"] == "not_established" for item in first_diagnostics)
    summary = summarize_convergence_diagnostics(first_diagnostics, 4)
    assert summary["status"] == "iteration_limit_reached"
    assert summary["status_counts"]["iteration_limit_reached"] == 4
    json.dumps(summary, allow_nan=False)


def test_convergence_warning_is_captured_and_reemitted(monkeypatch):
    frame = _incomplete_frame()
    factory = multiple_imputation_service.make_nfcp_imputer
    warning_text = "synthetic convergence warning for test"

    class WarningImputer:
        def __init__(self, imputer):
            self.imputer = imputer

        @property
        def max_iter(self):
            return self.imputer.max_iter

        @property
        def n_iter_(self):
            return self.imputer.n_iter_

        def fit_transform(self, values):
            warnings.warn(warning_text, ConvergenceWarning)
            return self.imputer.fit_transform(values)

    monkeypatch.setattr(
        multiple_imputation_service,
        "make_nfcp_imputer",
        lambda *args, **kwargs: WarningImputer(factory(*args, **kwargs)),
    )
    diagnostics = []
    with pytest.warns(ConvergenceWarning, match=warning_text):
        impute_m_datasets(
            frame,
            "target",
            2,
            37,
            "improper",
            diagnostics=diagnostics,
        )

    assert len(diagnostics) == 2
    assert all(
        item["status"] == "convergence_could_not_be_established"
        for item in diagnostics
    )
    assert all(item["convergence_warning_count"] == 1 for item in diagnostics)
    assert all(item["convergence_warning_messages"] == [warning_text] for item in diagnostics)


def test_missing_iteration_metadata_is_reported_as_unavailable():
    diagnostic = _imputation_convergence_diagnostic(
        1,
        object(),
        [],
    )
    assert diagnostic["iterations_performed"] is None
    assert diagnostic["iteration_limit_reached"] is None
    assert diagnostic["status"] == "diagnostic_unavailable"
    summary = summarize_convergence_diagnostics([], requested_imputations=20)
    assert summary["status"] == "diagnostic_unavailable"
    assert summary["diagnosed_imputations"] == 0


def test_iteration_completed_before_limit_is_not_called_statistical_convergence():
    diagnostic = _imputation_convergence_diagnostic(
        1,
        SimpleNamespace(max_iter=20, n_iter_=7),
        [],
    )
    assert diagnostic["status"] == "iteration_completed_before_limit"
    assert diagnostic["iteration_limit_reached"] is False
    assert diagnostic["statistical_chain_convergence"] == "not_established"


def test_convergence_warning_overrides_iteration_limit_status_in_summary():
    summary = summarize_convergence_diagnostics(
        [
            {
                "status": "iteration_limit_reached",
            },
            {
                "status": "convergence_could_not_be_established",
            },
        ],
        requested_imputations=2,
    )
    assert summary["status"] == "convergence_could_not_be_established"
    assert summary["status_counts"]["iteration_limit_reached"] == 1
    assert summary["status_counts"]["convergence_could_not_be_established"] == 1


@pytest.mark.parametrize("method", ["proper", "improper"])
def test_observed_cells_are_never_changed(method):
    frame = _incomplete_frame()
    completed = impute_m_datasets(frame, "target", 3, 5, method)
    observed = frame.select_dtypes(include=[np.number]).drop(columns="constant")
    for dataset in completed:
        for column in observed:
            mask = observed[column].notna()
            np.testing.assert_array_equal(
                dataset.loc[mask, column].to_numpy(),
                observed.loc[mask, column].to_numpy(),
            )
        assert dataset["constant"].eq(4.0).all()


def test_delta_shifts_only_imputed_target_cells():
    frame = _incomplete_frame()
    completed = impute_m_datasets(frame, "target", 2, 7, "proper")[0]
    observed_sd = frame["target"].std(ddof=1)
    shifted = apply_mnar_delta(completed, frame, "target", 0.75, observed_sd)
    missing = frame["target"].isna()
    np.testing.assert_allclose(
        shifted.loc[missing, "target"] - completed.loc[missing, "target"],
        0.75 * observed_sd,
    )
    np.testing.assert_array_equal(
        shifted.loc[~missing, "target"], frame.loc[~missing, "target"]
    )
    pd.testing.assert_frame_equal(
        shifted.loc[:, ["predictor"]], completed.loc[:, ["predictor"]]
    )


def test_proper_and_improper_imputations_differ():
    frame = _incomplete_frame()
    proper = impute_m_datasets(frame, "target", 4, 15, "proper")
    improper = impute_m_datasets(frame, "target", 4, 15, "improper")
    assert any(
        not np.allclose(left["target"], right["target"])
        for left, right in zip(proper, improper)
    )


def test_proper_imputation_fills_sparse_missing_values_in_original_rows():
    frame = pd.DataFrame(
        {
            "target": np.arange(30, dtype=float),
            "predictor": np.arange(30, dtype=float) ** 2,
        }
    )
    frame.loc[0, "target"] = np.nan
    frame.loc[1, "predictor"] = np.nan
    completed = impute_m_datasets(frame, "target", 5, 2, "proper")
    assert all(not dataset.isna().any().any() for dataset in completed)
    for dataset in completed:
        assert dataset.loc[2, "target"] == frame.loc[2, "target"]
        assert dataset.loc[2, "predictor"] == frame.loc[2, "predictor"]


def _request(records, **overrides):
    payload = {
        "records": records,
        "target_column": "target",
        "estimand": "mean",
        "m": 3,
        "seed": 42,
    }
    payload.update(overrides)
    return payload


def _json_records(frame):
    return frame.astype(object).where(pd.notna(frame), None).to_dict(orient="records")


def test_endpoint_returns_pooled_inference_and_required_fields():
    frame = _incomplete_frame()
    response = client.post(
        "/api/ml/inference/pooled",
        json=_request(_json_records(frame)),
    )
    assert response.status_code == 200
    body = response.json()
    assert body["n_rows_used"] == len(frame)
    assert body["subsampled"] is False
    assert body["results"][0]["delta"] == 0.0
    assert {
        "estimate",
        "ci_lower",
        "ci_upper",
        "standard_error",
        "degrees_of_freedom",
        "within_variance",
        "between_variance",
        "total_variance",
        "lambda",
    } <= body["results"][0].keys()
    assert "Missingness mechanism (MCAR/MAR/MNAR) cannot be determined from the data alone" in body[
        "warnings"
    ]
    assert body["method_note"]
    assert "stability_diagnostics" not in body
    assert all(
        np.isfinite(body["results"][0][field])
        for field in (
            "estimate",
            "ci_lower",
            "ci_upper",
            "standard_error",
            "degrees_of_freedom",
            "within_variance",
            "between_variance",
            "total_variance",
            "lambda",
        )
    )
    diagnostics = body["convergence_diagnostics"]
    assert diagnostics["status"] == "iteration_limit_reached"
    assert diagnostics["requested_imputations"] == 3
    assert diagnostics["diagnosed_imputations"] == 3
    assert diagnostics["configured_max_iterations"] == 20
    assert diagnostics["status_counts"]["iteration_limit_reached"] == 3
    assert len(diagnostics["per_imputation"]) == 3
    assert diagnostics["statistical_chain_convergence"] == "not_established"
    assert any("not evidence that the imputation chains converged" in warning for warning in body["warnings"])
    json.dumps(body, allow_nan=False)
    real_diagnostics = body["observed_vs_imputed_descriptive_diagnostics"]
    assert real_diagnostics["diagnostic_scope"] == "real_data_descriptive_only"
    assert "not independent observations" in real_diagnostics["draw_aggregation"]
    assert "does not prove imputation accuracy" in real_diagnostics["interpretation"]
    features = {item["feature"]: item for item in real_diagnostics["delta_scenarios"][0]["features"]}
    assert features["target"]["status"] == "available"
    assert features["target"]["n_completed_datasets_contributing"] == 3
    assert features["target"]["n_imputed_values_across_datasets"] == (
        features["target"]["n_originally_missing_cells"] * 3
    )
    assert features["predictor"]["status"] == "available"
    assert features["constant"]["status"] == "no_missing_values"
    assert features["constant"]["wasserstein_distance"] is None


def test_inference_default_imputation_count_matches_shared_configuration():
    from app.services.imputation_config import NFCP_DEFAULT_IMPUTATIONS
    from app.routers.inference import PooledInferenceRequest

    request = PooledInferenceRequest(
        records=[{"target": 1.0}],
        target_column="target",
        estimand="mean",
    )
    assert request.m == NFCP_DEFAULT_IMPUTATIONS == 20


def test_endpoint_treats_blank_csv_cells_as_missing_values():
    records = [
        {"target": "" if index % 4 == 0 else float(index)}
        for index in range(40)
    ]
    response = client.post(
        "/api/ml/inference/pooled",
        json=_request(records, m=2),
    )
    assert response.status_code == 200
    assert response.json()["missing_fraction"] == pytest.approx(0.25)


def test_endpoint_rejects_non_numeric_target():
    records = [{"target": "bad"} for _ in range(25)]
    response = client.post("/api/ml/inference/pooled", json=_request(records))
    assert response.status_code == 422


def test_endpoint_rejects_inconsistent_record_schema():
    response = client.post(
        "/api/ml/inference/pooled",
        json=_request([{"target": 1.0}, {"target": 2.0, "other": 3.0}]),
    )
    assert response.status_code == 422
    assert "inconsistent columns" in response.json()["detail"]


def test_endpoint_rejects_empty_records_with_actionable_error():
    response = client.post(
        "/api/ml/inference/pooled",
        json=_request([]),
    )
    assert response.status_code == 422
    assert response.json()["detail"] == "records must not be empty"


def test_endpoint_excludes_id_columns_and_preserves_input_schema():
    from app.services.multiple_imputation import impute_m_datasets

    frame = _incomplete_frame()
    frame.insert(0, "record_id", np.arange(len(frame), dtype=np.int64) + 10_000_000)
    completed = impute_m_datasets(frame, "target", 2, 14, "improper")
    for dataset in completed:
        assert dataset.columns.tolist() == frame.columns.tolist()
        np.testing.assert_array_equal(dataset["record_id"], frame["record_id"])
    without_id = impute_m_datasets(frame.drop(columns="record_id"), "target", 2, 14, "improper")
    for with_id, without in zip(completed, without_id):
        np.testing.assert_array_equal(with_id["target"], without["target"])


def test_explicit_identifier_metadata_handles_ambiguous_integer_columns():
    from app.services.multiple_imputation import impute_m_datasets

    frame = _incomplete_frame()
    frame.insert(0, "patient_number", np.arange(len(frame), dtype=np.int64) + 50_000)
    tagged = impute_m_datasets(
        frame,
        "target",
        2,
        25,
        "improper",
        identifier_columns=["patient_number"],
    )
    baseline = impute_m_datasets(
        frame.drop(columns="patient_number"), "target", 2, 25, "improper"
    )
    for with_id, without in zip(tagged, baseline):
        np.testing.assert_array_equal(with_id["target"], without["target"])
        np.testing.assert_array_equal(with_id["patient_number"], frame["patient_number"])


def test_inference_rejects_all_missing_columns_and_missing_categories():
    for records in (
        [{"target": float(index), "empty": None} for index in range(25)],
        [{"target": float(index), "category": None if index == 0 else "a"} for index in range(25)],
    ):
        response = client.post(
            "/api/ml/inference/pooled",
            json=_request(records),
        )
        assert response.status_code == 422


def test_inference_enforces_explicit_numeric_domain_constraints():
    records = [
        {"target": float(index), "count": float(index)}
        for index in range(25)
    ]
    for index in (2, 8, 15):
        records[index]["count"] = None
    response = client.post(
        "/api/ml/inference/pooled",
        json=_request(
            records,
            estimand="ols_slope",
            predictor_column="count",
            m=3,
            domain_constraints={"count": {"min_value": 0, "max_value": 24, "integer": True}},
        ),
    )
    assert response.status_code == 200
    assert response.json()["results"][0]["estimate"] == pytest.approx(1.0)


def test_inference_rejects_observed_values_outside_explicit_domain():
    records = [{"target": float(index)} for index in range(25)]
    response = client.post(
        "/api/ml/inference/pooled",
        json=_request(
            records,
            domain_constraints={"target": {"min_value": 10, "max_value": 30}},
        ),
    )
    assert response.status_code == 422
    assert "violate its domain constraints" in response.json()["detail"]


def test_endpoint_rejects_fewer_than_twenty_observed_targets():
    records = [{"target": float(index) if index < 19 else None} for index in range(25)]
    response = client.post("/api/ml/inference/pooled", json=_request(records))
    assert response.status_code == 422


def test_endpoint_rejects_bad_m():
    response = client.post(
        "/api/ml/inference/pooled",
        json=_request([{"target": index} for index in range(25)], m=1),
    )
    assert response.status_code == 422


def test_endpoint_rejects_more_than_eleven_deltas():
    response = client.post(
        "/api/ml/inference/pooled",
        json=_request(
            [{"target": index} for index in range(25)],
            deltas=[0.0] * 12,
        ),
    )
    assert response.status_code == 422


def test_endpoint_rejects_missing_slope_predictor():
    response = client.post(
        "/api/ml/inference/pooled",
        json=_request(
            [{"target": index} for index in range(25)],
            estimand="ols_slope",
        ),
    )
    assert response.status_code == 422


def test_endpoint_returns_complete_data_interval_when_target_has_no_missing_values():
    records = [{"target": float(index)} for index in range(25)]
    response = client.post("/api/ml/inference/pooled", json=_request(records))
    assert response.status_code == 200
    body = response.json()
    assert "All analysis variables are complete" in body["method_note"]
    assert body["results"][0]["between_variance"] == 0.0
    assert body["results"][0]["lambda"] == 0.0
    assert body["results"][0]["ci_lower"] < body["results"][0]["estimate"]
    assert body["results"][0]["estimate"] < body["results"][0]["ci_upper"]
    assert body["convergence_diagnostics"]["status"] == "diagnostic_unavailable"
    assert body["convergence_diagnostics"]["diagnosed_imputations"] == 0
    assert "No iterative imputation was required" in body["convergence_diagnostics"]["reason"]
    feature = body["observed_vs_imputed_descriptive_diagnostics"]["delta_scenarios"][0][
        "features"
    ][0]
    assert feature["status"] == "no_missing_values"
    assert feature["n_imputed_values_across_datasets"] == 0
    assert feature["wasserstein_distance"] is None
    json.dumps(body, allow_nan=False)


def test_endpoint_includes_opt_in_stability_diagnostics(monkeypatch):
    frame = pd.DataFrame({"target": np.arange(30, dtype=float)})
    frame.loc[[2, 8, 17], "target"] = np.nan
    generated_m_values = []

    def deterministic_imputations(
        source,
        target,
        m,
        seed,
        method,
        domain_constraints=None,
        identifier_columns=None,
        diagnostics=None,
    ):
        generated_m_values.append(m)
        completed = []
        for draw in range(m):
            dataset = source.copy(deep=True)
            dataset.loc[source[target].isna(), target] = 15.0 + draw * 0.1
            completed.append(dataset)
        return completed

    monkeypatch.setattr(
        inference_router, "impute_m_datasets", deterministic_imputations
    )
    response = client.post(
        "/api/ml/inference/pooled",
        json=_request(
            _json_records(frame),
            m=3,
            include_stability_diagnostics=True,
        ),
    )

    assert response.status_code == 200
    body = response.json()
    assert generated_m_values == [3, 50]
    stability = body["stability_diagnostics"]
    assert stability["diagnostic_scope"] == "pooled_estimate_stability_across_m"
    scenario = stability["delta_scenarios"][0]
    assert scenario["status"] == "available"
    assert [item["m"] for item in scenario["results"]] == [10, 20, 30, 50]
    stability_result = scenario["results"][0]
    assert stability_result["fraction_of_missing_information"] == pytest.approx(
        stability_result["lambda_fraction"]
    )
    assert stability_result["finite_df_adjusted_fmi"] is not None
    assert stability_result["finite_df_adjusted_fmi"] != pytest.approx(
        stability_result["lambda_fraction"]
    )
    assert scenario["assessment"] == "diagnostics_only_no_automatic_stability_claim"
    json.dumps(body, allow_nan=False)


def test_endpoint_marks_complete_analysis_stability_not_applicable():
    response = client.post(
        "/api/ml/inference/pooled",
        json=_request(
            [{"target": float(index)} for index in range(25)],
            include_stability_diagnostics=True,
        ),
    )
    assert response.status_code == 200
    body = response.json()
    diagnostic = body["stability_diagnostics"]["delta_scenarios"][0]
    assert diagnostic["status"] == "not_applicable"
    assert "no multiple-imputation pooled estimate" in diagnostic["reason"]
    json.dumps(body, allow_nan=False)


def test_endpoint_reports_diagnostics_for_incomplete_non_analysis_numeric_features():
    records = [
        {
            "target": float(index),
            "feature": None if index in {5, 15} else float(index * 2),
        }
        for index in range(30)
    ]

    response = client.post(
        "/api/ml/inference/pooled",
        json=_request(records, m=3),
    )

    assert response.status_code == 200
    body = response.json()
    assert body["results"][0]["between_variance"] == 0.0
    assert "without multiple-imputation pooling" in body["method_note"]
    diagnostics = body["observed_vs_imputed_descriptive_diagnostics"]
    feature = next(item for item in diagnostics["delta_scenarios"][0]["features"] if item["feature"] == "feature")
    assert feature["status"] == "available"
    assert feature["n_originally_missing_cells"] == 2
    assert feature["n_imputed_values_across_datasets"] == 6
    assert feature["n_completed_datasets_contributing"] == 3
    assert body["convergence_diagnostics"]["diagnosed_imputations"] == 3
    json.dumps(body, allow_nan=False)


@pytest.mark.parametrize(
    ("missing_target", "missing_predictor", "expects_pooling"),
    [(False, False, False), (True, False, True), (False, True, True), (True, True, True)],
)
def test_slope_endpoint_selects_pooling_from_all_analysis_variables(
    missing_target, missing_predictor, expects_pooling, monkeypatch
):
    rng = np.random.RandomState(81)
    predictor = rng.normal(size=120)
    target = 1.25 + 2.0 * predictor + rng.normal(scale=0.4, size=120)
    frame = pd.DataFrame({"target": target, "predictor": predictor})
    if missing_target:
        frame.loc[[1, 8, 15, 22, 39], "target"] = np.nan
    if missing_predictor:
        frame.loc[[4, 17, 33, 60, 83], "predictor"] = np.nan

    calls = []
    pool = inference_router.pool_rubins_rules

    def recording_pool(*args, **kwargs):
        calls.append(True)
        return pool(*args, **kwargs)

    monkeypatch.setattr(inference_router, "pool_rubins_rules", recording_pool)
    response = client.post(
        "/api/ml/inference/pooled",
        json=_request(
            _json_records(frame),
            estimand="ols_slope",
            predictor_column="predictor",
            m=3,
        ),
    )

    assert response.status_code == 200
    assert bool(calls) is expects_pooling
    if expects_pooling:
        assert response.json()["results"][0]["between_variance"] >= 0
        assert "Proper imputation" in response.json()["method_note"]
    else:
        assert "All analysis variables are complete" in response.json()["method_note"]


def test_slope_endpoint_rejects_constant_predictor():
    records = [
        {"target": float(index), "predictor": 2.0}
        for index in range(25)
    ]

    response = client.post(
        "/api/ml/inference/pooled",
        json=_request(
            records,
            estimand="ols_slope",
            predictor_column="predictor",
        ),
    )

    assert response.status_code == 422
    assert "at least two distinct" in response.json()["detail"]


def test_endpoint_adds_high_missingness_and_improper_warnings():
    records = [
        {"target": float(index) if index < 30 else None}
        for index in range(50)
    ]
    response = client.post(
        "/api/ml/inference/pooled",
        json=_request(records, method="improper", m=2),
    )
    assert response.status_code == 200
    warnings = response.json()["warnings"]
    assert any("coverage may be degraded" in warning for warning in warnings)
    assert any("underestimates between-imputation variance" in warning for warning in warnings)


def test_endpoint_seeded_subsample_limits_rows_to_twenty_thousand():
    records = [{"target": index % 17} for index in range(20_001)]
    response = client.post(
        "/api/ml/inference/pooled",
        json=_request(records, seed=3),
    )
    assert response.status_code == 200
    assert response.json()["n_rows_used"] == 20_000
    assert response.json()["subsampled"] is True


def test_slope_endpoint_works_with_proper_imputation():
    frame = _incomplete_frame()
    response = client.post(
        "/api/ml/inference/pooled",
        json=_request(
            _json_records(frame),
            estimand="ols_slope",
            predictor_column="predictor",
            method="proper",
        ),
    )
    assert response.status_code == 200
    assert response.json()["results"][0]["estimate"] == pytest.approx(2.25, abs=0.3)
