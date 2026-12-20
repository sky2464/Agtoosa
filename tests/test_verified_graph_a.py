"""Direct proofs for graph storage, analysis engines and exporters (DEV-272)."""

import json
import struct
from pathlib import Path

import pytest

from agtoosa.core.model import Edge, EdgeType, Node, NodeType
from agtoosa.graph import community, spectral
from agtoosa.graph.curvature import CurvatureEngine
from agtoosa.graph.embeddings import HashedFeatureEmbeddingEngine
from agtoosa.graph.export import MultiFormatExporter
from agtoosa.graph.metrics import MetricsEngine
from agtoosa.graph.slice_engine import FeatureSliceExtractor
from agtoosa.graph.spectral import SpectralEngine
from agtoosa.graph.store import GraphStore
from agtoosa.graph.visual_drift import VisualDriftDetector
from agtoosa.graph import visual_drift
from agtoosa.graph.visualizer import VisualizerEngine
from agtoosa.graph.wiki import CommunitySummary, LivingWikiGenerator, MartinMetrics


def _nodes():
    return [
        Node("file:a.py", "a.py", NodeType.FILE, "a.py"),
        Node("func:a.py:alpha", "alpha", NodeType.FUNCTION, "a.py", 1, 2, "secret AKIAABCDEFGHIJKLMNOP"),
        Node("func:b.py:beta", "beta", NodeType.FUNCTION, "b.py", 1, 2),
        Node("file:b.py", "b.py", NodeType.FILE, "b.py"),
    ]


def _edges():
    return [
        Edge("file:a.py", "func:a.py:alpha", EdgeType.CONTAINS),
        Edge("file:b.py", "func:b.py:beta", EdgeType.CONTAINS),
        Edge("func:a.py:alpha", "func:b.py:beta", EdgeType.CALLS),
    ]


@pytest.fixture()
def store(tmp_path):
    s = GraphStore(tmp_path / "g.db")
    s.insert_batch(_nodes(), _edges())
    return s


def test_store_queries_and_removal(store, tmp_path):
    again = GraphStore(tmp_path / "g.db")
    again._init_db()
    assert store.get_nodes_by_type("function") and {n["name"] for n in store.get_nodes_by_type("function")} == {"alpha", "beta"}
    assert [n["name"] for n in store.find_nodes_by_name("ALPHA")] == ["alpha"]
    assert store.get_dependent_files("b.py") == ["a.py"]
    exported = store.export_json()
    assert len(exported["nodes"]) == 4 and len(exported["edges"]) == 3
    alpha = store.get_node("func:a.py:alpha")
    assert "AKIA" not in (alpha["docstring"] or "")

    store.save_embeddings({"func:a.py:alpha": struct.pack("2f", 1.0, 2.0)}, 2)
    assert store.get_embedding_count() == 1
    store.remove_file("a.py")
    assert store.get_node("func:a.py:alpha") is None and store.get_embedding_count() == 0
    assert store.get_dependent_files("b.py") == []

    assert store.clear_telemetry() == 0


def test_store_repo_removal_and_publication(store):
    store.insert_batch([Node("repo:r:func:x", "x", NodeType.FUNCTION, "x.py")], [Edge("repo:r:func:x", "func:b.py:beta", EdgeType.CALLS)])
    store.remove_repo_nodes("r")
    assert store.get_node("repo:r:func:x") is None
    store.set_fingerprint("b.py", "h1", 1.0)
    new_nodes = [Node("func:c.py:gamma", "gamma", NodeType.FUNCTION, "c.py")]
    store.publish_index_run(["b.py"], ["gone.py"], new_nodes, [], {"c.py": ("h2", 2.0)}, {"k": "v"})
    assert store.get_node("func:b.py:beta") is None and store.get_node("func:c.py:gamma") is not None
    assert store.get_fingerprints()["c.py"] == "h2" and store.get_metadata("k") == "v"
    with store._get_connection() as conn:
        GraphStore._insert_rows(conn, [Node("func:d.py:delta", "delta", NodeType.FUNCTION, "d.py")], [])
        assert conn.execute("SELECT COUNT(*) FROM nodes WHERE path = 'd.py'").fetchone()[0] == 1
        GraphStore._delete_file_rows(conn, "d.py")
        assert conn.execute("SELECT COUNT(*) FROM nodes WHERE path = 'd.py'").fetchone()[0] == 0


def test_community_helpers():
    adj = {"a": {"b"}, "b": {"a", "c"}, "c": {"b"}, "d": {"e"}, "e": {"d"}}
    edges = {("a", "b"), ("b", "c"), ("d", "e")}
    parts = community._pure_python_greedy_modularity(set(adj), adj, edges)
    assert {frozenset(p) for p in parts} == {frozenset({"a", "b", "c"}), frozenset({"d", "e"})}
    node_map = {n: {"name": n, "node_type": "function"} for n in adj}
    result = community._format_result(parts, 0.5, "greedy", node_map)
    assert result["algorithm"] == "greedy" and result["communities"][0]["size"] == 3


def test_curvature_spectral_and_vector_math():
    nodes = [{"id": i, "name": i} for i in "abcd"]
    edges = [{"source_id": "a", "target_id": "b"}, {"source_id": "b", "target_id": "c"}, {"source_id": "a", "target_id": "c"}, {"source_id": "c", "target_id": "d"}]
    engine = CurvatureEngine(nodes, edges)
    assert engine.n == 4 and engine.adj["a"] == {"b", "c"}
    spec = SpectralEngine(nodes, edges)
    assert spec.n == 4 and spec.node_ids == ["a", "b", "c", "d"]
    assert spectral._dot([1, 2], [3, 4]) == 11
    assert spectral._norm([3, 4]) == 5
    assert spectral._normalize([3, 4]) == pytest.approx([0.6, 0.8])
    assert spectral._normalize([0, 0]) == [0.0, 0.0]


def test_embedding_engine(store):
    engine = HashedFeatureEmbeddingEngine(dimension=32)
    assert engine.dimension == 32
    assert engine.tokenize("") == {}
    tokens = engine.tokenize("getUserName in user_service")
    assert "user" in tokens
    vec = engine.embed_node({"name": "alphaFunction", "node_type": "function", "path": "a.py", "docstring": "does alpha"})
    assert len(vec) == 32
    hits = engine.search(store, "alpha", top_k=3, min_score=0.0)
    assert hits


def test_exporter_metrics_and_visualizer(store, tmp_path):
    exporter = MultiFormatExporter(store)
    assert exporter.store is store
    metrics = MetricsEngine(store)
    nodes, edges = store.get_all_nodes(), store.get_all_edges()
    adj_out = {n["id"]: [] for n in nodes}
    adj_in = {n["id"]: [] for n in nodes}
    for e in edges:
        adj_out[e["source_id"]].append(e["target_id"])
        adj_in[e["target_id"]].append(e["source_id"])
    ranks = metrics._compute_pagerank(nodes, adj_out, adj_in)
    assert abs(sum(ranks.values()) - 1.0) < 0.05
    assert metrics._compute_pagerank([], {}, {}) == {}
    node_map = {n["id"]: n for n in nodes}
    assert metrics._detect_cycles(nodes, adj_out, node_map) == []
    cyc_out = dict(adj_out, **{"func:b.py:beta": ["func:a.py:alpha"]})
    assert metrics._detect_cycles(nodes, cyc_out, node_map)
    assert isinstance(metrics._detect_communities(nodes, edges, node_map), list)
    card = metrics._compute_health_scorecard(nodes, edges, adj_in, adj_out, [])
    assert card["grade"] in ("A+", "A", "B", "C", "D", "F") and card["score"] <= 100
    assert metrics._compute_health_scorecard([], [], {}, {}, []) == {"score": 100, "grade": "A+", "warnings": []}

    viz = VisualizerEngine(store, tmp_path)
    assert viz._assign_domain({"path": "tests/test_a.py", "node_type": "function"}) == "Verification & Quality"
    assert viz._assign_domain({"path": "agtoosa/cli/x.py", "node_type": "function"}) == "CLI Layer"
    html = viz.generate_html()
    assert "<" in html and "</script" not in html.split("<body")[0]


def test_slice_wiki_and_drift(store, tmp_path):
    extractor = FeatureSliceExtractor(store, tmp_path)
    assert extractor.workspace_root == tmp_path
    wiki = LivingWikiGenerator(store, tmp_path)
    result = wiki.build_wiki(tmp_path / "wiki")
    assert isinstance(result, dict) and (tmp_path / "wiki").is_dir()
    metrics = MartinMetrics(afferent_coupling=1, efferent_coupling=2)
    assert metrics.to_dict()["efferent_coupling"] == 2
    summary = CommunitySummary("c1", "Core", [{"id": "a"}], [], [], metrics)
    assert summary.to_dict()["node_count"] == 1 and summary.to_dict()["metrics"]["afferent_coupling"] == 1
    drift = VisualDriftDetector(store)
    assert drift.store is store
    assert visual_drift._normalize_name("Auth-Service") == "auth"
