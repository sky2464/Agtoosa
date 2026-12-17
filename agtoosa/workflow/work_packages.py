"""Work-package DAG, ownership checks and worktree lanes with sequential fallback (DEV-236)."""

import fnmatch
import json
import os
import subprocess
from pathlib import Path
from typing import Any, Dict, List, Optional

LANES = Path(".agtoosa") / "lanes"
GLOB = set("*?[")


class LaneError(ValueError):
    pass


def _prefix(pattern: str) -> str:
    if pattern.endswith("/"):
        return pattern
    p = pattern
    for tail in ("/**", "/*"):
        if p.endswith(tail):
            return p[: -len(tail)] + "/"
    return p


def _exact(pattern: str) -> bool:
    return not (GLOB & set(pattern))


def _lit(pattern: str) -> str:
    """Literal part of a pattern, up to the first wildcard."""
    for k, ch in enumerate(pattern):
        if ch in GLOB:
            return pattern[:k]
    return pattern


def owns(pattern: str, path: str) -> bool:
    if _exact(pattern):
        return path == pattern or (pattern.endswith("/") and path.startswith(pattern)) or path.startswith(pattern + "/")
    pre = _prefix(pattern)
    return fnmatch.fnmatch(path, pattern) or (pre.endswith("/") and path.startswith(pre))


def overlap(a: str, b: str) -> bool:
    """Whether two ownership patterns can match the same file. Conservative for two wildcards."""
    if a == b:
        return True
    pa, pb = _prefix(a), _prefix(b)
    a_dir, b_dir = pa.endswith("/"), pb.endswith("/")
    if a_dir and b_dir:
        return pa.startswith(pb) or pb.startswith(pa)
    if a_dir or b_dir:
        d, o = (pa, b) if a_dir else (pb, a)
        lit = _lit(_prefix(o))
        return lit.startswith(d) or d.startswith(lit)
    if _exact(a) and _exact(b):
        return a == b
    if _exact(a) or _exact(b):
        exact, other = (a, b) if _exact(a) else (b, a)
        return owns(other, exact)
    la, lb = _lit(pa), _lit(pb)
    return la.startswith(lb) or lb.startswith(la)


def validate(packages: List[Dict[str, Any]]) -> List[str]:
    errors: List[str] = []
    ids = {p["id"] for p in packages}
    for p in packages:
        if not p["files"]:
            errors.append(f"{p['id']} owns no files")
        for d in p["depends"]:
            if d not in ids:
                errors.append(f"{p['id']} depends on unknown package {d}")
    for i, a in enumerate(packages):
        for b in packages[i + 1:]:
            hit = [(x, y) for x in a["files"] for y in b["files"] if overlap(x, y)]
            if hit and b["id"] not in a["depends"] and a["id"] not in b["depends"]:
                errors.append(f"{a['id']} and {b['id']} both own {hit[0][0]} / {hit[0][1]} and are not ordered")
    if not errors:
        try:
            order(packages)
        except LaneError as exc:
            errors.append(str(exc))
    return errors


def order(packages: List[Dict[str, Any]]) -> List[List[str]]:
    """Merge order as levels: packages in one level can run in parallel."""
    deps = {p["id"]: set(p["depends"]) for p in packages}
    done: set = set()
    levels: List[List[str]] = []
    while len(done) < len(deps):
        ready = sorted(i for i, d in deps.items() if i not in done and d <= done)
        if not ready:
            raise LaneError("work-package dependency cycle among " + ", ".join(sorted(set(deps) - done)))
        levels.append(ready)
        done |= set(ready)
    return levels


def _git(root: Path, *args: str) -> subprocess.CompletedProcess:
    return subprocess.run(["git", "-C", str(root), *args], capture_output=True, text=True, timeout=60)


def can_use_worktrees(root: Path) -> Optional[str]:
    """None when lanes can be used, otherwise the reason to fall back to sequential."""
    if os.environ.get("AGTOOSA_LANES") == "off":
        return "lanes disabled by AGTOOSA_LANES=off"
    try:
        if _git(root, "worktree", "list").returncode != 0:
            return "git worktrees are not available here"
    except (OSError, subprocess.TimeoutExpired):
        return "git is not available"
    return None


def write_log(root: Path, entry: Dict[str, Any]) -> None:
    path = root / LANES / "log.jsonl"
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("a", encoding="utf-8") as fh:
        fh.write(json.dumps(entry, sort_keys=True) + "\n")


def lane_name(story: str, wp: str) -> str:
    return f"{story}-{wp}".lower()


def plan(root: Path, story: str, packages: List[Dict[str, Any]]) -> Dict[str, Any]:
    errors = validate(packages)
    if errors:
        raise LaneError("; ".join(errors))
    levels = order(packages)
    reason = can_use_worktrees(root)
    if reason:
        flat = [i for lvl in levels for i in lvl]
        write_log(root, {"story": story, "mode": "sequential", "reason": reason})
        return {"mode": "sequential", "reason": reason, "levels": [[i] for i in flat]}
    return {"mode": "parallel", "reason": "", "levels": levels}


def create(root: Path, story: str, wp: str) -> Path:
    if _git(root, "rev-parse", "--git-dir").returncode != 0:
        raise LaneError("not a git repository")
    name = lane_name(story, wp)
    path = root / LANES / name
    if path.exists():
        raise LaneError(f"lane {name} already exists")
    res = _git(root, "worktree", "add", "-b", f"agtoosa/lane/{name}", str(path))
    if res.returncode != 0:
        raise LaneError(res.stderr.strip().splitlines()[-1] if res.stderr.strip() else "git worktree add failed")
    write_log(root, {"story": story, "package": wp, "action": "create", "lane": name})
    return path


def status(root: Path) -> List[Dict[str, Any]]:
    out = []
    base = root / LANES
    for d in sorted(p for p in base.iterdir() if p.is_dir()) if base.is_dir() else []:
        s = _git(d, "status", "--porcelain")
        ahead = _git(d, "rev-list", "--count", "HEAD", "^HEAD@{upstream}") if False else None
        out.append({"lane": d.name, "dirty": bool(s.stdout.strip()), "branch": _git(d, "rev-parse", "--abbrev-ref", "HEAD").stdout.strip(), "ahead": ahead})
    return out


def merge(root: Path, story: str, packages: List[Dict[str, Any]], cleanup: bool = False) -> List[str]:
    """Merge lane branches in dependency order into the current branch. Never merges into a dirty tree."""
    if _git(root, "status", "--porcelain", "--untracked-files=no").stdout.strip():
        raise LaneError("the working tree has uncommitted changes; commit or stash first")
    merged: List[str] = []
    for level in order(packages):
        for wp in level:
            name = lane_name(story, wp)
            if _git(root, "rev-parse", "--verify", f"agtoosa/lane/{name}").returncode != 0:
                raise LaneError(f"no lane for {wp}; create it first")
            res = _git(root, "merge", "--no-ff", "-m", f"merge lane {name}", f"agtoosa/lane/{name}")
            if res.returncode != 0:
                _git(root, "merge", "--abort")
                raise LaneError(f"merging {name} conflicted and was aborted; merged so far: {', '.join(merged) or 'nothing'}")
            merged.append(wp)
            write_log(root, {"story": story, "package": wp, "action": "merge", "lane": name})
            if cleanup:
                _git(root, "worktree", "remove", "--force", str(root / LANES / name))
                _git(root, "branch", "-D", f"agtoosa/lane/{name}")
    return merged
