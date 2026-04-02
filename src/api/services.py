from fastapi import APIRouter, Depends, Query
from sqlalchemy import select, func
from sqlalchemy.ext.asyncio import AsyncSession

from src.api.deps import verify_api_key
from src.database import get_db
from src.models import Service, ServiceTier, ServiceType
from src.schemas.service import ServiceCreate, ServiceResponse, ServiceListResponse

router = APIRouter(prefix="/api/v1", tags=["services"])


@router.post("/services", response_model=ServiceResponse, status_code=201)
async def register_service(
    body: ServiceCreate,
    session: AsyncSession = Depends(get_db),
    _: str = Depends(verify_api_key),
):
    result = await session.execute(
        select(Service).where(Service.service_name == body.service_name)
    )
    existing = result.scalar_one_or_none()

    if existing:
        existing.tier = ServiceTier(body.tier)
        existing.owner = body.owner
        existing.type = ServiceType(body.type)
        await session.commit()
        await session.refresh(existing)
        return existing

    svc = Service(
        service_name=body.service_name,
        tier=ServiceTier(body.tier),
        owner=body.owner,
        type=ServiceType(body.type),
    )
    session.add(svc)
    await session.commit()
    await session.refresh(svc)
    return svc


@router.get("/services", response_model=ServiceListResponse)
async def list_services(
    tier: str | None = None,
    owner: str | None = None,
    type: str | None = None,
    page: int = Query(1, ge=1),
    page_size: int = Query(50, ge=1, le=200),
    session: AsyncSession = Depends(get_db),
    _: str = Depends(verify_api_key),
):
    query = select(Service)
    count_query = select(func.count()).select_from(Service)

    if tier:
        query = query.where(Service.tier == ServiceTier(tier))
        count_query = count_query.where(Service.tier == ServiceTier(tier))
    if owner:
        query = query.where(Service.owner == owner)
        count_query = count_query.where(Service.owner == owner)
    if type:
        query = query.where(Service.type == ServiceType(type))
        count_query = count_query.where(Service.type == ServiceType(type))

    total = (await session.execute(count_query)).scalar()
    offset = (page - 1) * page_size
    result = await session.execute(query.offset(offset).limit(page_size))
    services = result.scalars().all()

    return ServiceListResponse(
        services=[ServiceResponse.model_validate(s) for s in services],
        pagination={"page": page, "page_size": page_size, "total": total},
    )
