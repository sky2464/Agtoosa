"""Work-package DAG, ownership checks and worktree lanes with sequential fallback (DEV-236).

Packages that nothing orders but that are coupled in the code graph go into separate waves (DEV-340). Merging a lane
lives in ``lane_gate``, which checks the lane first.
"""

import fnmatch
import json
import os
import re
import subprocess
from pathlib import Path
from typing import Any, Dict, List, Optional, Set

from agtoosa.core.security import is_sensitive_filename
from agtoosa.workflow import roles

LANES = Path(".agtoosa") / "lanes"
PACKAGE_ID = re.compile(r"WP-[A-Za-z0-9][A-Za-z0-9_-]*(?:\.[A-Za-z0-9_-]+)*")
GLOB = set("*?[")
DEPENDENCY_EDGES = {
    "imports", "references", "calls", "inherits", "implements", "depends_on", "uses", "extends", "includes",
    "renders", "routes_to", "re_exports",
}
NON_DEPENDENCY_EDGES = {"contains", "verifies", "evidenced_by", "documents", "defined_in"} 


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
        if not PACKAGE_ID.fullmatch(p["id"]):
            errors.append(f"package id '{p['id']}' must look like WP-1")
        if p.get("tier") and p["tier"] not in roles.TIERS:
            errors.append(f"{p['id']}: tier must be one of {', '.join(roles.TIERS)}")
        if not p["files"]:
            errors.append(f"{p['id']} owns no files")
        for d in p["depends"]:
            if d not in ids:
                errors.append(f"{p['id']} depends on unknown package {d}")
    if len(ids) < len(packages):
        errors.append("two packages have the same id")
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
    return waves(packages, [])


def waves(packages: List[Dict[str, Any]], issues: List[Dict[str, Any]]) -> List[List[str]]:
    """Packages by the step they can run in: after what they depend on, and never beside one they are coupled with."""
    deps = {p["id"]: set(p["depends"]) for p in packages}
    apart = {frozenset(i["packages"]) for i in issues}
    done: Set[str] = set()
    levels: List[List[str]] = []
    while len(done) < len(deps):
        wave: List[str] = []
        for ready in sorted(i for i, d in deps.items() if i not in done and d <= done):
            if not any(frozenset((ready, other)) in apart for other in wave):
                wave.append(ready)
        if not wave:
            raise LaneError("work-package dependency cycle among " + ", ".join(sorted(set(deps) - done)))
        levels.append(wave)
        done |= set(wave)
    return levels


def graph_snapshot(root: Path) -> Optional[tuple]:
    """Nodes and edges of the existing knowledge graph, or None when it has not been built."""
    db = root / ".agtoosa" / "graph.db"
    if not db.is_file():
        return None
    from agtoosa.graph.store import GraphStore
    store = GraphStore(db)
    return store.get_all_nodes(), store.get_all_edges()


def package_scope(package: Dict[str, Any], nodes: List[Dict[str, Any]], edges: List[Dict[str, Any]]) -> Dict[str, Any]:
    """Owned indexed files, their direct dependents, and unresolved links inside the package."""
    patterns = package.get("files") or []
    owned = sorted({n["path"] for n in nodes if n.get("path") and any(owns(pat, n["path"]) for pat in patterns)})
    owned_set = set(owned)
    by_id = {n["id"]: n for n in nodes}
    unresolved: set = set()
    linked_imports = {e["source_id"] for e in edges
                      if e.get("edge_type") == "references" and e.get("provenance") in ("resolved", "ambiguous")}
    for node in nodes:
        if node.get("path") not in owned_set:
            continue
        for edge in edges:
            if edge.get("source_id") == node["id"] and edge.get("provenance") == "unresolved":
                unresolved.add(f"{node['path']}: unresolved {edge.get('edge_type') or 'link'}")
        if node.get("node_type") == "import" and node["id"] not in linked_imports:
            unresolved.add(f"{node['path']}: unresolved import {node.get('name', '')}".strip())
    dependents: set = set()
    for edge in edges:
        edge_type = edge.get("edge_type")
        if edge_type in NON_DEPENDENCY_EDGES or edge_type not in DEPENDENCY_EDGES:
            continue
        if edge.get("provenance") == "unresolved":
            continue
        source, target = by_id.get(edge.get("source_id")), by_id.get(edge.get("target_id"))
        if not source or not target:
            continue
        if target.get("path") in owned_set and source.get("path") and source["path"] not in owned_set:
            dependents.add(source["path"])
    return {"owned": owned, "dependents": sorted(dependents), "unresolved": sorted(unresolved)}


def conflict_reason(first: str, second: str, scopes: Dict[str, Dict[str, Any]]) -> str:
    """Why two packages may not run at the same time; empty when they may."""
    a, b = scopes.get(first, {}), scopes.get(second, {})
    for name, scope in ((first, a), (second, b)):
        if scope.get("unresolved"):
            return f"{name} has an unresolved link ({scope['unresolved'][0]}), so packages run one at a time"
    hits = sorted(
        (set(a.get("owned", [])) & set(b.get("owned", [])))
        | (set(a.get("owned", [])) & set(b.get("dependents", [])))
        | (set(b.get("owned", [])) & set(a.get("dependents", [])))
        | (set(a.get("dependents", [])) & set(b.get("dependents", [])))
    )
    if hits:
        return f"{first} and {second} overlap in the graph at {hits[0]}, so packages run one at a time"
    return ""


_NOT_CODE = (".md", ".mdx", ".rst", ".txt")


def _module_parts(path: str) -> List[str]:
    parts = path.rsplit(".", 1)[0].split("/")
    return parts[:-1] if parts[-1] in ("__init__", "index", "mod") and len(parts) > 1 else parts


def _imports_file(name: str, path: str) -> bool:
    """Whether an import name, or the module it takes a symbol from, can mean this file."""
    wanted, have = [p for p in re.split(r"[./:\\]+", name) if p], _module_parts(path)
    return any(wanted[:n] and have[-n:] == wanted[:n] for n in (len(wanted), len(wanted) - 1) if n)


def parallel_issues(packages: List[Dict[str, Any]], nodes: List[Dict[str, Any]],
                    edges: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
    """Unordered package pairs that are coupled in the graph, each with its reason (DEV-340).

    Coupled means that one uses code the other owns, or that the same other code uses both. A link the indexer could
    not settle counts when it may lead into the other package. One that leads to nothing in the project, such as a
    standard library call, does not. Documents and tests that mention both packages are not code that uses them.
    """
    owners: Dict[str, Set[str]] = {}
    for path in {n["path"] for n in nodes if n.get("path")}:
        found = {p["id"] for p in packages if any(owns(pattern, path) for pattern in p["files"])}
        if found:
            owners[path] = found
    paths = {n["id"]: n.get("path") or "" for n in nodes}
    links: Dict[frozenset, tuple] = {}

    def couple(first: str, second: str, kind: str, where: str) -> None:
        if first != second:
            pair = frozenset((first, second))
            links[pair] = min(links.get(pair, (kind, where)), (kind, where))

    users: Dict[str, Set[str]] = {}
    for path, found in owners.items():
        for a in found:
            for b in found:
                couple(a, b, "overlap", path)
    for edge in edges:
        source = paths.get(edge.get("source_id"), "")
        if edge.get("edge_type") not in DEPENDENCY_EDGES or not source or source.endswith(_NOT_CODE):
            continue
        settled = edge.get("provenance") not in ("ambiguous", "unresolved")
        targets = [edge.get("target_id")] if settled else (edge.get("metadata") or {}).get("candidates") or []
        for target in targets:
            for b in owners.get(paths.get(target, ""), ()):
                for a in owners.get(source, ()):
                    couple(a, b, "overlap" if settled else "unresolved", source)
                if settled and source not in owners and not source.startswith("tests/"):
                    users.setdefault(source, set()).add(b)
    for source, used in users.items():
        for a in used:
            for b in used:
                couple(a, b, "overlap", source)
    for node in nodes:
        if node.get("node_type") == "import" and node.get("path") in owners:
            for path, found in owners.items():
                if path != node["path"] and _imports_file(node.get("name") or "", path):
                    for a in owners[node["path"]]:
                        for b in found:
                            couple(a, b, "overlap", node["path"])

    after = {p["id"]: set(p.get("depends") or []) for p in packages}
    issues = []
    for i, first in enumerate(packages):
        for second in packages[i + 1:]:
            a, b = first["id"], second["id"]
            hit = links.get(frozenset((a, b)))
            if hit and a not in after[b] and b not in after[a]:
                why = (f"{a} and {b} overlap in the graph at {hit[1]}" if hit[0] == "overlap"
                       else f"{a} and {b} may be linked at {hit[1]} (unresolved link)")
                issues.append({"packages": [a, b], "kind": hit[0], "files": [hit[1]],
                               "reason": f"{why}, so packages run one at a time"})
    return issues


def _git(root: Path, *args: str) -> subprocess.CompletedProcess:
    """git with hooks and fsmonitor off, so a checkout hook cannot copy files into a lane."""
    return subprocess.run(["git", "-C", str(root), "-c", f"core.hooksPath={os.devnull}", "-c", "core.fsmonitor=false", *args],
                          capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=300)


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


def uncommitted(root: Path) -> bool:
    return bool(_git(root, "status", "--porcelain", "--untracked-files=no").stdout.strip())


def fallback_reason(root: Path) -> str:
    """Why lanes cannot start here; empty when they can."""
    return can_use_worktrees(root) or ("the main tree has uncommitted changes" if uncommitted(root) else "")


def run_sequentially(root: Path, story: str, reason: str) -> Dict[str, Any]:
    """Record the fallback in the one wording every path uses, and name the ordinary one-task command."""
    line = f"Parallel lanes ran sequentially: {reason}."
    write_log(root, {"story": story, "mode": "sequential", "status": "fallback", "reason": reason, "message": line})
    return {"story": story, "message": line, "reason": reason, "next_command": f"agtoosa build {story}"}


def write_log(root: Path, entry: Dict[str, Any]) -> None:
    path = root / LANES / "log.jsonl"
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("a", encoding="utf-8") as fh:
        fh.write(json.dumps(entry, sort_keys=True) + "\n")


def lane_name(story: str, wp: str) -> str:
    return f"{story}-{wp}".lower()


def plan(root: Path, story: str, packages: List[Dict[str, Any]]) -> Dict[str, Any]:
    """The waves of a story. ``fallback`` is set when lanes cannot start here at all."""
    errors = validate(packages)
    if errors:
        raise LaneError("; ".join(errors))
    reason = fallback_reason(root)
    if reason:
        fallback = run_sequentially(root, story, reason)
        return {"mode": "sequential", "reason": reason, "issues": [], "fallback": fallback,
                "levels": [[i] for level in order(packages) for i in level]}
    snapshot = graph_snapshot(root)
    issues = parallel_issues(packages, *snapshot) if snapshot else []
    levels = waves(packages, issues)
    serial = bool(issues) and all(len(level) == 1 for level in levels)
    if issues:
        write_log(root, {"story": story, "mode": "sequential" if serial else "parallel", "status": "planned",
                         "reason": issues[0]["reason"], "issues": issues, "waves": levels})
    return {"mode": "sequential" if serial else "parallel", "reason": issues[0]["reason"] if serial else "",
            "levels": levels, "issues": issues, "fallback": None}


def check_parallel(root: Path, story: str, packages: List[Dict[str, Any]], snapshot: Optional[tuple]) -> Dict[str, Any]:
    """What ``agtoosa plan check-parallel`` says about one story. Changes nothing."""
    out: Dict[str, Any] = {"story": story, "packages": len(packages), "errors": [], "waves": [], "issues": [],
                           "graph": snapshot is not None, "parallel": "n/a"}
    if not packages:
        return out
    known = roles.load(root)["roles"]
    out["errors"] = validate(packages) + [f"{p['id']}: unknown role '{p['role']}' (see `agtoosa roles`)"
                                          for p in packages if p.get("role") and p["role"] not in known]
    if out["errors"]:
        out["parallel"] = f"serial: {out['errors'][0]}"
        return out
    out["issues"] = parallel_issues(packages, *snapshot) if snapshot else []
    out["waves"] = waves(packages, out["issues"])
    if len(packages) > 1:
        if all(len(wave) == 1 for wave in out["waves"]):
            why = out["issues"][0]["reason"].split(", so packages")[0] if out["issues"] else "each package waits for another"
            out["parallel"] = f"serial: {why}"
        else:
            out["parallel"] = "safe" if snapshot else "serial: no code graph to check; run agtoosa graph build"
    return out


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
    for rel in sensitive_files(root):  # tracked by the repository, but no lane needs it
        if _git(path, "update-index", "--skip-worktree", "--", rel).returncode == 0:
            (path / rel).unlink(missing_ok=True)
    write_log(root, {"story": story, "package": wp, "action": "create", "status": "created", "lane": name})
    return path


def sensitive_files(root: Path) -> List[str]:
    """Tracked files with a credential name; they are left out of lanes."""
    return [f for f in _git(root, "ls-files", "-z").stdout.split("\0") if f and is_sensitive_filename(Path(f))]


def status(root: Path) -> List[Dict[str, Any]]:
    out = []
    base = root / LANES
    for d in sorted(p for p in base.iterdir() if p.is_dir()) if base.is_dir() else []:
        s = _git(d, "status", "--porcelain")
        out.append({"lane": d.name, "dirty": bool(s.stdout.strip()), "branch": _git(d, "rev-parse", "--abbrev-ref", "HEAD").stdout.strip()})
    return out
