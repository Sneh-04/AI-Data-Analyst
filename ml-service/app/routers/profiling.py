from fastapi import APIRouter, HTTPException

from app.models.schemas import DatasetAnalysisRequest
from app.services.profiling_service import (
    ProfileLimitError,
    analyze_missingness as run_missingness_analysis,
    profile_dataset as run_dataset_profile,
)

router = APIRouter()


def _run_analysis(operation, payload: DatasetAnalysisRequest):
    try:
        return operation(payload.columns, payload.records, payload.sentinel_values)
    except ProfileLimitError as exception:
        raise HTTPException(status_code=413, detail=str(exception)) from exception
    except ValueError as exception:
        raise HTTPException(status_code=422, detail=str(exception)) from exception


@router.post("/profile")
def profile_dataset(payload: DatasetAnalysisRequest):
    return _run_analysis(run_dataset_profile, payload)


@router.post("/missingness")
def missingness_analysis(payload: DatasetAnalysisRequest):
    return _run_analysis(run_missingness_analysis, payload)
