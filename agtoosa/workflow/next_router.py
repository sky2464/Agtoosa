"""One-phase lifecycle router behind ``agtoosa next`` (DEV-225).

Reads ``docs/specs/`` and the queue in ``docs/Master-Plan.md`` (no network, no tracker), decides
which story is active and which single phase it is in, and says what to run. The decision is a
pure function of the files and the graph metadata, so ``next dry`` is trivially side-effect free.

Phases: spec, build, review, fix, ship, graph, idle. Tributary phases fix, test and docs route
small work outside the main lifecycle.
A phase never chains into the next: ship is only offered after an APPROVED review of the
current code, a review that reported findings routes to ``fix``, and an outdated one to ``review``.
"""

import json
from agtoosa.core import criteria as criterion_reader
import re
import shlex
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Dict, List, Optional, Set

from agtoosa.core.model import NodeType
from agtoosa.core.story_ids import story_number as _number  # noqa: F401  kept for callers of the old name
from agtoosa.core.story_ids import story_order
from agtoosa.parser.doc_parser import MarkdownDocParser
from agtoosa.workflow import release_plan, review_record, work_packages
from agtoosa.workflow.old_plan import has_old_layout, old_plan_rows
from agtoosa.workflow.spec_drift import spec_status_approved

BACKLOG_PREFIXES = ("backlog", "parked", "deferred")
DONE_PREFIXES = ("done", "completed", "complete", "implemented", "shipped", "delivered")
LEADING_MARKS = re.compile(r"^[\W_]+")  # status emoji and Markdown emphasis
# Which slash command takes each phase; reviewing and indexing are steps inside /ag-build.
SKILLS = {"spec": "/ag-plan", "build": "/ag-build", "review": "/ag-build", "fix": "/ag-build", "test": "/ag-build",
          "graph": "/ag-build", "ship": "/ag-ship", "docs": "/ag-ship", "idle": "/ag-plan"}
TRIBUTARIES = ("fix", "test", "docs")
TRIBUTARY_REASONS = {
    "fix": "Fix tributary: use `agtoosa build --expedite` for the active story or `agtoosa spec quick` for a new small fix.",
    "test": "Test tributary: map and run acceptance checks with `agtoosa qa plan` and `agtoosa qa run`.",
    "docs": "Docs tributary: update the changelog and retrospective with `agtoosa ship retro`.",
}
PLAN_FILES = ("docs/Master-Plan.md", "docs/plan/plan.json")
QUEUE_HEADING = re.compile(r"^##\s+Next Development Queue", re.IGNORECASE)
WAVE_HEADING = re.compile(r"^###\s+Wave\s+(\d+)", re.IGNORECASE)
QUEUE_ROW = re.compile(r"^\|\s*\d+\s*\|\s*\**((?:DEV|EPIC)-\d+[a-z]?)\**\s*\|\s*([^|]+?)\s*\|")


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
    depends_on: List[str] = field(default_factory=list)
    plan_status: str = ""
    parallel: str = ""  # the plan's Parallel cell: safe, "serial: <reason>" or n/a; empty when it has no such column
    old_plan: Optional[Dict[str, Any]] = None  # its row, when only a pre-graph Master-Plan lists it

    @property
    def done_status(self) -> bool:
        return LEADING_MARKS.sub("", self.status.lower()).startswith(DONE_PREFIXES)

    @property
    def is_done(self) -> bool:
        return self.done_status or self.plan_status.strip().lower() == "done"

    @property
    def backlogged(self) -> bool:
        """Parked on purpose (for example owner-gated): never picked automatically."""
        return LEADING_MARKS.sub("", self.status.lower()).startswith(BACKLOG_PREFIXES)

    @property
    def open_tasks(self) -> List[Dict[str, Any]]:
        return [t for t in self.tasks if not t["completed"]]

    @property
    def in_progress(self) -> bool:
        if self.old_plan:
            return 0 < self.old_plan["done"] < self.old_plan["total"]
        return bool(self.tasks) and 0 < len(self.open_tasks) < len(self.tasks)


@dataclass
class Decision:
    phase: str
    reason: str
    story: Optional[Story] = None
    command: Optional[List[str]] = None  # AgToosa argv to run, or None when the work is the agent's
    skill: Optional[str] = None  # slash command for this step when the phase alone does not decide it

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
            "skill": self.skill or SKILLS.get(self.phase),
        }


def hint_line(decision: Dict[str, Any]) -> str:
    """The next command and why, on one line (DEV-337). Takes ``Decision.to_dict()``."""
    command = shlex.join(decision["command"]) if decision.get("command") else decision.get("skill") or "agtoosa next pick"
    who = f"{decision['story']}: " if decision.get("story") else ""
    return " ".join(f"{command}  # {who}{decision.get('reason') or ''}".split()).rstrip(" #")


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
    for row in old_plan_rows(workspace_root):
        if row["id"] not in stories:
            stories[row["id"]] = Story(id=row["id"], title=row["title"], status=row["status"], has_spec=False, old_plan=row)
    _apply_dependencies(workspace_root, stories)
    return stories


def _apply_dependencies(workspace_root: Path, stories: Dict[str, Story]) -> None:
    """Load dependencies from docs/plan/plan.json, falling back to the spec dependency sections."""
    plan_path = workspace_root / "docs" / "plan" / "plan.json"
    if plan_path.is_file():
        try:
            data = json.loads(plan_path.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            data = None
        if isinstance(data, dict) and isinstance(data.get("stories"), dict):
            for sid, story in stories.items():
                entry = data["stories"].get(sid)
                if not isinstance(entry, dict):
                    continue
                deps = entry.get("depends_on")
                if isinstance(deps, list):
                    story.depends_on = [d for d in deps if isinstance(d, str) and d != sid]
                status = entry.get("status")
                if isinstance(status, str):
                    story.plan_status = status
            return
    try:
        from agtoosa.workflow import plan_sync
    except Exception:
        return
    specs_dir = workspace_root / "docs" / "specs"
    if not specs_dir.is_dir():
        return
    for path in sorted(specs_dir.glob("spec-DEV-*.md")):
        parsed = plan_sync.parse_spec(path)
        if not parsed or parsed["id"] not in stories:
            continue
        stories[parsed["id"]].depends_on = [d for d in parsed["depends_on"] if d != parsed["id"]]


def _apply_queue(workspace_root: Path, stories: Dict[str, Story]) -> None:
    plan = workspace_root / "docs" / "Master-Plan.md"
    if not plan.exists():
        return
    in_queue = False
    wave: Optional[int] = None
    rank = 0
    column: Optional[int] = None
    for line in plan.read_text(encoding="utf-8", errors="replace").splitlines():
        if line.startswith("## "):
            in_queue = bool(QUEUE_HEADING.match(line))
            continue
        if not in_queue:
            continue
        w = WAVE_HEADING.match(line)
        if w:
            wave, column = int(w.group(1)), None
            continue
        cells = [c.strip() for c in line.strip().strip("|").split("|")]
        if line.startswith("|") and "Story" in cells:
            column = cells.index("Parallel") if "Parallel" in cells else None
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
        story.parallel = cells[column] if column is not None and column < len(cells) else ""


def _claimed_files(workspace_root: Path, story: Story) -> List[str]:
    """What a story will change: the files of its work packages, or else the paths its tasks name."""
    from agtoosa.workflow import spec_drift, spec_model
    packages = spec_model.read(workspace_root, story.id)["packages"]
    if packages:
        return sorted({f for p in packages for f in p["files"]})
    text = (workspace_root / story.path).read_text(encoding="utf-8", errors="replace")
    # The plan is only ever written on the main tree, so naming it does not put two stories in each other's way.
    return [f for f in spec_drift.owner_patterns(text) if f not in PLAN_FILES]


def run_together(workspace_root: Path, stories: Dict[str, Story], graph: Optional[tuple] = None) -> List[str]:
    """Ready stories that can be built at the same time, in queue order; empty when fewer than two can (DEV-340).

    They name their files, share none, depend on nothing open and are not coupled in the graph. Without a graph the
    answer is empty, because a coupling could not be ruled out.
    """
    if graph is None:
        return []
    candidates = backlog(stories)
    open_ids = {s.id for s in candidates}
    units = []
    for story in candidates:
        if story.has_spec and not any(d in open_ids for d in story.depends_on):
            files = _claimed_files(workspace_root, story)
            if files:
                units.append({"id": story.id, "files": files, "depends": []})
    apart = {frozenset(i["packages"]) for i in work_packages.parallel_issues(units, *graph)}
    chosen: List[Dict[str, Any]] = []
    for unit in units:
        if not any(frozenset((unit["id"], c["id"])) in apart
                   or any(work_packages.overlap(a, b) for a in unit["files"] for b in c["files"]) for c in chosen):
            chosen.append(unit)
    return [c["id"] for c in chosen] if len(chosen) > 1 else []


def _sort_key(story: Story):
    in_prog = 0 if story.in_progress else 1
    queued = 0 if story.queue_rank is not None else 1
    return (in_prog, queued, story.queue_rank or 0, story_order(story.id))


def backlog(stories: Dict[str, Story]) -> List[Story]:
    open_stories = [s for s in stories.values()
                    if not s.backlogged and (not s.is_done or s.open_tasks)]
    return sorted(open_stories, key=_sort_key)


def _planned_only(workspace_root: Path, stories: Dict[str, Story]) -> List[Story]:
    """Open stories that only ``docs/plan/plan.json`` lists: planned, with no spec and no queue row."""
    try:
        data = json.loads((workspace_root / "docs" / "plan" / "plan.json").read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return []
    entries = data.get("stories") if isinstance(data, dict) else None
    found = []
    for sid, entry in (entries.items() if isinstance(entries, dict) else ()):
        if sid in stories or not sid.startswith("DEV-") or not isinstance(entry, dict):
            continue
        story = Story(id=sid, title=str(entry.get("title") or ""), has_spec=False, plan_status=str(entry.get("status") or ""))
        story.depends_on = [d for d in entry.get("depends_on") or [] if isinstance(d, str) and d != sid]
        if not story.is_done:
            found.append(story)
    return sorted(found, key=lambda s: story_order(s.id))


def open_work(workspace_root: Path, stories: Optional[Dict[str, Story]] = None) -> List[Story]:
    """Every open story in the order to take them, including planned ones without a spec (DEV-426).

    Studio's Home and Plan both show this list, so they cannot disagree about what is left.
    """
    stories = load_stories(workspace_root) if stories is None else stories
    left = backlog(stories) + _planned_only(workspace_root, stories)
    ordered: List[Story] = []
    while left:
        waiting = {s.id for s in left}
        # A story comes after the open ones it depends on. In a dependency cycle the queue order decides.
        ready = next((s for s in left if not waiting.intersection(s.depends_on)), left[0])
        ordered.append(ready)
        left.remove(ready)
    return ordered


def finished_in_queue(stories: Dict[str, Story]) -> List[Story]:
    """Stories the plan still queues although their spec is done: they need shipping or a new place in the plan."""
    left = [s for s in stories.values() if s.queue_rank is not None and s.has_spec and s.done_status and not s.open_tasks]
    return sorted(left, key=_sort_key)


def dependency_cycles(stories: Dict[str, Story], open_ids: Optional[Set[str]] = None) -> List[List[str]]:
    """Cycles in the open dependency graph, each as a path of story ids."""
    open_ids = set(open_ids if open_ids is not None else stories)
    deps = {}
    for sid in open_ids:
        if sid in stories:
            deps[sid] = [d for d in stories[sid].depends_on if d in open_ids]
    state: Dict[str, int] = {}
    stack: List[str] = []
    cycles: List[List[str]] = []
    seen: Set[tuple] = set()

    def visit(sid: str) -> None:
        state[sid] = 1
        stack.append(sid)
        for dep in sorted(deps.get(sid, [])):
            if state.get(dep, 0) == 0:
                visit(dep)
            elif state.get(dep) == 1:
                cycle = stack[stack.index(dep):] + [dep]
                key = tuple(sorted(set(cycle[:-1])))
                if key not in seen:
                    seen.add(key)
                    cycles.append(cycle)
        stack.pop()
        state[sid] = 2

    for sid in sorted(open_ids):
        if state.get(sid, 0) == 0:
            visit(sid)
    return cycles


def _select_story(stories: Dict[str, Story], candidates: List[Story]) -> tuple:
    """Pick within the owner's wave order; inside one wave prefer the longest dependent chain.

    Returns ``(story, note)`` where note explains chain choice or a dependency cycle fallback.
    """
    open_ids = {s.id for s in candidates}
    cycles = dependency_cycles(stories, open_ids)
    if cycles:
        shown = "; ".join(" -> ".join(c) for c in cycles[:3])
        return candidates[0], f"Dependency cycle: {shown}; using queue order."
    in_progress = [s for s in candidates if s.in_progress]
    if in_progress:
        return in_progress[0], ""
    ready = [s for s in candidates if all(d not in open_ids for d in s.depends_on)]
    pool = ready or candidates
    dependents: Dict[str, List[str]] = {sid: [] for sid in open_ids}
    for sid in sorted(open_ids):
        for dep in stories[sid].depends_on:
            if dep in open_ids:
                dependents[dep].append(sid)
    for sid in dependents:
        dependents[sid].sort(key=lambda x: (_sort_key(stories[x]), story_order(x)))
    memo: Dict[str, List[str]] = {}

    def longest(sid: str) -> List[str]:
        if sid in memo:
            return memo[sid]
        best = [sid]
        for child in dependents.get(sid, []):
            path = [sid] + longest(child)
            if len(path) > len(best):
                best = path
        memo[sid] = best
        return best

    groups: Dict[Optional[int], List[Story]] = {}
    for story in pool:
        groups.setdefault(story.wave, []).append(story)
    ordered = sorted(groups.items(), key=lambda item: min(_sort_key(s) for s in item[1]))
    group = ordered[0][1]
    best_story, best_chain = None, []
    for story in group:
        chain = longest(story.id)
        if best_story is None or len(chain) > len(best_chain):
            best_story, best_chain = story, chain
    if best_story is None:
        best_story = candidates[0]
    note = (f"Ready with the longest remaining dependent chain ({len(best_chain)} "
            f"{'story' if len(best_chain) == 1 else 'stories'}): {' -> '.join(best_chain)}.")
    return best_story, note


def decide(workspace_root: Path, store: Any = None, story_id: Optional[str] = None,
           tributary: Optional[str] = None) -> Decision:
    """Pick the active story and the one phase it needs next."""
    stories = load_stories(workspace_root)
    note = ""
    if story_id:
        story = stories.get(story_id)
        if story is None:
            return Decision("idle", f"Story '{story_id}' not found in docs/specs or the Master-Plan queue.")
    else:
        candidates = backlog(stories)
        version = None if any(s.in_progress for s in candidates) else release_plan.finished_version(workspace_root)
        if version:
            return Decision("ship", f"Every story planned for {version} is finished. See what is left before releasing it.",
                            command=["ship", version, "--readiness"])
        if not stories:
            return Decision("idle", 'No stories yet. Describe the first change: agtoosa spec new "My first change"')
        finished = finished_in_queue(stories) if not candidates else []
        if finished:
            first, others = finished[0], [s.id for s in finished[1:]]
            also = f" Also waiting: {', '.join(others)}." if others else ""
            return Decision("ship", f"Its spec says done, but docs/Master-Plan.md still queues it. See what blocks shipping it.{also}",
                            first, ["ship", first.id, "--readiness"])
        candidates = candidates or _planned_only(workspace_root, stories)[:1]
        if not candidates:
            return Decision("idle", "No open stories. Everything in docs/specs is recorded as done.")
        stories.update({s.id: s for s in candidates})
        story, note = _select_story(stories, candidates)

    def decision(phase: str, reason: str, command: Optional[List[str]] = None) -> Decision:
        return Decision(phase, f"{note} {reason}".strip() if note else reason, story, command)

    if tributary in TRIBUTARIES:
        return decision(tributary, TRIBUTARY_REASONS[tributary])

    if story.old_plan:
        row = story.old_plan
        progress = f", {row['done']}/{row['total']} tasks done" if row["total"] else ""
        move = (" Finish it there, or run `agtoosa migrate legacy` to preview moving the project to the current layout."
                if has_old_layout(workspace_root) else " Finish it there.")
        return decision("build", f"Listed under {row['section']} in the older Master-Plan layout: {row['status']}{progress}.{move}")
    if not story.has_spec:
        if story.queue_rank is None:
            return Decision("spec", "Planned, but it has no spec yet. Write its spec first, or close it in the plan.", story)
        return decision("spec", "Queued but tracker-only: write its spec "
                        f"(docs/specs/spec-{story.id}-<slug>.md) with acceptance criteria and tasks.")
    if story.path and (workspace_root / story.path).is_file():
        issues = criterion_reader.parse((workspace_root / story.path).read_text(encoding="utf-8"))[1]
        if issues:
            return decision("spec", "Check the existing criteria format: " + "; ".join(issues))
    if story.criteria == 0:
        return decision("spec", "The spec has no acceptance criteria (`- **AC-1**: ...`). Add them first.")
    if story.open_tasks:
        nxt = story.open_tasks[0]["name"]
        left = len(story.open_tasks)
        step = decision("build", f"{left} task(s) open. Next: {nxt}. Tick it in {story.path} when it lands.")
        if not spec_status_approved(story.status):
            step.reason += f" The spec is not marked ready yet: `agtoosa spec approve {story.id}` checks it and does that first."
            step.skill = "/ag-plan"
        return step
    if not story.tasks:
        return decision("spec", "The spec has no tasks (`- [ ] **Task 1.1**: ...`). Add them so progress is trackable.")

    if store is None:
        return decision("graph", "All tasks are done but there is no knowledge graph yet. Index first.",
                        ["graph", "build"])
    review = review_record.review_state(store, workspace_root)
    state = review["state"]
    if state == "missing":
        return decision("review", "All tasks are done and no review has been recorded.", ["review"])
    if state == "outdated":
        return decision("review", "All tasks are done, but the code changed after the last review. Review it again.", ["review"])
    if state == "unknown":
        return decision("review", "All tasks are done, but the last review cannot be checked against the current code. "
                        "Review it again.", ["review"])
    if state != "passed":
        count = review["findings"]
        detail = f"{count} finding(s)" if count is not None else "findings"
        return decision(
            "fix",
            f"The last review verdict was {review['verdict']} with {detail}. Fix them, then rerun `agtoosa review`. "
            "Shipping stays blocked until a review is APPROVED.",
        )
    return decision("ship", "All tasks are done and the last review was APPROVED.", ["ship", story.id])
