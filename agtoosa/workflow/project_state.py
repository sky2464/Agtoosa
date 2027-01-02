"""One shared project snapshot for the CLI, MCP and Studio (DEV-289).

The snapshot gathers the facts every view needs: the next step, graph health, plan health,
recent agent runs and the decisions waiting for a person. It is read-only and JSON friendly,
so a view renders it instead of computing its own next step.
"""

import json
from pathlib import Path
from typing import Any, Dict, List, Optional

from agtoosa.graph.store import GraphStore
from agtoosa.workflow import live_status, next_router, plan_health, project_manager, run_queue

SCHEMA = 1
DB_PATH = Path(".agtoosa") / "graph.db"
JOURNAL = Path(".agtoosa") / "runs.jsonl"
RECENT_RUNS = 20


def open_store(root: Path) -> Optional[GraphStore]:
    """The existing graph store, or None when the workspace has not been indexed yet."""
    path = root / DB_PATH
    return GraphStore(path) if path.exists() else None


def _graph_state(store: Optional[GraphStore]) -> Dict[str, Any]:
    if store is None:
        return {"built": False, "healthy": None, "stats": {}, "review": {"verdict": None, "findings": None}}
    try:
        stats = store.get_stats().to_dict()
    except Exception:
        stats = {}
    try:
        verdict = store.get_metadata("last_review_verdict")
        findings = store.get_metadata("last_review_findings_count")
    except Exception:
        verdict, findings = None, None
    review = {"verdict": verdict or None, "findings": int(findings) if findings and str(findings).isdigit() else None}
    healthy: Optional[bool] = True if review["verdict"] == "APPROVED" else (False if review["verdict"] else None)
    return {"built": True, "healthy": healthy, "stats": stats, "review": review}


def _plan_state(root: Path) -> Dict[str, Any]:
    try:
        return plan_health.health(root)
    except Exception as exc:  # a damaged plan must not stop the snapshot
        return {"score": None, "factors": [], "unknown_factors": [f"plan unreadable: {type(exc).__name__}"], "stories": 0}


def _recent_runs(root: Path) -> List[Dict[str, Any]]:
    path = root / JOURNAL
    if not path.is_file():
        return []
    try:
        lines = [line for line in path.read_text(encoding="utf-8").splitlines() if line.strip()]
    except OSError:
        return []
    records: List[Dict[str, Any]] = []
    for line in lines[-RECENT_RUNS:]:
        try:
            record = json.loads(line)
        except ValueError:
            continue
        if isinstance(record, dict):
            records.append(record)
    return records


def _runs_state(root: Path) -> Dict[str, Any]:
    active = live_status.agent_runs(root)
    try:
        queue = run_queue.status(root)
        queued = {"counts": queue["counts"], "paused": queue["paused"], "pause_reason": queue["pause_reason"]}
    except Exception:
        queued = {"counts": {}, "paused": None, "pause_reason": ""}
    return {"active": active, "recent": _recent_runs(root), "queue": queued}


def _waiting(root: Path) -> List[Dict[str, Any]]:
    try:
        return project_manager.pending_cards(root)
    except Exception:
        return []


def snapshot(root: Path, store: Optional[GraphStore] = None, story_id: Optional[str] = None,
             tributary: Optional[str] = None) -> Dict[str, Any]:
    """Build the shared read-only snapshot. Opens the existing graph only when one is on disk."""
    root = Path(root)
    if store is None:
        store = open_store(root)
    decision = next_router.decide(root, store, story_id=story_id, tributary=tributary)
    return {
        "schema": SCHEMA,
        "next": decision.to_dict(),
        "next_banner": decision.banner(),
        "graph": _graph_state(store),
        "plan": _plan_state(root),
        "runs": _runs_state(root),
        "waiting": _waiting(root),
    }
