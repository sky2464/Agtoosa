"""Tests for DEV-048: First-party deterministic community modularity optimizer."""

import pytest
from agtoosa.graph.community import detect_communities_modularity, compute_modularity


def test_sparse_graph_reports_unavailable():
    """AC-25: Insufficient structure reports unavailable rather than invented groups."""
    nodes = [{"id": "n1", "name": "Node1", "node_type": "function"}]
    edges = []
    res = detect_communities_modularity(nodes, edges)
    assert res["is_available"] is False
    assert "too small or too sparse" in res["reason"]
    assert res["communities"] == []


def test_ground_truth_modularity_partitions():
    """AC-24/25: Verify ground-truth partitioning on a two-clique graph with a bridge."""
    # Clique 1: c1_a, c1_b, c1_c
    # Clique 2: c2_a, c2_b, c2_c
    # Bridge edge: c1_c -> c2_a
    nodes = [
        {"id": "c1_a", "name": "c1_a", "node_type": "function"},
        {"id": "c1_b", "name": "c1_b", "node_type": "function"},
        {"id": "c1_c", "name": "c1_c", "node_type": "function"},
        {"id": "c2_a", "name": "c2_a", "node_type": "class"},
        {"id": "c2_b", "name": "c2_b", "node_type": "class"},
        {"id": "c2_c", "name": "c2_c", "node_type": "class"},
    ]
    edges = [
        {"source_id": "c1_a", "target_id": "c1_b"},
        {"source_id": "c1_b", "target_id": "c1_c"},
        {"source_id": "c1_c", "target_id": "c1_a"},
        {"source_id": "c2_a", "target_id": "c2_b"},
        {"source_id": "c2_b", "target_id": "c2_c"},
        {"source_id": "c2_c", "target_id": "c2_a"},
        {"source_id": "c1_c", "target_id": "c2_a"},  # Bridge
    ]

    res = detect_communities_modularity(nodes, edges, prefer_networkx=False)
    assert res["is_available"] is True
    assert res["algorithm"] == "greedy_modularity_core"
    assert res["modularity"] > 0.1  # Clear positive modularity

    comms = res["communities"]
    assert len(comms) == 2
    # Verify the two cliques are separated
    memberships = [set(c["members"]) for c in comms]
    assert {"c1_a", "c1_b", "c1_c"} in memberships
    assert {"c2_a", "c2_b", "c2_c"} in memberships


def test_deterministic_partitions():
    """AC-25: Partitions are deterministic across multiple executions."""
    nodes = [
        {"id": f"n{i}", "name": f"Node{i}", "node_type": "function"}
        for i in range(10)
    ]
    edges = [
        {"source_id": f"n{i}", "target_id": f"n{(i+1)%5}"}
        for i in range(5)
    ] + [
        {"source_id": f"n{i}", "target_id": f"n{5 + (i+1)%5}"}
        for i in range(5, 10)
    ] + [
        {"source_id": "n0", "target_id": "n5"}
    ]

    res1 = detect_communities_modularity(nodes, edges, prefer_networkx=False)
    res2 = detect_communities_modularity(nodes, edges, prefer_networkx=False)

    assert res1["modularity"] == res2["modularity"]
    assert len(res1["communities"]) == len(res2["communities"])
    for c1, c2 in zip(res1["communities"], res2["communities"]):
        assert c1["members"] == c2["members"]


# --- DEV-320 AC-1 / AC-2: Leiden refinement --------------------------------

def _fixture_graphs():
    two_cliques = [("c1_a", "c1_b"), ("c1_b", "c1_c"), ("c1_c", "c1_a"),
                   ("c2_a", "c2_b"), ("c2_b", "c2_c"), ("c2_c", "c2_a"),
                   ("c1_c", "c2_a")]
    rings = [(f"n{i}", f"n{(i + 1) % 5}") for i in range(5)] + \
            [(f"n{i}", f"n{5 + (i + 1) % 5}") for i in range(5, 10)] + [("n0", "n5")]
    # Star of triangles joined through a hub: greedy merging can strand pieces.
    star = [("hub", f"t{k}_0") for k in range(4)]
    for k in range(4):
        star += [(f"t{k}_0", f"t{k}_1"), (f"t{k}_1", f"t{k}_2"), (f"t{k}_2", f"t{k}_0")]
    return [two_cliques, rings, star]


def _as_graph(pairs):
    ids = sorted({x for p in pairs for x in p})
    nodes = [{"id": i, "name": i, "node_type": "function"} for i in ids]
    edges = [{"source_id": a, "target_id": b} for a, b in pairs]
    return nodes, edges


def _adjacency(pairs):
    adj = {}
    for a, b in pairs:
        adj.setdefault(a, set()).add(b)
        adj.setdefault(b, set()).add(a)
    return adj


def _connected(members, adj):
    members = set(members)
    start = next(iter(members))
    seen, stack = {start}, [start]
    while stack:
        for nb in adj.get(stack.pop(), ()):
            if nb in members and nb not in seen:
                seen.add(nb)
                stack.append(nb)
    return seen == members


def test_leiden_refinement_connected_and_q_monotonic():
    """DEV-320 AC-1: every community is connected and Q never drops."""
    from agtoosa.graph.community import (
        _pure_python_greedy_modularity, leiden_refine)
    for pairs in _fixture_graphs():
        nodes, edges = _as_graph(pairs)
        adj = _adjacency(pairs)
        edge_set = {tuple(sorted(p)) for p in pairs}
        greedy = _pure_python_greedy_modularity(set(adj), adj, edge_set)
        q_before = compute_modularity(adj, greedy, len(edge_set))
        refined = leiden_refine(adj, greedy, len(edge_set))
        q_after = compute_modularity(adj, refined, len(edge_set))
        assert q_after >= q_before - 1e-12
        res = detect_communities_modularity(nodes, edges, prefer_networkx=False)
        assert res["refinement"] == "leiden"
        for comm in res["communities"]:
            assert _connected(comm["members"], adj)


def test_leiden_splits_disconnected_community():
    """DEV-320 AC-1: a disconnected input community is split into connected parts."""
    from agtoosa.graph.community import leiden_refine
    pairs = [("a", "b"), ("b", "c"), ("c", "a"), ("x", "y"), ("y", "z"), ("z", "x")]
    adj = _adjacency(pairs)
    refined = leiden_refine(adj, [set(adj)], len(pairs))
    assert sorted(sorted(c) for c in refined) == [["a", "b", "c"], ["x", "y", "z"]]


def test_leiden_partitions_byte_identical_across_runs():
    """DEV-320 AC-2: identical input gives byte-identical partitions over 3 runs."""
    import json
    for pairs in _fixture_graphs():
        nodes, edges = _as_graph(pairs)
        outs = {json.dumps(detect_communities_modularity(nodes, edges, prefer_networkx=False),
                           sort_keys=True) for _ in range(3)}
        assert len(outs) == 1
