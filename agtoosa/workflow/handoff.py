"""Handoff capsules and the result import gate (DEV-235)."""

import hashlib
import json
from pathlib import Path
from typing import Any, Dict, List, Optional

from agtoosa.core import safe_write
from agtoosa.security import policy as pol
from agtoosa.workflow import spec_model as sm
from agtoosa.workflow import work_packages as wp

DIR = Path(".agtoosa") / "handoffs"
PROTECTED = (".agtoosa/", ".git/")


class HandoffError(ValueError):
    pass


def _id(capsule: Dict[str, Any]) -> str:
    body = {k: v for k, v in capsule.items() if k != "capsule_id"}
    return hashlib.sha256(json.dumps(body, sort_keys=True).encode()).hexdigest()[:16]


def build(root: Path, story: str, files: Optional[List[str]] = None, max_files: int = 50, max_minutes: int = 60) -> Dict[str, Any]:
    spec = sm.read(root, story)
    owned = list(files or [])
    if not owned:
        owned = sorted({f for p in spec["packages"] for f in p["files"]})
    if not owned:
        raise HandoffError("no owned files: pass --files or add work packages to the spec")
    for pat in owned:
        if pat.startswith(PROTECTED) or pat.startswith("/") or ".." in Path(pat).parts:
            raise HandoffError(f"'{pat}' cannot be handed off (protected or outside the repository)")
    policy = pol.load(root)
    if policy is not None:
        for pat in owned:
            if "*" not in pat and not pol.check(policy, "path", pat, root).allow:
                raise HandoffError(f"policy does not allow work on {pat}")
    capsule: Dict[str, Any] = {
        "version": 1, "story": story, "title": spec["title"], "spec_sha": hashlib.sha256((root / spec["path"]).read_bytes()).hexdigest()[:16],
        "acceptance": spec["acs"], "tasks": [t for t in spec["tasks"] if not t["done"]], "owned_files": owned,
        "budget": {"max_files": max_files, "max_minutes": max_minutes}, "verify": spec["verify"] or ["agtoosa verify"]}
    capsule["capsule_id"] = _id(capsule)
    if safe_write.has_secret(json.dumps(capsule)):
        raise HandoffError("the capsule would contain something that looks like a credential; remove it from the spec first")
    return capsule


def check(capsule: Dict[str, Any], envelope: Dict[str, Any]) -> Dict[str, Any]:
    problems: List[Dict[str, str]] = []
    if capsule.get("capsule_id") != _id(capsule):
        problems.append({"kind": "tampered", "detail": "the capsule does not match its id", "blocking": "yes"})
    if envelope.get("capsule_id") != capsule.get("capsule_id"):
        problems.append({"kind": "wrong-capsule", "detail": "the result was produced for a different capsule", "blocking": "yes"})
    changed = [c for c in envelope.get("changed_files", []) if isinstance(c, str)]
    for f in changed:
        if not any(wp.owns(p, f) for p in capsule["owned_files"]):
            problems.append({"kind": "out-of-scope", "detail": f"{f} is outside the owned files", "blocking": "yes"})
    if len(changed) > capsule["budget"]["max_files"]:
        problems.append({"kind": "scope-creep", "detail": f"{len(changed)} files changed; the budget is {capsule['budget']['max_files']}", "blocking": "yes"})
    proofs = {e.get("ac"): e.get("proof") for e in envelope.get("evidence", []) if isinstance(e, dict)}
    for ac in capsule["acceptance"]:
        if not proofs.get(ac["id"]):
            problems.append({"kind": "missing-evidence", "detail": f"{ac['id']} has no evidence", "blocking": "yes"})
    ran = {c.get("cmd"): c.get("exit_code") for c in envelope.get("commands", []) if isinstance(c, dict)}
    for cmd in capsule["verify"]:
        if cmd not in ran:
            problems.append({"kind": "verify-not-run", "detail": f"`{cmd}` was not run", "blocking": "yes"})
        elif ran[cmd] != 0:
            problems.append({"kind": "verify-failed", "detail": f"`{cmd}` exited {ran[cmd]}", "blocking": "yes"})
    if safe_write.has_secret(json.dumps(envelope)):
        problems.append({"kind": "secret", "detail": "the result contains something that looks like a credential", "blocking": "yes"})
    return {"ok": not problems, "problems": problems}


def accept(root: Path, capsule: Dict[str, Any], envelope: Dict[str, Any]) -> Path:
    res = check(capsule, envelope)
    if not res["ok"]:
        raise HandoffError("not accepted: " + "; ".join(p["detail"] for p in res["problems"][:3]))
    path = root / DIR / f"{capsule['story']}.accepted.json"
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps({"capsule_id": capsule["capsule_id"], "story": capsule["story"], "changed_files": sorted(envelope.get("changed_files", []))},
                               indent=2, sort_keys=True) + "\n", encoding="utf-8")
    return path
