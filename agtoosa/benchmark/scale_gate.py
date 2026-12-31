"""Offline scale gate for the production parser and SQLite graph (DEV-382)."""

import argparse
import json
import platform
import sqlite3
import statistics
import sys
import tempfile
import time
import tracemalloc
from pathlib import Path

from agtoosa.graph.store import GraphStore
from agtoosa.parser import ParserEngine

SCALES = {"small": 25, "medium": 500, "enterprise": 5000}
WIDTH = 8
QUERIES = 31
METRICS = ("index_ns", "refresh_ns", "query_median_ns", "peak_bytes")


def _name(number: int, edited: bool = False) -> str:
    return f"unit_{number:05d}" + ("_updated" if edited and number == 0 else "")


def _write_module(root: Path, index: int, edited: bool = False) -> None:
    lines = []
    for offset in range(WIDTH):
        number = index * WIDTH + offset
        value = str(number) if not offset else f"{_name(number - 1, edited)}() + 1"
        lines.append(f"def {_name(number, edited)}():\n    return {value}\n")
    (root / f"part_{index:05d}.py").write_text("\n".join(lines), encoding="utf-8", newline="\n")


def _check_lookup(store: GraphStore, number: int, edited: bool) -> None:
    name = _name(number, edited)
    hits = store.find_nodes_by_name(name)
    if (len(hits) != 1 or hits[0]["node_type"] != "function"
            or hits[0]["path"] != f"part_{number // WIDTH:05d}.py" or hits[0]["name"] != name):
        raise ValueError(f"incorrect graph lookup: {name}")


def _measure(count: int) -> dict:
    with tempfile.TemporaryDirectory() as folder:
        root = Path(folder).resolve()
        for index in range(count):
            _write_module(root, index)
        store = GraphStore(root / ".agtoosa" / "graph.db")
        engine = ParserEngine()
        if tracemalloc.is_tracing():
            raise ValueError("run in a fresh process without active tracemalloc")
        metrics = {}
        tracemalloc.start()
        try:
            for edited, metric in enumerate(("index_ns", "refresh_ns")):
                if edited:
                    _write_module(root, 0, edited=True)
                start = time.perf_counter_ns()
                stats = engine.index_workspace(root, store, clean=not edited)
                metrics[metric] = time.perf_counter_ns() - start
                if (stats.files_indexed != count
                        or stats.node_counts_by_type.get("function") != count * WIDTH):
                    raise ValueError(f"incomplete graph after {metric}")
                _check_lookup(store, 0, bool(edited))
                if edited and store.find_nodes_by_name(_name(0)):
                    raise ValueError("stale function after refresh")

            samples = []
            for i in range(QUERIES):
                number = i * (count * WIDTH - 1) // (QUERIES - 1)
                start = time.perf_counter_ns()
                _check_lookup(store, number, True)
                samples.append(time.perf_counter_ns() - start)
            metrics["query_median_ns"] = statistics.median(samples)
            metrics["peak_bytes"] = tracemalloc.get_traced_memory()[1]
        finally:
            tracemalloc.stop()
        return metrics


def _contract(scales: dict) -> dict:
    return {
        "format": "scale-v1", "files": scales.copy(), "functions_per_file": WIDTH,
        "queries": QUERIES, "python": platform.python_implementation() + platform.python_version(),
        "os": platform.system(), "arch": platform.machine(), "sqlite": sqlite3.sqlite_version,
    }


def _validate(report: dict, scales: dict) -> None:
    if (not isinstance(report, dict) or report.keys() != {"contract", "results"}
            or report["contract"] != _contract(scales)):
        raise ValueError("incompatible benchmark contract")
    results = report["results"]
    if not isinstance(results, dict) or results.keys() != scales.keys():
        raise ValueError("incomplete or unexpected scales")
    for scale, row in results.items():
        if not isinstance(row, dict) or row.keys() != set(METRICS):
            raise ValueError(f"incomplete or unexpected measurements: {scale}")
        for key, value in row.items():
            if type(value) is not int or value <= 0:
                raise ValueError(f"invalid measurement: {scale}.{key}")


def _unique(pairs: list) -> dict:
    result = dict(pairs)
    if len(result) != len(pairs):
        raise ValueError("duplicate JSON field")
    return result


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--scale", choices=SCALES, help="restrict both runs to a single size")
    commands = parser.add_subparsers(dest="command", required=True)
    run = commands.add_parser("run")
    run.add_argument("output", type=Path)
    compare = commands.add_parser("compare")
    compare.add_argument("baseline", type=Path)
    compare.add_argument("candidate", type=Path)
    compare.add_argument("--threshold", type=int, default=10, help="allowed increase in percent")
    args = parser.parse_args(argv)
    scales = {args.scale: SCALES[args.scale]} if args.scale else SCALES
    try:
        if args.command == "run":
            report = {"contract": _contract(scales),
                      "results": {name: _measure(count) for name, count in scales.items()}}
            _validate(report, scales)
            with args.output.open("x", encoding="utf-8") as stream:
                json.dump(report, stream, indent=2, allow_nan=False)
            return 0

        if args.threshold < 0:
            raise ValueError("threshold must be nonnegative")
        rows = []
        for path in (args.baseline, args.candidate):
            report = json.loads(path.read_text(encoding="utf-8"), object_pairs_hook=_unique)
            _validate(report, scales)
            rows.append(report["results"])
        before, after = rows
        failed = False
        for scale in scales:
            for metric in METRICS:
                old, new = before[scale][metric], after[scale][metric]
                if new * 100 > old * (100 + args.threshold):
                    print(f"regression: {scale}.{metric}: {old} -> {new}", file=sys.stderr)
                    failed = True
        return int(failed)
    except (OSError, ValueError, sqlite3.Error) as exc:
        print(f"scale gate: {exc}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
