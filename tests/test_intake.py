"""Project intake: init, goal and readiness (DEV-226)."""

import json
from pathlib import Path

from agtoosa.cli.main import main
from agtoosa.workflow import intake

ANSWERS = {"goal": "Ship a thing", "users": "me", "proof": "it runs", "workflow": "test then review",
           "stack": "Python 3.11", "epics": ["First epic"]}


def snapshot(root: Path):
    return {str(p.relative_to(root)): p.read_bytes() for p in root.rglob("*") if p.is_file() and ".agtoosa" not in p.parts}


def test_greenfield_run_populates_context_files(tmp_path):
    res = intake.init(tmp_path, ANSWERS)
    assert res["mode"] == "greenfield"
    assert set(res["created"]) == {"docs/context/product.md", "docs/context/tech-stack.md",
                                   "docs/context/workflow.md", "docs/Master-Plan.md"}
    for name in intake.CONTEXT_FILES:
        assert intake.placeholders(tmp_path / "docs/context" / name) == []
    assert "EPIC-001**: First epic" in (tmp_path / "docs/Master-Plan.md").read_text(encoding="utf-8")
    assert (tmp_path / "docs/specs").is_dir()


def test_nested_entry_point_is_portable_in_facts_and_context(tmp_path):
    # DEV-351 AC-1
    rel = "sample app/src/main.py"
    entry = tmp_path / rel
    entry.parent.mkdir(parents=True)
    entry.write_text("print('hello')\n", encoding="utf-8")
    assert intake.detect(tmp_path).entry_points == [rel]
    first = intake.init(tmp_path, {**ANSWERS, "stack": None})
    assert "docs/context/tech-stack.md" in first["created"]
    assert rel in (tmp_path / "docs/context/tech-stack.md").read_text(encoding="utf-8")
    assert intake.init(tmp_path, ANSWERS)["kept"] == first["created"]


def test_brownfield_run_prefills_the_stack(tmp_path):
    (tmp_path / "main.py").write_text("print(1)\n", encoding="utf-8")
    (tmp_path / "pyproject.toml").write_text('[project]\ndependencies = ["fastapi>=0.1"]\n', encoding="utf-8")
    res = intake.init(tmp_path, {**ANSWERS, "stack": None})
    assert res["mode"] == "brownfield"
    stack = (tmp_path / "docs/context/tech-stack.md").read_text(encoding="utf-8")
    assert "Python" in stack and "fastapi" in stack and "main.py" in stack
    assert intake.placeholders(tmp_path / "docs/context/tech-stack.md") == []


def test_second_run_changes_nothing_and_keeps_edits(tmp_path):
    intake.init(tmp_path, ANSWERS)
    product = tmp_path / "docs/context/product.md"
    product.write_text("# Mine\n", encoding="utf-8")
    before = snapshot(tmp_path)
    res = intake.init(tmp_path, {**ANSWERS, "goal": "Different"})
    assert res["created"] == []
    assert snapshot(tmp_path) == before


def test_existing_master_plan_is_never_touched(tmp_path):
    (tmp_path / "docs").mkdir()
    (tmp_path / "docs/Master-Plan.md").write_text("# Kept\n", encoding="utf-8")
    intake.init(tmp_path, ANSWERS)
    assert (tmp_path / "docs/Master-Plan.md").read_text(encoding="utf-8") == "# Kept\n"


def test_placeholder_detection(tmp_path):
    p = tmp_path / "a.md"
    p.write_text("[TODO: x] {{name}} <PROJECT NAME> TBD\n", encoding="utf-8")
    assert len(intake.placeholders(p)) == 4
    p.write_text("A list [1], a generic List<str>, an <em>tag</em> and a todo app.\n", encoding="utf-8")
    assert intake.placeholders(p) == []


def test_readiness_lists_each_failed_gate_with_a_fix(tmp_path):
    report = intake.readiness(tmp_path)
    assert not report["ready"]
    failed = {g["gate"]: g["fix"] for g in report["gates"] if not g["ok"]}
    assert {"context:product.md", "epic", "specs-dir", "guardrails", "graph"} <= set(failed)
    assert all(failed.values())
    intake.init(tmp_path, {"epics": []})
    failed = {g["gate"] for g in intake.readiness(tmp_path)["gates"] if not g["ok"]}
    assert "context:product.md" in failed and "epic" in failed


def test_readiness_passes_once_every_gate_is_met(tmp_path, capsys):
    (tmp_path / "main.py").write_text("print(1)\n", encoding="utf-8")
    intake.init(tmp_path, ANSWERS)
    (tmp_path / "AGENTS.md").write_text("<!-- AGTOOSA_AGENT_RULES_START -->\n<!-- AGTOOSA_AGENT_RULES_END -->\n", encoding="utf-8")
    assert main(["-C", str(tmp_path), "graph", "build"]) == 0
    capsys.readouterr()
    assert main(["-C", str(tmp_path), "status", "readiness", "--json"]) == 0
    assert json.loads(capsys.readouterr().out)["ready"]
    (tmp_path / "main.py").write_text("print(2)\n", encoding="utf-8")
    gates = {g["gate"]: g for g in intake.readiness(tmp_path)["gates"]}
    assert not gates["graph"]["ok"] and "stale" in gates["graph"]["detail"]


def test_goal_contracts_are_written_once(tmp_path, capsys):
    args = ["-C", str(tmp_path), "goal", "story", "DEV-012", "--outcome", "o", "--proof", "p", "--json"]
    assert main(args) == 0
    assert json.loads(capsys.readouterr().out)["created"] == ["docs/goals/DEV-012.md"]
    assert main(args) == 0
    assert json.loads(capsys.readouterr().out)["created"] == []
    assert main(["-C", str(tmp_path), "goal", "story", "../x", "--outcome", "o", "--proof", "p"]) == 1
    assert not (tmp_path / "x.md").exists()


def test_cli_init_without_a_terminal_uses_placeholders(tmp_path, capsys):
    assert main(["-C", str(tmp_path), "init", "--no-input", "--json"]) == 0
    assert "docs/context/product.md" in json.loads(capsys.readouterr().out)["created"]
    assert intake.placeholders(tmp_path / "docs/context/product.md")
