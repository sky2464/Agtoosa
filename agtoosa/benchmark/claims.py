"""Claim ledger check for measured claims (DEV-282 AC-4).

A measured claim in the README or docs carries a marker ``[claim:<id>]`` and has an entry in
``docs/evidence/claims-ledger.json`` that records the metric, the value and the command that
reproduces it. The check fails when a marker has no entry, when an entry no longer matches a fresh
benchmark, or when a comparative number (``N% fewer``, ``Nx faster``) appears with no marker.
"""

from __future__ import annotations

import json
import re
from pathlib import Path
from typing import Any, Dict, List

LEDGER = Path("docs/evidence/claims-ledger.json")
DOC_FILES = ("README.md",)
DOC_DIRS = ("docs",)
MARKER = re.compile(r"\[claim:([a-z0-9][a-z0-9-]*)\]")
COMPARATIVE = re.compile(r"\b\d+(?:\.\d+)?\s*(?:%|x|×)\s*(?:fewer|less|smaller|faster|cheaper|lower|savings?|reduction)\b", re.I)
SKIP_DIRS = {"archive", "research", "knowledge-engine-legacy", "retros", "releases", "handoffs", "specs"}


def _doc_paths(root: Path) -> List[Path]:
    paths = [root / f for f in DOC_FILES if (root / f).is_file()]
    for d in DOC_DIRS:
        base = root / d
        if base.is_dir():
            paths += [p for p in sorted(base.rglob("*.md")) if not (SKIP_DIRS & set(p.relative_to(base).parts))]
    return paths


def scan(root: Path) -> Dict[str, Any]:
    markers: Dict[str, List[str]] = {}
    unmarked: List[str] = []
    for path in _doc_paths(root):
        rel = path.relative_to(root).as_posix()
        for no, line in enumerate(path.read_text(encoding="utf-8", errors="replace").splitlines(), 1):
            found = MARKER.findall(line)
            for cid in found:
                markers.setdefault(cid, []).append(f"{rel}:{no}")
            if COMPARATIVE.search(line) and not found:
                unmarked.append(f"{rel}:{no}: {line.strip()[:100]}")
    return {"markers": markers, "unmarked": unmarked}


def load_ledger(root: Path) -> Dict[str, Any]:
    path = root / LEDGER
    if not path.is_file():
        return {}
    data = json.loads(path.read_text(encoding="utf-8"))
    return data.get("claims", {}) if isinstance(data, dict) else {}


def measured_values(report: Dict[str, Any]) -> Dict[str, float]:
    """The numbers a claim may cite, taken from a fresh benchmark report."""
    s, r = report["summary"], report["rerank"]
    return {"context-token-savings-pct": s["token_savings_pct"], "context-tool-call-savings-pct": s["tool_call_savings_pct"],
            "context-graph-success-rate": s["modes"]["graph"]["success_rate"], "context-hit-rate-after-rerank": r["hit_rate_after"]}


def check(root: Path, report: Dict[str, Any]) -> Dict[str, Any]:
    """Compare markers, the ledger and a fresh report. ``ok`` is False when any claim is unmeasured or stale."""
    scanned, ledger, fresh = scan(root), load_ledger(root), measured_values(report)
    problems: List[str] = []
    for cid, where in sorted(scanned["markers"].items()):
        entry = ledger.get(cid)
        if entry is None:
            problems.append(f"claim '{cid}' cited at {where[0]} has no ledger entry")
        elif cid not in fresh:
            problems.append(f"claim '{cid}' has no measurement behind it")
        elif entry.get("value") != fresh[cid]:
            problems.append(f"claim '{cid}' is stale: ledger {entry.get('value')} vs measured {fresh[cid]}")
    problems += [f"unmeasured comparative claim at {u}" for u in scanned["unmarked"]]
    return {"ok": not problems, "problems": problems, "claims_cited": sorted(scanned["markers"]), "ledger_entries": sorted(ledger)}
