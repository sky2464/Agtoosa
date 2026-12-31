import argparse
import json
import subprocess

from agtoosa.benchmark.harness import BenchmarkHarness
from agtoosa.cli.lifecycle_cmd import cmd_ci_benchmark
from agtoosa.core.model import Node, NodeType
from agtoosa.graph.store import GraphStore


def init_repo(root, source, helper=None):
    lib = root / "agtoosa/lib.py"
    lib.parent.mkdir()
    lib.write_text(source, encoding="utf-8")
    if helper:
        (lib.parent / "helper.py").write_text(helper, encoding="utf-8")
    for command in (["init", "-q"], ["add", "agtoosa"], ["commit", "-qm", "base"]):
        subprocess.run(["git", "-c", "user.name=T", "-c", "user.email=t@example.com",
                        "-c", "core.hooksPath=/dev/null", *command], cwd=root, check=True)
    store = GraphStore(root / ".agtoosa/graph.db")
    store.insert_batch([Node(id=f"function:agtoosa/lib.py:{name}", name=name,
                             node_type=NodeType.FUNCTION, path="agtoosa/lib.py",
                             start_line=i, end_line=i)
                        for i, name in enumerate(("work", "fresh", "needs"), 1)], [])
    return lib


def check(root, capsys, base="HEAD", threshold=10):
    args = argparse.Namespace(base=base, strict=True, json=True, threshold=threshold)
    code = cmd_ci_benchmark(args, root)
    return code, json.loads(capsys.readouterr().out)


def test_no_unrelated_fallback(tmp_path, capsys):
    # DEV-367 AC-1
    init_repo(tmp_path, "def work(): return 1\n")
    (tmp_path / "README.md").write_text("notes")
    for base, expected, verdict in (("missing", 1, "INCONCLUSIVE"), ("HEAD", 0, "NOT_APPLICABLE")):
        code, report = check(tmp_path, capsys, base)
        assert (code, report["verdict"], report["total_benchmarked"]) == (expected, verdict, 0)
    (tmp_path / "agtoosa/unknown.py").write_text("x = 1")
    code, report = check(tmp_path, capsys)
    assert (code, report["verdict"], report["total_benchmarked"]) == (1, "INCONCLUSIVE", 0)


def test_indexed_javascript_and_docs_are_not_automatic_targets(tmp_path, capsys):
    # DEV-367 AC-1
    init_repo(tmp_path, "def work(): return 1\n")
    path = "agtoosa/graph/web/js/radar_view.js"
    store = GraphStore(tmp_path / ".agtoosa/graph.db")
    store.insert_batch([Node(id=f"function:{path}:render", name="render",
                             node_type=NodeType.FUNCTION, path=path, start_line=1, end_line=1)], [])
    (tmp_path / "README.md").write_text("notes")
    for with_js in (False, True):
        if with_js:
            (tmp_path / path).parent.mkdir(parents=True)
            (tmp_path / path).write_text("function render() {}")
        code, report = check(tmp_path, capsys)
        assert (code, report["verdict"], report["total_benchmarked"]) == (0, "NOT_APPLICABLE", 0)
    harness = BenchmarkHarness(store, tmp_path)
    assert [node["path"] for node in harness.discover_targets(target_path_or_symbol="render")] == [path]
    (tmp_path / "agtoosa/lib.py").write_text("def work(): return 2\n")
    assert {node["path"] for node in harness.discover_targets(base_ref="HEAD")} == {"agtoosa/lib.py"}


def test_runner_cannot_benchmark_itself(tmp_path):
    # DEV-367 AC-1
    init_repo(tmp_path, "def work(): return 1\n")
    path = "agtoosa/benchmark/harness.py"
    (tmp_path / path).parent.mkdir()
    (tmp_path / path).write_text("def _revision_worker(): pass\ndef is_measurable_source(path): return True\n")
    store = GraphStore(tmp_path / ".agtoosa/graph.db")
    store.insert_batch([Node(id=f"function:{path}:{name}", name=name, node_type=NodeType.FUNCTION,
                             path=path, start_line=i, end_line=i)
                        for i, name in enumerate(("_revision_worker", "is_measurable_source"), 1)], [])
    harness = BenchmarkHarness(store, tmp_path)
    assert [node["name"] for node in harness.discover_targets(base_ref="HEAD")] == ["is_measurable_source"]


def test_real_base_regression_and_coverage(tmp_path, capsys):
    # DEV-367 AC-3
    lib = init_repo(tmp_path, "def work(): return 1\n")
    lib.write_text("import time\ndef work(): time.sleep(0.005)\ndef fresh(): return 2\ndef needs(arg): return arg\n")
    code, report = check(tmp_path, capsys)
    assert (code, report["verdict"]) == (1, "REGRESSION_DETECTED")
    assert len(report["base_commit"]) == 40
    assert report["valid_count"] == 2 and report["unsupported_count"] == 1
    assert report["compared_count"] == 1 and report["unpaired_count"] == 1
    assert report["unmatched"] == {"function:agtoosa/lib.py:fresh": "new"}
    comparison, = report["comparisons"]
    assert comparison["name"] == "work"
    assert comparison["current_p95_ms"] > comparison["baseline_p95_ms"] > 0
    assert not (tmp_path / ".agtoosa/benchmarks/baseline.json").exists()


def test_new_symbol_is_not_a_regression_pass(tmp_path, capsys):
    # DEV-367 AC-3
    lib = init_repo(tmp_path, "def needs(arg): return arg\n")
    lib.write_text("def fresh(): return 2\ndef needs(arg): return arg\n")
    code, report = check(tmp_path, capsys)
    assert (code, report["verdict"], report["compared_count"]) == (0, "NO_BASELINE", 0)
    assert report["unsupported_count"] == 2


def test_ci_rejects_nonfinite_threshold_before_discovery(tmp_path, capsys):
    # DEV-367 AC-2
    init_repo(tmp_path, "def work(): return 1\n")
    code, report = check(tmp_path, capsys, threshold=float("nan"))
    assert code == 1 and "threshold" in report["error"]


def test_base_dependencies_are_not_imported_from_current_tree(tmp_path, capsys):
    # DEV-367 AC-3
    lib = init_repo(tmp_path, "from .helper import run\ndef work(): run()\n",
                    helper="def run(): raise ValueError('broken in base')\n")
    (lib.parent / "helper.py").write_text("def run(): return 1\n")
    lib.write_text("from .helper import run\ndef work(): return run()\n")
    code, report = check(tmp_path, capsys)
    assert (code, report["verdict"], report["valid_count"]) == (1, "FAILED", 1)
    assert report["unmatched"] == {"function:agtoosa/lib.py:work": "base_failed"}
