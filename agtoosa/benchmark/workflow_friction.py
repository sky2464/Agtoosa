"""What Agtoosa's workflow adds to a change, measured on paired scripted runs (DEV-418).

The same fixture gets the same scripted edit twice: once directly, once through the managed steps. Only local
files and local tests are used, no model and no provider, so timings describe this machine and nothing else.
A metric that was not measured is ``None``, never zero.
"""

import contextlib
import hashlib
import io
import json
import math
import platform
import statistics
import subprocess
import sys
import tempfile
import time
from pathlib import Path
from typing import Any, Callable, Dict, List, Optional

from agtoosa.graph.store import GraphStore
from agtoosa.parser import ParserEngine
from agtoosa.workflow import autopilot, request_flow, testing_scope

TARGET_SECONDS = {"quick": 5.0, "standard": 15.0, "advanced": 30.0, "critical": None}  # critical work has no speed shortcut
SCENARIOS: Dict[str, str] = {
    "copy": "change the greeting text",
    "feature": "add a farewell function",
    "shared contract": "change the public API contract of greet",
    "migration": "migrate the database schema",
    "recovery": "change the greeting text",  # the first check fails once and the edit is repeated
}
DECISIONS = {"Scope": "the greeting", "Risks": "broken callers", "Constraints": "same name", "Excluded": "translations", "Proof": "a test"}


def fixture(root: Path) -> str:
    """A tiny Git project with one test. Returns its revision, a hash of the files."""
    files = {".gitignore": ".agtoosa/\n__pycache__/\n.pytest_cache/\n",
             "greet.py": "def greet():\n    return 'hi'\n",
             "test_greet.py": "from greet import greet\n\ndef test_greet():\n    assert greet() == 'hello'\n"}
    for rel, text in files.items():
        (root / rel).write_text(text, encoding="utf-8")
    subprocess.run(["git", "init", "-q"], cwd=root, check=True, capture_output=True)
    return hashlib.sha256(json.dumps(files, sort_keys=True).encode("utf-8")).hexdigest()[:12]


def _write(root: Path, word: str) -> None:
    (root / "greet.py").write_text(f"def greet():\n    return '{word}'\n", encoding="utf-8")


def run_once(root: Path, name: str, managed: bool, clock: Callable[[], float] = time.perf_counter) -> Dict[str, Any]:
    """One journey in ``root``. The sample lists what happened; phases are timed apart."""
    request, revision = SCENARIOS[name], fixture(root)
    phases = {"orchestration": 0.0, "edit": 0.0, "tests": 0.0}
    sample: Dict[str, Any] = {"scenario": name, "managed": managed, "revision": revision, "prompts": 1, "questions": 0,
                              "tool_calls": 0, "writes": 0, "added_files": 0, "graph_refreshes": 0, "duplicate_checks": 0,
                              "tokens": None, "first_result": None, "phases": phases, "level": None, "passed": False}
    started = clock()

    def timed(phase: str, work: Callable[[], Any]) -> Any:
        begin = clock()
        result = work()
        phases[phase] += clock() - begin
        sample["tool_calls"] += 1
        return result

    def test() -> Dict[str, Any]:
        with contextlib.redirect_stderr(io.StringIO()):  # the fixture's own test output is not part of the report
            return testing_scope.run_tests(root, ["test_greet.py"], quiet=True)

    def edit() -> None:
        broken = name == "recovery" and sample["writes"] == 0
        timed("edit", lambda: _write(root, "helo" if broken else "hello"))
        sample["writes"] += 1
        if sample["first_result"] is None:
            sample["first_result"] = clock() - started

    before = {p.name for p in root.iterdir()}
    if not managed:
        edit()
        sample["passed"] = timed("tests", test)["exit_code"] == 0
        if not sample["passed"]:
            edit()
            sample["passed"] = timed("tests", test)["exit_code"] == 0
    else:
        autopilot.set_mode(root)
        edited, verification, attempts, reconciled = False, "", 0, False
        for _ in range(12):
            step = timed("orchestration", lambda: request_flow.next_step(
                root, request, edited=edited, verification=verification, attempts=attempts, reconciled=reconciled))
            sample["level"] = step.level or sample["level"]
            if step.action == "interview":  # a plan is needed first; the scripted person answers once and the run stops
                sample["questions"] += 1
                sample["prompts"] += 1
                turn = timed("orchestration", lambda: request_flow.interview_turn(DECISIONS, confirmed=True))
                sample["passed"] = turn.action == "plan"
                break
            if step.action == "edit":
                edit()
                edited, verification = True, ""
            elif step.action == "verify":
                ok = timed("tests", test)["exit_code"] == 0
                verification, attempts = ("passed" if ok else "failed"), attempts + (not ok)
                if ok:  # ask again, uncounted: a second real run of identical inputs would be a duplicate
                    sample["duplicate_checks"] += int(test()["ran"])
            elif step.action == "reconcile":
                timed("orchestration", lambda: ParserEngine().index_workspace(root, GraphStore(root / ".agtoosa" / "graph.db")))
                sample["graph_refreshes"] += 1
                reconciled = True
            else:
                sample["passed"] = step.action == "done"
                break
    sample["added_files"] = len({p.name for p in root.iterdir()} - before - {"__pycache__", ".pytest_cache", ".agtoosa"})
    sample["result"] = (root / "greet.py").read_text(encoding="utf-8")
    sample["total"] = clock() - started
    return sample


def _spread(values: List[float]) -> Optional[Dict[str, float]]:
    if not values:
        return None
    ordered = sorted(values)
    return {"median": statistics.median(ordered), "p95": ordered[max(0, math.ceil(0.95 * len(ordered)) - 1)]}


def summarize(samples: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
    """Medians per scenario and path, beside the advisory overhead target of the level. The first sample is cold."""
    rows = []
    for key in sorted({(s["scenario"], s["managed"]) for s in samples}):
        group = [s for s in samples if (s["scenario"], s["managed"]) == key]
        level = next((s["level"] for s in group if s.get("level")), None)
        overhead = _spread([s["phases"]["orchestration"] for s in group]) if key[1] else None
        target = TARGET_SECONDS.get(level) if level else None
        rows.append({"scenario": key[0], "managed": key[1], "samples": len(group), "level": level,
                     "cold_total": group[0].get("total"), "warm_total": _spread([s["total"] for s in group[1:] if "total" in s]),
                     "total": _spread([s["total"] for s in group if "total" in s]),
                     "first_result": _spread([s["first_result"] for s in group if s.get("first_result") is not None]),
                     "overhead": overhead, "target_seconds": target,
                     "within_target": None if target is None or overhead is None else overhead["median"] < target,
                     "tokens": None, "passed": all(s.get("passed") for s in group)})
    return rows


def handoff_timing(queue: float, compile_seconds: float, terminal: float) -> Dict[str, float]:
    """Keep the wait a person sees apart from what runs elsewhere. Simulated values, reported as given."""
    return {"terminal_wait": terminal, "runner_queue": queue, "compilation": compile_seconds}


def run(samples: int = 3, names: Optional[List[str]] = None) -> Dict[str, Any]:
    """Every scenario, both paths, each sample in a fresh temporary project."""
    if samples < 1:
        raise ValueError("samples must be at least 1")
    collected = []
    for name in names or list(SCENARIOS):
        for managed in (False, True):
            for _ in range(samples):
                with tempfile.TemporaryDirectory() as folder:
                    collected.append(run_once(Path(folder), name, managed))
    return {"environment": {"python": platform.python_version(), "system": platform.system(), "machine": platform.machine(),
                            "interpreter": Path(sys.executable).name},
            "sample_count": samples, "samples": collected, "summary": summarize(collected)}
