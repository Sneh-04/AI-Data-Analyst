from __future__ import annotations

import sys
from pathlib import Path

import pandas as pd
import pytest

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

import phase6_part2b_ablation as ablation
import phase6_part2b_interpretation as interpretation


def test_reference_and_ablation_configs_cover_requested_components():
    configs = {item.config_id: item for item in ablation.CONFIGS}
    reference = configs["nfcp_reference"]
    assert (reference.estimator, reference.sample_posterior, reference.n_imputations) == (
        "BayesianRidge",
        True,
        2,
    )
    assert configs["posterior_sampling_off"].sample_posterior is False
    assert [configs[f"draw_count_{count}"].n_imputations for count in (1, 5, 20)] == [1, 5, 20]
    assert configs["order_ascending"].imputation_order == "ascending"
    assert [configs["max_iter_5"].max_iter, configs["nfcp_reference"].max_iter, configs["max_iter_40"].max_iter] == [5, 20, 40]
    assert configs["estimator_extratrees"].estimator == "ExtraTreesRegressor"
    assert configs["mean_noniterative_reference"].imputer_kind == "mean"


def test_summary_uses_experimental_rows_not_nested_draws():
    raw = pd.DataFrame([
        {
            "task": "classification",
            "dataset": "toy",
            "mechanism": "MCAR",
            "missing_rate": 0.1,
            "seed": seed,
            "model": "logistic_regression",
            "config_id": "nfcp_reference",
            "component": "original_nfcp_reference",
            "status": "completed",
            "accuracy": score,
        }
        for seed, score in [(11, 0.7), (12, 0.9)]
    ])
    summary = ablation.summarize_results(raw)
    row = summary.loc[summary["metric"] == "accuracy"].iloc[0]
    assert row["n_conditions"] == 2
    assert row["mean"] == 0.8
    assert abs(row["sample_sd"] - 0.1414213562373095) < 1e-12


def test_paired_comparisons_require_and_report_matched_masks():
    keys = {
        "task": "classification",
        "dataset": "toy",
        "mechanism": "MCAR",
        "missing_rate": 0.1,
        "seed": 11,
        "model": "logistic_regression",
        "train_mask_sha256": "same-train",
        "test_mask_sha256": "same-test",
        "status": "completed",
        "accuracy": 0.8,
    }
    raw = pd.DataFrame([
        {**keys, "config_id": "nfcp_reference", "accuracy": 0.75},
        {**keys, "config_id": "draw_count_1", "accuracy": 0.80},
    ])
    paired = ablation.paired_comparisons(raw)
    row = paired.loc[paired["config_id"] == "draw_count_1"].iloc[0]
    assert bool(row["matched_train_mask"])
    assert bool(row["matched_test_mask"])
    assert abs(row["accuracy_difference"] - 0.05) < 1e-12


def test_checkpoint_round_trip_and_truncated_tail_recovery(tmp_path):
    checkpoint = tmp_path / "run.jsonl"
    row = {
        "dataset": "toy",
        "mechanism": "MCAR",
        "missing_rate": 0.1,
        "seed": 11,
        "config_id": "nfcp_reference",
        "model": "logistic_regression",
        "status": "completed",
        "accuracy": 0.8,
    }
    ablation._append_checkpoint(checkpoint, "fingerprint", [row])
    with checkpoint.open("ab") as stream:
        stream.write(b'{"fingerprint":"partial')
    loaded = ablation._load_checkpoint(checkpoint, "fingerprint")
    key = ("toy", "MCAR", 0.1, 11, "nfcp_reference")
    assert loaded[key][0]["accuracy"] == 0.8
    assert checkpoint.read_bytes().endswith(b"\n")
    with pytest.raises(ValueError, match="fingerprint"):
        ablation._load_checkpoint(checkpoint, "other")


def test_generated_full_grid_integrity_and_report_consistency():
    output = ROOT / "results" / "phase6_part2b_ablation_execution"
    raw = pd.read_csv(output / "raw_ablation_results.csv")
    paired = pd.read_csv(output / "paired_comparisons.csv")
    failures = pd.read_csv(output / "failure_records.csv")
    report = (output / "ablation_execution_report.md").read_text()

    assert len(raw) == 9360
    assert raw[["dataset", "mechanism", "missing_rate", "seed"]].drop_duplicates().shape[0] == 390
    assert raw["config_id"].nunique() == 12
    assert not raw.duplicated(
        ["dataset", "mechanism", "missing_rate", "seed", "config_id", "model"]
    ).any()
    assert raw["status"].eq("completed").all()
    complete_pairs = paired[
        paired["status_variant"].eq("completed")
        & paired["status_reference"].eq("completed")
    ]
    assert complete_pairs[["matched_train_mask", "matched_test_mask"]].all().all()
    assert len(failures) == 48
    assert "390/390" in report
    assert "9360 model/config rows" in report
    assert "48" in report


def test_component_interpretation_is_reproducible_and_reports_caveats():
    output = ROOT / "results" / "phase6_part2b_ablation_execution"
    report_path = output / "component_interpretation.md"
    assert report_path.exists()
    report = report_path.read_text()
    assert report == interpretation.build_interpretation()
    assert "BayesianRidge posterior sampling" in report
    assert "Conditional estimator" in report
    assert "Number of imputations" in report
    assert "Iteration budget and update order" in report
    assert "independent experimental replicates" in report.lower()
    assert "House Prices" in report

