from __future__ import annotations

import sys
from pathlib import Path

import numpy as np
import pandas as pd
import pytest

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

import phase6_final_ablation as final_ablation
import phase6_part2b_ablation as ablation


def _result_row(config_id: str, score: float, *, mask: str = "mask") -> dict:
    return {
        "task": "classification",
        "dataset": "breast-w",
        "mechanism": "MCAR",
        "missing_rate": 0.1,
        "seed": 13,
        "config_id": config_id,
        "model": "logistic_regression",
        "status": "completed",
        "train_mask_sha256": f"{mask}-train",
        "test_mask_sha256": f"{mask}-test",
        "dataset_sha256": "dataset-hash",
        "train_mask_seed": 1,
        "test_mask_seed": 2,
        "imputation_seed": 3,
        "downstream_seed": 4,
        "accuracy": score,
        "component": config_id,
    }


def test_approved_reduced_configurations_and_estimator_control_are_exact():
    final_ablation._check_configurations()
    configs = {item.config_id: item for item in final_ablation.VARIANT_CONFIGS}
    assert set(configs) == {
        "posterior_sampling_off",
        "draw_count_1",
        "single_cycle",
        "order_ascending",
        "estimator_extratrees",
        "bayesianridge_deterministic",
        "mean_noniterative_reference",
    }
    estimator = configs["estimator_extratrees"]
    control = configs["bayesianridge_deterministic"]
    assert (estimator.estimator, estimator.sample_posterior, estimator.n_imputations) == (
        "ExtraTreesRegressor", False, 1
    )
    assert (control.estimator, control.sample_posterior, control.n_imputations) == (
        "BayesianRidge", False, 1
    )
    assert estimator.paired_reference == control.config_id
    assert final_ablation.REFERENCE_CONFIG.config_id not in final_ablation.VARIANT_IDS


def test_baseline_validation_rejects_missing_and_duplicate_keys():
    rows = pd.DataFrame([{
        "dataset": "breast-w",
        "task_type": "classification",
        "mechanism": "MCAR",
        "missing_rate": 0.1,
        "seed": 13,
        "method": "nfcp_mi",
        "model": "logistic_regression",
        "status": "completed",
        "train_mask_sha256": "train",
        "test_mask_sha256": "test",
        "dataset_sha256": "data",
        "train_mask_seed": 1,
        "test_mask_seed": 2,
        "imputation_seed": 3,
        "downstream_seed": 4,
    }])
    arguments = {
        "datasets": ("breast-w",),
        "mechanisms": ("MCAR",),
        "rates": (0.1,),
        "seeds": (13,),
        "task_by_dataset": {"breast-w": "classification"},
        "methods": ("nfcp_mi",),
        "models_by_task": {"classification": ("logistic_regression",)},
    }
    final_ablation.validate_baseline_results(rows, **arguments)
    with pytest.raises(ValueError, match="duplicate"):
        final_ablation.validate_baseline_results(
            pd.concat([rows, rows], ignore_index=True), **arguments
        )
    with pytest.raises(ValueError, match="full grid"):
        final_ablation.validate_baseline_results(rows.iloc[0:0], **arguments)


def test_paired_comparisons_use_the_declared_control_and_check_masks():
    rows = [_result_row("nfcp_reference", 0.8)]
    for config in final_ablation.VARIANT_CONFIGS:
        score = 0.5 if config.config_id == "estimator_extratrees" else 0.7
        rows.append(_result_row(config.config_id, score))
    paired = final_ablation.paired_comparisons(pd.DataFrame(rows))
    assert len(paired) == len(final_ablation.COMPARISONS)
    estimator_pair = paired.loc[
        paired["config_id"] == "estimator_extratrees"
    ].iloc[0]
    assert estimator_pair["reference_config_id"] == "bayesianridge_deterministic"
    assert estimator_pair["accuracy_difference"] == pytest.approx(-0.2)
    final_ablation.validate_paired_masks(paired)

    rows[1]["train_mask_sha256"] = "different-train"
    mismatched = final_ablation.paired_comparisons(pd.DataFrame(rows))
    with pytest.raises(ValueError, match="metadata or masks"):
        final_ablation.validate_paired_masks(mismatched)


def test_effect_summary_keeps_datasets_separate_and_bootstrap_is_reproducible():
    rows = []
    for dataset, offset in (("breast-w", 0.0), ("credit-approval", 2.0)):
        for seed, value in zip((13, 14, 15), (0.0, 1.0, 2.0), strict=True):
            rows.append({
                "task": "classification",
                "dataset": dataset,
                "config_id": "posterior_sampling_off",
                "reference_config_id": "nfcp_reference",
                "mechanism": "MCAR",
                "missing_rate": 0.1,
                "model": "logistic_regression",
                "seed": seed,
                "status_variant": "completed",
                "status_reference": "completed",
                "matched_train_mask": True,
                "matched_test_mask": True,
                "accuracy_difference": value + offset,
            })
    paired = pd.DataFrame(rows)
    first = final_ablation.paired_effect_summary(paired, n_bootstrap=1000)
    second = final_ablation.paired_effect_summary(paired, n_bootstrap=1000)
    assert set(first["dataset"]) == {"breast-w", "credit-approval"}
    assert first["n_seed_repetitions"].tolist() == [3, 3]
    assert np.allclose(
        first["paired_bootstrap_ci95_low"],
        second["paired_bootstrap_ci95_low"],
    )
    assert np.allclose(first["cohen_dz"], [1.0, 3.0])


def test_checkpoint_grid_and_checkpoint_loader_reject_unplanned_or_duplicate_arms(tmp_path):
    expected = {("breast-w", "MCAR", 0.1, 13, "draw_count_1")}
    valid = {
        ("breast-w", "MCAR", 0.1, 13, "draw_count_1"): [
            {"config_id": "draw_count_1"}
        ]
    }
    final_ablation.validate_checkpoint_grid(valid, expected)
    valid[("breast-w", "MAR", 0.1, 13, "draw_count_1")] = [
        {"config_id": "draw_count_1"}
    ]
    with pytest.raises(ValueError, match="outside the approved grid"):
        final_ablation.validate_checkpoint_grid(valid, expected)

    checkpoint_path = tmp_path / "checkpoint.jsonl"
    checkpoint_row = {
        "dataset": "breast-w",
        "mechanism": "MCAR",
        "missing_rate": 0.1,
        "seed": 13,
        "config_id": "draw_count_1",
        "model": "logistic_regression",
        "status": "completed",
        "accuracy": 0.8,
    }
    ablation._append_checkpoint(checkpoint_path, "fingerprint", [checkpoint_row])
    loaded = ablation._load_checkpoint(checkpoint_path, "fingerprint")
    final_ablation.validate_checkpoint_grid(loaded, expected)
    ablation._append_checkpoint(checkpoint_path, "fingerprint", [checkpoint_row])
    with pytest.raises(ValueError, match="Duplicate checkpoint arm"):
        ablation._load_checkpoint(checkpoint_path, "fingerprint")


def test_output_integrity_and_report_use_generated_counts():
    raw = pd.DataFrame([
        _result_row("nfcp_reference", 0.8),
        _result_row("posterior_sampling_off", 0.7),
    ])
    raw["task"] = "classification"
    final_ablation.validate_ablation_output(
        raw,
        [("breast-w", "MCAR", 0.1, 13)],
        ("nfcp_reference", "posterior_sampling_off"),
        {"classification": ("logistic_regression",)},
    )
    paired = final_ablation.paired_comparisons(
        raw, (("posterior_sampling_off", "nfcp_reference"),)
    )
    effects = final_ablation.paired_effect_summary(paired)
    report = final_ablation._report(
        raw,
        paired,
        effects,
        2.0,
        Path("/baseline"),
        planned_condition_count=1,
    )
    assert "Ablation conditions: 1/1" in report
    assert "Result rows, including reference: 2; completed: 2; failed: 0" in report
    assert "omits `draw_count_5`, `draw_count_20`, `max_iter_5`, and `max_iter_40`" in report
    assert "does not complete the draw-count dose-response or iteration-budget sensitivity analyses" in report


def test_pilot_reproducibility_compares_masks_status_and_metrics():
    first = {
        "dataset": "breast-w",
        "task": "classification",
        "mechanism": "MCAR",
        "missing_rate": 0.1,
        "seed": 13,
        "config_id": "posterior_sampling_off",
        "model": "logistic_regression",
        "dataset_sha256": "dataset",
        "train_mask_sha256": "train",
        "test_mask_sha256": "test",
        "train_mask_seed": 1,
        "test_mask_seed": 2,
        "imputation_seed": 3,
        "downstream_seed": 4,
        "status": "completed",
        "accuracy": 0.8,
        "precision": 0.8,
        "recall": 0.8,
        "f1": 0.8,
        "roc_auc": 0.8,
        "pr_auc": 0.8,
    }
    repeated = dict(first)
    result = final_ablation._pilot_reproducibility([first], [repeated])
    assert result.loc[0, "reproducible"]
    repeated["accuracy"] = 0.79
    result = final_ablation._pilot_reproducibility([first], [repeated])
    assert not result.loc[0, "metrics_reproducible"]
    assert not result.loc[0, "reproducible"]


def test_pilot_estimate_scales_by_task_without_changing_the_grid():
    timings = [
        {"task": "classification", "elapsed_seconds": 10.0, "is_reproducibility_repeat": False},
        {"task": "classification", "elapsed_seconds": 20.0, "is_reproducibility_repeat": False},
        {"task": "regression", "elapsed_seconds": 30.0, "is_reproducibility_repeat": False},
        {"task": "classification", "elapsed_seconds": 11.0, "is_reproducibility_repeat": True},
    ]
    estimate = final_ablation._pilot_estimate(timings)
    assert estimate["classification"]["planned_condition_count"] == 864
    assert estimate["regression"]["planned_condition_count"] == 72
    assert estimate["total"]["mean_scaled_seconds"] == pytest.approx(
        15.0 * 864 + 30.0 * 72
    )
    assert "not guarantees" in estimate["total"]["caveat"]


def test_pilot_report_uses_the_measured_condition_timings():
    timings = [
        {
            "dataset": dataset, "mechanism": mechanism, "missing_rate": rate,
            "seed": 13, "task": task, "is_reproducibility_repeat": False,
            "elapsed_seconds": 10.0,
        }
        for dataset, mechanism, rate, task in (
            ("breast-w", "MCAR", 0.1, "classification"),
            ("adult", "MAR", 0.3, "classification"),
            ("house_prices", "MNAR", 0.5, "regression"),
        )
    ]
    config = {
        "baseline_directory": "/baseline",
        "baseline_raw_results_sha256": "hash",
        "condition_timings": timings,
    }
    metadata = {
        "condition_timings": timings,
        "runtime_seconds": 40.0,
        "observed_peak_rss_bytes": 1000,
        "minimum_free_disk_bytes": 5000,
        "runtime_estimate": final_ablation._pilot_estimate(timings),
    }
    raw = pd.DataFrame({
        "config_id": ["nfcp_reference", "draw_count_1"],
        "status": ["completed", "completed"],
        "numerical_instability_flag": [False, True],
        "failure_reason": [None, None],
        "dataset": ["house_prices", "house_prices"],
        "mechanism": ["MNAR", "MNAR"],
        "missing_rate": [0.5, 0.5],
        "model": ["linear_regression", "linear_regression"],
        "rmse": [100.0, 200.0],
        "mae": [50.0, 100.0],
        "r2": [0.5, -2.0],
    })
    reproducibility = pd.DataFrame([{"reproducible": True}])
    report = final_ablation._pilot_report(
        config, metadata, raw, pd.DataFrame(), reproducibility
    )
    assert "Unique pilot conditions: 3" in report
    assert "Peak process RSS observed in pilot result rows: 1,000 bytes" in report
    assert "Pilot task-stratified mean-scaled estimate:" in report
    assert "Execution failures: 0; numerical-instability flagged arms: 1" in report
    assert "house_prices/MNAR/50%, draw_count_1/linear_regression" in report
    assert "RMSE=200, MAE=100, R2=-2" in report


def test_pilot_protocol_is_included_in_the_ablation_fingerprint():
    source_hashes = final_ablation._source_hashes()
    protocol_relative_path = str(
        final_ablation.PILOT_PROTOCOL_PATH.relative_to(final_ablation.ROOT.parent)
    )
    assert protocol_relative_path in source_hashes
    assert source_hashes[protocol_relative_path]


def test_full_ablation_is_blocked_without_pilot_artifacts(tmp_path):
    with pytest.raises(FileNotFoundError, match="pilot artifact"):
        final_ablation._validate_pilot(
            tmp_path, "baseline-hash", "fingerprint", {}
        )
