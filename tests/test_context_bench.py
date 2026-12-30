"""Context benchmark, feedback re-ranking, edit guard and claim ledger (DEV-282)."""

import json
from pathlib import Path

import pytest

from agtoosa.benchmark import claims, context_bench as cb
from agtoosa.cli.main import main
from agtoosa.core.context_compiler import rerank_by_feedback
from agtoosa.graph.store import GraphStore
from agtoosa.parser import ParserEngine
from agtoosa.workflow import edit_guard

REPO = Path(__file__).resolve().parent.parent
TASKS = REPO / "docs/evidence/context-bench/tasks.json"


def run_cli(tmp_path, capsys, *extra, ws=None):
    code = main(["-C", str(ws or REPO), "benchmark", "context", *extra])
    return code, capsys.readouterr().out


def test_report_is_reproducible_and_honest(capsys):
    _, first = run_cli(None, capsys, "--json")
    _, second = run_cli(None, capsys, "--json")
    a, b = json.loads(first), json.loads(second)
    assert a["digest"] == b["digest"]
    assert "simulation" in a["agent"]
    modes = a["summary"]["modes"]
    assert modes["raw"]["runs"] == modes["graph"]["runs"] == a["tasks"]
    assert modes["graph"]["success_rate"] == 1.0
    assert a["summary"]["token_savings_pct"] == round(
        100 * (modes["raw"]["tokens"] - modes["graph"]["tokens"]) / modes["raw"]["tokens"], 1)


def test_rerank_improves_hit_rate_leave_one_out(capsys):
    _, out = run_cli(None, capsys, "--json")
    rerank = json.loads(out)["rerank"]
    assert rerank["method"] == "leave-one-out"
    assert rerank["hit_rate_after"] > rerank["hit_rate_before"]


def test_rerank_without_feedback_keeps_order():
    assert rerank_by_feedback(["a", "b", "c"], []) == ["a", "b", "c"]


def test_rerank_promotes_missed_file_and_ignores_unknown_keys():
    out = rerank_by_feedback(["a", "b"], [{"read_after": ["z"]}, {"edited_outside": ["z", "b"]}, {}])
    assert out[0] == "z" and out.index("b") < out.index("a")


def test_transcripts_replace_the_simulation(tmp_path, capsys):
    task_set = cb.load_task_set(TASKS)
    runs = []
    for t in task_set["tasks"]:
        runs.append({"task": t["id"], "mode": "raw", "tokens": 1000, "tool_calls": 10, "wall_s": 3.0, "success": True})
        runs.append({"task": t["id"], "mode": "graph", "tokens": 400, "tool_calls": 4, "wall_s": 1.0, "success": t["id"] != "T1"})
    path = tmp_path / "runs.json"
    path.write_text(json.dumps(runs), encoding="utf-8")
    _, out = run_cli(None, capsys, "--transcripts", str(path), "--json")
    rep = json.loads(out)
    assert rep["agent"] == "recorded transcripts"
    assert rep["summary"]["token_savings_pct"] == 60.0
    assert rep["summary"]["modes"]["graph"]["success"] == 5


def test_bad_transcript_and_bad_task_set_fail(tmp_path, capsys):
    bad = tmp_path / "bad.json"
    bad.write_text(json.dumps([{"task": "T1", "mode": "other"}]), encoding="utf-8")
    code, out = run_cli(None, capsys, "--transcripts", str(bad))
    assert code == 1 and "missing" in out
    broken = tmp_path / "tasks.json"
    broken.write_text(json.dumps({"corpus": {}, "tasks": [{"id": "X", "target": "t", "query": "q", "needs": ["nope.py"]}]}), encoding="utf-8")
    code, out = run_cli(None, capsys, "--tasks", str(broken))
    assert code == 1 and "outside the corpus" in out
    code, out = run_cli(None, capsys, "--tasks", str(tmp_path / "missing.json"))
    assert code == 1


def test_materialize_refuses_escaping_paths(tmp_path):
    with pytest.raises(ValueError):
        cb.materialize({"../evil.py": "x"}, tmp_path / "ws")


@pytest.fixture
def indexed(tmp_path):
    cb.materialize(cb.load_task_set(TASKS)["corpus"], tmp_path)
    store = GraphStore(tmp_path / ".agtoosa/graph.db")
    ParserEngine().index_workspace(tmp_path, store, clean=True)
    return tmp_path, store


def test_select_tests_follows_verifies_edges_and_callers(indexed):
    root, store = indexed
    tests = {t["path"] for t in edit_guard.select_tests(store.get_all_nodes(), store.get_all_edges(), ["shop/inventory.py"])}
    assert {"tests/test_inventory.py", "tests/test_orders.py"} <= tests  # orders calls remove_stock
    assert edit_guard.select_tests([], [], ["x.py"]) == []


def test_pre_edit_previews_and_rejects_escape(indexed):
    root, store = indexed
    res = edit_guard.pre_edit(store, root, ["shop/pricing.py"], max_blast_radius=1)
    assert res["files"][0]["indexed"] and res["files"][0]["high_blast_radius"]
    assert any(t["path"] == "tests/test_pricing.py" for t in res["suggested_tests"])
    with pytest.raises(ValueError):
        edit_guard.pre_edit(store, root, ["../outside.py"])


def test_post_edit_fails_on_new_cycle(indexed):
    root, store = indexed
    assert edit_guard.post_edit(store, root, ["shop/pricing.py"])["passed"] in (True, False)
    (root / "shop/cyc_a.py").write_text("from shop.cyc_b import b\n\ndef a():\n    return b()\n", encoding="utf-8")
    (root / "shop/cyc_b.py").write_text("from shop.cyc_a import a\n\ndef b():\n    return a()\n", encoding="utf-8")
    res = edit_guard.post_edit(store, root, ["shop/cyc_a.py"])
    assert res["passed"] is False and res["errors"]


def test_guard_cli_requires_path(indexed, capsys):
    root, _ = indexed
    assert main(["-C", str(root), "guard", "--edit-phase", "pre"]) == 1
    capsys.readouterr()
    assert main(["-C", str(root), "guard", "--edit-phase", "pre", "--path", "shop/pricing.py", "--json"]) == 0
    out = capsys.readouterr().out
    assert json.loads(out[out.index("{"):])["phase"] == "pre"


def make_docs(tmp_path, readme, ledger=None):
    (tmp_path / "README.md").write_text(readme, encoding="utf-8")
    if ledger is not None:
        (tmp_path / "docs/evidence").mkdir(parents=True)
        (tmp_path / claims.LEDGER).write_text(json.dumps({"claims": ledger}), encoding="utf-8")
    return tmp_path


def fresh_report(capsys):
    return json.loads(run_cli(None, capsys, "--json")[1])


def test_claim_check_passes_for_matching_entry(tmp_path, capsys):
    rep = fresh_report(capsys)
    value = claims.measured_values(rep)["context-token-savings-pct"]
    make_docs(tmp_path, f"{value}% fewer tokens [claim:context-token-savings-pct]\n", {"context-token-savings-pct": {"value": value}})
    assert claims.check(tmp_path, rep)["ok"]


def test_claim_check_flags_missing_stale_and_unmarked(tmp_path, capsys):
    rep = fresh_report(capsys)
    make_docs(tmp_path, "a [claim:ghost-claim]\nb [claim:context-token-savings-pct]\n40% fewer tokens than anything\n",
              {"context-token-savings-pct": {"value": 99.9}})
    res = claims.check(tmp_path, rep)
    text = " ".join(res["problems"])
    assert not res["ok"]
    assert "ghost-claim" in text and "stale" in text and "unmeasured comparative claim" in text


def test_repo_claims_are_measured(capsys):
    code, _ = run_cli(None, capsys, "--check-claims")
    assert code == 0
