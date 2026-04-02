from fastapi import APIRouter, Depends, HTTPException, Query, Request
from sqlalchemy.ext.asyncio import AsyncSession

from src.api.deps import verify_api_key
from src.database import get_db
from src.graph.analyzer import GraphAnalyzer
from src.models import Service

router = APIRouter(prefix="/api/v1", tags=["graph"])


@router.get("/services/{service_id}/dependency-graph")
async def get_dependency_graph(
    service_id: int,
    depth: int = Query(2, ge=1, le=10),
    direction: str = Query("both"),
    request: Request = None,
    session: AsyncSession = Depends(get_db),
    _: str = Depends(verify_api_key),
):
    svc = await session.get(Service, service_id)
    if not svc:
        raise HTTPException(status_code=404, detail={
            "error": {"code": "NOT_FOUND", "message": f"Service {service_id} not found"}
        })

    graph = request.app.state.graph_store.graph
    analyzer = GraphAnalyzer(graph)

    visited = {service_id}
    frontier = [service_id]
    edges_out = []

    for _ in range(depth):
        next_frontier = []
        for nid in frontier:
            if direction in ("downstream", "both"):
                for succ in graph.successors(nid):
                    edge_data = graph.edges[nid, succ]
                    edges_out.append({
                        "from_id": nid, "to_id": succ,
                        "call_type": edge_data.get("call_type", "SYNC"),
                        "criticality": edge_data.get("criticality", "HARD"),
                        "status": edge_data.get("status", "CONFIRMED"),
                    })
                    if succ not in visited:
                        visited.add(succ)
                        next_frontier.append(succ)
            if direction in ("upstream", "both"):
                for pred in graph.predecessors(nid):
                    edge_data = graph.edges[pred, nid]
                    edges_out.append({
                        "from_id": pred, "to_id": nid,
                        "call_type": edge_data.get("call_type", "SYNC"),
                        "criticality": edge_data.get("criticality", "HARD"),
                        "status": edge_data.get("status", "CONFIRMED"),
                    })
                    if pred not in visited:
                        visited.add(pred)
                        next_frontier.append(pred)
        frontier = next_frontier

    nodes = []
    for nid in visited:
        node = graph.nodes.get(nid, {})
        nodes.append({
            "id": nid,
            "service_name": node.get("service_name", f"service-{nid}"),
            "tier": node.get("tier", "STANDARD"),
            "type": node.get("type"),
        })

    seen_edges = set()
    unique_edges = []
    for e in edges_out:
        key = (e["from_id"], e["to_id"])
        if key not in seen_edges:
            seen_edges.add(key)
            unique_edges.append(e)

    root_node = graph.nodes.get(service_id, {})
    cp = analyzer.critical_path(service_id)
    br = analyzer.blast_radius(service_id)
    cycles = analyzer.detect_cycles()

    return {
        "root": {
            "id": service_id,
            "service_name": root_node.get("service_name", svc.service_name),
        },
        "nodes": nodes,
        "edges": unique_edges,
        "analysis": {
            "critical_path": cp["path"],
            "critical_path_latency_ms": None,
            "blast_radius": br["count"],
            "fan_out": analyzer.fan_out(service_id),
            "fan_in": analyzer.fan_in(service_id),
            "cycles_detected": len(cycles) > 0,
        },
    }
