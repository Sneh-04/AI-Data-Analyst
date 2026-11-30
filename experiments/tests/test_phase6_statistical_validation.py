from __future__ import annotations

import sys
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

import phase6_statistical_validation as phase6


def test_build_statistical_outputs_writes_expected_files(tmp_path):
    output_root = tmp_path / "phase6_part1_validation"
    result_root = ROOT / "results" / "phase5_part2" / "downstream_evaluation_20261112T100259.626626Z"

    generated = phase6.build_statistical_outputs(output_root=output_root, phase5_root=result_root)
    assert generated == output_root

    required = [
        "statistical_summary.csv",
        "confidence_intervals.csv",
        "significance_tests.csv",
        "effect_sizes.csv",
        "reproducibility_metadata.json",
        "statistical_validation_report.md",
    ]
    for name in required:
        assert (output_root / name).exists(), name

    summary = pd.read_csv(output_root / "statistical_summary.csv")
    assert not summary.empty
    assert summary["n"].gt(0).all()
    assert summary["scope"].isin(["dataset_seed_units", "cross_dataset"]).all()
    assert summary.duplicated(subset=["task", "dataset", "mechanism", "missing_rate", "model", "method", "metric"]).sum() == 0

    ci = pd.read_csv(output_root / "confidence_intervals.csv")
    assert ci["n"].ge(0).all()
    assert ci["estimate"].notna().any()

    sig = pd.read_csv(output_root / "significance_tests.csv")
    assert sig.columns.tolist() == [
        "task",
        "metric",
        "mechanism",
        "missing_rate",
        "model",
        "method",
        "baseline",
        "n",
        "test",
        "statistic",
        "p_value",
        "adjusted_p_value",
        "reject_h0",
    ]

    effect = pd.read_csv(output_root / "effect_sizes.csv")
    assert effect["n"].gt(0).all()
    assert effect["mean_paired_difference"].notna().any()

    report = (output_root / "statistical_validation_report.md").read_text()
    assert "Phase 6 Part 1" in report
    assert "MCAR" in report and "MNAR" in report


def test_summary_matches_manual_calculation_for_one_condition():
    summary = pd.read_csv(ROOT / "results" / "phase6_part1_statistical_validation" / "statistical_summary.csv")
    row = summary.loc[
        (summary["task"] == "classification")
        & (summary["dataset"] == "adult")
        & (summary["mechanism"] == "MAR")
        & (summary["missing_rate"] == 0.1)
        & (summary["model"] == "logistic_regression")
        & (summary["method"] == "complete_data")
        & (summary["metric"] == "accuracy")
        & (summary["scope"] == "dataset_seed_units")
    ]
    assert len(row) == 1
    assert row.iloc[0]["n"] == 2
    assert abs(float(row.iloc[0]["mean_value"]) - 0.815288593) < 1e-5
    assert abs(float(row.iloc[0]["sample_sd"]) - 0.002952600) < 1e-5


def test_significance_rows_exclude_underpowered_regression_conditions():
    summary = pd.read_csv(ROOT / "results" / "phase6_part1_statistical_validation" / "statistical_summary.csv")
    sig = pd.read_csv(ROOT / "results" / "phase6_part1_statistical_validation" / "significance_tests.csv")

    regression_summary = summary[(summary["task"] == "regression") & (summary["scope"] == "dataset_seed_units")]
    assert (regression_summary["n"] < 3).any()
    assert sig.empty == False
    assert not (sig["task"] == "regression").any()
    assert (sig["n"] < 3).sum() == 0


def test_descriptive_regression_data_remain_available_for_unsupported_inference():
    summary = pd.read_csv(ROOT / "results" / "phase6_part1_statistical_validation" / "statistical_summary.csv")
    regression_summary = summary[(summary["task"] == "regression") & (summary["scope"] == "dataset_seed_units")]
    assert not regression_summary.empty
    assert (regression_summary["n"] < 3).any()
    assert regression_summary["mean_value"].notna().all()


def test_eligible_significance_rows_use_paired_family_and_holm_correction():
    sig = pd.read_csv(ROOT / "results" / "phase6_part1_statistical_validation" / "significance_tests.csv")
    assert not sig.empty
    assert sig["n"].ge(3).all()

    for _, group in sig.groupby(["task", "metric", "model", "mechanism", "missing_rate"], dropna=False):
        expected = phase6._holm_adjust(group["p_value"].tolist())
        actual = group["adjusted_p_value"].tolist()
        assert np.allclose(actual, expected, atol=1e-12, rtol=1e-12)

    paired_groups = sig.groupby(["task", "metric", "mechanism", "missing_rate", "model", "baseline"], dropna=False)["method"].nunique()
    assert (paired_groups >= 1).all()


def test_report_mentions_n3_rule_and_matches_csv_outputs():
    report = (ROOT / "results" / "phase6_part1_statistical_validation" / "statistical_validation_report.md").read_text()
    sig = pd.read_csv(ROOT / "results" / "phase6_part1_statistical_validation" / "significance_tests.csv")
    assert "n >= 3" in report or "n<3" in report
    assert "excluded" in report.lower()
    assert (sig["n"] < 3).sum() == 0
    assert "No eligible inferential tests remain" not in report
