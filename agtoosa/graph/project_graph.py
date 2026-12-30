"""Unified project knowledge graph: ingest decisions, plan items, PRs and runs, answer cited questions (DEV-278).

``ingest_project_records`` reads the project's own records into the graph. A source that fails
extraction keeps its earlier records. ``ask_project`` answers a question from graph neighbourhoods
only: every line of the answer carries a citation, and every citation carries a freshness flag.
"""

from __future__ import annotations

import hashlib
import json
import re
from pathlib import Path
from typing import Any, Dict, List, Optional, Set, Tuple

from agtoosa.core.model import Edge, EdgeType, Node
from agtoosa.graph.store import GraphStore
from agtoosa.parser import project_records as records

FRESH_CURRENT = "current"
FRESH_STALE = "stale"
FRESH_UNKNOWN = "unknown"

# Sources the ingest pass reads, relative to the workspace root: (kind, glob pattern).
SOURCE_PATTERNS: Tuple[Tuple[str, str], ...] = (
    ("decision-doc", "docs/adr/*.md"),
    ("decision-doc", "docs/decisions/*.md"),
    ("plan", "docs/Master-Plan.md"),
    ("plan", "docs/plan/*.md"),
    ("decisions", ".agtoosa/decisions.jsonl"),
    ("prs", ".agtoosa/prs.jsonl"),
    ("runs", ".agtoosa/runs.jsonl"),
)

CHAIN_EDGE_TYPES = {
    "decides", "plans", "ran", "reviews", "proves", "implements", "verifies", "evidenced_by",
    "defines", "contains", "references",
}
CODE_TYPES = {"file", "module", "class", "function", "endpoint", "table", "topic", "service"}
SECTION_ORDER = [
    ("plan_item", "Plan"), ("story", "Spec"), ("criterion", "Criteria"), ("task", "Tasks"),
    ("code", "Code"), ("test", "Tests"), ("decision", "Decisions"), ("agent_run", "Runs"),
    ("pr", "Pull requests"), ("evidence", "Evidence"),
]
SECTION_WORDS = {
    "plan_item": ("plan",), "story": ("spec", "story"), "criterion": ("criteri", "acceptance"),
    "task": ("task",), "code": ("code", "symbol", "implement"), "test": ("test",),
    "decision": ("decision", "adr"), "agent_run": ("run", "agent"), "pr": ("pr", "pull"),
    "evidence": ("evidence", "proof", "prove"),
}
STALE_WORDS = ("stale", "changed", "since", "outdated", "drift")
MAX_PER_SECTION = 12


def _file_hash(path: Path) -> Optional[str]:
    try:
        return hashlib.sha256(path.read_bytes()).hexdigest()
    except OSError:
        return None


def _known_ids(store: GraphStore) -> Set[str]:
    return {n["id"] for n in store.get_all_nodes()}


def _spec_links(workspace_root: Path, nodes: List[Dict[str, Any]]) -> List[Edge]:
    """Links between specs and the code and tests of this workspace, read from the files on disk (DEV-310)."""
    from agtoosa.workflow import spec_drift

    def text_of(rel: str) -> str:
        try:
            return (workspace_root / rel).read_text(encoding="utf-8", errors="replace")
        except OSError:
            return ""

    local = [n for n in nodes if not n["id"].startswith("repo:")]
    specs = {_meta(n).get("story_id") or n["id"].replace("story:", ""): n["path"] for n in local if n["node_type"] == "story"}
    named = {story: [p for p in spec_drift.owner_patterns(text_of(path)) if p.endswith(spec_drift.CODE_SUFFIXES)]
             for story, path in specs.items()}
    tests = sorted({n["path"] for n in local if n["id"].startswith("file:")
                    and n["path"].endswith(spec_drift.CODE_SUFFIXES)
                    and (n["path"].startswith("tests/") or "/tests/" in n["path"]
                         or n["path"].endswith(spec_drift.proof_regions.PROOF_SUFFIXES))})  # DEV-342
    cited = spec_drift.proof_pairs({path: text_of(path) for path in tests}) if specs else {}
    return records.spec_link_edges(named, cited, {n["id"] for n in local})


def ingest_project_records(workspace_root: Path, store: GraphStore) -> Dict[str, Any]:
    """Read project records into the graph; a failed source keeps its previous records."""
    known = _known_ids(store)
    nodes: List[Node] = []
    edges: List[Edge] = []
    replaced: List[str] = []
    sources: Dict[str, Dict[str, Any]] = {}
    failures: List[str] = []
    previous = {s["path"]: s for s in store.get_project_sources()}

    seen: Set[str] = set()
    for kind, pattern in SOURCE_PATTERNS:
        for path in sorted(workspace_root.glob(pattern)):
            rel = path.relative_to(workspace_root).as_posix()
            if rel in seen or not path.is_file():
                continue
            seen.add(rel)
            digest = _file_hash(path)
            try:
                text = path.read_text(encoding="utf-8")
                if digest is None:
                    raise records.RecordSourceError(f"{rel}: unreadable")
                new_nodes, new_edges = records.EXTRACTORS[kind](rel, text, digest, known)
            except (records.RecordSourceError, UnicodeDecodeError, OSError) as exc:
                failures.append(f"{rel}: {exc}")
                sources[rel] = {"kind": kind, "content_hash": previous.get(rel, {}).get("content_hash"),
                                "status": "failed", "detail": str(exc)}
                continue
            nodes += new_nodes
            edges += new_edges
            replaced.append(rel)
            sources[rel] = {"kind": kind, "content_hash": digest, "status": "ok", "detail": ""}

    for rel, info in previous.items():
        if rel not in seen:  # source deleted: keep its records, they read as stale
            sources[rel] = {"kind": info["kind"], "content_hash": info["content_hash"],
                            "status": "missing", "detail": "source file no longer exists"}

    # Mirror manual evidenced_by links as evidence -> subject 'proves' edges.
    node_types = {n["id"]: n["node_type"] for n in store.get_all_nodes()}
    for e in store.get_all_edges():
        if e["edge_type"] == "evidenced_by" and node_types.get(e["target_id"]) == "evidence":
            edges.append(Edge(source_id=e["target_id"], target_id=e["source_id"],
                              edge_type=EdgeType.PROVES, provenance="derived"))
    edges += _spec_links(workspace_root, store.get_all_nodes())

    store.publish_project_records(replaced, nodes, edges, sources)
    store.set_metadata("project_ingest_failures", json.dumps(failures))
    return {"records": len(nodes), "edges": len(edges), "sources": len(sources), "failures": failures}


# ---------------------------------------------------------------------------
# Freshness
# ---------------------------------------------------------------------------

def freshness(workspace_root: Path, store_fingerprints: Dict[str, str], node: Dict[str, Any],
              indexed: bool) -> str:
    """current, stale or unknown for one node, judged against the file on disk."""
    if not indexed:
        return FRESH_UNKNOWN
    meta = _meta(node)
    source = meta.get("source_path") or node.get("path") or ""
    recorded = meta.get("source_hash") or store_fingerprints.get(source)
    if not source or not recorded:
        return FRESH_UNKNOWN
    current = _file_hash(workspace_root / source)
    if current is None:
        return FRESH_STALE
    return FRESH_CURRENT if current == recorded else FRESH_STALE


def _meta(node: Dict[str, Any]) -> Dict[str, Any]:
    raw = node.get("metadata_json") if "metadata_json" in node else node.get("metadata")
    if isinstance(raw, dict):
        return raw
    try:
        return json.loads(raw) if raw else {}
    except (TypeError, ValueError):
        return {}


# ---------------------------------------------------------------------------
# Questions
# ---------------------------------------------------------------------------

ANCHOR_PATTERNS = (
    (re.compile(r"\bDEV-\d+\b"), lambda m: [f"story:{m}", f"plan_item:{m}"]),
    (re.compile(r"\bADR-\d+\b"), lambda m: [f"decision:{m}", f"adr:{m}"]),
    (re.compile(r"(?:\bPR\s*#?|#)(\d+)\b", re.IGNORECASE), lambda m: [f"pr:{m}"]),
    (re.compile(r"\b[\w./-]+\.(?:py|js|ts|md|sh|html|css)\b"), lambda m: [f"file:{m}"]),
)


def _anchors(store: GraphStore, question: str) -> List[Dict[str, Any]]:
    found: List[Dict[str, Any]] = []
    seen: Set[str] = set()
    for pattern, make_ids in ANCHOR_PATTERNS:
        for m in pattern.finditer(question):
            token = m.group(1) if pattern.groups else m.group(0)
            for node_id in make_ids(token):
                node = store.get_node(node_id)
                if node and node_id not in seen:
                    seen.add(node_id)
                    found.append(node)
    if not found:
        words = " ".join(re.findall(r"[A-Za-z0-9_]{3,}", question))
        for node in store.query_fts(words, limit=3) if words else []:
            if node["id"] not in seen:
                seen.add(node["id"])
                found.append(node)
    return found


def _section_of(node_type: str, path: str) -> Optional[str]:
    if node_type in ("plan_item", "story", "criterion", "task", "decision", "agent_run", "pr", "evidence", "test"):
        return node_type
    if node_type == "adr":
        return "decision"
    if node_type in CODE_TYPES:
        return "test" if path.startswith("tests/") or "/tests/" in path else "code"
    return None


CODE_EDGE_TYPES = {"decides", "ran", "reviews", "verifies", "implements", "proves", "evidenced_by"}


def _neighbourhood(store: GraphStore, anchors: List[Dict[str, Any]], depth: int = 2) -> Dict[str, Dict[str, Any]]:
    """Nodes within ``depth`` chain edges of the anchors. Code nodes only expand through project edges."""
    reached: Dict[str, Dict[str, Any]] = {a["id"]: a for a in anchors}
    frontier = [a for a in anchors]
    start = set(reached)
    for _ in range(depth):
        nxt: List[Dict[str, Any]] = []
        for node in frontier:
            allowed = CODE_EDGE_TYPES if node["node_type"] in CODE_TYPES else CHAIN_EDGE_TYPES
            for nb in store.get_neighbors(node["id"], direction="both"):
                if nb.get("provenance") == records.SPEC_LINK_PROVENANCE and node["node_type"] in CODE_TYPES and node["id"] not in start:
                    continue  # a shared file must not pull every other story that names it into this one's answer
                if nb.get("edge_type") in allowed and nb["id"] not in reached:
                    reached[nb["id"]] = nb
                    nxt.append(nb)
        frontier = nxt
    return reached


def ask_project(store: GraphStore, workspace_root: Path, question: str) -> Dict[str, Any]:
    """Answer a cross-artifact question with cited, freshness-flagged lines. No uncited claims."""
    question = (question or "").strip()
    fingerprints = store.get_fingerprints()
    indexed = bool(fingerprints)  # an index run records fingerprints; records alone do not
    anchors = _anchors(store, question) if question else []
    result: Dict[str, Any] = {
        "question": question, "anchors": [a["id"] for a in anchors], "answer": [], "citations": [],
        "freshness": {FRESH_CURRENT: 0, FRESH_STALE: 0, FRESH_UNKNOWN: 0},
        "indexed_at": store.get_metadata("last_indexed_at"), "indexed": indexed,
        "ingest_failures": json.loads(store.get_metadata("project_ingest_failures") or "[]"),
    }
    if not anchors:
        result["answer"] = ["No project records match this question."]
        return result

    reached = _neighbourhood(store, anchors)
    lowered = question.lower()
    wanted = {sec for sec, words in SECTION_WORDS.items() if any(w in lowered for w in words)}
    stale_only = any(w in lowered for w in STALE_WORDS)

    citations: List[Dict[str, Any]] = []
    index_of: Dict[str, int] = {}

    def cite(node: Dict[str, Any]) -> int:
        if node["id"] not in index_of:
            flag = freshness(workspace_root, fingerprints, node, indexed)
            result["freshness"][flag] += 1
            citations.append({"n": len(citations) + 1, "id": node["id"], "type": node["node_type"],
                              "name": node["name"], "path": node.get("path"),
                              "line": node.get("start_line"), "freshness": flag})
            index_of[node["id"]] = len(citations)
        return index_of[node["id"]]

    grouped: Dict[str, List[Dict[str, Any]]] = {}
    for node in reached.values():
        sec = _section_of(node["node_type"], node.get("path") or "")
        if sec:
            grouped.setdefault(sec, []).append(node)

    anchor_ids = {a["id"] for a in anchors}
    lines: List[str] = []
    for sec, title in SECTION_ORDER:
        members = sorted(grouped.get(sec, []), key=lambda n: n["id"])
        if wanted and sec not in wanted and not any(m["id"] in anchor_ids for m in members):
            continue
        shown = 0
        for node in members:
            if stale_only and freshness(workspace_root, fingerprints, node, indexed) != FRESH_STALE:
                continue
            if shown >= MAX_PER_SECTION:
                break
            n = cite(node)
            flag = citations[n - 1]["freshness"]
            where = f"{node.get('path')}:{node['start_line']}" if node.get("start_line") else node.get("path")
            lines.append(f"{title}: {node['name']} ({where}) [{flag}] [{n}]")
            shown += 1
    if not lines:
        lines = ["No linked records found for the matching nodes." if not stale_only
                 else "No stale records found for the matching nodes."]
    result["answer"] = lines
    result["citations"] = citations
    return result


def story_chains(store: GraphStore, workspace_root: Path) -> Dict[str, Any]:
    """The chain for every story, for the Studio Project lens."""
    chains: Dict[str, Any] = {}
    for story in store.get_nodes_by_type("story"):
        if story["id"].startswith("repo:"):
            continue  # a federated repository may use the same story ids
        code = (_meta(story).get("story_id") or story["id"].replace("story:", ""))
        res = ask_project(store, workspace_root, code)
        chains[code] = {"title": story["name"], "lines": res["answer"], "citations": res["citations"],
                        "freshness": res["freshness"]}
    return chains


def format_answer(result: Dict[str, Any]) -> str:
    out = [f"Question: {result['question']}", ""]
    out += [f"  {line}" for line in result["answer"]]
    if result["citations"]:
        out += ["", "Citations:"]
        out += [f"  [{c['n']}] {c['id']} {c['path']} ({c['freshness']})" for c in result["citations"]]
    fr = result["freshness"]
    out += ["", f"Freshness: {fr['current']} current, {fr['stale']} stale, {fr['unknown']} unknown"
            + ("" if result["indexed"] else " (no index run: run 'agtoosa graph build')")]
    for failure in result["ingest_failures"]:
        out.append(f"Record source not read: {failure}")
    return "\n".join(out)
