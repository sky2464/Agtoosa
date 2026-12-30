"""Scoped symbol resolution and candidate set disambiguation (DEV-041).

Addresses R-02 and R-03 by replacing flat global symbol mapping with lexical/module
scoped resolution, preserving unbound reference facts, and refusing to guess targets
when queries or references are ambiguous.
"""

import contextlib
import io
import re
from collections import defaultdict
from dataclasses import dataclass, field
from enum import Enum
import json
from pathlib import Path
from typing import Callable, Dict, List, Optional, Set, Tuple, Any

from agtoosa.graph.store import GraphStore
from agtoosa.parser.swift_linker import connect_swift_edges


class ResolutionStatus(str, Enum):
    RESOLVED = "resolved"
    AMBIGUOUS = "ambiguous"
    UNRESOLVED = "unresolved"


@dataclass
class ResolutionCandidate:
    """A candidate node matching an ambiguous reference or query."""
    node_id: str
    name: str
    node_type: str
    path: str
    score: float = 1.0


@dataclass
class ResolutionResult:
    """Outcome of symbol or node resolution with full provenance."""
    status: ResolutionStatus
    selected_id: Optional[str] = None
    candidates: List[ResolutionCandidate] = field(default_factory=list)
    reason: Optional[str] = None

    def to_dict(self) -> Dict[str, Any]:
        return {
            "status": self.status.value,
            "selected_id": self.selected_id,
            "candidates": [
                {
                    "node_id": c.node_id,
                    "name": c.name,
                    "node_type": c.node_type,
                    "path": c.path,
                    "score": c.score
                }
                for c in self.candidates
            ],
            "reason": self.reason
        }


def _discover_monorepo_packages(workspace_root: Path) -> Dict[str, str]:
    """Discover workspace package aliases from monorepo configs or conventions.

    Returns a mapping of package name to relative directory path:
    e.g. {'@repo/ui': 'packages/ui', '@repo/core': 'packages/core'}
    """
    patterns: List[str] = []

    # 1. pnpm-workspace.yaml
    pnpm_ws = workspace_root / "pnpm-workspace.yaml"
    if pnpm_ws.is_file():
        try:
            lines = pnpm_ws.read_text(encoding="utf-8", errors="replace").splitlines()
            in_packages = False
            for line in lines:
                s = line.strip()
                if s.startswith("packages:"):
                    in_packages = True
                    continue
                if in_packages:
                    if s.startswith("-"):
                        item = s.lstrip("-").strip().strip("'\"")
                        if item:
                            patterns.append(item)
                    elif s and not s.startswith("#"):
                        break
        except Exception:
            pass

    # 2. Root package.json workspaces
    root_pkg = workspace_root / "package.json"
    if root_pkg.is_file():
        try:
            raw = root_pkg.read_text(encoding="utf-8", errors="replace")
            clean_lines = [l for l in raw.splitlines() if not l.strip().startswith(("//", "/*"))]
            data = json.loads("\n".join(clean_lines))
            ws = data.get("workspaces")
            if isinstance(ws, list):
                patterns.extend(ws)
            elif isinstance(ws, dict):
                ws_pkgs = ws.get("packages")
                if isinstance(ws_pkgs, list):
                    patterns.extend(ws_pkgs)
        except Exception:
            pass

    # 3. lerna.json packages
    lerna_json = workspace_root / "lerna.json"
    if lerna_json.is_file():
        try:
            raw = lerna_json.read_text(encoding="utf-8", errors="replace")
            clean_lines = [l for l in raw.splitlines() if not l.strip().startswith(("//", "/*"))]
            data = json.loads("\n".join(clean_lines))
            lerna_pkgs = data.get("packages")
            if isinstance(lerna_pkgs, list):
                patterns.extend(lerna_pkgs)
        except Exception:
            pass

    # 4. Fallback convention patterns
    convention_patterns = ["packages/*", "apps/*", "libs/*", "modules/*", "services/*"]
    for conv in convention_patterns:
        if conv not in patterns:
            patterns.append(conv)

    # Discover packages
    package_aliases: Dict[str, str] = {}
    ignored_parts = {"node_modules", ".git", "dist", "build", ".venv", ".next", "coverage", "__pycache__"}

    for pat in patterns:
        pat_clean = pat.strip().strip("'\"").rstrip("/")
        if not pat_clean or pat_clean.startswith("#") or pat_clean.startswith("!"):
            continue

        if pat_clean.endswith("package.json"):
            glob_pat = pat_clean
        else:
            glob_pat = f"{pat_clean}/package.json"

        try:
            for manifest_path in workspace_root.glob(glob_pat):
                if not manifest_path.is_file():
                    continue
                if manifest_path.parent == workspace_root:
                    continue
                rel_parts = manifest_path.relative_to(workspace_root).parts
                if any(part in ignored_parts for part in rel_parts):
                    continue

                try:
                    m_raw = manifest_path.read_text(encoding="utf-8", errors="replace")
                    m_lines = [l for l in m_raw.splitlines() if not l.strip().startswith(("//", "/*"))]
                    m_data = json.loads("\n".join(m_lines))
                    pkg_name = m_data.get("name")
                    if pkg_name and isinstance(pkg_name, str):
                        pkg_name = pkg_name.strip()
                        if pkg_name:
                            rel_dir = manifest_path.parent.relative_to(workspace_root).as_posix()
                            package_aliases[pkg_name] = rel_dir
                except Exception:
                    continue
        except Exception:
            continue

    return package_aliases


def load_path_aliases(workspace_root: Optional[Path]) -> Dict[str, str]:
    """Parse tsconfig.json/jsconfig.json paths and monorepo package manifests into a prefix replacement map."""
    if not workspace_root:
        return {}

    alias_map: Dict[str, str] = {}

    # 1. Discover monorepo package aliases (e.g. packages/*/package.json name -> rel_dir)
    alias_map.update(_discover_monorepo_packages(workspace_root))

    # 2. Parse tsconfig.json / jsconfig.json / tsconfig.base.json paths
    for config_name in ("tsconfig.json", "jsconfig.json", "tsconfig.base.json"):
        config_path = workspace_root / config_name
        if config_path.is_file():
            try:
                raw = config_path.read_text(encoding="utf-8", errors="replace")
                clean_lines = []
                for line in raw.splitlines():
                    striped = line.strip()
                    if striped.startswith("//") or striped.startswith("/*"):
                        continue
                    clean_lines.append(line)
                clean_content = "\n".join(clean_lines)
                clean_content = re.sub(r",\s*([\]}])", r"\1", clean_content)
                data = json.loads(clean_content)
                opts = data.get("compilerOptions", {})
                paths = opts.get("paths", {})
                base_url = opts.get("baseUrl", ".")

                for alias_pattern, target_list in paths.items():
                    if target_list and isinstance(target_list, list):
                        target_pattern = target_list[0]
                        prefix = alias_pattern.rstrip("*").rstrip("/")
                        target_prefix = target_pattern.rstrip("*").rstrip("/")
                        if base_url and base_url != ".":
                            target_prefix = f"{base_url.strip('/')}/{target_prefix}".strip("/")
                        if target_prefix.startswith("./"):
                            target_prefix = target_prefix[2:]
                        if not target_prefix:
                            target_prefix = "."
                        if prefix:
                            alias_map[prefix] = target_prefix
            except Exception:
                pass

    return alias_map


_CONSTRUCTOR_ASSIGNMENT_RE = re.compile(
    r"^\s*([A-Za-z_][A-Za-z0-9_]*)\s*(?::\s*[^=\n]+)?=\s*([A-Za-z_][A-Za-z0-9_]*)\s*\(",
    re.MULTILINE,
)


def _is_test_file(path: str) -> bool:
    """Return True when a workspace path belongs to the test suite."""
    norm = (path or "").replace("\\", "/")
    if norm.startswith("./"):
        norm = norm[2:]
    if not norm:
        return False
    name = norm.rsplit("/", 1)[-1]
    return (
        norm.startswith(("tests/", "test_"))
        or "/tests/" in norm
        or name.startswith("test_")
        or "_test." in name
    )


def _module_key_from_path(path: str) -> str:
    """Normalize a source path to a slash-form module key (extension and package __init__ stripped)."""
    norm = (path or "").replace("\\", "/")
    head, sep, tail = norm.rpartition("/")
    if "." in tail:
        tail = tail.rsplit(".", 1)[0]
    key = f"{head}{sep}{tail}" if sep else tail
    if key.endswith("/__init__"):
        key = key[: -len("/__init__")]
    elif key == "__init__":
        key = ""
    return key


def _module_matches_path(path: str, module_key: str) -> bool:
    if not module_key:
        return True
    path_key = _module_key_from_path(path)
    return (
        path_key == module_key
        or path_key.endswith(f"/{module_key}")
        or module_key.endswith(f"/{path_key}")
    )


def _import_module_key(
    full_import_name: str,
    raw_meta: Any,
    production_module_keys: Optional[Set[str]] = None,
) -> str:
    """Module scope for an import node: explicit metadata module, else the dotted module path."""
    try:
        meta = json.loads(raw_meta) if raw_meta else {}
    except (TypeError, ValueError):
        meta = {}
    if isinstance(meta, dict):
        module = meta.get("module")
        if module:
            base = str(module).strip(".").replace(".", "/").strip("/")
            name = meta.get("name")
            if name:
                combined = f"{base}/{name}".strip("/")
                if production_module_keys and combined in production_module_keys:
                    return combined
            return base
        if meta.get("name"):
            cleaned = str(full_import_name or "").strip()
            if cleaned and "." in cleaned and "/" not in cleaned:
                return cleaned.rsplit(".", 1)[0].replace(".", "/").strip("/")
            return ""
    cleaned = str(full_import_name or "").strip()
    if cleaned and "." in cleaned and "/" not in cleaned:
        return cleaned.replace(".", "/").strip("/")
    return ""


# Public methods of the built-in and pathlib types that turn up as untyped receivers. The parser
# does not know what ``row`` is in ``row.get()``, so a project symbol sharing one of these names
# is a possible target, never a proven one.
_BUILTIN_METHOD_NAMES = frozenset(
    name
    for builtin_type in (dict, list, set, tuple, str, bytes, io.TextIOWrapper, Path)
    for name in dir(builtin_type)
    if not name.startswith("_")
)
_OWN_CLASS_RECEIVERS = frozenset({"self", "cls", "super()"})


def _receiver_module_keys(
    import_rows: List[Tuple[Any, ...]], production_module_keys: Set[str]
) -> Dict[str, Dict[str, str]]:
    """Map each file's imported local names to the module path key they come from."""
    keys: Dict[str, Dict[str, str]] = defaultdict(dict)
    for _imp_id, full_import_name, imp_path, raw_meta in import_rows:
        try:
            meta = json.loads(raw_meta) if raw_meta else {}
        except (TypeError, ValueError):
            meta = {}
        if not isinstance(meta, dict):
            meta = {}
        full_name = str(full_import_name or "")
        local_name = str(meta.get("asname") or meta.get("name") or full_name)
        module_key = _import_module_key(full_name, raw_meta, production_module_keys)
        if not module_key and not meta.get("module"):
            module_key = full_name.replace(".", "/").strip("/")
        if local_name and module_key:
            keys[imp_path][local_name] = module_key
    return keys


def _unproven_name_match(
    cand: ResolutionCandidate, caller_path: str, receiver: str, receiver_modules: Dict[str, str]
) -> Optional[str]:
    """Why a project-wide unique name is not enough to link this call; None when it is."""
    if _is_test_file(cand.path) and not _is_test_file(caller_path):
        return "test_only_definition"
    if not receiver or receiver in _OWN_CLASS_RECEIVERS or cand.name not in _BUILTIN_METHOD_NAMES:
        return None
    module_key = receiver_modules.get(receiver)
    if module_key and f"/{_module_key_from_path(cand.path)}".endswith(f"/{module_key}"):
        return None
    return "builtin_method_name"


class SymbolResolver:
    """Resolves cross-file imports and function calls using scoped candidate sets."""

    def __init__(self, store: GraphStore, workspace_root: Optional[Path] = None):
        self.store = store
        self.workspace_root = workspace_root
        self.path_aliases = load_path_aliases(workspace_root)

    def resolve_alias(self, import_name: str) -> str:
        """Resolve path aliases (e.g. '@/components/Nav' -> 'src/components/Nav')."""
        norm_name = import_name.replace("\\", "/")
        sorted_aliases = sorted(self.path_aliases.items(), key=lambda x: len(x[0]), reverse=True)
        for prefix, target in sorted_aliases:
            if norm_name == prefix:
                return target
            clean_prefix = prefix.rstrip("/")
            if norm_name.startswith(f"{clean_prefix}/"):
                remainder = norm_name[len(clean_prefix):].lstrip("/")
                return f"{target.rstrip('/')}/{remainder}" if remainder else target
        return import_name

    def _collect_methods_per_class(
        self,
        conn,
        class_candidates: Dict[str, ResolutionCandidate],
        function_candidates: Dict[str, ResolutionCandidate],
    ) -> Dict[str, List[ResolutionCandidate]]:
        """Map each production class node id to its directly contained method candidates."""
        methods_by_class: Dict[str, List[ResolutionCandidate]] = defaultdict(list)
        seen: Set[Tuple[str, str]] = set()

        def add(class_id: str, method: ResolutionCandidate) -> None:
            class_cand = class_candidates.get(class_id)
            if class_cand is None or _is_test_file(class_cand.path):
                return
            key = (class_id, method.node_id)
            if key in seen:
                return
            seen.add(key)
            methods_by_class[class_id].append(method)

        contains_rows = conn.execute(
            "SELECT source_id, target_id FROM edges WHERE edge_type = 'contains';"
        ).fetchall()
        for source_id, target_id in contains_rows:
            method_cand = function_candidates.get(target_id)
            if method_cand is not None:
                add(source_id, method_cand)

        # Fallback for graphs without contains edges: ids encode ``func:<path>:<Class>.<method>``.
        for method_cand in function_candidates.values():
            parts = method_cand.node_id.split(":", 2)
            if len(parts) != 3 or parts[0] != "func" or "." not in parts[2]:
                continue
            path_key, owner_and_name = parts[1], parts[2]
            class_name = owner_and_name.split(".", 1)[0]
            add(f"class:{path_key}:{class_name}", method_cand)
        return methods_by_class

    def _collect_test_class_scopes(
        self,
        import_rows: List[Tuple[Any, ...]],
        production_classes_by_name: Dict[str, List[ResolutionCandidate]],
    ) -> Tuple[Dict[str, Dict[str, List[ResolutionCandidate]]], Dict[str, Dict[str, List[ResolutionCandidate]]]]:
        """Map test-file imported class names and constructor assignments to production classes."""
        imported_classes: Dict[str, Dict[str, List[ResolutionCandidate]]] = defaultdict(dict)
        receiver_classes: Dict[str, Dict[str, List[ResolutionCandidate]]] = defaultdict(dict)
        for _imp_id, full_import_name, imp_path, raw_meta in import_rows:
            if not _is_test_file(imp_path):
                continue
            try:
                meta = json.loads(raw_meta) if raw_meta else {}
            except (TypeError, ValueError):
                meta = {}
            if not isinstance(meta, dict):
                meta = {}
            imported_name = meta.get("name") or str(full_import_name).split(".")[-1]
            local_name = meta.get("asname") or imported_name
            module = meta.get("module")
            module_key = str(module).strip(".").replace(".", "/").strip("/") if module else ""
            matches = [
                cand
                for cand in production_classes_by_name.get(imported_name, [])
                if _module_matches_path(cand.path, module_key)
            ]
            if not matches:
                continue
            bucket = imported_classes[imp_path].setdefault(local_name, [])
            known = {cand.node_id for cand in bucket}
            for cand in matches:
                if cand.node_id not in known:
                    bucket.append(cand)
                    known.add(cand.node_id)

        if self.workspace_root:
            for imp_path, class_names in imported_classes.items():
                try:
                    source = (self.workspace_root / imp_path).read_text(encoding="utf-8", errors="replace")
                except OSError:
                    continue
                for variable, constructor in _CONSTRUCTOR_ASSIGNMENT_RE.findall(source):
                    class_candidates = class_names.get(constructor)
                    if not class_candidates:
                        continue
                    bucket = receiver_classes[imp_path].setdefault(variable, [])
                    known = {cand.node_id for cand in bucket}
                    for cand in class_candidates:
                        if cand.node_id not in known:
                            bucket.append(cand)
                            known.add(cand.node_id)
        return imported_classes, receiver_classes

    def _collect_test_module_scopes(
        self,
        import_rows: List[Tuple[Any, ...]],
        production_module_keys: Set[str],
    ) -> Dict[str, Dict[str, str]]:
        """Map test-file local module aliases to production module path keys."""
        aliases: Dict[str, Dict[str, str]] = defaultdict(dict)
        for _imp_id, full_import_name, imp_path, raw_meta in import_rows:
            if not _is_test_file(imp_path):
                continue
            try:
                meta = json.loads(raw_meta) if raw_meta else {}
            except (TypeError, ValueError):
                meta = {}
            if not isinstance(meta, dict):
                meta = {}
            module = meta.get("module")
            name = meta.get("name")
            asname = meta.get("asname")
            if module and name:
                base_key = str(module).strip(".").replace(".", "/").strip("/")
                module_key = f"{base_key}/{name}".strip("/") if base_key else str(name)
                if module_key not in production_module_keys:
                    suffix = [k for k in production_module_keys if k.endswith(f"/{module_key}")]
                    module_key = suffix[0] if len(suffix) == 1 else ""
                if not module_key:
                    continue
                aliases[imp_path][str(asname or name)] = module_key
            elif not module and not name:
                raw = str(full_import_name or "").strip().strip(".")
                if not raw or "/" in raw:
                    continue
                key = raw.replace(".", "/").strip("/")
                if key not in production_module_keys:
                    continue
                if asname:
                    aliases[imp_path][str(asname)] = key
                aliases[imp_path][raw] = key
        return aliases

    def resolve_all_symbols(self, conn=None, on_call: Optional[Callable[[int, int], None]] = None) -> Dict[str, int]:
        """Execute scoped cross-file symbol resolution against the SQLite graph store.

        Returns counts: {'resolved': N, 'ambiguous': N, 'unresolved': N}
        ``on_call`` is told how many calls are done and how many there are.
        """
        stats = {"resolved": 0, "ambiguous": 0, "unresolved": 0}

        # A caller publishing an index run passes its open connection so resolution joins
        # that transaction (DEV-066); otherwise open and commit our own.
        with (contextlib.nullcontext(conn) if conn is not None else self.store._get_connection()) as conn:
            # 1. Build multi-candidate symbol map
            symbol_rows = conn.execute(
                "SELECT id, name, node_type, path FROM nodes WHERE node_type IN ('class', 'function', 'endpoint', 'service') "
                "AND id NOT LIKE 'repo:%' AND COALESCE(path, '') NOT LIKE '%.swift';"
            ).fetchall()

            # Map: short_name -> List[ResolutionCandidate]
            candidates_by_name: Dict[str, List[ResolutionCandidate]] = defaultdict(list)
            # Map: (normalized_module_path, short_name) -> ResolutionCandidate
            scoped_candidates: Dict[Tuple[str, str], ResolutionCandidate] = {}
            class_candidates: Dict[str, ResolutionCandidate] = {}
            function_candidates: Dict[str, ResolutionCandidate] = {}

            for nid, name, ntype, path in symbol_rows:
                cand = ResolutionCandidate(node_id=nid, name=name, node_type=ntype, path=path or "")
                candidates_by_name[name].append(cand)
                if ntype == "class":
                    class_candidates[nid] = cand
                elif ntype == "function":
                    function_candidates[nid] = cand
                if path:
                    mod_key = path.replace("\\", "/").rsplit(".", 1)[0]
                    scoped_candidates[(mod_key, name)] = cand

            # The same candidates per symbol name, in the same order: a call is compared only with symbols
            # that carry its name, not with every symbol of the project (DEV-348).
            scoped_by_name: Dict[str, List[Tuple[str, ResolutionCandidate]]] = defaultdict(list)
            for (mod_key, sym_name), cand in scoped_candidates.items():
                scoped_by_name[sym_name].append((mod_key, cand))

            production_module_keys: Set[str] = {
                _module_key_from_path(cand.path)
                for cand in list(class_candidates.values()) + list(function_candidates.values())
                if cand.path and not _is_test_file(cand.path)
            }

            # 2. Build import map per file: file_path -> {imported_name: target_module_or_name}
            import_rows = conn.execute(
                "SELECT id, name, path, metadata_json FROM nodes WHERE node_type = 'import' AND id NOT LIKE 'repo:%' "
                "AND COALESCE(path, '') NOT LIKE '%.swift';"
            ).fetchall()

            file_imports: Dict[str, Dict[str, str]] = defaultdict(dict)
            file_package_imports: Dict[str, List[str]] = defaultdict(list)
            resolution_edges = []

            for imp_id, full_import_name, imp_path, imp_meta in import_rows:
                resolved_import_path = self.resolve_alias(full_import_name)
                short_name = resolved_import_path.split(".")[-1]
                file_imports[imp_path][short_name] = resolved_import_path

                # In JS/TS or path-based imports, also record basename and track package import
                if "/" in resolved_import_path or resolved_import_path in self.path_aliases.values():
                    path_base = resolved_import_path.rstrip("/").split("/")[-1]
                    path_base_no_ext = path_base.rsplit(".", 1)[0] if "." in path_base else path_base
                    file_imports[imp_path][path_base] = resolved_import_path
                    file_imports[imp_path][path_base_no_ext] = resolved_import_path
                    file_package_imports[imp_path].append(resolved_import_path)

                # Try resolving import to an exact symbol or module
                cands = candidates_by_name.get(short_name, [])
                if not cands and "/" in resolved_import_path:
                    path_base = resolved_import_path.rstrip("/").split("/")[-1]
                    path_base_no_ext = path_base.rsplit(".", 1)[0] if "." in path_base else path_base
                    raw_cands = candidates_by_name.get(path_base_no_ext, [])
                    filtered = [
                        c for c in raw_cands
                        if c.path.replace("\\", "/").startswith(resolved_import_path)
                        or resolved_import_path.startswith(c.path.replace("\\", "/").rsplit(".", 1)[0])
                    ]
                    if len(filtered) == 1:
                        cands = filtered

                # DEV-270 Task 1.3: prefer candidates in the imported module over global
                # short-name matches before deciding whether the import is ambiguous.
                module_key = _import_module_key(full_import_name, imp_meta, production_module_keys)
                if module_key and len(cands) > 1:
                    module_scoped = [
                        c for c in cands if _module_matches_path(c.path, module_key)
                    ]
                    if module_scoped:
                        cands = module_scoped

                if len(cands) == 1:
                    target_id = cands[0].node_id
                    if target_id != imp_id:
                        resolution_edges.append((imp_id, target_id, "references", "resolved", json.dumps({"resolution": "unambiguous"})))
                        stats["resolved"] += 1
                        if _is_test_file(imp_path) and cands[0].node_type in ("function", "class", "service", "endpoint"):
                            resolution_edges.append((imp_id, target_id, "verifies", "test_import_proof", json.dumps({"resolution": "unambiguous"})))
                elif len(cands) > 1:
                    # Ambiguous import candidates
                    cand_ids = [c.node_id for c in cands]
                    meta = json.dumps({"status": "ambiguous", "candidates": cand_ids})
                    for c in cands:
                        resolution_edges.append((imp_id, c.node_id, "references", "ambiguous", meta))
                    stats["ambiguous"] += 1
                else:
                    stats["unresolved"] += 1

            # DEV-270 Task 1.1: class-scoped maps for production methods, test-file imported
            # classes and simple constructor-result assignments (``receiver = Class(...)``).
            production_classes_by_name: Dict[str, List[ResolutionCandidate]] = defaultdict(list)
            for class_cand in class_candidates.values():
                if not _is_test_file(class_cand.path):
                    production_classes_by_name[class_cand.name].append(class_cand)
            methods_by_class = self._collect_methods_per_class(
                conn, class_candidates, function_candidates
            )
            test_class_imports, test_receiver_classes = self._collect_test_class_scopes(
                import_rows, production_classes_by_name
            )
            test_module_aliases = self._collect_test_module_scopes(
                import_rows, production_module_keys
            )

            receiver_modules = _receiver_module_keys(import_rows, production_module_keys)

            if resolution_edges:
                conn.executemany(
                    """
                    INSERT INTO edges (source_id, target_id, edge_type, provenance, metadata_json)
                    VALUES (?, ?, ?, ?, ?);
                    """,
                    resolution_edges
                )

            # 3. Resolve function calls with honest scoping and reference fact preservation
            call_edges = conn.execute(
                "SELECT rowid, source_id, target_id, metadata_json FROM edges WHERE target_id LIKE 'func_call:%' "
                "AND source_id NOT LIKE 'repo:%';"
            ).fetchall()

            for position, (rowid, src_id, tgt_placeholder, raw_meta) in enumerate(call_edges):
                if on_call is not None:
                    on_call(position, len(call_edges))
                callee_name = tgt_placeholder.split(":", 1)[-1]
                meta = json.loads(raw_meta) if raw_meta else {}
                meta["original_reference"] = callee_name

                # Check if caller has an explicit import matching callee_name
                caller_node = conn.execute("SELECT path FROM nodes WHERE id = ?;", (src_id,)).fetchone()
                caller_path = caller_node[0] if caller_node else ""
                is_test_caller = (
                    caller_path.startswith("tests/")
                    or caller_path.startswith("test_")
                    or "_test.py" in caller_path
                    or src_id.startswith(("func:tests/", "class:tests/"))
                )
                receiver = str(meta.get("receiver") or "")

                resolved_cand = None
                if caller_path in file_imports and callee_name in file_imports[caller_path]:
                    imported_target = file_imports[caller_path][callee_name]
                    target_mod = self.resolve_alias(imported_target).replace(".", "/")
                    # Look up by module and short name
                    matching_scoped = [
                        cand for mod_key, cand in scoped_by_name.get(callee_name, ())
                        if (
                            target_mod.endswith(mod_key)
                            or mod_key.endswith(target_mod)
                            or mod_key == target_mod
                            or mod_key.startswith(f"{target_mod}/")
                            or target_mod.startswith(f"{mod_key}/")
                        )
                    ]
                    if len(matching_scoped) == 1:
                        resolved_cand = matching_scoped[0]
                    elif len(matching_scoped) > 1:
                        meta["resolution_status"] = "ambiguous"
                        meta["candidates"] = [c.node_id for c in matching_scoped]
                        conn.execute(
                            "UPDATE edges SET provenance = 'ambiguous', metadata_json = ? WHERE rowid = ?;",
                            (json.dumps(meta), rowid)
                        )
                        stats["ambiguous"] += 1
                        continue

                # Receiver-qualified test call through an imported module alias (e.g. ``sa.create``).
                if not resolved_cand and is_test_caller and receiver:
                    module_key = test_module_aliases.get(caller_path, {}).get(receiver)
                    if module_key:
                        module_cands = [
                            cand for cand in candidates_by_name.get(callee_name, [])
                            if not _is_test_file(cand.path)
                            and _module_key_from_path(cand.path) == module_key
                        ]
                        if len(module_cands) == 1:
                            resolved_cand = module_cands[0]
                        elif len(module_cands) > 1:
                            meta["resolution_status"] = "ambiguous"
                            meta["candidates"] = [c.node_id for c in module_cands]
                            conn.execute(
                                "UPDATE edges SET provenance = 'ambiguous', metadata_json = ? WHERE rowid = ?;",
                                (json.dumps(meta), rowid)
                            )
                            stats["ambiguous"] += 1
                            continue
                        else:
                            meta["resolution_status"] = "unresolved"
                            conn.execute(
                                "UPDATE edges SET provenance = 'unresolved', metadata_json = ? WHERE rowid = ?;",
                                (json.dumps(meta), rowid)
                            )
                            stats["unresolved"] += 1
                            continue

                # Scoped test call resolution (DEV-270 Task 1.2): only resolve a method call when
                # the test's imported classes / assigned receivers yield exactly one method candidate.
                if not resolved_cand and is_test_caller:
                    scoped_class_cands: List[ResolutionCandidate] = []
                    seen_class_ids: Set[str] = set()
                    receiver_class_cands = test_receiver_classes.get(caller_path, {}).get(receiver, []) if receiver else []
                    if receiver_class_cands:
                        class_lists = [receiver_class_cands]
                    else:
                        class_lists = list(test_class_imports.get(caller_path, {}).values()) + \
                            list(test_receiver_classes.get(caller_path, {}).values())
                    for class_list in class_lists:
                        for class_cand in class_list:
                            if class_cand.node_id not in seen_class_ids:
                                seen_class_ids.add(class_cand.node_id)
                                scoped_class_cands.append(class_cand)
                    method_cands: List[ResolutionCandidate] = []
                    seen_method_ids: Set[str] = set()
                    for class_cand in scoped_class_cands:
                        for method_cand in methods_by_class.get(class_cand.node_id, []):
                            if method_cand.name == callee_name and method_cand.node_id not in seen_method_ids:
                                seen_method_ids.add(method_cand.node_id)
                                method_cands.append(method_cand)
                    if len(method_cands) == 1:
                        resolved_cand = method_cands[0]
                    elif len(method_cands) > 1:
                        meta["resolution_status"] = "ambiguous"
                        meta["candidates"] = [c.node_id for c in method_cands]
                        conn.execute(
                            "UPDATE edges SET provenance = 'ambiguous', metadata_json = ? WHERE rowid = ?;",
                            (json.dumps(meta), rowid)
                        )
                        stats["ambiguous"] += 1
                        continue

                # Check if callee is exported from an imported package in caller file
                if not resolved_cand and caller_path in file_package_imports:
                    pkg_cands = []
                    for pkg_target in file_package_imports[caller_path]:
                        clean_pkg = pkg_target.rstrip("/")
                        for mod_key, cand in scoped_by_name.get(callee_name, ()):
                            if mod_key == clean_pkg or mod_key.startswith(f"{clean_pkg}/"):
                                if cand not in pkg_cands:
                                    pkg_cands.append(cand)
                    if len(pkg_cands) == 1:
                        resolved_cand = pkg_cands[0]
                    elif len(pkg_cands) > 1:
                        meta["resolution_status"] = "ambiguous"
                        meta["candidates"] = [c.node_id for c in pkg_cands]
                        conn.execute(
                            "UPDATE edges SET provenance = 'ambiguous', metadata_json = ? WHERE rowid = ?;",
                            (json.dumps(meta), rowid)
                        )
                        stats["ambiguous"] += 1
                        continue

                if not resolved_cand:
                    # Fallback to candidate list
                    cands = candidates_by_name.get(callee_name, [])
                    unproven = _unproven_name_match(
                        cands[0], caller_path, receiver, receiver_modules.get(caller_path, {})
                    ) if len(cands) == 1 else None
                    if unproven == "test_only_definition":
                        cands = []
                    if len(cands) == 1 and not unproven:
                        resolved_cand = cands[0]
                    elif cands:
                        # Ambiguous: Do not guess an arbitrary target! Keep original placeholder and record candidates
                        meta["resolution_status"] = "ambiguous"
                        meta["candidates"] = [c.node_id for c in cands]
                        conn.execute(
                            "UPDATE edges SET provenance = 'ambiguous', metadata_json = ? WHERE rowid = ?;",
                            (json.dumps(meta), rowid)
                        )
                        stats["ambiguous"] += 1
                        continue
                    else:
                        meta["resolution_status"] = "unresolved"
                        conn.execute(
                            "UPDATE edges SET provenance = 'unresolved', metadata_json = ? WHERE rowid = ?;",
                            (json.dumps(meta), rowid)
                        )
                        stats["unresolved"] += 1
                        continue

                # Resolved unambiguously
                meta["resolution_status"] = "resolved"
                conn.execute(
                    "UPDATE edges SET target_id = ?, provenance = 'resolved', metadata_json = ? WHERE rowid = ?;",
                    (resolved_cand.node_id, json.dumps(meta), rowid)
                )
                stats["resolved"] += 1

                if is_test_caller and resolved_cand.node_type in ("function", "class", "service", "endpoint"):
                    exists = conn.execute(
                        "SELECT 1 FROM edges WHERE source_id = ? AND target_id = ? AND edge_type = 'verifies';",
                        (src_id, resolved_cand.node_id)
                    ).fetchone()
                    if not exists:
                        conn.execute(
                            """
                            INSERT INTO edges (source_id, target_id, edge_type, provenance, metadata_json)
                            VALUES (?, ?, 'verifies', 'test_execution_proof', ?);
                            """,
                            (src_id, resolved_cand.node_id, json.dumps({"verified_target": resolved_cand.name, "caller": src_id}))
                        )

            # Swift links only owner-proven targets, never the name matching above (DEV-301).
            connect_swift_edges(conn)

        return stats


def resolve_node_candidates(store: GraphStore, query: str) -> ResolutionResult:
    """Resolve a target query string honestly, exposing ambiguous candidate sets without guessing (DEV-041/043)."""
    clean_q = query.strip()
    if not clean_q:
        return ResolutionResult(status=ResolutionStatus.UNRESOLVED, reason="Empty query")

    # 1. Exact node ID match
    node = store.get_node(clean_q)
    if node:
        cand = ResolutionCandidate(node_id=node["id"], name=node["name"], node_type=node["node_type"], path=node.get("path", ""))
        return ResolutionResult(status=ResolutionStatus.RESOLVED, selected_id=node["id"], candidates=[cand])

    # 2. Prefixed domain entity IDs
    for prefix in ("story:", "task:", "criterion:", "adr:", "file:"):
        prefixed_node = store.get_node(f"{prefix}{clean_q}")
        if prefixed_node:
            cand = ResolutionCandidate(node_id=prefixed_node["id"], name=prefixed_node["name"], node_type=prefixed_node["node_type"], path=prefixed_node.get("path", ""))
            return ResolutionResult(status=ResolutionStatus.RESOLVED, selected_id=prefixed_node["id"], candidates=[cand])

    with store._get_connection() as conn:
        # 3. Path match
        path_rows = conn.execute("SELECT id, name, node_type, path FROM nodes WHERE path = ?;", (clean_q,)).fetchall()
        if len(path_rows) == 1:
            r = path_rows[0]
            cand = ResolutionCandidate(node_id=r[0], name=r[1], node_type=r[2], path=r[3] or "")
            return ResolutionResult(status=ResolutionStatus.RESOLVED, selected_id=r[0], candidates=[cand])

        # 4. Exact name matches (detect ambiguity!)
        name_rows = conn.execute("SELECT id, name, node_type, path FROM nodes WHERE name = ?;", (clean_q,)).fetchall()
        if len(name_rows) == 1:
            r = name_rows[0]
            cand = ResolutionCandidate(node_id=r[0], name=r[1], node_type=r[2], path=r[3] or "")
            return ResolutionResult(status=ResolutionStatus.RESOLVED, selected_id=r[0], candidates=[cand])
        elif len(name_rows) > 1:
            # Multiple symbols share the exact same name! Refuse to guess.
            candidates = [
                ResolutionCandidate(node_id=r[0], name=r[1], node_type=r[2], path=r[3] or "")
                for r in name_rows
            ]
            return ResolutionResult(
                status=ResolutionStatus.AMBIGUOUS,
                selected_id=None,
                candidates=candidates,
                reason=f"Ambiguous query '{clean_q}' matches {len(candidates)} symbols across different scopes"
            )

    # 5. Full-Text Search fallback
    results = store.query_fts(clean_q, limit=5)
    if results:
        exact_fts = [r for r in results if r["name"].lower() == clean_q.lower()]
        if len(exact_fts) == 1:
            r = exact_fts[0]
            cand = ResolutionCandidate(node_id=r["id"], name=r["name"], node_type=r["node_type"], path=r.get("path", ""))
            return ResolutionResult(status=ResolutionStatus.RESOLVED, selected_id=r["id"], candidates=[cand])
        elif len(exact_fts) > 1:
            candidates = [
                ResolutionCandidate(node_id=r["id"], name=r["name"], node_type=r["node_type"], path=r.get("path", ""))
                for r in exact_fts
            ]
            return ResolutionResult(
                status=ResolutionStatus.AMBIGUOUS,
                selected_id=None,
                candidates=candidates,
                reason=f"FTS query '{clean_q}' matches {len(candidates)} candidate symbols"
            )

    return ResolutionResult(status=ResolutionStatus.UNRESOLVED, reason=f"Symbol or node '{clean_q}' not found")
