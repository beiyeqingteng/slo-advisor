import pytest

from src.pipeline.stage1_rules import compute_envelope, ConstraintEnvelope


def test_envelope_basic_critical():
    """CRITICAL service with no dependencies -> envelope is tier bounds."""
    envelope = compute_envelope(
        tier="CRITICAL",
        hard_dep_availabilities=[],
        hard_dep_latencies=[],
        hard_dep_error_rates=[],
        own_latency=50.0,
    )
    assert envelope.availability_min == 99.9
    assert envelope.availability_max == 99.99
    assert not envelope.infeasible


def test_envelope_dependency_ceiling():
    """Dependency ceiling tightens the max."""
    envelope = compute_envelope(
        tier="IMPORTANT",
        hard_dep_availabilities=[99.9, 99.8],  # product = 99.7%
        hard_dep_latencies=[200.0, 150.0],
        hard_dep_error_rates=[0.1, 0.05],
        own_latency=100.0,
    )
    # availability max = min(tier_ceiling=99.95, dep_ceiling=99.7) = 99.7
    assert envelope.availability_max == pytest.approx(99.7, abs=0.01)
    # latency max = own + sum(dep) = 100 + 200 + 150 = 450
    assert envelope.latency_max == pytest.approx(450.0)
    assert envelope.availability_min == 99.5  # tier floor


def test_envelope_infeasible():
    """Dependency ceiling < tier floor -> infeasible."""
    envelope = compute_envelope(
        tier="CRITICAL",  # floor = 99.9%
        hard_dep_availabilities=[99.5, 99.5],  # product = 99.0%
        hard_dep_latencies=[300.0, 400.0],
        hard_dep_error_rates=[0.5, 0.3],
        own_latency=100.0,
    )
    assert envelope.infeasible
    assert envelope.availability_max == pytest.approx(99.0, abs=0.05)
    assert "INFEASIBLE_TIER" in envelope.flags


def test_envelope_probabilistic_error_rate():
    """Error rate uses probabilistic union, not additive."""
    envelope = compute_envelope(
        tier="IMPORTANT",
        hard_dep_availabilities=[],
        hard_dep_latencies=[],
        hard_dep_error_rates=[0.1, 0.2],
        own_error_rate=0.05,
    )
    # Probabilistic: 1 - (1-0.0005)*(1-0.001)*(1-0.002) = ~0.3493%
    # (values are percentages, so 0.1 means 0.1%)
    expected = (1 - (1 - 0.05/100) * (1 - 0.1/100) * (1 - 0.2/100)) * 100
    assert envelope.error_rate_max == pytest.approx(min(0.5, expected), abs=0.01)
