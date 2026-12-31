"""Automated AST Benchmark Harness Engine (DEV-032 / Stage 32).

Discovers modified code symbols from PR diffs, executes calibrated latency
and memory micro-benchmarks across N iterations with warmup passes, and computes
nanosecond statistical distributions (p50, p95, p99, throughput).
"""

from __future__ import annotations
import importlib.util
import inspect
import math
from pathlib import Path
import subprocess
import time
import tracemalloc
from typing import Any, Callable, Dict, List, Optional, Set, Tuple

from agtoosa.core.model import Node, NodeType
from agtoosa.graph.store import GraphStore
from agtoosa.benchmark.models import BenchmarkResult

# Folders whose Python files are never timed: they run arbitrary code on import, or re-enter the command line.
UNTIMED_FOLDERS = ("tests/", "docs/", "scripts/", "agtoosa/cli/")
__benchmark_args__ = {"is_measurable_source": ("agtoosa/benchmark/harness.py",)}


def is_measurable_source(path: str) -> bool:
    """Whether a change to this file could change a timing. In doubt it could (DEV-363)."""
    return path.endswith(".py") and not path.startswith(UNTIMED_FOLDERS)


class BenchmarkHarness:
    """Automated benchmark executor and AST target discovery harness."""

    def __init__(self, store: GraphStore, workspace_root: Optional[Path] = None):
        self.store = store
        self.workspace_root = (workspace_root or Path.cwd()).resolve()
        # Set by discover_targets: the comparison worked and no changed file can be timed (DEV-363).
        self.nothing_to_measure = False
        self.base_commit: Optional[str] = None

    def discover_targets(
        self,
        base_ref: Optional[str] = None,
        target_path_or_symbol: Optional[str] = None
    ) -> List[Dict[str, Any]]:
        """Discover benchmarkable functions and endpoints from PR diff or target filter."""
        self.nothing_to_measure = False
        self.base_commit = None
        all_nodes = self.store.get_all_nodes()
        callable_types = {"function", "method", "endpoint"}

        # 1. If explicit target symbol or path provided
        if target_path_or_symbol:
            matched: List[Dict[str, Any]] = []
            for n in all_nodes:
                if n.get("node_type") in callable_types:
                    if (
                        target_path_or_symbol == n.get("id")
                        or target_path_or_symbol == n.get("name")
                        or target_path_or_symbol in n.get("path", "")
                    ):
                        matched.append(n)
            return matched

        # 2. If base_ref provided, find git changed files
        changed_files: Set[str] = set()
        if base_ref is not None:
            try:
                revision = subprocess.run(
                    ["git", "rev-parse", "--verify", "--end-of-options", base_ref + "^{commit}"],
                    cwd=self.workspace_root, capture_output=True, text=True, check=True,
                ).stdout.strip()
                res = subprocess.run(
                    ["git", "diff", "--name-only", "-z", "--no-renames", revision, "--"],
                    cwd=self.workspace_root,
                    capture_output=True,
                    text=True, encoding="utf-8", errors="replace",
                    check=True
                )
                changed_files.update(filter(None, res.stdout.split("\0")))
                self.base_commit = revision
            except (OSError, subprocess.CalledProcessError):
                return []

        # 3. Also include uncommitted working tree changes
        try:
            res = subprocess.run(
                ["git", "ls-files", "--others", "--exclude-standard", "-z"] if self.base_commit else
                ["git", "status", "--porcelain", "-z", "--untracked-files=all", "--no-renames"],
                cwd=self.workspace_root,
                capture_output=True,
                text=True, encoding="utf-8", errors="replace",
                check=True
            )
            for entry in filter(None, res.stdout.split("\0")):
                changed_files.add(entry if self.base_commit else entry[3:])
        except (OSError, subprocess.CalledProcessError):
            if self.base_commit:
                self.base_commit = None
                return []

        # Filter nodes by changed files. Only library code is benchmarked: calling a
        # CLI entry point (main, cmd_*) with no arguments re-parses sys.argv and
        # re-enters this benchmark, and docs/scripts/tests files run arbitrary code
        # on import.
        if changed_files:
            matched_nodes = [
                n for n in all_nodes
                if n.get("node_type") in callable_types
                and n.get("path") in changed_files
                and self._is_safe_target(n)
            ]
            if matched_nodes:
                return matched_nodes
        if self.base_commit:
            self.nothing_to_measure = not any(map(is_measurable_source, changed_files))
            return []

        # Fallback: if no git changes or initial repository setup, return top callable symbols
        return [
            n for n in all_nodes
            if n.get("node_type") in callable_types and self._is_safe_target(n)
        ][:15]

    @staticmethod
    def _is_safe_target(node: Dict[str, Any]) -> bool:
        """True for library callables that are safe to invoke with no arguments."""
        path = node.get("path", "") or ""
        name = node.get("name", "") or ""
        if not path.startswith("agtoosa/") or path.startswith("agtoosa/cli/"):
            return False
        if path.endswith("__main__.py"):
            return False
        return name != "main" and not name.startswith("cmd_")

    def run_benchmark(
        self,
        node: Dict[str, Any],
        iterations: int = 100,
        warmup: int = 10,
        callable_override: Optional[Callable[..., Any]] = None
    ) -> BenchmarkResult:
        """Measure latency and peak allocation without disturbing caller traces.

        When tracing is already active, an isolated peak is unavailable:
        peak_memory_bytes is zero and metadata["peak_memory_available"] is False.
        """
        if iterations < 1:
            raise ValueError("iterations must be at least 1")
        node_id = node.get("id", "unknown")
        name = node.get("name", "unknown")
        path = node.get("path", "")

        func = callable_override or self._resolve_callable(node)
        if func is None:
            # Unresolvable target: return explicit unsupported/skipped outcome (R-09 / AC-17)
            return BenchmarkResult(
                node_id=node_id,
                name=name,
                path=path,
                iterations=0,
                p50_ms=0.0,
                p95_ms=0.0,
                p99_ms=0.0,
                avg_ms=0.0,
                min_ms=0.0,
                max_ms=0.0,
                throughput_ops_sec=0.0,
                peak_memory_bytes=0,
                status="unsupported",
                skip_reason="Target symbol is not an executable zero-argument callable or could not be loaded safely",
                metadata={"node_type": node.get("node_type", "function")}
            )

        durations_ns: List[int] = []

        owns_trace = not tracemalloc.is_tracing()
        peak_mem = 0
        if owns_trace:
            tracemalloc.start()
        try:
            if owns_trace:
                start_mem = tracemalloc.get_traced_memory()[0]

            failures = 0
            first_error: Optional[str] = None

            # Warmup passes (failures are counted, never silently discarded)
            warmup_runs = max(1, warmup)
            warmup_failures = 0
            for _ in range(warmup_runs):
                try:
                    func()
                except Exception as exc:
                    warmup_failures += 1
                    if first_error is None:
                        first_error = f"{type(exc).__name__}: {exc}"

            # Measurement passes
            t_total_start = time.perf_counter_ns()
            for _ in range(iterations):
                t0 = time.perf_counter_ns()
                try:
                    func()
                except Exception as exc:
                    failures += 1
                    if first_error is None:
                        first_error = f"{type(exc).__name__}: {exc}"
                t1 = time.perf_counter_ns()
                durations_ns.append(max(1, t1 - t0))
            t_total_end = time.perf_counter_ns()

            if owns_trace:
                peak_mem = tracemalloc.get_traced_memory()[1] - start_mem
        finally:
            if owns_trace:
                tracemalloc.stop()

        durations_ns.sort()
        n = len(durations_ns)

        def percentile(p: float) -> float:
            idx = math.ceil(p * n) - 1
            idx = max(0, min(n - 1, idx))
            return durations_ns[idx] / 1_000_000.0  # ns to ms

        p50_ms = percentile(0.50)
        p95_ms = percentile(0.95)
        p99_ms = percentile(0.99)
        min_ms = durations_ns[0] / 1_000_000.0
        max_ms = durations_ns[-1] / 1_000_000.0
        avg_ms = (sum(durations_ns) / n) / 1_000_000.0

        total_sec = max(0.000001, (t_total_end - t_total_start) / 1_000_000_000.0)
        throughput = float(iterations / total_sec)

        # A measurement where every timed invocation raised is not a measurement.
        all_failed = iterations > 0 and failures >= iterations
        status = "failed" if all_failed else "completed"
        skip_reason = (
            f"Every timed invocation raised ({failures}/{iterations}); first error: {first_error}"
            if all_failed else None
        )
        result_metadata = {
            "node_type": node.get("node_type", "function"),
            "failed_invocations": failures,
            "warmup_failures": warmup_failures,
            "peak_memory_available": owns_trace,
        }
        if first_error and not all_failed:
            result_metadata["first_error"] = first_error

        return BenchmarkResult(
            node_id=node_id,
            name=name,
            path=path,
            iterations=iterations,
            p50_ms=p50_ms,
            p95_ms=p95_ms,
            p99_ms=p99_ms,
            avg_ms=avg_ms,
            min_ms=min_ms,
            max_ms=max_ms,
            throughput_ops_sec=throughput,
            peak_memory_bytes=max(0, peak_mem),
            status=status,
            skip_reason=skip_reason,
            metadata=result_metadata
        )

    def _resolve_callable(self, node: Dict[str, Any]) -> Optional[Callable[[], Any]]:
        """Attempt to dynamically load the python callable safely; returns None if unresolvable (R-09)."""
        path_str = node.get("path", "")
        name = node.get("name", "")

        if path_str and path_str.endswith(".py"):
            full_path = self.workspace_root / path_str
            if full_path.exists():
                try:
                    spec = importlib.util.spec_from_file_location("bench_module", full_path)
                    if spec and spec.loader:
                        mod = importlib.util.module_from_spec(spec)
                        spec.loader.exec_module(mod)
                        if hasattr(mod, name):
                            attr = getattr(mod, name)
                            if (inspect.isfunction(attr) and attr.__module__ == mod.__name__
                                    and not inspect.iscoroutinefunction(attr)
                                    and not inspect.isgeneratorfunction(attr)
                                    and not inspect.isasyncgenfunction(attr)):
                                # Validate inputs without invoking the target. An exception
                                # raised by the body must still count as a failed measurement.
                                args = getattr(mod, "__benchmark_args__", {}).get(name, ())
                                if not isinstance(args, tuple):
                                    return None
                                inspect.signature(attr).bind(*args)
                                return lambda: attr(*args)
                except Exception:
                    pass

        # Never substitute synthetic probe (R-09 / AC-17)
        return None
