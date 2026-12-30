"""Wave-order next selection by remaining dependent chain and cycle fallback (DEV-288 AC-6, AC-7)."""

import json
from pathlib import Path

import pytest

from agtoosa.cli.main import main
from agtoosa.workflow import next_router


def spec(root: Path, sid: str, title: str, status="Planned", criteria=1, tasks=()):
    d = root / "docs" / "specs"
    d.mkdir(parents=True, exist_ok=True)
    lines = [f"# {sid}: {title}", "", f"> **Status:** {status}", "", "## Acceptance Criteria"]
    lines += [f"- **AC-{i}**: criterion {i}" for i in range(1, criteria + 1)]
    lines += ["", "## Tasks"]
    for i, done in enumerate(tasks, 1):
        lines.append(f"- [{'x' if done else ' '}] **Task {i}.1**: step {i}")
    (d / f"spec-{sid}-{title.lower().replace(' ', '-')}.md").write_text("\n".join(lines) + "\n", encoding="utf-8")


def master_plan(root: Path, waves):
    docs = root / "docs"
    docs.mkdir(parents=True, exist_ok=True)
    lines = ["# Master Plan", "", "## Next Development Queue", ""]
    for number, rows in waves:
        lines += [f"### Wave {number}", "", "| # | Story | Title | Issue | Spec |", "|---|---|---|---|---|"]
        lines += [f"| {i} | {sid} | {title} | — | — |" for i, (sid, title) in enumerate(rows, 1)]
        lines.append("")
    (docs / "Master-Plan.md").write_text("\n".join(lines) + "\n", encoding="utf-8")


def plan_json(root: Path, deps, statuses=None):
    statuses = statuses or {}
    path = root / "docs" / "plan" / "plan.json"
    path.parent.mkdir(parents=True, exist_ok=True)
    stories = {sid: {"title": sid, "status": statuses.get(sid, "ready"), "depends_on": list(values)}
               for sid, values in deps.items()}
    path.write_text(json.dumps({"version": 1, "holidays": [], "people": {}, "stories": stories}), encoding="utf-8")


def test_picks_ready_story_with_longest_remaining_dependent_chain(tmp_path):
    spec(tmp_path, "DEV-004", "Four", tasks=[False])
    spec(tmp_path, "DEV-001", "One", tasks=[False])
    spec(tmp_path, "DEV-002", "Two", tasks=[False])
    spec(tmp_path, "DEV-003", "Three", tasks=[False])
    master_plan(tmp_path, [(1, [("DEV-004", "Four"), ("DEV-001", "One"),
                                ("DEV-002", "Two"), ("DEV-003", "Three")])])
    plan_json(tmp_path, {"DEV-001": [], "DEV-002": ["DEV-001"], "DEV-003": ["DEV-002"], "DEV-004": []})
    d = next_router.decide(tmp_path)
    assert d.story.id == "DEV-001"
    assert "longest remaining dependent chain" in d.reason
    assert "DEV-001 -> DEV-002 -> DEV-003" in d.reason
    assert d.phase == "build"


def test_skips_not_ready_story_and_never_changes_wave_order(tmp_path):
    spec(tmp_path, "DEV-002", "Blocked story", tasks=[False])
    spec(tmp_path, "DEV-003", "Ready dependency", tasks=[False])
    master_plan(tmp_path, [(1, [("DEV-002", "Blocked story"), ("DEV-003", "Ready dependency")])])
    plan_json(tmp_path, {"DEV-002": ["DEV-003"], "DEV-003": []})
    master_before = (tmp_path / "docs/Master-Plan.md").read_text(encoding="utf-8")
    assert next_router.decide(tmp_path).story.id == "DEV-003"
    assert (tmp_path / "docs/Master-Plan.md").read_text(encoding="utf-8") == master_before

    spec(tmp_path, "DEV-001", "Earlier wave", tasks=[False])
    spec(tmp_path, "DEV-010", "Later wave one", tasks=[False])
    spec(tmp_path, "DEV-011", "Later wave two", tasks=[False])
    spec(tmp_path, "DEV-012", "Later wave three", tasks=[False])
    master_plan(tmp_path, [(1, [("DEV-001", "Earlier wave")]),
                           (2, [("DEV-010", "Later wave one"), ("DEV-011", "Later wave two"),
                                ("DEV-012", "Later wave three")])])
    plan_json(tmp_path, {"DEV-001": [], "DEV-010": [], "DEV-011": ["DEV-010"], "DEV-012": ["DEV-011"]})
    assert next_router.decide(tmp_path).story.id == "DEV-001"


def test_dependency_cycle_is_reported_and_queue_order_used(tmp_path, capsys):
    spec(tmp_path, "DEV-002", "Second in queue", tasks=[False])
    spec(tmp_path, "DEV-001", "First by id", tasks=[False])
    spec(tmp_path, "DEV-003", "Third", tasks=[False])
    master_plan(tmp_path, [(1, [("DEV-002", "Second in queue"), ("DEV-001", "First by id"),
                                ("DEV-003", "Third")])])
    plan_json(tmp_path, {"DEV-001": ["DEV-002"], "DEV-002": ["DEV-001"], "DEV-003": []})
    d = next_router.decide(tmp_path)
    assert d.story.id == "DEV-002"  # queue order fallback
    assert "cycle" in d.reason.lower()
    assert "DEV-001" in d.reason and "DEV-002" in d.reason
    assert "queue order" in d.reason.lower()
    assert main(["-C", str(tmp_path), "next", "dry"]) == 0
    out = capsys.readouterr().out
    assert "cycle" in out.lower() and "DEV-001" in out and "DEV-002" in out


def test_dependencies_fall_back_to_spec_section_without_plan_file(tmp_path):
    d = tmp_path / "docs" / "specs"
    d.mkdir(parents=True)
    for sid, title, deps in (("DEV-001", "First", "None."), ("DEV-002", "Second", "DEV-001")):
        (d / f"spec-{sid}-{title.lower()}.md").write_text(
            f"# {sid}: {title}\n\n> **Status:** Planned\n\n## Acceptance Criteria\n\n- **AC-1**: works\n\n"
            f"## Tasks\n\n- [ ] **Task 1.1**: step\n\n## 4. Dependencies\n\n- {deps}\n",
            encoding="utf-8")
    master_plan(tmp_path, [(1, [("DEV-002", "Second"), ("DEV-001", "First")])])
    assert next_router.decide(tmp_path).story.id == "DEV-001"
