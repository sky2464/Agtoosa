"""A slowdown must repeat before the performance gate fails (DEV-380)."""

from pathlib import Path

import pytest

from agtoosa.benchmark import harness
from agtoosa.benchmark.models import BenchmarkResult
from agtoosa.core.story_ids import story_order

ROOT, BASE = Path("current"), Path("base")


def _result(node_id, ms, status="completed"):
    return BenchmarkResult(node_id=node_id, name=node_id, path="agtoosa/x.py", iterations=50, avg_ms=ms, p50_ms=ms, p95_ms=ms,
                           p99_ms=ms, min_ms=ms, max_ms=ms, throughput_ops_sec=1000.0 / ms, peak_memory_bytes=0, status=status)


@pytest.fixture
def rounds(monkeypatch):
    """Answer each extra round from a script of (current ms, base ms) and log which revision ran when."""
    def start(script, status="completed"):
        calls, seen = [], {ROOT: 0, BASE: 0}

        def run(folder, nodes):
            calls.append((folder, [n["id"] for n in nodes]))
            ms = script[seen[folder]][0 if folder == ROOT else 1]
            seen[folder] += 1
            return [_result(n["id"], ms, status if folder == ROOT else "completed") for n in nodes]
        monkeypatch.setattr(harness, "_run_revision", run)
        return calls
    return start


def _confirm(first, base):
    baseline = {"f": _result("f", base).to_dict()}
    done = harness._confirm_slower(ROOT, BASE, [{"id": "f"}], [_result("f", first)], baseline, 10.0)
    return done[0].p95_ms, baseline["f"]["p95_ms"]


def test_a_slowdown_that_repeats_is_kept(rounds):
    # DEV-380 AC-1
    calls = rounds([(1.2, 1.0)] * harness.CONFIRM_ROUNDS)
    assert _confirm(1.2, 1.0) == (1.2, 1.0)
    assert len(calls) == 2 * harness.CONFIRM_ROUNDS


def test_noise_that_does_not_repeat_is_dropped(rounds):
    # DEV-380 AC-1
    calls = rounds([(1.3, 1.0), (1.05, 1.0)])
    assert _confirm(1.5, 1.0) == (1.05, 1.0)
    assert [folder for folder, _ in calls] == [BASE, ROOT, ROOT, BASE]  # the first runner alternates


def test_a_failed_new_measurement_does_not_clear_a_slowdown(rounds):
    # DEV-380 AC-1
    rounds([(1.0, 1.0)] * harness.CONFIRM_ROUNDS, status="failed")
    assert _confirm(1.5, 1.0) == (1.5, 1.0)


def test_targets_within_the_threshold_are_not_measured_again(rounds):
    # DEV-380 AC-1
    calls = rounds([])
    assert _confirm(1.08, 1.0) == (1.08, 1.0) and calls == []


def test_usual_ids_sort_like_lettered_ones():
    # DEV-380 AC-2
    assert story_order("DEV-007") == (7, "") and story_order("DEV-007a") == (7, "a")
    assert sorted(["DEV-10", "DEV-9b", "DEV-9"], key=story_order) == ["DEV-9", "DEV-9b", "DEV-10"]
