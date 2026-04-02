from dataclasses import dataclass, field
from functools import reduce
from operator import mul

from src.config import settings


@dataclass
class ConstraintEnvelope:
    availability_min: float
    availability_max: float
    latency_min: float
    latency_max: float
    error_rate_min: float
    error_rate_max: float
    infeasible: bool = False
    flags: list[str] = field(default_factory=list)


def compute_envelope(
    tier: str,
    hard_dep_availabilities: list[float],
    hard_dep_latencies: list[float],
    hard_dep_error_rates: list[float],
    own_latency: float = 0.0,
    own_error_rate: float = 0.0,
) -> ConstraintEnvelope:
    bounds = settings.tier_bounds[tier]

    # Tier floor/ceiling
    avail_floor = bounds["availability"]["min"]
    avail_ceiling = bounds["availability"]["max"]
    lat_floor = bounds["p95_latency"]["min"]
    lat_ceiling = bounds["p95_latency"]["max"]
    err_floor = bounds["error_rate"]["min"]
    err_ceiling = bounds["error_rate"]["max"]

    flags: list[str] = []
    infeasible = False

    # Dependency ceilings
    if hard_dep_availabilities:
        dep_avail_ceiling = reduce(mul, (a / 100.0 for a in hard_dep_availabilities)) * 100.0
        avail_max = min(avail_ceiling, dep_avail_ceiling)
    else:
        avail_max = avail_ceiling

    if hard_dep_latencies:
        dep_lat_ceiling = own_latency + sum(hard_dep_latencies)
        lat_max = min(lat_ceiling, dep_lat_ceiling)
    else:
        lat_max = lat_ceiling

    if hard_dep_error_rates:
        # Probabilistic union: 1 - (1 - own) * product(1 - dep_i)
        product = (1 - own_error_rate / 100.0)
        for dep_err in hard_dep_error_rates:
            product *= (1 - dep_err / 100.0)
        dep_err_ceiling = (1 - product) * 100.0
        err_max = min(err_ceiling, dep_err_ceiling)
    else:
        err_max = err_ceiling

    # Infeasible detection: dependency ceiling < tier floor
    if avail_max < avail_floor:
        infeasible = True
        flags.append("INFEASIBLE_TIER")
        # Use dep ceiling as both min and max for availability
        avail_floor = avail_max

    if lat_max < lat_floor:
        pass

    if err_max < err_floor:
        err_floor = err_max

    return ConstraintEnvelope(
        availability_min=avail_floor,
        availability_max=avail_max,
        latency_min=lat_floor,
        latency_max=lat_max,
        error_rate_min=err_floor,
        error_rate_max=err_max,
        infeasible=infeasible,
        flags=flags,
    )
