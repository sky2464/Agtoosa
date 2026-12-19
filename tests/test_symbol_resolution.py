"""Tests for DEV-041: Scoped identity and honest symbol resolution."""

import json
import tempfile
from pathlib import Path
from agtoosa.core.model import Node, Edge, NodeType, EdgeType
from agtoosa.graph.store import GraphStore
from agtoosa.parser.resolver import (
    SymbolResolver,
    resolve_node_candidates,
    ResolutionStatus
)


def test_ambiguous_symbol_resolution():
    """AC-05: Querying a duplicate symbol returns AMBIGUOUS status with candidate sets."""
    with tempfile.TemporaryDirectory() as tmpdir:
        db_path = Path(tmpdir) / "test.db"
        store = GraphStore(db_path)

        # Insert two functions with the exact same name in different files
        n1 = Node(id="func:user.py:validate", name="validate", node_type=NodeType.FUNCTION, path="user.py")
        n2 = Node(id="func:order.py:validate", name="validate", node_type=NodeType.FUNCTION, path="order.py")
        store.insert_batch([n1, n2], [])

        res = resolve_node_candidates(store, "validate")
        assert res.status == ResolutionStatus.AMBIGUOUS
        assert res.selected_id is None
        assert len(res.candidates) == 2
        candidate_ids = {c.node_id for c in res.candidates}
        assert "func:user.py:validate" in candidate_ids
        assert "func:order.py:validate" in candidate_ids


def test_unambiguous_symbol_resolution():
    """AC-04: Uniquely named symbols resolve to RESOLVED status."""
    with tempfile.TemporaryDirectory() as tmpdir:
        db_path = Path(tmpdir) / "test.db"
        store = GraphStore(db_path)

        n1 = Node(id="func:auth.py:verify_jwt", name="verify_jwt", node_type=NodeType.FUNCTION, path="auth.py")
        store.insert_batch([n1], [])

        res = resolve_node_candidates(store, "verify_jwt")
        assert res.status == ResolutionStatus.RESOLVED
        assert res.selected_id == "func:auth.py:verify_jwt"
        assert len(res.candidates) == 1


def test_cross_file_call_resolution_preserves_facts():
    """AC-06: Cross-file call resolution does not overwrite mappings and retains facts."""
    with tempfile.TemporaryDirectory() as tmpdir:
        db_path = Path(tmpdir) / "test.db"
        store = GraphStore(db_path)

        # Setup target functions
        target_fn = Node(id="func:calc.py:add", name="add", node_type=NodeType.FUNCTION, path="calc.py")
        caller_fn = Node(id="func:main.py:run", name="run", node_type=NodeType.FUNCTION, path="main.py")

        # Import node in main.py
        imp = Node(id="import:main.py:add", name="add", node_type=NodeType.IMPORT, path="main.py")

        # Call placeholder edge
        call_edge = Edge(
            source_id="func:main.py:run",
            target_id="func_call:add",
            edge_type=EdgeType.CALLS,
            provenance="syntactic_ast"
        )

        store.insert_batch([target_fn, caller_fn, imp], [call_edge])

        resolver = SymbolResolver(store)
        stats = resolver.resolve_all_symbols()

        assert stats["resolved"] >= 1

        # Check edge was updated with resolved target and original reference preserved
        neighbors = store.get_neighbors("func:main.py:run", direction="out")
        called_ids = [n["id"] for n in neighbors]
        assert "func:calc.py:add" in called_ids


def _call(src, name):
    return Edge(source_id=src, target_id=f"func_call:{name}", edge_type=EdgeType.CALLS, provenance="inferred")


def _edge_rows(store, src, edge_type):
    with store._get_connection() as conn:
        return [r[0] for r in conn.execute(
            "SELECT target_id FROM edges WHERE source_id = ? AND edge_type = ?;", (src, edge_type)).fetchall()]


def _build(tmpdir, nodes, edges):
    store = GraphStore(Path(tmpdir) / "t.db")
    store.insert_batch(nodes, edges)
    SymbolResolver(store).resolve_all_symbols()
    return store


def _cls(path, name):
    return Node(id=f"class:{path}:{name}", name=name, node_type=NodeType.CLASS, path=path)


def _meth(path, cls, name):
    return Node(id=f"func:{path}:{cls}.{name}", name=name, node_type=NodeType.FUNCTION, path=path)


def test_test_call_resolves_unique_scoped_method_with_verifies():
    with tempfile.TemporaryDirectory() as tmpdir:
        nodes = [
            _cls("pkg/a.py", "Alpha"), _meth("pkg/a.py", "Alpha", "run"),
            _cls("pkg/b.py", "Beta"), _meth("pkg/b.py", "Beta", "run"), _meth("pkg/b.py", "Beta", "stop"),
            Node(id="func:tests/test_a.py:test_it", name="test_it", node_type=NodeType.FUNCTION, path="tests/test_a.py"),
            Node(id="import:tests/test_a.py:pkg.a.Alpha", name="pkg.a.Alpha", node_type=NodeType.IMPORT, path="tests/test_a.py"),
        ]
        store = _build(tmpdir, nodes, [_call("func:tests/test_a.py:test_it", "run")])
        assert _edge_rows(store, "func:tests/test_a.py:test_it", "calls") == ["func:pkg/a.py:Alpha.run"]
        assert "func:pkg/a.py:Alpha.run" in _edge_rows(store, "func:tests/test_a.py:test_it", "verifies")


def test_test_call_with_two_imported_classes_stays_ambiguous_without_verifies():
    with tempfile.TemporaryDirectory() as tmpdir:
        nodes = [
            _cls("pkg/a.py", "Alpha"), _meth("pkg/a.py", "Alpha", "run"),
            _cls("pkg/b.py", "Beta"), _meth("pkg/b.py", "Beta", "run"),
            Node(id="func:tests/test_a.py:test_it", name="test_it", node_type=NodeType.FUNCTION, path="tests/test_a.py"),
            Node(id="import:tests/test_a.py:pkg.a.Alpha", name="pkg.a.Alpha", node_type=NodeType.IMPORT, path="tests/test_a.py"),
            Node(id="import:tests/test_a.py:pkg.b.Beta", name="pkg.b.Beta", node_type=NodeType.IMPORT, path="tests/test_a.py"),
        ]
        store = _build(tmpdir, nodes, [_call("func:tests/test_a.py:test_it", "run")])
        assert _edge_rows(store, "func:tests/test_a.py:test_it", "calls") == ["func_call:run"]
        assert _edge_rows(store, "func:tests/test_a.py:test_it", "verifies") == []
        with store._get_connection() as conn:
            prov, meta = conn.execute(
                "SELECT provenance, metadata_json FROM edges WHERE source_id = ? AND edge_type = 'calls';",
                ("func:tests/test_a.py:test_it",)).fetchone()
        assert prov == "ambiguous"
        assert len(json.loads(meta)["candidates"]) == 2


def test_test_import_resolves_by_module_scope_when_short_name_is_shared():
    with tempfile.TemporaryDirectory() as tmpdir:
        nodes = [
            _cls("pkg/a.py", "Shared"), _cls("pkg/b.py", "Shared"),
            Node(id="import:tests/test_a.py:pkg.a.Shared", name="pkg.a.Shared", node_type=NodeType.IMPORT, path="tests/test_a.py"),
        ]
        store = _build(tmpdir, nodes, [])
        assert _edge_rows(store, "import:tests/test_a.py:pkg.a.Shared", "verifies") == ["class:pkg/a.py:Shared"]


def test_bare_ambiguous_test_import_creates_no_verifies():
    with tempfile.TemporaryDirectory() as tmpdir:
        nodes = [
            _cls("pkg/a.py", "Shared"), _cls("pkg/b.py", "Shared"),
            Node(id="import:tests/test_a.py:Shared", name="Shared", node_type=NodeType.IMPORT, path="tests/test_a.py"),
        ]
        store = _build(tmpdir, nodes, [])
        assert _edge_rows(store, "import:tests/test_a.py:Shared", "verifies") == []


def test_test_call_binds_to_same_file_helper_without_verifies():
    with tempfile.TemporaryDirectory() as tmpdir:
        nodes = [
            Node(id="func:tests/test_a.py:mk", name="mk", node_type=NodeType.FUNCTION, path="tests/test_a.py"),
            Node(id="func:tests/test_b.py:mk", name="mk", node_type=NodeType.FUNCTION, path="tests/test_b.py"),
            Node(id="func:tests/test_a.py:test_it", name="test_it", node_type=NodeType.FUNCTION, path="tests/test_a.py"),
        ]
        store = _build(tmpdir, nodes, [_call("func:tests/test_a.py:test_it", "mk")])
        assert _edge_rows(store, "func:tests/test_a.py:test_it", "calls") == ["func:tests/test_a.py:mk"]
        assert _edge_rows(store, "func:tests/test_a.py:test_it", "verifies") == []


def test_test_call_resolves_function_in_imported_module():
    with tempfile.TemporaryDirectory() as tmpdir:
        nodes = [
            Node(id="func:pkg/a.py:run", name="run", node_type=NodeType.FUNCTION, path="pkg/a.py"),
            Node(id="func:pkg/b.py:run", name="run", node_type=NodeType.FUNCTION, path="pkg/b.py"),
            Node(id="func:tests/test_a.py:test_it", name="test_it", node_type=NodeType.FUNCTION, path="tests/test_a.py"),
            Node(id="import:tests/test_a.py:pkg.a", name="pkg.a", node_type=NodeType.IMPORT, path="tests/test_a.py"),
        ]
        store = _build(tmpdir, nodes, [_call("func:tests/test_a.py:test_it", "run")])
        assert _edge_rows(store, "func:tests/test_a.py:test_it", "verifies") == ["func:pkg/a.py:run"]
