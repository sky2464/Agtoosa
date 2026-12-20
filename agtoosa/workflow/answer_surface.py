"""One investigation pipeline and one render contract for every surface (DEV-273 AC-4).

CLI, MCP, Studio and the VS Code extension all call `run_investigation` and show
exactly the fields in `SURFACE_FIELDS`, so freshness, coverage and citations
cannot drift between them.
"""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any, Dict

from agtoosa.graph.store import GraphStore
from agtoosa.workflow import investigation as inv

SURFACE_FIELDS = ("snapshot", "freshness", "coverage", "citations")


def run_investigation(store: GraphStore, question: str) -> inv.Answer:
    terms = [t for t in question.replace("?", " ").split() if len(t) > 3]
    hits, seen = [], set()
    for term in terms[:6]:
        for h in store.query_fts(term, limit=10):
            if h["id"] not in seen:
                seen.add(h["id"])
                full = store.get_node(h["id"]) or {}
                h["metadata"] = full.get("metadata") or {}
                hits.append(h)
    neighbors = {h["id"]: store.get_neighbors(h["id"]) for h in hits[:8]} if inv.is_impact_question(question) else {}
    try:
        unexamined = json.loads(store.get_metadata("parse_failures") or "[]")
    except ValueError:
        unexamined = []
    return inv.build_answer(question, hits, neighbors, store.get_latest_snapshot(), unexamined)


def surface_fields(ans: inv.Answer) -> Dict[str, Any]:
    """The shared render contract: same keys, same values, on every surface."""
    coverage = "complete"
    if ans.status == "unknown":
        coverage = "none"
    elif ans.missing_evidence or ans.uncertainty:
        coverage = "partial"
    return {
        "snapshot": ans.snapshot,
        "freshness": "fresh" if ans.fresh else "unverified",
        "coverage": {"level": coverage, "uncertainty": list(ans.uncertainty),
                     "missing_evidence": list(ans.missing_evidence)},
        "citations": [c.render() for c in ans.citations],
    }


def answer_payload(store: GraphStore, question: str) -> Dict[str, Any]:
    ans = run_investigation(store, question)
    payload = ans.as_dict()
    payload["surface"] = surface_fields(ans)
    return payload
