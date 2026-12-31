"""Maintain the plan from the specs and the Master-Plan (DEV-288 AC-1).

Documents stay the source of truth. Sync fills the generated ``docs/plan/plan.json`` from
``docs/specs`` and ``docs/Master-Plan.md``, records whether each synced field came from the
documents or a person, and leaves every person-set value untouched. A second run with no
document changes writes nothing.
"""

from __future__ import annotations

import copy
import datetime
import json
import re
import sys
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

from agtoosa.core import untrusted
from agtoosa.core.story_ids import canonical
from agtoosa.parser.doc_parser import MarkdownDocParser
from agtoosa.workflow import planning as pl

SYNC_FIELDS = ("title", "status", "depends_on")
LOG = Path(".agtoosa") / "plan-sync.log.jsonl"
STORY_ID = re.compile(r"\bDEV-(\d+)[a-z]?\b")
STORY_CELL = re.compile(r"^\**\s*(DEV-\d+[a-z]?)\s*\**$", re.IGNORECASE)
SPEC_FILE = re.compile(r"^spec-(DEV-\d+[a-z]?)(?:-.*)?\.md$", re.IGNORECASE)
HEADING_TITLE = MarkdownDocParser.STORY_HEADER_REGEX
STATUS_LINE = re.compile(r"^(?:>|[-*]\s)?\s*\*\*Status:\*\*\s*([^\n]*)$", re.MULTILINE | re.IGNORECASE)
STATUS_HEADING = re.compile(r"^##\s+Status\s*\n+\s*(?:[-*>]\s*)?(?:\*\*Status:\*\*\s*)?([^\n]+)", re.MULTILINE | re.IGNORECASE)
META_DEPENDENCIES = re.compile(r"\*\*Dependencies:\*\*\s*([^\n]+)", re.IGNORECASE)
DEPENDENCIES_SECTION = re.compile(
    r"^##\s+(?:\d+\.\s*)?Dependencies\b[^\n]*\n(.*?)(?=^##\s+|\Z)",
    re.MULTILINE | re.DOTALL | re.IGNORECASE,
)
EVIDENCE_SECTION = re.compile(
    r"^##\s+(?:\d+\.\s*)?Evidence\b[^\n]*\n(.*?)(?=^##\s+|\Z)",
    re.MULTILINE | re.DOTALL | re.IGNORECASE,
)
TABLE_SEPARATOR = re.compile(r"^\|[\s:|-]+\|\s*$")
NONE_WORDS = ("none", "no dependencies", "nothing", "n/a")
CLAUSE_END = re.compile(r"[;.]\s+")
# Stories named after these words need this one, or are only mentioned (DEV-310).
POINTS_AWAY = re.compile(
    r"\b(?:feeds?|gates|blocks|unblocks|enables|shows|supersedes|replaces|independent of|"
    r"(?:consumed|required|needed|used) by|related to)\b.*", re.IGNORECASE)
# A clause with one of these says that the stories it names use this one, or are not needed.
NOT_A_DEPENDENCY = re.compile(r"\b(?:consumes?|uses|links? from|not (?:required|needed))\b", re.IGNORECASE)
EVIDENCE_DATE = re.compile(r"^\s*[-*]\s*(\d{4}-\d{2}-\d{2})\b", re.MULTILINE)


def _extract_ids(text: str) -> List[str]:
    """Story ids mentioned in text, expanding ranges like ``DEV-064-066``."""
    ids: List[str] = []
    for m in re.finditer(r"DEV-(\d+)([a-z]?)\b(?:\s*(?:–|—|-|\bto\b)\s*(?:DEV-)?(\d+)\b(?![a-z]))?", text, re.IGNORECASE):
        first = int(m.group(1))
        if m.group(3) and not m.group(2):
            last = int(m.group(3))
            if 0 <= last - first <= 200:
                ids.extend(f"DEV-{n:03d}" for n in range(first, last + 1))
        else:
            ids.append(f"DEV-{first:03d}{m.group(2).lower()}")
    return ids


def _dependency_lines(block: str) -> List[str]:
    found: List[str] = []
    for raw in block.splitlines():
        line = raw.strip()
        line = re.sub(r"^[>*-]\s*", "", line).strip()
        if not line:
            continue
        if line.lower().lstrip("*_ ").startswith(NONE_WORDS):
            continue
        found.append(line)
    return found


def _spec_dependencies(text: str) -> List[str]:
    lines: List[str] = []
    for m in META_DEPENDENCIES.finditer(text):
        value = m.group(1).strip()
        if not value.lower().lstrip("*_ ").startswith(NONE_WORDS):
            lines.append(value)
    section = DEPENDENCIES_SECTION.search(text)
    if section:
        lines.extend(_dependency_lines(section.group(1)))
    deps: List[str] = []
    for line in lines:
        for clause in CLAUSE_END.split(line):
            if not NOT_A_DEPENDENCY.search(clause):
                deps.extend(_extract_ids(POINTS_AWAY.sub("", clause)))
    return deps


def spec_status(text: str) -> str:
    """The status a spec records, on a ``**Status:**`` line or under a ``## Status`` heading."""
    match = STATUS_LINE.search(text) or STATUS_HEADING.search(text)
    return match.group(1).strip() if match else ""


def normalize_status(raw: str) -> str:
    """Map spec or Master-Plan status text to a plan status."""
    value = (raw or "").casefold().strip().strip("*_`").lstrip("✅✔\ufe0f \t*_`").strip()
    if not value:
        return "backlog"
    if re.match(r"^(done|completed?|shipped|delivered|implemented|verified|closed|released)\b", value):
        return "done"
    if value.startswith(("in progress", "in-progress", "in_progress", "active", "tasks complete")):
        return "in_progress"
    if value.startswith(("blocked", "on hold")):
        return "blocked"
    if value.startswith(("build-ready", "build ready", "ready", "approved")):
        return "ready"
    return "backlog"


def parse_spec(path: Path) -> Optional[Dict[str, Any]]:
    """Title, status and dependencies from one story spec file."""
    m = SPEC_FILE.match(path.name)
    if not m:
        return None
    sid = canonical(m.group(1))
    text = path.read_text(encoding="utf-8", errors="replace")
    heading = HEADING_TITLE.search(text)
    title = heading.group(2).strip() if heading else ""
    if not title:
        slug = path.stem.split("-", 3)[-1]
        title = slug.replace("-", " ").strip()
    archived = path.parent.name == "specs" and path.parent.parent.name == "archive"
    status = "done" if archived else normalize_status(spec_status(text))
    evidence_dates: List[datetime.date] = []
    section = EVIDENCE_SECTION.search(text)
    for value in EVIDENCE_DATE.findall(section.group(1) if section else text):
        try:
            evidence_dates.append(datetime.date.fromisoformat(value))
        except ValueError:
            continue
    return {
        "id": sid,
        "title": untrusted.sanitize(title, 200),
        "status": status,
        "depends_on": _spec_dependencies(text),
        "evidence_dates": sorted(set(evidence_dates)),
    }


def _table_cells(line: str) -> List[str]:
    return [c.strip() for c in line.strip().strip("|").split("|")]


def parse_master_plan(path: Path) -> Dict[str, Dict[str, Any]]:
    """Story rows from Markdown tables in the Master-Plan."""
    if not path.is_file():
        return {}
    lines = path.read_text(encoding="utf-8", errors="replace").splitlines()
    found: Dict[str, Dict[str, Any]] = {}
    i = 0
    while i < len(lines) - 1:
        if not lines[i].strip().startswith("|") or not TABLE_SEPARATOR.match(lines[i + 1].strip()):
            i += 1
            continue
        headers = [h.strip().lower() for h in _table_cells(lines[i])]
        story_col = next((n for n, h in enumerate(headers) if h in ("story", "cycle id", "id")), None)
        if story_col is None:
            i += 2
            continue
        title_col = next((n for n, h in enumerate(headers) if "title" in h or "future development" in h), None)
        status_col = next((n for n, h in enumerate(headers) if h in ("status", "state")), None)
        dep_col = next((n for n, h in enumerate(headers) if "depend" in h), None)
        spec_col = next((n for n, h in enumerate(headers) if h == "spec"), None)
        i += 2
        while i < len(lines) and lines[i].strip().startswith("|"):
            cells = _table_cells(lines[i])
            i += 1
            if story_col >= len(cells):
                continue
            cell = cells[story_col].replace("✅", "").replace("✔", "").strip()
            match = STORY_CELL.match(cell)
            if not match:
                continue
            sid = canonical(match.group(1))
            row: Dict[str, Any] = {"id": sid}
            if title_col is not None and title_col < len(cells):
                row["title"] = untrusted.sanitize(cells[title_col].replace("**", ""), 200)
            if status_col is not None and status_col < len(cells):
                row["status"] = normalize_status(cells[status_col])
            if dep_col is not None and dep_col < len(cells):
                dep_text = cells[dep_col]
                if not dep_text.strip().lower().lstrip("*_ ").startswith(NONE_WORDS):
                    row["depends_on"] = _extract_ids(dep_text)
            if spec_col is not None and spec_col < len(cells):
                link = re.search(r"\]\(([^)]+\.md)\)", cells[spec_col])
                if link:
                    row["spec_link"] = link.group(1)
            merged = found.setdefault(sid, {"id": sid})
            for key, value in row.items():
                if key == "depends_on":
                    merged[key] = sorted(set(merged.get(key, [])) | set(value))
                elif value and (key not in merged or not merged[key]):
                    merged[key] = value
    return found


def _spec_paths(root: Path) -> List[Path]:
    paths: List[Path] = []
    for base in (root / "docs" / "specs", root / "docs" / "archive" / "specs"):
        if base.is_dir():
            paths.extend(sorted(p for p in base.glob("spec-DEV-*.md") if SPEC_FILE.match(p.name)))
    return paths


def collect(root: Path) -> Dict[str, Dict[str, Any]]:
    """Stories described by the specs and the Master-Plan."""
    master = parse_master_plan(root / "docs" / "Master-Plan.md")
    stories: Dict[str, Dict[str, Any]] = {}
    for sid, row in master.items():
        stories[sid] = {
            "id": sid,
            "title": row.get("title", ""),
            "status": row.get("status", "backlog"),
            "depends_on": list(row.get("depends_on", [])),
            "evidence_dates": [],
        }
    for path in _spec_paths(root):
        parsed = parse_spec(path)
        if not parsed:
            continue
        sid = parsed["id"]
        entry = stories.setdefault(sid, {"id": sid, "title": "", "status": "backlog", "depends_on": [],
                                         "evidence_dates": []})
        if parsed["title"]:
            entry["title"] = parsed["title"]
        if parsed["status"]:
            entry["status"] = parsed["status"]
        entry["depends_on"] = sorted(set(entry.get("depends_on", [])) | set(parsed["depends_on"]))
        if parsed["evidence_dates"]:
            entry["evidence_dates"] = parsed["evidence_dates"]
    known = set(stories)
    for entry in stories.values():
        entry["depends_on"] = sorted(d for d in set(entry.get("depends_on", [])) if d in known and d != entry["id"])
    return stories


def _apply_field(story: Dict[str, Any], origins: Dict[str, str], synced: Dict[str, Any],
                 field: str, value: Any) -> bool:
    """Apply one document value unless a person owns or edited the field. Returns True when changed."""
    changed = False
    if field in origins and origins[field] == "person":
        return False
    current = story.get(field)
    last = synced.get(field, object())
    if field not in story:
        story[field] = value
        origins[field] = "sync"
        synced[field] = value
        return True
    if origins.get(field) == "sync":
        if current != last and current != value:
            # The plan value no longer matches what sync last wrote: a person edited it.
            origins[field] = "person"
            return True
        if current != value:
            story[field] = value
            synced[field] = value
            return True
        if last != value:
            synced[field] = value
            return True
        return False
    if origins.get(field) is None:
        if current == value:
            origins[field] = "sync"
            synced[field] = value
            return True
        origins[field] = "person"
        return True
    return False


def _derived_actual(plan: Dict[str, Any], dates: List[datetime.date]) -> Optional[float]:
    if not dates:
        return None
    return float(pl.workdays_between(plan, min(dates), max(dates)))


def _apply_actual(plan: Dict[str, Any], story: Dict[str, Any], origins: Dict[str, str],
                  synced: Dict[str, Any], dates: List[datetime.date]) -> bool:
    """Derive actual working days for a finished story unless a person set or edited the value."""
    if story.get("status") != "done":
        return False
    value = _derived_actual(plan, dates)
    if value is None:
        return False
    origin = origins.get("actual")
    if origin == "person":
        return False
    if "actual" not in story or story.get("actual") is None:
        story["actual"] = value
        origins["actual"] = "derived"
        synced["actual"] = value
        return True
    current = story.get("actual")
    last = synced.get("actual", object())
    if origin == "derived":
        if current != last and current != value:
            origins["actual"] = "person"
            return True
        if current != value:
            story["actual"] = value
            synced["actual"] = value
            return True
        if last != value:
            synced["actual"] = value
            return True
        return False
    # A value already in the plan without an origin belongs to a person.
    origins["actual"] = "person"
    return True


def sync(root: Path, trigger: str = "cli", write: bool = True) -> Dict[str, Any]:
    """Fill plan.json from specs and Master-Plan; preserve person-set values; no-op when current."""
    plan_path = root / pl.PLAN
    existed = plan_path.is_file()
    plan = pl.load(root)
    before = copy.deepcopy(plan)
    documented = collect(root)
    stories = plan.setdefault("stories", {})
    changed: List[str] = []

    for sid in sorted(documented):
        doc = documented[sid]
        if sid not in stories or not isinstance(stories.get(sid), dict):
            stories[sid] = {}
        story = stories[sid]
        origins = story.get("origins")
        if not isinstance(origins, dict):
            origins = {}
            story["origins"] = origins
        synced = story.get("synced")
        if not isinstance(synced, dict):
            synced = {}
            story["synced"] = synced
        values = {"title": doc.get("title", ""), "status": doc.get("status", "backlog"),
                  "depends_on": list(doc.get("depends_on", []))}
        story_changed = False
        for field, value in values.items():
            if _apply_field(story, origins, synced, field, value):
                story_changed = True
        if _apply_actual(plan, story, origins, synced, doc.get("evidence_dates", [])):
            story_changed = True
        if story_changed:
            changed.append(sid)

    errors = pl.validate(plan)
    if errors:
        raise pl.PlanError("plan sync would make the plan invalid: " + "; ".join(errors[:5]))

    written = False
    if write:
        refresh_parallel(root)
    if plan != before or not existed:
        if write:
            pl.save(root, plan)
            written = True
    if written and changed:
        _log(root, trigger, changed, "created" if not existed else "updated")
    return {
        "written": written,
        "created": written and not existed,
        "changed": changed,
        "stories": len(stories),
        "plan": plan,
    }


def refresh_parallel(root: Path) -> bool:
    """Fill the queue's ``Parallel`` column from the specs' work packages (DEV-340). True when the plan changed.

    A plan without the column is left alone. A story with several packages keeps its cell while there is no code graph.
    """
    from agtoosa.workflow import spec_model, work_packages
    path = root / "docs" / "Master-Plan.md"
    if not path.is_file():
        return False
    old = path.read_text(encoding="utf-8")
    lines, in_queue, columns = old.splitlines(), False, 0
    snapshot: Optional[tuple] = None
    loaded = False
    for i, line in enumerate(lines):
        if line.startswith("#"):
            in_queue, columns = line.lower().startswith("## next development queue") or (in_queue and line.startswith("###")), 0
        if not in_queue or not line.startswith("|") or TABLE_SEPARATOR.match(line):
            continue
        cells = _table_cells(line)
        if "Story" in cells:
            story_at = cells.index("Story")
            columns = len(cells) if cells[-1] == "Parallel" else 0
            continue
        match = STORY_CELL.match(cells[story_at]) if columns and len(cells) in (columns - 1, columns) else None
        if not match:
            continue
        try:
            packages = spec_model.read(root, canonical(match.group(1)))["packages"]
        except (ValueError, OSError):
            # A partial checkout cannot disprove an existing scheduling decision.
            if len(cells) == columns and cells[-1]:
                continue
            packages = []
        if len(packages) > 1 and not loaded:
            snapshot, loaded = work_packages.graph_snapshot(root), True
        if len(packages) > 1 and snapshot is None and len(cells) == columns and cells[-1]:
            continue
        value = work_packages.check_parallel(root, canonical(match.group(1)), packages, snapshot)["parallel"].replace("|", "/")
        if cells[columns - 1:] != [value]:
            lines[i] = "| " + " | ".join(cells[: columns - 1] + [value]) + " |"
    new = "\n".join(lines) + ("\n" if old.endswith("\n") else "")
    if new != old:
        path.write_text(new, encoding="utf-8")
    return new != old


def sync_safely(root: Path, trigger: str) -> Optional[Dict[str, Any]]:
    """Run sync for a triggering command; report and log a failure without blocking the command."""
    try:
        return sync(root, trigger=trigger)
    except Exception as exc:  # noqa: BLE001 - a sync failure must never block the trigger
        print(f"⚠️  Plan sync failed ({trigger}): {exc}", file=sys.stderr)
        _log(root, trigger, [], "failed", error=str(exc))
        return None


def _log(root: Path, trigger: str, changed: List[str], outcome: str, error: str = "") -> None:
    entry = {
        "at": datetime.datetime.now(datetime.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "trigger": trigger,
        "changed": changed,
        "outcome": outcome,
    }
    if error:
        entry["error"] = error[:300]
    try:
        path = root / LOG
        path.parent.mkdir(parents=True, exist_ok=True)
        with path.open("a", encoding="utf-8") as handle:
            handle.write(json.dumps(entry, sort_keys=True) + "\n")
    except OSError:
        pass
