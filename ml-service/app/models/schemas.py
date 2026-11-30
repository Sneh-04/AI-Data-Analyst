from typing import Any, Dict, List, Literal, Optional
import math

from pydantic import BaseModel, ConfigDict, Field, StrictStr, field_validator, model_validator
from pydantic.alias_generators import to_camel


class NumericDomainConstraint(BaseModel):
    min_value: float | None = None
    max_value: float | None = None
    integer: bool = False

    @model_validator(mode="after")
    def validate_bounds(self):
        if self.min_value is not None and not math.isfinite(self.min_value):
            raise ValueError("min_value must be finite")
        if self.max_value is not None and not math.isfinite(self.max_value):
            raise ValueError("max_value must be finite")
        if (
            self.min_value is not None
            and self.max_value is not None
            and self.min_value > self.max_value
        ):
            raise ValueError("min_value must not exceed max_value")
        return self


class ImputationDomainConstraint(NumericDomainConstraint):
    model_config = ConfigDict(
        extra="forbid",
        alias_generator=to_camel,
        populate_by_name=True,
    )


class DatasetPayload(BaseModel):
    """Every ML endpoint receives the dataset as JSON records (like df.to_dict('records')).
    Spring Boot fetches the raw file from storage, converts to JSON, and forwards it here.
    Keeping this service stateless makes it horizontally scalable."""
    records: List[Dict[str, Any]] = Field(..., description="Dataset rows as JSON records")


class DatasetAnalysisRequest(BaseModel):
    """Stored table payload used only by Spring-to-ML analysis calls."""

    columns: List[StrictStr]
    records: List[Dict[str, Any]]
    sentinel_values: List[StrictStr] = Field(default_factory=list, max_length=50)

    @field_validator("sentinel_values")
    @classmethod
    def validate_sentinels(cls, values: List[str]) -> List[str]:
        if any(not value.strip() or len(value) > 128 for value in values):
            raise ValueError("Sentinel values must be non-empty and at most 128 characters.")
        return values


class ImputationSource(BaseModel):
    model_config = ConfigDict(
        extra="forbid",
        alias_generator=to_camel,
        populate_by_name=True,
    )

    version_number: int | None = Field(default=None, ge=1)
    source_artifact_sha256: StrictStr = Field(pattern=r"^[0-9a-f]{64}$")


class ImputationRequest(BaseModel):
    model_config = ConfigDict(
        extra="forbid",
        alias_generator=to_camel,
        populate_by_name=True,
    )

    schema_version: Literal["imputation-request-v1"]
    source: ImputationSource
    columns: List[StrictStr]
    records: List[Dict[str, Any]]
    method: Literal["nfcp_point_fill"]
    seed: Literal[42]
    draw_count: Literal[20]
    configuration_version: Literal["nfcp_point_fill_v1"]
    missing_value_policy_version: Literal["phase7b-v1"]
    sentinel_values: List[StrictStr] = Field(max_length=50)
    identifier_columns: List[StrictStr]
    domain_constraints: Dict[StrictStr, ImputationDomainConstraint] = Field(
        default_factory=dict,
    )

    @field_validator("sentinel_values")
    @classmethod
    def validate_imputation_sentinels(cls, values: List[str]) -> List[str]:
        if any(not value.strip() or len(value) > 128 for value in values):
            raise ValueError("Sentinel values must be non-empty and at most 128 characters.")
        return values


class CleaningRequest(DatasetPayload):
    strategy: str = Field("auto", description="'auto' | 'knn' | 'multiple' | 'custom'")
    custom_strategies: Optional[Dict[str, str]] = None
    identifier_columns: Optional[List[str]] = None
    domain_constraints: Optional[Dict[str, NumericDomainConstraint]] = None
    mnar_deltas: Optional[Dict[str, float]] = Field(
        None,
        description="Optional additive numeric delta adjustments for MNAR sensitivity scenarios",
    )
    remove_duplicates: bool = True
    outlier_method: str = Field("iqr", description="'iqr' | 'isolation_forest' | 'none'")
    outlier_columns: Optional[List[str]] = None


class TypeConversionRequest(DatasetPayload):
    conversions: Dict[str, str]


class ForecastRequest(DatasetPayload):
    date_column: str
    value_column: str
    periods: int = Field(30, ge=1, le=365)
    model: Literal["auto", "naive", "seasonal_naive", "holt", "arima", "sarima", "ensemble"] = Field(
        "auto",
        description="'auto' | 'naive' | 'seasonal_naive' | 'holt' | 'arima' | 'sarima' | 'ensemble'",
    )


class InsightsRequest(DatasetPayload):
    focus_columns: Optional[List[str]] = None
    use_llm: bool = False
    llm_provider: str = Field("offline", description="'offline' | 'openai' | 'gemini'")


class ChatRequest(DatasetPayload):
    dataset_id: int
    question: str
    history: Optional[List[Dict[str, str]]] = None
