"""Independent baseline and value-dependent masking methods for Phase 4 Part 2."""

from __future__ import annotations

import time
from typing import Literal

import numpy as np
import pandas as pd
from sklearn.ensemble import RandomForestClassifier, RandomForestRegressor
from rubin_study.imputers import impute_m_datasets
from common import repair_empty_mask_rows


PART2_MISSINGNESS_RATES = (0.10, 0.20, 0.30, 0.40, 0.50)
PART2_MNAR_MECHANISMS = (
    "MNAR_HIGH_VALUE",
    "MNAR_LOW_VALUE",
    "MNAR_CENTRAL_VALUE",
    "MNAR_LOGISTIC",
)


def proper_mice_completed(
    masked: pd.DataFrame,
    *,
    m: int = 20,
    seed: int = 42,
) -> tuple[pd.DataFrame, pd.DataFrame, dict[str, object]]:
    """Adapt the existing Rubin-study bootstrap MICE to the benchmark API."""
    if not isinstance(masked, pd.DataFrame) or masked.empty or masked.shape[1] == 0:
        raise ValueError("masked data must contain at least one row and feature")
    if not all(pd.api.types.is_numeric_dtype(dtype) for dtype in masked.dtypes):
        raise TypeError("proper MICE baseline supports numeric columns only")
    values = masked.to_numpy(dtype=float, copy=True)
    if np.isinf(values).any():
        raise ValueError("masked data must represent missing values with NaN, not infinity")
    all_missing = masked.columns[masked.isna().all()].tolist()
    if all_missing:
        raise ValueError(
            "proper MICE feature(s) have no observed values: "
            + ", ".join(map(str, all_missing))
        )
    started = time.perf_counter()
    draws = impute_m_datasets(masked, int(m), int(seed), "mice_proper")
    stack = np.stack([draw.to_numpy(dtype=float) for draw in draws])
    mean = stack.mean(axis=0)
    uncertainty = stack.std(axis=0, ddof=1)
    observed = np.isfinite(values)
    mean[observed] = values[observed]
    uncertainty[observed] = np.nan
    diagnostics: dict[str, object] = {
        "method": "mice_proper",
        "m": int(m),
        "bootstrap": True,
        "estimator": "BayesianRidge",
        "sample_posterior": True,
        "max_iter": 20,
        "imputation_order": "random",
        "bootstrap_seeds": [int(seed) + 100 + draw for draw in range(int(m))],
        "imputer_seeds": [int(seed) + 200 + draw for draw in range(int(m))],
        "fit_scope": "existing Rubin-study bootstrap training samples",
        "point_estimate": "arithmetic mean across completed datasets",
        "rubins_rules_applied": False,
        "runtime_seconds": time.perf_counter() - started,
    }
    return (
        pd.DataFrame(mean, index=masked.index, columns=masked.columns),
        pd.DataFrame(uncertainty, index=masked.index, columns=masked.columns),
        diagnostics,
    )


def _calibrate_intercept(scores: np.ndarray, rate: float) -> float:
    low, high = -40.0, 40.0
    for _ in range(80):
        midpoint = (low + high) / 2
        probability = float(
            np.mean(1.0 / (1.0 + np.exp(-np.clip(scores + midpoint, -40, 40))))
        )
        if probability < rate:
            low = midpoint
        else:
            high = midpoint
    return (low + high) / 2


def make_part2_mnar_mask(
    values: np.ndarray,
    mechanism: str,
    rate: float,
    rng: np.random.RandomState,
    *,
    direction: Literal["high", "low"] = "high",
    strength: float = 2.0,
    seed: int | None = None,
) -> tuple[np.ndarray, dict[str, object]]:
    """Generate an MNAR mask over finite numeric values, never ordinal categories."""
    data = np.asarray(values, dtype=float)
    if data.ndim != 2 or not data.shape[0] or not data.shape[1]:
        raise ValueError("values must be a non-empty two-dimensional numeric matrix")
    if not np.isfinite(data).all():
        raise ValueError("values must contain only finite numeric entries")
    if not 0 < rate < 1:
        raise ValueError("rate must be strictly between zero and one")
    if mechanism not in PART2_MNAR_MECHANISMS:
        raise ValueError(f"unsupported Part 2 MNAR mechanism: {mechanism}")
    if not np.isfinite(strength) or strength <= 0:
        raise ValueError("strength must be a positive finite number")
    if direction not in {"high", "low"}:
        raise ValueError("direction must be 'high' or 'low'")
    if data.shape[0] < 6:
        raise ValueError("at least six rows are required to retain five observed values")

    centered = data - data.mean(axis=0)
    scales = data.std(axis=0)
    scales[scales == 0] = 1.0
    standardized = centered / scales
    if mechanism == "MNAR_HIGH_VALUE":
        direction_name = "high"
        scores = strength * standardized
    elif mechanism == "MNAR_LOW_VALUE":
        direction_name = "low"
        scores = -strength * standardized
    elif mechanism == "MNAR_CENTRAL_VALUE":
        direction_name = "central"
        scores = -strength * np.abs(standardized)
    else:
        direction_name = direction
        scores = strength * standardized * (1.0 if direction == "high" else -1.0)

    probabilities = np.empty_like(scores)
    for column in range(data.shape[1]):
        intercept = _calibrate_intercept(scores[:, column], rate)
        probabilities[:, column] = 1.0 / (
            1.0 + np.exp(-np.clip(scores[:, column] + intercept, -40, 40))
        )
    mask = rng.random_sample(data.shape) < probabilities
    for column in range(data.shape[1]):
        excess = int(mask[:, column].sum()) - (data.shape[0] - 5)
        if excess > 0:
            hidden = np.flatnonzero(mask[:, column])
            keep_observed = rng.choice(hidden, size=excess, replace=False)
            mask[keep_observed, column] = False
    repair_empty_mask_rows(mask, rng)
    metadata: dict[str, object] = {
        "mechanism": mechanism,
        "target_rate": float(rate),
        "achieved_rate": float(mask.mean()),
        "direction": direction_name,
        "strength": float(strength),
        "seed": seed,
        "probability_link": "calibrated logistic",
        "target_scope": "numeric feature values only",
    }
    return mask, metadata


def _feature_kinds(
    frame: pd.DataFrame, categorical_columns: tuple[str, ...] | None
) -> dict[str, Literal["numeric", "categorical"]]:
    if not frame.columns.is_unique:
        raise ValueError("feature names must be unique")
    declared_categorical = set(categorical_columns or ())
    missing = declared_categorical.difference(frame.columns)
    if missing:
        raise ValueError(f"unknown categorical feature(s): {sorted(missing)}")
    kinds: dict[str, Literal["numeric", "categorical"]] = {}
    for column in frame.columns:
        series = frame[column]
        numeric = (
            pd.api.types.is_numeric_dtype(series.dtype)
            and not pd.api.types.is_bool_dtype(series.dtype)
            and column not in declared_categorical
        )
        if numeric:
            observed = series.dropna().to_numpy(dtype=float)
            if observed.size and np.isin(np.unique(observed), [0.0, 1.0]).all():
                numeric = False
        kinds[str(column)] = "numeric" if numeric else "categorical"
    return kinds


class MissForestImputer:
    """Iterative mixed-type random-forest imputation with train-only fitting."""

    def __init__(
        self,
        *,
        max_iter: int = 5,
        n_estimators: int = 100,
        tolerance: float = 1e-3,
        random_state: int = 42,
        n_jobs: int = 1,
        categorical_columns: tuple[str, ...] | None = None,
    ) -> None:
        if max_iter < 1 or n_estimators < 1 or tolerance < 0:
            raise ValueError("max_iter/n_estimators must be positive and tolerance non-negative")
        if n_jobs == 0:
            raise ValueError("n_jobs cannot be zero")
        if random_state < 0:
            raise ValueError("random_state must be non-negative")
        self.max_iter = int(max_iter)
        self.n_estimators = int(n_estimators)
        self.tolerance = float(tolerance)
        self.random_state = int(random_state)
        self.n_jobs = int(n_jobs)
        self.categorical_columns = categorical_columns
        self._is_fitted = False
        self.diagnostics: dict[str, object] = {}

    def _validate_frame(self, frame: pd.DataFrame, label: str) -> pd.DataFrame:
        if not isinstance(frame, pd.DataFrame) or frame.empty or frame.shape[1] == 0:
            raise ValueError(f"{label} must contain at least one row and feature")
        if not frame.columns.is_unique:
            raise ValueError("feature names must be unique")
        numeric = frame.select_dtypes(include=[np.number]).to_numpy(dtype=float)
        if np.isinf(numeric).any():
            raise ValueError(f"{label} must represent missing values with NaN, not infinity")
        return frame.copy(deep=True)

    def _design(self, frame: pd.DataFrame, excluded: str) -> np.ndarray:
        columns: list[np.ndarray] = []
        for column in self.columns_:
            if column == excluded:
                continue
            if self.kinds_[column] == "numeric":
                columns.append(pd.to_numeric(frame[column], errors="raise").to_numpy(dtype=float))
            else:
                for level in self.levels_[column]:
                    columns.append(frame[column].eq(level).to_numpy(dtype=float))
        if not columns:
            return np.ones((len(frame), 1), dtype=float)
        design = np.column_stack(columns)
        if not np.isfinite(design).all():
            raise ValueError("missForest design contains unfilled or non-finite predictors")
        return design

    def _new_seed(self, iteration: int, column_index: int) -> int:
        return int(
            np.random.SeedSequence(
                [self.random_state, iteration, column_index, 97]
            ).generate_state(1, dtype=np.uint32)[0]
        )

    def _fit_feature_model(
        self, frame: pd.DataFrame, original: pd.DataFrame, column: str, index: int, iteration: int
    ):
        observed = original[column].notna().to_numpy()
        if not observed.any():
            raise ValueError(
                f"missForest feature {column!r} has no observed training values"
            )
        design = self._design(frame, column)
        target = original.loc[observed, column]
        seed = self._new_seed(iteration, index)
        if self.kinds_[column] == "numeric":
            model = RandomForestRegressor(
                n_estimators=self.n_estimators,
                random_state=seed,
                n_jobs=self.n_jobs,
                min_samples_leaf=1,
            )
            model.fit(design[observed], target.to_numpy(dtype=float))
        else:
            model = RandomForestClassifier(
                n_estimators=self.n_estimators,
                random_state=seed,
                n_jobs=self.n_jobs,
                min_samples_leaf=1,
            )
            model.fit(design[observed], target.to_numpy())
        return model

    def fit(self, train: pd.DataFrame) -> "MissForestImputer":
        started = time.perf_counter()
        original = self._validate_frame(train, "training data")
        self.columns_ = list(original.columns)
        self.kinds_ = _feature_kinds(original, self.categorical_columns)
        self.missing_masks_ = original.isna()
        all_missing = original.columns[self.missing_masks_.all()].tolist()
        if all_missing:
            raise ValueError(
                "missForest feature(s) have no observed training values: "
                + ", ".join(map(str, all_missing))
            )

        self.initial_values_: dict[str, object] = {}
        self.levels_: dict[str, list[object]] = {}
        completed = original.copy(deep=True)
        for column in self.columns_:
            observed = original[column].dropna()
            if self.kinds_[column] == "numeric":
                initial = float(pd.to_numeric(observed).mean())
            else:
                counts = observed.value_counts(sort=True)
                initial = counts.index[0]
                self.levels_[column] = list(pd.unique(observed))
            self.initial_values_[column] = initial
            completed[column] = completed[column].fillna(initial)

        incomplete_columns = [
            column for column in self.columns_ if self.missing_masks_[column].any()
        ]
        converged = not incomplete_columns
        iterations = 0
        last_numeric_change = 0.0
        last_categorical_change = 0.0
        iteration_models: dict[str, object] = {}
        for iteration in range(self.max_iter):
            previous = completed.copy(deep=True)
            iteration_models = {}
            for index, column in enumerate(self.columns_):
                missing = self.missing_masks_[column].to_numpy()
                if not missing.any():
                    continue
                model = self._fit_feature_model(
                    completed, original, column, index, iteration
                )
                design = self._design(completed.loc[missing], column)
                completed.loc[missing, column] = model.predict(design)
                iteration_models[column] = model
            iterations = iteration + 1

            numeric_changes: list[float] = []
            categorical_changes: list[float] = []
            for column in incomplete_columns:
                missing = self.missing_masks_[column].to_numpy()
                if self.kinds_[column] == "numeric":
                    old = pd.to_numeric(previous.loc[missing, column]).to_numpy(dtype=float)
                    new = pd.to_numeric(completed.loc[missing, column]).to_numpy(dtype=float)
                    denominator = float(np.sum(new * new))
                    numerator = float(np.sum((new - old) ** 2))
                    numeric_changes.append(numerator / max(denominator, np.finfo(float).eps))
                else:
                    old = previous.loc[missing, column].to_numpy()
                    new = completed.loc[missing, column].to_numpy()
                    categorical_changes.append(float(np.mean(old != new)))
            last_numeric_change = max(numeric_changes, default=0.0)
            last_categorical_change = max(categorical_changes, default=0.0)
            if last_numeric_change <= self.tolerance and last_categorical_change == 0:
                converged = True
                break

        # Refit final feature models against the final completed training predictors.
        self.models_: dict[str, object] = {}
        for index, column in enumerate(self.columns_):
            self.models_[column] = self._fit_feature_model(
                completed, original, column, index, iterations
            )
        observed = original.notna()
        for column in self.columns_:
            completed.loc[observed[column], column] = original.loc[observed[column], column]
        self.train_completed_ = completed
        self._is_fitted = True
        self.diagnostics = {
            "method": "missForest",
            "iterations": iterations,
            "max_iter": self.max_iter,
            "converged": converged,
            "numeric_relative_change": last_numeric_change,
            "categorical_change_fraction": last_categorical_change,
            "runtime_seconds": time.perf_counter() - started,
            "n_estimators": self.n_estimators,
            "feature_kinds": dict(self.kinds_),
            "initialization": "mean for numeric; observed training mode for categorical/binary",
            "observed_values_preserved": True,
            "random_state": self.random_state,
            "failures": [],
        }
        return self

    def fit_transform(self, train: pd.DataFrame) -> tuple[pd.DataFrame, dict[str, object]]:
        self.fit(train)
        return self.train_completed_.copy(deep=True), dict(self.diagnostics)

    def transform(self, test: pd.DataFrame) -> pd.DataFrame:
        if not self._is_fitted:
            raise RuntimeError("MissForestImputer must be fitted before transform")
        original = self._validate_frame(test, "test data")
        if list(original.columns) != self.columns_:
            raise ValueError("test data columns must match the fitted training columns")
        completed = original.copy(deep=True)
        for column in self.columns_:
            if self.kinds_[column] == "categorical":
                unknown = completed[column].notna() & ~completed[column].isin(
                    self.levels_[column]
                )
                if unknown.any():
                    self.diagnostics["unseen_test_categories"] = int(unknown.sum())
            completed[column] = completed[column].fillna(self.initial_values_[column])

        for column in self.columns_:
            missing = original[column].isna().to_numpy()
            if not missing.any():
                continue
            design = self._design(completed.loc[missing], column)
            completed.loc[missing, column] = self.models_[column].predict(design)
        observed = original.notna()
        for column in self.columns_:
            completed.loc[observed[column], column] = original.loc[observed[column], column]
        if completed.isna().to_numpy().any():
            raise ValueError("missForest produced missing values after transform")
        return completed
