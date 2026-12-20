"""Contradiction detection in cited answers (DEV-273 AC-1)."""

from agtoosa.workflow import investigation as inv


def _fn(i, name, path, args=None):
    return {"id": i, "name": name, "node_type": "function", "path": path, "start_line": 3,
            "metadata": {"args": args or []}}


def test_duplicate_definition_cites_both_sides():
    hits = [_fn("a", "load", "x.py"), _fn("b", "load", "y.py")]
    cs = inv.find_contradictions(hits, "snap1")
    assert len(cs) == 1 and cs[0].kind == "duplicate_definition"
    assert {s.path for s in cs[0].sources} == {"x.py", "y.py"}


def test_single_source_is_never_a_contradiction():
    assert inv.find_contradictions([_fn("a", "load", "x.py")], "s") == []
    # the same path twice is one source, not a duplicate definition
    assert inv.find_contradictions([_fn("a", "load", "x.py"), _fn("b", "load", "x.py")], "s") == []


def test_doc_code_mismatch_has_two_citations():
    doc = {"id": "d", "name": "guide", "node_type": "doc", "path": "g.md", "start_line": 1,
           "docstring": "Call run(path, strict) to start."}
    hits = [doc, _fn("f", "run", "r.py", ["path"])]
    cs = inv.find_contradictions(hits, "s")
    assert len(cs) == 1 and cs[0].kind == "doc_code_mismatch"
    assert [s.node_id for s in cs[0].sources] == ["d", "f"]


def test_matching_doc_is_consistent():
    doc = {"id": "d", "name": "guide", "node_type": "doc", "path": "g.md", "docstring": "run(path)"}
    assert inv.find_contradictions([doc, _fn("f", "run", "r.py", ["path"])], "s") == []


def test_answer_reports_contradiction_as_uncertain():
    ans = inv.build_answer("where is load", [_fn("a", "load", "x.py"), _fn("b", "load", "y.py")], {}, {"id": "s1"}, [])
    assert ans.status == "uncertain" and ans.contradictions
    assert "Contradictions:" in inv.render(ans)
    assert ans.as_dict()["contradictions"][0]["sources"]
