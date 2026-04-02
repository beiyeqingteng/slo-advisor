import pytest
from sqlalchemy import select

from src.models.service import Service, ServiceTier, ServiceType
from src.models.edge import Edge, CallType, Criticality, EdgeStatus


@pytest.mark.asyncio
async def test_create_service(db_session):
    svc = Service(
        service_name="test-service",
        tier=ServiceTier.CRITICAL,
        owner="test-team",
        type=ServiceType.INTERNAL,
    )
    db_session.add(svc)
    await db_session.commit()
    await db_session.refresh(svc)

    assert svc.id is not None
    assert svc.service_name == "test-service"
    assert svc.tier == ServiceTier.CRITICAL


@pytest.mark.asyncio
async def test_create_edge(db_session):
    svc_a = Service(service_name="a", tier=ServiceTier.STANDARD, owner="t", type=ServiceType.INTERNAL)
    svc_b = Service(service_name="b", tier=ServiceTier.STANDARD, owner="t", type=ServiceType.INTERNAL)
    db_session.add_all([svc_a, svc_b])
    await db_session.commit()

    edge = Edge(from_id=svc_a.id, to_id=svc_b.id, call_type=CallType.SYNC, criticality=Criticality.HARD, status=EdgeStatus.CONFIRMED)
    db_session.add(edge)
    await db_session.commit()

    result = await db_session.execute(select(Edge).where(Edge.from_id == svc_a.id))
    loaded = result.scalar_one()
    assert loaded.to_id == svc_b.id
    assert loaded.criticality == Criticality.HARD
