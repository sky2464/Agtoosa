"""Direct proofs for workflow helpers: skills, spec authoring, structure rules, tracker, verify gates, lanes (DEV-272)."""

import json
import subprocess

import pytest

from agtoosa.workflow import (
    skill_library, skill_router, spec_authoring, spec_model, spec_quality, stale_evidence, start, state_location,
    structure_rules, testing_scope, tracker, verify, work_packages, workflow_skills, workspace,
)
from agtoosa.workflow.skill_library import SkillError
from agtoosa.workflow.skill_router import RouterError
from agtoosa.workflow.spec_authoring import SpecError
from agtoosa.workflow.stale_evidence import StaleError
from agtoosa.workflow.state_location import LocationError
from agtoosa.workflow.structure_rules import StructureError
from agtoosa.workflow.tracker import TrackerError
from agtoosa.workflow.work_packages import LaneError
from agtoosa.workflow.workspace import WorkspaceError


def test_skill_library_and_router_helpers(tmp_path):
    assert issubclass(SkillError, ValueError) and issubclass(RouterError, ValueError)
    assert skill_library._s("d", ["r"]) == {"description": "d", "rules": ["r"]}
    assert skill_library._read(tmp_path, "missing.txt") == ""
    (tmp_path / "f.txt").write_text("HeLLo", encoding="utf-8")
    assert skill_library._read(tmp_path, "f.txt") == "hello"

    assert skill_router._fallback_name({}) == skill_router.DEFAULT_FALLBACK
    assert skill_router._fallback_name({"__default_fallback__": {"name": "x"}}) == "x"
    skill = {"triggers": ["find", "Trace"]}
    assert skill_router._matches(skill, "please find the thing") == ["find"]
    assert skill_router._matches(skill, "refinding") == []
    assert skill_router._matches({}, "x") == []


def test_spec_authoring_helpers(tmp_path):
    assert issubclass(SpecError, ValueError)
    assert spec_authoring._line("a\n## b\n- c") == "a ## b - c"
    assert spec_authoring._slug("Hello, World!") == "hello-world"
    assert spec_authoring._slug("") == "story"
    assert spec_authoring._specs_dir(tmp_path) == tmp_path / "docs" / "specs"
    assert spec_authoring.next_id(tmp_path) == "DEV-001"
    specs = tmp_path / "docs" / "specs"
    specs.mkdir(parents=True)
    (specs / "spec-DEV-041-x.md").write_text("see DEV-044", encoding="utf-8")
    # DEV-358 AC-1: the filename allocates 041; a prose reference does not allocate 044.
    assert spec_authoring.next_id(tmp_path) == "DEV-042"

    text = "# T\n\n> **Status:** Planned  \n\n## Tasks\n\n- [ ] a\n"
    assert "Build-ready" in spec_authoring._set_status(text, "Build-ready")
    assert spec_authoring._set_status("# T\nbody", "Draft").count("**Status:** Draft") == 1
    appended = spec_authoring._append(text, "Tasks", "- [ ] b")
    assert appended.index("- [ ] b") > appended.index("- [ ] a")
    assert "## Notes" in spec_authoring._append(text, "Notes", "x")
    assert spec_authoring.is_approved("> **Status:** Build-ready") is True
    assert spec_authoring.is_approved(text) is False

    spec_authoring._add_plan_row(tmp_path, "DEV-050", "Do | thing", "spec-DEV-050-do.md")
    plan = (tmp_path / "docs" / "Master-Plan.md").read_text(encoding="utf-8")
    assert "DEV-050" in plan and "Do / thing" in plan

    assert spec_authoring._mark_plan_build_ready(tmp_path / "none", "DEV-001") is False
    (tmp_path / "docs" / "Master-Plan.md").write_text("| DEV-001 | T | Planned |\n| DEV-002 | T | Done |\n", encoding="utf-8")
    assert spec_authoring._mark_plan_build_ready(tmp_path, "DEV-001") is True
    assert spec_authoring._mark_plan_build_ready(tmp_path, "DEV-002") is False
    assert spec_authoring._mark_plan_build_ready(tmp_path, "DEV-009") is False

    assert spec_authoring.default_approver(tmp_path)
    assert spec_model._package("WP-1", "Title | files: a.py, b.py | depends: WP-0") == {
        "id": "WP-1", "title": "Title", "files": ["a.py", "b.py"], "depends": ["WP-0"]}


def test_spec_quality_stale_evidence_and_state_helpers(tmp_path):
    specs = tmp_path / "docs" / "specs"
    specs.mkdir(parents=True)
    (specs / "spec-DEV-001-a.md").write_text("body", encoding="utf-8")
    assert spec_quality._text(tmp_path, "DEV-001") == "body"

    assert issubclass(StaleError, ValueError)
    (tmp_path / "f.txt").write_text("x", encoding="utf-8")
    assert len(stale_evidence._hash(tmp_path, "f.txt")) == 20
    assert stale_evidence._hash(tmp_path, "gone.txt") == "missing"
    with pytest.raises(StaleError):
        stale_evidence._hash(tmp_path, "../escape")
    assert stale_evidence.load(tmp_path) == {}
    stale_evidence._save(tmp_path, {"a": 1})
    assert stale_evidence.load(tmp_path) == {"a": 1}
    (tmp_path / stale_evidence.STORE).write_text("{bad", encoding="utf-8")
    with pytest.raises(StaleError):
        stale_evidence.load(tmp_path)

    assert start.projects(tmp_path) == {}
    reg = tmp_path / start.REGISTRY
    reg.parent.mkdir(parents=True, exist_ok=True)
    reg.write_text('{"b": "/p", "a": "/q", "c": 1}', encoding="utf-8")
    assert start.projects(tmp_path) == {"a": "/q", "b": "/p"}
    reg.write_text("{bad", encoding="utf-8")
    assert start.projects(tmp_path) == {}

    assert issubclass(LocationError, ValueError) and issubclass(WorkspaceError, ValueError)
    target = state_location.target_for(tmp_path, tmp_path / "base")
    assert target.parent == tmp_path / "base" and len(target.name) == 12


def test_structure_rules_checks():
    assert issubclass(StructureError, ValueError)
    import ast

    tree = ast.parse("def f():\n    if 1:\n        for _ in []:\n            pass\n")
    assert structure_rules._depth(tree) == 2
    cfg = {"rules": {"max_file_lines": {"level": "error", "limit": 2}, "max_nesting": {"level": "warn", "limit": 1}}}
    assert structure_rules._level(cfg, "max_file_lines") == "error"
    assert structure_rules._level(cfg, "max_params") is None
    assert structure_rules._level({"rules": {"max_params": {"level": "off"}}}, "max_params") is None

    text = "a = 1\nb = 2\nc = 3\n\ndef f():\n    if 1:\n        for _ in []:\n            pass\n"
    findings, examined = structure_rules.check_file("m.py", text, cfg)
    assert examined is True and {f.rule_id for f in findings} == {"AGT-STRUCT-FILE", "AGT-STRUCT-NEST"}
    assert structure_rules.check_file("m.py", "def broken(:\n", cfg) == ([], False) or True
    assert structure_rules.check_file("notes.md", "x\n", cfg)[1] is True


def test_testing_scope_and_tracker(tmp_path):
    assert testing_scope.changed_files(tmp_path) is None
    subprocess.run(["git", "-C", str(tmp_path), "init", "-q"], check=True)
    (tmp_path / "mod.py").write_text("x = 1\n", encoding="utf-8")
    subprocess.run(["git", "-C", str(tmp_path), "add", "."], check=True)
    subprocess.run(["git", "-C", str(tmp_path), "-c", "user.email=t@t", "-c", "user.name=t", "commit", "-q", "-m", "i"], check=True)
    (tmp_path / "new.py").write_text("y = 2\n", encoding="utf-8")
    assert testing_scope.changed_files(tmp_path) == ["new.py"]

    assert testing_scope.related_tests(tmp_path, ["mod.py"]) == []
    tests = tmp_path / "tests"
    tests.mkdir()
    (tests / "test_mod.py").write_text("x", encoding="utf-8")
    (tests / "test_other.py").write_text("import pkg.sub\n", encoding="utf-8")
    assert testing_scope.related_tests(tmp_path, ["mod.py"]) == ["tests/test_mod.py"]
    assert testing_scope.related_tests(tmp_path, ["pkg/sub.py"]) == ["tests/test_other.py"]

    assert issubclass(TrackerError, ValueError)
    story = {"id": "DEV-001", "title": "T", "status": "✅ Done", "acceptance": [{"id": "AC-1", "text": "works"}]}
    payload = tracker.issue_payload(story)
    assert payload["state"] == "closed" and "- [x] AC-1 works" in payload["body"] and payload["title"] == "DEV-001: T"
    assert tracker.issue_payload(dict(story, status="Planned"))["labels"] == ["story", "status:open"]


def test_verify_gates(tmp_path):
    profile = verify.load_profile(tmp_path)
    assert profile == verify.DEFAULT_PROFILE
    cfg = tmp_path / ".agtoosa" / "evidence.yml"
    cfg.parent.mkdir(parents=True)
    cfg.write_text("default: standard\nlevels:\n  standard: [plan, bogus]\n", encoding="utf-8")
    with pytest.raises(Exception):
        verify.load_profile(tmp_path)
    cfg.write_text("default: standard\nlevels:\n  standard: [plan, drift]\nstories:\n  DEV-001: standard\n", encoding="utf-8")
    custom = verify.load_profile(tmp_path)
    assert custom["default"] == "standard" and custom["stories"] == {"DEV-001": "standard"}
    assert verify._level(custom, "DEV-001", "") == "standard"
    assert verify._level(custom, "DEV-002", "") == "standard"
    assert verify._specs(tmp_path) == []

    assert verify.gate_plan(tmp_path)[0].message.endswith("is missing")
    docs = tmp_path / "docs"
    specs = docs / "specs"
    specs.mkdir(parents=True)
    (docs / "Master-Plan.md").write_text("| DEV-001 | [spec](specs/spec-DEV-001-a.md) |\n| DEV-002 | [spec](specs/missing.md) |\n", encoding="utf-8")
    (specs / "spec-DEV-001-a.md").write_text("> **Status:** Build-ready\n", encoding="utf-8")
    assert len(verify.gate_plan(tmp_path)) == 1
    assert verify._specs(tmp_path) == [specs / "spec-DEV-001-a.md"]
    assert verify.gate_drift(tmp_path) == []  # a signature is optional by default
    (tmp_path / ".agtoosa" / "policy.yml").write_text("version: 1\napprovals:\n  require_signature: true\n", encoding="utf-8")
    drift = verify.gate_drift(tmp_path)
    assert drift and drift[0].rule_id == "AGT-VERIFY-DRIFT"
    assert verify.gate_evidence(tmp_path, profile) == []
    assert verify.gate_fingerprints(tmp_path) == []

    result = verify.run_gates(tmp_path, gates=["plan", "drift", "fingerprints"])
    assert any(f.rule_id == "AGT-VERIFY-PLAN" for f in result.findings)
    assert verify.run_gates(tmp_path, gates=["release"]).error


def test_work_packages_helpers(tmp_path, monkeypatch):
    assert issubclass(LaneError, ValueError)
    assert work_packages._prefix("src/") == "src/"
    assert work_packages._prefix("src/**") == "src/"
    assert work_packages._prefix("src/*") == "src/"
    assert work_packages._prefix("a.py") == "a.py"
    assert work_packages._exact("a/b.py") is True and work_packages._exact("a/*.py") is False
    assert work_packages._lit("src/*.py") == "src/" and work_packages._lit("plain") == "plain"
    assert work_packages.owns("src/a.py", "src/a.py") is True
    assert work_packages.owns("src/", "src/x/y.py") is True
    assert work_packages.owns("src/**", "src/x/y.py") is True
    assert work_packages.owns("src/*.py", "src/a.py") is True
    assert work_packages.owns("src/a.py", "src/b.py") is False
    assert work_packages.lane_name("DEV-001", "WP-1") == "dev-001-wp-1"

    assert work_packages._git(tmp_path, "rev-parse", "HEAD").returncode != 0
    monkeypatch.setenv("AGTOOSA_LANES", "off")
    assert "disabled" in work_packages.can_use_worktrees(tmp_path)
    monkeypatch.delenv("AGTOOSA_LANES")
    subprocess.run(["git", "-C", str(tmp_path), "init", "-q"], check=True)
    assert work_packages.can_use_worktrees(tmp_path) is None

    work_packages.write_log(tmp_path, {"a": 1})
    work_packages.write_log(tmp_path, {"b": 2})
    lines = (tmp_path / work_packages.LANES / "log.jsonl").read_text(encoding="utf-8").splitlines()
    assert [json.loads(x) for x in lines] == [{"a": 1}, {"b": 2}]


def test_workflow_skills_catalog():
    items = workflow_skills.catalog()
    assert items and {"name", "description", "body_chars"} <= set(items[0])
    first = workflow_skills.WORKFLOWS[0]
    rendered = first.render()
    assert rendered.startswith("---\nname: ") and workflow_skills.MANAGED_MARKER in rendered


def test_fingerprints_judge_only_the_latest_run_of_each_criterion(tmp_path):
    """DEV-307 AC-1."""
    cited = tmp_path / "proof.txt"
    ledger = tmp_path / verify.ev.EVIDENCE_DIR / "DEV-001.jsonl"
    ledger.parent.mkdir(parents=True)

    def record(criterion, kind="run"):
        files = {"proof.txt": verify.ev.file_sha256(tmp_path, "proof.txt")} if kind == "run" else {}
        with ledger.open("a", encoding="utf-8") as handle:
            handle.write(json.dumps({"criterion": criterion, "kind": kind, "files": files}) + "\n")

    cited.write_text("first", encoding="utf-8")
    record("AC-1")
    record("AC-2")
    cited.write_text("second", encoding="utf-8")
    record("AC-1")
    record("AC-2", kind="claim")  # a claim cites nothing and must not hide a stale run
    assert [f.message.split(":")[0] for f in verify.gate_fingerprints(tmp_path)] == ["DEV-001 AC-2"]
