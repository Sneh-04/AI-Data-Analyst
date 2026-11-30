"""Downstream predictive evaluation for registered classification and regression datasets."""

from __future__ import annotations

import argparse
import hashlib
import json
import os
import resource
import subprocess
import sys
import tempfile
import time
from pathlib import Path
from typing import Any, Callable, Sequence

import numpy as np
import pandas as pd
from sklearn.ensemble import RandomForestClassifier, RandomForestRegressor
from sklearn.linear_model import LinearRegression, LogisticRegression
from sklearn.metrics import (
    accuracy_score,
    average_precision_score,
    f1_score,
    mean_absolute_error,
    mean_squared_error,
    precision_score,
    r2_score,
    recall_score,
    roc_auc_score,
)
from sklearn.model_selection import train_test_split

ROOT_DIR = Path(__file__).resolve().parents[1]
if str(ROOT_DIR / "ml-service") not in sys.path:
    sys.path.insert(0, str(ROOT_DIR / "ml-service"))
if str(Path(__file__).resolve().parent) not in sys.path:
    sys.path.insert(0, str(Path(__file__).resolve().parent))

from app.services.imputation_config import NFCP_DEFAULT_IMPUTATIONS, make_nfcp_imputer  # noqa: E402
from benchmark_config import MAIN_MISSINGNESS_MECHANISMS  # noqa: E402
from common import create_run_directory, save_environment  # noqa: E402
from datasets.registry import (  # noqa: E402
    CACHE_DIR,
    DATASETS,
    dataset_frame_sha256,
    fetch_dataset,
)
from phase4_part2_methods import MissForestImputer  # noqa: E402
from run_real_datasets import ObservedScaler, _fit_transform_method, make_mask  # noqa: E402

CLASSIFICATION_METHODS = (
    "complete_data",
    "mean",
    "median",
    "knn5",
    "iterative_single",
    "mice_proper",
    "missforest",
    "nfcp_mi",
)
CLASSIFICATION_MODELS = ("logistic_regression", "random_forest")
REGRESSION_MODELS = ("linear_regression", "random_forest")
DOWNSTREAM_RF_TREES = 30
MISSFOREST_TREES = 15
MISSFOREST_MAX_ITER = 2
KNN_NATIVE_THREAD_LIMIT = 1
KNN_WORKING_MEMORY_MIB = 128
OLS_RELATIVE_SINGULAR_VALUE_CUTOFF = 1e-6


def _process_peak_rss_bytes() -> int | None:
    try:
        peak = int(resource.getrusage(resource.RUSAGE_SELF).ru_maxrss)
        return peak if sys.platform == "darwin" else peak * 1024
    except (AttributeError, OSError, ValueError):
        return None


def _source_provenance() -> dict[str, Any]:
    revision = subprocess.run(
        ["git", "rev-parse", "HEAD"],
        cwd=ROOT_DIR,
        check=True,
        capture_output=True,
        text=True,
    ).stdout.strip()
    status = subprocess.run(
        ["git", "status", "--porcelain", "--untracked-files=all"],
        cwd=ROOT_DIR,
        check=True,
        capture_output=True,
        text=True,
    ).stdout
    source_files = (
        Path(__file__).resolve(),
        ROOT_DIR / "experiments" / "run_downstream_evaluation.py",
        ROOT_DIR / "experiments" / "run_real_datasets.py",
        ROOT_DIR / "experiments" / "phase4_part2_methods.py",
        ROOT_DIR / "experiments" / "benchmark_config.py",
        ROOT_DIR / "experiments" / "common.py",
        ROOT_DIR / "experiments" / "datasets" / "registry.py",
        ROOT_DIR / "ml-service" / "app" / "services" / "imputation_config.py",
    )
    return {
        "git_commit": revision,
        "worktree_dirty": bool(status),
        "worktree_status_sha256": hashlib.sha256(status.encode("utf-8")).hexdigest(),
        "source_file_sha256": {
            str(path.relative_to(ROOT_DIR)): hashlib.sha256(path.read_bytes()).hexdigest()
            for path in source_files
        },
    }


def _dataset_names(task_filter: str | None = None) -> list[str]:
    available = [
        name
        for name, spec in DATASETS.items()
        if task_filter is None or spec.task_type == task_filter
        if spec.n_numeric >= 2
    ]
    if not available:
        return []
    return sorted(available)


def _encode_split(
    train_frame: pd.DataFrame,
    test_frame: pd.DataFrame,
) -> tuple[np.ndarray, np.ndarray, np.ndarray, np.ndarray]:
    train_values, test_values, train_observed, test_observed = _numeric_split_values(
        train_frame, test_frame
    )
    scaler = ObservedScaler.fit(train_values)
    return (
        scaler.transform(train_values),
        scaler.transform(test_values),
        train_observed,
        test_observed,
    )


def _numeric_split_values(
    train_frame: pd.DataFrame,
    test_frame: pd.DataFrame,
) -> tuple[np.ndarray, np.ndarray, np.ndarray, np.ndarray]:
    if not train_frame.columns.equals(test_frame.columns):
        raise ValueError("Train and test feature columns must match.")
    if not all(pd.api.types.is_numeric_dtype(dtype) for dtype in train_frame.dtypes):
        raise TypeError("Downstream imputation currently supports numeric predictors only.")
    train_values = train_frame.to_numpy(dtype=float, copy=True)
    test_values = test_frame.to_numpy(dtype=float, copy=True)
    if np.isinf(train_values).any() or np.isinf(test_values).any():
        raise ValueError("Predictor data must not contain infinity.")
    medians = np.nanmedian(train_values, axis=0)
    all_missing = np.flatnonzero(~np.isfinite(medians))
    if all_missing.size:
        raise ValueError(
            "Training predictor(s) have no observed values: "
            + ", ".join(str(train_frame.columns[index]) for index in all_missing)
        )
    train_missing = ~np.isfinite(train_values)
    test_missing = ~np.isfinite(test_values)
    train_observed = ~train_missing
    test_observed = ~test_missing
    train_values[train_missing] = np.broadcast_to(medians, train_values.shape)[train_missing]
    test_values[test_missing] = np.broadcast_to(medians, test_values.shape)[test_missing]
    return train_values, test_values, train_observed, test_observed


def _scale_masked_split(
    train_values: np.ndarray,
    test_values: np.ndarray,
    train_mask: np.ndarray,
    test_mask: np.ndarray,
) -> tuple[np.ndarray, np.ndarray, np.ndarray, np.ndarray]:
    train_masked = np.array(train_values, dtype=float, copy=True)
    test_masked = np.array(test_values, dtype=float, copy=True)
    train_masked[train_mask] = np.nan
    test_masked[test_mask] = np.nan
    scaler = ObservedScaler.fit(train_masked)
    return (
        scaler.transform(train_values),
        scaler.transform(test_values),
        scaler.transform(train_masked),
        scaler.transform(test_masked),
    )


def _model_for(task_type: str, model_name: str, seed: int):
    if task_type == "classification":
        if model_name == "logistic_regression":
            return LogisticRegression(max_iter=2000, random_state=seed)
        if model_name == "random_forest":
            return RandomForestClassifier(
                n_estimators=DOWNSTREAM_RF_TREES,
                random_state=seed,
                n_jobs=1,
                class_weight="balanced",
            )
    if task_type == "regression":
        if model_name == "linear_regression":
            return LinearRegression()
        if model_name == "random_forest":
            return RandomForestRegressor(
                n_estimators=DOWNSTREAM_RF_TREES, random_state=seed, n_jobs=1
            )
    raise ValueError(f"Unsupported model {model_name!r} for task type {task_type!r}.")


def _classification_metrics(y_true: np.ndarray, y_pred: np.ndarray, probabilities: np.ndarray | None) -> dict[str, float]:
    unique = np.unique(y_true)
    if unique.size < 2:
        return {
            "accuracy": float(accuracy_score(y_true, y_pred)),
            "precision": float(precision_score(y_true, y_pred, average="macro", zero_division=0)),
            "recall": float(recall_score(y_true, y_pred, average="macro", zero_division=0)),
            "f1": float(f1_score(y_true, y_pred, average="macro", zero_division=0)),
            "roc_auc": np.nan,
            "pr_auc": np.nan,
        }
    if unique.size == 2:
        positive_label = unique[1]
        precision = precision_score(y_true, y_pred, pos_label=positive_label, average="binary", zero_division=0)
        recall = recall_score(y_true, y_pred, pos_label=positive_label, average="binary", zero_division=0)
        f1 = f1_score(y_true, y_pred, pos_label=positive_label, average="binary", zero_division=0)
        metrics: dict[str, float] = {
            "accuracy": float(accuracy_score(y_true, y_pred)),
            "precision": float(precision),
            "recall": float(recall),
            "f1": float(f1),
        }
        if probabilities is not None and probabilities.ndim == 2 and probabilities.shape[1] >= 2:
            metrics["roc_auc"] = float(roc_auc_score(y_true == positive_label, probabilities[:, 1]))
            metrics["pr_auc"] = float(average_precision_score(y_true == positive_label, probabilities[:, 1]))
        else:
            metrics["roc_auc"] = np.nan
            metrics["pr_auc"] = np.nan
        return metrics

    metrics = {
        "accuracy": float(accuracy_score(y_true, y_pred)),
        "precision": float(precision_score(y_true, y_pred, average="macro", zero_division=0)),
        "recall": float(recall_score(y_true, y_pred, average="macro", zero_division=0)),
        "f1": float(f1_score(y_true, y_pred, average="macro", zero_division=0)),
        "roc_auc": np.nan,
        "pr_auc": np.nan,
    }
    if probabilities is not None and probabilities.ndim == 2:
        try:
            metrics["roc_auc"] = float(roc_auc_score(y_true, probabilities, multi_class="ovr", average="macro"))
        except ValueError:
            metrics["roc_auc"] = np.nan
        try:
            classes = np.unique(y_true)
            indicators = np.column_stack([y_true == label for label in classes])
            metrics["pr_auc"] = float(average_precision_score(indicators, probabilities, average="macro"))
        except ValueError:
            metrics["pr_auc"] = np.nan
    return metrics


def _evaluate_prediction_model(
    task_type: str,
    train_matrix: np.ndarray,
    test_matrix: np.ndarray,
    y_train: np.ndarray,
    y_test: np.ndarray,
    model_name: str,
    seed: int,
) -> dict[str, float]:
    if not np.isfinite(train_matrix).all() or not np.isfinite(test_matrix).all():
        raise ValueError("downstream evaluation requires all feature values to be finite before model fitting")
    if task_type == "regression" and model_name == "linear_regression":
        center = train_matrix.mean(axis=0)
        centered_train = train_matrix - center
        _, singular_values, right_vectors = np.linalg.svd(
            centered_train, full_matrices=False
        )
        if singular_values.size:
            retained = (
                singular_values
                > singular_values[0] * OLS_RELATIVE_SINGULAR_VALUE_CUTOFF
            )
        else:
            retained = np.zeros(0, dtype=bool)
        components = right_vectors[retained]
        train_projection = centered_train @ components.T
        test_projection = (test_matrix - center) @ components.T
        if components.shape[0]:
            model = LinearRegression()
            model.fit(train_projection, y_train)
            predictions = model.predict(test_projection)
        else:
            predictions = np.full(test_matrix.shape[0], float(np.mean(y_train)))
    else:
        model = _model_for(task_type, model_name, seed)
        model.fit(train_matrix, y_train)
        predictions = model.predict(test_matrix)
    if task_type == "classification":
        probabilities = None
        if hasattr(model, "predict_proba"):
            probabilities = model.predict_proba(test_matrix)
        return _classification_metrics(np.asarray(y_test), np.asarray(predictions), probabilities)

    predictions = np.asarray(predictions, dtype=float)
    y_test = np.asarray(y_test, dtype=float)
    return {
        "mae": float(mean_absolute_error(y_test, predictions)),
        "rmse": float(np.sqrt(mean_squared_error(y_test, predictions))),
        "r2": float(r2_score(y_test, predictions)),
    }


def _aggregate_draw_metrics(draw_metrics: Sequence[dict[str, float]]) -> dict[str, float | int]:
    if not draw_metrics:
        raise ValueError("At least one draw metric is required for aggregation.")
    names = sorted({metric for result in draw_metrics for metric in result})
    aggregated: dict[str, float | int] = {"n_draws": len(draw_metrics)}
    for metric_name in names:
        values = [float(result[metric_name]) for result in draw_metrics if np.isfinite(result.get(metric_name, np.nan))]
        if not values:
            aggregated[metric_name] = np.nan
            aggregated[f"{metric_name}_std"] = np.nan
            continue
        aggregated[metric_name] = float(np.mean(values))
        aggregated[f"{metric_name}_std"] = float(np.std(values, ddof=1)) if len(values) > 1 else 0.0
    return aggregated


def _draw_diagnostics(
    completed_draws: Sequence[tuple[np.ndarray, np.ndarray]],
    train_masked: np.ndarray,
    test_masked: np.ndarray,
    method: str,
    seed: int,
) -> list[dict[str, int | float | None]]:
    if not completed_draws:
        raise ValueError("At least one completed dataset is required for diagnostics.")
    train_missing = ~np.isfinite(train_masked)
    test_missing = ~np.isfinite(test_masked)
    train_observed = ~train_missing
    test_observed = ~test_missing
    first_train, first_test = completed_draws[0]
    diagnostics: list[dict[str, int | float | None]] = []
    for draw_index, (train_completed, test_completed) in enumerate(completed_draws):
        if method == "nfcp_mi":
            draw_seed: int | None = seed + draw_index
        elif method == "mice_proper":
            draw_seed = seed + 200 + draw_index
        elif method == "iterative_single":
            draw_seed = seed
        else:
            draw_seed = None

        train_differences = train_completed[train_missing] != first_train[train_missing]
        test_differences = test_completed[test_missing] != first_test[test_missing]
        deltas = []
        if train_missing.any():
            deltas.append(
                np.abs(train_completed[train_missing] - first_train[train_missing])
            )
        if test_missing.any():
            deltas.append(
                np.abs(test_completed[test_missing] - first_test[test_missing])
            )
        finite_deltas = np.concatenate(deltas) if deltas else np.empty(0, dtype=float)
        finite_deltas = finite_deltas[np.isfinite(finite_deltas)]
        diagnostics.append({
            "draw_index": draw_index,
            "imputer_random_state": draw_seed,
            "train_missing_cells": int(train_missing.sum()),
            "test_missing_cells": int(test_missing.sum()),
            "train_missing_cells_filled": int(np.isfinite(train_completed[train_missing]).sum()),
            "test_missing_cells_filled": int(np.isfinite(test_completed[test_missing]).sum()),
            "observed_cells_changed": int(
                np.count_nonzero(train_completed[train_observed] != train_masked[train_observed])
                + np.count_nonzero(test_completed[test_observed] != test_masked[test_observed])
            ),
            "train_missing_cells_different_from_draw_0": (
                int(np.count_nonzero(train_differences)) if draw_index else 0
            ),
            "test_missing_cells_different_from_draw_0": (
                int(np.count_nonzero(test_differences)) if draw_index else 0
            ),
            "max_abs_missing_cell_delta_from_draw_0": (
                float(finite_deltas.max()) if finite_deltas.size and draw_index else 0.0
            ),
        })
    return diagnostics


def _json_metric_records(
    draw_metrics: Sequence[dict[str, float]],
) -> str:
    records = [
        {
            "draw_index": draw_index,
            "metrics": {
                name: float(value) if np.isfinite(value) else None
                for name, value in metrics.items()
            },
        }
        for draw_index, metrics in enumerate(draw_metrics)
    ]
    return json.dumps(records, sort_keys=True, allow_nan=False)


def _deduplicate_rows(rows: list[dict[str, Any]]) -> list[dict[str, Any]]:
    frame = pd.DataFrame(rows)
    keys = ["dataset", "mechanism", "missing_rate", "seed", "method", "model"]
    if not frame.empty and all(key in frame for key in keys):
        frame = frame.drop_duplicates(subset=keys, keep="last")
    return frame.to_dict(orient="records")


def _write_rows(path: Path, rows: list[dict[str, Any]]) -> None:
    frame = pd.DataFrame(_deduplicate_rows(rows))
    temporary_path: Path | None = None
    try:
        with tempfile.NamedTemporaryFile(
            mode="w",
            encoding="utf-8",
            newline="",
            dir=path.parent,
            prefix=f".{path.name}.",
            suffix=".tmp",
            delete=False,
        ) as temporary_file:
            temporary_path = Path(temporary_file.name)
            frame.to_csv(temporary_file, index=False)
        os.replace(temporary_path, path)
    finally:
        if temporary_path is not None:
            temporary_path.unlink(missing_ok=True)


def _write_comparison_figures(
    output_dir: Path,
    classification_df: pd.DataFrame,
    regression_df: pd.DataFrame,
) -> None:
    import matplotlib.pyplot as plt

    method_order = list(CLASSIFICATION_METHODS)
    colors = dict(zip(method_order, plt.get_cmap("tab10").colors, strict=False))

    if not classification_df.empty:
        completed = classification_df[classification_df["status"] == "completed"]
        metrics = ("accuracy", "roc_auc")
        models = [model for model in CLASSIFICATION_MODELS if model in completed["model"].unique()]
        fig, axes = plt.subplots(
            len(metrics), len(models), figsize=(6.2 * len(models), 4.4 * len(metrics)),
            squeeze=False, sharex=True,
        )
        for row_index, metric in enumerate(metrics):
            for col_index, model in enumerate(models):
                axis = axes[row_index, col_index]
                metric_rows = completed[
                    (completed["model"] == model) & np.isfinite(completed[metric])
                ]
                grouped = metric_rows.groupby(["method", "missing_rate"])[metric].agg(
                    ["mean", "std"]
                )
                for method in method_order:
                    if method not in grouped.index.get_level_values("method"):
                        continue
                    method_rows = grouped.loc[method].sort_index()
                    axis.errorbar(
                        method_rows.index.to_numpy(dtype=float),
                        method_rows["mean"].to_numpy(dtype=float),
                        yerr=method_rows["std"].fillna(0).to_numpy(dtype=float),
                        marker="o",
                        linewidth=1.5,
                        capsize=2,
                        color=colors[method],
                        label=method,
                    )
                axis.set_title(f"{model.replace('_', ' ').title()} — {metric.upper()}")
                axis.set_ylabel(metric.upper())
                axis.grid(True, alpha=0.25)
                axis.set_xticks(sorted(completed["missing_rate"].unique()))
                if row_index == len(metrics) - 1:
                    axis.set_xlabel("Synthetic missingness rate")
        handles, labels = axes[0, 0].get_legend_handles_labels()
        if handles:
            fig.legend(handles, labels, loc="upper center", ncol=4, frameon=False)
        fig.suptitle("Downstream classification by imputation method", y=1.02)
        fig.tight_layout(rect=(0, 0, 1, 0.94))
        fig.savefig(output_dir / "classification_comparison.png", dpi=180, bbox_inches="tight")
        plt.close(fig)

    if not regression_df.empty:
        completed = regression_df[regression_df["status"] == "completed"]
        metrics = ("mae", "rmse", "r2")
        models = [model for model in REGRESSION_MODELS if model in completed["model"].unique()]
        fig, axes = plt.subplots(
            len(metrics), len(models), figsize=(6.2 * len(models), 4.0 * len(metrics)),
            squeeze=False, sharex=True,
        )
        for row_index, metric in enumerate(metrics):
            for col_index, model in enumerate(models):
                axis = axes[row_index, col_index]
                metric_rows = completed[
                    (completed["model"] == model) & np.isfinite(completed[metric])
                ]
                grouped = metric_rows.groupby(["method", "missing_rate"])[metric].agg(
                    ["mean", "std"]
                )
                for method in method_order:
                    if method not in grouped.index.get_level_values("method"):
                        continue
                    method_rows = grouped.loc[method].sort_index()
                    axis.errorbar(
                        method_rows.index.to_numpy(dtype=float),
                        method_rows["mean"].to_numpy(dtype=float),
                        yerr=method_rows["std"].fillna(0).to_numpy(dtype=float),
                        marker="o",
                        linewidth=1.5,
                        capsize=2,
                        color=colors[method],
                        label=method,
                    )
                axis.set_title(f"{model.replace('_', ' ').title()} — {metric.upper()}")
                axis.set_ylabel(metric.upper())
                axis.grid(True, alpha=0.25)
                axis.set_xticks(sorted(completed["missing_rate"].unique()))
                if row_index == len(metrics) - 1:
                    axis.set_xlabel("Synthetic missingness rate")
        handles, labels = axes[0, 0].get_legend_handles_labels()
        if handles:
            fig.legend(handles, labels, loc="upper center", ncol=4, frameon=False)
        fig.suptitle("Downstream regression by imputation method", y=1.02)
        fig.tight_layout(rect=(0, 0, 1, 0.95))
        fig.savefig(output_dir / "regression_comparison.png", dpi=180, bbox_inches="tight")
        plt.close(fig)


def _write_interpretation_report(
    output_dir: Path,
    classification_df: pd.DataFrame,
    regression_df: pd.DataFrame,
) -> None:
    lines = [
        "# Downstream evaluation: descriptive findings",
        "",
        "These summaries are descriptive, unweighted averages over completed dataset,",
        "mechanism, missingness-rate, and seed rows. Plot error bars are standard",
        "deviations across those rows, not confidence intervals. Multiple-imputation",
        "draw variation is separately stored in each raw row's `*_std` metrics and",
        "`draw_metrics_json`; it is not a confidence interval.",
        "",
        "## Classification",
        "",
    ]
    method_order = list(CLASSIFICATION_METHODS)

    def add_findings(frame: pd.DataFrame, metrics: Sequence[str]) -> None:
        completed = frame[frame["status"] == "completed"] if not frame.empty else frame
        if completed.empty:
            lines.append("No completed rows.")
            return
        failures = frame[frame["status"] != "completed"]
        lines.append(
            f"Completed rows: {len(completed)}; failed method/model rows: {len(failures)}."
        )
        lines.append(
            "- Scope: datasets="
            + ", ".join(sorted(completed["dataset"].unique()))
            + "; mechanisms="
            + ", ".join(sorted(completed["mechanism"].unique()))
            + "; rates="
            + ", ".join(f"{value:g}" for value in sorted(completed["missing_rate"].unique()))
            + "; seeds="
            + ", ".join(str(value) for value in sorted(completed["seed"].unique()))
            + "."
        )
        if not failures.empty:
            examples = failures.groupby(["method", "failure_reason"], dropna=False).size()
            for (method, reason), count in examples.sort_values(ascending=False).head(8).items():
                lines.append(f"- Failure ({method}, {count} rows): {reason}")
        grouped = completed.groupby(["method", "model"])[list(metrics)].mean()
        higher_is_better = {"accuracy", "precision", "recall", "f1", "roc_auc", "r2"}
        for metric in metrics:
            values = grouped[metric].dropna()
            if values.empty:
                continue
            best_index = values.idxmax() if metric in higher_is_better else values.idxmin()
            lines.append(
                f"- {metric}: descriptively best mean is `{best_index[0]}` / "
                f"`{best_index[1]}` ({values.loc[best_index]:.4g}); not a confirmatory ranking."
            )
        if "method" in completed and "model" in completed:
            lines.append(
                f"- Evaluated downstream models: {', '.join(sorted(completed['model'].unique()))}."
            )
        if "complete_data" not in completed["method"].unique():
            lines.append("No complete-data pairs are available for descriptive differences.")
            return
        pairing = ["dataset", "mechanism", "missing_rate", "seed", "model"]
        paired = completed.pivot_table(
            index=pairing, columns="method", values=list(metrics), aggfunc="first"
        )
        for metric in metrics:
            if (metric, "complete_data") not in paired.columns:
                continue
            for method in method_order:
                if method == "complete_data" or (metric, method) not in paired.columns:
                    continue
                delta = paired[(metric, method)] - paired[(metric, "complete_data")]
                delta = delta.dropna()
                if delta.empty:
                    continue
                worst_index = delta.idxmin() if metric in higher_is_better else delta.idxmax()
                best_index = delta.idxmax() if metric in higher_is_better else delta.idxmin()
                condition = (
                    f"dataset={worst_index[0]}, mechanism={worst_index[1]}, "
                    f"rate={worst_index[2]:g}, seed={worst_index[3]}, model={worst_index[4]}"
                )
                best_condition = (
                    f"dataset={best_index[0]}, mechanism={best_index[1]}, "
                    f"rate={best_index[2]:g}, seed={best_index[3]}, model={best_index[4]}"
                )
                lines.append(
                    f"- Paired {metric} Δ vs complete-data for `{method}`: mean "
                    f"{delta.mean():+.4g}; best observed Δ {delta.loc[best_index]:+.4g} "
                    f"({best_condition}); worst observed Δ {delta.loc[worst_index]:+.4g} "
                    f"({condition}). Descriptive comparison only."
                )

    add_findings(
        classification_df,
        ("accuracy", "precision", "recall", "f1", "roc_auc"),
    )
    lines.extend(["", "## Regression", ""])
    add_findings(regression_df, ("mae", "rmse", "r2"))
    lines.extend([
        "",
        "## Interpretation limits",
        "",
        "- Predictive utility is not evidence that missing cells were accurately recovered.",
        "- NFCP-MI here is an implementation of the configured Bayesian chained-equations "
        "imputer, not a newly invented algorithm. Its behavior depends on numeric-only "
        "predictors, the imputation model, draw count, and these datasets and conditions.",
        "- Reported draw spread describes variation among imputed datasets; it is not "
        "sampling uncertainty for the population-level predictive metric.",
        "- Results are exploratory. No non-inferiority margin or confirmatory claim is used.",
        "",
    ])
    (output_dir / "interpretation.md").write_text("\n".join(lines), encoding="utf-8")


def _evaluate_method_draws(
    method: str,
    train_masked: np.ndarray,
    test_masked: np.ndarray,
    seed: int,
    n_imputations: int = NFCP_DEFAULT_IMPUTATIONS,
) -> list[tuple[np.ndarray, np.ndarray]]:
    if method == "complete_data":
        raise ValueError("Complete-data matrices must be supplied separately.")

    if method == "knn5":
        from threadpoolctl import threadpool_limits
        from sklearn import config_context

        with threadpool_limits(limits=KNN_NATIVE_THREAD_LIMIT), config_context(
            working_memory=KNN_WORKING_MEMORY_MIB
        ):
            train_completed, test_completed, _ = _fit_transform_method(
                method,
                train_masked,
                test_masked,
                seed,
                nfcp_numeric_columns=np.ones(train_masked.shape[1], dtype=bool),
            )
        return [(train_completed, test_completed)]

    if method in {"mean", "median"}:
        train_completed, test_completed, _ = _fit_transform_method(
            method,
            train_masked,
            test_masked,
            seed,
            nfcp_numeric_columns=np.ones(train_masked.shape[1], dtype=bool),
        )
        return [(train_completed, test_completed)]

    if method == "iterative_single":
        from sklearn.experimental import enable_iterative_imputer as _enable_iterative_imputer  # noqa: F401
        from sklearn.impute import IterativeImputer
        from sklearn.linear_model import BayesianRidge

        if not np.isfinite(train_masked).any(axis=0).all():
            raise ValueError("Single iterative imputation has a predictor with no observed training values.")
        imputer = IterativeImputer(
            estimator=BayesianRidge(),
            sample_posterior=False,
            max_iter=20,
            imputation_order="ascending",
            random_state=seed,
        )
        imputer.fit(train_masked)
        train_completed = imputer.transform(train_masked)
        test_completed = imputer.transform(test_masked)
        train_observed = np.isfinite(train_masked)
        test_observed = np.isfinite(test_masked)
        train_completed[train_observed] = train_masked[train_observed]
        test_completed[test_observed] = test_masked[test_observed]
        return [(train_completed, test_completed)]

    if method == "mice_proper":
        from sklearn.experimental import enable_iterative_imputer as _enable_iterative_imputer  # noqa: F401
        from sklearn.impute import IterativeImputer
        from sklearn.linear_model import BayesianRidge

        rng = np.random.RandomState(seed + 100)
        draws: list[tuple[np.ndarray, np.ndarray]] = []
        for draw_index in range(n_imputations):
            bootstrap_indices = rng.choice(
                train_masked.shape[0], size=train_masked.shape[0], replace=True
            )
            bootstrap_train = train_masked[bootstrap_indices]
            if not np.isfinite(bootstrap_train).any(axis=0).all():
                raise ValueError(
                    "Proper MICE bootstrap produced a predictor with no observed training values."
                )
            imputer = IterativeImputer(
                estimator=BayesianRidge(),
                sample_posterior=True,
                max_iter=20,
                imputation_order="random",
                random_state=seed + 200 + draw_index,
            )
            imputer.fit(bootstrap_train)
            train_completed = imputer.transform(train_masked)
            test_completed = imputer.transform(test_masked)
            train_observed = np.isfinite(train_masked)
            test_observed = np.isfinite(test_masked)
            train_completed[train_observed] = train_masked[train_observed]
            test_completed[test_observed] = test_masked[test_observed]
            draws.append((train_completed, test_completed))
        return draws

    if method == "missforest":
        train_df = pd.DataFrame(train_masked, columns=[f"f{index}" for index in range(train_masked.shape[1])])
        test_df = pd.DataFrame(test_masked, columns=train_df.columns)
        imputer = MissForestImputer(
            max_iter=MISSFOREST_MAX_ITER,
            n_estimators=MISSFOREST_TREES,
            random_state=seed,
            n_jobs=1,
        )
        train_completed, _ = imputer.fit_transform(train_df)
        test_completed = imputer.transform(test_df)
        return [(train_completed.to_numpy(dtype=float), test_completed.to_numpy(dtype=float))]

    if method == "nfcp_mi":
        results: list[tuple[np.ndarray, np.ndarray]] = []
        for draw_index in range(n_imputations):
            imputer = make_nfcp_imputer(
                seed + draw_index,
                sample_posterior=True,
                skip_complete=True,
            )
            train_completed = imputer.fit_transform(train_masked)
            test_completed = imputer.transform(test_masked)
            train_observed = np.isfinite(train_masked)
            test_observed = np.isfinite(test_masked)
            train_completed[train_observed] = train_masked[train_observed]
            test_completed[test_observed] = test_masked[test_observed]
            results.append((train_completed, test_completed))
        return results

    raise ValueError(f"Unsupported downstream method {method!r}.")


def _task_rows(
    dataset_name: str,
    task_type: str,
    mechanisms: Sequence[str],
    rates: Sequence[float],
    seeds: Sequence[int],
    methods: Sequence[str],
    models: Sequence[str],
    n_imputations: int = NFCP_DEFAULT_IMPUTATIONS,
    progress_callback: Callable[[list[dict[str, Any]]], None] | None = None,
    completed_conditions: set[tuple[str, float, int]] | None = None,
) -> list[dict[str, Any]]:
    spec = DATASETS[dataset_name]
    features, target, fetched = fetch_dataset(spec, CACHE_DIR)
    data_digest = dataset_frame_sha256(features, target)
    numeric_columns = [
        column for column in features.columns
        if pd.api.types.is_numeric_dtype(features[column].dtype)
    ]
    if dataset_name == "house_prices" and "Id" in numeric_columns:
        numeric_columns.remove("Id")
    if len(numeric_columns) < 2:
        raise ValueError(
            f"Dataset {dataset_name!r} has fewer than two eligible numeric predictors."
        )
    excluded_categorical = [
        str(column) for column in features.columns if column not in numeric_columns
    ]
    features = features.loc[:, numeric_columns].copy()
    y = target.astype(str) if task_type == "classification" else pd.to_numeric(target, errors="coerce")
    if task_type == "classification" and y.nunique() < 2:
        raise ValueError(f"Dataset {dataset_name!r} does not contain both classes for classification.")
    if task_type == "regression" and not np.isfinite(y.to_numpy(dtype=float)).all():
        raise ValueError(f"Dataset {dataset_name!r} has non-finite regression targets.")

    rows: list[dict[str, Any]] = []
    for seed in seeds:
        X_train, X_test, y_train, y_test = train_test_split(
            features,
            y,
            test_size=0.25,
            random_state=seed,
            stratify=y if task_type == "classification" else None,
        )
        train_values, test_values, train_observed, test_observed = _numeric_split_values(
            X_train, X_test
        )
        y_train_values = (
            y_train.to_numpy(dtype=str)
            if task_type == "classification"
            else y_train.to_numpy(dtype=float)
        )
        y_test_values = (
            y_test.to_numpy(dtype=str)
            if task_type == "classification"
            else y_test.to_numpy(dtype=float)
        )
        train_target_distribution = json.dumps(
            y_train.value_counts(normalize=True, dropna=False).sort_index().to_dict()
            if task_type == "classification"
            else {
                "mean": float(y_train.mean()),
                "std": float(y_train.std()),
                "min": float(y_train.min()),
                "max": float(y_train.max()),
            },
            sort_keys=True,
        )
        test_target_distribution = json.dumps(
            y_test.value_counts(normalize=True, dropna=False).sort_index().to_dict()
            if task_type == "classification"
            else {
                "mean": float(y_test.mean()),
                "std": float(y_test.std()),
                "min": float(y_test.min()),
                "max": float(y_test.max()),
            },
            sort_keys=True,
        )
        native_missingness_rate = float(
            X_train.isna().to_numpy().sum() + X_test.isna().to_numpy().sum()
        ) / max(1, X_train.size + X_test.size)
        mask_scaler = ObservedScaler.fit(train_values)
        mask_train_values = mask_scaler.transform(train_values)
        mask_test_values = mask_scaler.transform(test_values)
        for mechanism in mechanisms:
            for rate in rates:
                condition = (str(mechanism), float(rate), int(seed))
                if completed_conditions and condition in completed_conditions:
                    continue
                mechanism_index = list(MAIN_MISSINGNESS_MECHANISMS).index(mechanism)
                rate_key = int(round(float(rate) * 100))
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
                    mask_train_values, mechanism, rate, np.random.RandomState(train_mask_seed)
                ) & train_observed
                test_mask = make_mask(
                    mask_test_values, mechanism, rate, np.random.RandomState(test_mask_seed)
                ) & test_observed
                (
                    train_original,
                    test_original,
                    train_masked,
                    test_masked,
                ) = _scale_masked_split(
                    train_values, test_values, train_mask, test_mask
                )
                train_mask_sha256 = hashlib.sha256(
                    np.packbits(train_mask, axis=None).tobytes()
                ).hexdigest()
                test_mask_sha256 = hashlib.sha256(
                    np.packbits(test_mask, axis=None).tobytes()
                ).hexdigest()
                train_missing_fraction = float(np.isnan(train_masked).mean())
                test_missing_fraction = float(np.isnan(test_masked).mean())
                for method in methods:
                    imputation_started = time.perf_counter()
                    try:
                        if method == "complete_data":
                            completed_draws = [(train_original, test_original)]
                        else:
                            completed_draws = _evaluate_method_draws(
                                method,
                                train_masked,
                                test_masked,
                                imputation_seed,
                                n_imputations=n_imputations,
                            )
                        imputation_runtime = time.perf_counter() - imputation_started
                    except (ValueError, RuntimeError, FloatingPointError) as error:
                        for model_name in models:
                            rows.append({
                                "dataset": dataset_name,
                                "task_type": task_type,
                                "dataset_id": spec.data_id,
                                "dataset_version": spec.version,
                                "dataset_source": fetched.get("source", "unknown"),
                                "dataset_sha256": data_digest,
                                "target_column_excluded": spec.target_column,
                                "mechanism": mechanism,
                                "missing_rate": float(rate),
                                "seed": int(seed),
                                "method": method,
                                "model": model_name,
                                "status": "failed",
                                "failure_reason": f"{type(error).__name__}: {error}",
                                "train_n": int(len(X_train)),
                                "test_n": int(len(X_test)),
                                "n_predictors": len(numeric_columns),
                                "excluded_categorical_predictors": json.dumps(excluded_categorical),
                                "train_mask_seed": train_mask_seed,
                                "test_mask_seed": test_mask_seed,
                                "imputation_seed": imputation_seed,
                                "downstream_seed": downstream_seed,
                                "train_mask_sha256": train_mask_sha256,
                                "test_mask_sha256": test_mask_sha256,
                            })
                        continue
                    draw_diagnostics_json = json.dumps(
                        _draw_diagnostics(
                            completed_draws,
                            train_masked,
                            test_masked,
                            method,
                            imputation_seed,
                        ),
                        sort_keys=True,
                        allow_nan=False,
                    )
                    for model_name in models:
                        prediction_started = time.perf_counter()
                        try:
                            draw_metrics = [
                                _evaluate_prediction_model(
                                    task_type,
                                    train_completed,
                                    test_completed,
                                    y_train_values,
                                    y_test_values,
                                    model_name,
                                    downstream_seed,
                                )
                                for train_completed, test_completed in completed_draws
                            ]
                            prediction_runtime = time.perf_counter() - prediction_started
                        except (ValueError, RuntimeError, FloatingPointError) as error:
                            rows.append({
                                "dataset": dataset_name,
                                "task_type": task_type,
                                "dataset_id": spec.data_id,
                                "dataset_version": spec.version,
                                "dataset_source": fetched.get("source", "unknown"),
                                "dataset_sha256": data_digest,
                                "target_column_excluded": spec.target_column,
                                "mechanism": mechanism,
                                "missing_rate": float(rate),
                                "seed": int(seed),
                                "method": method,
                                "model": model_name,
                                "status": "failed",
                                "failure_reason": f"{type(error).__name__}: {error}",
                                "train_n": int(len(X_train)),
                                "test_n": int(len(X_test)),
                                "n_predictors": len(numeric_columns),
                                "excluded_categorical_predictors": json.dumps(excluded_categorical),
                                "train_mask_seed": train_mask_seed,
                                "test_mask_seed": test_mask_seed,
                                "imputation_seed": imputation_seed,
                                "downstream_seed": downstream_seed,
                                "train_mask_sha256": train_mask_sha256,
                                "test_mask_sha256": test_mask_sha256,
                            })
                            continue
                        aggregated = _aggregate_draw_metrics(draw_metrics)
                        row = {
                            "dataset": dataset_name,
                            "task_type": task_type,
                            "dataset_id": spec.data_id,
                            "dataset_version": spec.version,
                            "dataset_source": fetched.get("source", "unknown"),
                            "dataset_sha256": data_digest,
                            "target_column_excluded": spec.target_column,
                            "mechanism": mechanism,
                            "missing_rate": float(rate),
                            "seed": int(seed),
                            "method": method,
                            "model": model_name,
                            "status": "completed",
                            "train_n": int(len(X_train)),
                            "test_n": int(len(X_test)),
                            "n_predictors": len(numeric_columns),
                            "excluded_categorical_predictors": json.dumps(excluded_categorical),
                            "native_missingness_rate": native_missingness_rate,
                            "mask_target_rate": float(rate),
                            "train_mask_seed": train_mask_seed,
                            "test_mask_seed": test_mask_seed,
                            "imputation_seed": imputation_seed,
                            "downstream_seed": downstream_seed,
                            "train_mask_sha256": train_mask_sha256,
                            "test_mask_sha256": test_mask_sha256,
                            "n_imputations": n_imputations if method in {"mice_proper", "nfcp_mi"} else 1,
                            "imputation_runtime_seconds": float(imputation_runtime),
                            "prediction_runtime_seconds": float(prediction_runtime),
                            "process_peak_rss_bytes": _process_peak_rss_bytes(),
                            "train_target_distribution": train_target_distribution,
                            "test_target_distribution": test_target_distribution,
                            "train_missing_fraction": train_missing_fraction,
                            "test_missing_fraction": test_missing_fraction,
                            "draw_metrics_json": _json_metric_records(draw_metrics),
                            "draw_diagnostics_json": draw_diagnostics_json,
                        }
                        row.update({key: value for key, value in aggregated.items()})
                        rows.append(row)
                if progress_callback is not None:
                    progress_callback(rows)
    return rows


def run_downstream_experiments(
    *,
    datasets: Sequence[str] | None = None,
    task_filter: str | None = None,
    mechanisms: Sequence[str] = MAIN_MISSINGNESS_MECHANISMS,
    rates: Sequence[float] = (0.10, 0.20, 0.30, 0.40, 0.50),
    seeds: Sequence[int] = (1, 2),
    pilot: bool = False,
    n_imputations: int = NFCP_DEFAULT_IMPUTATIONS,
    output_root: str | Path | None = None,
    resume_dir: str | Path | None = None,
) -> Path:
    if datasets is None:
        dataset_names = _dataset_names(task_filter)
    else:
        dataset_names = list(datasets)
    unknown = sorted(set(dataset_names).difference(DATASETS))
    if unknown:
        raise ValueError(f"Unknown registered dataset(s): {unknown}")
    if n_imputations < 2:
        raise ValueError("n_imputations must be at least two for multiple imputation.")
    if not seeds:
        raise ValueError("At least one random seed is required.")
    if not mechanisms or not rates:
        raise ValueError("At least one mechanism and one missingness rate are required.")
    unsupported_mechanisms = sorted(
        set(mechanisms).difference(MAIN_MISSINGNESS_MECHANISMS)
    )
    if unsupported_mechanisms:
        raise ValueError(f"Unsupported missingness mechanisms: {unsupported_mechanisms}")
    invalid_rates = [rate for rate in rates if not 0 < float(rate) < 1]
    if invalid_rates:
        raise ValueError(f"Missingness rates must be between zero and one: {invalid_rates}")
    if not dataset_names:
        filtered = task_filter or "all"
        if resume_dir is not None:
            raise ValueError("Cannot resume a run with no registered datasets.")
        output_dir = create_run_directory(
            output_root or Path(__file__).resolve().parent / "results",
            "downstream_evaluation",
        )
        run_started = time.perf_counter()
        save_environment(output_dir=output_dir)
        summary = {"task_filter": filtered, "n_classification_rows": 0, "n_regression_rows": 0, "datasets": []}
        with open(output_dir / "summary.json", "w") as fh:
            json.dump(summary, fh, indent=2, sort_keys=True)
        pd.DataFrame(columns=["dataset", "task_type"]).to_csv(output_dir / "classification_results.csv", index=False)
        pd.DataFrame(columns=["dataset", "task_type"]).to_csv(output_dir / "regression_results.csv", index=False)
        with open(output_dir / "config.json", "w") as fh:
            json.dump({"datasets": [], "task_filter": filtered, "mechanisms": list(mechanisms), "rates": [float(rate) for rate in rates], "seeds": list(seeds), "pilot": bool(pilot), "n_imputations": n_imputations}, fh, indent=2, sort_keys=True)
        return output_dir
    if pilot:
        dataset_names = dataset_names[:3]
        rates = tuple(sorted(set(float(rate) for rate in rates))[:3])
        seeds = tuple(seeds[:2])
        n_imputations = min(n_imputations, 5)

    output_dir = (
        Path(resume_dir).expanduser().resolve()
        if resume_dir is not None
        else create_run_directory(
            output_root or Path(__file__).resolve().parent / "results",
            "downstream_evaluation",
        )
    )
    if resume_dir is not None:
        if not output_dir.is_dir() or not (output_dir / "config.json").is_file():
            raise ValueError(f"Cannot resume: {output_dir} is not a downstream run directory.")
        existing_config = json.loads((output_dir / "config.json").read_text(encoding="utf-8"))
        expected = {
            "datasets": list(dataset_names),
            "mechanisms": list(mechanisms),
            "rates": [float(rate) for rate in rates],
            "seeds": [int(seed) for seed in seeds],
            "n_imputations": int(n_imputations),
            "task_filter": task_filter,
            "pilot": bool(pilot),
        }
        mismatches = {
            key: (existing_config.get(key), value)
            for key, value in expected.items()
            if existing_config.get(key) != value
        }
        if mismatches:
            raise ValueError(
                f"Cannot resume with a different experiment configuration: {mismatches}"
            )
    run_started = time.perf_counter()
    if resume_dir is None:
        save_environment(output_dir=output_dir)
    config = {
        "datasets": dataset_names,
        "task_filter": task_filter,
        "mechanisms": list(mechanisms),
        "rates": [float(rate) for rate in rates],
        "seeds": list(seeds),
        "pilot": bool(pilot),
        "n_imputations": int(n_imputations),
        "predictors": "numeric OpenML predictors only; target excluded",
        "native_missing_values": "filled with training-fold medians before synthetic masking; test medians are never used",
        "synthetic_mask_preprocessing": "mask generation uses training-fitted scaling; imputation scaling is refit on visible training values after the synthetic mask is applied",
        "complete_data_baseline": "same train/test split and synthetic mask condition; no synthetic cells hidden, native missing predictors filled from training-fold medians",
        "train_test_split": {
            "test_size": 0.25,
            "classification_stratified": True,
            "random_state": "dataset-level seed",
        },
        "seed_derivation": "numpy SeedSequence([seed, dataset_id, mechanism_index, rate_percent, stream_id]) to uint32 for train mask, test mask, imputation, and downstream model",
        "downstream_model_parameters": {
            "logistic_regression": {
                "max_iter": 2000,
                "solver": "lbfgs (scikit-learn default)",
                "class_weight": None,
                "random_state": "derived downstream seed",
            },
            "classification_random_forest": {
                "n_estimators": DOWNSTREAM_RF_TREES,
                "class_weight": "balanced",
                "n_jobs": 1,
                "random_state": "derived downstream seed",
                "other_parameters": "scikit-learn defaults",
            },
            "linear_regression": {
                "solver": "train-only centered truncated-SVD OLS",
                "relative_singular_value_cutoff": OLS_RELATIVE_SINGULAR_VALUE_CUTOFF,
            },
            "regression_random_forest": {
                "n_estimators": DOWNSTREAM_RF_TREES,
                "n_jobs": 1,
                "random_state": "derived downstream seed",
                "other_parameters": "scikit-learn defaults",
            },
        },
        "linear_regression_solver": f"train-only centered truncated-SVD OLS with relative singular-value cutoff {OLS_RELATIVE_SINGULAR_VALUE_CUTOFF:g}",
        "mask_policy": "one independent train and test mask per dataset/mechanism/rate/seed, shared by every method and downstream model",
        "multiple_imputation_prediction": "fit/evaluate a downstream model separately on each completed dataset; report mean and sample SD of predictive metrics; no Rubin pooling",
        "memory_measurement": "process-wide peak RSS high-water mark; repeated on result rows and run status, not isolated per-method allocation",
        "random_forest_trees": DOWNSTREAM_RF_TREES,
        "missforest_n_estimators": MISSFOREST_TREES,
        "missforest_max_iter": MISSFOREST_MAX_ITER,
        "knn_native_thread_limit": KNN_NATIVE_THREAD_LIMIT,
        "knn_working_memory_mib": KNN_WORKING_MEMORY_MIB,
        "single_iterative_estimator": "sklearn IterativeImputer(estimator=BayesianRidge(), sample_posterior=False, max_iter=20, ascending)",
        "proper_mice_estimator": "sklearn IterativeImputer(estimator=BayesianRidge(), sample_posterior=True, max_iter=20, random order) with bootstrap-resampled training rows per draw",
        "draw_metrics_storage": "draw_metrics_json and draw_diagnostics_json columns in classification_results.csv and regression_results.csv",
        "source_provenance": _source_provenance(),
    }
    if resume_dir is None:
        with open(output_dir / "config.json", "w") as fh:
            json.dump(config, fh, indent=2, sort_keys=True)

    def read_rows(path: Path) -> list[dict[str, Any]]:
        return pd.read_csv(path).replace({np.nan: None}).to_dict(orient="records") if path.is_file() and path.stat().st_size > 1 else []

    classification_rows: list[dict[str, Any]] = read_rows(output_dir / "classification_results.csv")
    regression_rows: list[dict[str, Any]] = read_rows(output_dir / "regression_results.csv")
    dataset_failures: list[dict[str, str]] = []
    classification_path = output_dir / "classification_results.csv"
    regression_path = output_dir / "regression_results.csv"
    if resume_dir is None:
        pd.DataFrame().to_csv(classification_path, index=False)
        pd.DataFrame().to_csv(regression_path, index=False)
    (output_dir / "run_status.json").write_text(
        json.dumps({"status": "in_progress", "completed_datasets": []}, indent=2),
        encoding="utf-8",
    )
    for dataset_name in dataset_names:
        spec = DATASETS[dataset_name]
        existing_rows = classification_rows if spec.task_type == "classification" else regression_rows
        expected_pairs = {
            (method, model)
            for method in CLASSIFICATION_METHODS
            for model in (
                CLASSIFICATION_MODELS
                if spec.task_type == "classification"
                else REGRESSION_MODELS
            )
        }
        completed_conditions: set[tuple[str, float, int]] = set()
        if existing_rows:
            dataset_rows = pd.DataFrame(existing_rows)
            dataset_rows = dataset_rows[dataset_rows["dataset"] == dataset_name]
            for condition_key, condition_rows in dataset_rows.groupby(
                ["mechanism", "missing_rate", "seed"], dropna=False
            ):
                observed_pairs = set(zip(condition_rows["method"], condition_rows["model"]))
                if (
                    expected_pairs.issubset(observed_pairs)
                    and condition_rows["status"].eq("completed").all()
                ):
                    completed_conditions.add(
                        (str(condition_key[0]), float(condition_key[1]), int(condition_key[2]))
                    )
        try:
            if spec.task_type == "classification":
                classification_rows = _deduplicate_rows([
                    *classification_rows,
                    *_task_rows(
                        dataset_name,
                        task_type="classification",
                        mechanisms=mechanisms,
                        rates=rates,
                        seeds=seeds,
                        methods=CLASSIFICATION_METHODS,
                        models=CLASSIFICATION_MODELS,
                        n_imputations=n_imputations,
                        progress_callback=lambda current: _write_rows(
                            classification_path, [*classification_rows, *current]
                        ),
                        completed_conditions=completed_conditions,
                    ),
                ])
            elif spec.task_type == "regression":
                regression_rows = _deduplicate_rows([
                    *regression_rows,
                    *_task_rows(
                        dataset_name,
                        task_type="regression",
                        mechanisms=mechanisms,
                        rates=rates,
                        seeds=seeds,
                        methods=CLASSIFICATION_METHODS,
                        models=REGRESSION_MODELS,
                        n_imputations=n_imputations,
                        progress_callback=lambda current: _write_rows(
                            regression_path, [*regression_rows, *current]
                        ),
                        completed_conditions=completed_conditions,
                    ),
                ])
        except Exception as error:
            dataset_failures.append({
                "dataset": dataset_name,
                "task_type": spec.task_type,
                "failure_reason": f"{type(error).__name__}: {error}",
            })
        classification_df = pd.DataFrame(classification_rows)
        regression_df = pd.DataFrame(regression_rows)
        _write_rows(classification_path, classification_rows)
        _write_rows(regression_path, regression_rows)
        (output_dir / "run_status.json").write_text(
            json.dumps(
                {
                    "status": "in_progress",
                    "completed_datasets": [
                        name for name in dataset_names[: dataset_names.index(dataset_name) + 1]
                    ],
                    "dataset_failures": dataset_failures,
                },
                indent=2,
                sort_keys=True,
            ),
            encoding="utf-8",
        )
        print(
            f"completed {dataset_name}: classification_rows={len(classification_rows)} "
            f"regression_rows={len(regression_rows)}",
            flush=True,
        )

    classification_df = pd.DataFrame(classification_rows)
    regression_df = pd.DataFrame(regression_rows)
    metric_names = (
        ("accuracy", "precision", "recall", "f1", "roc_auc", "pr_auc")
        if not classification_df.empty
        else ()
    )
    if not classification_df.empty:
        classification_summary = (
            classification_df[classification_df["status"] == "completed"]
            .groupby(["dataset", "mechanism", "missing_rate", "method", "model"], dropna=False)
            [list(metric_names)]
            .agg(["mean", "std", "count"])
        )
        classification_summary.to_csv(output_dir / "classification_summary.csv")
        paired = classification_df[classification_df["status"] == "completed"].pivot_table(
            index=["dataset", "mechanism", "missing_rate", "seed", "model"],
            columns="method",
            values="accuracy",
        )
        if "complete_data" in paired:
            paired_differences = paired.subtract(paired["complete_data"], axis=0).drop(
                columns=["complete_data"]
            )
            paired_differences.to_csv(output_dir / "classification_paired_accuracy_vs_complete.csv")
    if not regression_df.empty:
        regression_summary = (
            regression_df[regression_df["status"] == "completed"]
            .groupby(["dataset", "mechanism", "missing_rate", "method", "model"], dropna=False)
            [["mae", "rmse", "r2"]]
            .agg(["mean", "std", "count"])
        )
        regression_summary.to_csv(output_dir / "regression_summary.csv")
        paired = regression_df[regression_df["status"] == "completed"].pivot_table(
            index=["dataset", "mechanism", "missing_rate", "seed", "model"],
            columns="method",
            values="rmse",
        )
        if "complete_data" in paired:
            paired_differences = paired.subtract(paired["complete_data"], axis=0).drop(
                columns=["complete_data"]
            )
            paired_differences.to_csv(output_dir / "regression_paired_rmse_vs_complete.csv")
    _write_comparison_figures(output_dir, classification_df, regression_df)
    _write_interpretation_report(output_dir, classification_df, regression_df)
    if dataset_failures:
        pd.DataFrame(dataset_failures).to_csv(output_dir / "dataset_failures.csv", index=False)
    with open(output_dir / "run_status.json", "w") as fh:
        json.dump(
            {
                "status": "completed_with_failures" if dataset_failures else "completed",
                "dataset_failures": dataset_failures,
                "runtime_seconds": time.perf_counter() - run_started,
                "process_peak_rss_bytes": _process_peak_rss_bytes(),
            },
            fh,
            indent=2,
            sort_keys=True,
        )
    with open(output_dir / "summary.json", "w") as fh:
        json.dump(
            {
                "n_classification_rows": int(len(classification_df)),
                "n_regression_rows": int(len(regression_df)),
                "classification_datasets": [
                    name for name in dataset_names if DATASETS[name].task_type == "classification"
                ],
                "classification_methods": list(CLASSIFICATION_METHODS),
                "regression_datasets": sorted({row["dataset"] for row in regression_rows}),
                "n_imputations": n_imputations,
                "n_classification_failed": int(
                    (classification_df["status"] == "failed").sum()
                ) if "status" in classification_df else 0,
                "n_regression_failed": int(
                    (regression_df["status"] == "failed").sum()
                ) if "status" in regression_df else 0,
                "dataset_failures": dataset_failures,
                "runtime_seconds": time.perf_counter() - run_started,
                "process_peak_rss_bytes": _process_peak_rss_bytes(),
            },
            fh,
            indent=2,
            sort_keys=True,
        )
    return output_dir


def _build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description="Run downstream classification/regression evaluation jobs for imputation methods.")
    parser.add_argument("--datasets", nargs="*", default=None, help="Dataset names to run. Defaults to all registry datasets for the selected task type.")
    parser.add_argument("--task", choices=("classification", "regression", "all"), default="classification")
    parser.add_argument("--mechanisms", nargs="*", default=list(MAIN_MISSINGNESS_MECHANISMS))
    parser.add_argument("--rates", nargs="*", type=float, default=[0.10, 0.20, 0.30, 0.40, 0.50])
    parser.add_argument("--seeds", nargs="*", type=int, default=[1, 2])
    parser.add_argument("--n-imputations", type=int, default=NFCP_DEFAULT_IMPUTATIONS)
    parser.add_argument("--pilot", action="store_true", help="Use a reduced pilot grid and first three datasets.")
    parser.add_argument("--output-root", default=str(Path(__file__).resolve().parent / "results"), help="Parent directory for timestamped result folders.")
    parser.add_argument("--resume-dir", default=None, help="Resume a partial downstream run directory with the exact same configuration.")
    return parser


def main() -> None:
    args = _build_parser().parse_args()
    task_filter = None if args.task == "all" else args.task
    dataset_names = list(args.datasets) if args.datasets else _dataset_names(task_filter)
    run_downstream_experiments(
        datasets=dataset_names,
        task_filter=task_filter,
        mechanisms=tuple(args.mechanisms),
        rates=tuple(float(rate) for rate in args.rates),
        seeds=tuple(int(seed) for seed in args.seeds),
        pilot=args.pilot,
        n_imputations=args.n_imputations,
        output_root=args.output_root,
        resume_dir=args.resume_dir,
    )


if __name__ == "__main__":
    main()
