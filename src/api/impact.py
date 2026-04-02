from fastapi import APIRouter, Depends, HTTPException, Request
from sqlalchemy.ext.asyncio import AsyncSession

from src.api.deps import verify_api_key
from src.database import get_db
from src.graph.analyzer import GraphAnalyzer
from src.models import Service
from src.pipeline.stage1_rules import compute_envelope

router = APIRouter(prefix="/api/v1", tags=["impact"])


@router.post("/slos/impact-analysis")
async def impact_analysis(
    body: dict,
    request: Request,
    session: AsyncSession = Depends(get_db),
    _: str = Depends(verify_api_key),
):
    service_id = body.get("service_id")
    proposed = body.get("proposed_targets", [])

    svc = await session.get(Service, service_id)
    if not svc:
        raise HTTPException(status_code=404, detail={
            "error": {"code": "NOT_FOUND", "message": f"Service {service_id} not found"}
        })

    graph = request.app.state.graph_store.graph
    analyzer = GraphAnalyzer(graph)

    hard_deps = analyzer.get_hard_dependencies(service_id)
    dep_avails = []
    for dep_id in hard_deps:
        dep_node = graph.nodes.get(dep_id)
        if dep_node:
            tier_defaults = {"CRITICAL": 99.95, "IMPORTANT": 99.9, "STANDARD": 99.5}
            dep_avails.append(tier_defaults.get(dep_node["tier"], 99.5))

    envelope = compute_envelope(
        tier=svc.tier.value,
        hard_dep_availabilities=dep_avails,
        hard_dep_latencies=[],
        hard_dep_error_rates=[],
    )

    feasibility = "FEASIBLE"
    reason = ""
    for t in proposed:
        if t["metric_type"] == "AVAILABILITY":
            if t["target"] > envelope.availability_max:
                feasibility = "INFEASIBLE"
                reason = f"Proposed {t['target']}% availability exceeds dependency ceiling of {envelope.availability_max}%"

    affected = []
    blast = analyzer.blast_radius(service_id)
    for affected_id in blast["affected_ids"]:
        node = graph.nodes.get(affected_id)
        if node:
            affected.append({
                "service_id": affected_id,
                "service_name": node["service_name"],
                "impact": "May need SLO adjustment if this service changes",
            })

    bottlenecks = []
    for dep_id in hard_deps:
        dep_node = graph.nodes.get(dep_id)
        if dep_node and dep_node.get("type") == "EXTERNAL":
            bottlenecks.append({
                "service_id": dep_id,
                "service_name": dep_node["service_name"],
                "constraint": "External SLA limits this service",
                "suggestion": "Add retry/fallback to reduce effective dependency",
            })

    return {
        "feasibility": feasibility,
        "reason": reason or "Proposed targets are within constraint envelope",
        "affected_services": affected,
        "dependency_bottlenecks": bottlenecks,
        "what_if_scenarios": [],
    }
