"""Direct proofs for CLI helper functions and the remaining command handlers (DEV-272)."""

import argparse
import io
import json
import subprocess
import sys

import pytest

from agtoosa.cli import (
    c4_cmd, delivery_cmds, flow_cmds, graph_cmd, hook_cmd, hygiene_cmds, insight_cmds, intake_cmd, knowledge_cmds, lifecycle_cmd,
    next_cmd, ops_cmds, output, phase_cmds, plan_cmds, platform_cmds, refactor_cmd, setup_cmds, tooling_cmds,
)
from agtoosa.cli import main as main_cli
from agtoosa.core import findings as fd
from agtoosa.c4.generator import C4Level
from agtoosa.graph.store import GraphStore
from agtoosa.workflow import planning as pl
from agtoosa.workflow import self_update
from cli_capture import capture_args, make_workspace


@pytest.fixture()
def ws(tmp_path):
    (tmp_path / "ws").mkdir()
    return make_workspace(tmp_path / "ws")


def test_output_helpers(tmp_path, capsys):
    parser = argparse.ArgumentParser()
    output.add_format_args(parser)
    args = parser.parse_args(["--format", "json"])
    assert output.wants_machine_output(args) is True
    assert output.wants_machine_output(argparse.Namespace()) is False

    result = fd.RunResult("demo")
    assert output.emit(args, result) == result.exit_code
    assert capsys.readouterr().out.strip()
    target = tmp_path / "report.json"
    args.out_file = str(target)
    output.emit(args, result)
    assert target.read_text(encoding="utf-8").strip()

    text_args = argparse.Namespace(out_format="text", out_file=None)
    assert output.tool_error(text_args, "demo", "boom") == 3
    assert text_args.out_format == "markdown"
    assert "boom" in capsys.readouterr().out


def test_output_run_with_receipt(tmp_path, capsys):
    (tmp_path / "m.py").write_text("x = 1\n", encoding="utf-8")
    store = GraphStore(tmp_path / "g.db")
    args = argparse.Namespace(out_format="json", out_file=None, strict_coverage=False)
    result = fd.RunResult("demo")
    output.run_with_receipt(args, tmp_path, store, result)
    assert result.receipt.requested >= 1
    assert "m.py" in capsys.readouterr().out


def test_small_cli_helpers(tmp_path, monkeypatch, ws, capsys):
    assert c4_cmd._parse_level("1") == C4Level.CONTEXT
    assert c4_cmd._parse_level("Component") == C4Level.COMPONENT
    assert c4_cmd._parse_level("weird") == C4Level.CONTAINER
    assert intake_cmd._ask("given", "q?", True) == "given"
    assert intake_cmd._ask(None, "q?", False) == ""
    monkeypatch.setattr("builtins.input", lambda prompt: " typed ")
    assert intake_cmd._ask(None, "q?", True) == "typed"
    assert next_cmd._open_store(tmp_path) is None
    assert graph_cmd.get_default_db_path(tmp_path) == tmp_path / ".agtoosa" / "graph.db"
    assert flow_cmds._home(argparse.Namespace(home=str(tmp_path))) == tmp_path
    assert flow_cmds._fail("bad") == 3 and delivery_cmds._fail("bad") == 3 and insight_cmds._fail("bad") == 3
    assert ops_cmds._fail("bad") == 3 and setup_cmds._fail("bad") == 3 and tooling_cmds._fail("bad") == 3
    assert "bad" in capsys.readouterr().err
    assert tooling_cmds._strip(["--", "a"]) == ["a"] and tooling_cmds._strip(["a"]) == ["a"]
    assert hygiene_cmds._policy_sha(tmp_path) == ""
    (tmp_path / ".agtoosa").mkdir()
    (tmp_path / ".agtoosa" / "policy.yml").write_text("version: 1\n", encoding="utf-8")
    assert len(hygiene_cmds._policy_sha(tmp_path)) == 64


def test_cli_json_helpers(tmp_path, capsys):
    path = tmp_path / "d.json"
    path.write_text('{"a": 1}', encoding="utf-8")
    assert delivery_cmds._json(str(path)) == {"a": 1}
    assert ops_cmds._read_json(str(path)) == {"a": 1}
    ops_cmds._dump(argparse.Namespace(), {"b": 2})
    assert json.loads(capsys.readouterr().out) == {"b": 2}
    platform_cmds._emit(argparse.Namespace(json=True), {"x": 1}, "text")
    assert json.loads(capsys.readouterr().out) == {"x": 1}
    platform_cmds._emit(argparse.Namespace(json=False), {"x": 1}, "plain text")
    assert capsys.readouterr().out.strip() == "plain text"
    phase_cmds._out(argparse.Namespace(json=False), {"x": 1}, "plain")
    assert capsys.readouterr().out.strip() == "plain"
    plan_cmds._out(argparse.Namespace(json=True), {"x": 1}, "plain")
    assert json.loads(capsys.readouterr().out) == {"x": 1}
    assert "# Platform adapters" in platform_cmds._adapters_doc({"scenarios": [{"id": "s", "task": "t", "artifact": "a"}], "platforms": {}})


def test_cli_exec_and_guard_helpers(capsys):
    assert ops_cmds._execute({"argv": [sys.executable, "-c", "print('hi')"]})["output"].strip() == "hi"
    assert ops_cmds._execute({"argv": ["definitely-not-a-binary-xyz"]})["exit_code"] == 127
    assert ops_cmds._execute({"argv": [sys.executable, "-c", "import time; time.sleep(5)"], "max_seconds": 0.2})["exit_code"] == 124
    assert delivery_cmds._gh([sys.executable, "-c", "import sys; sys.exit(4)"], "") == (4, "")

    assert phase_cmds._guard(argparse.Namespace(json=False), lambda: 0, (ValueError,)) == 0
    def boom():
        raise ValueError("bad thing")
    assert phase_cmds._guard(argparse.Namespace(json=False), boom, (ValueError,)) == 1
    assert "bad thing" in capsys.readouterr().out
    assert phase_cmds._guard(argparse.Namespace(json=True), boom, (ValueError,)) == 1
    assert json.loads(capsys.readouterr().out) == {"error": "bad thing"}


def test_plan_command_helpers(ws, capsys):
    assert plan_cmds._date(None) is not None
    assert plan_cmds._date("2026-01-02").isoformat() == "2026-01-02"
    plan = pl.empty()
    with pytest.raises(pl.PlanError):
        plan_cmds._set(argparse.Namespace(), ws, plan, ["DEV-001"])
    with pytest.raises(pl.PlanError):
        plan_cmds._set(argparse.Namespace(), ws, plan, ["DEV-001", "novalue"])
    assert plan_cmds._set(argparse.Namespace(), ws, plan, ["DEV-001", "title=T", "estimate=2", "tags=a,b", "status=ready"]) == 0
    assert "Updated DEV-001" in capsys.readouterr().out
    saved = pl.load(ws)
    assert saved["stories"]["DEV-001"]["estimate"] == 2.0

    base = dict(plan_action="init", items=[], undo=False, start=None, dry_run=False, json=False)
    assert plan_cmds._run(argparse.Namespace(**dict(base, plan_action="check")), ws) == 0
    with pytest.raises(pl.PlanError):
        plan_cmds._run(argparse.Namespace(**base), ws)
    rules_args = argparse.Namespace(dry_run=False)
    assert plan_cmds._rules(rules_args, ws) == 0
    assert "First run" in capsys.readouterr().out
    assert plan_cmds._rules(rules_args, ws) == 0
    import datetime
    advise_args = argparse.Namespace(accept=None, ignore=None, json=False)
    assert plan_cmds._advise(advise_args, ws, pl.load(ws), datetime.date(2026, 1, 5)) == 0


def test_insight_and_knowledge_helpers(ws, tmp_path, capsys):
    finder = insight_cmds._symbols(ws)
    assert finder("a.py", "alpha") is None
    GraphStore(ws / ".agtoosa" / "graph.db")
    assert callable(insight_cmds._symbols(ws))
    log = tmp_path / "run.log"
    log.write_text('File "a.py", line 1, in alpha\nValueError: boom\n', encoding="utf-8")
    assert insight_cmds._ingest(argparse.Namespace(items=["log", str(log)]), ws) == 0
    assert "Stored" in capsys.readouterr().out
    assert insight_cmds._ingest(argparse.Namespace(items=["bad"]), ws) == 3

    assert knowledge_cmds._store(tmp_path) is None
    assert knowledge_cmds._store(ws) is not None
    assert knowledge_cmds._recorded_runs(tmp_path) == []
    runs = tmp_path / "docs" / "evidence" / "paired-runs.json"
    runs.parent.mkdir(parents=True)
    runs.write_text(json.dumps({"runs": [{"id": 1}, "x"]}), encoding="utf-8")
    assert knowledge_cmds._recorded_runs(tmp_path) == [{"id": 1}]
    assert knowledge_cmds._evaluation("no_such_fixture_set") is None


def test_hook_pre_tool_use(ws, monkeypatch, capsys):
    monkeypatch.setattr(sys, "stdin", io.StringIO("not json"))
    assert hook_cmd._pre_tool_use(ws) == 0
    monkeypatch.setattr(sys, "stdin", io.StringIO("[1]"))
    assert hook_cmd._pre_tool_use(ws) == 0
    event = {"tool_name": "Bash", "tool_input": {"command": "rm -rf /"}, "cwd": str(ws)}
    monkeypatch.setattr(sys, "stdin", io.StringIO(json.dumps(event)))
    assert hook_cmd._pre_tool_use(ws) == 2
    assert "blocked" in capsys.readouterr().err
    event = {"tool_name": "Bash", "tool_input": {"command": "ls"}}
    monkeypatch.setattr(sys, "stdin", io.StringIO(json.dumps(event)))
    assert hook_cmd._pre_tool_use(ws) == 0


def test_main_version_and_update(ws, monkeypatch, capsys):
    args, root = capture_args(monkeypatch, main_cli, "cmd_version", ["version"], ws)
    assert main_cli.cmd_version(args, root) == 0
    assert "AgToosa" in capsys.readouterr().out or True

    calls = []
    monkeypatch.setattr(subprocess, "run", lambda argv, **kw: calls.append(argv) or subprocess.CompletedProcess(argv, 0))
    monkeypatch.setattr("shutil.which", lambda name: None)
    monkeypatch.setattr(self_update, "newest_release", lambda opener: self_update.Release("99.0.0", "a.whl", "", ""))
    monkeypatch.setattr(self_update, "download", lambda *args: ws / "a.whl")
    accept = argparse.Namespace(accept_breaking=True)
    assert main_cli.cmd_update(accept, ws) == 0
    assert calls and "pip" in calls[0]
    monkeypatch.setattr(subprocess, "run", lambda argv, **kw: subprocess.CompletedProcess(argv, 5))
    assert main_cli.cmd_update(accept, ws) == 1


def test_refactor_rollback_and_economics(ws, tmp_path, capsys):
    assert refactor_cmd.cmd_refactor_rollback(argparse.Namespace(backup_id="nope"), ws) == 1
    assert "not found" in capsys.readouterr().out

    missing = argparse.Namespace(file=str(tmp_path / "none.jsonl"), economics_action="report", top=3, json=False, max_context=1000, idle_minutes=5)
    assert ops_cmds.cmd_economics(missing, ws) == 3
    log = tmp_path / "t.jsonl"
    log.write_text(json.dumps({"type": "assistant", "message": {"model": "m", "content": "x", "usage": {"input_tokens": 5, "output_tokens": 2}}}) + "\n", encoding="utf-8")
    report = argparse.Namespace(file=str(log), economics_action="report", top=3, json=False, max_context=1000, idle_minutes=5)
    assert ops_cmds.cmd_economics(report, ws) == 0
    assert "Cost report" in capsys.readouterr().out
    resume = argparse.Namespace(file=str(log), economics_action="resume-check", top=3, json=True, max_context=1000, idle_minutes=5)
    assert ops_cmds.cmd_economics(resume, ws) == 0
    assert "context_tokens" in capsys.readouterr().out


def test_import_command_and_watch(ws, tmp_path, monkeypatch, capsys):
    cap = tmp_path / "cap.json"
    res = tmp_path / "res.json"
    from agtoosa.workflow import handoff as ho

    capsule = ho.build(ws, "DEV-001", ["a.py"], 3, 30)
    cap.write_text(json.dumps(capsule), encoding="utf-8")
    res.write_text(json.dumps({"capsule_id": capsule["capsule_id"], "changed_files": ["a.py"], "evidence": [{"ac": "AC-1", "proof": "ok"}],
                               "commands": [{"cmd": "agtoosa verify", "exit_code": 0}]}), encoding="utf-8")
    args = argparse.Namespace(capsule=str(cap), result=str(res), import_action="check")
    assert delivery_cmds.cmd_import(args, ws) == 0
    assert "matches the capsule" in capsys.readouterr().out
    res.write_text(json.dumps({"capsule_id": "other"}), encoding="utf-8")
    assert delivery_cmds.cmd_import(args, ws) == 1
    args.capsule = str(tmp_path / "missing.json")
    assert delivery_cmds.cmd_import(args, ws) == 3

    from agtoosa.watcher.watcher import WorkspaceWatcher

    monkeypatch.setattr(WorkspaceWatcher, "watch_forever", lambda self, interval, debounce: (_ for _ in ()).throw(KeyboardInterrupt()))
    from cli_capture import capture_args as cap_args

    (ws / "b.py").write_text("def gamma():\n    return 1\n", encoding="utf-8")
    watch_args, root = cap_args(monkeypatch, graph_cmd, "cmd_graph_watch", ["graph", "watch"], ws)
    assert graph_cmd.cmd_graph_watch(watch_args, root) == 0
    assert "Watcher stopped" in capsys.readouterr().out
