"""Task measurement records and feedback for the context re-ranker (DEV-289 AC-6)."""

import json
import subprocess
import sys
from pathlib import Path

from agtoosa.core.context_compiler import rerank_by_feedback
from agtoosa.workflow import build_loop as bl
from agtoosa.workflow import run_metrics as rm


def test_record_task_stores_timing_tokens_changed_files_and_pack_hit_share(tmp_path):
    rec = rm.record_task(
        tmp_path, "DEV-990", "Task 1.1", duration_seconds=12.5, model_tokens=800,
        changed_files=["pkg/a.py", "pkg/b.py", "tests/test_a.py"],
        pack_files=["pkg/a.py", "tests/test_a.py", "pkg/other.py"],
        commit="abc1234", source="dispatch", read_after=["pkg/a.py"],
    )
    assert rec["story"] == "DEV-990" and rec["task"] == "Task 1.1" and rec["commit"] == "abc1234"
    assert rec["at"].endswith("Z")
    assert rec["duration_seconds"] == 12.5 and rec["model_tokens"] == 800
    assert rec["changed_files"] == ["pkg/a.py", "pkg/b.py", "tests/test_a.py"]
    assert rec["pack_hit_share"] == 0.6667  # 2 of 3 changed files were in the pack
    assert rec["edited_outside"] == ["pkg/b.py"]
    stored = [json.loads(line) for line in (tmp_path / rm.STORE).read_text(encoding="utf-8").splitlines()]
    assert stored == [rec]


def test_unreadable_values_are_unknown_never_zero(tmp_path):
    rec = rm.record_task(tmp_path, "DEV-990", "Task 1.2", duration_seconds=None, model_tokens="not-a-number",
                         changed_files=None, pack_files=None, commit=None)
    assert rec["duration_seconds"] is None
    assert rec["model_tokens"] is None
    assert rec["changed_files"] is None
    assert rec["pack_hit_share"] is None
    assert rec["commit"] is None
    assert rm.display(rec["pack_hit_share"]) == "unknown"
    assert rm.display(0.5, "%") == "50.0%"

    empty = rm.record_task(tmp_path, "DEV-990", "Task 1.3", changed_files=[], pack_files=[])
    assert empty["pack_hit_share"] is None  # no changed files means the share is undefined, not zero

    known_none_pack = rm.record_task(tmp_path, "DEV-990", "Task 1.4", changed_files=["a.py"], pack_files=None)
    assert known_none_pack["pack_hit_share"] is None
    assert known_none_pack["edited_outside"] is None
    assert known_none_pack["model_tokens"] is None and known_none_pack["duration_seconds"] is None


def test_pack_files_come_from_pack_citations_and_feed_the_reranker(tmp_path):
    pack = ("# Agtoosa Context Pack: DEV-990\n"
            "> Source Spec: `docs/specs/x.md` [src: docs/specs/x.md:L1 @abc | why: requested target]\n"
            "- **parse** [src: pkg/a.py:L12-L20 @abc | why: covers terms]\n"
            "- **other** [src: pkg/b.py:L1 @abc | why: covers terms]\n")
    assert rm.pack_files_from_pack(pack) == ["docs/specs/x.md", "pkg/a.py", "pkg/b.py"]
    assert rm.pack_files_from_pack(None) is None
    rm.record_task(tmp_path, "DEV-990", "Task 1.1", changed_files=["pkg/missed.py"], pack_files=["pkg/a.py"],
                   model_tokens=10, duration_seconds=1.0)
    feedback = rm.feedback(tmp_path)
    assert feedback == [{"read_after": [], "edited_outside": ["pkg/missed.py"]}]
    assert rerank_by_feedback(["pkg/a.py", "pkg/missed.py"], feedback)[0] == "pkg/missed.py"


def test_damaged_metric_line_is_skipped(tmp_path):
    path = tmp_path / rm.STORE
    path.parent.mkdir(parents=True)
    path.write_text("{broken\n" + json.dumps({"story": "DEV-1"}) + "\n", encoding="utf-8")
    rows = rm.load(tmp_path)
    assert rows == [{"story": "DEV-1"}]
    assert rm.feedback(tmp_path) == [{"read_after": [], "edited_outside": []}]


def _git(root, *args):
    return subprocess.run(["git", "-C", str(root), *args], capture_output=True, text=True, check=True).stdout


def test_manual_task_completion_records_measured_and_unknown_values(tmp_path):
    from agtoosa.workflow import spec_authoring as sa

    _git(tmp_path, "init", "-q")
    _git(tmp_path, "config", "user.email", "t@example.com")
    _git(tmp_path, "config", "user.name", "t")
    story = sa.create(tmp_path, "Measure", goal="g", proof="p", criteria=["a"], tasks=["write a"])["story"]
    sa.approve(tmp_path, story, "Navid")
    _git(tmp_path, "add", "-A")
    _git(tmp_path, "commit", "-qm", "init")
    (tmp_path / "a.py").write_text("x = 1\n", encoding="utf-8")
    _git(tmp_path, "add", "a.py")
    result = bl.complete_task(tmp_path, story, f"{sys.executable} -c \"raise SystemExit(0)\"")
    rows = rm.load(tmp_path)
    assert len(rows) == 1
    row = rows[0]
    assert row["story"] == story and row["task"] == "Task 1.1" and row["commit"] == result["commit"]
    assert row["duration_seconds"] is not None and row["duration_seconds"] >= 0
    assert row["model_tokens"] is None  # a CLI build cannot read model tokens: unknown, not zero
    assert row["changed_files"] == ["a.py"]
    assert row["pack_hit_share"] is None  # no pack was attached: unknown, not zero
