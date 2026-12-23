"""The architecture gate sees import-level violations and refuses to approve what it has not examined."""

import subprocess

import pytest

from agtoosa.graph.store import GraphStore
from agtoosa.parser import ParserEngine
from agtoosa.review.guard import ArchitecturalGuard
from agtoosa.review.intelligence import ReviewIntelligenceEngine
from agtoosa.watcher.hooks import HOOK_SCRIPTS

CLI = {"cli/__init__.py": "", "cli/consts.py": "LIMIT = 5\n", "cli/view.py": "class View:\n    pass\n",
       "core/__init__.py": ""}


def write(root, files):
    for rel, text in files.items():
        path = root / rel
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(text, encoding="utf-8")


def build(root, files):
    write(root, files)
    store = GraphStore(root / ".agtoosa" / "graph.db")
    ParserEngine().index_workspace(root, store)
    return store


def review(store, root):
    report = ReviewIntelligenceEngine(store, root).review(modified_files=[])
    return report.verdict, {f.category for f in report.findings}


@pytest.mark.parametrize("files", [
    {**CLI, "core/a.py": "from cli.consts import LIMIT\n"},
    {**CLI, "core/a.py": "import cli.consts\n"},
    {**CLI, "core/a.py": "from cli import consts\n"},
    {**CLI, "core/a.py": "from cli.view import View\nVIEW = View()\n"},
    {**CLI, "core/a.py": "from cli.view import View\nclass Mine(View):\n    pass\n"},
    {**CLI, "core/a.py": "def later():\n    from cli.consts import LIMIT\n    return LIMIT\n"},
    {**CLI, "core/a.py": "from ..cli import consts\n"},
    {"src/app/__init__.py": "", "src/app/cli/__init__.py": "", "src/app/cli/consts.py": "X = 1\n",
     "src/app/core/__init__.py": "", "src/app/core/a.py": "from app.cli.consts import X\n"},
    {"cli/b.ts": "export const b = 1;\n", "core/a.ts": "import { b } from '../cli/b';\n"},
], ids=["constant", "plain", "submodule", "instantiate", "inherit", "lazy", "relative", "src-layout", "typescript"])
def test_core_importing_cli_is_blocked(tmp_path, files):
    verdict, found = review(build(tmp_path, files), tmp_path)
    assert (verdict, "LAYER_VIOLATION" in found) == ("BLOCKED", True)


@pytest.mark.parametrize("files", [
    {**CLI, "core/a.py": "from typing import TYPE_CHECKING\nif TYPE_CHECKING:\n    from cli.view import View\n"},
    {**CLI, "cli/logging.py": "X = 1\n", "core/a.py": "import logging\n"},
    {**CLI, "cli/a.py": "from core.b import Y\n", "core/b.py": "Y = 1\n"},
    {**CLI, "tests/core/test_a.py": "from cli.consts import LIMIT\n"},
], ids=["type-checking", "stdlib-name", "downward", "test-file"])
def test_allowed_imports_are_approved(tmp_path, files):
    assert review(build(tmp_path, files), tmp_path) == ("APPROVED", set())


# DEV-292 AC-6: the gate reports import problems and never approves what it did not examine
def test_import_cycle_is_blocked(tmp_path):
    store = build(tmp_path, {"a.py": "import b\nX = 1\n", "b.py": "import c\n", "c.py": "from a import X\n"})
    report = ReviewIntelligenceEngine(store, tmp_path).review(modified_files=[])
    cycles = [f.message for f in report.findings if f.category == "CYCLE"]
    assert report.verdict == "BLOCKED" and len(cycles) == 1
    assert all(name in cycles[0] for name in ("a.py", "b.py", "c.py"))


def test_deferred_import_does_not_make_a_cycle(tmp_path):
    files = {"a.py": "import b\n", "b.py": "def f():\n    import a\n"}
    assert review(build(tmp_path, files), tmp_path) == ("APPROVED", set())


def test_package_reexport_is_not_a_cycle(tmp_path):
    files = {"pkg/__init__.py": "V = 1\nfrom pkg.one import A\n", "pkg/one.py": "from pkg import V\nA = V\n"}
    assert "CYCLE" in review(build(tmp_path, files), tmp_path)[1]  # one <-> __init__ is a real cycle
    # Importing a sibling module through the package does not depend on the package itself.
    files = {"sib/__init__.py": "from sib.one import A\n", "sib/one.py": "from sib import two\nA = 1\n",
             "sib/two.py": "B = 2\n"}
    assert review(build(tmp_path / "sibling", files), tmp_path / "sibling") == ("APPROVED", set())
    files = {"ok/__init__.py": "from ok.one import A\n", "ok/one.py": "A = 1\n"}
    assert review(build(tmp_path / "clean", files), tmp_path / "clean") == ("APPROVED", set())


@pytest.mark.parametrize("path,verdict", [("core/a.py", "BLOCKED"), ("tests/fixtures/bad.py", "WARNING")])
def test_unparsed_file_is_reported(tmp_path, path, verdict):
    assert review(build(tmp_path, {path: "def broken(:\n"}), tmp_path) == (verdict, {"PARSE_FAILURE"})


def test_stale_graph_is_blocked_until_rebuilt(tmp_path):
    store = build(tmp_path, {**CLI, "core/a.py": "X = 1\n"})
    assert review(store, tmp_path) == ("APPROVED", set())
    write(tmp_path, {"core/a.py": "from cli.consts import LIMIT\n"})
    assert review(store, tmp_path) == ("BLOCKED", {"STALE_GRAPH"})
    ParserEngine().index_workspace(tmp_path, store)
    assert review(store, tmp_path) == ("BLOCKED", {"LAYER_VIOLATION"})


def test_added_and_deleted_code_files_make_the_graph_stale(tmp_path):
    store = build(tmp_path, {"a.py": "X = 1\n"})
    write(tmp_path, {"new.py": "Y = 1\n"})
    assert review(store, tmp_path)[1] == {"STALE_GRAPH"}
    (tmp_path / "new.py").unlink()
    (tmp_path / "a.py").unlink()
    assert review(store, tmp_path)[1] == {"STALE_GRAPH"}


def test_editing_documents_does_not_make_the_graph_stale(tmp_path):
    store = build(tmp_path, {"a.py": "X = 1\n", "README.md": "# one\n"})
    write(tmp_path, {"README.md": "# two\n", "notes.md": "new\n"})
    assert review(store, tmp_path) == ("APPROVED", set())


def test_guard_blocks_when_no_graph_was_built(tmp_path):
    write(tmp_path, {"a.py": "X = 1\n"})
    guard = ArchitecturalGuard(GraphStore(tmp_path / ".agtoosa" / "graph.db"), tmp_path)
    report = guard.audit()
    assert report.verdict == "BLOCKED"
    assert {f.category for f in report.findings} == {"STALE_GRAPH"}


def test_guard_daemon_indexes_before_its_first_verdict(tmp_path):
    write(tmp_path, {"a.py": "X = 1\n"})
    guard = ArchitecturalGuard(GraphStore(tmp_path / ".agtoosa" / "graph.db"), tmp_path)
    seen = []
    guard.run_daemon(interval=0, max_ticks=1, on_tick=seen.append)
    assert seen[0].verdict == "PASSED"


def test_crashing_check_blocks_instead_of_passing(tmp_path, monkeypatch):
    from agtoosa.review.monorepo import MonorepoBoundaryEngine

    def boom(self):
        raise RuntimeError("boom")

    store = build(tmp_path, {"a.py": "X = 1\n"})
    monkeypatch.setattr(MonorepoBoundaryEngine, "check_boundaries", boom)
    assert review(store, tmp_path) == ("BLOCKED", {"CHECK_FAILED"})


def test_unknown_diff_base_is_reported(tmp_path):
    subprocess.run(["git", "init", "-q", str(tmp_path)], check=True)
    store = build(tmp_path, {"a.py": "X = 1\n"})
    report = ReviewIntelligenceEngine(store, tmp_path).review(modified_files=[], diff_base="no-such-ref")
    assert report.verdict == "WARNING"
    assert {f.category for f in report.findings} == {"CHECK_FAILED"}


@pytest.mark.parametrize("hook", ["pre-commit", "pre-push"])
def test_gate_hooks_rebuild_the_graph_first(hook):
    assert "agtoosa graph build && agtoosa " in HOOK_SCRIPTS[hook]
