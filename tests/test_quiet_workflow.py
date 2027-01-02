"""The entry instructions keep Agtoosa quiet and honest (DEV-414)."""

from pathlib import Path

from agtoosa.cli import progress as pg
from agtoosa.workflow import workflow_skills as ws

REPO = Path(__file__).resolve().parents[1]


def entry() -> str:
    return next(w for w in ws.WORKFLOWS if w.name == "ag").body


def test_a_routine_edit_is_reported_without_administration():
    # DEV-414 AC-3
    body = entry()
    assert "what changed and what was checked, in at most three short lines" in body
    assert "no command names, story administration or internal terms unless asked" in body and "`guided`" in body
    said = pg.outcome([{"kind": "changed", "name": "dark mode"}, {"kind": "check", "name": "page tests", "state": "passed",
                                                                   "command": "agtoosa review"}])
    assert said == "Changed: dark mode.\nChecked: page tests passed."
    installed = (REPO / ".claude/skills/ag/SKILL.md").read_text(encoding="utf-8")
    assert "## How to talk" in installed


def test_blockers_show_at_once_and_a_queued_release_is_not_delivered():
    # DEV-414 AC-4
    said = pg.outcome([{"kind": "release", "name": "version 1.2", "state": "queued"},
                       {"kind": "decision", "name": "your yes to push"}])
    assert "queued, not published yet" in said and "Needs you: your yes to push." in said
    assert "Show a blocker" in entry() and "A queued release is not delivered" in entry()
