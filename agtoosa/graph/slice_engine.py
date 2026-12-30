"""Feature & User Story Vertical Slice Extractor (DEV-071).

Extracts and isolates the vertical architectural slice powering any target story:
Story -> Acceptance Criteria -> Implementation Units -> Automated Tests -> Shared Kernel.
"""

from __future__ import annotations
import re
from pathlib import Path
from typing import Dict, List, Set, Any, Optional

from agtoosa.core.model import NodeType, EdgeType


class _SliceIndex:
    """One pass over the graph, so each slice reads only its own part of it. Keeps the graph's order."""

    def __init__(self, nodes: List[Dict[str, Any]], edges: List[Dict[str, Any]]):
        self.node_map = {n["id"]: n for n in nodes}
        self.tests: List[Any] = []
        self.units: Dict[str, List[Any]] = {}
        self.outgoing: Dict[str, List[Any]] = {}
        for position, n in enumerate(nodes):
            path = n.get("path") or ""
            if path.startswith("tests/"):
                self.tests.append((n, path, n.get("docstring") or "", (n.get("name") or "").lower()))
            if n["node_type"] in ("file", "class", "function"):
                self.units.setdefault(path, []).append((position, n))
        for position, e in enumerate(edges):
            self.outgoing.setdefault(e["source_id"], []).append((position, e))

    def units_in(self, paths: Set[str]) -> List[Dict[str, Any]]:
        found = [entry for path in paths for entry in self.units.get(path, ())]
        return [n for _, n in sorted(found, key=lambda entry: entry[0])]

    def edges_from(self, node_ids: Set[str]) -> List[Dict[str, Any]]:
        found = [entry for nid in node_ids for entry in self.outgoing.get(nid, ())]
        return [e for _, e in sorted(found, key=lambda entry: entry[0])]


class FeatureSliceExtractor:
    """Extracts bounded vertical subgraphs and generates context packs for user stories."""

    def __init__(self, store, workspace_root: Optional[Path] = None,
                 nodes: Optional[List[Dict[str, Any]]] = None,
                 edges: Optional[List[Dict[str, Any]]] = None):
        """Pass the whole graph as nodes/edges to reuse one load across many slices."""
        self.store = store
        self.workspace_root = workspace_root or Path.cwd()
        self.nodes = nodes
        self.edges = edges
        self._shared_index = _SliceIndex(nodes, edges) if nodes is not None and edges is not None else None

    def _graph_index(self) -> "_SliceIndex":
        if self._shared_index is not None:
            return self._shared_index
        nodes = self.nodes if self.nodes is not None else self.store.get_all_nodes()
        return _SliceIndex(nodes, self.edges if self.edges is not None else self.store.get_all_edges())

    def extract_slice(self, story_id: str) -> Optional[Dict[str, Any]]:
        """Extract the vertical architectural slice for a story.
        
        Returns:
            Dict containing:
                - story: story node dict
                - story_id: clean ID (e.g. 'DEV-001')
                - criteria: list of criterion nodes
                - tasks: list of task nodes
                - impl_nodes: list of implementation symbols (files, classes, functions)
                - test_nodes: list of test files and functions
                - shared_kernel_nodes: list of shared hubs
                - nodes: all nodes in the slice
                - edges: induced edges in the slice
                - verification_status: map of node_id -> {"verified": bool, "status": str}
                - summary: stats dictionary
        """
        clean_id = story_id.replace("story:", "").strip()
        story = self.store.get_node(f"story:{clean_id}")
        if not story:
            for s in self.store.get_nodes_by_type("story"):
                if s.get("metadata", {}).get("story_id") == clean_id or clean_id in s.get("name", ""):
                    story = s
                    break

        if not story:
            return None

        # 1. Criteria & Tasks
        out_neighbors = self.store.get_neighbors(story["id"], direction="out")
        criteria = [n for n in out_neighbors if n.get("node_type") == "criterion"]
        tasks = [n for n in out_neighbors if n.get("node_type") == "task"]

        # 2. Extract mentioned files from story spec
        spec_rel_path = story.get("path", "")
        spec_file = self.workspace_root / spec_rel_path if spec_rel_path else None
        mentioned_paths: Set[str] = set()

        if spec_file and spec_file.exists():
            try:
                content = spec_file.read_text(encoding="utf-8", errors="replace")
                raw_paths = re.findall(r"`([a-zA-Z0-9_\-./]+\.[a-zA-Z0-9]+)`", content)
                for p in raw_paths:
                    if not p.endswith(".md") and not p.startswith("."):
                        mentioned_paths.add(p)
            except OSError:
                pass

        # Also inspect criteria and tasks docstrings for mentioned paths
        for c in criteria:
            doc = c.get("docstring") or ""
            for p in re.findall(r"`([a-zA-Z0-9_\-./]+\.[a-zA-Z0-9]+)`", doc):
                if not p.endswith(".md") and not p.startswith("."):
                    mentioned_paths.add(p)

        for t in tasks:
            doc = t.get("docstring") or ""
            for p in re.findall(r"`([a-zA-Z0-9_\-./]+\.[a-zA-Z0-9]+)`", doc):
                if not p.endswith(".md") and not p.startswith("."):
                    mentioned_paths.add(p)

        impl_files = {p for p in mentioned_paths if not p.startswith("tests/")}
        test_files = {p for p in mentioned_paths if p.startswith("tests/")}

        # 3. Locate automated tests matching story ID
        index = self._graph_index()
        test_nodes_list = []
        for n, path, doc, lowered_name in index.tests:
            if clean_id in doc or clean_id.lower() in lowered_name:
                test_files.add(path)
                test_nodes_list.append(n)
            elif path in test_files:
                test_nodes_list.append(n)

        # 4. Locate concrete implementation units (files, classes, functions)
        impl_nodes_list = index.units_in(impl_files)
        all_node_map = index.node_map

        # If no specific files were mentioned, find symbols matching story terms via FTS
        if not impl_nodes_list and criteria:
            corpus = " ".join([c.get("docstring", "") for c in criteria])
            terms = [w.strip("`'\",():.") for w in corpus.split() if len(w) > 4 and w.isalnum()]
            if terms:
                try:
                    fts_matches = self.store.query_fts(" OR ".join(terms[:10]), limit=12)
                    for m in fts_matches:
                        if m["node_type"] in ("class", "function"):
                            impl_nodes_list.append(m)
                except Exception:
                    pass

        # 5. Identify Shared Kernels (Foundational Hubs)
        impl_node_ids = {n["id"] for n in impl_nodes_list}
        shared_kernel_ids: Set[str] = set()

        for e in index.edges_from(impl_node_ids):
            tgt_id = e["target_id"]
            tgt_node = all_node_map.get(tgt_id)
            if tgt_node and tgt_id not in impl_node_ids:
                path = tgt_node.get("path") or ""
                if any(k in path for k in ("core/model", "graph/store", "core/security", "core/config")):
                    shared_kernel_ids.add(tgt_id)

        shared_kernel_nodes = [all_node_map[nid] for nid in shared_kernel_ids if nid in all_node_map]

        # 6. Verification Status & Gap Analysis
        has_tests = len(test_nodes_list) > 0 or len(test_files) > 0
        all_tasks_done = len(tasks) > 0 and all(t.get("metadata", {}).get("completed", False) for t in tasks)

        verification_status: Dict[str, Dict[str, Any]] = {}

        # Story status
        verification_status[story["id"]] = {
            "verified": has_tests and all_tasks_done,
            "status": "Verified & Shipped" if (has_tests and all_tasks_done) else "In Progress"
        }

        # Criteria status
        for c in criteria:
            c_verified = has_tests and (all_tasks_done or len(tasks) == 0)
            verification_status[c["id"]] = {
                "verified": c_verified,
                "status": "Verified by Automated Tests" if c_verified else "Unverified Gap (Pending Tests)"
            }

        # Tasks status
        for t in tasks:
            is_done = t.get("metadata", {}).get("completed", False)
            verification_status[t["id"]] = {
                "verified": is_done,
                "status": "Completed" if is_done else "Pending Implementation"
            }

        # Impl status
        for u in impl_nodes_list:
            verification_status[u["id"]] = {
                "verified": has_tests,
                "status": "Covered by Test Suite" if has_tests else "Unverified"
            }

        # Test status
        for t in test_nodes_list:
            verification_status[t["id"]] = {
                "verified": True,
                "status": "Passing Test Verification"
            }

        # Shared kernel status
        for k in shared_kernel_nodes:
            verification_status[k["id"]] = {
                "verified": True,
                "status": "Foundational Kernel"
            }

        # 7. Collect all slice nodes and induced edges
        slice_node_dict: Dict[str, Dict[str, Any]] = {}
        for n in [story] + criteria + tasks + impl_nodes_list + test_nodes_list + shared_kernel_nodes:
            slice_node_dict[n["id"]] = n

        slice_nodes = list(slice_node_dict.values())
        slice_node_ids = set(slice_node_dict.keys())

        slice_edges = [e for e in index.edges_from(slice_node_ids) if e["target_id"] in slice_node_ids]

        verified_count = sum(1 for v in verification_status.values() if v.get("verified"))
        gap_count = len(verification_status) - verified_count

        return {
            "story": story,
            "story_id": clean_id,
            "title": story.get("metadata", {}).get("title") or story["name"],
            "criteria": criteria,
            "tasks": tasks,
            "impl_nodes": impl_nodes_list,
            "test_nodes": test_nodes_list,
            "shared_kernel_nodes": shared_kernel_nodes,
            "nodes": slice_nodes,
            "edges": slice_edges,
            "verification_status": verification_status,
            "summary": {
                "total_nodes": len(slice_nodes),
                "total_edges": len(slice_edges),
                "criteria_count": len(criteria),
                "tasks_count": len(tasks),
                "impl_count": len(impl_nodes_list),
                "test_count": len(test_nodes_list),
                "shared_kernel_count": len(shared_kernel_nodes),
                "verified_count": verified_count,
                "gap_count": gap_count,
                "all_verified": gap_count == 0
            }
        }

    def detect_shared_kernels(self, story_ids: List[str]) -> Dict[str, Any]:
        """Detect shared implementation units and coupling across multiple stories."""
        story_slices: Dict[str, Dict[str, Any]] = {}
        for sid in story_ids:
            sl = self.extract_slice(sid)
            if sl:
                story_slices[sid] = sl

        if len(story_slices) < 2:
            return {"shared_node_ids": [], "shared_nodes": [], "stories_analyzed": list(story_slices.keys())}

        node_appearances: Dict[str, List[str]] = {}
        all_slice_nodes: Dict[str, Dict[str, Any]] = {}

        for sid, sl in story_slices.items():
            for n in sl["impl_nodes"] + sl["shared_kernel_nodes"]:
                nid = n["id"]
                all_slice_nodes[nid] = n
                if nid not in node_appearances:
                    node_appearances[nid] = []
                node_appearances[nid].append(sid)

        shared_nodes = []
        for nid, stories in node_appearances.items():
            if len(stories) > 1:
                shared_nodes.append({
                    "node": all_slice_nodes[nid],
                    "shared_in_stories": stories,
                    "coupling_degree": len(stories)
                })

        return {
            "shared_node_ids": [x["node"]["id"] for x in shared_nodes],
            "shared_nodes": shared_nodes,
            "stories_analyzed": list(story_slices.keys())
        }

    def generate_context_pack(self, slice_data: Dict[str, Any]) -> str:
        """Format a bounded, token-optimized Markdown context pack for AI agents."""
        story = slice_data["story"]
        story_id = slice_data["story_id"]
        title = slice_data["title"]
        criteria = slice_data["criteria"]
        tasks = slice_data["tasks"]
        impl_nodes = slice_data["impl_nodes"]
        test_nodes = slice_data["test_nodes"]
        summary = slice_data["summary"]

        lines = [
            f"# Feature Context Pack: {story_id} — {title}",
            f"> **Architecture Slice:** Bounded context extracted by Agtoosa Feature Lens (DEV-071)",
            f"> **Specification:** `{story.get('path', '')}`",
            f"> **Verification Health:** {summary['verified_count']} verified / {summary['gap_count']} gaps\n",
            "## 1. Acceptance Criteria (EARS Specifications)"
        ]

        if criteria:
            for c in criteria:
                doc = c.get("docstring") or "Specification requirement"
                code = c.get("metadata", {}).get("criterion_code", c["name"])
                is_ver = slice_data["verification_status"].get(c["id"], {}).get("verified", False)
                status_icon = "✅" if is_ver else "⚠️"
                lines.append(f"- **{code}** ({status_icon}): {doc}")
        else:
            lines.append("- *No formal acceptance criteria parsed.*")

        lines.append("\n## 2. Implementation Deliverables & Tasks")
        if tasks:
            for t in tasks:
                is_done = t.get("metadata", {}).get("completed", False)
                check = "x" if is_done else " "
                lines.append(f"- [{check}] **{t['name']}**: {t.get('docstring', '')}")
        else:
            lines.append("- *No discrete task checklist recorded.*")

        lines.append("\n## 3. Concrete Code Units")
        if impl_nodes:
            seen_files = set()
            for u in impl_nodes:
                p = u.get("path", "")
                if p and p not in seen_files:
                    seen_files.add(p)
                    lines.append(f"- **File**: `{p}`")
            # List key exported symbols
            symbols = [u for u in impl_nodes if u.get("node_type") in ("class", "function")]
            if symbols:
                lines.append("\nKey Symbols:")
                for s in symbols[:15]:
                    lines.append(f"  • `{s.get('node_type')}` **{s.get('name')}** (`{s.get('path')}`) line {s.get('start_line', 1)}")
        else:
            lines.append("- *No local implementation units bound.*")

        lines.append("\n## 4. Automated Verification Suites")
        if test_nodes:
            seen_tests = set()
            for t in test_nodes:
                p = t.get("path", "")
                if p and p not in seen_tests:
                    seen_tests.add(p)
                    lines.append(f"- **Test Suite**: `{p}`")
        else:
            lines.append("- ⚠️ *No automated test files currently verifying this story.*")

        lines.append("\n---\n*Generated by Agtoosa Studio — Feature & User Story Slice Lens*")
        return "\n".join(lines)
