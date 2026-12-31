"""The Master-Plan at a glance, with what the project graph knows about each story (DEV-310).

``/ag-status`` and ``/ag next`` read this. ``overview`` reads ``docs/Master-Plan.md`` and the specs; the graph
facts come in as plain nodes and edges, so nothing here opens the graph. Everything is read-only.
"""

import re
from collections import defaultdict
from pathlib import Path
from typing import Any, Dict, List, Mapping, Optional, Sequence, Set

from agtoosa.core.story_ids import story_order
from agtoosa.workflow import next_router, plan_sync, release_plan
from agtoosa.workflow.scan_report import is_test_path

QUEUE_HEADING = re.compile(r"^##\s+Next Development Queue", re.IGNORECASE)
SECTION_HEADING = re.compile(r"^###\s+(Wave\s+\d+.*)$", re.IGNORECASE)
SHIPPED_ROW = re.compile(r"^\|\s*(DEV-\d+[a-z]?)\s*\|\s*([^|]+?)\s*\|\s*Shipped\s+(\d{4}-\d{2}-\d{2})", re.MULTILINE)
EPIC_TITLE = re.compile(r"^#\s+(?:Epic\s+)?(EPIC-\d+)[:\s—-]+(.+)$", re.MULTILINE)
CHECKBOX = re.compile(r"^\s*-\s+\[([ xX])\]", re.MULTILINE)
BUILD_COMMAND = "agtoosa graph build"
WEAK_PROVENANCE = ("unresolved", "ambiguous")  # name-only guesses are not callers
MAX_GAPS = 3
MAX_NAMES = 4
RECENT = 3


def _story_view(story: next_router.Story, links: Optional[Mapping[str, Mapping[str, Any]]]) -> Dict[str, Any]:
    done = len(story.tasks) - len(story.open_tasks)
    if story.old_plan:
        state = f"listed in the older plan layout: {story.old_plan['status']}"
        if story.old_plan["total"]:
            state += f", {story.old_plan['done']}/{story.old_plan['total']} tasks done"
    elif not story.has_spec:
        state = "needs a spec"
    elif story.backlogged:
        state = "parked"
    elif story.is_done and not story.open_tasks:
        state = "spec says done, still in the queue"
    elif not story.tasks or not story.criteria:
        state = "spec is incomplete"
    elif not story.open_tasks:
        state = "built, not shipped"
    else:
        state = "in progress" if story.in_progress else "not started"
    view = {"id": story.id, "title": story.title, "state": state, "tasks_done": done, "tasks": len(story.tasks), "wave": story.wave}
    if links is not None:
        view["graph"] = dict(links.get(story.id) or {"code": [], "tests": [], "unproven": [], "callers": 0})
    return view


def _waves(text: str, stories: Mapping[str, next_router.Story]) -> List[Dict[str, Any]]:
    """One entry per wave heading of the queue, with the open stories in its table."""
    out: List[Dict[str, Any]] = []
    in_queue = False
    for line in text.splitlines():
        if line.startswith("## "):
            in_queue = bool(QUEUE_HEADING.match(line))
        heading = SECTION_HEADING.match(line) if in_queue else None
        if heading:
            name = re.sub(r"\s*\((?:planned|delivered|active)[^)]*\)", "", heading.group(1), flags=re.IGNORECASE).strip()
            out.append({"part": name, "open": []})
            continue
        row = next_router.QUEUE_ROW.match(line) if in_queue and out else None
        if row and row.group(1) in stories:
            out[-1]["open"].append(row.group(1))
    for wave in out:
        finished = [s for s in wave["open"] if stories[s].is_done and not stories[s].open_tasks]
        count = len(wave["open"])
        wave["state"] = "nothing open" if not count else f"{count} open: {', '.join(wave['open'])}"
        if finished:
            wave["state"] += f" ({len(finished)} already done in the spec)"
    return out


def _epics(root: Path) -> List[Dict[str, Any]]:
    """Epics that still have something open."""
    out = []
    for path in sorted((root / "docs" / "specs").glob("epic-*.md")):
        text = path.read_text(encoding="utf-8", errors="replace")
        title = EPIC_TITLE.search(text)
        boxes = CHECKBOX.findall(text)
        left = boxes.count(" ")
        if title and left:
            out.append({"part": f"{title.group(1)} — {title.group(2).strip()}", "open": [],
                        "state": f"{left} of {len(boxes)} boxes open"})
    return out


def _releases(root: Path) -> List[Dict[str, Any]]:
    """The planned versions with their progress."""
    everything = release_plan.stories(root).values() if release_plan.planned(root) else []
    out = []
    for version in release_plan.planned(root):
        inside = [s for s in everything if s["target"] == version]
        out.append({"version": str(version), "done": sum(1 for s in inside if s["done"]), "stories": [s["id"] for s in inside]})
    return out


def overview(root: Path, links: Optional[Mapping[str, Mapping[str, Any]]] = None) -> Dict[str, Any]:
    """The plan as data. ``links`` is ``story_links`` output, or None when there is no graph."""
    root = Path(root)
    path = root / "docs" / "Master-Plan.md"
    stories = next_router.load_stories(root)
    text = path.read_text(encoding="utf-8", errors="replace") if path.is_file() else ""
    open_ones = {s.id: s for s in next_router.backlog(stories)}
    queued = sorted((s for s in stories.values() if s.queue_rank is not None), key=lambda s: s.queue_rank or 0)
    listed = queued + [s for s in open_ones.values() if s.queue_rank is None]
    shipped = {m.group(1): {"id": m.group(1), "title": m.group(2), "date": m.group(3)} for m in SHIPPED_ROW.finditer(text)}
    recent = sorted(shipped.values(), key=lambda s: (s["date"], story_order(s["id"])), reverse=True)[:RECENT]
    done = sum(1 for s in plan_sync.collect(root).values() if s["status"] == "done")
    return {"present": bool(text), "releases": _releases(root), "parts": _waves(text, stories) + _epics(root), "open": [_story_view(s, links) for s in listed],
            "delivered": done, "recent": recent, "graph": links is not None}


def story_links(nodes: Sequence[Mapping[str, Any]], edges: Sequence[Mapping[str, Any]]) -> Dict[str, Dict[str, Any]]:
    """Per story: the code its spec names, the tests tied to it, criteria no test cites, and files that call its code."""
    by_id = {str(n["id"]): n for n in nodes if not str(n["id"]).startswith("repo:")}
    code: Dict[str, Set[str]] = defaultdict(set)
    tests: Dict[str, Set[str]] = defaultdict(set)
    criteria: Dict[str, List[str]] = defaultdict(list)
    proven: Set[str] = set()
    callers: Dict[str, Set[str]] = defaultdict(set)
    for node_id, node in by_id.items():
        if node["node_type"] == "criterion":
            _, story, criterion = node_id.split(":", 2)
            criteria[story].append(criterion)
    for edge in edges:
        source, target = by_id.get(str(edge["source_id"])), by_id.get(str(edge["target_id"]))
        if source is None or target is None:
            continue
        kind, target_type = edge["edge_type"], target["node_type"]
        if kind in ("implements", "verifies") and target_type in ("story", "criterion"):
            story = str(target["id"]).split(":")[1]
            (tests if kind == "verifies" else code)[story].add(str(source["path"]))
            if target_type == "criterion":
                proven.add(str(target["id"]))
        elif kind == "calls" and edge.get("provenance") not in WEAK_PROVENANCE and source["path"] != target["path"]:
            if not is_test_path(str(source["path"])):
                callers[str(target["path"])].add(str(source["path"]))
    out = {}
    for story in {i.split(":", 1)[1] for i, n in by_id.items() if n["node_type"] == "story"}:
        reach = set().union(*(callers[p] for p in code[story])) - code[story] if code[story] else set()
        out[story] = {"code": sorted(code[story]), "tests": sorted(tests[story]), "callers": len(reach),
                      "unproven": sorted((c for c in criteria[story] if f"criterion:{story}:{c}" not in proven),
                                         key=lambda c: [int(n) for n in re.findall(r"\d+", c)])}
    return out


def untested_hot_code(nodes: Sequence[Mapping[str, Any]], edges: Sequence[Mapping[str, Any]],
                      limit: int = MAX_GAPS) -> List[Dict[str, Any]]:
    """Functions and classes used from the most other files while no test reaches them directly."""
    by_id = {str(n["id"]): n for n in nodes if not str(n["id"]).startswith("repo:")}
    used_in: Dict[str, Set[str]] = defaultdict(set)
    tested: Set[str] = set()
    for edge in edges:
        source, target = by_id.get(str(edge["source_id"])), by_id.get(str(edge["target_id"]))
        if source is None or target is None or target["node_type"] not in ("function", "class"):
            continue
        if edge["edge_type"] not in ("calls", "verifies", "references", "evidenced_by"):
            continue
        # A name-only match still counts as a possible test, so the list never blames code that may be covered.
        if is_test_path(str(source["path"])) or edge["edge_type"] in ("verifies", "evidenced_by"):
            tested.add(str(target["id"]))
        elif edge["edge_type"] == "calls" and edge.get("provenance") not in WEAK_PROVENANCE and source["path"] != target["path"]:
            used_in[str(target["id"])].add(str(source["path"]))
    ranked = sorted((-len(files), node_id) for node_id, files in used_in.items()
                    if node_id not in tested and len(files) > 1 and not is_test_path(str(by_id[node_id]["path"])))
    return [{"name": by_id[i]["name"], "path": by_id[i]["path"], "line": by_id[i].get("start_line"), "used_in": -count}
            for count, i in ranked[:limit]]


def _few(items: Sequence[str]) -> str:
    more = f" and {len(items) - MAX_NAMES} more" if len(items) > MAX_NAMES else ""
    return ", ".join(items[:MAX_NAMES]) + more


def graph_lines(links: Mapping[str, Any]) -> List[str]:
    """What the graph knows about one story, for the terminal."""
    if not links.get("code") and not links.get("tests"):
        return ["Graph: no code or test is linked yet; name the files in the spec's tasks."]
    reach = f" (called from {links['callers']} other file(s))" if links["code"] else ""
    lines = [f"Code: {_few(links['code']) or 'none named'}{reach}",
             f"Tests: {_few(links['tests']) or 'none linked'}"]
    if links.get("unproven"):
        lines.append(f"No test cites: {_few(links['unproven'])}")
    return lines


def render(view: Mapping[str, Any]) -> str:
    if not view["present"]:
        return "No docs/Master-Plan.md yet. Set the project up with /ag-plan, or run `agtoosa init`."
    lines = [f"Master-Plan: {len(view['open'])} open, {view['delivered']} delivered", "", "| Part of the plan | State |", "|---|---|"]
    lines += [f"| {p['part'].replace('|', '/')} | {p['state'].replace('|', '/')} |" for p in view["parts"]]
    if view["open"]:
        lines += ["", "Open stories:"]
    for story in view["open"]:
        tasks = f", {story['tasks_done']}/{story['tasks']} tasks" if story["tasks"] else ""
        lines.append(f"  {story['id']} {story['title']}: {story['state']}{tasks}")
        lines += [f"      {line}" for line in graph_lines(story["graph"])] if "graph" in story else []
    if view["releases"]:
        lines += ["", "Planned releases (details: agtoosa release):"]
        lines += [f"  {r['version']}: {r['done']} of {len(r['stories'])} stories done" for r in view["releases"]]
    if view["recent"]:
        lines += ["", "Last shipped: " + "; ".join(f"{s['id']} {s['title']} ({s['date']})" for s in view["recent"])]
    if not view["graph"]:
        lines += ["", f"No project graph yet, so linked code and tests are not shown. Run `{BUILD_COMMAND}`."]
    return "\n".join(lines)


def summary_line(view: Mapping[str, Any]) -> str:
    """One line for the first status screen."""
    if not view["present"]:
        return ""
    names = _few([s["id"] for s in view["open"]])
    return f"Master-Plan: {len(view['open'])} open{f' ({names})' if names else ''}, {view['delivered']} delivered. Full view: agtoosa status plan"
