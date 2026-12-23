"""Syncing or removing a federated repository never disturbs the workspace's own graph."""

import pytest

from agtoosa.core.model import Edge, EdgeType, Node, NodeType
from agtoosa.federation.manager import FederationManager
from agtoosa.graph.project_graph import story_chains
from agtoosa.graph.store import GraphStore
from agtoosa.parser import ParserEngine
from agtoosa.review.intelligence import ReviewIntelligenceEngine

MAIN = {"app.py": "from util import helper\n\ndef main_thing():\n    return helper()\n",
        "util.py": "def helper():\n    return 1\n"}
# Same file and symbol names as the workspace, on purpose.
OTHER = {"util.py": "def helper():\n    return 2\n", "lib.py": "def other_thing():\n    return helper()\n"}


def write(folder, files):
    folder.mkdir(parents=True, exist_ok=True)
    for name, text in files.items():
        (folder / name).write_text(text, encoding="utf-8")


@pytest.fixture()
def federated(tmp_path):
    main, other = tmp_path / "main", tmp_path / "other"
    write(main, MAIN)
    write(other, OTHER)
    store = GraphStore(main / ".agtoosa" / "graph.db")
    ParserEngine().index_workspace(main, store)
    manager = FederationManager(store, main)
    manager.add_repository("other", str(other))
    return main, other, store, manager


def local_graph(store):
    nodes = {n["id"] for n in store.get_all_nodes() if not n["id"].startswith("repo:")}
    edges = sorted((e["source_id"], e["target_id"], e["edge_type"], e["provenance"])
                   for e in store.get_all_edges() if not e["source_id"].startswith("repo:"))
    return nodes, edges


# DEV-292 AC-4: federation never disturbs the workspace graph
def test_sync_leaves_workspace_graph_untouched(federated):
    main, _, store, manager = federated
    before = local_graph(store)
    result = manager.sync_repository("other")
    assert local_graph(store) == before
    ids = {n["id"] for n in store.get_all_nodes()}
    assert {"repo:other:func:util.py:helper", "repo:other:func:lib.py:other_thing"} <= ids
    assert result["nodes_indexed"] >= 4
    assert store.get_node("repo:other:func:util.py:helper")["path"] == "repo:other/util.py"


def test_workspace_calls_do_not_resolve_into_federated_code(federated):
    main, _, store, manager = federated
    manager.sync_repository("other")
    (main / "app.py").write_text(MAIN["app.py"] + "\ndef again():\n    return helper()\n", encoding="utf-8")
    ParserEngine().index_workspace(main, store)
    targets = {e["target_id"] for e in store.get_all_edges()
               if e["source_id"] == "func:app.py:again" and e["edge_type"] == "calls"}
    assert targets == {"func:util.py:helper"}
    assert store.get_node("repo:other:func:lib.py:other_thing")


def test_resync_drops_symbols_that_no_longer_exist(federated):
    _, other, store, manager = federated
    manager.sync_repository("other")
    (other / "lib.py").unlink()
    manager.sync_repository("other")
    assert store.get_node("repo:other:func:lib.py:other_thing") is None
    assert store.get_node("repo:other:func:util.py:helper")


def test_removing_a_repository_only_removes_its_own_nodes(tmp_path):
    store = GraphStore(tmp_path / "g.db")
    names = ["my_api", "myXapi", "MY_API", "my_api2"]
    store.insert_batch([Node(f"repo:{n}:f", "f", NodeType.FUNCTION, "p", metadata={"repo": n}) for n in names], [])
    store.remove_repo_nodes("my_api")
    assert sorted(n["id"] for n in store.get_all_nodes()) == ["repo:MY_API:f", "repo:myXapi:f", "repo:my_api2:f"]


def test_removing_a_very_large_repository_works(tmp_path):
    store = GraphStore(tmp_path / "g.db")
    store.insert_batch([Node(f"repo:big:{i}", "f", NodeType.FUNCTION, "p") for i in range(260_000)], [])
    store.remove_repo_nodes("big")
    assert store.get_all_nodes() == []


def test_a_federated_repositorys_own_drift_does_not_block_the_workspace(federated):
    _, other, store, manager = federated
    write(other, {"ring.py": "def ping():\n    pong()\n\ndef pong():\n    ping()\n",
                  "core_side.py": "def go():\n    pass\n"})
    write(other / "core", {"low.py": "from cli.high import shout\n\ndef use():\n    shout()\n"})
    write(other / "cli", {"high.py": "def shout():\n    pass\n"})
    manager.sync_repository("other")
    report = ReviewIntelligenceEngine(store, manager.workspace_root).review(modified_files=[])
    assert [f.category for f in report.findings] == []


def spec_text(title):
    return (f"# DEV-1: {title}\n\n> **Status:** Planned\n\n## 2. Acceptance Criteria\n\n- **AC-1**: it works\n\n"
            "## 3. Tasks\n\n- [ ] **Task 1.1**: do it in `util.py`\n")


@pytest.fixture()
def same_story_id(federated):
    """The workspace and the federated repository both have a DEV-1."""
    main, other, store, manager = federated
    write(main / "docs" / "specs", {"spec-DEV-1-ours.md": spec_text("Ours")})
    write(other / "docs" / "specs", {"spec-DEV-1-theirs.md": spec_text("Theirs")})
    ParserEngine().index_workspace(main, store)
    manager.sync_repository("other")
    assert store.get_node("repo:other:story:DEV-1"), "the federated story must be in the graph for this test to mean anything"
    return main, store


def test_project_chain_shows_the_workspace_story_not_a_federated_one(same_story_id):
    main, store = same_story_id
    chains = story_chains(store, main)
    assert set(chains) == {"DEV-1"}
    assert "Ours" in chains["DEV-1"]["title"]


def test_spec_links_ignore_federated_specs(same_story_id):
    main, store = same_story_id
    store.insert_batch([], [Edge(source_id="repo:other:func:util.py:helper", target_id="repo:other:story:DEV-1",
                                 edge_type=EdgeType.IMPLEMENTS)])
    links = ReviewIntelligenceEngine(store, main)._spec_links()
    assert not [p for paths in links.values() for p in paths if p.startswith("repo:")]
