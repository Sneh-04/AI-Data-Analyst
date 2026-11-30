from __future__ import annotations

import hashlib
import json
from datetime import datetime, timezone
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parent
PHASE5_ROOT = ROOT / "results" / "phase5_part2" / "downstream_evaluation_20261112T100259.626626Z"
PART1_ROOT = ROOT / "results" / "phase6_part1_statistical_validation"
OUTPUT_ROOT = ROOT / "results" / "phase6_part2_research_analysis"

CLASSIFICATION_METRICS = ["accuracy", "precision", "recall", "f1", "roc_auc", "pr_auc"]
REGRESSION_METRICS = ["mae", "rmse", "r2"]


def _sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def _iso_timestamp() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def _load_phase5_results() -> tuple[pd.DataFrame, pd.DataFrame]:
    classification = pd.read_csv(PHASE5_ROOT / "classification_results.csv")
    regression = pd.read_csv(PHASE5_ROOT / "regression_results.csv")
    for df in (classification, regression):
        df["missing_rate"] = pd.to_numeric(df["missing_rate"], errors="coerce")
        df["seed"] = pd.to_numeric(df["seed"], errors="coerce")
    return classification, regression


def _collapse_to_long(df: pd.DataFrame, task: str) -> pd.DataFrame:
    metrics = CLASSIFICATION_METRICS if task == "classification" else REGRESSION_METRICS
    rows = []
    for metric in metrics:
        subset = df[["dataset", "mechanism", "missing_rate", "seed", "method", "model", metric]].copy()
        subset["metric"] = metric
        subset["value"] = pd.to_numeric(subset[metric], errors="coerce")
        subset = subset.dropna(subset=["value"]).copy()
        subset["task"] = task
        rows.append(subset)
    return pd.concat(rows, ignore_index=True)


def build_mechanism_summary() -> pd.DataFrame:
    classification, regression = _load_phase5_results()
    long = pd.concat([
        _collapse_to_long(classification, "classification"),
        _collapse_to_long(regression, "regression"),
    ], ignore_index=True)
    group_cols = ["task", "mechanism", "missing_rate", "model", "method", "metric"]
    summary = (
        long.groupby(group_cols, as_index=False)["value"]
        .agg(["count", "mean", "std", "median", "min", "max"])
        .reset_index()
    )
    summary = summary.rename(columns={"count": "n", "mean": "mean_value", "std": "sample_sd", "median": "median_value", "min": "min_value", "max": "max_value"})
    return summary.sort_values(["task", "metric", "mechanism", "missing_rate", "model", "method"]).reset_index(drop=True)


def _best_per_dataset(df: pd.DataFrame, task: str) -> pd.DataFrame:
    if task == "classification":
        metric = "accuracy"
        metric_name = "accuracy"
    else:
        metric = "rmse"
        metric_name = "rmse"
    subset = df[(df["task"] == task) & (df["metric"] == metric)].copy()
    result = []
    for dataset, ds in subset.groupby("dataset"):
        for mechanism, mech in ds.groupby("mechanism"):
            for rate, rate_df in mech.groupby("missing_rate"):
                for model, model_df in rate_df.groupby("model"):
                    best = model_df.sort_values("value", ascending=(task == "classification")).head(1)
                    if not best.empty:
                        row = best.iloc[0].to_dict()
                        row["dataset"] = dataset
                        row["mechanism"] = mechanism
                        row["missing_rate"] = rate
                        row["model"] = model
                        row["best_metric"] = metric_name
                        row["best_value"] = float(row["value"])
                        result.append(row)
    return pd.DataFrame(result)


def build_best_conditions() -> pd.DataFrame:
    classification, regression = _load_phase5_results()
    frames = []
    for task, df in [("classification", classification), ("regression", regression)]:
        metrics = CLASSIFICATION_METRICS if task == "classification" else REGRESSION_METRICS
        long_rows = []
        for metric in metrics:
            subset = df[["dataset", "mechanism", "missing_rate", "seed", "method", "model", metric]].copy()
            subset["metric"] = metric
            subset["value"] = pd.to_numeric(subset[metric], errors="coerce")
            subset = subset.dropna(subset=["value"]).copy()
            subset["task"] = task
            long_rows.append(subset)
        long = pd.concat(long_rows, ignore_index=True)
        frames.append(long)
    long = pd.concat(frames, ignore_index=True)

    winners = []
    for task, task_df in long.groupby("task"):
        for dataset, ds in task_df.groupby("dataset"):
            for model, mdf in ds.groupby("model"):
                for mechanism, mech in mdf.groupby("mechanism"):
                    for rate, rate_df in mech.groupby("missing_rate"):
                        metric = "accuracy" if task == "classification" else "rmse"
                        subset = rate_df[rate_df["metric"] == metric].copy()
                        if subset.empty:
                            continue
                        best = subset.sort_values("value", ascending=(task == "classification"), kind="mergesort").head(1)
                        if best.empty:
                            continue
                        winner = best.iloc[0]
                        winners.append({
                            "task": task,
                            "dataset": dataset,
                            "mechanism": mechanism,
                            "missing_rate": float(rate),
                            "model": model,
                            "metric": metric,
                            "method": winner["method"],
                            "value": float(winner["value"]),
                            "seed": int(winner["seed"]),
                        })
    return pd.DataFrame(winners).sort_values(["task", "dataset", "mechanism", "missing_rate", "model"]).reset_index(drop=True)


def build_failure_conditions() -> pd.DataFrame:
    classification, regression = _load_phase5_results()
    frames = []
    for task, df in [("classification", classification), ("regression", regression)]:
        metrics = CLASSIFICATION_METRICS if task == "classification" else REGRESSION_METRICS
        for metric in metrics:
            subset = df[["dataset", "mechanism", "missing_rate", "seed", "method", "model", metric]].copy()
            subset["metric"] = metric
            subset["value"] = pd.to_numeric(subset[metric], errors="coerce")
            subset = subset.dropna(subset=["value"]).copy()
            subset["task"] = task
            frames.append(subset)
    long = pd.concat(frames, ignore_index=True)

    failure_rows = []
    for task, task_df in long.groupby("task"):
        for metric, metric_df in task_df.groupby("metric"):
            if task == "classification":
                worst = metric_df.sort_values("value", ascending=True).head(10)
            else:
                if metric == "r2":
                    worst = metric_df.sort_values("value", ascending=True).head(10)
                else:
                    worst = metric_df.sort_values("value", ascending=False).head(10)
            for _, row in worst.iterrows():
                failure_rows.append({
                    "task": task,
                    "metric": metric,
                    "dataset": row["dataset"],
                    "mechanism": row["mechanism"],
                    "missing_rate": float(row["missing_rate"]),
                    "seed": int(row["seed"]),
                    "method": row["method"],
                    "model": row["model"],
                    "value": float(row["value"]),
                })
    return pd.DataFrame(failure_rows).sort_values(["task", "metric", "value"]).reset_index(drop=True)


def build_ablation_design() -> pd.DataFrame:
    rows = [
        {
            "ablation": "posterior_sampling_toggle",
            "component": "BayesianRidge.sample_posterior",
            "baseline": "sample_posterior=False",
            "variant": "sample_posterior=True",
            "matched_on": "same dataset, seed, missingness mask, downstream model",
            "status": "proposed design; not executed in the preserved benchmark",
        },
        {
            "ablation": "multiple_imputation_draw_count",
            "component": "n_imputations",
            "baseline": "1 draw",
            "variant": "5 draws / 20 draws",
            "matched_on": "same dataset, seed, missingness mask, downstream model",
            "status": "proposed design; not executed in the preserved benchmark",
        },
        {
            "ablation": "iterative_vs_single_stage",
            "component": "iterative update loop",
            "baseline": "single deterministic pass",
            "variant": "iterative refinement with repeated draws",
            "matched_on": "same dataset, seed, missingness mask, downstream model",
            "status": "exploratory historical evidence only; existing MICE ablation tables are descriptive",
        },
        {
            "ablation": "randomized_order",
            "component": "feature update order",
            "baseline": "fixed order",
            "variant": "randomized order",
            "matched_on": "same dataset, seed, missingness mask, downstream model",
            "status": "proposed design; not executed in the preserved benchmark",
        },
        {
            "ablation": "iteration_budget",
            "component": "max_iter",
            "baseline": "default iteration budget",
            "variant": "reduced/expanded budget",
            "matched_on": "same dataset, seed, missingness mask, downstream model",
            "status": "proposed design; not executed in the preserved benchmark",
        },
    ]
    return pd.DataFrame(rows)


def _build_ablation_report() -> str:
    rows = [
        "# NFCP-MI ablation study and component analysis",
        "",
        "## Scope and evidence source",
        "The preserved benchmark and Phase 6 Part 1 statistical files are the primary evidence base. No new benchmark was run for this Phase 6 Part 2 report. The analysis therefore separates (i) historical Phase 5 exploratory results, (ii) Phase 6 Part 1 inferential summaries, and (iii) proposed follow-up ablations that are not yet executed. This is a research-analysis and interpretation report, not an algorithm-development or tuning exercise.",
        "",
        "## Candidate NFCP-MI components to isolate",
        "- BayesianRidge estimator and posterior sampling enabled by `sample_posterior=True`.",
        "- Multiple imputation draws (one draw versus multi-draw posterior completion).",
        "- Iterative imputation loop versus a single pass deterministic fit.",
        "- Randomized imputation order versus fixed-feature order.",
        "- Iteration count / convergence budget.",
        "",
        "## Scientifically meaningful ablation design",
        "Ablations should be matched on dataset, missingness mechanism, rate, seed, split, mask, and downstream model. One component is varied at a time. The complete-data reference remains separate from the imputation methods and is never treated as an imputation method. The cloned ablation config should be reported under a new name such as `nfcp_ablation_posterior_off` rather than as NFCP-MI itself.",
        "",
        "## Why this matters",
        "Under the preserved benchmark, NFCP-MI and proper MICE are close on average, but their relative behavior is heterogeneous across datasets and mechanisms. That pattern is consistent with a component-sensitive method profile. The key question is not whether one value is larger in aggregate; it is which configuration level changes the outcome and under what conditions that happens.",
        "",
        "## Existing exploratory evidence",
        "The repository includes a historical MICE ablation summary in `experiments/results/mice_ablation_2026-10-21/tables/ABLATION_SUMMARY.md`. It is explicitly labeled descriptive-only and indicates that posterior-sampling variants often increase RMSE ratio compared with deterministic single iterative fits in several datasets, without making confirmatory claims. That is useful as a sanity check for the component logic but it is not a direct NFCP-MI ablation result.",
        "",
        "## Reduced design if computational resources are limited",
        "If a full grid is not practical, a defensible reduced design is to pilot the four most important components on a small subset of datasets: one easy dataset, one hard dataset, and one MNAR-heavy dataset. The reduced grid should vary only `sample_posterior`, `n_imputations`, and whether the iterative loop runs multiple steps. This keeps the design matched and interpretable while avoiding broad but underpowered exploration.",
        "",
        "## Recommendation",
        "Do not treat the preserved historical benchmark as a confirmatory ablation study. The analysis remains exploratory and should be reported as such until independent repeated experiments are available.",
    ]
    return "\n".join(rows)


def _build_mechanism_report(summary: pd.DataFrame) -> str:
    lines = [
        "# MCAR, MAR, and MNAR mechanism analysis",
        "",
        "## Evidence status",
        "The mechanism analysis uses the preserved Phase 5 raw results and the Phase 6 Part 1 dataset-seed summaries. It does not treat historical two-seed results as independent replication. The synthetic mechanisms are retained only as descriptive conditions in the historical benchmark, not as universal representations of real-world missingness.",
        "",
        "## Descriptive findings",
        "Across the saved benchmark, classification performance falls as missingness rises, and the severity is mechanism dependent. The strongest performance degradation occurs in the higher-rate MNAR and MAR cases, while MCAR is usually less severe but still nontrivial. Regression is more unstable than classification, with MNAR and the rare-feature conditions producing the most extreme RMSE and negative R2 values.",
        "",
    ]
    mechanism_rows = summary[(summary["task"] == "classification") & (summary["metric"] == "accuracy") & (summary["method"].isin(["complete_data", "mean", "median", "knn5", "iterative_single", "mice_proper", "missforest", "nfcp_mi"]))].copy()
    if not mechanism_rows.empty:
        lines.append("### Representative classification accuracy by mechanism and rate")
        sample = mechanism_rows[(mechanism_rows["model"] == "logistic_regression") & (mechanism_rows["method"] == "nfcp_mi")].sort_values(["mechanism", "missing_rate"]).head(15)
        lines.append("| mechanism | missing_rate | model | method | n | mean_accuracy | sample_sd |")
        lines.append("|---|---:|---|---|---:|---:|---:|")
        for _, row in sample.iterrows():
            lines.append(f"| {row['mechanism']} | {row['missing_rate']} | {row['model']} | {row['method']} | {int(row['n'])} | {row['mean_value']:.4f} | {row['sample_sd']:.4f} |")
    lines.extend([
        "",
        "## Interpretation",
        "The mechanism-level patterns are descriptive only. They are useful for identifying where NFCP-MI is competitive, where it is weak, and where more conservative methods are not materially worse. They do not establish a universal ordering across missingness mechanisms or real-world data-generating processes.",
    ])
    return "\n".join(lines)


def _build_best_failure_report(best_df: pd.DataFrame, failure_df: pd.DataFrame) -> str:
    lines = [
        "# Best and failure conditions",
        "",
        "## Best conditions",
    ]
    if best_df.empty:
        lines.append("No best-condition summary is available from the preserved benchmark.")
    else:
        lines.append("| task | dataset | mechanism | rate | model | metric | method | value |")
        lines.append("|---|---|---|---:|---|---|---|---:|")
        for _, row in best_df.head(25).iterrows():
            lines.append(f"| {row['task']} | {row['dataset']} | {row['mechanism']} | {row['missing_rate']} | {row['model']} | {row['metric']} | {row['method']} | {row['value']:.4f} |")
    lines.extend([
        "",
        "## Failure conditions",
    ])
    if failure_df.empty:
        lines.append("No failure-condition summary is available from the preserved benchmark.")
    else:
        lines.append("| task | metric | dataset | mechanism | rate | seed | model | method | value |")
        lines.append("|---|---|---|---|---:|---:|---|---|---:|")
        for _, row in failure_df.head(20).iterrows():
            lines.append(f"| {row['task']} | {row['metric']} | {row['dataset']} | {row['mechanism']} | {row['missing_rate']} | {row['seed']} | {row['model']} | {row['method']} | {row['value']:.4f} |")
    return "\n".join(lines)


def _build_final_discussion() -> str:
    return "\n".join([
        "# Final results and discussion",
        "",
        "## Results",
        "The preserved Phase 5 results remain the principal evidence base. They show that complete-data models often provide the strongest descriptive performance, while imputation methods are condition dependent. The difference between methods is material in some datasets, but the benchmark is too small for confirmatory generalization and the comparison remains exploratory.",
        "",
        "## Interpretation",
        "NFCP-MI is not established as superior in this preserved historical benchmark. Its average performance is competitive in some settings but not systematically better than simpler methods, especially when the synthetic missingness mechanism is more difficult or the regression target is unstable. The results are consistent with a method that is sensitive to mechanism and feature support rather than universally dominant.",
        "",
        "## Limitations",
        "- Only two seeds and one regression dataset are available in the preserved benchmark.\n- Multiple-imputation rows are not independent replication units.\n- The synthetic missingness mechanisms are descriptive, not universal.\n- The analysis is conditional on the exact dataset subset and downstream models used in Phase 5.\n- No new ablation or independent repeated experiments are available in the current evidence bundle.",
        "",
        "## Conclusion",
        "The evidence supports cautious interpretation: NFCP-MI is a plausible method under selected conditions, but no definitive superiority claim, no universal method ranking, and no algorithmic generalization can be justified from the available historical and exploratory evidence alone.",
    ])


def _build_published_research_comparison() -> str:
    return "\n".join([
        "# Published research comparison",
        "",
        "## Representative literature relevant to the project",
        "1. Rubin, D. B. (1987). Multiple Imputation for Nonresponse in Surveys. Wiley. DOI: https://doi.org/10.1002/9780470316696",
        "   - Methodology: classic multiple-imputation framework, proper imputation under a Bayesian model, variance decomposition, and Rubin's rules.",
        "   - Relevance: foundational for proper MI and uncertainty interpretation.",
        "2. van Buuren, S., & Groothuis-Oudshoorn, K. (2011). `mice`: Multivariate Imputation by Chained Equations in R. Journal of Statistical Software. DOI: https://doi.org/10.18637/jss.v045.i03",
        "   - Methodology: chained-equations multiple imputation with predictive mean matching and iterative conditional models.",
        "   - Relevance: directly relevant to the MICE benchmark and chained-equation comparisons.",
        "3. Stekhoven, D. J., & Bühlmann, P. (2012). MissForest — nonparametric missing value imputation for mixed-type data. Bioinformatics. DOI: https://doi.org/10.1093/bioinformatics/btr597",
        "   - Methodology: random-forest-based iterative imputation, mixed-type support, and empirical performance on real data.",
        "   - Relevance: useful comparator for random-forest-based imputation behavior.",
        "4. Azur, M. J., et al. (2011). Multiple imputation by chained equations: what is it and how does it work? International Journal of Methods in Psychiatric Research. DOI: https://doi.org/10.1002/mpr.329",
        "   - Methodology: practical explanation of MICE and common diagnostics.",
        "   - Relevance: methodological background, not a direct head-to-head benchmark.",
        "",
        "## Compatibility note",
        "The Phase 5 benchmark is not directly compatible with a published benchmark without matching datasets, split rules, missingness mechanisms, metric definitions, and downstream models. The comparison above is therefore a qualitative method-level comparison rather than a numerical performance benchmark.",
    ])


def _build_metadata() -> dict:
    config_path = PHASE5_ROOT / "config.json"
    config = json.loads(config_path.read_text()) if config_path.exists() else {}
    part1_meta = json.loads((PART1_ROOT / "reproducibility_metadata.json").read_text()) if (PART1_ROOT / "reproducibility_metadata.json").exists() else {}
    return {
        "phase": "Phase 6 Part 2",
        "analysis_timestamp_utc": _iso_timestamp(),
        "phase5_source": str(PHASE5_ROOT),
        "phase6_part1_source": str(PART1_ROOT),
        "phase5_seeds": config.get("seeds", [11, 12]),
        "phase5_mechanisms": config.get("mechanisms", ["MCAR", "MAR", "MNAR"]),
        "phase5_missingness_rates": config.get("rates", [0.1, 0.2, 0.3, 0.4, 0.5]),
        "analysis_types": [
            "historical_descriptive_analysis",
            "mechanism_stratified_summary",
            "best_condition_identification",
            "failure_condition_analysis",
            "ablation_design_and_exploration",
        ],
        "statistical_status": "exploratory_only",
        "independent_replication_status": "not_available",
        "ablation_status": "no_new_nfcp_ablation_executed",
        "phase6_part1_summary": part1_meta.get("statistical_methods", {}),
        "source_sha256": {
            "classification_results.csv": _sha256(PHASE5_ROOT / "classification_results.csv"),
            "regression_results.csv": _sha256(PHASE5_ROOT / "regression_results.csv"),
            "phase1_report": _sha256(PART1_ROOT / "statistical_validation_report.md") if (PART1_ROOT / "statistical_validation_report.md").exists() else None,
        },
    }


def build_outputs(output_root: str | Path | None = None, phase5_root: str | Path | None = None, part1_root: str | Path | None = None) -> Path:
    global PHASE5_ROOT, PART1_ROOT, OUTPUT_ROOT
    out_dir = Path(output_root) if output_root is not None else OUTPUT_ROOT
    phase5_dir = Path(phase5_root) if phase5_root is not None else PHASE5_ROOT
    part1_dir = Path(part1_root) if part1_root is not None else PART1_ROOT
    PHASE5_ROOT = phase5_dir
    PART1_ROOT = part1_dir
    OUTPUT_ROOT = out_dir
    OUTPUT_ROOT.mkdir(parents=True, exist_ok=True)

    mechanism_summary = build_mechanism_summary()
    mechanism_summary.to_csv(OUTPUT_ROOT / "mechanism_summary.csv", index=False)

    best_conditions = build_best_conditions()
    best_conditions.to_csv(OUTPUT_ROOT / "best_conditions.csv", index=False)

    failure_conditions = build_failure_conditions()
    failure_conditions.to_csv(OUTPUT_ROOT / "failure_conditions.csv", index=False)

    ablation_design = build_ablation_design()
    ablation_design.to_csv(OUTPUT_ROOT / "ablation_design.csv", index=False)

    (OUTPUT_ROOT / "ablation_study_report.md").write_text(_build_ablation_report())
    (OUTPUT_ROOT / "mechanism_analysis.md").write_text(_build_mechanism_report(mechanism_summary))
    (OUTPUT_ROOT / "best_and_failure_conditions.md").write_text(_build_best_failure_report(best_conditions, failure_conditions))
    (OUTPUT_ROOT / "published_research_comparison.md").write_text(_build_published_research_comparison())
    (OUTPUT_ROOT / "final_results_and_discussion.md").write_text(_build_final_discussion())
    (OUTPUT_ROOT / "reproducibility_metadata.json").write_text(json.dumps(_build_metadata(), indent=2, sort_keys=True) + "\n")

    return OUTPUT_ROOT


if __name__ == "__main__":
    build_outputs()
