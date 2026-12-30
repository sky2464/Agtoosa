"""DEV-064: measured precision/recall evaluator and its mutation tests."""

import importlib.util
import json
import shutil
from pathlib import Path

FIXTURES = Path(__file__).parent / "fixtures" / "trusted_graph"
_spec = importlib.util.spec_from_file_location(
    "evaluate_graph_quality", Path(__file__).parent.parent / "scripts" / "evaluate_graph_quality.py")
ev = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(ev)

FAM = {
    "edge_types": ["calls"], "root": "x",
    "nodes": ["a", "b", "c", "d"], "negative_nodes": ["ghost"],
    "edges": [["a", "calls", "b"], ["b", "calls", "c"]], "negative_edges": [],
}


def test_score_counts_are_real():
    s = ev.score({"a", "b", "ghost"}, {"a", "b", "c", "d"}, {"ghost"})
    assert (s["tp"], s["fp"], s["fn"]) == (2, 1, 2)
    assert s["precision"] == 0.6667 and s["recall"] == 0.5
    assert s["known_negatives_hit"] == ["ghost"] and s["gold_total"] == 4


def test_mutation_extra_prediction_lowers_precision_only():
    base = ev.score_family(FAM, {"a", "b", "c", "d"}, {("a", "calls", "b"), ("b", "calls", "c")})
    mut = ev.score_family(FAM, {"a", "b", "c", "d", "ghost"}, {("a", "calls", "b"), ("b", "calls", "c")})
    assert base["node_precision"] == 1.0 and mut["node_precision"] < 1.0
    assert mut["node_recall"] == base["node_recall"]


def test_mutation_missing_relation_lowers_recall_and_direction_matters():
    full = {("a", "calls", "b"), ("b", "calls", "c")}
    missing = ev.score_family(FAM, {"a", "b", "c", "d"}, {("a", "calls", "b")})
    assert missing["edge_recall"] == 0.5 and missing["edge_precision"] == 1.0
    reversed_edge = ev.score_family(FAM, {"a", "b", "c", "d"}, {("b", "calls", "a"), ("b", "calls", "c")})
    assert reversed_edge["edge_precision"] == 0.5 and reversed_edge["edge_recall"] == 0.5
    wrong_type = ev.score_family(FAM, {"a"}, full | {("a", "contains", "b")})
    assert wrong_type["edge_precision"] == 1.0  # unscored edge types are declared out of scope


def test_unmeasurable_metric_fails_floor():
    res = {"f": {m: None for m in ev.METRICS}}
    assert ev.check_floors(res, {"f": {m: 0.0 for m in ev.METRICS}})
    assert ev.check_floors({}, {"f": {}}) == ["f: family not evaluated"]


def test_manifest_validation_rejects_empty_and_incomplete():
    assert ev.validate_manifest({}) == ["manifest has no families"]
    assert ev.validate_manifest({"families": {}}) == ["manifest has no families"]
    bad = {"families": {"go": {"root": "go", "nodes": [], "edges": [], "edge_types": ["contains"]}}, "floors": {}}
    problems = ev.validate_manifest(bad)
    assert any("nodes" in p for p in problems) and any("floors" in p for p in problems)


def test_real_corpus_reports_measured_numbers_and_passes():
    res = ev.run_evaluation(FIXTURES)
    assert res["verdict"] == "PASSED", res["regressions"]
    from agtoosa.parser import grammar_adapters
    py = res["families"]["python"]
    assert py["nodes"]["tp"] == 5 and py["edges"]["gold_total"] == 8
    ts = res["families"]["typescript"]
    if grammar_adapters.available("javascript_typescript"):
        assert ts["node_precision"] == 1.0 and not ts["nodes"]["false_positives"]
    else:
        assert ts["node_precision"] < 1.0, "known TS string/comment ghosts must be reported, not hidden"
        assert any("fakeInner" in x for x in ts["nodes"]["false_positives"])
    from agtoosa.parser import grammar_adapters
    if grammar_adapters.available("go"):  # grammar backend resolves receiver methods
        assert res["families"]["go"]["node_recall"] == 1.0 and "GetStatus" not in res["known_gaps"]
    else:
        assert res["families"]["go"]["node_recall"] < 1.0
        assert "GetStatus" in res["known_gaps"] and "GetStatus" in res["wrong_target_guesses"]


def test_empty_or_missing_manifest_fails(tmp_path):
    shutil.copytree(FIXTURES, tmp_path / "fx")
    (tmp_path / "fx" / "gold.json").write_text(json.dumps({"families": {}}), encoding="utf-8")
    assert ev.run_evaluation(tmp_path / "fx")["verdict"] == "FAILED"
    (tmp_path / "fx" / "gold.json").unlink()
    assert ev.run_evaluation(tmp_path / "fx")["verdict"] == "FAILED"


def test_regression_and_wrong_concrete_guess_fail(tmp_path):
    fx = tmp_path / "fx"
    shutil.copytree(FIXTURES, fx)
    m = json.loads((fx / "gold.json").read_text(encoding="utf-8"))
    m["families"]["python"]["nodes"].append("func:python/scope_fixture.py:missing_fn")
    (fx / "gold.json").write_text(json.dumps(m), encoding="utf-8")
    res = ev.run_evaluation(fx)
    assert res["verdict"] == "FAILED" and any("python.node_recall" in r for r in res["regressions"])
    m = json.loads((FIXTURES / "gold.json").read_text(encoding="utf-8"))
    m["ambiguity"].append({"query": "UserService", "expect": "ambiguous", "min_candidates": 2})
    (fx / "gold.json").write_text(json.dumps(m), encoding="utf-8")
    res = ev.run_evaluation(fx)
    assert res["verdict"] == "FAILED" and "UserService" in res["wrong_target_guesses"]


def test_every_current_family_is_labelled_and_reported_separately():
    from agtoosa.parser import grammar_adapters
    from agtoosa.parser.capabilities import CAPABILITY_REGISTRY
    res = ev.run_evaluation(FIXTURES)
    assert res["verdict"] == "PASSED", res["regressions"]
    mapped = {"javascript_typescript": "typescript"}
    declared = {mapped.get(c.family_id, c.family_id) for c in CAPABILITY_REGISTRY.list_all() if c.family_id != "markdown"}
    for family in ("swift", "ruby", "php", "scala"):  # DEV-301, DEV-345 AC-3: these cases need their grammar
        if not grammar_adapters.available(family):
            declared.discard(family)
    assert declared <= set(res["families"]), declared - set(res["families"])
    for fam in res["families"].values():
        assert fam["nodes"]["gold_total"] > 0 and fam["edges"]["gold_total"] > 0


def test_known_ghost_and_qualification_gaps_are_reported():
    from agtoosa.parser import grammar_adapters
    from agtoosa.parser.capabilities import CAPABILITY_REGISTRY
    res = ev.run_evaluation(FIXTURES)
    assert not res["families"]["sql"]["nodes"]["false_positives"], "SQL comment ghosts were fixed"
    assert res["families"]["prisma"]["node_recall"] == 1.0, "Prisma enums and relations are extracted"
    if "tree_sitter" in CAPABILITY_REGISTRY.effective("jvm")[0]:  # Java or Kotlin grammar qualifies methods
        assert res["families"]["jvm"]["node_recall"] == 1.0
    else:
        assert any("OrderService.validate" in x for x in res["families"]["jvm"]["nodes"]["missed"])
    assert res["families"]["shell"]["node_precision"] == 1.0
