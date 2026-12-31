"""Parser subsystem orchestrating AST extractors and file scanning."""

import json
import time
from pathlib import Path
from typing import Any, Callable, List, Optional, Tuple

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
from agtoosa.parser.scanner import complete_scan_files, scan_workspace_report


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
                        deadline: Optional[float] = None,
                        progress: Optional[Callable[..., Any]] = None) -> GraphStats:
        """Scan workspace, extract AST nodes/edges, and persist into SQLite graph.

        ``files`` lets a caller that already walked the tree (the scanner, with its own limits) reuse that walk.
        ``deadline`` is an absolute ``time.monotonic()`` limit: when it passes, staging aborts with
        ``TimeoutError`` before publishing, leaving the previous complete snapshot untouched.
        ``progress(step, done, total, share)`` is told where the run is; see ``agtoosa.cli.progress`` (DEV-347).
        """
        import hashlib

        def _tell(step: str, done: int = 0, total: int = 0, share: Optional[float] = None) -> None:
            if progress is not None:
                progress(step, done, total, share)

        def _check_deadline() -> None:
            if deadline is not None and time.monotonic() > deadline:
                raise TimeoutError("graph refresh exceeded its time limit")

        _check_deadline()
        if files is None:
            _tell("scan")
            files = complete_scan_files(scan_workspace_report(
                workspace_root, on_found=lambda found: _tell("scan", found)
            ))
        # Clean builds stage every file without touching the published snapshot.
        existing_fingerprints = {} if clean else store.get_fingerprints()
        # Parser or resolution-config changes invalidate every fingerprint even when source
        # bytes are unchanged (DEV-066).
        signature = self.parser_signature(workspace_root)
        stored_fingerprints = existing_fingerprints
        if existing_fingerprints and store.get_metadata("parser_signature") != signature:
            existing_fingerprints = {}
        current_rel_paths = set()
        failures = set() if clean else self._load_failures(store)

        scanned = {}
        changed = set()
        for position, file_path in enumerate(files):
            _check_deadline()
            _tell("check", position, len(files))
            rel_path = file_path.relative_to(workspace_root).as_posix()
            current_rel_paths.add(rel_path)

            try:
                content_bytes = file_path.read_bytes()
                content_hash = hashlib.sha256(content_bytes).hexdigest()
                stat = file_path.stat()
                mtime, size = stat.st_mtime, stat.st_size
            except (OSError, PermissionError):
                if clean:
                    raise
                continue

            scanned[rel_path] = (file_path, content_hash, mtime, size)
            # A matching fingerprint describes the last successful extraction,
            # not necessarily the last attempt (restoration or parser upgrade).
            if rel_path not in failures and existing_fingerprints.get(rel_path) == content_hash:
                continue
            changed.add(rel_path)

        deleted = [p for p in stored_fingerprints if p not in current_rel_paths]

        # Removing a file also removes edges that other files point into it. Callers that did
        # not change would lose those edges, so re-parse every file that depended on a
        # changed or deleted file. This keeps incremental equal to a clean rebuild.
        to_reparse = set(changed)
        if not clean and (changed or deleted) and len(changed) < len(scanned):
            dependencies = store.get_dependent_files_batch([*changed, *deleted])
            for dependents in dependencies.values():
                to_reparse.update(path for path in dependents if path in scanned)

        # Stage extraction before touching the published graph (DEV-066): a file whose parser
        # raises keeps its previous nodes/edges and fingerprint, so it is retried next run and
        # is never reported as current.
        staged = []
        # A file that never parsed has no fingerprint to put in deleted.
        failures.intersection_update(current_rel_paths)
        # Progress goes by bytes: files differ too much in size for a count to predict the time left.
        bytes_total = sum(scanned[p][3] for p in to_reparse) or 1
        bytes_done = 0
        for position, rel_path in enumerate(sorted(to_reparse)):
            _check_deadline()
            _tell("parse", position, len(to_reparse), bytes_done / bytes_total)
            bytes_done += scanned[rel_path][3]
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
                        if clean:
                            raise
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

        # A first scan can report syntax warnings, but never replace an existing
        # snapshot with a partial clean rebuild.
        if clean and failures and store.get_fingerprints():
            raise RuntimeError(f"Clean rebuild failed to parse {len(failures)} file(s); graph not updated")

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
        _tell("save")
        _check_deadline()
        resolver = SymbolResolver(store, workspace_root=workspace_root)

        def _finish_staging() -> None:
            # The last cancellable progress event must precede the commit, even
            # when there are no symbols to resolve.
            _tell("records")
            _check_deadline()

        def _link(conn: Any) -> None:
            _tell("link")
            resolver.resolve_all_symbols(conn, on_call=lambda done, total: _tell("link", done, total))
            _finish_staging()

        if not (all_nodes or all_edges or any(p.endswith(".swift") for p in deleted)):
            _finish_staging()

        store.publish_index_run(
            replaced_paths=[r[0] for r in staged],
            deleted_paths=deleted,
            nodes=all_nodes,
            edges=all_edges,
            fingerprints=fingerprints,
            metadata={"parse_failures": json.dumps(sorted(failures)),
                      "parser_signature": signature},
            post_publish=_link,
            clean=clean,
        )

        # Decisions, plan items, PRs and runs join the graph after the code index is published;
        # a source that fails keeps its earlier records (DEV-278).
        from agtoosa.graph.project_graph import ingest_project_records
        ingest_project_records(workspace_root, store)

        return store.get_stats()

    PARSER_VERSION = 6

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
