"""Run the isolated Phase 4 Part 2 imputation-baseline extension."""

from __future__ import annotations

import argparse
from datetime import datetime, timezone
import hashlib
import json
from pathlib import Path
import time

import numpy as np
import pandas as pd

from common import environment_metadata, repair_empty_mask_rows
from datasets.registry import (
    CACHE_DIR,
    DATASETS,
    EXPERIMENTS_DIR,
    fetch_dataset,
)
from phase4_part2_methods import (
    MissForestImputer,
    PART2_MISSINGNESS_RATES,
    PART2_MNAR_MECHANISMS,
    make_part2_mnar_mask,
    proper_mice_completed,
)
from preprocessing import classify_experiment_features, nfcp_numeric_mask
import run_real_datasets as base


LEGACY_MECHANISMS = ("MCAR", "MAR", "MNAR")
MECHANISMS = LEGACY_MECHANISMS + PART2_MNAR_MECHANISMS
METHODS = (
    "mean",
    "median",
    "knn5",
    "iterative_single",
    "nfcp_mi",
    "mice_proper_bootstrap",
    "missforest",
)


def _build_run_config(
    args: argparse.Namespace,
    datasets: tuple[str, ...],
    rates: tuple[float, ...],
    mechanisms: tuple[str, ...],
) -> dict[str, object]:
    return {
        "phase": "Phase 4 Part 2",
        "protocol": "synthetic ground-truth masking; complete predictor columns only",
        "natural_missingness_protocol": (
            "not rerun in Part 2; historical Protocol B remains in the Part 1 results"
        ),
        "seed": args.seed,
        "datasets_requested": list(datasets),
        "max_rows": args.max_rows,
        "repeats": args.repeats,
        "rates": list(rates),
        "mechanisms": list(mechanisms),
        "logistic_direction": args.logistic_direction,
        "logistic_strength": args.logistic_strength,
        "methods": list(METHODS),
        "nfcp_mi": {
            "estimator": "BayesianRidge",
            "sample_posterior": True,
            "max_iter": 20,
            "imputation_order": "random",
            "m": 20,
            "feature_scope": "continuous/integer numeric only",
        },
        "proper_mice": {
            "implementation": "experiments/rubin_study/imputers.py::impute_m_datasets",
            "m": args.mice_count,
            "bootstrap_rows": True,
            "estimator": "BayesianRidge",
            "sample_posterior": True,
            "max_iter": 20,
            "imputation_order": "random",
            "aggregation": "mean completed values; no Rubin pooling",
            "seed_schedule": (
                "bootstrap seed = seed + 100 + draw; "
                "imputer seed = seed + 200 + draw"
            ),
        },
        "missforest": {
            "max_iter": args.missforest_iterations,
            "n_estimators": args.missforest_trees,
            "tolerance": 1e-3,
            "initialization": "mean/mode from observed training values",
            "numeric": "RandomForestRegressor",
            "categorical_and_binary": "RandomForestClassifier",
            "categorical_feature_encoding": "one-hot predictors; observed labels for target",
            "seed_stream": "SeedSequence(seed, iteration, feature_position, 97)",
        },
        "runtime_seconds": None,
        "environment": environment_metadata(),
        "result_files": [
            "experiment_results.csv",
            "dataset_summary.csv",
            "scenario_summary.csv",
            "experiment_failures.csv",
        ],
    }


def _seed(seed: int, *coordinates: int) -> int:
    return int(
        np.random.SeedSequence([int(seed), *map(int, coordinates)]).generate_state(
            1, dtype=np.uint32
        )[0]
    )


def _excluded_scenarios(
    name: str,
    repeat_count: int,
    seed: int,
    mechanisms: tuple[str, ...],
    rates: tuple[float, ...],
    reason: str,
) -> list[dict[str, object]]:
    return [
        {
            "dataset": name,
            "mechanism": mechanism,
            "rate": rate,
            "repeat": repeat,
            "seed": _seed(
                seed,
                list(DATASETS).index(name),
                mechanism_index,
                rate_index,
                repeat,
            ),
            "status": "excluded",
            "reason": reason,
        }
        for mechanism_index, mechanism in enumerate(mechanisms)
        for rate_index, rate in enumerate(rates)
        for repeat in range(repeat_count)
    ]


def _mechanism_mask(
    features: pd.DataFrame,
    encoder: base.EncodedFrame,
    classification: dict,
    mechanism: str,
    rate: float,
    seed: int,
    *,
    direction: str,
    strength: float,
) -> tuple[np.ndarray, dict[str, object]]:
    mask = np.zeros(features.shape, dtype=bool)
    supported = classification["nfcp_supported_columns"]
    numeric_positions = np.asarray(
        [encoder.columns.index(column) for column in supported], dtype=int
    )
    numeric_seed = _seed(seed, 1)
    categorical_seed = _seed(seed, 2)
    categorical_positions = np.asarray(
        [
            index
            for index, column in enumerate(encoder.columns)
            if column not in supported
        ],
        dtype=int,
    )
    if mechanism == "MCAR":
        rng = np.random.RandomState(numeric_seed)
        mask = rng.random_sample(features.shape) < rate
        parameters: dict[str, object] = {
            "numeric_mechanism": "MCAR",
            "categorical_mechanism": "MCAR",
        }
    else:
        if categorical_positions.size:
            category_rng = np.random.RandomState(categorical_seed)
            mask[:, categorical_positions] = (
                category_rng.random_sample(
                    (len(features), len(categorical_positions))
                )
                < rate
            )
        if numeric_positions.size:
            numeric_values = encoder.values[:, numeric_positions]
            numeric_scale = base.ObservedScaler.fit(numeric_values)
            signals = numeric_scale.transform(numeric_values)
            if mechanism == "MAR":
                if len(numeric_positions) < 2:
                    raise ValueError("MAR requires at least two supported numeric features")
                numeric_mask = base.make_mask(
                    signals,
                    "MAR",
                    rate,
                    np.random.RandomState(numeric_seed),
                )
                parameters = {
                    "numeric_mechanism": "MAR",
                    "driver_column": supported[0],
                    "driver_observed": True,
                    "categorical_mechanism": "MCAR",
                }
            elif mechanism == "MNAR":
                numeric_mask = base.make_mask(
                    signals,
                    "MNAR",
                    rate,
                    np.random.RandomState(numeric_seed),
                )
                parameters = {
                    "numeric_mechanism": "legacy logistic self-masking",
                    "direction": "high",
                    "strength": 2.0,
                    "categorical_mechanism": "MCAR",
                }
            else:
                numeric_mask, parameters = make_part2_mnar_mask(
                    encoder.values[:, numeric_positions],
                    mechanism,
                    rate,
                    np.random.RandomState(numeric_seed),
                    direction=direction,  # type: ignore[arg-type]
                    strength=strength,
                    seed=numeric_seed,
                )
                parameters["categorical_mechanism"] = "MCAR"
            mask[:, numeric_positions] = numeric_mask
        else:
            raise ValueError(
                f"{mechanism} requires at least one supported numeric feature"
            )
        parameters.update({
            "categorical_seed": categorical_seed,
            "numeric_seed": numeric_seed,
        })

    repair_empty_mask_rows(mask, np.random.RandomState(_seed(seed, 3)))
    if mechanism == "MAR" and numeric_positions.size:
        mask[:, numeric_positions[0]] = False
    numeric_rate = (
        float(mask[:, numeric_positions].mean()) if numeric_positions.size else None
    )
    categorical_rate = (
        float(mask[:, categorical_positions].mean())
        if categorical_positions.size
        else None
    )
    parameters.update({
        "mechanism": mechanism,
        "target_rate": float(rate),
        "achieved_rate": float(mask.mean()),
        "achieved_numeric_rate": numeric_rate,
        "achieved_categorical_binary_rate": categorical_rate,
        "seed": int(seed),
        "mask_seed": int(seed),
        "numeric_columns": list(supported),
        "non_nfcp_columns": [encoder.columns[i] for i in categorical_positions],
        "mask_sha256": hashlib.sha256(np.packbits(mask).tobytes()).hexdigest(),
        "mask_scope": (
            "numeric mechanism on supported continuous/integer values; "
            "MCAR on categorical/binary features"
        ),
    })
    return mask, parameters


def _metric_arrays(
    method: str,
    masked: np.ndarray,
    raw_masked: pd.DataFrame,
    encoder: base.EncodedFrame,
    scaler: base.ObservedScaler,
    numeric_columns: np.ndarray,
    binary_columns: np.ndarray,
    seed: int,
    *,
    mice_count: int,
    missforest_iterations: int,
    missforest_trees: int,
) -> tuple[np.ndarray, dict[str, object]]:
    started = time.perf_counter()
    diagnostics: dict[str, object] = {}
    if method in {"mean", "median", "knn5", "iterative_single", "nfcp_mi"}:
        mapped = "mice_multiple_NEW" if method == "nfcp_mi" else method
        estimate, _, uncertainty = base._fit_transform_method(
            mapped,
            masked,
            masked,
            seed,
            nfcp_numeric_columns=numeric_columns,
        )
        if method == "nfcp_mi":
            diagnostics["uncertainty_available"] = uncertainty is not None
    elif method == "mice_proper_bootstrap":
        numeric_indices = np.flatnonzero(numeric_columns)
        if not numeric_indices.size:
            raise ValueError("proper MICE requires supported numeric features")
        observed_fill, _, _ = base._fit_transform_method(
            "mean",
            masked,
            masked,
            seed,
            nfcp_numeric_columns=numeric_columns,
        )
        numeric_frame = pd.DataFrame(
            masked[:, numeric_indices],
            columns=[encoder.columns[index] for index in numeric_indices],
        )
        numeric_estimate, uncertainty, diagnostics = proper_mice_completed(
            numeric_frame,
            m=mice_count,
            seed=seed,
        )
        estimate = observed_fill
        estimate[:, numeric_indices] = numeric_estimate.to_numpy()
        diagnostics["uncertainty_available"] = bool(uncertainty.notna().any().any())
    elif method == "missforest":
        classification = classify_experiment_features(raw_masked)
        categorical = tuple(
            classification["nfcp_excluded_categorical_columns"]
            + classification["nfcp_excluded_binary_columns"]
        )
        imputer = MissForestImputer(
            max_iter=missforest_iterations,
            n_estimators=missforest_trees,
            random_state=seed,
            n_jobs=1,
            categorical_columns=categorical,
        )
        completed, diagnostics = imputer.fit_transform(raw_masked)
        estimate = scaler.transform(encoder.encode(completed))
        diagnostics.update({
            "n_estimators": missforest_trees,
            "max_iter": missforest_iterations,
        })
    else:
        raise ValueError(f"Unknown Phase 4 Part 2 method {method!r}")

    diagnostics["runtime_seconds"] = time.perf_counter() - started
    return estimate, diagnostics


def _run_dataset(
    name: str,
    repeat_count: int,
    seed: int,
    max_rows: int,
    mechanisms: tuple[str, ...],
    rates: tuple[float, ...],
    logistic_direction: str,
    logistic_strength: float,
    mice_count: int,
    missforest_iterations: int,
    missforest_trees: int,
) -> tuple[list[dict[str, object]], dict[str, object], list[dict[str, object]]]:
    spec = DATASETS[name]
    dataset_started = time.perf_counter()
    features, target, _ = fetch_dataset(spec, CACHE_DIR)
    features, target = base._stratified_row_cap(
        features, target, max_rows, seed
    )
    target_observed = target.notna()
    features, target = features.loc[target_observed], target.loc[target_observed]
    complete_columns = [
        column for column in features
        if features[column].notna().all()
        and features[column].nunique(dropna=True) > 1
    ]
    features = features.loc[:, complete_columns].reset_index(drop=True)
    if len(features) < 100:
        reason = (
            f"only {len(features)} rows after target/feature eligibility (minimum 100)"
        )
        return [], {
            "name": name,
            "source": spec.source,
            "status": "excluded",
            "reason": reason,
            "n_rows": len(features),
        }, _excluded_scenarios(
            name, repeat_count, seed, mechanisms, rates, reason
        )

    classification = classify_experiment_features(features)
    supported = classification["nfcp_supported_columns"]
    if len(features.columns) < 2:
        reason = "fewer than two complete nonconstant predictor columns"
        return [], {
            "name": name,
            "source": spec.source,
            "status": "excluded",
            "reason": reason,
            "n_rows": len(features),
        }, _excluded_scenarios(
            name, repeat_count, seed, mechanisms, rates, reason
        )
    encoder = base.EncodedFrame.fit_transformer(features)
    numeric_columns = nfcp_numeric_mask(encoder.columns, classification)
    binary_columns = np.asarray(
        [
            classification["feature_type_by_column"].get(column)
            == "binary_numeric"
            for column in encoder.columns
        ],
        dtype=bool,
    )
    rows: list[dict[str, object]] = []
    skipped: list[dict[str, object]] = []
    scenario_records: list[dict[str, object]] = []
    for mechanism_index, mechanism in enumerate(mechanisms):
        for rate_index, rate in enumerate(rates):
            for repeat in range(repeat_count):
                scenario_seed = _seed(seed, list(DATASETS).index(name), mechanism_index, rate_index, repeat)
                try:
                    mask, mechanism_metadata = _mechanism_mask(
                        features,
                        encoder,
                        classification,
                        mechanism,
                        rate,
                        scenario_seed,
                        direction=logistic_direction,
                        strength=logistic_strength,
                    )
                except ValueError as error:
                    skipped_item = {
                        "mechanism": mechanism,
                        "rate": rate,
                        "repeat": repeat,
                        "seed": scenario_seed,
                        "reason": f"{type(error).__name__}: {error}",
                    }
                    skipped.append(skipped_item)
                    scenario_records.append({
                        "dataset": name,
                        **skipped_item,
                        "status": "unsupported",
                    })
                    continue
                preprocessing_started = time.perf_counter()
                try:
                    masked_raw = features.mask(mask)
                    current_encoder, scaler, masked, truth, observed_std = (
                        base._fit_masked_preprocessing(features, mask)
                    )
                except Exception as error:
                    reason = f"{type(error).__name__}: {error}"
                    for method in METHODS:
                        rows.append({
                            "protocol": "synthetic_ground_truth",
                            "dataset": name,
                            "dataset_source": spec.source,
                            "mechanism": mechanism,
                            "mechanism_parameters": json.dumps(
                                mechanism_metadata, sort_keys=True
                            ),
                            "target_missing_rate": rate,
                            "achieved_missing_rate": float(mask.mean()),
                            "repeat": repeat,
                            "seed": seed,
                            "mask_seed": scenario_seed,
                            "mask_sha256": mechanism_metadata["mask_sha256"],
                            "method_seed": _seed(scenario_seed, 100 + METHODS.index(method)),
                            "method": method,
                            "nfcp_applied": method == "nfcp_mi" and bool(numeric_columns.any()),
                            "experiment_status": "failed",
                            "failure_stage": "shared_preprocessing",
                            "failure_reason": reason,
                            "method_runtime_seconds": 0.0,
                            "method_diagnostics": "{}",
                            "n_artificially_masked": int(mask.sum()),
                            "n_maskable_values": int(features.size),
                            "n_features_numeric": int(numeric_columns.sum()),
                            "n_features_categorical": len(
                                classification["nfcp_excluded_categorical_columns"]
                            ),
                            "n_features_binary": int(binary_columns.sum()),
                        })
                    scenario_records.append({
                        "dataset": name,
                        "mechanism": mechanism,
                        "rate": rate,
                        "repeat": repeat,
                        "seed": scenario_seed,
                        "status": "failed",
                        "reason": reason,
                        "mask_sha256": mechanism_metadata["mask_sha256"],
                        "preprocessing_runtime_seconds": (
                            time.perf_counter() - preprocessing_started
                        ),
                    })
                    continue
                numeric_metric_columns = (
                    current_encoder.numeric_columns
                    & ~binary_columns
                    & (observed_std >= 1e-8)
                )
                for method_index, method in enumerate(METHODS):
                    method_seed = _seed(scenario_seed, 100 + method_index)
                    unsupported_reason = (
                        "no supported continuous/integer numeric features"
                        if method in {"nfcp_mi", "mice_proper_bootstrap"}
                        and not numeric_columns.any()
                        else ""
                    )
                    row: dict[str, object] = {
                        "protocol": "synthetic_ground_truth",
                        "dataset": name,
                        "dataset_source": spec.source,
                        "mechanism": mechanism,
                        "mechanism_parameters": json.dumps(
                            mechanism_metadata, sort_keys=True
                        ),
                        "target_missing_rate": rate,
                        "achieved_missing_rate": float(mask.mean()),
                        "repeat": repeat,
                        "seed": seed,
                        "mask_seed": scenario_seed,
                        "mask_sha256": mechanism_metadata["mask_sha256"],
                        "method_seed": method_seed,
                        "method": method,
                        "nfcp_applied": method == "nfcp_mi" and not unsupported_reason,
                        "nfcp_supported_columns": json.dumps(supported),
                        "excluded_binary_columns": json.dumps(
                            classification["nfcp_excluded_binary_columns"]
                        ),
                        "excluded_categorical_columns": json.dumps(
                            classification["nfcp_excluded_categorical_columns"]
                        ),
                        "n_artificially_masked": int(mask.sum()),
                        "n_maskable_values": int(np.isfinite(truth).sum()),
                        "n_features_numeric": int(numeric_columns.sum()),
                        "n_features_categorical": len(
                            classification["nfcp_excluded_categorical_columns"]
                        ),
                        "n_features_binary": int(binary_columns.sum()),
                    }
                    if unsupported_reason:
                        row.update({
                            "experiment_status": "unsupported",
                            "failure_reason": unsupported_reason,
                            "method_diagnostics": "{}",
                            "numeric_rmse": np.nan,
                            "categorical_accuracy": np.nan,
                            "categorical_error_rate": np.nan,
                            "binary_accuracy": np.nan,
                            "n_numeric_evaluated": 0,
                            "n_categorical_evaluated": 0,
                            "n_categorical_unseen": 0,
                            "n_binary_evaluated": 0,
                        })
                    else:
                        method_started = time.perf_counter()
                        try:
                            estimate, diagnostics = _metric_arrays(
                                method,
                                masked,
                                masked_raw,
                                current_encoder,
                                scaler,
                                numeric_columns,
                                binary_columns,
                                method_seed,
                                mice_count=mice_count,
                                missforest_iterations=missforest_iterations,
                                missforest_trees=missforest_trees,
                            )
                            metrics = base._metric_rows(
                                truth,
                                estimate,
                                mask,
                                current_encoder,
                                scaler,
                                numeric_metric_columns=numeric_metric_columns,
                                binary_metric_columns=binary_columns,
                            )
                            row.update({
                                "experiment_status": "completed",
                                "failure_reason": "",
                                "method_runtime_seconds": (
                                    time.perf_counter() - method_started
                                ),
                                **metrics,
                                "method_diagnostics": json.dumps(
                                    diagnostics, sort_keys=True, default=str
                                ),
                            })
                        except Exception as error:
                            row.update({
                                "experiment_status": "failed",
                                "failure_reason": f"{type(error).__name__}: {error}",
                                "method_runtime_seconds": (
                                    time.perf_counter() - method_started
                                ),
                                "method_diagnostics": "{}",
                                "numeric_rmse": np.nan,
                                "categorical_accuracy": np.nan,
                                "categorical_error_rate": np.nan,
                                "binary_accuracy": np.nan,
                                "n_numeric_evaluated": 0,
                                "n_categorical_evaluated": 0,
                                "n_categorical_unseen": 0,
                                "n_binary_evaluated": 0,
                            })
                    rows.append(row)
                scenario_records.append({
                    "dataset": name,
                    "mechanism": mechanism,
                    "rate": rate,
                    "repeat": repeat,
                    "seed": scenario_seed,
                    "status": (
                        "completed"
                        if any(
                            row["experiment_status"] == "completed"
                            for row in rows
                            if row["dataset"] == name
                            and row["mechanism"] == mechanism
                            and row["target_missing_rate"] == rate
                            and row["repeat"] == repeat
                        )
                        else "failed"
                    ),
                    "mask_sha256": mechanism_metadata["mask_sha256"],
                })
    summary = {
        "name": name,
        "source": spec.source,
        "status": (
            "completed"
            if rows and not any(row["experiment_status"] == "failed" for row in rows)
            else "partial"
            if rows and any(row["experiment_status"] == "completed" for row in rows)
            else "failed"
            if rows
            else "no_eligible_scenarios"
        ),
        "reason": "",
        "n_rows": len(features),
        "n_features": len(features.columns),
        "n_supported_numeric_features": int(numeric_columns.sum()),
        "n_categorical_features": len(classification["nfcp_excluded_categorical_columns"]),
        "n_binary_features": int(binary_columns.sum()),
        "supported_numeric_columns": json.dumps(supported),
        "skipped_scenarios": json.dumps(skipped, sort_keys=True),
        "failed_experiments": sum(
            row["experiment_status"] == "failed" for row in rows
        ),
        "unsupported_experiments": sum(
            row["experiment_status"] == "unsupported" for row in rows
        ),
        "runtime_seconds": time.perf_counter() - dataset_started,
    }
    return rows, summary, scenario_records


def run(args: argparse.Namespace) -> Path:
    datasets = args.datasets or tuple(DATASETS)
    unknown = sorted(set(datasets).difference(DATASETS))
    if unknown:
        raise ValueError(f"unknown dataset(s): {unknown}")
    rates = tuple(args.rates)
    if not rates or any(not 0 < rate < 1 for rate in rates):
        raise ValueError("rates must contain values strictly between zero and one")
    mechanisms = tuple(args.mechanisms)
    unknown_mechanisms = sorted(set(mechanisms).difference(MECHANISMS))
    if unknown_mechanisms:
        raise ValueError(f"unknown mechanism(s): {unknown_mechanisms}")
    if args.repeats < 1:
        raise ValueError("--repeats must be at least one")

    output = Path(args.out) if args.out else (
        EXPERIMENTS_DIR
        / "results"
        / f"phase4_part2_{datetime.now(timezone.utc).strftime('%Y%m%dT%H%M%SZ')}"
    )
    if output.exists() and any(output.iterdir()):
        raise FileExistsError(f"refusing to overwrite nonempty output directory {output}")
    output.mkdir(parents=True, exist_ok=True)

    all_rows: list[dict[str, object]] = []
    summaries: list[dict[str, object]] = []
    scenarios: list[dict[str, object]] = []
    run_started = time.perf_counter()
    output_files = {
        "results": output / "experiment_results.csv",
        "datasets": output / "dataset_summary.csv",
        "scenarios": output / "scenario_summary.csv",
        "failures": output / "experiment_failures.csv",
    }
    config = _build_run_config(args, tuple(datasets), rates, mechanisms)
    config_path = output / "run_config.json"
    config_path.write_text(
        json.dumps(config, indent=2, sort_keys=True) + "\n", encoding="utf-8"
    )

    def persist_results() -> None:
        raw_frame = pd.DataFrame(all_rows)
        raw_frame.to_csv(output_files["results"], index=False)
        pd.DataFrame(summaries).to_csv(output_files["datasets"], index=False)
        pd.DataFrame(scenarios).to_csv(output_files["scenarios"], index=False)
        raw_frame.loc[
            raw_frame.get("experiment_status", pd.Series(dtype=str)).eq("failed")
        ].to_csv(output_files["failures"], index=False)

    for name in datasets:
        try:
            rows, summary, dataset_scenarios = _run_dataset(
                name,
                args.repeats,
                args.seed,
                args.max_rows,
                mechanisms,
                rates,
                args.logistic_direction,
                args.logistic_strength,
                args.mice_count,
                args.missforest_iterations,
                args.missforest_trees,
            )
            all_rows.extend(rows)
            summaries.append(summary)
            scenarios.extend(dataset_scenarios)
        except Exception as error:
            reason = f"{type(error).__name__}: {error}"
            summaries.append({
                "name": name,
                "source": DATASETS[name].source,
                "status": "failed",
                "reason": reason,
                "failed_experiments": len(mechanisms) * len(rates) * args.repeats * len(METHODS),
                "runtime_seconds": None,
            })
            for mechanism in mechanisms:
                for rate in rates:
                    for repeat in range(args.repeats):
                        scenario_seed = _seed(
                            args.seed,
                            list(DATASETS).index(name),
                            mechanisms.index(mechanism),
                            rates.index(rate),
                            repeat,
                        )
                        scenarios.append({
                            "dataset": name,
                            "mechanism": mechanism,
                            "rate": rate,
                            "repeat": repeat,
                            "seed": scenario_seed,
                            "status": "failed",
                            "reason": reason,
                        })
                        for method_index, method in enumerate(METHODS):
                            all_rows.append({
                                "protocol": "synthetic_ground_truth",
                                "dataset": name,
                                "dataset_source": DATASETS[name].source,
                                "mechanism": mechanism,
                                "target_missing_rate": rate,
                                "repeat": repeat,
                                "seed": args.seed,
                                "mask_seed": scenario_seed,
                                "method_seed": _seed(scenario_seed, 100 + method_index),
                                "method": method,
                                "experiment_status": "failed",
                                "failure_stage": "dataset_setup",
                                "failure_reason": reason,
                                "method_runtime_seconds": 0.0,
                                "method_diagnostics": "{}",
                            })
        persist_results()

    raw = pd.DataFrame(all_rows)
    summary_frame = pd.DataFrame(summaries)
    failures = raw.loc[
        raw.get("experiment_status", pd.Series(dtype=str)).eq("failed")
    ].copy()
    failures.to_csv(output / "experiment_failures.csv", index=False)
    config["runtime_seconds"] = time.perf_counter() - run_started
    config_path.write_text(
        json.dumps(config, indent=2, sort_keys=True) + "\n", encoding="utf-8"
    )
    print(f"Output directory: {output.resolve()}")
    print(summary_frame.to_string(index=False))
    print(f"Result rows: {len(raw)}; failed experiments: {len(failures)}")
    return output


def parse_args(argv: list[str] | None = None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--datasets", nargs="+", choices=tuple(DATASETS))
    parser.add_argument("--mechanisms", nargs="+", choices=MECHANISMS, default=MECHANISMS)
    parser.add_argument("--rates", nargs="+", type=float, default=PART2_MISSINGNESS_RATES)
    parser.add_argument("--repeats", type=int, default=1)
    parser.add_argument("--seed", type=int, default=42)
    parser.add_argument("--max-rows", type=int, default=5000)
    parser.add_argument("--mice-count", type=int, default=20)
    parser.add_argument("--missforest-iterations", type=int, default=5)
    parser.add_argument("--missforest-trees", type=int, default=50)
    parser.add_argument("--logistic-direction", choices=("high", "low"), default="high")
    parser.add_argument("--logistic-strength", type=float, default=2.0)
    parser.add_argument("--out")
    return parser.parse_args(argv)


if __name__ == "__main__":
    run(parse_args())
