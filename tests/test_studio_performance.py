"""Regression tests: Studio page generation stays fast on large workspaces.

Page load took minutes because greedy modularity rescanned every community pair
on each merge, ran twice per page, and each story slice reloaded the whole graph.
"""

import random
import time

import pytest

from agtoosa.core.model import Edge, EdgeType, Node, NodeType
from agtoosa.graph import community
from agtoosa.graph.metrics import MetricsEngine
from agtoosa.graph.slice_engine import FeatureSliceExtractor
from agtoosa.graph.store import GraphStore
from agtoosa.graph.visualizer import VisualizerEngine


def _exhaustive_greedy_partition(adj, edge_set):
    """The greedy rule spelled out: best positive gain, ties to the lowest pair."""
    m = len(edge_set)
    active = [nid for nid in sorted(adj) if adj[nid]]
    members = {i: {nid} for i, nid in enumerate(active)}
    while True:
        owner = {nid: i for i, group in members.items() for nid in group}
        degree = {i: sum(len(adj[nid]) for nid in group) for i, group in members.items()}
        shared = {}
        for u, v in edge_set:
            pair = tuple(sorted((owner[u], owner[v])))
            if pair[0] != pair[1]:
                shared[pair] = shared.get(pair, 0) + 1
        gains = [
            (-((w / m) - ((degree[a] * degree[b]) / (2 * (m ** 2)))), a, b)
            for (a, b), w in shared.items()
        ]
        if not gains or min(gains)[0] >= 0:
            return {frozenset(group) for group in members.values()}
        _, keep, drop = min(gains)
        members[keep] |= members.pop(drop)


@pytest.mark.parametrize("seed", range(40))
def test_core_communities_follow_the_greedy_rule(seed):
    rng = random.Random(seed)
    node_ids = [f"n{i:02d}" for i in range(rng.randint(6, 45))]
    edge_set = set()
    for _ in range(rng.randint(3, 3 * len(node_ids))):
        u, v = rng.sample(node_ids, 2)
        # Hubs and near-regular regions produce the ties and stale gains that matter.
        if rng.random() < 0.3:
            u = node_ids[rng.randrange(3)]
        if u != v:
            edge_set.add(tuple(sorted((u, v))))
    adj = {nid: set() for nid in node_ids}
    for u, v in edge_set:
        adj[u].add(v)
        adj[v].add(u)

    partition = community._pure_python_greedy_modularity(set(node_ids), adj, edge_set)

    connected = {frozenset(group) for group in partition if adj[next(iter(group))]}
    assert connected == _exhaustive_greedy_partition(adj, edge_set)
    assert sorted(nid for group in partition for nid in group) == node_ids


def test_core_community_detection_handles_thousands_of_nodes():
    nodes, edges = [], []
    for t in range(2000):
        ids = [f"t{t:04d}_{k}" for k in range(3)]
        nodes.extend({"id": nid, "name": nid, "node_type": "function"} for nid in ids)
        edges.extend(
            {"source_id": a, "target_id": b}
            for a, b in ((ids[0], ids[1]), (ids[1], ids[2]), (ids[2], ids[0]))
        )
        if t:
            edges.append({"source_id": f"t{t - 1:04d}_0", "target_id": ids[0]})

    started = time.perf_counter()
    result = community.detect_communities_modularity(nodes, edges, prefer_networkx=False)
    elapsed = time.perf_counter() - started

    assert result["is_available"] and result["modularity"] > 0.5
    assert elapsed < 5.0, f"community detection took {elapsed:.1f}s for 6000 nodes"


def _story_workspace(tmp_path, story_count):
    """A workspace with stories, specs naming code and tests, and one call cycle."""
    store = GraphStore(tmp_path / "graph.db")
    nodes, edges = [], []
    for i in range(story_count):
        story_id = f"DEV-{i:03d}"
        spec = f"spec-{story_id}.md"
        (tmp_path / spec).write_text(f"Implemented in `mod{i}.py`.\n", encoding="utf-8")
        story = Node(f"story:{story_id}", story_id, NodeType.STORY, spec,
                     metadata={"story_id": story_id})
        unit = Node(f"func:mod{i}.py:unit{i}", f"unit{i}", NodeType.FUNCTION, f"mod{i}.py")
        kernel = Node(f"func:graph/store.py:kept{i}", f"kept{i}", NodeType.FUNCTION, "graph/store.py")
        proof = Node(f"func:tests/test_{i}.py:proof{i}", f"proof{i}", NodeType.FUNCTION,
                     f"tests/test_{i}.py", docstring=f"Covers {story_id}.")
        nodes.extend([story, unit, kernel, proof])
        edges.extend([
            Edge(unit.id, kernel.id, EdgeType.CALLS),
            Edge(kernel.id, unit.id, EdgeType.CALLS),
            Edge(proof.id, unit.id, EdgeType.CALLS),
        ])
    store.insert_batch(nodes, edges)
    return store


def _count_calls(monkeypatch, owner, name):
    calls = []
    original = getattr(owner, name)

    def counted(*args, **kwargs):
        calls.append(args)
        return original(*args, **kwargs)

    monkeypatch.setattr(owner, name, counted)
    return calls


def test_page_computes_metrics_once_without_unused_communities(tmp_path, monkeypatch):
    store = _story_workspace(tmp_path, 3)
    metric_runs = _count_calls(monkeypatch, MetricsEngine, "compute_all")
    clustering_runs = _count_calls(monkeypatch, community, "detect_communities_modularity")

    data = VisualizerEngine(store, tmp_path).extract_graph_data()

    # The page shows no communities, so it must not pay for clustering.
    assert (len(metric_runs), len(clustering_runs)) == (1, 0)
    assert data["decouplerData"]["total_cycles_detected"] == len(data["cycleData"]) > 0
    assert data["decouplerData"]["strategies"]
    assert MetricsEngine(store).compute_all()["communities"], "other callers still get them"


def test_page_graph_loads_do_not_grow_with_story_count(tmp_path, monkeypatch):
    loads = {}
    for story_count in (2, 12):
        workspace = tmp_path / str(story_count)
        workspace.mkdir()
        store = _story_workspace(workspace, story_count)
        with monkeypatch.context() as patch:
            node_loads = _count_calls(patch, store, "get_all_nodes")
            edge_loads = _count_calls(patch, store, "get_all_edges")
            data = VisualizerEngine(store, workspace).extract_graph_data()
        assert len(data["featureSlices"]) == story_count
        loads[story_count] = (len(node_loads), len(edge_loads))

    assert loads[2] == loads[12]


@pytest.mark.parametrize("filter_type", [None, "story"])
def test_page_slices_match_standalone_extraction(tmp_path, filter_type):
    store = _story_workspace(tmp_path, 3)

    data = VisualizerEngine(store, tmp_path).extract_graph_data(filter_type=filter_type)
    standalone = FeatureSliceExtractor(store, workspace_root=tmp_path).extract_slice("DEV-001")

    page_slice = data["featureSlices"]["DEV-001"]
    assert page_slice["node_ids"] == [n["id"] for n in standalone["nodes"]]
    assert page_slice["summary"] == standalone["summary"]
    assert {"func:mod1.py:unit1", "func:graph/store.py:kept1",
            "func:tests/test_1.py:proof1"} <= set(page_slice["node_ids"])
    assert page_slice["summary"]["total_edges"] == 3
