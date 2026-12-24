"""The checked-in evidence says what the DEV-272 and DEV-275 criteria claim."""

import json
from pathlib import Path

from agtoosa.workflow import evidence_cohort as ec

ROOT = Path(__file__).resolve().parent.parent
EVIDENCE = ROOT / "docs" / "evidence"


def _load(rel):
    return json.loads((EVIDENCE / rel).read_text(encoding="utf-8"))


def _checks():
    return _load("install-checks.json")


def test_delivery_commit_reached_the_80_percent_target():
    """DEV-272 AC-1: the recorded rebuild of the delivery commit shows 100/100 and at least 80%."""
    report = _load("dev-272-delivery-report.json")
    units = report["code_units"]
    assert report["commit"] == "c7cff2a"
    assert report["install_profile"].startswith("core")
    assert (report["grade"], report["score"]) == ("A+", 100)
    assert (report["circular_dependency_chains"], report["disconnected_nodes"]) == (0, 0)
    assert units["verified"] / units["total"] >= 0.80


def test_largest_uncovered_groups_gained_direct_tests():
    """DEV-272 AC-3: each group ended with fewer unverified units than its baseline."""
    groups = _load("dev-272-delivery-report.json")["groups"]
    assert set(groups) == {"agtoosa/workflow", "agtoosa/cli", "agtoosa/parser", "agtoosa/graph", "agtoosa/core"}
    for name, units in groups.items():
        assert units["total"] - units["verified"] < units["unverified_at_baseline"], name


def test_proof_tests_are_never_skipped():
    """DEV-272 AC-4: no file of direct proof tests skips a test."""
    files = sorted((ROOT / "tests").glob("test_verified_*.py"))
    assert files
    for path in files:
        text = path.read_text(encoding="utf-8")
        for marker in ("pytest.skip", "mark.skip", "importorskip", "unittest.skip", "skipTest"):
            assert marker not in text, f"{path.name} uses {marker}"


def test_cohort_is_frozen():
    """DEV-275 AC-1: commits, profiles, corpus hashes, rules, provider, hardware and budgets are recorded."""
    assert ec.validate_cohort(_load("cohort-freeze.json")) == []


def test_paired_runs_record_what_ran_and_what_was_skipped():
    """DEV-275 AC-2: node and edge runs with raw samples; the skipped comparisons are named."""
    runs = _load("paired-runs.json")["runs"]
    assert runs
    for run in runs:
        assert run["agtoosa_result"] and run["competitor_result"]
        assert "no retrieval, answer or citation evaluation" in run["scope"]
    for profile in ("core", "grammars"):
        latency = _load(f"raw/paired-{profile}-67b6bdde.json")["latency"]
        assert {"model_tokens", "cost_usd"} <= set(latency)
        for side in ("agtoosa", "reference"):
            for phase in ("cold_index", "warm_index", "update_index", "query"):
                samples = latency[side][phase]["samples"]
                assert samples and all(s["ms"] > 0 and s["max_rss_bytes"] > 0 for s in samples)


def test_release_ledger_has_no_blockers_and_fails_without_checks():
    """DEV-275 AC-4: a version is assignable only while the recorded checks pass."""
    cohort, runs = _load("cohort-freeze.json"), _load("paired-runs.json")["runs"]
    assert ec.release_ledger(cohort, runs, _checks())["blockers"] == []
    assert ec.release_ledger(cohort, runs, {**_checks(), "core": False})["version_assignable"] is False
