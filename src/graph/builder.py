import networkx as nx
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from src.models import Edge, Service


class GraphStore:
    """Holds the in-memory dependency graph. Rebuilt from DB on startup or after dependency changes."""

    def __init__(self):
        self.graph: nx.DiGraph = nx.DiGraph()

    async def rebuild(self, session: AsyncSession) -> None:
        G = nx.DiGraph()

        # Load all services as nodes
        result = await session.execute(select(Service))
        for svc in result.scalars().all():
            G.add_node(
                svc.id,
                service_name=svc.service_name,
                tier=svc.tier.value,
                type=svc.type.value,
                owner=svc.owner,
            )

        # Load all edges (include PENDING for visualization, mark status for filtering)
        result = await session.execute(select(Edge))
        for edge in result.scalars().all():
            G.add_edge(
                edge.from_id,
                edge.to_id,
                call_type=edge.call_type.value,
                criticality=edge.criticality.value,
                status=edge.status.value,
            )

        self.graph = G
