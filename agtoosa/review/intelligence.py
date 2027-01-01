"""Review Intelligence: Architecture drift alarms, layer boundary enforcement, and PR diff analysis."""

from dataclasses import dataclass, field, asdict
import json
from pathlib import Path
import re
import subprocess
from typing import Any, Dict, List, Optional, Set, Tuple

from agtoosa.core.model import Node, Edge, NodeType
from agtoosa.graph.store import GraphStore
from agtoosa.graph.metrics import MetricsEngine
from agtoosa.graph.query import compute_impact, resolve_node
from agtoosa.parser.resolver import SymbolResolver, _is_test_file
from agtoosa.review.freshness import stale_reason
from agtoosa.review.module_graph import import_cycles, module_imports


@dataclass
class DriftFinding:
    severity: str  # "ERROR", "WARNING", "INFO"
    category: str  # "CYCLE", "LAYER_VIOLATION", "BLAST_RADIUS", "UNLINKED_CODE", "MISSING_DOC",
    #                "STALE_GRAPH", "PARSE_FAILURE", "CHECK_FAILED"
    message: str
    symbol_or_path: str

    def to_dict(self) -> Dict[str, Any]:
        return asdict(self)


@dataclass
class DriftReport:
    verdict: str  # "APPROVED", "WARNING", "BLOCKED"
    findings: List[DriftFinding] = field(default_factory=list)
    modified_files: List[str] = field(default_factory=list)
    affected_stories: List[str] = field(default_factory=list)
    pr_diff_summary: Optional[Dict[str, Any]] = None
    spec_drift: Optional[Dict[str, Any]] = None  # DEV-279 summary; None when the project has no approved specs

    def to_dict(self) -> Dict[str, Any]:
        return {
            "verdict": self.verdict,
            "findings": [f.to_dict() for f in self.findings],
            "modified_files": self.modified_files,
            "affected_stories": self.affected_stories,
            "pr_diff_summary": self.pr_diff_summary,
            "spec_drift": self.spec_drift,
        }


class ReviewIntelligenceEngine:
    """Detects architectural drift, circular dependencies, layer violations, and PR risks."""

    # Explicit Architectural Tier Hierarchy (Higher numbers = deeper/foundational layers)
    # Tier 1: Entrypoints & Presentation (cli, mcp)
    # Tier 2: Application, Engine & Infrastructure (parser, graph, watcher, review)
    # Tier 3: Domain Core & Foundational Entities (core)
    DOMAIN_TIERS = {
        "cli": 1,
        "mcp": 1,
        "review": 2,
        "watcher": 2,
        "parser": 2,
        "graph": 2,
        "federation": 2,
        "refactor": 2,
        "repair": 2,
        "observability": 2,
        "c4": 2,
        "benchmark": 2,
        "semantic": 2,
        "security": 2,
        "workflow": 2,
        "core": 3,
    }

    def __init__(self, store: GraphStore, workspace_root: Path):
        self.known_impacts: Dict[str, Dict[str, Any]] = {}  # what the PR bot already computed, by symbol id
        self.store = store
        self.workspace_root = workspace_root.resolve()
        self.metrics_engine = MetricsEngine(store)
        self.junit_path: Optional[str] = None  # optional JUnit results; a failed proving test fails its criterion

    def _get_path_tier(self, path: str) -> Optional[int]:
        """Determine architectural tier from file or module path."""
        normalized = path.replace("\\", "/").lower()
        if "core/model" in normalized or "core/security" in normalized:
            return 3  # Tier 3: Foundational Domain Entities & Security Primitives
        if "core/context_compiler" in normalized or "core/lifecycle" in normalized or "core/topology_compiler" in normalized:
            return 2  # Tier 2: Application Services

        parts = normalized.split("/")
        for part in parts:
            if part in self.DOMAIN_TIERS:
                return self.DOMAIN_TIERS[part]
        return None

    def _module_imports(self):
        resolver = SymbolResolver(self.store, workspace_root=self.workspace_root)
        return module_imports(self.store.get_all_nodes(), self.store.get_all_edges(), resolver.resolve_alias)

    def check_graph_integrity(self) -> List[DriftFinding]:
        """Refuse to vouch for code the graph has not examined: stale graph or unparsed files."""
        findings: List[DriftFinding] = []
        reason = stale_reason(self.store, self.workspace_root)
        if reason:
            findings.append(DriftFinding(
                severity="ERROR",
                category="STALE_GRAPH",
                message=f"{reason} Run 'agtoosa graph build' before trusting a verdict.",
                symbol_or_path=""
            ))

        failed = set(json.loads(self.store.get_metadata("parse_failures") or "[]"))
        failed |= {n["path"] for n in self.store.get_all_nodes()
                   if not n["id"].startswith("repo:") and n["metadata"].get("parse_warning")}
        for path in sorted(failed):
            findings.append(DriftFinding(
                severity="WARNING" if _is_test_file(path) else "ERROR",
                category="PARSE_FAILURE",
                message=f"'{path}' could not be parsed, so none of its dependencies were checked.",
                symbol_or_path=path
            ))
        return findings

    def check_layer_invariants(self) -> List[DriftFinding]:
        """Verify architectural tiers (e.g. low-level Graph Store must never import high-level CLI/MCP)."""
        findings: List[DriftFinding] = []
        nodes_by_id = {node["id"]: node for node in self.store.get_all_nodes()}
        edges = self.store.get_all_edges()

        for edge in edges:
            if edge.get("edge_type") not in ("imports", "calls"):
                continue

            src_id = edge["source_id"]
            tgt_id = edge["target_id"]
            # Drift inside a federated repository belongs to that repository, not this workspace.
            if src_id.startswith("repo:") and tgt_id.startswith("repo:"):
                continue

            src_node = nodes_by_id.get(src_id)
            tgt_node = nodes_by_id.get(tgt_id)

            if not src_node or not tgt_node:
                continue

            src_tier = self._get_path_tier(src_node.get("path", ""))
            tgt_tier = self._get_path_tier(tgt_node.get("path", ""))

            # Layer violation: Lower tier component (higher tier number) importing higher tier component (lower tier number)
            # Example: src_tier=3 (graph) importing tgt_tier=1 (cli)
            if src_tier and tgt_tier and src_tier > tgt_tier:
                findings.append(DriftFinding(
                    severity="ERROR",
                    category="LAYER_VIOLATION",
                    message=f"Layer Boundary Violation: Tier {src_tier} component '{src_node['name']}' ({src_node['path']}) imports Tier {tgt_tier} component '{tgt_node['name']}' ({tgt_node['path']}). Lower tiers must never depend on higher tiers.",
                    symbol_or_path=src_node["path"]
                ))

        reported = set()
        for item in self._module_imports():
            src_tier = self._get_path_tier(item.source)
            tgt_tier = self._get_path_tier(item.target)
            if not (src_tier and tgt_tier and src_tier > tgt_tier) or _is_test_file(item.source):
                continue
            if (item.source, item.target) in reported:
                continue
            reported.add((item.source, item.target))
            findings.append(DriftFinding(
                severity="ERROR",
                category="LAYER_VIOLATION",
                message=f"Layer Boundary Violation: Tier {src_tier} file '{item.source}' imports Tier {tgt_tier} file '{item.target}' (line {item.line}). Lower tiers must never depend on higher tiers.",
                symbol_or_path=item.source
            ))

        return findings

    def check_cycles(self) -> List[DriftFinding]:
        """Check for cyclic dependencies introduced into the graph."""
        findings: List[DriftFinding] = []
        cycles = self.metrics_engine.detect_cycles()

        for cycle in cycles:
            if all(node["id"].startswith("repo:") for node in cycle["nodes"]):
                continue
            cycle_str = " ➔ ".join(cycle["cycle_nodes"][:5])
            if len(cycle["cycle_nodes"]) > 5:
                cycle_str += f" ... ({len(cycle['cycle_nodes'])} nodes)"

            findings.append(DriftFinding(
                severity="ERROR",
                category="CYCLE",
                message=f"Cyclic Dependency Detected ({cycle['length']} hops): {cycle_str}",
                symbol_or_path=cycle["cycle_nodes"][0] if cycle["cycle_nodes"] else ""
            ))

        for group in import_cycles(self._module_imports()):
            shown = ", ".join(group[:5]) + (f" ... ({len(group)} files)" if len(group) > 5 else "")
            findings.append(DriftFinding(
                severity="ERROR",
                category="CYCLE",
                message=f"Cyclic Import Detected between {len(group)} files: {shown}",
                symbol_or_path=group[0]
            ))

        return findings

    def check_blast_radius(self, modified_files: List[str], max_impact_threshold: int = 5) -> List[DriftFinding]:
        """List changed files that much other code uses, most used first. Information, not an alarm (DEV-317).

        The graph records callers on functions and classes, so the count is over a file's symbols."""
        counted: List[Tuple[int, DriftFinding]] = []
        with self.store._get_connection() as conn:
            for fpath in modified_files:
                rows = conn.execute(
                    """
                    SELECT DISTINCT user.id, user.name, user.path
                    FROM nodes used
                    JOIN edges e ON e.target_id = used.id
                    JOIN nodes user ON user.id = e.source_id
                    WHERE used.path = ? AND used.node_type IN ('file', 'class', 'function', 'method')
                      AND user.path <> used.path AND user.node_type IN ('file', 'class', 'function', 'method')
                    ORDER BY user.path, user.name;
                    """,
                    (fpath,)
                ).fetchall()
                if len(rows) >= max_impact_threshold:
                    sample = ", ".join(f"{r['name']} ({r['path']})" for r in rows[:3])
                    counted.append((len(rows), DriftFinding(
                        severity="INFO",
                        category="BLAST_RADIUS",
                        message=f"'{fpath}' has {len(rows)} direct callers in other files (e.g. {sample}).",
                        symbol_or_path=fpath
                    )))
        return [finding for _, finding in sorted(counted, key=lambda c: (-c[0], c[1].symbol_or_path))]

    def check_unlinked_debt(self, modified_files: List[str]) -> List[DriftFinding]:
        """Detect unindexed files or public symbols lacking documentation."""
        findings: List[DriftFinding] = []

        from agtoosa.parser.scanner import (
            DEFAULT_IGNORE_DIRS,
            DEFAULT_IGNORE_EXTENSIONS,
            DEFAULT_IGNORE_FILENAMES,
        )

        for fpath in modified_files:
            # Skip hidden files or configuration files in hidden directories (e.g. .github, .gitignore)
            if fpath.startswith(".") or "/." in fpath:
                continue

            p = Path(fpath)
            if (
                p.name.lower() in DEFAULT_IGNORE_FILENAMES
                or p.suffix.lower() in DEFAULT_IGNORE_EXTENSIONS
                or any(part in DEFAULT_IGNORE_DIRS for part in p.parts)
            ):
                continue

            on_disk = self.workspace_root / fpath
            if on_disk.is_file() and on_disk.stat().st_size == 0:
                continue  # the indexer skips empty files, so no build could clear this warning (DEV-379)

            file_node = self.store.get_node(f"file:{fpath}")
            if not file_node:
                findings.append(DriftFinding(
                    severity="WARNING",
                    category="UNLINKED_CODE",
                    message=f"File '{fpath}' is modified in Git but not indexed in the knowledge graph. Run 'agtoosa graph build'.",
                    symbol_or_path=fpath
                ))

        return findings

    def check_spec_drift(self, diff_base: Optional[str] = None) -> Tuple[List[DriftFinding], Optional[Dict[str, Any]]]:
        """Spec-to-code drift gate (DEV-279): unowned code and lost criterion proof block the change."""
        from agtoosa.workflow import spec_drift

        archived_since = spec_drift.archive_base(self.workspace_root, diff_base or "HEAD")
        if not any(self.workspace_root.glob(spec_drift.SPEC_GLOB)) and \
                not spec_drift.newly_archived_specs(self.workspace_root, archived_since):
            return [], None
        try:
            result = spec_drift.run(self.workspace_root, base_ref=diff_base or "HEAD", junit_path=self.junit_path,
                                  linked=self._spec_links())
        except spec_drift.DriftConfigError as exc:
            return [DriftFinding("ERROR", "SPEC_DRIFT", f"Spec drift gate could not run: {exc}", "docs/spec-drift.json")], None
        findings = [DriftFinding("ERROR", "SPEC_DRIFT", f.message, f.path) for f in result["findings"]]
        return findings, spec_drift.public_view(result)

    def _spec_links(self) -> Dict[str, Set[str]]:
        """Story id -> file paths tied to it by graph ``implements`` / ``verifies`` / ``evidenced_by`` edges."""
        # Federated repositories may use the same story ids; their specs do not own this workspace's code.
        nodes = {n["id"]: n for n in self.store.get_all_nodes() if not n["id"].startswith("repo:")}
        links: Dict[str, Set[str]] = {}
        for edge in self.store.get_all_edges():
            if edge.get("edge_type") not in ("implements", "verifies", "evidenced_by"):
                continue
            if edge.get("provenance") == "spec-link":
                continue  # read from the spec text, which the drift gate judges itself (DEV-310)
            ends = (nodes.get(edge["source_id"]), nodes.get(edge["target_id"]))
            for spec_end, code_end in (ends, ends[::-1]):
                if spec_end and code_end and spec_end.get("node_type") in ("story", "criterion", "task") and code_end.get("path"):
                    story = re.search(r"DEV-\d+[a-z]?", f"{spec_end['id']} {spec_end.get('path', '')}")
                    if story:
                        links.setdefault(story.group(0), set()).add(code_end["path"])
        return links

    def get_git_modified_files(self) -> List[str]:
        """Query Git status for modified, added, or untracked files."""
        try:
            res = subprocess.run(
                ["git", "status", "--porcelain", "-uall"],
                cwd=self.workspace_root,
                capture_output=True,
                text=True, encoding="utf-8", errors="replace",
                check=True
            )
            files = []
            for line in res.stdout.splitlines():
                line = line.strip()
                if not line:
                    continue
                parts = line.split()
                if len(parts) >= 2:
                    p_str = parts[-1]
                    target_p = self.workspace_root / p_str
                    if target_p.is_file():
                        files.append(p_str)
            return sorted(list(set(files)))
        except (subprocess.SubprocessError, FileNotFoundError):
            return []

    def _inside_git_tree(self) -> bool:
        probe = subprocess.run(["git", "rev-parse", "--is-inside-work-tree"],
                               cwd=self.workspace_root, capture_output=True, text=True, encoding="utf-8", errors="replace")
        return probe.returncode == 0

    def diff_against_git(self, base_ref: str = "HEAD") -> Dict[str, Any]:
        """Map Git line diffs directly to graph symbols and blast radius."""
        modified_files: List[str] = []
        symbol_impacts: List[Dict[str, Any]] = []
        error = ""

        try:
            from agtoosa.workflow.change_base import find_change_base
            base = find_change_base(self.workspace_root, base_ref)
            error = base.reason
            start = base.commit or base_ref

            # 1. Get changed files
            res = subprocess.run(
                ["git", "diff", "-z", "--name-only", start, "--"],
                cwd=self.workspace_root,
                capture_output=True,
                text=True,
                encoding="utf-8",
                errors="replace"
            )
            if res.returncode != 0 and not error and self._inside_git_tree():
                error = "git diff failed"
            if res.returncode == 0:
                modified_files = [name for name in res.stdout.split("\0") if name]

            # 2. Get line diffs per file and intersect with symbol locations
            diff_res = subprocess.run(
                ["git", "-c", "core.quotePath=false", "diff", "-U0", "--no-color", "--no-ext-diff",
                 "--src-prefix=a/", "--dst-prefix=b/", start, "--"],
                cwd=self.workspace_root,
                capture_output=True,
                text=True,
                encoding="utf-8",
                errors="replace"
            )
            current_file: Optional[str] = None
            hunk_regex = re.compile(r"^@@ -[0-9]+(?:,[0-9]+)? \+([0-9]+)(?:,([0-9]+))? @@")

            changed_lines_by_file: Dict[str, Set[int]] = {}

            for line in diff_res.stdout.splitlines():
                if line.startswith("+++ b/"):
                    current_file = line[6:].strip()
                    changed_lines_by_file.setdefault(current_file, set())
                elif line.startswith("@@ ") and current_file:
                    m = hunk_regex.match(line)
                    if m:
                        start = int(m.group(1))
                        count = int(m.group(2)) if m.group(2) else 1
                        for lnum in range(start, start + count):
                            changed_lines_by_file[current_file].add(lnum)

            # 3. Intersect lines with symbols in knowledge graph
            for fpath, lines in changed_lines_by_file.items():
                with self.store._get_connection() as conn:
                    rows = conn.execute(
                        "SELECT id, name, node_type, start_line, end_line FROM nodes WHERE path = ? AND node_type IN ('class', 'function');",
                        (fpath,)
                    ).fetchall()
                    for r in rows:
                        s_start = r["start_line"]
                        s_end = r["end_line"] or s_start
                        if s_start and any(s_start <= lnum <= s_end for lnum in lines):
                            # Symbol was directly modified
                            sym_id = r["id"]
                            impact = self.known_impacts.get(sym_id) or compute_impact(self.store, sym_id, max_depth=3, spectral=False)
                            impacted_cnt: int = int(impact["impacted_count"]) if (impact and "impacted_count" in impact) else 0
                            symbol_impacts.append({
                                "id": sym_id,
                                "name": r["name"],
                                "type": r["node_type"],
                                "path": fpath,
                                "impacted_count": impacted_cnt,
                                "top_dependents": [imp["name"] for imp in (impact["impacted"][:3] if impact else [])]
                            })

        except Exception as exc:
            error = f"{type(exc).__name__}: {exc}"

        return {
            "error": error,
            "base_ref": base_ref,
            "modified_file_count": len(modified_files),
            "modified_files": modified_files,
            "directly_modified_symbols": symbol_impacts,
            "high_risk_symbols": [s for s in symbol_impacts if int(s.get("impacted_count", 0)) >= 5]
        }

    def review(self, modified_files: Optional[List[str]] = None, diff_base: Optional[str] = None) -> DriftReport:
        """Execute full review pipeline: layers, cycles, blast radius, unlinked debt, and PR diff."""
        if modified_files is None and diff_base:
            from agtoosa.workflow import spec_drift
            modified_files = spec_drift.changed_files(self.workspace_root, diff_base)
        elif modified_files is None:
            modified_files = self.get_git_modified_files()

        findings: List[DriftFinding] = self.check_graph_integrity()

        # 1. Layer boundary checks
        findings.extend(self.check_layer_invariants())

        # 2. Cycle detection
        findings.extend(self.check_cycles())

        # 3. Widely used code, listed for information
        findings.extend(self.check_blast_radius(modified_files))

        # 4. Unlinked code & debt
        findings.extend(self.check_unlinked_debt(modified_files))

        # 5. Monorepo package boundary checks (if monorepo detected)
        try:
            from agtoosa.review.monorepo import MonorepoBoundaryEngine
            mono_engine = MonorepoBoundaryEngine(self.workspace_root, store=self.store)
            mono_report = mono_engine.check_boundaries()
            if mono_report.is_monorepo:
                for v in mono_report.violations:
                    findings.append(DriftFinding(
                        severity=v.severity,
                        category=f"MONOREPO_{v.rule}",
                        message=f"[{v.rule}] {v.message}",
                        symbol_or_path=v.source_file or v.source_package
                    ))
        except Exception as exc:
            findings.append(DriftFinding(
                severity="ERROR",
                category="CHECK_FAILED",
                message=f"The monorepo boundary check could not run ({type(exc).__name__}: {exc}).",
                symbol_or_path=""
            ))

        # 5b. Spec-to-code drift (DEV-279)
        drift_findings, spec_drift_summary = self.check_spec_drift(diff_base)
        findings.extend(drift_findings)

        # 5. Affected stories
        affected_stories = set()
        for fpath in modified_files:
            file_node = self.store.get_node(f"file:{fpath}")
            if file_node:
                neighbors = self.store.get_neighbors(file_node["id"], direction="in")
                for n in neighbors:
                    if n.get("node_type") == "story":
                        affected_stories.add(n["name"])

        # 6. Optional Git PR Diff
        pr_diff_summary = None
        if diff_base:
            pr_diff_summary = self.diff_against_git(diff_base)
            if pr_diff_summary.get("error"):
                findings.append(DriftFinding(
                    severity="WARNING",
                    category="CHECK_FAILED",
                    message=f"Not checked: the change since '{diff_base}' could not be read. {pr_diff_summary['error']}",
                    symbol_or_path=""
                ))

        # Verdict calculation
        has_errors = any(f.severity == "ERROR" for f in findings)
        has_warnings = any(f.severity == "WARNING" for f in findings)

        if has_errors:
            verdict = "BLOCKED"
        elif has_warnings:
            verdict = "WARNING"
        else:
            verdict = "APPROVED"

        return DriftReport(
            verdict=verdict,
            findings=findings,
            modified_files=modified_files,
            affected_stories=sorted(list(affected_stories)),
            pr_diff_summary=pr_diff_summary,
            spec_drift=spec_drift_summary,
        )
