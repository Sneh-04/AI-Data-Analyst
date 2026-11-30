from __future__ import annotations

import json
from unittest.mock import patch

import numpy as np
import pandas as pd
import pytest

import downstream_evaluation as downstream
from datasets.registry import DatasetSpec
from downstream_evaluation import (
    _aggregate_draw_metrics,
    _classification_metrics,
    _draw_diagnostics,
    _encode_split,
    _evaluate_method_draws,
    _evaluate_prediction_model,
    _scale_masked_split,
    run_downstream_experiments,
)


def _fixture_data():
    rng = np.random.RandomState(12)
    signal = rng.normal(size=120)
    frame = pd.DataFrame({
        "signal": signal,
        "correlated": signal + rng.normal(scale=0.25, size=len(signal)),
        "noise": rng.normal(size=len(signal)),
    })
    frame.loc[::19, "signal"] = np.nan
    target = pd.Series(np.where(signal > 0, "positive", "negative"), name="label")
    spec = DatasetSpec(
        "fixture",
        "OpenML:fixture",
        990001,
        1,
        "label",
        "classification",
        len(frame),
        frame.shape[1],
        0,
        float(frame.isna().to_numpy().mean()),
        "Synthetic offline test fixture.",
    )
    return spec, frame, target


def test_downstream_pilot_writes_results_and_pairs_all_methods_on_shared_masks(tmp_path):
    spec, features, target = _fixture_data()
    with (
        patch.object(downstream, "DATASETS", {"fixture": spec}),
        patch.object(
            downstream,
            "fetch_dataset",
            return_value=(features, target, {"source": "test_fixture"}),
        ),
        patch.object(
            downstream,
            "_draw_diagnostics",
            wraps=downstream._draw_diagnostics,
        ) as diagnostics_mock,
    ):
        output_dir = run_downstream_experiments(
            datasets=("fixture",),
            task_filter="classification",
            mechanisms=("MCAR",),
            rates=(0.10,),
            seeds=(1,),
            pilot=True,
            output_root=tmp_path,
        )
    assert diagnostics_mock.call_count == len(downstream.CLASSIFICATION_METHODS)

    summary = json.loads((output_dir / "summary.json").read_text())
    assert summary["n_classification_rows"] == 16
    assert summary["n_regression_rows"] == 0
    assert summary["n_classification_failed"] == 0
    assert (output_dir / "classification_summary.csv").exists()
    assert (output_dir / "classification_paired_accuracy_vs_complete.csv").exists()
    assert (output_dir / "classification_comparison.png").exists()
    assert (output_dir / "interpretation.md").exists()
    assert json.loads((output_dir / "run_status.json").read_text())["status"] == "completed"

    results = pd.read_csv(output_dir / "classification_results.csv")
    assert set(results["method"]) == set(downstream.CLASSIFICATION_METHODS)
    assert set(results["model"]) == set(downstream.CLASSIFICATION_MODELS)
    assert results["status"].eq("completed").all()
    assert results["n_predictors"].eq(features.shape[1]).all()
    assert results["train_mask_sha256"].nunique() == 1
    assert results["test_mask_sha256"].nunique() == 1
    for column in ("train_mask_seed", "test_mask_seed", "imputation_seed", "downstream_seed"):
        assert results[column].nunique() == 1
    assert results["train_mask_seed"].iloc[0] != results["imputation_seed"].iloc[0]
    assert results["test_mask_seed"].iloc[0] != results["downstream_seed"].iloc[0]
    assert results["train_target_distribution"].notna().all()
    assert results["test_target_distribution"].notna().all()
    assert results["imputation_runtime_seconds"].ge(0).all()
    assert results["prediction_runtime_seconds"].ge(0).all()
    assert results["process_peak_rss_bytes"].gt(0).all()
    nfcp_rows = results[results["method"] == "nfcp_mi"]
    assert nfcp_rows["n_draws"].eq(5).all()
    run_config = json.loads((output_dir / "config.json").read_text())
    provenance = run_config["source_provenance"]
    assert provenance["git_commit"]
    assert provenance["source_file_sha256"]["experiments/downstream_evaluation.py"]
    assert len(provenance["worktree_status_sha256"]) == 64
    assert run_config["train_test_split"]["test_size"] == 0.25
    assert (
        run_config["downstream_model_parameters"]["classification_random_forest"][
            "n_estimators"
        ]
        == downstream.DOWNSTREAM_RF_TREES
    )
    assert results["draw_metrics_json"].notna().all()
    assert results["draw_diagnostics_json"].notna().all()
    for _, row in nfcp_rows.iterrows():
        assert len(json.loads(row["draw_metrics_json"])) == 5
        diagnostics = json.loads(row["draw_diagnostics_json"])
        assert len(diagnostics) == 5
        assert all(item["observed_cells_changed"] == 0 for item in diagnostics)

    classification_before = (output_dir / "classification_results.csv").read_bytes()
    regression_before = (output_dir / "regression_results.csv").read_bytes()
    with (
        patch.object(downstream, "DATASETS", {"fixture": spec}),
        patch.object(downstream, "_task_rows", side_effect=KeyboardInterrupt),
        pytest.raises(KeyboardInterrupt),
    ):
        run_downstream_experiments(
            datasets=("fixture",),
            task_filter="classification",
            mechanisms=("MCAR",),
            rates=(0.10,),
            seeds=(1,),
            pilot=True,
            output_root=tmp_path,
            resume_dir=output_dir,
        )
    assert (output_dir / "classification_results.csv").read_bytes() == classification_before
    assert (output_dir / "regression_results.csv").read_bytes() == regression_before

    with patch.object(downstream, "DATASETS", {"fixture": spec}):
        resumed = run_downstream_experiments(
            datasets=("fixture",),
            task_filter="classification",
            mechanisms=("MCAR",),
            rates=(0.10,),
            seeds=(1,),
            pilot=True,
            output_root=tmp_path,
            resume_dir=output_dir,
        )
    assert resumed == output_dir
    assert len(pd.read_csv(output_dir / "classification_results.csv")) == 16


def test_result_checkpoints_replace_atomically_and_deduplicate_rows(tmp_path):
    results_path = tmp_path / "classification_results.csv"
    original = "preserved checkpoint\n"
    results_path.write_text(original)
    rows = [
        {
            "dataset": "fixture",
            "mechanism": "MCAR",
            "missing_rate": 0.1,
            "seed": 1,
            "method": "mean",
            "model": "logistic_regression",
            "status": "failed",
        }
    ]

    with patch.object(pd.DataFrame, "to_csv", side_effect=OSError("simulated write failure")):
        with pytest.raises(OSError, match="simulated write failure"):
            downstream._write_rows(results_path, rows)

    assert results_path.read_text() == original
    assert list(tmp_path.glob(".classification_results.csv.*.tmp")) == []

    rows.append({**rows[0], "status": "completed"})
    downstream._write_rows(results_path, rows)
    saved = pd.read_csv(results_path)
    assert len(saved) == 1
    assert saved.loc[0, "status"] == "completed"


def test_downstream_regression_pipeline_runs_and_saves_regression_metrics(tmp_path):
    spec, features, _ = _fixture_data()
    spec = DatasetSpec(
        "regression_fixture",
        "OpenML:regression_fixture",
        990002,
        1,
        "target",
        "regression",
        len(features),
        features.shape[1],
        0,
        float(features.isna().to_numpy().mean()),
        "Synthetic offline test fixture.",
    )
    target = (features["correlated"].fillna(0.0) * 2.0 + 1.0).rename("target")
    with (
        patch.object(downstream, "DATASETS", {"regression_fixture": spec}),
        patch.object(
            downstream,
            "fetch_dataset",
            return_value=(features, target, {"source": "test_fixture"}),
        ),
    ):
        output_dir = run_downstream_experiments(
            datasets=("regression_fixture",),
            task_filter="regression",
            mechanisms=("MCAR",),
            rates=(0.10,),
            seeds=(3,),
            pilot=True,
            n_imputations=2,
            output_root=tmp_path,
        )

    results = pd.read_csv(output_dir / "regression_results.csv")
    assert len(results) == 16
    assert results["status"].eq("completed").all()
    assert set(downstream.CLASSIFICATION_METHODS) == set(results["method"])
    assert {"mae", "rmse", "r2"}.issubset(results.columns)
    assert results["n_draws"].eq(2).where(
        results["method"].isin({"mice_proper", "nfcp_mi"}), True
    ).all()
    summary = json.loads((output_dir / "summary.json").read_text())
    assert summary["n_regression_rows"] == 16
    assert (output_dir / "regression_summary.csv").exists()
    assert (output_dir / "regression_paired_rmse_vs_complete.csv").exists()
    assert (output_dir / "regression_comparison.png").exists()
    interpretation = (output_dir / "interpretation.md").read_text()
    assert "Paired rmse Δ vs complete-data" in interpretation
    assert "best observed Δ" in interpretation
    assert "datasets=regression_fixture" in interpretation


def test_train_only_native_missing_fill_does_not_use_test_distribution():
    train = pd.DataFrame({"x": [1.0, 3.0, np.nan], "y": [2.0, 4.0, 6.0]})
    test = pd.DataFrame({"x": [1000.0, np.nan], "y": [1000.0, 2000.0]})
    train_scaled, test_scaled, train_observed, test_observed = _encode_split(train, test)

    assert train_observed.tolist() == [[True, True], [True, True], [False, True]]
    assert test_observed.tolist() == [[True, True], [False, True]]
    # x's training median is 2.0; the missing test value is not filled from test data.
    assert test_scaled[1, 0] == pytest.approx((2.0 - 2.0) / 1.0)
    assert np.isfinite(train_scaled).all()
    assert np.isfinite(test_scaled).all()


def test_synthetic_hidden_training_values_do_not_fit_imputation_scaler():
    train = np.array([[1.0, 10.0], [3.0, 20.0], [5.0, 30.0], [7.0, 40.0]])
    test = np.array([[2.0, 15.0], [6.0, 35.0]])
    train_mask = np.array([[False, True], [False, False], [True, False], [False, False]])
    test_mask = np.array([[False, True], [False, False]])
    first = _scale_masked_split(train, test, train_mask, test_mask)

    changed_hidden = train.copy()
    changed_hidden[train_mask] = 1e12
    second = _scale_masked_split(changed_hidden, test, train_mask, test_mask)

    np.testing.assert_array_equal(first[2], second[2])
    np.testing.assert_array_equal(first[3], second[3])
    assert np.isnan(first[2][train_mask]).all()
    assert np.isnan(first[3][test_mask]).all()


def test_linear_regression_is_stable_for_nearly_collinear_imputed_features():
    rng = np.random.RandomState(9)
    x = rng.normal(size=80)
    train = np.column_stack((x, x + rng.normal(scale=1e-14, size=x.size), rng.normal(size=x.size)))
    test = np.column_stack((x[:20], x[:20] + rng.normal(scale=1e-14, size=20), rng.normal(size=20)))
    target = 2.0 * x + rng.normal(scale=0.1, size=x.size)

    metrics = _evaluate_prediction_model(
        "regression", train, test, target, target[:20], "linear_regression", seed=3
    )

    assert np.isfinite(list(metrics.values())).all()
    assert metrics["mae"] < 1.0
    assert metrics["r2"] > 0.9


def test_method_fit_receives_only_train_and_preserves_observed_values():
    train = np.array([[1.0, 2.0], [np.nan, 3.0], [3.0, 4.0]])
    test = np.array([[np.nan, 5.0], [4.0, np.nan]])
    captured = []
    original = downstream._fit_transform_method

    def capture(method, train_values, test_values, seed, **kwargs):
        captured.append((np.array(train_values, copy=True), np.array(test_values, copy=True)))
        return original(method, train_values, test_values, seed, **kwargs)

    with patch.object(downstream, "_fit_transform_method", side_effect=capture):
        completed = _evaluate_method_draws("mean", train, test, seed=7)

    assert len(captured) == 1
    np.testing.assert_array_equal(captured[0][0], train)
    np.testing.assert_array_equal(captured[0][1], test)
    train_done, test_done = completed[0]
    np.testing.assert_array_equal(train_done[np.isfinite(train)], train[np.isfinite(train)])
    np.testing.assert_array_equal(test_done[np.isfinite(test)], test[np.isfinite(test)])


def test_bounded_thread_knn_matches_existing_imputer_output():
    rng = np.random.RandomState(34)
    train = rng.normal(size=(90, 4))
    test = rng.normal(size=(24, 4))
    train[rng.random(train.shape) < 0.18] = np.nan
    test[rng.random(test.shape) < 0.18] = np.nan

    reference_train, reference_test, _ = downstream._fit_transform_method(
        "knn5",
        train,
        test,
        seed=17,
        nfcp_numeric_columns=np.ones(train.shape[1], dtype=bool),
    )
    optimized_train, optimized_test = _evaluate_method_draws(
        "knn5", train, test, seed=17
    )[0]

    np.testing.assert_array_equal(optimized_train, reference_train)
    np.testing.assert_array_equal(optimized_test, reference_test)


def test_nfcp_completed_dataset_draws_are_reproducible_and_keep_observations():
    rng = np.random.RandomState(7)
    train = rng.normal(size=(40, 3))
    train[::5, 0] = np.nan
    train[1::6, 1] = np.nan
    test = rng.normal(size=(12, 3))
    test[::4, 0] = np.nan
    first = _evaluate_method_draws("nfcp_mi", train, test, seed=13, n_imputations=3)
    second = _evaluate_method_draws("nfcp_mi", train, test, seed=13, n_imputations=3)
    assert len(first) == len(second) == 3
    for (train_a, test_a), (train_b, test_b) in zip(first, second, strict=True):
        np.testing.assert_array_equal(train_a, train_b)
        np.testing.assert_array_equal(test_a, test_b)
        np.testing.assert_array_equal(train_a[np.isfinite(train)], train[np.isfinite(train)])
        np.testing.assert_array_equal(test_a[np.isfinite(test)], test[np.isfinite(test)])
    assert any(
        np.any(train_a[~np.isfinite(train)] != train_b[~np.isfinite(train)])
        or np.any(test_a[~np.isfinite(test)] != test_b[~np.isfinite(test)])
        for (train_a, test_a), (train_b, test_b) in zip(first[:-1], first[1:], strict=True)
    )
    diagnostics = _draw_diagnostics(first, train, test, "nfcp_mi", seed=13)
    assert diagnostics[0]["observed_cells_changed"] == 0
    assert all(
        item["train_missing_cells_filled"] == item["train_missing_cells"]
        and item["test_missing_cells_filled"] == item["test_missing_cells"]
        for item in diagnostics
    )
    assert any(
        item["train_missing_cells_different_from_draw_0"]
        or item["test_missing_cells_different_from_draw_0"]
        for item in diagnostics[1:]
    )


def test_single_iterative_is_deterministic_and_distinct_from_mean_and_mice():
    rng = np.random.RandomState(22)
    first = rng.normal(size=80)
    train = np.column_stack((first, 1.8 * first + rng.normal(scale=0.2, size=80)))
    train[::4, 0] = np.nan
    train[1::4, 1] = np.nan
    test = rng.normal(size=(20, 2))
    test[:, 1] = 1.8 * test[:, 0] + rng.normal(scale=0.2, size=20)
    test[::3, 0] = np.nan
    test[1::3, 1] = np.nan

    iterative_a = _evaluate_method_draws("iterative_single", train, test, seed=7)
    iterative_b = _evaluate_method_draws("iterative_single", train, test, seed=7)
    mean = _evaluate_method_draws("mean", train, test, seed=7)
    mice = _evaluate_method_draws("mice_proper", train, test, seed=7, n_imputations=2)

    np.testing.assert_array_equal(iterative_a[0][0], iterative_b[0][0])
    assert not np.allclose(iterative_a[0][0][~np.isfinite(train)], mean[0][0][~np.isfinite(train)])
    assert not np.allclose(iterative_a[0][0][~np.isfinite(train)], mice[0][0][~np.isfinite(train)])
    np.testing.assert_array_equal(iterative_a[0][0][np.isfinite(train)], train[np.isfinite(train)])
    np.testing.assert_array_equal(iterative_a[0][1][np.isfinite(test)], test[np.isfinite(test)])


def test_classification_metrics_handle_imbalanced_binary_and_multiclass():
    y_true = np.array(["no", "no", "no", "yes"])
    y_pred = np.array(["no", "no", "yes", "yes"])
    probabilities = np.array([[0.9, 0.1], [0.8, 0.2], [0.4, 0.6], [0.2, 0.8]])
    binary = _classification_metrics(y_true, y_pred, probabilities)
    assert binary["accuracy"] == pytest.approx(0.75)
    assert 0 <= binary["roc_auc"] <= 1
    assert 0 <= binary["pr_auc"] <= 1

    multiclass = _classification_metrics(
        np.array([0, 1, 2, 0, 1, 2]),
        np.array([0, 1, 0, 0, 1, 2]),
        np.eye(3)[[0, 1, 0, 0, 1, 2]],
    )
    assert 0 <= multiclass["accuracy"] <= 1
    assert 0 <= multiclass["f1"] <= 1
    assert 0 <= multiclass["roc_auc"] <= 1
    assert 0 <= multiclass["pr_auc"] <= 1

    single_class = _classification_metrics(
        np.array([1, 1, 1]), np.array([1, 1, 1]), np.ones((3, 1))
    )
    assert single_class["accuracy"] == 1.0
    assert np.isnan(single_class["roc_auc"])
    assert np.isnan(single_class["pr_auc"])


def test_regression_metrics_and_draw_aggregation():
    train = np.arange(20, dtype=float).reshape(-1, 1)
    test = np.array([[20.0], [21.0], [22.0]])
    y_train = (2 * train[:, 0] + 1)
    y_test = (2 * test[:, 0] + 1)
    metrics = _evaluate_prediction_model(
        "regression", train, test, y_train, y_test, "linear_regression", seed=1
    )
    assert metrics["mae"] == pytest.approx(0.0)
    assert metrics["rmse"] == pytest.approx(0.0)
    assert metrics["r2"] == pytest.approx(1.0)
    aggregated = _aggregate_draw_metrics([{"rmse": 1.0}, {"rmse": 3.0}])
    assert aggregated["n_draws"] == 2
    assert aggregated["rmse"] == 2.0
    assert aggregated["rmse_std"] == pytest.approx(np.sqrt(2.0))


def test_unknown_datasets_fail_without_creating_results(tmp_path):
    with pytest.raises(ValueError, match="Unknown registered dataset"):
        run_downstream_experiments(
            datasets=("not-registered",),
            output_root=tmp_path,
        )
    assert not list(tmp_path.iterdir())
