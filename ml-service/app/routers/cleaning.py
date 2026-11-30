import pandas as pd
from fastapi import APIRouter, HTTPException

from app.models.schemas import CleaningRequest, TypeConversionRequest, DatasetPayload
from app.services import cleaning_service as svc

router = APIRouter()


@router.post("/clean")
def clean_dataset(req: CleaningRequest):
    if req.strategy not in {"auto", "knn", "multiple", "custom"}:
        raise HTTPException(
            status_code=422, detail=f"unsupported imputation strategy: {req.strategy}"
        )
    if req.outlier_method not in {"iqr", "isolation_forest", "none"}:
        raise HTTPException(
            status_code=422, detail=f"unsupported outlier method: {req.outlier_method}"
        )
    try:
        svc.validate_record_schema(req.records)
    except ValueError as exception:
        raise HTTPException(status_code=422, detail=str(exception)) from exception
    df = svc.normalize_missing_values(pd.DataFrame(req.records))
    unknown_outlier_columns = set(req.outlier_columns or ()) - set(df.columns)
    if unknown_outlier_columns:
        raise HTTPException(
            status_code=422,
            detail=f"outlier_columns refer to unknown columns: {sorted(unknown_outlier_columns)}",
        )
    original_df = df.copy()
    repair_log = []

    try:
        df, missing_repairs = svc.fill_missing_values(
            df,
            strategy=req.strategy,
            custom_strategies=req.custom_strategies,
            mnar_deltas=req.mnar_deltas,
            domain_constraints=(
                None
                if req.domain_constraints is None
                else {
                    column: constraint.model_dump()
                    for column, constraint in req.domain_constraints.items()
                }
            ),
            identifier_columns=req.identifier_columns,
        )
    except ValueError as exception:
        raise HTTPException(status_code=422, detail=str(exception)) from exception
    repair_log.extend(missing_repairs)
    warnings = []
    if req.domain_constraints:
        warnings.append(
            "Explicit numeric domain constraints were enforced; integer-constrained imputations were rounded and validated."
        )
    identifier_names = (
        svc.resolve_identifier_columns(list(df.columns), req.identifier_columns)
        if req.strategy == "multiple"
        else set()
    )
    if identifier_names:
        warnings.append(
            "Identifier columns were preserved and excluded from imputation: "
            + ", ".join(sorted(identifier_names))
        )

    if req.remove_duplicates:
        if identifier_names:
            warnings.append(
                "Duplicate-row removal was skipped to preserve identifier-to-row associations."
            )
        else:
            df = svc.remove_duplicate_rows(df)

    protected_columns = set(req.domain_constraints or {}) | identifier_names
    if req.outlier_method == "iqr":
        cols = req.outlier_columns or df.select_dtypes(include="number").columns.tolist()
        skipped = sorted(set(cols) & protected_columns)
        if skipped:
            warnings.append(
                "Outlier handling was skipped for identifier/domain-constrained columns: "
                + ", ".join(skipped)
            )
        cols = [column for column in cols if column not in protected_columns]
        for col in cols:
            df, outlier_repairs = svc.handle_outliers_iqr(df, col)
            repair_log.extend(outlier_repairs)
    elif req.outlier_method == "isolation_forest":
        cols = req.outlier_columns or df.select_dtypes(include="number").columns.tolist()
        skipped = sorted(set(cols) & protected_columns)
        if skipped:
            warnings.append(
                "Outlier handling was skipped for identifier/domain-constrained columns: "
                + ", ".join(skipped)
            )
        cols = [column for column in cols if column not in protected_columns]
        if cols:
            df, outlier_repairs = svc.handle_outliers_isolation_forest(df, cols)
        else:
            outlier_repairs = []
        repair_log.extend(outlier_repairs)

    summary = svc.get_cleaning_summary(original_df, df)
    # Keep a bounded audit trail so explainability cannot create an oversized response.
    response = {
        "cleaned_records": df.to_dict(orient="records"),
        "summary": summary,
        "repair_log": repair_log[:500],
    }
    if warnings:
        response["warnings"] = warnings
    if req.strategy == "multiple":
        imputation_warning = (
            "This cleaning output is a single point-imputation result and must not "
            "be used as a pooled multiple-imputation analysis."
        )
        response["imputation_output_type"] = "point_fill_only"
        response["valid_for_pooled_inference"] = False
        response["warnings"] = [*response.get("warnings", []), imputation_warning]
        response["imputation_note"] = (
            "Cleaning returns a single point fill only; it is not valid for pooled inference."
        )
    if len(repair_log) > 500:
        response["repair_log_truncated"] = True
    return response


@router.post("/suggest-types")
def suggest_types(payload: DatasetPayload):
    df = pd.DataFrame(payload.records)
    return {"suggestions": svc.suggest_type_conversions(df)}


@router.post("/convert-types")
def convert_types(req: TypeConversionRequest):
    df = pd.DataFrame(req.records)
    df = svc.convert_column_types(df, req.conversions)
    return {"records": df.to_dict(orient="records")}
