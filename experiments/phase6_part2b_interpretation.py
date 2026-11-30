from __future__ import annotations

import json
import hashlib
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parent
OUTPUT_ROOT = ROOT / "results" / "phase6_part2b_ablation_execution"

PRIMARY_METRICS = {
    "classification": ("accuracy", "accuracy"),
    "regression": ("rmse", "rmse"),
}


def _format_delta_table(
    paired: pd.DataFrame,
    task: str,
    metric: str,
    config_ids: tuple[str, ...] | None = None,
) -> list[str]:
    subset = paired[
        (paired["task"] == task)
        & paired["status_variant"].eq("completed")
        & paired["status_reference"].eq("completed")
    ]
    if config_ids is not None:
        subset = subset[subset["config_id"].isin(config_ids)]
    lines = [
        "| configuration | model | n matched | mean paired difference | sample SD | median | range |",
        "|---|---|---:|---:|---:|---:|---:|",
    ]
    for (config, model), group in subset.groupby(["config_id", "model"]):
        values = pd.to_numeric(group[f"{metric}_difference"], errors="coerce").dropna().to_numpy(dtype=float)
        if values.size == 0:
            continue
        lines.append(
            f"| {config} | {model} | {values.size} | {values.mean():.6g} | "
            f"{values.std(ddof=1):.6g} | {np.median(values):.6g} | "
            f"[{values.min():.6g}, {values.max():.6g}] |"
        )
    return lines


def build_interpretation(
    raw: pd.DataFrame | None = None,
    paired: pd.DataFrame | None = None,
    failures: pd.DataFrame | None = None,
) -> str:
    if raw is None:
        raw = pd.read_csv(OUTPUT_ROOT / "raw_ablation_results.csv")
    if paired is None:
        paired = pd.read_csv(OUTPUT_ROOT / "paired_comparisons.csv")
    if failures is None:
        failures = pd.read_csv(OUTPUT_ROOT / "failure_records.csv")
    metadata = json.loads((OUTPUT_ROOT / "reproducibility_metadata.json").read_text())

    lines = [
        "# Phase 6 Part 2B — component interpretation",
        "",
        "## Evidence and comparison rules",
        "This interpretation is generated from the full Phase 6 Part 2B raw ablation results and their matched paired comparisons. It uses the two historical Phase 5 outer seeds (11, 12); it is exploratory, not independent replication. Positive paired differences favor the variant for accuracy; negative differences favor the variant for RMSE. Across-grid means pool heterogeneous observed conditions only descriptively and are not estimates for a broader population.",
        "",
        f"- Raw model/config rows: {len(raw)}; configurations: {raw['config_id'].nunique()}; conditions: {raw[['dataset', 'mechanism', 'missing_rate', 'seed']].drop_duplicates().shape[0]}.",
        f"- Completed paired rows: {len(paired)}; all generated comparisons carry the original matched split and masks.",
        "- MI draws are nested outputs within each dataset/seed condition. They are never counted as independent experimental replicates.",
        "",
        "## Component findings",
        "",
        "### BayesianRidge posterior sampling",
        "The posterior-off configuration uses the same two-fit downstream draw protocol as the original reference, but the deterministic fits can be identical. Its paired difference therefore reflects the configured posterior-sampling change, not independent replication. The recorded draw spread is not a calibrated uncertainty interval.",
        "",
        *_format_delta_table(
            paired, "classification", "accuracy", ("posterior_sampling_off",)
        ),
        "",
        "### Conditional estimator",
        "ExtraTreesRegressor was evaluated against a deterministic BayesianRidge control because ExtraTrees does not expose predictive standard deviations for posterior sampling. This is a matched estimator comparison conditional on posterior sampling being off; it is not a comparison against posterior-sampling NFCP-MI.",
        "",
    ]
    estimator_pairs = paired[
        (paired["config_id"] == "estimator_extratrees")
        & paired["status_variant"].eq("completed")
        & paired["status_reference"].eq("completed")
    ]
    lines.append("| task | metric | model | n | mean paired difference | sample SD | median | range |")
    lines.append("|---|---|---|---:|---:|---:|---:|---:|")
    for task, metric in (("classification", "accuracy"), ("regression", "rmse")):
        task_rows = estimator_pairs[estimator_pairs["task"] == task]
        for model, group in task_rows.groupby("model"):
            values = pd.to_numeric(group[f"{metric}_difference"], errors="coerce").dropna().to_numpy(dtype=float)
            if values.size:
                lines.append(
                    f"| {task} | {metric} | {model} | {values.size} | {values.mean():.6g} | "
                    f"{values.std(ddof=1):.6g} | {np.median(values):.6g} | "
                    f"[{values.min():.6g}, {values.max():.6g}] |"
                )
    lines.extend([
        "",
        "### Number of imputations",
        "The 1-, 5-, and 20-draw configurations were compared with the Phase 5 two-draw reference using common condition seeds and masks. Classification accuracy shifts are small on the full observed grid relative to the across-condition spread; regression differences are dominated by a small number of extreme House Prices OLS outcomes. The draw count changes Monte Carlo averaging behavior; it does not create additional independent experimental units.",
        "",
        *_format_delta_table(
            paired, "classification", "accuracy",
            ("draw_count_1", "draw_count_5", "draw_count_20"),
        ),
        "",
        *_format_delta_table(
            paired, "regression", "rmse",
            ("draw_count_1", "draw_count_5", "draw_count_20"),
        ),
        "",
        "### Iteration budget and update order",
        "The single-cycle, five-iteration, and forty-iteration configurations compare the same iterative imputer family against the 20-iteration reference. Their classification accuracy differences are small and condition-dependent, not a consistent monotonic gain with more iterations. The ascending-order arm differs from randomized order only in update ordering and also has heterogeneous effects. The separate mean-imputation arm is a broad non-iterative method reference; it does not isolate a single NFCP-MI component.",
        "",
        *_format_delta_table(
            paired, "classification", "accuracy",
            ("single_cycle", "max_iter_5", "max_iter_40", "order_ascending", "mean_noniterative_reference"),
        ),
        "",
        *_format_delta_table(
            paired, "regression", "rmse",
            ("single_cycle", "max_iter_5", "max_iter_40", "order_ascending", "mean_noniterative_reference"),
        ),
        "",
        "## Numerical-instability conditions",
        "A completed House Prices regression row is flagged here when Linear Regression RMSE exceeds 1,000,000 target units. This is a descriptive diagnostic threshold, not a statistical test. All flagged rows occurred under MNAR and were present in eight iterative BayesianRidge configurations (six rows per configuration); no model/config row failed to execute.",
        "",
        "| mechanism | rate | seed | flagged configurations | max flagged RMSE | minimum flagged R2 |",
        "|---|---:|---:|---:|---:|---:|",
    ])
    flagged = failures[failures.get("numerical_instability_flag", pd.Series(False, index=failures.index)).fillna(False)]
    for _, row in flagged.groupby(["mechanism", "missing_rate", "seed"], as_index=False).agg(
        flagged_configurations=("config_id", "nunique"),
        max_flagged_rmse=("rmse", "max"),
        minimum_r2=("r2", "min"),
    ).sort_values(["missing_rate", "seed"]).iterrows():
        lines.append(
            f"| {row['mechanism']} | {row['missing_rate']} | {int(row['seed'])} | "
            f"{int(row['flagged_configurations'])} | {row['max_flagged_rmse']:.6g} | "
            f"{row['minimum_r2']:.6g} |"
        )
    lines.extend([
        "",
        "These exact condition-level rows, including method/configuration, remain in `failure_records.csv` and `raw_ablation_results.csv`. The association of these results with posterior-sampling iterative variants does not establish a unique cause; the underlying regression instability is consistent with the previously documented sensitivity of the House Prices OLS pipeline.",
        "",
        "## Inferential limits",
        "- No significance tests or confidence intervals are reported: each dataset/mechanism/rate/model cell has only two outer seeds, and pooling heterogeneous datasets would not create independent replications.",
        "- The observed paired effects do not establish superiority, practical importance, or universal component causality. Component interactions and seed sensitivity remain unresolved.",
        "- All conclusions are conditional on numeric-only predictors, the exact Phase 5 datasets, the evaluator's synthetic masks, and its downstream models.",
        "",
        f"Reproducibility metadata: `reproducibility_metadata.json` (run time {metadata['runtime_seconds']:.1f} seconds; source hashes and full configuration are recorded there).",
    ])
    return "\n".join(lines) + "\n"


if __name__ == "__main__":
    report_path = OUTPUT_ROOT / "component_interpretation.md"
    report_path.write_text(build_interpretation())
    execution_report_path = OUTPUT_ROOT / "ablation_execution_report.md"
    execution_text = execution_report_path.read_text()
    execution_text = execution_text.replace(
        "| bayesianridge_deterministic | conditional_estimator_control | bayesianridge_deterministic |",
        "| bayesianridge_deterministic | deterministic estimator control | control arm for ExtraTrees comparison |",
    )
    marker = "\n## Supplementary component interpretation\n"
    if marker in execution_text:
        execution_text = execution_text.split(marker, 1)[0]
    execution_text += (
        marker
        + "A component-by-component narrative, including the exact flagged House Prices conditions, "
        + "is available in `component_interpretation.md`.\n"
    )
    execution_report_path.write_text(execution_text)
    metadata_path = OUTPUT_ROOT / "reproducibility_metadata.json"
    metadata = json.loads(metadata_path.read_text())
    source_files = (
        Path(__file__).resolve(),
        OUTPUT_ROOT / "raw_ablation_results.csv",
        OUTPUT_ROOT / "paired_comparisons.csv",
        OUTPUT_ROOT / "failure_records.csv",
    )
    metadata["posthoc_interpretation"] = {
        "script_sha256": hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
        "report_sha256": hashlib.sha256(report_path.read_bytes()).hexdigest(),
        "execution_report_sha256": hashlib.sha256(execution_report_path.read_bytes()).hexdigest(),
        "source_sha256": {
            str(path.relative_to(ROOT.parent)): hashlib.sha256(path.read_bytes()).hexdigest()
            for path in source_files
        },
    }
    metadata_path.write_text(json.dumps(metadata, indent=2, sort_keys=True) + "\n")
