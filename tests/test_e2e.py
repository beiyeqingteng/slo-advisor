"""End-to-end smoke test: seed -> pipeline -> API read.
Uses the test database, no real LLM calls."""
import pytest
from unittest.mock import patch

from src.models import (
    Service, ServiceTier, ServiceType, Edge, CallType, Criticality, EdgeStatus,
    Metric, MetricName, MetricUnit,
)
from src.graph.builder import GraphStore
from src.pipeline.orchestrator import run_full_pipeline

from datetime import datetime, timedelta, timezone
import numpy as np


@pytest.mark.asyncio
async def test_e2e_pipeline_and_api(db_session, client):
    """Seed a small graph, run pipeline, verify recommendation via API."""
    # Seed 3 services: A -> B -> C (all HARD)
    a = Service(service_name="svc-a", tier=ServiceTier.IMPORTANT, owner="t", type=ServiceType.INTERNAL)
    b = Service(service_name="svc-b", tier=ServiceTier.IMPORTANT, owner="t", type=ServiceType.INTERNAL)
    c = Service(service_name="svc-c", tier=ServiceTier.STANDARD, owner="t", type=ServiceType.INTERNAL)
    db_session.add_all([a, b, c])
    await db_session.flush()

    db_session.add(Edge(from_id=a.id, to_id=b.id, call_type=CallType.SYNC, criticality=Criticality.HARD, status=EdgeStatus.CONFIRMED))
    db_session.add(Edge(from_id=b.id, to_id=c.id, call_type=CallType.SYNC, criticality=Criticality.HARD, status=EdgeStatus.CONFIRMED))

    # Seed 30 days of metrics for each
    now = datetime.now(timezone.utc)
    np.random.seed(42)
    for svc in [a, b, c]:
        for day in range(30):
            ts = now - timedelta(days=30 - day)
            db_session.add(Metric(service_id=svc.id, timestamp=ts, metric_type=MetricName.AVAILABILITY, value=99.7, unit=MetricUnit.PERCENT))
            db_session.add(Metric(service_id=svc.id, timestamp=ts, metric_type=MetricName.P95_LATENCY, value=200.0, unit=MetricUnit.MS))
            db_session.add(Metric(service_id=svc.id, timestamp=ts, metric_type=MetricName.ERROR_RATE, value=0.1, unit=MetricUnit.PERCENT))
            db_session.add(Metric(service_id=svc.id, timestamp=ts, metric_type=MetricName.THROUGHPUT, value=10000, unit=MetricUnit.RPS))
    await db_session.commit()

    # Build graph
    graph_store = GraphStore()
    await graph_store.rebuild(db_session)

    # Patch the app's graph store
    from src.main import app
    app.state.graph_store = graph_store

    # Run pipeline (Stage 3 falls back to template since no Azure credentials in tests)
    with patch("src.pipeline.stage3_llm.settings") as mock_settings:
        mock_settings.azure_openai_endpoint = ""
        mock_settings.azure_openai_api_key = ""
        mock_settings.tier_bounds = __import__("src.config", fromlist=["settings"]).settings.tier_bounds
        mock_settings.similarity_threshold = 0.7
        mock_settings.rag_token_budget = 2000
        mock_settings.azure_openai_chat_deployment = "gpt-4o"
        mock_settings.azure_openai_chat_api_version = "2025-01-01-preview"
        mock_settings.azure_openai_embedding_deployment = "text-embedding-3-small"
        mock_settings.azure_openai_embedding_api_version = "2023-05-15"
        mock_settings.embedding_dimensions = 1536

        count = await run_full_pipeline(db_session, graph_store)

    assert count == 3

    # Verify via API
    headers = {"X-API-Key": "demo-api-key-123"}
    resp = await client.get(f"/api/v1/services/{a.id}/slo-recommendations", headers=headers)
    assert resp.status_code == 200
    data = resp.json()
    assert data["service_id"] == a.id
    assert data["confidence"] in ("HIGH", "MEDIUM", "LOW")
    assert len(data["recommendation"]["targets"]) > 0
    assert len(data["constraint_envelope"]) > 0
