import json

from fastapi.testclient import TestClient

from app import main
from app.main import app
from app.routers import imputations

client = TestClient(app)
INTERNAL_KEY = "test-shared-key-0123456789abcdef"


def _payload(records=None, columns=None):
    return {
        "schemaVersion": "imputation-request-v1",
        "source": {
            "versionNumber": None,
            "sourceArtifactSha256": "a" * 64,
        },
        "columns": columns or ["category"],
        "records": records or [{"category": "a"}, {"category": None}],
        "method": "nfcp_point_fill",
        "seed": 42,
        "drawCount": 20,
        "configurationVersion": "nfcp_point_fill_v1",
        "missingValuePolicyVersion": "phase7b-v1",
        "sentinelValues": [],
        "identifierColumns": [],
        "domainConstraints": {},
    }


def test_internal_imputation_route_returns_bounded_completed_result(monkeypatch):
    monkeypatch.setenv("INTERNAL_API_KEY", INTERNAL_KEY)

    response = client.post(
        "/api/ml/imputations",
        headers={"X-Internal-Key": INTERNAL_KEY, "Accept-Encoding": "identity"},
        json=_payload(),
    )

    assert response.status_code == 200
    result = response.json()
    assert result["status"] == "completed"
    assert result["records"] == [{"category": "a"}, {"category": "a"}]
    assert result["configurationVersion"] == "nfcp_point_fill_v1"
    assert result["summary"]["imputedCellCount"] == 1
    assert len(response.content) <= imputations.MAX_IMPUTATION_RESULT_JSON_BYTES


def test_internal_imputation_route_rejects_unknown_fields_without_echoing_input(monkeypatch):
    monkeypatch.setenv("INTERNAL_API_KEY", INTERNAL_KEY)
    payload = _payload()
    payload["unexpected"] = "sensitive"

    response = client.post(
        "/api/ml/imputations",
        headers={"X-Internal-Key": INTERNAL_KEY},
        json=payload,
    )

    assert response.status_code == 400
    assert response.json() == {"code": "INVALID_IMPUTATION_REQUEST"}
    assert "sensitive" not in response.text


def test_internal_imputation_request_body_limit_counts_actual_bytes(monkeypatch):
    monkeypatch.setenv("INTERNAL_API_KEY", INTERNAL_KEY)
    monkeypatch.setattr(main, "MAX_IMPUTATION_REQUEST_JSON_BYTES", 10)

    response = client.post(
        "/api/ml/imputations",
        headers={"X-Internal-Key": INTERNAL_KEY},
        content=b"x" * 11,
    )

    assert response.status_code == 413
    assert response.json() == {"code": "IMPUTATION_REQUEST_TOO_LARGE"}


def test_internal_imputation_request_body_full_32_mib_boundary(monkeypatch):
    monkeypatch.setenv("INTERNAL_API_KEY", INTERNAL_KEY)
    limit = main.MAX_IMPUTATION_REQUEST_JSON_BYTES
    payload = _payload()
    payload["records"] = []
    prefix = json.dumps(payload, separators=(",", ":")).encode("utf-8")
    assert len(prefix) < limit - 1

    for size in (limit - 1, limit):
        body = prefix + b" " * (size - len(prefix))
        response = client.post(
            "/api/ml/imputations",
            headers={"X-Internal-Key": INTERNAL_KEY, "Content-Type": "application/json"},
            content=body,
        )
        assert len(body) == size
        assert response.status_code != 413

    oversized = prefix + b" " * (limit + 1 - len(prefix))
    response = client.post(
        "/api/ml/imputations",
        headers={"X-Internal-Key": INTERNAL_KEY, "Content-Type": "application/json"},
        content=oversized,
    )
    assert len(oversized) == limit + 1
    assert response.status_code == 413
    assert response.json() == {"code": "IMPUTATION_REQUEST_TOO_LARGE"}


def test_internal_imputation_rejects_non_identity_request_coding(monkeypatch):
    monkeypatch.setenv("INTERNAL_API_KEY", INTERNAL_KEY)

    response = client.post(
        "/api/ml/imputations",
        headers={
            "X-Internal-Key": INTERNAL_KEY,
            "Content-Encoding": "gzip",
        },
        content=b"compressed",
    )

    assert response.status_code == 415
    assert response.json() == {"code": "UNSUPPORTED_CONTENT_ENCODING"}


def test_bounded_result_serializer_counts_complete_utf8_json_entity(monkeypatch):
    payload = {"value": "é"}
    encoded = json.dumps(payload, ensure_ascii=False, allow_nan=False, separators=(",", ":")).encode("utf-8")
    monkeypatch.setattr(imputations, "MAX_IMPUTATION_RESULT_JSON_BYTES", len(encoded))

    exact = imputations._bounded_json_response(payload)

    assert exact.status_code == 200
    assert exact.body == encoded

    monkeypatch.setattr(imputations, "MAX_IMPUTATION_RESULT_JSON_BYTES", len(encoded) - 1)
    oversized = imputations._bounded_json_response(payload)

    assert oversized.status_code == 500
    assert json.loads(oversized.body) == {"code": "IMPUTATION_RESULT_TOO_LARGE"}


def test_bounded_result_serializer_full_32_mib_boundary():
    limit = imputations.MAX_IMPUTATION_RESULT_JSON_BYTES
    prefix = b'{"value":"'
    suffix = b'"}'

    for size in (limit - 1, limit):
        payload = {"value": "x" * (size - len(prefix) - len(suffix))}
        response = imputations._bounded_json_response(payload)
        assert response.status_code == 200
        assert len(response.body) == size
        del payload, response

    payload = {"value": "x" * (limit + 1 - len(prefix) - len(suffix))}
    oversized = imputations._bounded_json_response(payload)
    assert oversized.status_code == 500
    assert json.loads(oversized.body) == {"code": "IMPUTATION_RESULT_TOO_LARGE"}
