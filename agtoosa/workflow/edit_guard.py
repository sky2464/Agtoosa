"""Guard rails around agent edits (DEV-282): a preview before, a strict check after.

``pre_edit`` shows the blast radius of the files an agent is about to change. ``post_edit`` re-indexes
and runs the strict architecture audit. Both suggest the tests to run, chosen from ``verifies`` edges
(a test file imports and exercises a symbol) over the changed symbols and their callers.
"""

from pathlib import Path
from typing import Any, Dict, List, Sequence

from agtoosa.core.security import is_safe_path
from agtoosa.graph.query import compute_impact
from agtoosa.graph.store import GraphStore

CALLER_EDGES = {"calls", "references"}
MAX_CALLER_DEPTH = 2


def select_tests(nodes: Sequence[Dict[str, Any]], edges: Sequence[Dict[str, Any]], changed: Sequence[str]) -> List[Dict[str, Any]]:
    """Tests that verify a changed symbol or one of its callers, with the reason for each. Pure over passed-in rows."""
    changed_set = set(changed)
    by_id = {n["id"]: n for n in nodes}
    frontier = {n["id"] for n in nodes if n.get("path") in changed_set and n.get("node_type") in ("function", "class", "method")}
    reached = set(frontier)
    for _ in range(MAX_CALLER_DEPTH):
        step = {e["source_id"] for e in edges if e["edge_type"] in CALLER_EDGES and e["target_id"] in frontier}
        frontier = {s for s in step if s in by_id and by_id[s].get("node_type") in ("function", "class", "method")} - reached
        reached |= frontier
    found: Dict[str, str] = {}
    for e in edges:
        if e["edge_type"] != "verifies" or e["target_id"] not in reached:
            continue
        source = by_id.get(e["source_id"])
        target = by_id.get(e["target_id"])
        if source and target and source.get("path") not in changed_set:
            found.setdefault(source["path"], f"verifies {target['name']}")
    return [{"path": p, "reason": r} for p, r in sorted(found.items())]


def _clean_paths(root: Path, paths: Sequence[str]) -> List[str]:
    clean = []
    for p in paths:
        if not is_safe_path(root / p, root):
            raise ValueError(f"path leaves the workspace: {p}")
        clean.append(Path(p).as_posix())
    return clean


def pre_edit(store: GraphStore, root: Path, paths: Sequence[str], max_blast_radius: int = 5) -> Dict[str, Any]:
    """Blast-radius preview and suggested tests before an edit. Never blocks; it informs."""
    files = _clean_paths(root, paths)
    nodes = store.get_all_nodes()
    previews = []
    for rel in files:
        symbols = [n for n in nodes if n.get("path") == rel and n.get("node_type") in ("function", "class", "method")]
        dependents: Dict[str, Dict[str, Any]] = {}
        for sym in symbols:
            for c in (compute_impact(store, sym["id"], max_depth=3) or {}).get("impacted", []):
                if c.get("node_type") in ("function", "class", "method") and c.get("path") != rel:
                    dependents[c["id"]] = c
        previews.append({"path": rel, "indexed": bool(symbols), "dependents": len(dependents),
                         "high_blast_radius": len(dependents) >= max_blast_radius,
                         "sample": [f"{c['name']} ({c['path']})" for c in list(dependents.values())[:5]]})
    tests = select_tests(nodes, store.get_all_edges(), files)
    return {"phase": "pre", "files": previews, "suggested_tests": tests}


def post_edit(store: GraphStore, root: Path, paths: Sequence[str], base_ref: str = "") -> Dict[str, Any]:
    """Re-index, then run the strict architecture audit. ``passed`` is False on any error-level finding."""
    from agtoosa.parser import ParserEngine
    from agtoosa.review.guard import ArchitecturalGuard

    files = _clean_paths(root, paths)
    ParserEngine().index_workspace(root, store)
    report = ArchitecturalGuard(store, root).audit(base_ref=base_ref or None, strict=True)
    tests = select_tests(store.get_all_nodes(), store.get_all_edges(), files)
    errors = [f.to_dict() for f in report.findings if f.severity == "ERROR"]
    return {"phase": "post", "passed": not errors, "verdict": report.verdict, "errors": errors,
            "suggested_tests": tests, "command": "pytest " + " ".join(t["path"] for t in tests) if tests else ""}
