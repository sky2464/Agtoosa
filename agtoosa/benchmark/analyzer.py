"""Statistical Performance Regression Analyzer (DEV-032 / Stage 32).

Evaluates active micro-benchmark outcomes against historical baselines,
calculates p50 and p95 latency shift percentages, and enforces SLA thresholds.
"""

from __future__ import annotations
from datetime import datetime, timezone
import math
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

from agtoosa.graph.store import GraphStore
from agtoosa.benchmark.models import BenchmarkResult, RegressionComparison, BenchmarkReport
from agtoosa.benchmark.baseline import BenchmarkBaselineStore, usable_baseline
from agtoosa.benchmark.models import positive_number


class RegressionAnalyzer:
    """Detects latency and throughput regressions against baseline thresholds."""

    def __init__(
        self,
        store: Optional[GraphStore] = None,
        workspace_root: Optional[Path] = None,
        baseline_store: Optional[BenchmarkBaselineStore] = None
    ):
        self.store = store
        self.workspace_root = (workspace_root or Path.cwd()).resolve()
        self.baseline_store = baseline_store or BenchmarkBaselineStore(self.workspace_root)

    @staticmethod
    def validate_threshold(value: float) -> None:
        if not positive_number(value) and not (type(value) in (int, float) and value == 0):
            raise ValueError("threshold must be finite and non-negative")

    def analyze(
        self,
        current_results: List[BenchmarkResult],
        threshold_pct: float = 10.0,
        baseline_override: Optional[Dict[str, Dict[str, Any]]] = None
    ) -> BenchmarkReport:
        """Compare current benchmark results against baseline performance.

        Args:
            current_results: Benchmark measurements for the active run.
            threshold_pct: Percentage increase in latency before flagging a regression (e.g. 10.0 = +10%).
            baseline_override: Optional explicit baseline mapping to compare against.

        Returns:
            BenchmarkReport with detailed comparisons and regression verdicts.
        """
        self.validate_threshold(threshold_pct)
        valid = [r for r in current_results if r.is_valid]
        failed = sum(r.status in ("failed", "completed") and not r.is_valid for r in current_results)
        unsupported = sum(r.status == "unsupported" for r in current_results)
        skipped = len(current_results) - len(valid) - failed - unsupported
        baseline = baseline_override if baseline_override is not None else self.baseline_store.load_baseline()

        comparisons: List[RegressionComparison] = []
        regressions_count = 0

        for cur in valid:
            base_info = baseline.get(cur.node_id) if isinstance(baseline, dict) else None
            if not usable_baseline(base_info) or base_info.get("node_id", cur.node_id) != cur.node_id:
                continue

            base_p95 = float(base_info["p95_ms"])
            base_p50 = float(base_info["p50_ms"])
            diff_ms = cur.p95_ms - base_p95

            # Compute percentage delta
            delta_pct = (diff_ms / base_p95) * 100.0
            if not math.isfinite(delta_pct):
                continue

            # Determine verdict and severity
            if delta_pct > threshold_pct:
                verdict = "REGRESSION"
                severity = "CRITICAL"
                regressions_count += 1
                details = f"Latency p95 regressed by +{delta_pct:.1f}% (+{diff_ms:.2f}ms)"
            elif delta_pct > (threshold_pct * 0.5):
                verdict = "WARNING"
                severity = "WARNING"
                details = f"Latency p95 increased by +{delta_pct:.1f}% (+{diff_ms:.2f}ms)"
            elif delta_pct < -threshold_pct:
                verdict = "IMPROVED"
                severity = "INFO"
                details = f"Latency p95 improved by {delta_pct:.1f}% ({diff_ms:.2f}ms)"
            else:
                verdict = "PASSED"
                severity = "INFO"
                details = f"Latency change within SLA (+{delta_pct:.1f}%)"

            comparisons.append(
                RegressionComparison(
                    node_id=cur.node_id,
                    name=cur.name,
                    path=cur.path,
                    baseline_p95_ms=base_p95,
                    current_p95_ms=cur.p95_ms,
                    baseline_p50_ms=base_p50,
                    current_p50_ms=cur.p50_ms,
                    delta_pct=delta_pct,
                    diff_ms=diff_ms,
                    verdict=verdict,
                    severity=severity,
                    details=details
                )
            )

        if failed:
            overall_verdict = "FAILED"
        elif not comparisons:
            overall_verdict = "INCONCLUSIVE"
        elif regressions_count:
            overall_verdict = "REGRESSION_DETECTED"
        else:
            overall_verdict = "PASSED"

        compared = {c.node_id for c in comparisons}
        return BenchmarkReport(
            verdict=overall_verdict,
            total_benchmarked=len(current_results),
            failed_count=failed,
            unsupported_count=unsupported,
            skipped_count=skipped,
            unpaired_count=len(valid) - len(comparisons),
            unmatched={r.node_id: "no_measured_baseline" for r in valid if r.node_id not in compared},
            regressions_count=regressions_count,
            threshold_pct=threshold_pct,
            comparisons=comparisons,
            timestamp=datetime.now(timezone.utc).isoformat()
        )
