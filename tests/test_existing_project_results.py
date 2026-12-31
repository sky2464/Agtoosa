"""Onboarding a project that already has specs, older hooks and older skills (DEV-379)."""

import json
import subprocess
from pathlib import Path
from types import SimpleNamespace

import pytest

from agtoosa.cli import lifecycle_cmd
from agtoosa.cli.main import main
from agtoosa.core.story_ids import story_number, story_order
from agtoosa.parser.doc_parser import MarkdownDocParser
from agtoosa.workflow import doctor, intake, next_router, plan_health, plan_overview, plan_sync, project_layout, release_plan, spec_authoring

SPEC = """# {heading}

> **Status:** In Progress

- **AC-1**: it works

- [x] **Task 1.1**: first
- [ ] **Task 1.2**: second
"""


def _write(root: Path, rel: str, text: str) -> Path:
    path = root / rel
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")
    return path


@pytest.fixture
def project(tmp_path):
    _write(tmp_path, "docs/specs/spec-DEV-005.md", SPEC.format(heading="Spec: DEV-005 — Whole"))
    _write(tmp_path, "docs/specs/spec-DEV-005a.md", SPEC.format(heading="Spec: DEV-005a — First part"))
    _write(tmp_path, "docs/specs/spec-DEV-005b.md", SPEC.format(heading="Spec: DEV-005b — Second part"))
    _write(tmp_path, "docs/specs/spec-DEV-002.md", "# Spec — DEV-002: Readme\n\n- **Status:** Shipped\n")
    _write(tmp_path, "docs/Master-Plan.md", """# Master-Plan

## Active Cycle

| ID | Title | Status | Tasks Done |
|----|-------|--------|------------|
| DEV-005a | First part | Awaiting Manual | 16/20 |
| DEV-009c | Not written yet | Todo | 2/4 |
""")
    return tmp_path


def _story(rel, text, root):
    nodes, _ = MarkdownDocParser().parse(_write(root, rel, text), root)
    return next((n for n in nodes if n.node_type.value == "story"), None)


def test_lettered_stories_are_read_and_sorted():
    # DEV-379 AC-1
    ids = ["DEV-006", "DEV-005b", "DEV-005", "DEV-005a", "DEV-10"]
    assert sorted(ids, key=story_order) == ["DEV-005", "DEV-005a", "DEV-005b", "DEV-006", "DEV-10"]
    assert story_number("DEV-005a") == 5 and story_number("EPIC-1") == 0
    assert plan_sync._extract_ids("needs DEV-005a and DEV-007 to DEV-009") == ["DEV-005a", "DEV-007", "DEV-008", "DEV-009"]
    assert plan_health.expand_ids("DEV-005a") == ["DEV-005a"]
    assert plan_health.expand_ids("DEV-005a, DEV-006") == ["DEV-005a", "DEV-006"]


def test_every_command_finds_a_lettered_story(project, capsys):
    # DEV-379 AC-1
    stories = next_router.load_stories(project)
    assert stories["DEV-005a"].has_spec and stories["DEV-005a"].title == "First part"
    assert set(plan_sync.collect(project)) >= {"DEV-002", "DEV-005", "DEV-005a", "DEV-005b"}
    assert plan_sync.collect(project)["DEV-005a"]["title"] == "First part"
    assert "DEV-005a" in release_plan.stories(project)
    assert spec_authoring.find_spec(project, "DEV-005a").name == "spec-DEV-005a.md"
    assert spec_authoring.next_id(project) == "DEV-010"
    assert main(["-C", str(project), "spec", "DEV-005a"]) == 0
    assert "First part" in capsys.readouterr().out
    assert main(["-C", str(project), "graph", "build"]) == 0
    capsys.readouterr()
    assert main(["-C", str(project), "spec", "all", "--json"]) == 0
    listed = json.loads(capsys.readouterr().out)
    assert [s["story_id"] for s in listed] == ["DEV-002", "DEV-005", "DEV-005a", "DEV-005b"]


def test_next_and_status_agree(project):
    # DEV-379 AC-1
    assert next_router.decide(project, story_id="DEV-005a").phase == "build"
    states = {s["id"]: s["state"] for s in plan_overview.overview(project)["open"]}
    assert states["DEV-005a"] == "in progress"
    assert states["DEV-009c"] == "listed in the older plan layout: Todo, 2/4 tasks done"


@pytest.mark.parametrize("heading", ["Spec — DEV-002: Title", "Spec - DEV-002: Title", "Spec: DEV-002 — Title", "DEV-002: Title"])
def test_older_headings_are_read(tmp_path, heading):
    # DEV-379 AC-2
    story = _story("docs/specs/spec-DEV-002.md", f"# {heading}\n\n- **Status:** Shipped\n", tmp_path)
    assert (story.metadata["story_id"], story.metadata["title"], story.metadata["status"]) == ("DEV-002", "Title", "Shipped")


@pytest.mark.parametrize("rel", ["Docs/legacy/SPEC-FORMAT.md", "docs/legacy/a/b.md", "tests/fixtures/x/spec-DEV-153.md"])
def test_examples_are_not_stories(tmp_path, rel):
    # DEV-379 AC-2
    assert _story(rel, SPEC.format(heading="Spec: DEV-42 — Example"), tmp_path) is None
    assert _story("legacy/docs/spec-DEV-42.md", SPEC.format(heading="Spec: DEV-42 — Real"), tmp_path) is not None


def test_readiness_names_a_spec_it_cannot_read(project):
    # DEV-379 AC-3
    gates = {g["gate"]: g for g in intake.readiness(project)["gates"]}
    assert gates["specs-read"]["ok"]
    _write(project, "docs/specs/spec-DEV-007.md", "# Just some notes\n")
    report = intake.readiness(project)
    gate = next(g for g in report["gates"] if g["gate"] == "specs-read")
    assert not gate["ok"] and "spec-DEV-007.md" in gate["detail"] and not report["ready"]


def test_plan_check_does_not_call_an_empty_plan_valid(tmp_path, capsys):
    # DEV-379 AC-3
    assert main(["-C", str(tmp_path), "plan", "init"]) == 0
    capsys.readouterr()
    main(["-C", str(tmp_path), "plan", "check"])
    out = capsys.readouterr().out
    assert "Nothing was checked" in out and "valid" not in out


def test_ci_review_names_its_findings(capsys):
    # DEV-379 AC-3
    found = [SimpleNamespace(severity="WARNING", category="HOTSPOT", message=f"file {n}") for n in range(12)]
    lifecycle_cmd._print_findings(found + [SimpleNamespace(severity="INFO", category="NOTE", message="quiet")])
    out = capsys.readouterr().out
    assert "HOTSPOT: file 0" in out and "and 2 more" in out and "quiet" not in out


def test_a_docs_folder_tracked_in_another_case_is_reported(tmp_path):
    # DEV-379 AC-4
    def git(*args):
        subprocess.run(["git", "-C", str(tmp_path), *args], check=True, capture_output=True)
    git("init", "-q")
    blob = subprocess.run(["git", "-C", str(tmp_path), "hash-object", "-w", "--stdin"], input=b"x", capture_output=True, check=True).stdout.decode().strip()
    assert project_layout.wrong_case(tmp_path) == []
    for rel in ("Docs/Context/product.md", "Docs/Master-Plan.md"):
        git("update-index", "--add", "--cacheinfo", f"100644,{blob},{rel}")
    assert project_layout.wrong_case(tmp_path) == [("Docs", "docs"), ("docs/Context", "docs/context")]
    check = doctor.check_docs_case(tmp_path)
    assert check["status"] == "warn" and "git mv Docs docs-rename && git mv docs-rename docs" in check["fix"]
    assert not next(g for g in intake.readiness(tmp_path)["gates"] if g["gate"] == "docs-case")["ok"]


def test_onboarding_reports_and_can_restore_what_it_removed(tmp_path, capsys):
    # DEV-379 AC-5
    old = "---\nname: ag-next\n---\n<!-- agtoosa-managed-skill -->\nold\n"
    skill = _write(tmp_path, ".claude/skills/ag-next/SKILL.md", old)
    _write(tmp_path, ".claude/settings.json", json.dumps({"hooks": {"Stop": [
        {"hooks": [{"type": "command", "command": "echo 'AgToosa: Remember to update Docs/Master-Plan.md'"}]}]}}))
    assert main(["-C", str(tmp_path), "onboard", "--no-git-hooks", "--no-graph"]) == 0
    out = capsys.readouterr().out
    assert ".claude/skills/ag-next/SKILL.md (now /ag)" in out and "1 removed" in out and not skill.exists()
    assert "older AgToosa in .claude/settings.json" in out and "agtoosa doctor" in out
    run = out.split("setup transaction recover ")[1].split()[0]
    assert main(["-C", str(tmp_path), "setup", "transaction", "recover", run]) == 0
    assert skill.read_text(encoding="utf-8") == old


def test_a_second_onboarding_reports_no_changes(tmp_path, capsys):
    # DEV-379 AC-5
    args = ["-C", str(tmp_path), "onboard", "--no-git-hooks", "--no-graph", "--json"]
    assert main(args) == 0
    first = json.loads(capsys.readouterr().out)["changes"]
    assert "AGENTS.md" in first["new"] and not first["changed"] and not first["removed"]
    assert main(args) == 0
    second = json.loads(capsys.readouterr().out)["changes"]
    assert (second["new"], second["changed"], second["removed"]) == ([], [], []) and second["unchanged"] > 10


def test_dispatch_presets_are_one_choice(tmp_path, capsys, monkeypatch):
    # DEV-379 AC-5
    monkeypatch.setattr("agtoosa.workflow.onboard.shutil.which", lambda name: f"/bin/{name}" if name in ("claude", "codex") else None)
    base = ["-C", str(tmp_path), "onboard", "--no-git-hooks", "--no-graph"]
    assert main(base) == 0
    out = capsys.readouterr().out
    assert out.count("Dispatch preset:") == 1 and "claude-code, codex found. Pick one" in out
    assert main([*base, "--dispatch-preset", "codex"]) == 0
    assert "written to .agtoosa/dispatch.json" in capsys.readouterr().out
    assert main([*base, "--dispatch-preset", "claude-code"]) == 0
    assert "already exists and was kept" in capsys.readouterr().out


def test_review_does_not_ask_to_index_an_empty_file(tmp_path):
    # DEV-379 AC-3
    from agtoosa.graph.store import GraphStore
    from agtoosa.review.intelligence import ReviewIntelligenceEngine
    _write(tmp_path, "pkg/__init__.py", "")
    _write(tmp_path, "pkg/new.py", "x = 1\n")
    found = ReviewIntelligenceEngine(GraphStore(tmp_path / "graph.db"), tmp_path).check_unlinked_debt(["pkg/__init__.py", "pkg/new.py"])
    assert [f.symbol_or_path for f in found] == ["pkg/new.py"]
