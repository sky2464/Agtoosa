"""Parser for Agtoosa specifications, ADRs, and lifecycle markdown artifacts."""

import re
from pathlib import Path
from typing import List, Optional, Tuple
from urllib.parse import unquote, urlparse

from agtoosa.core.model import Node, Edge, NodeType, EdgeType
from agtoosa.parser.base import BaseParser


def is_example_path(rel_path: str) -> bool:
    """Old framework docs and test fixtures show example specs; those are not this project's stories (DEV-379)."""
    folders = [part.lower() for part in rel_path.split("/")[:-1]]
    return "fixtures" in folders or folders[:2] == ["docs", "legacy"]


class MarkdownDocParser(BaseParser):
    """Extracts Story, Criterion, Task, and ADR entities from documentation."""

    STORY_HEADER_REGEX = re.compile(
        r"^#\s+(?:(?:Spec(?:ification)?|Story|Epic)\s*[:—–-]\s*|(?:DEV-\d+[a-z]?):\s*|(?:EPIC-\d+):\s*|Epic\s+)?(DEV-\d+[a-z]?|EPIC-\d+)(?:[:\s—–\-]+)(.+)$",
        re.MULTILINE
    )
    CRITERION_REGEX = re.compile(r"^-\s+\*\*(AC-?[\d.]+)\s*(?:\([^)]+\))?\*\*:\s*(.+)$", re.MULTILINE)
    TABLE_CRITERION_REGEX = re.compile(r"^\|\s*(AC-?\d+)\s*\|\s*([^|]+)\s*\|", re.MULTILINE)
    TASK_REGEX = re.compile(r"^-\s+\[([ xX])\]\s+(?:(?:\*\*(Task\s+[\d.]+)\*\*:\s*(.+))|([^\n]+))$", re.MULTILINE)
    ADR_HEADER_REGEX = re.compile(r"^#\s+\[(ADR-\d+)\]\s+(.+)$", re.MULTILINE)
    STATUS_REGEX = re.compile(
        r"(?:(?:^>|\n>|\n|^)\s*(?:[-*]\s+)?\*\*Status:\*\*\s*([^\n]+)|(?:^##\s*Status\s*\n+([^\n]+)))",
        re.IGNORECASE | re.MULTILINE
    )
    TARGET_VERSION_REGEX = re.compile(r"^>[ \t]*\*\*Target version:\*\*[ \t]*(\S+)", re.IGNORECASE | re.MULTILINE)
    MILESTONE_REGEX = re.compile(r"(?:>|\n>)\s*\*\*Milestone:\*\*\s*([^\n]+)", re.IGNORECASE)
    MARKDOWN_LINK_REGEX = re.compile(r"\[([^\]]+)\]\(([^)]+)\)")
    URL_REGEX = re.compile(r"https?://[^\s<>)\]\"'`]+")
    PATH_TOKEN_REGEX = re.compile(
        r"(?<![A-Za-z0-9_./-])(?:\.{1,2}/)?(?:[A-Za-z0-9_.-]+/)*[A-Za-z0-9_.-]+\.[A-Za-z][A-Za-z0-9]{0,9}(?![A-Za-z0-9_./-])"
    )

    @staticmethod
    def _resolve_workspace_file(raw_target: str, file_path: Path, workspace_root: Path,
                                allow_suffix: bool = False) -> Optional[str]:
        """Resolve a documented path to an existing workspace-relative file.

        Local paths are resolved relative to the document directory and workspace root. Remote
        links and remote-layout paths try workspace-relative suffixes from longest to shortest,
        so a link ending in ``main/install.sh`` can bind to the workspace's ``install.sh``.
        """
        cleaned = unquote(raw_target.strip().strip("`\"'<>").rstrip(".,;:!?)]}"))
        if not cleaned or cleaned.startswith(("mailto:", "#")):
            return None
        is_remote = cleaned.startswith(("http://", "https://"))
        if is_remote:
            cleaned = urlparse(cleaned).path.lstrip("/")
        cleaned = cleaned.split("#", 1)[0].split("?", 1)[0].strip()
        if not cleaned:
            return None
        while cleaned.startswith("./"):
            cleaned = cleaned[2:]
        if cleaned.startswith("/"):
            return None

        root = workspace_root.resolve()
        doc_dir = file_path.parent.resolve()
        if allow_suffix or is_remote:
            parts = [part for part in cleaned.split("/") if part not in ("", ".")]
            candidates = [root / "/".join(parts[i:]) for i in range(len(parts))]
        else:
            candidates = [doc_dir / cleaned, root / cleaned]

        for candidate in candidates:
            try:
                resolved = candidate.resolve()
            except (OSError, RuntimeError):
                continue
            if not resolved.is_relative_to(root) or not resolved.is_file():
                continue
            return resolved.relative_to(root).as_posix()
        return None

    def can_parse(self, file_path: Path) -> bool:
        return file_path.suffix.lower() in (".md", ".markdown")

    def parse(self, file_path: Path, workspace_root: Path) -> Tuple[List[Node], List[Edge]]:
        nodes: List[Node] = []
        edges: List[Edge] = []

        rel_path = file_path.relative_to(workspace_root).as_posix()
        file_node_id = f"file:{rel_path}"

        try:
            content = file_path.read_text(encoding="utf-8", errors="replace")
        except (OSError, UnicodeDecodeError):
            return nodes, edges

        lines = content.splitlines()

        # Base File Node
        nodes.append(
            Node(
                id=file_node_id,
                name=file_path.name,
                node_type=NodeType.DOC,
                path=rel_path,
                metadata={"total_lines": len(lines)}
            )
        )

        # 1. Check for Story Spec (docs/specs/spec-DEV-*.md)
        story_match = None if is_example_path(rel_path) else self.STORY_HEADER_REGEX.search(content)
        if story_match:
            story_id_num = story_match.group(1)  # e.g. DEV-001
            story_title = story_match.group(2).strip()
            story_title = re.sub(r"^[—\-:\s]+", "", story_title).strip()
            story_node_id = f"story:{story_id_num}"

            # Extract Status & Milestone
            status_match = self.STATUS_REGEX.search(content)
            status_val = ""
            if status_match:
                raw_stat = (status_match.group(1) or status_match.group(2) or "").strip()
                s = re.sub(r"^[-*>\s]+", "", raw_stat)
                status_val = re.sub(r"^(?:\*\*)?Status:(?:\*\*)?\s*", "", s, flags=re.IGNORECASE).strip()

            milestone_match = self.MILESTONE_REGEX.search(content)
            milestone_val = milestone_match.group(1).strip() if milestone_match else ""

            target_match = self.TARGET_VERSION_REGEX.search(content)

            # Story Node
            nodes.append(
                Node(
                    id=story_node_id,
                    name=f"{story_id_num}: {story_title}",
                    node_type=NodeType.STORY,
                    path=rel_path,
                    start_line=1,
                    metadata={
                        "story_id": story_id_num,
                        "title": story_title,
                        "status": status_val,
                        "milestone": milestone_val,
                        "target_version": target_match.group(1) if target_match else "",
                    }
                )
            )
            edges.append(
                Edge(
                    source_id=file_node_id,
                    target_id=story_node_id,
                    edge_type=EdgeType.CONTAINS
                )
            )

            # Extract Acceptance Criteria (Bulleted or Table)
            crit_seen = set()
            for crit_match in self.CRITERION_REGEX.finditer(content):
                crit_code = crit_match.group(1)  # e.g. AC-1
                crit_text = crit_match.group(2).strip()
                crit_seen.add(crit_code)
                crit_node_id = f"criterion:{story_id_num}:{crit_code}"
                line_idx = content[: crit_match.start()].count("\n") + 1

                nodes.append(
                    Node(
                        id=crit_node_id,
                        name=f"{story_id_num} {crit_code}",
                        node_type=NodeType.CRITERION,
                        path=rel_path,
                        start_line=line_idx,
                        docstring=crit_text,
                        metadata={"criterion_code": crit_code}
                    )
                )
                edges.append(
                    Edge(
                        source_id=story_node_id,
                        target_id=crit_node_id,
                        edge_type=EdgeType.DEFINES
                    )
                )

            for table_match in self.TABLE_CRITERION_REGEX.finditer(content):
                crit_code = table_match.group(1)  # e.g. AC-01
                crit_text = table_match.group(2).strip()
                if crit_code in crit_seen:
                    continue
                crit_seen.add(crit_code)
                crit_node_id = f"criterion:{story_id_num}:{crit_code}"
                line_idx = content[: table_match.start()].count("\n") + 1

                nodes.append(
                    Node(
                        id=crit_node_id,
                        name=f"{story_id_num} {crit_code}",
                        node_type=NodeType.CRITERION,
                        path=rel_path,
                        start_line=line_idx,
                        docstring=crit_text,
                        metadata={"criterion_code": crit_code}
                    )
                )
                edges.append(
                    Edge(
                        source_id=story_node_id,
                        target_id=crit_node_id,
                        edge_type=EdgeType.DEFINES
                    )
                )

            # Extract Tasks
            for idx, task_match in enumerate(self.TASK_REGEX.finditer(content), start=1):
                is_checked = task_match.group(1).lower() == "x"
                if task_match.group(2):
                    task_code = task_match.group(2).strip()  # e.g. Task 1.1
                    task_desc = (task_match.group(3) or "").strip()
                else:
                    task_code = f"Task {idx}"
                    task_desc = (task_match.group(4) or "").strip()
                task_node_id = f"task:{story_id_num}:{task_code.replace(' ', '_')}"
                line_idx = content[: task_match.start()].count("\n") + 1

                nodes.append(
                    Node(
                        id=task_node_id,
                        name=f"{story_id_num} {task_code}",
                        node_type=NodeType.TASK,
                        path=rel_path,
                        start_line=line_idx,
                        docstring=task_desc,
                        metadata={"completed": is_checked}
                    )
                )
                edges.append(
                    Edge(
                        source_id=story_node_id,
                        target_id=task_node_id,
                        edge_type=EdgeType.CONTAINS
                    )
                )

        # 2. Check for ADR (docs/adr/ADR-*.md)
        adr_match = self.ADR_HEADER_REGEX.search(content)
        if adr_match:
            adr_code = adr_match.group(1)  # e.g. ADR-001
            adr_title = adr_match.group(2).strip()
            adr_node_id = f"adr:{adr_code}"

            nodes.append(
                Node(
                    id=adr_node_id,
                    name=f"{adr_code}: {adr_title}",
                    node_type=NodeType.ADR,
                    path=rel_path,
                    start_line=1,
                    docstring=content[:300],
                    metadata={"adr_id": adr_code}
                )
            )
            edges.append(
                Edge(
                    source_id=file_node_id,
                    target_id=adr_node_id,
                    edge_type=EdgeType.CONTAINS
                )
            )

        # 3. Extract Document References to existing workspace files.
        seen_targets = set()

        def add_reference(target_rel: Optional[str], provenance: str) -> None:
            if not target_rel or target_rel == rel_path or target_rel in seen_targets:
                return
            seen_targets.add(target_rel)
            edges.append(
                Edge(
                    source_id=file_node_id,
                    target_id=f"file:{target_rel}",
                    edge_type=EdgeType.REFERENCES,
                    provenance=provenance
                )
            )

        # Explicit Markdown links: [text](target).
        for m in self.MARKDOWN_LINK_REGEX.finditer(content):
            raw_target = m.group(2).strip().split()[0] if m.group(2).strip() else ""
            if raw_target.startswith(("mailto:", "#")):
                continue
            is_remote = raw_target.startswith(("http://", "https://"))
            add_reference(
                self._resolve_workspace_file(raw_target, file_path, workspace_root, allow_suffix=is_remote),
                "doc_markdown_link"
            )

        # Remote links embedded in plain text (for example curl instructions).
        for m in self.URL_REGEX.finditer(content):
            add_reference(
                self._resolve_workspace_file(m.group(0), file_path, workspace_root, allow_suffix=True),
                "doc_markdown_link"
            )

        # Plain, backticked and path-like mentions of existing workspace files.
        for m in self.PATH_TOKEN_REGEX.finditer(content):
            token = m.group(0)
            if token.startswith(("http://", "https://")):
                continue
            add_reference(
                self._resolve_workspace_file(token, file_path, workspace_root),
                "doc_path_mention"
            )

        return nodes, edges
