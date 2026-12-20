"""Frozen cohort, raw-sample measurement and release evidence ledger (DEV-275).

Offline parts of the paired evaluation. A cohort is valid only when commits, install
profiles, corpus hashes, ignore rules, provider configuration, hardware and budgets are
all recorded. Measurements refuse to run against an invalid cohort or a corpus that
changed after the freeze. The reference-tool side is supplied by the owner.
"""

from __future__ import annotations

import hashlib
import os
import platform
import statistics
import time
import tracemalloc
from pathlib import Path
from typing import Any, Callable, Dict, List

COHORT_FIELDS = ("commits", "install_profiles", "corpus_hashes", "ignore_rules", "provider_config", "hardware", "budgets")
PENDING = "PENDING_OWNER"


def hash_corpus(directory: Path) -> str:
    """Stable sha256 over relative paths and bytes of every file under a directory."""
    h = hashlib.sha256()
    for p in sorted(x for x in directory.rglob("*") if x.is_file()):
        h.update(str(p.relative_to(directory)).encode())
        h.update(b"\0")
        h.update(p.read_bytes())
        h.update(b"\0")
    return h.hexdigest()


def detect_hardware() -> Dict[str, Any]:
    mem = None
    try:
        mem = os.sysconf("SC_PAGE_SIZE") * os.sysconf("SC_PHYS_PAGES")
    except (ValueError, OSError, AttributeError):
        pass
    return {"machine": platform.machine(), "system": platform.system(), "python": platform.python_version(),
            "cpu_count": os.cpu_count(), "memory_bytes": mem}


def freeze_cohort(commits: Dict[str, str], install_profiles: List[str], corpora: Dict[str, Path],
                  ignore_rules: List[str], provider_config: Dict[str, Any], budgets: Dict[str, Any],
                  hardware: Dict[str, Any] | None = None) -> Dict[str, Any]:
    return {"commits": commits, "install_profiles": install_profiles,
            "corpus_hashes": {k: hash_corpus(v) for k, v in sorted(corpora.items())},
            "corpus_paths": {k: str(v) for k, v in sorted(corpora.items())},
            "ignore_rules": sorted(ignore_rules), "provider_config": provider_config,
            "hardware": hardware or detect_hardware(), "budgets": budgets}


def validate_cohort(cohort: Dict[str, Any]) -> List[str]:
    problems = [f"missing '{k}'" for k in COHORT_FIELDS if cohort.get(k) in (None, "", {}, [])]
    for name, sha in (cohort.get("commits") or {}).items():
        if not sha or sha == PENDING or len(str(sha)) < 7:
            problems.append(f"commit '{name}' is not frozen")
    if "reference" not in (cohort.get("commits") or {}):
        problems.append("reference tool commit is missing")
    return problems


def corpus_drift(cohort: Dict[str, Any]) -> List[str]:
    drift = []
    for name, path in (cohort.get("corpus_paths") or {}).items():
        p = Path(path)
        if not p.is_dir() or hash_corpus(p) != cohort["corpus_hashes"].get(name):
            drift.append(name)
    return drift


def _timed(fn: Callable[[], Any]) -> Dict[str, float]:
    tracemalloc.start()
    t0 = time.perf_counter()
    fn()
    ms = (time.perf_counter() - t0) * 1000
    _, peak = tracemalloc.get_traced_memory()
    tracemalloc.stop()
    return {"ms": round(ms, 3), "peak_bytes": peak}


def measure(cohort: Dict[str, Any], phases: Dict[str, Callable[[], Any]], repeats: int = 5) -> Dict[str, Any]:
    """Run each named phase `repeats` times; keep every raw sample next to its summary."""
    problems = validate_cohort(cohort)
    if problems:
        raise ValueError("cohort is not frozen: " + "; ".join(problems))
    drift = corpus_drift(cohort)
    if drift:
        raise ValueError("corpus changed after the freeze: " + ", ".join(drift))
    out: Dict[str, Any] = {"repeats": repeats, "phases": {}}
    for name, fn in phases.items():
        samples = [_timed(fn) for _ in range(repeats)]
        ms = [s["ms"] for s in samples]
        out["phases"][name] = {"samples": samples, "median_ms": round(statistics.median(ms), 3),
                               "max_ms": max(ms), "peak_bytes": max(s["peak_bytes"] for s in samples)}
    return out


def release_ledger(cohort: Dict[str, Any] | None, runs: List[Dict[str, Any]], checks: Dict[str, bool]) -> Dict[str, Any]:
    """A version may be assigned only after a frozen cohort, a recorded paired run and passing checks."""
    blockers: List[str] = []
    if not cohort:
        blockers.append("no cohort freeze recorded")
    else:
        blockers += [f"cohort: {p}" for p in validate_cohort(cohort)]
    if not runs:
        blockers.append("no paired run recorded")
    blockers += [f"check failed: {k}" for k, ok in sorted(checks.items()) if not ok]
    if not checks:
        blockers.append("no install or architecture checks recorded")
    return {"version_assignable": not blockers, "blockers": blockers, "runs": len(runs), "checks": checks}
