"""Scan many repositories together, and rescan them on a schedule (DEV-285).

``run_fleet`` scans each repository in a manifest under its own limits (one failing repository never stops the rest),
copies the scan graphs into one federated graph with ``repo:<name>:`` ids, and finds calls from one repository's code
to another's endpoints with the existing federation linker.

``run_rescan`` is the scheduled form. It plans with the DEV-251 maintainer planner (circuit breaker, per-repo
state), rescans only repositories whose commit moved, compares each with its previous scan, and writes a digest. It
only reads and writes under the fleet directory. It never calls GitHub: issue proposals appear in the plan only for a
repository whose manifest entry says ``file_issues: true``, and the scheduler decides whether to act on them.
"""

import hashlib
import json
import re
import tempfile
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Callable, Dict, List, Optional

from agtoosa.core.model import Edge, EdgeType, Node, NodeType
from agtoosa.core.security import is_safe_path
from agtoosa.federation.resolver import CrossRepoLinker
from agtoosa.federation.schema_parser import ContractSchemaParser
from agtoosa.graph.store import GraphStore
from agtoosa.parser.scanner import ScanLimits
from agtoosa.security import policy as pol
from agtoosa.workflow import maintainer as mt
from agtoosa.workflow import scan as sc
from agtoosa.workflow import scan_diff as sd
from agtoosa.workflow import scan_report as sr

MAX_MANIFEST_BYTES = 64 * 1024
MAX_FLEET_REPOS = 50
NAME = re.compile(r"^[a-z0-9][a-z0-9._-]{0,39}$")
LIMIT_KEYS = {"max_files", "max_mb", "max_seconds"}
REPO_KEYS = LIMIT_KEYS | {"target", "ref", "visibility", "file_issues", "max_open_prs", "max_issues_per_run"}
DEFAULT_KEYS = REPO_KEYS - {"target", "ref"}
SCHEMA_FILES = ("openapi.json", "openapi.yaml", "openapi.yml", "swagger.json", "schema.proto", "schema.graphql")
ENDPOINT_MARKS = ("endpoint:", "rpc:", "graphql:")
FLEET_GRAPH, FLEET_JSON, FLEET_MD = "graph.db", "fleet.json", "fleet.md"
RESCAN_STATE, DIGEST_MD, DIGEST_JSON = "rescan-state.json", "digest.md", "digest.json"
MAX_FAILURES = 3


def _is_number(value: Any) -> bool:
    return isinstance(value, (int, float)) and not isinstance(value, bool) and value > 0


def validate_manifest(data: Any) -> List[str]:
    if not isinstance(data, dict) or not isinstance(data.get("repos"), dict) or not data["repos"]:
        return ["manifest needs a non-empty 'repos' mapping"]
    errors: List[str] = []
    if len(data["repos"]) > MAX_FLEET_REPOS:
        errors.append(f"at most {MAX_FLEET_REPOS} repositories per fleet")
    defaults = data.get("defaults") or {}
    if not isinstance(defaults, dict):
        return ["'defaults' must be a mapping"]
    if set(defaults) - DEFAULT_KEYS:
        errors.append(f"defaults: unknown keys {sorted(set(defaults) - DEFAULT_KEYS)}")
    if set(data) - {"repos", "defaults"}:
        errors.append(f"unknown top-level keys {sorted(set(data) - {'repos', 'defaults'})}")
    for name, cfg in data["repos"].items():
        if not NAME.match(str(name)):
            errors.append(f"{name}: repository name must be lowercase letters, digits, '.', '_' or '-'")
        if not isinstance(cfg, dict) or not isinstance(cfg.get("target"), str) or not cfg["target"].strip():
            errors.append(f"{name}: needs a 'target' (path or https git URL)")
            continue
        merged = {**defaults, **cfg}
        extra = set(cfg) - REPO_KEYS
        if extra:
            errors.append(f"{name}: unknown keys {sorted(extra)}")
        for key in LIMIT_KEYS & set(merged):
            if not _is_number(merged[key]):
                errors.append(f"{name}: {key} must be a positive number")
        if merged.get("visibility", "public") not in mt.VISIBILITY:
            errors.append(f"{name}: visibility must be public or private")
        if "file_issues" in merged and not isinstance(merged["file_issues"], bool):
            errors.append(f"{name}: file_issues must be true or false")
        for key in ("max_open_prs", "max_issues_per_run"):
            if key in merged and (not isinstance(merged[key], int) or isinstance(merged[key], bool) or merged[key] < 0):
                errors.append(f"{name}: {key} must be an integer of 0 or more")
    return errors


def load_fleet_manifest(path: Path) -> Dict[str, Any]:
    """Read and validate a fleet manifest (JSON, or the simple YAML subset). Local targets resolve against its folder."""
    path = Path(path).expanduser()
    try:
        if path.stat().st_size > MAX_MANIFEST_BYTES:
            raise sc.ScanError(f"{path.name} is over {MAX_MANIFEST_BYTES // 1024} KB")
        text = path.read_text(encoding="utf-8")
        data = json.loads(text) if text.lstrip().startswith("{") else pol.parse_yaml(text)
    except OSError as exc:
        raise sc.ScanError(f"cannot read manifest {path}: {exc.strerror or exc}") from exc
    except (ValueError, pol.PolicyError) as exc:
        raise sc.ScanError(f"manifest {path.name} is not valid: {exc}") from exc
    errors = validate_manifest(data)
    if errors:
        raise sc.ScanError("manifest is invalid: " + "; ".join(errors))
    base = path.resolve().parent
    repos: Dict[str, Dict[str, Any]] = {}
    for name, cfg in sorted(data["repos"].items()):
        merged = {**(data.get("defaults") or {}), **cfg}
        target = merged["target"].strip()
        local = (base / target).expanduser() if not re.match(r"^[a-z][a-z0-9+.-]*://|^git@", target) else None
        merged["target"] = str(local.resolve()) if local is not None and local.exists() else target
        repos[str(name)] = merged
    return {"path": str(path.resolve()), "repos": repos}


def repo_limits(cfg: Dict[str, Any]) -> ScanLimits:
    base = ScanLimits.from_env()
    return ScanLimits(
        max_file_bytes=base.max_file_bytes,
        max_total_bytes=int(cfg["max_mb"] * 1024 * 1024) if cfg.get("max_mb") else base.max_total_bytes,
        max_files=int(cfg["max_files"]) if cfg.get("max_files") else base.max_files,
        max_seconds=float(cfg["max_seconds"]) if cfg.get("max_seconds") else base.max_seconds,
        max_depth=base.max_depth,
    )


def fleet_dir_for(manifest_path: str, out_dir: Optional[Path]) -> Path:
    if out_dir:
        return Path(out_dir).expanduser().resolve()
    digest = hashlib.sha256(manifest_path.encode()).hexdigest()[:8]
    return sc.scan_home() / f"fleet-{Path(manifest_path).stem[:30]}-{digest}"


def _check_output_outside_targets(fleet_dir: Path, repos: Dict[str, Dict[str, Any]]) -> None:
    for name, cfg in repos.items():
        local = Path(cfg["target"])
        if local.is_dir():
            root = local.resolve()
            if fleet_dir == root or root in fleet_dir.parents:
                raise sc.ScanError(f"fleet directory {fleet_dir} is inside {name}; a scan never writes into the repository it reads")


def scan_repos(repos: Dict[str, Dict[str, Any]], fleet_dir: Path, *, scan_fn: Callable[..., Dict[str, Any]],
               only: Optional[List[str]] = None) -> Dict[str, Dict[str, Any]]:
    """Scan each repository on its own limits. A failure is recorded for that repository only."""
    results: Dict[str, Dict[str, Any]] = {}
    for name, cfg in repos.items():
        if only is not None and name not in only:
            continue
        try:
            res = scan_fn(cfg["target"], ref=cfg.get("ref"), out_dir=fleet_dir / "repos" / name, limits=repo_limits(cfg))
            results[name] = {"status": "ok", "meta": res["meta"], "report": res["report"]}
        except sc.ScanError as exc:
            results[name] = {"status": "failed", "error": sr.clean(str(exc), 300)}
        except Exception as exc:  # one repository's crash must not end the fleet
            results[name] = {"status": "failed", "error": sr.clean(f"{type(exc).__name__}: {exc}", 300)}
    return results


def _node_from_row(name: str, row: Dict[str, Any]) -> Optional[Node]:
    try:
        kind = NodeType(row["node_type"])
    except ValueError:
        return None
    meta = dict(row.get("metadata") or {})
    meta["repo"] = name
    if kind == NodeType.ENDPOINT or any(m in row["id"] for m in ENDPOINT_MARKS):
        meta.setdefault("route", meta.get("path"))
        meta.setdefault("method", meta.get("http_method"))
    return Node(id=f"repo:{name}:{row['id']}", name=row["name"], node_type=kind, path=row.get("path") or "",
                start_line=row.get("start_line"), end_line=row.get("end_line"), docstring=row.get("docstring"), metadata=meta)


def _is_endpoint_id(node_id: str) -> bool:
    return any(m in node_id for m in ENDPOINT_MARKS)


def _schema_nodes(name: str, root: Path) -> List[Node]:
    parser, found = ContractSchemaParser(), []
    for candidate in SCHEMA_FILES:
        path = root / candidate
        if path.is_file() and is_safe_path(path, root):
            nodes, _ = parser.parse_schema_file(path, repo_name=name)
            found.extend(nodes)
    return found


def build_fleet_graph(db: Path, scans: Dict[str, Dict[str, Any]]) -> List[Dict[str, Any]]:
    """Write the federated graph to ``db`` and return the cross-repository calls found between the scanned repositories."""
    sc._fresh_db(db)
    fleet_store = GraphStore(db)
    endpoints: Dict[str, List[Node]] = {}
    functions: Dict[str, List[Dict[str, Any]]] = {}
    for name, meta in sorted(scans.items()):
        scan_store = GraphStore(Path(meta["graph_db"]))
        nodes = [n for n in (_node_from_row(name, r) for r in scan_store.get_all_nodes()) if n is not None]
        edges = []
        for row in scan_store.get_all_edges():
            try:
                edges.append(Edge(source_id=f"repo:{name}:{row['source_id']}", target_id=f"repo:{name}:{row['target_id']}",
                                  edge_type=EdgeType(row["edge_type"]), provenance=row.get("provenance") or "extracted",
                                  metadata=dict(row.get("metadata") or {})))
            except ValueError:
                continue
        schema = _schema_nodes(name, Path(meta["root"]))
        fleet_store.insert_batch(nodes + schema, edges)
        endpoints[name] = [n for n in nodes + schema if _is_endpoint_id(n.id)]
        functions[name] = [r for r in scan_store.get_all_nodes() if r["node_type"] == "function" and not _is_endpoint_id(r["id"])]

    found: List[Dict[str, Any]] = []
    for consumer, meta in sorted(scans.items()):
        providers = [n for other, nodes in endpoints.items() if other != consumer for n in nodes]
        if not providers or not functions[consumer]:
            continue
        with tempfile.TemporaryDirectory() as tmp:
            probe = GraphStore(Path(tmp) / "probe.db")
            own = [Node(id=r["id"], name=r["name"], node_type=NodeType.FUNCTION, path=r.get("path") or "",
                        start_line=r.get("start_line"), end_line=r.get("end_line")) for r in functions[consumer]]
            probe.insert_batch(providers + own, [])
            cross = CrossRepoLinker(probe).link_cross_repo_dependencies(Path(meta["root"]))
        names = {n.id: n for n in providers}
        by_id = {r["id"]: r for r in functions[consumer]}
        edges = []
        for e in cross:
            target = names.get(e.target_id)
            if target is None or e.source_id not in by_id:
                continue
            provider = target.metadata.get("repo", "")
            edges.append(Edge(source_id=f"repo:{consumer}:{e.source_id}", target_id=e.target_id, edge_type=EdgeType.CALLS,
                              provenance="federated_contract",
                              metadata={**e.metadata, "cross_repo": True, "from_repo": consumer, "to_repo": provider}))
            src = by_id[e.source_id]
            found.append({"from_repo": consumer, "from_symbol": sr.clean(src["name"], 80), "from_path": sr.clean(src.get("path"), 300),
                          "to_repo": provider, "endpoint": sr.clean(target.name, 120),
                          "route": sr.clean(e.metadata.get("route") or e.metadata.get("rpc") or "", 200)})
        fleet_store.insert_batch([], edges)
    return found


def _repo_row(name: str, cfg: Dict[str, Any], res: Dict[str, Any]) -> Dict[str, Any]:
    row: Dict[str, Any] = {"name": name, "target": sr.clean(cfg["target"], 300), "status": res["status"]}
    if res["status"] != "ok":
        row["error"] = res["error"]
        return row
    rep = res["report"]
    row.update({
        "scan_id": res["meta"]["id"], "files": rep["summary"]["files_scanned"], "nodes": rep["summary"]["nodes"],
        "edges": rep["summary"]["edges"], "coverage_pct": rep["languages"]["coverage_pct"], "cycles": len(rep["cycles"]),
        "untested_source_files": rep["tests"]["untested_source_files"], "dead_code_candidates": rep["dead_code"]["candidates"],
        "truncated": rep["summary"].get("truncated"),
    })
    return row


def render_fleet_markdown(summary: Dict[str, Any]) -> str:
    t = summary["totals"]
    lines = [f"# Fleet scan: {sr.code_span(summary['manifest'])}", "",
             f"{t['ok']} of {t['repos']} repositories scanned, {t['failed']} failed; {t['cross_repo_links']} cross-repository call(s) found.", "",
             "| Repository | Status | Files | Coverage | Cycles | Untested | Notes |", "|---|---|---|---|---|---|---|"]
    for r in summary["repos"]:
        if r["status"] == "ok":
            note = f"stopped at {r['truncated']} limit" if r.get("truncated") else ""
            lines.append(f"| {sr.code_span(r['name'])} | ok | {r['files']} | {r['coverage_pct']}% | {r['cycles']} | {r['untested_source_files']} | {sr.neutralize(note)} |")
        else:
            lines.append(f"| {sr.code_span(r['name'])} | failed | - | - | - | - | {sr.neutralize(r['error'])} |")
    lines += ["", "## Cross-repository calls", ""]
    lines += [f"- {sr.code_span(x['from_repo'])} {sr.code_span(x['from_symbol'])} ({sr.code_span(x['from_path'])}) calls "
              f"{sr.code_span(x['to_repo'])} {sr.code_span(x['endpoint'])}" for x in summary["cross_repo"]] or ["None found."]
    return "\n".join(lines) + "\n"


def run_fleet(manifest_path: Path, *, out_dir: Optional[Path] = None, scan_fn: Optional[Callable[..., Dict[str, Any]]] = None) -> Dict[str, Any]:
    manifest = load_fleet_manifest(manifest_path)
    fleet_dir = fleet_dir_for(manifest["path"], out_dir)
    _check_output_outside_targets(fleet_dir, manifest["repos"])
    fleet_dir.mkdir(parents=True, exist_ok=True)
    results = scan_repos(manifest["repos"], fleet_dir, scan_fn=scan_fn or sc.run_scan)
    ok = {n: r["meta"] for n, r in results.items() if r["status"] == "ok"}
    cross = build_fleet_graph(fleet_dir / FLEET_GRAPH, ok) if ok else []
    rows = [_repo_row(n, manifest["repos"][n], results[n]) for n in sorted(results)]
    summary = {
        "manifest": Path(manifest["path"]).name, "generated_at": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "graph_db": str(fleet_dir / FLEET_GRAPH), "dir": str(fleet_dir), "repos": rows, "cross_repo": cross,
        "totals": {"repos": len(rows), "ok": len(ok), "failed": len(rows) - len(ok), "cross_repo_links": len(cross)},
    }
    (fleet_dir / FLEET_JSON).write_text(json.dumps(summary, indent=2), encoding="utf-8")
    (fleet_dir / FLEET_MD).write_text(render_fleet_markdown(summary), encoding="utf-8")
    return summary


# ---- scheduled rescan -------------------------------------------------------------------------------------------

def _synthetic(name: str) -> str:
    return f"scan/{name}"


def maintainer_manifest(repos: Dict[str, Dict[str, Any]]) -> Dict[str, Any]:
    """The fleet as a maintainer manifest. A repository is never written to unless its entry enables it:
    a repository without ``file_issues: true`` gets a cap of 0, which keeps its circuit breaker open (no writes)."""
    out: Dict[str, Any] = {}
    for name, cfg in repos.items():
        out[_synthetic(name)] = {
            "profile": "library", "visibility": cfg.get("visibility", "public"), "report": "counts",
            "max_open_prs": int(cfg.get("max_open_prs", 5)) if cfg.get("file_issues") else 0,
            "max_issues_per_run": int(cfg.get("max_issues_per_run", 3)),
        }
    return {"repos": out}


def load_rescan_state(fleet_dir: Path) -> Dict[str, Any]:
    path = fleet_dir / RESCAN_STATE
    if not path.is_file():
        return {"version": 1, "rotation": 0, "repos": {}}
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except ValueError as exc:
        raise sc.ScanError(f"{RESCAN_STATE} is damaged ({exc}); delete it to start over") from exc
    return data if isinstance(data, dict) and isinstance(data.get("repos"), dict) else {"version": 1, "rotation": 0, "repos": {}}


def _head_of(cfg: Dict[str, Any], facts: Dict[str, Any], name: str) -> str:
    given = facts.get(_synthetic(name), {}).get("head_sha") or facts.get(name, {}).get("head_sha")
    if given:
        return str(given)
    local = Path(cfg["target"])
    return (sc._git_head(local) if local.is_dir() else None) or "unknown"


def _read_report(path: Path) -> Optional[Dict[str, Any]]:
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
        return data if isinstance(data, dict) and not sr.validate_report(data) else None
    except (OSError, ValueError):
        return None


def _finding_titles(diff: Dict[str, Any]) -> List[str]:
    return [f"New dependency cycle in {', '.join(r.get('files', [])[:3]) or 'unknown files'}" for r in diff["cycles"]["new"]]


def render_digest(day: str, rows: List[Dict[str, Any]], run_plan: Dict[str, Any], repos: Dict[str, Dict[str, Any]]) -> str:
    lines = [f"# Scan digest {day}", ""]
    for row in rows:
        name, p = row["name"], run_plan["repos"][_synthetic(row["name"])]
        detail = repos[name].get("visibility", "public") == "private"
        head = f"## {sr.code_span(name)}: {row['status']}"
        lines += [head, ""]
        if row.get("reason"):
            lines.append(f"- {sr.neutralize(row['reason'])}")
        if row.get("diff"):
            lines.append(sd.render_markdown(row["diff"], "Changes since the last scan", detail=detail).split("\n", 2)[2].strip())
        if row["status"] == "scanned" and not row.get("diff"):
            lines.append("- First scan of this repository; nothing to compare with yet.")
        n_issues = len(p.get("issues_to_file", []))
        if n_issues and detail:
            lines.append("- Proposed issues (for a human or the scheduler to file): " + "; ".join(sr.neutralize(t) for t in p["issues_to_file"]))
        elif n_issues:
            lines.append(f"- {n_issues} issue(s) proposed.")
        lines += [f"- Writes to this repository: {'allowed by its manifest entry' if p.get('writes_allowed') and repos[name].get('file_issues') else 'none (read-only)'}", ""]
    return "\n".join(lines) + "\n"


def run_rescan(manifest_path: Path, *, out_dir: Optional[Path] = None, facts: Optional[Dict[str, Any]] = None,
               now: Optional[datetime] = None, scan_fn: Optional[Callable[..., Dict[str, Any]]] = None) -> Dict[str, Any]:
    manifest = load_fleet_manifest(manifest_path)
    repos = manifest["repos"]
    fleet_dir = fleet_dir_for(manifest["path"], out_dir)
    _check_output_outside_targets(fleet_dir, repos)
    fleet_dir.mkdir(parents=True, exist_ok=True)
    now = now or datetime.now(timezone.utc)
    facts = facts or {}
    state = load_rescan_state(fleet_dir)
    maint = maintainer_manifest(repos)

    gathered: Dict[str, Any] = {}
    for name, cfg in repos.items():
        key = _synthetic(name)
        given = facts.get(key) or facts.get(name) or {}
        gathered[key] = {"head_sha": _head_of(cfg, facts, name), "open_prs": int(given.get("open_prs", 0))}
    first = mt.plan(maint, state, gathered, {})

    to_scan: List[str] = []
    rows: Dict[str, Dict[str, Any]] = {}
    for name in sorted(repos):
        key, p, prior = _synthetic(name), first["repos"][_synthetic(name)], state["repos"].get(_synthetic(name), {})
        rows[name] = {"name": name, "status": "skipped"}
        if int(prior.get("failures", 0)) >= MAX_FAILURES:
            rows[name].update(status="paused", reason=f"paused after {MAX_FAILURES} failed scans in a row; fix the cause and remove 'failures' from {RESCAN_STATE}")
        elif p["action"] != "review":
            rows[name]["reason"] = p.get("reason", "skipped")
        elif p["up_to_date"] and gathered[key]["head_sha"] != "unknown":
            rows[name].update(status="unchanged", reason=f"no new commits since {str(p['review_to'])[:12]}")
        else:
            to_scan.append(name)

    before = {n: _read_report(fleet_dir / "repos" / n / sc.REPORT_JSON) for n in to_scan}
    results = scan_repos(repos, fleet_dir, scan_fn=scan_fn or sc.run_scan, only=to_scan)
    findings: Dict[str, List[str]] = {}
    for name, res in results.items():
        if res["status"] != "ok":
            rows[name].update(status="failed", reason=res["error"])
            continue
        rows[name].update(status="scanned", scan_id=res["meta"]["id"], commit=res["meta"].get("commit"))
        if before.get(name):
            diff = sd.diff_reports(before[name], res["report"])
            rows[name]["diff"] = diff
            if repos[name].get("file_issues"):
                findings[_synthetic(name)] = _finding_titles(diff)
    run_plan = mt.plan(maint, state, gathered, findings)
    for name, res in results.items():
        if res["status"] == "ok" and res["meta"].get("commit"):
            run_plan["repos"][_synthetic(name)]["review_to"] = res["meta"]["commit"]

    new_state = mt.apply_results(state, {**run_plan, "repos": {k: v for k, v in run_plan["repos"].items() if k in {_synthetic(n) for n in results if results[n]["status"] == "ok"}}}, {}, maint, now)
    for name in results:
        entry = new_state["repos"].setdefault(_synthetic(name), {})
        entry["failures"] = 0 if results[name]["status"] == "ok" else int(state["repos"].get(_synthetic(name), {}).get("failures", 0)) + 1
        entry["last_run"] = now.isoformat()
    (fleet_dir / RESCAN_STATE).write_text(json.dumps(new_state, indent=2), encoding="utf-8")

    ordered = [rows[n] for n in sorted(rows)]
    digest = render_digest(now.date().isoformat(), ordered, run_plan, repos)
    payload = {"day": now.date().isoformat(), "dir": str(fleet_dir), "repos": ordered, "plan": run_plan,
               "counts": {s: sum(1 for r in ordered if r["status"] == s) for s in ("scanned", "unchanged", "failed", "paused", "skipped")}}
    (fleet_dir / DIGEST_MD).write_text(digest, encoding="utf-8")
    (fleet_dir / DIGEST_JSON).write_text(json.dumps(payload, indent=2, default=str), encoding="utf-8")
    payload["digest"] = digest
    return payload
