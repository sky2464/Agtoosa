"""Automated AST Benchmark Harness Engine (DEV-032 / Stage 32).

Discovers modified code symbols from PR diffs, executes calibrated latency
and memory micro-benchmarks across N iterations with warmup passes, and computes
nanosecond statistical distributions (p50, p95, p99, throughput).
"""

from __future__ import annotations
import ast
from contextlib import redirect_stdout
import importlib.util
import inspect
import json
import math
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import time
import tracemalloc
from typing import Any, Callable, Dict, List, Optional, Set, Tuple

from agtoosa.graph.store import GraphStore
from agtoosa.benchmark.baseline import usable_baseline
from agtoosa.benchmark.models import BenchmarkResult

# A target over the threshold is measured this many more times; it is slower only if every round agrees (DEV-380).
CONFIRM_ROUNDS = 4
# Folders whose Python files are never timed: they run arbitrary code on import, or re-enter the command line.
UNTIMED_FOLDERS = ("tests/", "docs/", "scripts/", "agtoosa/cli/")
__benchmark_args__ = {"is_measurable_source": ("agtoosa/benchmark/harness.py",)}


def is_measurable_source(path: str) -> bool:
    """Whether a change to this file could change a timing. In doubt it could (DEV-363)."""
    return path.endswith(".py") and not path.startswith(UNTIMED_FOLDERS)


class BenchmarkHarness:
    """Automated benchmark executor and AST target discovery harness."""

    def __init__(self, store: Optional[GraphStore], workspace_root: Optional[Path] = None):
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
        if self.store is None:
            raise ValueError("A graph store is required for discovery")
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
                    cwd=self.workspace_root, capture_output=True, text=True, encoding="utf-8", check=True,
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
        changed_files = {path for path in changed_files if is_measurable_source(path)}
        package = "agtoosa/__init__.py"
        if self.base_commit and package in changed_files and self._version_only(package):
            changed_files.remove(package)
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
            self.nothing_to_measure = not changed_files
            return []

        # Fallback: if no git changes or initial repository setup, return top callable symbols
        return [
            n for n in all_nodes
            if n.get("node_type") in callable_types and self._is_safe_target(n)
        ][:15]

    def _version_only(self, package: str) -> bool:
        """Exclude only a verified version-literal replacement in the package marker."""
        path = self.workspace_root / package
        if path.resolve() != path or not path.is_file():
            return False
        try:
            previous = subprocess.run(
                ["git", "cat-file", "blob", f"{self.base_commit}:{package}"],
                cwd=self.workspace_root, capture_output=True, check=True,
            ).stdout
            before = _version_marker(previous)
            after = _version_marker(path.read_bytes())
            return bool(before and after and before[0] != after[0] and before[1] == after[1])
        except (OSError, ValueError, SyntaxError, subprocess.CalledProcessError):
            return False

    @staticmethod
    def _is_safe_target(node: Dict[str, Any]) -> bool:
        """True for library callables that are safe to invoke with no arguments."""
        path = node.get("path", "") or ""
        name = node.get("name", "") or ""
        if not path.startswith("agtoosa/") or not is_measurable_source(path):
            return False
        # The worker consumes stdin and resets imports; it is a process entry point.
        if path == "agtoosa/benchmark/harness.py" and name == "_revision_worker":
            return False
        if path.endswith("__main__.py"):
            return False
        return name != "main" and not name.startswith("cmd_")

    def measure_revisions(self, targets: List[Dict[str, Any]], threshold_pct: Optional[float] = None,
                          ) -> Tuple[List[BenchmarkResult], Dict[str, Any], Dict[str, str]]:
        """Measure the pinned Git tree and checkout without switching branches or touching the real index.

        With ``threshold_pct``, a target over it is measured again before it counts as slower (DEV-380)."""
        if not self.base_commit:
            raise ValueError("No verified base commit")
        with tempfile.TemporaryDirectory(prefix="agtoosa-benchmark-") as directory:
            base = Path(directory) / "base"
            base.mkdir()
            env = dict(os.environ, GIT_INDEX_FILE=str(base.parent / "index"))
            for args in (["read-tree", self.base_commit], ["checkout-index", "--all", f"--prefix={base}/"]):
                subprocess.run(["git", *args], cwd=self.workspace_root, env=env,
                               capture_output=True, check=True, timeout=120)
            inputs = self._revision_inputs(targets)
            current = _run_revision(self.workspace_root, inputs)
            eligible = [node for node, result in zip(inputs, current) if result.is_valid]
            previous = _run_revision(base, eligible) if eligible else []
            baseline = {}
            unmatched = {}
            for result in previous:
                if result.is_valid:
                    baseline[result.node_id] = result.to_dict()
                elif result.status == "unsupported":
                    path = (base / result.path).resolve()
                    if not path.is_relative_to(base.resolve()):
                        raise ValueError("Benchmark path outside revision")
                    body = ast.parse(path.read_bytes()).body if path.exists() else []
                    symbols = {f.name for f in body if isinstance(f, (ast.FunctionDef, ast.AsyncFunctionDef))}
                    unmatched[result.node_id] = "base_unsupported" if result.name in symbols else "new"
                else:
                    unmatched[result.node_id] = "base_failed"
            if threshold_pct is not None:
                current = _confirm_slower(self.workspace_root, base, inputs, current, baseline, threshold_pct)
            return current, baseline, unmatched

    def _revision_inputs(self, targets: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
        """Pin current literal fixtures once. Never import target modules in the coordinator."""
        fixtures = {}
        inputs = []
        for node in targets:
            path = (self.workspace_root / node["path"]).resolve()
            if not path.is_relative_to(self.workspace_root):
                raise ValueError("Benchmark path outside workspace")
            if path not in fixtures:
                fixtures[path] = _literal_fixtures(path)
            args = fixtures[path].get(node["name"], [])
            inputs.append({**node, "revision_args": args})
        return inputs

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
            full_path = (self.workspace_root / path_str).resolve()
            if not full_path.is_relative_to(self.workspace_root):
                return None
            if full_path.exists():
                try:
                    package = ".".join(full_path.relative_to(self.workspace_root).parent.parts)
                    module_name = f"{package}.__bench__" if package else "__bench__"
                    spec = importlib.util.spec_from_file_location(module_name, full_path)
                    if spec and spec.loader:
                        mod = importlib.util.module_from_spec(spec)
                        # Dataclasses resolve annotations via sys.modules. Compile
                        # source directly so stale bytecode cannot mask an edit.
                        previous = sys.modules.get(module_name)
                        sys.modules[module_name] = mod
                        try:
                            exec(compile(full_path.read_bytes(), str(full_path), "exec", dont_inherit=True), mod.__dict__)
                        finally:
                            if previous is None:
                                sys.modules.pop(module_name, None)
                            else:
                                sys.modules[module_name] = previous
                        if hasattr(mod, name):
                            attr = getattr(mod, name)
                            if (inspect.isfunction(attr) and attr.__module__ == mod.__name__
                                    and not inspect.iscoroutinefunction(attr)
                                    and not inspect.isgeneratorfunction(attr)
                                    and not inspect.isasyncgenfunction(attr)):
                                # Validate inputs without invoking the target. An exception
                                # raised by the body must still count as a failed measurement.
                                if "revision_args" in node:
                                    if node["revision_args"] is None:
                                        return None
                                    args = tuple(node["revision_args"])
                                else:
                                    args = getattr(mod, "__benchmark_args__", {}).get(name, ())
                                if not isinstance(args, tuple):
                                    return None
                                inspect.signature(attr).bind(*args)
                                return lambda: attr(*args)
                except Exception:
                    pass

        # Never substitute synthetic probe (R-09 / AC-17)
        return None


def _version_marker(source: bytes) -> Optional[Tuple[str, bytes]]:
    """Return the version and all bytes outside its literal, or reject executable content."""
    source = source.replace(b"\r\n", b"\n")  # Git checkout may convert LF to CRLF.
    tree = ast.parse(source.decode("utf-8"))
    if len(tree.body) != 2 or ast.get_docstring(tree) is None:
        return None
    assignment = tree.body[1]
    if not isinstance(assignment, ast.Assign) or len(assignment.targets) != 1:
        return None
    target, value = assignment.targets[0], assignment.value
    if not isinstance(target, ast.Name) or target.id != "__version__":
        return None
    if not isinstance(value, ast.Constant) or not isinstance(value.value, str) or value.lineno != value.end_lineno:
        return None
    # AST columns are UTF-8 byte offsets. Keep the rest of the file byte-for-byte.
    lines = source.splitlines(keepends=True)
    line = lines[value.lineno - 1]
    lines[value.lineno - 1] = line[:value.col_offset] + b'""' + line[value.end_col_offset:]
    return value.value, b"".join(lines)


def _literal_fixtures(path: Path) -> Dict[str, Optional[List[Any]]]:
    """Allow only tuples whose positional values survive JSON without type changes."""
    if not path.is_file():
        return {}
    fixtures = {}
    for stmt in ast.parse(path.read_bytes()).body:
        if not isinstance(stmt, (ast.Assign, ast.AnnAssign)):
            continue
        names = stmt.targets if isinstance(stmt, ast.Assign) else [stmt.target]
        if not any(isinstance(name, ast.Name) and name.id == "__benchmark_args__" for name in names):
            continue
        if not isinstance(stmt.value, ast.Dict):
            raise ValueError("Benchmark fixtures must be a literal mapping")
        for key, value in zip(stmt.value.keys, stmt.value.values):
            if not isinstance(key, ast.Constant) or not isinstance(key.value, str):
                raise ValueError("Benchmark fixture keys must be literal names")
            fixtures[key.value] = None
            try:
                args = ast.literal_eval(value)
                if isinstance(args, tuple):
                    values = list(args)
                    if json.loads(json.dumps(values, allow_nan=False)) == values:
                        fixtures[key.value] = values
            except (TypeError, ValueError, OverflowError):
                continue
    return fixtures


def _run_revision(root: Path, targets: List[Dict[str, Any]]) -> List[BenchmarkResult]:
    """Use the same runner for both trees, with fresh imports and no editable-install fallback."""
    bootstrap = (
        "import json, sys; sys.path.insert(0, sys.argv[1]); "
        "from agtoosa.benchmark.harness import _revision_worker; _revision_worker(json.load(sys.stdin))"
    )
    nodes = [{key: node.get(key) for key in ("id", "path", "name", "node_type", "revision_args")} for node in targets]
    proc = subprocess.run(
        [sys.executable, "-I", "-S", "-B", "-c", bootstrap, str(Path(__file__).resolve().parents[2])],
        cwd=root, input=json.dumps(nodes), capture_output=True, text=True, encoding="utf-8",
        check=True, timeout=180,
    )
    results = [BenchmarkResult.from_dict(row) for row in json.loads(proc.stdout)]
    if [r.node_id for r in results] != [node["id"] for node in nodes]:
        raise ValueError("Incomplete benchmark results")
    return results


def _over(current: float, base: float, threshold_pct: float) -> bool:
    return (current - base) / base * 100.0 > threshold_pct


def _confirm_slower(root: Path, base: Path, inputs: List[Dict[str, Any]], current: List[BenchmarkResult],
                    baseline: Dict[str, Any], threshold_pct: float) -> List[BenchmarkResult]:
    """Measure targets over the threshold again, both revisions each time, and keep only slowdowns that repeat.

    One p95 of a microsecond function often differs by more than 10% for identical code. A real slowdown is over
    the threshold in every round. The revision that runs first alternates, so warm-up favours neither. A target
    that drops out takes the pair from that round, in ``baseline`` too. A failed new measurement clears nothing."""
    results = {r.node_id: r for r in current}
    by_id = {node["id"]: node for node in inputs}
    suspects = [i for i, row in baseline.items() if usable_baseline(row) and _over(results[i].p95_ms, row["p95_ms"], threshold_pct)]
    for round_number in range(CONFIRM_ROUNDS):
        if not suspects:
            break
        nodes = [by_id[i] for i in suspects]
        order = (base, root) if round_number % 2 == 0 else (root, base)
        measured = {folder: {r.node_id: r for r in _run_revision(folder, nodes)} for folder in order}
        for node_id in list(suspects):
            now, before = measured[root][node_id], measured[base][node_id]
            if now.is_valid and before.is_valid and usable_baseline(before.to_dict()) and not _over(now.p95_ms, before.p95_ms, threshold_pct):
                results[node_id], baseline[node_id] = now, before.to_dict()
                suspects.remove(node_id)
    return [results[r.node_id] for r in current]


def _revision_worker(nodes: List[Dict[str, Any]]) -> None:
    """Keep the measurement engine but resolve target dependencies only from this checkout."""
    sys.path[0] = str(Path.cwd())
    for key in list(sys.modules):
        if key == "agtoosa" or key.startswith("agtoosa."):
            del sys.modules[key]
    harness = BenchmarkHarness(None)
    with redirect_stdout(sys.stderr):
        results = [harness.run_benchmark(node, iterations=50, warmup=5).to_dict() for node in nodes]
    print(json.dumps(results, allow_nan=False))
