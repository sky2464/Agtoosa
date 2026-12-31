"""Three-way merge of release destinations."""

import re
import subprocess
import sys
from pathlib import Path

import pytest

from agtoosa.workflow import plan_merge as pm

PLAN = "docs/Master-Plan.md"


def plan(first="DEV-1", second="—", third="—"):
    def progress(ids):
        return "—" if ids == "—" else f"0 of {len(ids.split(', '))} stories done"

    return "".join(
        f"| 1.0.{i} | Planned | — | {progress(ids)} | {ids} |\n"
        for i, ids in enumerate((first, second, third))
    ) + "\n| DEV-1 | Finished | Done |\n"


@pytest.mark.parametrize("reverse", [False, True])
def test_empty_release_and_concurrent_addition(reverse):
    """DEV-371 AC-1"""
    left, right = plan("—"), plan("DEV-1, DEV-2")
    if reverse:
        left, right = right, left
    text, clean = pm.merge_text(plan(), left, right, PLAN)
    assert clean and "| 1.0.0 | Planned | — | 0 of 1 stories done | DEV-2 |" in text


def test_unrelated_prose_conflict_does_not_mask_divergent_moves():
    """DEV-371 AC-2"""
    left = plan("—", "DEV-1") + "local prose\n"
    right = plan("—", "—", "DEV-1") + "incoming prose\n"
    text, clean = pm.merge_text(plan() + "original prose\n", left, right, PLAN)
    assert not clean and left in text and right in text


@pytest.mark.parametrize("row", [
    "", "  ", "|||", "| 1.0.0 | DEV-99 | — |", "| DEV-99 |   | ",
    "| DEV-99 | DEV-1, DEV-2 |   \n", "| DEV-99 | DEV-1, DEV-2  ", "DEV-3", "|| DEV-4 ||",
])
def test_final_column_preserves_release_membership(row):
    # DEV-371 AC-1: equivalence with the original whole-row parser
    cells = [cell.strip() for cell in row.strip().strip("|").split("|")]
    assert pm._story_ids(row) == re.findall(r"DEV-\d+", cells[-1])


def test_two_row_benchmark_matches_legacy_union(monkeypatch):
    """DEV-367 AC-3"""
    ours, theirs = pm.__benchmark_args__["_join_release"]
    parsed = []
    story_ids = pm._story_ids

    def record(row):
        parsed.append(row)
        return story_ids(row)

    monkeypatch.setattr(pm, "_story_ids", record)
    assert pm._join_release(ours, theirs).endswith("| DEV-1, DEV-2, DEV-3, DEV-4 |\n")
    assert parsed == [ours, theirs]


def test_representative_release_merge():
    """DEV-371 AC-1"""
    merged = pm._join_release(
        "| 1.0.0 | Planned | — | 1 of 2 stories done | DEV-2, DEV-3 |",
        "| 1.0.0 | Planned | — | 1 of 3 stories done | DEV-1, DEV-2, DEV-4 |",
        "| 1.0.0 | Planned | — | 1 of 2 stories done | DEV-1, DEV-2 |",
    )
    assert merged.endswith("| DEV-2, DEV-3, DEV-4 |\n")


def test_move_and_independent_additions():
    """DEV-371 AC-2"""
    text, clean = pm.merge_text(plan(), plan("—", "DEV-1"), plan("DEV-1, DEV-2", "DEV-3"), PLAN)
    assert clean and "| 0 of 1 stories done | DEV-2 |" in text
    assert "| 1 of 2 stories done | DEV-1, DEV-3 |" in text


@pytest.mark.parametrize("other", [plan("—", "—", "DEV-1"), plan("—")])
def test_move_vs_different_move_or_removal(other):
    """DEV-371 AC-2"""
    text, clean = pm.merge_text(plan(), plan("—", "DEV-1"), other, PLAN)
    assert not clean and "<<<<<<< ours" in text and ">>>>>>> theirs" in text


def test_disjoint_destinations_without_git_markers():
    """DEV-371 AC-2"""
    base = plan("—")
    left, right = plan("DEV-1"), plan("—", "—", "DEV-1")
    text, clean = pm.merge_text(base, left, right, PLAN)
    assert not clean and left in text and right in text


@pytest.mark.parametrize("conflict", [False, True], ids=["add-and-move", "divergent-moves"])
def test_git_preserves_move_and_recounts(tmp_path, monkeypatch, conflict):
    """DEV-371 AC-3"""
    def git(*args):
        return subprocess.run(["git", *args], cwd=tmp_path, check=True, capture_output=True, text=True).stdout

    monkeypatch.setenv("PYTHONPATH", str(Path(__file__).resolve().parents[1]))
    git("init", "-q", "-b", "main")
    git("config", "user.name", "tester")
    git("config", "user.email", "test@example.com")
    pm.install(tmp_path)
    git("config", "merge.agtoosa-plan.driver", f'"{sys.executable}" -m agtoosa merge-driver run %O %A %B %P')
    path = tmp_path / PLAN
    path.parent.mkdir(exist_ok=True)
    path.write_text(plan(), encoding="utf-8")
    git("add", "-A")
    git("commit", "-qm", "base")
    git("checkout", "-qb", "move")
    path.write_text(plan("—", "DEV-1"), encoding="utf-8")
    git("commit", "-qam", "move")
    git("checkout", "-q", "main")
    other = plan("—", "—", "DEV-1") if conflict else plan("DEV-1, DEV-2")
    path.write_text(other, encoding="utf-8")
    git("commit", "-qam", "independent change")
    if conflict:
        with pytest.raises(subprocess.CalledProcessError) as failure:
            git("merge", "--no-edit", "move")
        assert failure.value.returncode == 1
        assert git("diff", "--name-only", "--diff-filter=U").strip() == PLAN
        marked = path.read_text(encoding="utf-8")
        assert "<<<<<<< ours" in marked and ">>>>>>> theirs" in marked
        assert other in marked and plan("—", "DEV-1") in marked
        return
    git("merge", "--no-edit", "move")
    assert not git("status", "--porcelain")
    merged = path.read_text(encoding="utf-8")
    assert merged.split("\n\n")[0].count("DEV-1") == 1
    assert "| 0 of 1 stories done | DEV-2 |" in merged
    assert "| 1 of 1 stories done | DEV-1 |" in merged
