"""DEV-353: parallel stories merge the Master-Plan and changelog without conflicts."""

import subprocess
from pathlib import Path

import pytest

from agtoosa.cli.main import main
from agtoosa.workflow import plan_merge as pm

HEAD = "# Changelog\n\n## 0.0.7 (planned)\n\n- DEV-346: install hints\n"
PLAN = """# Master Plan

<!-- AGTOOSA_RELEASES_START -->
| Version | Status | Released on | Progress | Stories |
|---|---|---|---|---|
| 0.0.7 | Planned | — | 1 of 3 stories done | DEV-346, DEV-338, DEV-349 |
<!-- AGTOOSA_RELEASES_END -->

## Next Development Queue (reconciled 2026-12-15)

| # | Story | Title | Issue | Spec |
|---|---|---|---|---|
| 1 | DEV-338 | Upkeep | — | [spec](specs/spec-DEV-338-x.md) |
| 2 | DEV-349 | Slash | — | [spec](specs/spec-DEV-349-x.md) |

## Delivered

| Story | Title | Status | Spec |
|---|---|---|---|
| DEV-346 | Install hints | Done | [spec](specs/spec-DEV-346-x.md) |

## Tasks
"""


def ship(plan: str, story: str, title: str) -> str:
    plan = "\n".join(l for l in plan.splitlines() if not l.startswith(f"| ") or f"| {story} | {title} | — |" not in l) + "\n"
    plan = plan.replace("1 of 3", "2 of 3")
    return plan.replace("\n\n## Tasks", f"\n| {story} | {title} | Shipped 2026-12-30 | [spec](archive/specs/spec-{story}-x.md) |\n\n## Tasks")


def test_two_shipped_stories_merge_the_plan_cleanly():
    """DEV-353 AC-1"""
    ours, theirs = ship(PLAN, "DEV-349", "Slash"), ship(PLAN, "DEV-338", "Upkeep")
    text, clean = pm.merge_text(PLAN, ours, theirs, "docs/Master-Plan.md")
    assert clean and "<<<<<<<" not in text
    assert "| DEV-349 | Slash | Shipped" in text and "| DEV-338 | Upkeep | Shipped" in text
    assert "| 3 of 3 stories done |" in text
    assert "| 1 | DEV-338 |" not in text and "| 2 | DEV-349 |" not in text


def test_changelog_entries_from_both_sides_are_kept_once():
    """DEV-353 AC-1"""
    ours, theirs = HEAD + "- DEV-349: slash\n", HEAD + "- DEV-338: upkeep\n"
    text, clean = pm.merge_text(HEAD, ours, theirs, "CHANGELOG.md")
    assert clean and text.count("- DEV-349:") == 1 and text.count("- DEV-338:") == 1
    same, clean = pm.merge_text(HEAD, ours, ours, "CHANGELOG.md")
    assert clean and same == ours


def test_release_rows_join_their_stories_and_count_again():
    """DEV-353 AC-1"""
    ours = PLAN.replace("DEV-346, DEV-338, DEV-349 |", "DEV-346, DEV-338, DEV-349, DEV-350 |").replace("1 of 3", "1 of 4")
    theirs = PLAN.replace("DEV-346, DEV-338, DEV-349 |", "DEV-346, DEV-338, DEV-349, DEV-351 |").replace("1 of 3", "1 of 4")
    text, clean = pm.merge_text(PLAN, ours, theirs, "docs/Master-Plan.md")
    assert clean and "| 1 of 5 stories done | DEV-338, DEV-346, DEV-349, DEV-350, DEV-351 |" in text


@pytest.mark.parametrize("reverse", [False, True])
def test_removal_survives_concurrent_addition(reverse):
    """DEV-371 AC-1"""
    left = PLAN.replace("DEV-346, ", "")
    right = PLAN.replace("DEV-349 |\n", "DEV-349, DEV-350 |\n")
    if reverse:
        left, right = right, left
    text, clean = pm.merge_text(PLAN, left, right, "docs/Master-Plan.md")
    assert clean and "| 0 of 3 stories done | DEV-338, DEV-349, DEV-350 |" in text


def test_disjoint_removals_can_empty_a_release():
    """DEV-371 AC-1"""
    text, clean = pm.merge_text(PLAN, PLAN.replace("DEV-346, ", ""),
                                PLAN.replace(", DEV-338, DEV-349", ""), "docs/Master-Plan.md")
    assert clean and "| 0.0.7 | Planned | — | — | — |" in text


def test_different_prose_is_still_a_conflict():
    """DEV-353 AC-2"""
    base = "# Changelog\n\nIntro.\n"
    text, clean = pm.merge_text(base, "# Changelog\n\nIntro A.\n", "# Changelog\n\nIntro B.\n", "CHANGELOG.md")
    assert not clean and "<<<<<<<" in text and "Intro A." in text and "Intro B." in text


def git(root: Path, *args: str) -> str:
    return subprocess.run(["git", "-C", str(root), *args], check=True, capture_output=True, text=True).stdout


@pytest.fixture
def repo(tmp_path):
    git(tmp_path, "init", "-q", "-b", "main")
    git(tmp_path, "config", "user.email", "t@example.com")
    git(tmp_path, "config", "user.name", "t")
    (tmp_path / "docs").mkdir()
    (tmp_path / "docs" / "Master-Plan.md").write_text(PLAN, encoding="utf-8")
    (tmp_path / "CHANGELOG.md").write_text(HEAD, encoding="utf-8")
    git(tmp_path, "add", "-A")
    git(tmp_path, "commit", "-qm", "base")
    return tmp_path


def test_install_then_git_merge_has_no_conflict(repo, capsys, monkeypatch):
    """DEV-353 AC-3"""
    assert main(["-C", str(repo), "merge-driver", "install"]) == 0
    attrs = (repo / ".gitattributes").read_text(encoding="utf-8")
    assert "docs/Master-Plan.md merge=agtoosa-plan" in attrs and "CHANGELOG.md merge=agtoosa-plan" in attrs
    assert main(["-C", str(repo), "merge-driver", "install"]) == 0
    assert (repo / ".gitattributes").read_text(encoding="utf-8") == attrs  # installing twice changes nothing
    # git calls the driver by name; point it at this interpreter so the test does not need agtoosa on PATH
    import sys
    cmd = f'"{sys.executable}" -m agtoosa merge-driver run %O %A %B %P'
    git(repo, "config", "merge.agtoosa-plan.driver", cmd)
    monkeypatch.setenv("PYTHONPATH", str(Path(__file__).resolve().parents[1]))
    git(repo, "add", "-A")
    git(repo, "commit", "-qm", "driver")
    git(repo, "checkout", "-qb", "a")
    (repo / "docs" / "Master-Plan.md").write_text(ship(PLAN, "DEV-349", "Slash"), encoding="utf-8")
    (repo / "CHANGELOG.md").write_text(HEAD + "- DEV-349: slash\n", encoding="utf-8")
    git(repo, "commit", "-qam", "a")
    git(repo, "checkout", "-q", "main")
    (repo / "docs" / "Master-Plan.md").write_text(ship(PLAN, "DEV-338", "Upkeep"), encoding="utf-8")
    (repo / "CHANGELOG.md").write_text(HEAD + "- DEV-338: upkeep\n", encoding="utf-8")
    git(repo, "commit", "-qam", "b")
    git(repo, "merge", "-q", "--no-edit", "a")
    merged = (repo / "docs" / "Master-Plan.md").read_text(encoding="utf-8")
    assert "| 3 of 3 stories done |" in merged and "<<<<<<<" not in merged
    assert "- DEV-349:" in (repo / "CHANGELOG.md").read_text(encoding="utf-8")


def test_run_needs_three_files(capsys):
    """DEV-353 AC-2"""
    assert main(["merge-driver", "run", "only-one"]) == 2
    assert "needs the base" in capsys.readouterr().out


def test_an_old_or_missing_agtoosa_falls_back_to_git_markers(repo, tmp_path_factory):
    """DEV-353 AC-2"""
    fake = tmp_path_factory.mktemp("bin") / "agtoosa"
    fake.write_text("#!/bin/sh\nexit 2\n", encoding="utf-8")
    fake.chmod(0o755)
    git(repo, "config", "merge.agtoosa-plan.driver", pm.DRIVER_COMMAND.replace("agtoosa merge-driver", f"{fake} merge-driver"))
    (repo / ".gitattributes").write_text("CHANGELOG.md merge=agtoosa-plan\n", encoding="utf-8")
    git(repo, "add", "-A")
    git(repo, "commit", "-qm", "attrs")
    git(repo, "checkout", "-qb", "a")
    (repo / "CHANGELOG.md").write_text(HEAD + "- DEV-349: slash\n", encoding="utf-8")
    git(repo, "commit", "-qam", "a")
    git(repo, "checkout", "-q", "main")
    (repo / "CHANGELOG.md").write_text(HEAD + "- DEV-338: upkeep\n", encoding="utf-8")
    git(repo, "commit", "-qam", "b")
    done = subprocess.run(["git", "-C", str(repo), "merge", "-q", "--no-edit", "a"], capture_output=True, text=True)
    text = (repo / "CHANGELOG.md").read_text(encoding="utf-8")
    assert done.returncode != 0 and "<<<<<<<" in text and "DEV-349" in text and "DEV-338" in text


def test_the_workflow_takes_main_into_open_pull_requests_with_the_driver():
    """DEV-353 AC-4"""
    flow = (Path(__file__).resolve().parents[1] / ".github" / "workflows" / "agtoosa-pr-heal.yml").read_text(encoding="utf-8")
    assert "branches: [main]" in flow and "contents: write" in flow
    assert "merge.agtoosa-plan.driver" in flow and "merge-driver run %O %A %B %P" in flow
    assert "isCrossRepository | not" in flow  # never pushes to forks
    assert "git merge --abort" in flow and "needs a person" in flow
