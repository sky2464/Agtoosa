"""Direct proofs for workflow helpers: interchange, investigation, budgets, legacy migration, status, maintainer, router (DEV-272)."""

import json
import os
from pathlib import Path
from unittest import mock

import pytest

from agtoosa.workflow import (
    interchange, investigation, lean_budget, legacy_migrate, live_status, maintainer, next_router, official_packs, overrides, plan_advice,
)
from agtoosa.workflow.interchange import InterchangeError
from agtoosa.workflow.investigation import Answer, Citation
from agtoosa.workflow.legacy_migrate import MigrateError
from agtoosa.workflow.maintainer import MaintainerError
from agtoosa.workflow.next_router import Decision, Story
from agtoosa.workflow.overrides import OverrideError


def test_interchange_helpers(tmp_path):
    assert issubclass(InterchangeError, ValueError)
    assert interchange.slug("Hello, World!") == "hello-world"
    assert interchange.slug("!!!") == "story"
    assert interchange._box(True) == "x" and interchange._box(False) == " "
    tasks = interchange._tasks("- [x] T1 first\n- [ ] 1.2 second\n- [ ] plain\nnot a task")
    assert [(t["text"], t["done"]) for t in tasks] == [("first", True), ("second", False), ("plain", False)]
    assert interchange.read_dir(tmp_path) == {}
    (tmp_path / "a.md").write_text("A", encoding="utf-8")
    (tmp_path / "b.txt").write_text("B", encoding="utf-8")
    assert interchange.read_dir(tmp_path) == {"a.md": "A"}


def test_investigation_answer_rendering():
    cite = Citation("node:1", "a.py", 3, "abc")
    assert cite.render() == "a.py:3 [node:1 @ abc]"
    assert Citation("node:2", "b.py", None, "abc").render().startswith("b.py [")
    ans = Answer("why?", "answered", "because", citations=[cite], paths=[{"from": "a", "edge": "calls", "to": "b", "provenance": "resolved"}],
                 uncertainty=["maybe"])
    data = ans.as_dict()
    assert data["question"] == "why?" and data["citations"][0]["path"] == "a.py"
    text = investigation.render(ans)
    assert "Directed paths:" in text and "Uncertainty:" in text and "a.py:3" in text
    assert investigation.is_impact_question("What will this change impact?") is True
    assert investigation.is_impact_question("hello") is False


def test_lean_budget_helpers(tmp_path):
    assert lean_budget.tokens("abcde") == 2
    assert lean_budget.budgets(tmp_path) == lean_budget.DEFAULTS
    cfg = tmp_path / lean_budget.CONFIG
    cfg.parent.mkdir(parents=True)
    cfg.write_text('{"slice": 10}', encoding="utf-8")
    assert lean_budget.budgets(tmp_path)["slice"] == 10
    cfg.write_text("{bad", encoding="utf-8")
    assert lean_budget.budgets(tmp_path) == lean_budget.DEFAULTS
    assert lean_budget._fit("short", 100) == "short"
    cut = lean_budget._fit("x" * 400, 10)
    assert cut.endswith("[cut to fit the budget]\n") and len(cut) < 400


def test_legacy_migrate_detection_and_manifests(tmp_path):
    assert issubclass(MigrateError, ValueError)
    assert legacy_migrate.detect(tmp_path) == {"legacy_docs": None, "legacy_commands": [], "is_legacy": False}
    docs = tmp_path / "Docs"
    (docs / "archived").mkdir(parents=True)
    assert legacy_migrate._legacy_docs_dir(tmp_path) == docs
    command = tmp_path / ".claude" / "commands" / "agtoosa-plan.md"
    command.parent.mkdir(parents=True)
    command.write_text("x", encoding="utf-8")
    skipped = tmp_path / ".claude" / "legacy-agtoosa" / "agtoosa-old.md"
    skipped.parent.mkdir(parents=True)
    skipped.write_text("x", encoding="utf-8")
    assert legacy_migrate._legacy_command_files(tmp_path) == [command]
    found = legacy_migrate.detect(tmp_path)
    assert found["is_legacy"] and found["legacy_docs"] == "Docs"

    a, b = tmp_path / "a.txt", tmp_path / "b.txt"
    a.write_text("same", encoding="utf-8")
    b.write_text("same", encoding="utf-8")
    assert legacy_migrate._sha(a) == legacy_migrate._sha(b)
    assert legacy_migrate._same_file(a, a) is True
    assert legacy_migrate._same_file(a, b) is False
    assert legacy_migrate._same_file(a, tmp_path / "missing") is False

    legacy_migrate._assert_inside(tmp_path, a)
    with pytest.raises(MigrateError):
        legacy_migrate._assert_inside(tmp_path, tmp_path.parent)

    snap = legacy_migrate._snapshot(tmp_path)
    assert "a.txt" in snap and snap["a.txt"] == legacy_migrate._sha(a)

    assert legacy_migrate.list_migrations(tmp_path) == []
    with pytest.raises(MigrateError):
        legacy_migrate._manifest(tmp_path, "m1")
    manifest = tmp_path / legacy_migrate.MIGRATIONS / "m1" / "manifest.json"
    manifest.parent.mkdir(parents=True)
    manifest.write_text('{"id": "m1"}', encoding="utf-8")
    assert legacy_migrate.list_migrations(tmp_path) == ["m1"]
    assert legacy_migrate._manifest(tmp_path, "m1") == {"id": "m1"}


def test_legacy_migrate_docs_target(tmp_path):
    src = tmp_path / "Docs" / "archived" / "spec-DEV-001-x.md"
    src.parent.mkdir(parents=True)
    src.write_text("x", encoding="utf-8")
    dest = lambda fallback: "fallback/" + fallback  # noqa: E731
    target = legacy_migrate._docs_target(Path("archived/spec-DEV-001-x.md"), tmp_path, src, dest)
    assert target.endswith("docs/specs/spec-DEV-001-x.md")
    other = legacy_migrate._docs_target(Path("archived/notes/a.md"), tmp_path, src, dest)
    assert other.endswith("docs/legacy/archived/notes/a.md")


def test_live_status_webhook(tmp_path):
    data = {"state": "building", "updated": "now"}
    live_status._webhook(tmp_path, data)  # no config: silently returns
    cfg = tmp_path / live_status.CONFIG
    cfg.parent.mkdir(parents=True)
    cfg.write_text("http://insecure.example", encoding="utf-8")
    with mock.patch("urllib.request.urlopen") as opened:
        live_status._webhook(tmp_path, data)
        opened.assert_not_called()
        cfg.write_text("https://hooks.example/x", encoding="utf-8")
        live_status._webhook(tmp_path, data)
        opened.assert_called_once()


def test_maintainer_helpers(tmp_path):
    assert issubclass(MaintainerError, ValueError)
    assert len(maintainer.fingerprint("r", "Title  Here")) == 16
    assert maintainer.fingerprint("r", "title here") == maintainer.fingerprint("r", "Title  Here")
    with pytest.raises(MaintainerError):
        maintainer.load_manifest(tmp_path)
    assert maintainer.load_state(tmp_path) == {"version": 1, "rotation": 0, "repos": {}}
    state = tmp_path / maintainer.STATE
    state.parent.mkdir(parents=True)
    state.write_text("{bad", encoding="utf-8")
    with pytest.raises(MaintainerError):
        maintainer.load_state(tmp_path)
    state.write_text('{"version": 1, "rotation": 2, "repos": {}}', encoding="utf-8")
    assert maintainer.load_state(tmp_path)["rotation"] == 2
    (tmp_path / maintainer.MANIFEST).write_text("version: 99\n", encoding="utf-8")
    with pytest.raises(MaintainerError):
        maintainer.load_manifest(tmp_path)


def test_next_router_story_and_decision_models():
    story = Story("DEV-001", "T", status="✅ Done", tasks=[{"name": "a", "completed": True}, {"name": "b", "completed": False}])
    assert story.done_status is True and story.in_progress is True and len(story.open_tasks) == 1
    decision = Decision("build", "why", story, ["build", "DEV-001"])
    assert decision.to_dict()["command"] == ["agtoosa", "build", "DEV-001"]
    assert Decision("plan", "r").to_dict()["story"] is None
    assert next_router._number("DEV-042") == 42 and next_router._number("none") == 0

    a = Story("DEV-002", "a", tasks=[{"name": "x", "completed": False}])
    b = Story("DEV-001", "b", queue_rank=1)
    done = Story("DEV-003", "c", status="done")
    order = next_router.backlog({s.id: s for s in (a, b, done)})
    assert [s.id for s in order] == ["DEV-001", "DEV-002"]
    assert next_router._sort_key(b)[:2] == (1, 0)

    class FakeStore:
        def get_metadata(self, key):
            return {"last_review_verdict": "FAIL", "last_review_findings_count": "3"}[key]

    assert next_router._review_state(None) == {}
    assert next_router._review_state(FakeStore()) == {"verdict": "FAIL", "findings": 3}
    assert next_router._review_state(object()) == {}


def test_next_router_loads_stories_and_queue(tmp_path):
    specs = tmp_path / "docs" / "specs"
    specs.mkdir(parents=True)
    (specs / "spec-DEV-010-demo.md").write_text(
        "# DEV-010: Demo\n\n> **Status:** Planned\n\n## 2. Acceptance Criteria\n\n- **AC-1**: it works\n\n## 3. Tasks\n\n- [ ] **Task 1.1**: do it\n",
        encoding="utf-8",
    )
    (tmp_path / "docs" / "Master-Plan.md").write_text(
        "# Plan\n\n## Next Development Queue\n\n### Wave 2\n\n| 1 | DEV-010 | Demo |\n", encoding="utf-8")
    stories = next_router.load_stories(tmp_path)
    assert "DEV-010" in stories
    story = stories["DEV-010"]
    assert story.wave == 2 and story.queue_rank == 1
    stories2 = {"DEV-010": Story("DEV-010", "Demo")}
    next_router._apply_queue(tmp_path, stories2)
    assert stories2["DEV-010"].queue_rank == 1
    next_router._apply_queue(tmp_path / "nowhere", stories2)


def test_official_packs_overrides_and_plan_advice(tmp_path):
    skill = official_packs._skill("demo", "A demo", ["rule one", "rule two"])
    assert "demo/SKILL.md" in skill and "- rule one" in skill["demo/SKILL.md"]
    pack = official_packs._pack("demo", "A demo", ["r"])
    assert pack["name"] == "demo" and pack["kind"] == "extension" and "demo/SKILL.md" in pack["files"]

    assert issubclass(OverrideError, ValueError)
    assert overrides._today().year >= 2026
    assert len(overrides._id("rule", "scope")) == 10
    assert overrides.approved(tmp_path) == []
    overrides._log(tmp_path, {"a": 1})
    overrides._log(tmp_path, {"b": 2})
    assert len((tmp_path / overrides.LOG).read_text(encoding="utf-8").splitlines()) == 2
    path = tmp_path / overrides.APPROVED
    path.write_text("{bad", encoding="utf-8")
    with pytest.raises(OverrideError):
        overrides.approved(tmp_path)
    path.write_text('[{"id": "x"}]', encoding="utf-8")
    assert overrides.approved(tmp_path) == [{"id": "x"}]

    item = plan_advice._item("gap", "DEV-001", "text", "ev")
    assert item["kind"] == "gap" and len(item["id"]) == 10
    assert plan_advice.decisions(tmp_path) == {}
    dec = tmp_path / plan_advice.DECISIONS
    dec.parent.mkdir(parents=True, exist_ok=True)
    dec.write_text('{"a": "accepted"}', encoding="utf-8")
    assert plan_advice.decisions(tmp_path) == {"a": "accepted"}
    dec.write_text("{bad", encoding="utf-8")
    assert plan_advice.decisions(tmp_path) == {}
