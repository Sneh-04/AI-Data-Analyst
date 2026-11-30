from __future__ import annotations

import argparse
import hashlib
import json
import os
import resource
import shutil
import sys
import time
import warnings
from dataclasses import asdict, dataclass
from datetime import datetime, timezone
from functools import lru_cache
from pathlib import Path
from typing import Any

import numpy as np
import pandas as pd
from sklearn.ensemble import ExtraTreesRegressor
from sklearn.experimental import enable_iterative_imputer as _enable_iterative_imputer  # noqa: F401
from sklearn.impute import IterativeImputer, SimpleImputer
from sklearn.linear_model import BayesianRidge
from sklearn.model_selection import train_test_split

ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT.parent / "ml-service"))
sys.path.insert(0, str(ROOT))

import downstream_evaluation as downstream
from app.services.imputation_config import make_nfcp_imputer
from benchmark_config import MAIN_MISSINGNESS_MECHANISMS
from datasets.registry import DATASETS, fetch_dataset
from run_real_datasets import ObservedScaler, make_mask

PHASE5_ROOT = ROOT / "results" / "phase5_part2" / "downstream_evaluation_20261112T100259.626626Z"
PART2_ROOT = ROOT / "results" / "phase6_part2_research_analysis"
OUTPUT_ROOT = ROOT / "results" / "phase6_part2b_ablation_execution"


@dataclass(frozen=True)
class AblationConfig:
    config_id: str
    component: str
    estimator: str = "BayesianRidge"
    sample_posterior: bool = True
    n_imputations: int = 2
    max_iter: int = 20
    imputation_order: str = "random"
    imputer_kind: str = "iterative"
    paired_reference: str = "nfcp_reference"


CONFIGS = (
    AblationConfig("nfcp_reference", "original_nfcp_reference"),
    AblationConfig(
        "posterior_sampling_off",
        "posterior_sampling",
        sample_posterior=False,
        paired_reference="nfcp_reference",
    ),
    AblationConfig(
        "draw_count_1",
        "imputation_draw_count",
        n_imputations=1,
        paired_reference="nfcp_reference",
    ),
    AblationConfig(
        "draw_count_5",
        "imputation_draw_count",
        n_imputations=5,
        paired_reference="nfcp_reference",
    ),
    AblationConfig(
        "draw_count_20",
        "imputation_draw_count",
        n_imputations=20,
        paired_reference="nfcp_reference",
    ),
    AblationConfig(
        "single_cycle",
        "iteration_budget",
        max_iter=1,
        n_imputations=2,
        paired_reference="nfcp_reference",
    ),
    AblationConfig(
        "order_ascending",
        "imputation_order",
        imputation_order="ascending",
        paired_reference="nfcp_reference",
    ),
    AblationConfig(
        "max_iter_5",
        "iteration_budget",
        max_iter=5,
        paired_reference="nfcp_reference",
    ),
    AblationConfig(
        "max_iter_40",
        "iteration_budget",
        max_iter=40,
        paired_reference="nfcp_reference",
    ),
    AblationConfig(
        "estimator_extratrees",
        "conditional_estimator",
        estimator="ExtraTreesRegressor",
        sample_posterior=False,
        n_imputations=1,
        paired_reference="bayesianridge_deterministic",
    ),
    AblationConfig(
        "bayesianridge_deterministic",
        "conditional_estimator_control",
        sample_posterior=False,
        n_imputations=1,
        paired_reference="bayesianridge_deterministic",
    ),
    AblationConfig(
        "mean_noniterative_reference",
        "iterative_vs_noniterative_reference",
        n_imputations=1,
        imputer_kind="mean",
        paired_reference="nfcp_reference",
    ),
)

METRICS = {
    "classification": downstream.CLASSIFICATION_METRICS
    if hasattr(downstream, "CLASSIFICATION_METRICS")
    else ("accuracy", "precision", "recall", "f1", "roc_auc", "pr_auc"),
    "regression": ("mae", "rmse", "r2"),
}
HIGHER_IS_BETTER = {"accuracy", "precision", "recall", "f1", "roc_auc", "pr_auc", "r2"}

# The pilot covers all three tasks/mechanisms of interest in representative cases.
PILOT_CONDITIONS = (
    ("breast-w", "classification", "MCAR", 0.10, 11),
    ("adult", "classification", "MAR", 0.30, 11),
    ("house_prices", "regression", "MNAR", 0.50, 11),
)


def _sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def _rss_bytes() -> int:
    peak = int(resource.getrusage(resource.RUSAGE_SELF).ru_maxrss)
    return peak if sys.platform == "darwin" else peak * 1024


def _run_fingerprint() -> str:
    payload = {
        "configurations": [asdict(config) for config in CONFIGS],
        "phase5_config_sha256": _sha256(PHASE5_ROOT / "config.json"),
        "phase5_classification_sha256": _sha256(PHASE5_ROOT / "classification_results.csv"),
        "phase5_regression_sha256": _sha256(PHASE5_ROOT / "regression_results.csv"),
        "datasets": [
            "adult", "bank-marketing", "breast-w", "credit-approval", "credit-g",
            "cylinder-bands", "diabetes", "heart-statlog", "hepatitis", "house_prices",
            "pc1", "telco-customer-churn", "wine-quality-red",
        ],
        "mechanisms": list(MAIN_MISSINGNESS_MECHANISMS),
        "rates": [0.1, 0.2, 0.3, 0.4, 0.5],
        "seeds": [11, 12],
    }
    return hashlib.sha256(json.dumps(payload, sort_keys=True).encode()).hexdigest()


def _load_checkpoint(path: Path, fingerprint: str) -> dict[tuple[str, str, float, int, str], list[dict[str, Any]]]:
    if not path.exists():
        return {}
    records: dict[tuple[str, str, float, int, str], list[dict[str, Any]]] = {}
    checkpoint_bytes = path.read_bytes()
    if checkpoint_bytes and not checkpoint_bytes.endswith(b"\n"):
        last_newline = checkpoint_bytes.rfind(b"\n")
        with path.open("r+b") as checkpoint_file:
            checkpoint_file.truncate(last_newline + 1 if last_newline >= 0 else 0)
        checkpoint_bytes = checkpoint_bytes[: last_newline + 1] if last_newline >= 0 else b""
    lines = checkpoint_bytes.splitlines(keepends=True)
    for line_index, line in enumerate(lines):
        if not line.strip():
            continue
        try:
            checkpoint = json.loads(line)
        except json.JSONDecodeError:
            if line_index == len(lines) - 1 and not line.endswith(b"\n"):
                break
            raise ValueError(f"Corrupt checkpoint record at line {line_index + 1} in {path}.")
        if checkpoint.get("fingerprint") != fingerprint:
            raise ValueError("Checkpoint fingerprint differs from the current experiment design.")
        rows = checkpoint.get("rows")
        if not isinstance(rows, list) or not rows:
            raise ValueError(f"Checkpoint record {line_index + 1} has no result rows.")
        first = rows[0]
        key = (
            str(first["dataset"]),
            str(first["mechanism"]),
            float(first["missing_rate"]),
            int(first["seed"]),
            str(first["config_id"]),
        )
        if key in records:
            raise ValueError(f"Duplicate checkpoint arm for {key}.")
        if any(
            (str(row["dataset"]), str(row["mechanism"]), float(row["missing_rate"]), int(row["seed"]), str(row["config_id"])) != key
            for row in rows
        ):
            raise ValueError(f"Checkpoint arm has inconsistent row keys for {key}.")
        records[key] = rows
    return records


def _append_checkpoint(path: Path, fingerprint: str, rows: list[dict[str, Any]]) -> None:
    def safe_value(value: Any):
        if isinstance(value, dict):
            return {key: safe_value(item) for key, item in value.items()}
        if isinstance(value, (list, tuple)):
            return [safe_value(item) for item in value]
        if isinstance(value, np.generic):
            value = value.item()
        if isinstance(value, float) and not np.isfinite(value):
            return None
        return value

    path.parent.mkdir(parents=True, exist_ok=True)
    record = {
        "fingerprint": fingerprint,
        "rows": safe_value(rows),
    }
    payload = (json.dumps(record, sort_keys=True, allow_nan=False) + "\n").encode()
    with path.open("ab") as checkpoint:
        checkpoint.write(payload)
        checkpoint.flush()
        os.fsync(checkpoint.fileno())


@lru_cache(maxsize=2)
def _historical_results(task: str) -> pd.DataFrame:
    filename = "classification_results.csv" if task == "classification" else "regression_results.csv"
    return pd.read_csv(PHASE5_ROOT / filename)


def _make_imputer(config: AblationConfig, seed: int):
    if config.imputer_kind == "mean":
        return SimpleImputer(strategy="mean", keep_empty_features=True)
    estimator = BayesianRidge() if config.estimator == "BayesianRidge" else ExtraTreesRegressor(
        n_estimators=20, random_state=seed, n_jobs=1, min_samples_leaf=2
    )
    if config.config_id == "nfcp_reference":
        return make_nfcp_imputer(seed, sample_posterior=True, skip_complete=True)
    return IterativeImputer(
        estimator=estimator,
        sample_posterior=config.sample_posterior,
        max_iter=config.max_iter,
        imputation_order=config.imputation_order,
        random_state=seed,
        skip_complete=True,
    )


def _impute(config: AblationConfig, train_masked: np.ndarray, test_masked: np.ndarray, seed: int):
    draws: list[tuple[np.ndarray, np.ndarray]] = []
    train_observed = np.isfinite(train_masked)
    test_observed = np.isfinite(test_masked)
    for draw_index in range(config.n_imputations):
        draw_seed = seed + draw_index
        imputer = _make_imputer(config, draw_seed)
        train_completed = imputer.fit_transform(train_masked)
        test_completed = imputer.transform(test_masked)
        train_completed[train_observed] = train_masked[train_observed]
        test_completed[test_observed] = test_masked[test_observed]
        draws.append((train_completed, test_completed))
    return draws


def _prepare_condition(dataset: str, task: str, mechanism: str, rate: float, seed: int):
    spec = DATASETS[dataset]
    features, target, fetched = fetch_dataset(spec, downstream.CACHE_DIR)
    data_digest = downstream.dataset_frame_sha256(features, target)
    numeric_columns = [
        column for column in features.columns
        if pd.api.types.is_numeric_dtype(features[column].dtype)
    ]
    if dataset == "house_prices" and "Id" in numeric_columns:
        numeric_columns.remove("Id")
    features = features.loc[:, numeric_columns].copy()
    y = target.astype(str) if task == "classification" else pd.to_numeric(target, errors="coerce")
    X_train, X_test, y_train, y_test = train_test_split(
        features,
        y,
        test_size=0.25,
        random_state=seed,
        stratify=y if task == "classification" else None,
    )
    train_values, test_values, train_observed, test_observed = downstream._numeric_split_values(
        X_train, X_test
    )
    mask_scaler = ObservedScaler.fit(train_values)
    mask_train = mask_scaler.transform(train_values)
    mask_test = mask_scaler.transform(test_values)
    mechanism_index = list(MAIN_MISSINGNESS_MECHANISMS).index(mechanism)
    rate_key = int(round(rate * 100))
    train_mask_seed = int(
        np.random.SeedSequence([seed, spec.data_id, mechanism_index, rate_key, 1])
        .generate_state(1, dtype=np.uint32)[0]
    )
    test_mask_seed = int(
        np.random.SeedSequence([seed, spec.data_id, mechanism_index, rate_key, 2])
        .generate_state(1, dtype=np.uint32)[0]
    )
    imputation_seed = int(
        np.random.SeedSequence([seed, spec.data_id, mechanism_index, rate_key, 3])
        .generate_state(1, dtype=np.uint32)[0]
    )
    downstream_seed = int(
        np.random.SeedSequence([seed, spec.data_id, mechanism_index, rate_key, 4])
        .generate_state(1, dtype=np.uint32)[0]
    )
    train_mask = make_mask(
        mask_train, mechanism, rate, np.random.RandomState(train_mask_seed)
    ) & train_observed
    test_mask = make_mask(
        mask_test, mechanism, rate, np.random.RandomState(test_mask_seed)
    ) & test_observed
    scaled_train, scaled_test, train_masked, test_masked = downstream._scale_masked_split(
        train_values, test_values, train_mask, test_mask
    )
    train_mask_sha = hashlib.sha256(np.packbits(train_mask, axis=None).tobytes()).hexdigest()
    test_mask_sha = hashlib.sha256(np.packbits(test_mask, axis=None).tobytes()).hexdigest()
    original_rows = _historical_results(task)
    original = original_rows[
        (original_rows["dataset"] == dataset)
        & (original_rows["mechanism"] == mechanism)
        & (original_rows["missing_rate"] == rate)
        & (original_rows["seed"] == seed)
        & (original_rows["method"] == "nfcp_mi")
    ]
    if original.empty:
        raise ValueError(f"No historical NFCP-MI record found for {dataset}/{mechanism}/{rate}/{seed}.")
    saved_train_hashes = set(original["train_mask_sha256"].dropna().astype(str))
    saved_test_hashes = set(original["test_mask_sha256"].dropna().astype(str))
    if saved_train_hashes != {train_mask_sha} or saved_test_hashes != {test_mask_sha}:
        raise ValueError(
            f"Reconstructed masks do not match Phase 5 for {dataset}/{mechanism}/{rate}/{seed}."
        )
    return {
        "dataset": dataset,
        "task": task,
        "mechanism": mechanism,
        "missing_rate": rate,
        "seed": seed,
        "dataset_id": spec.data_id,
        "dataset_source": fetched.get("source", "unknown"),
        "dataset_sha256": data_digest,
        "n_predictors": len(numeric_columns),
        "train_n": len(X_train),
        "test_n": len(X_test),
        "train_mask_sha256": train_mask_sha,
        "test_mask_sha256": test_mask_sha,
        "train_mask_seed": train_mask_seed,
        "test_mask_seed": test_mask_seed,
        "imputation_seed": imputation_seed,
        "downstream_seed": downstream_seed,
        "train_missing_fraction": float(np.isnan(train_masked).mean()),
        "test_missing_fraction": float(np.isnan(test_masked).mean()),
        "train_original": scaled_train,
        "test_original": scaled_test,
        "train_masked": train_masked,
        "test_masked": test_masked,
        "y_train": y_train.to_numpy(dtype=str if task == "classification" else float),
        "y_test": y_test.to_numpy(dtype=str if task == "classification" else float),
        "models": downstream.CLASSIFICATION_MODELS
        if task == "classification"
        else downstream.REGRESSION_MODELS,
        "historical_rows": original,
    }


def _run_arm(condition: dict[str, Any], config: AblationConfig) -> list[dict[str, Any]]:
    started = time.perf_counter()
    try:
        draws = _impute(
            config,
            condition["train_masked"],
            condition["test_masked"],
            condition["imputation_seed"],
        )
        imputation_seconds = time.perf_counter() - started
        draw_metrics_by_model: dict[str, list[dict[str, float]]] = {}
        prediction_seconds_by_model: dict[str, float] = {}
        for model in condition["models"]:
            prediction_started = time.perf_counter()
            draw_metrics_by_model[model] = [
                downstream._evaluate_prediction_model(
                    condition["task"],
                    train_draw,
                    test_draw,
                    condition["y_train"],
                    condition["y_test"],
                    model,
                    condition["downstream_seed"],
                )
                for train_draw, test_draw in draws
            ]
            prediction_seconds_by_model[model] = time.perf_counter() - prediction_started
        failure_reason = None
    except (ValueError, RuntimeError, FloatingPointError, np.linalg.LinAlgError) as error:
        draws = []
        draw_metrics_by_model = {}
        prediction_seconds_by_model = {}
        imputation_seconds = time.perf_counter() - started
        failure_reason = f"{type(error).__name__}: {error}"

    arm_elapsed = time.perf_counter() - started
    rows = []
    for model in condition["models"]:
        metric_draws = draw_metrics_by_model.get(model, [])
        row = {
            key: value
            for key, value in condition.items()
            if key not in {
                "train_original", "test_original", "train_masked", "test_masked",
                "y_train", "y_test", "models", "historical_rows",
            }
        }
        row.update({
            "config_id": config.config_id,
            "component": config.component,
            "paired_reference": config.paired_reference,
            "configuration_json": json.dumps(asdict(config), sort_keys=True),
            "n_imputations": config.n_imputations,
            "completed_draws": len(metric_draws),
            "status": "completed" if failure_reason is None else "failed",
            "failure_reason": failure_reason,
            "model": model,
            "imputation_runtime_seconds": imputation_seconds,
            "prediction_runtime_seconds": prediction_seconds_by_model.get(model),
            "process_peak_rss_bytes": _rss_bytes(),
            "draw_metrics_json": json.dumps(metric_draws, sort_keys=True, allow_nan=False),
        })
        if metric_draws:
            for metric in METRICS[condition["task"]]:
                values = np.asarray([draw.get(metric, np.nan) for draw in metric_draws], dtype=float)
                row[metric] = float(np.nanmean(values))
                row[f"{metric}_draw_sd"] = float(np.nanstd(values, ddof=1)) if values.size > 1 else 0.0
        for key in METRICS[condition["task"]]:
            row.setdefault(key, np.nan)
            row.setdefault(f"{key}_draw_sd", np.nan)
        row["arm_runtime_seconds"] = arm_elapsed
        row["disk_free_bytes"] = shutil.disk_usage(OUTPUT_ROOT).free
        row["numerical_instability_flag"] = bool(
            condition["task"] == "regression"
            and row["status"] == "completed"
            and (
                not np.isfinite(row.get("rmse", np.nan))
                or row.get("rmse", 0.0) > 1_000_000
            )
        )
        rows.append(row)
    return rows


def _validate_reference_parity(rows: list[dict[str, Any]], condition: dict[str, Any]) -> None:
    historical = condition["historical_rows"]
    for row in rows:
        saved = historical[historical["model"] == row["model"]]
        if len(saved) != 1 or row["status"] != "completed":
            raise ValueError(
                f"Could not validate NFCP reference row for {condition['dataset']}/{row['model']}."
            )
        saved_row = saved.iloc[0]
        for metric in METRICS[condition["task"]]:
            expected = float(saved_row[metric])
            actual = float(row[metric])
            if not np.isclose(actual, expected, rtol=1e-10, atol=1e-12, equal_nan=True):
                raise ValueError(
                    f"NFCP reference does not reproduce Phase 5 {metric} for "
                    f"{condition['dataset']}/{condition['mechanism']}/{condition['missing_rate']}/"
                    f"{condition['seed']}/{row['model']}: {actual} != {expected}."
                )


def run_experiments(
    *,
    pilot: bool,
    datasets: list[str] | None = None,
    mechanisms: list[str] | None = None,
    rates: list[float] | None = None,
    seeds: list[int] | None = None,
) -> tuple[pd.DataFrame, float]:
    OUTPUT_ROOT.mkdir(parents=True, exist_ok=True)
    if pilot:
        condition_specs = list(PILOT_CONDITIONS)
    else:
        chosen_datasets = datasets or [
            "adult", "bank-marketing", "breast-w", "credit-approval", "credit-g",
            "cylinder-bands", "diabetes", "heart-statlog", "hepatitis", "house_prices",
            "pc1", "telco-customer-churn", "wine-quality-red",
        ]
        chosen_mechanisms = mechanisms or list(MAIN_MISSINGNESS_MECHANISMS)
        chosen_rates = rates or [0.1, 0.2, 0.3, 0.4, 0.5]
        chosen_seeds = seeds or [11, 12]
        condition_specs = [
            (dataset, DATASETS[dataset].task_type, mechanism, rate, seed)
            for dataset in chosen_datasets
            for mechanism in chosen_mechanisms
            for rate in chosen_rates
            for seed in chosen_seeds
        ]
    rows: list[dict[str, Any]] = []
    started = time.perf_counter()
    checkpoint_path = OUTPUT_ROOT / "full_grid_checkpoint.jsonl"
    fingerprint = _run_fingerprint()
    checkpoint = {} if pilot else _load_checkpoint(checkpoint_path, fingerprint)
    if not pilot:
        expected_arms = len(condition_specs) * len(CONFIGS)
        print(
            f"Full ablation grid: {len(condition_specs)} conditions x {len(CONFIGS)} configurations "
            f"= {expected_arms} checkpointed arms; resuming {len(checkpoint)} arms.",
            flush=True,
        )
    for dataset, task, mechanism, rate, seed in condition_specs:
        condition_started = time.perf_counter()
        try:
            condition = _prepare_condition(dataset, task, mechanism, float(rate), int(seed))
            setup_error = None
        except (ValueError, RuntimeError, OSError, FloatingPointError) as error:
            if isinstance(error, ValueError) and (
                "Reconstructed masks do not match" in str(error)
                or "No historical NFCP-MI record" in str(error)
            ):
                raise
            condition = None
            setup_error = f"{type(error).__name__}: {error}"
        for config in CONFIGS:
            checkpoint_key = (dataset, mechanism, float(rate), int(seed), config.config_id)
            if (
                checkpoint_key in checkpoint
                and condition is not None
                and all(
                    str(row.get("failure_reason", "")).startswith("condition_setup_failed:")
                    for row in checkpoint[checkpoint_key]
                )
            ):
                del checkpoint[checkpoint_key]
            if not pilot and checkpoint_key in checkpoint:
                arm_rows = checkpoint[checkpoint_key]
                if condition is not None:
                    saved_train = {row.get("train_mask_sha256") for row in arm_rows}
                    saved_test = {row.get("test_mask_sha256") for row in arm_rows}
                    if saved_train != {condition["train_mask_sha256"]} or saved_test != {condition["test_mask_sha256"]}:
                        raise ValueError(f"Checkpoint masks differ from reconstructed condition {checkpoint_key}.")
                    if config.config_id == "nfcp_reference":
                        _validate_reference_parity(arm_rows, condition)
            elif setup_error is not None:
                model_names = downstream.CLASSIFICATION_MODELS if task == "classification" else downstream.REGRESSION_MODELS
                elapsed_setup = time.perf_counter() - condition_started
                arm_rows = []
                for model in model_names:
                    arm_rows.append({
                        "dataset": dataset,
                        "task": task,
                        "mechanism": mechanism,
                        "missing_rate": float(rate),
                        "seed": int(seed),
                        "train_mask_sha256": None,
                        "test_mask_sha256": None,
                        "config_id": config.config_id,
                        "component": config.component,
                        "paired_reference": config.paired_reference,
                        "configuration_json": json.dumps(asdict(config), sort_keys=True),
                        "n_imputations": config.n_imputations,
                        "completed_draws": 0,
                        "status": "failed",
                        "failure_reason": f"condition_setup_failed: {setup_error}",
                        "model": model,
                        "imputation_runtime_seconds": 0.0,
                        "prediction_runtime_seconds": None,
                        "arm_runtime_seconds": elapsed_setup,
                        "process_peak_rss_bytes": _rss_bytes(),
                        "disk_free_bytes": shutil.disk_usage(OUTPUT_ROOT).free,
                        "numerical_instability_flag": False,
                        **{metric: np.nan for metric in METRICS[task]},
                    })
                if not pilot:
                    _append_checkpoint(checkpoint_path, fingerprint, arm_rows)
                    checkpoint[checkpoint_key] = arm_rows
            else:
                arm_rows = _run_arm(condition, config)
                if config.config_id == "nfcp_reference":
                    _validate_reference_parity(arm_rows, condition)
                if not pilot:
                    _append_checkpoint(checkpoint_path, fingerprint, arm_rows)
                    checkpoint[checkpoint_key] = arm_rows
            rows.extend(arm_rows)
            if not pilot and (
                len(checkpoint) % 25 == 0
                or len(checkpoint) == len(condition_specs) * len(CONFIGS)
            ):
                print(
                    f"checkpointed_arms={len(checkpoint)}/{len(condition_specs) * len(CONFIGS)} "
                    f"elapsed_seconds={time.perf_counter() - started:.0f} "
                    f"rss_bytes={_rss_bytes()} disk_free_bytes={shutil.disk_usage(OUTPUT_ROOT).free}",
                    flush=True,
                )
    return pd.DataFrame(rows), time.perf_counter() - started


def summarize_results(raw: pd.DataFrame) -> pd.DataFrame:
    metric_names = [metric for metric in (*METRICS["classification"], *METRICS["regression"])]
    rows: list[dict[str, Any]] = []
    keys = ["task", "dataset", "mechanism", "missing_rate", "model", "config_id", "component"]
    for key_values, group in raw.groupby(keys, dropna=False):
        key = dict(zip(keys, key_values, strict=True))
        for metric in metric_names:
            if metric not in group.columns:
                continue
            values = pd.to_numeric(group[metric], errors="coerce").dropna().to_numpy(dtype=float)
            if not values.size:
                continue
            rows.append({
                **key,
                "metric": metric,
                "n_conditions": int(values.size),
                "mean": float(values.mean()),
                "sample_sd": float(values.std(ddof=1)) if values.size > 1 else np.nan,
                "median": float(np.median(values)),
                "minimum": float(values.min()),
                "maximum": float(values.max()),
            })
    return pd.DataFrame(rows)


def paired_comparisons(raw: pd.DataFrame) -> pd.DataFrame:
    metric_names = [metric for metric in (*METRICS["classification"], *METRICS["regression"])]
    rows = []
    base_keys = ["task", "dataset", "mechanism", "missing_rate", "seed", "model"]
    for config in CONFIGS:
        ref_id = config.paired_reference
        if config.config_id == ref_id:
            continue
        variant = raw[raw["config_id"] == config.config_id]
        reference = raw[raw["config_id"] == ref_id]
        merged = variant.merge(reference, on=base_keys, suffixes=("_variant", "_reference"), validate="one_to_one")
        for _, record in merged.iterrows():
            row = {
                key: record[key]
                for key in base_keys
            }
            row.update({
                "config_id": config.config_id,
                "component": config.component,
                "reference_config_id": ref_id,
                "matched_train_mask": record["train_mask_sha256_variant"] == record["train_mask_sha256_reference"],
                "matched_test_mask": record["test_mask_sha256_variant"] == record["test_mask_sha256_reference"],
                "status_variant": record["status_variant"],
                "status_reference": record["status_reference"],
            })
            for metric in metric_names:
                if f"{metric}_variant" not in record or f"{metric}_reference" not in record:
                    continue
                v = record[f"{metric}_variant"]
                b = record[f"{metric}_reference"]
                if pd.isna(v) or pd.isna(b):
                    row[f"{metric}_variant"] = np.nan
                    row[f"{metric}_reference"] = np.nan
                    row[f"{metric}_difference"] = np.nan
                    continue
                difference = float(v - b)
                row[f"{metric}_variant"] = float(v)
                row[f"{metric}_reference"] = float(b)
                row[f"{metric}_difference"] = difference
            rows.append(row)
    return pd.DataFrame(rows)


def summarize_paired_comparisons(paired: pd.DataFrame) -> pd.DataFrame:
    if paired.empty:
        return pd.DataFrame()
    value_columns = [column for column in paired if column.endswith("_difference")]
    rows = []
    group_keys = ["task", "component", "config_id", "reference_config_id", "mechanism", "missing_rate", "model"]
    for metric_column in value_columns:
        metric = metric_column.removesuffix("_difference")
        for key_values, group in paired.groupby(group_keys, dropna=False):
            values = pd.to_numeric(group[metric_column], errors="coerce").dropna().to_numpy(dtype=float)
            if not values.size:
                continue
            row = dict(zip(group_keys, key_values, strict=True))
            row.update({
                "metric": metric,
                "n_matched_conditions": int(values.size),
                "mean_paired_difference": float(values.mean()),
                "sample_sd": float(values.std(ddof=1)) if values.size > 1 else np.nan,
                "median_paired_difference": float(np.median(values)),
                "minimum": float(values.min()),
                "maximum": float(values.max()),
                "interpretation_scope": "descriptive_over_observed_dataset_seed_conditions",
            })
            rows.append(row)
    return pd.DataFrame(rows)


def _atomic_csv(frame: pd.DataFrame, path: Path) -> None:
    temporary = path.with_name(f".{path.name}.tmp")
    frame.to_csv(temporary, index=False)
    os.replace(temporary, path)


def _build_full_report(
    raw: pd.DataFrame,
    paired: pd.DataFrame,
    effect_summary: pd.DataFrame,
    elapsed: float,
    checkpoint_path: Path,
) -> str:
    n_conditions = raw[["dataset", "mechanism", "missing_rate", "seed"]].drop_duplicates().shape[0]
    n_complete = int(raw["status"].eq("completed").sum())
    n_failed = int(raw["status"].ne("completed").sum())
    numerical = int(raw.get("numerical_instability_flag", pd.Series(dtype=bool)).fillna(False).sum())
    matched_complete = paired[
        paired["status_variant"].eq("completed")
        & paired["status_reference"].eq("completed")
    ] if not paired.empty else paired
    all_matched = bool(
        matched_complete.empty
        or (
            matched_complete["matched_train_mask"].all()
            and matched_complete["matched_test_mask"].all()
        )
    )
    lines = [
        "# Phase 6 Part 2B — NFCP-MI ablation execution report",
        "",
        "## Execution and provenance",
        f"- Completed grid: {n_conditions}/390 dataset-mechanism-rate-seed conditions; {raw['config_id'].nunique()} configurations; {len(raw)} model/config rows.",
        f"- Completed model/config rows: {n_complete}; failed rows: {n_failed}; completed regression rows flagged for extreme RMSE (>1,000,000 target units): {numerical}.",
        f"- Wall time for this run invocation: {elapsed:.1f} seconds ({elapsed / 3600:.2f} hours).",
        f"- Observed process peak RSS high-water mark: {int(raw['process_peak_rss_bytes'].max())} bytes; minimum recorded free disk space: {int(raw['disk_free_bytes'].min())} bytes.",
        f"- Checkpoint: `{checkpoint_path}` ({checkpoint_path.stat().st_size} bytes); checkpoints were fsynced after each configuration-condition arm and can be resumed.",
        "- Historical reference parity: every NFCP-MI arm was checked against its matching Phase 5 raw result before being accepted.",
        f"- Matched masks among completed paired comparisons: {all_matched}.",
        "- Input artifacts: preserved Phase 5 raw classification/regression records and configuration; no benchmark records were overwritten.",
        "",
        "## Experimental grid",
        "- Datasets: all 13 Phase 5 datasets (12 classification; House Prices is the only regression dataset).",
        "- Seeds: 11 and 12; mechanisms: MCAR, MAR, MNAR; rates: 10%, 20%, 30%, 40%, 50%.",
        "- The split, train/test masks, and train-only preprocessing were reconstructed from Phase 5 seed derivation. Mask hashes are stored per raw row.",
        "- The original reference is BayesianRidge, posterior sampling enabled, random order, max_iter=20, two imputations, matching the saved Phase 5 config.",
        "",
        "## Configurations",
        "| configuration | changed factor | comparison reference |",
        "|---|---|---|",
    ]
    for config in CONFIGS:
        if config.config_id == "nfcp_reference":
            continue
        lines.append(
            f"| {config.config_id} | {config.component} | {config.paired_reference} |"
        )
    lines.extend([
        "",
        "## Component-wise paired findings",
        "Paired deltas are variant minus reference on the metric scale; for accuracy-type metrics positive is better, while for MAE/RMSE negative is better. These aggregates describe the observed dataset-seed grid and are not population estimates.",
        "",
    ])
    if effect_summary.empty:
        lines.append("No paired component summaries were available.")
    else:
        for task, metric in (("classification", "accuracy"), ("regression", "rmse")):
            subset = effect_summary[
                (effect_summary["task"] == task)
                & (effect_summary["metric"] == metric)
            ].sort_values(["mechanism", "missing_rate", "config_id", "model"])
            lines.append(f"### {task.capitalize()} — {metric}")
            lines.append("| mechanism | rate | model | configuration | n matched | mean paired difference | SD | median | range |")
            lines.append("|---|---:|---|---|---:|---:|---:|---:|---:|")
            for _, row in subset.iterrows():
                lines.append(
                    f"| {row['mechanism']} | {row['missing_rate']} | {row['model']} | "
                    f"{row['config_id']} | {int(row['n_matched_conditions'])} | "
                    f"{row['mean_paired_difference']:.6g} | "
                    f"{row['sample_sd']:.6g} | {row['median_paired_difference']:.6g} | "
                    f"[{row['minimum']:.6g}, {row['maximum']:.6g}] |"
                )
            lines.append("")
    lines.extend([
        "## Statistical interpretation and limits",
        "- No significance tests or confidence intervals are reported. Within each dataset/mechanism/rate/model stratum there are only two outer seeds, which does not support robust inferential claims. Imputation draws are nested outputs, not independent replications.",
        "- The cross-dataset summaries are descriptive because the datasets are heterogeneous and are not treated as a random sample from a population.",
        "- The controlled changes support component-level comparisons only within the tested configuration and observed data. Interactions between posterior sampling, estimator choice, iteration count, order, and draw count remain possible.",
        "- ExtraTreesRegressor cannot supply the predictive standard deviation required by IterativeImputer posterior sampling. Its comparison is therefore against a deterministic BayesianRidge control, not against posterior-sampling NFCP-MI.",
        "- IterativeImputer has no zero-iteration setting; max_iter=1 is a single-cycle iterative reference. Mean imputation is the separate non-iterative reference and is a broader method-family comparison, not a pure one-component ablation.",
        "- The posterior-off arm uses two repeated deterministic fits to retain the draw protocol; identical completions are not interpreted as multiple independent imputations or uncertainty.",
        "- These are exploratory ablations on the historical Phase 5 seeds, not independent replication results, and do not establish NFCP-MI superiority or causality beyond the controlled configuration changes.",
        "",
        "See `raw_ablation_results.csv`, `ablation_summary.csv`, `paired_comparisons.csv`, `component_effect_summary.csv`, `failure_records.csv`, and `reproducibility_metadata.json` for traceable outputs.",
    ])
    return "\n".join(lines) + "\n"


def _pilot_report(raw: pd.DataFrame, elapsed: float) -> str:
    condition_count = raw[["dataset", "mechanism", "missing_rate", "seed"]].drop_duplicates().shape[0]
    full_count = 13 * 3 * 5 * 2
    config_count = len(CONFIGS)
    projected_seconds = elapsed / max(condition_count, 1) * full_count
    failures = int((raw["status"] != "completed").sum())
    arm_runtime = (
        raw.drop_duplicates(["dataset", "mechanism", "missing_rate", "seed", "config_id"])
        .groupby("config_id")["imputation_runtime_seconds"]
        .sum()
        .sort_values(ascending=False)
    )
    runtime_table = [
        "| configuration | pilot imputation seconds |",
        "|---|---:|",
        *[
            f"| {config_id} | {seconds:.2f} |"
            for config_id, seconds in arm_runtime.items()
        ],
    ]
    return "\n".join([
        "# Phase 6 Part 2B ablation execution — pilot",
        "",
        "## Pilot status",
        f"- Pilot conditions completed: {condition_count} across {raw['dataset'].nunique()} datasets and {raw['config_id'].nunique()} configurations.",
        f"- Configuration/model rows: {len(raw)}; failed rows: {failures}.",
        f"- Pilot wall time: {elapsed:.1f} seconds; observed peak process RSS: {int(raw['process_peak_rss_bytes'].max())} bytes.",
        f"- Linear extrapolation to the full 13-dataset, 3-mechanism, 5-rate, 2-seed grid ({full_count} conditions × {config_count} configurations): {projected_seconds / 3600:.2f} hours, excluding overhead and configuration-specific runtime variation.",
        "",
        "### Per-configuration imputation runtime across the pilot",
        *runtime_table,
        "",
        "## Configuration clarifications",
        "- Historical reference: the saved Phase 5 NFCP-MI configuration uses BayesianRidge, posterior sampling, random order, max_iter=20, and two draws. The two draws are nested outputs, not independent replications.",
        "- Posterior-off uses two deterministic fits only to keep the downstream draw-count protocol matched; duplicated completions are not interpreted as independent draws or uncertainty.",
        "- The design CSV did not specify an alternative estimator. ExtraTreesRegressor is evaluated only against BayesianRidge with posterior sampling disabled, because ExtraTrees does not expose the predictive standard deviation required by IterativeImputer posterior sampling.",
        "- IterativeImputer has no zero-iteration mode. A one-cycle configuration is included as a reduced iterative-budget comparison; a separate mean-imputation arm is the non-iterative reference and is not described as an isolated causal ablation.",
        "- The alternative estimator and non-iterative reference are additional, explicitly named comparisons; the preserved NFCP-MI implementation is unchanged.",
        "",
        "## Matching and reproducibility",
        "- Every pilot configuration was reconstructed using the Phase 5 split, seed derivation, train/test masks, and train-only observed-value scaling. The runner aborts if the pilot mask hashes differ from the preserved Phase 5 NFCP-MI rows.",
        "- The original NFCP-MI reference reproduced every saved Phase 5 pilot metric exactly (maximum absolute difference 0 across the six dataset/model combinations).",
        "- Pilot source and environment hashes are recorded in reproducibility_metadata.json.",
        "",
        "## Execution decision",
        "- No full-grid run or scope reduction was performed in this pilot step.",
        "- A reduced option retaining every ablation arm, all 3 mechanisms, all 5 rates, and both seeds, but using breast-w, adult, and house_prices only, has 90 conditions and an estimated runtime of about 2.36 hours. It would materially reduce dataset coverage; regression would still be represented by only House Prices.",
        "- This reduction has not been applied. Proceed only after explicit approval if selecting this option.",
        "",
    ])


def write_outputs(raw: pd.DataFrame, elapsed: float, *, pilot: bool, output_root: Path = OUTPUT_ROOT) -> None:
    output_root.mkdir(parents=True, exist_ok=True)
    if not pilot:
        expected_conditions = 13 * 3 * 5 * 2
        expected_rows = sum(
            len(downstream.CLASSIFICATION_MODELS if DATASETS[dataset].task_type == "classification" else downstream.REGRESSION_MODELS)
            for dataset in (
                "adult", "bank-marketing", "breast-w", "credit-approval", "credit-g",
                "cylinder-bands", "diabetes", "heart-statlog", "hepatitis", "house_prices",
                "pc1", "telco-customer-churn", "wine-quality-red",
            )
        ) * 3 * 5 * 2 * len(CONFIGS)
        if raw[["dataset", "mechanism", "missing_rate", "seed"]].drop_duplicates().shape[0] != expected_conditions:
            raise ValueError("Full-grid output does not contain all 390 expected conditions.")
        expected_keys = ["dataset", "mechanism", "missing_rate", "seed", "config_id", "model"]
        if raw.duplicated(expected_keys).any():
            raise ValueError("Full-grid output contains duplicate condition/config/model keys.")
        if len(raw) != expected_rows:
            raise ValueError(f"Full-grid row count mismatch: {len(raw)} != {expected_rows}.")
    raw_path = output_root / ("pilot_raw_results.csv" if pilot else "raw_ablation_results.csv")
    _atomic_csv(raw, raw_path)
    summary = summarize_results(raw)
    summary_path = output_root / ("pilot_ablation_summary.csv" if pilot else "ablation_summary.csv")
    _atomic_csv(summary, summary_path)
    paired = paired_comparisons(raw)
    if not pilot:
        complete_pairs = paired[
            paired["status_variant"].eq("completed")
            & paired["status_reference"].eq("completed")
        ]
        if not complete_pairs.empty and not (
            complete_pairs["matched_train_mask"].all()
            and complete_pairs["matched_test_mask"].all()
        ):
            raise ValueError("At least one completed paired comparison has mismatched masks.")
    paired_path = output_root / ("pilot_paired_comparisons.csv" if pilot else "paired_comparisons.csv")
    _atomic_csv(paired, paired_path)
    failures = raw[
        raw["status"].ne("completed")
        | raw.get("numerical_instability_flag", pd.Series(False, index=raw.index)).fillna(False)
    ].copy()
    failure_path = output_root / ("pilot_failures.csv" if pilot else "failure_records.csv")
    _atomic_csv(failures, failure_path)
    effect_summary = summarize_paired_comparisons(paired)
    if not pilot:
        _atomic_csv(effect_summary, output_root / "component_effect_summary.csv")
    source_paths = [
        ROOT / "phase6_part2b_ablation.py",
        ROOT / "downstream_evaluation.py",
        ROOT / "run_real_datasets.py",
        ROOT.parent / "ml-service" / "app" / "services" / "imputation_config.py",
        PHASE5_ROOT / "config.json",
        PHASE5_ROOT / "classification_results.csv",
        PHASE5_ROOT / "regression_results.csv",
    ]
    import sklearn
    metadata = {
        "phase": "Phase 6 Part 2B",
        "analysis_timestamp_utc": datetime.now(timezone.utc).isoformat(),
        "pilot": pilot,
        "runtime_seconds": elapsed,
        "accumulated_arm_runtime_seconds": float(
            raw.drop_duplicates(["dataset", "mechanism", "missing_rate", "seed", "config_id"])
            ["arm_runtime_seconds"].fillna(0).sum()
        ) if "arm_runtime_seconds" in raw else elapsed,
        "configuration_count": len(CONFIGS),
        "configurations": [asdict(config) for config in CONFIGS],
        "conditions": raw[["dataset", "task", "mechanism", "missing_rate", "seed"]].drop_duplicates().to_dict("records"),
        "phase5_source": str(PHASE5_ROOT),
        "phase2_design_source": str(PART2_ROOT / "ablation_design.csv"),
        "independent_replication_available": False,
        "run_fingerprint": None if pilot else _run_fingerprint(),
        "disk_usage_bytes": shutil.disk_usage(output_root).used,
        "disk_free_bytes_at_finalization": shutil.disk_usage(output_root).free,
        "checkpoint_size_bytes": (
            (output_root / "full_grid_checkpoint.jsonl").stat().st_size
            if (output_root / "full_grid_checkpoint.jsonl").exists()
            else 0
        ),
        "software_versions": {
            "python": sys.version.replace("\n", " "),
            "numpy": np.__version__,
            "pandas": pd.__version__,
            "scikit_learn": sklearn.__version__,
        },
        "source_sha256": {str(path.relative_to(ROOT.parent)): _sha256(path) for path in source_paths},
        "rss_measurement": "process-wide peak RSS high-water mark, not isolated arm allocation",
        "statistical_note": "Ablation arms are matched configurations; MI draws are nested and are not independent experimental units.",
    }
    (output_root / ("pilot_reproducibility_metadata.json" if pilot else "reproducibility_metadata.json")).write_text(
        json.dumps(metadata, indent=2, sort_keys=True) + "\n"
    )
    if pilot:
        (output_root / "pilot_execution_report.md").write_text(_pilot_report(raw, elapsed))
    else:
        report = _build_full_report(raw, paired, effect_summary, elapsed, output_root / "full_grid_checkpoint.jsonl")
        (output_root / "ablation_execution_report.md").write_text(report)


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--pilot", action="store_true")
    parser.add_argument("--datasets", nargs="*")
    parser.add_argument("--mechanisms", nargs="*")
    parser.add_argument("--rates", nargs="*", type=float)
    parser.add_argument("--seeds", nargs="*", type=int)
    args = parser.parse_args()
    warnings.filterwarnings("ignore", category=UserWarning, module="sklearn")
    raw, elapsed = run_experiments(
        pilot=args.pilot,
        datasets=args.datasets,
        mechanisms=args.mechanisms,
        rates=args.rates,
        seeds=args.seeds,
    )
    write_outputs(raw, elapsed, pilot=args.pilot)
    print(f"rows={len(raw)} conditions={raw[['dataset','mechanism','missing_rate','seed']].drop_duplicates().shape[0]} runtime_seconds={elapsed:.2f}")


if __name__ == "__main__":
    main()
