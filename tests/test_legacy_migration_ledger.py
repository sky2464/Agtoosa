"""Legacy id migration ledger coverage and records (DEV-263)."""

import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
LEDGER = (ROOT / "docs" / "legacy-migration-ledger.md").read_text(encoding="utf-8")
PLAN = (ROOT / "docs" / "Master-Plan.md").read_text(encoding="utf-8")
LEGACY_IDS = {f"DEV-{n}" for n in range(157, 225)}


def test_ledger_has_one_row_per_legacy_id():
    rows = [line for line in LEDGER.splitlines() if line.startswith("| DEV-")]
    ids = {line.split("|")[1].strip() for line in rows}
    assert LEGACY_IDS <= ids


def test_knowledge_engine_rows_map_to_new_repo_story_ids():
    section = LEDGER.split("## Knowledge-engine source-story map", 1)[1]
    mapping = {}
    for line in section.splitlines():
        match = re.match(r"\| (DEV-\d+) \| (.+) \|", line)
        if match:
            mapping[match.group(1)] = match.group(2)
    assert set(mapping) == {f"DEV-{n}" for n in range(159, 180)}
    for story_id, sources in mapping.items():
        assert re.search(r"DEV-\d{3}", sources), story_id


def test_legacy_199_has_explicit_status_and_delivered_records_exist():
    row = next(line for line in LEDGER.splitlines() if line.startswith("| DEV-199 |"))
    assert "superseded" in row
    for name in ("spec-DEV-200-hook-guard-layer.md", "spec-DEV-201-workflows-as-on-demand-skills.md",
                 "spec-DEV-220-ag2sa-defect-fixes.md"):
        assert (ROOT / "docs" / "specs" / name).is_file()


def test_master_plan_links_ledger_and_lists_every_legacy_id():
    assert "legacy-migration-ledger.md" in PLAN
    section = PLAN.split("### Legacy id migration ledger", 1)[1]
    assert all(story_id in section for story_id in LEGACY_IDS)
