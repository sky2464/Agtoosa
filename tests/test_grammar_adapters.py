"""Grammar adapters are optional, truthful about availability, and fall back cleanly."""
import pytest

from agtoosa.parser import grammar_adapters as ga
from agtoosa.parser.capabilities import CAPABILITY_REGISTRY
from agtoosa.parser.polyglot_parser import PolyglotParser

GO = '''package demo

import "fmt"

type Shelf struct{}
type Bin struct{}
type Sizer interface{ Size() int }

func New() *Shelf { return &Shelf{} }
func (s *Shelf) Add() { fmt.Println("x") }
func (b Bin) Name() string { return "b" }
'''


def test_unavailable_grammar_falls_back_and_reports_regex(monkeypatch):
    monkeypatch.setattr(ga, "_PARSERS", {"go": None})
    assert ga.parse_go(GO, "d.go", "file:d.go") is None
    assert ga.active_backend("go") == "regex_fallback"
    assert CAPABILITY_REGISTRY.effective("go")[0] == "regex_fallback"
    nodes, _ = PolyglotParser()._parse_go(GO, "d.go", "file:d.go")  # regex path still works
    assert any(n.name == "Shelf" for n in nodes)


def test_python_family_never_claims_a_grammar_backend():
    assert CAPABILITY_REGISTRY.effective("python")[0] == "python_ast"
    assert not ga.available("python")


def test_go_receiver_methods_are_qualified_and_contained():
    pytest.importorskip("tree_sitter_go")
    nodes, edges = ga.parse_go(GO, "d.go", "file:d.go")
    ids = {n.id for n in nodes}
    assert {"class:d.go:Shelf", "class:d.go:Bin", "class:d.go:Sizer", "func:d.go:New",
            "func:d.go:Shelf.Add", "func:d.go:Bin.Name", "import:d.go:fmt"} <= ids
    pairs = {(e.source_id, e.target_id) for e in edges}
    assert ("class:d.go:Shelf", "func:d.go:Shelf.Add") in pairs
    assert CAPABILITY_REGISTRY.effective("go") == ("tree_sitter", "grammar_backed")


def test_malformed_go_does_not_crash():
    pytest.importorskip("tree_sitter_go")
    nodes, _ = ga.parse_go("package x\nfunc (", "x.go", "file:x.go")
    assert isinstance(nodes, list)


TS = '''
// function commentedOut() {}
const s = "function fake() {}";
export class Base {}
export class Repo extends Base {
  find(id: string): number { return 1; }
  save() { const helper = () => 1; return helper(); }
}
export function top(): void {
  const inner = (x: number) => x;
}
'''


def test_ts_unavailable_reports_regex(monkeypatch):
    monkeypatch.setattr(ga, "_PARSERS", {"javascript": None, "typescript": None, "tsx": None})
    assert ga.parse_js_ts_declarations(TS, "a.ts", "file:a.ts", ".ts") is None
    assert CAPABILITY_REGISTRY.effective("javascript_typescript")[0] == "regex_fallback"


def test_ts_methods_qualified_nested_owned_and_no_ghosts():
    pytest.importorskip("tree_sitter_typescript")
    nodes, edges = ga.parse_js_ts_declarations(TS, "a.ts", "file:a.ts", ".ts")
    ids = {n.id for n in nodes}
    assert {"class:a.ts:Base", "class:a.ts:Repo", "func:a.ts:Repo.find", "func:a.ts:Repo.save",
            "func:a.ts:top", "func:a.ts:inner", "func:a.ts:helper"} == ids
    assert not any("fake" in i or "commentedOut" in i for i in ids)
    pairs = {(e.source_id, e.edge_type.value if hasattr(e.edge_type, "value") else e.edge_type, e.target_id) for e in edges}
    assert ("class:a.ts:Repo", "contains", "func:a.ts:Repo.find") in pairs
    assert ("func:a.ts:top", "contains", "func:a.ts:inner") in pairs
    assert ("class:a.ts:Repo", "inherits", "type:Base") in pairs


def test_js_and_tsx_parse_with_matching_grammar():
    pytest.importorskip("tree_sitter_javascript")
    pytest.importorskip("tree_sitter_typescript")
    js = ga.parse_js_ts_declarations("class A { go() {} }\nfunction f() {}", "a.js", "file:a.js", ".js")
    assert {n.id for n in js[0]} == {"class:a.js:A", "func:a.js:A.go", "func:a.js:f"}
    tsx = ga.parse_js_ts_declarations("const C = () => <div/>;", "a.tsx", "file:a.tsx", ".tsx")
    assert {n.id for n in tsx[0]} == {"func:a.tsx:C"}
