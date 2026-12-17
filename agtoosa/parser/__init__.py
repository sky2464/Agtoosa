"""Parser subsystem orchestrating AST extractors and file scanning."""

import json
from pathlib import Path
from typing import List, Optional, Tuple

from agtoosa.core.model import Node, Edge, NodeType, GraphStats
from agtoosa.graph.store import GraphStore
from agtoosa.parser.base import BaseParser
from agtoosa.parser.python_parser import PythonASTParser
from agtoosa.parser.shell_parser import ShellScriptParser
from agtoosa.parser.js_ts_parser import JavaScriptTypeScriptParser
from agtoosa.parser.doc_parser import MarkdownDocParser
from agtoosa.parser.polyglot_parser import PolyglotParser
from agtoosa.parser.frameworks import PrismaParser
from agtoosa.parser.scanner import scan_workspace


class ParserEngine:
    """Orchestrates file discovery and language-specific AST parsing."""

    def __init__(self):
        self.parsers: List[BaseParser] = [
            PythonASTParser(),
            ShellScriptParser(),
            JavaScriptTypeScriptParser(),
            MarkdownDocParser(),
            PolyglotParser(),
            PrismaParser(),
        ]


    def index_workspace(self, workspace_root: Path, store: GraphStore, clean: bool = False) -> GraphStats:
        """Scan workspace, extract AST nodes/edges, and persist into SQLite graph."""
        import hashlib

        if clean:
            store.clear()

        existing_fingerprints = store.get_fingerprints()
        files = scan_workspace(workspace_root)
        current_rel_paths = set()

        scanned = {}
        changed = set()
        for file_path in files:
            rel_path = str(file_path.relative_to(workspace_root))
            current_rel_paths.add(rel_path)

            try:
                content_bytes = file_path.read_bytes()
                content_hash = hashlib.sha256(content_bytes).hexdigest()
                mtime = file_path.stat().st_mtime
            except (OSError, PermissionError):
                continue

            scanned[rel_path] = (file_path, content_hash, mtime)
            if rel_path in existing_fingerprints and existing_fingerprints[rel_path] == content_hash:
                # Unchanged - skip parsing
                continue
            changed.add(rel_path)

        deleted = [p for p in existing_fingerprints if p not in current_rel_paths]

        # Removing a file also removes edges that other files point into it. Callers that did
        # not change would lose those edges, so re-parse every file that depended on a
        # changed or deleted file. This keeps incremental equal to a clean rebuild.
        to_reparse = set(changed)
        for rel_path in list(changed) + deleted:
            for dependent in store.get_dependent_files(rel_path):
                if dependent in scanned:
                    to_reparse.add(dependent)

        # Stage extraction before touching the published graph (DEV-066): a file whose parser
        # raises keeps its previous nodes/edges and fingerprint, so it is retried next run and
        # is never reported as current.
        staged = []
        failures = self._load_failures(store)
        failures -= set(deleted)
        for rel_path in sorted(to_reparse):
            file_path, content_hash, mtime = scanned[rel_path]
            failures.discard(rel_path)
            parsed = False
            result = None
            for parser in self.parsers:
                if parser.can_parse(file_path):
                    try:
                        result = parser.parse(file_path, workspace_root)
                        parsed = True
                    except Exception:
                        failures.add(rel_path)  # recorded so reviews can report it as not examined (DEV-245)
                    break
            if rel_path in failures:
                continue
            if not parsed:
                result = ([Node(id=f"file:{rel_path}", name=file_path.name,
                                node_type=NodeType.FILE, path=rel_path)], [])
            staged.append((rel_path, content_hash, mtime, result))

        all_nodes: List[Node] = []
        all_edges: List[Edge] = []
        for rel_path, content_hash, mtime, (nodes, edges) in staged:
            store.remove_file(rel_path)
            all_nodes.extend(nodes)
            all_edges.extend(edges)
            store.set_fingerprint(rel_path, content_hash, mtime)

        for old_rel_path in deleted:
            store.remove_file(old_rel_path)

        store.set_metadata("parse_failures", json.dumps(sorted(failures)))

        if all_nodes or all_edges:
            store.insert_batch(all_nodes, all_edges)
            self._resolve_cross_file_symbols(store, workspace_root)

        return store.get_stats()

    @staticmethod
    def _load_failures(store: GraphStore) -> set:
        try:
            return set(json.loads(store.get_metadata("parse_failures") or "[]"))
        except ValueError:
            return set()

    def _resolve_cross_file_symbols(self, store: GraphStore, workspace_root: Optional[Path] = None) -> None:
        """Link import nodes and function calls to matching defined symbols across files (DEV-041/DEV-057)."""
        from agtoosa.parser.resolver import SymbolResolver
        resolver = SymbolResolver(store, workspace_root=workspace_root)
        resolver.resolve_all_symbols()


