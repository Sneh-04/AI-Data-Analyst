"""Reproducible MCAR/MAR/MNAR imputation benchmark on bundled numeric datasets."""
import argparse
from collections.abc import Callable
from dataclasses import dataclass
import json
import os
import resource
import sys
import time
from pathlib import Path

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "ml-service"))

import numpy as np
import pandas as pd
from scipy.special import expit
from scipy.stats import t, wasserstein_distance
from sklearn.datasets import load_breast_cancer, load_diabetes, load_wine
from sklearn.experimental import enable_iterative_imputer as _enable_iterative_imputer
from sklearn.impute import KNNImputer

from app.services.imputation_config import NFCP_DEFAULT_IMPUTATIONS, make_nfcp_imputer
from app.services.cleaning_service import fill_missing_values
from app.services.imputation_uncertainty import pool_rubins_rules
from benchmark_config import MAIN_MISSINGNESS_MECHANISMS, MAIN_MISSINGNESS_RATES
from common import create_run_directory, save_environment


DEFAULT_MASK_RATES = MAIN_MISSINGNESS_RATES
DEFAULT_TRIALS = 10
DEFAULT_SEED = 42
MECHANISMS = tuple(mechanism.lower() for mechanism in MAIN_MISSINGNESS_MECHANISMS)
PROPENSITY_SLOPE = 1.5
TIMING_WARMUPS = 1
TIMING_REPEATS = 5
N_IMPUTATIONS = NFCP_DEFAULT_IMPUTATIONS


@dataclass(frozen=True)
class MissingnessSample:
    complete_data: pd.DataFrame
    masked_data: pd.DataFrame
    ground_truth: pd.Series
    mask: pd.Series
    propensity: pd.Series


def load_benchmark_datasets():
    """Return bundled, numeric datasets without downloading data."""
    datasets = {
        "diabetes": (load_diabetes(as_frame=True).data, "bmi", "bp"),
        "wine": (load_wine(as_frame=True).data, "alcohol", "malic_acid"),
        "breast_cancer": (
            load_breast_cancer(as_frame=True).data,
            "mean radius",
            "mean texture",
        ),
    }
    return datasets


def _peak_rss_bytes() -> int | None:
    """Return the process peak RSS in bytes when the platform exposes it.

    This is a descriptive, process-level peak measurement rather than a strict
    per-method isolation guarantee, but it gives reproducible values for recorded
    method diagnostics.
    """
    try:
        ru = resource.getrusage(resource.RUSAGE_SELF)
        if hasattr(ru, "ru_maxrss"):
            value = int(ru.ru_maxrss)
            if sys.platform == "darwin":
                return value
            return value * 1024
    except (AttributeError, OSError, ValueError):
        pass
    return None


def _standardized_scores(values: pd.Series, name: str) -> np.ndarray:
    if not pd.api.types.is_numeric_dtype(values.dtype) or pd.api.types.is_bool_dtype(values.dtype):
        raise TypeError(f"{name} must be numeric")
    numeric_values = values.to_numpy(dtype=float)
    if not np.isfinite(numeric_values).all():
        raise ValueError(f"{name} must contain only finite observed values")
    scale = numeric_values.std()
    if scale == 0:
        raise ValueError(f"{name} must vary to define feature-dependent missingness")
    return (numeric_values - numeric_values.mean()) / scale


def missingness_probabilities(
    frame: pd.DataFrame,
    target_column: str,
    rate: float,
    mechanism: str,
    mar_column: str | None = None,
) -> pd.Series:
    """Calibrate logistic propensities to the requested expected missing rate.

    MAR propensities depend only on a fully observed numeric predictor;
    MNAR propensities depend on the fully observed target values. The target
    values are used here only to generate MNAR masks, never passed to imputers.
    """
    if not 0 < rate < 1:
        raise ValueError("rate must be greater than 0 and less than 1")
    if target_column not in frame:
        raise KeyError(f"target column {target_column!r} is not present")
    if mechanism not in (*MECHANISMS, "mcar"):
        raise ValueError("mechanism must be 'mcar', 'mar', or 'mnar'")

    target = frame[target_column]
    eligible = target.notna()
    if not eligible.any():
        raise ValueError("target column has no observed values")
    if mechanism == "mcar":
        probabilities = np.full(len(frame), rate, dtype=float)
    else:
        if mechanism == "mar":
            if mar_column is None:
                raise ValueError("mar_column is required for MAR")
            if mar_column == target_column or mar_column not in frame:
                raise ValueError("MAR predictor must be a different column present in the data")
            predictor = frame[mar_column]
            if predictor.isna().any():
                raise ValueError("MAR predictor must be fully observed")
            scores = _standardized_scores(predictor.loc[eligible], "MAR predictor")
        else:
            scores = _standardized_scores(
                target.loc[eligible], "target column"
            )

        low = -40.0 - PROPENSITY_SLOPE * float(scores.max())
        high = 40.0 - PROPENSITY_SLOPE * float(scores.min())
        for _ in range(80):
            intercept = (low + high) / 2
            if expit(intercept + PROPENSITY_SLOPE * scores).mean() < rate:
                low = intercept
            else:
                high = intercept
        eligible_probabilities = expit(
            ((low + high) / 2) + PROPENSITY_SLOPE * scores
        )
        probabilities = np.zeros(len(frame), dtype=float)
        probabilities[np.flatnonzero(eligible.to_numpy())] = eligible_probabilities

    return pd.Series(probabilities, index=frame.index, name="missingness_propensity")


def simulate_missingness(
    frame: pd.DataFrame,
    target_column: str,
    rate: float,
    mechanism: str,
    seed: int,
    mar_column: str | None = None,
) -> MissingnessSample:
    """Create one reproducible mask while retaining truth outside imputer input."""
    if not frame.index.is_unique:
        raise ValueError("frame index must be unique")
    propensity = missingness_probabilities(
        frame, target_column, rate, mechanism, mar_column=mar_column
    )
    eligible = frame[target_column].notna()
    mask_values = np.zeros(len(frame), dtype=bool)
    rng = np.random.RandomState(seed)
    mask_values[eligible.to_numpy()] = (
        rng.random_sample(int(eligible.sum()))
        < propensity.loc[eligible].to_numpy()
    )
    mask = pd.Series(mask_values, index=frame.index, name="artificially_masked")
    ground_truth = frame[target_column].copy(deep=True)
    complete_data = frame.copy(deep=True)
    masked_data = frame.copy(deep=True)
    masked_data.loc[mask, target_column] = np.nan
    return MissingnessSample(complete_data, masked_data, ground_truth, mask, propensity)


def reconstruction_metrics(
    ground_truth: pd.Series, estimates, evaluation_mask: pd.Series
) -> dict[str, float | int | str]:
    """Score only artificially hidden cells against synthetic ground truth."""
    if not (ground_truth.index.equals(evaluation_mask.index)):
        raise ValueError("ground_truth and evaluation_mask indices must match")
    if evaluation_mask.dtype != bool:
        raise TypeError("evaluation_mask must be boolean")
    if not evaluation_mask.any():
        raise ValueError("evaluation_mask must contain at least one cell")
    truth = ground_truth.loc[evaluation_mask].to_numpy(dtype=float)
    predicted = np.asarray(estimates, dtype=float)
    if predicted.shape == ground_truth.shape:
        predicted = pd.Series(predicted, index=ground_truth.index).loc[evaluation_mask].to_numpy()
    if predicted.shape != truth.shape:
        raise ValueError("estimates must have one value per row or one per evaluated cell")
    if not np.isfinite(truth).all() or not np.isfinite(predicted).all():
        raise ValueError("ground truth and estimates must be finite on evaluation cells")
    errors = predicted - truth
    bias = float(np.mean(errors))
    return {
        "rmse": float(np.sqrt(np.mean(errors**2))),
        "mae": float(np.mean(np.abs(errors))),
        "bias": bias,
        "mean_signed_error": bias,
        "wasserstein_distance": float(wasserstein_distance(truth, predicted)),
        "n_evaluated_values": int(truth.size),
        "evaluation_scope": "synthetic_ground_truth_reconstruction",
    }


def feature_correlation_preservation_metrics(
    original: pd.DataFrame,
    imputed: pd.DataFrame,
) -> dict[str, float | int | list[str]]:
    """Compare Pearson correlation matrices while skipping constant columns.

    The metric is the mean absolute difference between the correlation matrices of
    the original and imputed data, restricted to finite, non-degenerate columns
    shared by both frames. This is a descriptive preservation diagnostic only; it
    does not attempt to score masked cells by itself.
    """
    if original.shape != imputed.shape:
        raise ValueError("original and imputed dataframes must have identical shapes")
    if original.empty:
        return {
            "correlation_matrix_mae": float("nan"),
            "n_valid_correlation_pairs": 0,
            "n_valid_columns": 0,
            "correlation_columns_skipped": [],
        }

    original_numeric = original.select_dtypes(include=[np.number]).copy()
    imputed_numeric = imputed.select_dtypes(include=[np.number]).copy()
    columns = [column for column in original_numeric.columns if column in imputed_numeric.columns]
    kept = []
    for column in columns:
        values = original_numeric[column].to_numpy(dtype=float)
        if np.isfinite(values).sum() < 2:
            continue
        if np.nanstd(values) == 0:
            continue
        kept.append(column)
    if not kept:
        return {
            "correlation_matrix_mae": float("nan"),
            "n_valid_correlation_pairs": 0,
            "n_valid_columns": 0,
            "correlation_columns_skipped": [
                column for column in original_numeric.columns if column not in kept
            ],
        }

    original_matrix = original_numeric[kept].corr(method="pearson")
    imputed_matrix = imputed_numeric[kept].corr(method="pearson")
    diff = np.abs(original_matrix.to_numpy() - imputed_matrix.to_numpy())
    mask = np.isfinite(diff)
    finite = diff[mask]
    n_pairs = int(mask.sum())
    return {
        "correlation_matrix_mae": float(np.mean(finite)) if n_pairs else float("nan"),
        "n_valid_correlation_pairs": n_pairs,
        "n_valid_columns": len(kept),
        "correlation_columns_skipped": [
            column for column in original_numeric.columns if column not in kept
        ],
    }


def _rubin_uncertainty_metrics(
    sample: MissingnessSample,
    target_column: str,
    seed: int,
    draws: int = NFCP_DEFAULT_IMPUTATIONS,
) -> dict[str, float | int | bool | None]:
    """Compute a method-level Rubin pooled interval for the mean masked target value.

    This is only reported when multiple independent posterior draws are available.
    Deterministic baselines return no interval summary.
    """
    if draws < 2 or sample.mask.sum() == 0:
        return {
            "uncertainty_coverage95": None,
            "uncertainty_interval_width95": None,
            "uncertainty_bias": None,
            "uncertainty_mean_estimate": None,
            "uncertainty_ci95_low": None,
            "uncertainty_ci95_high": None,
            "uncertainty_n_draws": draws,
        }

    scaled_data, target_mean, target_scale = _standardize_numeric_input(
        sample.masked_data, target_column
    )
    target_position = list(scaled_data.columns).index(target_column)
    masked_truth = sample.ground_truth.loc[sample.mask].to_numpy(dtype=float)
    truth_target_mean = float(np.mean(masked_truth))
    draw_estimates = []
    within_variances = []
    for draw in range(draws):
        imputer = make_nfcp_imputer(seed + draw, sample_posterior=True)
        imputed_values = imputer.fit_transform(scaled_data)[:, target_position]
        completed = imputed_values * target_scale + target_mean
        draw_masked = completed[sample.mask.to_numpy(dtype=bool)]
        draw_estimates.append(float(np.mean(draw_masked)))
        within_variances.append(float(np.var(draw_masked, ddof=1)) / max(len(draw_masked), 1))
    q_values = np.asarray(draw_estimates, dtype=float)
    pooled = pool_rubins_rules(
        q_values,
        np.asarray(within_variances, dtype=float),
        complete_data_df=float(len(sample.complete_data) - sample.mask.sum()),
        confidence_level=0.95,
    )
    if pooled.confidence_interval is None:
        interval_low = interval_high = None
        coverage = None
    else:
        interval_low, interval_high = pooled.confidence_interval
        coverage = bool(interval_low <= truth_target_mean <= interval_high)
    return {
        "uncertainty_coverage95": coverage,
        "uncertainty_interval_width95": (
            None if interval_low is None or interval_high is None else float(interval_high - interval_low)
        ),
        "uncertainty_bias": None if pooled.estimate is None else float(pooled.estimate - truth_target_mean),
        "uncertainty_mean_estimate": float(pooled.estimate),
        "uncertainty_ci95_low": interval_low,
        "uncertainty_ci95_high": interval_high,
        "uncertainty_n_draws": draws,
    }


def _standardize_numeric_input(masked_data: pd.DataFrame, target_column: str):
    numeric_columns = [
        column for column in masked_data.select_dtypes(include=[np.number]).columns
        if not pd.api.types.is_bool_dtype(masked_data[column].dtype)
        and masked_data[column].notna().any()
    ]
    if target_column not in numeric_columns:
        raise TypeError("target column must be numeric with at least one observed value")
    numeric = masked_data[numeric_columns].astype(float)
    if not np.isfinite(numeric.to_numpy()[~numeric.isna().to_numpy()]).all():
        raise ValueError("numeric benchmark features must not contain infinite values")
    means = numeric.mean()
    scales = numeric.std(ddof=0).replace(0, 1.0).fillna(1.0)
    return (numeric - means) / scales, means[target_column], scales[target_column]


def _measure_methods(
    methods: dict[str, Callable[[], np.ndarray]],
    seed: int,
    timing_warmups: int,
    timing_repeats: int,
) -> tuple[dict[str, np.ndarray], dict[str, list[float]], dict[str, list[int | None]]]:
    """Run unrecorded warm-ups, then time each method in randomized order."""
    order_rng = np.random.RandomState(seed % (2**32))
    method_names = list(methods)
    for method in order_rng.permutation(method_names):
        for _ in range(timing_warmups):
            methods[str(method)]()

    measurements: dict[str, list[float]] = {name: [] for name in method_names}
    memory_measurements: dict[str, list[int | None]] = {name: [] for name in method_names}
    outputs: dict[str, np.ndarray] = {}
    for _ in range(timing_repeats):
        for method in order_rng.permutation(method_names):
            method_name = str(method)
            started = time.perf_counter()
            outputs[method_name] = methods[method_name]()
            measurements[method_name].append(time.perf_counter() - started)
            memory_measurements[method_name].append(_peak_rss_bytes())
    return outputs, measurements, memory_measurements


def evaluate_methods(
    sample: MissingnessSample,
    target_column: str,
    seed: int,
    timing_warmups: int = TIMING_WARMUPS,
    timing_repeats: int = TIMING_REPEATS,
) -> list[dict]:
    """Evaluate every method on the same masked, scaled input and evaluation cells."""
    if sample.mask.sum() == 0:
        raise ValueError("sample has no artificially masked target values")
    if sample.mask.loc[sample.ground_truth.isna()].any():
        raise ValueError("evaluation mask includes values missing before simulation")
    if timing_warmups < 0:
        raise ValueError("timing_warmups must be non-negative")
    if timing_repeats < 1:
        raise ValueError("timing_repeats must be at least one")

    preprocessing_started = time.perf_counter()
    scaled_data, target_mean, target_scale = _standardize_numeric_input(
        sample.masked_data, target_column
    )
    preprocessing_seconds = time.perf_counter() - preprocessing_started
    target_position = list(scaled_data.columns).index(target_column)
    observed_target = scaled_data[target_column].dropna()
    methods = {
        "mean": lambda: scaled_data[target_column].fillna(
            observed_target.mean()
        ).to_numpy(),
        "median": lambda: scaled_data[target_column].fillna(
            observed_target.median()
        ).to_numpy(),
        "knn_k5": lambda: KNNImputer(n_neighbors=5).fit_transform(
            scaled_data
        )[:, target_position],
        "iterative_bayesian_ridge": lambda: make_nfcp_imputer(
            seed,
            sample_posterior=False,
        ).fit_transform(scaled_data)[:, target_position],
        "proposed_iterative_multiple": lambda: fill_missing_values(
            scaled_data, strategy="multiple", random_state=seed
        )[0][target_column].to_numpy(dtype=float),
    }

    outputs, measurements, memory_measurements = _measure_methods(
        methods, seed, timing_warmups, timing_repeats
    )
    method_names = list(methods)

    model_fits = {
        "mean": 0,
        "median": 0,
        "knn_k5": 1,
        "iterative_bayesian_ridge": 1,
        "proposed_iterative_multiple": N_IMPUTATIONS,
    }
    results = []
    for method in method_names:
        elapsed = measurements[method]
        memory_samples = memory_measurements[method]
        estimates = np.asarray(outputs[method], dtype=float) * target_scale + target_mean
        metrics = reconstruction_metrics(sample.ground_truth, estimates, sample.mask)
        median_runtime = float(np.median(elapsed))
        preprocessing_and_method_measurements = [
            value + preprocessing_seconds for value in elapsed
        ]

        completed_frame = sample.masked_data.copy(deep=True)
        completed_frame.loc[sample.mask, target_column] = estimates[sample.mask.to_numpy()]
        correlation_metrics = feature_correlation_preservation_metrics(
            sample.complete_data,
            completed_frame,
        )
        result = {
            "method": method,
            **metrics,
            **correlation_metrics,
            "preprocessing_seconds": preprocessing_seconds,
            "runtime_seconds": median_runtime,
            "runtime_measurements_seconds": json.dumps(elapsed),
            "peak_memory_rss_bytes": (
                max(value for value in memory_samples if value is not None)
                if any(value is not None for value in memory_samples)
                else None
            ),
            "peak_memory_rss_measurements_bytes": json.dumps(memory_samples),
            "preprocessing_and_method_runtime_seconds": float(
                np.median(preprocessing_and_method_measurements)
            ),
            "preprocessing_and_method_runtime_measurements_seconds": json.dumps(
                preprocessing_and_method_measurements
            ),
            "runtime_per_model_fit_seconds": (
                median_runtime / model_fits[method] if model_fits[method] else None
            ),
            "model_fits": model_fits[method],
            "n_imputations": (
                N_IMPUTATIONS if method == "proposed_iterative_multiple" else 1
            ),
            "runtime_warmup_runs": timing_warmups,
            "runtime_repetitions": timing_repeats,
            "runtime_includes": "method fit/imputation only; excludes shared preprocessing and evaluation",
            **{
                f"runtime_repeat_{index + 1}_seconds": value
                for index, value in enumerate(elapsed)
            },
        }
        if method == "proposed_iterative_multiple":
            result.update(
                _rubin_uncertainty_metrics(sample, target_column, seed, draws=N_IMPUTATIONS)
            )
        results.append(result)
    return results


def _mean_std_ci(values: pd.Series) -> tuple[float, float, float, float]:
    numeric = values.dropna().to_numpy(dtype=float)
    mean = float(np.mean(numeric))
    std = float(np.std(numeric, ddof=1)) if len(numeric) > 1 else float("nan")
    if len(numeric) > 1:
        half_width = float(t.ppf(0.975, df=len(numeric) - 1) * std / np.sqrt(len(numeric)))
        return mean, std, mean - half_width, mean + half_width
    return mean, std, float("nan"), float("nan")


def summarize(results: pd.DataFrame) -> pd.DataFrame:
    grouping = ["dataset", "mechanism", "mask_rate", "method"]
    rows = []
    for keys, group in results.groupby(grouping, sort=True):
        row = dict(zip(grouping, keys))
        row["n_trials"] = int(group["trial"].nunique())
        row["mean_realized_missing_rate"] = float(group["realized_missing_rate"].mean())
        for metric in ("rmse", "mae", "bias", "wasserstein_distance"):
            if metric not in group.columns:
                continue
            mean, std, low, high = _mean_std_ci(group[metric])
            row[f"mean_{metric}"] = mean
            row[f"std_{metric}"] = std
            row[f"{metric}_ci95_low"] = low
            row[f"{metric}_ci95_high"] = high
        for metric in (
            "runtime_seconds",
            "preprocessing_and_method_runtime_seconds",
        ):
            mean, std, _, _ = _mean_std_ci(group[metric])
            row[f"mean_{metric}"] = mean
            row[f"std_{metric}"] = std
            row[f"median_{metric}"] = float(group[metric].median())
        rows.append(row)
    return pd.DataFrame(rows)


def summarize_paired_comparisons(results: pd.DataFrame) -> pd.DataFrame:
    """Summarize per-trial paired method differences on identical masks.

    Negative differences favor the proposed method. The t intervals are
    exploratory, unadjusted intervals over repeated masks on each fixed dataset.
    """
    condition_columns = ["dataset", "mechanism", "mask_rate"]
    methods = [
        "mean",
        "median",
        "knn_k5",
        "iterative_bayesian_ridge",
        "proposed_iterative_multiple",
    ]
    expected_methods = set(methods)
    rows = []
    for condition, group in results.groupby(condition_columns, sort=True):
        pivot = group.pivot(
            index="trial",
            columns="method",
            values=["rmse", "mae", "wasserstein_distance"],
        )
        if set(pivot.columns.get_level_values("method")) != expected_methods:
            raise ValueError(f"incomplete method results for condition {condition}")
        if pivot.isna().any().any():
            raise ValueError(f"missing paired trial results for condition {condition}")

        for metric in ("rmse", "mae", "wasserstein_distance"):
            metric_values = pivot[metric]
            proposed = metric_values["proposed_iterative_multiple"]
            for baseline in methods:
                if baseline == "proposed_iterative_multiple":
                    continue
                differences = proposed - metric_values[baseline]
                mean, std, low, high = _mean_std_ci(differences)
                rows.append({
                    **dict(zip(condition_columns, condition)),
                    "metric": metric,
                    "baseline": baseline,
                    "n_trials": len(differences),
                    "mean_proposed_minus_baseline": mean,
                    "std_paired_difference": std,
                    "paired_difference_ci95_low": low,
                    "paired_difference_ci95_high": high,
                })
    return pd.DataFrame(rows)


def run_benchmark(
    datasets=None,
    mechanisms=MECHANISMS,
    mask_rates=DEFAULT_MASK_RATES,
    trials=DEFAULT_TRIALS,
    seed=DEFAULT_SEED,
    timing_warmups=TIMING_WARMUPS,
    timing_repeats=TIMING_REPEATS,
) -> pd.DataFrame:
    all_datasets = load_benchmark_datasets()
    selected = list(all_datasets) if datasets is None else list(datasets)
    if not selected:
        raise ValueError("at least one dataset must be selected")
    if len(selected) != len(set(selected)):
        raise ValueError("datasets must not contain duplicates")
    unknown = sorted(set(selected) - set(all_datasets))
    if unknown:
        raise ValueError(f"unknown dataset(s): {', '.join(unknown)}")
    if trials < 1:
        raise ValueError("trials must be at least 1")
    if timing_warmups < 0:
        raise ValueError("timing_warmups must be non-negative")
    if timing_repeats < 1:
        raise ValueError("timing_repeats must be at least one")
    if not mechanisms or len(mechanisms) != len(set(mechanisms)):
        raise ValueError("select one or more unique missingness mechanisms")
    if not set(mechanisms).issubset(set(MECHANISMS)):
        raise ValueError(
            f"mechanisms must be selected from {', '.join(MECHANISMS)}"
        )
    if (
        not mask_rates
        or len(mask_rates) != len(set(mask_rates))
        or any(not np.isfinite(rate) or not 0 < rate < 1 for rate in mask_rates)
    ):
        raise ValueError("mask rates must be between 0 and 1")

    rows = []
    for dataset_index, dataset_name in enumerate(selected):
        frame, target, mar_column = all_datasets[dataset_name]
        for mechanism_index, mechanism in enumerate(mechanisms):
            for rate_index, rate in enumerate(mask_rates):
                for trial in range(trials):
                    trial_seed = (
                        seed
                        + 100_000 * dataset_index
                        + 10_000 * mechanism_index
                        + 100 * rate_index
                        + trial
                    )
                    sample = simulate_missingness(
                        frame,
                        target,
                        rate,
                        mechanism,
                        trial_seed,
                        mar_column=mar_column if mechanism == "mar" else None,
                    )
                    evaluations = evaluate_methods(
                        sample,
                        target,
                        trial_seed,
                        timing_warmups=timing_warmups,
                        timing_repeats=timing_repeats,
                    )
                    actual_rate = float(sample.mask.sum() / frame[target].notna().sum())
                    for result in evaluations:
                        rows.append({
                            "dataset": dataset_name,
                            "mechanism": mechanism,
                            "mask_rate": rate,
                            "trial": trial,
                            "seed": trial_seed,
                            "n_rows": len(frame),
                            "n_masked": int(sample.mask.sum()),
                            "realized_missing_rate": actual_rate,
                            **result,
                        })
    return pd.DataFrame(rows)


def _parse_args():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--datasets", nargs="+", choices=load_benchmark_datasets(), default=None)
    parser.add_argument("--mask-rates", nargs="+", type=float, default=DEFAULT_MASK_RATES)
    parser.add_argument("--mechanisms", nargs="+", choices=MECHANISMS, default=MECHANISMS)
    parser.add_argument("--trials", type=int, default=DEFAULT_TRIALS)
    parser.add_argument("--seed", type=int, default=DEFAULT_SEED)
    parser.add_argument(
        "--output-dir",
        type=Path,
        default=None,
    )
    return parser.parse_args()


def _prepare_output_dir(output_dir: Path | None) -> Path:
    if output_dir is None:
        return create_run_directory(
            Path(__file__).parent / "results", "imputation_benchmark"
        )
    output_dir = output_dir.expanduser()
    if output_dir.exists() and any(output_dir.iterdir()):
        raise FileExistsError(f"Output directory is not empty: {output_dir}")
    output_dir.mkdir(parents=True, exist_ok=True)
    return output_dir


if __name__ == "__main__":
    args = _parse_args()
    output_dir = _prepare_output_dir(args.output_dir)
    results = run_benchmark(
        datasets=args.datasets,
        mechanisms=args.mechanisms,
        mask_rates=args.mask_rates,
        trials=args.trials,
        seed=args.seed,
    )
    raw_path = output_dir / "imputation_benchmark_raw.csv"
    summary_path = output_dir / "imputation_benchmark_summary.csv"
    comparisons_path = output_dir / "imputation_benchmark_comparisons.csv"
    report_path = output_dir / "imputation_benchmark_report.md"
    results.to_csv(raw_path, index=False)
    summary = summarize(results)
    summary.to_csv(summary_path, index=False)
    comparisons = summarize_paired_comparisons(results)
    comparisons.to_csv(comparisons_path, index=False)
    all_datasets = load_benchmark_datasets()
    summary_wide = summary.pivot(
        index=["dataset", "mechanism", "mask_rate"],
        columns="method",
        values="mean_rmse",
    )
    proposed = summary_wide["proposed_iterative_multiple"]
    win_rows = []
    for baseline in (
        "mean",
        "median",
        "knn_k5",
        "iterative_bayesian_ridge",
    ):
        win_rows.append({
            "comparison": f"proposed lower mean RMSE than {baseline}",
            "conditions_won": int((proposed < summary_wide[baseline]).sum()),
            "conditions_total": len(summary_wide),
        })
    comparison_counts = []
    for (metric, baseline), group in comparisons.groupby(["metric", "baseline"], sort=True):
        comparison_counts.append({
            "metric": metric,
            "baseline": baseline,
            "paired_95_ci_below_zero": int((group["paired_difference_ci95_high"] < 0).sum()),
            "paired_95_ci_above_zero": int((group["paired_difference_ci95_low"] > 0).sum()),
            "paired_95_ci_includes_zero": int(
                (
                    (group["paired_difference_ci95_low"] <= 0)
                    & (group["paired_difference_ci95_high"] >= 0)
                ).sum()
            ),
            "conditions": len(group),
        })
    dataset_descriptions = [
        f"{name}: target `{all_datasets[name][1]}`, MAR predictor `{all_datasets[name][2]}`"
        for name in sorted(results["dataset"].unique())
    ]
    report = "\n".join([
        "# Missing-data imputation benchmark",
        "",
        f"Datasets: {', '.join(sorted(results['dataset'].unique()))}.",
        "Targets and MAR predictors: " + "; ".join(dataset_descriptions) + ".",
        f"Mechanisms: {', '.join(args.mechanisms)}; seeds start at {args.seed}; "
        f"trials per condition: {args.trials}.",
        f"Configured mask rates: {', '.join(f'{rate:.0%}' for rate in args.mask_rates)}.",
        "",
        "Metrics are computed only on artificially masked, originally observed target values. "
        "Per-method error CIs are t-based 95% intervals over repeated masks on each fixed dataset; "
        "they do not quantify uncertainty across datasets or populations. Paired comparisons are "
        "exploratory and unadjusted. These experimental intervals are distinct from multiple-"
        "imputation uncertainty.",
        "",
        f"Runtime uses {TIMING_WARMUPS} unrecorded warm-up per method and "
        f"{TIMING_REPEATS} timed calls per trial/mask, summarized by the median. "
        "Preprocessing and evaluation are excluded from method runtime; a separate "
        "preprocessing-plus-method figure adds the shared preprocessing time. Methods use the same masked "
        "input, and method order is shuffled for each timing repetition. Runtime is descriptive "
        "and has no confidence interval. The proposed method uses five iterative posterior "
        "draws versus one deterministic iterative fit for the iterative baseline; per-fit "
        "normalization is not an equal-compute-budget comparison.",
        "",
        "## Proposed-method comparisons",
        "",
        "Counts below compare condition-level mean RMSEs; they are descriptive, not significance tests.",
        "",
        pd.DataFrame(win_rows).to_markdown(index=False),
        "",
        "## Paired method differences",
        "",
        "Differences are proposed minus baseline (negative favors proposed). These are "
        "exploratory, unadjusted paired t-based 95% intervals over identical trial masks; "
        "they are not confirmatory significance tests.",
        "",
        pd.DataFrame(comparison_counts).to_markdown(index=False),
        "",
        f"Per-condition paired intervals: `{comparisons_path.name}`.",
        "",
        "## Results by condition and method",
        "",
        summary.to_markdown(index=False, floatfmt=".4f"),
        "",
    ])
    report_path.write_text(report, encoding="utf-8")
    save_environment({
        "imputation_benchmark": {
            "seed": args.seed,
            "trials": args.trials,
            "mask_rates": list(args.mask_rates),
            "mechanisms": list(args.mechanisms),
            "timing_warmups": TIMING_WARMUPS,
            "timing_repetitions": TIMING_REPEATS,
            "imputations": N_IMPUTATIONS,
            "runtime_scope": "method fit/imputation; separate shared preprocessing and evaluation",
            "methods": {
                "proposed_iterative_multiple": {
                    "model": "BayesianRidge",
                    "sample_posterior": True,
                    "max_iter": 10,
                    "draws": N_IMPUTATIONS,
                },
                "iterative_bayesian_ridge": {
                    "model": "BayesianRidge",
                    "sample_posterior": False,
                    "max_iter": 10,
                    "fits": 1,
                },
                "knn_k5": {"n_neighbors": 5},
            },
        }
    }, output_dir=output_dir)
    print(f"Output directory: {output_dir.resolve()}")
    print(f"Raw trials: {raw_path} ({len(results)} method-trial rows)")
    print(f"Summary: {summary_path} ({len(summary)} condition-method rows)")
    print(f"Paired comparisons: {comparisons_path} ({len(comparisons)} rows)")
    print(report)
