"""DEV-322 Task 3.2 (AC-3): surprising cross-community links and template questions."""

import sys
from pathlib import Path

repo_root = Path(__file__).resolve().parent.parent
if str(repo_root) not in sys.path:
    sys.path.insert(0, str(repo_root))

from agtoosa.core.model import Edge, EdgeType, Node, NodeType
from agtoosa.graph.metrics import surprising_links, suggested_questions
from agtoosa.graph.store import GraphStore
from agtoosa.graph.wiki import render_bundle_report


def _fixture():
    # Two triangles A and B; hub a1 is busy (extra leaf), bridges a1-b1 (high degree) and a3-b3 (low degree).
    ids = ["a1", "a2", "a3", "b1", "b2", "b3", "leaf"]
    nodes = [{"id": i, "name": i.upper(), "node_type": "function"} for i in ids]
    pairs = [("a1", "a2"), ("a2", "a3"), ("a3", "a1"), ("b1", "b2"), ("b2", "b3"), ("b3", "b1"),
             ("a1", "leaf"), ("a1", "b1"), ("a3", "b3")]
    edges = [{"source_id": u, "target_id": v} for u, v in pairs] + [{"source_id": "a2", "target_id": "a1"}]
    comms = [{"community_id": 1, "members": ["a1", "a2", "a3", "leaf"]},
             {"community_id": 2, "members": ["b1", "b2", "b3"]}]
    return nodes, edges, comms, pairs


def test_ac3_surprise_ranking_on_fixture():
    """DEV-322 AC-3: score = 1 - k_u*k_v/2m, low-degree bridge ranks first."""
    nodes, edges, comms, pairs = _fixture()
    links = surprising_links(nodes, edges, comms)
    assert [(l["source"], l["target"]) for l in links] == [("a3", "b3"), ("a1", "b1")]
    m2 = 2 * len(pairs)
    # degrees: a3=3, b3=3, a1=4, b1=3
    assert links[0]["surprise"] == round(1 - 3 * 3 / m2, 6)
    assert links[1]["surprise"] == round(1 - 4 * 3 / m2, 6)
    assert all(l["source_community"] != l["target_community"] for l in links)


def test_ac3_top_ten_cap_and_no_links():
    """DEV-322 AC-3"""
    nodes = [{"id": f"n{i}", "name": f"n{i}"} for i in range(30)]
    edges = [{"source_id": f"n{i}", "target_id": f"n{i + 1}"} for i in range(29)]
    comms = [{"community_id": i, "members": [f"n{i}"]} for i in range(30)]
    assert len(surprising_links(nodes, edges, comms)) == 10
    assert surprising_links(nodes, [], comms) == []
    assert suggested_questions([]) == []


def test_ac3_five_template_questions_without_llm():
    """DEV-322 AC-3"""
    nodes, edges, comms, _ = _fixture()
    qs = suggested_questions(surprising_links(nodes, edges, comms))
    assert len(qs) == 5 and len(set(qs)) == 5
    assert qs[0] == "Why does A3 (community 1) depend on B3 (community 2)?"


def test_ac3_report_has_all_sections(tmp_path):
    """DEV-322 AC-3"""
    store = GraphStore(tmp_path / "g.db")
    nodes, _, _, pairs = _fixture()
    store.insert_batch([Node(id=n["id"], name=n["name"], node_type=NodeType.FUNCTION, path="m.py") for n in nodes],
                       [Edge(source_id=u, target_id=v, edge_type=EdgeType.CALLS) for u, v in pairs])
    report = render_bundle_report(store)
    for heading in ("## God nodes", "## Communities", "## Surprising links", "## Suggested questions"):
        assert heading in report
    assert report == render_bundle_report(store)
