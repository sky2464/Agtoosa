"""Domain models for Continuous Performance Benchmarking (DEV-032 / Stage 32).

Defines telemetry data structures, benchmark measurement results,
regression comparisons, and comprehensive CI benchmark reports.
"""

from __future__ import annotations
from dataclasses import dataclass, field, asdict
from datetime import datetime, timezone
import sys
from typing import Any, Dict, List, Optional


def positive_number(value: Any) -> bool:
    """A finite positive measurement, not a JSON boolean or numeric string."""
    return type(value) in (float, int) and 0 < value <= sys.float_info.max


@dataclass
class BenchmarkResult:
    """Measurement outcome of an individual benchmarked code symbol."""
    node_id: str
    name: str
    path: str
    iterations: int
    p50_ms: float
    p95_ms: float
    p99_ms: float
    avg_ms: float
    min_ms: float
    max_ms: float
    throughput_ops_sec: float
    peak_memory_bytes: int = 0
    status: str = "completed"  # "completed", "skipped", "unsupported", "failed"
    skip_reason: Optional[str] = None
    metadata: Dict[str, Any] = field(default_factory=dict)

    @property
    def is_valid(self) -> bool:
        timings = (self.min_ms, self.p50_ms, self.p95_ms, self.p99_ms, self.max_ms)
        return (
            self.status == "completed" and type(self.iterations) is int and self.iterations > 0
            and all(map(positive_number, timings)) and tuple(sorted(timings)) == timings
            and positive_number(self.avg_ms) and self.min_ms <= self.avg_ms <= self.max_ms
            and positive_number(self.throughput_ops_sec)
            and type(self.peak_memory_bytes) is int and self.peak_memory_bytes >= 0
            and not self.metadata.get("failed_invocations") and not self.metadata.get("warmup_failures")
        )

    def to_dict(self) -> Dict[str, Any]:
        return asdict(self)

    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> BenchmarkResult:
        return cls(**data)


@dataclass
class RegressionComparison:
    """Evaluation of current benchmark performance against historical baseline."""
    node_id: str
    name: str
    path: str
    baseline_p95_ms: float
    current_p95_ms: float
    baseline_p50_ms: float
    current_p50_ms: float
    delta_pct: float
    diff_ms: float
    verdict: str  # "PASSED", "WARNING", "REGRESSION", "IMPROVED"
    severity: str  # "INFO", "WARNING", "CRITICAL"
    details: str = ""

    def to_dict(self) -> Dict[str, Any]:
        return asdict(self)

    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> RegressionComparison:
        return cls(**data)


@dataclass
class BenchmarkReport:
    """Aggregate report evaluating performance across all benchmarked symbols."""
    verdict: str  # "PASSED", "FAILED", "INCONCLUSIVE", "NOT_APPLICABLE", "NOT_MEASURED", "REGRESSION_DETECTED"
    total_benchmarked: int
    regressions_count: int
    threshold_pct: float
    comparisons: List[RegressionComparison] = field(default_factory=list)
    timestamp: str = field(default_factory=lambda: datetime.now(timezone.utc).isoformat())
    duration_sec: float = 0.0
    failed_count: int = 0
    unsupported_count: int = 0
    skipped_count: int = 0
    unpaired_count: int = 0
    base_commit: Optional[str] = None
    unmatched: Dict[str, str] = field(default_factory=dict)
    diagnostic: str = ""

    @property
    def valid_count(self) -> int:
        return len(self.comparisons) + self.unpaired_count

    def to_dict(self) -> Dict[str, Any]:
        return {
            "verdict": self.verdict,
            "total_benchmarked": self.total_benchmarked,
            "valid_count": self.valid_count,
            "compared_count": len(self.comparisons),
            "unpaired_count": self.unpaired_count,
            "base_commit": self.base_commit,
            "unmatched": self.unmatched,
            "diagnostic": self.diagnostic,
            "failed_count": self.failed_count,
            "unsupported_count": self.unsupported_count,
            "skipped_count": self.skipped_count,
            "regressions_count": self.regressions_count,
            "threshold_pct": self.threshold_pct,
            "timestamp": self.timestamp,
            "duration_sec": self.duration_sec,
            "comparisons": [c.to_dict() for c in self.comparisons]
        }

    def to_markdown(self) -> str:
        """Generate a GitHub-compatible markdown summary for CI PR comments."""
        verdict_badge = {
            "PASSED": "✅ **PASSED**",
            "WARNING": "⚠️ **WARNING**",
            "NOT_APPLICABLE": "➖ **NOT APPLICABLE**",
            "NOT_MEASURED": "➖ **NOT MEASURED**",
            "REGRESSION_DETECTED": "🚨 **REGRESSION DETECTED**"
        }.get(self.verdict, self.verdict)

        lines = [
            "## ⚡ Agtoosa Performance Regression Benchmark",
            f"**Verdict**: {verdict_badge} | **Threshold**: +{self.threshold_pct:.1f}% | **Targets**: {self.total_benchmarked}",
            f"Valid: {self.valid_count} | Failed: {self.failed_count} | Unsupported: {self.unsupported_count} | Skipped: {self.skipped_count}",
            f"Compared: {len(self.comparisons)} | Without measured baseline: {self.unpaired_count}",
            "",
            "| Symbol | Path | Baseline p95 | Current p95 | $\\Delta\\%$ | Status |",
            "|---|---|---|---|---|---|"
        ]

        if not self.comparisons:
            lines.append("| _No comparable measurements_ | - | - | - | - | - |")
        else:
            for c in self.comparisons:
                status_icon = {
                    "PASSED": "🟢 Normal",
                    "IMPROVED": "🚀 Faster",
                    "WARNING": "🟡 Warning",
                    "REGRESSION": "🔴 Regressed"
                }.get(c.verdict, c.verdict)

                delta_str = f"+{c.delta_pct:.1f}%" if c.delta_pct >= 0 else f"{c.delta_pct:.1f}%"
                lines.append(
                    f"| `{c.name}` | `{c.path}` | {c.baseline_p95_ms:.2f}ms | {c.current_p95_ms:.2f}ms | **{delta_str}** | {status_icon} |"
                )

        lines.append("")
        if self.regressions_count > 0:
            lines.append(f"> ⚠️ **{self.regressions_count} performance regression(s) exceed the +{self.threshold_pct:.1f}% threshold.**")
        elif self.verdict == "PASSED":
            lines.append("> All compared measurements meet runtime latency SLAs.")
        elif self.verdict == "NOT_APPLICABLE":
            lines.append("> No measurable Python source changed, so nothing was timed.")
        elif self.verdict == "NOT_MEASURED":
            lines.append("> None of the changed code could be timed and compared, so a slowdown was neither found nor ruled out.")

        if self.base_commit:
            lines.append(f"Base revision: `{self.base_commit}`")
        if self.diagnostic:
            lines.append(self.diagnostic)
        for node_id, reason in self.unmatched.items():
            lines.append(f"- `{node_id}`: {reason}")
        return "\n".join(lines)
