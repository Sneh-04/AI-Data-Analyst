from __future__ import annotations

import argparse
import hashlib
import itertools
import json
import platform
import sys
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Iterable

import numpy as np
import pandas as pd
import scipy
from scipy import stats

ROOT = Path(__file__).resolve().parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

import phase6_final_replication as replication
import phase6_statistical_validation as prior_statistics

OUTPUT_PARENT = replication.CLOSURE_ROOT / "analysis"
BOOTSTRAP_REPLICATES = 10_000
INFERENCE_N = len(replication.SEEDS)
TASK_METRICS = {
    "classification": {
        "metrics": ("accuracy", "precision", "recall", "f1", "roc_auc", "pr_auc"),
        "higher_is_better": {
            "accuracy": True, "precision": True, "recall": True,
            "f1": True, "roc_auc": True, "pr_auc": True,
        },
    },
    "regression": {
        "metrics": ("mae", "rmse", "r2"),
        "higher_is_better": {"mae": False, "rmse": False, "r2": True},
    },
}
MATCH_FIELDS = (
    "dataset_sha256",
    "train_mask_sha256",
    "test_mask_sha256",
    "train_mask_seed",
    "test_mask_seed",
    "imputation_seed",
    "downstream_seed",
)


def _sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def _timestamp() -> str:
    return datetime.now(timezone.utc).isoformat()


def _planned_conditions(
    datasets: Iterable[str],
    mechanisms: Iterable[str],
    rates: Iterable[float],
    seeds: Iterable[int],
) -> list[tuple[str, str, float, int]]:
    return [
        (dataset, mechanism, float(rate), int(seed))
        for dataset in datasets
        for mechanism in mechanisms
        for rate in rates
        for seed in seeds
    ]


def validate_replication_results(
    raw: pd.DataFrame,
    *,
    datasets: Iterable[str] = replication.DATASET_NAMES,
    mechanisms: Iterable[str] = replication.MECHANISMS,
    rates: Iterable[float] = (0.1, 0.3, 0.5),
    seeds: Iterable[int] = replication.SEEDS,
) -> None:
    required = {
        "dataset", "task_type", "mechanism", "missing_rate", "seed",
        "method", "model", "status", *MATCH_FIELDS,
    }
    if not required.issubset(raw.columns):
        raise ValueError(f"Replication results omit columns: {sorted(required - set(raw.columns))}.")
    keys = ["dataset", "mechanism", "missing_rate", "seed", "method", "model"]
    if raw.duplicated(keys).any():
        raise ValueError("Replication results contain duplicate experimental keys.")
    if not raw["status"].isin(["completed", "failed"]).all():
        raise ValueError("Replication results contain unfinished or unknown statuses.")

    task_by_dataset = {name: replication.DATASETS[name].task_type for name in datasets}
    if any(
        str(row.task_type) != task_by_dataset.get(str(row.dataset))
        for row in raw.itertuples(index=False)
    ):
        raise ValueError("Replication results contain a task type inconsistent with the dataset.")
    expected: set[tuple[str, str, float, int, str, str]] = set()
    for dataset, mechanism, rate, seed in _planned_conditions(
        datasets, mechanisms, rates, seeds
    ):
        task = task_by_dataset[dataset]
        models = (
            replication.CLASSIFICATION_MODELS
            if task == "classification"
            else replication.REGRESSION_MODELS
        )
        expected.update(
            (dataset, mechanism, rate, seed, method, model)
            for method in replication.METHODS
            for model in models
        )
    observed = {
        (
            str(row.dataset), str(row.mechanism), round(float(row.missing_rate), 8),
            int(row.seed), str(row.method), str(row.model),
        )
        for row in raw.itertuples(index=False)
    }
    if observed != expected:
        raise ValueError(
            "Replication keys do not match the predeclared grid: "
            f"missing={len(expected - observed)}, unexpected={len(observed - expected)}."
        )

    completed = raw[raw["status"].eq("completed")]
    for condition, group in completed.groupby(
        ["dataset", "mechanism", "missing_rate", "seed"], dropna=False
    ):
        for field in MATCH_FIELDS:
            values = group[field].dropna().astype(str).unique()
            if len(values) > 1:
                raise ValueError(f"Condition {condition} has inconsistent {field}.")


def _bootstrap_ci(values: np.ndarray, seed_material: Any) -> tuple[float, float]:
    values = np.asarray(values, dtype=float)
    if values.size < 4:
        return float("nan"), float("nan")
    seed = int(hashlib.sha256(
        json.dumps(seed_material, default=str, sort_keys=True).encode()
    ).hexdigest()[:16], 16)
    rng = np.random.default_rng(seed)
    samples = rng.choice(values, size=(BOOTSTRAP_REPLICATES, values.size), replace=True)
    means = samples.mean(axis=1)
    low, high = np.quantile(means, [0.025, 0.975])
    return float(low), float(high)


def exact_sign_flip_test(differences: Iterable[float]) -> tuple[float, float]:
    values = np.asarray(tuple(differences), dtype=float)
    if values.size != INFERENCE_N or not np.isfinite(values).all():
        raise ValueError(f"Exact tests require {INFERENCE_N} finite paired seed differences.")
    signs = np.asarray(list(itertools.product((-1.0, 1.0), repeat=values.size)))
    permuted_means = (signs * values).mean(axis=1)
    observed = abs(float(values.mean()))
    tolerance = np.finfo(float).eps * max(1.0, observed) * 8
    p_value = float(np.mean(np.abs(permuted_means) >= observed - tolerance))
    return float(values.mean()), p_value


def _descriptive_summary(raw: pd.DataFrame) -> pd.DataFrame:
    completed = raw[raw["status"].eq("completed")]
    records: list[pd.DataFrame] = []
    for task, task_config in TASK_METRICS.items():
        task_data = completed[completed["task_type"].eq(task)]
        if task_data.empty:
            continue
        for metric in task_config["metrics"]:
            if metric not in task_data:
                raise ValueError(f"Replication results omit metric {metric}.")
            values = pd.to_numeric(task_data[metric], errors="coerce")
            finite = np.isfinite(values.to_numpy(dtype=float, na_value=np.nan))
            subset = task_data.loc[finite].copy()
            subset["value"] = values.loc[finite].astype(float)
            summary = (
                subset.groupby(
                    ["task_type", "dataset", "mechanism", "missing_rate", "method", "model"],
                    as_index=False,
                )["value"]
                .agg(n="count", mean="mean", sample_sd="std", median="median",
                     minimum="min", maximum="max")
            )
            summary = summary.rename(columns={"task_type": "task"})
            summary["metric"] = metric
            summary["metric_direction"] = (
                "higher" if task_config["higher_is_better"][metric] else "lower"
            )
            summary["expected_seed_count"] = INFERENCE_N
            records.append(summary)
    if not records:
        return pd.DataFrame()
    return pd.concat(records, ignore_index=True)


def _paired_rows(raw: pd.DataFrame) -> tuple[pd.DataFrame, pd.DataFrame]:
    valid = raw[raw["status"].eq("completed")].copy()
    rows: list[dict[str, Any]] = []
    exclusions: list[dict[str, Any]] = []
    key_fields = [
        "dataset", "task_type", "mechanism", "missing_rate", "seed", "model",
    ]
    for task, task_config in TASK_METRICS.items():
        task_data = valid[valid["task_type"].eq(task)]
        for metric in task_config["metrics"]:
            for key, group in task_data.groupby(key_fields, dropna=False):
                by_method = {
                    str(method): method_rows.iloc[0]
                    for method, method_rows in group.groupby("method", sort=False)
                    if len(method_rows) == 1
                }
                reference = by_method.get("nfcp_mi")
                if reference is None:
                    continue
                for method in replication.METHODS:
                    if method in {"complete_data", "nfcp_mi"}:
                        continue
                    candidate = by_method.get(method)
                    if candidate is None:
                        continue
                    for field in MATCH_FIELDS:
                        if pd.isna(candidate[field]) or pd.isna(reference[field]):
                            raise ValueError(f"Matched pair omits required metadata {field}.")
                        if str(candidate[field]) != str(reference[field]):
                            raise ValueError(f"Unmatched pair for {key}, method={method}, field={field}.")
                    left = pd.to_numeric(pd.Series([candidate.get(metric)]), errors="coerce").iloc[0]
                    right = pd.to_numeric(pd.Series([reference.get(metric)]), errors="coerce").iloc[0]
                    if not np.isfinite(left) or not np.isfinite(right):
                        continue
                    raw_difference = float(left - right)
                    higher = task_config["higher_is_better"][metric]
                    favorable = raw_difference if higher else -raw_difference
                    rows.append({
                        "task": task,
                        "dataset": str(key[0]),
                        "mechanism": str(key[2]),
                        "missing_rate": float(key[3]),
                        "seed": int(key[4]),
                        "model": str(key[5]),
                        "metric": metric,
                        "method": method,
                        "reference_method": "nfcp_mi",
                        "metric_direction": "higher" if higher else "lower",
                        "method_value": float(left),
                        "reference_value": float(right),
                        "raw_paired_difference": raw_difference,
                        "direction_adjusted_difference": favorable,
                        "matched_metadata": True,
                    })

    paired = pd.DataFrame(rows)
    group_fields = [
        "task", "dataset", "mechanism", "missing_rate", "model", "metric", "method",
    ]
    available_conditions = raw[
        ["task_type", "dataset", "mechanism", "missing_rate", "model"]
    ].drop_duplicates()
    existing_counts: dict[tuple[Any, ...], int] = {}
    if not paired.empty:
        existing_counts = {
            tuple(key): int(group["seed"].nunique())
            for key, group in paired.groupby(group_fields, dropna=False)
        }
    for condition in available_conditions.itertuples(index=False, name=None):
        task, dataset, mechanism, rate, model = condition
        for metric in TASK_METRICS[str(task)]["metrics"]:
            for method in replication.METHODS:
                if method in {"complete_data", "nfcp_mi"}:
                    continue
                key = (str(task), str(dataset), str(mechanism), float(rate),
                       str(model), metric, method)
                n = existing_counts.get(key, 0)
                if n != INFERENCE_N:
                    exclusions.append({
                        **dict(zip(group_fields, key, strict=True)),
                        "n_valid_seed_pairs": n,
                        "required_n": INFERENCE_N,
                        "n_failed_or_nonfinite_pairs": INFERENCE_N - n,
                        "reason": "incomplete_or_nonfinite_seed_pairs",
                    })
    return paired, pd.DataFrame(exclusions)


def _summarize_paired(
    paired: pd.DataFrame, exclusions: pd.DataFrame
) -> tuple[pd.DataFrame, pd.DataFrame, pd.DataFrame]:
    if paired.empty:
        return pd.DataFrame(), pd.DataFrame(), pd.DataFrame()
    keys = [
        "task", "dataset", "mechanism", "missing_rate", "model", "metric", "method",
    ]
    effect_rows: list[dict[str, Any]] = []
    ci_rows: list[dict[str, Any]] = []
    test_rows: list[dict[str, Any]] = []
    exclusion_keys = set()
    if not exclusions.empty:
        exclusion_keys = {
            tuple(row[field] for field in keys)
            for _, row in exclusions.iterrows()
        }
    for key, group in paired.groupby(keys, dropna=False):
        group = group.sort_values("seed")
        raw_diffs = group["raw_paired_difference"].to_numpy(dtype=float)
        direction_diffs = group["direction_adjusted_difference"].to_numpy(dtype=float)
        n = len(raw_diffs)
        row = dict(zip(keys, key, strict=True))
        sd = float(np.std(raw_diffs, ddof=1)) if n > 1 else float("nan")
        ci_low, ci_high = _bootstrap_ci(raw_diffs, [*key, "paired_difference"])
        effect_rows.append({
            **row,
            "n_seed_pairs": n,
            "mean_paired_difference": float(np.mean(raw_diffs)),
            "sample_sd": sd,
            "median_paired_difference": float(np.median(raw_diffs)),
            "minimum": float(np.min(raw_diffs)),
            "maximum": float(np.max(raw_diffs)),
            "mean_direction_adjusted_difference": float(np.mean(direction_diffs)),
            "cohen_dz": float(np.mean(raw_diffs) / sd) if sd > 0 else np.nan,
            "ci95_mean_difference_low": ci_low,
            "ci95_mean_difference_high": ci_high,
            "ci_method": "paired percentile bootstrap over outer seeds; 10000 replicates"
            if n >= 4 else "not reported: fewer than 4 paired seeds",
        })
        if n >= 3:
            mean_value = float(np.mean(raw_diffs))
            sem = sd / np.sqrt(n)
            critical = float(stats.t.ppf(0.975, df=n - 1))
            perf_ci = (mean_value - critical * sem, mean_value + critical * sem)
            ci_rows.append({
                **row, "estimate": "mean_paired_difference",
                "n": n, "mean": mean_value, "ci95_low": perf_ci[0],
                "ci95_high": perf_ci[1],
                "method": "two-sided Student-t interval; independent seed units, approximate normality",
            })
        if n >= 4:
            ci_rows.append({
                **row, "estimate": "mean_paired_difference",
                "n": n, "mean": float(np.mean(raw_diffs)),
                "ci95_low": ci_low, "ci95_high": ci_high,
                "method": "paired percentile bootstrap over outer seeds; 10000 replicates",
            })
        if n == INFERENCE_N and tuple(key) not in exclusion_keys:
            statistic, p_value = exact_sign_flip_test(raw_diffs)
            test_rows.append({
                **row,
                "test": "exact two-sided paired sign-flip permutation",
                "null_hypothesis": "paired differences are symmetric about zero",
                "alternative_hypothesis": "paired differences are not symmetric about zero",
                "test_statistic_mean_difference": statistic,
                "n": n,
                "p_value": p_value,
                "p_adjusted_holm": np.nan,
                "family_id": f"{key[0]}|{key[5]}|{key[4]}",
                "family_scope": "task x metric x model across datasets, mechanisms, rates, and imputation methods",
            })
    tests = pd.DataFrame(test_rows)
    if not tests.empty:
        tests["p_adjusted_holm"] = np.nan
        for _, indices in tests.groupby("family_id").groups.items():
            idx = list(indices)
            adjusted = prior_statistics._holm_adjust(tests.loc[idx, "p_value"].tolist())
            tests.loc[idx, "p_adjusted_holm"] = adjusted
    return pd.DataFrame(effect_rows), pd.DataFrame(ci_rows), tests


def _performance_confidence_intervals(summary: pd.DataFrame) -> pd.DataFrame:
    if summary.empty:
        return pd.DataFrame()
    rows = []
    for _, row in summary.iterrows():
        n = int(row["n"])
        if n < 3 or pd.isna(row["sample_sd"]):
            low = high = np.nan
            method = "not reported: fewer than 3 seed observations"
        else:
            critical = float(stats.t.ppf(0.975, df=n - 1))
            margin = critical * float(row["sample_sd"]) / np.sqrt(n)
            low = float(row["mean"] - margin)
            high = float(row["mean"] + margin)
            method = "two-sided Student-t interval; independent seed units, approximate normality"
        rows.append({
            **row.to_dict(),
            "estimate": "mean_performance",
            "ci95_low": low,
            "ci95_high": high,
            "ci_method": method,
        })
    return pd.DataFrame(rows)


def _mechanism_summary(summary: pd.DataFrame) -> pd.DataFrame:
    if summary.empty:
        return pd.DataFrame()
    baseline_rate = min((0.1, 0.3, 0.5))
    pivot_keys = ["task", "dataset", "mechanism", "method", "model", "metric"]
    base = summary[summary["missing_rate"].eq(baseline_rate)][
        [*pivot_keys, "mean"]
    ].rename(columns={"mean": "mean_at_lowest_rate"})
    output = summary.merge(base, on=pivot_keys, how="left", validate="many_to_one")
    output["mean_change_from_lowest_rate"] = output["mean"] - output["mean_at_lowest_rate"]
    output["performance_change_favorability_from_lowest_rate"] = np.where(
        output["metric_direction"].eq("higher"),
        output["mean_change_from_lowest_rate"],
        -output["mean_change_from_lowest_rate"],
    )
    output["lowest_configured_rate"] = baseline_rate
    return output


def _method_rankings(summary: pd.DataFrame) -> pd.DataFrame:
    if summary.empty:
        return pd.DataFrame()
    keys = ["task", "dataset", "mechanism", "missing_rate", "model", "metric"]
    output = summary.copy()
    output["rank_all_methods"] = output.groupby(keys, dropna=False).apply(
        lambda group: group["mean"].rank(
            ascending=group["metric_direction"].iloc[0] == "lower",
            method="min",
        ),
        include_groups=False,
    ).reset_index(level=keys, drop=True).sort_index()
    output["rank_among_imputers"] = np.nan
    imputers = output[output["method"].ne("complete_data")].copy()
    imputer_ranks = imputers.groupby(keys, dropna=False).apply(
        lambda group: group["mean"].rank(
            ascending=group["metric_direction"].iloc[0] == "lower",
            method="min",
        ),
        include_groups=False,
    ).reset_index(level=keys, drop=True).sort_index()
    output.loc[imputer_ranks.index, "rank_among_imputers"] = imputer_ranks
    output["best_imputer"] = output["rank_among_imputers"].eq(1)
    return output


def _performance_extremes(summary: pd.DataFrame, per_tail: int = 10) -> pd.DataFrame:
    if summary.empty:
        return pd.DataFrame()
    primary = summary[
        summary["metric"].eq("accuracy") | summary["metric"].eq("rmse")
    ]
    rows = []
    for (task, metric), group in primary.groupby(["task", "metric"], dropna=False):
        ascending = metric == "accuracy"
        for label, ordered in (
            ("worst_mean_performance", group.sort_values("mean", ascending=ascending)),
            ("best_mean_performance", group.sort_values("mean", ascending=not ascending)),
        ):
            selected = ordered.head(per_tail).copy()
            selected["tail_label"] = label
            rows.append(selected)
    return pd.concat(rows, ignore_index=True) if rows else pd.DataFrame()


def _variability_extremes(summary: pd.DataFrame, per_metric: int = 5) -> pd.DataFrame:
    if summary.empty:
        return pd.DataFrame()
    rows = []
    for (task, metric), group in summary.groupby(["task", "metric"], dropna=False):
        selected = group.dropna(subset=["sample_sd"]).nlargest(per_metric, "sample_sd").copy()
        selected["variability_scope"] = "within_dataset_seed_repetitions"
        rows.append(selected)
    return pd.concat(rows, ignore_index=True) if rows else pd.DataFrame()


def validate_analysis_tables(
    paired: pd.DataFrame,
    effects: pd.DataFrame,
    confidence_intervals: pd.DataFrame,
    exclusions: pd.DataFrame,
    tests: pd.DataFrame,
) -> None:
    paired_keys = [
        "task", "dataset", "mechanism", "missing_rate", "seed",
        "model", "metric", "method",
    ]
    if not paired.empty and paired.duplicated(paired_keys).any():
        raise ValueError("Paired comparison output contains duplicate seed-level keys.")
    if not paired.empty and not paired["matched_metadata"].fillna(False).all():
        raise ValueError("Paired comparison output contains an unmatched condition.")
    test_keys = [
        "task", "dataset", "mechanism", "missing_rate", "model", "metric", "method",
    ]
    if not tests.empty:
        if tests.duplicated(test_keys).any():
            raise ValueError("Significance output contains duplicate hypotheses.")
        if not tests["n"].eq(INFERENCE_N).all():
            raise ValueError("Significance output contains an underpowered comparison.")
        for column in ("p_value", "p_adjusted_holm"):
            values = pd.to_numeric(tests[column], errors="coerce")
            if values.isna().any() or not values.between(0.0, 1.0).all():
                raise ValueError(f"Significance output contains invalid {column} values.")
        if not exclusions.empty:
            excluded_keys = set(
                tuple(row[field] for field in test_keys)
                for _, row in exclusions.iterrows()
            )
            test_key_set = set(
                tuple(row[field] for field in test_keys)
                for _, row in tests.iterrows()
            )
            if excluded_keys.intersection(test_key_set):
                raise ValueError("A hypothesis is both excluded and tested.")
        for _, indices in tests.groupby("family_id").groups.items():
            idx = list(indices)
            expected = prior_statistics._holm_adjust(tests.loc[idx, "p_value"].tolist())
            actual = tests.loc[idx, "p_adjusted_holm"].to_numpy(dtype=float)
            if not np.allclose(actual, expected, rtol=0, atol=1e-14):
                raise ValueError("Holm-adjusted p-values do not match eligible hypotheses.")
    if not exclusions.empty and (
        (exclusions["n_valid_seed_pairs"] >= INFERENCE_N).any()
        or (exclusions["n_valid_seed_pairs"] < 0).any()
    ):
        raise ValueError("Inference exclusions contain an eligible or invalid sample size.")
    if not exclusions.empty:
        if exclusions.duplicated(test_keys).any():
            raise ValueError("Inference-exclusion output contains duplicate hypotheses.")
        if (
            exclusions["n_valid_seed_pairs"]
            + exclusions["n_failed_or_nonfinite_pairs"]
        ).ne(INFERENCE_N).any():
            raise ValueError("Inference-exclusion counts do not account for all planned seeds.")
    if not effects.empty:
        for low, high in (
            ("ci95_mean_difference_low", "ci95_mean_difference_high"),
        ):
            valid = effects[low].notna() & effects[high].notna()
            if (effects.loc[valid, low] > effects.loc[valid, high]).any():
                raise ValueError("Effect-size output contains an inverted confidence interval.")
    if not confidence_intervals.empty:
        valid = confidence_intervals["ci95_low"].notna() & confidence_intervals["ci95_high"].notna()
        if (confidence_intervals.loc[valid, "ci95_low"] > confidence_intervals.loc[valid, "ci95_high"]).any():
            raise ValueError("Confidence-interval output contains inverted limits.")


def _write_csv(path: Path, frame: pd.DataFrame) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    frame.to_csv(path, index=False)


def _read_csv_allow_empty(path: Path) -> pd.DataFrame:
    try:
        return pd.read_csv(path)
    except pd.errors.EmptyDataError:
        return pd.DataFrame()


def _build_report(
    raw: pd.DataFrame,
    summary: pd.DataFrame,
    effects: pd.DataFrame,
    tests: pd.DataFrame,
    exclusions: pd.DataFrame,
    run_dir: Path,
    mechanism: pd.DataFrame,
    extremes: pd.DataFrame,
) -> str:
    status = raw["status"].value_counts().to_dict()
    conditions = raw[["dataset", "mechanism", "missing_rate", "seed"]].drop_duplicates().shape[0]
    classification_tests = int(tests["task"].eq("classification").sum()) if not tests.empty else 0
    regression_tests = int(tests["task"].eq("regression").sum()) if not tests.empty else 0
    adjusted = int(tests["p_adjusted_holm"].notna().sum()) if not tests.empty else 0
    exclusion_count = len(exclusions)
    lines = [
        "# Phase 6 independent replication: statistical and mechanism analysis",
        "",
        "## Evidence scope and status",
        f"- Source run: `{run_dir}`.",
        f"- Experimental conditions: {conditions:,}; expected result keys: {len(raw):,}; completed rows: {status.get('completed', 0):,}; explicit failed rows: {status.get('failed', 0):,}.",
        f"- New outer seeds: {', '.join(map(str, replication.SEEDS))}; each fixed dataset/mechanism/rate/method/model/metric observation is one seed-level result. MI draws are nested and are not independent replications.",
        "- This is an exploratory operational-protocol replication, not a prospective confirmatory study. Historical Phase 5 and historical Phase 6 results are not pooled into these analyses.",
        "- Dataset-specific results are reported separately; datasets are not treated as independent seed replications. Regression inference is conditional on House Prices alone.",
        "- `complete_data` is a no-synthetic-mask reference, not an imputation method, and is excluded from method-versus-NFCP inferential families.",
        "",
        "## Descriptive performance and intervals",
        "- `statistical_summary.csv` reports valid seed count, mean, sample SD, median, minimum, and maximum for each dataset, mechanism, rate, method, model, and metric.",
        "- `confidence_intervals.csv` reports Student-t intervals for mean performance when n >= 3 and for paired mean differences when n >= 3. These assume independent outer seeds and approximate normality; n is at most eight, so intervals are exploratory and may be unstable.",
        "- Paired-difference percentile bootstrap intervals resample complete seed-level paired differences, not rows, datasets, or MI draws; they are emitted only for n >= 4 and are small-sample-sensitive.",
        "- Performance metrics remain on their native scales. Higher-is-better metrics are accuracy, precision, recall, F1, ROC-AUC, average precision, and R2; lower-is-better metrics are MAE and RMSE.",
        "",
        "## Paired tests and multiplicity",
        f"- Eligible exact paired sign-flip tests: {len(tests):,} ({classification_tests:,} classification, {regression_tests:,} regression); Holm-adjusted values populated: {adjusted:,}.",
        f"- Comparisons excluded from inference because fewer than {INFERENCE_N} finite matched seed pairs were available: {exclusion_count:,}; see `inference_exclusions.csv`. Descriptive results remain reported where values exist.",
        "- For each fixed dataset/mechanism/rate/model/metric and imputation method, the tested data are the eight within-seed raw metric differences versus NFCP-MI. The two-sided sign-flip test has the null that paired differences are symmetric about zero and the alternative that they are not; it avoids a normal-theory paired t-test but still relies on independent seed units and symmetry under the null.",
        "- Holm correction is applied within each predeclared task x metric x model family across all dataset, mechanism, rate, and imputation-method contrasts. Corrected significance is not practical importance or proof of superiority.",
        "- Cohen's dz is mean paired raw difference divided by the sample SD of those paired differences. Direction-adjusted differences are separately included so positive values consistently favor the compared method.",
        "- No confidence interval for Cohen's dz is reported; with eight repetitions its uncertainty would be highly sensitive to the small sample and distributional assumptions.",
        "",
        "## Mechanisms and rate sensitivity",
        "- `mechanism_summary.csv` keeps MCAR, MAR, and MNAR separate and reports seed means/SDs at each configured rate plus descriptive change from the lowest configured rate. The same outer seed labels do not imply identical masks across rates.",
        "- `method_rankings.csv` ranks native metrics by their correct direction, with complete-data shown as a reference and also excluded from the imputer-only rank. `performance_extremes.csv` lists descriptive accuracy/RMSE tails; `highest_seed_variability.csv` highlights within-dataset seed spread.",
        "- `failure_records.csv` retains explicit run failures and any numerical-instability flags. Performance-tail rows are not labeled execution failures without a recorded failure or instability flag.",
        "- These synthetic mechanisms are the benchmark's specific implementations, not exhaustive representations of real-world MCAR, MAR, or MNAR.",
        "- No causal claim about imputation accuracy follows from downstream predictive performance.",
        "",
        "## Observed patterns (descriptive)",
        "- Direction counts below summarize fixed dataset/condition strata; they are not pooled inferential samples and do not imply superiority.",
    ]
    primary_effects = effects[
        effects["metric"].isin(["accuracy", "rmse"])
    ] if not effects.empty else effects
    if primary_effects.empty:
        lines.append("- No valid paired primary-metric effects were available.")
    else:
        for (task, metric, mechanism_name, method), group in primary_effects.groupby(
            ["task", "metric", "mechanism", "method"], sort=True
        ):
            values = group["mean_direction_adjusted_difference"].to_numpy(dtype=float)
            lines.append(
                f"- {task}/{metric}, {mechanism_name}, {method} vs NFCP-MI: "
                f"favorable in {int((values > 0).sum())}/{len(values)} strata, "
                f"unfavorable in {int((values < 0).sum())}, tied in {int((values == 0).sum())}; "
                f"median direction-adjusted paired mean difference {np.median(values):.6g}."
            )
    nfcp_primary = mechanism[
        mechanism["method"].eq("nfcp_mi")
        & (
            mechanism["metric"].eq("accuracy")
            | mechanism["metric"].eq("rmse")
        )
        & mechanism["missing_rate"].eq(max((0.1, 0.3, 0.5)))
    ] if not mechanism.empty else mechanism
    if not nfcp_primary.empty:
        lines.extend([
            "",
            "### NFCP-MI rate sensitivity",
            "Change values compare the highest configured rate with 10% within dataset/model strata; negative direction-adjusted change indicates worse performance at the higher rate.",
        ])
        for (task, metric, mechanism_name), group in nfcp_primary.groupby(
            ["task", "metric", "mechanism"], sort=True
        ):
            values = group["performance_change_favorability_from_lowest_rate"].dropna()
            if not values.empty:
                lines.append(
                    f"- {task}/{metric}, {mechanism_name}: median direction-adjusted "
                    f"change {values.median():.6g} across {len(values)} fixed strata."
                )
    significant = (
        tests[tests["p_adjusted_holm"].lt(0.05)].sort_values("p_adjusted_holm")
        if not tests.empty else tests
    )
    if significant.empty:
        lines.extend(["", "### Multiplicity-adjusted findings", "- No comparison had Holm-adjusted p < 0.05."])
    else:
        lines.extend(["", "### Multiplicity-adjusted findings"])
        for _, row in significant.head(10).iterrows():
            lines.append(
                f"- {row['task']}/{row['metric']}, {row['dataset']}, {row['mechanism']}, "
                f"{float(row['missing_rate']):.0%}, {row['model']}, {row['method']} vs NFCP-MI: "
                f"mean paired difference {row['test_statistic_mean_difference']:.6g}, "
                f"Holm p={row['p_adjusted_holm']:.6g} (n={int(row['n'])})."
            )
    worst = extremes[extremes["tail_label"].eq("worst_mean_performance")] if not extremes.empty else extremes
    if not worst.empty:
        lines.extend([
            "",
            "### Performance-tail diagnostics",
            "These are the lowest-mean accuracy and highest-mean RMSE rows across seed repetitions, not predefined catastrophic-failure thresholds.",
        ])
        for metric in ("accuracy", "rmse"):
            subset = worst[worst["metric"].eq(metric)].head(5)
            for _, row in subset.iterrows():
                lines.append(
                    f"- {metric}: {row['dataset']}, {row['mechanism']}, "
                    f"{float(row['missing_rate']):.0%}, {row['method']}, {row['model']}: "
                    f"mean={float(row['mean']):.6g}, seed SD={float(row['sample_sd']):.6g}, "
                    f"n={int(row['n'])}."
                )
    lines.extend([
        "",
        "## Limitations",
        "- The design has eight new seeds, one regression dataset, a numeric-predictor scope, two MI draws for applicable methods, and only three configured rates after the approved runtime reduction.",
        "- The reduced grid cannot resolve a five-point missingness degradation curve; conditions at 20% and 40% are intentionally absent.",
        "- Failed experiment rows are retained and not silently omitted. Any inferential comparison short of all eight finite paired seed results is excluded under the predeclared rule.",
        "- Historical Phase 5 provenance limitations remain; this analysis does not repair or overwrite those historical artifacts.",
        "- Downstream prediction is not imputation accuracy, and two draws do not establish calibrated uncertainty.",
        "",
        "## Reproducibility",
        "- Raw results, replication configuration, and metadata checksums are recorded by the source run. This analysis directory contains the generated tables, analysis script hash, software versions, and input/output checksums in `analysis_metadata.json`.",
    ])
    if not tests.empty:
        unadjusted = int((tests["p_value"] < 0.05).sum())
        holm_significant = int((tests["p_adjusted_holm"] < 0.05).sum())
        lines.extend([
            "",
            "### Significance counts (descriptive only)",
            f"- Raw p < 0.05: {unadjusted}; Holm-adjusted p < 0.05: {holm_significant}.",
            "- These counts do not summarize practical magnitude; consult paired differences and dataset-specific estimates.",
        ])
    return "\n".join(lines) + "\n"


def analyze(
    run_dir: Path,
    output_dir: Path | None = None,
) -> Path:
    run_dir = run_dir.resolve()
    status_path = run_dir / "run_status.json"
    config_path = run_dir / "replication_config.json"
    metadata_path = run_dir / "replication_metadata.json"
    raw_path = run_dir / "raw_replication_results.csv"
    for path in (status_path, config_path, metadata_path, raw_path):
        if not path.is_file():
            raise FileNotFoundError(f"Required finalized replication artifact is missing: {path}.")
    status = json.loads(status_path.read_text(encoding="utf-8"))
    if status.get("status") not in {"completed", "completed_with_failures"}:
        raise ValueError(f"Replication run is not finalized: {status.get('status')!r}.")
    config = json.loads(config_path.read_text(encoding="utf-8"))
    metadata = json.loads(metadata_path.read_text(encoding="utf-8"))
    if metadata.get("raw_results_sha256") != _sha256(raw_path):
        raise ValueError("Raw replication results do not match the saved metadata checksum.")
    design = config.get("design", {})
    if (
        design.get("datasets") != list(replication.DATASET_NAMES)
        or design.get("seeds") != list(replication.SEEDS)
        or design.get("mechanisms") != list(replication.MECHANISMS)
        or design.get("rates") != [0.1, 0.3, 0.5]
    ):
        raise ValueError("Final analysis requires the approved eight-seed, three-rate design.")
    raw = pd.read_csv(raw_path)
    validate_replication_results(raw)

    summary = _descriptive_summary(raw)
    paired, exclusions = _paired_rows(raw)
    effects, paired_cis, tests = _summarize_paired(paired, exclusions)
    performance_cis = _performance_confidence_intervals(summary)
    confidence_intervals = pd.concat(
        [performance_cis, paired_cis], ignore_index=True, sort=False
    )
    mechanism = _mechanism_summary(summary)
    rankings = _method_rankings(summary)
    extremes = _performance_extremes(summary)
    variability = _variability_extremes(summary)

    if output_dir is None:
        OUTPUT_PARENT.mkdir(parents=True, exist_ok=True)
        output_dir = OUTPUT_PARENT / f"replication_analysis_{datetime.now(timezone.utc).strftime('%Y%m%dT%H%M%SZ')}"
    output_dir = output_dir.resolve()
    output_dir.mkdir(parents=True, exist_ok=False)
    outputs = {
        "statistical_summary.csv": summary,
        "confidence_intervals.csv": confidence_intervals,
        "paired_comparisons.csv": paired,
        "significance_tests.csv": tests,
        "effect_sizes.csv": effects,
        "inference_exclusions.csv": exclusions,
        "mechanism_summary.csv": mechanism,
        "method_rankings.csv": rankings,
        "performance_extremes.csv": extremes,
        "highest_seed_variability.csv": variability,
        "failure_records.csv": raw[
            raw["status"].ne("completed")
            | raw.get("numerical_instability_flag", pd.Series(False, index=raw.index)).fillna(False)
        ].copy(),
    }
    for name, frame in outputs.items():
        _write_csv(output_dir / name, frame)
    validate_analysis_tables(
        _read_csv_allow_empty(output_dir / "paired_comparisons.csv"),
        _read_csv_allow_empty(output_dir / "effect_sizes.csv"),
        _read_csv_allow_empty(output_dir / "confidence_intervals.csv"),
        _read_csv_allow_empty(output_dir / "inference_exclusions.csv"),
        _read_csv_allow_empty(output_dir / "significance_tests.csv"),
    )
    report = _build_report(
        raw, summary, effects, tests, exclusions, run_dir, mechanism, extremes
    )
    (output_dir / "statistical_validation_report.md").write_text(report, encoding="utf-8")
    output_hashes = {
        name: _sha256(output_dir / name)
        for name in (*outputs, "statistical_validation_report.md")
    }
    analysis_metadata = {
        "created_at_utc": _timestamp(),
        "phase": "Phase 6 independent replication analysis",
        "source_run_directory": str(run_dir),
        "source_raw_results_sha256": _sha256(raw_path),
        "source_metadata_sha256": _sha256(metadata_path),
        "source_config_sha256": _sha256(config_path),
        "analysis_script_sha256": _sha256(Path(__file__)),
        "holm_adjustment_helper_sha256": _sha256(Path(prior_statistics.__file__)),
        "experiment_source_sha256": config.get("source_sha256", {}),
        "source_runtime_seconds": metadata.get("runtime_seconds"),
        "source_completed_at_utc": metadata.get("completed_at_utc"),
        "experiment_software_versions": config.get("software_versions", {}),
        "design": design,
        "observation_unit": "one dataset-seed-mechanism-rate-method-model-metric result; MI draws nested",
        "inferential_sample_size_rule": f"exact sign-flip tests only when all {INFERENCE_N} seed pairs are finite and matched",
        "bootstrap": {
            "method": "percentile bootstrap over paired outer-seed differences",
            "replicates": BOOTSTRAP_REPLICATES,
            "minimum_n": 4,
        },
        "confidence_intervals": {
            "mean_performance": "two-sided Student-t interval for n>=3",
            "paired_mean_difference_t": "two-sided Student-t interval for n>=3",
            "paired_mean_difference_bootstrap": "percentile bootstrap for n>=4",
            "confidence_level": 0.95,
        },
        "significance_test": {
            "method": "exact two-sided paired sign-flip permutation",
            "null": "paired differences are symmetric about zero",
            "alternative": "paired differences are not symmetric about zero",
        },
        "holm_family": "task x metric x model across datasets, mechanisms, rates, and imputation methods",
        "software_versions": {
            "python": platform.python_version(),
            "numpy": np.__version__,
            "pandas": pd.__version__,
            "scipy": scipy.__version__,
        },
        "experiment_status_counts": raw["status"].value_counts().to_dict(),
        "expected_conditions": int(raw[["dataset", "mechanism", "missing_rate", "seed"]].drop_duplicates().shape[0]),
        "expected_result_keys": len(raw),
        "completed_result_keys": int(raw["status"].eq("completed").sum()),
        "failed_result_keys": int(raw["status"].eq("failed").sum()),
        "inference_exclusions": len(exclusions),
        "test_count": len(tests),
        "files_sha256": output_hashes,
    }
    (output_dir / "analysis_metadata.json").write_text(
        json.dumps(analysis_metadata, indent=2, sort_keys=True, allow_nan=False) + "\n",
        encoding="utf-8",
    )
    return output_dir


def main() -> None:
    parser = argparse.ArgumentParser(description="Analyze finalized Phase 6 independent replication results.")
    parser.add_argument("--run-dir", type=Path, required=True)
    parser.add_argument("--output-dir", type=Path)
    args = parser.parse_args()
    print(analyze(args.run_dir, args.output_dir), flush=True)


if __name__ == "__main__":
    main()
