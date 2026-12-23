"""Shared PageRank (DEV-286 AC-1, AC-2)."""

import random
import time

import pytest

from agtoosa.core.model import Edge, EdgeType, Node, NodeType
from agtoosa.core.ranking import compute_link_ranks
from agtoosa.core.topology_compiler import TopologyContextCompiler
from agtoosa.graph.metrics import MetricsEngine
from agtoosa.graph.store import GraphStore


def test_known_values_and_total():
    ranks = compute_link_ranks(["a", "b"], [("a", "b")], tolerance=1e-12)
    # b is dangling: a = 0.075 + 0.425 b, a + b = 1
    assert ranks["a"] == pytest.approx(0.5 / 1.425)
    assert sum(ranks.values()) == pytest.approx(1.0)


def test_empty_repeated_and_unknown_links():
    assert compute_link_ranks([], [("a", "b")]) == {}
    once = compute_link_ranks(["a", "b", "c"], [("a", "b"), ("a", "c")])
    noisy = compute_link_ranks(["a", "b", "c"], [("a", "b"), ("a", "b"), ("a", "c"), ("a", "zz"), ("zz", "b")])
    assert once == noisy


def test_matches_a_dense_matrix_reference():
    rng = random.Random(3)
    ids = [f"n{i}" for i in range(40)]
    links = [(rng.choice(ids), rng.choice(ids[:30])) for _ in range(90)]
    out = {i: {t for s, t in links if s == i} for i in ids}
    want = {i: 1 / 40 for i in ids}
    for _ in range(300):
        want = {t: 0.15 / 40 + 0.85 * sum(want[s] * ((t in out[s]) / len(out[s]) if out[s] else 1 / 40) for s in ids)
                for t in ids}
    got = compute_link_ranks(ids, links, max_rounds=500, tolerance=1e-13)
    assert all(got[i] == pytest.approx(want[i], abs=1e-9) for i in ids)


def test_ten_thousand_nodes_finish_within_two_seconds():
    rng = random.Random(1)
    ids = [f"n{i}" for i in range(10_000)]
    links = [(rng.choice(ids), rng.choice(ids)) for _ in range(50_000)]
    start = time.perf_counter()
    ranks = compute_link_ranks(ids, links)
    assert time.perf_counter() - start < 2.0
    assert sum(ranks.values()) == pytest.approx(1.0)


def test_metrics_and_context_compiler_agree(tmp_path):
    store = GraphStore(tmp_path / "g.db")
    store.insert_batch([Node(f"function:a.py:{c}", c, NodeType.FUNCTION, "a.py") for c in "abcd"],
                       [Edge(f"function:a.py:{s}", f"function:a.py:{t}", EdgeType.CALLS) for s, t in ("ab", "bc", "ca", "da")])
    nodes = store.get_all_nodes()
    out = {n["id"]: [] for n in nodes}
    for e in store.get_all_edges():
        out[e["source_id"]].append(e["target_id"])
    assert MetricsEngine(store)._compute_pagerank(nodes, out, {}) == pytest.approx(TopologyContextCompiler(store)._compute_pagerank())
