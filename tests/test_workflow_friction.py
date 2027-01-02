import itertools

import pytest

from agtoosa.benchmark import workflow_friction as wf


def pair(tmp_path, name):
    samples = []
    for managed in (False, True):
        root = tmp_path / str(managed)
        root.mkdir()
        samples.append(wf.run_once(root, name, managed))
    return samples


@pytest.mark.parametrize("name, writes", [("copy", 1), ("recovery", 2)])
def test_each_pair_records_what_happened_and_missing_metrics_stay_missing(tmp_path, name, writes):
    # DEV-418 AC-1 AC-5
    direct, managed = pair(tmp_path, name)
    assert direct["revision"] == managed["revision"] and direct["result"] == managed["result"]
    for sample in (direct, managed):
        assert sample["passed"] and sample["tokens"] is None and sample["prompts"] == 1 and sample["writes"] == writes
        assert set(sample["phases"]) == {"orchestration", "edit", "tests"} and sample["first_result"] is not None
        assert sample["tool_calls"] > 0 and sample["added_files"] == 0
    assert managed["graph_refreshes"] == 1 and managed["duplicate_checks"] == 0 and managed["questions"] == 0


@pytest.mark.parametrize("name", ["feature", "shared contract", "migration"])
def test_larger_changes_are_planned_before_any_write(tmp_path, name):
    # DEV-418 AC-5
    direct, managed = pair(tmp_path, name)
    assert direct["passed"] and managed["passed"]
    if managed["questions"]:
        assert managed["writes"] == 0 and managed["prompts"] == 2 and managed["first_result"] is None
    else:
        assert managed["result"] == direct["result"]


def sample(level, seconds, managed=True):
    return {"scenario": "s", "managed": managed, "level": level, "total": seconds, "first_result": None, "passed": True,
            "phases": {"orchestration": seconds}}


def test_medians_are_shown_against_targets_and_critical_has_none():
    # DEV-418 AC-2
    row = wf.summarize([sample("quick", s) for s in (9, 1, 2, 3)])[0]
    assert row["overhead"] == {"median": 2.5, "p95": 9} and row["target_seconds"] == 5 and row["within_target"]
    assert row["cold_total"] == 9 and row["warm_total"]["median"] == 2 and row["first_result"] is None
    assert [wf.TARGET_SECONDS[n] for n in ("quick", "standard", "advanced")] == [5, 15, 30]
    critical = wf.summarize([sample("critical", 1)])[0]
    assert critical["target_seconds"] is None and critical["within_target"] is None


def test_the_handoff_wait_is_kept_apart_from_runner_time():
    # DEV-418 AC-5
    assert wf.handoff_timing(600, 31, 3) == {"terminal_wait": 3, "runner_queue": 600, "compilation": 31}


def test_a_controlled_clock_times_phases_separately(tmp_path):
    # DEV-418 AC-1
    ticks = itertools.count()
    found = wf.run_once(tmp_path, "migration", True, clock=lambda: next(ticks))
    assert found["level"] == "advanced" and found["questions"] == 1 and found["writes"] == 0
    assert found["phases"]["edit"] == 0 and found["phases"]["orchestration"] == 2 and found["passed"]
