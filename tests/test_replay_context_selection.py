"""Tests for the commit replay used to compare context selection (DEV-286 AC-6)."""

import importlib.util
import json
from pathlib import Path

SCRIPT = Path(__file__).resolve().parent.parent / "scripts" / "replay_context_selection.py"
spec = importlib.util.spec_from_file_location("replay_context_selection", SCRIPT)
replay = importlib.util.module_from_spec(spec)
spec.loader.exec_module(replay)


def quadratic_pagerank(nodes, edges):
    """The ranking as it was written before DEV-286."""
    ids = [n["id"] for n in nodes]
    out = {}
    for e in edges:
        out.setdefault(e["source_id"], []).append(e["target_id"])
    ranks = {i: 1.0 / len(ids) for i in ids}
    for _ in range(20):
        ranks = {i: 0.15 / len(ids) + 0.85 * sum(ranks[o] / len(t) for o, t in out.items() if i in t) for i in ids}
    return ranks


def test_legacy_pagerank_matches_the_original_formula():
    nodes = [{"id": c} for c in "abcde"]
    edges = [{"source_id": s, "target_id": t} for s, t in ("ab", "ab", "ac", "bc", "cd", "da", "db")]
    want = quadratic_pagerank(nodes, edges)
    got = replay.legacy_pagerank(nodes, edges)
    assert all(abs(want[k] - got[k]) < 1e-12 for k in want)


def test_pack_files_reads_both_skeleton_forms_and_ignores_headers():
    text = ("# 🧭 AgToosa Topology Context Pack for Query: 'x.py'\n# Strategy: hybrid | Token Budget: 9\n\n"
            "# agtoosa/a.py\ndef f(...):\n    ...\n\n# agtoosa/b.py (file: b.py)\n# docs/c.md (doc: C)\n")
    assert replay.pack_files(text) == {"agtoosa/a.py", "agtoosa/b.py"}


def test_summary_keeps_splits_apart_and_reports_counts():
    rows = [{"split": "dev", "files": 2, "hits": {"old@1500": 1}},
            {"split": "held_out", "files": 1, "hits": {"old@1500": 1}},
            {"split": "held_out", "files": 3, "hits": {"old@1500": 0}}]
    out = replay.summarize(rows)
    assert out["dev"]["variants"]["old@1500"]["share_of_files"] == 0.5
    held = out["held_out"]
    assert (held["commits"], held["changed_files"]) == (2, 4)
    assert held["variants"]["old@1500"] == {"files_found": 1, "share_of_files": 0.25, "mean_share_per_commit": 0.5}


def test_checked_in_result_covers_enough_commits_and_supports_the_default():
    """DEV-286 AC-6: the new selection is the default because it is not worse at either budget."""
    held = json.loads((SCRIPT.parent.parent / "docs" / "evidence" / "dev-286-replay-result.json").read_text(encoding="utf-8"))["summary"]["held_out"]
    assert held["commits"] >= 30
    for budget in (1500, 6000):
        assert held["variants"][f"new@{budget}"]["share_of_files"] >= held["variants"][f"old@{budget}"]["share_of_files"]
