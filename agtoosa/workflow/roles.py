"""Role agents, specialists and per-job model routing (DEV-182, DEV-334). Tiers are fixed; model names come from the project's config."""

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
# The specialist guide of AgToosa-legacy (DEV-334): four job lanes and four review personas. ``commands``
# are what the specialist runs; ``edits`` says whether it may change files.
SPECIALISTS: Dict[str, Dict[str, Any]] = {
    "research": {"kind": "job", "tier": "standard", "edits": False, "purpose": "Read code and docs and return cited findings.",
                 "commands": ["query", "graph explain", "graph impact", "context compile"]},
    "plan": {"kind": "job", "tier": "deep", "edits": True, "purpose": "Draft the spec, its criteria and its tasks from the findings.",
             "commands": ["spec new", "spec analyze", "release plan"]},
    "build": {"kind": "job", "tier": "standard", "edits": True, "purpose": "Implement one approved task, test first.",
              "commands": ["next dry", "build", "test"]},
    "check": {"kind": "job", "tier": "fast", "edits": False, "purpose": "Run tests and gates and report. Never fixes.",
              "commands": ["review --strict", "verify", "evidence check"]},
    "security": {"kind": "review", "tier": "deep", "edits": False, "purpose": "Look for exposed secrets, unsafe input and risky packages.",
                 "commands": ["compliance", "deps", "review --cross-model"]},
    "engineering": {"kind": "review", "tier": "deep", "edits": False, "purpose": "Judge structure, dependencies and maintainability.",
                    "commands": ["review --diff", "review boundaries", "structure"]},
    "product": {"kind": "review", "tier": "standard", "edits": False, "purpose": "Check the change against the goal and the plan.",
                "commands": ["goal", "status plan", "ship --readiness"]},
    "qa": {"kind": "review", "tier": "fast", "edits": False, "purpose": "Map criteria to tests and find what is not covered.",
           "commands": ["qa plan", "qa run", "evidence status"]},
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


def specialists() -> List[Dict[str, Any]]:
    """The specialist lanes and the commands each one uses, job lanes first."""
    return [{"specialist": name, **SPECIALISTS[name], "commands": [f"agtoosa {c}" for c in SPECIALISTS[name]["commands"]]}
            for name in SPECIALISTS]
