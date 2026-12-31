"""Baseline Snapshot Store for Performance Benchmarking (DEV-032 / Stage 32).

Persists and manages historical performance baselines in `.agtoosa/benchmarks/baseline.json`,
with support for tagging, schema versioning, and seeding from live runtime telemetry.
"""

from __future__ import annotations
from datetime import datetime, timezone
import json
from pathlib import Path
from typing import Any, Dict, List, Optional

from agtoosa.graph.store import GraphStore
from agtoosa.benchmark.models import BenchmarkResult, positive_number


def usable_baseline(row: Any) -> bool:
    """Only measured, ordered percentiles can stand in for a prior run."""
    if not isinstance(row, dict) or row.get("tag") == "telemetry_seed" or row.get("p95_estimated"):
        return False
    if row.get("status", "completed") != "completed":
        return False
    iterations = row.get("iterations", 1)
    if type(iterations) is not int or iterations < 1:
        return False
    if not all(positive_number(row.get(k)) for k in ("p50_ms", "p95_ms")):
        return False
    p50, p95 = row["p50_ms"], row["p95_ms"]
    p99 = row.get("p99_ms", p95)
    minimum, maximum = row.get("min_ms", p50), row.get("max_ms", p99)
    return (all(map(positive_number, (minimum, maximum, p99))) and minimum <= p50 <= p95 <= p99 <= maximum
            and all(positive_number(row[k]) for k in ("avg_ms", "throughput_ops_sec") if k in row))


class BenchmarkBaselineStore:
    """Manages persistent performance baselines and snapshot history."""

    def __init__(self, workspace_root: Optional[Path] = None):
        self.workspace_root = (workspace_root or Path.cwd()).resolve()
        self.benchmarks_dir = self.workspace_root / ".agtoosa" / "benchmarks"
        self.baseline_file = self.benchmarks_dir / "baseline.json"

    def load_baseline(self) -> Dict[str, Dict[str, Any]]:
        """Load the active baseline performance benchmarks."""
        if not self.baseline_file.exists():
            return {}
        try:
            data = json.loads(self.baseline_file.read_text(encoding="utf-8"))
            rows = data.get("symbols") if isinstance(data, dict) else None
            if not isinstance(rows, dict):
                return {}
            return {key: row for key, row in rows.items() if isinstance(row, dict)
                    and row.get("node_id", key) == key
                    and (usable_baseline(row) or row.get("tag") == "telemetry_seed")}
        except (OSError, ValueError):
            return {}

    def save_baseline(
        self,
        results: List[BenchmarkResult],
        tag: Optional[str] = None
    ) -> Path:
        """Keep the path-returning API for existing callers."""
        self.save_with_counts(results, tag)
        return self.baseline_file

    def save_with_counts(
        self, results: List[BenchmarkResult], tag: Optional[str] = None
    ) -> Dict[str, int]:
        """Update only measured symbols, leaving both files untouched on a no-op."""
        valid = [r for r in results if r.is_valid]
        counts = {"saved_count": len(valid), "skipped_count": len(results) - len(valid)}
        if not valid:
            return counts
        self.benchmarks_dir.mkdir(parents=True, exist_ok=True)

        existing = self.load_baseline()

        now_iso = datetime.now(timezone.utc).isoformat()
        for r in valid:
            existing[r.node_id] = {
                "node_id": r.node_id,
                "name": r.name,
                "path": r.path,
                "iterations": r.iterations,
                "p50_ms": r.p50_ms,
                "p95_ms": r.p95_ms,
                "p99_ms": r.p99_ms,
                "avg_ms": r.avg_ms,
                "throughput_ops_sec": r.throughput_ops_sec,
                "peak_memory_bytes": r.peak_memory_bytes,
                "updated_at": now_iso,
                "tag": tag or "latest"
            }

        payload = {
            "version": "1.0.0",
            "tag": tag or "latest",
            "updated_at": now_iso,
            "total_symbols": len(existing),
            "symbols": existing
        }

        # Atomically write baseline.json
        tmp_file = self.baseline_file.with_suffix(".tmp")
        tmp_file.write_text(json.dumps(payload, indent=2), encoding="utf-8")
        tmp_file.replace(self.baseline_file)

        # If a custom tag was supplied, also write snapshot file
        if tag and tag != "latest":
            tagged_file = self.benchmarks_dir / f"baseline_{tag}.json"
            tagged_file.write_text(json.dumps(payload, indent=2), encoding="utf-8")

        return counts

    def seed_from_telemetry(self, store: GraphStore) -> int:
        """Seed benchmark baseline from existing runtime telemetry in GraphStore."""
        telemetry = store.get_all_telemetry()
        if not telemetry:
            return 0

        self.benchmarks_dir.mkdir(parents=True, exist_ok=True)
        existing = self.load_baseline()
        seeded_count = 0
        now_iso = datetime.now(timezone.utc).isoformat()

        for node_id, tel in telemetry.items():
            node = store.get_node(node_id) or {}
            if usable_baseline(existing.get(node_id)):
                continue
            avg = tel.get("avg_duration_ms")
            calls = tel.get("call_count", 1)
            if not positive_number(avg) or type(calls) is not int or calls < 1:
                continue
            supplied = tel.get("p95_duration_ms")
            p95 = supplied if supplied is not None else avg * 1.5
            if not positive_number(p95):
                continue

            existing[node_id] = {
                "node_id": node_id,
                "name": node.get("name", node_id.split(":")[-1]),
                "path": node.get("path", ""),
                "iterations": calls,
                # Aggregate telemetry may itself contain an imputed p95. It is
                # informational only; neither a median nor a p99 was recorded.
                "p95_estimated": True if supplied is None else None,
                "percentile_source": "aggregate_telemetry",
                "p95_ms": p95,
                "avg_ms": avg,
                "peak_memory_bytes": 0,
                "updated_at": now_iso,
                "tag": "telemetry_seed"
            }
            seeded_count += 1

        payload = {
            "version": "1.0.0",
            "tag": "telemetry_seed",
            "updated_at": now_iso,
            "total_symbols": len(existing),
            "symbols": existing
        }

        tmp_file = self.baseline_file.with_suffix(".tmp")
        tmp_file.write_text(json.dumps(payload, indent=2), encoding="utf-8")
        tmp_file.replace(self.baseline_file)

        return seeded_count
