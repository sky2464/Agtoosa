"""Pure extraction of project records for the unified project graph (DEV-278).

Turns decision documents, plan tables and run/PR/decision journals into decision, plan item,
agent run and PR nodes plus the edges that tie them to stories, criteria, code and tests.
No store access: callers pass in the ids that already exist so a link is only drawn to a real
node, and a failed extraction raises ``RecordSourceError`` so callers keep earlier records.
"""

from __future__ import annotations

import json
import re
from typing import Any, Dict, Iterable, List, Set, Tuple

from agtoosa.core.model import Edge, EdgeType, Node, NodeType

INGEST_PROVENANCE = "project-ingest"

STORY_REF = re.compile(r"\bDEV-\d+[a-z]?\b")
CRITERION_REF = re.compile(r"\b(DEV-\d+[a-z]?):(AC-\d+)\b")
PATH_REF = re.compile(r"`([A-Za-z0-9_./-]+\.[A-Za-z0-9]+)`")
ADR_TITLE = re.compile(r"^#\s+(?:\[(ADR-\d+)\]|(ADR-\d+):?)\s*(.*)$", re.MULTILINE)
STATUS_LINE = re.compile(r"^\*{0,2}Status\*{0,2}:?\*{0,2}\s*(.+)$", re.MULTILINE | re.IGNORECASE)
PLAN_ROW = re.compile(r"^\|\s*(\d+)\s*\|\s*(DEV-\d+[a-z]?)\s*\|\s*([^|]+?)\s*\|(.*)\|\s*$", re.MULTILINE)
WAVE_HEADING = re.compile(r"^###?\s+(Wave\s+\d+[^\n]*)$", re.MULTILINE)


SPEC_LINK_PROVENANCE = "spec-link"


class RecordSourceError(ValueError):
    """A source could not be read as records; its earlier records must be kept."""


def resolve_refs(refs: Iterable[str], known_ids: Set[str]) -> List[str]:
    """Map story, criterion, path or full-id references to existing node ids, in order."""
    out: List[str] = []
    for ref in refs:
        ref = str(ref).strip()
        if not ref:
            continue
        crit = CRITERION_REF.fullmatch(ref)
        candidates = [ref]
        if crit:
            candidates.insert(0, f"criterion:{crit.group(1)}:{crit.group(2)}")
        elif STORY_REF.fullmatch(ref):
            candidates.insert(0, f"story:{ref}")
        else:
            candidates.append(f"file:{ref}")
        for cand in candidates:
            if cand in known_ids and cand not in out:
                out.append(cand)
                break
    return out


def _stamp(meta: Dict[str, Any], rel_path: str, content_hash: str, origin: str) -> Dict[str, Any]:
    meta.update({"source_path": rel_path, "source_hash": content_hash, "origin": origin})
    return meta


def _refs_in_text(text: str) -> List[str]:
    refs = [f"{m.group(1)}:{m.group(2)}" for m in CRITERION_REF.finditer(text)]
    refs += STORY_REF.findall(text)
    refs += PATH_REF.findall(text)
    return refs


def _edges(source_id: str, edge_type: EdgeType, targets: List[str]) -> List[Edge]:
    return [Edge(source_id=source_id, target_id=t, edge_type=edge_type, provenance=INGEST_PROVENANCE)
            for t in targets if t != source_id]


def extract_decision_document(rel_path: str, text: str, content_hash: str, known_ids: Set[str]) -> Tuple[List[Node], List[Edge]]:
    """One decision node per ADR-style document; ``decides`` edges to what the text cites."""
    match = ADR_TITLE.search(text)
    if not match:
        raise RecordSourceError(f"{rel_path}: no ADR title line")
    code = match.group(1) or match.group(2)
    title = match.group(3).strip()
    status = STATUS_LINE.search(text)
    node_id = f"decision:{code}"
    node = Node(
        id=node_id, name=f"{code}: {title}" if title else code, node_type=NodeType.DECISION,
        path=rel_path, start_line=1, docstring=text[:600].strip(),
        metadata=_stamp({"decision_id": code, "status": status.group(1).strip() if status else ""},
                        rel_path, content_hash, "doc"))
    return [node], _edges(node_id, EdgeType.DECIDES, resolve_refs(_refs_in_text(text), known_ids))


def extract_plan_items(rel_path: str, text: str, content_hash: str, known_ids: Set[str]) -> Tuple[List[Node], List[Edge]]:
    """One plan item per ``| # | DEV-n | Title | ... |`` row; ``plans`` edge to the story and its spec."""
    waves = [(m.start(), m.group(1).strip()) for m in WAVE_HEADING.finditer(text)]
    nodes: List[Node] = []
    edges: List[Edge] = []
    seen: Set[str] = set()
    for row in PLAN_ROW.finditer(text):
        story = row.group(2)
        if story in seen:
            continue
        seen.add(story)
        wave = ""
        for pos, label in waves:
            if pos < row.start():
                wave = label
        node_id = f"plan_item:{story}"
        nodes.append(Node(
            id=node_id, name=f"{story}: {row.group(3).strip()}", node_type=NodeType.PLAN_ITEM,
            path=rel_path, start_line=text[:row.start()].count("\n") + 1,
            docstring=row.group(3).strip(),
            metadata=_stamp({"story_id": story, "order": int(row.group(1)), "wave": wave},
                            rel_path, content_hash, "doc")))
        specs = [f"docs/specs/{name}" for name in re.findall(r"specs/(spec-[A-Za-z0-9._-]+\.md)", row.group(4))]
        targets = resolve_refs([story] + specs, known_ids)
        edges += _edges(node_id, EdgeType.PLANS, targets)
    return nodes, edges


def _json_lines(rel_path: str, text: str) -> List[Dict[str, Any]]:
    rows: List[Dict[str, Any]] = []
    for number, raw in enumerate(text.splitlines(), start=1):
        raw = raw.strip()
        if not raw:
            continue
        try:
            row = json.loads(raw)
        except json.JSONDecodeError as exc:
            raise RecordSourceError(f"{rel_path}:{number}: invalid JSON ({exc.msg})") from exc
        if not isinstance(row, dict):
            raise RecordSourceError(f"{rel_path}:{number}: each line must be a JSON object")
        rows.append(row)
    return rows


def _require(rel_path: str, row: Dict[str, Any], key: str) -> str:
    value = row.get(key)
    if value is None or str(value).strip() == "":
        raise RecordSourceError(f"{rel_path}: record is missing '{key}'")
    return str(value).strip()


def _listed(row: Dict[str, Any], *keys: str) -> List[str]:
    out: List[str] = []
    for key in keys:
        value = row.get(key) or []
        out += [value] if isinstance(value, str) else [str(v) for v in value]
    return out


def extract_pr_journal(rel_path: str, text: str, content_hash: str, known_ids: Set[str]) -> Tuple[List[Node], List[Edge]]:
    nodes: List[Node] = []
    edges: List[Edge] = []
    for row in _json_lines(rel_path, text):
        number = _require(rel_path, row, "number")
        node_id = f"pr:{number}"
        nodes.append(Node(
            id=node_id, name=f"PR #{number}: {row.get('title', '')}".strip(), node_type=NodeType.PR,
            path=rel_path, docstring=str(row.get("title", "")),
            metadata=_stamp({"number": number, "state": str(row.get("state", "")),
                             "url": str(row.get("url", "")), "merged_at": str(row.get("merged_at", ""))},
                            rel_path, content_hash, "manual")))
        edges += _edges(node_id, EdgeType.REVIEWS, resolve_refs(_listed(row, "stories", "files"), known_ids))
    return nodes, edges


def extract_run_journal(rel_path: str, text: str, content_hash: str, known_ids: Set[str]) -> Tuple[List[Node], List[Edge]]:
    nodes: List[Node] = []
    edges: List[Edge] = []
    for row in _json_lines(rel_path, text):
        run_id = _require(rel_path, row, "id")
        node_id = f"agent_run:{run_id}"
        nodes.append(Node(
            id=node_id, name=f"Run {run_id}: {row.get('agent', 'agent')}", node_type=NodeType.AGENT_RUN,
            path=rel_path, docstring=str(row.get("summary", "")),
            metadata=_stamp({"agent": str(row.get("agent", "")), "status": str(row.get("status", "")),
                             "started_at": str(row.get("started_at", ""))}, rel_path, content_hash, "manual")))
        edges += _edges(node_id, EdgeType.RAN, resolve_refs(_listed(row, "stories", "tasks", "files", "tests"), known_ids))
    return nodes, edges


def extract_decision_journal(rel_path: str, text: str, content_hash: str, known_ids: Set[str]) -> Tuple[List[Node], List[Edge]]:
    nodes: List[Node] = []
    edges: List[Edge] = []
    for row in _json_lines(rel_path, text):
        code = _require(rel_path, row, "id")
        node_id = f"decision:{code}"
        nodes.append(Node(
            id=node_id, name=f"{code}: {row.get('title', '')}".strip(), node_type=NodeType.DECISION,
            path=rel_path, docstring=str(row.get("note", row.get("title", ""))),
            metadata=_stamp({"decision_id": code, "status": str(row.get("status", ""))},
                            rel_path, content_hash, "manual")))
        edges += _edges(node_id, EdgeType.DECIDES, resolve_refs(_listed(row, "decides", "stories", "files"), known_ids))
    return nodes, edges


def is_test_file_path(path: str) -> bool:
    """A file under ``tests/``, or a Swift file under a folder whose name ends in ``Tests`` (DEV-342)."""
    return path.startswith("tests/") or "/tests/" in path or (path.endswith(".swift") and "Tests/" in path)


def spec_link_edges(named: Dict[str, Iterable[str]], cited: Dict[Tuple[str, str], Iterable[str]],
                    known_ids: Set[str]) -> List[Edge]:
    """Edges from code and tests to the specs that name them (DEV-310).

    ``named`` is story -> paths its spec names; ``cited`` is (story, criterion) -> test files that cite it.
    Code ``implements`` its story and a test ``verifies`` its criterion. An edge is drawn only between nodes that exist.
    """
    pairs = []
    for story, paths in named.items():
        for path in paths:
            pairs.append((f"file:{path}", f"story:{story}", EdgeType.VERIFIES if is_test_file_path(path) else EdgeType.IMPLEMENTS))
    for (story, criterion), paths in cited.items():
        pairs += [(f"file:{path}", f"criterion:{story}:{criterion}", EdgeType.VERIFIES) for path in paths]
    return [Edge(source_id=s, target_id=t, edge_type=kind, provenance=SPEC_LINK_PROVENANCE)
            for s, t, kind in sorted(set(pairs)) if s in known_ids and t in known_ids]


EXTRACTORS = {
    "decision-doc": extract_decision_document,
    "plan": extract_plan_items,
    "prs": extract_pr_journal,
    "runs": extract_run_journal,
    "decisions": extract_decision_journal,
}
