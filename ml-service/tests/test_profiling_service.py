import math

import pytest
from fastapi.testclient import TestClient

from app.services import profiling_service
from app.services.profiling_service import (
    ProfileLimitError,
    analyze_missingness,
    profile_dataset,
)
from app.main import app


client = TestClient(app)


def test_profile_reports_dataset_column_statistics_and_signals():
    columns = ["number", "category", "flag", "date", "empty", "constant", "mixed"]
    records = [
        {
            "number": 1,
            "category": "blue",
            "flag": True,
            "date": "2024-01-01",
            "empty": None,
            "constant": "same",
            "mixed": "one",
        },
        {
            "number": 3,
            "category": "blue",
            "flag": False,
            "date": "2024-01-03",
            "empty": None,
            "constant": "same",
            "mixed": 2,
        },
        {
            "number": None,
            "category": "green",
            "flag": True,
            "date": None,
            "empty": None,
            "constant": "same",
            "mixed": "three",
        },
        {
            "number": 1,
            "category": "blue",
            "flag": True,
            "date": "2024-01-01",
            "empty": None,
            "constant": "same",
            "mixed": "one",
        },
    ]

    result = profile_dataset(columns, records)
    profiles = {column["name"]: column for column in result["columns"]}

    assert (result["row_count"], result["column_count"], result["cell_count"]) == (4, 7, 28)
    assert result["duplicate_row_count"] == 1
    assert result["missing_cell_count"] == 6
    assert result["missing_percentage"] == pytest.approx(100 * 6 / 28)
    assert profiles["number"]["inferred_type"] == "numeric"
    assert profiles["number"]["numeric_stats"]["mean"] == pytest.approx(5 / 3)
    assert profiles["number"]["numeric_stats"]["median"] == 1
    assert profiles["number"]["numeric_stats"]["standard_deviation"] == pytest.approx(math.sqrt(4 / 3))
    assert profiles["category"]["categorical_stats"]["top_values"][0] == {
        "value": "blue",
        "count": 3,
        "percentage": 75,
    }
    assert profiles["flag"]["inferred_type"] == "boolean"
    assert profiles["date"]["inferred_type"] == "datetime"
    assert profiles["date"]["datetime_stats"]["minimum"].startswith("2024-01-01")
    assert profiles["empty"]["all_missing"] is True
    assert profiles["empty"]["numeric_stats"] is None
    assert profiles["constant"]["constant"] is True
    assert profiles["mixed"]["inferred_type"] == "mixed"
    assert profiles["mixed"]["numeric_stats"] is None


def test_missingness_reports_complete_rows_patterns_and_empty_columns():
    result = analyze_missingness(
        ["a", "b", "c"],
        [
            {"a": 1, "b": None, "c": None},
            {"a": 2, "b": "x", "c": None},
            {"a": 3, "b": "y", "c": None},
        ],
    )

    assert result["missing_cell_count"] == 4
    assert result["complete_row_count"] == 0
    assert result["rows_with_missing_count"] == 3
    assert result["columns_without_missing"] == ["a"]
    assert result["entirely_missing_columns"] == ["c"]
    assert result["row_missingness_distribution"] == [
        {"missing_cells_per_row": 1, "row_count": 2},
        {"missing_cells_per_row": 2, "row_count": 1},
    ]
    assert result["top_column_cooccurrence"][0] == {
        "columns": ["b", "c"],
        "co_missing_row_count": 1,
    }


def test_empty_table_is_supported():
    profile = profile_dataset(["a", "b"], [])
    missingness = analyze_missingness(["a", "b"], [])

    assert profile["row_count"] == 0
    assert profile["cell_count"] == 0
    assert profile["missing_percentage"] == 0
    assert profile["duplicate_row_count"] == 0
    assert missingness["complete_row_count"] == 0
    assert missingness["columns_without_missing"] == ["a", "b"]
    assert missingness["entirely_missing_columns"] == []


def test_missing_semantics_only_apply_configured_sentinels():
    columns = ["number", "boolean", "category"]
    records = [
        {"number": 0, "boolean": False, "category": "Unknown"},
        {"number": -999, "boolean": False, "category": "unknown"},
        {"number": None, "boolean": False, "category": " "},
    ]

    default = profile_dataset(columns, records)
    configured = profile_dataset(columns, records, ["-999", "Unknown"])

    assert default["missing_cell_count"] == 2
    assert default["sentinel_cell_count"] == 0
    assert configured["missing_cell_count"] == 5
    assert configured["sentinel_cell_count"] == 3
    assert configured["columns"][0]["non_null_count"] == 1


def test_rejects_mismatched_columns_and_oversized_input(monkeypatch):
    with pytest.raises(ValueError, match="same columns"):
        profile_dataset(["a"], [{"b": 1}])
    monkeypatch.setattr(profiling_service, "MAX_PROFILE_CELLS", 1)
    with pytest.raises(ProfileLimitError, match="size limit"):
        profile_dataset(["a", "b"], [{"a": 1, "b": 2}])


def test_profiling_api_returns_payload_too_large_for_table_limits(monkeypatch):
    key = "profiling-test-key-with-at-least-32-bytes"
    monkeypatch.setenv("INTERNAL_API_KEY", key)
    monkeypatch.setattr(profiling_service, "MAX_PROFILE_CELLS", 1)

    response = client.post(
        "/api/ml/profiling/profile",
        headers={"X-Internal-Key": key},
        json={"columns": ["left", "right"], "records": [{"left": 1, "right": 2}]},
    )

    assert response.status_code == 413
    assert response.json() == {"detail": "Dataset exceeds the supported profiling size limit."}


def test_profiling_payload_limit_is_checked_after_internal_auth(monkeypatch):
    import app.main as main_module

    monkeypatch.setenv("INTERNAL_API_KEY", "profiling-test-key-with-at-least-32-bytes")
    monkeypatch.setattr(main_module, "MAX_PROFILE_PAYLOAD_BYTES", 8)
    large_body = b'{"columns":[],"records":[]}'

    unauthenticated = client.post(
        "/api/ml/profiling/profile",
        content=large_body,
        headers={"Content-Type": "application/json"},
    )
    oversized = client.post(
        "/api/ml/profiling/profile",
        content=large_body,
        headers={
            "Content-Type": "application/json",
            "X-Internal-Key": "profiling-test-key-with-at-least-32-bytes",
        },
    )

    assert unauthenticated.status_code == 401
    assert oversized.status_code == 413
    assert oversized.json() == {"detail": "Profiling payload exceeds the 8 bytes request limit."}


def test_profiling_payload_limit_also_covers_streamed_bodies(monkeypatch):
    import app.main as main_module

    key = "profiling-test-key-with-at-least-32-bytes"
    monkeypatch.setenv("INTERNAL_API_KEY", key)
    monkeypatch.setattr(main_module, "MAX_PROFILE_PAYLOAD_BYTES", 8)

    def body_chunks():
        yield b'{"columns":'
        yield b'[],"records":[]}'

    response = client.post(
        "/api/ml/profiling/profile",
        headers={"X-Internal-Key": key, "Content-Type": "application/json"},
        content=body_chunks(),
    )

    assert response.status_code == 413
    assert response.json() == {"detail": "Profiling payload exceeds the 8 bytes request limit."}


def test_internal_profiling_api_requires_service_key(monkeypatch):
    monkeypatch.setenv("INTERNAL_API_KEY", "profiling-test-key-with-at-least-32-bytes")
    response = client.post(
        "/api/ml/profiling/profile",
        json={"columns": ["x"], "records": [{"x": 1}]},
    )
    assert response.status_code == 401


def test_profiling_api_returns_structured_results_and_safe_validation_errors(monkeypatch):
    key = "profiling-test-key-with-at-least-32-bytes"
    monkeypatch.setenv("INTERNAL_API_KEY", key)
    headers = {"X-Internal-Key": key}

    success = client.post(
        "/api/ml/profiling/profile",
        headers=headers,
        json={"columns": ["x"], "records": [{"x": 1}, {"x": None}]},
    )
    invalid = client.post(
        "/api/ml/profiling/missingness",
        headers=headers,
        json={"columns": ["x"], "records": [{"other": 1}]},
    )

    assert success.status_code == 200
    assert success.json()["columns"][0]["numeric_stats"]["mean"] == 1
    assert success.json()["missing_cell_count"] == 1
    assert invalid.status_code == 422
    assert "same columns" in invalid.json()["detail"]


def test_profiling_api_keeps_malformed_request_as_validation_error(monkeypatch):
    key = "profiling-test-key-with-at-least-32-bytes"
    monkeypatch.setenv("INTERNAL_API_KEY", key)

    response = client.post(
        "/api/ml/profiling/profile",
        headers={"X-Internal-Key": key},
        json={"columns": ["x"]},
    )

    assert response.status_code == 422
