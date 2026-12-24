"""Parser subsystem orchestrating AST extractors and file scanning."""

import json
import time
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
from agtoosa.parser.swift_parser import SwiftParser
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
            SwiftParser(),
        ]


    def index_workspace(self, workspace_root: Path, store: GraphStore, clean: bool = False,
                        files: Optional[List[Path]] = None,
                        deadline: Optional[float] = None) -> GraphStats:
        """Scan workspace, extract AST nodes/edges, and persist into SQLite graph.

        ``files`` lets a caller that already walked the tree (the scanner, with its own limits) reuse that walk.
        ``deadline`` is an absolute ``time.monotonic()`` limit: when it passes, staging aborts with
        ``TimeoutError`` before publishing, leaving the previous complete snapshot untouched.
        """
        import hashlib

        def _check_deadline() -> None:
            if deadline is not None and time.monotonic() > deadline:
                raise TimeoutError("graph refresh exceeded its time limit")

        _check_deadline()
        if clean:
            store.clear()

        existing_fingerprints = store.get_fingerprints()
        # Parser or resolution-config changes invalidate every fingerprint even when source
        # bytes are unchanged (DEV-066).
        signature = self.parser_signature(workspace_root)
        stored_fingerprints = existing_fingerprints
        if existing_fingerprints and store.get_metadata("parser_signature") != signature:
            existing_fingerprints = {}
        if files is None:
            files = scan_workspace(workspace_root)
        current_rel_paths = set()

        scanned = {}
        changed = set()
        for file_path in files:
            _check_deadline()
            rel_path = str(file_path.relative_to(workspace_root))
            current_rel_paths.add(rel_path)

            try:
                content_bytes = file_path.read_bytes()
                content_hash = hashlib.sha256(content_bytes).hexdigest()
                stat = file_path.stat()
                mtime, size = stat.st_mtime, stat.st_size
            except (OSError, PermissionError):
                continue

            scanned[rel_path] = (file_path, content_hash, mtime, size)
            if rel_path in existing_fingerprints and existing_fingerprints[rel_path] == content_hash:
                # Unchanged - skip parsing
                continue
            changed.add(rel_path)

        deleted = [p for p in stored_fingerprints if p not in current_rel_paths]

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
            _check_deadline()
            file_path, content_hash, mtime, size = scanned[rel_path]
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
            if parsed and result and any((n.metadata or {}).get("parse_warning") for n in result[0]):
                # A parser that reports a syntax warning failed to parse the file (DEV-287 AC-3):
                # keep the file's previous graph data and retry it next run instead of replacing it.
                failures.add(rel_path)
            if rel_path in failures:
                continue
            if not parsed:
                result = ([Node(id=f"file:{rel_path}", name=file_path.name,
                                node_type=NodeType.FILE, path=rel_path)], [])
            staged.append((rel_path, content_hash, mtime, size, result))
            _check_deadline()

        all_nodes: List[Node] = []
        all_edges: List[Edge] = []
        fingerprints = {}
        for rel_path, content_hash, mtime, size, (nodes, edges) in staged:
            all_nodes.extend(nodes)
            all_edges.extend(edges)
            fingerprints[rel_path] = (content_hash, mtime, size)

        # One transaction publishes removals, new rows, fingerprints, run metadata and
        # cross-file resolution together (DEV-066), so readers never see a half-built graph
        # and an error leaves the previous complete snapshot untouched.
        from agtoosa.parser.resolver import SymbolResolver
        _check_deadline()
        resolver = SymbolResolver(store, workspace_root=workspace_root)
        store.publish_index_run(
            replaced_paths=[r[0] for r in staged],
            deleted_paths=deleted,
            nodes=all_nodes,
            edges=all_edges,
            fingerprints=fingerprints,
            metadata={"parse_failures": json.dumps(sorted(failures)),
                      "parser_signature": signature},
            post_publish=resolver.resolve_all_symbols,
        )

        # Decisions, plan items, PRs and runs join the graph after the code index is published;
        # a source that fails keeps its earlier records (DEV-278).
        from agtoosa.graph.project_graph import ingest_project_records
        ingest_project_records(workspace_root, store)

        return store.get_stats()

    PARSER_VERSION = 5

    def parser_signature(self, workspace_root: Path) -> str:
        """Hash of the parser set, its version and the path-alias configuration."""
        import hashlib
        from agtoosa.parser.resolver import load_path_aliases
        parts = [str(self.PARSER_VERSION)] + sorted(type(p).__name__ for p in self.parsers)
        parts.append(json.dumps(load_path_aliases(workspace_root), sort_keys=True))
        from agtoosa.parser import grammar_adapters
        versions = grammar_adapters.grammar_versions()
        parts.append("grammars=" + ",".join(f"{k}@{v}" for k, v in sorted(versions.items()) if v))
        return hashlib.sha256("|".join(parts).encode()).hexdigest()[:16]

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


