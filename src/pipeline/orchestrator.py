import logging
from datetime import datetime, timedelta, timezone

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from src.graph.analyzer import GraphAnalyzer
from src.graph.builder import GraphStore
from src.models import (
    Metric, MetricName, Recommendation,
)
from src.pipeline.stage1_rules import compute_envelope
from src.pipeline.stage2_stats import compute_candidate
from src.pipeline.stage3_llm import run_stage3

logger = logging.getLogger(__name__)


async def get_metrics_for_service(session: AsyncSession, service_id: int) -> dict:
    """Load 30-day metrics for a service from the metrics table."""
    cutoff = datetime.now(timezone.utc) - timedelta(days=30)

    result = await session.execute(
        select(Metric.metric_type, Metric.value, Metric.timestamp)
        .where(Metric.service_id == service_id, Metric.timestamp >= cutoff)
        .order_by(Metric.timestamp)
    )
    rows = result.all()

    daily_availability = [float(r.value) for r in rows if r.metric_type == MetricName.AVAILABILITY]
    p95_latency = [float(r.value) for r in rows if r.metric_type == MetricName.P95_LATENCY]
    error_rate = [float(r.value) for r in rows if r.metric_type == MetricName.ERROR_RATE]
    throughput = [float(r.value) for r in rows if r.metric_type == MetricName.THROUGHPUT]

    total_requests = int(sum(throughput)) if throughput else 1_000_000

    return {
        "daily_availability": daily_availability,
        "p95_latency_samples": p95_latency,
        "error_rate_samples": error_rate,
        "total_requests_30d": total_requests,
        "incident_indices": [],
    }


async def run_pipeline_for_service(
    session: AsyncSession,
    service_id: int,
    service_name: str,
    tier: str,
    service_type: str,
    hard_dep_availabilities: list[float],
    hard_dep_latencies: list[float],
    hard_dep_error_rates: list[float],
    hard_dep_names: list[str],
    own_latency: float = 0.0,
    own_error_rate: float = 0.0,
) -> dict:
    """Run the 3-stage pipeline for a single service."""

    # Stage 1: Rule-based constraints
    envelope = compute_envelope(
        tier=tier,
        hard_dep_availabilities=hard_dep_availabilities,
        hard_dep_latencies=hard_dep_latencies,
        hard_dep_error_rates=hard_dep_error_rates,
        own_latency=own_latency,
        own_error_rate=own_error_rate,
    )

    # Load metrics
    metrics = await get_metrics_for_service(session, service_id)

    # Stage 2: Statistical analysis
    candidate = compute_candidate(
        envelope=envelope,
        daily_availability=metrics["daily_availability"],
        p95_latency_samples=metrics["p95_latency_samples"],
        error_rate_samples=metrics["error_rate_samples"],
        total_requests_30d=metrics["total_requests_30d"],
        incident_indices=metrics["incident_indices"],
    )

    # Stage 3: LLM reasoning
    llm_output = await run_stage3(
        session=session,
        service_name=service_name,
        tier=tier,
        service_type=service_type,
        hard_dep_names=hard_dep_names,
        envelope=envelope,
        candidate=candidate,
    )

    return {
        "targets": llm_output["targets"],
        "confidence": llm_output["confidence"],
        "explanation": llm_output["explanation"],
        "data_sources": llm_output["data_sources"],
        "flags": llm_output["flags"],
        "envelope": {
            "availability": {"min": envelope.availability_min, "max": envelope.availability_max},
            "p95_latency": {"min": envelope.latency_min, "max": envelope.latency_max},
            "error_rate": {"min": envelope.error_rate_min, "max": envelope.error_rate_max},
        },
        "error_budget_consumption": candidate.error_budget_consumption,
    }


async def run_full_pipeline(session: AsyncSession, graph_store: GraphStore) -> int:
    """Run the full recommendation pipeline for all services.
    Returns count of services processed."""
    analyzer = GraphAnalyzer(graph_store.graph)
    order = analyzer.topological_order()

    computed: dict[int, dict] = {}
    count = 0

    for service_id in order:
        node = graph_store.graph.nodes.get(service_id)
        if not node:
            continue

        service_name = node["service_name"]
        tier = node["tier"]
        service_type = node["type"]

        hard_deps = analyzer.get_hard_dependencies(service_id)
        dep_avails, dep_lats, dep_errs, dep_names = [], [], [], []

        for dep_id in hard_deps:
            dep_node = graph_store.graph.nodes.get(dep_id)
            if not dep_node:
                continue
            dep_names.append(dep_node["service_name"])

            if dep_id in computed:
                dep_targets = computed[dep_id]["targets"]
                if "availability" in dep_targets:
                    dep_avails.append(dep_targets["availability"]["value"])
                if "latency_p95" in dep_targets:
                    dep_lats.append(dep_targets["latency_p95"]["value"])
                if "error_rate" in dep_targets:
                    dep_errs.append(dep_targets["error_rate"]["value"])

        try:
            result = await run_pipeline_for_service(
                session=session,
                service_id=service_id,
                service_name=service_name,
                tier=tier,
                service_type=service_type,
                hard_dep_availabilities=dep_avails,
                hard_dep_latencies=dep_lats,
                hard_dep_error_rates=dep_errs,
                hard_dep_names=dep_names,
            )
            computed[service_id] = result

            now = datetime.now(timezone.utc)
            rec_id = f"rec-{service_id}-{now.strftime('%Y%m%d%H%M')}"
            data_window = f"{(now - timedelta(days=30)).strftime('%Y-%m-%d')} to {now.strftime('%Y-%m-%d')}"

            existing_rec = (await session.execute(
                select(Recommendation).where(Recommendation.service_id == service_id)
            )).scalar_one_or_none()

            if existing_rec:
                existing_rec.recommendation_id = rec_id
                existing_rec.data_window = data_window
                existing_rec.confidence = result["confidence"]["band"]
                existing_rec.targets = result["targets"]
                existing_rec.constraint_envelope = result["envelope"]
                existing_rec.error_budget = {"projected_consumption_pct": result["error_budget_consumption"]}
                existing_rec.explanation = result["explanation"]
                existing_rec.data_sources = result["data_sources"]
                existing_rec.flags = result["flags"]
                existing_rec.generated_at = now
            else:
                session.add(Recommendation(
                    service_id=service_id,
                    recommendation_id=rec_id,
                    data_window=data_window,
                    confidence=result["confidence"]["band"],
                    targets=result["targets"],
                    constraint_envelope=result["envelope"],
                    error_budget={"projected_consumption_pct": result["error_budget_consumption"]},
                    explanation=result["explanation"],
                    data_sources=result["data_sources"],
                    flags=result["flags"],
                ))
            count += 1

        except Exception:
            logger.exception(f"Pipeline failed for {service_name}")
            await session.rollback()

    await session.commit()
    return count
