import uuid

from fastapi import APIRouter, Depends, HTTPException, Request
from sqlalchemy import and_, select, func
from sqlalchemy.ext.asyncio import AsyncSession

from src.api.deps import verify_api_key
from src.database import get_db
from src.models import Edge, Service, CallType, Criticality, EdgeStatus
from src.schemas.dependency import (
    DependencyBatch, DependencyDeleteRequest, DependencyResponse,
    DependencyConfirmRequest,
)

router = APIRouter(prefix="/api/v1", tags=["dependencies"])


@router.post("/services/dependencies", response_model=DependencyResponse, status_code=202)
async def ingest_dependencies(
    body: DependencyBatch,
    request: Request,
    session: AsyncSession = Depends(get_db),
    _: str = Depends(verify_api_key),
):
    invalid_ids = []
    valid_count = 0

    for dep in body.dependencies:
        from_svc = await session.get(Service, dep.from_id)
        to_svc = await session.get(Service, dep.to_id)
        if not from_svc or not to_svc:
            if not from_svc:
                invalid_ids.append(dep.from_id)
            if not to_svc:
                invalid_ids.append(dep.to_id)
            continue

        result = await session.execute(
            select(Edge).where(and_(Edge.from_id == dep.from_id, Edge.to_id == dep.to_id))
        )
        existing = result.scalar_one_or_none()
        same_team = from_svc.owner == to_svc.owner
        edge_status = EdgeStatus.CONFIRMED if same_team else EdgeStatus.PENDING

        if existing:
            existing.call_type = CallType(dep.call_type)
            existing.criticality = Criticality(dep.criticality)
            if existing.status != EdgeStatus.CONFIRMED:
                existing.status = edge_status
        else:
            edge = Edge(
                from_id=dep.from_id,
                to_id=dep.to_id,
                call_type=CallType(dep.call_type),
                criticality=Criticality(dep.criticality),
                status=edge_status,
                confirmed_by=from_svc.owner if same_team else None,
                confirmed_at=func.now() if same_team else None,
            )
            session.add(edge)
        valid_count += 1

    await session.commit()

    graph_store = request.app.state.graph_store
    await graph_store.rebuild(session)

    ingestion_id = f"ing-{uuid.uuid4().hex[:12]}"
    return DependencyResponse(
        ingestion_id=ingestion_id,
        status="completed",
        dependencies_received=len(body.dependencies),
        invalid_ids=list(set(invalid_ids)),
    )


@router.delete("/services/dependencies")
async def delete_dependency(
    body: DependencyDeleteRequest,
    request: Request,
    session: AsyncSession = Depends(get_db),
    _: str = Depends(verify_api_key),
):
    result = await session.execute(
        select(Edge).where(and_(Edge.from_id == body.from_id, Edge.to_id == body.to_id))
    )
    edge = result.scalar_one_or_none()
    if not edge:
        raise HTTPException(status_code=404, detail={
            "error": {"code": "NOT_FOUND",
                      "message": f"No dependency from service {body.from_id} to service {body.to_id}"}
        })

    await session.delete(edge)
    await session.commit()

    graph_store = request.app.state.graph_store
    await graph_store.rebuild(session)

    return {"deleted": True, "from_id": body.from_id, "to_id": body.to_id}


@router.patch("/services/dependencies")
async def confirm_dependency(
    body: DependencyConfirmRequest,
    request: Request,
    session: AsyncSession = Depends(get_db),
    api_key: str = Depends(verify_api_key),
):
    result = await session.execute(
        select(Edge).where(and_(Edge.from_id == body.from_id, Edge.to_id == body.to_id))
    )
    edge = result.scalar_one_or_none()
    if not edge:
        raise HTTPException(status_code=404, detail={
            "error": {"code": "NOT_FOUND",
                      "message": f"No dependency from service {body.from_id} to service {body.to_id}"}
        })

    to_svc = await session.get(Service, body.to_id)
    edge.status = EdgeStatus.CONFIRMED
    edge.confirmed_by = to_svc.owner if to_svc else "unknown"
    edge.confirmed_at = func.now()

    await session.commit()

    graph_store = request.app.state.graph_store
    await graph_store.rebuild(session)

    return {
        "from_id": body.from_id,
        "to_id": body.to_id,
        "status": "CONFIRMED",
        "confirmed_by": edge.confirmed_by,
        "confirmed_at": edge.confirmed_at.isoformat() if hasattr(edge.confirmed_at, 'isoformat') else str(edge.confirmed_at),
    }
