"""One-phase lifecycle router behind ``agtoosa next`` (DEV-225).

Reads ``docs/specs/`` and the queue in ``docs/Master-Plan.md`` (no network, no tracker), decides
which story is active and which single phase it is in, and says what to run. The decision is a
pure function of the files and the graph metadata, so ``next dry`` is trivially side-effect free.

Phases: spec, build, review, fix, ship, graph, idle. Tributary phases fix, test and docs route
small work outside the main lifecycle.
A phase never chains into the next: ship is only offered after a review the graph recorded as
APPROVED, and a review that reported findings routes to ``fix``.
"""

import re
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Dict, List, Optional

from agtoosa.core.model import NodeType
from agtoosa.parser.doc_parser import MarkdownDocParser

BACKLOG_PREFIXES = ("backlog", "parked", "deferred")
DONE_PREFIXES = ("done", "completed", "complete", "implemented", "shipped", "delivered")
TRIBUTARIES = ("fix", "test", "docs")
TRIBUTARY_REASONS = {
    "fix": "Fix tributary: use `agtoosa build --expedite` for the active story or `agtoosa spec quick` for a new small fix.",
    "test": "Test tributary: map and run acceptance checks with `agtoosa qa plan` and `agtoosa qa run`.",
    "docs": "Docs tributary: update the changelog and retrospective with `agtoosa ship retro`.",
}
QUEUE_HEADING = re.compile(r"^##\s+Next Development Queue", re.IGNORECASE)
WAVE_HEADING = re.compile(r"^###\s+Wave\s+(\d+)", re.IGNORECASE)
QUEUE_ROW = re.compile(r"^\|\s*\d+\s*\|\s*\**((?:DEV|EPIC)-\d+)\**\s*\|\s*([^|]+?)\s*\|")


@dataclass
class Story:
    id: str
    title: str
    status: str = ""
    path: str = ""
    criteria: int = 0
    tasks: List[Dict[str, Any]] = field(default_factory=list)
    wave: Optional[int] = None
    queue_rank: Optional[int] = None
    has_spec: bool = True

    @property
    def done_status(self) -> bool:
        status = self.status.strip().lower().lstrip("✅✔ ").strip()
        return status.startswith(DONE_PREFIXES)

    @property
    def backlogged(self) -> bool:
        """Parked on purpose (for example owner-gated): never picked automatically."""
        return self.status.strip().lower().startswith(BACKLOG_PREFIXES)

    @property
    def open_tasks(self) -> List[Dict[str, Any]]:
        return [t for t in self.tasks if not t["completed"]]

    @property
    def in_progress(self) -> bool:
        return bool(self.tasks) and 0 < len(self.open_tasks) < len(self.tasks)


@dataclass
class Decision:
    phase: str
    reason: str
    story: Optional[Story] = None
    command: Optional[List[str]] = None  # AgToosa argv to run, or None when the work is the agent's

    def banner(self) -> str:
        who = f"{self.story.id} {self.story.title}" if self.story else "no active story"
        cmd = f"  →  agtoosa {' '.join(self.command)}" if self.command else ""
        return f"▶ {self.phase.upper()} · {who}\n  {self.reason}{cmd}"

    def to_dict(self) -> Dict[str, Any]:
        return {
            "phase": self.phase,
            "story": self.story.id if self.story else None,
            "title": self.story.title if self.story else None,
            "reason": self.reason,
            "command": ["agtoosa"] + self.command if self.command else None,
        }


def load_stories(workspace_root: Path) -> Dict[str, Story]:
    stories: Dict[str, Story] = {}
    specs_dir = workspace_root / "docs" / "specs"
    parser = MarkdownDocParser()
    if specs_dir.is_dir():
        for path in sorted(specs_dir.glob("*.md")):
            nodes, _ = parser.parse(path, workspace_root)
            story_node = next((n for n in nodes if n.node_type == NodeType.STORY), None)
            if not story_node or not story_node.metadata.get("story_id", story_node.id).startswith("DEV-"):
                continue  # epics and ADRs are not routable work
            sid = story_node.metadata.get("story_id") or story_node.id.replace("story:", "")
            stories[sid] = Story(
                id=sid,
                title=story_node.metadata.get("title") or story_node.name,
                status=str(story_node.metadata.get("status") or ""),
                path=story_node.path or "",
                criteria=sum(1 for n in nodes if n.node_type == NodeType.CRITERION),
                tasks=[
                    {"name": n.name, "completed": bool(n.metadata.get("completed", False))}
                    for n in nodes if n.node_type == NodeType.TASK
                ],
            )
    _apply_queue(workspace_root, stories)
    return stories


def _apply_queue(workspace_root: Path, stories: Dict[str, Story]) -> None:
    plan = workspace_root / "docs" / "Master-Plan.md"
    if not plan.exists():
        return
    in_queue = False
    wave: Optional[int] = None
    rank = 0
    for line in plan.read_text(encoding="utf-8", errors="replace").splitlines():
        if line.startswith("## "):
            in_queue = bool(QUEUE_HEADING.match(line))
            continue
        if not in_queue:
            continue
        w = WAVE_HEADING.match(line)
        if w:
            wave = int(w.group(1))
            continue
        row = QUEUE_ROW.match(line)
        if not row or not row.group(1).startswith("DEV-"):
            continue
        rank += 1
        sid, title = row.group(1), row.group(2).strip()
        story = stories.get(sid)
        if story is None:
            # In the queue but tracker-only: the spec has not been written yet.
            story = stories[sid] = Story(id=sid, title=title, has_spec=False)
        story.wave = wave
        story.queue_rank = rank


def _sort_key(story: Story):
    in_prog = 0 if story.in_progress else 1
    queued = 0 if story.queue_rank is not None else 1
    return (in_prog, queued, story.queue_rank or 0, _number(story.id))


def _number(story_id: str) -> int:
    m = re.search(r"(\d+)$", story_id)
    return int(m.group(1)) if m else 0


def backlog(stories: Dict[str, Story]) -> List[Story]:
    open_stories = [s for s in stories.values()
                    if not s.backlogged and (not s.done_status or s.open_tasks)]
    return sorted(open_stories, key=_sort_key)


def _review_state(store: Any) -> Dict[str, Any]:
    if store is None:
        return {}
    try:
        verdict = store.get_metadata("last_review_verdict")
        findings = store.get_metadata("last_review_findings_count")
    except Exception:
        return {}
    return {"verdict": verdict, "findings": int(findings) if findings and findings.isdigit() else None}


def decide(workspace_root: Path, store: Any = None, story_id: Optional[str] = None,
           tributary: Optional[str] = None) -> Decision:
    """Pick the active story and the one phase it needs next."""
    stories = load_stories(workspace_root)
    if story_id:
        story = stories.get(story_id)
        if story is None:
            return Decision("idle", f"Story '{story_id}' not found in docs/specs or the Master-Plan queue.")
    else:
        candidates = backlog(stories)
        if not candidates:
            return Decision("idle", "No open stories. Everything in docs/specs is recorded as done.")
        story = candidates[0]

    if tributary in TRIBUTARIES:
        return Decision(tributary, TRIBUTARY_REASONS[tributary], story)

    if not story.has_spec:
        return Decision("spec", "Queued but tracker-only: write its spec "
                        f"(docs/specs/spec-{story.id}-<slug>.md) with acceptance criteria and tasks.", story)
    if story.criteria == 0:
        return Decision("spec", "The spec has no acceptance criteria (`- **AC-1**: ...`). Add them first.", story)
    if story.open_tasks:
        nxt = story.open_tasks[0]["name"]
        left = len(story.open_tasks)
        return Decision("build", f"{left} task(s) open. Next: {nxt}. Tick it in {story.path} when it lands.", story)
    if not story.tasks:
        return Decision("spec", "The spec has no tasks (`- [ ] **Task 1.1**: ...`). Add them so progress is trackable.", story)

    if store is None:
        return Decision("graph", "All tasks are done but there is no knowledge graph yet. Index first.", story,
                        ["graph", "build"])
    review = _review_state(store)
    verdict = review.get("verdict")
    if not verdict:
        return Decision("review", "All tasks are done and no review has been recorded.", story, ["review"])
    if verdict != "APPROVED":
        count = review.get("findings")
        detail = f"{count} finding(s)" if count is not None else "findings"
        return Decision(
            "fix",
            f"The last review verdict was {verdict} with {detail}. Fix them, then rerun `agtoosa review`. "
            "Shipping stays blocked until a review is APPROVED.",
            story,
        )
    return Decision("ship", "All tasks are done and the last review was APPROVED.", story, ["ship", story.id])
