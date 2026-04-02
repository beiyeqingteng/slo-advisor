from pydantic import BaseModel


class ImpactTargetItem(BaseModel):
    metric_type: str
    target: float
    unit: str


class ImpactRequest(BaseModel):
    service_id: int
    proposed_targets: list[ImpactTargetItem]


class AffectedService(BaseModel):
    service_id: int
    service_name: str
    impact: str
    current_target: dict | None = None
    required_target: dict | None = None


class Bottleneck(BaseModel):
    service_id: int
    service_name: str
    constraint: str
    suggestion: str


class WhatIfScenario(BaseModel):
    scenario: str
    new_ceiling: float
    feasibility: str


class ImpactResponse(BaseModel):
    feasibility: str
    reason: str
    affected_services: list[AffectedService]
    dependency_bottlenecks: list[Bottleneck]
    what_if_scenarios: list[WhatIfScenario] = []
