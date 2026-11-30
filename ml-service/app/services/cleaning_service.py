"""
Upgrades over the original repo's utils/data_cleaner.py:
- KNN-based imputation option (in addition to mean/median/mode)
- Isolation Forest outlier detection option (in addition to IQR capping)
- Automated dtype inference suggestions
- Every operation returns a diff summary for audit/versioning (DB-ready)
"""
from collections.abc import Mapping, Sequence
import math
from numbers import Real

import numpy as np
import pandas as pd
from sklearn.experimental import enable_iterative_imputer as _enable_iterative_imputer
from sklearn.impute import KNNImputer
from sklearn.ensemble import IsolationForest

from app.services.imputation_config import NFCP_DEFAULT_IMPUTATIONS, make_nfcp_imputer
from app.services.imputation_validation import (
    is_date_like_string_column,
    normalize_domain_constraints,
    resolve_identifier_columns,
    validate_dataframe_schema,
    validate_record_schema,
)

_MICE_MAX_CELLS = 2_000_000


def normalize_missing_values(df: pd.DataFrame) -> pd.DataFrame:
    """Normalize serialized empty CSV cells before pandas missing-value analysis."""
    normalized = df.replace(r"^\s*$", np.nan, regex=True)
    normalized = normalized.replace(["NA", "N/A", "NULL", "null"], np.nan)
    normalized = normalized.infer_objects(copy=False)
    return normalized


def _multiple_impute_column(
    series: pd.Series,
    n_imputations: int = NFCP_DEFAULT_IMPUTATIONS,
    random_state: int = 42,
    delta: float = 0.0,
) -> tuple[pd.Series, dict]:
    """Marginal bootstrap baseline used when no feature can inform imputation."""
    if n_imputations < 2:
        raise ValueError("n_imputations must be at least 2")
    rng = np.random.RandomState(random_state)
    observed = series.dropna()
    missing_idx = series[series.isna()].index
    if observed.empty or len(missing_idx) == 0:
        return series, {}

    draws = rng.choice(observed.values, size=(len(missing_idx), n_imputations), replace=True)
    draws = draws + delta
    point_estimates = draws.mean(axis=1)
    uncertainties = draws.std(axis=1, ddof=1)

    filled = series.copy()
    filled.loc[missing_idx] = point_estimates
    uncertainty_map = {idx: float(u) for idx, u in zip(missing_idx, uncertainties)}
    return filled, uncertainty_map


def _multiple_impute_dataframe(
    df: pd.DataFrame,
    n_imputations: int = NFCP_DEFAULT_IMPUTATIONS,
    random_state: int = 42,
    mnar_deltas: Mapping[str, float] | None = None,
    exclude_columns: set[str] | None = None,
    domain_constraints: Mapping[str, Mapping] | None = None,
) -> tuple[pd.DataFrame, dict]:
    """Impute numeric columns from other features using stochastic chained models."""
    if n_imputations < 2:
        raise ValueError("n_imputations must be at least 2")
    excluded = set(exclude_columns or ())
    numeric_columns = [
        col for col in df.select_dtypes(include=[np.number]).columns
        if col not in excluded
    ]
    usable_columns = [col for col in numeric_columns if df[col].notna().any()]
    if not usable_columns:
        return df.copy(), {}

    missing_masks = df[usable_columns].isna()
    if not missing_masks.to_numpy().any():
        return df.copy(), {}
    numeric_data = df[usable_columns].astype(float)
    if len(usable_columns) == 1:
        col = usable_columns[0]
        filled_column, uncertainty = _multiple_impute_column(
            numeric_data[col],
            n_imputations=n_imputations,
            random_state=random_state,
            delta=(mnar_deltas or {}).get(col, 0.0),
        )
        filled_df = df.copy()
        filled_df[col] = filled_column
        return filled_df, {col: uncertainty}

    observed_values = numeric_data.to_numpy()
    centers = numeric_data.mean().to_numpy(dtype=float)
    scales = numeric_data.std(ddof=0).replace(0, 1.0).to_numpy(dtype=float)
    scaled_values = (observed_values - centers) / scales
    lower_bounds = np.full(len(usable_columns), -np.inf)
    upper_bounds = np.full(len(usable_columns), np.inf)
    column_positions = {column: index for index, column in enumerate(usable_columns)}
    for column, constraint in (domain_constraints or {}).items():
        if column not in column_positions:
            continue
        position = column_positions[column]
        if constraint["min_value"] is not None:
            lower_bounds[position] = (constraint["min_value"] - centers[position]) / scales[position]
        if constraint["max_value"] is not None:
            upper_bounds[position] = (constraint["max_value"] - centers[position]) / scales[position]
    samples = []
    for draw in range(n_imputations):
        imputer = make_nfcp_imputer(
            random_state + draw,
            sample_posterior=True,
            min_value=lower_bounds,
            max_value=upper_bounds,
            skip_complete=True,
        )
        sample = imputer.fit_transform(scaled_values)
        for column_index, col in enumerate(usable_columns):
            delta = (mnar_deltas or {}).get(col, 0.0)
            if delta:
                sample[missing_masks[col].to_numpy(), column_index] += (
                    delta / scales[column_index]
                )
        samples.append(sample)

    sample_array = np.stack(samples)
    sample_array = sample_array * scales + centers
    point_estimates = sample_array.mean(axis=0)
    uncertainty = sample_array.std(axis=0, ddof=1)
    missing_array = missing_masks.to_numpy()
    observed_array = numeric_data.to_numpy()
    point_estimates[~missing_array] = observed_array[~missing_array]
    for column, constraint in (domain_constraints or {}).items():
        if column not in column_positions:
            continue
        position = column_positions[column]
        missing = missing_array[:, position]
        if constraint["integer"]:
            point_estimates[missing, position] = np.rint(
                point_estimates[missing, position]
            )
        values = point_estimates[missing, position]
        if (
            (constraint["min_value"] is not None and np.any(values < constraint["min_value"]))
            or (constraint["max_value"] is not None and np.any(values > constraint["max_value"]))
            or (
                constraint["integer"]
                and not np.equal(values, np.rint(values)).all()
            )
        ):
            raise ValueError(f"imputed values in {column!r} violate its domain constraints")
    if np.any(missing_array & ~np.isfinite(point_estimates)):
        raise ValueError("Multiple imputation produced non-finite values for missing numeric cells")

    filled_df = df.copy()
    uncertainty_by_column = {}
    for column_index, col in enumerate(usable_columns):
        missing_positions = np.flatnonzero(missing_array[:, column_index])
        values = filled_df[col].to_numpy(copy=True)
        values[missing_positions] = point_estimates[missing_positions, column_index]
        filled_df[col] = values
        uncertainty_by_column[col] = {
            df.index[position]: float(uncertainty[position, column_index])
            for position in missing_positions
        }
    return filled_df, uncertainty_by_column


def fill_missing_values(
    df: pd.DataFrame,
    strategy="auto",
    custom_strategies=None,
    random_state: int = 42,
    mnar_deltas: Mapping[str, float] | None = None,
    domain_constraints: Mapping[str, Mapping] | None = None,
    identifier_columns: Sequence[str] | None = None,
) -> tuple[pd.DataFrame, list[dict]]:
    """Fill missing cells; optional additive deltas provide MNAR sensitivity scenarios.

    ``imputation_uncertainty`` in the repair log remains the spread of predictive
    draws. It is not a Rubin-pooled inferential standard error; use
    ``pool_rubins_rules`` with estimates and model-based variances from analyses
    fitted separately to every imputed dataset.
    """
    cleaned_df = df.copy()
    repair_log = []
    deltas = dict(mnar_deltas or {})
    if deltas and strategy != "multiple":
        raise ValueError("mnar_deltas can only be used with strategy='multiple'")
    if domain_constraints and strategy != "multiple":
        raise ValueError("domain_constraints can only be used with strategy='multiple'")
    if identifier_columns and strategy != "multiple":
        raise ValueError("identifier_columns can only be used with strategy='multiple'")
    if strategy not in {"auto", "knn", "multiple", "custom"}:
        raise ValueError(f"unsupported imputation strategy: {strategy}")
    if strategy == "custom" and not custom_strategies:
        raise ValueError("custom_strategies must be supplied when strategy='custom'")
    if strategy == "custom":
        unknown_custom_columns = set(custom_strategies) - set(cleaned_df.columns)
        if unknown_custom_columns:
            raise ValueError(
                f"custom strategies refer to unknown columns: {sorted(unknown_custom_columns)}"
            )
        unsupported_custom = set(custom_strategies.values()) - {
            "mean", "median", "mode", "zero", "drop"
        }
        if unsupported_custom:
            raise ValueError(
                f"unsupported custom strategy value(s): {sorted(unsupported_custom)}"
            )

    for col, delta in deltas.items():
        if col not in cleaned_df.columns:
            raise ValueError(f"mnar_deltas contains unknown column: {col}")
        if col not in cleaned_df.select_dtypes(include=[np.number]).columns:
            raise ValueError(f"MNAR delta requires a numeric column: {col}")
        if isinstance(delta, bool) or not isinstance(delta, Real) or not math.isfinite(delta):
            raise ValueError(f"MNAR delta for {col} must be a finite number")
        observed_values = set(cleaned_df[col].dropna().unique())
        if observed_values and observed_values.issubset({0, 1}):
            raise ValueError(f"MNAR delta does not support binary column: {col}")

    def record_filled_cells(
        before_missing: pd.Series,
        col: str,
        strategy_used: str,
        uncertainty_map: dict | None = None,
    ) -> None:
        for row_index in cleaned_df.index[before_missing & cleaned_df[col].notna()]:
            value = cleaned_df.at[row_index, col]
            entry = {
                "row_index": row_index.item() if hasattr(row_index, "item") else row_index,
                "column": col,
                "strategy_used": strategy_used,
                "imputed_value": value.item() if hasattr(value, "item") else value,
            }
            if uncertainty_map and row_index in uncertainty_map:
                entry["imputation_uncertainty"] = round(uncertainty_map[row_index], 4)
                entry["imputation_uncertainty_type"] = "predictive_draw_spread"
            if col in deltas:
                entry["mnar_delta"] = float(deltas[col])
            repair_log.append(entry)

    if strategy == "multiple":
        validate_dataframe_schema(cleaned_df)
        constraints = normalize_domain_constraints(cleaned_df, domain_constraints)
        all_missing = cleaned_df.columns[cleaned_df.isna().all()].tolist()
        if all_missing:
            raise ValueError(
                "all-missing columns cannot be imputed reliably: "
                + ", ".join(all_missing)
            )
        missing_datetime = [
            col for col in cleaned_df.columns
            if (
                pd.api.types.is_datetime64_any_dtype(cleaned_df[col].dtype)
                or is_date_like_string_column(cleaned_df[col])
            )
            and cleaned_df[col].isna().any()
        ]
        if missing_datetime:
            raise ValueError(
                "multiple imputation does not support missing datetime columns: "
                + ", ".join(missing_datetime)
            )

        numeric_cols = list(cleaned_df.select_dtypes(include=[np.number]).columns)
        id_columns = resolve_identifier_columns(
            list(cleaned_df.columns), identifier_columns
        )
        missing_ids = [col for col in id_columns if cleaned_df[col].isna().any()]
        if missing_ids:
            raise ValueError(
                "identifier columns cannot be imputed; repair missing identifiers first: "
                + ", ".join(sorted(missing_ids))
            )
        constant_columns = {
            col: cleaned_df[col].dropna().iloc[0]
            for col in numeric_cols
            if cleaned_df[col].nunique(dropna=True) == 1
        }
        for col, value in constant_columns.items():
            missing = cleaned_df[col].isna()
            if missing.any():
                cleaned_df.loc[missing, col] = value
                record_filled_cells(missing, col, "constant")
        binary_numeric = [
            col for col in numeric_cols
            if col not in constant_columns
            and set(cleaned_df[col].dropna().unique()).issubset({0, 1})
        ]
        cols_with_gaps = [
            col for col in numeric_cols
            if cleaned_df[col].isna().any()
            and col not in binary_numeric
            and col not in id_columns
        ]
        observed_cols = [
            col for col in numeric_cols
            if cleaned_df[col].notna().any()
            and col not in id_columns
            and col not in constant_columns
        ]
        feature_aware = (
            cols_with_gaps
            and len(observed_cols) >= 2
            and cleaned_df[numeric_cols].size <= _MICE_MAX_CELLS
        )
        if feature_aware:
            missing_masks = {col: cleaned_df[col].isna() for col in cols_with_gaps}
            cleaned_df, uncertainty_by_column = _multiple_impute_dataframe(
                cleaned_df,
                random_state=random_state,
                mnar_deltas=deltas,
                exclude_columns=set(binary_numeric) | id_columns | set(constant_columns),
                domain_constraints=constraints,
            )
            for col in cols_with_gaps:
                record_filled_cells(
                    missing_masks[col],
                    col,
                    "multiple_imputation",
                    uncertainty_by_column.get(col),
                )
        else:
            for col in cols_with_gaps:
                before_missing = cleaned_df[col].isna()
                cleaned_df[col], uncertainty_map = _multiple_impute_column(
                    cleaned_df[col],
                    random_state=random_state,
                    delta=deltas.get(col, 0.0),
                )
                if col in constraints:
                    constraint = constraints[col]
                    imputed = before_missing
                    if constraint["integer"]:
                        cleaned_df.loc[imputed, col] = np.rint(
                            cleaned_df.loc[imputed, col].to_numpy(dtype=float)
                        )
                    values = cleaned_df.loc[imputed, col].to_numpy(dtype=float)
                    if (
                        (constraint["min_value"] is not None and np.any(values < constraint["min_value"]))
                        or (constraint["max_value"] is not None and np.any(values > constraint["max_value"]))
                        or (
                            constraint["integer"]
                            and not np.equal(values, np.rint(values)).all()
                        )
                    ):
                        raise ValueError(
                            f"imputed values in {col!r} violate its domain constraints"
                        )
                record_filled_cells(
                    before_missing, col, "multiple_imputation_marginal_fallback", uncertainty_map
                )
        mode_columns = cleaned_df.select_dtypes(
            include=["object", "category", "string", "bool"]
        ).columns
        for col in list(mode_columns) + [
            col for col in binary_numeric if col not in mode_columns
        ]:
            if cleaned_df[col].isnull().sum() > 0:
                before_missing = cleaned_df[col].isna()
                mode_val = cleaned_df[col].mode()
                cleaned_df[col] = cleaned_df[col].fillna(mode_val[0] if not mode_val.empty else "Unknown")
                record_filled_cells(before_missing, col, "mode")
        return cleaned_df, repair_log

    if strategy == "knn":
        numeric_cols = cleaned_df.select_dtypes(include=[np.number]).columns
        if len(numeric_cols) > 0:
            missing_masks = {col: cleaned_df[col].isna() for col in numeric_cols}
            usable_cols = [col for col in numeric_cols if cleaned_df[col].notna().any()]
            if usable_cols:
                imputer = KNNImputer(n_neighbors=5)
                cleaned_df[usable_cols] = imputer.fit_transform(cleaned_df[usable_cols])
            for col in usable_cols:
                record_filled_cells(missing_masks[col], col, "knn")
        # non-numeric columns still fall back to mode
        for col in cleaned_df.select_dtypes(
            include=["object", "category", "string", "bool"]
        ).columns:
            if cleaned_df[col].isnull().sum() > 0:
                before_missing = cleaned_df[col].isna()
                mode_val = cleaned_df[col].mode()
                cleaned_df[col] = cleaned_df[col].fillna(mode_val[0] if not mode_val.empty else "Unknown")
                record_filled_cells(before_missing, col, "mode")
        return cleaned_df, repair_log

    if custom_strategies:
        for col, strat in custom_strategies.items():
            before_missing = cleaned_df[col].isna()
            if strat == "mean" and pd.api.types.is_numeric_dtype(cleaned_df[col]):
                cleaned_df[col] = cleaned_df[col].fillna(cleaned_df[col].mean())
            elif strat == "median" and pd.api.types.is_numeric_dtype(cleaned_df[col]):
                cleaned_df[col] = cleaned_df[col].fillna(cleaned_df[col].median())
            elif strat == "mode":
                mode_val = cleaned_df[col].mode()
                if not mode_val.empty:
                    cleaned_df[col] = cleaned_df[col].fillna(mode_val[0])
            elif strat == "zero":
                cleaned_df[col] = cleaned_df[col].fillna(0)
            elif strat == "drop":
                cleaned_df = cleaned_df.dropna(subset=[col])
            if strat != "drop":
                record_filled_cells(before_missing, col, strat)
        return cleaned_df, repair_log

    # auto (same default behaviour as original repo)
    for col in cleaned_df.columns:
        if cleaned_df[col].isnull().sum() > 0:
            before_missing = cleaned_df[col].isna()
            if pd.api.types.is_numeric_dtype(cleaned_df[col]):
                cleaned_df[col] = cleaned_df[col].fillna(cleaned_df[col].median())
                strategy_used = "median"
            else:
                mode_val = cleaned_df[col].mode()
                cleaned_df[col] = cleaned_df[col].fillna(mode_val[0] if not mode_val.empty else "Unknown")
                strategy_used = "mode"
            record_filled_cells(before_missing, col, strategy_used)
    return cleaned_df, repair_log


def remove_duplicate_rows(df: pd.DataFrame) -> pd.DataFrame:
    return df.drop_duplicates().reset_index(drop=True)


def handle_outliers_iqr(df: pd.DataFrame, col: str, factor: float = 1.5) -> tuple[pd.DataFrame, list[dict]]:
    cleaned_df = df.copy()
    repair_log = []
    if pd.api.types.is_numeric_dtype(cleaned_df[col]):
        q1, q3 = cleaned_df[col].quantile(0.25), cleaned_df[col].quantile(0.75)
        iqr = q3 - q1
        lower, upper = q1 - factor * iqr, q3 + factor * iqr
        original_values = cleaned_df[col].copy()
        cleaned_df[col] = cleaned_df[col].clip(lower, upper)
        changed = original_values.notna() & (original_values != cleaned_df[col])
        for row_index in cleaned_df.index[changed]:
            value = cleaned_df.at[row_index, col]
            repair_log.append({
                "row_index": row_index.item() if hasattr(row_index, "item") else row_index,
                "column": col,
                "original_value": original_values.at[row_index].item() if hasattr(original_values.at[row_index], "item") else original_values.at[row_index],
                "capped_value": value.item() if hasattr(value, "item") else value,
                "bounds": [float(lower), float(upper)],
            })
    return cleaned_df, repair_log


def handle_outliers_isolation_forest(df: pd.DataFrame, columns: list[str], contamination=0.05) -> tuple[pd.DataFrame, list[dict]]:
    """NEW: flags multivariate outliers instead of IQR's column-by-column view,
    then caps flagged rows' values at the nearest non-outlier percentile per column."""
    cleaned_df = df.copy()
    repair_log = []
    numeric_cols = [c for c in columns if c in cleaned_df.columns and pd.api.types.is_numeric_dtype(cleaned_df[c])]
    if len(numeric_cols) < 1:
        return cleaned_df, repair_log

    model = IsolationForest(contamination=contamination, random_state=42)
    flags = model.fit_predict(cleaned_df[numeric_cols].fillna(cleaned_df[numeric_cols].median()))
    outlier_mask = flags == -1

    original_values = cleaned_df[numeric_cols].copy()
    for col in numeric_cols:
        lower = cleaned_df.loc[~outlier_mask, col].quantile(0.01)
        upper = cleaned_df.loc[~outlier_mask, col].quantile(0.99)
        cleaned_df.loc[outlier_mask, col] = cleaned_df.loc[outlier_mask, col].clip(lower, upper)

    for row_index in cleaned_df.index[outlier_mask]:
        affected_columns = [
            col for col in numeric_cols
            if pd.notna(original_values.at[row_index, col])
            and original_values.at[row_index, col] != cleaned_df.at[row_index, col]
        ]
        if affected_columns:
            repair_log.append({
                "row_index": row_index.item() if hasattr(row_index, "item") else row_index,
                "columns_affected": affected_columns,
                "reason": "multivariate outlier (isolation forest)",
            })

    return cleaned_df, repair_log


def convert_column_types(df: pd.DataFrame, conversions: dict) -> pd.DataFrame:
    cleaned_df = df.copy()
    for col, target_type in conversions.items():
        if col not in cleaned_df.columns:
            continue
        try:
            if target_type == "numeric":
                cleaned_df[col] = pd.to_numeric(cleaned_df[col], errors="coerce")
            elif target_type == "datetime":
                cleaned_df[col] = pd.to_datetime(cleaned_df[col], errors="coerce")
            elif target_type == "string":
                cleaned_df[col] = cleaned_df[col].astype(str)
            elif target_type == "categorical":
                cleaned_df[col] = cleaned_df[col].astype("category")
        except Exception:
            pass
    return cleaned_df


def suggest_type_conversions(df: pd.DataFrame) -> dict:
    """NEW: repo required manual type selection. This auto-detects likely conversions
    (e.g. an 'object' column that's actually dates or numbers)."""
    suggestions = {}
    for col in df.select_dtypes(include=["object"]).columns:
        sample = df[col].dropna()
        if sample.empty:
            continue
        numeric_ratio = pd.to_numeric(sample, errors="coerce").notnull().mean()
        datetime_ratio = pd.to_datetime(sample, errors="coerce", format="mixed").notnull().mean()
        if numeric_ratio > 0.9:
            suggestions[col] = "numeric"
        elif datetime_ratio > 0.9:
            suggestions[col] = "datetime"
        elif sample.nunique() / len(sample) < 0.05:
            suggestions[col] = "categorical"
    return suggestions


def get_cleaning_summary(original_df: pd.DataFrame, cleaned_df: pd.DataFrame) -> dict:
    return {
        "original_rows": len(original_df),
        "cleaned_rows": len(cleaned_df),
        "rows_removed": len(original_df) - len(cleaned_df),
        "original_nulls": int(original_df.isnull().sum().sum()),
        "cleaned_nulls": int(cleaned_df.isnull().sum().sum()),
        "nulls_fixed": int(original_df.isnull().sum().sum()) - int(cleaned_df.isnull().sum().sum()),
        "original_duplicates": int(original_df.duplicated().sum()),
        "cleaned_duplicates": int(cleaned_df.duplicated().sum()),
    }
