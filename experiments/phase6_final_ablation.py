from __future__ import annotations

import argparse
import hashlib
import json
import os
import platform
import sys
import tempfile
import time
from dataclasses import asdict
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Iterable

import numpy as np
import pandas as pd
import scipy
import sklearn

ROOT = Path(__file__).resolve().parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

import downstream_evaluation as downstream
import phase6_final_replication as replication
import phase6_part2b_ablation as ablation

OUTPUT_PARENT = replication.CLOSURE_ROOT / "ablation_execution"
PILOT_PROTOCOL_PATH = replication.PROTOCOL_PATH.parent / "ablation_pilot_protocol.md"
DATASETS = replication.DATASET_NAMES
SEEDS = replication.SEEDS
MECHANISMS = replication.MECHANISMS
RATES = (0.10, 0.30, 0.50)
ALL_CONFIGS = {config.config_id: config for config in ablation.CONFIGS}
REFERENCE_CONFIG = ALL_CONFIGS["nfcp_reference"]
VARIANT_IDS = (
    "posterior_sampling_off",
    "draw_count_1",
    "single_cycle",
    "order_ascending",
    "estimator_extratrees",
    "bayesianridge_deterministic",
    "mean_noniterative_reference",
)
VARIANT_CONFIGS = tuple(ALL_CONFIGS[config_id] for config_id in VARIANT_IDS)
COMPARISONS = (
    ("posterior_sampling_off", "nfcp_reference"),
    ("draw_count_1", "nfcp_reference"),
    ("single_cycle", "nfcp_reference"),
    ("order_ascending", "nfcp_reference"),
    ("bayesianridge_deterministic", "nfcp_reference"),
    ("estimator_extratrees", "bayesianridge_deterministic"),
    ("mean_noniterative_reference", "nfcp_reference"),
)
ALL_OUTPUT_CONFIG_IDS = ("nfcp_reference", *VARIANT_IDS)
PILOT_CONDITIONS = (
    ("breast-w", "MCAR", 0.10, 13),
    ("adult", "MAR", 0.30, 13),
    ("house_prices", "MNAR", 0.50, 13),
)
METRICS = ablation.METRICS
BOOTSTRAP_REPLICATES = 10_000
RUNTIME_ESTIMATE_SECONDS = 30_127.6 * 4 * (len(RATES) / 5) * len(VARIANT_CONFIGS) / 12
PRIOR_PEAK_RSS_BYTES = 2_485_010_432


def _sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def _timestamp() -> str:
    return datetime.now(timezone.utc).isoformat()


def _key(row: dict[str, Any]) -> tuple[str, str, float, int, str, str]:
    return (
        str(row["dataset"]),
        str(row["mechanism"]),
        round(float(row["missing_rate"]), 8),
        int(row["seed"]),
        str(row["config_id"]),
        str(row["model"]),
    )


def _condition_key(row: dict[str, Any]) -> tuple[str, str, float, int]:
    return _key(row)[:4]


def planned_conditions(
    datasets: Iterable[str] = DATASETS,
    mechanisms: Iterable[str] = MECHANISMS,
    rates: Iterable[float] = RATES,
    seeds: Iterable[int] = SEEDS,
) -> list[tuple[str, str, float, int]]:
    return [
        (dataset, mechanism, float(rate), int(seed))
        for dataset in datasets
        for mechanism in mechanisms
        for rate in rates
        for seed in seeds
    ]


def validate_baseline_results(
    raw: pd.DataFrame,
    *,
    datasets: Iterable[str] = DATASETS,
    mechanisms: Iterable[str] = MECHANISMS,
    rates: Iterable[float] = RATES,
    seeds: Iterable[int] = SEEDS,
    task_by_dataset: dict[str, str] | None = None,
    methods: Iterable[str] = replication.METHODS,
    models_by_task: dict[str, Iterable[str]] | None = None,
) -> None:
    required = {
        "dataset", "task_type", "mechanism", "missing_rate", "seed",
        "method", "model", "status", "train_mask_sha256",
        "test_mask_sha256", "dataset_sha256", "train_mask_seed",
        "test_mask_seed", "imputation_seed", "downstream_seed",
    }
    if not required.issubset(raw.columns):
        raise ValueError(f"Baseline results omit columns: {sorted(required - set(raw.columns))}.")
    keys = ["dataset", "mechanism", "missing_rate", "seed", "method", "model"]
    if raw.duplicated(keys).any():
        raise ValueError("Baseline results contain duplicate experimental keys.")
    if task_by_dataset is None:
        task_by_dataset = {name: replication.DATASETS[name].task_type for name in datasets}
    if models_by_task is None:
        models_by_task = {
            "classification": replication.CLASSIFICATION_MODELS,
            "regression": replication.REGRESSION_MODELS,
        }
    expected: set[tuple[str, str, float, int, str, str]] = set()
    for dataset, mechanism, rate, seed in planned_conditions(
        datasets, mechanisms, rates, seeds
    ):
        task = task_by_dataset[dataset]
        expected.update(
            (dataset, mechanism, rate, seed, method, model)
            for method in methods
            for model in models_by_task[task]
        )
    observed = {
        (
            str(row.dataset),
            str(row.mechanism),
            round(float(row.missing_rate), 8),
            int(row.seed),
            str(row.method),
            str(row.model),
        )
        for row in raw.itertuples(index=False)
    }
    if observed != expected:
        raise ValueError(
            "Baseline result keys do not match the requested full grid: "
            f"missing={len(expected - observed)}, unexpected={len(observed - expected)}."
        )
    if not raw["status"].isin(["completed", "failed"]).all():
        raise ValueError("Baseline contains an unrecognized or unfinished result status.")
    if not raw["task_type"].isin(["classification", "regression"]).all():
        raise ValueError("Baseline contains an unsupported task type.")
    match_fields = (
        "task_type", "dataset_sha256", "train_mask_sha256",
        "test_mask_sha256", "train_mask_seed", "test_mask_seed",
        "imputation_seed", "downstream_seed",
    )
    for key, group in raw.groupby(
        ["dataset", "mechanism", "missing_rate", "seed"], dropna=False
    ):
        for field in match_fields:
            values = group[field].dropna().astype(str).unique()
            if len(values) > 1:
                raise ValueError(f"Baseline condition {key} has inconsistent {field}.")


def _read_baseline(baseline_dir: Path) -> tuple[pd.DataFrame, dict[str, Any], dict[str, Any]]:
    baseline_dir = baseline_dir.resolve()
    status_path = baseline_dir / "run_status.json"
    config_path = baseline_dir / "replication_config.json"
    raw_path = baseline_dir / "raw_replication_results.csv"
    metadata_path = baseline_dir / "replication_metadata.json"
    for path in (status_path, config_path, raw_path, metadata_path):
        if not path.is_file():
            raise FileNotFoundError(f"Required completed baseline artifact is missing: {path}.")
    status = json.loads(status_path.read_text(encoding="utf-8"))
    if status.get("status") not in {"completed", "completed_with_failures"}:
        raise ValueError(f"Baseline is not finalized: status={status.get('status')!r}.")
    config = json.loads(config_path.read_text(encoding="utf-8"))
    metadata = json.loads(metadata_path.read_text(encoding="utf-8"))
    design = config.get("design", {})
    expected_design = {
        "datasets": list(DATASETS),
        "seeds": list(SEEDS),
        "mechanisms": list(MECHANISMS),
        "rates": list(RATES),
    }
    if any(design.get(key) != value for key, value in expected_design.items()):
        raise ValueError("Baseline configuration does not match the predeclared eight-seed grid.")
    if config.get("fingerprint") != metadata.get("fingerprint"):
        raise ValueError("Baseline configuration and metadata fingerprints differ.")
    baseline_sources = config.get("source_sha256", {})
    current_sources = replication._source_hashes()
    if any(baseline_sources.get(path) != digest for path, digest in current_sources.items()):
        raise ValueError("Replication source files differ from those recorded by the baseline.")
    if metadata.get("raw_results_sha256") != _sha256(raw_path):
        raise ValueError("Baseline raw-results checksum does not match replication metadata.")
    raw = pd.read_csv(raw_path)
    validate_baseline_results(raw)
    if status.get("planned_conditions") != len(planned_conditions()):
        raise ValueError("Baseline status does not report the complete predeclared condition grid.")
    return raw, config, metadata


def _source_hashes() -> dict[str, str]:
    source_paths = (
        Path(__file__),
        Path(replication.__file__),
        Path(ablation.__file__),
        ROOT / "downstream_evaluation.py",
        ROOT / "run_real_datasets.py",
        ROOT.parent / "ml-service" / "app" / "services" / "imputation_config.py",
        replication.PROTOCOL_PATH,
        PILOT_PROTOCOL_PATH,
    )
    return {str(path.relative_to(ROOT.parent)): _sha256(path) for path in source_paths}


def _fingerprint(baseline_sha256: str) -> tuple[str, dict[str, str]]:
    source_hashes = _source_hashes()
    payload = {
        "baseline_raw_sha256": baseline_sha256,
        "protocol_sha256": _sha256(replication.PROTOCOL_PATH),
        "pilot_protocol_sha256": _sha256(PILOT_PROTOCOL_PATH),
        "source_sha256": source_hashes,
        "datasets": list(DATASETS),
        "seeds": list(SEEDS),
        "mechanisms": list(MECHANISMS),
        "rates": list(RATES),
        "reference_config": asdict(REFERENCE_CONFIG),
        "variant_configs": [asdict(config) for config in VARIANT_CONFIGS],
        "comparisons": list(COMPARISONS),
    }
    value = hashlib.sha256(
        json.dumps(payload, sort_keys=True, separators=(",", ":")).encode()
    ).hexdigest()
    return value, source_hashes


def _reference_rows(baseline: pd.DataFrame) -> pd.DataFrame:
    reference = baseline[baseline["method"] == "nfcp_mi"].copy()
    reference["task"] = reference["task_type"]
    reference["config_id"] = "nfcp_reference"
    reference["component"] = "original_nfcp_reference"
    reference["paired_reference"] = "nfcp_reference"
    reference["configuration_json"] = json.dumps(
        asdict(REFERENCE_CONFIG), sort_keys=True
    )
    return reference


def _check_configurations() -> None:
    if len(VARIANT_CONFIGS) != 7 or len(set(VARIANT_IDS)) != 7:
        raise ValueError("The approved reduced ablation set must contain seven unique variants.")
    configs = {config.config_id: config for config in VARIANT_CONFIGS}
    expected_ids = {
        "posterior_sampling_off", "draw_count_1", "single_cycle",
        "order_ascending", "estimator_extratrees",
        "bayesianridge_deterministic", "mean_noniterative_reference",
    }
    if set(configs) != expected_ids:
        raise ValueError(f"Selected configuration set changed: {sorted(configs)}.")
    reference = REFERENCE_CONFIG
    if (
        reference.estimator != "BayesianRidge"
        or reference.sample_posterior is not True
        or reference.n_imputations != 2
        or reference.max_iter != 20
        or reference.imputation_order != "random"
        or reference.imputer_kind != "iterative"
    ):
        raise ValueError("NFCP-MI reference configuration no longer matches Phase 5.")
    deterministic = configs["bayesianridge_deterministic"]
    alternative = configs["estimator_extratrees"]
    if (
        deterministic.estimator != "BayesianRidge"
        or deterministic.sample_posterior
        or deterministic.n_imputations != 1
        or alternative.estimator != "ExtraTreesRegressor"
        or alternative.sample_posterior
        or alternative.n_imputations != 1
        or deterministic.max_iter != alternative.max_iter
        or deterministic.imputation_order != alternative.imputation_order
    ):
        raise ValueError("Estimator alternatives are not matched on deterministic settings.")
    for config in VARIANT_CONFIGS:
        if config.config_id == "bayesianridge_deterministic":
            expected_reference = config.config_id
        elif config.config_id == "estimator_extratrees":
            expected_reference = "bayesianridge_deterministic"
        else:
            expected_reference = "nfcp_reference"
        if config.paired_reference != expected_reference:
            raise ValueError(
                f"Incorrect control for {config.config_id}: {config.paired_reference}."
            )


def _baseline_condition(
    baseline: pd.DataFrame, key: tuple[str, str, float, int]
) -> pd.DataFrame:
    dataset, mechanism, rate, seed = key
    condition = baseline[
        (baseline["dataset"] == dataset)
        & (baseline["mechanism"] == mechanism)
        & (baseline["missing_rate"] == rate)
        & (baseline["seed"] == seed)
        & (baseline["method"] == "nfcp_mi")
    ]
    task = replication.DATASETS[dataset].task_type
    expected_models = set(
        replication.CLASSIFICATION_MODELS
        if task == "classification"
        else replication.REGRESSION_MODELS
    )
    if set(condition["model"].astype(str)) != expected_models:
        raise ValueError(f"NFCP-MI reference model rows are incomplete for {key}.")
    return condition


def paired_comparisons(
    raw: pd.DataFrame,
    comparisons: Iterable[tuple[str, str]] = COMPARISONS,
) -> pd.DataFrame:
    rows: list[dict[str, Any]] = []
    base_keys = ["task", "dataset", "mechanism", "missing_rate", "seed", "model"]
    metrics = tuple(dict.fromkeys(metric for values in METRICS.values() for metric in values))
    for variant_id, reference_id in comparisons:
        variant = raw[raw["config_id"] == variant_id]
        reference = raw[raw["config_id"] == reference_id]
        merged = variant.merge(
            reference,
            on=base_keys,
            suffixes=("_variant", "_reference"),
            validate="one_to_one",
        )
        for _, record in merged.iterrows():
            row = {key: record[key] for key in base_keys}
            row.update({
                "config_id": variant_id,
                "reference_config_id": reference_id,
                "status_variant": record["status_variant"],
                "status_reference": record["status_reference"],
                "train_mask_sha256_variant": record["train_mask_sha256_variant"],
                "train_mask_sha256_reference": record["train_mask_sha256_reference"],
                "test_mask_sha256_variant": record["test_mask_sha256_variant"],
                "test_mask_sha256_reference": record["test_mask_sha256_reference"],
                "matched_train_mask": record["train_mask_sha256_variant"]
                == record["train_mask_sha256_reference"],
                "matched_test_mask": record["test_mask_sha256_variant"]
                == record["test_mask_sha256_reference"],
            })
            for field in (
                "dataset_sha256", "train_mask_seed", "test_mask_seed",
                "imputation_seed", "downstream_seed",
                "train_n", "test_n", "n_predictors",
            ):
                first_column, second_column = f"{field}_variant", f"{field}_reference"
                if first_column in record and second_column in record:
                    row[f"matched_{field}"] = record[first_column] == record[second_column]
            for metric in metrics:
                variant_column = f"{metric}_variant"
                reference_column = f"{metric}_reference"
                if variant_column not in record or reference_column not in record:
                    continue
                first, second = record[variant_column], record[reference_column]
                row[f"{metric}_variant"] = first
                row[f"{metric}_reference"] = second
                row[f"{metric}_difference"] = (
                    float(first) - float(second)
                    if pd.notna(first) and pd.notna(second)
                    else np.nan
                )
            rows.append(row)
    return pd.DataFrame(rows)


def validate_paired_masks(paired: pd.DataFrame) -> None:
    completed = paired[
        paired["status_variant"].eq("completed")
        & paired["status_reference"].eq("completed")
    ]
    match_columns = [
        "matched_train_mask", "matched_test_mask",
        *[column for column in completed if column.startswith("matched_") and column not in {
            "matched_train_mask", "matched_test_mask",
        }],
    ]
    if not completed.empty and not completed[match_columns].fillna(False).all().all():
        raise ValueError("A completed paired comparison has mismatched condition metadata or masks.")


def validate_checkpoint_grid(
    checkpoint: dict[tuple[str, str, float, int, str], list[dict[str, Any]]],
    expected_arms: set[tuple[str, str, float, int, str]],
) -> None:
    unexpected = set(checkpoint).difference(expected_arms)
    if unexpected:
        raise ValueError(f"Checkpoint contains arms outside the approved grid: {sorted(unexpected)[:5]}.")


def paired_effect_summary(
    paired: pd.DataFrame,
    *,
    n_bootstrap: int = BOOTSTRAP_REPLICATES,
) -> pd.DataFrame:
    if paired.empty:
        return pd.DataFrame()
    group_keys = [
        "task", "dataset", "config_id", "reference_config_id",
        "mechanism", "missing_rate", "model",
    ]
    difference_columns = [name for name in paired if name.endswith("_difference")]
    output: list[dict[str, Any]] = []
    valid_pairs = paired[
        paired["status_variant"].eq("completed")
        & paired["status_reference"].eq("completed")
        & paired["matched_train_mask"].eq(True)
        & paired["matched_test_mask"].eq(True)
    ]
    for difference_column in difference_columns:
        metric = difference_column.removesuffix("_difference")
        for group_values, group in valid_pairs.groupby(group_keys, dropna=False):
            values = pd.to_numeric(group[difference_column], errors="coerce").dropna().to_numpy(dtype=float)
            if not values.size:
                continue
            row = dict(zip(group_keys, group_values, strict=True))
            n = int(values.size)
            mean = float(values.mean())
            sample_sd = float(values.std(ddof=1)) if n > 1 else np.nan
            low = high = np.nan
            if n >= 3:
                stable_seed = int(hashlib.sha256(
                    json.dumps([*group_values, metric], default=str).encode()
                ).hexdigest()[:8], 16)
                generator = np.random.default_rng(stable_seed)
                draws = generator.choice(values, size=(n_bootstrap, n), replace=True).mean(axis=1)
                low, high = (float(item) for item in np.quantile(draws, [0.025, 0.975]))
            row.update({
                "metric": metric,
                "n_seed_repetitions": n,
                "mean_paired_difference": mean,
                "sample_sd": sample_sd,
                "median_paired_difference": float(np.median(values)),
                "minimum": float(values.min()),
                "maximum": float(values.max()),
                "paired_bootstrap_ci95_low": low,
                "paired_bootstrap_ci95_high": high,
                "cohen_dz": mean / sample_sd if n > 1 and sample_sd > 0 else np.nan,
                "interpretation_scope": "exploratory_within_dataset_seed_repetitions",
            })
            output.append(row)
    return pd.DataFrame(output)


def validate_ablation_output(
    raw: pd.DataFrame,
    conditions: Iterable[tuple[str, str, float, int]],
    expected_config_ids: Iterable[str] = ALL_OUTPUT_CONFIG_IDS,
    models_by_task: dict[str, Iterable[str]] | None = None,
) -> None:
    required = {
        "dataset", "task", "mechanism", "missing_rate", "seed",
        "config_id", "model", "status", "train_mask_sha256",
        "test_mask_sha256",
    }
    if not required.issubset(raw.columns):
        raise ValueError(f"Ablation results omit columns: {sorted(required - set(raw.columns))}.")
    keys = ["dataset", "mechanism", "missing_rate", "seed", "config_id", "model"]
    if raw.duplicated(keys).any():
        raise ValueError("Ablation results contain duplicate condition/config/model keys.")
    if models_by_task is None:
        models_by_task = {
            "classification": replication.CLASSIFICATION_MODELS,
            "regression": replication.REGRESSION_MODELS,
        }
    expected = {
        (dataset, mechanism, float(rate), int(seed), config_id, model)
        for dataset, mechanism, rate, seed in conditions
        for config_id in expected_config_ids
        for model in models_by_task[replication.DATASETS[dataset].task_type]
    }
    observed = {
        (
            str(row.dataset),
            str(row.mechanism),
            float(row.missing_rate),
            int(row.seed),
            str(row.config_id),
            str(row.model),
        )
        for row in raw.itertuples(index=False)
    }
    if observed != expected:
        raise ValueError(
            "Ablation output does not match the complete grid: "
            f"missing={len(expected - observed)}, unexpected={len(observed - expected)}."
        )
    if not raw["status"].isin(["completed", "failed"]).all():
        raise ValueError("Ablation output contains an unfinished or unknown status.")


def _atomic_csv(path: Path, frame: pd.DataFrame) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    temporary: Path | None = None
    try:
        with tempfile.NamedTemporaryFile(
            mode="w", encoding="utf-8", newline="", dir=path.parent,
            prefix=f".{path.name}.", suffix=".tmp", delete=False
        ) as stream:
            temporary = Path(stream.name)
            frame.to_csv(stream, index=False)
            stream.flush()
            os.fsync(stream.fileno())
        os.replace(temporary, path)
        directory_fd = os.open(path.parent, os.O_RDONLY)
        try:
            os.fsync(directory_fd)
        finally:
            os.close(directory_fd)
    finally:
        if temporary is not None:
            temporary.unlink(missing_ok=True)


def _atomic_json(path: Path, payload: dict[str, Any]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    temporary: Path | None = None
    try:
        with tempfile.NamedTemporaryFile(
            mode="w", encoding="utf-8", dir=path.parent,
            prefix=f".{path.name}.", suffix=".tmp", delete=False
        ) as stream:
            temporary = Path(stream.name)
            json.dump(payload, stream, indent=2, sort_keys=True, allow_nan=False)
            stream.write("\n")
            stream.flush()
            os.fsync(stream.fileno())
        os.replace(temporary, path)
    finally:
        if temporary is not None:
            temporary.unlink(missing_ok=True)


def _report(
    raw: pd.DataFrame,
    paired: pd.DataFrame,
    effects: pd.DataFrame,
    elapsed_seconds: float,
    baseline_dir: Path,
    planned_condition_count: int = 1_560,
) -> str:
    completed = int(raw["status"].eq("completed").sum())
    failed = int(raw["status"].eq("failed").sum())
    unstable = int(
        raw.get("numerical_instability_flag", pd.Series(False, index=raw.index))
        .eq(True)
        .sum()
    )
    valid_pairs = paired[
        paired["status_variant"].eq("completed")
        & paired["status_reference"].eq("completed")
    ]
    all_masks_match = bool(
        valid_pairs.empty
        or (
            valid_pairs["matched_train_mask"].all()
            and valid_pairs["matched_test_mask"].all()
        )
    )
    primary = effects[
        ((effects["task"] == "classification") & (effects["metric"] == "accuracy"))
        | ((effects["task"] == "regression") & (effects["metric"] == "rmse"))
    ] if not effects.empty else effects
    lines = [
        "# Phase 6 independent replication — reduced ablation execution",
        "",
        "## Execution status and provenance",
        f"- Ablation conditions: {raw[['dataset', 'mechanism', 'missing_rate', 'seed']].drop_duplicates().shape[0]:,}/{planned_condition_count:,} planned dataset-seed-mechanism-rate conditions.",
        f"- New variants executed: {len(VARIANT_CONFIGS)}; the NFCP-MI reference was reused from the independent eight-seed baseline.",
        f"- Result rows, including reference: {len(raw):,}; completed: {completed:,}; failed: {failed:,}; numerical-instability flags: {unstable}.",
        f"- Wall time: {elapsed_seconds:.1f} seconds ({elapsed_seconds / 3600:.2f} hours).",
        f"- Estimated incremental runtime before execution: {RUNTIME_ESTIMATE_SECONDS / 3600:.2f} hours, scaled from the prior full 12-configuration execution.",
        f"- Prior observed peak RSS for the full ablation benchmark: {PRIOR_PEAK_RSS_BYTES:,} bytes; this run records its own peak in metadata.",
        f"- Baseline source: `{baseline_dir}`; no Phase 5 or Phase 6 Part 1/2 historical results were changed.",
        f"- Completed paired rows have matched train/test mask hashes: {all_masks_match}.",
        "- Checkpoint records are fsynced by condition/configuration arm; resume is guarded by design, source, and baseline-result hashes.",
        "",
        "## Experimental grid",
        "- Datasets: all 13 Phase 5 datasets (12 classification; House Prices is the only regression dataset).",
        f"- New outer seeds: 13–20 (eight); mechanisms: MCAR, MAR, MNAR; configured rates: {', '.join(f'{rate:.0%}' for rate in RATES)}.",
        "- Every variant shares the baseline split, mask seeds, masks, and model seeds. The runner independently reconstructs masks and aborts if their hashes or dataset hashes differ from the baseline.",
        "- The split is 75/25 and stratified for classification. Preprocessing and imputer fitting use training predictors only; targets are excluded from imputer predictors.",
        "- Imputation draws are nested inside each seed-level condition and are not treated as independent experimental replicates.",
        "",
        "## Configurations and controls",
        "| configuration | setting | comparison |",
        "|---|---|---|",
        "| NFCP-MI reference (reused) | BayesianRidge, posterior sampling on, random order, max_iter=20, two draws | independent replication NFCP-MI rows |",
        "| posterior_sampling_off | BayesianRidge, posterior sampling off, two draws | NFCP-MI reference |",
        "| draw_count_1 | BayesianRidge, posterior sampling on, one draw | NFCP-MI reference |",
        "| single_cycle | BayesianRidge, posterior sampling on, max_iter=1, two draws | NFCP-MI reference |",
        "| order_ascending | BayesianRidge, posterior sampling on, ascending order, two draws | NFCP-MI reference |",
        "| bayesianridge_deterministic | BayesianRidge, posterior sampling off, one draw | NFCP-MI reference and estimator control |",
        "| estimator_extratrees | ExtraTreesRegressor, posterior sampling off, one draw | BayesianRidge deterministic control |",
        "| mean_noniterative_reference | simple mean imputation, one output | NFCP-MI reference; broader method-family comparison |",
        "",
        "## Results and interpretation",
        "- `statistical_summary.csv` reports mean, sample SD, median, and range per dataset, mechanism, rate, model, metric, and configuration.",
        "- `paired_comparisons.csv` contains seed-matched differences; `component_effect_summary.csv` contains within-dataset paired summaries, percentile bootstrap intervals over up to eight valid seed repetitions, and Cohen's dz where defined.",
        "- No p-values or significance claims are reported. The comparisons are exploratory, span several components and conditions, and are not a confirmatory multiplicity-controlled family.",
        "- The bootstrap intervals are descriptive and small-sample-sensitive; they do not establish population-level superiority or equivalence.",
        "- The ExtraTrees comparison changes the conditional estimator relative to a BayesianRidge deterministic control; it is not compared with posterior-sampling ExtraTrees because that estimator does not provide the predictive standard deviation required by IterativeImputer.",
        "- Mean imputation is a non-iterative method-family reference, not a pure one-component causal ablation. A one-cycle iterative method is not the same as a fully non-iterative imputer.",
        "- Complete-data is not part of this ablation; it remains a no-synthetic-mask reference, not an imputation method.",
        "",
        "### Component-level direction counts",
        "Counts below compare each stratum's seed-mean paired difference; strata are not pooled into independent observations. Accuracy improvement is positive; RMSE improvement is negative.",
    ]
    if primary.empty:
        lines.append("- No completed paired component summaries were available.")
    else:
        for (task, config_id), group in primary.groupby(["task", "config_id"], sort=True):
            deltas = pd.to_numeric(group["mean_paired_difference"], errors="coerce").dropna()
            better = int((deltas > 0).sum()) if task == "classification" else int((deltas < 0).sum())
            worse = int((deltas < 0).sum()) if task == "classification" else int((deltas > 0).sum())
            ties = int((deltas == 0).sum())
            metric = "accuracy" if task == "classification" else "RMSE"
            lines.append(
                f"- {config_id} — {task}/{metric}: favorable in {better}/{len(deltas)} "
                f"strata, unfavorable in {worse}, tied in {ties}; "
                f"median stratum mean difference {deltas.median():.6g}."
            )
    failed = raw[raw["status"].ne("completed")]
    if failed.empty:
        lines.extend(["", "### Failures and instability", "- No execution failures were recorded."])
    else:
        grouped_failures = (
            failed.groupby(["config_id", "dataset", "failure_reason"], dropna=False)
            .size()
            .reset_index(name="model_rows")
        )
        lines.extend(["", "### Failures and instability", "| configuration | dataset | failure reason | model rows |", "|---|---|---|---:|"])
        for _, failure in grouped_failures.iterrows():
            lines.append(
                f"| {failure['config_id']} | {failure['dataset']} | "
                f"{failure['failure_reason']} | {int(failure['model_rows'])} |"
            )
        lines.append("Individual condition keys and numerical-instability flags are in `failure_records.csv`.")
    lines.extend([
        "",
        "## Prespecified scope omissions",
        "- The approved rate grid is 0.10, 0.30, and 0.50; 0.20 and 0.40 are omitted in both the reduced baseline and its matched ablations.",
        "- The reduced design omits `draw_count_5`, `draw_count_20`, `max_iter_5`, and `max_iter_40`. Therefore it does not complete the draw-count dose-response or iteration-budget sensitivity analyses.",
        "- All datasets, eight seeds, three mechanisms, the three approved rates, and downstream models remain in scope; no condition was silently dropped.",
        "- Dataset-level differences and seed variability remain distinguishable in the CSV outputs. Regression evidence is conditional on the single House Prices dataset.",
        "",
        "## Limitations",
        "- Each fixed dataset/mechanism/rate/model contrast has at most eight outer seed repetitions; intervals are exploratory and no formal inferential claims are made.",
        "- The ablation only assesses downstream prediction under the benchmark's numeric-only, synthetic missingness protocol; it does not directly measure imputation accuracy or uncertainty calibration.",
        "- The simulator's MCAR/MAR/MNAR constructions do not represent every real-world missingness process.",
        "- The reference uses two imputation draws, which do not establish calibrated uncertainty.",
        "",
        "Reproducibility inputs, configuration and source hashes are in `reproducibility_metadata.json`. Component-level results can be reproduced from the raw rows and the runner script.",
    ])
    return "\n".join(lines) + "\n"


def _write_outputs(
    run_dir: Path,
    raw: pd.DataFrame,
    elapsed_seconds: float,
    baseline_dir: Path,
    baseline_raw_sha256: str,
    fingerprint: str,
    source_hashes: dict[str, str],
) -> None:
    conditions = planned_conditions()
    validate_ablation_output(raw, conditions)
    paired = paired_comparisons(raw)
    validate_paired_masks(paired)
    effects = paired_effect_summary(paired)
    summaries = ablation.summarize_results(raw)
    failures = raw[
        raw["status"].ne("completed")
        | raw.get("numerical_instability_flag", pd.Series(False, index=raw.index)).eq(True)
    ].copy()
    outputs = {
        "raw_ablation_results.csv": raw,
        "ablation_summary.csv": summaries,
        "paired_comparisons.csv": paired,
        "component_effect_summary.csv": effects,
        "failure_records.csv": failures,
    }
    for name, frame in outputs.items():
        _atomic_csv(run_dir / name, frame)
    report = _report(raw, paired, effects, elapsed_seconds, baseline_dir)
    (run_dir / "ablation_execution_report.md").write_text(report, encoding="utf-8")
    run_config = json.loads((run_dir / "ablation_config.json").read_text(encoding="utf-8"))
    metadata = {
        "phase": "Phase 6 independent replication reduced ablation",
        "status": "completed" if failures.empty else "completed_with_failures",
        "created_at_utc": _timestamp(),
        "completed_at_utc": _timestamp(),
        "run_directory": str(run_dir),
        "baseline_directory": str(baseline_dir),
        "baseline_raw_results_sha256": baseline_raw_sha256,
        "pilot_directory": run_config["pilot_directory"],
        "pilot_metadata_sha256": run_config["pilot_metadata_sha256"],
        "pilot_runtime_estimate": run_config["pilot_runtime_estimate"],
        "design_fingerprint": fingerprint,
        "source_sha256": source_hashes,
        "protocol_sha256": _sha256(replication.PROTOCOL_PATH),
        "pilot_protocol_sha256": _sha256(PILOT_PROTOCOL_PATH),
        "datasets": list(DATASETS),
        "seeds": list(SEEDS),
        "mechanisms": list(MECHANISMS),
        "missing_rates": list(RATES),
        "reference_config": asdict(REFERENCE_CONFIG),
        "variant_configs": [asdict(config) for config in VARIANT_CONFIGS],
        "comparison_pairs": [list(pair) for pair in COMPARISONS],
        "planned_conditions": len(conditions),
        "planned_variant_arms": len(conditions) * len(VARIANT_CONFIGS),
        "raw_rows": len(raw),
        "completed_rows": int(raw["status"].eq("completed").sum()),
        "failed_rows": int(raw["status"].eq("failed").sum()),
        "runtime_seconds": elapsed_seconds,
        "runtime_estimate_seconds_before_run": RUNTIME_ESTIMATE_SECONDS,
        "prior_full_ablation_peak_rss_bytes": PRIOR_PEAK_RSS_BYTES,
        "observed_peak_rss_bytes": int(raw["process_peak_rss_bytes"].max()),
        "software_versions": {
            "python": platform.python_version(),
            "numpy": np.__version__,
            "pandas": pd.__version__,
            "scipy": scipy.__version__,
            "scikit_learn": sklearn.__version__,
        },
        "bootstrap": {
            "method": "paired percentile bootstrap over outer seed differences",
            "replicates": BOOTSTRAP_REPLICATES,
            "minimum_n": 3,
            "purpose": "exploratory descriptive intervals; not confirmatory inference",
        },
        "files_sha256": {
            name: _sha256(run_dir / name)
            for name in (*outputs, "ablation_execution_report.md")
        },
    }
    _atomic_json(run_dir / "reproducibility_metadata.json", metadata)
    _atomic_json(
        run_dir / "run_status.json",
        {
            "status": metadata["status"],
            "planned_conditions": len(conditions),
            "planned_variant_arms": len(conditions) * len(VARIANT_CONFIGS),
            "result_rows": len(raw),
            "completed_rows": metadata["completed_rows"],
            "failed_rows": metadata["failed_rows"],
            "completed_at_utc": metadata["completed_at_utc"],
        },
    )


def _pilot_reproducibility(
    first_rows: list[dict[str, Any]],
    repeated_rows: list[dict[str, Any]],
) -> pd.DataFrame:
    key_fields = [
        "dataset", "mechanism", "missing_rate", "seed", "config_id", "model",
    ]
    first = {tuple(row[field] for field in key_fields): row for row in first_rows}
    repeated = {tuple(row[field] for field in key_fields): row for row in repeated_rows}
    if set(first) != set(repeated):
        raise ValueError("Pilot repeat produced a different configuration/model key set.")
    records = []
    for key in sorted(first):
        left, right = first[key], repeated[key]
        metadata_fields = (
            "dataset_sha256", "train_mask_sha256", "test_mask_sha256",
            "train_mask_seed", "test_mask_seed", "imputation_seed", "downstream_seed",
        )
        metadata_equal = all(left.get(field) == right.get(field) for field in metadata_fields)
        status_equal = left.get("status") == right.get("status")
        differences = []
        for metric in METRICS[str(left["task"])]:
            left_value = pd.to_numeric(pd.Series([left.get(metric)]), errors="coerce").iloc[0]
            right_value = pd.to_numeric(pd.Series([right.get(metric)]), errors="coerce").iloc[0]
            if not np.isclose(left_value, right_value, rtol=1e-10, atol=1e-12, equal_nan=True):
                differences.append(abs(float(left_value) - float(right_value)))
        records.append({
            **dict(zip(key_fields, key, strict=True)),
            "metadata_reproducible": metadata_equal,
            "status_reproducible": status_equal,
            "metrics_reproducible": not differences,
            "reproducible": metadata_equal and status_equal and not differences,
            "max_abs_metric_difference": max(differences, default=0.0),
        })
    return pd.DataFrame(records)


def _pilot_estimate(
    condition_timings: list[dict[str, Any]],
) -> dict[str, Any]:
    task_counts = {
        "classification": sum(
            replication.DATASETS[name].task_type == "classification"
            for name in DATASETS
        ) * len(MECHANISMS) * len(RATES) * len(SEEDS),
        "regression": sum(
            replication.DATASETS[name].task_type == "regression"
            for name in DATASETS
        ) * len(MECHANISMS) * len(RATES) * len(SEEDS),
    }
    estimates: dict[str, Any] = {}
    total_mean = 0.0
    total_high = 0.0
    for task, count in task_counts.items():
        samples = [
            float(record["elapsed_seconds"])
            for record in condition_timings
            if record["task"] == task and not record["is_reproducibility_repeat"]
        ]
        if not samples:
            raise ValueError(f"Pilot did not include a {task} condition.")
        average = float(np.mean(samples))
        high = max(samples)
        estimates[task] = {
            "sample_condition_seconds": samples,
            "pilot_condition_count": len(samples),
            "planned_condition_count": count,
            "mean_scaled_seconds": average * count,
            "maximum_scaled_seconds": high * count,
        }
        total_mean += average * count
        total_high += high * count
    estimates["total"] = {
        "mean_scaled_seconds": total_mean,
        "maximum_scaled_seconds": total_high,
        "historical_throughput_estimate_seconds": RUNTIME_ESTIMATE_SECONDS,
        "caveat": (
            "Exploratory scale-up from three selected conditions; dataset sizes and "
            "model runtimes vary, so these are planning estimates, not guarantees."
        ),
    }
    return estimates


def _pilot_report(
    config: dict[str, Any],
    metadata: dict[str, Any],
    raw: pd.DataFrame,
    paired: pd.DataFrame,
    reproducibility: pd.DataFrame,
) -> str:
    failed_rows = raw[raw["status"].eq("failed")]
    instability_mask = raw.get(
        "numerical_instability_flag", pd.Series(False, index=raw.index)
    ).eq(True)
    unstable_rows = raw[instability_mask]
    lines = [
        "# Phase 6 reduced ablation pilot",
        "",
        "## Pilot design and reproducibility",
        f"- Unique pilot conditions: {len(PILOT_CONDITIONS)}; condition executions including the repeated reproducibility check: {len(metadata['condition_timings'])}.",
        f"- Variant configurations: {len(VARIANT_CONFIGS)}; one additional NFCP-MI reference per condition was reused from the finalized baseline.",
        f"- Variant/model result rows in the primary pilot table: {int(raw['config_id'].ne('nfcp_reference').sum())}; paired comparison rows: {len(paired)}.",
        f"- Reproducibility checks passed: {int(reproducibility['reproducible'].sum())}/{len(reproducibility)}.",
        f"- Execution failures: {len(failed_rows)}; numerical-instability flagged arms: {len(unstable_rows)} (see `pilot_failure_records.csv`).",
        f"- Baseline source: `{config['baseline_directory']}`; baseline raw SHA-256: `{config['baseline_raw_results_sha256']}`.",
        "- Pilot-only repeated runs are stored separately and are not counted as independent experimental replications or added to the full-grid results.",
        "",
        "## Conditions and configuration",
        "| dataset | mechanism | rate | seed | task |",
        "|---|---|---:|---:|---|",
    ]
    for record in config["condition_timings"]:
        if record["is_reproducibility_repeat"]:
            continue
        lines.append(
            f"| {record['dataset']} | {record['mechanism']} | "
            f"{record['missing_rate']:.0%} | {record['seed']} | {record['task']} |"
        )
    lines.extend([
        "",
        "The pilot covers a small and a larger classification dataset and the sole regression dataset. The three unique conditions span MCAR, MAR, and MNAR at 10%, 30%, and 50%, all at seed 13. It is a runtime/reproducibility pilot, not part of confirmatory inference.",
        "",
        "## Runtime and resource estimate",
        f"- Pilot wall time, including the repeated condition: {metadata['runtime_seconds']:.1f} seconds ({metadata['runtime_seconds'] / 3600:.2f} hours).",
        f"- Peak process RSS observed in pilot result rows: {metadata['observed_peak_rss_bytes']:,} bytes.",
        f"- Minimum recorded free disk in pilot result rows: {metadata['minimum_free_disk_bytes']:,} bytes.",
        f"- Historical execution-based estimate for the approved full grid: {RUNTIME_ESTIMATE_SECONDS:.1f} seconds ({RUNTIME_ESTIMATE_SECONDS / 3600:.2f} hours).",
        f"- Pilot task-stratified mean-scaled estimate: {metadata['runtime_estimate']['total']['mean_scaled_seconds']:.1f} seconds ({metadata['runtime_estimate']['total']['mean_scaled_seconds'] / 3600:.2f} hours).",
        f"- Pilot task-stratified high-scaled estimate: {metadata['runtime_estimate']['total']['maximum_scaled_seconds']:.1f} seconds ({metadata['runtime_estimate']['total']['maximum_scaled_seconds'] / 3600:.2f} hours).",
        f"- Estimate caveat: {metadata['runtime_estimate']['total']['caveat']}",
        "",
        "## Failures and numerical-instability flags",
    ])
    for row in failed_rows.itertuples(index=False):
        lines.append(
            f"- Execution failure: {row.dataset}/{row.mechanism}/{row.missing_rate:.0%}, "
            f"{row.config_id}/{row.model}: {row.failure_reason}."
        )
    for row in unstable_rows.itertuples(index=False):
        metrics = []
        for metric in ("rmse", "mae", "r2", "accuracy", "roc_auc"):
            value = getattr(row, metric, np.nan)
            if pd.notna(value):
                metrics.append(f"{metric.upper()}={float(value):.6g}")
        lines.append(
            f"- Numerical-instability flag: {row.dataset}/{row.mechanism}/"
            f"{row.missing_rate:.0%}, {row.config_id}/{row.model}; "
            f"status={row.status}; {', '.join(metrics) or 'no finite primary metric'}."
        )
    if failed_rows.empty and unstable_rows.empty:
        lines.append("- No execution failures or numerical-instability flags were recorded.")
    lines.extend([
        "",
        "## Interpretation",
        "- Runtime estimates do not change the approved grid or method configurations. No ablation scope reduction is made by this pilot.",
        "- The three-condition pilot cannot establish method effects, population-level performance, or generalize runtime to all datasets.",
        "- The full runner independently verifies the same train/test masks and dataset hashes against the baseline before each paired arm.",
        "- Output checksums and software/source provenance are in `pilot_metadata.json`.",
    ])
    if not reproducibility["reproducible"].all():
        lines.extend(["", "## Reproducibility failure", "- At least one repeated arm did not reproduce its mask, status, or metric values; the full ablation must not start until this discrepancy is resolved."])
    return "\n".join(lines) + "\n"


def run_pilot(
    baseline_dir: Path,
    *,
    output_dir: Path | None = None,
) -> Path:
    _check_configurations()
    baseline_dir = baseline_dir.resolve()
    baseline_raw, baseline_config, baseline_metadata = _read_baseline(baseline_dir)
    baseline_raw_path = baseline_dir / "raw_replication_results.csv"
    baseline_sha256 = _sha256(baseline_raw_path)
    fingerprint, source_hashes = _fingerprint(baseline_sha256)
    if output_dir is None:
        OUTPUT_PARENT.mkdir(parents=True, exist_ok=True)
        output_dir = OUTPUT_PARENT / f"ablation_pilot_{datetime.now(timezone.utc).strftime('%Y%m%dT%H%M%SZ')}"
    output_dir = output_dir.resolve()
    output_dir.mkdir(parents=True, exist_ok=False)

    cache_dir = replication.prepare_isolated_cache()
    reference = _reference_rows(baseline_raw)
    reference = reference[
        reference.apply(lambda row: _condition_key(row.to_dict()) in set(PILOT_CONDITIONS), axis=1)
    ].copy()
    for key in PILOT_CONDITIONS:
        condition_reference = reference[
            (reference["dataset"] == key[0])
            & (reference["mechanism"] == key[1])
            & (reference["missing_rate"] == key[2])
            & (reference["seed"] == key[3])
        ]
        if condition_reference.empty or not condition_reference["status"].eq("completed").all():
            raise ValueError(f"Pilot requires completed baseline NFCP-MI reference rows for {key}.")

    old_configs = ablation.CONFIGS
    old_output_root = ablation.OUTPUT_ROOT
    old_cache_dir = downstream.CACHE_DIR
    old_historical_results = ablation._historical_results
    old_fingerprint = ablation._run_fingerprint
    variant_rows: list[dict[str, Any]] = []
    repeated_rows: list[dict[str, Any]] = []
    condition_timings: list[dict[str, Any]] = []
    started = time.perf_counter()
    try:
        ablation.CONFIGS = VARIANT_CONFIGS
        ablation.OUTPUT_ROOT = output_dir
        downstream.CACHE_DIR = cache_dir
        ablation._historical_results = lambda task: baseline_raw[
            baseline_raw["task_type"] == task
        ].copy()
        ablation._run_fingerprint = lambda: fingerprint

        for index, key in enumerate(PILOT_CONDITIONS):
            dataset, mechanism_name, rate, seed = key
            task = replication.DATASETS[dataset].task_type
            condition_started = time.perf_counter()
            condition = ablation._prepare_condition(
                dataset, task, mechanism_name, rate, seed
            )
            arm_rows = [
                row
                for config in VARIANT_CONFIGS
                for row in ablation._run_arm(condition, config)
            ]
            variant_rows.extend(arm_rows)
            condition_timings.append({
                "dataset": dataset, "mechanism": mechanism_name,
                "missing_rate": rate, "seed": seed, "task": task,
                "is_reproducibility_repeat": False,
                "elapsed_seconds": time.perf_counter() - condition_started,
            })
            if index == 0:
                repeat_started = time.perf_counter()
                repeat_condition = ablation._prepare_condition(
                    dataset, task, mechanism_name, rate, seed
                )
                repeated_rows.extend(
                    row
                    for config in VARIANT_CONFIGS
                    for row in ablation._run_arm(repeat_condition, config)
                )
                condition_timings.append({
                    "dataset": dataset, "mechanism": mechanism_name,
                    "missing_rate": rate, "seed": seed, "task": task,
                    "is_reproducibility_repeat": True,
                    "elapsed_seconds": time.perf_counter() - repeat_started,
                })
    finally:
        ablation.CONFIGS = old_configs
        ablation.OUTPUT_ROOT = old_output_root
        downstream.CACHE_DIR = old_cache_dir
        ablation._historical_results = old_historical_results
        ablation._run_fingerprint = old_fingerprint

    raw = pd.concat([reference, pd.DataFrame(variant_rows)], ignore_index=True, sort=False)
    validate_ablation_output(raw, PILOT_CONDITIONS)
    paired = paired_comparisons(raw)
    validate_paired_masks(paired)
    reproducibility = _pilot_reproducibility(variant_rows[:len(VARIANT_CONFIGS) * len(replication.CLASSIFICATION_MODELS)],
                                             repeated_rows)
    if not reproducibility["reproducible"].all():
        raise ValueError("Reduced ablation pilot failed its repeated-run reproducibility check.")
    repeat_frame = pd.DataFrame(repeated_rows)
    failures = raw[
        raw["status"].ne("completed")
        | raw.get("numerical_instability_flag", pd.Series(False, index=raw.index)).eq(True)
    ].copy()
    elapsed = time.perf_counter() - started
    runtime_estimate = _pilot_estimate(condition_timings)
    frames = {
        "pilot_raw_ablation_results.csv": raw,
        "pilot_paired_comparisons.csv": paired,
        "pilot_repeat_results.csv": repeat_frame,
        "pilot_reproducibility_check.csv": reproducibility,
        "pilot_failure_records.csv": failures,
        "pilot_condition_timings.csv": pd.DataFrame(condition_timings),
    }
    for filename, frame in frames.items():
        _atomic_csv(output_dir / filename, frame)
    config = {
        "phase": "Phase 6 reduced ablation pilot",
        "baseline_directory": str(baseline_dir),
        "baseline_raw_results_sha256": baseline_sha256,
        "baseline_design_fingerprint": baseline_metadata["fingerprint"],
        "design_fingerprint": fingerprint,
        "source_sha256": source_hashes,
        "protocol_sha256": _sha256(replication.PROTOCOL_PATH),
        "pilot_protocol_sha256": _sha256(PILOT_PROTOCOL_PATH),
        "pilot_conditions": [list(key) for key in PILOT_CONDITIONS],
        "condition_timings": condition_timings,
        "variant_configs": [asdict(config) for config in VARIANT_CONFIGS],
        "comparisons": [list(pair) for pair in COMPARISONS],
        "created_at_utc": _timestamp(),
    }
    _atomic_json(output_dir / "pilot_config.json", config)
    report_metadata = {
        "condition_timings": condition_timings,
        "status": "completed" if failures.empty else "completed_with_failures",
        "runtime_seconds": elapsed,
        "observed_peak_rss_bytes": int(
            pd.to_numeric(raw["process_peak_rss_bytes"], errors="coerce").max()
        ),
        "minimum_free_disk_bytes": int(
            pd.to_numeric(raw["disk_free_bytes"], errors="coerce").min()
        ),
        "runtime_estimate": runtime_estimate,
    }
    reproducibility_verified = bool(reproducibility["reproducible"].all())
    if not reproducibility_verified:
        report_metadata["status"] = "reproducibility_failed"
    report = _pilot_report(config, report_metadata, raw, paired, reproducibility)
    (output_dir / "pilot_report.md").write_text(report, encoding="utf-8")
    file_hashes = {
        filename: _sha256(output_dir / filename)
        for filename in (*frames, "pilot_config.json", "pilot_report.md")
    }
    metadata = {
        **report_metadata,
        "phase": "Phase 6 reduced ablation pilot",
        "created_at_utc": config["created_at_utc"],
        "completed_at_utc": _timestamp(),
        "run_directory": str(output_dir),
        "baseline_directory": str(baseline_dir),
        "baseline_raw_results_sha256": baseline_sha256,
        "design_fingerprint": fingerprint,
        "source_sha256": source_hashes,
        "protocol_sha256": config["protocol_sha256"],
        "pilot_protocol_sha256": config["pilot_protocol_sha256"],
        "pilot_conditions": [list(key) for key in PILOT_CONDITIONS],
        "variant_ids": list(VARIANT_IDS),
        "planned_variant_arms": len(PILOT_CONDITIONS) * len(VARIANT_CONFIGS),
        "raw_rows": len(raw),
        "completed_rows": int(raw["status"].eq("completed").sum()),
        "failed_rows": int(raw["status"].eq("failed").sum()),
        "reproducibility_verified": reproducibility_verified,
        "reproducibility_rows": len(reproducibility),
        "software_versions": {
            "python": platform.python_version(),
            "numpy": np.__version__,
            "pandas": pd.__version__,
            "scipy": scipy.__version__,
            "scikit_learn": sklearn.__version__,
        },
        "files_sha256": file_hashes,
    }
    _atomic_json(output_dir / "pilot_metadata.json", metadata)
    return output_dir


def _validate_pilot(
    pilot_dir: Path,
    baseline_raw_sha256: str,
    fingerprint: str,
    source_hashes: dict[str, str],
) -> dict[str, Any]:
    pilot_dir = pilot_dir.resolve()
    required = (
        "pilot_config.json", "pilot_metadata.json",
        "pilot_raw_ablation_results.csv", "pilot_reproducibility_check.csv",
    )
    for name in required:
        if not (pilot_dir / name).is_file():
            raise FileNotFoundError(f"Required reduced-ablation pilot artifact is missing: {pilot_dir / name}.")
    config = json.loads((pilot_dir / "pilot_config.json").read_text(encoding="utf-8"))
    metadata = json.loads((pilot_dir / "pilot_metadata.json").read_text(encoding="utf-8"))
    if (
        metadata.get("status") not in {"completed", "completed_with_failures"}
        or metadata.get("reproducibility_verified") is not True
        or config.get("baseline_raw_results_sha256") != baseline_raw_sha256
        or metadata.get("baseline_raw_results_sha256") != baseline_raw_sha256
        or config.get("design_fingerprint") != fingerprint
        or metadata.get("design_fingerprint") != fingerprint
        or config.get("source_sha256") != source_hashes
        or metadata.get("source_sha256") != source_hashes
        or config.get("pilot_protocol_sha256") != _sha256(PILOT_PROTOCOL_PATH)
        or metadata.get("pilot_protocol_sha256") != _sha256(PILOT_PROTOCOL_PATH)
        or config.get("pilot_conditions") != [list(key) for key in PILOT_CONDITIONS]
    ):
        raise ValueError("Pilot status, reproducibility, baseline, or source fingerprint is invalid.")
    for name, digest in metadata.get("files_sha256", {}).items():
        if _sha256(pilot_dir / name) != digest:
            raise ValueError(f"Pilot artifact checksum mismatch: {name}.")
    raw = pd.read_csv(pilot_dir / "pilot_raw_ablation_results.csv")
    validate_ablation_output(raw, PILOT_CONDITIONS)
    repeated = pd.read_csv(pilot_dir / "pilot_reproducibility_check.csv")
    if repeated.empty or not repeated["reproducible"].all():
        raise ValueError("Pilot repeat does not confirm reproducibility.")
    return metadata


def execute(
    baseline_dir: Path,
    *,
    pilot_dir: Path,
    resume_dir: Path | None = None,
) -> Path:
    _check_configurations()
    baseline_dir = baseline_dir.resolve()
    baseline_raw, baseline_config, baseline_metadata = _read_baseline(baseline_dir)
    baseline_raw_path = baseline_dir / "raw_replication_results.csv"
    baseline_raw_sha256 = _sha256(baseline_raw_path)
    fingerprint, source_hashes = _fingerprint(baseline_raw_sha256)
    pilot_metadata = _validate_pilot(
        pilot_dir, baseline_raw_sha256, fingerprint, source_hashes
    )
    if resume_dir is None:
        OUTPUT_PARENT.mkdir(parents=True, exist_ok=True)
        run_dir = OUTPUT_PARENT / f"ablation_execution_{datetime.now(timezone.utc).strftime('%Y%m%dT%H%M%SZ')}"
        run_dir.mkdir(parents=True, exist_ok=False)
    else:
        run_dir = resume_dir.resolve()
        if run_dir.parent != OUTPUT_PARENT.resolve():
            raise ValueError("Resume directory must be a direct child of the Phase 6 ablation output directory.")
        config_path = run_dir / "ablation_config.json"
        if not config_path.is_file():
            raise FileNotFoundError(f"Cannot resume without {config_path}.")
        saved = json.loads(config_path.read_text(encoding="utf-8"))
        if saved.get("design_fingerprint") != fingerprint:
            raise ValueError("Resume fingerprint differs from the baseline or approved ablation design.")
        if (run_dir / "reproducibility_metadata.json").exists():
            raise ValueError("This ablation run is already finalized; start a new output directory.")

    cache_dir = replication.prepare_isolated_cache()
    baseline_reference = _reference_rows(baseline_raw)
    config_payload = {
        "phase": "Phase 6 independent replication reduced ablation",
        "design_fingerprint": fingerprint,
        "baseline_directory": str(baseline_dir),
        "baseline_raw_results_sha256": baseline_raw_sha256,
        "pilot_directory": str(pilot_dir.resolve()),
        "pilot_metadata_sha256": _sha256(Path(pilot_dir).resolve() / "pilot_metadata.json"),
        "pilot_runtime_estimate": pilot_metadata["runtime_estimate"],
        "baseline_design_fingerprint": baseline_metadata.get("fingerprint"),
        "baseline_seeds": baseline_config.get("design", {}).get("seeds"),
        "datasets": list(DATASETS),
        "seeds": list(SEEDS),
        "mechanisms": list(MECHANISMS),
        "missing_rates": list(RATES),
        "reference_config": asdict(REFERENCE_CONFIG),
        "variant_configs": [asdict(config) for config in VARIANT_CONFIGS],
        "comparison_pairs": [list(pair) for pair in COMPARISONS],
        "source_sha256": source_hashes,
        "protocol_sha256": _sha256(replication.PROTOCOL_PATH),
        "pilot_protocol_sha256": _sha256(PILOT_PROTOCOL_PATH),
        "dataset_cache_root": str(replication.CACHE_ROOT),
        "created_at_utc": _timestamp(),
    }
    if resume_dir is None:
        _atomic_json(run_dir / "ablation_config.json", config_payload)

    expected_conditions = planned_conditions()
    expected_arms = {
        (dataset, mechanism, rate, seed, config.config_id)
        for dataset, mechanism, rate, seed in expected_conditions
        for config in VARIANT_CONFIGS
    }
    checkpoint_path = run_dir / "full_grid_checkpoint.jsonl"
    restored = ablation._load_checkpoint(checkpoint_path, fingerprint)
    validate_checkpoint_grid(restored, expected_arms)
    if any(
        str(row.get("failure_reason", "")).startswith("condition_setup_failed:")
        for rows in restored.values()
        for row in rows
    ):
        raise ValueError(
            "Cannot safely resume a checkpoint containing condition-setup failures; "
            "start a new run directory after resolving the setup error."
        )

    old_configs = ablation.CONFIGS
    old_output_root = ablation.OUTPUT_ROOT
    old_cache_dir = downstream.CACHE_DIR
    old_historical_results = ablation._historical_results
    old_fingerprint = ablation._run_fingerprint
    try:
        ablation.CONFIGS = VARIANT_CONFIGS
        ablation.OUTPUT_ROOT = run_dir
        downstream.CACHE_DIR = cache_dir
        ablation._historical_results = lambda task: baseline_raw[
            baseline_raw["task_type"] == task
        ].copy()
        ablation._run_fingerprint = lambda: fingerprint
        started = time.perf_counter()
        _atomic_json(
            run_dir / "run_status.json",
            {
                "status": "in_progress",
                "planned_conditions": len(expected_conditions),
                "planned_variant_arms": len(expected_arms),
                "restored_arms": len(restored),
                "started_at_utc": _timestamp(),
            },
        )
        variants, elapsed = ablation.run_experiments(
            pilot=False,
            datasets=list(DATASETS),
            mechanisms=list(MECHANISMS),
            rates=list(RATES),
            seeds=list(SEEDS),
        )
        if not np.isfinite(elapsed) or elapsed <= 0:
            raise ValueError("Ablation runner returned an invalid elapsed time.")
        raw = pd.concat(
            [baseline_reference, variants],
            ignore_index=True,
            sort=False,
        )
        validate_ablation_output(raw, expected_conditions)
        _write_outputs(
            run_dir,
            raw,
            elapsed,
            baseline_dir,
            baseline_raw_sha256,
            fingerprint,
            source_hashes,
        )
    finally:
        ablation.CONFIGS = old_configs
        ablation.OUTPUT_ROOT = old_output_root
        downstream.CACHE_DIR = old_cache_dir
        ablation._historical_results = old_historical_results
        ablation._run_fingerprint = old_fingerprint
    print(
        f"run_dir={run_dir} conditions={len(expected_conditions)} "
        f"variants={len(VARIANT_CONFIGS)} rows={len(raw)} elapsed_seconds={elapsed:.1f}",
        flush=True,
    )
    return run_dir


def main() -> None:
    parser = argparse.ArgumentParser(description="Run the approved Phase 6 reduced ablation grid.")
    parser.add_argument("--baseline-dir", type=Path, required=True)
    parser.add_argument("--pilot", action="store_true")
    parser.add_argument("--pilot-dir", type=Path)
    parser.add_argument("--resume-dir", type=Path)
    args = parser.parse_args()
    if args.pilot:
        if args.pilot_dir is not None or args.resume_dir is not None:
            raise ValueError("--pilot cannot be combined with --pilot-dir or --resume-dir.")
        print(run_pilot(args.baseline_dir), flush=True)
        return
    if args.pilot_dir is None:
        raise ValueError("A reproducible --pilot-dir is required before the full ablation grid.")
    execute(args.baseline_dir, pilot_dir=args.pilot_dir, resume_dir=args.resume_dir)


if __name__ == "__main__":
    main()
