import numpy as np
import pytest

from app.models.schemas import ImputationRequest
from app.services import nfcp_point_fill
from app.services.nfcp_point_fill import (
    ImputationInputError,
    impute_nfcp_point_fill_v1,
)


def _request(records, columns, **overrides):
    values = {
        "schemaVersion": "imputation-request-v1",
        "source": {
            "versionNumber": None,
            "sourceArtifactSha256": "a" * 64,
        },
        "columns": columns,
        "records": records,
        "method": "nfcp_point_fill",
        "seed": 42,
        "drawCount": 20,
        "configurationVersion": "nfcp_point_fill_v1",
        "missingValuePolicyVersion": "phase7b-v1",
        "sentinelValues": [],
        "identifierColumns": [],
        "domainConstraints": {},
    }
    values.update(overrides)
    return ImputationRequest.model_validate(values)


def test_nfcp_point_fill_uses_fixed_draw_seeds_and_preserves_observed_values(monkeypatch):
    seeds = []
    factory = nfcp_point_fill.make_nfcp_point_fill_v1_imputer

    def capture(seed, minimum, maximum):
        seeds.append(seed)
        return factory(seed, minimum, maximum)

    monkeypatch.setattr(nfcp_point_fill, "make_nfcp_point_fill_v1_imputer", capture)
    source = [
        {"predictor": index, "target": float(index * 3)}
        for index in range(40)
    ]
    for row in (3, 10, 22):
        source[row]["target"] = None
    expected_observed = {
        row: source[row]["target"]
        for row in range(len(source))
        if source[row]["target"] is not None
    }

    result = impute_nfcp_point_fill_v1(_request(source, ["predictor", "target"]))

    assert seeds == list(range(42, 62))
    assert result["drawSeeds"] == list(range(42, 62))
    assert result["status"] == "completed"
    assert result["summary"]["imputedCellCount"] == 3
    assert all(result["records"][row]["target"] == value for row, value in expected_observed.items())
    assert all(np.isfinite(result["records"][row]["target"]) for row in (3, 10, 22))
    assert result["diagnostics"]["featureOrdinals"] == [0, 1]


def test_categorical_boolean_and_binary_ties_use_first_observed_typed_value():
    records = [
        {"category": "z", "flag": True, "binary": 1},
        {"category": "a", "flag": False, "binary": 0},
        {"category": "a", "flag": True, "binary": 1},
        {"category": "z", "flag": False, "binary": 0},
        {"category": None, "flag": None, "binary": None},
    ]

    result = impute_nfcp_point_fill_v1(
        _request(records, ["category", "flag", "binary"])
    )

    assert result["records"][4] == {"category": "z", "flag": True, "binary": 1.0}
    assert result["resolvedMethods"] == {
        "category": "categorical_mode",
        "flag": "boolean_mode",
        "binary": "binary_numeric_mode",
    }
    assert result["diagnostics"]["numericDrawCount"] == 0


def test_phase7b_missingness_keeps_literal_null_text_observed_and_uses_explicit_sentinels():
    records = [
        {"category": "NULL", "other": "left"},
        {"category": "value", "other": "right"},
        {"category": None, "other": "left"},
    ]
    literal_request = _request(records, ["category", "other"])
    sentinel_request = _request(records, ["category", "other"], sentinelValues=["NULL"])

    literal_result = impute_nfcp_point_fill_v1(literal_request)
    sentinel_result = impute_nfcp_point_fill_v1(sentinel_request)

    assert literal_result["records"][2]["category"] == "NULL"
    assert sentinel_result["records"][0]["category"] == "value"
    assert sentinel_result["records"][2]["category"] == "value"


def test_single_eligible_numeric_feature_is_rejected_without_fallback(monkeypatch):
    def fail_if_called(*args, **kwargs):
        raise AssertionError("legacy marginal fallback must not be used")

    monkeypatch.setattr("app.services.cleaning_service._multiple_impute_column", fail_if_called)
    source = [{"target": float(index)} for index in range(8)]
    source[2]["target"] = None

    with pytest.raises(ImputationInputError) as error:
        impute_nfcp_point_fill_v1(_request(source, ["target"]))

    assert error.value.code == "NFCP_INELIGIBLE"


def test_confirmed_identifier_must_be_complete_and_unconfirmed_heuristic_is_not_excluded():
    source = [
        {"record_id": "a", "predictor": 1.0, "target": 3.0},
        {"record_id": "b", "predictor": 2.0, "target": None},
        {"record_id": "c", "predictor": 3.0, "target": 7.0},
        {"record_id": "d", "predictor": 4.0, "target": 9.0},
    ]

    result = impute_nfcp_point_fill_v1(
        _request(source, ["record_id", "predictor", "target"])
    )
    assert result["resolvedMethods"]["record_id"] == "no_missing_preserved"
    assert result["diagnostics"]["featureOrdinals"] == [1, 2]

    source[1]["record_id"] = None
    with pytest.raises(ImputationInputError) as error:
        impute_nfcp_point_fill_v1(
            _request(
                source,
                ["record_id", "predictor", "target"],
                identifierColumns=["record_id"],
            )
        )
    assert error.value.code == "MISSING_IDENTIFIER"


def test_invalid_types_and_all_missing_columns_reject_whole_run():
    with pytest.raises(ImputationInputError) as mixed:
        impute_nfcp_point_fill_v1(
            _request(
                [{"value": 1, "other": "a"}, {"value": "two", "other": "b"}],
                ["value", "other"],
            )
        )
    assert mixed.value.code == "UNSUPPORTED_INPUT"

    with pytest.raises(ImputationInputError) as empty:
        impute_nfcp_point_fill_v1(
            _request([{"value": None}, {"value": None}], ["value"])
        )
    assert empty.value.code == "ALL_MISSING_COLUMN"


def test_numeric_constraints_are_applied_after_aggregation_and_preserve_observed_values():
    source = [
        {"predictor": float(index), "target": float(index * 2)}
        for index in range(12)
    ]
    source[4]["target"] = None
    expected = source[3]["target"]
    result = impute_nfcp_point_fill_v1(
        _request(
            source,
            ["predictor", "target"],
            domainConstraints={
                "target": {"minValue": 0, "maxValue": 22, "integer": True},
            },
        )
    )

    assert result["records"][3]["target"] == expected
    assert float(result["records"][4]["target"]).is_integer()
    assert 0 <= result["records"][4]["target"] <= 22
