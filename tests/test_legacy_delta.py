"""Legacy acceptance-criteria dispositions for DEV-180 to DEV-196 (DEV-265)."""

import json
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
FIXTURE = json.loads((ROOT / "tests" / "fixtures" / "legacy_acceptance_criteria.json").read_text(encoding="utf-8"))


def _spec(story: str) -> str:
    return next((ROOT / "docs" / "specs").glob(f"spec-{story}-*.md")).read_text(encoding="utf-8")


def _delta_rows(text: str):
    section = text.split("## 6. Legacy delta", 1)[1]
    rows = {}
    for line in section.splitlines():
        match = re.match(r"\| (AC-\d+) \| (restored|waived) \| (.+) \|", line)
        if match:
            rows[match.group(1)] = (match.group(2), match.group(3).strip())
    return rows


def test_every_legacy_criterion_has_a_disposition():
    for story, items in FIXTURE.items():
        text = _spec(story)
        assert "## 6. Legacy delta" in text
        rows = _delta_rows(text)
        assert {item["legacy_ac"] for item in items} <= set(rows)


def test_restored_criteria_exist_as_ac_items_and_are_referenced_by_tasks():
    for story in FIXTURE:
        text = _spec(story)
        rows = _delta_rows(text)
        ac_ids = set(re.findall(r"^- \*\*(AC-\d+)\*\*:", text, re.M))
        task_text = "\n".join(re.findall(r"^- \[[xX ]\] \*\*Task [\d.]+\*\*:.*$", text, re.M))
        for legacy_ac, (disposition, reason) in rows.items():
            if disposition == "restored":
                match = re.search(r"AC-\d+", reason)
                assert match, f"{story} {legacy_ac} has no restored AC id"
                new_ac = match.group(0)
                assert new_ac in ac_ids, f"{story} {legacy_ac} -> {new_ac} missing"
                assert new_ac in task_text, f"{story} {new_ac} is not referenced by a task"
            else:
                assert reason, f"{story} {legacy_ac} has no waiver reason"


def test_dev_193_records_one_notes_location():
    text = _spec("DEV-193")
    assert "docs/notes" in text and "Notes location decision" in text
    assert ".agtoosa/" not in text


def test_restored_criteria_use_current_slash_command_names():
    for story in FIXTURE:
        assert "/agtoosa-" not in _spec(story)


def test_spec_quality_gates_have_no_must_fix_for_reconciled_specs():
    from agtoosa.workflow import spec_quality as sq

    root = ROOT
    for n in range(180, 197):
        story = f"DEV-{n}"
        assert not [c for c in sq.checklist(root, story) if c["severity"] == "must-fix" and not c["pass"]]
        assert not [i for i in sq.clarify(root, story) if i["severity"] == "must-fix"]
        assert not [i for i in sq.analyze(root, story) if i["severity"] == "must-fix"]
