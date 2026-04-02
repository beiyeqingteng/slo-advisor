from pydantic import BaseModel


class SloTargetItem(BaseModel):
    metric_type: str
    target: float
    unit: str


class SloActionRequest(BaseModel):
    action: str
    targets: list[SloTargetItem] = []
    reason: str
    recommendation_id: str | None = None


class ConsistencyCheck(BaseModel):
    passed: bool
    warnings: list[str] = []


class SloActionResponse(BaseModel):
    service_id: int
    service_name: str
    slo_version: int
    status: str
    effective_from: str
    consistency_check: ConsistencyCheck
