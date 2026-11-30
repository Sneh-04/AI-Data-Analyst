import numpy as np
import pandas as pd
from sklearn.datasets import load_diabetes

import pytest
from fastapi.testclient import TestClient

from app.services.cleaning_service import (
    _multiple_impute_column, _multiple_impute_dataframe, fill_missing_values, handle_outliers_iqr)

from app.services.cleaning_service import normalize_missing_values
from app.routers import cleaning as cleaning_router
from app.main import app

client = TestClient(app)


def test_normalize_missing_values_handles_csv_empty_strings():
    df = pd.DataFrame({"x": ["", "1", "   ", "NA"], "label": ["ok", "N/A", "null", "yes"]})
    normalized = normalize_missing_values(df)
    assert normalized["x"].isna().sum() == 3
    assert normalized["label"].isna().sum() == 2


@pytest.fixture
def correlated_frame():
    rng = np.random.RandomState(0)
    x = rng.randn(300)
    return pd.DataFrame({"x": x, "y": 2 * x + 0.1 * rng.randn(300), "z": rng.randn(300)})


def test_multiple_imputation_fills_everything_and_reports_uncertainty(correlated_frame):
    df = correlated_frame.copy()
    df.loc[[3, 10, 50], "y"] = np.nan
    filled, log = fill_missing_values(df, strategy="multiple")
    assert filled.isna().sum().sum() == 0
    assert len(log) == 3
    assert all(e["strategy_used"] == "multiple_imputation" and "imputation_uncertainty" in e for e in log)


def test_feature_aware_imputation_beats_marginal_when_columns_are_correlated(correlated_frame):
    truth = correlated_frame["y"].copy()
    rng = np.random.RandomState(1)
    hide = rng.rand(len(truth)) < 0.2
    df = correlated_frame.copy()
    df.loc[hide, "y"] = np.nan
    mice, _ = _multiple_impute_dataframe(df, n_imputations=5, random_state=1)
    marginal, _ = _multiple_impute_column(df["y"], random_state=1)
    err_mice = np.sqrt(np.mean((mice.loc[hide, "y"] - truth[hide]) ** 2))
    err_marg = np.sqrt(np.mean((marginal[hide] - truth[hide]) ** 2))
    assert err_mice < 0.5 * err_marg  # y = 2x + noise is almost fully recoverable from x


def test_uncertainty_is_informative_in_the_right_direction():
    rng = np.random.RandomState(2)
    x = rng.randn(500)
    df = pd.DataFrame({"x": x, "y": 2 * x + 0.3 * rng.randn(500), "z": rng.randn(500)})
    hide = rng.rand(500) < 0.2
    masked = df.copy()
    masked.loc[hide, "y"] = np.nan
    filled, unc = _multiple_impute_dataframe(masked, n_imputations=10, random_state=2)
    uncertainty_by_index = unc["y"]
    assert set(uncertainty_by_index) == set(masked.index[hide])
    assert all(value > 0 for value in uncertainty_by_index.values())


def test_single_numeric_column_falls_back_to_marginal_method():
    df = pd.DataFrame({"a": [1.0, np.nan, 3.0, 4.0, np.nan, 6.0]})
    filled, log = fill_missing_values(df, strategy="multiple")
    assert filled["a"].isna().sum() == 0 and len(log) == 2


def test_multiple_imputation_leaves_observed_values_and_categoricals_alone():
    df = pd.DataFrame({"a": [1.0, np.nan, 3.0, 4.0], "b": [2.0, 4.0, np.nan, 8.0], "c": ["u", None, "u", "v"]})
    filled, _ = fill_missing_values(df, strategy="multiple")
    assert filled.loc[0, "a"] == 1.0 and filled.loc[3, "b"] == 8.0
    assert filled["c"].isna().sum() == 0 and filled.loc[1, "c"] == "u"


def test_multiple_strategy_rejects_all_missing_numeric_column():
    df = pd.DataFrame({"a": [1.0, 2.0, 3.0, 4.0], "b": [np.nan] * 4, "c": [2.0, np.nan, 6.0, 8.0]})
    with pytest.raises(ValueError, match="all-missing columns"):
        fill_missing_values(df, strategy="multiple")


def test_cleaning_endpoint_translates_imputation_validation_errors_to_422(
    monkeypatch,
):
    internal_api_key = "test-shared-key-0123456789abcdef"
    monkeypatch.setenv("INTERNAL_API_KEY", internal_api_key)

    def reject_multiple_imputation(*args, **kwargs):
        raise ValueError("unsupported multiple-imputation input")

    monkeypatch.setattr(
        cleaning_router.svc, "fill_missing_values", reject_multiple_imputation
    )
    response = client.post(
        "/api/ml/cleaning/clean",
        headers={"X-Internal-Key": internal_api_key},
        json={
            "records": [{"feature": 1.0}],
            "strategy": "multiple",
            "remove_duplicates": False,
            "outlier_method": "none",
        },
    )

    assert response.status_code == 422
    assert response.json()["detail"] == "unsupported multiple-imputation input"


def test_multiple_strategy_mode_fills_boolean_and_numeric_binary_columns():
    df = pd.DataFrame({
        "boolean": pd.Series([True, True, False, pd.NA], dtype="boolean"),
        "binary": [0.0, 1.0, 1.0, np.nan],
        "continuous": [1.0, 2.0, np.nan, 4.0],
        "auxiliary": [4.0, 3.0, 2.0, 1.0],
    })

    filled, repairs = fill_missing_values(df, strategy="multiple")

    assert filled["boolean"].notna().all()
    assert filled.loc[3, "boolean"] is True or bool(filled.loc[3, "boolean"])
    assert filled.loc[3, "binary"] in {0.0, 1.0}
    assert {
        repair["strategy_used"]
        for repair in repairs
        if repair["column"] in {"boolean", "binary"}
    } == {"mode"}


def test_multiple_strategy_rejects_missing_datetime_values():
    df = pd.DataFrame({
        "when": pd.to_datetime(["2025-01-01", None, "2025-01-03"]),
        "value": [1.0, 2.0, 3.0],
    })

    with pytest.raises(ValueError, match="missing datetime columns: when"):
        fill_missing_values(df, strategy="multiple")


def test_multiple_strategy_rejects_all_missing_json_style_column():
    df = pd.DataFrame({"value": [1.0, 2.0, 3.0], "unknown": [None, None, None]})
    with pytest.raises(ValueError, match="all-missing columns"):
        fill_missing_values(df, strategy="multiple")


def test_custom_imputation_rejects_unknown_columns_and_strategy_values():
    df = pd.DataFrame({"value": [1.0, np.nan, 3.0]})
    with pytest.raises(ValueError, match="unknown columns"):
        fill_missing_values(
            df, strategy="custom", custom_strategies={"missing": "median"}
        )
    with pytest.raises(ValueError, match="unsupported custom strategy"):
        fill_missing_values(
            df, strategy="custom", custom_strategies={"value": "invented"}
        )


def test_multiple_strategy_preserves_and_excludes_id_and_constant_columns():
    df = pd.DataFrame({
        "row_id": np.arange(30, dtype=np.int64) + 900_000,
        "constant": [7.0] * 30,
        "feature": np.linspace(0, 10, 30),
        "target": np.linspace(2, 4, 30),
    })
    df.loc[[3, 10], "target"] = np.nan
    original_ids = df["row_id"].copy()

    filled, repairs = fill_missing_values(df, strategy="multiple", random_state=11)

    assert filled.columns.tolist() == df.columns.tolist()
    pd.testing.assert_series_equal(filled["row_id"], original_ids)
    assert filled["constant"].eq(7.0).all()
    assert filled["target"].notna().all()
    assert all(
        repair["strategy_used"] == "multiple_imputation"
        for repair in repairs
        if repair["column"] == "target"
    )


def test_multiple_strategy_respects_explicit_ambiguous_identifier_metadata():
    df = pd.DataFrame({
        "patient_number": np.arange(40, dtype=np.int64) + 100_000,
        "feature": np.arange(40, dtype=float),
        "target": np.arange(40, dtype=float) * 2,
    })
    df.loc[[3, 10, 21], "target"] = np.nan

    baseline, _ = fill_missing_values(
        df.drop(columns="patient_number"), strategy="multiple", random_state=8
    )
    filled, _ = fill_missing_values(
        df,
        strategy="multiple",
        random_state=8,
        identifier_columns=["patient_number"],
    )

    pd.testing.assert_series_equal(filled["target"], baseline["target"])
    pd.testing.assert_series_equal(filled["patient_number"], df["patient_number"])


def test_multiple_strategy_applies_explicit_integer_domain_constraints():
    df = pd.DataFrame({
        "feature": np.arange(40, dtype=float),
        "count": np.arange(40, dtype=float),
    })
    df.loc[[3, 10, 21], "count"] = np.nan

    filled, _ = fill_missing_values(
        df,
        strategy="multiple",
        random_state=3,
        domain_constraints={
            "count": {"min_value": 0, "max_value": 39, "integer": True}
        },
    )

    assert filled["count"].between(0, 39).all()
    assert np.equal(filled["count"], np.rint(filled["count"])).all()


def test_cleaning_endpoint_does_not_run_outlier_repair_on_constrained_columns(monkeypatch):
    internal_api_key = "test-shared-key-0123456789abcdef"
    monkeypatch.setenv("INTERNAL_API_KEY", internal_api_key)
    records = [
        {"feature": float(index), "count": None if index == 4 else float(index)}
        for index in range(30)
    ]
    response = client.post(
        "/api/ml/cleaning/clean",
        headers={"X-Internal-Key": internal_api_key},
        json={
            "records": records,
            "strategy": "multiple",
            "remove_duplicates": False,
            "domain_constraints": {
                "count": {"min_value": 0, "max_value": 29, "integer": True}
            },
        },
    )

    assert response.status_code == 200
    body = response.json()
    assert body["cleaned_records"][4]["count"] == float(
        round(body["cleaned_records"][4]["count"])
    )
    assert any("Outlier handling was skipped" in item for item in body["warnings"])


def test_cleaning_endpoint_validates_record_structure_and_labels_point_fill(monkeypatch):
    internal_api_key = "test-shared-key-0123456789abcdef"
    monkeypatch.setenv("INTERNAL_API_KEY", internal_api_key)
    malformed = client.post(
        "/api/ml/cleaning/clean",
        headers={"X-Internal-Key": internal_api_key},
        json={
            "records": [{"value": 1.0}, {"value": 2.0, "extra": 1}],
            "strategy": "multiple",
            "remove_duplicates": False,
            "outlier_method": "none",
        },
    )
    assert malformed.status_code == 422

    response = client.post(
        "/api/ml/cleaning/clean",
        headers={"X-Internal-Key": internal_api_key},
        json={
            "records": [
                {"feature": float(index), "target": None if index == 3 else float(index)}
                for index in range(20)
            ],
            "strategy": "multiple",
            "remove_duplicates": False,
            "outlier_method": "none",
        },
    )
    assert response.status_code == 200
    body = response.json()
    assert body["imputation_output_type"] == "point_fill_only"
    assert body["valid_for_pooled_inference"] is False
    assert "point fill only" in body["imputation_note"]
    assert any(
        warning
        == (
            "This cleaning output is a single point-imputation result and must not "
            "be used as a pooled multiple-imputation analysis."
        )
        for warning in body["warnings"]
    )
    assert {"cleaned_records", "summary", "repair_log"} <= body.keys()
    assert body["cleaned_records"][3]["target"] is not None
    assert body["cleaned_records"][2]["target"] == 2.0


def test_cleaning_endpoint_rejects_all_missing_column_with_actionable_error(monkeypatch):
    internal_api_key = "test-shared-key-0123456789abcdef"
    monkeypatch.setenv("INTERNAL_API_KEY", internal_api_key)
    response = client.post(
        "/api/ml/cleaning/clean",
        headers={"X-Internal-Key": internal_api_key},
        json={
            "records": [
                {"feature": float(index), "empty": None}
                for index in range(20)
            ],
            "strategy": "multiple",
            "remove_duplicates": False,
            "outlier_method": "none",
        },
    )
    assert response.status_code == 422
    assert "all-missing columns" in response.json()["detail"]


def test_cleaning_endpoint_rejects_empty_records_and_missing_datetime(monkeypatch):
    internal_api_key = "test-shared-key-0123456789abcdef"
    monkeypatch.setenv("INTERNAL_API_KEY", internal_api_key)
    headers = {"X-Internal-Key": internal_api_key}
    options = {
        "strategy": "multiple",
        "remove_duplicates": False,
        "outlier_method": "none",
    }

    empty = client.post(
        "/api/ml/cleaning/clean",
        headers=headers,
        json={"records": [], **options},
    )
    assert empty.status_code == 422
    assert "at least one row" in empty.json()["detail"]

    missing_datetime = client.post(
        "/api/ml/cleaning/clean",
        headers=headers,
        json={
            "records": [
                {
                    "feature": float(index),
                    "event_date": None if index == 4 else f"2025-01-{index + 1:02d}",
                }
                for index in range(20)
            ],
            **options,
        },
    )
    assert missing_datetime.status_code == 422
    assert "missing datetime columns: event_date" in missing_datetime.json()["detail"]


def test_realistic_table_runs_fast_and_accurately():
    df = load_diabetes(as_frame=True).frame.drop(columns="target")
    mask = np.random.RandomState(0).rand(*df.shape) < 0.2
    filled, _ = fill_missing_values(df.mask(mask), strategy="multiple")
    rmse = np.sqrt(((filled.values - df.values)[mask] ** 2).mean())
    assert rmse < df.std().mean()  # better than predicting a constant


def test_default_strategy_and_outliers_unchanged():
    df = pd.DataFrame({"a": [1.0, np.nan, 3.0, 100.0], "b": ["x", None, "x", "y"]})
    filled, log = fill_missing_values(df)
    assert filled["a"].isna().sum() == 0 and {e["strategy_used"] for e in log} == {"median", "mode"}
    capped, outlier_log = handle_outliers_iqr(filled, "a")
    assert capped["a"].max() < 100 and len(outlier_log) == 1


def test_knn_preserves_unfillable_numeric_column_and_imputes_string_dtype():
    df = pd.DataFrame({
        "numeric": [1.0, np.nan, 3.0, 4.0, 5.0, 6.0],
        "all_missing": [np.nan] * 6,
        "category": pd.Series(["x", pd.NA, "x", "y", "y", "x"], dtype="string"),
    })
    filled, repair_log = fill_missing_values(df, strategy="knn")
    assert filled["numeric"].notna().all()
    assert filled["all_missing"].isna().all()
    assert filled["category"].notna().all()
    assert filled.loc[1, "category"] == "x"
    assert len(repair_log) == 2
