"""One shared project snapshot for the CLI, MCP and Studio (DEV-289).

The snapshot gathers the facts every view needs: the next step, graph health, plan health,
recent agent runs and the decisions waiting for a person. It is read-only and JSON friendly,
so a view renders it instead of computing its own next step.
"""

import datetime
import hashlib
import json
import subprocess
from pathlib import Path
from typing import Any, Dict, List, Optional

from agtoosa.core.security import redact_secrets
from agtoosa.graph.store import GraphStore
from agtoosa.workflow import live_status, next_router, plan_health, project_manager, run_queue

SCHEMA = 1
DB_PATH = Path(".agtoosa") / "graph.db"
JOURNAL = Path(".agtoosa") / "runs.jsonl"
RECENT_RUNS = 20
REVIEW_REASONS = 20
REVIEW_STATES = {"APPROVED": "passed", "WARNING": "warning", "BLOCKED": "blocked"}


def open_store(root: Path) -> Optional[GraphStore]:
    """The existing graph store, or None when the workspace has not been indexed yet."""
    path = root / DB_PATH
    return GraphStore(path) if path.exists() else None


def _head(root: Path) -> str:
    """The current commit, or an empty string outside Git."""
    try:
        done = subprocess.run(["git", "rev-parse", "--verify", "HEAD"], cwd=root, capture_output=True, text=True,
                              encoding="utf-8", errors="replace", timeout=10)
    except (subprocess.SubprocessError, OSError):
        return ""
    return done.stdout.strip() if done.returncode == 0 else ""


def _index_digest(store: GraphStore) -> str:
    """One value for the indexed code. Rebuilding an unchanged workspace keeps it the same."""
    digest = hashlib.sha256()
    with store.read_snapshot() as conn:
        for path, content in conn.execute("SELECT path, content_hash FROM file_fingerprints ORDER BY path"):
            digest.update(f"{path}\0{content}\n".encode("utf-8", "replace"))
    return digest.hexdigest()


def record_review(store: GraphStore, root: Path, report: Any) -> None:
    """Save a review with its reasons and what it looked at (DEV-426)."""
    reasons = [{"severity": f.severity, "category": f.category, "message": redact_secrets(f.message),
                "path": redact_secrets(f.symbol_or_path)}
               for f in sorted(report.findings, key=lambda f: {"ERROR": 0, "WARNING": 1}.get(f.severity, 2))]
    for key, value in (("at", datetime.datetime.now().isoformat()), ("verdict", report.verdict),
                       ("findings_count", str(len(report.findings))), ("commit", _head(Path(root))),
                       ("index", _index_digest(store)), ("reasons", json.dumps(reasons[:REVIEW_REASONS]))):
        store.set_metadata(f"last_review_{key}", value)


def review_state(store: Optional[GraphStore], root: Path) -> Dict[str, Any]:
    """The last review as every screen shows it. ``state`` is the only field that says how it went:
    passed, warning, blocked, outdated, unknown (too old to check) or missing."""
    review: Dict[str, Any] = {"state": "missing", "verdict": None, "findings": None, "at": None, "reasons": []}
    if store is None:
        return review
    try:
        saved = {key: store.get_metadata(f"last_review_{key}")
                 for key in ("at", "verdict", "findings_count", "commit", "index", "reasons")}
        if not saved["verdict"]:
            return review
        count = saved["findings_count"]
        review.update(verdict=saved["verdict"], at=saved["at"], state="unknown",
                      findings=int(count) if count and str(count).isdigit() else None)
        try:
            reasons = json.loads(saved["reasons"] or "[]")
            review["reasons"] = [r for r in reasons if isinstance(r, dict)] if isinstance(reasons, list) else []
        except ValueError:
            pass  # damaged reasons never hide the verdict
        if saved["commit"] is not None and saved["index"] is not None:
            current = saved["commit"] == _head(Path(root)) and saved["index"] == _index_digest(store)
            review["state"] = REVIEW_STATES.get(saved["verdict"], "unknown") if current else "outdated"
    except Exception:  # an unreadable graph must not stop the snapshot
        review["state"] = "unknown"
    return review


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
