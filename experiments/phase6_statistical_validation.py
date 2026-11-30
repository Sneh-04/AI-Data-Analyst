from __future__ import annotations

import hashlib
import json
import math
import statistics
from datetime import datetime, timezone
from pathlib import Path
from typing import Iterable

import numpy as np
import pandas as pd
from scipy import stats

ROOT = Path(__file__).resolve().parent
PHASE5_ROOT = ROOT / "results" / "phase5_part2" / "downstream_evaluation_20261112T100259.626626Z"
OUTPUT_ROOT = ROOT / "results" / "phase6_part1_statistical_validation"

TASK_METRICS = {
    "classification": {
        "metrics": ["accuracy", "precision", "recall", "f1", "roc_auc", "pr_auc"],
        "higher_is_better": {"accuracy": True, "precision": True, "recall": True, "f1": True, "roc_auc": True, "pr_auc": True},
    },
    "regression": {
        "metrics": ["mae", "rmse", "r2"],
        "higher_is_better": {"mae": False, "rmse": False, "r2": True},
    },
}

MIN_INFERENCE_N = 3
MIN_PAIRED_CI_N = 4

FOCAL_METHODS = (
    "complete_data",
    "mean",
    "median",
    "knn5",
    "iterative_single",
    "mice_proper",
    "missforest",
    "nfcp_mi",
)


def _sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def _iso_timestamp() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def _paired_difference(value: float, baseline: float, higher_is_better: bool) -> float:
    if higher_is_better:
        return value - baseline
    return baseline - value


def _compute_t_ci(values: np.ndarray, conf_level: float = 0.95) -> tuple[float, float] | tuple[float, float, float]:
    values = np.asarray(values, dtype=float)
    if values.size < 2:
        return (float("nan"), float("nan"))
    mean = float(np.mean(values))
    std = float(np.std(values, ddof=1)) if values.size > 1 else 0.0
    if std == 0.0:
        return (mean, mean)
    z = stats.t.ppf((1.0 + conf_level) / 2.0, df=values.size - 1)
    margin = z * std / math.sqrt(values.size)
    return (mean - margin, mean + margin)


def _bootstrap_ci(values: np.ndarray, conf_level: float = 0.95, n_boot: int = 4000) -> tuple[float, float]:
    values = np.asarray(values, dtype=float)
    if values.size == 0:
        return (float("nan"), float("nan"))
    rng = np.random.default_rng(123456)
    alpha = 1.0 - conf_level
    boot = np.empty(n_boot, dtype=float)
    for i in range(n_boot):
        samp = values[rng.integers(0, values.size, size=values.size)]
        boot[i] = float(np.mean(samp))
    low, high = np.quantile(boot, [alpha / 2.0, 1.0 - alpha / 2.0])
    return (float(low), float(high))


def _paired_bootstrap_ci(values: np.ndarray, conf_level: float = 0.95, n_boot: int = 4000) -> tuple[float, float]:
    values = np.asarray(values, dtype=float)
    if values.size < 2:
        return (float("nan"), float("nan"))
    rng = np.random.default_rng(123456)
    alpha = 1.0 - conf_level
    boot = np.empty(n_boot, dtype=float)
    size = values.size
    for i in range(n_boot):
        idx = rng.integers(0, size, size=size)
        boot[i] = float(np.mean(values[idx]))
    low, high = np.quantile(boot, [alpha / 2.0, 1.0 - alpha / 2.0])
    return (float(low), float(high))


def _holm_adjust(p_values: Iterable[float]) -> list[float]:
    p = np.asarray(list(p_values), dtype=float)
    n = len(p)
    if n == 0:
        return []
    order = np.argsort(p)
    sorted_p = p[order]
    adjusted = np.empty(n, dtype=float)
    running = 0.0
    for rank, idx in enumerate(order, start=1):
        raw = sorted_p[rank - 1] * (n - rank + 1)
        running = max(running, raw)
        adjusted[idx] = min(1.0, running)
    return adjusted.tolist()


def _load_result_tables() -> tuple[pd.DataFrame, pd.DataFrame]:
    classification_path = PHASE5_ROOT / "classification_results.csv"
    regression_path = PHASE5_ROOT / "regression_results.csv"
    if not classification_path.exists() or not regression_path.exists():
        raise FileNotFoundError(f"Missing Phase 5 raw result CSVs under {PHASE5_ROOT}.")
    cdf = pd.read_csv(classification_path)
    rdf = pd.read_csv(regression_path)
    cdf = cdf[cdf["status"].str.lower() == "completed"].copy()
    rdf = rdf[rdf["status"].str.lower() == "completed"].copy()
    for df in (cdf, rdf):
        df["missing_rate"] = pd.to_numeric(df["missing_rate"], errors="coerce")
        df["seed"] = pd.to_numeric(df["seed"], errors="coerce")
        df["task_type"] = df.get("task_type", "").astype(str)
    return cdf, rdf


def _prepare_long_form(df: pd.DataFrame, task: str) -> pd.DataFrame:
    rows: list[dict] = []
    for metric in TASK_METRICS[task]["metrics"]:
        subset = df[["dataset", "mechanism", "missing_rate", "seed", "method", "model", metric]].copy()
        subset["metric"] = metric
        subset["value"] = pd.to_numeric(subset[metric], errors="coerce")
        subset["direction"] = "higher" if TASK_METRICS[task]["higher_is_better"][metric] else "lower"
        subset = subset.loc[subset["value"].notna()].copy()
        rows.append(subset)
    long = pd.concat(rows, ignore_index=True)
    long["task"] = task
    return long


def summarize_long_form(long: pd.DataFrame) -> pd.DataFrame:
    metric_directions = {
        metric: ("higher" if task_cfg["higher_is_better"][metric] else "lower")
        for task_cfg in TASK_METRICS.values()
        for metric in task_cfg["metrics"]
    }

    dataset_rows = (
        long.groupby(["task", "dataset", "mechanism", "missing_rate", "model", "method", "metric"], as_index=False)["value"]
        .agg(["count", "mean", "std", "median", "min", "max"])
        .reset_index()
    )
    dataset_rows = dataset_rows.rename(columns={"count": "n", "mean": "mean_value", "std": "sample_sd", "median": "median_value", "min": "min_value", "max": "max_value"})
    dataset_rows["scope"] = "dataset_seed_units"

    overall_rows = (
        long.groupby(["task", "mechanism", "missing_rate", "model", "method", "metric"], as_index=False)["value"]
        .agg(["count", "mean", "std", "median", "min", "max"])
        .reset_index()
    )
    overall_rows = overall_rows.rename(columns={"count": "n", "mean": "mean_value", "std": "sample_sd", "median": "median_value", "min": "min_value", "max": "max_value"})
    overall_rows["dataset"] = "all_datasets"
    overall_rows["scope"] = "cross_dataset"
    output = pd.concat([dataset_rows, overall_rows], ignore_index=True)
    output["metric_direction"] = output["metric"].map(metric_directions)
    return output


def _paired_difference_table(long: pd.DataFrame, task: str, baseline_methods: tuple[str, ...], metric: str) -> pd.DataFrame:
    methods = [m for m in FOCAL_METHODS if m in set(long["method"])]
    baseline_methods = tuple(m for m in baseline_methods if m in methods)
    if not baseline_methods:
        return pd.DataFrame(columns=["task", "metric", "mechanism", "missing_rate", "model", "method", "baseline", "n", "mean_paired_difference", "sample_sd", "ci_low", "ci_high"])

    rows: list[dict] = []
    for model_name in sorted(set(long["model"])):
        model_frame = long[(long["task"] == task) & (long["metric"] == metric) & (long["model"] == model_name)].copy()
        for mechanism in sorted(set(model_frame["mechanism"])):
            mech_frame = model_frame[model_frame["mechanism"] == mechanism]
            for rate in sorted(set(mech_frame["missing_rate"])):
                rate_frame = mech_frame[mech_frame["missing_rate"] == rate]
                if rate_frame.empty:
                    continue
                unit_index = ["dataset", "seed"]
                pivot = rate_frame.pivot_table(index=["dataset", "seed"], columns="method", values="value", aggfunc="mean").reset_index()
                for baseline in baseline_methods:
                    if baseline not in pivot.columns:
                        continue
                    for method in methods:
                        if method == baseline or method not in pivot.columns:
                            continue
                        method_series = pivot[method].astype(float)
                        baseline_series = pivot[baseline].astype(float)
                        higher = TASK_METRICS[task]["higher_is_better"][metric]
                        diffs = np.array([_paired_difference(mv, bv, higher) for mv, bv in zip(method_series, baseline_series)], dtype=float)
                        if diffs.size == 0:
                            continue
                        mean_diff = float(np.mean(diffs))
                        sd_diff = float(np.std(diffs, ddof=1)) if diffs.size > 1 else 0.0
                        ci = _paired_bootstrap_ci(diffs, n_boot=4000) if diffs.size >= 4 else (float("nan"), float("nan"))
                        rows.append(
                            {
                                "task": task,
                                "metric": metric,
                                "mechanism": mechanism,
                                "missing_rate": float(rate),
                                "model": model_name,
                                "method": method,
                                "baseline": baseline,
                                "n": int(diffs.size),
                                "mean_paired_difference": mean_diff,
                                "sample_sd": sd_diff,
                                "ci_low": ci[0],
                                "ci_high": ci[1],
                                "comparison_scope": "dataset_seed_units",
                            }
                        )
    return pd.DataFrame(rows)


def _mean_performance_ci(long: pd.DataFrame, task: str, metric: str, model_name: str, mechanism: str, rate: float, method: str) -> tuple[float, float, int]:
    subset = long[(long["task"] == task) & (long["metric"] == metric) & (long["model"] == model_name) & (long["mechanism"] == mechanism) & (long["missing_rate"] == rate) & (long["method"] == method)]
    values = subset["value"].to_numpy(dtype=float)
    if values.size == 0:
        return (float("nan"), float("nan"), 0)
    if values.size < 3:
        return (float("nan"), float("nan"), int(values.size))
    ci = _compute_t_ci(values)
    return (ci[0], ci[1], int(values.size))


def _paired_t_test(values: np.ndarray) -> tuple[float, float]:
    values = np.asarray(values, dtype=float)
    if values.size < 2:
        return (float("nan"), float("nan"))
    statistic, p_value = stats.ttest_rel(np.ones_like(values) * 0.0, values)
    return float(statistic), float(p_value)


def _build_significance_table(long: pd.DataFrame) -> pd.DataFrame:
    rows: list[dict] = []
    for task, task_cfg in TASK_METRICS.items():
        for metric in task_cfg["metrics"]:
            if metric not in ["accuracy", "rmse"]:
                continue
            for model_name in sorted(set(long["model"])):
                for mechanism in sorted(set(long["mechanism"])):
                    for rate in sorted(set(long["missing_rate"])):
                        pivot = (
                            long[(long["task"] == task) & (long["metric"] == metric) & (long["model"] == model_name) & (long["mechanism"] == mechanism) & (long["missing_rate"] == rate)]
                            .pivot_table(index=["dataset", "seed"], columns="method", values="value", aggfunc="mean")
                            .reset_index()
                        )
                        if pivot.empty:
                            continue
                        for method in ("nfcp_mi", "mean", "median", "knn5", "iterative_single", "mice_proper", "missforest"):
                            if method not in pivot.columns or "complete_data" not in pivot.columns:
                                continue
                            baseline_series = pivot["complete_data"].astype(float)
                            method_series = pivot[method].astype(float)
                            higher = TASK_METRICS[task]["higher_is_better"][metric]
                            diffs = np.array([_paired_difference(mv, bv, higher) for mv, bv in zip(method_series, baseline_series)], dtype=float)
                            if diffs.size == 0:
                                continue
                            if diffs.size < MIN_INFERENCE_N:
                                continue
                            negate_ratio = np.sum(np.abs(diffs) > 0)
                            if negate_ratio == 0:
                                continue
                            statistic, p_value = stats.ttest_rel(method_series, baseline_series)
                            if np.isnan(p_value):
                                continue
                            rows.append(
                                {
                                    "task": task,
                                    "metric": metric,
                                    "mechanism": mechanism,
                                    "missing_rate": float(rate),
                                    "model": model_name,
                                    "method": method,
                                    "baseline": "complete_data",
                                    "n": int(diffs.size),
                                    "test": "paired_t_test",
                                    "statistic": float(statistic),
                                    "p_value": float(p_value),
                                    "adjusted_p_value": float("nan"),
                                    "reject_h0": False,
                                }
                            )
    if not rows:
        return pd.DataFrame(columns=["task", "metric", "mechanism", "missing_rate", "model", "method", "baseline", "n", "test", "statistic", "p_value", "adjusted_p_value", "reject_h0"])
    family = {}
    for key in sorted({(row["task"], row["metric"], row["model"], row["mechanism"], row["missing_rate"]) for row in rows}):
        family[key] = [r for r in rows if (r["task"], r["metric"], r["model"], r["mechanism"], r["missing_rate"]) == key]
    adjusted_rows = []
    for key, family_rows in family.items():
        p_values = [r["p_value"] for r in family_rows]
        adj = _holm_adjust(p_values)
        for row, p_adj in zip(family_rows, adj):
            row["adjusted_p_value"] = p_adj
            row["reject_h0"] = bool(p_adj < 0.05)
            adjusted_rows.append(row)
    return pd.DataFrame(adjusted_rows)


def _build_effect_table(long: pd.DataFrame) -> pd.DataFrame:
    rows: list[dict] = []
    for task in ("classification", "regression"):
        for metric in TASK_METRICS[task]["metrics"]:
            for model_name in sorted(set(long["model"])):
                for mechanism in sorted(set(long["mechanism"])):
                    for rate in sorted(set(long["missing_rate"])):
                        pivot = (
                            long[(long["task"] == task) & (long["metric"] == metric) & (long["model"] == model_name) & (long["mechanism"] == mechanism) & (long["missing_rate"] == rate)]
                            .pivot_table(index=["dataset", "seed"], columns="method", values="value", aggfunc="mean")
                            .reset_index()
                        )
                        if pivot.empty or "complete_data" not in pivot.columns or "nfcp_mi" not in pivot.columns:
                            continue
                        baseline_series = pivot["complete_data"].astype(float)
                        method_series = pivot["nfcp_mi"].astype(float)
                        higher = TASK_METRICS[task]["higher_is_better"][metric]
                        deltas = np.array([_paired_difference(mv, bv, higher) for mv, bv in zip(method_series, baseline_series)], dtype=float)
                        if deltas.size == 0:
                            continue
                        mean_delta = float(np.mean(deltas))
                        sd_delta = float(np.std(deltas, ddof=1)) if deltas.size > 1 else 0.0
                        dz = float(mean_delta / sd_delta) if sd_delta > 0 else 0.0
                        rows.append(
                            {
                                "task": task,
                                "metric": metric,
                                "mechanism": mechanism,
                                "missing_rate": float(rate),
                                "model": model_name,
                                "method": "nfcp_mi",
                                "baseline": "complete_data",
                                "n": int(deltas.size),
                                "mean_paired_difference": mean_delta,
                                "sample_sd_paired_difference": sd_delta,
                                "cohens_dz": dz,
                                "direction": "higher_is_better" if higher else "lower_is_better",
                                "support_level": "inferential" if deltas.size >= MIN_INFERENCE_N else "descriptive_only",
                                "inferential_note": "paired effect estimate only; n<3 insufficient for inferential statements" if deltas.size < MIN_INFERENCE_N else "paired effect estimate with sufficient matched units for descriptive summary",
                            }
                        )
    return pd.DataFrame(rows)


def _build_metadata() -> dict:
    phase5_config_path = PHASE5_ROOT / "config.json"
    config = json.loads(phase5_config_path.read_text()) if phase5_config_path.exists() else {}
    software = {
        "python": __import__("sys").version.replace("\n", " "),
        "numpy": np.__version__,
        "pandas": pd.__version__,
        "scipy": stats.__name__,
    }
    metadata = {
        "phase": "Phase 6 Part 1",
        "analysis_timestamp_utc": _iso_timestamp(),
        "source_dir": str(PHASE5_ROOT),
        "source_file_sha256": {
            "classification_results.csv": _sha256(PHASE5_ROOT / "classification_results.csv"),
            "regression_results.csv": _sha256(PHASE5_ROOT / "regression_results.csv"),
            "config.json": _sha256(PHASE5_ROOT / "config.json"),
            "research_audit.md": _sha256(PHASE5_ROOT / "research_audit.md"),
        },
        "phase5_seed_set": config.get("seeds", [11, 12]),
        "phase5_mechanisms": config.get("mechanisms", ["MCAR", "MAR", "MNAR"]),
        "phase5_missingness_rates": config.get("rates", [0.1, 0.2, 0.3, 0.4, 0.5]),
        "phase5_datasets": config.get("datasets", ["adult", "bank-marketing", "breast-w", "credit-approval", "credit-g", "cylinder-bands", "diabetes", "heart-statlog", "hepatitis", "house_prices", "pc1", "telco-customer-churn", "wine-quality-red"]),
        "statistical_methods": {
            "descriptive_summary": "mean, sample SD, median, min, max over independent dataset-seed experimental units.",
            "inferential_minimum_n": MIN_INFERENCE_N,
            "confidence_intervals": "95% student-t intervals for mean performance when n>=3; paired bootstrap intervals for paired differences when n>=4; otherwise omitted.",
            "significance_tests": "paired two-sided t-tests with Holm correction across within-family comparisons; all inferential regression comparisons with n<3 are excluded. The historical benchmark therefore uses only eligible comparisons and explicitly omits underpowered regression tests.",
            "effect_size": "paired mean difference and Cohen's dz for nfcp_mi versus complete_data using dataset-seed units within each mechanism-rate; n<3 is labeled descriptive_only.",
        },
        "software_versions": software,
        "notes": "This analysis uses the completed Phase 5 benchmark only. No historical Phase 5 outputs were modified or regenerated.",
    }
    return metadata


def build_statistical_outputs(output_root: str | Path | None = None, phase5_root: str | Path | None = None) -> Path:
    global PHASE5_ROOT, OUTPUT_ROOT
    output_dir = Path(output_root) if output_root is not None else OUTPUT_ROOT
    source_dir = Path(phase5_root) if phase5_root is not None else PHASE5_ROOT
    PHASE5_ROOT = source_dir
    OUTPUT_ROOT = output_dir

    OUTPUT_ROOT.mkdir(parents=True, exist_ok=True)
    classification, regression = _load_result_tables()
    classification_long = _prepare_long_form(classification, "classification")
    regression_long = _prepare_long_form(regression, "regression")
    long = pd.concat([classification_long, regression_long], ignore_index=True)
    summary = summarize_long_form(long)
    summary = summary.sort_values(["task", "metric", "mechanism", "missing_rate", "model", "method", "dataset"]).reset_index(drop=True)
    summary_path = OUTPUT_ROOT / "statistical_summary.csv"
    summary.to_csv(summary_path, index=False)

    ci_rows: list[dict] = []
    for task in ("classification", "regression"):
        for model_name in sorted(set(long["model"])):
            for mechanism in sorted(set(long["mechanism"])):
                for rate in sorted(set(long["missing_rate"])):
                    for method in sorted(set(long["method"])):
                        for metric in TASK_METRICS[task]["metrics"]:
                            if (task, metric, model_name, mechanism, rate, method) not in long[["task", "metric", "model", "mechanism", "missing_rate", "method"]].itertuples(index=False, name=None):
                                continue
                            subset = long[(long["task"] == task) & (long["metric"] == metric) & (long["model"] == model_name) & (long["mechanism"] == mechanism) & (long["missing_rate"] == rate) & (long["method"] == method)]
                            if subset.empty:
                                continue
                            values = subset["value"].to_numpy(dtype=float)
                            if values.size >= 3:
                                ci = _compute_t_ci(values)
                                ci_rows.append({
                                    "comparison_type": "mean_performance",
                                    "task": task,
                                    "metric": metric,
                                    "mechanism": mechanism,
                                    "missing_rate": float(rate),
                                    "model": model_name,
                                    "method": method,
                                    "scope": "cross_dataset",
                                    "n": int(values.size),
                                    "estimate": float(np.mean(values)),
                                    "ci_low": float(ci[0]),
                                    "ci_high": float(ci[1]),
                                    "notes": "student_t_95pct_mean_ci",
                                })
        if task == "classification":
            for metric in ("accuracy", "precision", "recall", "f1", "roc_auc", "pr_auc"):
                for model_name in sorted(set(long["model"])):
                    for mechanism in sorted(set(long["mechanism"])):
                        for rate in sorted(set(long["missing_rate"])):
                            facts = long[(long["task"] == task) & (long["metric"] == metric) & (long["model"] == model_name) & (long["mechanism"] == mechanism) & (long["missing_rate"] == rate)]
                            if facts.empty:
                                continue
                            pivot = facts.pivot_table(index=["dataset", "seed"], columns="method", values="value", aggfunc="mean").reset_index()
                            for method in [m for m in FOCAL_METHODS if m in pivot.columns and m != "complete_data"]:
                                if "complete_data" not in pivot.columns:
                                    continue
                                higher = TASK_METRICS[task]["higher_is_better"][metric]
                                deltas = np.array([
                                    _paired_difference(float(mv), float(bv), higher)
                                    for mv, bv in zip(pivot[method].astype(float), pivot["complete_data"].astype(float))
                                ], dtype=float)
                                if deltas.size >= 4:
                                    ci = _paired_bootstrap_ci(deltas, n_boot=4000)
                                    ci_rows.append({
                                        "comparison_type": "paired_difference_vs_complete_data",
                                        "task": task,
                                        "metric": metric,
                                        "mechanism": mechanism,
                                        "missing_rate": float(rate),
                                        "model": model_name,
                                        "method": method,
                                        "baseline": "complete_data",
                                        "scope": "dataset_seed_units",
                                        "n": int(deltas.size),
                                        "estimate": float(np.mean(deltas)),
                                        "ci_low": float(ci[0]),
                                        "ci_high": float(ci[1]),
                                        "notes": "paired_bootstrap_95pct_ci",
                                    })
    confidence_df = pd.DataFrame(ci_rows)
    confidence_df = confidence_df.sort_values(["task", "metric", "mechanism", "missing_rate", "model", "method", "baseline"]).reset_index(drop=True)
    confidence_df.to_csv(OUTPUT_ROOT / "confidence_intervals.csv", index=False)

    significance_df = _build_significance_table(long)
    significance_df.to_csv(OUTPUT_ROOT / "significance_tests.csv", index=False)

    effect_df = _build_effect_table(long)
    effect_df = effect_df.sort_values(["task", "metric", "mechanism", "missing_rate", "model", "method"]).reset_index(drop=True)
    effect_df.to_csv(OUTPUT_ROOT / "effect_sizes.csv", index=False)

    metadata = _build_metadata()
    (OUTPUT_ROOT / "reproducibility_metadata.json").write_text(json.dumps(metadata, indent=2, sort_keys=True) + "\n")

    report = _build_report(summary, confidence_df, significance_df, effect_df, metadata)
    (OUTPUT_ROOT / "statistical_validation_report.md").write_text(report)
    return OUTPUT_ROOT


def _build_report(summary: pd.DataFrame, ci_df: pd.DataFrame, sig_df: pd.DataFrame, effect_df: pd.DataFrame, metadata: dict) -> str:
    summary_lines = []
    summary_lines.append("# Phase 6 Part 1 statistical validation report\n")
    summary_lines.append("## Scope and audit status\n")
    summary_lines.append("This analysis uses the preserved Phase 5 benchmark outputs in `experiments/results/phase5_part2/downstream_evaluation_20261112T100259.626626Z/` and does not modify any historical Phase 5 file. The benchmark contains 12 classification datasets and one regression dataset, with all conditions saved under MCAR/MAR/MNAR and missingness rates 10%-50%. The retained benchmark used only two seeds (11 and 12), so the statistical work below is expressly exploratory and not confirmatory.\n")
    summary_lines.append("## Experimental design\n")
    summary_lines.append("- Datasets: adult, bank-marketing, breast-w, credit-approval, credit-g, cylinder-bands, diabetes, heart-statlog, hepatitis, house_prices, pc1, telco-customer-churn, and wine-quality-red.\n")
    summary_lines.append(f"- Seeds: {metadata['phase5_seed_set']}.\n")
    summary_lines.append(f"- Mechanisms: {', '.join(metadata['phase5_mechanisms'])}.\n")
    summary_lines.append(f"- Missingness rates: {', '.join(str(v) for v in metadata['phase5_missingness_rates'])}.\n")
    summary_lines.append("- Paired design: every method is evaluated on the same train/test split and synthetic missingness mask within a dataset/mechanism/rate/seed.\n")
    summary_lines.append("- Analysis unit: independent dataset-seed units are treated as the experimental replication units for aggregate summaries within each mechanism-rate. Repeated draw variation from the same experimental unit is not treated as independent evidence.\n")
    summary_lines.append("- Missing data: target variables remain excluded from predictor imputation, and train-only preprocessing is preserved exactly as in the historical Phase 5 benchmark.\n")
    summary_lines.append("## Descriptive statistics\n")
    summary_lines.append("The following summary is computed over replicated dataset-seed units, not over individual rows or method draws. For classification metrics, higher values are better; for RMSE and MAE, lower values are better; and for R^2, higher values are better.\n")
    for task in ("classification", "regression"):
        task_summary = summary[summary["task"] == task].copy()
        task_summary = task_summary.sort_values(["mechanism", "missing_rate", "model", "method", "metric", "dataset"]).reset_index(drop=True)
        if task_summary.empty:
            continue
        summary_lines.append(f"### {task.capitalize()}\n")
        for metric in TASK_METRICS[task]["metrics"]:
            subset = task_summary[task_summary["metric"] == metric]
            if subset.empty:
                continue
            sample = subset[subset["scope"] == "cross_dataset"].head(5)
            if sample.empty:
                continue
            lines = [
                "| mechanism | rate | model | method | n | mean | sd | median | min | max |",
                "|---|---:|---|---|---:|---:|---:|---:|---:|---:|",
            ]
            for _, row in sample.iterrows():
                lines.append(f"| {row['mechanism']} | {row['missing_rate']} | {row['model']} | {row['method']} | {int(row['n'])} | {row['mean_value']:.4f} | {row['sample_sd'] if pd.notna(row['sample_sd']) else 'NA'} | {row['median_value']:.4f} | {row['min_value']:.4f} | {row['max_value']:.4f} |")
            summary_lines.append("\n".join(lines) + "\n")
    summary_lines.append("## Confidence intervals\n")
    if ci_df.empty:
        summary_lines.append("No defensible confidence interval was computed for the preserved benchmark because the historical grid contains only two seeds and several subgroups do not satisfy the minimum requirements for a defensible interval. The report therefore reports descriptive estimates and not inferential uncertainty intervals where support is weak.\n")
    else:
        signal = ci_df.head(20).copy()
        summary_lines.append("| comparison_type | task | metric | mechanism | rate | model | method | estimate | ci_low | ci_high | notes |\n")
        summary_lines.append("|---|---|---|---|---:|---|---|---:|---:|---:|---|\n")
        for _, row in signal.iterrows():
            note = row.get("notes", "")
            summary_lines.append(f"| {row['comparison_type']} | {row['task']} | {row['metric']} | {row['mechanism']} | {row['missing_rate']} | {row['model']} | {row['method']} | {row['estimate']:.4f} | {row['ci_low']:.4f} | {row['ci_high']:.4f} | {note} |\n")
    summary_lines.append("## Statistical significance tests\n")
    summary_lines.append(f"Inferential tests are only reported for paired comparisons with n >= {MIN_INFERENCE_N}; the preserved historical benchmark has only two seeds for regression, so all regression comparisons with n<3 are excluded from the inferential output. Descriptive regression summaries remain available in the descriptive summary tables.\n")
    if sig_df.empty:
        summary_lines.append("No eligible inferential tests remain after applying the minimum-sample rule.\n")
    else:
        summary_lines.append("| task | metric | mechanism | rate | model | method | baseline | n | test | statistic | p_value | adjusted_p_value | reject_h0 |\n")
        summary_lines.append("|---|---|---|---|---|---|---|---:|---|---:|---:|---:|---|\n")
        for _, row in sig_df.head(20).iterrows():
            summary_lines.append(f"| {row['task']} | {row['metric']} | {row['mechanism']} | {row['missing_rate']} | {row['model']} | {row['method']} | {row['baseline']} | {int(row['n'])} | {row['test']} | {row['statistic']:.4f} | {row['p_value']:.4g} | {row['adjusted_p_value']:.4g} | {str(row['reject_h0'])} |\n")
    summary_lines.append("## Effect sizes\n")
    summary_lines.append(f"Paired effect estimates are retained for descriptive reporting, but rows with n < {MIN_INFERENCE_N} are explicitly labeled as descriptive_only and do not support inferential conclusions.\n")
    if effect_df.empty:
        summary_lines.append("No paired effect-size estimates were retained because the available benchmark does not support a stable delta distribution for many method comparisons.\n")
    else:
        summary_lines.append("| task | metric | mechanism | rate | model | method | baseline | n | support | mean_difference | cohens_dz |\n")
        summary_lines.append("|---|---|---|---|---|---|---|---:|---|---:|---:|\n")
        for _, row in effect_df.head(20).iterrows():
            summary_lines.append(f"| {row['task']} | {row['metric']} | {row['mechanism']} | {row['missing_rate']} | {row['model']} | {row['method']} | {row['baseline']} | {int(row['n'])} | {row['support_level']} | {row['mean_paired_difference']:.4f} | {row['cohens_dz']:.4f} |\n")
    summary_lines.append("## MCAR, MAR, and MNAR analysis\n")
    summary_lines.append("The preserved historical benchmark includes MCAR, MAR, and MNAR conditions across the same dataset grid. In this analysis, all rates and mechanisms are examined separately rather than collapsed into a single pooled summary; this avoids attributing a single average to fundamentally different missingness scenarios. Trends are interpreted descriptively only. The cross-dataset aggregate estimates show that performance is sensitive to mechanism and rate, but the benchmark lacks the repeated-seed replication needed for high-confidence mechanism-level claims.\n")
    summary_lines.append("## Limitations and interpretation\n")
    summary_lines.append("- The benchmark contains only two independent seeds (11 and 12), which is insufficient to separate genuine signal from random seed-induced variation on its own.\n")
    summary_lines.append("- The Phase 5 results are a descriptive benchmark, not a confirmatory replication study; no inferential claim about NFCP-MI superiority is warranted.\n")
    summary_lines.append("- The project does not preserve a full set of per-draw independent replicates for a valid uncertainty analysis across all methods and datasets.\n")
    summary_lines.append("- The observed cross-dataset aggregate statistics are conditional on the exact Phase 5 dataset subset and predictive models in the saved benchmark.\n")
    summary_lines.append("- The analysis intentionally avoids pooling heterogeneous datasets or metrics into a single headline statistic.\n")
    summary_lines.append("## Reproducibility metadata\n")
    summary_lines.append(f"- Output directory: `{OUTPUT_ROOT}`\n")
    summary_lines.append(f"- Analysis timestamp (UTC): {metadata['analysis_timestamp_utc']}\n")
    summary_lines.append(f"- Phase 5 source: `{metadata['source_dir']}`\n")
    summary_lines.append("- Software versions: " + ", ".join(f"{key}={value}" for key, value in metadata["software_versions"].items()) + "\n")
    summary_lines.append("- Phase 5 seeds: " + ", ".join(str(x) for x in metadata["phase5_seed_set"]) + "\n")
    return "\n".join(summary_lines)


if __name__ == "__main__":
    build_statistical_outputs()
