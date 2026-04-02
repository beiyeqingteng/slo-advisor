import pytest
from unittest.mock import AsyncMock, patch

from src.pipeline.orchestrator import run_pipeline_for_service


@pytest.mark.asyncio
async def test_pipeline_produces_recommendation():
    """Integration-level test: mock DB queries and LLM, verify pipeline output structure."""
    mock_session = AsyncMock()

    with patch("src.pipeline.orchestrator.get_metrics_for_service") as mock_metrics, \
         patch("src.pipeline.orchestrator.run_stage3") as mock_stage3:

        mock_metrics.return_value = {
            "daily_availability": [99.6] * 30,
            "p95_latency_samples": [400.0] * 30,
            "error_rate_samples": [0.15] * 30,
            "total_requests_30d": 1_000_000,
            "incident_indices": [],
        }
        mock_stage3.return_value = {
            "targets": {
                "availability": {"value": 99.6, "unit": "percent"},
                "latency_p95": {"value": 450, "unit": "ms"},
                "error_rate": {"value": 0.15, "unit": "percent"},
            },
            "confidence": {"overall": 0.78, "band": "MEDIUM", "factors": ["stable"]},
            "explanation": "Test explanation",
            "data_sources": [],
            "flags": [],
        }

        result = await run_pipeline_for_service(
            session=mock_session,
            service_id=1,
            service_name="test-service",
            tier="IMPORTANT",
            service_type="INTERNAL",
            hard_dep_availabilities=[99.9],
            hard_dep_latencies=[200.0],
            hard_dep_error_rates=[0.1],
            hard_dep_names=["dep-service"],
            own_latency=100.0,
            own_error_rate=0.05,
        )

        assert result is not None
        assert "targets" in result
        assert "confidence" in result
        assert "envelope" in result
