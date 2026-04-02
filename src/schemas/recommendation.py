from datetime import datetime
from pydantic import BaseModel


class TargetItem(BaseModel):
    metric_type: str
    target: float
    unit: str


class EnvelopeItem(BaseModel):
    metric_type: str
    min: float
    max: float


class DataSourceItem(BaseModel):
    type: str
    id: str | None = None
    source: str | None = None
    relevance: str | None = None


class AlternativeItem(BaseModel):
    label: str
    confidence: str
    targets: list[TargetItem]
    tradeoff: str


class RecommendationResponse(BaseModel):
    service_id: int
    service_name: str
    generated_at: datetime
    data_window: str
    status: str = "READY"
    confidence: str | None = None
    recommendation: dict
    current_slo: dict | None = None
    constraint_envelope: list[EnvelopeItem]
    error_budget: dict
    explanation: str
    data_sources: list[DataSourceItem]
    flags: list[str]
    alternatives: list[AlternativeItem] = []
