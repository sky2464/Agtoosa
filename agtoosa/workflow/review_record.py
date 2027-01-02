"""The last architecture review: what it found, what it looked at and whether that is still the current code.

Studio, ``agtoosa next`` and the build loop read the same answer here (DEV-426, DEV-430).
"""

import datetime
import hashlib
import json
import subprocess
from pathlib import Path
from typing import Any, Dict, Optional

from agtoosa.core.security import redact_secrets
from agtoosa.graph.store import GraphStore

REVIEW_REASONS = 20
REVIEW_STATES = {"APPROVED": "passed", "WARNING": "warning", "BLOCKED": "blocked"}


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
