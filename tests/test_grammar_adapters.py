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
