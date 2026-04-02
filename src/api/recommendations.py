from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from src.api.deps import verify_api_key
from src.database import get_db
from src.models import Recommendation, Service, ServiceSloTarget

router = APIRouter(prefix="/api/v1", tags=["recommendations"])


@router.get("/services/{service_id}/slo-recommendations")
async def get_recommendations(
    service_id: int,
    include_explanation: bool = Query(True),
    include_alternatives: bool = Query(False),
    session: AsyncSession = Depends(get_db),
    _: str = Depends(verify_api_key),
):
    svc = await session.get(Service, service_id)
    if not svc:
        raise HTTPException(status_code=404, detail={
            "error": {"code": "NOT_FOUND", "message": f"Service {service_id} not found"}
        })

    result = await session.execute(
        select(Recommendation).where(Recommendation.service_id == service_id)
    )
    rec = result.scalar_one_or_none()
    if not rec:
        raise HTTPException(status_code=404, detail={
            "error": {"code": "NOT_FOUND", "message": f"No recommendations for service {service_id}"}
        })

    slo_result = await session.execute(
        select(ServiceSloTarget).where(ServiceSloTarget.service_id == service_id)
    )
    current_slo_rows = slo_result.scalars().all()
    current_slo = None
    if current_slo_rows:
        current_slo = {
            "version": current_slo_rows[0].version,
            "targets": [
                {"metric_type": t.metric_type.value, "target": float(t.target), "unit": t.unit.value}
                for t in current_slo_rows
            ],
        }

    api_targets = []
    for key, val in rec.targets.items():
        api_targets.append({
            "metric_type": key.upper(),
            "target": val["value"],
            "unit": val["unit"].upper(),
        })

    envelope_list = []
    for key, val in rec.constraint_envelope.items():
        envelope_list.append({
            "metric_type": key.upper(),
            "min": val["min"],
            "max": val["max"],
        })

    response = {
        "service_id": service_id,
        "service_name": svc.service_name,
        "generated_at": rec.generated_at.isoformat(),
        "data_window": rec.data_window,
        "confidence": rec.confidence,
        "recommendation": {"targets": api_targets},
        "current_slo": current_slo,
        "constraint_envelope": envelope_list,
        "error_budget": rec.error_budget,
        "flags": rec.flags,
    }

    if include_explanation:
        response["explanation"] = rec.explanation
        response["data_sources"] = rec.data_sources

    if include_alternatives:
        response["alternatives"] = rec.alternatives

    return response
