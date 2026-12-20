"""Snapshot-bound outputs and targeted refresh (DEV-273 AC-3).

Answers, wiki pages and context packs are recorded with the snapshot id they were
built from and the source paths they cite. When sources change, only outputs that
cite a changed path are refreshed; an output that cannot be refreshed is marked
stale and consumers fall back to inspecting the cited sources.
"""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any, Callable, Dict, Iterable, List, Optional

KINDS = ("answer", "wiki", "context_pack")
FRESH, STALE = "fresh", "stale"

Regenerator = Callable[[Dict[str, Any]], Optional[Dict[str, Any]]]


def bind_output(kind: str, key: str, snapshot_id: str, sources: Iterable[str]) -> Dict[str, Any]:
    if kind not in KINDS:
        raise ValueError(f"unknown output kind: {kind}")
    return {"kind": kind, "key": key, "snapshot": snapshot_id, "sources": sorted(set(sources)), "status": FRESH}


def resolve_output(record: Dict[str, Any], current_snapshot: str) -> Dict[str, Any]:
    """What a consumer should do with an output: use it, or inspect its sources."""
    fresh = record.get("status") == FRESH and record.get("snapshot") == current_snapshot
    return {"kind": record["kind"], "key": record["key"], "snapshot": record.get("snapshot"),
            "freshness": FRESH if fresh else STALE,
            "action": "use" if fresh else "inspect_source",
            "sources": [] if fresh else record.get("sources", [])}


class OutputLedger:
    """Persisted bindings, one JSON file; absent or corrupt files read as empty."""

    def __init__(self, path: Path):
        self.path = path
        self.records: Dict[str, Dict[str, Any]] = {}
        try:
            data = json.loads(path.read_text(encoding="utf-8"))
            for r in data.get("outputs", []):
                self.records[f"{r['kind']}:{r['key']}"] = r
        except (OSError, ValueError, KeyError, AttributeError, TypeError):
            self.records = {}

    def record_output(self, record: Dict[str, Any]) -> None:
        self.records[f"{record['kind']}:{record['key']}"] = record

    def save(self) -> None:
        self.path.parent.mkdir(parents=True, exist_ok=True)
        self.path.write_text(json.dumps({"outputs": sorted(self.records.values(), key=lambda r: (r["kind"], r["key"]))},
                                        indent=2), encoding="utf-8")

    def affected_by(self, changed_paths: Iterable[str]) -> List[Dict[str, Any]]:
        changed = set(changed_paths)
        return [r for r in self.records.values() if changed & set(r.get("sources", []))]

    def refresh_affected(self, changed_paths: Iterable[str], snapshot_id: str,
                         regenerators: Dict[str, Regenerator]) -> Dict[str, List[str]]:
        """Regenerate only outputs citing a changed path; unrefreshable ones become stale."""
        report: Dict[str, List[str]] = {"refreshed": [], "stale": [], "untouched": []}
        affected = {f"{r['kind']}:{r['key']}" for r in self.affected_by(changed_paths)}
        for ident, rec in self.records.items():
            if ident not in affected:
                report["untouched"].append(ident)
                continue
            gen = regenerators.get(rec["kind"])
            new = None
            if gen is not None:
                try:
                    new = gen(rec)
                except Exception:
                    new = None
            if new is None:
                rec["status"] = STALE
                report["stale"].append(ident)
            else:
                self.records[ident] = bind_output(rec["kind"], rec["key"], snapshot_id, new.get("sources", rec["sources"]))
                report["refreshed"].append(ident)
        return report
