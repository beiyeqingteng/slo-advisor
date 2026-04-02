import networkx as nx
import pytest

from src.graph.analyzer import GraphAnalyzer


def _build_chain_graph():
    """api-gw -> checkout -> payment -> external-api"""
    G = nx.DiGraph()
    G.add_node(1, service_name="api-gateway", tier="CRITICAL", type="INTERNAL")
    G.add_node(2, service_name="checkout-service", tier="IMPORTANT", type="INTERNAL")
    G.add_node(3, service_name="payment-service", tier="CRITICAL", type="INTERNAL")
    G.add_node(4, service_name="external-payment-api", tier="CRITICAL", type="EXTERNAL")
    G.add_edge(1, 2, call_type="SYNC", criticality="HARD", status="CONFIRMED")
    G.add_edge(2, 3, call_type="SYNC", criticality="HARD", status="CONFIRMED")
    G.add_edge(3, 4, call_type="SYNC", criticality="HARD", status="CONFIRMED")
    # soft dep -- should be excluded from propagation
    G.add_node(5, service_name="notification-service", tier="STANDARD", type="INTERNAL")
    G.add_edge(2, 5, call_type="ASYNC", criticality="SOFT", status="CONFIRMED")
    return G


def test_hard_dependencies():
    G = _build_chain_graph()
    analyzer = GraphAnalyzer(G)
    hard = analyzer.get_hard_dependencies(2)
    assert set(hard) == {3}


def test_blast_radius():
    G = _build_chain_graph()
    analyzer = GraphAnalyzer(G)
    radius = analyzer.blast_radius(3)
    assert radius["count"] >= 2


def test_fan_in_fan_out():
    G = _build_chain_graph()
    analyzer = GraphAnalyzer(G)
    assert analyzer.fan_out(2) == 2  # payment + notification
    assert analyzer.fan_in(3) == 1  # checkout


def test_critical_path():
    G = _build_chain_graph()
    analyzer = GraphAnalyzer(G)
    path = analyzer.critical_path(1)
    assert path["path"] == [1, 2, 3, 4]


def test_cycle_detection():
    G = nx.DiGraph()
    G.add_node(1, service_name="a", tier="STANDARD", type="INTERNAL")
    G.add_node(2, service_name="b", tier="STANDARD", type="INTERNAL")
    G.add_node(3, service_name="c", tier="STANDARD", type="INTERNAL")
    G.add_edge(1, 2, call_type="SYNC", criticality="HARD", status="CONFIRMED")
    G.add_edge(2, 3, call_type="SYNC", criticality="HARD", status="CONFIRMED")
    G.add_edge(3, 1, call_type="SYNC", criticality="HARD", status="CONFIRMED")
    analyzer = GraphAnalyzer(G)
    cycles = analyzer.detect_cycles()
    assert len(cycles) == 1
    assert set(cycles[0]) == {1, 2, 3}


def test_topological_order_no_cycles():
    G = _build_chain_graph()
    analyzer = GraphAnalyzer(G)
    order = analyzer.topological_order()
    assert order.index(4) < order.index(3)
    assert order.index(3) < order.index(2)
    assert order.index(2) < order.index(1)


def test_pending_edge_excluded():
    """PENDING edges should not be included in hard dependencies."""
    G = nx.DiGraph()
    G.add_node(1, service_name="a", tier="CRITICAL", type="INTERNAL")
    G.add_node(2, service_name="b", tier="CRITICAL", type="INTERNAL")
    G.add_edge(1, 2, call_type="SYNC", criticality="HARD", status="PENDING")
    analyzer = GraphAnalyzer(G)
    assert analyzer.get_hard_dependencies(1) == []
