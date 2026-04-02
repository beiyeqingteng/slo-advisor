import networkx as nx

TIER_WEIGHT = {"CRITICAL": 3, "IMPORTANT": 2, "STANDARD": 1}


class GraphAnalyzer:
    def __init__(self, graph: nx.DiGraph):
        self.G = graph

    def get_hard_dependencies(self, node_id: int) -> list[int]:
        """Return direct HARD + CONFIRMED successors (downstream services).
        PENDING edges are excluded from SLO propagation."""
        return [
            succ
            for succ in self.G.successors(node_id)
            if self.G.edges[node_id, succ].get("criticality") == "HARD"
            and self.G.edges[node_id, succ].get("status") == "CONFIRMED"
        ]

    def get_all_hard_dependencies(self, node_id: int) -> list[int]:
        """Return all transitive HARD dependencies (depth-first)."""
        visited = []
        stack = self.get_hard_dependencies(node_id)
        seen = set()
        while stack:
            dep = stack.pop()
            if dep in seen:
                continue
            seen.add(dep)
            visited.append(dep)
            stack.extend(self.get_hard_dependencies(dep))
        return visited

    def blast_radius(self, node_id: int) -> dict:
        """How many services are transitively affected if node_id fails.
        Only traverses HARD reverse-edges (predecessors that HARD-depend on this)."""
        affected = set()
        stack = [node_id]
        while stack:
            current = stack.pop()
            for pred in self.G.predecessors(current):
                if self.G.edges[pred, current].get("criticality") == "HARD" and pred not in affected:
                    affected.add(pred)
                    stack.append(pred)

        weighted = sum(
            TIER_WEIGHT.get(self.G.nodes[n].get("tier", "STANDARD"), 1) for n in affected
        )
        return {"count": len(affected), "weighted": weighted, "affected_ids": list(affected)}

    def fan_out(self, node_id: int) -> int:
        return self.G.out_degree(node_id)

    def fan_in(self, node_id: int) -> int:
        return self.G.in_degree(node_id)

    def critical_path(self, node_id: int) -> dict:
        """Longest HARD-dependency chain from node_id (depth-first, by count of edges)."""
        def _dfs(nid: int, visited: set) -> list[int]:
            hard_deps = self.get_hard_dependencies(nid)
            best = [nid]
            for dep in hard_deps:
                if dep in visited:
                    continue
                visited.add(dep)
                candidate = [nid] + _dfs(dep, visited)
                if len(candidate) > len(best):
                    best = candidate
            return best

        path = _dfs(node_id, {node_id})
        return {"path": path, "depth": len(path)}

    def detect_cycles(self) -> list[list[int]]:
        """Find strongly connected components with > 1 node (Tarjan's via networkx)."""
        sccs = list(nx.strongly_connected_components(self.G))
        return [sorted(scc) for scc in sccs if len(scc) > 1]

    def topological_order(self) -> list[int]:
        """Return nodes in topological order (leaves first).
        If cycles exist, condense them first."""
        cycles = self.detect_cycles()
        if not cycles:
            return list(reversed(list(nx.topological_sort(self.G))))

        # Condense SCCs into single nodes, then sort
        condensed = nx.condensation(self.G)
        topo = list(reversed(list(nx.topological_sort(condensed))))
        result = []
        for scc_id in topo:
            members = condensed.nodes[scc_id]["members"]
            result.extend(sorted(members))
        return result

    def analyze_all(self) -> dict[int, dict]:
        """Run all analyses for every node. Returns {node_id: analysis_dict}."""
        results = {}
        for node_id in self.G.nodes:
            results[node_id] = {
                "critical_path": self.critical_path(node_id),
                "blast_radius": self.blast_radius(node_id),
                "fan_in": self.fan_in(node_id),
                "fan_out": self.fan_out(node_id),
                "hard_dependencies": self.get_hard_dependencies(node_id),
            }
        cycles = self.detect_cycles()
        return {"per_service": results, "cycles": cycles}
