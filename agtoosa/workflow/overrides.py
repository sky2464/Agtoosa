"""Proposes, you approve: logged overrides of security and architecture concerns (DEV-223)."""

import datetime
import getpass
import hashlib
import json
import os
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

from agtoosa.core.findings import Finding
from agtoosa.security import approvals

DIR = Path(".agtoosa") / "overrides"
APPROVED = DIR / "approved.json"
LOG = DIR / "log.jsonl"
MAX_DAYS = 90


class OverrideError(ValueError):
    pass


def _today() -> datetime.date:
    return datetime.date.today()


def _id(rule: str, scope: str) -> str:
    return hashlib.sha256(f"{rule}|{scope}".encode()).hexdigest()[:10]


def _log(root: Path, entry: Dict[str, Any]) -> None:
    p = root / LOG
    p.parent.mkdir(parents=True, exist_ok=True)
    with p.open("a", encoding="utf-8") as fh:
        fh.write(json.dumps(entry, sort_keys=True) + "\n")


def propose(root: Path, rule: str, scope: str, reason: str, who: str = "agent") -> Dict[str, Any]:
    if not rule.startswith("AGT-") or not scope or len(reason.strip()) < 10:
        raise OverrideError("give a rule id (AGT-...), a path or glob scope, and a reason of at least 10 characters")
    oid = _id(rule, scope)
    path = root / DIR / "pending" / f"{oid}.json"
    path.parent.mkdir(parents=True, exist_ok=True)
    rec = {"id": oid, "rule": rule, "scope": scope, "reason": reason.strip()[:500], "proposed_by": who}
    path.write_text(json.dumps(rec, indent=1, sort_keys=True) + "\n", encoding="utf-8")
    _log(root, {"event": "proposed", "id": oid, "rule": rule, "scope": scope, "by": who})
    return rec


def pending(root: Path) -> List[Dict[str, Any]]:
    d = root / DIR / "pending"
    return [json.loads(p.read_text(encoding="utf-8")) for p in sorted(d.glob("*.json"))] if d.is_dir() else []


def approved(root: Path) -> List[Dict[str, Any]]:
    p = root / APPROVED
    try:
        return json.loads(p.read_text(encoding="utf-8")) if p.is_file() else []
    except ValueError as exc:
        raise OverrideError(f"{APPROVED} is damaged") from exc


def approve(root: Path, oid: str, days: int = 30, today: Optional[datetime.date] = None) -> Dict[str, Any]:
    approvals.require_human()
    if not 1 <= days <= MAX_DAYS:
        raise OverrideError(f"an override lasts 1 to {MAX_DAYS} days")
    src = root / DIR / "pending" / f"{oid}.json"
    if not src.is_file():
        raise OverrideError(f"no pending proposal '{oid}'")
    rec = json.loads(src.read_text(encoding="utf-8"))
    today = today or _today()
    rec.update(approved_by=getpass.getuser(), approved_on=today.isoformat(), expires=(today + datetime.timedelta(days=days)).isoformat())
    items = [r for r in approved(root) if r["id"] != oid] + [rec]
    p = root / APPROVED
    tmp = p.with_suffix(".tmp")
    tmp.write_text(json.dumps(items, indent=1, sort_keys=True) + "\n", encoding="utf-8")
    os.replace(tmp, p)
    src.unlink()
    _log(root, {"event": "approved", "id": oid, "rule": rec["rule"], "scope": rec["scope"], "by": rec["approved_by"], "expires": rec["expires"]})
    return rec


def revoke(root: Path, oid: str) -> None:
    approvals.require_human()
    items = approved(root)
    if not any(r["id"] == oid for r in items):
        raise OverrideError(f"no approved override '{oid}'")
    p = root / APPROVED
    p.write_text(json.dumps([r for r in items if r["id"] != oid], indent=1, sort_keys=True) + "\n", encoding="utf-8")
    _log(root, {"event": "revoked", "id": oid})


def active(root: Path, today: Optional[datetime.date] = None) -> List[Dict[str, Any]]:
    today = today or _today()
    return [r for r in approved(root) if datetime.date.fromisoformat(r["expires"]) >= today]


def _in_scope(scope: str, path: str) -> bool:
    from agtoosa.workflow import work_packages as wp
    return wp.owns(scope, path)


def partition_findings(root: Path, findings: List[Finding], today: Optional[datetime.date] = None) -> Tuple[List[Finding], List[Dict[str, Any]]]:
    """Findings still standing, and the ones an approved, unexpired override covers (each with the override that did)."""
    act = active(root, today)
    kept, covered = [], []
    for f in findings:
        hit = next((o for o in act if o["rule"] == f.rule_id and (o["scope"] == "*" or _in_scope(o["scope"], f.path))), None)
        if hit is None:
            kept.append(f)
        else:
            covered.append({"finding": f.to_dict(), "override": hit["id"], "approved_by": hit["approved_by"], "expires": hit["expires"]})
    return kept, covered
