from dataclasses import replace
from unittest.mock import Mock

import pytest

from agtoosa.benchmark.analyzer import RegressionAnalyzer
from agtoosa.benchmark.baseline import BenchmarkBaselineStore
from agtoosa.benchmark.models import BenchmarkResult


RESULT = BenchmarkResult("work", "work", "lib.py", 10, 1, 2, 3, 1.5, 1, 4, 500)


def test_invalid_inputs_cannot_pass_or_be_saved(tmp_path):
    # DEV-367 AC-2
    analyzer = RegressionAnalyzer(workspace_root=tmp_path)
    for value in (float("nan"), float("inf"), -1, float("-inf")):
        with pytest.raises(ValueError, match="threshold"):
            analyzer.analyze([RESULT], threshold_pct=value)
    for value in (float("nan"), float("inf"), 0, -1, None, True, "2"):
        bad = replace(RESULT, p95_ms=value)
        assert not bad.is_valid
        assert analyzer.baseline_store.save_with_counts([bad])["saved_count"] == 0
        report = analyzer.analyze([RESULT], baseline_override={"work": {"p50_ms": 1, "p95_ms": value}})
        assert report.verdict != "PASSED" and not report.comparisons
    assert not replace(RESULT, p50_ms=3).is_valid
    assert not replace(RESULT, avg_ms=float("nan")).is_valid
    for row in ([], {"p95_ms": 2}, {"p50_ms": 2, "p95_ms": 1}, {"p50_ms": 1, "p95_ms": 2, "iterations": 0}):
        assert not analyzer.analyze([RESULT], baseline_override={"work": row}).comparisons
    tiny = {"work": {"p50_ms": 0.00001, "p95_ms": 0.00002}}
    assert analyzer.analyze([RESULT], baseline_override=tiny).regressions_count == 1


def test_estimates_are_not_measured_percentiles(tmp_path):
    # DEV-367 AC-2
    store = BenchmarkBaselineStore(tmp_path)
    graph = Mock()
    graph.get_all_telemetry.return_value = {"work": {"avg_duration_ms": 1, "call_count": 5}}
    graph.get_node.return_value = {}
    store.seed_from_telemetry(graph)
    assert store.load_baseline()["work"]["p95_estimated"] is True
    assert not RegressionAnalyzer(workspace_root=tmp_path).analyze([RESULT]).comparisons


def test_empty_baseline_is_not_a_self_comparison(tmp_path):
    # DEV-367 AC-3
    analyzer = RegressionAnalyzer(workspace_root=tmp_path)
    report = analyzer.analyze([RESULT], baseline_override={})
    assert report.verdict == "INCONCLUSIVE"
    assert report.valid_count == 1 and report.to_dict()["compared_count"] == 0
    assert not report.comparisons and "meet runtime" not in report.to_markdown()
