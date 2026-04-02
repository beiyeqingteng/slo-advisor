from dataclasses import dataclass, field

import numpy as np

from src.config import settings
from src.pipeline.stage1_rules import ConstraintEnvelope


@dataclass
class CandidateSlo:
    availability: float
    latency_p95: float
    error_rate: float
    confidence: float
    confidence_band: str  # HIGH, MEDIUM, LOW
    error_budget_consumption: float
    status: str = "READY"  # READY or REQUIRES_ARCHITECTURAL_REVIEW
    flags: list[str] = field(default_factory=list)


def _clamp(value: float, lo: float, hi: float) -> float:
    return max(lo, min(hi, value))


def _confidence_band(score: float) -> str:
    if score >= 0.8:
        return "HIGH"
    if score >= 0.5:
        return "MEDIUM"
    return "LOW"


def _filter_anomalies(values: list[float], incident_indices: list[int]) -> list[float]:
    """Remove incident windows and z-score > 3 outliers."""
    arr = np.array(values)
    # Remove incident indices
    mask = np.ones(len(arr), dtype=bool)
    for idx in incident_indices:
        if 0 <= idx < len(arr):
            mask[idx] = False
    filtered = arr[mask]

    if len(filtered) < 3:
        return filtered.tolist()

    # Remove z-score > 3
    mean, std = np.mean(filtered), np.std(filtered)
    if std > 0:
        z = np.abs((filtered - mean) / std)
        filtered = filtered[z <= 3]

    return filtered.tolist()


def compute_candidate(
    envelope: ConstraintEnvelope,
    daily_availability: list[float],
    p95_latency_samples: list[float],
    error_rate_samples: list[float],
    total_requests_30d: int,
    incident_indices: list[int],
) -> CandidateSlo:
    flags = list(envelope.flags)

    # Infeasible -> skip optimization, advisory target at dep ceiling
    if envelope.infeasible:
        return CandidateSlo(
            availability=envelope.availability_max,
            latency_p95=envelope.latency_max,
            error_rate=envelope.error_rate_max,
            confidence=0.0,
            confidence_band="LOW",
            error_budget_consumption=0.0,
            status="REQUIRES_ARCHITECTURAL_REVIEW",
            flags=flags + ["INFEASIBLE_TIER"],
        )

    # Filter anomalies
    clean_avail = _filter_anomalies(daily_availability, incident_indices)
    clean_latency = _filter_anomalies(p95_latency_samples, incident_indices)
    clean_error = _filter_anomalies(error_rate_samples, incident_indices)

    if not clean_avail or not clean_latency or not clean_error:
        return CandidateSlo(
            availability=envelope.availability_min,
            latency_p95=envelope.latency_max,
            error_rate=envelope.error_rate_max,
            confidence=0.2,
            confidence_band="LOW",
            error_budget_consumption=0.0,
            flags=flags + ["INSUFFICIENT_DATA"],
        )

    # Availability: 5th percentile minus headroom
    avail_target = float(np.percentile(clean_avail, 5)) - settings.headroom_buffer_availability
    avail_target = _clamp(avail_target, envelope.availability_min, envelope.availability_max)

    # Latency: 95th percentile * headroom factor
    lat_target = float(np.percentile(clean_latency, 95)) * settings.headroom_factor_latency
    lat_target = _clamp(lat_target, envelope.latency_min, envelope.latency_max)

    # Error rate: 95th percentile * headroom factor
    err_target = float(np.percentile(clean_error, 95)) * settings.headroom_factor_latency
    err_target = _clamp(err_target, envelope.error_rate_min, envelope.error_rate_max)

    # Error budget consumption
    if total_requests_30d > 0 and avail_target < 100:
        budget = (1 - avail_target / 100.0) * total_requests_30d
        actual_failures = (1 - np.mean(clean_avail) / 100.0) * total_requests_30d
        consumption = (actual_failures / budget * 100.0) if budget > 0 else 0.0
    else:
        consumption = 0.0

    # Confidence: based on data quantity and stability
    data_confidence = min(len(clean_avail) / 30.0, 1.0)
    stability = 1.0 - (float(np.std(clean_avail)) / max(float(np.mean(clean_avail)), 0.01))
    stability = max(0.0, min(1.0, stability))
    confidence = (data_confidence * 0.6 + stability * 0.4)
    confidence = max(0.0, min(1.0, confidence))

    # Budget consumption flag
    if consumption > 90:
        flags.append("HIGH_BUDGET_CONSUMPTION")
    elif consumption < 50:
        flags.append("LOOSE_SLO")

    return CandidateSlo(
        availability=round(avail_target, 4),
        latency_p95=round(lat_target, 1),
        error_rate=round(err_target, 4),
        confidence=round(confidence, 2),
        confidence_band=_confidence_band(confidence),
        error_budget_consumption=round(consumption, 1),
        flags=flags,
    )
