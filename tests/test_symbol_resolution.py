"""Tests for DEV-041: Scoped identity and honest symbol resolution."""

import json
import tempfile
from pathlib import Path

import pytest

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


def _add_class_method(store, path, class_name, method_name):
    class_id = f"class:{path}:{class_name}"
    method_id = f"func:{path}:{class_name}.{method_name}"
    store.insert_batch(
        [
            Node(id=class_id, name=class_name, node_type=NodeType.CLASS, path=path),
            Node(id=method_id, name=method_name, node_type=NodeType.FUNCTION, path=path),
        ],
        [Edge(source_id=class_id, target_id=method_id, edge_type=EdgeType.CONTAINS)],
    )
    return class_id, method_id


def _import_node(path, module, name):
    return Node(
        id=f"import:{path}:{module}.{name}",
        name=f"{module}.{name}",
        node_type=NodeType.IMPORT,
        path=path,
        metadata={"module": module, "name": name, "asname": None},
    )


def test_unique_imported_class_method_call_resolves_and_verifies():
    """DEV-270 AC-1: a test call resolves to the one method on its imported class."""
    with tempfile.TemporaryDirectory() as tmpdir:
        store = GraphStore(Path(tmpdir) / "test.db")
        _, method_id = _add_class_method(store, "app/service.py", "Service", "run")
        imp = _import_node("tests/test_service.py", "app.service", "Service")
        caller = Node(
            id="func:tests/test_service.py:test_run", name="test_run",
            node_type=NodeType.FUNCTION, path="tests/test_service.py",
        )
        call = Edge(source_id=caller.id, target_id="func_call:run", edge_type=EdgeType.CALLS, provenance="inferred")
        store.insert_batch([imp, caller], [call])

        SymbolResolver(store).resolve_all_symbols()

        with store._get_connection() as conn:
            call_row = conn.execute(
                "SELECT target_id, provenance FROM edges WHERE source_id = ? AND edge_type = 'calls';",
                (caller.id,),
            ).fetchone()
            verify_rows = conn.execute(
                "SELECT target_id FROM edges WHERE source_id = ? AND edge_type = 'verifies';",
                (caller.id,),
            ).fetchall()
        assert call_row["target_id"] == method_id
        assert call_row["provenance"] == "resolved"
        assert method_id in {row["target_id"] for row in verify_rows}


def test_conflicting_imported_classes_keep_test_call_ambiguous_without_verifies():
    """DEV-270 AC-2: two imported classes exposing the method leave the call ambiguous."""
    with tempfile.TemporaryDirectory() as tmpdir:
        store = GraphStore(Path(tmpdir) / "test.db")
        _, method_a = _add_class_method(store, "app/a.py", "A", "run")
        _, method_b = _add_class_method(store, "app/b.py", "B", "run")
        imp_a = _import_node("tests/test_both.py", "app.a", "A")
        imp_b = _import_node("tests/test_both.py", "app.b", "B")
        caller = Node(
            id="func:tests/test_both.py:test_run", name="test_run",
            node_type=NodeType.FUNCTION, path="tests/test_both.py",
        )
        call = Edge(source_id=caller.id, target_id="func_call:run", edge_type=EdgeType.CALLS, provenance="inferred")
        store.insert_batch([imp_a, imp_b, caller], [call])

        SymbolResolver(store).resolve_all_symbols()

        with store._get_connection() as conn:
            call_row = conn.execute(
                "SELECT target_id, provenance, metadata_json FROM edges WHERE source_id = ? AND edge_type = 'calls';",
                (caller.id,),
            ).fetchone()
            verify_rows = conn.execute(
                "SELECT target_id FROM edges WHERE source_id = ? AND edge_type = 'verifies';",
                (caller.id,),
            ).fetchall()
        meta = json.loads(call_row["metadata_json"])
        assert call_row["target_id"] == "func_call:run"
        assert call_row["provenance"] == "ambiguous"
        assert set(meta["candidates"]) == {method_a, method_b}
        assert verify_rows == []


def test_test_import_resolves_by_module_scope_over_global_short_name():
    """DEV-270 AC-3: the imported module disambiguates a shared symbol short name."""
    with tempfile.TemporaryDirectory() as tmpdir:
        store = GraphStore(Path(tmpdir) / "test.db")
        fn_a = Node(id="func:app/a.py:helper", name="helper", node_type=NodeType.FUNCTION, path="app/a.py")
        fn_b = Node(id="func:app/b.py:helper", name="helper", node_type=NodeType.FUNCTION, path="app/b.py")
        imp = _import_node("tests/test_scope.py", "app.a", "helper")
        store.insert_batch([fn_a, fn_b, imp], [])

        SymbolResolver(store).resolve_all_symbols()

        with store._get_connection() as conn:
            ref_rows = conn.execute(
                "SELECT target_id, provenance FROM edges WHERE source_id = ? AND edge_type = 'references';",
                (imp.id,),
            ).fetchall()
            verify_rows = conn.execute(
                "SELECT target_id, provenance FROM edges WHERE source_id = ? AND edge_type = 'verifies';",
                (imp.id,),
            ).fetchall()
        assert [(row["target_id"], row["provenance"]) for row in ref_rows] == [(fn_a.id, "resolved")]
        assert [(row["target_id"], row["provenance"]) for row in verify_rows] == [(fn_a.id, "test_import_proof")]


def test_ambiguous_test_calls_never_verify_while_unique_scoped_calls_do():
    """DEV-270 AC-4, DEV-272 AC-2: ambiguous calls emit no verifies edge; a unique scoped method does."""
    with tempfile.TemporaryDirectory() as tmpdir:
        store = GraphStore(Path(tmpdir) / "test.db")
        _, method_a = _add_class_method(store, "app/a.py", "A", "run")
        _, method_b = _add_class_method(store, "app/b.py", "B", "run")
        _, method_c = _add_class_method(store, "app/c.py", "C", "stop")
        imp_a = _import_node("tests/test_mixed.py", "app.a", "A")
        imp_b = _import_node("tests/test_mixed.py", "app.b", "B")
        imp_c = _import_node("tests/test_mixed.py", "app.c", "C")
        caller = Node(
            id="func:tests/test_mixed.py:test_mixed", name="test_mixed",
            node_type=NodeType.FUNCTION, path="tests/test_mixed.py",
        )
        calls = [
            Edge(source_id=caller.id, target_id="func_call:run", edge_type=EdgeType.CALLS, provenance="inferred"),
            Edge(source_id=caller.id, target_id="func_call:stop", edge_type=EdgeType.CALLS, provenance="inferred"),
        ]
        store.insert_batch([imp_a, imp_b, imp_c, caller], calls)

        SymbolResolver(store).resolve_all_symbols()

        with store._get_connection() as conn:
            call_rows = conn.execute(
                "SELECT target_id, provenance, metadata_json FROM edges WHERE source_id = ? AND edge_type = 'calls';",
                (caller.id,),
            ).fetchall()
            verify_targets = {
                row["target_id"] for row in conn.execute(
                    "SELECT target_id FROM edges WHERE source_id = ? AND edge_type = 'verifies';",
                    (caller.id,),
                ).fetchall()
            }
        ambiguous = [row for row in call_rows if row["provenance"] == "ambiguous"]
        resolved = [row for row in call_rows if row["provenance"] == "resolved"]
        assert len(ambiguous) == 1
        assert ambiguous[0]["target_id"] == "func_call:run"
        assert set(json.loads(ambiguous[0]["metadata_json"])["candidates"]) == {method_a, method_b}
        assert len(resolved) == 1 and resolved[0]["target_id"] == method_c
        assert method_a not in verify_targets and method_b not in verify_targets
        assert method_c in verify_targets


def _resolve_one_call(tmp_path, caller_path, target, callee, receiver=None, extra=()):
    """Resolve a single placeholder call and return its (target_id, provenance, metadata)."""
    store = GraphStore(tmp_path / "test.db")
    caller = Node(id=f"func:{caller_path}:caller", name="caller", node_type=NodeType.FUNCTION, path=caller_path)
    call = Edge(
        source_id=caller.id, target_id=f"func_call:{callee}", edge_type=EdgeType.CALLS,
        provenance="inferred", metadata={"receiver": receiver} if receiver else {},
    )
    store.insert_batch([caller, target, *extra], [call])
    SymbolResolver(store).resolve_all_symbols()
    with store._get_connection() as conn:
        row = conn.execute(
            "SELECT target_id, provenance, metadata_json FROM edges WHERE source_id = ? AND edge_type = 'calls';",
            (caller.id,),
        ).fetchone()
    return row["target_id"], row["provenance"], json.loads(row["metadata_json"])


def _function(path, qualified_name):
    return Node(
        id=f"func:{path}:{qualified_name}", name=qualified_name.split(".")[-1],
        node_type=NodeType.FUNCTION, path=path,
    )


@pytest.mark.parametrize("callee, receiver", [("get", "row"), ("get", None), ("on_tick", "guard")])
def test_production_call_never_links_to_a_test_file_by_name(tmp_path, callee, receiver):
    """DEV-341 AC-4: the only definition of a name being in a test file does not make it the callee."""
    target = _function("tests/test_studio_runs.py", f"RunsCase.{callee}")
    target_id, provenance, _ = _resolve_one_call(tmp_path, "app/main.py", target, callee, receiver)
    assert target_id == f"func_call:{callee}"
    assert provenance == "unresolved"


@pytest.mark.parametrize("caller_path", ["app/main.py", "tests/test_main.py"])
@pytest.mark.parametrize("callee", ["get", "items", "append", "strip", "is_file"])
def test_builtin_method_name_on_unknown_receiver_is_not_guessed(tmp_path, caller_path, callee):
    """DEV-341 AC-4: ``row.get()`` may be a dict call, so one project method named ``get`` is only a candidate."""
    target = _function("app/cache.py", f"Cache.{callee}")
    target_id, provenance, meta = _resolve_one_call(tmp_path, caller_path, target, callee, "row")
    assert target_id == f"func_call:{callee}"
    assert provenance == "ambiguous"
    assert meta["candidates"] == [target.id]


def test_builtin_method_name_resolves_through_an_imported_module(tmp_path):
    """``cache.get()`` still links when ``cache`` is imported and defines ``get``."""
    target = _function("app/cache.py", "get")
    imp = _import_node("app/main.py", "app", "cache")
    target_id, provenance, _ = _resolve_one_call(tmp_path, "app/main.py", target, "get", "cache", [imp])
    assert (target_id, provenance) == (target.id, "resolved")


def test_project_specific_method_name_still_resolves(tmp_path):
    """Names no built-in type has keep the unique-name link."""
    target = _function("app/store.py", "Store.insert_batch")
    target_id, provenance, _ = _resolve_one_call(tmp_path, "app/main.py", target, "insert_batch", "store")
    assert (target_id, provenance) == (target.id, "resolved")


def test_plain_call_to_a_builtin_method_name_still_resolves(tmp_path):
    """``clean()`` style calls have no receiver, so the built-in method rule does not apply."""
    target = _function("app/text.py", "strip")
    target_id, provenance, _ = _resolve_one_call(tmp_path, "app/main.py", target, "strip")
    assert (target_id, provenance) == (target.id, "resolved")
