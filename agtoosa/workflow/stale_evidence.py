"""Stale-evidence tracking: a recorded result is stale when any input it depended on changed (DEV-218)."""

import hashlib
import json
import os
from pathlib import Path
from typing import Any, Dict, List

STORE = Path(".agtoosa") / "evidence" / "records.json"


class StaleError(ValueError):
    pass


def _hash(root: Path, rel: str) -> str:
    p = root / rel
    if ".." in Path(rel).parts or rel.startswith("/"):
        raise StaleError(f"'{rel}' is outside the repository")
    return hashlib.sha256(p.read_bytes()).hexdigest()[:20] if p.is_file() else "missing"


def load(root: Path) -> Dict[str, Any]:
    p = root / STORE
    try:
        return json.loads(p.read_text(encoding="utf-8")) if p.is_file() else {}
    except ValueError as exc:
        raise StaleError(f"{STORE} is damaged") from exc


def _save(root: Path, data: Dict[str, Any]) -> None:
    p = root / STORE
    p.parent.mkdir(parents=True, exist_ok=True)
    tmp = p.with_suffix(".tmp")
    tmp.write_text(json.dumps(data, indent=1, sort_keys=True) + "\n", encoding="utf-8")
    os.replace(tmp, p)


def record(root: Path, key: str, inputs: List[str], result: str) -> Dict[str, Any]:
    if not key or not inputs:
        raise StaleError("a key and at least one input are required")
    data = load(root)
    data[key] = {"inputs": {i: _hash(root, i) for i in sorted(set(inputs))}, "result": result[:500]}
    _save(root, data)
    return data[key]


def stale(root: Path) -> List[Dict[str, Any]]:
    out = []
    for key, rec in sorted(load(root).items()):
        changed = sorted(i for i, h in rec["inputs"].items() if _hash(root, i) != h)
        if changed:
            out.append({"key": key, "changed_inputs": changed, "result": rec["result"], "action": "reevaluate and record again"})
    return out


def forget(root: Path, key: str) -> bool:
    data = load(root)
    if key not in data:
        return False
    del data[key]
    _save(root, data)
    return True
