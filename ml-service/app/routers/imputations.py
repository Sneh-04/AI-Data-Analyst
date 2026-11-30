"""Internal, bounded Phase 7C point-fill endpoint."""

from __future__ import annotations

import json
import logging
import os
import platform
from importlib.metadata import version

from fastapi import APIRouter
from fastapi.responses import JSONResponse, Response
from threadpoolctl import threadpool_info

from app.models.schemas import ImputationRequest
from app.services.nfcp_point_fill import (
    ImputationInputError,
    impute_nfcp_point_fill_v1,
)

router = APIRouter()
logger = logging.getLogger(__name__)
MAX_IMPUTATION_RESULT_JSON_BYTES = 33_554_432


def _bounded_json_response(payload: dict) -> Response:
    encoder = json.JSONEncoder(
        ensure_ascii=False,
        allow_nan=False,
        separators=(",", ":"),
    )
    body = bytearray()
    for chunk in encoder.iterencode(payload):
        encoded = chunk.encode("utf-8")
        if len(body) + len(encoded) > MAX_IMPUTATION_RESULT_JSON_BYTES:
            return JSONResponse(
                status_code=500,
                content={"code": "IMPUTATION_RESULT_TOO_LARGE"},
            )
        body.extend(encoded)
    return Response(content=bytes(body), media_type="application/json")


@router.post("")
def impute(payload: ImputationRequest):
    try:
        result = impute_nfcp_point_fill_v1(payload)
    except ImputationInputError as error:
        issue = (
            [{"columnOrdinal": error.issue_ordinal, "code": error.code}]
            if error.issue_ordinal is not None
            else []
        )
        status = 413 if error.code == "INPUT_LIMIT_EXCEEDED" else 422
        return JSONResponse(
            status_code=status,
            content={"code": error.code, "issues": issue},
        )
    except (TypeError, ValueError, OverflowError):
        return JSONResponse(
            status_code=422,
            content={"code": "UNSUPPORTED_INPUT"},
        )
    except Exception:
        logger.error("imputation_failed")
        return JSONResponse(
            status_code=500,
            content={"code": "IMPUTATION_FAILED"},
        )

    response = {
        **result,
        "schemaVersion": payload.schema_version,
        "source": payload.source.model_dump(by_alias=True),
        "method": payload.method,
        "configurationVersion": payload.configuration_version,
        "seed": payload.seed,
        "drawCount": payload.draw_count,
        "missingValuePolicyVersion": payload.missing_value_policy_version,
        "provenance": {
            "pythonVersion": platform.python_version(),
            "numpyVersion": version("numpy"),
            "pandasVersion": version("pandas"),
            "scipyVersion": version("scipy"),
            "scikitLearnVersion": version("scikit-learn"),
            "applicationBuildId": os.getenv("APP_BUILD_ID", "unknown"),
            "nativeNumericalLibraries": [
                {
                    "userApi": item.get("user_api"),
                    "internalApi": item.get("internal_api"),
                    "version": item.get("version"),
                    "threadCount": item.get("num_threads"),
                }
                for item in threadpool_info()
            ],
        },
    }
    return _bounded_json_response(response)
