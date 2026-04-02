from datetime import datetime
from pydantic import BaseModel

from src.schemas.common import PaginationMeta


class AuditLogEntry(BaseModel):
    timestamp: datetime
    service_id: int
    service_name: str
    action: str
    recommendation_id: str | None = None
    slo_before: list[dict] | None = None
    slo_after: list[dict] | None = None
    actor: str
    reason: str


class AuditLogResponse(BaseModel):
    entries: list[AuditLogEntry]
    pagination: PaginationMeta
