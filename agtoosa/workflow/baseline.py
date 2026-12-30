"""Frozen baseline, drift impact and adaptive rigor suggestion (DEV-239). Offline and deterministic."""

import hashlib
import json
import os
from pathlib import Path
from typing import Any, Callable, Dict, List, Optional

from agtoosa.core import schema_check

BASELINE = Path(".agtoosa") / "baseline.json"
CONFIG = Path(".agtoosa") / "rigor.json"
SKIP = {".git", ".agtoosa", "node_modules", "__pycache__", ".venv", "venv", ".mypy_cache", ".pytest_cache"}
DEEP = ("agtoosa/core/", "agtoosa/security/", ".github/workflows/", "pyproject.toml")
LIGHT_PARTS = ("docs/", "tests/", "README", "CHANGELOG")


class BaselineError(ValueError):
    pass


def snapshot(root: Path) -> Dict[str, str]:
    out: Dict[str, str] = {}
    for dirpath, dirs, files in os.walk(root):
        dirs[:] = sorted(d for d in dirs if d not in SKIP)
        for name in sorted(files):
            p = Path(dirpath) / name
            if p.is_symlink():
                continue
            try:
                out[p.relative_to(root).as_posix()] = hashlib.sha256(p.read_bytes()).hexdigest()[:20]
            except OSError:
                continue
    return out


def freeze(root: Path) -> Path:
    doc = {"version": 1, "files": snapshot(root)}
    schema_check.require_contract("drift-baseline", doc)
    path = root / BASELINE
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(doc, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    return path


def load(root: Path) -> Dict[str, str]:
    path = root / BASELINE
    if not path.is_file():
        raise BaselineError("no baseline; run `agtoosa baseline freeze` first")
    try:
        return json.loads(path.read_text(encoding="utf-8"))["files"]
    except (ValueError, KeyError) as exc:
        raise BaselineError(f"{BASELINE} is damaged") from exc


def drift(root: Path) -> Dict[str, List[str]]:
    base, now = load(root), snapshot(root)
    return {"added": sorted(set(now) - set(base)), "removed": sorted(set(base) - set(now)),
            "changed": sorted(f for f in set(now) & set(base) if now[f] != base[f])}


def assess(root: Path, dependents: Optional[Callable[[str], List[str]]] = None,
           found: Optional[Dict[str, List[str]]] = None) -> Dict[str, Any]:
    """``found`` is drift another provider measured; without it the files on disk are compared (DEV-336)."""
    d = drift(root) if found is None else found
    touched = d["added"] + d["changed"] + d["removed"]
    impact = {f: len(dependents(f)) for f in d["changed"] + d["removed"] if dependents} if dependents else {}
    reasons: List[str] = []
    if not touched:
        rigor = "light"
        reasons.append("nothing changed since the baseline")
    elif all(f.startswith(LIGHT_PARTS) or f.endswith(".md") for f in touched):
        rigor = "light"
        reasons.append("only documentation and tests changed")
    else:
        rigor = "normal"
        if any(f.startswith(DEEP) for f in touched):
            rigor = "deep"
            reasons.append("core, security, CI or packaging files changed")
        if d["removed"]:
            rigor = "deep"
            reasons.append("files were removed")
        if len(touched) > 25:
            rigor = "deep"
            reasons.append(f"{len(touched)} files changed")
        hot = sorted(f for f, n in impact.items() if n >= 5)
        if hot:
            rigor = "deep"
            reasons.append("high blast radius: " + ", ".join(hot[:3]))
    report = {"drift": d, "impact": impact, "rigor": rigor, "reasons": reasons, "blocking": blocks(root, rigor)}
    schema_check.require_contract("drift-report", report)
    return report


def blocks(root: Path, rigor: str) -> bool:
    """The suggestion never blocks unless the project opts in with {"block_on": "deep"}."""
    path = root / CONFIG
    if not path.is_file():
        return False
    try:
        return json.loads(path.read_text(encoding="utf-8")).get("block_on") == rigor
    except ValueError:
        return False


def changed_since(root: Path, paths: List[str]) -> List[str]:
    d = drift(root)
    moved = set(d["added"]) | set(d["changed"]) | set(d["removed"])
    return [p for p in paths if p in moved]
