"""Lifecycle State Machine: Review validation and mathematical proof verification."""

import subprocess
from pathlib import Path
from typing import Any, Dict, List, Tuple

from agtoosa.graph.store import GraphStore
from agtoosa.graph.query import resolve_node
from agtoosa.parser.resolver import resolve_node_candidates, ResolutionStatus


def evidence_ledger(story_id: str) -> str:
    return f".agtoosa/evidence/{story_id}.jsonl"


class LifecycleEngine:
    """Enforces graph invariants for Spec -> Build -> Review -> Ship transitions."""

    def __init__(self, store: GraphStore, workspace_root: Path):
        self.store = store
        self.workspace_root = workspace_root

    def get_git_modified_files(self) -> List[str]:
        """Detect modified or untracked files from git status."""
        try:
            res = subprocess.run(
                ["git", "status", "--porcelain"],
                cwd=self.workspace_root,
                capture_output=True,
                text=True, encoding="utf-8", errors="replace",
                check=True
            )
            files = []
            for line in res.stdout.splitlines():
                if line.strip():
                    parts = line.strip().split()
                    if len(parts) >= 2:
                        files.append(parts[-1])
            return files
        except (subprocess.SubprocessError, FileNotFoundError):
            return []

    def review(self) -> Dict[str, Any]:
        """Review working tree against graph invariants."""
        modified_files = self.get_git_modified_files()
        
        findings = []
        unlinked_files = []
        affected_stories = set()

        for fpath in modified_files:
            file_node = self.store.get_node(f"file:{fpath}")
            if not file_node:
                unlinked_files.append(fpath)
                findings.append({
                    "severity": "WARNING",
                    "message": f"File '{fpath}' is not yet indexed in knowledge graph."
                })
                continue

            # Find stories linked to this file
            neighbors = self.store.get_neighbors(file_node["id"], direction="in")
            for n in neighbors:
                if n["node_type"] == "story":
                    affected_stories.add(n["name"])

        verdict = "APPROVED"
        if unlinked_files:
            verdict = "WARNING"

        return {
            "verdict": verdict,
            "modified_files": modified_files,
            "unlinked_files": unlinked_files,
            "affected_stories": sorted(list(affected_stories)),
            "findings": findings
        }

    def verify_ship_proof(self, story_id_or_name: str, require_evidence: bool = False) -> Tuple[bool, List[str]]:
        """Verify the proof subgraph: Story -> criteria defined, every task complete.

        A story must have tasks, or a spec status that records it as done; a planned story with no
        tasks cannot ship (Ag2sa finding 1).

        Shipping is an action, so the story must resolve to exactly one node: an ambiguous name
        is reported with its candidates instead of silently picking the first (Ag2sa finding 4).
        With ``require_evidence`` the story must also reach a test or evidence edge
        (``verifies`` or ``evidenced_by``) through its criteria or tasks (Ag2sa finding 1).
        """
        resolution = resolve_node_candidates(self.store, story_id_or_name)
        if resolution.status != ResolutionStatus.RESOLVED or not resolution.selected_id:
            if resolution.candidates:
                names = ", ".join(c.node_id for c in resolution.candidates[:5])
                return False, [f"Story '{story_id_or_name}' is ambiguous; use an exact id. Candidates: {names}"]
            return False, [f"Story '{story_id_or_name}' not found in knowledge graph."]
        story_node = self.store.get_node(resolution.selected_id)
        if not story_node:
            return False, [f"Story '{story_id_or_name}' not found in knowledge graph."]

        reasons = []
        neighbors = self.store.get_neighbors(story_node["id"], direction="out")

        criteria = [n for n in neighbors if n["node_type"] == "criterion"]
        tasks = [n for n in neighbors if n["node_type"] == "task"]

        if not criteria:
            reasons.append(f"Story '{story_node['name']}' has no defined Acceptance Criteria.")

        if not tasks and not self._recorded_done(story_node):
            reasons.append(
                f"Story '{story_node['name']}' has no tasks and its recorded status is not done, "
                "so nothing was built or tracked."
            )

        incomplete_tasks = [t for t in tasks if not t.get("metadata", {}).get("completed", False)]
        if incomplete_tasks:
            task_names = ", ".join(t["name"] for t in incomplete_tasks[:3])
            reasons.append(f"{len(incomplete_tasks)} incomplete task(s): {task_names}")

        story_id = (story_node.get("metadata") or {}).get("story_id")
        if require_evidence and story_id:
            from agtoosa.core import evidence
            reasons.extend(f"Evidence: {r}" for r in evidence.guard_completion(self.workspace_root, story_id)
                           if "no spec found" not in r)

        if require_evidence and not self._has_evidence(criteria + tasks) and not (story_id and (self.workspace_root / evidence_ledger(story_id)).is_file()):
            reasons.append(
                f"Story '{story_node['name']}' has no test or evidence linked "
                "(no 'verifies' or 'evidenced_by' edge on its criteria or tasks)."
            )

        can_ship = len(reasons) == 0
        return can_ship, reasons

    @staticmethod
    def _recorded_done(story_node: Dict[str, Any]) -> bool:
        """A story with no task list may ship only when its spec records an explicit done status."""
        status = str(story_node.get("metadata", {}).get("status", "")).strip().lower()
        status = status.lstrip("✅✔ ").strip()
        return status.startswith(("done", "completed", "complete", "implemented", "shipped", "delivered"))

    def _has_evidence(self, nodes: List[Dict[str, Any]]) -> bool:
        """True when any node has an incoming or outgoing verifies/evidenced_by edge."""
        for node in nodes:
            for n in self.store.get_neighbors(node["id"], direction="both"):
                if n.get("edge_type") in ("verifies", "evidenced_by"):
                    return True
        return False
