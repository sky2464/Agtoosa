"""Multimodal document and web ingester (DEV-033)."""

from __future__ import annotations
import hashlib
import re
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

from agtoosa.core.model import Node, Edge, NodeType, EdgeType


class DocumentIngester:
    """Ingests Markdown specifications, research papers, and technical web documents."""

    def ingest_markdown(self, file_path: Path, workspace_root: Path) -> Tuple[List[Node], List[Edge]]:
        """Extract sections, requirements, and document references from Markdown."""
        if not file_path.exists():
            return [], []

        rel_path = file_path.relative_to(workspace_root).as_posix() if file_path.is_relative_to(workspace_root) else str(file_path)
        content = file_path.read_text(encoding="utf-8", errors="replace")
        nodes: List[Node] = []
        edges: List[Edge] = []

        doc_id = f"doc:{rel_path}"
        title = file_path.stem
        lines = content.splitlines()

        # Extract H1 title if present
        for line in lines:
            if line.startswith("# "):
                title = line.lstrip("# ").strip()
                break

        doc_node = Node(
            id=doc_id,
            name=title,
            node_type=NodeType.DOC,
            path=rel_path,
            start_line=1,
            end_line=len(lines),
            metadata={"word_count": len(content.split())}
        )
        nodes.append(doc_node)

        # Extract sections
        current_section = None
        for i, line in enumerate(lines, start=1):
            if line.startswith("## ") or line.startswith("### "):
                sec_name = line.lstrip("# ").strip()
                sec_id = f"section:{rel_path}:{sec_name.lower().replace(' ', '_')}"
                sec_node = Node(
                    id=sec_id,
                    name=sec_name,
                    node_type=NodeType.CONCEPT,
                    path=rel_path,
                    start_line=i,
                    metadata={"section_title": sec_name}
                )
                nodes.append(sec_node)
                edges.append(
                    Edge(
                        source_id=doc_id,
                        target_id=sec_id,
                        edge_type=EdgeType.CONTAINS,
                        provenance="extracted"
                    )
                )

        return nodes, edges

    def ingest_url(self, url: str, fetch: bool = True, opener=None) -> Tuple[List[Node], List[Edge]]:
        """Record a URL as a document node, with fetched content kept apart from URL metadata.

        content_status is `fetched` only when a validated body was read; `metadata_only`
        when no fetch was made; `error` for any failure. Only `fetched` bodies yield a title,
        and a truncated body is flagged incomplete.
        """
        from agtoosa.parser.multimodal import url_fetch

        url_hash = hashlib.sha256(url.encode("utf-8")).hexdigest()[:12]
        node_id = f"url:{url_hash}"
        meta: Dict[str, Any] = {"url": url, "source_type": "web_url"}
        name = url
        if not fetch:
            meta.update(content_status=url_fetch.METADATA_ONLY, complete=False)
        else:
            out = url_fetch.fetch_url(url, opener=opener)
            meta.update(content_status=out.status, complete=out.complete, final_url=out.final_url)
            if out.diagnostics:
                meta["diagnostics"] = out.diagnostics
                if out.status == url_fetch.ERROR:
                    meta["error"] = "; ".join(out.diagnostics)
            if out.status == url_fetch.FETCHED:
                m = re.search(r"<title>(.*?)</title>", out.body, re.IGNORECASE | re.DOTALL)
                if m and m.group(1).strip():
                    name = m.group(1).strip()
        return [Node(id=node_id, name=name, node_type=NodeType.DOC, path=url, metadata=meta)], []
