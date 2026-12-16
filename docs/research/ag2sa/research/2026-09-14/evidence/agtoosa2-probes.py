"""Read-only-source research probes; all graph writes are temporary.

Run from the pinned agtoosa2 checkout with:
PYTHONPATH=. python /absolute/path/to/evidence/agtoosa2-probes.py
"""
import json
import tempfile
from pathlib import Path

from agtoosa.core.lifecycle import LifecycleEngine
from agtoosa.core.model import Edge, EdgeType, Node, NodeType
from agtoosa.graph.query import resolve_node
from agtoosa.graph.store import GraphStore
from agtoosa.parser import ParserEngine
from agtoosa.parser.resolver import resolve_node_candidates
from agtoosa.benchmark.harness import BenchmarkHarness


def calls(store):
    return sorted((e["source_id"], e["target_id"]) for e in store.get_all_edges()
                  if e["edge_type"] == "calls")


results = {}
with tempfile.TemporaryDirectory(prefix="ag2sa-proof-") as directory:
    root = Path(directory)
    store = GraphStore(root / ".agtoosa/graph.db")
    store.insert_batch([
        Node("story:DEMO", "DEMO", NodeType.STORY, "spec.md"),
        Node("criterion:DEMO:AC1", "AC1", NodeType.CRITERION, "spec.md"),
    ], [Edge("story:DEMO", "criterion:DEMO:AC1", EdgeType.DEFINES)])
    can_ship, reasons = LifecycleEngine(store, root).verify_ship_proof("DEMO")
    results["ship_without_tasks_tests_or_evidence"] = {
        "can_ship": can_ship, "reasons": reasons,
        "nodes_present": [n["node_type"] for n in store.get_all_nodes()],
    }

with tempfile.TemporaryDirectory(prefix="ag2sa-incremental-") as directory:
    root = Path(directory)
    (root / "callee.py").write_text("def target():\n    return 1\n")
    (root / "caller.py").write_text("from callee import target\n\ndef caller():\n    return target()\n")
    store = GraphStore(root / ".agtoosa/graph.db")
    engine = ParserEngine()
    engine.index_workspace(root, store)
    before = calls(store)
    first_snapshot = store.get_latest_snapshot()
    (root / "callee.py").write_text("def target():\n    return 2\n")
    engine.index_workspace(root, store)
    incremental = calls(store)
    engine.index_workspace(root, store, clean=True)
    clean = calls(store)
    results["callee_only_edit"] = {
        "initial_calls": before, "incremental_calls": incremental,
        "clean_rebuild_calls": clean, "incremental_equals_clean": incremental == clean,
        "published_snapshot_after_normal_index": first_snapshot,
    }

with tempfile.TemporaryDirectory(prefix="ag2sa-ambiguity-") as directory:
    store = GraphStore(Path(directory) / "graph.db")
    store.insert_batch([
        Node("func:a:shared", "shared", NodeType.FUNCTION, "a.py"),
        Node("func:b:shared", "shared", NodeType.FUNCTION, "b.py"),
    ], [])
    candidates = resolve_node_candidates(store, "shared")
    legacy = resolve_node(store, "shared")
    results["ambiguous_name"] = {
        "candidate_api": candidates.to_dict(),
        "convenience_api_selected_id": legacy["id"] if legacy else None,
        "convenience_api_resolution_label": legacy.get("_resolution_status") if legacy else None,
    }

with tempfile.TemporaryDirectory(prefix="ag2sa-benchmark-") as directory:
    root = Path(directory)
    store = GraphStore(root / ".agtoosa/graph.db")
    def always_fails():
        raise ValueError("Intentional research fixture failure")
    measurement = BenchmarkHarness(store, root).run_benchmark(
        {"id": "fixture:failure", "name": "always_fails", "path": "fixture.py"},
        iterations=3, warmup=1, callable_override=always_fails,
    )
    results["benchmark_with_every_invocation_failing"] = {
        "status": measurement.status, "iterations": measurement.iterations,
        "skip_reason": measurement.skip_reason,
    }

print(json.dumps(results, indent=2))
