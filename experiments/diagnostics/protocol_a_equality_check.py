"""Reproduce the Breast-W Protocol A mean/iterative/MICE equality diagnostic."""

from __future__ import annotations

import json
from pathlib import Path
import sys
from typing import Any

import numpy as np
import pandas as pd
import scipy
import sklearn

EXPERIMENTS_DIR = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(EXPERIMENTS_DIR))

from datasets.registry import CACHE_DIR, DATASETS, fetch_dataset  # noqa: E402
from benchmark_config import MAIN_MISSINGNESS_MECHANISMS  # noqa: E402
from preprocessing import classify_experiment_features, nfcp_numeric_mask  # noqa: E402
import run_real_datasets as protocol_a  # noqa: E402
from app.services.imputation_config import make_nfcp_imputer as make_imputer  # noqa: E402


EXPECTED_RMSE = 1.6613680883268038
SEED = 42
DATASET = "breast-w"
MECHANISM = "MAR"
MASK_RATE = 0.10
TRIAL = 0


class RecordingImputer:
    def __init__(self, delegate, record: dict[str, Any]):
        self.delegate = delegate
        self.record = record

    def fit_transform(self, values: np.ndarray) -> np.ndarray:
        self.record["fit_nan_count"] = int(np.isnan(values).sum())
        self.record["fit_shape"] = list(values.shape)
        completed = self.delegate.fit_transform(values)
        self.record["n_iter"] = int(self.delegate.n_iter_)
        self.record["fit_transform_result"] = completed.copy()
        return completed

    def transform(self, values: np.ndarray) -> np.ndarray:
        self.record["transform_nan_count"] = int(np.isnan(values).sum())
        self.record["transform_shape"] = list(values.shape)
        completed = self.delegate.transform(values)
        self.record["transform_result"] = completed.copy()
        return completed


def _rmse(
    truth: np.ndarray,
    estimate: np.ndarray,
    mask: np.ndarray,
    encoder,
    scaler,
    numeric_metric_columns: np.ndarray,
) -> float:
    return float(protocol_a._metric_rows(
        truth,
        estimate,
        mask,
        encoder,
        scaler,
        numeric_metric_columns=numeric_metric_columns,
    )["numeric_rmse"])


def run_diagnostic() -> dict[str, Any]:
    spec = DATASETS[DATASET]
    features, target, _ = fetch_dataset(spec, CACHE_DIR)
    complete_columns = [
        column
        for column in features
        if features[column].notna().all() and features[column].nunique(dropna=True) > 1
    ]
    if target.isna().any():
        usable = target.notna()
        features, target = features.loc[usable], target.loc[usable]
    features = features.loc[:, complete_columns]

    classification = classify_experiment_features(features, str(target.name))
    nfcp_columns = nfcp_numeric_mask(features.columns, classification)
    binary_columns = np.asarray([
        column in classification["nfcp_excluded_binary_columns"]
        for column in features.columns
    ], dtype=bool)
    integer_columns = np.asarray([
        classification["feature_type_by_column"].get(column) == "integer_numeric"
        for column in features.columns
    ], dtype=bool)

    mask_signal_encoder = protocol_a.EncodedFrame.fit_transformer(features)
    complete_raw = mask_signal_encoder.values.copy()
    mechanism_scale = protocol_a.ObservedScaler.fit(complete_raw)
    mechanism_values = mechanism_scale.transform(complete_raw)
    trial_seed = (
        SEED
        + 100_000 * list(DATASETS).index(DATASET)
        + 1_000 * TRIAL
        + int(MASK_RATE * 100)
    )
    mask_seed = trial_seed + MAIN_MISSINGNESS_MECHANISMS.index(MECHANISM)
    mask = protocol_a.make_mask(
        mechanism_values,
        MECHANISM,
        MASK_RATE,
        np.random.RandomState(mask_seed),
    )
    encoder, scaler, masked, truth, observed_std = protocol_a._fit_masked_preprocessing(
        features, mask
    )
    numeric_metric_columns = (
        encoder.numeric_columns & ~binary_columns & (observed_std >= 1e-8)
    )

    mean_train, mean_fill, _ = protocol_a._fit_transform_method(
        "mean", masked, masked, trial_seed, nfcp_numeric_columns=nfcp_columns
    )
    mean_fill = protocol_a._round_imputed_integer_cells(
        mean_fill, masked, integer_columns, scaler
    )
    mean_train = protocol_a._round_imputed_integer_cells(
        mean_train, masked, integer_columns, scaler
    )

    records: list[dict[str, Any]] = []
    factory_records: list[dict[str, Any]] = []

    def recording_factory(random_state: int, **options):
        record: dict[str, Any] = {"random_state": random_state}
        factory_records.append(record)
        return RecordingImputer(make_imputer(random_state, **options), record)

    original_factory = protocol_a.make_nfcp_imputer
    protocol_a.make_nfcp_imputer = recording_factory
    try:
        iterative_train, iterative_fill, _ = protocol_a._fit_transform_method(
            "iterative_single", masked, masked, trial_seed,
            nfcp_numeric_columns=nfcp_columns,
        )
        iterative_fill = protocol_a._round_imputed_integer_cells(
            iterative_fill, masked, integer_columns, scaler
        )
        iterative_record = factory_records[-1]
        records.append({
            "method": "iterative_single",
            "n_iter": iterative_record["n_iter"],
            "fit_nan_count": iterative_record["fit_nan_count"],
            "transform_nan_count": iterative_record["transform_nan_count"],
            "fit_shape": iterative_record["fit_shape"],
            "transform_shape": iterative_record["transform_shape"],
            "max_abs_difference_from_mean_fill": float(
                np.max(np.abs(iterative_fill[mask] - mean_fill[mask]))
            ),
            "missing_cell_sd": float(np.std(iterative_fill[mask], ddof=1)),
            "numeric_rmse": _rmse(
                truth, iterative_fill, mask, encoder, scaler, numeric_metric_columns
            ),
            "observed_cells_untouched": bool(
                np.array_equal(iterative_fill[~mask], masked[~mask])
            ),
        })

        mice_fill, mice_sd = protocol_a._project_mice_complete(
            masked, trial_seed, nfcp_numeric_columns=nfcp_columns
        )
        mice_fill = protocol_a._round_imputed_integer_cells(
            mice_fill, masked, integer_columns, scaler
        )
        mice_records = factory_records[-protocol_a.N_IMPUTATIONS:]
        draw_missing_values = np.stack([
            record["transform_result"][mask] for record in mice_records
        ])
        records.append({
            "method": "mice_multiple_NEW",
            "draw_count": len(mice_records),
            "n_iter_by_draw": [record["n_iter"] for record in mice_records],
            "fit_nan_count_by_draw": [record["fit_nan_count"] for record in mice_records],
            "transform_nan_count_by_draw": [
                record["transform_nan_count"] for record in mice_records
            ],
            "fit_shape_by_draw": [record["fit_shape"] for record in mice_records],
            "transform_shape_by_draw": [
                record["transform_shape"] for record in mice_records
            ],
            "per_draw_missing_cell_sd": [
                float(np.std(values, ddof=1)) for values in draw_missing_values
            ],
            "mean_between_draw_sd_on_missing_cells": float(np.mean(mice_sd[mask])),
            "max_abs_difference_from_mean_fill": float(
                np.max(np.abs(mice_fill[mask] - mean_fill[mask]))
            ),
            "numeric_rmse": _rmse(
                truth, mice_fill, mask, encoder, scaler, numeric_metric_columns
            ),
            "observed_cells_untouched": bool(
                np.array_equal(mice_fill[~mask], masked[~mask])
            ),
        })
    finally:
        protocol_a.make_nfcp_imputer = original_factory

    records.insert(0, {
        "method": "mean",
        "n_iter": None,
        "fit_nan_count": None,
        "transform_nan_count": None,
        "max_abs_difference_from_mean_fill": 0.0,
        "missing_cell_sd": float(np.std(mean_fill[mask], ddof=1)),
        "numeric_rmse": _rmse(
            truth, mean_fill, mask, encoder, scaler, numeric_metric_columns
        ),
        "observed_cells_untouched": bool(
            np.array_equal(mean_fill[~mask], masked[~mask])
        ),
    })

    return {
        "dataset": DATASET,
        "openml_id": spec.data_id,
        "shape": list(masked.shape),
        "mechanism": MECHANISM,
        "mask_rate": MASK_RATE,
        "trial": TRIAL,
        "seed": SEED,
        "trial_seed": trial_seed,
        "mask_seed": mask_seed,
        "masked_cells": int(mask.sum()),
        "numeric_features": encoder.columns,
        "sklearn_version": sklearn.__version__,
        "python_version": sys.version.split()[0],
        "numpy_version": np.__version__,
        "pandas_version": pd.__version__,
        "scipy_version": scipy.__version__,
        "observed_feature_scales": scaler.scale.tolist(),
        "matches_reported_rmse_all_methods": all(
            np.isclose(row["numeric_rmse"], EXPECTED_RMSE, rtol=0, atol=1e-12)
            for row in records
        ),
        "reported_rmse_reference": EXPECTED_RMSE,
        "methods": records,
    }


if __name__ == "__main__":
    print(json.dumps(run_diagnostic(), indent=2, allow_nan=False))
