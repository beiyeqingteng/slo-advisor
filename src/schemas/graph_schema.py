from pydantic import BaseModel


class GraphNode(BaseModel):
    id: int
    service_name: str
    tier: str
    type: str | None = None


class GraphEdge(BaseModel):
    from_id: int
    to_id: int
    call_type: str
    criticality: str


class GraphAnalysis(BaseModel):
    critical_path: list[int]
    critical_path_latency_ms: float | None = None
    blast_radius: int
    fan_out: int
    fan_in: int
    cycles_detected: bool


class GraphResponse(BaseModel):
    root: GraphNode
    nodes: list[GraphNode]
    edges: list[GraphEdge]
    analysis: GraphAnalysis
