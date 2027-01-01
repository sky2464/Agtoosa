"""Automated test suite for DEV-032: Continuous Performance Regression Benchmarking CI."""

import argparse
from contextlib import redirect_stdout
from io import StringIO
import json
from pathlib import Path
import subprocess
import tempfile
import time
import unittest
from unittest.mock import patch

from agtoosa.core.model import Node, Edge, NodeType, EdgeType
from agtoosa.graph.store import GraphStore
from agtoosa.benchmark.models import BenchmarkResult, RegressionComparison, BenchmarkReport
from agtoosa.benchmark.baseline import BenchmarkBaselineStore
from agtoosa.benchmark.harness import BenchmarkHarness
from agtoosa.benchmark.analyzer import RegressionAnalyzer
from agtoosa.cli.lifecycle_cmd import cmd_ci_benchmark, cmd_benchmark_run, cmd_benchmark_snapshot
from agtoosa.mcp.server import MCPServer


class TestContinuousBenchmarking(unittest.TestCase):
    def setUp(self):
        self.temp_dir = tempfile.TemporaryDirectory()
        self.workspace = Path(self.temp_dir.name)
        self.db_path = self.workspace / ".agtoosa" / "graph.db"
        self.store = GraphStore(self.db_path)

        # Write real Python source for genuine benchmark execution (DEV-045 / R-09)
        app_dir = self.workspace / "app"
        app_dir.mkdir(parents=True, exist_ok=True)
        (app_dir / "compute.py").write_text(
            "def fast_calc():\n    return sum(i for i in range(10))\n\n"
            "def slow_query():\n    return sum(i for i in range(100))\n",
            encoding="utf-8"
        )

        # Seed sample nodes into store
        self.node_fast = Node(
            id="function:app/compute.py:fast_calc",
            name="fast_calc",
            node_type=NodeType.FUNCTION,
            path="app/compute.py",
            start_line=1,
            end_line=2
        )
        self.node_slow = Node(
            id="function:app/compute.py:slow_query",
            name="slow_query",
            node_type=NodeType.FUNCTION,
            path="app/compute.py",
            start_line=4,
            end_line=5
        )
        self.store.insert_batch([self.node_fast, self.node_slow], [])

    def tearDown(self):
        self.temp_dir.cleanup()

    def test_benchmark_models_and_markdown(self):
        """Verify models convert to dict and format GitHub PR markdown correctly."""
        comp = RegressionComparison(
            node_id="function:app/compute.py:slow_query",
            name="slow_query",
            path="app/compute.py",
            baseline_p95_ms=10.0,
            current_p95_ms=15.0,
            baseline_p50_ms=8.0,
            current_p50_ms=12.0,
            delta_pct=50.0,
            diff_ms=5.0,
            verdict="REGRESSION",
            severity="CRITICAL",
            details="Latency p95 regressed by +50.0%"
        )
        report = BenchmarkReport(
            verdict="REGRESSION_DETECTED",
            total_benchmarked=1,
            regressions_count=1,
            threshold_pct=10.0,
            comparisons=[comp]
        )

        md = report.to_markdown()
        self.assertIn("Agtoosa Performance Regression Benchmark", md)
        self.assertIn("REGRESSION DETECTED", md)
        self.assertIn("+50.0%", md)
        self.assertIn("`slow_query`", md)
        self.assertIn("1 performance regression(s) exceed", md)

    def test_positive_iteration_count_before_execution(self):
        # DEV-359 AC-3
        from contextlib import redirect_stderr
        from io import StringIO
        from unittest.mock import Mock, patch
        from agtoosa.cli.main import main

        target = Mock()
        harness = BenchmarkHarness(self.store, self.workspace)
        for count in (0, -2):
            with self.assertRaisesRegex(ValueError, "iterations"):
                harness.run_benchmark({}, count, callable_override=target)
            with patch("agtoosa.cli.lifecycle_cmd.cmd_benchmark_run") as dispatch, redirect_stderr(StringIO()) as err:
                with self.assertRaises(SystemExit) as exc:
                    main(["-C", str(self.workspace), "benchmark", "run", "--iterations", str(count), "--save-baseline"])
                self.assertEqual(exc.exception.code, 2)
                self.assertIn("--iterations", err.getvalue())
                dispatch.assert_not_called()
        target.assert_not_called()
        result = harness.run_benchmark({}, 1, warmup=1, callable_override=target)
        self.assertEqual(target.call_count, 2)
        self.assertEqual(result.iterations, 1)
        self.assertEqual(result.p50_ms, result.max_ms)

    def test_tracing_ownership(self):
        # DEV-359 AC-5
        import tracemalloc
        from unittest.mock import patch

        harness = BenchmarkHarness(self.store, self.workspace)
        was_active = tracemalloc.is_tracing()
        try:
            for active in ([True] if was_active else [False, True]):
                if active and not was_active:
                    tracemalloc.start()
                if active:
                    bytearray(2_000_000)
                    previous_peak = tracemalloc.get_traced_memory()[1]
                result = harness.run_benchmark({}, 1, callable_override=lambda: None)
                self.assertEqual(tracemalloc.is_tracing(), active)
                self.assertEqual(result.metadata["peak_memory_available"], not active)
                if active:
                    self.assertEqual(result.peak_memory_bytes, 0)
                with patch("agtoosa.benchmark.harness.time.perf_counter_ns", side_effect=RuntimeError("clock")):
                    with self.assertRaisesRegex(RuntimeError, "clock"):
                        harness.run_benchmark({}, 1, callable_override=lambda: None)
                self.assertEqual(tracemalloc.is_tracing(), active)
                if active:
                    self.assertGreaterEqual(tracemalloc.get_traced_memory()[1], previous_peak)
        finally:
            if not was_active:
                tracemalloc.stop()

    def test_harness_run_benchmark(self):
        """Verify BenchmarkHarness measures execution times and calculates percentiles."""
        harness = BenchmarkHarness(self.store, self.workspace)

        def mock_workload():
            # simulate 1ms workload
            time.sleep(0.001)

        result = harness.run_benchmark(
            {"id": "test:func", "name": "mock_func", "path": "test.py"},
            iterations=20,
            warmup=2,
            callable_override=mock_workload
        )

        self.assertEqual(result.name, "mock_func")
        self.assertEqual(result.iterations, 20)
        self.assertGreater(result.p50_ms, 0.5)
        self.assertGreaterEqual(result.p95_ms, result.p50_ms)
        self.assertGreaterEqual(result.p99_ms, result.p95_ms)
        self.assertGreater(result.throughput_ops_sec, 0)
        self.assertEqual(result.status, "completed")

    def test_harness_unresolvable_target_returns_unsupported_not_synthetic(self):
        """Verify unresolvable targets return unsupported/skipped without synthetic fallback (DEV-045 / R-09 / AC-17)."""
        harness = BenchmarkHarness(self.store, self.workspace)
        node = {
            "id": "function:app/compute.py:nonexistent_func",
            "name": "nonexistent_func",
            "path": "app/compute.py"
        }
        res = harness.run_benchmark(node)
        self.assertEqual(res.status, "unsupported")
        self.assertIsNotNone(res.skip_reason)
        self.assertEqual(res.iterations, 0)
        self.assertEqual(res.p50_ms, 0.0)

    def test_benchmark_inputs_are_bound_before_timing(self):
        """DEV-358 AC-3: incompatible inputs are not failures from the target body."""
        source = self.workspace / "workload.py"
        source.write_text(
            "__benchmark_args__ = {'provided': (42,), 'invalid': (1, 2)}\n"
            "def provided(value):\n    assert value == 42\n"
            "def invalid(value): return value\n"
            "def missing(value): return value\n"
            "def raises(): raise TypeError('body failed')\n"
            "async def deferred(): return 1\n", encoding="utf-8")
        harness = BenchmarkHarness(self.store, self.workspace)
        for name, expected in (("provided", "completed"), ("invalid", "unsupported"),
                               ("missing", "unsupported"), ("raises", "failed"), ("deferred", "unsupported")):
            result = harness.run_benchmark({"path": source.name, "name": name}, iterations=1)
            self.assertEqual(result.status, expected, name)
        allocator = BenchmarkHarness(self.store, Path(__file__).resolve().parents[1])
        target = {"path": "agtoosa/workflow/spec_authoring.py", "name": "next_id"}
        self.assertEqual(allocator.run_benchmark(target, iterations=1).status, "completed")

    def test_baseline_store_persistence(self):
        """Verify BenchmarkBaselineStore saves, loads, and tags snapshots."""
        b_store = BenchmarkBaselineStore(self.workspace)
        self.assertEqual(b_store.load_baseline(), {})

        res = BenchmarkResult(
            node_id="function:app/compute.py:fast_calc",
            name="fast_calc",
            path="app/compute.py",
            iterations=50,
            p50_ms=2.0,
            p95_ms=3.0,
            p99_ms=3.5,
            avg_ms=2.1,
            min_ms=1.8,
            max_ms=4.0,
            throughput_ops_sec=500.0,
            peak_memory_bytes=1024
        )

        saved_path = b_store.save_baseline([res], tag="v1.0")
        self.assertTrue(saved_path.exists())

        loaded = b_store.load_baseline()
        self.assertIn(res.node_id, loaded)
        self.assertEqual(loaded[res.node_id]["p95_ms"], 3.0)
        self.assertEqual(loaded[res.node_id]["tag"], "v1.0")

    def test_baseline_store_seed_from_telemetry(self):
        """Verify seeding baseline from GraphStore runtime telemetry."""
        self.store.save_telemetry_batch([{
            "node_id": "function:app/compute.py:fast_calc",
            "call_count": 100,
            "total_duration_ms": 250.0,
            "avg_duration_ms": 2.5,
            "p95_duration_ms": 4.0,
            "error_count": 0
        }])

        b_store = BenchmarkBaselineStore(self.workspace)
        seeded = b_store.seed_from_telemetry(self.store)
        self.assertEqual(seeded, 1)

        loaded = b_store.load_baseline()
        self.assertIn("function:app/compute.py:fast_calc", loaded)
        self.assertEqual(loaded["function:app/compute.py:fast_calc"]["p95_ms"], 4.0)

    def test_regression_analyzer(self):
        """Verify RegressionAnalyzer detects regressions and improvements against baseline."""
        analyzer = RegressionAnalyzer(self.store, self.workspace)

        baseline_data = {
            "function:app/compute.py:fast_calc": {
                "node_id": "function:app/compute.py:fast_calc",
                "name": "fast_calc",
                "p95_ms": 10.0,
                "p50_ms": 8.0
            },
            "function:app/compute.py:slow_query": {
                "node_id": "function:app/compute.py:slow_query",
                "name": "slow_query",
                "p95_ms": 20.0,
                "p50_ms": 15.0
            }
        }

        # fast_calc regresses: 10.0 -> 15.0 (+50%)
        res_regressed = BenchmarkResult(
            node_id="function:app/compute.py:fast_calc",
            name="fast_calc",
            path="app/compute.py",
            iterations=50,
            p50_ms=12.0,
            p95_ms=15.0,
            p99_ms=16.0,
            avg_ms=12.5,
            min_ms=10.0,
            max_ms=18.0,
            throughput_ops_sec=100.0
        )

        # slow_query improves: 20.0 -> 12.0 (-40%)
        res_improved = BenchmarkResult(
            node_id="function:app/compute.py:slow_query",
            name="slow_query",
            path="app/compute.py",
            iterations=50,
            p50_ms=10.0,
            p95_ms=12.0,
            p99_ms=13.0,
            avg_ms=10.5,
            min_ms=8.0,
            max_ms=14.0,
            throughput_ops_sec=150.0
        )

        report = analyzer.analyze(
            [res_regressed, res_improved],
            threshold_pct=10.0,
            baseline_override=baseline_data
        )

        self.assertEqual(report.verdict, "REGRESSION_DETECTED")
        self.assertEqual(report.regressions_count, 1)

        comp_reg = next(c for c in report.comparisons if c.name == "fast_calc")
        self.assertEqual(comp_reg.verdict, "REGRESSION")
        self.assertEqual(comp_reg.severity, "CRITICAL")
        self.assertAlmostEqual(comp_reg.delta_pct, 50.0, places=1)

        comp_imp = next(c for c in report.comparisons if c.name == "slow_query")
        self.assertEqual(comp_imp.verdict, "IMPROVED")
        self.assertEqual(comp_imp.severity, "INFO")
        self.assertAlmostEqual(comp_imp.delta_pct, -40.0, places=1)

    @staticmethod
    def _measurement(name, status="completed", p95=10.0):
        return BenchmarkResult(
            node_id=name, name=name, path="app/compute.py", status=status,
            iterations=10, p50_ms=5, p95_ms=p95, p99_ms=p95, avg_ms=6,
            min_ms=1, max_ms=p95, throughput_ops_sec=100,
        )

    def _benchmark_cli(self, command, results, **options):
        args = argparse.Namespace(**{"strict": True, "json": True, **options})
        output = StringIO()
        with (
            patch.object(BenchmarkHarness, "discover_targets", return_value=list(range(len(results)))),
            patch.object(BenchmarkHarness, "run_benchmark", side_effect=results),
            redirect_stdout(output),
        ):
            rc = command(args, self.workspace)
        return rc, json.loads(output.getvalue()) if args.json else output.getvalue()

    def _ci_on_branch(self, changes, base="base", commit=True, **options):
        """Run the strict check in a real git repository on a branch that made these changes."""
        def git(*args):
            subprocess.run(["git", "-c", "user.name=T", "-c", "user.email=t@example.com", *args],
                           cwd=self.workspace, check=True, capture_output=True)
        lib = self.workspace / "agtoosa" / "lib.py"
        lib.parent.mkdir(exist_ok=True)
        lib.write_text("def needs(value):\n    return value\n", encoding="utf-8")
        self.store.insert_batch([Node(id="function:agtoosa/lib.py:needs", name="needs", node_type=NodeType.FUNCTION,
                                      path="agtoosa/lib.py", start_line=1, end_line=2)], [])
        (self.workspace / ".gitignore").write_text(".agtoosa/\n", encoding="utf-8")
        git("init", "-q")
        git("add", "-A")
        git("commit", "-q", "-m", "base")
        git("branch", "base")
        for name, text in changes.items():
            target = self.workspace / name
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_text(text, encoding="utf-8")
        if commit and changes:
            git("add", "-A")
            git("commit", "-q", "-m", "change")
        args = argparse.Namespace(**{"strict": True, "json": True, "base": base, **options})
        output = StringIO()
        with redirect_stdout(output):
            code = cmd_ci_benchmark(args, self.workspace)
        return code, json.loads(output.getvalue()) if args.json else output.getvalue()

    def test_a_branch_without_measurable_source_passes_the_strict_check(self):
        # DEV-363 AC-1
        comment = self.workspace / "comment.md"
        code, report = self._ci_on_branch({
            "README.md": "# Hi\n", "docs/new guide é.md": "x\n", "tests/test_x.py": "x = 1\n",
            "agtoosa/cli/extra.py": "x = 1\n"}, output=str(comment))
        self.assertEqual((code, report["verdict"], report["total_benchmarked"]), (0, "NOT_APPLICABLE", 0))
        self.assertIn("nothing was timed", comment.read_text(encoding="utf-8"))

    def test_the_text_output_says_nothing_was_timed(self):
        # DEV-363 AC-1
        code, text = self._ci_on_branch({"README.md": "# Hi\n"}, json=False)
        self.assertEqual(code, 0)
        self.assertIn("No measurable Python source changed, so nothing was timed.", text)

    def test_changed_source_that_cannot_be_timed_is_a_notice(self):
        # DEV-404 AC-1: known to the graph, unknown to it, and in a project of its own.
        for name in ("agtoosa/lib.py", "agtoosa/unindexed.py", "app/compute.py"):
            with self.subTest(name):
                self.tearDown()
                self.setUp()
                code, report = self._ci_on_branch({name: "def needs(value):\n    return 2\n", "README.md": "# Hi\n"})
                self.assertEqual((code, report["verdict"]), (0, "NOT_MEASURED"))

    def test_the_notice_does_not_claim_the_change_is_fast(self):
        # DEV-404 AC-1
        code, text = self._ci_on_branch({"agtoosa/lib.py": "def needs(value):\n    return 2\n"}, json=False)
        self.assertEqual(code, 0)
        self.assertIn("NOT MEASURED", text)
        self.assertIn("neither found nor ruled out", text)
        self.assertNotIn("PASSED", text)

    def test_uncommitted_source_in_a_new_folder_still_counts(self):
        # DEV-363 AC-2, DEV-404 AC-1
        code, report = self._ci_on_branch({"agtoosa/fresh/new part.py": "x = 1\n"}, commit=False)
        self.assertEqual((code, report["verdict"]), (0, "NOT_MEASURED"))

    def test_a_base_that_cannot_be_compared_still_fails(self):
        # DEV-363 AC-2, DEV-404 AC-2
        code, report = self._ci_on_branch({"README.md": "# Hi\n"}, base="origin/missing", commit=False)
        self.assertEqual((code, report["verdict"]), (1, "INCONCLUSIVE"))

    def test_strict_ci_classifies_measurements_before_comparison(self):
        # DEV-356 AC-1
        valid = self._measurement("new")
        failed = self._measurement("broken", "failed")
        unsupported = self._measurement("missing", "unsupported")
        regression = self._measurement("known", p95=15)
        BenchmarkBaselineStore(self.workspace).save_baseline([self._measurement("known")])
        for results, verdict, rc in [
            ([], "INCONCLUSIVE", 1),
            ([failed], "FAILED", 1),
            ([unsupported], "INCONCLUSIVE", 1),
            ([self._measurement("skip", "skipped")], "INCONCLUSIVE", 1),
            ([valid], "INCONCLUSIVE", 1),  # DEV-367 AC-3: no self-comparison
            ([valid, failed], "FAILED", 1),
            ([valid, unsupported], "INCONCLUSIVE", 1),
            ([unsupported, regression], "REGRESSION_DETECTED", 1),
            ([failed, regression], "FAILED", 1),
        ]:
            with self.subTest(verdict=verdict, targets=[r.name for r in results]):
                code, report = self._benchmark_cli(cmd_ci_benchmark, results)
                self.assertEqual((code, report["verdict"]), (rc, verdict))
                expected = [r.name for r in results if r.status == "completed"]
                self.assertEqual([c["name"] for c in report["comparisons"]], [n for n in expected if n == "known"])
                self.assertEqual(report["valid_count"], len(expected))
                self.assertEqual(report["failed_count"], results.count(failed))
                self.assertEqual(report["unsupported_count"], results.count(unsupported))
                self.assertEqual(report["regressions_count"], results.count(regression))
                if regression in results:
                    self.assertEqual(report["comparisons"][0]["delta_pct"], 50)

        code, text = self._benchmark_cli(cmd_ci_benchmark, [failed, unsupported], strict=False, json=False)
        self.assertEqual(code, 0)
        self.assertIn("FAILED", text)
        self.assertIn("Failed: 1 | Unsupported: 1", text)
        self.assertNotIn("meet", text)
        report = RegressionAnalyzer(self.store, self.workspace).analyze([unsupported])
        self.assertIn("INCONCLUSIVE", report.to_markdown())
        self.assertEqual(report.comparisons, [])

    def test_baseline_skips_invalid_results_without_rewriting_snapshots(self):
        # DEV-356 AC-2
        store = BenchmarkBaselineStore(self.workspace)
        invalid = [self._measurement("old", "failed"), self._measurement("absent", "unsupported")]
        store.save_baseline(invalid, tag="test")
        self.assertFalse(store.benchmarks_dir.exists())
        counts = store.save_with_counts([self._measurement("old"), invalid[1]], tag="test")
        self.assertEqual(counts, {"saved_count": 1, "skipped_count": 1})
        old = store.load_baseline()["old"]
        store.save_baseline([*invalid, self._measurement("new")], tag="test")
        rows = store.load_baseline()
        self.assertEqual(set(rows), {"old", "new"})
        self.assertEqual(rows["old"], old)
        snapshot = store.benchmarks_dir / "baseline_test.json"
        before = store.baseline_file.read_bytes()
        self.assertEqual(snapshot.read_bytes(), before)
        for results in (invalid, []):
            counts = store.save_with_counts(results, tag="test")
            self.assertEqual(counts, {"saved_count": 0, "skipped_count": len(results)})
            self.assertEqual(store.baseline_file.read_bytes(), before)
            self.assertEqual(snapshot.read_bytes(), before)

    def test_cli_reports_actual_baseline_updates(self):
        # DEV-356 AC-2
        invalid = [self._measurement("old", "unsupported"), self._measurement("broken", "failed")]
        store = BenchmarkBaselineStore(self.workspace)
        store.save_baseline([self._measurement("old")])
        for command in (cmd_ci_benchmark, cmd_benchmark_run, cmd_benchmark_snapshot):
            with self.subTest(command=command.__name__):
                before = store.baseline_file.read_bytes()
                _, data = self._benchmark_cli(command, invalid, save_baseline=True)
                counts = data.get("baseline", data)
                self.assertEqual((counts["saved_count"], counts["skipped_count"]), (0, 2))
                if command == cmd_benchmark_snapshot:
                    self.assertEqual(data["status"], "snapshot_skipped")
                    self.assertIsNone(data["file"])
                _, text = self._benchmark_cli(command, invalid, json=False, save_baseline=True)
                self.assertIn("0 saved, 2 skipped", text)
                self.assertEqual(store.baseline_file.read_bytes(), before)
                results = [*invalid, self._measurement(command.__name__)]
                _, data = self._benchmark_cli(command, results, save_baseline=True)
                counts = data.get("baseline", data)
                self.assertEqual((counts["saved_count"], counts["skipped_count"]), (1, 2))
                self.assertIn(command.__name__, store.load_baseline())
                self.assertNotIn("broken", store.load_baseline())
                self.assertEqual(store.load_baseline()["old"]["tag"], "latest")

    def test_cli_ci_benchmark_and_run(self):
        """Verify 'agtoosa ci benchmark' and 'agtoosa benchmark run' CLI entrypoints."""
        args_ci = argparse.Namespace(
            command="ci",
            ci_action="benchmark",
            base=None,
            threshold=10.0,
            strict=False,
            save_baseline=True,
            output=None,
            json=True
        )
        rc_ci = cmd_ci_benchmark(args_ci, self.workspace)
        self.assertEqual(rc_ci, 0)

        # Verify snapshot command
        args_snap = argparse.Namespace(
            command="benchmark",
            benchmark_action="snapshot",
            name="baseline_test",
            json=True
        )
        rc_snap = cmd_benchmark_snapshot(args_snap, self.workspace)
        self.assertEqual(rc_snap, 0)

        # Verify run command
        args_run = argparse.Namespace(
            command="benchmark",
            benchmark_action="run",
            target="fast_calc",
            iterations=10,
            threshold=10.0,
            save_baseline=False,
            json=True
        )
        rc_run = cmd_benchmark_run(args_run, self.workspace)
        self.assertEqual(rc_run, 0)

    def test_mcp_performance_benchmark_tool(self):
        """Verify 'agtoosa_run_performance_benchmark' MCP tool call."""
        server = MCPServer(self.workspace)
        tool_defs = server.get_tool_definitions()
        bench_tool = next((t for t in tool_defs if t["name"] == "agtoosa_run_performance_benchmark"), None)
        self.assertIsNotNone(bench_tool)

        res_json = server.handle_tool_call(
            "agtoosa_run_performance_benchmark",
            {"target": "fast_calc", "iterations": 10, "threshold_pct": 15.0}
        )
        data = json.loads(res_json)
        self.assertIn("verdict", data)
        self.assertIn("total_benchmarked", data)
        self.assertIn("markdown", data)
        self.assertGreaterEqual(data["total_benchmarked"], 1)


if __name__ == "__main__":
    unittest.main()
