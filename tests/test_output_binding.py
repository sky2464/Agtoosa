"""Snapshot-bound outputs and targeted refresh (DEV-273 AC-3)."""

from agtoosa.workflow.output_binding import OutputLedger, bind_output, resolve_output


def test_only_affected_outputs_are_refreshed_and_failures_fall_back_to_source(tmp_path):
    led = OutputLedger(tmp_path / ".agtoosa" / "outputs.json")
    led.record_output(bind_output("answer", "q1", "s1", ["a.py"]))
    led.record_output(bind_output("wiki", "w1", "s1", ["b.py"]))
    led.record_output(bind_output("context_pack", "p1", "s1", ["a.py", "c.py"]))
    calls = []

    def regen_answer(rec):
        calls.append(rec["key"])
        return {"sources": ["a.py"]}

    rep = led.refresh_affected(["a.py"], "s2", {"answer": regen_answer})  # no context_pack regenerator
    assert rep["refreshed"] == ["answer:q1"] and rep["stale"] == ["context_pack:p1"] and rep["untouched"] == ["wiki:w1"]
    assert calls == ["q1"]
    assert led.records["answer:q1"]["snapshot"] == "s2"
    stale = resolve_output(led.records["context_pack:p1"], "s2")
    assert stale["action"] == "inspect_source" and stale["sources"] == ["a.py", "c.py"]
    assert resolve_output(led.records["wiki:w1"], "s2")["action"] == "inspect_source"  # older snapshot
    assert resolve_output(led.records["answer:q1"], "s2")["action"] == "use"


def test_regenerator_error_marks_stale_and_ledger_round_trips(tmp_path):
    p = tmp_path / "o.json"
    led = OutputLedger(p)
    led.record_output(bind_output("wiki", "w", "s1", ["x.py"]))
    led.refresh_affected(["x.py"], "s2", {"wiki": lambda r: 1 / 0})
    led.save()
    assert OutputLedger(p).records["wiki:w"]["status"] == "stale"


def test_corrupt_ledger_reads_empty(tmp_path):
    p = tmp_path / "o.json"
    p.write_text("{nope", encoding="utf-8")
    assert OutputLedger(p).records == {}


def test_watcher_refreshes_only_affected_outputs(tmp_path):
    from agtoosa.graph.store import GraphStore
    from agtoosa.watcher.watcher import WorkspaceWatcher

    (tmp_path / "a.py").write_text("def a():\n    return 1\n", encoding="utf-8")
    (tmp_path / "b.py").write_text("def b():\n    return 1\n", encoding="utf-8")
    store = GraphStore(tmp_path / "g.db")
    w = WorkspaceWatcher(tmp_path, store)
    led = OutputLedger(tmp_path / "o.json")
    led.record_output(bind_output("answer", "qa", "old", ["a.py"]))
    led.record_output(bind_output("answer", "qb", "old", ["b.py"]))
    w.attach_output_ledger(led, {"answer": lambda r: {"sources": r["sources"]}})
    (tmp_path / "a.py").write_text("def a():\n    return 2\n# changed\n", encoding="utf-8")
    import os
    os.utime(tmp_path / "a.py", (1, 99999999))
    changed, _ = w.poll_once()
    assert changed == ["a.py"]
    assert led.records["answer:qa"]["snapshot"] != "old"
    assert led.records["answer:qb"]["snapshot"] == "old"


def test_wiki_and_context_pack_carry_snapshot_id(tmp_path):
    from agtoosa.core.context_compiler import ContextCompiler
    from agtoosa.graph.store import GraphStore
    from agtoosa.graph.wiki import LivingWikiGenerator
    from agtoosa.parser import ParserEngine

    (tmp_path / "m.py").write_text("def f():\n    return 1\n", encoding="utf-8")
    store = GraphStore(tmp_path / "g.db")
    ParserEngine().index_workspace(tmp_path, store, clean=False)
    res = LivingWikiGenerator(store, tmp_path).build_wiki(tmp_path / "wiki")
    assert res["snapshot"] and "Snapshot:" in (tmp_path / "wiki" / "index.md").read_text(encoding="utf-8")
    cc = ContextCompiler(store, tmp_path)
    cc.compile_context("f")
    assert cc.snapshot_id
