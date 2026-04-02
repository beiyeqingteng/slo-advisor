import numpy as np
import pytest

from src.pipeline.stage1_rules import ConstraintEnvelope
from src.pipeline.stage2_stats import CandidateSlo, compute_candidate


def _make_envelope(**kwargs) -> ConstraintEnvelope:
    defaults = {
        "availability_min": 99.5, "availability_max": 99.7,
        "latency_min": 100, "latency_max": 530,
        "error_rate_min": 0.05, "error_rate_max": 0.5,
        "infeasible": False, "flags": [],
    }
    defaults.update(kwargs)
    return ConstraintEnvelope(**defaults)


def test_candidate_within_envelope():
    np.random.seed(42)
    daily_availability = np.random.normal(99.6, 0.03, 30)
    p95_samples = np.random.normal(400, 30, 30)
    error_rate_samples = np.random.normal(0.15, 0.02, 30)
    total_requests_30d = 1_000_000

    candidate = compute_candidate(
        envelope=_make_envelope(),
        daily_availability=daily_availability.tolist(),
        p95_latency_samples=p95_samples.tolist(),
        error_rate_samples=error_rate_samples.tolist(),
        total_requests_30d=total_requests_30d,
        incident_indices=[],
    )

    assert 99.5 <= candidate.availability <= 99.7
    assert 100 <= candidate.latency_p95 <= 530
    assert candidate.confidence >= 0.0


def test_candidate_infeasible_uses_ceiling():
    envelope = _make_envelope(infeasible=True, flags=["INFEASIBLE_TIER"])
    candidate = compute_candidate(
        envelope=envelope,
        daily_availability=[99.0] * 30,
        p95_latency_samples=[600.0] * 30,
        error_rate_samples=[0.8] * 30,
        total_requests_30d=1_000_000,
        incident_indices=[],
    )
    assert candidate.availability == envelope.availability_max
    assert candidate.confidence_band == "LOW"
    assert candidate.status == "REQUIRES_ARCHITECTURAL_REVIEW"


def test_error_budget_consumption():
    candidate = compute_candidate(
        envelope=_make_envelope(),
        daily_availability=[99.6] * 30,
        p95_latency_samples=[400.0] * 30,
        error_rate_samples=[0.15] * 30,
        total_requests_30d=1_000_000,
        incident_indices=[],
    )
    assert 0 <= candidate.error_budget_consumption <= 100
