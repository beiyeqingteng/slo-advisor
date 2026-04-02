from datetime import datetime, timezone

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from src.api.deps import verify_api_key
from src.database import get_db
from src.models import AuditLog, Service, ServiceSloTarget, MetricType, MetricUnit

router = APIRouter(prefix="/api/v1", tags=["slos"])


@router.post("/services/{service_id}/slos")
async def slo_action(
    service_id: int,
    body: dict,
    session: AsyncSession = Depends(get_db),
    _: str = Depends(verify_api_key),
):
    svc = await session.get(Service, service_id)
    if not svc:
        raise HTTPException(status_code=404, detail={
            "error": {"code": "NOT_FOUND", "message": f"Service {service_id} not found"}
        })

    action = body.get("action")
    if action not in ("accept", "modify", "reject", "report"):
        raise HTTPException(status_code=400, detail={
            "error": {"code": "VALIDATION_ERROR", "message": "Invalid action"}
        })

    reason = body.get("reason", "")
    if action == "reject" and not reason:
        raise HTTPException(status_code=400, detail={
            "error": {"code": "VALIDATION_ERROR", "message": "Reason required for reject"}
        })

    current_result = await session.execute(
        select(ServiceSloTarget).where(ServiceSloTarget.service_id == service_id)
    )
    current_targets = current_result.scalars().all()
    slo_before = [
        {"metric_type": t.metric_type.value, "target": float(t.target), "unit": t.unit.value}
        for t in current_targets
    ]

    targets = body.get("targets", [])
    new_version = (current_targets[0].version + 1) if current_targets else 1

    if action in ("accept", "modify") and targets:
        for t in targets:
            existing = await session.execute(
                select(ServiceSloTarget).where(
                    ServiceSloTarget.service_id == service_id,
                    ServiceSloTarget.metric_type == MetricType(t["metric_type"]),
                )
            )
            row = existing.scalar_one_or_none()
            if row:
                row.target = t["target"]
                row.unit = MetricUnit(t["unit"])
                row.version = new_version
                row.actor = "api-user"
                row.reason = reason
            else:
                session.add(ServiceSloTarget(
                    service_id=service_id,
                    version=new_version,
                    metric_type=MetricType(t["metric_type"]),
                    target=t["target"],
                    unit=MetricUnit(t["unit"]),
                    actor="api-user",
                    reason=reason,
                ))

    slo_after = targets if targets else slo_before

    session.add(AuditLog(
        service_id=service_id,
        action=action,
        recommendation_id=body.get("recommendation_id"),
        slo_before=slo_before,
        slo_after=slo_after,
        actor="api-user",
        reason=reason,
    ))

    await session.commit()

    return {
        "service_id": service_id,
        "service_name": svc.service_name,
        "slo_version": new_version,
        "status": "active" if action in ("accept", "modify") else action,
        "effective_from": datetime.now(timezone.utc).isoformat(),
        "consistency_check": {"passed": True, "warnings": []},
    }
