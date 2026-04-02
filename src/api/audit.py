from fastapi import APIRouter, Depends, Query
from sqlalchemy import select, func
from sqlalchemy.ext.asyncio import AsyncSession

from src.api.deps import verify_api_key
from src.database import get_db
from src.models import AuditLog, Service

router = APIRouter(prefix="/api/v1", tags=["audit"])


@router.get("/recommendations/audit-log")
async def get_audit_log(
    service_id: int | None = None,
    action: str | None = None,
    page: int = Query(1, ge=1),
    page_size: int = Query(100, ge=1, le=500),
    session: AsyncSession = Depends(get_db),
    _: str = Depends(verify_api_key),
):
    query = select(AuditLog).join(Service, AuditLog.service_id == Service.id)
    count_query = select(func.count()).select_from(AuditLog)

    if service_id:
        query = query.where(AuditLog.service_id == service_id)
        count_query = count_query.where(AuditLog.service_id == service_id)
    if action:
        actions = [a.strip() for a in action.split(",")]
        query = query.where(AuditLog.action.in_(actions))
        count_query = count_query.where(AuditLog.action.in_(actions))

    total = (await session.execute(count_query)).scalar()
    offset = (page - 1) * page_size
    result = await session.execute(
        query.order_by(AuditLog.timestamp.desc()).offset(offset).limit(page_size)
    )
    rows = result.scalars().all()

    entries = []
    for row in rows:
        svc = await session.get(Service, row.service_id)
        entries.append({
            "timestamp": row.timestamp.isoformat(),
            "service_id": row.service_id,
            "service_name": svc.service_name if svc else "unknown",
            "action": row.action,
            "recommendation_id": row.recommendation_id,
            "slo_before": row.slo_before,
            "slo_after": row.slo_after,
            "actor": row.actor,
            "reason": row.reason,
        })

    return {
        "entries": entries,
        "pagination": {"page": page, "page_size": page_size, "total": total},
    }
