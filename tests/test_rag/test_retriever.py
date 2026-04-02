import pytest

from src.rag.prompt import build_prompt
from src.pipeline.stage1_rules import ConstraintEnvelope
from src.pipeline.stage2_stats import CandidateSlo


def test_build_prompt_contains_required_sections():
    envelope = ConstraintEnvelope(
        availability_min=99.5, availability_max=99.7,
        latency_min=100, latency_max=530,
        error_rate_min=0.05, error_rate_max=0.5,
    )
    candidate = CandidateSlo(
        availability=99.6, latency_p95=450, error_rate=0.15,
        confidence=0.78, confidence_band="MEDIUM",
        error_budget_consumption=58.0,
    )
    retrieved = [
        {"type": "RUNBOOK", "text": "Payment services should target <= 99.9%"},
        {"type": "INCIDENT", "text": "PROD-1234: payment outage"},
    ]
    prompt = build_prompt(
        service_name="checkout-service",
        tier="IMPORTANT",
        service_type="INTERNAL",
        hard_dep_names=["payment-service"],
        envelope=envelope,
        candidate=candidate,
        retrieved_chunks=retrieved,
    )
    assert "## Service Context" in prompt
    assert "checkout-service" in prompt
    assert "## Stage 1 Output" in prompt
    assert "## Stage 2 Output" in prompt
    assert "## Retrieved Knowledge" in prompt
    assert "## Output Schema" in prompt
    assert "RUNBOOK" in prompt
    assert "INCIDENT" in prompt


def test_build_prompt_empty_retrieval():
    envelope = ConstraintEnvelope(
        availability_min=99.0, availability_max=99.9,
        latency_min=200, latency_max=2000,
        error_rate_min=0.1, error_rate_max=1.0,
    )
    candidate = CandidateSlo(
        availability=99.5, latency_p95=800, error_rate=0.3,
        confidence=0.6, confidence_band="MEDIUM",
        error_budget_consumption=45.0,
    )
    prompt = build_prompt(
        service_name="test-service",
        tier="STANDARD",
        service_type="INTERNAL",
        hard_dep_names=[],
        envelope=envelope,
        candidate=candidate,
        retrieved_chunks=[],
    )
    assert "No relevant documents found" in prompt
