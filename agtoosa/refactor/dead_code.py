"""Dead Code & Zombie Symbol Pruning Engine (DEV-020 / Stage 20).

Identifies zero-caller unreachable AST nodes in the knowledge graph and generates
safe deprecation/deletion refactoring plans:
- Functions, classes, and methods with no incoming call edges (zombie symbols).
- Entrypoint exclusion: skips known entrypoints (main, __init__, CLI handlers, test functions).
- Confidence scoring: low/medium/high based on node type, connectivity, and naming patterns.
- Safe deletion blueprints with step-by-step instructions.
"""

import ast
from collections import defaultdict
from dataclasses import dataclass, field, asdict
import json
import re
from pathlib import Path
from typing import Any, Dict, Iterator, List, Optional, Set, Tuple

from agtoosa.core.security import is_safe_path
from agtoosa.graph.store import GraphStore
from agtoosa.parser.scanner import DEFAULT_IGNORE_DIRS


# Patterns that indicate a node is a legitimate entrypoint and should NOT be flagged
ENTRYPOINT_PATTERNS = {
    # Python entrypoints and magic methods
    "main", "__main__", "__init__", "__new__", "__del__",
    "__enter__", "__exit__", "__call__", "__repr__", "__str__",
    "__eq__", "__hash__", "__lt__", "__gt__", "__le__", "__ge__",
    "__len__", "__iter__", "__next__", "__getitem__", "__setitem__",
    "__contains__", "__add__", "__sub__", "__mul__",
    # Testing frameworks
    "setUp", "tearDown", "setUpClass", "tearDownClass",
    "setUpModule", "tearDownModule",
    # Common framework hooks & serialization
    "on_ready", "on_start", "on_stop", "on_event",
    "handle", "handler", "callback", "middleware",
    "configure", "setup", "teardown", "cleanup", "dispose",
    "to_dict", "from_dict", "to_json", "from_json", "dict", "json", "as_dict",
    "can_parse", "parse", "extract", "validate", "status_file_path",
    # Frontend and extension lifecycle
    "activate", "deactivate", "escapeHtml", "runAgtoosaCli",
}

ENTRYPOINT_PREFIXES = (
    "test_", "Test", "cmd_", "handle_", "on_", "visit_",
    "render", "format", "show", "resize", "reset", "update", "switch", "is_connected",
)
ENTRYPOINT_PATH_PATTERNS = (
    "test_", "tests/", "conftest", "__main__", "cli/", "migrations/",
    "extension/", "web/js/",
)


NAME_FILES = {".html", ".htm", ".jinja", ".jinja2", ".j2", ".vue", ".svelte", ".xml",
              ".json", ".toml", ".yaml", ".yml", ".cfg", ".ini"}
MAX_NAME_FILE_BYTES = 1_000_000
RUN_TIME_WORDS = ("getattr", "methodcaller", "globals")
Functions = (ast.FunctionDef, ast.AsyncFunctionDef)


def _is_lock_file(name: str) -> bool:
    return "lock" in re.split(r"[-_.]", name.lower())


def _name_parts(expr: ast.AST, assigned: Dict[str, List[ast.AST]], depth: int = 0) -> List[Tuple[str, str]]:
    """The fixed (start, end) of each name an expression can build; ('', '') when nothing is fixed."""
    if isinstance(expr, ast.Constant):
        return [] if not isinstance(expr.value, str) else [(expr.value, expr.value)]
    if isinstance(expr, ast.JoinedStr) and expr.values:
        first, last = expr.values[0], expr.values[-1]
        return [(first.value if isinstance(first, ast.Constant) else "", last.value if isinstance(last, ast.Constant) else "")]
    if isinstance(expr, ast.BinOp) and isinstance(expr.op, ast.Add):
        starts = _name_parts(expr.left, assigned, depth) or [("", "")]
        ends = _name_parts(expr.right, assigned, depth) or [("", "")]
        return [(s[0], e[1]) for s in starts for e in ends]
    template = None
    if isinstance(expr, ast.BinOp) and isinstance(expr.op, ast.Mod):
        template = expr.left
    elif isinstance(expr, ast.Call) and isinstance(expr.func, ast.Attribute) and expr.func.attr == "format":
        template = expr.func.value
    if isinstance(template, ast.Constant) and isinstance(template.value, str):
        pieces = re.split(r"%[^a-zA-Z%]*[a-zA-Z]|\{[^}]*\}", template.value)
        return [(pieces[0], pieces[-1])]
    if isinstance(expr, ast.IfExp):
        return _name_parts(expr.body, assigned, depth) + _name_parts(expr.orelse, assigned, depth)
    if isinstance(expr, ast.Name) and depth < 3 and assigned.get(expr.id):
        return [part for value in assigned[expr.id] for part in _name_parts(value, assigned, depth + 1)]
    return [("", "")]


def _called(expr: ast.AST) -> str:
    if not isinstance(expr, ast.Call):
        return ""
    return getattr(expr.func, "id", "") or getattr(expr.func, "attr", "")


def _run_time_names(tree: ast.AST) -> List[Tuple[str, str]]:
    """The fixed parts of every name this file looks up at run time."""
    found: List[Tuple[str, str]] = []
    assigned: Dict[str, List[ast.AST]] = {}
    for item in ast.walk(tree):
        if isinstance(item, ast.Assign):
            for target in item.targets:
                if isinstance(target, ast.Name):
                    assigned.setdefault(target.id, []).append(item.value)
        elif isinstance(item, ast.AnnAssign) and isinstance(item.target, ast.Name) and item.value:
            assigned.setdefault(item.target.id, []).append(item.value)
    for item in ast.walk(tree):
        looked_up: Optional[ast.AST] = None
        if _called(item) == "getattr" and len(item.args) > 1:
            looked_up = item.args[1]
        elif _called(item) == "methodcaller" and item.args:
            looked_up = item.args[0]
        elif isinstance(item, ast.Subscript) and _called(item.value) == "globals":
            looked_up = item.slice
        elif _called(item) == "get" and _called(getattr(item.func, "value", None)) == "globals" and item.args:
            looked_up = item.args[0]
        if looked_up is not None:
            found += _name_parts(looked_up, assigned)
    return found


class UseSigns:
    """Signs that a symbol without a visible caller may still be in use (DEV-312).

    A library, a template or a name built at run time can reach a function without a call the graph sees.
    The workspace is read once, and only when a candidate needs it.
    """

    def __init__(self, workspace_root: Path, symbols: List[Dict[str, Any]]):
        self.root = Path(workspace_root)
        self.symbols = symbols
        self._trees: Dict[str, Optional[ast.AST]] = {}
        self._words: Optional[Dict[str, str]] = None
        self._lookups: Optional[List[Tuple[str, str, str]]] = None

    def reason(self, name: str, path: str, start_line: int) -> str:
        """Why the symbol may be in use, or '' when there is no sign of it."""
        if not path.endswith(".py"):
            return "Agtoosa deletes Python code only; check this one by hand"
        base = self._outside_base(path, name, start_line)
        if base:
            return f"its class extends '{base}' from outside this workspace, which may call it"
        named_in = self._name_files().get(name)
        if named_in:
            return f"its name appears in {named_in}"
        for start, end, source in self._run_time_lookups():
            if (start or end) and name.startswith(start) and name.endswith(end):
                return f"{source} looks up names like '{start}…{end}' at run time"
            if not (start or end) and source == path:
                return f"{source} looks up names at run time"
        return ""

    def _files(self) -> Iterator[Tuple[Path, str]]:
        """Every workspace file outside ignored and hidden folders, with its relative path."""
        pending = [self.root]
        while pending:
            try:
                entries = sorted(pending.pop().iterdir())
            except OSError:
                continue
            for entry in entries:
                if entry.is_symlink():
                    continue
                if entry.is_dir():
                    if entry.name not in DEFAULT_IGNORE_DIRS and not entry.name.startswith("."):
                        pending.append(entry)
                else:
                    yield entry, entry.relative_to(self.root).as_posix()

    def _name_files(self) -> Dict[str, str]:
        """Each word in a template or configuration file, with the first file that holds it."""
        if self._words is None:
            self._words = {}
            for full, rel in self._files():
                if full.suffix.lower() not in NAME_FILES or _is_lock_file(full.name):
                    continue
                try:
                    if full.stat().st_size > MAX_NAME_FILE_BYTES:
                        continue
                    text = full.read_text(encoding="utf-8", errors="ignore")
                except OSError:
                    continue
                for word in set(re.findall(r"\w+", text)):
                    self._words.setdefault(word, rel)
        return self._words

    def _run_time_lookups(self) -> List[Tuple[str, str, str]]:
        if self._lookups is None:
            self._lookups = []
            for full, rel in self._files():
                if full.suffix != ".py":
                    continue
                try:
                    text = full.read_text(encoding="utf-8", errors="ignore")
                except OSError:
                    continue
                tree = self._tree(rel) if any(word in text for word in RUN_TIME_WORDS) else None
                if tree is not None:
                    self._lookups += [(start, end, rel) for start, end in dict.fromkeys(_run_time_names(tree))]
        return self._lookups

    def _tree(self, rel: str) -> Optional[ast.AST]:
        if rel not in self._trees:
            full = self.root / rel
            try:
                self._trees[rel] = ast.parse(full.read_bytes()) if is_safe_path(full, self.root) else None
            except (OSError, SyntaxError, ValueError):
                self._trees[rel] = None
        return self._trees[rel]

    def _outside_base(self, path: str, name: str, start_line: int) -> str:
        """The class from outside the workspace that the method's class extends, directly or through others."""
        tree = self._tree(path)
        for item in ast.walk(tree) if tree is not None else ():
            if isinstance(item, ast.ClassDef) and any(
                    isinstance(child, Functions) and child.name == name and child.lineno == start_line for child in item.body):
                return self._follow_bases(item, path, set())
        return ""

    def _follow_bases(self, cls: ast.ClassDef, path: str, seen: Set[Tuple[str, str]]) -> str:
        if (path, cls.name) in seen:
            return ""
        seen.add((path, cls.name))
        outside = self._outside_imports(path)
        for base in cls.bases:
            while isinstance(base, ast.Subscript):  # Generic[T]
                base = base.value
            shown = ast.unparse(base)
            if shown == "object":
                continue
            homes = [n["path"] for n in self.symbols if n.get("node_type") == "class" and n.get("name") == shown.split(".")[-1]]
            if shown.split(".")[0] in outside or not homes:
                return shown
            for home in dict.fromkeys(homes):
                for item in ast.walk(self._tree(home) or ast.Module(body=[], type_ignores=[])):
                    if isinstance(item, ast.ClassDef) and item.name == shown.split(".")[-1]:
                        found = self._follow_bases(item, home, seen)
                        if found:
                            return found
        return ""

    def _outside_imports(self, path: str) -> Set[str]:
        """Names this file imports from packages that are not in the workspace."""
        inside = {part for n in self.symbols for part in Path(str(n.get("path") or "")).with_suffix("").parts}
        names: Set[str] = set()
        for item in ast.walk(self._tree(path) or ast.Module(body=[], type_ignores=[])):
            if isinstance(item, ast.Import):
                names |= {(a.asname or a.name).split(".")[0] for a in item.names if a.name.split(".")[0] not in inside}
            elif isinstance(item, ast.ImportFrom) and not item.level and (item.module or "").split(".")[0] not in inside:
                names |= {a.asname or a.name for a in item.names}
        return names


@dataclass
class ZombieSymbol:
    """A symbol identified as potentially dead/unreachable code."""
    node_id: str
    name: str
    node_type: str
    path: str
    start_line: int
    end_line: int
    confidence: str  # "low", "medium", "high"
    reason: str
    estimated_lines: int
    safe_to_delete: bool
    deletion_steps: List[str]
    review_reason: str = ""  # why it is kept, when it is not safe to delete

    def to_dict(self) -> Dict[str, Any]:
        return asdict(self)


@dataclass
class DeadCodeReport:
    """Complete dead code analysis report."""
    total_symbols_analyzed: int
    total_dead_candidates: int
    total_estimated_dead_lines: int
    confidence_breakdown: Dict[str, int]
    zombies: List[ZombieSymbol] = field(default_factory=list)

    def to_dict(self) -> Dict[str, Any]:
        return {
            "total_symbols_analyzed": self.total_symbols_analyzed,
            "total_dead_candidates": self.total_dead_candidates,
            "total_estimated_dead_lines": self.total_estimated_dead_lines,
            "confidence_breakdown": self.confidence_breakdown,
            "zombies": [z.to_dict() for z in self.zombies]
        }


class DeadCodePruner:
    """Identifies zero-caller unreachable AST nodes and generates safe deletion refactors."""

    def __init__(self, store: GraphStore, workspace_root: Optional[Path] = None):
        self.store = store
        self.workspace_root = workspace_root or Path.cwd()

    def analyze(self, min_confidence: str = "low") -> DeadCodeReport:
        """Find all potentially dead symbols in the knowledge graph.

        Args:
            min_confidence: Minimum confidence threshold ("low", "medium", "high").

        Returns:
            DeadCodeReport with identified zombie symbols.
        """
        confidence_levels = {"low": 0, "medium": 1, "high": 2}
        min_level = confidence_levels.get(min_confidence, 0)

        nodes = self.store.get_all_nodes()
        edges = self.store.get_all_edges()

        # Build adjacency maps
        callers_of: Dict[str, Set[str]] = defaultdict(set)
        callees_of: Dict[str, Set[str]] = defaultdict(set)
        contained_by: Dict[str, str] = {}
        topic_publishers: Dict[str, Set[str]] = defaultdict(set)
        topic_subscribers: Dict[str, Set[str]] = defaultdict(set)

        for e in edges:
            src = e["source_id"]
            tgt = e["target_id"]
            etype = e.get("edge_type", "")

            if etype == "contains":
                contained_by[tgt] = src
            elif etype in ("calls", "imports", "uses", "verifies", "evidenced_by", "routes_to"):
                callers_of[tgt].add(src)
                callees_of[src].add(tgt)
            elif etype == "injects":
                # Consumer src injects provider tgt (can be symbol:name or node id)
                callers_of[tgt].add(src)
                callees_of[src].add(tgt)
            elif etype == "publishes":
                topic_publishers[tgt].add(src)
                callees_of[src].add(tgt)
            elif etype == "subscribes":
                topic_subscribers[tgt].add(src)
            elif etype == "maps_to":
                callers_of[src].add(tgt)

        # Connect publishers to subscribers through topics
        for top_id, subs in topic_subscribers.items():
            pubs = topic_publishers.get(top_id, set())
            for sub in subs:
                if pubs:
                    callers_of[sub].update(pubs)
                else:
                    callers_of[sub].add(top_id)

        # Analyze each code symbol
        code_types = {"function", "class", "method"}
        code_nodes = [n for n in nodes if n.get("node_type", "") in code_types]

        zombies: List[ZombieSymbol] = []
        signs = UseSigns(self.workspace_root, code_nodes)

        for node in code_nodes:
            nid = node["id"]
            name = node.get("name", "")
            ntype = node.get("node_type", "")
            path = node.get("path", "")
            start_line = node.get("start_line", 0) or 0
            end_line = node.get("end_line", 0) or 0

            # Skip known entrypoints
            if self._is_entrypoint(name, path, ntype):
                continue

            # Count non-containment incoming edges (actual callers + DI consumers)
            incoming_callers = callers_of.get(nid, set()) | callers_of.get(f"symbol:{name}", set())

            if len(incoming_callers) == 0:
                # If symbol is actively referenced in its own file (e.g. self._init_db()), skip it!
                if self._has_file_references(path, name, start_line, max(start_line, end_line)):
                    continue

                # Zero callers — potential dead code
                confidence = self._assess_confidence(node, incoming_callers, callees_of, contained_by, nodes)
                
                # If referenced anywhere in other workspace files, downgrade confidence and mark unsafe
                if self._has_workspace_references(name, path):
                    confidence = "low"
                    review = "its name appears in another source file"
                elif confidence == "low":
                    review = "it is public, so code outside this workspace may use it"
                else:
                    review = signs.reason(name, path, start_line)
                safe = not review

                conf_level = confidence_levels.get(confidence, 0)

                if conf_level >= min_level:
                    estimated_lines = max(1, end_line - start_line + 1)
                    reason = self._build_reason(node, incoming_callers)
                    steps = self._build_deletion_steps(node, callees_of)

                    zombies.append(ZombieSymbol(
                        node_id=nid,
                        name=name,
                        node_type=ntype,
                        path=path,
                        start_line=start_line,
                        end_line=end_line,
                        confidence=confidence,
                        estimated_lines=estimated_lines,
                        safe_to_delete=safe,
                        reason=reason,
                        deletion_steps=steps,
                        review_reason=review,
                    ))

        # Sort by confidence (high first), then by estimated_lines (large first)
        order = {"high": 0, "medium": 1, "low": 2}
        zombies.sort(key=lambda z: (order.get(z.confidence, 3), -z.estimated_lines))

        total_dead_lines = sum(z.estimated_lines for z in zombies)
        breakdown = defaultdict(int)
        for z in zombies:
            breakdown[z.confidence] += 1

        return DeadCodeReport(
            total_symbols_analyzed=len(code_nodes),
            total_dead_candidates=len(zombies),
            total_estimated_dead_lines=total_dead_lines,
            confidence_breakdown=dict(breakdown),
            zombies=zombies,
        )

    def _get_file_content(self, rel_path: str) -> Optional[str]:
        if not hasattr(self, "_content_cache"):
            self._content_cache: Dict[str, Optional[str]] = {}
        if rel_path not in self._content_cache:
            full_path = self.workspace_root / rel_path
            if full_path.is_file() and not full_path.is_symlink() and is_safe_path(full_path, self.workspace_root):
                try:
                    self._content_cache[rel_path] = full_path.read_text(encoding="utf-8", errors="ignore")
                except Exception:
                    self._content_cache[rel_path] = None
            else:
                self._content_cache[rel_path] = None
        return self._content_cache[rel_path]

    def _has_file_references(self, rel_path: str, symbol_name: str, start_line: int, end_line: int) -> bool:
        """Check if symbol identifier appears in the file outside its own definition."""
        content = self._get_file_content(rel_path)
        if not content:
            return False
        pattern = re.compile(r'\b' + re.escape(symbol_name) + r'\b')
        for idx, line in enumerate(content.splitlines(), start=1):
            if start_line <= idx <= end_line:
                continue
            if pattern.search(line):
                return True
        return False

    def _has_workspace_references(self, symbol_name: str, defining_path: str) -> bool:
        """Check if symbol identifier appears in any other source file in workspace."""
        pattern = re.compile(r'\b' + re.escape(symbol_name) + r'\b')
        if (self.workspace_root / "agtoosa").exists():
            search_dirs = [self.workspace_root / "agtoosa", self.workspace_root / "tests"]
        else:
            search_dirs = [self.workspace_root]
        for s_dir in search_dirs:
            if not s_dir.exists():
                continue
            for ext in ("*.py", "*.ts", "*.js"):
                for f in s_dir.rglob(ext):
                    if any(p in (".git", ".agtoosa", "node_modules", ".venv", "venv", "__pycache__", "dist", "build") for p in f.parts):
                        continue
                    rel = str(f.relative_to(self.workspace_root)).replace("\\", "/")
                    if rel == defining_path:
                        continue
                    c = self._get_file_content(rel)
                    if c and pattern.search(c):
                        return True
        return False

    def _is_entrypoint(self, name: str, path: str, node_type: str) -> bool:
        """Check if a symbol is a known entrypoint and should be excluded from dead code analysis."""
        # Exact name matches
        if name in ENTRYPOINT_PATTERNS:
            return True

        # Prefix matches
        if any(name.startswith(p) for p in ENTRYPOINT_PREFIXES):
            return True

        # Path-based exclusions (tests, CLI, migrations, etc.)
        path_lower = path.lower().replace("\\", "/")
        if any(pat in path_lower for pat in ENTRYPOINT_PATH_PATTERNS):
            return True

        # Dunder methods
        if name.startswith("__") and name.endswith("__"):
            return True

        # Decorated exports (heuristic: capitalized class names are likely public API)
        if node_type == "class" and name[0:1].isupper():
            # Check if it looks like a public exported class
            if any(kw in name.lower() for kw in ("mixin", "base", "abstract", "interface", "protocol")):
                return True

        return False

    def _assess_confidence(self, node: Dict[str, Any], incoming: Set[str],
                           callees_of: Dict[str, Set[str]], contained_by: Dict[str, str],
                           all_nodes: List[Dict[str, Any]]) -> str:
        """Assess confidence that a symbol is truly dead code.

        Returns: "low", "medium", or "high"
        """
        name = node.get("name", "")
        path = node.get("path", "")
        ntype = node.get("node_type", "")
        nid = node["id"]

        # High confidence: private/internal functions with zero callers
        if name.startswith("_") and not name.startswith("__"):
            return "high"

        # High confidence: helper functions in internal modules
        if "_internal" in path or "_private" in path or "_helpers" in path:
            return "high"

        # Medium confidence: regular functions in non-public modules
        if ntype == "function" and not name[0:1].isupper():
            return "medium"

        # Medium confidence: methods (non-dunder) of classes
        if ntype == "method":
            return "medium"

        # Low confidence: public classes or ambiguous symbols
        return "low"

    def _build_reason(self, node: Dict[str, Any], callers: Set[str]) -> str:
        """Build a human-readable explanation for why this symbol is flagged."""
        name = node.get("name", "")
        ntype = node.get("node_type", "")
        path = node.get("path", "")

        return (
            f"Zero incoming callers detected for {ntype} '{name}' in {path}. "
            f"No function, class, or test in the knowledge graph references this symbol."
        )

    def _build_deletion_steps(self, node: Dict[str, Any], callees_of: Dict[str, Set[str]]) -> List[str]:
        """Generate step-by-step safe deletion instructions."""
        name = node.get("name", "")
        path = node.get("path", "")
        start = node.get("start_line", "?")
        end = node.get("end_line", "?")
        nid = node["id"]

        steps = [
            f"1. Verify '{name}' is not referenced via dynamic dispatch, reflection, or string-based imports.",
            f"2. Search codebase for string references: grep -rn '{name}' --include='*.py'",
            f"3. Remove {node.get('node_type', 'symbol')} '{name}' from {path} (lines {start}-{end}).",
        ]

        # Check if this symbol calls other things that might become orphaned
        outgoing = callees_of.get(nid, set())
        if outgoing:
            steps.append(
                f"4. Review {len(outgoing)} downstream callee(s) — they may also become dead code after removal."
            )

        steps.append(f"{len(steps) + 1}. Run full test suite to verify no regressions.")
        return steps


def format_dead_code_text(report: DeadCodeReport, verbose: bool = False) -> str:
    """Format dead code report for terminal output with scannable candidate table (DEV-051)."""
    lines: List[str] = []
    lines.append("=" * 60)
    lines.append("🧹 Dead Code & Zombie Symbol Pruning Report")
    lines.append("=" * 60)
    lines.append(f"\n📊 Analysis Summary:")
    lines.append(f"   • Total Symbols Analyzed:   {report.total_symbols_analyzed}")
    lines.append(f"   • Dead Code Candidates:     {report.total_dead_candidates}")
    lines.append(f"   • Estimated Pruneable Lines: {report.total_estimated_dead_lines}")

    if report.confidence_breakdown:
        lines.append(f"\n   📈 Confidence Breakdown:")
        for level in ("high", "medium", "low"):
            count = report.confidence_breakdown.get(level, 0)
            if count:
                emoji = {"high": "🔴", "medium": "🟡", "low": "🟢"}.get(level, "⚪")
                lines.append(f"      {emoji} {level.capitalize()}: {count} symbol(s)")

    if not report.zombies:
        lines.append("\n   ✨ No dead code detected! Codebase is clean.")
        return "\n".join(lines)

    lines.append(f"\n{'─' * 80}")
    lines.append(f"🧟 Zombie Symbols ({len(report.zombies)} candidates):")
    lines.append(
        f"   {'CONFIDENCE':<11} {'TYPE':<10} {'SYMBOL':<24} {'FILE:LINE':<28} {'LINES':>5}  {'STATUS'}"
    )
    lines.append(f"  {'─' * 95}")

    for z in report.zombies:
        badge = {"high": "🔴 HIGH  ", "medium": "🟡 MEDIUM", "low": "🟢 LOW   "}.get(z.confidence, "⚪ UNKNOWN")
        type_str = f"{z.node_type:<10}"[:10]
        name_str = f"{z.name:<24}"[:24]
        loc_str = f"{z.path}:{z.start_line}"
        if len(loc_str) > 28:
            loc_str = "..." + loc_str[-25:]
        loc_str = f"{loc_str:<28}"
        lines_str = f"{z.estimated_lines:>5}"
        status_str = "✅ Safe to Delete" if z.safe_to_delete else "⚠️  Needs Review"
        lines.append(f"   {badge} {type_str} {name_str} {loc_str} {lines_str}  {status_str}")
        if z.review_reason:
            lines.append(f"        kept: {z.review_reason}")

    if verbose:
        lines.append(f"\n{'─' * 80}")
        lines.append("📋 Detailed Deletion Guidelines & Rationales:")
        for idx, z in enumerate(report.zombies, start=1):
            conf_emoji = {"high": "🔴", "medium": "🟡", "low": "🟢"}.get(z.confidence, "⚪")
            safe_label = "✅ Safe to Delete" if z.safe_to_delete else "⚠️  Manual Review"
            lines.append(f"\n   [{idx}] {conf_emoji} {z.node_type.upper()}: {z.name}")
            lines.append(f"       📍 {z.path}:{z.start_line}-{z.end_line} ({z.estimated_lines} lines)")
            lines.append(f"       Confidence: {z.confidence.upper()} | {safe_label}")
            lines.append(f"       Reason: {z.reason}")
            lines.append(f"       Deletion Steps:")
            for step in z.deletion_steps:
                lines.append(f"         {step}")
    else:
        lines.append(f"\n💡 Tip: Pass -v / --verbose to view per-symbol deletion rationale and step-by-step guides.")

    lines.append(f"\n{'=' * 60}")
    return "\n".join(lines)


def format_diffstat(diffs: Dict[str, str], max_files: int = 15) -> str:
    """Format a Git-style diffstat summary for unified diffs (DEV-051)."""
    if not diffs:
        return "   (No files modified)"

    file_stats = []
    total_added = 0
    total_deleted = 0

    for path, diff in diffs.items():
        added = 0
        deleted = 0
        for line in diff.splitlines():
            if line.startswith("+") and not line.startswith("+++"):
                added += 1
            elif line.startswith("-") and not line.startswith("---"):
                deleted += 1
        total_added += added
        total_deleted += deleted
        file_stats.append((path, added, deleted))

    file_stats.sort(key=lambda x: (x[1] + x[2]), reverse=True)

    max_change = max((a + d for _, a, d in file_stats), default=1)
    bar_max_width = 20

    out: List[str] = []
    shown_files = file_stats[:max_files]
    for path, added, deleted in shown_files:
        change = added + deleted
        bar_len = max(1, int((change / max(max_change, 1)) * bar_max_width))
        bar = "━" * bar_len

        disp_path = path if len(path) <= 36 else "..." + path[-33:]

        if added > 0 and deleted > 0:
            change_label = f"+{added} -{deleted}"
        elif deleted > 0:
            change_label = f"-{deleted}"
        else:
            change_label = f"+{added}"

        out.append(f"   {disp_path:<36} | {change_label:>7} {bar}")

    if len(file_stats) > max_files:
        out.append(f"   ... ({len(file_stats) - max_files} more file(s))")

    out.append(f"\n   Total: {len(diffs)} file(s) affected (-{total_deleted} lines, +{total_added} lines)")
    return "\n".join(out)

