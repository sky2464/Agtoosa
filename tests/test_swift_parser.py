"""Swift parsing and owner-safe call linking (DEV-301)."""

import pytest

from agtoosa.core import install_source
from agtoosa.graph.store import GraphStore
from agtoosa.parser import ParserEngine, grammar_adapters
from agtoosa.parser.capabilities import CAPABILITY_REGISTRY

needs_swift = pytest.mark.skipif(not grammar_adapters.available("swift"), reason="tree-sitter-swift not installed")


def build(tmp_path, files):
    for rel, text in files.items():
        target = tmp_path / rel
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(text, encoding="utf-8")
    store = GraphStore(tmp_path / ".agtoosa" / "graph.db")
    ParserEngine().index_workspace(tmp_path, store)
    return store


def rows(store, sql):
    with store._get_connection() as conn:
        return [tuple(r) for r in conn.execute(sql).fetchall()]


def names(store, node_type):
    return sorted(r[0] for r in rows(store, f"SELECT name FROM nodes WHERE node_type = '{node_type}'"))


def calls(store):
    """{(caller name, callee name)} for every linked call."""
    return set(rows(store, "SELECT s.name, t.name FROM edges e JOIN nodes s ON s.id = e.source_id "
                           "JOIN nodes t ON t.id = e.target_id WHERE e.edge_type = 'calls'"))


def contains(store):
    return set(rows(store, "SELECT s.name, t.name FROM edges e JOIN nodes s ON s.id = e.source_id "
                           "JOIN nodes t ON t.id = e.target_id WHERE e.edge_type = 'contains'"))


@needs_swift
def test_types_and_nesting(tmp_path):  # DEV-301 AC-1
    store = build(tmp_path, {"A.swift": "class C {}\nstruct S { struct In {} }\nenum E { case a }\n"
                                        "protocol P {}\nactor Z {}\n"})
    kinds = {name: meta for name, meta in rows(store, "SELECT name, metadata_json FROM nodes WHERE node_type='class'")}
    assert sorted(kinds) == ["C", "E", "P", "S", "S.In", "Z"]
    for name, kind in (("C", "class"), ("S", "struct"), ("E", "enum"), ("P", "protocol"), ("Z", "actor")):
        assert f'"kind": "{kind}"' in kinds[name]
    assert ("S", "S.In") in contains(store)


@needs_swift
def test_functions_are_owned_across_files_and_overloads_stay_distinct(tmp_path):  # DEV-301 AC-2
    store = build(tmp_path, {
        "A.swift": "struct S {\n init() {}\n func f(a: Int) {}\n func f(b: Int) {}\n}\n",
        "B.swift": "extension S { func g() {} }\nfunc top() {}\n",
    })
    assert names(store, "function") == ["S.f", "S.f", "S.g", "S.init", "top"]
    assert {("S", "S.g"), ("S", "S.init")} <= contains(store)
    assert len(rows(store, "SELECT id FROM nodes WHERE name = 'S.f'")) == 2


@needs_swift
def test_extension_of_external_type(tmp_path):  # DEV-301 AC-3
    store = build(tmp_path, {"A.swift": "extension String { func shout() {} }\n"})
    assert names(store, "function") == ["String.shout"]
    assert names(store, "class") == []


@needs_swift
def test_imports_and_no_ghosts_from_text(tmp_path):  # DEV-301 AC-4
    store = build(tmp_path, {"A.swift": 'import SwiftUI\n@testable import Kit\n// func ghost() {} import Nope\n'
                                        'let s = "class Ghost { ghost() }"\n'
                                        'let r = #"""\n  func raw() {}\n  """#\n'})
    assert names(store, "import") == ["Kit", "SwiftUI"]
    assert names(store, "function") == [] and names(store, "class") == []
    assert calls(store) == set()


@needs_swift
def test_owner_safe_calls_are_linked_across_files(tmp_path):  # DEV-301 AC-5
    store = build(tmp_path, {
        "A.swift": "struct S {\n func run() { self.one(); two(); S.make(); free(); _ = T(); Self.make() }\n"
                   " var body: Int { two(); return 0 }\n static func make() {}\n}\n",
        "B.swift": "extension S { func one() {}\n func two() {} }\nfunc free() {}\nstruct T {}\n",
    })
    assert {("S.run", "S.one"), ("S.run", "S.two"), ("S.run", "S.make"), ("S.run", "free"), ("S.run", "T"),
            ("S", "S.two")} <= calls(store)


@needs_swift
@pytest.mark.parametrize("source", [
    # a receiver the parser cannot type
    "struct S { func go(x: Store) { x.save() } }\nstruct Store { func save() {} }\n",
    "struct S { let store: Store\n func go() { store.save(); self.store.save() } }\nstruct Store { func save() {} }\n",
    "struct S { func go() { make().save() } }\nstruct Store { func save() {} }\n",
    # names shadowed by a local, a parameter or a property
    "func save() {}\nstruct S { func go(save: () -> Void) { save() } }\n",
    "func save() {}\nstruct S { func go() { let save = {}; save() } }\n",
    "func save() {}\nstruct S { var save: () -> Void\n func go() { save() } }\n",
    # an inherited member could win over the top-level function
    "func save() {}\nstruct S: P { func go() { save() } }\nprotocol P {}\n",
    # wrong argument labels mean a different function
    "struct S { func max(of: Int) {}\n func go() { _ = max(1, 2) } }\n",
    # instance method is not a static one
    "struct S { func save() {} }\nstruct U { func go() { S.save() } }\n",
    # two candidates
    "struct S { func f(_ a: Int) {}\n func f(_ a: String) {}\n func go() { f(1) } }\n",
    # private to another file
    "struct U { func go() { S.hidden() } }\n",
])
def test_no_edge_without_a_known_owner(tmp_path, source):  # DEV-301 AC-6
    store = build(tmp_path, {"A.swift": source,
                             "B.swift": "struct Other { fileprivate static func nothing() {} }\n"
                                        "extension S { private static func hidden() {} }\n"
                             if "hidden" in source else ""})
    assert calls(store) == set()


@needs_swift
def test_links_follow_incremental_changes(tmp_path):  # DEV-301 AC-5 AC-6
    store = build(tmp_path, {"A.swift": "struct S { func go() { free() } }\n", "B.swift": "func free() {}\n"})
    assert calls(store) == {("S.go", "free")}
    (tmp_path / "C.swift").write_text("func free() {}\n", encoding="utf-8")
    ParserEngine().index_workspace(tmp_path, store)
    assert calls(store) == set()
    (tmp_path / "C.swift").unlink()
    ParserEngine().index_workspace(tmp_path, store)
    assert calls(store) == {("S.go", "free")}


@needs_swift
def test_swift_names_do_not_capture_other_languages(tmp_path):  # DEV-301 AC-6
    store = build(tmp_path, {"a.py": "def go():\n    shout()\n", "B.swift": "func shout() {}\n"})
    assert calls(store) == set()


@needs_swift
def test_syntax_errors_keep_parsed_symbols(tmp_path):  # DEV-301 AC-8
    store = build(tmp_path, {"A.swift": "struct Ok { func fine() {} }\n\n)))) ???\n"})
    assert "Ok.fine" in names(store, "function")
    meta = rows(store, "SELECT metadata_json FROM nodes WHERE id = 'file:A.swift'")[0][0]
    assert "syntax_error_lines" in meta


def test_without_grammar_swift_is_unsupported(tmp_path, monkeypatch):  # DEV-301 AC-7
    from agtoosa.workflow.receipts import build_receipt
    monkeypatch.setitem(grammar_adapters._PARSERS, "swift", None)
    store = build(tmp_path, {"A.swift": "struct S {}\n"})
    assert names(store, "class") == []
    receipt = build_receipt(store, tmp_path)
    assert [(u.item, u.reason) for u in receipt.unexamined] == [("A.swift", "unsupported_language")]
    assert CAPABILITY_REGISTRY.effective("swift") == ("unavailable", "planned")
    from agtoosa.parser.swift_parser import missing_grammar_note
    assert install_source.install_hint("grammars") in missing_grammar_note(tmp_path)


def test_quality_evaluation_scores_swift_or_skips_it():  # DEV-301 AC-9
    from pathlib import Path

    from scripts.evaluate_graph_quality import run_evaluation

    fixtures = Path(__file__).parent / "fixtures"
    for split in ("trusted_graph", "heldout_graph"):
        result = run_evaluation(fixtures / split)
        assert result["verdict"] == "PASSED"
        assert ("swift" in result["families"]) == grammar_adapters.available("swift")


def test_trial_run_is_recorded_as_counts_only():  # DEV-301 AC-10
    """Checks the record only; the run and the hand check of 30 calls are manual."""
    from pathlib import Path

    record = (Path(__file__).parents[1] / "docs/research/2026-12-23-swift-grammar-spike.md").read_text(encoding="utf-8")
    section = record.split("## Run on the trial app", 1)[1]
    for measure in ("Swift files parsed", "Files with syntax errors", "Types", "Functions", "linked", "build` time",
                    "Hand check"):
        assert measure in section
    assert "```" not in section
