"""``agtoosa scan``: read-only graph and report for a repository Agtoosa will not modify (DEV-283).

The scan writes only under its own directory (default ``~/.agtoosa/scans/<id>/``): ``graph.db``,
``report.json``, ``report.md`` and ``meta.json``, plus ``source/`` for a clone. The target is walked with
the DEV-284 limits, never executed, and never written to. A git URL is cloned with hooks and filters off.
"""

import hashlib
import json
import os
import re
import shutil
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Callable, Dict, Iterable, List, Optional

from agtoosa import __version__
from agtoosa.core.security import is_safe_path
from agtoosa.graph.metrics import MetricsEngine
from agtoosa.graph.store import GraphStore
from agtoosa.parser import ParserEngine
from agtoosa.parser.capabilities import ParserCapabilityRegistry
from agtoosa.parser.scanner import ScanLimits, scan_workspace_report
from agtoosa.refactor.dead_code import DeadCodePruner
from agtoosa.security import safe_git
from agtoosa.workflow import scan_report as sr

SCAN_HOME_ENV = "AGTOOSA_SCAN_HOME"
MAX_MANIFEST_BYTES = 64 * 1024
MAX_MANIFESTS = 60
DEAD_CODE_MAX_FILES = 5000
GRAPH_FILE, REPORT_JSON, REPORT_MD, META_FILE = "graph.db", "report.json", "report.md", "meta.json"


class ScanError(ValueError):
    """The scan cannot start or finish; the message says why in one line."""


def scan_home() -> Path:
    return Path(os.environ.get(SCAN_HOME_ENV) or Path.home() / ".agtoosa" / "scans")


def make_scan_id(source_key: str, ref: Optional[str]) -> str:
    name = re.sub(r"[^a-z0-9]+", "-", source_key.rstrip("/").rsplit("/", 1)[-1].lower().removesuffix(".git")).strip("-") or "repo"
    digest = hashlib.sha256(f"{source_key}@{ref or ''}".encode()).hexdigest()[:8]
    return f"{name[:40]}-{digest}"


def _git_head(root: Path) -> Optional[str]:
    """The commit a local checkout is on, read from .git files so no git process runs in the target."""
    git = root / ".git"
    try:
        if not git.is_dir() or git.is_symlink():
            return None
        head = (git / "HEAD").read_text(encoding="utf-8").strip()
        if not head.startswith("ref: "):
            return head[:40]
        ref = head[5:].strip()
        if ".." in ref:
            return None
        ref_file = git / ref
        if ref_file.is_file() and not ref_file.is_symlink():
            return ref_file.read_text(encoding="utf-8").strip()[:40]
        for line in (git / "packed-refs").read_text(encoding="utf-8").splitlines():
            if line.endswith(" " + ref):
                return line.split(" ", 1)[0][:40]
    except (OSError, UnicodeDecodeError):
        return None
    return None


def _read_manifests(root: Path, files: Iterable[Path]) -> Dict[str, str]:
    found: Dict[str, str] = {}
    for path in files:
        if path.name.lower() not in sr.MANIFEST_NAMES and not re.match(r"requirements.*\.txt$", path.name.lower()):
            continue
        rel = path.relative_to(root).as_posix()
        if rel.count("/") > 4 or len(found) >= MAX_MANIFESTS or not is_safe_path(path, root):
            continue
        try:
            with open(path, "rb") as handle:
                found[rel] = handle.read(MAX_MANIFEST_BYTES).decode("utf-8", errors="ignore")
        except OSError:
            continue
    return found


def _fresh_db(db: Path) -> None:
    for suffix in ("", "-wal", "-shm"):
        Path(str(db) + suffix).unlink(missing_ok=True)


def run_scan(
    target: str,
    *,
    ref: Optional[str] = None,
    out_dir: Optional[Path] = None,
    limits: Optional[ScanLimits] = None,
    allowed_hosts: Optional[List[str]] = None,
    resolver: Optional[Callable[[str], Any]] = None,
    runner: Optional[Callable[..., Any]] = None,
) -> Dict[str, Any]:
    """Scan a local directory or a git URL. Returns ``{"meta", "report", "dir"}`` and writes the scan directory."""
    local = Path(target).expanduser()
    is_local = local.exists()
    if is_local and not local.is_dir():
        raise ScanError(f"{target} is not a directory")
    if is_local and ref:
        raise ScanError("--ref applies to git URLs only: a local path is scanned as it is, never checked out")
    if not is_local:
        try:
            safe_git.parse_clone_url(target)
        except safe_git.UnsafeCloneUrl as exc:
            raise ScanError(f"{target} is neither an existing directory nor a usable git URL ({exc})") from exc

    key = str(local.resolve()) if is_local else target.strip()
    scan_id = make_scan_id(key, ref)
    scan_dir = Path(out_dir).expanduser().resolve() if out_dir else scan_home() / scan_id
    if is_local:
        root = local.resolve()
        if scan_dir == root or root in scan_dir.parents:
            raise ScanError(f"output directory {scan_dir} is inside the target; a scan never writes into the repository it reads")
    scan_dir.mkdir(parents=True, exist_ok=True)

    if not is_local:
        root = scan_dir / "source"
        if root.exists():
            shutil.rmtree(root)
        try:
            ok = safe_git.safe_clone(target, root, allowed_hosts=allowed_hosts, resolver=resolver, ref=ref,
                                     **({"runner": runner} if runner else {}))
        except safe_git.UnsafeCloneUrl as exc:
            raise ScanError(f"refused: {exc}") from exc
        if not ok:
            raise ScanError(f"git clone of {target} failed")

    limits = limits or ScanLimits.from_env()
    walk = scan_workspace_report(root, limits)
    db = scan_dir / GRAPH_FILE
    _fresh_db(db)
    store = GraphStore(db)
    ParserEngine().index_workspace(root, store, clean=True, files=walk.files)
    nodes, edges = store.get_all_nodes(), store.get_all_edges()
    cycles = MetricsEngine(store).detect_cycles()

    dead: Optional[Dict[str, Any]] = None
    dead_skipped: Optional[str] = None
    if len(walk.files) > DEAD_CODE_MAX_FILES:
        dead_skipped = f"{len(walk.files)} files is over the {DEAD_CODE_MAX_FILES} file limit for the reference search"
    else:
        dead = DeadCodePruner(store, root).analyze(min_confidence="medium").to_dict()

    registry = ParserCapabilityRegistry()
    file_family: Dict[str, Optional[str]] = {}
    families: Dict[str, Dict[str, Any]] = {}
    for path in walk.files:
        cap = registry.find_capability_for_file(path)
        rel = path.relative_to(root).as_posix()
        file_family[rel] = cap.family_id if cap else None
        if cap and cap.family_id not in families:
            backend, tier = registry.effective(cap.family_id)
            families[cap.family_id] = {"name": cap.display_name, "backend": backend, "tier": tier, "limitations": cap.limitations}

    now = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
    source = {"name": root.name, "target": target if not is_local else str(root), "kind": "local" if is_local else "git",
              "ref": ref, "commit": _git_head(root)}
    report = sr.build_report(
        source=source, scan=walk.as_dict(), file_family=file_family, families=families, sensitive=walk.sensitive_paths,
        nodes=nodes, edges=edges, cycles=cycles, dead=dead, dead_skipped=dead_skipped,
        manifests=_read_manifests(root, walk.files), generated_at=now,
    )
    problems = sr.validate_report(report)
    if problems:
        raise ScanError("internal error: report failed its schema check: " + "; ".join(problems))

    meta = {"id": scan_dir.name, "target": source["target"], "kind": source["kind"], "ref": ref, "commit": source["commit"],
            "root": str(root), "graph_db": str(db), "report_json": str(scan_dir / REPORT_JSON),
            "report_md": str(scan_dir / REPORT_MD), "scanned_at": now, "agtoosa_version": __version__}
    (scan_dir / REPORT_JSON).write_text(json.dumps(report, indent=2), encoding="utf-8")
    (scan_dir / REPORT_MD).write_text(sr.render_markdown(report), encoding="utf-8")
    (scan_dir / META_FILE).write_text(json.dumps(meta, indent=2), encoding="utf-8")
    return {"meta": meta, "report": report, "dir": str(scan_dir)}


def load_scan(ref: str) -> Dict[str, Any]:
    """Meta of an existing scan, by id (under the scan home) or by directory path."""
    candidate = Path(ref).expanduser()
    scan_dir = candidate if (candidate / META_FILE).is_file() else scan_home() / ref
    try:
        meta = json.loads((scan_dir / META_FILE).read_text(encoding="utf-8"))
    except (OSError, ValueError) as exc:
        raise ScanError(f"no scan {ref!r}; run `agtoosa scan <path or url>` first, or `agtoosa scan --list`") from exc
    if not Path(meta.get("graph_db", "")).is_file() or not Path(meta.get("root", "")).is_dir():
        raise ScanError(f"scan {ref!r} is incomplete: its graph or source directory is missing")
    return meta


def list_scans() -> List[Dict[str, Any]]:
    home = scan_home()
    rows: List[Dict[str, Any]] = []
    if home.is_dir():
        for child in sorted(home.iterdir()):
            try:
                rows.append(json.loads((child / META_FILE).read_text(encoding="utf-8")))
            except (OSError, ValueError):
                continue
    return rows
