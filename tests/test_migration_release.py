"""The whole 0.1.2 flow on a temporary project shaped like the one that reported the problems."""
import json
import sys
from pathlib import Path

from agtoosa.cli.main import main
from agtoosa.core import evidence
from agtoosa.workflow import legacy_migrate as lm, self_update as su
from test_hook_repair import originals, project
from test_migration_report import commit, git, tree, write

REPO = Path(__file__).resolve().parents[1]


def spec(story, prefix, other):
    return (f"# Spec — {story}: golden answers\n\n> **Status:** Build-ready\n\n## Acceptance Criteria\n\n"
            f"| ID | EARS | Priority |\n|---|---|---|\n| {prefix}-001 | THE SYSTEM SHALL return one | Must |\n"
            f"| {prefix}-002 | THE SYSTEM SHALL return two | Must |\n\nSee {other}-001/002.\n\n## Tasks\n\n"
            f"- [x] 1.1 Build one — _Requirements: {prefix}-001_\n- [ ] 1.2 Build two — _Requirements: {prefix}-001, {prefix}-002_\n")


def dream(root, monkeypatch):
    for name in ("Docs/Context/architecture.md", "Docs/AgToosa_Guide.md", "Docs/archived/spec-DEV-001-old.md"):
        write(root, name, "# Old\n")
    write(root, "Docs/Master-Plan.md", "# Master Plan\n\n| ID | Title | Status |\n|---|---|---|\n"
          "| DEV-005a | golden answers | 🟡 Ready |\n| DEV-005b | golden answers | 🟡 Ready |\n")
    write(root, "Docs/specs/spec-DEV-005a.md", spec("DEV-005a", "TRI-A", "TRI-B"))
    write(root, "Docs/specs/spec-DEV-005b.md", spec("DEV-005b", "TRI-B", "TRI-A"))
    write(root, "tests/test_triage.py", '"""DEV-005a and DEV-005b."""\n\n\ndef test_x():  # TRI-B-002: no field of DEV-005a\n    pass\n')
    write(root, "CHANGELOG.md", "# Changelog\n\n- Golden answers (TRI-B-001, 002)\n")
    write(root, "dream/triage.py", "# TRI-A-001\n")
    write(root, "dream/repos.yml", "repos:\n  - plan: Docs/Master-Plan.md\n")
    write(root, "README.md", "[plan](Docs/Master-Plan.md) [start](Docs/Context/architecture.md)\n")
    write(root, ".gitignore", ".agtoosa/\n")
    project(root, originals(), monkeypatch)
    write(root, ".codex/hooks.json", json.dumps({"hooks": {"Stop": [{"hooks": [{"type": "command", "command": "echo AgToosa"}]}]}}))
    commit(root)


def next_step(capsys):
    capsys.readouterr()
    assert main(["next", "dry"]) == 0
    return capsys.readouterr().out


def test_the_whole_flow(tmp_path, monkeypatch, capsys):  # DEV-398 AC-5
    dream(tmp_path, monkeypatch)
    monkeypatch.chdir(tmp_path)
    monkeypatch.setattr(su, "newest_release", lambda opener: su.Release("0.1.2", "a.whl", "", "digest"))
    before, index = tree(tmp_path), git(tmp_path, "ls-files", "-s")
    if (tmp_path / "docs").exists():  # a case-sensitive system cannot find the specs before the rename
        step = next_step(capsys)
        assert "DEV-005a" in step and "1 task(s) open" in step and "Task 2" in step
        evidence.run(tmp_path, "DEV-005a", "TRI-A-001", f'"{sys.executable}" -c "pass"')
    assert su.run(tmp_path, "0.1.2", check=True) == 0 and main(["migrate", "legacy"]) == 0
    output = capsys.readouterr().out
    assert "dream/repos.yml:2 Docs/Master-Plan.md" in output and ".codex/hooks.json" in output and "blocked" not in output
    assert tree(tmp_path) == before and git(tmp_path, "ls-files", "-s") == index
    assert su.run(tmp_path, "0.1.2") == 0
    names = git(tmp_path, "ls-files").decode().splitlines()
    assert "docs/context/architecture.md" in names and not any(name.startswith("Docs/") for name in names)
    after = tree(tmp_path)
    assert after["docs/specs/spec-DEV-005a.md"] == before["Docs/specs/spec-DEV-005a.md"]  # IDs stay
    assert after["dream/repos.yml"] == before["dream/repos.yml"] and b"AgToosa" not in after[".claude/settings.json"]
    step = next_step(capsys)
    assert "DEV-005a" in step and "1 task(s) open" in step and "Task 2" in step
    mid, = lm.list_migrations(tmp_path)
    assert lm.apply(tmp_path)["id"] is None and lm.list_migrations(tmp_path) == [mid]
    lm.revert(tmp_path, mid)
    assert tree(tmp_path) == before and git(tmp_path, "ls-files", "-s") == index


def test_the_same_project_with_converted_ids(tmp_path, monkeypatch, capsys):  # DEV-398 AC-5
    dream(tmp_path, monkeypatch)
    monkeypatch.chdir(tmp_path)
    before = tree(tmp_path)
    assert main(["migrate", "legacy", "--convert-ids", "--apply"]) == 0
    assert "dream/triage.py:1 TRI-A-001" in capsys.readouterr().out
    after = tree(tmp_path)
    left = [name for name, data in after.items() if b"TRI-" in data]
    assert left == ["dream/triage.py"] and b"# DEV-005b AC-2: no field of DEV-005a" in after["tests/test_triage.py"]
    step = next_step(capsys)
    assert "DEV-005a" in step and "1 task(s) open" in step and "Task 2" in step
    mid, = lm.list_migrations(tmp_path)
    lm.revert(tmp_path, mid)
    assert tree(tmp_path) == before


def test_notes_for_0_1_1_users():  # DEV-398 AC-6
    notes = (REPO / "CHANGELOG.md").read_text(encoding="utf-8").split("## 0.1.2", 1)[1].split("\n## ", 1)[0]
    for text in ((REPO / "README.md").read_text(encoding="utf-8"), notes):
        assert text.index("agtoosa update --no-migrate") < text.rindex("agtoosa migrate legacy")
