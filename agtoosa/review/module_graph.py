"""File-to-file import dependencies, resolved by module path.

Symbol resolution only links an import when it names a unique class or function, so importing a
constant or a module left no dependency for the gate to see. This resolves the module itself.
"""

from collections import defaultdict
from dataclasses import dataclass
import posixpath
import sys
from typing import Any, Callable, Dict, Iterable, List, Optional

PYTHON_SUFFIX = ".py"
SCRIPT_SUFFIXES = (".ts", ".tsx", ".js", ".jsx", ".mjs", ".cjs")


@dataclass(frozen=True)
class ModuleImport:
    source: str
    target: str
    line: int
    deferred: bool  # inside a function, so it cannot cause an import-time cycle


def _python_key(path: str) -> str:
    key = path[: -len(PYTHON_SUFFIX)]
    if key == "__init__":
        return ""
    return key[: -len("/__init__")] if key.endswith("/__init__") else key


class _PythonIndex:
    def __init__(self, paths: Iterable[str]):
        self.by_key: Dict[str, str] = {}
        self.packages = set()
        for path in sorted(paths):
            # A package wins over a module of the same name, as in Python itself.
            if path.endswith("/__init__.py") or path == "__init__.py":
                self.packages.add(posixpath.dirname(path))
                self.by_key[_python_key(path)] = path
            else:
                self.by_key.setdefault(_python_key(path), path)
        self.by_suffix: Dict[str, List[str]] = defaultdict(list)
        for key in self.by_key:
            parts = key.split("/")
            for start in range(1, len(parts)):
                # Only a folder that is not itself a package can be an import root (e.g. "src").
                if "/".join(parts[:start]) not in self.packages:
                    self.by_suffix["/".join(parts[start:])].append(key)

    def locate_key(self, key: str, source: str) -> Optional[str]:
        if key in self.by_key:
            return self.by_key[key]
        if key.split("/")[0] in sys.stdlib_module_names:
            return None
        matches = self.by_suffix.get(key, [])
        if len(matches) > 1:
            here = posixpath.dirname(source)
            matches = [m for m in matches if posixpath.dirname(m) == here]
        return self.by_key[matches[0]] if len(matches) == 1 else None

    def locate_import(self, source: str, name: str, meta: Dict[str, Any]) -> Optional[str]:
        if "name" not in meta:  # import a.b.c
            return self.locate_key(name.replace(".", "/"), source)
        module = str(meta.get("module") or "").replace(".", "/")
        imported = "" if meta["name"] == "*" else str(meta["name"])
        level = int(meta.get("level") or 0)
        if level:
            base = source.split("/")[:-level]
            module = "/".join(base + ([module] if module else []))
        # "from m import n" may name the submodule m/n or something defined in m.
        for key in (f"{module}/{imported}".strip("/"), module):
            found = (self.by_key.get(key) if level else self.locate_key(key, source)) if key else None
            if found:
                return found
        return None


def _resolve_script(paths: set, source: str, specifier: str, alias: Callable[[str], str]) -> Optional[str]:
    if specifier.startswith("."):
        base = posixpath.normpath(posixpath.join(posixpath.dirname(source), specifier))
    else:
        base = alias(specifier)
        if base == specifier:
            return None  # a package from outside the workspace
        base = posixpath.normpath(base)
    stem = posixpath.splitext(base)[0] if base.endswith((".js", ".jsx", ".mjs", ".cjs")) else base
    candidates = [base] + [stem + s for s in SCRIPT_SUFFIXES] + [f"{base}/index{s}" for s in SCRIPT_SUFFIXES]
    return next((c for c in candidates if c in paths), None)


def module_imports(nodes: List[Dict[str, Any]], edges: List[Dict[str, Any]],
                   alias: Callable[[str], str] = lambda name: name) -> List[ModuleImport]:
    """Return the runtime imports between workspace files (type-checking-only imports are left out)."""
    by_id = {n["id"]: n for n in nodes}
    files = {n["path"].replace("\\", "/") for n in nodes
             if n["node_type"] == "file" and not n["id"].startswith("repo:")}
    python = _PythonIndex(p for p in files if p.endswith(PYTHON_SUFFIX))

    found: List[ModuleImport] = []
    for edge in edges:
        if edge["edge_type"] != "imports" or edge["source_id"].startswith("repo:"):
            continue
        node = by_id.get(edge["target_id"])
        if not node or node["node_type"] != "import":
            continue
        source = node["path"].replace("\\", "/")
        if source.endswith(PYTHON_SUFFIX):
            target = python.locate_import(source, node["name"], node.get("metadata") or {})
        elif source.endswith(SCRIPT_SUFFIXES):
            target = _resolve_script(files, source, node["name"], alias)
        else:
            continue
        if target and target != source:
            deferred = bool((edge.get("metadata") or {}).get("lazy"))
            found.append(ModuleImport(source, target, node.get("start_line") or 0, deferred))
    return found


def import_cycles(imports: List[ModuleImport]) -> List[List[str]]:
    """Groups of files that import each other at load time (strongly connected components)."""
    graph: Dict[str, set] = defaultdict(set)
    for item in imports:
        if not item.deferred:
            graph[item.source].add(item.target)

    index: Dict[str, int] = {}
    low: Dict[str, int] = {}
    stack: List[str] = []
    on_stack = set()
    cycles: List[List[str]] = []
    for root in sorted(graph):
        if root in index:
            continue
        work = [(root, iter(sorted(graph[root])))]
        index[root] = low[root] = len(index)
        stack.append(root)
        on_stack.add(root)
        while work:
            current, children = work[-1]
            child = next(children, None)
            if child is None:
                work.pop()
                if work:
                    parent = work[-1][0]
                    low[parent] = min(low[parent], low[current])
                if low[current] == index[current]:
                    group = []
                    while True:
                        member = stack.pop()
                        on_stack.discard(member)
                        group.append(member)
                        if member == current:
                            break
                    if len(group) > 1:
                        cycles.append(sorted(group))
            elif child not in index:
                index[child] = low[child] = len(index)
                stack.append(child)
                on_stack.add(child)
                work.append((child, iter(sorted(graph.get(child, ())))))
            elif child in on_stack:
                low[current] = min(low[current], index[child])
    return sorted(cycles)
