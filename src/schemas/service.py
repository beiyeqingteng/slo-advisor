from datetime import datetime
from pydantic import BaseModel


class ServiceCreate(BaseModel):
    service_name: str
    tier: str
    owner: str
    type: str


class ServiceResponse(BaseModel):
    id: int
    service_name: str
    tier: str
    owner: str
    type: str
    created_at: datetime
    updated_at: datetime

    model_config = {"from_attributes": True}


class ServiceListResponse(BaseModel):
    services: list[ServiceResponse]
    pagination: dict
