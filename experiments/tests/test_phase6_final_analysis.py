from __future__ import annotations

import sys
from pathlib import Path

import numpy as np
import pandas as pd
import pytest

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

import phase6_final_analysis as analysis
import phase6_final_replication as replication
from phase6_statistical_validation import _holm_adjust


CLASSIFICATION_METRICS = analysis.TASK_METRICS["classification"]["metrics"]


def _raw(seed_count: int = 8, *, failed_method: str | None = None) -> pd.DataFrame:
    rows = []
    methods = replication.METHODS
    for seed in range(13, 13 + seed_count):
        for method_index, method in enumerate(methods):
            for model in replication.CLASSIFICATION_MODELS:
                status = (
                    "failed"
                    if method == failed_method and seed == 20
                    else "completed"
                )
                row = {
                    "dataset": "breast-w",
                    "task_type": "classification",
                    "mechanism": "MCAR",
                    "missing_rate": 0.1,
                    "seed": seed,
                    "method": method,
                    "model": model,
                    "status": status,
                    "failure_reason": "synthetic test failure" if status == "failed" else "",
                    "dataset_sha256": "dataset-hash",
                    "train_mask_sha256": f"train-{seed}",
                    "test_mask_sha256": f"test-{seed}",
                    "train_mask_seed": seed * 10 + 1,
                    "test_mask_seed": seed * 10 + 2,
                    "imputation_seed": seed * 10 + 3,
                    "downstream_seed": seed * 10 + 4,
                }
                for metric_index, metric in enumerate(CLASSIFICATION_METRICS):
                    row[metric] = (
                        np.nan
                        if status == "failed"
                        else 0.75 + 0.01 * metric_index + 0.002 * (seed - 13)
                        + (0.002 * (seed - 13) * (method_index + 1) / 10)
                        + (0.03 if method == "nfcp_mi" else -0.01 * method_index)
                    )
                rows.append(row)
    return pd.DataFrame(rows)


def test_exact_paired_sign_flip_uses_all_seed_sign_assignments():
    statistic, p_value = analysis.exact_sign_flip_test(np.ones(8))
    assert statistic == pytest.approx(1.0)
    assert p_value == pytest.approx(2 / 256)
    with pytest.raises(ValueError, match="require 8"):
        analysis.exact_sign_flip_test(np.ones(7))


def test_full_seed_pairs_are_matched_and_produce_descriptive_and_inferential_rows():
    raw = _raw()
    analysis.validate_replication_results(
        raw,
        datasets=("breast-w",),
        mechanisms=("MCAR",),
        rates=(0.1,),
        seeds=range(13, 21),
    )
    summary = analysis._descriptive_summary(raw)
    paired, exclusions = analysis._paired_rows(raw)
    effects, intervals, tests = analysis._summarize_paired(paired, exclusions)

    mean_summary = summary[
        summary["method"].eq("mean") & summary["metric"].eq("accuracy")
    ]
    assert set(mean_summary["n"]) == {8}
    assert len(exclusions) == 0
    assert len(paired) == 6 * 2 * len(CLASSIFICATION_METRICS) * 8
    assert paired["matched_metadata"].all()
    assert set(tests["n"]) == {8}
    assert tests["test"].eq("exact two-sided paired sign-flip permutation").all()
    assert not intervals.empty
    assert effects["cohen_dz"].notna().all()
    analysis.validate_analysis_tables(
        paired, effects, intervals, exclusions, tests
    )


def test_incomplete_pairs_are_excluded_from_tests_but_remain_descriptive():
    raw = _raw(failed_method="mean")
    summary = analysis._descriptive_summary(raw)
    paired, exclusions = analysis._paired_rows(raw)
    _, _, tests = analysis._summarize_paired(paired, exclusions)

    mean_accuracy = summary[
        summary["method"].eq("mean") & summary["metric"].eq("accuracy")
    ]
    assert set(mean_accuracy["n"]) == {7}
    assert not tests["method"].eq("mean").any()
    excluded = exclusions[exclusions["method"].eq("mean")]
    assert set(excluded["n_valid_seed_pairs"]) == {7}
    assert set(excluded["required_n"]) == {8}
    assert set(excluded["n_failed_or_nonfinite_pairs"]) == {1}
    assert not tests.empty


def test_holm_family_is_recomputed_using_only_eligible_hypotheses():
    raw = _raw(failed_method="mean")
    paired, exclusions = analysis._paired_rows(raw)
    _, _, tests = analysis._summarize_paired(paired, exclusions)
    family = tests[
        tests["family_id"].eq("classification|accuracy|logistic_regression")
    ]
    assert len(family) == len(replication.METHODS) - 3
    expected = _holm_adjust(family["p_value"].tolist())
    assert family["p_adjusted_holm"].tolist() == pytest.approx(expected)
    assert "mean" not in set(family["method"])


def test_output_integrity_rejects_incorrect_holm_values():
    raw = _raw()
    paired, exclusions = analysis._paired_rows(raw)
    effects, intervals, tests = analysis._summarize_paired(paired, exclusions)
    corrupted = tests.copy()
    corrupted.loc[corrupted.index[0], "p_adjusted_holm"] = 0.0
    with pytest.raises(ValueError, match="Holm-adjusted"):
        analysis.validate_analysis_tables(
            paired, effects, intervals, exclusions, corrupted
        )


def test_matched_comparisons_reject_a_different_missingness_mask():
    raw = _raw()
    selection = (
        raw["method"].eq("mean")
        & raw["model"].eq("logistic_regression")
        & raw["seed"].eq(13)
    )
    raw.loc[selection, "test_mask_sha256"] = "different-mask"
    with pytest.raises(ValueError, match="Unmatched pair"):
        analysis._paired_rows(raw)


def test_report_counts_agree_with_generated_tables():
    raw = _raw(failed_method="mean")
    summary = analysis._descriptive_summary(raw)
    paired, exclusions = analysis._paired_rows(raw)
    effects, _, tests = analysis._summarize_paired(paired, exclusions)
    mechanism = analysis._mechanism_summary(summary)
    extremes = analysis._performance_extremes(summary)
    report = analysis._build_report(
        raw, summary, effects, tests, exclusions, Path("/replication"),
        mechanism, extremes,
    )
    assert f"Eligible exact paired sign-flip tests: {len(tests):,}" in report
    assert (
        "Comparisons excluded from inference because fewer than 8 finite matched "
        f"seed pairs were available: {len(exclusions):,}"
    ) in report
    assert "completed rows: 126; explicit failed rows: 2" in report
    assert "Historical Phase 5 and historical Phase 6 results are not pooled" in report


def test_method_rankings_respect_metric_direction_and_complete_data_role():
    summary = pd.DataFrame([
        {
            "task": "classification", "dataset": "breast-w", "mechanism": "MCAR",
            "missing_rate": 0.1, "model": "logistic_regression", "metric": "accuracy",
            "method": method, "mean": value, "metric_direction": "higher",
        }
        for method, value in (("complete_data", 0.9), ("nfcp_mi", 0.8), ("mean", 0.7))
    ] + [
        {
            "task": "regression", "dataset": "house_prices", "mechanism": "MNAR",
            "missing_rate": 0.5, "model": "linear_regression", "metric": "rmse",
            "method": method, "mean": value, "metric_direction": "lower",
        }
        for method, value in (("complete_data", 2.0), ("nfcp_mi", 4.0), ("mean", 3.0))
    ])
    rankings = analysis._method_rankings(summary)
    classification = rankings[rankings["metric"].eq("accuracy")]
    regression = rankings[rankings["metric"].eq("rmse")]
    assert classification.loc[classification["method"].eq("complete_data"), "rank_all_methods"].iloc[0] == 1
    assert classification.loc[classification["method"].eq("nfcp_mi"), "rank_among_imputers"].iloc[0] == 1
    assert regression.loc[regression["method"].eq("complete_data"), "rank_all_methods"].iloc[0] == 1
    assert regression.loc[regression["method"].eq("mean"), "rank_among_imputers"].iloc[0] == 1
