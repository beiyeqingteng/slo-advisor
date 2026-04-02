from datetime import datetime
from pydantic import BaseModel


class DependencyItem(BaseModel):
    from_id: int
    to_id: int
    call_type: str
    criticality: str


class DependencyBatch(BaseModel):
    dependencies: list[DependencyItem]


class DependencyResponse(BaseModel):
    ingestion_id: str
    status: str
    dependencies_received: int
    invalid_ids: list[int]


class DependencyDeleteRequest(BaseModel):
    from_id: int
    to_id: int


class DependencyConfirmRequest(BaseModel):
    from_id: int
    to_id: int
    status: str = "CONFIRMED"


class DependencyConfirmResponse(BaseModel):
    from_id: int
    to_id: int
    status: str
    confirmed_by: str
    confirmed_at: datetime
