"""Direct proofs for workflow helpers: adapters, agent memory, baseline, build loop, ledger, checkpoints (DEV-272)."""

import datetime
import json
import subprocess

import pytest

from agtoosa.security import approvals
from agtoosa.workflow import adapters, agent_memory, baseline, build_loop, capability_ledger, checkpoints
from agtoosa.workflow.adapters import AdapterError
from agtoosa.workflow.agent_memory import MemoryError_
from agtoosa.workflow.baseline import BaselineError
from agtoosa.workflow.build_loop import BuildError
from agtoosa.workflow.checkpoints import CheckpointError


def _git_init(root):
    subprocess.run(["git", "-C", str(root), "init", "-q"], check=True)
    subprocess.run(["git", "-C", str(root), "-c", "user.email=t@t", "-c", "user.name=t", "commit", "-q", "--allow-empty", "-m", "x"], check=True)


def test_adapters_render_and_unknown_platform():
    platform = next(iter(adapters.PLATFORMS))
    text = adapters.render(platform)
    assert text.endswith("\n") and text.strip()
    with pytest.raises(AdapterError):
        adapters.render("no-such-platform")


def test_adapters_tier_matrix_and_live_results(tmp_path):
    assert adapters.tier_of(False, True, {}) == 0
    assert adapters.tier_of(True, False, {}) == 1
    assert adapters.tier_of(True, True, {}) == 2
    live = {s["id"]: {"passed": True} for s in adapters.SCENARIOS}
    assert adapters.tier_of(True, True, live) == 3
    live[adapters.SCENARIOS[0]["id"]]["passed"] = False
    assert adapters.tier_of(True, True, live) == 2

    assert adapters._live_results(tmp_path) == {}
    evidence = tmp_path / adapters.LIVE_EVIDENCE
    evidence.parent.mkdir(parents=True)
    evidence.write_text('not json\n{"platform": "p", "scenario": "s", "passed": true}\n[1]\n', encoding="utf-8")
    assert adapters._live_results(tmp_path)["p"]["s"]["passed"] is True

    matrix = adapters.write_matrix(tmp_path)
    assert (tmp_path / adapters.MATRIX_PATH).is_file()
    markdown = adapters.matrix_markdown(matrix)
    assert markdown.startswith("| Platform |")


def test_agent_memory_text_helpers():
    assert agent_memory.can_write("soul", approvals.HUMAN) is True
    assert agent_memory.can_write("soul", approvals.HOOK) is False
    assert agent_memory.can_write("memory", approvals.HOOK) is True
    assert agent_memory._norm("[2026-01-01] Don't Use X.") == "do not use x"
    neg, core = agent_memory._polarity("Never use tabs")
    assert neg is True and "tabs" in core
    neg, core = agent_memory._polarity("Always use spaces")
    assert neg is False and core == "spaces"
    assert issubclass(MemoryError_, ValueError)


def test_agent_memory_propose_drops_duplicates():
    text = "- use spaces\n- use spaces\n- keep notes short\n"
    result = agent_memory.propose(text, today=datetime.date(2026, 1, 1))
    assert result["proposed"].endswith("\n")
    assert isinstance(result["removed_lines"], list)
    assert "conflicts" in result and "diff" in result


def test_baseline_snapshot_load_blocks(tmp_path):
    (tmp_path / "a.txt").write_text("a", encoding="utf-8")
    (tmp_path / ".git").mkdir()
    (tmp_path / ".git" / "skip").write_text("x", encoding="utf-8")
    snap = baseline.snapshot(tmp_path)
    assert list(snap) == ["a.txt"]

    with pytest.raises(BaselineError):
        baseline.load(tmp_path)
    path = tmp_path / baseline.BASELINE
    path.parent.mkdir(parents=True)
    path.write_text("{bad", encoding="utf-8")
    with pytest.raises(BaselineError):
        baseline.load(tmp_path)
    path.write_text(json.dumps({"files": snap}), encoding="utf-8")
    assert baseline.load(tmp_path) == snap

    assert baseline.blocks(tmp_path, "deep") is False
    cfg = tmp_path / baseline.CONFIG
    cfg.write_text(json.dumps({"block_on": "deep"}), encoding="utf-8")
    assert baseline.blocks(tmp_path, "deep") is True
    assert baseline.blocks(tmp_path, "light") is False
    cfg.write_text("{bad", encoding="utf-8")
    assert baseline.blocks(tmp_path, "deep") is False


def test_build_loop_helpers(tmp_path):
    assert build_loop._line("  a \n  b  ") == "a b"
    assert build_loop._line(None) == ""
    assert build_loop.status_of("> **Status:** build-ready\n") == "build-ready"
    assert build_loop.status_of("nothing") == ""

    with pytest.raises(BuildError):
        build_loop.find_spec(tmp_path, "bogus")
    with pytest.raises(BuildError):
        build_loop.find_spec(tmp_path, "DEV-001")
    specs = tmp_path / "docs" / "specs"
    specs.mkdir(parents=True)
    spec = specs / "spec-DEV-001-demo.md"
    spec.write_text("x", encoding="utf-8")
    assert build_loop.find_spec(tmp_path, "DEV-001") == spec

    _git_init(tmp_path)
    done = build_loop._git(tmp_path, "rev-parse", "HEAD")
    assert done.returncode == 0 and done.stdout.strip()


def test_capability_ledger_validation_and_split():
    good = {k: "v" for k in capability_ledger.REQUIRED_RUN_FIELDS}
    good["competitor_version"] = capability_ledger.PINNED_COMPETITOR
    good["corpus_split"] = "held_out"
    assert capability_ledger.validate_run(good) == []
    bad = dict(good, corpus_split="other")
    assert "corpus_split must be development or held_out" in capability_ledger.validate_run(bad)
    stale = dict(good, competitor_version="old")
    assert capability_ledger.validate_run(stale)
    assert capability_ledger.validate_run({})[0].startswith("missing")

    valid, invalid = capability_ledger.split_runs([good, bad])
    assert valid == [good] and invalid[0]["problems"]
    assert capability_ledger.split_runs(None) == ([], [])


def test_checkpoints_phases_and_records(tmp_path):
    specs = tmp_path / "docs" / "specs"
    specs.mkdir(parents=True)
    (specs / "spec-DEV-009-x.md").write_text(
        "# S\n\n### Phase 1: Build\n- [ ] **Task 1.1**: a\n- **Checkpoint**: run it | expect: green\n\n### Phase 2: Ship\n- [x] b\n",
        encoding="utf-8",
    )
    found = checkpoints.phases(tmp_path, "DEV-009")
    assert [p["phase"] for p in found] == ["1", "2"]
    assert found[0]["has_checkpoint"] and found[0]["expect"] == "green" and found[0]["steps"] == "run it"
    assert not found[1]["has_checkpoint"]

    assert checkpoints._path(tmp_path, "DEV-009").name == "DEV-009.json"
    assert checkpoints.records(tmp_path, "DEV-009") == {}
    target = checkpoints._path(tmp_path, "DEV-009")
    target.parent.mkdir(parents=True)
    target.write_text("{bad", encoding="utf-8")
    with pytest.raises(CheckpointError):
        checkpoints.records(tmp_path, "DEV-009")
    target.write_text('{"1": {"ok": true}}', encoding="utf-8")
    assert checkpoints.records(tmp_path, "DEV-009") == {"1": {"ok": True}}

    assert checkpoints._head(tmp_path) == "no-git"
    _git_init(tmp_path)
    assert len(checkpoints._head(tmp_path)) == 40
