"""DEV-348: linking a call looks only at symbols with the name of the call."""

import json
import re
import sys
from pathlib import Path

import pytest

from agtoosa.core.model import Edge, EdgeType, Node, NodeType
from agtoosa.graph.store import GraphStore
from agtoosa.parser import ParserEngine
from agtoosa.parser.resolver import SymbolResolver


def _function(path, name):
    return Node(id=f"func:{path}:{name}", name=name, node_type=NodeType.FUNCTION, path=path)


def _imported(path, name):
    return Node(id=f"import:{path}:{name}", name=name, node_type=NodeType.IMPORT, path=path)


def _call(caller, name):
    return Edge(source_id=caller.id, target_id=f"func_call:{name}", edge_type=EdgeType.CALLS, provenance="syntactic_ast")


# Each case: the caller's file, what it imports, and the functions that carry the called name.
BY_NAME = ("app.py", "lib.helper", [_function("lib.py", "helper")])
BY_PACKAGE = ("app.ts", "@acme/ui", [_function("packages/ui/src/panel.ts", "drawPanel")])
BY_PACKAGE_TWICE = ("app.ts", "@acme/ui", [_function("packages/ui/src/b.ts", "drawPanel"),
                                           _function("packages/ui/src/a.ts", "drawPanel")])


def _linker(root, case, calls=1, unrelated=0):
    """A graph with ``calls`` unlinked calls, as the parsers leave it."""
    (root / "packages" / "ui").mkdir(parents=True)
    (root / "packages" / "ui" / "package.json").write_text(json.dumps({"name": "@acme/ui"}), encoding="utf-8")
    path, module, targets = case
    callers = [_function(path, f"caller_{i}") for i in range(calls)]
    others = [_function(f"other_{i}.py", f"unrelated_{i}") for i in range(unrelated)]
    store = GraphStore(root / "g.db")
    store.insert_batch(targets + callers + others + [_imported(path, module)],
                       [_call(c, targets[0].name) for c in callers])
    return store, SymbolResolver(store, workspace_root=root)


def _steps(root, case, calls, unrelated):
    """How many lines the linker executes: a measure of work that does not depend on the machine."""
    _store, linker = _linker(root, case, calls, unrelated)
    count = 0

    def trace(frame, event, _arg):
        nonlocal count
        if not frame.f_code.co_filename.endswith("resolver.py"):
            return None
        count += event == "line"
        return trace

    before = sys.gettrace()
    sys.settrace(trace)
    try:
        stats = linker.resolve_all_symbols()
    finally:
        sys.settrace(before)
    assert stats["resolved"] >= calls
    return count


@pytest.mark.parametrize("case", [BY_NAME, BY_PACKAGE])
def test_unrelated_symbols_do_not_slow_down_a_call(tmp_path, case):
    """DEV-348 AC-1: 200 more symbols cost the same whether there are 2 calls or 30."""
    few = _steps(tmp_path / "a", case, 2, 200) - _steps(tmp_path / "b", case, 2, 0)
    many = _steps(tmp_path / "c", case, 30, 200) - _steps(tmp_path / "d", case, 30, 0)
    assert many == few


@pytest.mark.parametrize("case, target, provenance, candidates", [
    (BY_NAME, "func:lib.py:helper", "resolved", None),
    (BY_PACKAGE, "func:packages/ui/src/panel.ts:drawPanel", "resolved", None),
    (BY_PACKAGE_TWICE, "func_call:drawPanel", "ambiguous",
     ["func:packages/ui/src/b.ts:drawPanel", "func:packages/ui/src/a.ts:drawPanel"]),
])
def test_imported_calls_link_as_before(tmp_path, case, target, provenance, candidates):
    """DEV-348 AC-2: the same target, and the candidates of an ambiguous call in the same order."""
    store, linker = _linker(tmp_path, case)
    linker.resolve_all_symbols()
    with store._get_connection() as conn:
        rows = conn.execute("SELECT target_id, provenance, metadata_json FROM edges WHERE edge_type = 'calls';").fetchall()
    assert [(r[0], r[1], json.loads(r[2]).get("candidates")) for r in rows] == [(target, provenance, candidates)]


def test_a_project_links_as_before(tmp_path):
    """DEV-348 AC-2: resolved, ambiguous and unresolved calls through the whole indexer."""
    for name in ("one", "two"):
        (tmp_path / name).mkdir()
        (tmp_path / name / "tools.py").write_text("def shared():\n    return 1\n", encoding="utf-8")
    (tmp_path / "lib.py").write_text("def helper():\n    return 1\n", encoding="utf-8")
    (tmp_path / "app.py").write_text(
        "from lib import helper\nfrom tools import shared\n\n"
        "def first():\n    return helper()\n\ndef second():\n    return shared()\n\ndef third():\n    return missing()\n", encoding="utf-8")
    store = GraphStore(tmp_path / "g.db")
    ParserEngine().index_workspace(tmp_path, store)
    with store._get_connection() as conn:
        rows = conn.execute("SELECT source_id, target_id, provenance, metadata_json FROM edges WHERE edge_type = 'calls';").fetchall()
    links = {r[0]: (r[1], r[2], json.loads(r[3]).get("candidates")) for r in rows}
    assert links["func:app.py:first"] == ("func:lib.py:helper", "resolved", None)
    assert links["func:app.py:second"] == (
        "func_call:shared", "ambiguous", ["func:one/tools.py:shared", "func:two/tools.py:shared"])
    assert links["func:app.py:third"] == ("func_call:missing", "unresolved", None)


def test_recorded_measurement_meets_the_target():
    """DEV-348 AC-3: the spec holds both timings; the build itself is too slow and too variable for CI."""
    docs = Path(__file__).resolve().parents[1] / "docs"
    text = next(docs.rglob("spec-DEV-348-*.md")).read_text(encoding="utf-8")
    linking = {name: float(t) for name, t in re.findall(r"^\| (Before|Finished change) \| ([\d.]+)s \|", text, re.M)}
    assert linking["Finished change"] <= linking["Before"] / 10
