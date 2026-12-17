"""Role agents and per-job model routing (DEV-182). Tiers are fixed; model names come from the project's config."""

import json
import re
from pathlib import Path
from typing import Any, Dict, List

CONFIG = Path(".agtoosa") / "roles.json"
TIERS = ("fast", "standard", "deep")
ROLE = re.compile(r"^[a-z][a-z0-9-]{0,40}$")
BUILTIN: Dict[str, Dict[str, Any]] = {
    "planner": {"tier": "deep", "jobs": ["spec", "plan", "architecture"], "purpose": "Turn a goal into a spec with criteria and tasks."},
    "builder": {"tier": "standard", "jobs": ["build", "task", "refactor"], "purpose": "Implement one task at a time, test first."},
    "reviewer": {"tier": "deep", "jobs": ["review", "security"], "purpose": "Judge a change against the criteria and the gates."},
    "tester": {"tier": "fast", "jobs": ["qa", "debug"], "purpose": "Run checks, reproduce failures, report evidence."},
    "explorer": {"tier": "fast", "jobs": ["explore", "query", "summarize"], "purpose": "Read and answer; never edits."},
    "releaser": {"tier": "fast", "jobs": ["ship", "release", "changelog"], "purpose": "Prepare a release with the readiness checks."},
}


class RoleError(ValueError):
    pass


def load(root: Path) -> Dict[str, Any]:
    p = root / CONFIG
    try:
        user = json.loads(p.read_text(encoding="utf-8")) if p.is_file() else {}
    except ValueError as exc:
        raise RoleError(f"{CONFIG} is not valid JSON") from exc
    roles = {k: dict(v) for k, v in BUILTIN.items()}
    for name, spec in (user.get("roles") or {}).items():
        if not ROLE.match(name) or not isinstance(spec, dict):
            raise RoleError(f"bad role '{name}'")
        if spec.get("tier", "standard") not in TIERS:
            raise RoleError(f"{name}: tier must be one of {', '.join(TIERS)}")
        roles[name] = {**roles.get(name, {"jobs": [], "purpose": ""}), **spec}
        roles[name].setdefault("tier", "standard")
    models = {t: m for t, m in (user.get("models") or {}).items() if t in TIERS and isinstance(m, str)}
    return {"roles": roles, "models": models}


def route(root: Path, job: str) -> Dict[str, Any]:
    cfg = load(root)
    for name in sorted(cfg["roles"]):
        r = cfg["roles"][name]
        if job in r.get("jobs", []):
            return {"job": job, "role": name, "tier": r["tier"], "model": cfg["models"].get(r["tier"]), "fallback": False}
    return {"job": job, "role": "builder", "tier": cfg["roles"]["builder"]["tier"], "model": cfg["models"].get(cfg["roles"]["builder"]["tier"]), "fallback": True}


def table(root: Path) -> List[Dict[str, Any]]:
    cfg = load(root)
    return [{"role": n, "tier": r["tier"], "model": cfg["models"].get(r["tier"]), "jobs": r.get("jobs", []), "purpose": r.get("purpose", "")} for n, r in sorted(cfg["roles"].items())]
