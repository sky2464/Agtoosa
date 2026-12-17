"""Scheduled maintainer routine: multi-repo review with a circuit breaker and cross-run memory (DEV-251).

The routine itself is a pure planner. It takes a manifest (``docs/maintainer/manifest.yml``), the state left by the last run
(``docs/maintainer/state.json``) and *facts* gathered by the caller (head sha and open PR count per repo), and returns what to do:
review range per repo, issues allowed to be filed, which repos are blocked by the breaker, and exactly one repo to carry fix work.
Gathering facts and posting results (for example with ``gh``) stays with the scheduler, so the plan is deterministic and testable.

Public repos never get private details: their report lines carry counts only.
"""

import datetime
import hashlib
import json
from pathlib import Path
from typing import Any, Dict, List, Optional

from agtoosa.security import policy as pol

MANIFEST = Path("docs") / "maintainer" / "manifest.yml"
STATE = Path("docs") / "maintainer" / "state.json"
PROFILES = ("library", "app", "docs", "infra")
VISIBILITY = ("public", "private")
REPORT_DETAIL = ("counts", "full")
KEYS = {"profile", "visibility", "max_open_prs", "max_issues_per_run", "report"}


class MaintainerError(ValueError):
    pass


def validate(manifest: Dict[str, Any]) -> List[str]:
    errors: List[str] = []
    repos = manifest.get("repos")
    if not isinstance(repos, dict) or not repos:
        return ["manifest needs a non-empty 'repos' mapping"]
    for name, cfg in repos.items():
        if "/" not in str(name):
            errors.append(f"{name}: repo name must be owner/name")
        if not isinstance(cfg, dict):
            errors.append(f"{name}: must be a mapping")
            continue
        extra = set(cfg) - KEYS
        if extra:
            errors.append(f"{name}: unknown keys {sorted(extra)}")
        if cfg.get("profile") not in PROFILES:
            errors.append(f"{name}: profile must be one of {', '.join(PROFILES)}")
        if cfg.get("visibility") not in VISIBILITY:
            errors.append(f"{name}: visibility must be public or private")
        cap = cfg.get("max_open_prs")
        if not isinstance(cap, int) or isinstance(cap, bool) or cap < 0:
            errors.append(f"{name}: max_open_prs must be an integer of 0 or more")
        per = cfg.get("max_issues_per_run", 3)
        if not isinstance(per, int) or isinstance(per, bool) or per < 0:
            errors.append(f"{name}: max_issues_per_run must be an integer of 0 or more")
        detail = cfg.get("report", "counts")
        if detail not in REPORT_DETAIL:
            errors.append(f"{name}: report must be counts or full")
        if cfg.get("visibility") == "public" and detail == "full":
            errors.append(f"{name}: a public repo cannot have a 'full' report (it would expose details publicly)")
    return errors


def load_manifest(root: Path) -> Dict[str, Any]:
    path = root / MANIFEST
    if not path.is_file():
        raise MaintainerError(f"{MANIFEST} does not exist")
    try:
        data = pol.parse_yaml(path.read_text(encoding="utf-8"))
    except pol.PolicyError as exc:
        raise MaintainerError(f"{MANIFEST}: {exc}") from exc
    errors = validate(data)
    if errors:
        raise MaintainerError("manifest is invalid: " + "; ".join(errors))
    return data


def load_state(root: Path) -> Dict[str, Any]:
    path = root / STATE
    if not path.is_file():
        return {"version": 1, "rotation": 0, "repos": {}}
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except ValueError as exc:
        raise MaintainerError(f"{STATE} is damaged: {exc}") from exc


def fingerprint(repo: str, title: str) -> str:
    return hashlib.sha256(f"{repo}|{' '.join(title.lower().split())}".encode()).hexdigest()[:16]


def plan(manifest: Dict[str, Any], state: Dict[str, Any], facts: Dict[str, Any], findings: Optional[Dict[str, List[str]]] = None) -> Dict[str, Any]:
    """What to do this run. ``facts``: {repo: {head_sha, open_prs}}. ``findings``: {repo: [issue titles]} from the read-only review."""
    findings = findings or {}
    names = sorted(manifest["repos"])
    out_repos: Dict[str, Any] = {}
    for name in names:
        cfg, fact = manifest["repos"][name], facts.get(name)
        prior = state.get("repos", {}).get(name, {})
        if not isinstance(fact, dict) or "head_sha" not in fact or "open_prs" not in fact:
            out_repos[name] = {"action": "skip", "reason": "no facts gathered for this repo", "writes_allowed": False}
            continue
        breaker = fact["open_prs"] >= cfg["max_open_prs"]
        known = set(prior.get("filed", []))
        new = [t for t in dict.fromkeys(findings.get(name, [])) if fingerprint(name, t) not in known]
        allowed = [] if breaker else new[: cfg.get("max_issues_per_run", 3)]
        out_repos[name] = {
            "action": "review", "review_from": prior.get("last_reviewed_sha"), "review_to": fact["head_sha"],
            "up_to_date": prior.get("last_reviewed_sha") == fact["head_sha"],
            "breaker_open": breaker, "writes_allowed": not breaker,
            "breaker_reason": f"{fact['open_prs']} open PRs, cap {cfg['max_open_prs']}" if breaker else "",
            "issues_to_file": allowed, "issues_deferred": len(new) - len(allowed), "issues_deduped": len(findings.get(name, [])) - len(new),
        }
    start = state.get("rotation", 0) % max(len(names), 1)
    fix_repo = None
    for k in range(len(names)):
        name = names[(start + k) % len(names)]
        if out_repos[name]["action"] == "review" and out_repos[name]["writes_allowed"]:
            fix_repo = name
            break
    for name in names:
        out_repos[name]["carries_fix_work"] = name == fix_repo
    return {"repos": out_repos, "fix_repo": fix_repo, "next_rotation": ((names.index(fix_repo) + 1) % len(names)) if fix_repo else start}


def apply_results(state: Dict[str, Any], run_plan: Dict[str, Any], filed: Dict[str, List[str]], manifest: Dict[str, Any],
                  now: Optional[datetime.datetime] = None) -> Dict[str, Any]:
    """New state after a run: advance last-reviewed shas, remember filed fingerprints, rotate the fix repo."""
    now = now or datetime.datetime.now(datetime.timezone.utc)
    new = json.loads(json.dumps(state))
    new.setdefault("repos", {})
    for name, r in run_plan["repos"].items():
        if r["action"] != "review":
            continue
        entry = new["repos"].setdefault(name, {})
        entry["last_reviewed_sha"] = r["review_to"]
        entry["last_run"] = now.isoformat()
        entry["filed"] = sorted(set(entry.get("filed", [])) | {fingerprint(name, t) for t in filed.get(name, [])})
    new["rotation"] = run_plan["next_rotation"]
    return new


def report(manifest: Dict[str, Any], run_plan: Dict[str, Any], day: str) -> str:
    lines = [f"# Maintainer report {day}", ""]
    for name, r in run_plan["repos"].items():
        cfg = manifest["repos"][name]
        if r["action"] == "skip":
            lines.append(f"- {name}: skipped ({r['reason']})")
            continue
        head = f"- {name}: reviewed to {str(r['review_to'])[:8]}"
        if r["breaker_open"]:
            head += f"; circuit breaker open ({r['breaker_reason']}), no writes"
        if cfg["visibility"] == "public" or cfg.get("report", "counts") == "counts":
            head += f"; {len(r['issues_to_file'])} issue(s) to file, {r['issues_deferred']} deferred, {r['issues_deduped']} already filed"
        else:
            head += "; to file: " + (", ".join(r["issues_to_file"]) or "none")
        if r["carries_fix_work"]:
            head += "; carries this run's fix work"
        lines.append(head)
    return "\n".join(lines) + "\n"
